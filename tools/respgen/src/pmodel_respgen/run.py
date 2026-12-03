# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, N803 — 모듈 한 글자 별칭(F·M·K·R·I·T·KX), Loaded 를 L 로
"""명령 `rewrite` — 입력 샤드마다 생성(부분 산출을 샤드 단위로 디스크에) → 채택 → 산출 둘(records·report) commit.

순서(§6·§7): 기록은 입력 샤드 순·id 순. 대상 기록은 샤드 안에서 id 순으로 batch 개씩 엔진에 넣는다(배치 구성 고정).
샤드 k 의 생성 결과는 `<output>/_partial/<key hex>/rewrite/gen_{k:06d}.jsonl.zst` 에 원자적으로 쓰고, 다시 돌리면 다 쓴 샤드는
건너뛴다(v1 16.6 GPU-h 사고 — 중간 산출을 메모리에만 두지 않음). 두 산출을 commit 한 뒤에 부분 산출을 지운다.
"""

from __future__ import annotations

import json
import shutil
import statistics
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from . import REWRITE_CONTRACT_VERSION as CONTRACT_VERSION
from . import TOOL, TOOL_VERSION
from . import _frame as F
from . import consts as K
from . import inputs as I
from . import rewrite as R
from . import typechecks as T
from ._vendor import keyindex as KX
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, RespgenParams

ROLE_RECORDS, ROLE_REPORT = "rewritten", "report"
TYPE_RECORDS, TYPE_REPORT = "sft_rewritten_jsonl", "respgen_report"
MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
PARTIAL_STAGE = "rewrite"
KEEP = "\x00keep"  # 작업 목록 표지 — rw-keep-1 과제(근거 글 자리에 둠, 프롬프트를 짓지 않음)


def _gold_measure(gold_kinds: Mapping[str, Counter[str]]) -> dict[str, Any]:
    """respgen.gold_unverifiable — 갈래별(unparsed · partial_items · other)·과제별. 0 은 「재어 보니 0」."""
    by_kind = {k: sum(c[k] for c in gold_kinds.values()) for k in R.GOLD_KINDS}
    return {
        "total": sum(by_kind.values()),
        "by_kind": by_kind,
        "by_task": {
            t: {k: c[k] for k in R.GOLD_KINDS}
            for t, c in sorted(gold_kinds.items())
            if sum(c.values())
        },
        "rule": K.GOLD_ITEMS_ID,
    }


# ───────────────────────────── 정체 ─────────────────────────────


def body_for(
    role: str, p: RespgenParams, parents_in_run: Mapping[str, str] | None = None
) -> dict[str, Any]:
    params = p.model_dump(mode="json")
    if p.evidence is None:
        params.pop("evidence")
    # 계약 상수 판(§7 「정체」)은 소스 digest 로 키에 듦(상수는 consts.py) — params 에 넣지 않음(resolved_config 로 다시 돌릴 수 있게)
    b = F.resolved_body(role=role, command="rewrite", params=params, cache_ignore=CACHE_IGNORE)
    b["parents_in_run"] = dict(parents_in_run or {})
    return b


def engine_name(p: RespgenParams) -> str:
    return p.engine


def derivation_key(body: Mapping[str, Any], parents: list[dict[str, str]], p: RespgenParams) -> str:
    return M.derivation_key(
        parents=parents,
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=engine_name(p),
        engine_versions=I.engine_versions(p),
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([F.SRC_DIR], F.ROOT),
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=p.seed,
    )


def parents_of(L: I.Loaded) -> list[dict[str, str]]:
    """부모 = records·model(§4 — verifier·evidence 는 제어 입력, 부모 아님)."""
    return [
        {"role": "records", "content_id": L.records.content_id},
        {"role": "model", "content_id": L.model.content_id},
    ]


# ───────────────────────────── 엔진 ─────────────────────────────


