# ruff: noqa: PLC0415, N812 — register·hfflow 와의 순환 import 회피, H·J·QA = 모듈 별칭 관례
"""`json_qa_records`·`dialogue_records` 의 text·qa 단계 — docs/tools/ingest.md §19 (계약 판 16 묶음 B).

jsonflow 와 같은 틀 — 청크 = 파일 하나(JSON 은 통째 파싱), 행 단위 표본이면 행 목록의 앞 M 개만. 지문 문서는 여러 행이 같은 키로 가리킬 수 있어
**문서 id 의 주인**(같은 (키, 본문 해시)의 첫 출현 행)을 청크 전에 부모가 정한다(`build_registry` — mrc016 등록부와 같은 규칙): 같은 키에 본문이 다르면
둘째 변형부터 id 에 `:2`…. text 단계는 주인 행만 문서를 쓰고, qa 단계는 모든 기록의 doc_ref 를 최종 문서 id 로 맞춘다.
"""
from __future__ import annotations

import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path
from typing import Any

from . import qa as Q
from .adapters import hfdata as H
from .adapters import jsonqa as QA
from .chunkerr import InputReadError
from .shards import write_jsonl_zst

QA_SIDE = ("offset_invalid", "m_mapped", "m_searched", "span_failed", "span_verified")


def rows_limit(params: Any) -> int | None:
    return (params.sample or {}).get("rows_per_file") if params.sample else None


def plan(params: Any, raw_entries: dict[str, dict[str, Any]], corpus: Path) -> list[dict[str, Any]]:
    """기록을 낼 원천 파일(raw 판정 통과, raw id 순) — 파일을 읽지 않음. n_read = 행 단위 표본이면 M, 아니면 None."""
    from .qaflow import plan_files

    m = rows_limit(params)
    return [{**f, "subset": None, "shape": None, "n_total": None, "n_read": m} for f in plan_files(params, corpus, raw_entries)]


def ctx_of(job_or_params: dict[str, Any], f: dict[str, Any], rel: str, shape: str, fctx: dict[str, Any], ri: int) -> QA.Ctx:
    j = job_or_params
    return QA.Ctx(source=j["source"], shape=shape, rel=rel, pos=ri + 1, split=f.get("split") or "none", origin_method=j["origin_method"],
                  origin_model=j.get("origin_model"), raw_id=f["raw_id"], raw_sha=f["raw_sha"], fctx=fctx, subset_hint=QA.subset_hint(f["rel"]),
                  reference_text=j.get("reference_text"), empty_message=j.get("empty_message"))


def _open(path: Path, adapter: str) -> tuple[str, list[Any], dict[str, Any]]:
    try:
        shape, rows, fctx = QA.load_rows(path, adapter)
    except Exception as e:  # noqa: BLE001
        raise InputReadError(f"{path}: {type(e).__name__}: {str(e)[:150]}") from e
    if not shape or shape in QA.NON_ITEM_SHAPES:
        raise InputReadError(f"{path}: 모양이 {adapter} 표 밖(raw 단계가 통과시킨 뒤 바뀐 파일)")
    return shape, rows, fctx


def scan_file(args: tuple) -> list[tuple[int, str, str]]:
    """1차 훑기(워커) — 행마다 만드는 문서 [(행 번호, 문서 키, 본문 해시)] (행 순서). 형식 밖 행은 건너뜀(청크가 parse error 로 셈)."""
    disk, rel, adapter, source, split, om, omodel, ref_text, stop, raw_id, full_rel, empty_message = args
    shape, rows, fctx = _open(Path(disk), adapter)
    out: list[tuple[int, str, str]] = []
    base = {"source": source, "origin_method": om, "origin_model": omodel, "reference_text": ref_text, "empty_message": empty_message}
    f = {"split": split, "raw_id": raw_id, "raw_sha": "", "rel": full_rel}
    for ri, row in enumerate(rows[:stop]):
        try:
            b = QA.build(ctx_of(base, f, rel, shape, fctx, ri), row)
        except H.RowError:
            continue
        for d in b.docs:
            out.append((ri, d.key, QA.doc_hash(d.text)))
    return out


