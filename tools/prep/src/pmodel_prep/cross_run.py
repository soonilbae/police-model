# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, PLC0415, T201 — 모듈 한 글자 별칭
"""`cross` 실행 틀 — 단계마다 receipt(`_partial/<key>/cross/` — 서명 → 밴드 조각 → 후보 → 검증 → 평가 겹침 → 쓰기), 표시 겹 산출 쓰기,
measure 조립, manifest. 정제 산출을 다시 쓰지 않고 `clean_marks` 하나만 낸다(docs/tools/prep.md §17.2)."""

from __future__ import annotations

import json
import os
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks, extrap
from . import cross as CX
from . import cross_par as PAR
from . import dedup as DD
from . import measures as MS
from . import partial as P
from ._vendor import keyindex as K
from ._vendor import manifest as M
from .errors import recovery
from .shards import ShardWriter, iter_shards, read_jsonl_zst

MARKS_STAGE = "cross"


def _top_ids(arg: tuple[str, int]) -> list[tuple[str, str]]:
    """샤드 하나의 id 가운데 (단위 열쇠 해시, id) 순 앞 N 개 — 일꾼이 부르는 순수 함수. 전체의 앞 N 개는 샤드별 앞 N 개의 합집합의 앞 N 개와 같다."""
    from .clean import sample_rank

    path, limit = arg
    rows = sorted((sample_rank(r["id"]), r["id"]) for r in read_jsonl_zst(Path(path)))
    return rows[:limit]


def _sample_ids(
    cp: CX.CrossPrep, limit: int, ctl: PAR.Control | None = None
) -> tuple[set[str] | None, set[str] | None]:
    """표본(--limit N): 입력이 이미 표본이면 그 입력 전부, 아니면 입력마다 단위 열쇠 해시 순 앞 N 개."""
    ctl = ctl or PAR.Control()

    def pick(arts: list[Any], sub: str, label: str) -> set[str]:
        out: set[str] = set()
        todo: list[tuple[str, int]] = []
        owner: list[int] = []
        for ai, a in enumerate(arts):
            if M.is_sample_artifact(a.m, a.dir):
                out.update(r["id"] for r in iter_shards(a.dir / sub))
                continue
            for sp in sorted((a.dir / sub).glob("shard_*.jsonl.zst")):
                todo.append((str(sp), limit))
                owner.append(ai)
        if todo:
            with PAR.Workers(ctl) as pool:
                res = pool.map(
                    _top_ids,
                    todo,
                    label=label,
                    weights=[float(Path(t[0]).stat().st_size) for t in todo],
                    unit="bytes",
                )
            per: dict[int, list[tuple[str, str]]] = {}
            for ai, r in zip(owner, res, strict=True):
                per.setdefault(ai, []).extend(r)
            for rows in per.values():
                rows.sort()
                out.update(i for _r, i in rows[:limit])
        return out

    return (
        pick(cp.cleans, "documents", "표본 선택 — 문서 id 훑기"),
        pick(cp.qas, "records", "표본 선택 — QA id 훑기"),
    )


