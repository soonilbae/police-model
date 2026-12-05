# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭(F·M·C·K), 명령 줄 도구의 사람용 줄
"""chunk 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4).

python -m pmodel_chunk {split|sample|select} --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_chunk postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_chunk toolspec [--check|--write|--sync-copies]
"""

from __future__ import annotations

import hashlib
import sys
import time
from pathlib import Path
from typing import Any

from . import _frame as F
from . import checks as CK
from . import chunking as K
from . import core as C
from . import dochead as DH
from . import toolspec
from ._vendor import manifest as M
from .errors import ERRORS
from .mdsyntax import dialect_problems
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, ChunkParams

ROLE = "out"
#: 명령마다 쓰는 파라미터 키(안 쓰는 키는 정체성에서 뺌 — 같은 입력이 다른 키로 다시 돌지 않게)
USED = {
    "split": ("clean", "marks", "min_chars", "max_chars", "limit", "log_level", "num_workers"),
    "sample": (
        "chunks",
        "strata",
        "police_ministries",
        "chunks_per_stratum",
        "confirm_share",
        "seed",
        "exclude_chunks",
        "exclude_doc_kinds",
        "doc_head",
        "limit",
        "log_level",
        "num_workers",
    ),
    # select(§G2.5) — 꼴 ⓐ·ⓑ 가 같은 명령 · 주지 않은(null) 키는 본문에서 빠짐
    "select": (
        "chunks",
        "exclude_sets",
        "strata",
        "relevance",
        "classes",
        "per_stratum",
        "shard_size",
        "shard_index",
        "exclude_doc_kinds",
        "doc_head",
        "seed",
        "limit",
        "log_level",
        "num_workers",
    ),
}


def _params_for(p: ChunkParams, command: str) -> dict[str, Any]:
    full = p.model_dump(mode="json")
    return {k: full[k] for k in USED[command] if full.get(k) is not None}