def build_registry(params: Any, files: list[dict[str, Any]], workers: int) -> dict[int, dict[str, list[Any]]]:
    """파일 번호 → {'키\\t해시': [최종 문서 id, 첫 출현 파일 번호, 첫 출현 행 번호]} (mrc016 등록부와 같은 규칙, 청크마다 제 파일 몫만 받음)."""
    prefix = H.common_prefix(params.inputs)
    jobs = [(f["disk"], H.rel_of(f["rel"], prefix), params.adapter, params.source, f.get("split"), params.origin_method, params.origin_model,
             params.reference_text, f["n_read"], f["raw_id"], f["rel"], getattr(params, "empty_message", None)) for f in files]
    scans = None
    if workers > 1 and len(jobs) > 1:
        try:
            with ProcessPoolExecutor(max_workers=min(workers, len(jobs))) as ex:
                scans = list(ex.map(scan_file, jobs, chunksize=1))
        except (OSError, BrokenProcessPool):
            scans = None
    if scans is None:
        scans = [scan_file(j) for j in jobs]
    reg: dict[str, list[Any]] = {}
    variants: dict[str, int] = {}
    per: dict[int, dict[str, list[Any]]] = {}
    for fi, rows in enumerate(scans):
        for ri, key, h in rows:
            k = f"{key}\t{h}"
            if k not in reg:
                n = variants.get(key, 0) + 1
                variants[key] = n
                base = f"{params.source}:{key}"
                reg[k] = [base if n == 1 else f"{base}:{n}", fi, ri]
            per.setdefault(fi, {})[k] = reg[k]
    return per


def jobs_extra(params: Any) -> dict[str, Any]:
    return {"reference_text": getattr(params, "reference_text", None), "empty_message": getattr(params, "empty_message", None)}


