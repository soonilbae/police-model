# ruff: noqa: PLC0415, N812 — register·hfflow 와의 순환 import 회피, H·J = 모듈 별칭 관례
"""`json_records` 문서 모양의 text 단계 — docs/tools/ingest.md §19 (계약 판 14).

hfflow 와 같은 틀(청크마다 디스크에 결과 + receipt)이되 청크 = 파일 하나(JSON 은 파일 전체를 파싱해야 하므로 — 행 단위 표본이면 앞 M 개만 문서로).
청크 전에 부모 프로세스가 한 번 훑는다(`registries`, 파일 병렬):
- 문서 id 겹침(원천 ID 가 유일하지 않은 말뭉치): 겹치는 id 는 원천 순서로 둘째부터 `:2`… (replay 와 같은 규칙, 문서를 내지 않는 레코드는 순번을 먹지 않음)
- 재배열 판 중복(paragraph_sentences): 이 실행이 등록한 `unscramble` 파일의 문단과 글이 같은 numbered 문단은 문서로 내지 않고 장부
  `records_excluded.duplicate_record` 로 센다(§19.2). 표본 실행이면 고른 파일·읽은 레코드끼리만 맞춰 본다.
"""
from __future__ import annotations

import time
from array import array
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path
from typing import Any

from .adapters import hfdata as H
from .adapters import jsonrec as J
from .chunkerr import IdAmbiguous, InputReadError
from .shards import write_jsonl_zst


def id_fields_of(params: Any) -> list[tuple[str, bool]]:
    return [(f.field, f.nullable) for f in params.id_fields]


def doc_kind_of(params: Any) -> str:
    return params.id_fields[0].doc_kind if params.id_fields else J.DOC_KIND_FALLBACK


def plan(params: Any, raw_entries: dict[str, dict[str, Any]], corpus: Path) -> list[dict[str, Any]]:
    """문서를 낼 원천 파일(raw 판정을 통과한 것, raw id 순). 파일을 읽지 않는다 — 모양은 읽는 쪽이 파일에서 정함.
    n_read = 행 단위 표본이면 M, 아니면 None(전부)."""
    from .qaflow import plan_files

    m = (params.sample or {}).get("rows_per_file") if params.sample else None
    return [{**f, "subset": None, "shape": None, "n_total": None, "n_read": m} for f in plan_files(params, corpus, raw_entries)]


# ── 파일 하나의 모양·레코드 ────────────────────────────────────────────────────
def _open(path: Path) -> tuple[str, list[Any], dict[str, Any]]:
    try:
        doc = J.load(path)
    except Exception as e:  # noqa: BLE001
        raise InputReadError(f"{path}: {type(e).__name__}: {str(e)[:150]}") from e
    shape, rows, ff = J.classify(doc)
    if shape is None:
        raise InputReadError(f"{path}: 모양이 json_records 표 밖(raw 단계가 통과시킨 뒤 바뀐 파일)")
    return shape, rows or [], ff


def scan_file(args: tuple) -> dict[str, Any]:
    """1차 훑기(워커) — 파일 하나의 문서를 낼 레코드마다 (위치, id 해시[, 글 해시]). positions 가 있으면 그 위치의 id 문자열도 낸다(2차)."""
    disk, rel, stop, source, doc_kind, id_fields, positions, title_scope = args
    shape, rows, ff = _open(Path(disk))
    subset = J.book_subset(rel) if shape == "paragraph_sentences" else None
    pos_a, id_a, th_a = array("I"), array("Q"), array("Q")
    nat: list[tuple[int, int, int]] = []   # (위치, 앞부분 해시, 꼬리 번호) — 「id 가 X:N 꼴」인 원래 id
    strings: dict[int, str] = {}
    for pos, row in J.iter_records(shape, rows, ff, 0, stop):
        if isinstance(row, H.BadRecord):
            continue
        try:
            d, _why = J.build_doc(source=source, shape=shape, row=row, doc_kind=doc_kind, id_fields=id_fields, subset=subset, title_scope=title_scope)
        except H.RowError:
            continue
        if d is None:
            continue
        pos_a.append(pos)
        id_a.append(_stable(d.id))
        th_a.append(J.text_hash(d.text) if shape == "paragraph_sentences" else 0)
        head, _, tail = d.id.rpartition(":")
        if tail.isdigit():
            nat.append((pos, _stable(head), int(tail)))
        if positions is not None and pos in positions:
            strings[pos] = d.id
    return {"shape": shape, "subset": subset, "pos": pos_a.tobytes(), "ids": id_a.tobytes(), "th": th_a.tobytes(), "nat": nat,
            "strings": strings}


def _arr(code: str, raw: bytes) -> array:
    a = array(code)
    a.frombytes(raw)
    return a


