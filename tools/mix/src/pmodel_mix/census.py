# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, N812 — 명령 줄 도구(사람용 줄)·모듈 한 글자 별칭(M·K·A·P·R·V)
"""`count` 명령(계약 판 4, docs/tools/mix.md §14) — 학습에 들어갈 원문 코퍼스의 토큰 수를 모델 토크나이저로 셈(읽기만, binidx 를 쓰지 않음).

문서 거름은 `mix cpt` 와 **같은 코드 길**을 부른다: 표시 뷰 `prepview.documents`(marks 의 중복 비대표·평가 겹침·예약 문서, 속성 구간 제거) →
`rules.corpus_reason`(제외 라벨·config 제외 원천·doc_role·exclude_doc — 원본 문서의 사유가 뷰 사유보다 먼저) → 표본 `rules.take_sample`.
다른 점은 처리 단위뿐: cpt 는 입력 하나를 통째로 메모리에 올리지만(`checks.dataset_items`), count 는 **샤드 하나 = 작업 하나**로 일꾼 프로세스에 나눠
읽고 거르고 토큰을 셈(9.3M 문서·310억 자 규모 — §14.4). 결과 정수는 샤드 합이라 일꾼 수·완료 순서와 무관하게 같음.

`prepview.documents` 는 입력 단위 끝 검사(marks 가 가리킨 문서가 입력에 다 있나)를 갖는데 샤드 하나만 읽으면 그 검사가 틀리므로, 일꾼은
`_ShardMarks`(entries 를 비운 대역 — `get` 만 진짜 marks 에 위임)를 넘겨 그 검사를 끄고, 부모가 같은 두 검사를 입력 전체로 대신함(`_global_marks_checks`).
"""

from __future__ import annotations

import contextlib
import ctypes
import gc
import hashlib
import heapq
import json
import multiprocessing
import os
import signal
import sys
import tempfile
import time
import traceback
from collections import Counter
from collections.abc import Iterator, Mapping
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path
from typing import Any

import zstandard

from . import FROZEN_CONTRACT_VERSION, TOOL, TOOL_VERSION, checks, extrap
from . import artifacts as A
from . import binidx as B
from . import partial as P
from . import prepview as V
from . import rules as R
from ._vendor import keyindex as K
from ._vendor import manifest as M
from .errors import Fail, recovery
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE
from .shards import read_jsonl_zst, write_jsonl_zst
from .typechecks import registry_problems, shard_files

STAGE = checks.COUNT
FORMAT = "token-census-1"
CENSUS_FILE = "census.json"
SHARDS_FILE = "shards.jsonl.zst"
CRASH_EXIT = 75
BREAK_ENV = "PMODEL_MIX_BREAK"
#: 일꾼 수 자동값의 상한 — 이 기계는 논리 112 = 물리 56 코어(순수 CPU 작업의 처리량이 56 일꾼에서 포화, prep.md §21 실측 ㉠)
AUTO_WORKERS_MAX = 56
#: 한 번에 토큰화하는 글자 수·문서 수 상한(토큰 객체가 글자 수에 비례해 메모리를 씀)
BATCH_CHARS = 1_000_000
BATCH_DOCS = 2048
#: 표시 뷰(`prepview.documents`)가 문서를 제외하는 원인의 우선순위 — 뷰가 처음 정한 사유가 이김(`prepview.documents` 의 reason 대입 순서).
#: 뷰 코드는 derive 와 바이트 동일 사본이라 이 표는 시험(test_census_view_cause_order)이 지킴
VIEW_CAUSES = (
    "reserved_duplicate",
    "duplicate",
    "eval_overlap",
    "hygiene_fail",
    "mask_tag",
    "reserved_doc",
    "surrogate_comparison",
    "empty_view",
)
#: 독립 재셈(`mix.count_recount`) — 입력마다 고르는 샤드 수·작은 입력을 통째로 다시 셀 압축 바이트 상한
RECOUNT_SHARDS_PER_INPUT = 2
FULL_RECOUNT_MAX_BYTES = 32 * 1024 * 1024
_RECEIPT_RESERVED = {
    "status",
    "sig",
    "claim_owner",
    "started_at",
    "finished_at",
    "files",
    "claimed_epoch",
}
_TALLY_INTS = ("docs_in", "docs_kept", "chars_in", "chars_kept", "tokens_text")

#: 일꾼이 물려받는 상태 — 일꾼을 띄우기 전(fork)에 `_set_state` 로 채움
_W: dict[str, Any] = {}


# ───────────────────────────── 집계 틀 ─────────────────────────────


def new_tally() -> dict[str, Any]:
    return {
        **dict.fromkeys(_TALLY_INTS, 0),
        "dropped": dict.fromkeys(R.CORPUS_DROP_REASONS, 0),
        "causes": {},
    }


def add_tally(dst: dict[str, Any], src: Mapping[str, Any]) -> None:
    for k in _TALLY_INTS:
        dst[k] += src[k]
    for k, v in src["dropped"].items():
        dst["dropped"][k] += v
    for k, v in src["causes"].items():
        dst["causes"][k] = dst["causes"].get(k, 0) + v


def finish_tally(t: Mapping[str, Any], per_doc: int = 1) -> dict[str, Any]:
    """census 에 쓰는 한 칸: 셈 정수 + 파생(tokens_kept = tokens_text + 문서마다 `per_doc`(= BOS 접두 길이 + EOS 하나 — 판 5),
    chars_per_token — 토큰이 0 이면 null)."""
    return {
        "docs_in": t["docs_in"],
        "docs_kept": t["docs_kept"],
        "chars_in": t["chars_in"],
        "chars_kept": t["chars_kept"],
        "tokens_text": t["tokens_text"],
        "tokens_kept": t["tokens_text"] + t["docs_kept"] * per_doc,
        "chars_per_token": round(t["chars_kept"] / t["tokens_text"], 4)
        if t["tokens_text"]
        else None,
        "dropped_by_reason": dict(t["dropped"]),
        "excluded_upstream_causes": dict(sorted(t["causes"].items())),
    }


# ───────────────────────────── 일꾼 쪽: 샤드 하나 읽기·거르기·세기 ─────────────────────────────


class _ShardMarks:
    """`prepview.documents` 에 넘기는 Marks 대역 — 입력 단위 끝 검사를 끄고 `get` 만 진짜 marks 에 위임(모듈 머리말)."""

    def __init__(self, marks: V.Marks) -> None:
        self._m = marks
        self.inputs = marks.inputs
        self.entries: dict[tuple[str, str, str], dict[str, Any]] = {}

    def get(self, cid: str, unit: str, ident: str) -> dict[str, Any] | None:
        return self._m.get(cid, unit, ident)


def _doc_problem(r: Any, prev: str | None) -> str | None:
    """샤드를 읽으며 보는 가벼운 문서 경계(`inputs.boundary_recheck`) — 필수 칸·id 순서."""
    if not (
        isinstance(r, dict)
        and isinstance(r.get("id"), str)
        and r["id"]
        and isinstance(r.get("text"), str)
        and isinstance(r.get("source"), str)
        and r["source"]
        and isinstance(r.get("metadata"), dict)
    ):
        return "record.required_fields: id·text·source·metadata 가 꼴에 맞지 않는 문서"
    if prev is not None and not prev < r["id"]:
        return f"record.order_by_id: {prev!r} ≥ {r['id']!r}"
    return None


def _raw_rows(shard: Path) -> Iterator[dict[str, Any]]:
    yield from V.rows(shard)


