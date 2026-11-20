# ruff: noqa: PLC0415, N812 — register 와의 순환 import 회피, Q = qa 관례
"""QA 어댑터(p115·mrc016·news_mrc·aihub_criminal·aihub_admin·p019·trustbench)의 text·qa 단계 — docs/tools/ingest.md §2.2·§4.5·§4.6·§5.2.

law·precedent·admrul 의 text 단계(register.process_chunk)와 같은 틀(청크마다 디스크에 결과 + receipt, 다시 돌리면 끝난
청크는 건너뜀)을 따르되, 한 원천 파일에 레코드가 여럿이고(016) 지문을 원천 전체에서 한 벌로 접어야 해서 따로 둔다.

- text 단계: 청크 → 문서 청크 파일(id 순) + receipt(register.text_measures 가 읽는 키 그대로). 병합은 register.merged_docs.
- qa 단계: 청크 → QA 기록 청크 파일(원천 순서) + receipt. 병합은 메모리에서(id 겹침 접미사·split_conflict·dup_group 이
  원천 전체를 봐야 함 — 016 37만 기록, 수백 MB).
두 단계는 같은 원천 파싱을 각자 한다(캐시가 산출물마다 따로라 text 를 재사용하고 qa 만 만드는 경우가 있으므로).
"""
from __future__ import annotations

import hashlib
import json
import unicodedata
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

from . import qa as Q
from .adapters import benchitems, hfdata, lawqa, mrc016, p019, p115, trustbench
from .chunkerr import IdAmbiguous
from .shards import read_jsonl_zst, write_jsonl_zst

P115_FILES_PER_CHUNK = 500   # 파일 1 = 레코드 1 인 어댑터(115·형사·행정·019·신뢰성 벤치)의 청크 크기
MRC = tuple(mrc016.SHAPES)
QA_SIDE = ("offset_invalid", "m_mapped", "m_searched", "span_failed", "span_verified")


