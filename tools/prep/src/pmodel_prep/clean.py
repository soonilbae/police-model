# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, PLC0415, SIM105 — 모듈 한 글자 별칭·필요한 자리의 늦은 import·사람용 출력
"""`clean` — 원천 하나를 스트리밍으로 정제(docs/tools/prep.md §17.2·§17.11). 입력 샤드를 차례로 읽고 샤드 단위로 흘려 쓴다.

붙잡아 두는 것은 상한이 정해진 것뿐: `regroup` 의 같은 raw 파일 문단 · 보존 목록 크기에 비례하는 id 집합 · 지금 쓰는 샤드의 줄 id.
해설 문서(`cmt:`)는 text 를 다 쓴 뒤 qa 를 흘려 씀(id 순을 지킴). 만든 문서(발췌 `#grp`·해설)도 id 순 자리에 든다.
재개: 샤드마다 receipt(`_partial/<key>/clean/`) — 끝난 샤드는 건너뛰고(입력 줄만 지나감) 이어서 씀.
"""

from __future__ import annotations

import bisect
import copy
import heapq
import json
import os
import re
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import docclean as DC
from . import hygiene as H
from . import partial as P
from . import regmod as R
from . import srules as SR
from . import textrules as T
from .shards import ShardWriter, iter_jsonl_lines, iter_shards, shard_paths
from .surrogate import Surrogator
from .tables import TableSet

UNIT_FIELDS = {
    "law_main": "법령키", "law_addenda": "법령키", "law_annex": "법령키",
    "precedent": "판례정보일련번호",
    "admrul_main": "행정규칙일련번호", "admrul_addenda": "행정규칙일련번호", "admrul_annex": "행정규칙일련번호",
}  # fmt: skip
SAMPLE_PREFIX = "sample:"
REGROUP_KEY_PREFIX = (
    "regroup:"  # 부분집합 단위 열쇠 — 묶음 열쇠가 문서 id·사건 번호 열쇠와 겹치지 않게
)
GATE_LEFT_MAX = 1000


class InputFailError(Exception):
    """입력이 계약과 어긋남(예: 같은 raw 파일 문단이 이어지지 않음) — 실행 중 발견되는 `input_invalid`."""


@dataclass
class Entry:
    """출력 문서 하나를 만들 재료 — 작업자 프로세스로 보낼 수 있게 함수가 아니라 자료(`rec`)로 둔다."""

    out_id: str
    rec: dict[str, Any]
    kind: str = "doc"  # doc | regroup | commentary
    regrouped: bool = False
    qa_ref: str | None = None

    def produce(self, run: DC.Run) -> DC.DocOut:
        if self.kind == "doc":
            return DC.process(self.rec, run, regrouped=self.regrouped)
        return DC.process(self.rec, run, created=self.kind, qa_ref=self.qa_ref)


# ───────────────────────────── 표본 단위 ─────────────────────────────


def unit_key(rec: dict[str, Any]) -> tuple[str, bool]:
    """(표본 단위 열쇠, 열쇠가 원천 필드에서 왔나) — 표에 없는 doc_kind·빈 값은 문서 id 가 단위."""
    meta = rec.get("metadata") or {}
    f = UNIT_FIELDS.get(str(meta.get("doc_kind")))
    v = (meta.get("src") or {}).get(f) if f else None
    return (str(v), True) if v not in (None, "") else (str(rec["id"]), False)


def sample_rank(key: str) -> str:
    import hashlib

    return hashlib.sha256((SAMPLE_PREFIX + key).encode("utf-8")).hexdigest()


@dataclass
class SamplePlan:
    limit: int
    taken: set[str]
    units_in_docs: int = 0
    select_units_in: int = 0
    registry_units_added: int = 0
    qa_taken: set[str] = field(default_factory=set)
    risk_ids: set[str] = field(default_factory=set)
    risk_summary: dict[str, Any] = field(default_factory=dict)


