# ruff: noqa: PLC0415, N812 — register·checks 와의 순환 import 회피, Q = qa 관례
"""일반 분야 공개 데이터 어댑터 여섯 개의 text·qa 단계 — docs/tools/ingest.md §14 (계약 판 9).

qaflow 와 같은 틀(청크마다 디스크에 결과 + receipt, 다시 돌리면 끝난 청크는 건너뜀)을 따르되 **청크가 (파일, 레코드 구간)** 이다 —
한 원천 파일에 레코드가 수백만이고(FineWeb-2) 행 단위 표본(sample.rows_per_file, §14.4)이 구간을 앞 M 개로 자르기 때문이다.
parquet 은 행 그룹 경계로 나눠 한 번에 행 그룹 하나만 읽는다.

- 레코드 위치(§14.2 ①) = 그 파일 안 원천 순서(1 부터). 청크 구간 [start, stop) 은 0 부터.
- 원천 ID 가 있으나 유일하지 않은 문서 id(replay)는 `id_registry` 가 청크 전에 정한다(원천 순서로 둘째부터 `:2`…) — 청크는 서로의 id 를 모르므로.
  QA 기록 id 의 겹침은 qaflow.merge_qa 가 원천 순서로 매김(oasst2 가 없는 id 는 없고, nemotron_safety 의 id 는 겹침).
"""
from __future__ import annotations

import re
import time
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

from . import benchchecks as BC
from . import jsonflow, jsonqaflow
from . import qa as Q
from .adapters import benchitems as B
from .adapters import hfdata as H
from .adapters import jsonqa as QAD
from .adapters import jsonrec as J
from .chunkerr import IdAmbiguous
from .params import SUBSETS
from .shards import write_jsonl_zst

HF_ROWS_PER_CHUNK = 50_000   # 청크 수 = 병합이 한꺼번에 여는 파일 수(ulimit -n 기본 1,024 안쪽: FineWeb-2 전체 ≈ 400)
QA_SIDE = ("offset_invalid", "m_mapped", "m_searched", "span_failed", "span_verified")
LANG_INDEX_COUNTS = ("judged", "matched_one", "matched_multi", "unmatched", "emitted")   # measure ingest.qa_language_index 의 청크 합산 칸
LANG_SCRIPT_COUNTS = ("judged", "no_letters", "below_ratio", "emitted")   # measure ingest.qa_language_script 의 청크 합산 칸(records_judged·no_letters·below_ratio·emitted)


def rows_limit(params: Any) -> int | None:
    return (params.sample or {}).get("rows_per_file") if params.sample else None