def plan_files(params: Any, corpus: Path, raw_entries: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """문서·QA 를 낼 원천 파일 — 레코드 파일 행 중 스텁·파싱 실패·제외(연혁 판·범위 밖 「등록만」)가 아닌 것, raw id 순.
    하위·split 은 raw 단계가 정한 값(raw 행 origin 과 receipt)을 다시 정한다(같은 규칙: 파일 이름·원천 필드)."""
    out = []
    for e in sorted(raw_entries.values(), key=lambda r: r["id"]):
        if e["origin"]["subtype"] != "record":
            continue
        t = e["triage"]
        if t["exclude_reason"] or {"parse_error", "response_stub"} & set(t["flags"]):
            continue
        out.append({"rel": e["path"], "disk": str(corpus / e.get("path_on_disk", e["path"])), "raw_id": e["id"],
                    "raw_sha": e["sha256"], "split": e["origin"].get("split")})
    return out


def _name(rel: str) -> str:
    return rel.rsplit("/", 1)[-1]


# ── 016 지문 등록부: (doc_id, context_id, 문자열 해시) → (문서 id, 첫 출현) ─────────────────────
def record_signature(e: dict[str, Any]) -> str:
    """레코드(data[] 원소) 하나의 내용 지문 — 중복 레코드 판정(drop_duplicate_records, 판 17)."""
    return hashlib.sha256(json.dumps(e, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _scan_contexts(job: tuple[int, str, str, int | None, bool]) -> tuple[list[tuple[int, str, str, str]], list[tuple[int, str]]]:
    fi, path, adapter, rows, with_sigs = job
    ak = mrc016.answer_key(adapter)
    doc = json.loads(Path(path).read_bytes())
    out = []
    sigs: list[tuple[int, str]] = []
    for ri, e in enumerate((doc.get("data") or [])[:rows]):   # rows = 행 단위 표본(판 16): data[] 앞 M 개
        if not mrc016.record_ok(e, ak):
            continue
        if with_sigs:
            sigs.append((ri, record_signature(e)))
        for p in e["paragraphs"]:
            if not p["qas"]:  # 문항이 없는 문단은 어느 QA 의 지문도 아님 — 문서를 내지 않음(고아 지문 금지, qa_context_documents)
                continue
            k = mrc016.ctx_key(e, p)
            out.append((ri, k[0], k[1], mrc016.ctx_hash(p, adapter)))
    return out, sigs


DUPS_KEY = "\x00dups"   # 등록부의 특별 키 — drop_duplicate_records 가 켜졌을 때만, 중복 레코드 [[파일 번호, 레코드 번호], …]


def mrc016_registry(source: str, plan: list[dict[str, Any]], workers: int, adapter: str = "mrc016", rows: int | None = None,
                    drop_duplicates: bool = False) -> dict[str, list[Any]]:
    """원천 파일 정렬 순서 → 레코드 순서로 첫 출현을 정하고, 같은 키에 다른 문자열이 오면 둘째부터 `:2`(§3·§4.5 ⑤).
    반환: "doc_id\\tcontext_id\\thash" → [문서 id, 첫 출현 파일 번호, 첫 출현 레코드 번호]. drop_duplicates 면 내용이 같은 둘째 이후 레코드를 DUPS_KEY 에 모음."""
    jobs = [(fi, f["disk"], adapter, rows, drop_duplicates) for fi, f in enumerate(plan)]
    if workers > 1 and len(jobs) > 1:
        with ProcessPoolExecutor(max_workers=min(workers, len(jobs))) as ex:
            scans = list(ex.map(_scan_contexts, jobs))
    else:
        scans = [_scan_contexts(j) for j in jobs]
    reg: dict[str, list[Any]] = {}
    variants: dict[tuple[str, str], int] = {}
    if drop_duplicates:
        seen_sig: set[str] = set()
        dups: list[list[int]] = []
        for fi, (_rows, sigs) in enumerate(scans):
            for ri, sg in sigs:
                if sg in seen_sig:
                    dups.append([fi, ri])
                else:
                    seen_sig.add(sg)
        reg[DUPS_KEY] = dups
    for fi, (rows_, _sigs) in enumerate(scans):
        for ri, did, cid, h in rows_:
            key = f"{did}\t{cid}\t{h}"
            if key in reg:
                continue
            n = variants.get((did, cid), 0) + 1
            variants[(did, cid)] = n
            base = mrc016.doc_base_id(source, (did, cid))
            reg[key] = [base if n == 1 else f"{base}:{n}", fi, ri]
    return reg


# ── 청크 ─────────────────────────────────────────────────────────────────
def chunks(params: Any, plan: list[dict[str, Any]]) -> list[tuple[str, list[int]]]:
    """(청크 이름, plan 번호 목록). 016 = 파일 하나가 청크 하나, 115 = 파일 P115_FILES_PER_CHUNK 개씩."""
    if params.adapter in MRC:
        return [(f"f{i:04d}", [i]) for i in range(len(plan))]
    n = P115_FILES_PER_CHUNK
    return [(f"c{ci // n:06d}", list(range(ci, min(ci + n, len(plan))))) for ci in range(0, len(plan), n)]


def process_qa_chunk(job: dict[str, Any]) -> dict[str, Any]:
    """청크 하나(워커 프로세스) — stage = text 면 문서, qa 면 QA 기록을 파일로 쓰고 집계를 돌려준다."""
    from .register import body_hash, finalize_doc

    stage, adapter, source = job["stage"], job["adapter"], job["source"]
    plan: list[dict[str, Any]] = job["plan"]
    sel: list[int] = job["sel"]
    origin = job.get("origin_method")
    origin_model = job.get("origin_model")   # 계약 판 6 — llm_permitted 원천의 생성 모델 이름, 그 밖에는 None
    docs: list[dict[str, Any]] = []
    recs: list[dict[str, Any]] = []
    parse_errors: list[list[str]] = []
    agg: Counter = Counter()
    by_kind: Counter = Counter()
    chars_kind: Counter = Counter()
    excl: Counter = Counter()
    nfc_cls: Counter = Counter()
    roles: Counter = Counter()
    side: Counter = Counter()
    hashes: list[str] = []
    st = {"records": 0, "nfc_records": 0, "source_chars": 0, "collisions": 0, "embedded": 0, "embedded_without_items": 0,
          "items_read": 0, "with_output": 0, "without_output": 0, "dup_records": 0}
    reg: dict[str, list[Any]] = job.get("registry") or {}
    dup_set = {(int(a), int(b)) for a, b in reg.get(DUPS_KEY, [])}   # 판 17: drop_duplicate_records — 내용이 같은 둘째 이후 레코드
    doc_files: dict[str, int] = job.get("doc_files") or {}
    doc_map: dict[str, Any] = job.get("doc_map") or {}

    def add_doc(d: Any, raw_id: str, raw_sha: str) -> None:
        row = finalize_doc(d, source=source, adapter=adapter, raw_id=raw_id, raw_sha=raw_sha, join_vals=None,
                           origin=job.get("doc_origin"))
        docs.append(row)
        agg.update(d.ctx.stats)
        by_kind[d.doc_kind] += 1
        chars_kind[d.doc_kind] += len(d.text)
        roles[d.doc_role] += 1
        st["source_chars"] += d.ctx.source_chars
        if d.ctx.nfc_classes:
            st["nfc_records"] += 1
            from .adapters.common import nfc_class

            nfc_cls[nfc_class(d.ctx.nfc_classes)] += 1
        if d.exclude_reason:
            excl[d.exclude_reason] += 1
        h = body_hash(row["text"], row["metadata"]["render"]["dialect"])
        if h:
            hashes.append(h)

    for fi in sel:
        f = plan[fi]
        name = _name(f["rel"])
        try:
            raw = Path(f["disk"]).read_bytes()
            data = json.loads(raw) if name.endswith(".json") else None
        except Exception as e:  # noqa: BLE001 — raw 단계 뒤 바뀐 파일 등: 표시할 일
            parse_errors.append([f["raw_id"], f"{type(e).__name__}: {str(e)[:200]}"])
            continue
        if adapter in (*lawqa.ADAPTERS, "p019", "trustbench"):
            # 파일 1 = 레코드 1(§4.6 회차 4b). 장부(판 7): 문서 또는 문항을 낸 레코드 = with_output — text·qa 단계가 같게 셈
            st["records"] += 1
            n_docs0 = len(docs)
            try:
                rec = _one_file(adapter, stage, name, raw, data, f, source=source, origin=origin,
                                doc_map=doc_map, add_doc=add_doc)
                if rec is not None:
                    st["items_read"] += 1
                    recs.append(rec)
                # 판 10(§12.5): text 장부의 records_emitted = 문서를 낸 레코드(qa 단계 셈을 빌리지 않음)
                st["without_output" if stage == "text" and len(docs) == n_docs0 else "with_output"] += 1
            except Exception as e:  # noqa: BLE001
                parse_errors.append([f["raw_id"], f"{type(e).__name__}: {str(e)[:200]}"])
            continue
        if adapter == "p115":
            st["records"] += 1
            try:
                subset, err = p115.subset_of(name, data)
                if err or subset is None:
                    raise ValueError(err or "하위를 정하지 못함")
                if stage == "text":
                    if subset.startswith("sbl_"):
                        add_doc(p115.render_sbl(data, subset, source), f["raw_id"], f["raw_sha"])
                    # 판 10(§12.5): text 장부의 records_emitted = 문서를 낸 레코드(SbL 파일)
                    st["with_output" if subset.startswith("sbl_") else "without_output"] += 1
                    continue
                n_items = p115.items_in(data, subset)
                st["items_read"] += n_items
                if subset.startswith("sbl_"):
                    st["with_output"] += 1  # 문서를 낸 레코드(text 산출물에 있음)
                    continue
                if subset == "issue_qa":
                    stem = p115.stem_of(name)
                    pair = None
                    pair_rel = (f["rel"].rsplit("/", 1)[0] + "/" if "/" in f["rel"] else "") + f"SbL_{name}"
                    pj = doc_files.get(pair_rel)
                    if pj is not None:
                        pf = plan[pj]
                        pdoc = json.loads(Path(pf["disk"]).read_bytes())
                        psub, perr = p115.subset_of(_name(pf["rel"]), pdoc)
                        if not perr and psub and psub.startswith("sbl_"):
                            pair = p115.render_sbl(pdoc, psub, source)
                    items, sd = p115.issue_items(data, stem=stem, source=source, origin_method=origin,
                                                 origin_model=origin_model, raw_file_id=f["raw_id"],
                                                 raw_sha256=f["raw_sha"], pair=pair)
                    side.update(sd)
                else:
                    items = p115.other_items(data, source=source, origin_method=origin, origin_model=origin_model,
                                             raw_file_id=f["raw_id"], raw_sha256=f["raw_sha"])
                recs.extend(items)
                st["with_output" if items else "without_output"] += 1
            except Exception as e:  # noqa: BLE001
                parse_errors.append([f["raw_id"], f"{type(e).__name__}: {str(e)[:200]}"])
            continue
        # mrc016·news_mrc
        split, subset = mrc016.parse_name(name, adapter)
        if job.get("split_from_index"):
            split = f.get("split")
        ak = mrc016.answer_key(adapter)
        for ri, e in enumerate((data.get("data") or [] if isinstance(data, dict) else [])[:job.get("rows")]):
            if not mrc016.record_ok(e, ak):
                continue  # raw 단계가 레코드 parse_error 로 셈
            st["records"] += 1
            if dup_set and (job["file_index"][fi], ri) in dup_set:   # 중복 레코드 — 문서·문항을 내지 않고 장부 duplicate_record 로
                st["dup_records"] += 1
                continue
            n_docs0 = len(docs)
            try:
                produced = False
                for p in e["paragraphs"]:
                    if not p["qas"]:  # 지문이 아님(등록부에도 없음) — 문서·문항 없음. text 쪽 measure 로 셈(계약 판 6)
                        if stage == "text":
                            st["embedded_without_items"] += 1
                        continue
                    k = mrc016.ctx_key(e, p)
                    entry = reg[f"{k[0]}\t{k[1]}\t{mrc016.ctx_hash(p, adapter)}"]
                    owner = (entry[1], entry[2]) == (job["file_index"][fi], ri)
                    if stage == "text":
                        st["embedded"] += 1
                        if owner:
                            rend = mrc016.render_context(e, p, entry[0], mrc016.SHAPES[adapter][1], adapter)
                            add_doc(rend.doc, f["raw_id"], f["raw_sha"])
                            if entry[0] != mrc016.doc_base_id(source, k):
                                st["collisions"] += 1
                        continue
                    st["items_read"] += len(p["qas"])
                    if owner:
                        produced = True
                    rend = mrc016.render_context(e, p, entry[0], mrc016.SHAPES[adapter][1], adapter)
                    items, sd = mrc016.qa_items(e, p, rend, subset=subset or "", split=split or "unknown", source=source,
                                                origin_method=origin, origin_model=origin_model,
                                                raw_file_id=f["raw_id"], raw_sha256=f["raw_sha"], ans_key=ak, adapter=adapter)
                    side.update(sd)
                    recs.extend(items)
                    produced = produced or bool(items)
                if stage == "qa":
                    st["with_output" if produced else "without_output"] += 1
                else:   # 판 10: text 장부 = 문서를 낸 레코드(지문의 첫 출현 레코드만 문서를 씀)
                    st["with_output" if len(docs) > n_docs0 else "without_output"] += 1
            except Exception as ex:  # noqa: BLE001
                parse_errors.append([f"{f['raw_id']}#{ri}", f"{type(ex).__name__}: {str(ex)[:200]}"])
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
                "roles": dict(roles), "embedded": st["embedded"], "embedded_without_items": st["embedded_without_items"],
                "with_output": st["with_output"], "without_output": st["without_output"], "dup_records": st["dup_records"]}
    om = job.get("origin") or {}
    split_of = {plan[i]["raw_id"]: plan[i].get("split") for i in sel}
    for r in recs:
        if job.get("split_from_index"):
            r["metadata"]["src_split"] = split_of.get(r["metadata"]["raw_file_id"]) or r["metadata"]["src_split"]
        Q.apply_origin(r, origin_method=origin, origin_parts=om.get("origin_parts"), review=om.get("review"),
                       third_party=om.get("third_party_excerpt") or [],
                       third_party_docs="context" in (om.get("third_party_excerpt") or []))
    write_jsonl_zst(out, recs)  # 원천 순서(병합이 id 겹침 접미사를 원천 순서로 매김)
    return {"records": st["records"], "parse_errors": parse_errors, "qa_records": len(recs),
            "items_read": st["items_read"], "with_output": st["with_output"], "without_output": st["without_output"], "dup_records": st["dup_records"],
            "side": {k: side.get(k, 0) for k in QA_SIDE}}


def doc_map_of(adapter: str, source: str, plan: list[dict[str, Any]]) -> dict[str, Any]:
    """QA 가 가리킬 문서(같은 실행에서 문서가 되는 원천 파일 — plan 은 raw 판정을 통과한 파일만).
    형사·행정 = {문서 id: 1}(CSV 경로 → id, raw 단계가 ID 열 = 경로임을 확인), 019 = {판결 XML 줄기: [그 XML 의 split, 그 문서가
    exclude 표시인가]} — 후자는 text 단계와 같은 렌더로 다시 판정(D2-0113 ①: 제외된 짝 문서는 label 의 입력이 아님)."""
    out: dict[str, Any] = {}
    for f in plan:
        name, parent = _name(f["rel"]), (f["rel"].rsplit("/", 2)[-2] if f["rel"].count("/") >= 1 else "")
        if adapter in lawqa.ADAPTERS and name.endswith(".csv"):
            pp = lawqa.parse_csv_path(name, parent, adapter)
            if pp is not None:
                out[lawqa.doc_id(source, pp[0], pp[1])] = 1
        elif adapter == "p019" and name.endswith(".xml"):
            xd = p019.xml_dir(parent)
            if xd is not None and xd[0] == "judgment":
                stem = p019.stem_of(name)
                try:
                    excluded = p019.render_doc(Path(f["disk"]).read_bytes(), stem, source).exclude_reason is not None
                except Exception:  # noqa: BLE001 — text 단계도 문서를 내지 못함(짝 없음과 같음)
                    continue
                out[stem] = [xd[1], excluded]
    return out


def _one_file(adapter: str, stage: str, name: str, raw: bytes, data: Any, f: dict[str, Any], *, source: str,
              origin: str, doc_map: dict[str, Any], add_doc: Any) -> dict[str, Any] | None:
    """파일 1 = 레코드 1 인 어댑터의 파일 하나 — text 면 문서를 add_doc 으로 내고 None, qa 면 QA 기록(문서 파일이면 None)."""
    kw = {"source": source, "origin_method": origin, "raw_file_id": f["raw_id"], "raw_sha256": f["raw_sha"]}
    if adapter in lawqa.ADAPTERS:
        if name.endswith(".csv"):
            if stage == "text":
                add_doc(lawqa.render_doc(raw, source), f["raw_id"], f["raw_sha"])
            return None
        if (err := lawqa.label_ok(data)) is not None:
            raise ValueError(err)
        return None if stage == "text" else lawqa.qa_item(data, name=name, adapter=adapter, docs_known=doc_map.keys(), **kw)
    if adapter == "p019":
        stem = p019.stem_of(name)
        if name.endswith(".xml"):
            if stage == "text":
                add_doc(p019.render_doc(raw, stem, source), f["raw_id"], f["raw_sha"])
            return None
        if (err := p019.label_ok(data, "judgment")) is not None:
            raise ValueError(err)
        pair = (p019.doc_id(source, stem), *doc_map[stem]) if stem in doc_map else None
        return None if stage == "text" else p019.qa_item(data, stem=stem, pair=pair, **kw)
    pn = trustbench.parse_name(name)
    if pn is None or (err := trustbench.label_ok(data, pn[0])) is not None:
        raise ValueError("라벨 파일 이름·모양이 규칙 밖")
    return None if stage == "text" else trustbench.qa_item(data, name=name, **kw)


def jobs_for(stage: str, params: Any, plan: list[dict[str, Any]], chunk_dir: Path, registry: dict[str, Any] | None
             ) -> list[tuple[str, dict[str, Any]]]:
    doc_files = {f["rel"]: i for i, f in enumerate(plan) if _name(f["rel"]).startswith("SbL_")} if params.adapter == "p115" else {}
    doc_map = doc_map_of(params.adapter, params.source, plan) if stage == "qa" else {}
    out = []
    for name, sel in chunks(params, plan):
        sub_plan = plan if params.adapter == "p115" else [plan[i] for i in sel]
        local = sel if params.adapter == "p115" else list(range(len(sel)))
        job = {"stage": stage, "adapter": params.adapter, "source": params.source, "origin_method": params.origin_method,
               "origin_model": params.origin_model, "origin": origin_params(params), "doc_origin": doc_origin(params),
               "split_from_index": params.split_index is not None, "rows": (params.sample or {}).get("rows_per_file"),
               "plan": sub_plan, "sel": local, "file_index": dict(zip(local, sel, strict=True)),
               "registry": registry, "doc_files": doc_files, "doc_map": doc_map,
               "out": str(chunk_dir / f"{name}.jsonl.zst")}
        out.append((name, job))
    return out


def origin_params(params: Any) -> dict[str, Any]:
    """기록의 판 7 키를 채울 원천 항목 값(§12.1) — origin_parts·review·third_party_excerpt."""
    return {"origin_parts": params.origin_parts.model_dump() if params.origin_parts is not None else None,
            "review": params.review.model_dump() if params.review is not None else None,
            "third_party_excerpt": list(params.third_party_excerpt)}


def doc_origin(params: Any) -> dict[str, Any]:
    """문서 metadata 의 생성 출처 재료(§12.1 text_jsonl 선택 키) — register.doc_origin_meta 가 문서마다 씀."""
    ctx = params.origin_parts.context if params.origin_parts is not None else None
    mdl = unicodedata.normalize("NFC", params.origin_model) if isinstance(params.origin_model, str) else None
    return {"origin_method": params.origin_method, "origin_model": mdl, "context": ctx,
            "third_party_context": "context" in params.third_party_excerpt}


def job_sig(job: dict[str, Any]) -> dict[str, Any]:
    """receipt 서명 재료 — 큰 등록부는 해시로."""
    reg = job.get("registry")
    rh = hashlib.sha256(json.dumps(reg, sort_keys=True).encode()).hexdigest() if reg else None
    dm = hashlib.sha256(json.dumps(job.get("doc_map"), sort_keys=True).encode()).hexdigest() if job.get("doc_map") else None
    return {"stage": job["stage"], "adapter": job["adapter"], "source": job["source"], "origin": job["origin_method"],
            "origin_model": job.get("origin_model"), "origin_v7": job.get("origin"), "doc_origin": job.get("doc_origin"),
            "split_from_index": job.get("split_from_index"), "rows": job.get("rows"),
            "splits": [job["plan"][i].get("split") for i in job["sel"]],
            "files": [job["plan"][i]["raw_id"] + "@" + job["plan"][i]["raw_sha"] for i in job["sel"]], "registry": rh,
            "doc_map": dm}


# ── qa 병합(메모리) ───────────────────────────────────────────────────────
def merge_qa(jobs: list[tuple[str, dict[str, Any]]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """청크(원천 순서) → id 겹침 접미사(원천 순서로 둘째부터 `:2`) → split_conflict → dup_group → id 순 정렬."""
    recs: list[dict[str, Any]] = []
    for _, job in jobs:
        recs.extend(read_jsonl_zst(Path(job["out"])))
    seen: Counter = Counter()
    collisions = 0
    originals = {r["id"] for r in recs}   # 계약 판 12(§17.3 ⑤ 나): 접미사를 붙인 id 가 다른 레코드의 원래 id 와 같으면 모호
    for r in recs:
        seen[r["id"]] += 1
        if seen[r["id"]] > 1:
            new = f"{r['id']}:{seen[r['id']]}"
            if new in originals:
                raise IdAmbiguous(f"겹침 접미사를 붙인 id {new} 가 다른 레코드의 원래 id 와 같음")
            r["id"] = new
            collisions += 1
    splits: dict[str, set[str]] = {}
    for r in recs:
        sp = r["metadata"]["src_split"]
        dr = r.get("doc_ref")
        if dr and sp in ("train", "val", "test"):
            splits.setdefault(dr["src_value"], set()).add(sp)
    conflict = {k for k, v in splits.items() if len(v) > 1}
    for r in recs:
        dr = r.get("doc_ref")
        if dr and dr["src_value"] in conflict and r["metadata"]["src_split"] in ("train", "val", "test"):
            r["triage"]["flags"] = sorted(set(r["triage"]["flags"]) | {"split_conflict"})
    keys = [Q.dup_key(r) for r in recs]
    kc = Counter(keys)
    for r, k in zip(recs, keys, strict=True):
        r["triage"]["dup_group"] = k if kc[k] >= 2 else None
    recs.sort(key=lambda r: r["id"])
    return recs, {"collisions": collisions, "split_conflict_docs": len(conflict),
                  "dup_groups": sum(1 for v in kc.values() if v >= 2)}


def qa_measures(recs: list[dict[str, Any]], receipts: list[dict[str, Any]], mst: dict[str, int], adapter: str
                ) -> dict[str, Any]:
    """qa 쪽 measure 28개(tool.toml qa_side) — 언제나 값(없으면 0·빈 dict·세 값 0)."""
    side: Counter = Counter()
    for r in receipts:
        side.update(r["side"])
    kind = Counter(r["kind"] for r in recs)
    per_doc = Counter(r["doc_ref"]["doc_id"] for r in recs if r.get("doc_ref") and r["doc_ref"]["resolved"])
    flags: Counter = Counter()
    excl: Counter = Counter()
    for r in recs:
        flags.update(r["triage"]["flags"])
        if r["triage"]["exclude_reason"]:
            excl[r["triage"]["exclude_reason"]] += 1
    pos_hist: dict[str, Counter] = {}
    for r in recs:
        if r["kind"] == "choice" and r["answer"]["choice_index"] is not None:
            pos_hist.setdefault("choice", Counter())[str(r["answer"]["choice_index"])] += 1
        elif r["kind"] == "graded":   # 허용(label 1)인 후보의 원천 위치(tool.toml 문안 — 판 9 가 graded·preference 기록을 처음 대량으로 냄)
            for g in r["answer"]["grades"]:
                if str(g.get("label")) == "1":
                    pos_hist.setdefault("graded", Counter())[str(g["src_pos"])] += 1
        elif r["kind"] == "preference":   # 1위 후보의 원천 위치
            for x in r["answer"]["ranking"]:
                if x.get("rank") == 1:
                    pos_hist.setdefault("preference", Counter())[str(x["src_pos"])] += 1
    if adapter == benchitems.ADAPTER:   # 판 13: 하위가 파일 하나씩이라 범주형 열은 모양 표가 아니라 기록 src 에 있는 열 이름으로(원천 이름 없음)
        by_field = {}
        for r in recs:
            for f in benchitems.CARDINALITY:
                if f in r["metadata"]["src"]:
                    by_field.setdefault(f, []).append(r["metadata"]["src"][f])
    elif adapter in hfdata.HF_ADAPTERS:   # 판 9 §14.3 — 하위(모양)마다 census 범주형 열, 기록 라벨로 옮긴 열은 answer 에서 읽음
        by_field = {}
        for r in recs:
            for f in hfdata.CARDINALITY.get(r["kind"] if adapter == "hf_sft_chat" else r["metadata"]["subset"], ()):
                by_field.setdefault(f, []).append(hfdata.census_values(r, f))
    else:
        flat = {"aihub_criminal": lawqa.CARDINALITY, "aihub_admin": lawqa.CARDINALITY, "p019": p019.CARDINALITY,
                "trustbench": (*trustbench.CARDINALITY, "answer.label")}.get(adapter, mrc016.CARDINALITY)
        card_fields = (p115.CARDINALITY["issue_qa"] + p115.CARDINALITY["other_qa"]) if adapter == "p115" else flat
        by_field: dict[str, list[Any]] = {f: [] for f in card_fields}
        for r in recs:
            fields = (p115.CARDINALITY.get(r["metadata"]["subset"], ()) if adapter == "p115" else flat)
            for f in fields:
                v = r["answer"]["label"] if f == "answer.label" else r["metadata"]["src"].get(f)
                if f == "answer.label" and r["kind"] != "boolean":
                    continue
                if adapter in ("trustbench", "p019", *lawqa.ADAPTERS) and f != "answer.label" and f not in r["metadata"]["src"]:
                    continue   # 하위마다 필드가 다른 원천 — 그 필드가 없는 기록은 세지 않음
                by_field[f].append(v)
    ev = [e for r in recs for e in r["evidence"]]
    out = {
        "ingest.qa_items_read": sum(r["items_read"] for r in receipts),
        "ingest.qa_records": len(recs),
        "ingest.qa_by_kind": dict(sorted(kind.items())),
        "ingest.qa_by_subset": dict(sorted(Counter(r["metadata"]["subset"] for r in recs).items())),
        "ingest.qa_by_context_mode": {m: sum(1 for r in recs if r["prompt"]["context_mode"] == m) for m in Q.CONTEXT_MODES},
        "ingest.qa_by_src_split": {s: sum(1 for r in recs if r["metadata"]["src_split"] == s) for s in Q.SPLITS},
        "ingest.qa_groups": len({r["group_id"] for r in recs}),
        "ingest.qa_per_doc": Q.pct(list(per_doc.values())),
        "ingest.qa_doc_ref_resolved": sum(1 for r in recs if r.get("doc_ref") and r["doc_ref"]["resolved"]),
        "ingest.qa_doc_ref_unresolved": sum(1 for r in recs if r.get("doc_ref") and not r["doc_ref"]["resolved"]),
        "ingest.qa_split_conflict_docs": mst["split_conflict_docs"],
        "ingest.qa_verifiable_by_kind": {k: sum(1 for r in recs if r["kind"] == k and not r["triage"]["exclude_reason"])
                                         for k in Q.VERIFIABLE},
        "ingest.qa_source_offset_invalid": side["offset_invalid"],
        "ingest.qa_span_verified": sum(len(r["answer"]["spans"]) + len(r["answer"]["plausible_spans"]) for r in recs),
        "ingest.qa_offsets_by_method": {"mapped": side["m_mapped"], "searched": side["m_searched"]},
        "ingest.qa_span_relocate_failed": side["span_failed"],
        "ingest.qa_evidence_located": sum(1 for e in ev if e["start"] is not None),
        # 판 13(§18.3 ⑧): 문항과 함께 배포된 근거(bench_items 의 supporting_precedents — 찾을 지문 문서가 없음)는 찾다 못 찾은 것이 아니라 located·unlocated 에 넣지 않음.
        # 판 18(§24 GA4): authored_items 의 evidence 도 같음 — 좌표는 ingest 가 갖지 않은 정제 문서 기준이라 싣지 않고(start·end = null), 재대조는 소비자 몫
        "ingest.qa_evidence_unlocated": sum(1 for e in ev if e["start"] is None and not (adapter == benchitems.ADAPTER and e["src_field"] in benchitems.NO_COORD_EVIDENCE)),
        "ingest.qa_answer_position_hist": {k: dict(sorted(v.items(), key=lambda x: int(x[0]))) for k, v in pos_hist.items()},
        "ingest.qa_label_cardinality": {f: Q.cardinality(v) for f, v in by_field.items()},
        "ingest.qa_question_chars": Q.pct([len(r["prompt"]["question"] or r["prompt"]["instruction"] or "") for r in recs
                                           if (r["prompt"]["question"] or r["prompt"]["instruction"])]),
        "ingest.qa_answer_chars": Q.pct([len(r["answer"]["text"]) for r in recs if r["answer"]["text"]]),
        "ingest.qa_evidence_chars": Q.pct([len(e["text"]) for e in ev]),
        "ingest.qa_flag_counts": dict(sorted(flags.items())),
        "ingest.qa_exclude_reason_counts": dict(sorted(excl.items())),
        "ingest.qa_dup_groups": mst["dup_groups"],
        "ingest.qa_id_collisions_resolved": mst["collisions"],
        "ingest.qa_records_without_output": sum(r["without_output"] for r in receipts),
        "ingest.qa_by_origin": dict(sorted(Counter(r["metadata"]["origin_method"] for r in recs).items())),
        "ingest.qa_dialogue_messages": Q.pct([len(r["dialogue"]["messages"]) for r in recs
                                              if r["kind"] == "dialogue" and r.get("dialogue")]),
        "ingest.qa_messages_by_role": dict(sorted(Counter(m["role"] for r in recs if r.get("dialogue")
                                                          for m in r["dialogue"]["messages"]).items())),
        "ingest.qa_role_unmapped": dict(sorted(Counter(m["speaker"] for r in recs if r.get("dialogue")
                                                       for m in r["dialogue"]["messages"] if m["role"] == "other").items())),
    }
    return out