def plan_sample(
    docs: Iterator[dict[str, Any]], limit: int, registry_doc_ids: set[str] | None, *, kind: str
) -> SamplePlan:
    """입력을 한 번 흘려 표본 단위를 고른다: 단위 열쇠 해시 순 앞 limit ∪ (registry 가 표본이면) 그 문서가 속한 단위. 메모리 = limit + 묶음 열쇠."""
    heap: list[tuple[int, str]] = []  # (-rank, key) 최대 힙 — 가장 큰 해시를 버림
    grouped: set[str] = set()
    reg_units: dict[str, str] = {}
    plan = SamplePlan(limit, set())
    for rec in docs:
        plan.units_in_docs += 1
        key, from_field = unit_key(rec) if kind == "text" else (rec["id"], False)
        if registry_doc_ids is not None and rec["id"] in registry_doc_ids:
            reg_units[rec["id"]] = key
        if from_field:
            if key in grouped:
                continue
            grouped.add(key)
        plan.select_units_in += 1
        item = (-int(sample_rank(key), 16), key)
        if len(heap) < limit:
            heapq.heappush(heap, item)
        elif item > heap[0]:
            heapq.heapreplace(heap, item)
    plan.taken = {k for _r, k in heap}
    if registry_doc_ids is not None:
        for did in sorted(reg_units):
            if reg_units[did] not in plan.taken:
                plan.taken.add(reg_units[did])
                plan.registry_units_added += 1
    return plan


def plan_qa_sample(ids: Iterator[str], limit: int) -> set[str]:
    heap: list[tuple[int, str]] = []
    for i in ids:
        item = (-int(sample_rank(i), 16), i)
        if len(heap) < limit:
            heapq.heappush(heap, item)
        elif item > heap[0]:
            heapq.heapreplace(heap, item)
    return {k for _r, k in heap}


# ───────────────────────────── 부분집합(큰 일반 원천 전체 실행) ─────────────────────────────


@dataclass
class SubsetPlan:
    """`subset_keep_rate` — 단위 열쇠 해시 순위가 비율 아래인 단위만 정제(표본과 같은 해시·같은 단위 열쇠).

    묶음 단위(법령키·사건 일련번호 …)는 통째로 남기거나 통째로 건너뜀. 보존 목록(registry)이 가리키는 문서가 든 단위는 비율과 무관하게
    남김(`forced`) — 보존 표시·중복 대표 제외(cross)가 그 문서를 보므로. 순위 비교는 정수·정확한 분수 곱이라 부동소수 오차가 없음."""

    keep_rate: float
    threshold: int
    forced: set[str] = field(default_factory=set)
    forced_extra: int = 0  # 비율로는 빠졌으나 보존 문서가 있어 남긴 단위 수
    kind: str = "text"  # text | md — md 는 문서 id 가 단위
    regroup: Any = None  # 원천 규칙의 regroup(RegroupRule) — 있으면 묶음(책) 열쇠가 단위

    def key_of(self, rec: dict[str, Any]) -> tuple[str, bool]:
        """(부분집합 단위 열쇠, 묶음 열쇠인가). 표본 단위 열쇠(`unit_key`)와 같되, 재묶음 원천의 재묶음 대상 문서는 묶음 열쇠
        (`regroup.key` 값 묶음을 정규 직렬화) — 한 묶음(책)이 통째로 남거나 건너뜀. 재묶음 부분집합(`regroup.subset`)이 아닌 문서·묶음 칸이
        모두 빈 문서는 자기 단위 열쇠."""
        if self.kind != "text":
            return rec["id"], False
        rg = self.regroup
        if rg is not None:
            meta = rec.get("metadata") or {}
            if (SR.get_path(meta, "src.subset") or meta.get("subset")) == rg.subset:
                vals = [SR.get_path(meta, k) for k in rg.key]
                if any(v is not None for v in vals):
                    return REGROUP_KEY_PREFIX + json.dumps(
                        vals, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                    ), True
        return unit_key(rec)

    def keep(self, key: str) -> bool:
        return key in self.forced or int(sample_rank(key), 16) < self.threshold


def subset_threshold(keep_rate: float) -> int:
    from fractions import Fraction

    bits = 4 * len(sample_rank(""))
    return int(Fraction(keep_rate) * (1 << bits))