def make_engine(L: I.Loaded) -> Any:
    p = L.p
    if p.engine == "fake":
        from .engines.fake import FakeEngine  # noqa: PLC0415

        return FakeEngine(batch=p.batch, seed=p.seed)
    from .engines import vllm as EV  # noqa: PLC0415

    mode = EV.network_mode()
    if mode is None:  # pragma: no cover — 시작 전 검사 env.engine_offline 이 먼저 막음
        raise F.Fail(
            "engine_network_open",
            "루프백만 있는 네트워크 이름공간을 만들 수 없습니다",
            "env.engine_offline",
        )
    return EV.VllmEngine(
        model_dir=L.model.dir / "model",
        tokenizer_dir=L.model.dir / "tokenizer",
        declaration=L.ckpt.get("declaration") or {},
        batch=p.batch,
        seed=p.seed,
        mode=mode,
    )


class LazyEngine:
    """처음 생성이 필요할 때만 엔진을 띄움(다 쓴 부분 산출만으로 끝나는 재개는 모델을 올리지 않음)."""

    def __init__(self, factory: Callable[[], Any]) -> None:
        self._factory, self._e = factory, None

    def get(self) -> Any:
        if self._e is None:
            self._e = self._factory()
        return self._e

    @property
    def started(self) -> bool:
        return self._e is not None

    def close(self) -> None:
        if self._e is not None:
            self._e.close()


# ───────────────────────────── 실행 ─────────────────────────────