def _stable(s: str) -> int:
    """프로세스 사이에 비교할 수 있는 안정 해시(여덟 바이트 blake2b) — 내장 hash() 는 프로세스마다 다르다."""
    return J.text_hash(s)


def _scan_job(files: list[dict[str, Any]], params: Any, prefix: str, positions: dict[int, set[int]] | None, only: list[int] | None,
              workers: int) -> dict[int, dict[str, Any]]:
    src, kind, idf = params.source, doc_kind_of(params), id_fields_of(params)
    idxs = list(range(len(files))) if only is None else only
    jobs = [(files[i]["disk"], H.rel_of(files[i]["rel"], prefix), files[i]["n_read"], src, kind, idf,
             (positions or {}).get(i), params.title_case_scope) for i in idxs]
    res = None
    if workers > 1 and len(jobs) > 1:
        try:
            with ProcessPoolExecutor(max_workers=min(workers, len(jobs))) as ex:
                res = list(ex.map(scan_file, jobs, chunksize=1))
        except (OSError, BrokenProcessPool):   # 소켓이 막힌 오프라인 환경 등에서 프로세스 풀을 못 열면 한 프로세스로
            res = None
    if res is None:
        res = [scan_file(j) for j in jobs]
    return dict(zip(idxs, res, strict=True))


def build_registries(params: Any, files: list[dict[str, Any]], workers: int) -> dict[str, Any]:
    prefix = H.common_prefix(params.inputs)
    first = _scan_job(files, params, prefix, None, None, workers)
    # 재배열 판 중복 — unscramble 문단 글 해시 집합과 numbered 문단 대조
    uns: set[int] = set()
    for r in first.values():
        if r["subset"] == J.UNSCRAMBLE:
            uns.update(_arr("Q", r["th"]))
    skip: dict[int, list[int]] = {}
    ids_by_file: dict[int, tuple[array, array]] = {}
    n_dup = 0
    for fi, r in first.items():
        pos, ids, th = _arr("I", r["pos"]), _arr("Q", r["ids"]), _arr("Q", r["th"])
        if r["subset"] == J.NUMBERED and uns:
            keep_p, keep_i, sk = array("I"), array("Q"), []
            for p, i, t in zip(pos, ids, th, strict=True):
                if t in uns:
                    sk.append(p)
                else:
                    keep_p.append(p)
                    keep_i.append(i)
            if sk:
                skip[fi] = sk
                n_dup += len(sk)
            pos, ids = keep_p, keep_i
        ids_by_file[fi] = (pos, ids)
    # id 겹침 — 모든 id 해시에서 두 번 이상 나온 것(해시 충돌 가능이라 후보)
    seen: set[int] = set()
    cand: set[int] = set()
    for _fi, (_p, ids) in ids_by_file.items():
        for h in ids:
            (cand if h in seen else seen).add(h)
    seen.clear()
    nat_cand = [(fi, p, h, n) for fi, r in first.items() for (p, h, n) in r["nat"]]
    reg: dict[int, dict[int, int]] = {}
    if cand or any(h in cand for _fi, _p, h, _n in nat_cand):
        want: dict[int, set[int]] = {}
        for fi, (pos, ids) in ids_by_file.items():
            ps = {p for p, h in zip(pos, ids, strict=True) if h in cand}
            ps |= {p for f2, p, h, _n in nat_cand if f2 == fi and h in cand}
            if ps:
                want[fi] = ps
        second = _scan_job(files, params, prefix, want, sorted(want), workers)
        occ: dict[str, list[tuple[int, int]]] = {}
        skipped = {fi: set(v) for fi, v in skip.items()}
        for fi in sorted(want):
            for p, did in sorted(second[fi]["strings"].items()):
                if p in skipped.get(fi, ()):
                    continue
                occ.setdefault(did, []).append((fi, p))
        top: dict[str, int] = {}
        for did, lst in occ.items():
            if len(lst) < 2:
                continue
            for n, (fi, p) in enumerate(lst, start=1):
                if n >= 2:
                    reg.setdefault(fi, {})[p] = n
                    top[did] = n
        for fi, p, _h, n in nat_cand:   # 계약 판 12 ⑤ 나 — 겹침 접미사를 붙인 id 가 다른 레코드의 원래 id 와 같으면 모호
            did = second.get(fi, {}).get("strings", {}).get(p)
            if did is None or p in skipped.get(fi, ()):
                continue
            head = did.rpartition(":")[0]
            if top.get(head, 0) >= n >= 2:
                raise IdAmbiguous(f"겹침 접미사를 붙인 id {head}:{n} 가 다른 레코드의 원래 id {did} 와 같음")
    return {"dups": reg, "skip": skip, "stats": {"duplicate_records": n_dup, "unscramble_hashes": len(uns)}}