def plan_subset(
    docs: Iterator[dict[str, Any]],
    keep_rate: float,
    marked_doc_ids: set[str],
    *,
    kind: str,
    regroup: Any = None,
) -> SubsetPlan:
    """부분집합 계획. 보존 표시 문서가 없거나 비율 1.0 이면 입력을 읽지 않음. 있으면 한 번 흘려 그 문서의 단위 열쇠만 모음(목록 크기에 비례)."""
    plan = SubsetPlan(keep_rate, subset_threshold(keep_rate), kind=kind, regroup=regroup)
    if not marked_doc_ids or keep_rate >= 1.0:
        return plan
    for rec in docs:
        if rec["id"] in marked_doc_ids:
            plan.forced.add(plan.key_of(rec)[0])
    plan.forced_extra = sum(1 for k in plan.forced if int(sample_rank(k), 16) >= plan.threshold)
    return plan


def subset_filter(
    docs: Iterator[dict[str, Any]], subset: SubsetPlan | None
) -> Iterator[dict[str, Any]]:
    """표본 계획이 부분집합 안에서만 고르도록 입력을 걸러 줌(subset 이 없으면 그대로)."""
    if subset is None:
        yield from docs
        return
    for rec in docs:
        if subset.keep(subset.key_of(rec)[0]):
            yield rec


# ───────────────────────────── 입력 흘려 읽기 ─────────────────────────────


def iter_docs(d: Path) -> Iterator[dict[str, Any]]:
    yield from iter_shards(d / "documents")


def iter_qa(dirs: list[Path]) -> Iterator[dict[str, Any]]:
    for d in dirs:
        yield from iter_shards(d / "records")


# ───────────────────────────── 재묶음(regroup) ─────────────────────────────


def _order_no(v: Any) -> int | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, str):
        m = re.search(r"(\d+)$", v)
        return int(m.group(1)) if m else None
    return None


def regroup_stream(
    docs: Iterator[dict[str, Any]], rule: Any, st: Counter[str]
) -> Iterator[tuple[str, dict[str, Any], bool]]:
    """('doc', rec, regrouped) · ('excerpt', rec, False) 를 id 순으로. 같은 raw 파일 문단이 이어지지 않으면 InputFailError."""
    done_raw: set[Any] = set()
    cur_raw: Any = None
    buf: list[dict[str, Any]] = []
    buf_key: tuple[Any, ...] | None = None
    prev_no = 0

    def flush() -> Iterator[tuple[str, dict[str, Any], bool]]:
        nonlocal buf, buf_key
        group, buf, buf_key = buf, [], None
        st["buffer_max"] = max(st["buffer_max"], len(group))
        if len(group) >= rule.min_run:
            ids = [g["id"] for g in group]
            first = group[0]
            meta = copy.deepcopy(first["metadata"])
            meta["grouped_from"] = ids
            ex = {
                "id": first["id"] + "#grp",
                "text": "\n\n".join(g["text"] for g in group),
                "source": first["source"],
                "metadata": meta,
            }
            st["regroup_excerpt_docs"] += 1
            st["regroup_paragraphs.grouped"] += len(group)
            out: list[tuple[str, dict[str, Any], bool]] = [("doc", g, True) for g in group]
            out.append(("excerpt", ex, False))
            out.sort(key=lambda t: t[1]["id"])
            yield from out
        else:
            st["regroup_paragraphs.singles"] += len(group)
            for g in group:
                yield ("doc", g, False)

    for rec in docs:
        meta = rec["metadata"]
        sub = SR.get_path(meta, "src.subset") or meta.get("subset")
        no = _order_no(SR.get_path(meta, rule.order))
        tri = (meta.get("triage") or {}).get("exclude_reason")
        key = None
        if sub == rule.subset and no is not None and not tri:
            key = tuple(SR.get_path(meta, k) for k in rule.key)
        if key is None:
            yield from flush()
            yield ("doc", rec, False)
            continue
        raw = key[0]
        if raw != cur_raw:
            if raw in done_raw:
                raise InputFailError(
                    f"같은 raw 파일 {raw!r} 의 문단이 id 순으로 이어지지 않음(다른 raw 파일 문단이 사이에 끼어 있음)"
                )
            if cur_raw is not None:
                done_raw.add(cur_raw)
            cur_raw = raw
        if buf and key == buf_key and no == prev_no + 1:
            buf.append(rec)
        else:
            yield from flush()
            buf, buf_key = [rec], key
        prev_no = no
    yield from flush()


# ───────────────────────────── 만든 문서 계획 ─────────────────────────────