def _view_rows(x: checks.Input, shard: Path, marks: Any) -> Iterator[dict[str, Any]]:
    """샤드 하나를 표시 뷰로 읽음 — `prepview.documents` 가 디렉터리 단위라 샤드 하나만 심볼릭 링크한 임시 디렉터리를 만들어 부름."""
    p = _W["ctx"].params
    with tempfile.TemporaryDirectory(prefix="mixcount-") as td:
        sh = Path(td)
        (sh / "documents").mkdir()
        os.symlink(shard, sh / "documents" / shard.name)
        cfg = x.dir / M.RESOLVED_CONFIG_NAME
        if cfg.exists():
            os.symlink(cfg, sh / M.RESOLVED_CONFIG_NAME)
        attrs = x.dir / "attributes"
        if attrs.exists():
            for d in sorted(attrs.iterdir()):
                if not d.is_dir():
                    continue
                (sh / "attributes" / d.name).mkdir(parents=True)
                side = d / shard.name
                if side.is_file():  # 없으면 링크를 안 만듦 — prepview 가 같은 오류로 멈춤(attributes.sidecar_alignment)
                    os.symlink(side, sh / "attributes" / d.name / shard.name)
        yield from V.documents(
            sh,
            x.manifest["content_id"],
            marks,
            train=True,
            exclude_surrogate=p.exclude_surrogate,
        )


def _view_cause(rec: Mapping[str, Any]) -> str:
    ev = rec.get("_prep_events") or {}
    for c in VIEW_CAUSES:
        if ev.get(c):
            return f"view:{c}"
    return "view:unknown"


def _encode_counts(texts: list[str]) -> list[int]:
    tok = _W["tok"]
    fast = getattr(tok, "encode_batch_fast", None)
    encs = (
        fast(texts, add_special_tokens=False)
        if fast is not None
        else tok.encode_batch(texts, add_special_tokens=False)
    )
    return [len(e.ids) for e in encs]


def shard_row(i: int, k: int, selected: frozenset[str] | None) -> dict[str, Any]:
    """입력 i 의 샤드 k 하나 → 한 줄(셈 정수·원천별·표시 뷰 사건·샤드 경계 id). `selected` = 표본으로 고른 문서 id(None = 전부)."""
    ctx: checks.Ctx = _W["ctx"]
    p = ctx.params
    assert p is not None
    x = ctx.of("corpus")[i]
    shard: Path = _W["shards"][i][k]
    allowed = R.allowed_roles(p.context_to_cpt)
    excl = list(p.excluded_sources)
    ex_doc = ctx.exclude_doc
    use_view = checks.corpus_uses_view(ctx)
    prev: str | None = None
    first = last = None
    orig: dict[str, tuple[str | None, int, str | None]] = {}
    if use_view:  # 원본 문서의 사유가 뷰의 사유보다 먼저(rules.corpus_reason) — 원본을 한 번 읽어 사유·글자 수·원인만 남김
        for r in _raw_rows(shard):
            bad = _doc_problem(r, prev)
            if bad:
                raise ValueError(f"{x.name} {shard.name}: {bad}")
            prev = r["id"]
            first = first or r["id"]
            last = r["id"]
            orig[r["id"]] = (
                R.corpus_drop(r, allowed, ex_doc, excluded_sources=excl),
                len(r["text"]),
                R.corpus_drop_cause(r, excl),
            )
        recs: Iterator[dict[str, Any]] = _view_rows(
            x, shard, _ShardMarks(ctx.marks) if ctx.marks is not None else None
        )
    else:
        recs = _raw_rows(shard)
    tally = new_tally()
    by_source: dict[str, dict[str, Any]] = {}
    events: Counter[str] = Counter()
    marked = 0
    buf: list[tuple[str, str]] = []
    buf_chars = 0

    def flush() -> None:
        nonlocal buf, buf_chars
        if not buf:
            return
        for (src, _t), n in zip(buf, _encode_counts([t for _s, t in buf]), strict=True):
            by_source[src]["tokens_text"] += n
            tally["tokens_text"] += n
        buf, buf_chars = [], 0

    for rec in recs:
        rid = rec["id"]
        if not use_view:
            bad = _doc_problem(rec, prev)
            if bad:
                raise ValueError(f"{x.name} {shard.name}: {bad}")
            prev = rid
            first = first or rid
            last = rid
        if (
            ctx.marks is not None
            and selected is None
            and ctx.marks.get(x.manifest["content_id"], "doc", rid)
        ):
            marked += 1
        if selected is not None and rid not in selected:
            continue
        o_reason, o_chars, o_cause = orig.get(rid, (None, len(rec["text"]), None))
        reason = R.corpus_reason(rec, o_reason, allowed, ex_doc, excluded_sources=excl)
        src = rec["source"]
        st = by_source.setdefault(src, new_tally())
        for t in (tally, st):
            t["docs_in"] += 1
            t["chars_in"] += o_chars
        events.update(rec.get("_prep_events") or {})
        if reason is not None:
            for t in (tally, st):
                t["dropped"][reason] += 1
            if reason == "excluded_upstream":
                # 원본의 원인(제외 원천·라벨)이 먼저, 뷰가 더한 제외는 뷰 원인 — 뷰는 labels.exclude_reason 에 「excluded_from_train」 을 적으므로 뷰 문서의 라벨은 원인으로 읽지 않음
                cause = (
                    o_cause
                    or (None if use_view else R.corpus_drop_cause(rec, excl))
                    or _view_cause(rec)
                )
                for t in (tally, st):
                    t["causes"][cause] = t["causes"].get(cause, 0) + 1
            continue
        text = rec["text"]
        for t in (tally, st):
            t["docs_kept"] += 1
            t["chars_kept"] += len(text)
        buf.append((src, text))
        buf_chars += len(text)
        if buf_chars >= BATCH_CHARS or len(buf) >= BATCH_DOCS:
            flush()
    flush()
    row: dict[str, Any] = {
        "input": x.name,
        "shard": shard.name,
        **{k_: tally[k_] for k_ in _TALLY_INTS},
        "dropped": tally["dropped"],
        "causes": tally["causes"],
        "by_source": {s: by_source[s] for s in sorted(by_source)},
        "events": dict(sorted(events.items())),
        "first_id": first,
        "last_id": last,
    }
    if selected is None:
        row["marked_seen"] = marked
    else:
        row["selected"] = sorted(selected)
    return row


def ids_row(i: int, k: int, limit: int) -> dict[str, Any]:
    """표본 1 단계 — 샤드 하나의 문서 수·표시 대상 수·표본 순위 앞 limit 개(전체 앞 limit 개는 이 앞 limit 개들의 합집합 안에 있음)."""
    ctx: checks.Ctx = _W["ctx"]
    x = ctx.of("corpus")[i]
    shard: Path = _W["shards"][i][k]
    prev: str | None = None
    ids: list[str] = []
    marked = 0
    for r in _raw_rows(shard):
        bad = _doc_problem(r, prev)
        if bad:
            raise ValueError(f"{x.name} {shard.name}: {bad}")
        prev = r["id"]
        ids.append(r["id"])
        if ctx.marks is not None and ctx.marks.get(x.manifest["content_id"], "doc", r["id"]):
            marked += 1
    top = heapq.nsmallest(limit, ((R.sample_rank(d), d) for d in ids))
    return {
        "input": x.name,
        "shard": shard.name,
        "docs": len(ids),
        "marked_seen": marked,
        "first_id": ids[0] if ids else None,
        "last_id": ids[-1] if ids else None,
        "top": [[rk, d] for rk, d in top],
    }