# ── 청크(파일 하나) ─────────────────────────────────────────────────────────
def process_chunk(job: dict[str, Any]) -> dict[str, Any]:
    from .adapters.common import DocOut, nfc_class
    from .register import body_hash, finalize_doc

    stage, adapter, source = job["stage"], job["adapter"], job["source"]
    f = job["file"]
    path = Path(f["disk"])
    rel = H.rel_of(f["rel"], job["prefix"])
    raw_id, raw_sha = f["raw_id"], f["raw_sha"]
    reg: dict[str, list[Any]] = job["registry"]
    fi = job["file_index"]
    t_chunk = time.monotonic()
    t_parse = time.perf_counter()
    shape, rows, fctx = _open(path, adapter)
    parse_s = time.perf_counter() - t_parse
    docs: list[dict[str, Any]] = []
    recs: list[dict[str, Any]] = []
    parse_errors: list[list[str]] = []
    agg: Counter = Counter()
    by_kind: Counter = Counter()
    chars_kind: Counter = Counter()
    nfc_cls: Counter = Counter()
    roles: Counter = Counter()
    hashes: list[str] = []
    st = {"records": 0, "nfc_records": 0, "source_chars": 0, "collisions": 0, "embedded": 0, "embedded_without_items": 0, "items_read": 0,
          "with_output": 0, "without_output": 0}
    ctx_job = {"source": source, "origin_method": job["origin_method"], "origin_model": job["origin_model"], "reference_text": job.get("reference_text"),
               "empty_message": job.get("empty_message")}
    for ri, row in enumerate(rows[:job["stop"]]):
        st["records"] += 1
        try:
            b = QA.build(ctx_of(ctx_job, f, rel, shape, fctx, ri), row)
        except H.RowError as e:
            parse_errors.append([f"{raw_id}#{ri + 1}", str(e)[:200]])
            continue
        agg.update(b.notes)
        final: dict[str, str] = {}
        owned = 0
        for d in b.docs:
            entry = reg[f"{d.key}\t{QA.doc_hash(d.text)}"]
            final[d.base_id(source)] = entry[0]
            if stage == "text" and (entry[1], entry[2]) == (fi, ri):
                owned += 1
                st["collisions"] += entry[0] != d.base_id(source)
                out = finalize_doc(DocOut(id=entry[0], doc_kind=d.kind, text=d.text, src=d.src, ctx=d.ctx, is_main=d.role == "corpus", doc_role=d.role),
                                   source=source, adapter=adapter, raw_id=raw_id, raw_sha=raw_sha, join_vals=None, origin=job.get("doc_origin"))
                docs.append(out)
                by_kind[d.kind] += 1
                chars_kind[d.kind] += len(d.text)
                roles[d.role] += 1
                st["source_chars"] += d.ctx.source_chars
                if d.ctx.nfc_classes:
                    st["nfc_records"] += 1
                    nfc_cls[nfc_class(d.ctx.nfc_classes)] += 1
                h = body_hash(out["text"], out["metadata"]["render"]["dialect"])
                if h:
                    hashes.append(h)
        for r in b.recs:   # 기록이 가리키는 문서 id 를 최종 id 로(본문이 다른 변형이면 :N)
            dr = r.get("doc_ref")
            if dr and dr["doc_id"] in final:
                dr["doc_id"] = final[dr["doc_id"]]
            for m in (r.get("dialogue") or {}).get("messages") or []:
                for rf in m["refs"]:
                    if rf.get("doc_id") in final:
                        rf["doc_id"] = final[rf["doc_id"]]
        st["embedded"] += sum(1 for d in b.docs if d.role == "qa_context")   # QA 기록 안 지문 단위의 출현(한 행에서 같은 문서는 한 번)
        st["embedded_without_items"] += int(b.notes.get("context_without_items", 0))
        if stage == "text":
            st["with_output" if owned else "without_output"] += 1
        else:
            recs.extend(b.recs)
            st["items_read"] += len(b.recs)
            st["with_output" if (b.recs or b.docs) else "without_output"] += 1
    out_path = Path(job["out"])
    base = {"records": st["records"], "parse_errors": parse_errors, "parse_s": parse_s, "t_first": t_chunk + parse_s,
            "with_output": st["with_output"], "without_output": st["without_output"], "language_excluded": 0, "declared_ids": []}
    if stage == "text":
        docs.sort(key=lambda r: r["id"])
        write_jsonl_zst(out_path, docs)
        flags: Counter = Counter()
        for r in docs:
            flags.update(r["metadata"]["triage"]["flags"])
        return {**base, "documents": len(docs), "by_kind": dict(by_kind), "chars_kind": dict(chars_kind), "excl": {}, "flags": dict(flags),
                "nfc_records": st["nfc_records"], "nfc_classes": dict(nfc_cls), "source_chars": st["source_chars"], "annex_fallback": 0,
                "amend_moved": 0, "collisions": st["collisions"], "stats": dict(agg), "hashes": hashes, "current_ids": [], "join_missing": 0,
                "join_empty": {}, "join_used": False, "roles": dict(roles), "embedded": st["embedded"],
                "embedded_without_items": st["embedded_without_items"]}
    om = job.get("origin") or {}
    third = om.get("third_party_excerpt") or []
    for r in recs:
        Q.apply_origin(r, origin_method=job["origin_method"], origin_parts=om.get("origin_parts"), review=om.get("review"), third_party=third,
                       third_party_docs="context" in third)
    write_jsonl_zst(out_path, recs)   # 원천 순서(병합이 id 겹침 접미사를 원천 순서로 매김)
    return {**base, "qa_records": len(recs), "items_read": st["items_read"], "side": dict.fromkeys(QA_SIDE, 0),
            "lang_index": {}, "lang_script": {}}