def _pctl(xs: list[int]) -> dict[str, int | None]:
    if not xs:
        return {"p50": None, "p90": None, "max": None}
    s = sorted(xs)
    return {
        "p50": s[(len(s) - 1) // 2],
        "p90": s[min(len(s) - 1, int(0.9 * (len(s) - 1) + 0.5))],
        "max": s[-1],
    }


def _empty_counts() -> dict[str, Any]:
    return {
        "in": 0,
        "in_scope": 0,
        "rewritten": 0,
        "passed_through": 0,
        "dropped": dict.fromkeys(K.DROP_REASONS, 0),
    }


@contextmanager
def frozen_contract(v: int) -> Iterator[None]:
    """실행 틀(_frame — 공유 사본, 고치지 않음)이 모듈 이름으로 읽는 계약 판을 이 명령 동안만 v 로(trainset frozen.py 와 같은 장치).
    rewrite 는 판 3 이 들어온 뒤에도 본문·manifest·도구 키에 판 2 를 적는다(출력 규칙 불변 — [compat] 증거)."""
    old = F.CONTRACT_VERSION
    F.CONTRACT_VERSION = v
    try:
        yield
    finally:
        F.CONTRACT_VERSION = old


def run_rewrite(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    with frozen_contract(CONTRACT_VERSION):
        return _run_rewrite(raw=raw, out=out, bundle=bundle, argv=argv, t0=t0)


def _run_rewrite(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    p = RespgenParams.model_validate(raw)
    L, found = I.load(p, out)
    if L is None:  # pragma: no cover — precheck 가 먼저 막음
        raise F.Fail(found[0].error, found[0].message, findings=found)
    names = {ROLE_RECORDS: None, ROLE_REPORT: None, **(bundle.get("outputs") or {})}
    src = None
    parents = parents_of(L)
    body_rec = body_for(ROLE_RECORDS, p)
    key_rec = derivation_key(body_rec, parents, p)
    t_read = time.monotonic()
    ids = I.selected_ids(L.records, p.limit, p.seed, L.records_is_sample)
    # 원천 이름 → 산출 이름(레시피 outputs 가 없을 때)
    for _, r in I.iter_records(L.records):
        src = str(r["meta"]["source"])
        break
    base = (src or "empty").replace("_", "-")
    name_rec = str(names.get(ROLE_RECORDS) or f"{base}-rewritten")
    name_rep = str(names.get(ROLE_REPORT) or f"{base}-rewrite-report")
    hit_rec = F.cached(out, key_rec, name_rec)
    if hit_rec is not None:
        cid = M.read_manifest(hit_rec)["content_id"]
        body_rep = body_for(ROLE_REPORT, p, {ROLE_RECORDS: cid})
        key_rep = derivation_key(body_rep, [{"role": ROLE_RECORDS, "content_id": cid}], p)
        hit_rep = F.cached(out, key_rep, name_rep)
        if hit_rep is not None:
            return {
                ROLE_RECORDS: hit_rec.relative_to(out).as_posix(),
                ROLE_REPORT: hit_rep.relative_to(out).as_posix(),
                "cached": {ROLE_RECORDS: True, ROLE_REPORT: True},
            }
    partial = Path(out) / "_partial" / key_rec.split(":", 1)[1] / PARTIAL_STAGE
    partial.mkdir(parents=True, exist_ok=True)
    texts = I.article_texts(L, I.lookup_needed(L, ids))
    model_id = I.model_identity(L)
    eng = LazyEngine(lambda: _started(make_engine(L), partial / "engine.json"))
    ev_versions = I.engine_versions(p)
    rec_engine = {
        "name": p.engine,
        "version": ev_versions.get("fake") if p.engine == "fake" else ev_versions.get("vllm"),
        "batch": p.batch,
    }
    # 산출 샤드는 부분 산출 자리에 먼저 쓰고 commit 때 옮김(중단돼도 _tmp 산출물 디렉터리가 남지 않음 — 재개는 다시 지음)
    rec_dir = partial.parent / "records_out"
    shutil.rmtree(rec_dir, ignore_errors=True)
    buf: list[dict[str, Any]] = []
    shard_counts: list[int] = []
    dropped_rows: list[dict[str, str]] = []
    counts = _empty_counts()
    by_task: dict[str, dict[str, Any]] = {}
    lens: dict[str, list[int]] = {}
    all_lens: list[int] = []
    cites = [0, 0]
    think = 0
    resumed: list[str] = []
    gap_cands: list[tuple[str, tuple[str, str, str, str]]] = []
    evidence_kinds: Counter[str] = Counter()
    gold_kinds: defaultdict[str, Counter[str]] = defaultdict(Counter)
    # rw-ctx-1 — 엔진을 띄운 실행이 채우고 부분 산출에 적음(재개만인 실행은 그 기록을 읽음 — 한 번에 돈 실행과 같은 logs)
    ctx_info: dict[str, Any] = (
        F.read_json(partial / "ctx.json") if (partial / "ctx.json").is_file() else {}
    )
    prompt_long: list[int] = []  # prompt_too_long 기록의 프롬프트 토큰 수
    kept = 0  # rw-keep-1 로 낸 기록 수

    def flush(final: bool = False) -> None:
        while len(buf) >= F.ROWS_PER_SHARD or (final and buf):
            chunk = buf[: F.ROWS_PER_SHARD]
            del buf[: F.ROWS_PER_SHARD]
            shard_counts.append(
                F.write_jsonl_zst(rec_dir / f"shard_{len(shard_counts):06d}.jsonl.zst", chunk)
            )

    try:
        shards = I.record_shards(L.records)
        for k, sh in enumerate(shards):
            rows = [json.loads(line) for _, line in F.read_lines(sh)]
            if ids is not None:
                rows = [r for r in rows if r["id"] in ids]
            # 대상 기록의 정답·프롬프트
            work: list[tuple[dict[str, Any], R.Gold | None, str | None, str]] = []
            for r in rows:
                if not R.in_scope_form(r):
                    work.append((r, None, None, ""))
                    continue
                try:
                    g = R.gold(r)
                except R.MarkerError:
                    work.append((r, None, "option_markers", ""))
                    continue
                except R.GoldError as e:
                    work.append((r, None, "gold_unverifiable", ""))
                    gold_kinds[str(r["task_name"])][e.kind] += 1
                    continue
                # rw-keep-1 — 모델을 부르지 않음(D2-0654 ③)
                if str(r["task_name"]) in K.KEEP_TASKS_V1:
                    work.append((r, g, None, KEEP))
                    continue
                kind = R.evidence_kind(r)
                evidence_kinds[kind] += 1
                ev = R.evidence_text(r, kind, texts.get(R.lookup_key(r)))
                work.append((r, g, None, ev))
            todo = [
                (r["id"], R.prompt(g, ev))
                for r, g, why, ev in work
                if g is not None and ev is not KEEP
            ]
            gp = partial / f"gen_{k:06d}.jsonl.zst"
            gens: dict[str, dict[str, Any]] = {}
            if gp.is_file():
                got = [json.loads(x) for _, x in F.read_lines(gp)]
                if [x["id"] for x in got] == [i for i, _ in todo]:
                    gens = {x["id"]: x for x in got}
                    resumed.append(gp.name)
            if len(gens) != len(todo):
                gens = {}
                e = eng.get()
                limit = e.max_model_len() - K.RW_MAX_NEW_V1  # rw-ctx-1 — 프롬프트 토큰 상한
                if not ctx_info:
                    ctx_info.update(max_model_len=e.max_model_len(), prompt_limit=limit)
                    F.write_json(partial / "ctx.json.tmp", ctx_info)
                    (partial / "ctx.json.tmp").replace(partial / "ctx.json")
                for a in range(0, len(todo), p.batch):
                    chunk = todo[a : a + p.batch]
                    rendered = [(i, e.render([{"role": "user", "content": pr}])) for i, pr in chunk]
                    n_prompt = e.count_prompts([x for _i, x in rendered])
                    fit = [
                        (i, x) for (i, x), n in zip(rendered, n_prompt, strict=True) if n <= limit
                    ]
                    for (i, _x), n in zip(rendered, n_prompt, strict=True):
                        if n > limit:  # 엔진에 보내지 않음 — 빼고 셈(run 을 세우지 않음)
                            gens[i] = {"id": i, "raw": None, "n_tokens": 0, "truncated": False,
                                       "prompt_tokens": n, "skipped": "prompt_too_long"}  # fmt: skip
                    outs = e.generate(fit) if fit else []
                    for (i, _x), o in zip(fit, outs, strict=True):
                        gens[i] = {
                            "id": i,
                            "raw": o.text,
                            "n_tokens": o.n_tokens,
                            "truncated": o.truncated,
                        }
                F.write_jsonl_zst(gp, [gens[i] for i, _ in todo])
            # 채택
            new_texts: list[tuple[str, str]] = []
            for r, g, why, ev in work:
                task = str(r["task_name"])
                counts["in"] += 1
                if g is None and why is None:
                    counts["passed_through"] += 1
                    buf.append(T.passthrough(r))
                    continue
                counts["in_scope"] += 1
                bt = by_task.setdefault(task, _empty_counts())
                bt["in"] += 1
                bt["in_scope"] += 1
                if why is not None:
                    counts["dropped"][why] += 1
                    bt["dropped"][why] += 1
                    dropped_rows.append({"id": r["id"], "task_name": task, "reason": why})
                    continue
                assert g is not None
                if ev is KEEP:
                    v = R.keep(r, g)
                    x = None
                else:
                    x = gens[r["id"]]
                    if x.get("skipped") == "prompt_too_long":
                        counts["dropped"]["prompt_too_long"] += 1
                        bt["dropped"]["prompt_too_long"] += 1
                        dropped_rows.append(
                            {"id": r["id"], "task_name": task, "reason": "prompt_too_long"}
                        )
                        prompt_long.append(int(x["prompt_tokens"]))
                        continue
                    v = R.accept(x["raw"], g, truncated=bool(x["truncated"]))
                think += int(v.think_leak)
                if not v.ok:
                    assert v.reason is not None
                    counts["dropped"][v.reason] += 1
                    bt["dropped"][v.reason] += 1
                    dropped_rows.append({"id": r["id"], "task_name": task, "reason": v.reason})
                    continue
                assert v.text is not None
                counts["rewritten"] += 1
                bt["rewritten"] += 1
                # rw-keep-1 — 모델·엔진 없음, 인용·분포 격차 표본에 넣지 않음(모델 출력이 아님)
                if x is None:
                    buf.append(
                        T.applied(r, g, v.text, model=None, verifier=_vref(g.verifier), engine=None)
                    )
                    new_texts.append((task, v.text))
                    kept += 1
                    continue
                buf.append(
                    T.applied(
                        r, g, v.text, model=model_id, verifier=_vref(g.verifier), engine=rec_engine
                    )
                )
                new_texts.append((task, v.text))
                n, bad = R.unverified_citations(v.text, [ev, g.user, g.line])
                cites[0] += n
                cites[1] += bad
                gap_cands.append(
                    (
                        I.sample_key(p.seed, r["id"]),
                        (r["messages"][0]["content"], r["messages"][1]["content"], g.user, v.text),
                    )
                )
                if len(gap_cands) > 2 * K.GAP_SAMPLE_V1:
                    gap_cands.sort(key=lambda t: t[0])
                    del gap_cands[K.GAP_SAMPLE_V1 :]
            if new_texts:
                tl = _count_many(eng, p, [t for _, t in new_texts], partial / f"len_{k:06d}.json")
                for (task, _t), n in zip(new_texts, tl, strict=True):
                    lens.setdefault(task, []).append(n)
                    all_lens.append(n)
            flush()
        flush(final=True)
        gap = _gap(eng, p, gap_cands, partial / "gap.json")
    finally:
        eng.close()
    ej = partial / "engine.json"
    info = F.read_json(ej) if ej.is_file() else _engine_info_no_start(p)
    for t, bt in by_task.items():
        bt["pass_rate"] = round(bt["rewritten"] / bt["in_scope"], 6) if bt["in_scope"] else None
        bt["len_tokens"] = _pctl(lens.get(t, []))
    meas: dict[str, Any] = dict.fromkeys(MEASURE_NAMES)
    meas["respgen.counts"] = {
        **counts,
        "by_task": {
            t: {
                k: v
                for k, v in bt.items()
                if k in ("in", "in_scope", "rewritten", "passed_through", "dropped")
            }
            for t, bt in sorted(by_task.items())
        },
    }
    meas["respgen.gold_unverifiable"] = _gold_measure(gold_kinds)
    meas["respgen.pass_rate"] = {
        "by_task": {t: bt["pass_rate"] for t, bt in sorted(by_task.items())}
    }
    meas["respgen.low_pass_tasks"] = sorted(
        t
        for t, bt in by_task.items()
        if bt["pass_rate"] is not None and bt["pass_rate"] < K.LOW_PASS_FLAG_V1
    )
    meas["respgen.len_tokens"] = _pctl(all_lens)
    meas["respgen.citation_unverified_rate"] = round(cites[1] / cites[0], 6) if cites[0] else None
    meas["respgen.gap"] = gap
    meas["respgen.think_leak"] = think
    meas["respgen.engine"] = info
    sample = (
        {"limit": p.limit, "units_in": _count_all(L), "units_taken": counts["in"]}
        if p.limit is not None
        else None
    )
    meas.update(
        F.sample_measures(
            prefix="respgen",
            sample=sample,
            inputs=[L.records],
            by="기록",
            memory_rule="streaming",
            t0=t0,
            fixed_seconds=round(t_read - t0, 3),
        )
    )
    report = {
        "source": src,
        "counts": counts,
        "by_task": {
            t: {
                "in_scope": bt["in_scope"],
                "passed": bt["rewritten"],
                "pass_rate": bt["pass_rate"],
                "len_tokens": bt["len_tokens"],
            }
            for t, bt in sorted(by_task.items())
        },
        "gap": gap,
        "citation_unverified_rate": meas["respgen.citation_unverified_rate"],
        "think_leak": think,
        "engine": info,
    }
    resumed_from = "sha256:" + R.sha("\n".join(sorted(resumed))) if resumed else None
    logs = {
        "evidence_kinds.json": dict(sorted(evidence_kinds.items())),
        "contract_constants.json": dict(K.CONST_VERSIONS),
        # rw-ctx-1 · rw-keep-1 기록(글 없음) — max_model_len 은 엔진을 띄운 실행만 앎(재개만이면 null = 재지 않음)
        "context_limit.json": {
            "rule": K.CTX_RULE_ID,
            "max_model_len": ctx_info.get("max_model_len"),
            "max_new_tokens": K.RW_MAX_NEW_V1,
            "prompt_limit": ctx_info.get("prompt_limit"),
            "prompt_too_long": len(prompt_long),
            "prompt_tokens_dropped": _pctl(prompt_long),
            "kept_original": {"rule": K.KEEP_ID, "records": kept},
        },
    }
    # ── 산출 1: records ──
    w = M.ArtifactWriter(out, tool=TOOL, name=name_rec)
    if rec_dir.is_dir():
        shutil.move(str(rec_dir), str(w.path / "records"))
    final_rec = _commit(
        out,
        w,
        ROLE_RECORDS,
        TYPE_RECORDS,
        name_rec,
        body_rec,
        parents,
        key_rec,
        L,
        p,
        meas,
        argv,
        bundle,
        raw,
        lambda d: T.records_postcheck(d, Path(out), fresh=True),
        resumed_from,
        logs,
    )
    rec_cid = M.read_manifest(final_rec)["content_id"]
    # ── 산출 2: report(같은 실행 부모 = records 산출) ──
    rep_parents = [{"role": ROLE_RECORDS, "content_id": rec_cid}]
    body_rep = body_for(ROLE_REPORT, p, {ROLE_RECORDS: rec_cid})
    key_rep = derivation_key(body_rep, rep_parents, p)
    w2 = M.ArtifactWriter(out, tool=TOOL, name=name_rep)
    F.write_json(w2.path / "report.json", report)
    F.write_jsonl_zst(w2.path / "dropped.jsonl.zst", dropped_rows)
    final_rep = _commit(
        out,
        w2,
        ROLE_REPORT,
        TYPE_REPORT,
        name_rep,
        body_rep,
        rep_parents,
        key_rep,
        L,
        p,
        meas,
        argv,
        bundle,
        raw,
        lambda d: T.report_postcheck(d, Path(out)),
        resumed_from,
        {},
    )
    shutil.rmtree(partial.parent, ignore_errors=True)
    return {
        ROLE_RECORDS: final_rec.relative_to(out).as_posix(),
        ROLE_REPORT: final_rep.relative_to(out).as_posix(),
        "cached": {ROLE_RECORDS: False, ROLE_REPORT: False},
    }


def _started(e: Any, path: Path) -> Any:
    """엔진을 처음 띄운 때 그 info 를 부분 산출에 적음(재개가 엔진을 띄우지 않아도 measure respgen.engine 이 같게)."""
    tmp = path.with_name(path.name + ".tmp")
    F.write_json(tmp, e.info())
    tmp.replace(path)
    return e


def _count_all(L: I.Loaded) -> int:
    return sum(1 for _ in I.iter_records(L.records))


def _vref(name: str) -> dict[str, str]:
    return {"name": name, "version": K.VERIFY_VERSION_V1, "sha256": K.VERIFIERS_V1[name]}


def _engine_info_no_start(p: RespgenParams) -> dict[str, Any]:
    """엔진을 띄우지 않은 실행(재개 — 모든 샤드가 부분 산출에 있음)의 엔진 칸 — 판은 정체 재료와 같은 값."""
    v = I.engine_versions(p)
    return {
        "name": p.engine,
        "version": v.get("fake") if p.engine == "fake" else v.get("vllm"),
        "batch": p.batch,
        "max_new_tokens": K.RW_MAX_NEW_V1,
        "batch_invariant": True if p.engine == "fake" else None,
    }


def _count_many(eng: LazyEngine, p: RespgenParams, texts: list[str], cache: Path) -> list[int]:
    if cache.is_file():
        got = F.read_json(cache)
        if isinstance(got, list) and len(got) == len(texts):
            return [int(x) for x in got]
    res = eng.get().count_many(texts)
    tmp = cache.with_name(cache.name + ".tmp")
    F.write_json(tmp, res)
    tmp.replace(cache)
    return res


def _gap(
    eng: LazyEngine,
    p: RespgenParams,
    cands: list[tuple[str, tuple[str, str, str, str]]],
    cache: Path,
) -> dict[str, Any]:
    """분포 격차(§10) — 통과 기록 가운데 sha256(rw:<seed>:<id>) 순 앞 GAP_SAMPLE_V1 에서 원·새 응답의 평균 음의 로그 우도."""
    cands = sorted(cands, key=lambda t: t[0])
    if not cands:
        return {"sample_n": 0, "nll_old": None, "nll_new": None}
    if cache.is_file():
        got = F.read_json(cache)
        if isinstance(got, dict) and got.pop("_n_cands", None) == len(cands):
            return got
    n_cands = len(cands)
    e = eng.get()
    # rw-ctx-1 — 원·새 (프롬프트 + 응답)이 문맥 상한(우도 한 토큰 출력 포함)을 넘는 쌍은 표본에서 건너뜀(sha 순 다음 기록으로)
    lim = e.max_model_len() - 1
    fulls = [
        (
            e.render([{"role": "user", "content": u0}]) + a0,
            e.render([{"role": "user", "content": u1}]) + a1,
        )
        for _k, (u0, a0, u1, a1) in cands
    ]
    n_old = e.count_prompts([a for a, _b in fulls])
    n_new = e.count_prompts([b for _a, b in fulls])
    cands = [c for c, x, y in zip(cands, n_old, n_new, strict=True) if x <= lim and y <= lim]
    cands = cands[: K.GAP_SAMPLE_V1]
    if not cands:  # 모두 문맥 상한 밖 — 재지 못함(0 이 아니라 null)
        return {"sample_n": 0, "nll_old": None, "nll_new": None}
    old = e.nll(
        [(e.render([{"role": "user", "content": u0}]), a0) for _k, (u0, a0, _u1, _a1) in cands]
    )
    new = e.nll(
        [(e.render([{"role": "user", "content": u1}]), a1) for _k, (_u0, _a0, u1, a1) in cands]
    )
    res = {
        "sample_n": len(cands),
        "nll_old": round(statistics.fmean(old), 6),
        "nll_new": round(statistics.fmean(new), 6),
    }
    tmp = cache.with_name(cache.name + ".tmp")
    F.write_json(tmp, {**res, "_n_cands": n_cands})
    tmp.replace(cache)
    return res


def _commit(
    out: Path,
    w: Any,
    role: str,
    type_: str,
    name: str,
    body: dict[str, Any],
    parents: list[dict[str, str]],
    key: str,
    L: I.Loaded,
    p: RespgenParams,
    measures: Mapping[str, Any],
    argv: list[str],
    bundle: Mapping[str, Any],
    raw: Mapping[str, Any],
    postcheck: Callable[[Path], list[F.Finding]],
    resumed_from: str | None,
    logs: Mapping[str, Any],
) -> Path:
    """_frame.commit 과 같은 순서(내용 → resolved_config → measures → postcheck → run_context → manifest) — 엔진·씨앗을 producer 에 적음."""
    M.write_resolved_config(w.path, body=body)
    F.write_json(w.path / M.MEASURES_NAME, dict(measures))
    found = postcheck(w.path)
    if found:
        raise F.Fail(
            "postcheck_failed",
            "; ".join(f"{x.item}: {x.message}" for x in found[:8]),
            findings=found,
        )
    recipe = bundle.get("recipe")
    recipe = recipe if isinstance(recipe, Mapping) and set(recipe) == {"path", "sha256"} else None
    origin = {k: v for k, v in (bundle.get("origin") or {}).items() if v in M.ORIGIN_LAYERS}
    M.write_run_context(
        w.path,
        argv=argv,
        recipe=recipe,
        origin=origin,
        paths={"output_dir": {"path": str(Path(out).resolve()), "origin": "인자"}},
        re_run=f"pmodel tool {TOOL} rewrite -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={k: raw[k] for k in CACHE_IGNORE if k in raw} or None,
    )
    F.write_json(w.path / M.LOGS_DIR / "measures_meaning.json", dict(MEASURES_MEANING))
    for fname, doc in logs.items():
        F.write_json(w.path / M.LOGS_DIR / fname, doc)
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": resumed_from,
            "derivation_key": key,
            "name": name,
            "type": type_,
            "provenance_class": "derived",
            "parents": parents,
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": engine_name(p),
                "engine_versions": I.engine_versions(p),
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": F.rights_min([L.records.manifest]),
            "measures": M.MEASURES_NAME,
        }
    )
    KX.record(out, key, final)
    return final