def _run_job(job: Mapping[str, Any]) -> dict[str, Any]:
    if job["kind"] == "ids":
        return ids_row(job["i"], job["k"], job["limit"])
    return shard_row(job["i"], job["k"], job["selected"])


def _worker_init() -> None:
    """일꾼 프로세스 시작 — 부모가 죽으면 같이 죽게(PR_SET_PDEATHSIG, 고아 방지), 토크나이저 안 병렬은 끔."""
    with contextlib.suppress(OSError):
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGKILL)  # 1 = PR_SET_PDEATHSIG
    if os.getppid() == 1:  # prctl 을 걸기 전에 부모가 이미 죽음
        os._exit(1)
    os.environ["TOKENIZERS_PARALLELISM"] = "false"


def _work(job: Mapping[str, Any]) -> tuple[str, dict[str, Any] | None, str | None]:
    """일꾼 진입점 — 예외를 (이름, None, 글) 로 돌려 부모가 분류함(ValueError = 입력 문제, 그 밖 = 내부 오류)."""
    try:
        return job["name"], _run_job(job), None
    except ValueError as e:
        return job["name"], None, f"input_invalid:{e}"
    except Exception:  # noqa: BLE001 — 부모가 internal_error 로 기록
        return job["name"], None, "internal_error:" + traceback.format_exc()


# ───────────────────────────── 부모 쪽: 작업 목록·재개·풀 ─────────────────────────────


def resolve_workers(num_workers: int, n_jobs: int) -> int:
    auto = min(AUTO_WORKERS_MAX, len(os.sched_getaffinity(0)))
    return max(1, min(num_workers or auto, max(1, n_jobs)))


def _sig(key: str, name: str, extra: str) -> str:
    return "sha256:" + hashlib.sha256(f"{key}\n{name}\n{extra}".encode()).hexdigest()


def _run_jobs(
    part: P.Partial,
    jobs: list[dict[str, Any]],
    workers: int,
    *,
    crash_after: int,
    knobs: Mapping[str, str] | None,
    tree: TreeRss | None = None,
) -> dict[str, dict[str, Any]]:
    """작업마다 receipt 가 있으면 건너뛰고(재개), 없는 것만 일꾼에게 — 끝난 즉시 receipt(샤드 단위 디스크 기록). 이름 → 한 줄."""
    got: dict[str, dict[str, Any]] = {}
    todo: list[dict[str, Any]] = []
    for j in jobs:
        r = part.done(j["name"], j["sig"], verify=lambda rec: "input" in rec)
        if r is not None:
            got[j["name"]] = {k: v for k, v in r.items() if k not in _RECEIPT_RESERVED}
        else:
            todo.append(j)
    written = 0

    def finish(name: str, row: dict[str, Any] | None, err: str | None) -> None:
        nonlocal written
        if err is not None:
            kind, _, msg = err.partition(":")
            raise Fail("input_invalid" if kind == "input_invalid" else "internal_error", msg)
        assert row is not None
        j = by_name[name]
        part.complete(name, j["sig"], row, [])
        got[name] = row
        written += 1
        if crash_after and written >= crash_after:
            print(f"{TOOL}: 시험용 중단({BREAK_ENV}={knobs})", file=sys.stderr, flush=True)
            os._exit(CRASH_EXIT)

    # 큰 샤드부터(꼬리 시간을 줄임 — 스케줄만 바뀌고 결과는 샤드 합이라 같음)
    todo.sort(key=lambda j: (-j.get("size", 0), j["name"]))
    by_name = {j["name"]: j for j in todo}
    if workers <= 1 or len(todo) <= 1:
        for j in todo:
            finish(*_work(j))
            if tree is not None:
                tree.tick()
        return got
    gc.freeze()  # fork 한 일꾼이 부모의 큰 객체(marks 등)를 건드려 복사하지 않게
    pool = ProcessPoolExecutor(
        max_workers=workers,
        mp_context=multiprocessing.get_context("fork"),
        initializer=_worker_init,
    )
    try:
        it = iter(todo)
        pending: set[Any] = set()
        for j in it:  # 일꾼 수만큼만 제출 — 실패·중단 때 취소가 서도록(제출을 한꺼번에 하지 않음)
            pending.add(pool.submit(_work, j))
            if len(pending) >= workers:
                break
        while pending:
            done, pending = wait(
                pending, timeout=tree.interval if tree else None, return_when=FIRST_COMPLETED
            )
            if tree is not None:
                tree.tick()
            for fu in done:
                try:
                    res = fu.result()
                except BrokenProcessPool as e:  # 일꾼이 갑자기 죽음(메모리 부족으로 강제 종료 등) — 끝난 샤드는 receipt 로 남아 이어 갈 수 있음
                    raise Fail(
                        "internal_error",
                        f"일꾼 프로세스가 갑자기 끝남({e}) — 메모리 부족일 수 있음. num_workers 를 줄여 같은 명령을 다시 돌리면 끝난 샤드부터 이어 감",
                    ) from e
                finish(*res)
                nxt = next(it, None)
                if nxt is not None:
                    pending.add(pool.submit(_work, nxt))
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
        gc.unfreeze()
    return got


# ───────────────────────────── 메모리(프로세스 나무) ─────────────────────────────


def _pss_kb(pid: int) -> int:
    try:
        for line in Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines():
            if line.startswith("Pss:"):
                return int(line.split()[1])
    except OSError:
        pass
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1])
    except OSError:
        pass
    return 0


def _children(pid: int) -> list[int]:
    out: list[int] = []
    try:
        for t in Path(f"/proc/{pid}/task").iterdir():
            out += [int(c) for c in (t / "children").read_text().split()]
    except OSError:
        pass
    return out


class TreeRss:
    """본 프로세스와 자손 프로세스의 PSS 합(MB)의 최댓값 — 일꾼형 단계의 메모리는 가장 큰 프로세스 하나가 아니라 나무 합으로 잼.

    스레드를 만들지 않음(fork 하는 프로세스에 스레드가 있으면 교착 위험·경고) — 부모의 기다림 고리가 `tick()` 을 불러 `interval` 초마다 잼."""

    def __init__(self, interval: float = 1.0) -> None:
        self.interval, self.peak_kb, self._last = interval, 0, float("-inf")

    def sample(self) -> None:
        total, stack = 0, [os.getpid()]
        while stack:
            pid = stack.pop()
            total += _pss_kb(pid)
            stack += _children(pid)
        self.peak_kb = max(self.peak_kb, total)
        self._last = time.monotonic()

    def tick(self) -> None:
        if time.monotonic() - self._last >= self.interval:
            self.sample()

    def stop(self) -> float:
        self.sample()
        return round(self.peak_kb / 1024, 1)


# ───────────────────────────── 집계 ─────────────────────────────