def _run(
    command: str,
    *,
    raw: dict[str, Any],
    out: Path,
    bundle: dict[str, Any],
    argv: list[str],
    t0: float,
) -> dict[str, Any]:
    p = ChunkParams.model_validate(raw)
    params = _params_for(p, command)
    body = F.resolved_body(role=ROLE, command=command, params=params, cache_ignore=CACHE_IGNORE)
    if command == "split":
        clean, marks = CK.load_split_inputs(p, out)
        inputs = [clean, *([marks] if marks else [])]
        parents = [{"role": "clean", "content_id": clean.content_id}]
        if marks:
            parents.append({"role": "marks", "content_id": marks.content_id})
    else:
        inputs = CK.load_sample_inputs(p, out)
        parents = [{"role": "chunks", "content_id": i.content_id} for i in inputs]
        # 제어 입력 exclude_chunks(§G2.3 ⑥ ⓐ) — 부모·권리 밖 · content_id 는 본문 params(실행 열쇠)와 머리 입력 목록에만
        excl = CK.load_exclude_input(p, out) if command == "sample" else None
    # select 의 제어 입력 exclude_sets(§G2.5) — 부모·권리 밖(같은 규칙)
    excls = CK.load_exclude_sets(p, out) if command == "select" else []
    key = F.derivation_key(body, parents)
    if command == "split":
        excl = None
    t_read, rss_read = time.monotonic(), F.peak_rss_mb()
    rows_in: list[dict[str, Any]] = []
    sample: dict[str, Any] | None = None
    sel_measure: dict[str, Any] | None = None
    if command == "select":
        rows_in = CK.select_rows(p, inputs)
        n_all = len(rows_in)
        if p.limit is not None:
            sample = {"limit": p.limit, "units_in": n_all, "units_taken": min(p.limit, n_all)}
        sres, dh_measure = CK.run_select(p, rows_in, excls)
        rows = sres.rows
        sel_measure = CK.select_measure(sres, dh_measure)
        ledger, pilot = sres.ledger, None
        in_meta = CK.chunks_meta(inputs[0])
        digest = str(in_meta.get("rule_digest"))
        chars = [r["metadata"]["chunk"]["chars"] for r in rows]
        sample_doc = None
        if CK.is_shard(p):
            # 꼴 ⓑ — 층 표·등급 표·덩이 지문·뽑기 수는 목록 머리 값 그대로, seed 는 이 run 의 샤드 순서 씨앗
            lh = dict(in_meta.get("select") or {})
            assert sres.shard is not None
            select_doc = {
                "strata": lh.get("strata"),
                "classes": lh.get("classes"),
                "relevance_sha256": lh.get("relevance_sha256"),
                "per_stratum": lh.get("per_stratum"),
                "seed": p.seed,
                "shard": {k: sres.shard[k] for k in ("index", "size", "of")},
                "total": sres.total,
            }
            settings = {"seed": p.seed, "input_rule_settings": in_meta.get("settings") or {}}
            default_name = "select-shard-chunks"
        else:
            assert p.relevance is not None
            select_doc = {
                "strata": p.strata,
                "classes": p.classes,
                "relevance_sha256": hashlib.sha256(
                    M.canonical_json(p.relevance.model_dump(mode="json"))
                ).hexdigest(),
                "per_stratum": p.per_stratum,
                "seed": p.seed,
                "total": sres.total,
            }
            in_set = [CK.chunks_meta(i).get("settings") or {} for i in inputs]
            settings = {"seed": p.seed, "input_rule_settings": in_set[0] if in_set else {}}
            default_name = "select-chunks"
        view = {}
    elif command == "split":
        assert p.clean is not None
        docs = list(CK.split_docs_of(p, out, clean, marks))
        n_all = len(docs)
        if p.limit is not None:
            docs = docs[: p.limit]
            sample = {"limit": p.limit, "units_in": n_all, "units_taken": len(docs)}
        res = C.split_docs(docs, min_chars=p.min_chars, max_chars=p.max_chars)
        rows = res.rows
        digest = K.rule_digest(p.min_chars, p.max_chars)
        sample_doc = None
        ledger, pilot = res.ledger, None
        chars = res.chars
        src = sorted({r["source"] for r in rows}) or ["empty"]
        default_name = f"{src[0].replace('_', '-')}-chunks"
        settings = {"min_chars": p.min_chars, "max_chars": p.max_chars}
        view = {"marks_content_id": marks.content_id if marks else None}
    else:
        for inp in inputs:
            rows_in += list(F.iter_shards(inp.dir / "documents"))
        rows_in.sort(key=lambda r: r["id"])
        # dochead-1(§35.32 ② — 준 run 만): 문서 첫 조각은 표본 실행(limit) 앞의 입력 전부에서 찾음
        firsts = DH.first_chunks(rows_in) if p.doc_head else None
        n_all = len(rows_in)
        if p.limit is not None:
            rows_in = rows_in[: p.limit]
            sample = {"limit": p.limit, "units_in": n_all, "units_taken": len(rows_in)}
        assert p.strata is not None and p.police_ministries is not None
        assert p.chunks_per_stratum is not None and p.confirm_share is not None
        sres = C.sample_chunks(
            rows_in,
            strata=p.strata,
            police_ministries=p.police_ministries,
            chunks_per_stratum=p.chunks_per_stratum,
            confirm_share=p.confirm_share,
            seed=p.seed,
            exclude_ids=CK.exclude_ids_of(excl),
            exclude_doc_kinds=CK.exclude_kinds_of(p),
        )
        rows = sres.rows
        dh_measure = None
        if firsts is not None:
            rows, dh_measure = DH.attach(rows, firsts)
        ledger = sres.ledger
        digest = str(CK.chunks_meta(inputs[0]).get("rule_digest"))
        chars = [r["metadata"]["chunk"]["chars"] for r in rows]
        pilot = {
            "per_stratum": sres.per_stratum,
            "unmapped": sres.unmapped,
            "short_strata": sres.short_strata,
        }
        if sres.excluded is not None:  # 준 run 만(주지 않은 run 은 measure·머리 바이트 그대로)
            pilot["excluded"] = dict(sres.excluded)
        if dh_measure is not None:  # doc_head 를 준 run 만
            pilot["doc_head"] = dh_measure
        sample_doc = {
            "strata": p.strata,
            "seed": p.seed,
            "per_stratum": sres.per_stratum,
            "unmapped": sres.unmapped,
            "short_strata": sres.short_strata,
        }
        if sres.excluded is not None:
            sample_doc["excluded"] = {
                **dict(sres.excluded),
                "chunks_content_id": excl.content_id if excl is not None else None,
                "doc_kinds_list": sorted(p.exclude_doc_kinds) if p.exclude_doc_kinds else None,
            }
        default_name = "pilot-chunks"
        in_set = [CK.chunks_meta(i).get("settings") or {} for i in inputs]
        settings = {
            "chunks_per_stratum": p.chunks_per_stratum,
            "confirm_share": p.confirm_share,
            "police_ministries": p.police_ministries,
            "seed": p.seed,
            "input_rule_settings": in_set[0] if in_set else {},
        }
        view = {}
    by_b: dict[str, int] = {b: 0 for b in K.BOUNDARIES}
    for r in rows:
        by_b[r["metadata"]["chunk"]["boundary"]] += 1
    counts = {
        "docs": len({r["metadata"]["chunk"]["doc_id"] for r in rows}),
        "chunks": len(rows),
        "short": sum(1 for r in rows if r["metadata"]["chunk"]["short"]),
        "oversize_block": (res.counts["oversize_block"] if command == "split" else None),
        "by_boundary": by_b,
        "dialect_flagged": sum(1 for r in rows if dialect_problems(r["text"])),
    }
    if command != "split":
        counts["oversize_block"] = None  # sample·select 는 자르지 않으므로 재지 않음(null ≠ 0)
    name = str((bundle.get("outputs") or {}).get(ROLE) or default_name)
    hit = F.cached(out, key, name)
    if hit is not None:
        return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    m: dict[str, Any] = dict.fromkeys(CK.MEASURE_NAMES)
    m["chunk.counts"] = counts
    m["chunk.chars"] = C.chars_measure(chars)
    m["chunk.ledger"] = ledger
    m["chunk.pilot_sample"] = pilot
    m["chunk.select"] = sel_measure  # select 만(다른 명령 null — 재지 않음)
    m.update(
        F.sample_measures(
            prefix="chunk",
            sample=sample,
            inputs=inputs,
            by="문서" if command == "split" else "조각",
            memory_rule="holds_units",
            t0=t0,
            fixed_seconds=round(t_read - t0, 3),
            fixed_rss_mb=rss_read,
            by_from_upstream=True,
        )
    )
    header = {
        "command": command,
        "rule": K.RULE,
        "rule_digest": digest,
        "settings": settings,
        "view": view,
        "inputs": [{"role": i.role, "content_id": i.content_id} for i in inputs]
        + (
            [{"role": "exclude_chunks", "content_id": excl.content_id}]
            if command == "sample" and excl is not None
            else []
        )
        + [{"role": "exclude_sets", "content_id": x.content_id} for x in excls],
        "counts": counts,
    }
    if sample_doc is not None:
        header["sample"] = sample_doc
    if command == "select":
        header["select"] = select_doc

    def write(d: Path) -> None:
        F.write_sharded(d / "documents", rows)
        F.write_json(d / "chunks.json", header)

    oc = F.Outcome(
        ROLE,
        CK.OUT_TYPE,
        name,
        body,
        parents,
        F.rights_min([i.manifest for i in inputs if not i.role.startswith("marks")]),
        write,
        lambda d: CK.post(d, out, command, p),
        key=key,
    )
    final = F.commit(
        out,
        oc,
        measures=m,
        meaning=MEASURES_MEANING,
        argv=argv,
        bundle=bundle,
        command=command,
        ignored={k: raw[k] for k in CACHE_IGNORE if k in raw},
    )
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


def run_split(**kw: Any) -> dict[str, Any]:
    return _run("split", **kw)


def run_sample(**kw: Any) -> dict[str, Any]:
    return _run("sample", **kw)


def run_select(**kw: Any) -> dict[str, Any]:
    return _run("select", **kw)


def _dev_postcheck(args: list[str]) -> int:
    import argparse  # noqa: PLC0415

    ap = argparse.ArgumentParser(prog="pmodel_chunk postcheck")
    ap.add_argument("artifact")
    ap.add_argument("--out")
    a = ap.parse_args(args)
    found = CK.postcheck(Path(a.artifact), out=Path(a.out) if a.out else None)
    for x in found:
        print(f"FAIL {x.item}: {x.message}")
    print("postcheck 통과" if not found else f"postcheck 실패 {len(found)}건")
    return 0 if not found else 1


def main(argv: list[str] | None = None) -> int:
    return F.run_protocol(
        argv,
        commands={"split": run_split, "sample": run_sample, "select": run_select},
        precheck=CK.precheck,
        errors=ERRORS,
        dev={"postcheck": _dev_postcheck, "toolspec": toolspec.main},
    )


if __name__ == "__main__":
    sys.exit(main())