def build_run(
    params: Any,
    ts: TableSet,
    source: str,
    kind: str,
    marks: R.Marks,
    *,
    md_origin: str,
    digits: dict[str, list[dict[str, Any]]] | None,
    overlap: dict[str, list[tuple[int, int]]],
) -> DC.Run:
    rule = params.source_rule
    dictionary = None
    if params.page_join is not None:
        from .pagejoin import load_dictionary

        dictionary = load_dictionary(
            params.page_join.dictionary, Path(__file__).resolve().parents[4]
        )
    hy = params.hygiene
    sur = Surrogator(hy.mask_surrogate, ts, source, rule.mask_style)
    cx = H.Ctx(
        hy=hy,
        ts=ts,
        rule=rule,
        source=source,
        surrogator=sur,
        pii_mask=list(params.pii_mask or []),
        pii_keep=list(params.pii_keep or []),
        pua_family=list(rule.pua_family or []),
        restore_jamo=bool(rule.restore_jamo),
        math=rule.math == "latex",
        form_field=frozenset(rule.form_field_tags or []),
        mask_tags=bool(rule.mask_tags),
    )
    return DC.Run(
        params=params,
        cx=cx,
        source=source,
        kind=kind,
        marks=marks,
        digits=digits,
        overlap=overlap,
        ccl=frozenset(params.ccl_train_allowed) if params.ccl_train_allowed is not None else None,
        train_exclude=frozenset(params.train_exclude_docs or []),
        exclude_docs={x.id: x.reason for x in (rule.exclude_docs or [])},
        annex_keep=frozenset(params.annex_train_keep or []),
        book=rule.book is not None,
        md_origin=md_origin,
        near_empty_exclude=params.near_empty_docs == "exclude_from_train",
        ad_on=bool(rule.ad),
        ad_keywords=ts.ad_keywords,
        join_dictionary=dictionary,
    )


def plan_entries(
    run: DC.Run,
    docs_dir: Path,
    qa_dirs: list[Path],
    sample: SamplePlan | None,
    st: Counter[str],
    *,
    subset: SubsetPlan | None = None,
) -> Iterator[Entry]:
    """출력 문서(id 순)를 하나씩 — 입력 문서 + 만든 문서. 처리는 `produce()` 가 함.

    subset 이 있으면 부분집합 밖 단위의 문서는 처리에 들어가지 않고(장부 `in` 에 안 셈) `subset.*` 셈만 남김."""
    rule = run.cx.rule

    def taken(rec: dict[str, Any]) -> bool:
        if sample is None:
            return True
        key = unit_key(rec)[0] if run.kind == "text" else rec["id"]
        return key in sample.taken or rec["id"] in sample.risk_ids

    def counted() -> Iterator[dict[str, Any]]:
        # 묶음 열쇠만(법령·판례·재묶음 책 …) — 일반 원천은 문서가 곧 단위라 비어 있음
        seen_grouped: set[str] = set()
        if subset is not None:
            st["subset.registry_units_forced"] = subset.forced_extra
        for r in iter_docs(docs_dir):
            if subset is not None:
                key, from_field = subset.key_of(r)
                first = True
                if from_field:
                    first = key not in seen_grouped
                    seen_grouped.add(key)
                kept = subset.keep(key)
                st["subset.docs_seen"] += 1
                st["subset.units_seen"] += first
                if not kept:
                    continue
                st["subset.docs_kept"] += 1
                st["subset.units_kept"] += first
            if taken(r):
                st["in_docs"] += 1
                yield r

    docs = counted()
    if run.kind == "text" and rule.regroup is not None:
        for what, rec, flag in regroup_stream(docs, rule.regroup, st):
            if what == "excerpt":
                st["created_regroup"] += 1
                yield Entry(rec["id"], rec, "regroup")
            else:
                yield Entry(rec["id"], rec, "doc", regrouped=flag)
    else:
        for rec in docs:
            yield Entry(rec["id"], rec)
    if rule.commentary_from_qa is not None and qa_dirs:
        fld = rule.commentary_from_qa.field
        for qr in iter_qa(qa_dirs):
            if sample is not None and qr["id"] not in sample.qa_taken:
                continue
            txt = SR.get_path(qr.get("metadata") or {}, fld)
            if not isinstance(txt, str) or not txt.strip():
                continue
            cid = R.commentary_id(qr["id"])
            st["created_commentary"] += 1
            rec = {
                "id": cid,
                "text": SR.join_commentary(txt),
                "source": run.source,
                "metadata": {"origin_method": (qr.get("metadata") or {}).get("origin_method")},
            }
            yield Entry(cid, rec, "commentary", qa_ref=qr["id"])