def plan(params: Any, corpus: Path, raw_entries: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """문서·QA 를 낼 원천 파일(raw 판정을 통과한 것, raw id 순) + 파일 단위 서술(하위·모양·split)·읽을 레코드 수.
    n_total = 원천 레코드 수(parquet 꼬리·jsonl 비지 않은 줄·JSON 배열 길이), n_read = min(n_total, rows_per_file)."""
    from .qaflow import plan_files

    if params.adapter == J.ADAPTER:   # 판 14: 파일을 읽지 않음 — 모양은 읽는 쪽(청크·훑기)이 파일에서 정함
        return jsonflow.plan(params, raw_entries, corpus)
    if params.adapter in QAD.ADAPTERS:   # 판 16: 같은 틀
        return jsonqaflow.plan(params, raw_entries, corpus)
    out = []
    m = rows_limit(params)
    closed = SUBSETS.get(params.adapter, ((), ()))[1]
    prefix = H.common_prefix(params.inputs)
    for f in plan_files(params, corpus, raw_entries):
        p = Path(f["disk"])
        if params.adapter == B.ADAPTER:   # 판 13: 하위 = 원천 공통 접두를 뗀 경로에서 확장자를 뗀 것, 모양 = 열 집합(합집합)
            d = B.describe_file(p, H.rel_of(f["rel"], prefix))
            n, err = B.count_records(p)
        else:
            d = H.describe_file(params.adapter, p, closed)
            n, err = H.count_records(p)
        if d["err"] or err:   # raw 단계가 parse_error 로 표시해 plan_files 가 걸렀어야 함 — 바뀐 파일 방어
            continue
        out.append({**f, "subset": d["subset"], "shape": d["shape"], "split": d["split"], "n_total": n,
                    "n_read": min(n, m) if m else n, **({"cols": d["cols"]} if params.adapter == B.ADAPTER else {})})
    return out


def _id_fields(params: Any) -> list[str]:
    return [f.field for f in params.id_fields]


def _doc_kind(params: Any) -> str:
    return params.id_fields[0].doc_kind if params.id_fields else ""


def id_registry(params: Any, files: list[dict[str, Any]], workers: int = 1) -> Any:
    """replay 문서 id 의 겹침 접미사 — {파일 번호: {위치(1 부터): 순번(2…)}}. 원천 순서(파일 순서 → 행 순서)로 둘째 문서부터.
    id 열만 두 번 읽는다(열 선택) — 1차: 겹침 후보 해시 모으기, 2차: 후보의 (파일, 위치, id) 를 모아 실제 문자열로 확인한 뒤
    후보 행의 본문이 공백뿐인지(문서를 내지 않음) 그 행만 다시 읽어 순번에서 뺌."""
    if params.adapter == J.ADAPTER:   # 판 14: 겹침 접미사 + 재배열 판 중복 위치(jsonflow.build_registries) — 파일 병렬 훑기
        return jsonflow.build_registries(params, files, workers)
    if params.adapter in QAD.ADAPTERS:   # 판 16: 문서 id 의 주인·변형(파일 번호 → 등록부)
        return jsonqaflow.build_registry(params, files, workers)
    if params.adapter != "replay":
        return {}
    cols = _id_fields(params)
    src = params.source

    def ids(fi: int) -> Any:
        f = files[fi]
        for pos, row in H.read_slice(Path(f["disk"]), 0, f["n_read"], cols):
            if isinstance(row, H.BadRecord):
                continue
            yield pos, H.doc_id(src, cols, row)   # 계약 판 12 ⑤ 가 — 앞 칸 값에 ':' 가 있으면 IdAmbiguous

    seen: set[int] = set()
    cand: set[int] = set()
    for fi in range(len(files)):
        for _pos, did in ids(fi):
            h = hash(did)
            (cand if h in seen else seen).add(h)
    if not cand:
        return {}
    seen.clear()
    occ: dict[str, list[tuple[int, int]]] = {}
    natural: list[tuple[str, int, str]] = []   # 계약 판 12 ⑤ 나 — 겹치는 id X 의 겹침 접미사 X:N 꼴인 「원래 id」(같은 id 로 만나면 모호)
    for fi in range(len(files)):
        for pos, did in ids(fi):
            if hash(did) in cand:
                occ.setdefault(did, []).append((fi, pos))
            head, _, tail = did.rpartition(":")
            if tail.isdigit() and hash(head) in cand:
                natural.append((head, int(tail), did))
    reg: dict[int, dict[int, int]] = {}
    top: dict[str, int] = {}   # 겹치는 id → 매긴 가장 큰 순번
    for did, lst in occ.items():
        if len(lst) < 2:
            continue
        n = 0
        for fi, pos in lst:   # 원천 순서(파일 순서 → 행 순서)
            row = next(iter(H.read_slice(Path(files[fi]["disk"]), pos - 1, pos, ["text"])), None)
            if row is None or isinstance(row[1], H.BadRecord) or not H.nonblank(row[1].get("text")):
                continue   # 문서를 내지 않는 행은 순번을 먹지 않음
            n += 1
            if n >= 2:
                reg.setdefault(fi, {})[pos] = n
                top[did] = n
    for head, num, did in natural:
        if top.get(head, 0) >= num >= 2:
            raise IdAmbiguous(f"겹침 접미사를 붙인 id {head}:{num} 가 다른 레코드의 원래 id {did} 와 같음")
    return reg


def jobs_for(stage: str, params: Any, files: list[dict[str, Any]], chunk_dir: Path,
             registry: dict[int, dict[int, int]] | None, lang_index: dict[bytes, Any] | None = None
             ) -> list[tuple[str, dict[str, Any]]]:
    from .qaflow import doc_origin, origin_params

    prefix = H.common_prefix(params.inputs)
    base = {"stage": stage, "adapter": params.adapter, "source": params.source, "origin_method": params.origin_method,
            "origin_model": params.origin_model, "origin": origin_params(params), "doc_origin": doc_origin(params),
            "prefix": prefix, "id_fields": _id_fields(params), "doc_kind": _doc_kind(params),
            "languages": list(params.languages_allowed) if params.languages_allowed is not None else None,
            "declared": sorted(x.id for x in params.record_exclusions) if params.adapter == B.ADAPTER else []}   # 판 15(§21.2)
    if params.adapter == B.ADAPTER and params.record_filters:   # 판 19(§25): 원천 칸 거름 — 있을 때만 청크에 실음(없는 run 의 청크 서명 불변)
        base["filters"] = [x.model_dump(mode="json") for x in params.record_filters]
    out: list[tuple[str, dict[str, Any]]] = []
    if params.adapter == J.ADAPTER:   # 판 14: 청크 = 파일 하나(JSON 은 통째 파싱), 레코드 구간 [0, 행 상한)
        base = {**base, "id_fields_nullable": [[f.field, f.nullable] for f in params.id_fields], "title_scope": params.title_case_scope}
        for fi, f in enumerate(files):
            if f["n_read"] == 0:
                continue
            name = f"f{fi:04d}_c00000"
            out.append((name, {**base, "file": f, "start": 0, "stop": f["n_read"], **jsonflow.jobs_extra(registry or {"dups": {}, "skip": {}}, fi),
                               "out": str(chunk_dir / f"{name}.jsonl.zst")}))
        return out
    if params.adapter in QAD.ADAPTERS:   # 판 16: 청크 = 파일 하나(JSON 통째 파싱), 행 구간 [0, 행 상한)
        for fi, f in enumerate(files):
            if f["n_read"] == 0:
                continue
            name = f"f{fi:04d}_c00000"
            out.append((name, {**base, "file": f, "file_index": fi, "start": 0, "stop": f["n_read"], **jsonqaflow.jobs_extra(params),
                               "registry": (registry or {}).get(fi, {}), "out": str(chunk_dir / f"{name}.jsonl.zst")}))
        return out
    for fi, f in enumerate(files):
        p = Path(f["disk"])
        if params.adapter == "oasst2" or H.fmt_of(p) == "json":
            ranges = [(0, f["n_read"])] if f["n_read"] else []
        else:
            ranges = H.chunk_ranges(p, f["n_read"], HF_ROWS_PER_CHUNK)
        dups = (registry or {}).get(fi, {})
        for ci, (a, b) in enumerate(ranges):
            name = f"f{fi:04d}_c{ci:05d}"
            part_dups = {pos: o for pos, o in dups.items() if a < pos <= b}
            job = {**base, "file": f, "start": a, "stop": b, "dups": part_dups, "out": str(chunk_dir / f"{name}.jsonl.zst")}
            li = params.language_index
            if f["subset"] in params.language_script_subsets:   # 판 12(§17.5): 글자 기준 — 대상 하위 청크만 허용 글자 종류를 받음(서명에 듦)
                job["scripts"] = H.scripts_for(params.languages_allowed)
            if lang_index is not None and li is not None and f["subset"] in li.subsets:   # 판 11(§16.4): 대상 하위 청크만 색인을 받음
                job["lang_map"] = lang_index   # 청크 서명(재개)에는 들지 않음 — lang_sig(색인 파일 sha256·열)가 대신
                job["lang_sig"] = [list(li.sha256), li.key_column, li.language_column]
            out.append((name, job))
    return out


def _mark(it: Any, box: list[float | None]) -> Any:
    """반복자의 첫 항목이 나온 시각(= 첫 레코드를 처리하기 시작한 시각)을 box[0] 에 적음(이미 있으면 그대로) — 판 15 §21.4 t1."""
    for x in it:
        if box[0] is None:
            box[0] = time.monotonic()
        yield x


def _prelude(t_chunk: float, box: list[float | None]) -> float:
    """청크 시작~첫 레코드 처리 시작 = 읽기 몫(JSON 통째 파싱·parquet 행 그룹 통째 읽기 — 파일 바이트에 비례, 판 15 D2-0276 §21.4)."""
    return (box[0] - t_chunk) if box[0] is not None else 0.0


def process_hf_chunk(job: dict[str, Any]) -> dict[str, Any]:
    """청크 하나(워커 프로세스) — stage = text 면 문서, qa 면 QA 기록을 파일로 쓰고 집계(receipt 본문)를 돌려준다."""
    from .adapters.common import nfc_class
    from .register import body_hash, finalize_doc

    t_chunk = time.monotonic()
    if job["adapter"] == J.ADAPTER:   # 판 14
        return jsonflow.process_chunk(job)
    if job["adapter"] in QAD.ADAPTERS:   # 판 16
        return jsonqaflow.process_chunk(job)
    stage, adapter, source = job["stage"], job["adapter"], job["source"]
    f = job["file"]
    path = Path(f["disk"])
    rel = H.rel_of(f["rel"], job["prefix"])
    shape, subset, split = f["shape"], f["subset"], f["split"]
    raw_id, raw_sha = f["raw_id"], f["raw_sha"]
    docs: list[dict[str, Any]] = []
    recs: list[dict[str, Any]] = []
    parse_errors: list[list[str]] = []
    agg: Counter = Counter()
    by_kind: Counter = Counter()
    chars_kind: Counter = Counter()
    excl: Counter = Counter()
    nfc_cls: Counter = Counter()
    roles: Counter = Counter()
    hashes: list[str] = []
    st = {"records": 0, "nfc_records": 0, "source_chars": 0, "collisions": 0, "embedded": 0, "items_read": 0,
          "with_output": 0, "without_output": 0, "language_excluded": 0}
    tbox: list[float | None] = [None]   # 판 15(§21.4): 이 청크가 첫 레코드를 처리하기 시작한 시각(time.monotonic) — 영수증 t_first
    declared_ids: list[str] = []   # 판 15: 이 청크에서 선언한 기록 제외로 뺀 src_item_id
    filtered: dict[str, int] = {}   # 판 19: 그중 원천 칸 거름으로 뺀 것 → 규칙 번호
    langs = job.get("languages")
    li_st: Counter = Counter()   # 판 11 qa_language_index 의 청크 몫
    sc_st: Counter = Counter()   # 판 12 qa_language_script 의 청크 몫
    scripts = job.get("scripts")
    start, stop = job["start"], job["stop"]
    origin, model = job["origin_method"], job["origin_model"]
    kw = {"source": source, "origin_method": origin, "origin_model": model, "raw_id": raw_id, "raw_sha": raw_sha}

    def add_doc(d: Any, pos: int) -> None:
        o = job["dups"].get(pos) or job["dups"].get(str(pos))
        if o:
            d.id = f"{d.id}:{o}"
            st["collisions"] += 1
        row = finalize_doc(d, source=source, adapter=adapter, raw_id=raw_id, raw_sha=raw_sha, join_vals=None,
                           origin=job.get("doc_origin"))
        docs.append(row)
        by_kind[d.doc_kind] += 1
        chars_kind[d.doc_kind] += len(d.text)
        roles[d.doc_role] += 1
        st["source_chars"] += d.ctx.source_chars
        if d.ctx.nfc_classes:
            st["nfc_records"] += 1
            nfc_cls[nfc_class(d.ctx.nfc_classes)] += 1
        if d.exclude_reason:
            excl[d.exclude_reason] += 1
        h = body_hash(row["text"], row["metadata"]["render"]["dialect"])
        if h:
            hashes.append(h)

    def err(pos: int, why: str) -> None:
        parse_errors.append([f"{raw_id}#{pos}", why[:200]])

    # text 단계의 지문 문서는 dolly 꼴만 — 그 밖의 모양은 문서가 없고 모든 행이 QA 기록을 냄(행을 읽지 않음)
    if adapter == "hf_sft_pairs" and stage == "text" and shape != H.PAIRS_DOC_SHAPE:
        # 문서를 내지 않는 모양 — 레코드는 모두 문서 0(records_without_output). 언어 허용 목록이 있으면 언어 칸만 읽어 밖의 수를 셈(판 10)
        n = stop - start
        st["records"] = n
        if langs is not None and shape == H.LANGUAGE_SHAPE:
            for pos, row in _mark(H.read_slice(path, start, stop, [H.LANGUAGE_COLUMN, *H.BODY_COLUMNS[shape]]), tbox):   # 형식(본문 칸의 형) → 언어 순(§17.5)
                if isinstance(row, H.BadRecord):
                    err(pos, row.reason)
                elif not H.body_ok(shape, row):
                    err(pos, "본문 칸의 값이 문자열이 아님")
                elif not H.lang_ok(row.get(H.LANGUAGE_COLUMN), langs):
                    st["language_excluded"] += 1
                    continue
                else:
                    st["without_output"] += 1
        else:
            st["without_output"] = n
    elif adapter == B.ADAPTER:   # 판 13(§18.3): 행 하나 → QA 기록 + (지문이 있으면) 지문 문서. text 단계도 기록 전체를 검증해 문서는 기록이 서는 행에서만 냄(고아 지문 방지)
        seen_docs: set[str] = set()
        decl = set(job.get("declared") or ())
        filters = job.get("filters") or []
        for pos, row in _mark(B.read_slice(path, start, stop, None), tbox):
            st["records"] += 1
            if isinstance(row, H.BadRecord):
                err(pos, row.reason)
                continue
            try:
                item = B.build(source=source, shape=shape, cols=f["cols"], row=row, rel=rel, pos=pos, split=split,
                               origin_method=origin, origin_model=model, raw_id=raw_id, raw_sha=raw_sha)
            except H.RowError as e:
                err(pos, str(e))
                continue
            if item.rec["metadata"]["src_item_id"] in decl:   # 판 15(§21.2): 선언한 기록 제외 — 기록도 지문 문서도 안 냄, 장부 declared
                declared_ids.append(item.rec["metadata"]["src_item_id"])
                continue
            if filters and (fk := B.filter_hit(filters, subset, row)) is not None:   # 판 19(§25): 원천 칸 거름 — 장부 declared(규칙 번호를 함께)
                declared_ids.append(item.rec["metadata"]["src_item_id"])
                filtered[item.rec["metadata"]["src_item_id"]] = fk
                continue
            if stage == "text":
                if item.doc is None:
                    st["without_output"] += 1
                    continue
                if item.doc.id in seen_docs:   # 같은 파일 안 원천 ID 겹침 — 지문 문서 id 가 모호(기록 id 는 :N 접미사로 가르지만 doc_ref 가 문서를 못 가림)
                    raise IdAmbiguous(f"지문 문서 id {item.doc.id} 가 같은 묶음 안에서 겹침 — 원천 ID 열이 유일하지 않음")
                seen_docs.add(item.doc.id)
                st["embedded"] += 1
                add_doc(item.doc, pos)
                st["with_output"] += 1
            else:
                recs.append(item.rec)
                st["items_read"] += 1
                st["with_output"] += 1
    elif adapter == "oasst2":
        rows = []
        n_rows = 0
        for pos, r in _mark(H.read_slice(path, 0, None), tbox):
            n_rows += 1
            if isinstance(r, H.BadRecord):   # 계약 판 12 ③④: 깨진 행 = parse error 하나(조용히 버리지 않음)
                err(pos, r.reason)
            else:
                rows.append(r)
        rs, ost = H.oasst_records(source=source, rows=rows, split=split, origin_method=origin, origin_model=model,
                                  raw_id=raw_id, raw_sha=raw_sha, languages=langs)
        recs.extend(rs)
        st["records"] = n_rows
        st["items_read"], st["with_output"], st["without_output"] = ost["items"], ost["items"], ost["without"]
        st["language_excluded"] = ost["language"]
        for mid, why in ost["error_list"]:
            parse_errors.append([f"{raw_id}#{mid}", why])
    else:
        cols = ["context", "category"] if (adapter == "hf_sft_pairs" and stage == "text") else None
        for pos, row in _mark(H.read_slice(path, start, stop, cols), tbox):
            st["records"] += 1
            if isinstance(row, H.BadRecord):
                err(pos, row.reason)
                continue
            try:
                if adapter == "replay":
                    d = H.replay_doc(source=source, doc_kind=job["doc_kind"], id_fields=job["id_fields"], row=row)
                    if d is None:
                        st["without_output"] += 1
                    else:
                        add_doc(d, pos)
                        st["with_output"] += 1
                elif adapter == "hf_sft_pairs":
                    if stage == "text":
                        d = H.pairs_context_doc(source=source, rel=rel, pos=pos, row=row)
                        if d is not None:
                            st["embedded"] += 1
                            add_doc(d, pos)
                            st["with_output"] += 1   # 판 10(§12.5): text 의 낸 레코드 = 문서를 낸 레코드
                        else:
                            st["without_output"] += 1
                    else:
                        H.check_body(shape, row)   # 계약 판 12 ⑧·③④ — 형식 오류 행은 언어 판정 전에 parse error 로 셈
                        if langs is not None and shape == H.LANGUAGE_SHAPE and not H.lang_ok(row.get(H.LANGUAGE_COLUMN), langs):
                            st["language_excluded"] += 1   # 언어 허용 목록 밖 — 기록을 내지 않고 등록만(§15.2)
                            continue
                        recs.append(H.pairs_record(source=source, shape=shape, row=row, rel=rel, pos=pos, split=split,
                                                   origin_method=origin, origin_model=model, raw_id=raw_id, raw_sha=raw_sha))
                        st["items_read"] += 1
                        st["with_output"] += 1
                elif adapter == "hf_sft_chat":
                    lmap = job.get("lang_map")
                    if lmap is not None:   # 판 11(§16.4): 첫 사용자 발화가 색인 글과 같으면 그 언어를 물려받음 — 전부 목록 안이어야 냄
                        how, got = H.inherit_language(lmap, row)
                        li_st["judged"] += 1
                        li_st["matched_one" if how == "one" else "matched_multi" if how == "multi" else "unmatched"] += 1
                        if langs is not None and not H.inherit_ok(got, langs):
                            st["language_excluded"] += 1   # 일치 없음·밖의 언어 — 기록을 내지 않고 등록만
                            continue
                        li_st["emitted"] += 1
                    rec = H.chat_record(shape=shape, subset=subset, row=row, rel=rel, pos=pos, split=split, **kw)   # 형식 오류는 글자 판정보다 먼저(RowError)
                    if scripts is not None:   # 판 12(§17.5): 선호 쌍 프롬프트의 글자 — 허용 글자 비율 ≥ 0.5 일 때만 냄, 글자 없음·미달은 등록만
                        verdict = H.script_verdict(row.get("prompt"), scripts)
                        sc_st["judged"] += 1
                        if verdict != "emit":
                            sc_st["no_letters" if verdict == "no_letters" else "below_ratio"] += 1
                            st["language_excluded"] += 1
                            continue
                        sc_st["emitted"] += 1
                    recs.append(rec)
                    st["items_read"] += 1
                    st["with_output"] += 1
                elif adapter == "square":
                    recs.append(H.square_record(subset=subset, row=row, rel=rel, pos=pos, split=split, **kw))
                    st["items_read"] += 1
                    st["with_output"] += 1
                else:   # nemotron_safety
                    recs.append(H.nemotron_record(row=row, rel=rel, pos=pos, split=split, **kw))
                    st["items_read"] += 1
                    st["with_output"] += 1
            except H.RowError as e:
                err(pos, str(e))
    out = Path(job["out"])
    if stage == "text":
        docs.sort(key=lambda r: r["id"])
        write_jsonl_zst(out, docs)
        flags: Counter = Counter()
        for r in docs:
            flags.update(r["metadata"]["triage"]["flags"])
        return {"records": st["records"], "parse_errors": parse_errors, "documents": len(docs),
                "by_kind": dict(by_kind), "chars_kind": dict(chars_kind), "excl": dict(excl), "flags": dict(flags),
                "nfc_records": st["nfc_records"], "nfc_classes": dict(nfc_cls), "source_chars": st["source_chars"],
                "annex_fallback": 0, "amend_moved": 0, "collisions": st["collisions"], "stats": dict(agg),
                "hashes": hashes, "current_ids": [], "join_missing": 0, "join_empty": {}, "join_used": False,
                "roles": dict(roles), "embedded": st["embedded"], "embedded_without_items": 0,
                "with_output": st["with_output"], "without_output": st["without_output"],
                "language_excluded": st["language_excluded"], "declared_ids": declared_ids, "parse_s": _prelude(t_chunk, tbox), "t_first": tbox[0],
                **({"filtered": filtered} if filtered else {})}
    om = job.get("origin") or {}
    third = om.get("third_party_excerpt") or []
    for r in recs:
        ov = H.record_origin_override(adapter, r["metadata"]["src"])
        Q.apply_origin(r, origin_method=ov or origin, origin_parts=None if ov else om.get("origin_parts"),
                       review=om.get("review"), third_party=third, third_party_docs="context" in third)
        extra = H.marker_flags(adapter, r)   # 판 12 표식 아홉(§17.3 ⑩·§17.4) — exclude_reason 은 건드리지 않음
        if extra:
            r["triage"]["flags"] = sorted(set(r["triage"]["flags"]) | extra)
    write_jsonl_zst(out, recs)   # 원천 순서(병합이 id 겹침 접미사를 원천 순서로 매김)
    return {"records": st["records"], "parse_errors": parse_errors, "qa_records": len(recs),
            "items_read": st["items_read"], "with_output": st["with_output"], "without_output": st["without_output"],
            "language_excluded": st["language_excluded"], "declared_ids": declared_ids, "parse_s": _prelude(t_chunk, tbox), "t_first": tbox[0],
            **({"filtered": filtered} if filtered else {}),
            "side": dict.fromkeys(QA_SIDE, 0),
            "lang_index": {k: li_st.get(k, 0) for k in LANG_INDEX_COUNTS},
            "lang_script": {k: sc_st.get(k, 0) for k in LANG_SCRIPT_COUNTS}}


# ── postcheck 용: 원천을 다시 읽은 census ────────────────────────────────────
def census(params: Any, corpus: Path, raw: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """문서·QA 를 내는 원천 파일을 다시 읽어 (제품 함수와 따로 적은 판정으로) 센다:
    items[raw_id] = 문항 수, with/without = 낸/아무것도 내지 않은 레코드 수, errors = 형식이 표 밖인 레코드 수(records_parse_error 의 단계 몫),
    embedded = 지문이 있는 레코드 수(지문 문서 재료), chars = 기록·문서로 옮겨지는 원천 글자 수(독립 자), context_chars = 지문 글자 수."""
    ad = params.adapter
    if ad in QAD.ADAPTERS:   # 판 16: 원천을 독립 사본(jsonqachecks)으로 다시 읽어 기록·지문 문서의 기대값을 지음
        from . import jsonqachecks

        return jsonqachecks.census(params, corpus, raw)
    files = plan(params, corpus, raw)
    items: dict[str, int] = {}
    with_out = without = errors = embedded = chars = context_chars = lang_out = docs_rec = 0
    langs = params.languages_allowed   # 판 10: 언어 허용 목록(없으면 None)
    labels: Counter = Counter()
    li_idx: dict[str, set[str]] | None = None   # 판 11: 언어 물려받기 색인(독립 자료형) — 대상 하위를 만나면 지음
    li_stats: dict[str, int] = {}
    li_count: Counter = Counter()
    scr_count: Counter = Counter()
    scr_want: set[tuple[str, int]] = set()
    read = {f["raw_id"]: f["n_read"] for f in files}
    bench: dict[str, Any] = {"exp": Counter(), "docs": Counter(), "repairs": [0, 0], "shapes": {}}   # 판 13
    declared_all: list[str] = []   # 판 15: 선언한 기록 제외로 빠진 src_item_id
    filtered_all: dict[str, int] = {}   # 판 19: 그중 원천 칸 거름 → 규칙 번호
    for f in files:
        p = Path(f["disk"])
        n = f["n_read"]
        if ad == "replay":
            blank = bad = 0
            for _p, r in H.read_slice(p, 0, n, ["text"]):
                if isinstance(r, H.BadRecord) or not (r.get("text") is None or isinstance(r.get("text"), str)):
                    bad += 1   # 계약 판 12 ③④⑧: 깨진 행·본문이 문자열이 아닌 행 = parse error 하나 (빈 본문으로 세지 않음)
                elif not H.nonblank(r.get("text")):
                    blank += 1
                else:
                    chars += len(unicodedata.normalize("NFC", r["text"]))
            errors += bad
            with_out += n - blank - bad
            without += blank
        elif ad == "hf_sft_pairs":
            k = 0
            for _p, r in H.read_slice(p, 0, n):
                if not isinstance(r, dict):
                    errors += 1
                    continue
                if f["shape"] == H.PAIRS_DOC_SHAPE and isinstance(r.get("context"), str) and H.nonblank(r.get("context")):
                    embedded += 1   # 지문 문서(text 단계 몫)는 지문 칸만 보고 셈 — qa 단계의 형식 오류와 따로
                    docs_rec += 1
                    context_chars += len(unicodedata.normalize("NFC", r["context"]))
                if not all(r.get(c) is None or isinstance(r.get(c), str) for c in H.BODY_COLUMNS[f["shape"]]):
                    errors += 1   # 계약 판 12 ⑧ — 본문 칸이 문자열·null 이 아님(언어 판정 전)
                    continue
                lc = r.get(H.LANGUAGE_COLUMN)   # 제품 함수(H.lang_ok)와 따로 적은 판정 — 문자열이고 목록 안(null·빈 문자열은 밖)
                if langs is not None and f["shape"] == H.LANGUAGE_SHAPE and not (isinstance(lc, str) and lc != "" and lc in langs):
                    lang_out += 1
                    continue
                k += 1
                chars += H.row_chars(ad, f["shape"], f["subset"], r)
            items[f["raw_id"]] = k
            with_out += k
        elif ad == B.ADAPTER:   # 판 13: 원천을 독립 사본(benchchecks)으로 다시 읽어 기록·문서의 기대값을 지음
            sc = BC.scan(p, H.rel_of(f["rel"], H.common_prefix(params.inputs)), f["raw_id"], params.source, n,
                         frozenset(x.id for x in params.record_exclusions),
                         [(x.subset, x.field, tuple(x.values)) for x in params.record_filters])
            declared_all.extend(sc["declared"])
            filtered_all.update(sc["filtered"])
            items[f["raw_id"]] = sc["items"]
            with_out += sc["items"]
            errors += sc["errors"]
            embedded += sc["ctx_docs"]
            docs_rec += sc["ctx_docs"]
            chars += sc["chars"]
            context_chars += sc["ctx_chars_raw"]
            labels.update(sc["labels"])
            bench["exp"].update(sc["exp"])
            bench["docs"].update(sc["docs"])
            bench["repairs"][0] += 1 if sc["repairs"] else 0
            bench["repairs"][1] += sc["repairs"]
            if sc["shape"]:
                d = bench["shapes"].setdefault(sc["shape"], {"files": 0, "records": 0})
                d["files"] += 1
                d["records"] += n
        elif ad == "oasst2":
            rows = []
            bad_rows = 0   # 계약 판 12 ③④ — 깨진 행도 parse error
            for _p, r in H.read_slice(p, 0, None):
                if isinstance(r, dict):
                    rows.append(r)
                else:
                    bad_rows += 1
            a, wo, er, ch, lo = _oasst_census(rows, langs)
            items[f["raw_id"]] = a
            with_out += a
            without += wo
            errors += er + bad_rows
            chars += ch
            lang_out += lo
        else:
            k = 0
            tgt = ad == "hf_sft_chat" and params.language_index is not None and f["subset"] in params.language_index.subsets
            scr = ad == "hf_sft_chat" and f["subset"] in params.language_script_subsets   # 판 12(§17.5) 글자 기준 대상 하위
            for _pos, r in H.read_slice(p, 0, n):
                if tgt and isinstance(r, dict):   # 판 11(§16.4): 색인을 따로 지어(제품 함수와 다른 자료형) 첫 사용자 발화를 다시 판정
                    if li_idx is None:
                        li_idx, li_stats = independent_language_index(params, corpus)
                    how, vals = _indep_judge(li_idx, r)
                    li_count["records_judged"] += 1
                    li_count["matched_one" if how == "one" else "matched_multi" if how == "multi" else "unmatched"] += 1
                    if langs is not None and not (vals and all(isinstance(v, str) and v and v in langs for v in vals)):
                        lang_out += 1
                        continue
                    li_count["emitted"] += 1
                kind, c = H.row_outcome(ad, f["shape"], f["subset"], r)
                if kind == "error":
                    errors += 1
                else:
                    if scr:   # 형식이 표 안인 레코드만 — 프롬프트 글자를 따로 적은 판정으로 다시 셈
                        v = independent_script(r.get("prompt"), langs or [])
                        scr_count["judged"] += 1
                        if v != "emit":
                            scr_count["no_letters" if v == "no_letters" else "below_ratio"] += 1
                            lang_out += 1
                            continue
                        scr_count["emitted"] += 1
                        scr_want.add((f["raw_id"], _pos))
                    k += c
                    with_out += 1
                    chars += H.row_chars(ad, f["shape"], f["subset"], r)
                    labels.update(H.row_labels(ad, f["subset"], r))
            items[f["raw_id"]] = k
    if li_idx is None and ad == "hf_sft_chat" and params.language_index is not None:   # 대상 하위를 한 줄도 읽지 않았어도 색인 칸(index_*)은 다시 셈
        li_idx, li_stats = independent_language_index(params, corpus)
    return {"items": {k: v for k, v in items.items() if v}, "with": with_out, "without": without, "sources": {},
            "embedded": embedded, "embedded_without_items": 0, "errors": errors, "read": read, "chars": chars,
            "context_chars": context_chars, "labels": labels, "language_excluded": lang_out,
            "docs_records": docs_rec,
            "bench": bench if ad == B.ADAPTER else None, "declared_ids": sorted(declared_all), "filtered": filtered_all,
            "script": ({"records_judged": scr_count["judged"], "no_letters": scr_count["no_letters"], "below_ratio": scr_count["below_ratio"],
                        "emitted": scr_count["emitted"]} if (ad == "hf_sft_chat" and params.language_script_subsets) else None),
            "script_want": scr_want,
            "li_idx": li_idx,   # 독립 색인(postcheck 안에서 language_index_problems 가 다시 쓰도록 — 메모리 한 벌)
            "language_index": ({**li_stats, **{k: li_count.get(k, 0) for k in ("records_judged", "matched_one", "matched_multi", "unmatched", "emitted")}}
                               if (ad == "hf_sft_chat" and params.language_index is not None) else None)}


_IND_SCRIPT_CLASS = {
    "hangul": re.compile("[\u1100-\u11ff\u3130-\u318f\ua960-\ua97f\uac00-\ud7a3\ud7b0-\ud7ff]"),
    "latin": re.compile("[A-Za-z\u00c0-\u024f\u1e00-\u1eff\uff21-\uff3a\uff41-\uff5a]"),
}   # 제품 함수(hfdata.SCRIPT_RANGES)와 따로 적은 글자 종류 — 계약 판 12 §17.5


def independent_script(prompt: Any, langs: list[str]) -> str:
    """postcheck 용 글자 기준(제품 hfdata.script_verdict 와 따로): "emit" | "no_letters" | "below". 허용 글자는 languages_allowed 의 kor·ko → 한글, eng·en → 라틴."""
    want = {("hangul" if v in ("kor", "ko") else "latin") for v in langs if v in ("kor", "ko", "eng", "en")}
    text = unicodedata.normalize("NFC", prompt) if isinstance(prompt, str) else ""
    letters = [c for c in text if unicodedata.category(c)[0] == "L"]
    if not letters:
        return "no_letters"
    ok = sum(1 for c in letters if any(_IND_SCRIPT_CLASS[w].match(c) for w in want))
    return "emit" if 2 * ok >= len(letters) else "below"


def independent_language_index(params: Any, corpus: Path) -> tuple[dict[str, set[str]], dict[str, int]]:
    """postcheck 용 언어 색인 — 제품 함수(source_set.read_language_index·hfdata.index_add)와 따로 적은 판정: 키는 **NFC 글 그대로**(해시 아님),
    값은 언어 값 집합(문자열이 아니거나 빈 문자열은 하나의 「값 없음」 \"\"). 반환 (색인, {index_files, index_rows, index_keys})."""
    import pyarrow.parquet as pq

    li = params.language_index
    idx: dict[str, set[str]] = {}
    rows = 0
    for rel in li.paths:
        tab = pq.read_table(corpus / rel, columns=[li.key_column, li.language_column])
        for key, lang in zip(tab.column(li.key_column).to_pylist(), tab.column(li.language_column).to_pylist(), strict=True):
            rows += 1
            if isinstance(key, str) and key:
                idx.setdefault(unicodedata.normalize("NFC", key), set()).add(lang if isinstance(lang, str) and lang else "")
    return idx, {"index_files": len(li.paths), "index_rows": rows, "index_keys": len(idx)}


def _indep_judge(idx: dict[str, set[str]], row: dict[str, Any]) -> tuple[str, set[str]]:
    """첫 사용자 발화(messages 가 {role, content} 목록이 아니면 발화 없음) → (none|one|multi, 언어 값 집합). 제품 함수와 따로."""
    msgs = row.get("messages")
    text = None
    if isinstance(msgs, list) and msgs and all(isinstance(m, dict) and "role" in m and "content" in m for m in msgs):
        for m in msgs:
            if m["role"] == "user":
                text = m["content"] if isinstance(m["content"], str) and m["content"] else None
                break
    vals = idx.get(unicodedata.normalize("NFC", text)) if text is not None else None
    if not vals:
        return "none", set()
    return ("multi" if len(vals) > 1 else "one"), vals


def _oasst_census(rows: list[dict[str, Any]], langs: list[str] | None = None) -> tuple[int, int, int, int, int]:
    """(assistant 행 중 경로가 서는 수, assistant 가 아닌 행 수, 경로가 서지 않는 assistant 행 수, 경로 발화 글자 수 합,
    경로는 서는데 경로의 어떤 발화 lang 이 허용 목록 밖이라 등록만 한 수 — 판 10)."""
    by = {r.get("message_id"): r for r in rows}
    ok = wo = er = chars = lo = 0
    for r in rows:
        if r.get("role") != "assistant":
            wo += 1
            continue
        cur, seen, fine, n, in_lang = r, set(), True, 0, True
        while True:
            mid = cur.get("message_id")
            if mid in seen or not H.nonblank(mid) or not H.nonblank(cur.get("text")):
                fine = False
                break
            seen.add(mid)
            n += len(unicodedata.normalize("NFC", cur["text"]))
            if langs is not None and not (isinstance(cur.get("lang"), str) and cur.get("lang") in langs):
                in_lang = False
            pid = cur.get("parent_id")
            if pid is None:
                break
            cur = by.get(pid)
            if cur is None:
                fine = False
                break
        if not fine:
            er += 1
        elif not in_lang:
            lo += 1
        else:
            ok += 1
            chars += n
    return ok, wo, er, chars, lo


def language_index_problems(params: Any, corpus: Path, raw: dict[str, dict[str, Any]], recs: list[dict[str, Any]], census: dict[str, Any]) -> list[str]:
    """ingest.qa_item_closure ③(판 11 §16.4) — 언어 물려받기: 색인을 따로 지은 독립 색인(census)으로 대상 하위의 모든 원천 레코드를 다시 판정해
    「냄」으로 가려진 (원본 파일, 위치) 집합이 기록의 집합과 같아야 하고, measure ingest.qa_language_index 의 칸이 다시 센 값과 같아야 한다.
    제품 함수(hfdata.inherit_language)와 따로 적은 판정(_indep_judge). 형식이 표 밖인 레코드는 기록이 없으므로 집합에서 뺀다."""
    li = params.language_index
    if li is None or params.adapter != "hf_sft_chat":
        return []
    idx = census.get("li_idx")
    if idx is None:   # 대상 하위의 레코드를 한 줄도 읽지 않은 경우(예: 파일이 표본 밖) — 칸 대조만 하면 되지만 같은 길로 빈 색인을 짓지 않고 지금 짓는다
        idx, _ = independent_language_index(params, corpus)
    langs = params.languages_allowed or []
    want: set[tuple[str, int]] = set()
    for f in plan(params, corpus, raw):
        if f["subset"] not in li.subsets:
            continue
        for pos, r in H.read_slice(Path(f["disk"]), 0, f["n_read"]):
            if not isinstance(r, dict):
                continue
            _how, vals = _indep_judge(idx, r)
            if vals and all(isinstance(v, str) and v and v in langs for v in vals) and H.row_outcome("hf_sft_chat", f["shape"], f["subset"], r)[0] != "error":
                want.add((f["raw_id"], pos))
    got = {(r["metadata"]["raw_file_id"], int(r["metadata"]["src_item_id"].rsplit(":", 1)[1])) for r in recs if r["metadata"]["subset"] in li.subsets}
    probs: list[str] = []
    if want != got:
        miss, extra = sorted(want - got), sorted(got - want)
        probs.append(f"ingest.qa_item_closure: 언어 물려받기 재판정 — 냈어야 하는데 기록이 없는 레코드 {len(miss)}건"
                     f"(예 {miss[:2]})·허용 언어 밖이거나 일치가 없는데 기록이 있는 레코드 {len(extra)}건(예 {extra[:2]})")
    return probs


def oasst_path_problems(params: Any, corpus: Path, raw: dict[str, dict[str, Any]], recs: list[dict[str, Any]]) -> list[str]:
    """ingest.qa_item_closure(판 10 §15.5 ③) — oasst2 의 대화 기록을 원천 메시지 행에서 **다시 지어** 전수 대조한다: assistant 행마다 부모 사슬로 루트부터의
    경로를 다시 만들고(사슬이 서지 않으면 기록 없음), 허용 언어 목록이 있으면 경로의 모든 발화 lang 을 다시 판정해 목록 밖이면 기록 없음.
    기록의 `dialogue.messages` 가 발화별 (src_id, role, text) 열과 같고(순서 포함) 기록 집합이 다시 지은 집합과 같아야 한다.
    글자 수 합 대조는 같은 길이 발화의 순서 바꿈·바꿔치기를 못 잡는다(회차 1 의 탐침). 제품 함수(hfdata.oasst_records)와 따로 적은 판정."""
    if params.adapter != "oasst2":
        return []
    import hashlib
    import json

    langs = params.languages_allowed
    role = {"prompter": "user", "assistant": "assistant"}

    def digest(seq: Any) -> str:
        return hashlib.sha256(json.dumps(seq, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()[:20]

    want: Counter = Counter()
    for f in plan(params, corpus, raw):
        rows = [r for _p, r in H.read_slice(Path(f["disk"]), 0, None) if isinstance(r, dict)]
        by = {r.get("message_id"): r for r in rows}
        for r in rows:
            if r.get("role") != "assistant":
                continue
            chain: list[dict[str, Any]] = []
            seen: set[Any] = set()
            cur: dict[str, Any] | None = r
            ok = True
            while cur is not None:
                mid = cur.get("message_id")
                if mid in seen or not H.nonblank(mid) or not H.nonblank(cur.get("text")):
                    ok = False
                    break
                seen.add(mid)
                chain.append(cur)
                pid = cur.get("parent_id")
                if pid is None:
                    break
                cur = by.get(pid)
                ok = ok and cur is not None
                if cur is None:
                    break
            if not ok or (langs is not None and not all(isinstance(m.get("lang"), str) and m.get("lang") in langs for m in chain)):
                continue
            chain.reverse()
            want[(f["raw_id"], H.nfc(r["message_id"]),
                  digest([[H.nfc(m["message_id"]), role.get(m.get("role"), "other"), H.nfc(m["text"])] for m in chain]))] += 1
    got: Counter = Counter()
    for r in recs:
        msgs = (r.get("dialogue") or {}).get("messages") or []
        got[(r["metadata"]["raw_file_id"], r["metadata"]["src_item_id"],
             digest([[x.get("src_id"), x.get("role"), x.get("text")] for x in msgs]))] += 1
    if want == got:
        return []
    missing, extra = want - got, got - want
    ex = [f"원천에서 다시 지은 경로가 기록에 없음 {k[0]}#{k[1]}" for k in list(missing)[:2]] + \
         [f"기록이 원천 경로와 다르거나 허용 언어 밖 {k[0]}#{k[1]}" for k in list(extra)[:2]]
    return [f"ingest.qa_item_closure: oasst2 경로 재구성 대조 — 없는 기록 {sum(missing.values())}건·어긋난 기록 {sum(extra.values())}건"
            f"(예 {'; '.join(ex)})"]


def expected_src_item_id(params: Any, rec: dict[str, Any], raw: dict[str, dict[str, Any]], count_by_file: dict[str, int]
                         ) -> str | None:
    """ingest.qa_id_rule 의 원천 재계산 — 원천 ID 가 있는 어댑터는 그 필드(oasst2 message_id·nemotron id), 없는 어댑터는 `<rel>:<위치>`
    (rel = raw 행 path 에서 원천 공통 접두를 뗀 것, 위치는 1..그 파일 레코드 수). 위치가 범위 밖이면 None."""
    m = rec["metadata"]
    src = m["src"]
    if params.adapter == "oasst2":
        return unicodedata.normalize("NFC", str(src.get("message_id")))
    if params.adapter == "nemotron_safety":
        return unicodedata.normalize("NFC", str(src.get("id")))
    path = str(raw.get(m["raw_file_id"], {}).get("path", ""))
    rel = H.rel_of(path, H.common_prefix(params.inputs))
    head, _, tail = m["src_item_id"].rpartition(":")
    n = count_by_file.get(m["raw_file_id"], 0)
    if head != rel or not tail.isdigit() or not (1 <= int(tail) <= n):
        return None
    return m["src_item_id"]