def aggregate(
    inputs: list[checks.Input], rows: list[dict[str, Any]], per_doc: int = 1
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, int]]:
    """샤드 줄 → (by_input, by_source, totals, events). 합은 정수라 줄 순서와 무관."""
    by_input: dict[str, dict[str, Any]] = {}
    by_src: dict[str, dict[str, Any]] = {}
    total = new_tally()
    events: Counter[str] = Counter()
    tallies = {x.name: new_tally() for x in inputs}
    per_in_src: dict[str, dict[str, dict[str, Any]]] = {x.name: {} for x in inputs}
    for r in rows:
        add_tally(tallies[r["input"]], r)
        add_tally(total, r)
        events.update(r["events"])
        for s, t in r["by_source"].items():
            add_tally(per_in_src[r["input"]].setdefault(s, new_tally()), t)
            add_tally(by_src.setdefault(s, new_tally()), t)
    for x in inputs:
        by_input[x.name] = {
            **finish_tally(tallies[x.name], per_doc),
            "by_source": {
                s: finish_tally(t, per_doc) for s, t in sorted(per_in_src[x.name].items())
            },
        }
    return (
        by_input,
        {s: finish_tally(t, per_doc) for s, t in sorted(by_src.items())},
        finish_tally(total, per_doc),
        dict(sorted(events.items())),
    )


def _global_marks_checks(ctx: checks.Ctx, marked_seen: Mapping[str, int]) -> None:
    """`prepview.documents` 의 입력 단위 두 검사를 입력 전체로 — 샤드마다 도는 일꾼은 이 둘을 끔(`_ShardMarks`).
    ① 표시 입력이 정제 문서 입력인데 기록(record) 단위 표시가 있음 ② 표시가 가리킨 문서 id 가 입력에 없음."""
    if ctx.marks is None:
        return
    docs: Counter[str] = Counter()
    corpus_cids = {x.manifest["content_id"] for x in ctx.of("corpus")}
    # 표시 전체를 한 번만 훑음(입력 32 개 × 표시 수백만이 되지 않게)
    for cid, unit, _ident in ctx.marks.entries:
        if unit == "doc":
            docs[cid] += 1
        elif cid in corpus_cids:
            raise ValueError("marks record entry refers to clean document input")
    for x in ctx.of("corpus"):
        want = docs[x.manifest["content_id"]]
        if marked_seen.get(x.name, 0) != want:
            raise ValueError(
                f"marks entry refers to missing clean document id ({x.name}: 표시 {want} 중 입력에서 찾은 {marked_seen.get(x.name, 0)})"
            )


def _order_problems(inputs: list[checks.Input], rows: list[dict[str, Any]]) -> list[str]:
    """샤드 경계를 넘는 id 순서(`record.order_by_id`) — 일꾼은 샤드 안만 봄."""
    probs: list[str] = []
    for x in inputs:
        rs = [r for r in rows if r["input"] == x.name and r["first_id"] is not None]
        for a, b in zip(rs, rs[1:], strict=False):
            if not a["last_id"] < b["first_id"]:
                probs.append(
                    f"{x.name}: record.order_by_id — {a['shard']} 끝 {a['last_id']!r} ≥ {b['shard']} 처음 {b['first_id']!r}"
                )
    return probs


# ───────────────────────────── 실행 ─────────────────────────────


def _set_state(ctx: checks.Ctx, tok: Any, shards: list[list[Path]]) -> None:
    _W.clear()
    _W.update(ctx=ctx, tok=tok, shards=shards)


def load_tokenizer(tok_dir: Path) -> tuple[Any, dict[str, bool]]:
    """토크나이저 적재 — 파일에 truncation·padding 이 켜져 있어도 끔(토큰 수가 잘리거나 채워지지 않게). 켜져 있던 것은 census 에 적음."""
    from tokenizers import Tokenizer  # noqa: PLC0415 — 엔진 라이브러리(precheck tokenizer.probes_match 가 있음을 확인)

    tok = Tokenizer.from_file(str(tok_dir / "tokenizer.json"))
    was = {"truncation": tok.truncation is not None, "padding": tok.padding is not None}
    tok.no_truncation()
    tok.no_padding()
    return tok, was


def rules_of(ctx: checks.Ctx) -> dict[str, Any]:
    p = ctx.params
    assert p is not None
    return {
        "doc_roles_allowed": R.allowed_roles(p.context_to_cpt),
        "excluded_sources": sorted(p.excluded_sources),
        "exclude_surrogate": p.exclude_surrogate,
        "marks": {"content_id": p.marks.content_id} if p.marks is not None else None,
        "registry": {
            "content_id": ctx.one("registry").manifest["content_id"],
            "exclude_doc_units": len(ctx.exclude_doc),
        },
        "eos_per_doc": 1,
        "encode": "add_special_tokens=false",
        "sample": (
            {"limit": p.limit, "rank": f"sha256({R.SAMPLE_PREFIX}+id)"}
            if p.limit is not None
            else None
        ),
    }