def run_cross(bundle: dict[str, Any], out: Path, run_dir: Path, t0: float) -> dict[str, Any]:
    from . import cli as C  # noqa: PLC0415 — 순환 import 피함

    base_rss = extrap.rss_now_mb()
    raw = dict(bundle.get("params") or {})
    name = (bundle.get("outputs") or {}).get(checks.ROLE_MARKS)
    if not isinstance(name, str) or not name:
        raise C.Fail(
            "param_invalid",
            "params 꾸러미에 outputs.marks(산출물 이름)이 없다 — spine 이 넘기는 꼴(공통 §A1)",
        )
    findings, ctx = checks.precheck(raw, out, command="cross", key_of=C.make_key_of("cross", name))
    if findings:
        raise C._precheck_fail(findings)
    assert ctx.params is not None and ctx.key is not None and ctx.body is not None
    p, key, body = ctx.params, ctx.key, ctx.body
    knobs = C.test_knobs()
    if ctx.hit is not None and knobs is None:
        K.record(out, key, ctx.hit)
        return {
            checks.ROLE_MARKS: ctx.hit.relative_to(out).as_posix(),
            "cached": {checks.ROLE_MARKS: True},
        }
    cp = CX.prepare(ctx)
    part = P.Partial(out, key, MARKS_STAGE)
    wd = part.dir
    workers = _workers(p)
    prog = PAR.Progress(run_dir, stream=sys.stderr)
    prog.workers = workers
    ctl = PAR.Control(workers=workers, prog=prog, part=part, key=key)
    print(
        f"{TOOL} cross: 일꾼 {workers}개로 실행(결과는 일꾼 수와 무관)", file=sys.stderr, flush=True
    )
    crash_after = C._crash_after(knobs)
    written = 0
    limit_docs: set[str] | None = None
    limit_recs: set[str] | None = None
    t_s = time.monotonic()
    if p.limit is not None:
        limit_docs, limit_recs = _sample_ids(cp, p.limit, ctl)
    sample_seconds = time.monotonic() - t_s

    def phase(name: str, fn: Any) -> dict[str, Any]:
        nonlocal written
        sig = f"{key}\n{name}"
        r = part.done(f"phase_{name}", sig)
        if r is not None:
            return r["result"]  # type: ignore[no-any-return]
        part.claim(f"phase_{name}", sig)
        res = fn()
        files = (
            sorted(x.relative_to(wd).as_posix() for x in (wd / name).rglob("*") if x.is_file())
            if (wd / name).is_dir()
            else []
        )
        marker = wd / f"phase_{name}.ok"
        marker.write_text("ok\n", encoding="utf-8")
        part.complete(f"phase_{name}", sig, {"result": res}, [*files, marker.name])
        written += 1
        if crash_after and written >= crash_after:
            print(f"{TOOL}: 시험용 중단({C.BREAK_ENV}={knobs})", file=sys.stderr, flush=True)
            os._exit(C.CRASH_EXIT)
        return res

    def a_fn() -> dict[str, Any]:
        st, loc, n = CX.phase_docs(cp, wd, limit_docs, ctl)
        return {"st": st, "starts": loc.starts, "where": loc.where, "n": n}

    ra = phase("A", a_fn)
    loc = CX.DocLoc(list(ra["starts"]), [(int(a), str(b)) for a, b in ra["where"]])
    rq = phase("Q", lambda: CX.phase_qa(cp, wd, limit_recs, ctl))
    rd = phase("D", lambda: CX.phase_dedup(cp, wd, loc, int(ra["n"]), ctl))
    re_ = phase("E", lambda: CX.phase_eval(cp, wd, ctl))
    # 합쳐 쓰기
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    cnt: Counter[str] = Counter()
    by_train: dict[str, Counter[str]] = {"doc": Counter(), "record": Counter()}
    kinds: dict[str, Counter[str]] = {"doc": Counter(), "record": Counter()}
    (w.path / "marks").mkdir()
    shard_docs = int(p.shard_docs or 10000)
    sw: ShardWriter | None = None
    idx = 0
    n_in_shard = 0
    n_rows = 0
    prog.phase("쓰기 — 표시 줄 합치기·marks 샤드", None, "count")
    for row in CX.merged_rows(wd):
        n_rows += 1
        if not n_rows % 20000:
            prog.update(n_rows)
        if sw is None:
            sw = ShardWriter(w.path / "marks" / f"shard_{idx:06d}.jsonl.zst")
        sw.write(row)
        n_in_shard += 1
        cnt[f"marked_{row['unit']}s"] += 1
        if row.get("eval"):
            kinds[row["unit"]][row["eval"]["kind"]] += 1
            by_train[row["unit"]][row["source"]] += 1
        if n_in_shard >= shard_docs:
            sw.close()
            sw, idx, n_in_shard = None, idx + 1, 0
    if sw is not None:
        sw.close()
    if not any((w.path / "marks").iterdir()):
        (w.path / "marks").rmdir()
    n_docs = sum(v for k, v in ra["st"].items() if k.startswith("in_docs."))
    n_recs = sum(v for k, v in rq["st"].items() if k.startswith("in_records."))
    prog.update(n_rows)
    meas = cross_measures(cp, ra, rq, rd, re_, cnt, kinds, by_train, n_docs, n_recs)
    inputs = [
        {"role": "clean", "content_id": a.m["content_id"], "source": s}
        for a, s in zip(cp.cleans, cp.sources, strict=True)
    ]
    inputs += [
        {
            "role": "qa",
            "content_id": a.m["content_id"],
            "source": checks.first_doc_source(a.dir, "records") or "",
        }
        for a in cp.qas
    ]
    inputs += (
        [{"role": "registry", "content_id": ctx.reg_in.m["content_id"], "source": ""}]
        if ctx.reg_in
        else []
    )
    inputs += (
        [{"role": "registry_eval", "content_id": ctx.eval_reg.m["content_id"], "source": ""}]
        if ctx.eval_reg
        else []
    )
    inputs += [
        {"role": "eval_qa", "content_id": a.m["content_id"], "source": ""} for a in ctx.eval_qa_ins
    ]
    marks_json = {
        "rules": {
            "near_dup": {
                "shingle": p.near_dup.shingle if p.near_dup else None,
                "bands": p.near_dup.bands if p.near_dup else None,
                "rows": p.near_dup.rows if p.near_dup else None,
                "threshold": p.near_dup.threshold if p.near_dup else None,
                "guard": p.near_dup.guard.model_dump(exclude_none=True) if p.near_dup and p.near_dup.guard else None,
                "exact_threshold_candidate_prob": round(_cand_prob(p), 4),
                "signature": DD.SIGNATURE_NAME,
                "slots": (p.near_dup.bands * p.near_dup.rows) if p.near_dup else None,
                "shingle_hash": DD.SHINGLE_HASH_NAME,
            },
            "eval_overlap": {
                "min_chars": p.min_chars,
                "citation_doc_count_over": p.eval_overlap.citation_doc_count_over
                if p.eval_overlap
                else None,
                "citation_editions": list(p.eval_overlap.citation_editions)
                if p.eval_overlap
                else [],
                "stem_jaccard_min": p.eval_overlap.stem_jaccard_min if p.eval_overlap else None,
                "norm": "norm_win",
            },
            "compare_text": {"surrogate_placeholder": "U+FFFC"},
            "qa_hygiene": {
                "gate_rule": "tag-2 + hygiene gate(char·symbol·jamo·markup·space)",
                "policy": p.qa_policy.model_dump() if p.qa_policy else None,
            },
        },
        "inputs": inputs,
        "counts": {
            "docs_in": n_docs,
            "records_in": n_recs,
            "marked_docs": cnt["marked_docs"],
            "marked_records": cnt["marked_records"],
        },
    }
    (w.path / "marks.json").write_text(
        json.dumps(marks_json, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    M.write_resolved_config(w.path, body=body)
    sample = None
    if p.limit is not None:
        sample = {
            "limit": p.limit,
            "units_in": n_docs + n_recs,
            "units_taken": n_docs + n_recs,
            "select_units_in": n_docs + n_recs,
            "select_units_taken": n_docs + n_recs,
            "registry_units_added": 0,
        }
    C._finish_measures(
        meas,
        sample=sample,
        wall=time.monotonic() - t0,
        rss=_peak_mb(ctl),
        base_rss=base_rss,
        bound=p.max_rss_mb,
        knobs=knobs,
    )
    meas[MS.NS + "memory_mb"]["over_bound"] = bool(
        p.max_rss_mb is not None and meas[MS.NS + "memory_mb"]["peak"] > p.max_rss_mb
    )
    from . import post  # noqa: PLC0415

    timing: dict[str, float] = {}
    from . import post_cross  # noqa: PLC0415

    post_cross.WORKERS = workers  # 종료 검사가 입력을 다시 읽는 일꾼 수·진행 표시도 같은 것
    post_cross.PROG = prog
    probs = post.postcheck(
        w.path, out=out, measures=meas, params_raw=body["params"], timing=timing, body=body
    )
    if probs:
        raise C.Fail(
            "postcheck_failed",
            "; ".join(f"[{n}] {m}" for n, m in probs[:8]),
            [
                {
                    "item": n,
                    "error": "postcheck_failed",
                    "message": m,
                    "recovery": recovery("postcheck_failed"),
                }
                for n, m in probs
            ],
        )
    meas[MS.NS + "wall_seconds"] = round(time.monotonic() - t0, 3)
    prog.end()
    meas[MS.NS + "peak_rss_mb"] = _peak_mb(ctl)
    meas[MS.NS + "memory_mb"]["peak"] = meas[MS.NS + "peak_rss_mb"]
    meas[MS.NS + "memory_mb"]["over_bound"] = bool(
        p.max_rss_mb is not None and meas[MS.NS + "memory_mb"]["peak"] > p.max_rss_mb
    )
    if sample is not None:
        up = extrap.upstream_basis([(a.m, a.dir) for a in cp.cleans])
        inherits = ctx.sample_inputs
        sample_ = dict(sample)
        meas[MS.NS + "extrapolated_full"] = extrap.extrapolate(
            sample_,
            by="문서",
            wall=meas[MS.NS + "wall_seconds"],
            peak=meas[MS.NS + "peak_rss_mb"],
            base=base_rss,
            inputs_sample=inherits,
            upstream=up[0] if up else None,
            upstream_by=up[1] if up else None,
            fixed_seconds=sample_seconds,
            fixed_rss_mb=base_rss,
        )
        if "no_extrapolation" in sample_:
            meas[MS.NS + "sample"] = sample_
    (w.path / M.MEASURES_NAME).write_text(
        json.dumps(meas, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    C._write_meaning(w.path)
    if p.limit is not None and rd.get("sample_pairs") is not None:
        (w.path / M.LOGS_DIR).mkdir(exist_ok=True)
        (w.path / M.LOGS_DIR / "near_dup_sample_pairs.jsonl").write_text(
            "".join(
                json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in rd["sample_pairs"]
            ),
            encoding="utf-8",
        )
    M.write_run_context(
        w.path,
        argv=sys.argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths={"output_dir": {"path": str(out.resolve()), "origin": "인자"}},
        re_run=f"pmodel tool {TOOL} cross -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={
            k: getattr(p, k)
            for k in ("log_level", "num_workers", "max_rss_mb", "full_run_approval")
        },
    )
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": P.resumed_from(part),
            "derivation_key": key,
            "name": name,
            "type": checks.OUT_MARKS,
            "provenance_class": "derived",
            "parents": C.parents_of(ctx),
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": "builtin",
                "engine_versions": C.engine_versions(),
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": _min_rights(cp),
            "measures": M.MEASURES_NAME,
        }
    )
    if knobs is None:
        K.record(out, key, final)
    if not P.cleanup(out, key):
        print(f"{TOOL}: 경고 — 부분 산출물(_partial)을 지우지 못함(산출물은 완성)", file=sys.stderr)
    return {
        checks.ROLE_MARKS: final.relative_to(out).as_posix(),
        "cached": {checks.ROLE_MARKS: False},
    }


#: `num_workers = 0`(자동)일 때 일꾼 수의 상한 — 근거는 docs/tools/prep.md §21.8(합성 대용량 처리량 실측)
AUTO_WORKERS_MAX = 32


def _workers(p: Any) -> int:
    """일꾼 수(0 = 자동: CPU 수와 AUTO_WORKERS_MAX 중 작은 값). 산출물은 일꾼 수와 무관(cache_ignore)."""
    n = int(getattr(p, "num_workers", 0) or 0)
    return n if n > 0 else max(1, min(AUTO_WORKERS_MAX, os.cpu_count() or 1))


def _peak_mb(ctl: PAR.Control) -> float:
    """부모 프로세스의 최대 메모리와 「부모 + 작업자」 프로세스 나무의 PSS 합(표본) 가운데 큰 값(MB)."""
    from . import cli as C  # noqa: PLC0415

    ctl.mem.sample([], force=True)
    return max(C._peak_rss_mb(), round(ctl.mem.peak_mb, 1))


def _cand_prob(p: Any) -> float:
    from .dedup import candidate_prob

    nd = p.near_dup
    return candidate_prob(nd.threshold, nd.bands, nd.rows) if nd else 0.0


def _min_rights(cp: CX.CrossPrep) -> dict[str, str]:
    """표시만 내고 글을 옮기지 않는다 — 입력 권리의 최솟값(표시 겹도 학습 경로 입력에서 왔음)."""
    from . import artifacts as A

    return A.rights_min([(a.m.get("rights") or {}) for a in (*cp.cleans, *cp.qas)])


def cross_measures(
    cp: CX.CrossPrep,
    ra: dict[str, Any],
    rq: dict[str, Any],
    rd: dict[str, Any],
    re_: dict[str, Any],
    cnt: Counter[str],
    kinds: dict[str, Counter[str]],
    by_train: dict[str, Counter[str]],
    n_docs: int,
    n_recs: int,
) -> dict[str, Any]:
    sa, sq, sd, se = ra["st"], rq["st"], rd["st"], re_["st"]
    m: dict[str, Any] = {}
    m["cross_input_docs"] = {
        k[len("in_docs.") :]: v for k, v in sorted(sa.items()) if k.startswith("in_docs.")
    }
    m["cross_input_records"] = {
        k[len("in_records.") :]: v for k, v in sorted(sq.items()) if k.startswith("in_records.")
    }
    m["exact_dup_groups"] = sd.get("exact_groups", 0)
    m["exact_dup_docs"] = {
        "members": sd.get("exact_docs_members", 0),
        "non_rep": sd.get("exact_docs_non_rep", 0),
    }
    m["near_dup_pairs"] = {
        "candidate": sd.get("near_candidate", 0),
        "verified": sd.get("near_verified", 0),
        "guard_too_long": sd.get("near_guard_too_long", 0),
    }
    m["near_dup_groups"] = sd.get("near_groups", 0)
    m["near_dup_docs"] = {
        "members": sd.get("near_docs_members", 0),
        "non_rep": sd.get("near_docs_non_rep", 0),
    }
    m["dup_of_reserved_docs"] = sd.get("dup_of_reserved_docs", 0)
    ek = ("item", "item_answer", "passage")
    m["eval_overlap_records"] = {
        **{k: kinds["record"][k] for k in ek},
        "by_eval_source": dict(sorted((re_.get("by_eval_source") or {}).items())),
        "by_train_source": dict(sorted(by_train["record"].items())),
        # 질문 줄기가 원천 인용으로 판정된 겹침 — 평가 원천별 「법조문 인용 문항」 셈(D2-0370·D2-0421). 표시 겹에는 없음(셈만)
        "citation_stem_by_eval_source": dict(
            sorted((re_.get("citation_stem_by_eval_source") or {}).items())
        ),
    }
    m["eval_overlap_docs"] = {k: kinds["doc"][k] for k in ek}
    m["eval_overlap_spans"] = {
        k: se.get(k, 0) for k in ("citation_under_80", "citation_80_plus", "passage")
    }
    hist = {k: v for k, v in sorted(rq["stem_hist"].items(), key=lambda kv: int(kv[0]))}
    m["eval_overlap_stem_jaccard"] = {
        "hist_0_1": {str(i): hist.get(str(i), 0) for i in range(11)},
        "quartiles": _hist_quartiles(hist),
    }
    srcs: dict[str, dict[str, int]] = {}
    for k, v in sq.items():
        if k.startswith("by_source."):
            _b, src, what = k.split(".", 2)
            srcs.setdefault(src, {})[what] = v
    m["qa_hygiene_records"] = {
        **{c: sq.get(f"hygiene.{c}", 0) for c in CX.GATE_QA},
        "hygiene_fail": sq.get("hygiene_fail", 0),
        "mask_tag": sq.get("mask_tag", 0),
        "by_source": dict(sorted(srcs.items())),
    }
    m["labeler_instruction_records"] = sq.get("labeler_instruction", 0)
    m["ad_repeated_lines_docs"] = {
        s[len("ad_lines_seen.") :]: {
            "lines_seen": sa.get(s, 0),
            "lines_in_2plus_docs": sa.get("ad_lines_repeated." + s[len("ad_lines_seen.") :], 0),
            "capped": bool(sa.get("ad_lines_capped." + s[len("ad_lines_seen.") :], 0)),
        }
        for s in sorted(sa)
        if s.startswith("ad_lines_seen.")
    }
    marked = cnt["marked_docs"] + cnt["marked_records"]
    total = n_docs + n_recs
    led = {"in": total, "marked": marked, "unmarked": total - marked, "out": total, "dropped": {}}
    m["ledger"] = {
        **led,
        "by_input": {
            "clean": {"in": n_docs, "marked": cnt["marked_docs"]},
            "qa": {"in": n_recs, "marked": cnt["marked_records"]},
        },
    }
    m["largest_buffer_docs"] = int(rd.get("biggest_partition_rows", 0))
    return {MS.NS + k: v for k, v in m.items()}


def _hist_quartiles(hist: dict[str, int]) -> list[float] | None:
    n = sum(hist.values())
    if not n:
        return None
    out = []
    for q in (0.25, 0.5, 0.75):
        acc = 0
        for b in range(11):
            acc += hist.get(str(b), 0)
            if acc >= q * n:
                out.append(round(b / 10, 1))
                break
    return out