# ───────────────────────────── 샤드 흘려 쓰기 ─────────────────────────────


@dataclass
class ShardResult:
    idx: int
    entries: int
    docs: int
    first_id: str | None
    last_id: str | None
    ids: list[str]
    tot: dict[str, int]
    attr_names: list[str]
    gate_left: list[list[Any]]
    dropped: list[
        list[Any]
    ]  # [[문서 id, 사유, 입력 사유 | None], …] — logs/dropped_docs.jsonl 의 재료
    files: list[str]


def _write_shard(
    part_dir: Path,
    idx: int,
    batch: list[Entry],
    run: DC.Run,
) -> ShardResult:
    """한 샤드(여러 항목)를 처리해 documents·attributes·removed 파일을 `_partial` 에 쓰고 결과를 돌려줌."""
    fname = f"shard_{idx:06d}.jsonl.zst"
    doc_w = ShardWriter(part_dir / "documents" / fname)
    side: dict[str, ShardWriter] = {}
    ids: list[str] = []
    tot: Counter[str] = Counter()
    gate_left: list[list[Any]] = []
    dropped: list[list[Any]] = []
    removed_rows: list[dict[str, Any]] = []
    try:
        for e in batch:
            out = e.produce(run)
            if out.dropped:
                dropped.append([e.out_id, out.dropped, out.input_reason])
                tot[f"dropped.{out.dropped}"] += 1
                continue
            rec = out.rec
            doc_w.write(rec)
            ids.append(rec["id"])
            for k, v in out.st.items():
                tot[k] += v
            for cls, what, pos in out.gate.left:
                if len(gate_left) < GATE_LEFT_MAX:
                    gate_left.append([rec["id"], cls, what, pos])
            for name in out.attrs:
                if name not in side:
                    w = ShardWriter(part_dir / "attributes" / f"pmodel__prep__{name}" / fname)
                    for pid in ids[:-1]:
                        w.write({"id": pid, "attributes": {}})
                    side[name] = w
            for name, w in side.items():
                spans = out.attrs.get(name)
                w.write(
                    {
                        "id": rec["id"],
                        "attributes": {f"pmodel__prep__{name}": sorted(spans)} if spans else {},
                    }
                )
            if out.removed:
                removed_rows.append(
                    {
                        "id": rec["id"],
                        "removed": out.removed,
                        **({"codes": out.codes} if out.codes else {}),
                    }
                )
        n_docs = doc_w.close()
        for w in side.values():
            w.close()
    except BaseException:
        doc_w.abort()
        for w in side.values():
            w.abort()
        raise
    rem_name = f"removed_{idx:06d}.jsonl"
    (part_dir / rem_name).write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in removed_rows),
        encoding="utf-8",
    )
    files = (
        [f"documents/{fname}"]
        + [f"attributes/pmodel__prep__{n}/{fname}" for n in sorted(side)]
        + [rem_name]
    )
    return ShardResult(
        idx=idx,
        entries=len(batch),
        docs=n_docs,
        first_id=batch[0].out_id if batch else None,
        last_id=batch[-1].out_id if batch else None,
        ids=ids,
        tot=dict(tot),
        attr_names=sorted(side),
        gate_left=gate_left,
        dropped=dropped,
        files=files,
    )


_RUN: DC.Run | None = (
    None  # 작업자 프로세스가 fork 로 물려받는 정제 맥락(표·설정이 커서 보내지 않음)
)


def _die_with_parent() -> None:
    """작업자는 부모가 죽으면 같이 죽는다(PR_SET_PDEATHSIG) — 부모가 일부러 죽은 뒤 고아가 파이프를 쥐고 남지 않게."""
    import ctypes
    import signal

    try:
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, int(signal.SIGKILL))
    except OSError:  # pragma: no cover — 리눅스가 아니면 건너뜀
        pass