def jobs_extra(reg: dict[str, Any], fi: int) -> dict[str, Any]:
    return {"dups": {str(p): n for p, n in reg["dups"].get(fi, {}).items()}, "skip": sorted(reg["skip"].get(fi, []))}


# ── 청크(파일 하나) ─────────────────────────────────────────────────────────
def process_chunk(job: dict[str, Any]) -> dict[str, Any]:
    """파일 하나 → 문서 청크 파일 + 집계(receipt 본문). hfflow.process_hf_chunk 의 text 단계와 같은 receipt 모양."""
    from .adapters.common import nfc_class
    from .register import body_hash, finalize_doc

    source, adapter = job["source"], job["adapter"]
    f = job["file"]
    path = Path(f["disk"])
    rel = H.rel_of(f["rel"], job["prefix"])
    raw_id, raw_sha = f["raw_id"], f["raw_sha"]
    id_fields = [(a, b) for a, b in job["id_fields_nullable"]]
    docs: list[dict[str, Any]] = []
    parse_errors: list[list[str]] = []
    by_kind: Counter = Counter()
    chars_kind: Counter = Counter()
    nfc_cls: Counter = Counter()
    roles: Counter = Counter()
    stats: Counter = Counter()
    hashes: list[str] = []
    st = {"records": 0, "nfc_records": 0, "source_chars": 0, "collisions": 0, "with_output": 0, "without_output": 0, "dup_records": 0}
    t_chunk = time.monotonic()
    t_parse = time.perf_counter()
    shape, rows, ff = _open(path)
    parse_s = time.perf_counter() - t_parse   # 판 15(§21.4): 파일 통째 파싱 시간 — 외삽이 파싱 몫(바이트 비)과 짓기 몫(행 비)을 가름
    subset = J.book_subset(rel) if shape == "paragraph_sentences" else None
    skip = set(job.get("skip") or ())
    dups = {int(k): v for k, v in (job.get("dups") or {}).items()}
    for pos, row in J.iter_records(shape, rows, ff, job["start"], job["stop"]):
        st["records"] += 1
        if isinstance(row, H.BadRecord):
            parse_errors.append([f"{raw_id}#{pos}", row.reason[:200]])
            continue
        try:
            d, why = J.build_doc(source=source, shape=shape, row=row, doc_kind=job["doc_kind"], id_fields=id_fields, subset=subset,
                                 title_scope=job.get("title_scope"))
        except H.RowError as e:
            parse_errors.append([f"{raw_id}#{pos}", str(e)[:200]])
            continue
        if d is None:
            st["without_output"] += 1
            if why == "title_case":
                stats["title_case_excluded"] += 1
            continue
        if pos in skip:
            st["dup_records"] += 1
            continue
        o = dups.get(pos)
        if o:
            d.id = f"{d.id}:{o}"
            st["collisions"] += 1
        origin = job.get("doc_origin")
        ro = J.record_origin(d.src)
        if ro is not None:
            origin = {**(origin or {}), "origin_method": ro}
        out = finalize_doc(d, source=source, adapter=adapter, raw_id=raw_id, raw_sha=raw_sha, join_vals=None, origin=origin)
        docs.append(out)
        by_kind[d.doc_kind] += 1
        chars_kind[d.doc_kind] += len(d.text)
        roles[d.doc_role] += 1
        st["source_chars"] += d.ctx.source_chars
        st["with_output"] += 1
        if d.ctx.nfc_classes:
            st["nfc_records"] += 1
            nfc_cls[nfc_class(d.ctx.nfc_classes)] += 1
        h = body_hash(out["text"], out["metadata"]["render"]["dialect"])
        if h:
            hashes.append(h)
    docs.sort(key=lambda r: r["id"])
    write_jsonl_zst(Path(job["out"]), docs)
    flags: Counter = Counter()
    for r in docs:
        flags.update(r["metadata"]["triage"]["flags"])
    return {"records": st["records"], "parse_errors": parse_errors, "documents": len(docs), "by_kind": dict(by_kind),
            "chars_kind": dict(chars_kind), "excl": {}, "flags": dict(flags), "nfc_records": st["nfc_records"],
            "nfc_classes": dict(nfc_cls), "source_chars": st["source_chars"], "annex_fallback": 0, "amend_moved": 0,
            "collisions": st["collisions"], "stats": dict(stats), "hashes": hashes, "current_ids": [], "join_missing": 0,
            "join_empty": {}, "join_used": False, "roles": dict(roles), "embedded": 0, "embedded_without_items": 0,
            "with_output": st["with_output"], "without_output": st["without_output"], "language_excluded": 0,
            "dup_records": st["dup_records"], "parse_s": parse_s, "t_first": t_chunk + parse_s}