def run_count(bundle: dict[str, Any], out: Path, t0: float) -> dict[str, Any]:
    from . import cli  # noqa: PLC0415 — cli 가 이 모듈을 늦게 불러옴(순환 방지)

    os.environ["TOKENIZERS_PARALLELISM"] = (
        "false"  # 일꾼이 병렬을 쓰는 것은 프로세스 단위로만(스레드 겹침·fork 교착 방지)
    )
    base_rss = extrap.rss_now_mb()
    raw = dict(bundle.get("params") or {})
    name = (bundle.get("outputs") or {}).get(checks.COUNT_ROLE)
    if not isinstance(name, str) or not name:
        raise Fail(
            "param_invalid",
            "params 꾸러미에 outputs.census(산출물 이름)이 없다 — spine 이 넘기는 꼴(공통 §A1)",
        )

    def key_of(ctx: checks.Ctx) -> tuple[str, dict[str, Any]]:
        b, k = cli.body_and_key(ctx.params, ctx.tokenizer_line, checks.COUNT)  # type: ignore[arg-type]
        return k, b

    key_of.name = name  # type: ignore[attr-defined]
    findings, ctx = checks.precheck(raw, out, key_of=key_of, command=checks.COUNT)
    if findings:
        raise cli._precheck_fail(findings)
    assert (
        ctx.params is not None
        and ctx.key is not None
        and ctx.body is not None
        and ctx.audit is not None
    )
    params, key, body = ctx.params, ctx.key, ctx.body
    knobs = cli.test_knobs()
    if ctx.hit is not None and knobs is None:
        K.record(out, key, ctx.hit)
        return {
            checks.COUNT_ROLE: ctx.hit.relative_to(out).as_posix(),
            "cached": {checks.COUNT_ROLE: True},
        }
    tok, tok_was = load_tokenizer(ctx.tok_dir)  # type: ignore[arg-type]
    fixed_a, fixed_rss = round(time.monotonic() - t0, 3), extrap.rss_now_mb()
    eos = int(ctx.audit["doc_sep_id"])
    prefix = list(
        ctx.bos_prefix or []
    )  # 문서 머리 BOS 접두(판 5, D2-0419) — 문서마다 접두 + 본문 + EOS 가 cpt 의 binidx 문서
    inputs = ctx.of("corpus")
    shards = [shard_files(x.dir, "documents") for x in inputs]
    _set_state(ctx, tok, shards)
    part = P.Partial(out, key, STAGE)
    crash_after = cli._crash_after(knobs)
    workers_req = params.num_workers
    tree = TreeRss()

    # ① 표본 1 단계 — 입력이 표본이 아니고 limit 이 있으면 입력마다 표본 순위 앞 limit 개를 고름(cpt 의 take_sample 과 같은 순위)
    selected: dict[int, dict[int, frozenset[str]] | None] = {}
    sample_in = sample_taken = 0
    marked_by_input: dict[str, int] = {}
    ids_rows: dict[str, dict[str, Any]] = {}
    sampled = [params.limit is not None and not A.is_sample(x.manifest, x.dir) for x in inputs]
    if any(sampled):
        jobs = [
            {
                "kind": "ids",
                "i": i,
                "k": k,
                "limit": params.limit,
                "name": f"{inputs[i].name}.i{k:06d}",
                "sig": _sig(key, f"{inputs[i].name}.i{k:06d}", f"ids:{params.limit}"),
                "size": shards[i][k].stat().st_size,
            }
            for i, x in enumerate(inputs)
            if sampled[i]
            for k in range(len(shards[i]))
        ]
        ids_rows = _run_jobs(
            part,
            jobs,
            resolve_workers(workers_req, len(jobs)),
            crash_after=crash_after,
            knobs=knobs,
            tree=tree,
        )
    for i, x in enumerate(inputs):
        if not sampled[i]:
            selected[i] = None
            continue
        rs = [ids_rows[f"{x.name}.i{k:06d}"] for k in range(len(shards[i]))]
        marked_by_input[x.name] = sum(r["marked_seen"] for r in rs)
        sample_in += sum(r["docs"] for r in rs)
        cut = heapq.nsmallest(params.limit or 0, (tuple(t) for r in rs for t in r["top"]))
        keep = {d for _rk, d in cut}
        selected[i] = {
            k: frozenset(d for _rk, d in map(tuple, r["top"]) if d in keep)
            for k, r in enumerate(rs)
        }
        sample_taken += len(keep)

    # ② 샤드 작업 — 표본이면 고른 문서가 든 샤드만
    jobs = []
    for i, x in enumerate(inputs):
        for k in range(len(shards[i])):
            sel = None if selected[i] is None else selected[i][k]  # type: ignore[index]
            if sel is not None and not sel:
                continue
            rname = f"{x.name}.s{k:06d}"
            extra = (
                "all"
                if sel is None
                else hashlib.sha256("\n".join(sorted(sel)).encode()).hexdigest()
            )
            jobs.append(
                {
                    "kind": "row",
                    "i": i,
                    "k": k,
                    "selected": sel,
                    "name": rname,
                    "sig": _sig(key, rname, extra),
                    "size": shards[i][k].stat().st_size,
                }
            )
    workers = resolve_workers(workers_req, len(jobs))
    try:
        got = _run_jobs(part, jobs, workers, crash_after=crash_after, knobs=knobs, tree=tree)
        rows = [got[j["name"]] for j in jobs]
        _global_marks_checks(
            ctx,
            {
                x.name: marked_by_input[x.name]
                if sampled[i]
                else sum(r["marked_seen"] for r in rows if r["input"] == x.name)
                for i, x in enumerate(inputs)
            },
        )
        if probs := _order_problems(inputs, rows):
            raise ValueError("; ".join(probs[:5]))
    except ValueError as e:
        raise Fail("input_invalid", str(e)) from e
    for i, x in enumerate(inputs):
        if not sampled[
            i
        ]:  # 표본으로 자르지 않은 입력(전체 실행이거나 입력이 이미 표본): 들어온 문서 전부가 단위
            n = sum(r["docs_in"] for r in rows if r["input"] == x.name)
            sample_in += n
            sample_taken += n
    peak_tree = tree.stop()
    by_input, by_source, totals, events = aggregate(inputs, rows, B.extra_per_doc(prefix))
    row_out = [
        {k: v for k, v in r.items() if k not in ("first_id", "last_id", "marked_seen")}
        for r in sorted(rows, key=lambda r: (_input_pos(inputs, r["input"]), r["shard"]))
    ]
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    census = {
        "format": FORMAT,
        "tokenizer": {
            "line": ctx.tokenizer_line,
            "doc_sep_id": eos,
            "bos_prefix_ids": prefix,
            "vocab_size": ctx.audit.get("vocab_size"),
            "disabled_in_file": sorted(k for k, v in tok_was.items() if v),
        },
        "rules": rules_of(ctx),
        "inputs": [
            {
                "name": x.name,
                "content_id": x.manifest["content_id"],
                "shards": len(shards[i]),
                "sampled": sampled[i],
            }
            for i, x in enumerate(inputs)
        ],
        "totals": totals,
        "by_input": by_input,
        "by_source": by_source,
        "events": events,
    }
    (w.path / CENSUS_FILE).write_text(
        json.dumps(census, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    write_jsonl_zst(w.path / SHARDS_FILE, row_out)
    M.write_resolved_config(w.path, body=body)
    sample = None
    if params.limit is not None:
        sample = {"limit": params.limit, "units_in": sample_in, "units_taken": sample_taken}
    meas: dict[str, Any] = {
        "mix.tokens_total": totals["tokens_kept"],
        "mix.tokens_by_source": {s: v["tokens_kept"] for s, v in by_source.items()},
        "mix.chars_per_token": {
            "total": totals["chars_per_token"],
            "by_source": {s: v["chars_per_token"] for s, v in by_source.items()},
        },
        "mix.count_ledger": {
            **{k: v for k, v in totals.items() if k != "chars_per_token"},
            "by_input": {
                n: {k: v for k, v in e.items() if k not in ("by_source", "chars_per_token")}
                for n, e in by_input.items()
            },
        },
        "mix.sample": sample,
        "mix.extrapolated_full": None,
        "mix.wall_seconds": None,
        "mix.peak_rss_mb": None,
        "mix.count_workers": {"workers": workers, "tasks": len(jobs)},
        "mix.test_knobs": knobs,
    }
    timing: dict[str, float] = {}
    probs_post = postcheck(w.path, out=out, measures=meas, params_raw=body["params"], timing=timing)
    if probs_post:
        raise Fail(
            "postcheck_failed",
            "; ".join(f"[{n}] {m}" for n, m in probs_post[:8]),
            [
                {
                    "item": n,
                    "error": "postcheck_failed",
                    "message": m,
                    "recovery": recovery("postcheck_failed"),
                }
                for n, m in probs_post
            ],
        )
    wall = round(time.monotonic() - t0, 3)
    peak = max(peak_tree, cli._peak_rss_mb())
    meas["mix.wall_seconds"], meas["mix.peak_rss_mb"] = wall, peak
    if sample is not None:
        up = extrap.upstream_basis((x.manifest, x.dir) for x in ctx.inputs)
        ext = extrap.extrapolate(
            sample,
            by="문서",
            wall=wall,
            peak=peak,
            base=base_rss,
            inputs_sample=all(A.is_sample(x.manifest, x.dir) for x in inputs),
            upstream=up[0] if up else None,
            upstream_by=up[1] if up else None,
            fixed_seconds=fixed_a + timing.get("recount_seconds", 0.0),  # ① 앞 고정 + 사후 재셈
            fixed_rss_mb=fixed_rss,
            memory_rule="streaming",
        )
        if (
            ext is not None
        ):  # 메모리는 일꾼 수에 비례(입력 크기가 아님): 표본이 쓴 일꾼 수 → 전체 실행이 쓸 일꾼 수
            full_tasks = sum(len(s) for s in shards)
            wf = resolve_workers(workers_req, full_tasks)
            ext["memory_rule"] = "per_worker"
            ext["peak_rss_mb"] = round(
                max(peak, fixed_rss + (peak - fixed_rss) * wf / max(1, workers)), 1
            )
        meas["mix.extrapolated_full"] = ext
    assert set(meas) == checks.COUNT_MEASURES
    (w.path / M.MEASURES_NAME).write_text(
        json.dumps(meas, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (w.path / M.LOGS_DIR).mkdir(exist_ok=True)
    (w.path / M.LOGS_DIR / "measures_meaning.json").write_text(
        json.dumps(count_meaning(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    M.write_run_context(
        w.path,
        argv=sys.argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths={"output_dir": {"path": str(out.resolve()), "origin": "인자"}},
        re_run=f"pmodel tool {TOOL} {STAGE} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={k: getattr(params, k) for k in CACHE_IGNORE},
    )
    final = w.commit(
        {
            "contract_version": FROZEN_CONTRACT_VERSION,
            "resumed_from": P.resumed_from(part),
            "derivation_key": key,
            "name": name,
            "type": checks.COUNT_OUT_TYPE,
            "provenance_class": "derived",
            "parents": cli.parents_of(params, checks.COUNT),
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": "builtin",
                "engine_versions": cli.engine_versions(),
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": ctx.tokenizer_line,
            "chat_line": None,
            "rights": A.rights_min([x.manifest.get("rights") or {} for x in inputs]),
            "measures": M.MEASURES_NAME,
        }
    )
    post = postcheck(final, out=out)
    if post:
        print(f"{TOOL}: 경고 — commit 뒤 재검사 실패 {post[:3]}", file=sys.stderr)
    if knobs is None:
        K.record(out, key, final)
    if not P.cleanup(out, key):
        print(f"{TOOL}: 경고 — 부분 산출물(_partial)을 지우지 못함(산출물은 완성)", file=sys.stderr)
    return {
        checks.COUNT_ROLE: final.relative_to(out).as_posix(),
        "cached": {checks.COUNT_ROLE: False},
    }


def _input_pos(inputs: list[checks.Input], name: str) -> int:
    return next(i for i, x in enumerate(inputs) if x.name == name)


def count_meaning() -> dict[str, Any]:
    return {
        **MEASURES_MEANING,
        "names": {n: m for n, m in MEASURES_MEANING["names"].items() if n in checks.COUNT_MEASURES},
    }


# ───────────────────────────── postcheck ─────────────────────────────

_INT_KEYS = ("docs_in", "docs_kept", "chars_in", "chars_kept", "tokens_text", "tokens_kept")


def _entry_problems(where: str, e: Any, per_doc: int = 1) -> list[str]:
    """census 한 칸의 꼴·닫힘 — 정수 여섯·dropped_by_reason 닫힌 목록·보존식·파생 값."""
    if not isinstance(e, Mapping):
        return [f"{where}: 객체가 아님"]
    need = {*_INT_KEYS, "chars_per_token", "dropped_by_reason", "excluded_upstream_causes"}
    if not need <= set(e):
        return [f"{where}: 빠진 키 {sorted(need - set(e))}"]
    if any(type(e[k]) is not int or e[k] < 0 for k in _INT_KEYS):
        return [f"{where}: 정수 칸이 음이 아닌 정수가 아님"]
    d = e["dropped_by_reason"]
    if not isinstance(d, Mapping) or set(d) != set(R.CORPUS_DROP_REASONS):
        return [f"{where}: dropped_by_reason 키 ≠ 닫힌 목록 {list(R.CORPUS_DROP_REASONS)}"]
    if any(type(v) is not int or v < 0 for v in d.values()):
        return [f"{where}: dropped_by_reason 값이 음이 아닌 정수가 아님"]
    probs = []
    if e["docs_in"] != e["docs_kept"] + sum(d.values()):
        probs.append(
            f"{where}: docs_in {e['docs_in']} ≠ docs_kept {e['docs_kept']} + Σ dropped {sum(d.values())}"
        )
    if e["tokens_kept"] != e["tokens_text"] + e["docs_kept"] * per_doc:
        probs.append(
            f"{where}: tokens_kept ≠ tokens_text + docs_kept × {per_doc}(문서마다 BOS 접두 {per_doc - 1}개 + EOS 하나)"
        )
    if e["chars_kept"] > e["chars_in"]:
        probs.append(f"{where}: chars_kept {e['chars_kept']} > chars_in {e['chars_in']}")
    if sum(e["excluded_upstream_causes"].values()) != d["excluded_upstream"]:
        probs.append(
            f"{where}: excluded_upstream_causes 의 합 ≠ dropped_by_reason.excluded_upstream"
        )
    want = round(e["chars_kept"] / e["tokens_text"], 4) if e["tokens_text"] else None
    if e["chars_per_token"] != want:
        probs.append(f"{where}: chars_per_token {e['chars_per_token']!r} ≠ {want!r}")
    return probs


def _merge_counts(ds: Any) -> Counter[str]:
    c: Counter[str] = Counter()
    for d in ds:
        c.update(d)
    return c


def _sum_entries(es: list[Mapping[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {k: sum(e[k] for e in es) for k in _INT_KEYS}
    out["dropped_by_reason"] = {
        k: sum(e["dropped_by_reason"][k] for e in es) for k in R.CORPUS_DROP_REASONS
    }
    out["excluded_upstream_causes"] = dict(
        sorted(_merge_counts(e["excluded_upstream_causes"] for e in es).items())
    )
    return out


def _same_sums(where: str, e: Mapping[str, Any], want: Mapping[str, Any]) -> list[str]:
    return [
        f"{where}.{k}: {e.get(k)!r} ≠ 아래 칸들의 합 {want[k]!r}"
        for k in (*_INT_KEYS, "dropped_by_reason", "excluded_upstream_causes")
        if e.get(k) != want[k]
    ]


def _closure_problems(
    census: Mapping[str, Any], rows: list[dict[str, Any]], per_doc: int = 1
) -> list[str]:
    """census.sums_closed — 샤드 줄 → 입력 → 합계, 입력의 원천 칸 → 입력, 원천 → 합계가 모두 닫힘(독립 합산)."""
    probs: list[str] = []
    bi, bs, tot = census["by_input"], census["by_source"], census["totals"]
    for n, e in bi.items():
        probs += _entry_problems(f"by_input.{n}", e, per_doc)
        srcs = e.get("by_source")
        if not isinstance(srcs, Mapping):
            probs.append(f"by_input.{n}.by_source 가 객체가 아님")
            continue
        for s, v in srcs.items():
            probs += _entry_problems(f"by_input.{n}.by_source.{s}", v, per_doc)
        if all(isinstance(v, Mapping) and set(v) >= {*_INT_KEYS} for v in srcs.values()):
            probs += _same_sums(f"by_input.{n}", e, _sum_entries(list(srcs.values())))
        mine = [r for r in rows if r.get("input") == n]
        want = {
            **{k: sum(r[k] for r in mine) for k in _TALLY_INTS},
            "dropped_by_reason": {
                k: sum(r["dropped"][k] for r in mine) for k in R.CORPUS_DROP_REASONS
            },
            "excluded_upstream_causes": dict(
                sorted(_merge_counts(r["causes"] for r in mine).items())
            ),
        }
        want["tokens_kept"] = want["tokens_text"] + want["docs_kept"] * per_doc
        probs += _same_sums(f"by_input.{n} ↔ shards", e, want)
    probs += _entry_problems("totals", tot, per_doc)
    for s, v in bs.items():
        probs += _entry_problems(f"by_source.{s}", v, per_doc)
    if all(isinstance(e, Mapping) and set(e) >= {*_INT_KEYS} for e in bi.values()):
        probs += _same_sums("totals ↔ by_input", tot, _sum_entries(list(bi.values())))
    if all(isinstance(e, Mapping) and set(e) >= {*_INT_KEYS} for e in bs.values()):
        probs += _same_sums("totals ↔ by_source", tot, _sum_entries(list(bs.values())))
    names_src = {s for e in bi.values() for s in (e.get("by_source") or {})}
    if names_src != set(bs):
        probs.append(f"by_source 이름 {sorted(bs)} ≠ 입력별 원천 합집합 {sorted(names_src)}")
    return probs


class _SlowPath:
    """`encode_batch_fast` 를 숨기고 `encode_batch`(오프셋을 따라가는 느린 경로)만 보이는 토크나이저 껍질."""

    def __init__(self, tok: Any) -> None:
        self._t = tok

    def encode_batch(self, texts: list[str], **kw: Any) -> Any:
        return self._t.encode_batch(texts, **kw)


def _recount_shard(tok: Any, i: int, k: int, selected: frozenset[str] | None) -> dict[str, Any]:
    """독립 재셈 한 샤드 — 같은 읽기·거름 길(`shard_row`)에 토큰화만 다른 길(`encode_batch` 느린 경로)을 씀."""
    keep = _W["tok"]
    _W["tok"] = _SlowPath(tok)
    try:
        return shard_row(i, k, selected)
    finally:
        _W["tok"] = keep


def _encode_all(tok: Any, texts: list[str]) -> int:
    """독립 재셈의 토큰 수 — 일꾼이 쓰는 `encode_batch_fast` 가 아닌 `encode_batch`(오프셋을 따라가는 느린 경로)로, 글자 수 상한 조각씩(토크나이저 안 병렬)."""
    n, i = 0, 0
    while i < len(texts):
        j, chars = i, 0
        while j < len(texts) and (j == i or chars < BATCH_CHARS * 2):
            chars += len(texts[j])
            j += 1
        n += sum(len(e.ids) for e in tok.encode_batch(texts[i:j], add_special_tokens=False))
        i = j
    return n


def _recount_problems(
    ctx: checks.Ctx, census: Mapping[str, Any], rows: list[dict[str, Any]], tok: Any
) -> list[str]:
    """mix.count_recount — ① 입력마다 고른 샤드(첫 샤드·해시 순 하나)를 느린 토큰화 길로 다시 세어 샤드 줄과 같음
    ② 작은 입력은 통째로 `checks.dataset_items`(cpt 가 쓰는 입력 단위 길 — 샤드 대역·일꾼·배치와 무관)와 `tok.encode`(문서 하나씩)로 다시 세어 입력 칸과 같음."""
    probs: list[str] = []
    inputs = ctx.of("corpus")
    saved = os.environ.get("TOKENIZERS_PARALLELISM")
    os.environ["TOKENIZERS_PARALLELISM"] = (
        "true"  # 재셈은 부모 한 프로세스라 토크나이저 안 병렬을 씀(일꾼은 이미 끝남)
    )
    try:
        for i, x in enumerate(inputs):
            mine = [r for r in rows if r["input"] == x.name]
            if not mine:
                continue
            hashed = sorted(
                (r["shard"] for r in mine),
                key=lambda s: hashlib.sha256(f"recount:{x.name}:{s}".encode()).hexdigest(),
            )
            pick = {mine[0]["shard"], *hashed[: RECOUNT_SHARDS_PER_INPUT - 1]}
            for r in (r for r in mine if r["shard"] in pick):
                k = int(r["shard"][len("shard_") : -len(".jsonl.zst")])
                got = _recount_shard(
                    tok, i, k, frozenset(r["selected"]) if "selected" in r else None
                )
                for key in (*_TALLY_INTS, "dropped", "causes", "by_source", "events"):
                    if got[key] != r[key]:
                        probs.append(f"{x.name} {r['shard']}: 다시 센 {key} 가 샤드 줄과 다름")
                        break
            if (
                sum(f.stat().st_size for f in shard_files(x.dir, "documents"))
                > FULL_RECOUNT_MAX_BYTES
            ):
                continue
            items, _n_all = checks.dataset_items(x, ctx)
            texts = [t for _i, why, t, _r in items if why is None]
            e = census["by_input"][x.name]
            want = {
                "docs_in": len(items),
                "docs_kept": len(texts),
                "chars_kept": sum(len(t) for t in texts),
                "tokens_text": _encode_all(tok, texts),
            }
            if bad := {k: (e[k], v) for k, v in want.items() if e[k] != v}:
                probs.append(f"{x.name}: 입력 통째 다시 센 값과 다름(칸, 다시 셈) {bad}")
            dropped = Counter(why for _i, why, _t, _r in items if why)
            if any(
                e["dropped_by_reason"][r_] != dropped.get(r_, 0) for r_ in R.CORPUS_DROP_REASONS
            ):
                probs.append(f"{x.name}: dropped_by_reason 이 다시 센 값 {dict(dropped)} 과 다름")
    finally:
        if saved is None:
            os.environ.pop("TOKENIZERS_PARALLELISM", None)
        else:
            os.environ["TOKENIZERS_PARALLELISM"] = saved
    return probs


def postcheck(
    artifact_dir: Path,
    *,
    out: Path | None = None,
    measures: Mapping[str, Any] | None = None,
    params_raw: Mapping[str, Any] | None = None,
    timing: dict[str, float] | None = None,
) -> checks.Problems:
    """token_census 의 checks ∪ requires + 도구 고유(mix.count_recount·no_absolute_paths) + 공통 셋. 통과해야만 manifest 를 씀."""
    d = Path(artifact_dir)
    out = Path(out) if out is not None else d.parents[2]
    probs: checks.Problems = []
    mf = M.read_manifest(d) if (d / M.MANIFEST_NAME).is_file() else None
    try:
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
        rc = M.check_resolved_body(body)
        if body.get("tool") != TOOL or body.get("role") != checks.COUNT_ROLE:
            rc.append(f"본문 tool·role = {body.get('tool')}·{body.get('role')}")
        probs += [("artifact.resolved_config", x) for x in rc]
    except (M.ManifestError, OSError, ValueError, KeyError) as e:
        return [("artifact.resolved_config", f"resolved_config 를 읽지 못함: {e}")]
    raw = dict(params_raw) if params_raw is not None else dict(body.get("params") or {})
    meas = dict(measures) if measures is not None else A.read_measures(d)
    if set(meas) != checks.COUNT_MEASURES:
        probs.append(
            (
                "artifact.measures_present",
                f"measures 키 ≠ count 가 내는 [measures].names: 빠짐 {sorted(checks.COUNT_MEASURES - set(meas))}, 남음 {sorted(set(meas) - checks.COUNT_MEASURES)}",
            )
        )
    if mf is not None:
        probs += [("artifact.files_listed", x) for x in M.verify_dir(d)]
        if any(
            not (isinstance(e, Mapping) and isinstance(e.get("sha256"), str) and e["sha256"])
            for e in mf.get("files") or []
        ) or not mf.get("files"):
            probs.append(("manifest.files_sha256", "manifest files[] 에 sha256 이 빠진 항목"))
        rec = {
            e.get("path"): e.get("sha256") for e in mf.get("files") or [] if isinstance(e, Mapping)
        }
        now = {e["path"]: e["sha256"] for e in M.file_entries(d)}
        if bad := sorted(p_ for p_ in set(rec) | set(now) if rec.get(p_) != now.get(p_)):
            probs.append(
                ("manifest.files_sha256", f"files[] 의 sha256 이 디스크와 다른 파일 {bad[:5]}")
            )
    f: list[checks.Finding] = []
    ctx = checks.load_inputs(raw, out, f, command=checks.COUNT)
    if ctx.params is None or f:
        return [*probs, ("census.layout", f"입력을 다시 읽지 못함: {[x.message for x in f][:3]}")]
    ctx.reg_units = registry_problems(ctx.one("registry").dir)[2]
    have = set(A.content_paths(d))
    want_files = {CENSUS_FILE, SHARDS_FILE, M.RESOLVED_CONFIG_NAME}
    if have != want_files:
        probs.append(
            (
                "census.layout",
                f"파일 집합이 다름: 남음 {sorted(have - want_files)}, 빠짐 {sorted(want_files - have)}",
            )
        )
        return probs
    try:
        census = json.loads((d / CENSUS_FILE).read_text(encoding="utf-8"))
        rows = list(read_jsonl_zst(d / SHARDS_FILE))
    except (OSError, ValueError, zstandard.ZstdError) as e:
        return [*probs, ("census.shape", f"census.json·shards.jsonl.zst 를 읽지 못함: {e}")]
    need = {"format", "tokenizer", "rules", "inputs", "totals", "by_input", "by_source", "events"}
    if not isinstance(census, dict) or not need <= set(census) or census.get("format") != FORMAT:
        return [
            *probs,
            (
                "census.shape",
                f"census.json 의 키·format 이 규약과 다름: {sorted(census) if isinstance(census, dict) else census!r}",
            ),
        ]
    inputs = ctx.of("corpus")
    if [e.get("name") for e in census["inputs"]] != [x.name for x in inputs] or [
        e.get("content_id") for e in census["inputs"]
    ] != [x.manifest["content_id"] for x in inputs]:
        probs.append(("census.shape", "inputs 이름·content_id·순서가 입력 corpus 와 다름"))
    if set(census["by_input"]) != {x.name for x in inputs}:
        probs.append(
            (
                "census.shape",
                f"by_input 이름 {sorted(census['by_input'])} ≠ 입력 {[x.name for x in inputs]}",
            )
        )
        return probs
    # 샤드 줄: 입력마다 샤드 이름 순·중복 없음, 표본 아닌 실행이면 모든 샤드
    for i, x in enumerate(inputs):
        names = [f.name for f in shard_files(x.dir, "documents")]
        mine = [r["shard"] for r in rows if r.get("input") == x.name]
        if mine != sorted(set(mine)) or not set(mine) <= set(names):
            probs.append(
                ("census.shape", f"{x.name}: 샤드 줄이 이름 순·중복 없음·입력 샤드 안이 아님")
            )
        if not census["inputs"][i].get("sampled") and mine != names:
            probs.append(
                ("census.shape", f"{x.name}: 샤드 줄 {len(mine)} ≠ 입력 샤드 {len(names)}")
            )
    if [r.get("input") for r in rows] != sorted(
        (r.get("input") for r in rows), key=lambda n: _input_pos(inputs, n)
    ):
        probs.append(("census.shape", "샤드 줄이 입력 순서대로가 아님"))
    for r in rows:
        if "dropped" not in r or "by_source" not in r or any(k not in r for k in _TALLY_INTS):
            probs.append(("census.shape", f"샤드 줄에 빠진 키: {r.get('input')} {r.get('shard')}"))
            return probs
    ctx.tok_dir = ctx.one("tokenizer").dir / "tokenizer"
    try:  # 접두는 census 가 적은 값이 아니라 입력 tokenizer 에서 다시 얻음(독립 자 — tokens_kept 의 문서당 몫)
        ctx.bos_prefix = checks.bos_prefix_ids(ctx.one("tokenizer").dir)
    except Exception as e:  # noqa: BLE001 — tokenizers 는 Exception 만 던짐
        return [*probs, ("census.tokenizer_line", f"tokenizer 에서 BOS 접두를 얻지 못함: {e}")]
    per_doc = B.extra_per_doc(ctx.bos_prefix)
    probs += [("census.sums_closed", x) for x in _closure_problems(census, rows, per_doc)]
    # 계보·measure 와 맞음
    line = ctx.one("tokenizer").manifest.get("tokenizer_line")
    audit = json.loads(
        (ctx.one("tokenizer").dir / "tokenizer-audit.json").read_text(encoding="utf-8")
    )
    ctx.audit = audit
    ctx.tok_dir = ctx.one("tokenizer").dir / "tokenizer"
    tk = census["tokenizer"]
    if (
        not line
        or tk.get("line") != line
        or (mf is not None and mf.get("tokenizer_line") != line)
        or tk.get("doc_sep_id") != audit.get("doc_sep_id")
    ):
        probs.append(
            (
                "census.tokenizer_line",
                f"census·manifest 의 tokenizer line·doc_sep_id ≠ 입력 tokenizer 의 {line}·{audit.get('doc_sep_id')}",
            )
        )
    if tk.get("bos_prefix_ids", []) != ctx.bos_prefix:  # 칸이 없으면 빈 접두(판 4 이전 산출물)
        probs.append(
            (
                "census.tokenizer_line",
                f"census 의 bos_prefix_ids {tk.get('bos_prefix_ids', '(칸 없음 = 빈 접두)')!r} ≠ 입력 tokenizer 의 접두 {ctx.bos_prefix}",
            )
        )
    tot = census["totals"]
    if meas.get("mix.tokens_total") != tot.get("tokens_kept") or meas.get(
        "mix.tokens_by_source"
    ) != {s: v.get("tokens_kept") for s, v in census["by_source"].items()}:
        probs.append(
            ("census.sums_closed", "mix.tokens_total·mix.tokens_by_source 가 census 합계와 다름")
        )
    led = meas.get("mix.count_ledger")
    if (
        not isinstance(led, Mapping)
        or led.get("docs_in") != tot.get("docs_in")
        or led.get("docs_kept") != tot.get("docs_kept")
    ):
        probs.append(("census.sums_closed", "mix.count_ledger 가 census 합계와 다름"))
    smp = meas.get("mix.sample")
    if ctx.params.limit is not None:
        if (
            not isinstance(smp, Mapping)
            or smp.get("units_taken") != tot.get("docs_in")
            or not (isinstance(smp.get("units_in"), int) and smp["units_in"] >= smp["units_taken"])
        ):
            probs.append(
                (
                    "census.sums_closed",
                    f"mix.sample {smp!r} 이 census 합계 docs_in {tot.get('docs_in')} 와 맞지 않음",
                )
            )
    elif smp is not None:
        probs.append(("census.sums_closed", "limit 이 없는 실행인데 mix.sample 이 null 이 아님"))
    # 독립 재셈
    t_rc = time.monotonic()
    try:
        tok, _was = load_tokenizer(ctx.tok_dir)
        _set_state(ctx, tok, [shard_files(x.dir, "documents") for x in inputs])
        probs += [("mix.count_recount", x) for x in _recount_problems(ctx, census, rows, tok)]
    except (ValueError, OSError, ImportError) as e:
        probs.append(("mix.count_recount", f"다시 세지 못함: {e}"))
    if timing is not None:
        timing["recount_seconds"] = round(time.monotonic() - t_rc, 3)
    roots = [str(out.resolve()), str(Path(__file__).resolve().parents[4])]
    probs += [("mix.count_no_absolute_paths", x) for x in checks._abs_problems(d, roots)]
    return probs