def _kill_pool(pool: Any) -> None:
    for proc in list(getattr(pool, "_processes", {}).values()):
        try:
            proc.kill()
        except Exception:  # noqa: BLE001, S110 — 이미 끝난 프로세스
            pass


def _work(args: tuple[str, int, list[Entry]]) -> ShardResult:
    pd, idx, batch = args
    assert _RUN is not None
    return _write_shard(Path(pd), idx, batch, _RUN)


def _body(res: ShardResult) -> dict[str, Any]:
    return {
        "idx": res.idx, "entries": res.entries, "docs": res.docs, "first_id": res.first_id, "last_id": res.last_id,
        "ids": res.ids, "tot": res.tot, "attr_names": res.attr_names, "gate_left": res.gate_left, "dropped": res.dropped,
    }  # fmt: skip


def stream_shards(
    entries: Iterator[Entry],
    part: P.Partial,
    key: str,
    shard_docs: int,
    run: DC.Run,
    *,
    workers: int = 0,
    crash_after: int,
    on_crash: Callable[[], None],
) -> list[dict[str, Any]]:
    """항목을 shard_docs 개씩 끊어 처리 — 끝난 샤드는 receipt 로 건너뜀. 샤드별 receipt body 목록을 돌려줌.

    workers ≥ 2 면 샤드 단위로 작업자 프로세스에 나눠 줌(진행 중인 샤드는 작업자 수만큼만 — 입력을 한꺼번에 들지 않음). 샤드 경계·문서 줄은 작업자 수와 무관."""
    global _RUN
    results: list[dict[str, Any] | None] = []
    written = 0
    pool: Any = None
    pending: list[tuple[int, Any, list[Entry]]] = []  # (샤드 번호, future, 배치)
    _RUN = run

    def finish_result(idx: int, res: ShardResult, batch: list[Entry]) -> None:
        nonlocal written
        rname = f"shard_{idx:06d}"
        sig = f"{key}\n{idx}"
        part.complete(rname, sig, _body(res), res.files)
        results[idx] = _body(res) | {"files": res.files}
        written += 1
        if crash_after and written >= crash_after:
            if pool is not None:
                _kill_pool(pool)
            on_crash()
        del batch

    def drain(limit: int) -> None:
        while len(pending) > limit:
            idx, fut, batch = pending.pop(0)
            finish_result(idx, fut.result(), batch)

    def submit(idx: int, batch: list[Entry]) -> None:
        nonlocal pool
        rname = f"shard_{idx:06d}"
        sig = f"{key}\n{idx}"
        results.append(None)
        r = part.done(
            rname,
            sig,
            verify=lambda rr: (
                rr.get("first_id") == batch[0].out_id
                and rr.get("last_id") == batch[-1].out_id
                and rr.get("entries") == len(batch)
            ),
        )
        if r is not None:
            results[idx] = {
                k: r[k]
                for k in r
                if k not in ("status", "sig", "claim_owner", "started_at", "finished_at")
            }
            return
        part.claim(rname, sig)
        if (
            pool is None and workers >= 2 and idx >= 1
        ):  # 샤드가 둘 이상일 때만 작업자 풀을 띄움(작은 입력은 한 프로세스)
            import multiprocessing as mp
            from concurrent.futures import ProcessPoolExecutor

            pool = ProcessPoolExecutor(
                max_workers=workers, mp_context=mp.get_context("fork"), initializer=_die_with_parent
            )
        if pool is None:
            finish_result(idx, _write_shard(part.dir, idx, batch, run), batch)
        else:
            drain(workers - 1)
            pending.append((idx, pool.submit(_work, (str(part.dir), idx, batch)), batch))

    try:
        idx = 0
        buf: list[Entry] = []
        for e in entries:
            buf.append(e)
            if len(buf) >= shard_docs:
                submit(idx, buf)
                idx += 1
                buf = []
        if buf:
            submit(idx, buf)
        drain(0)
    finally:
        if pool is not None:
            pool.shutdown(wait=True, cancel_futures=True)
    return [r for r in results if r is not None]


DROPPED_DOCS_NAME = "logs/dropped_docs.jsonl"


def dropped_rows(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """샤드 결과 → 내보내지 않은 빈 본문 문서의 줄 `{id, reason, input_reason}`(id 순)."""
    rows = [
        {"id": x[0], "reason": x[1], "input_reason": x[2]}
        for r in results
        for x in (r.get("dropped") or [])
    ]
    rows.sort(key=lambda r: r["id"])
    return rows


def dropped_text(rows: list[dict[str, Any]]) -> str:
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)


def write_dropped_docs(art_dir: Path, results: list[dict[str, Any]]) -> None:
    """`logs/dropped_docs.jsonl` — 언제나 쓴다(내보내지 않은 문서가 없으면 빈 파일). 산출 정체성 밖(logs/)."""
    f = art_dir / DROPPED_DOCS_NAME
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(dropped_text(dropped_rows(results)), encoding="utf-8")


def gate_left_lines(rows: list[list[Any]]) -> list[dict[str, Any]]:
    per: Counter[str] = Counter()
    out = []
    for did, cls, what, pos in rows:
        if per[cls] >= GATE_LEFT_MAX:
            continue
        per[cls] += 1
        out.append({"id": did, "class": cls, "what": what, "pos": pos})
    return out


def merge_counters(parts: list[dict[str, int]]) -> Counter[str]:
    c: Counter[str] = Counter()
    for p in parts:
        c.update(p)
    return c


def _unused() -> None:  # pragma: no cover
    _ = (bisect, os, shard_paths, iter_jsonl_lines, T)


# ───────────────────────────── 준비(실행과 postcheck 가 같이 씀) ─────────────────────────────


@dataclass
class Prepared:
    run: DC.Run
    body_dir: Path
    qa_dirs: list[Path]
    sample: SamplePlan | None
    sample_seconds: float = 0.0
    subset: SubsetPlan | None = None


def load_digits(d: Path) -> dict[str, list[dict[str, Any]]]:
    """page_digits_jsonl → 문서 id → pages(문서 수에 비례 — 변환 원천은 수천 문서)."""
    return {r["id"]: r["pages"] for r in iter_shards(d / "documents")}


def prepare(ctx: Any) -> Prepared:
    """precheck 가 모은 ctx → Run·표본 계획. 실행과 postcheck 가 같은 함수로 같은 계획을 세움."""
    import time

    p = ctx.params
    digits = (
        load_digits(ctx.digits_in.dir) if ctx.digits_in is not None and ctx.kind == "md" else None
    )
    run = build_run(
        p,
        ctx.ts,
        ctx.source,
        ctx.kind,
        ctx.marks or R.Marks(),
        md_origin=ctx.md_origin,
        digits=digits,
        overlap=ctx.overlap,
    )
    qa_dirs = [ctx.qa_in.dir] if ctx.qa_in is not None else []
    if ctx.marks is not None and qa_dirs:
        R.add_record_refs(ctx.marks, qa_dirs)
    subset = None
    if p.subset_keep_rate is not None:
        marked = set(ctx.marks.doc) if ctx.marks is not None else set()
        subset = plan_subset(
            iter_docs(ctx.body_in.dir),
            p.subset_keep_rate,
            marked,
            kind=ctx.kind,
            regroup=run.cx.rule.regroup,
        )
    sample = None
    secs = 0.0
    if p.limit is not None:
        t0 = time.monotonic()
        reg_ids = {u["doc_id"] for u in ctx.reg_units} if ctx.reg_is_sample else None
        sample = plan_sample(
            subset_filter(iter_docs(ctx.body_in.dir), subset),
            p.limit,
            reg_ids,
            kind=ctx.kind,
        )
        if p.sample_risk is not None:
            from .risk_sample import RiskSampler

            chooser = RiskSampler(p.sample_risk, ctx.source, sample.taken)
            for rec in subset_filter(iter_docs(ctx.body_in.dir), subset):
                key = unit_key(rec)[0] if ctx.kind == "text" else rec["id"]
                chooser.feed(rec, key, ctx.kind)
            try:
                sample.risk_ids, sample.risk_summary = chooser.finish(sample.taken)
            except ValueError as ex:
                raise InputFailError(str(ex)) from ex
        if run.cx.rule.commentary_from_qa is not None and qa_dirs:
            sample.qa_taken = plan_qa_sample((r["id"] for r in iter_qa(qa_dirs)), p.limit)
        secs = time.monotonic() - t0
    return Prepared(run, ctx.body_in.dir, qa_dirs, sample, secs, subset)
