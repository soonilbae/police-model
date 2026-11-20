# ruff: noqa: PLC0415, N812, N806, N803 — checks 와의 순환 import 회피, Q·M 관례, S·T = §4.5 기호
"""qa_jsonl postcheck(계약 판 5) — types.toml `[types.qa_jsonl]` checks ∪ requires + 도구 고유(tool.toml [[produces]] qa).

제품이 쓴 값을 믿지 않는다: 출력(QA 기록) + parent raw_files·text_jsonl + **원천을 다시 읽은 값**으로 다시 계산해 대조한다.
- 문항·레코드 수지(qa_item_closure·qa_record_closure)와 id(qa_id_rule)는 원천을 다시 세어서.
- 오프셋(qa_offset_recheck)은 원천 문자열·원천 오프셋에서 §4.5 ①~④ 를 다시 해서 — 같은 글자를 다른 자리에서 찾은 것을 잡음.
- triage(qa_triage_recheck)는 출력 + parent 만으로 §5.2 규칙을 다시 적용해서.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from . import benchchecks as BC
from . import qa as Q
from ._vendor import manifest as M
from .adapters import hfdata, lawqa, mrc016, p019, p115, trustbench
from .adapters.tracked import PosIndex, relocate, render_tracked
from .params import QA_ID_ABSENT
from .shards import iter_shards, read_jsonl_zst, shard_paths

ENUMS = {
    "kind": set(Q.KINDS), "context_mode": set(Q.CONTEXT_MODES), "polarity": {"yes", "no", "unknown", None},
    "src_split": set(Q.SPLITS), "origin_method": {"human", "llm_permitted", "llm_assisted", "llm_prohibited", "unknown",
                                                    "machine_noise"},
    "offset_method": {"mapped", "searched", None}, "flags": set(Q.QA_FLAGS),
    "exclude_reason": {"span_relocate_failed", "answer_not_in_options", "answer_missing", "prompt_missing", None},
}
PROMPT_KEYS = ("question", "instruction", "options", "context_mode")
ANSWER_KEYS = ("text", "label", "polarity", "choice_index", "spans", "plausible_spans", "labels", "triples", "ranking",
               "grades", "unanswerable")
META_KEYS = ("subset", "src", "src_split", "src_item_id", "origin_method", "origin_model", "origin_parts",
             "third_party_excerpt", "raw_file_id", "raw_sha256", "offset_method")
TOP_KEYS = ("id", "source", "kind", "prompt", "answer", "evidence", "doc_ref", "dialogue", "review", "group_id", "metadata",
            "triage")
REVIEW_LEVEL = {"none", "sampled", "full"}
REVIEW_BY = {"expert", "crowd", "unknown"}
MESSAGE_ROLES = {"user", "assistant", "system", "other"}
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
#: 짝 문서의 식별 값 필드(doc_ref_key_mismatch 재계산) — 어댑터 표 §4.6
PAIR_KEY = {"p115": "사건번호", "p019": "file_stem"}
#: 파일 1 = 레코드 1 이고 문항 id = 파일 줄기인 어댑터(회차 4b, ingest.md §4.6)
ONE_FILE = (*lawqa.ADAPTERS, "p019", "trustbench")


def _nfc_all(x: Any) -> bool:
    if isinstance(x, str):
        return unicodedata.is_normalized("NFC", x)
    if isinstance(x, dict):
        return all(_nfc_all(k) and _nfc_all(v) for k, v in x.items())
    if isinstance(x, list):
        return all(_nfc_all(v) for v in x)
    return True


def _empty(v: Any) -> bool:
    return v is None or v == "" or v == []


# ── 원천 다시 읽기 ───────────────────────────────────────────────────────
def source_census(params: Any, corpus: Path, raw: dict[str, dict[str, Any]], threads: int = 16) -> dict[str, Any]:
    """문서·QA 를 내는 원천 파일(raw 행 중 제외·스텁·파싱 실패가 아닌 레코드 파일)을 다시 읽어:
    items[raw_id] = 문항 수, with/without = 문서 또는 문항을 낸 / 아무것도 내지 않은 레코드 수(원천 규칙으로 다시 판정),
    sources[(raw_id, doc_id, context_id, qid)] = [(S, T, answer_start, clue_text, clue_start, kind), …](016 — 오프셋 재계산 재료,
    원천 순서). 문항 id 는 겹칠 수 있으므로(§3 — 둘째부터 `:2`) id 하나로 덮어쓰지 않고 (파일, 레코드, 문단) 안의 원천 순서 목록으로 둔다."""
    from .qaflow import plan_files

    if params.adapter in hfdata.HF_ADAPTERS:   # 판 9 — 원천을 다시 읽어 센다(hfflow.census)
        from . import hfflow

        return hfflow.census(params, corpus, raw)
    plan = plan_files(params, corpus, raw)
    if params.adapter in ONE_FILE:
        with ThreadPoolExecutor(max_workers=threads) as ex:
            got = list(ex.map(lambda f: _one_file_census(params.adapter, f), plan))
        return {"items": {f["raw_id"]: n for f, (ok, n) in zip(plan, got, strict=True) if ok and n},
                "with": sum(1 for ok, _ in got if ok), "without": 0, "sources": {}, "embedded": 0,
                "embedded_without_items": 0,
                "docs_records": sum(1 for ok, n in got if ok and n == 0)}   # 판 10: 문서를 낸 레코드 = 문항 없는 파일(CSV·XML 원문)

    def load(f: dict[str, Any]) -> Any:
        try:
            return json.loads(Path(f["disk"]).read_bytes())
        except (OSError, ValueError):
            return None

    with ThreadPoolExecutor(max_workers=threads) as ex:
        docs = list(ex.map(load, plan))
    items: dict[str, int] = {}
    with_out = without = docs_rec = 0
    seen_ctx: set[tuple[str, str, str]] = set()   # 판 10: 지문 문서는 (문서 id, 지문 id, 지문 해시)의 첫 출현 레코드가 씀
    seen_rec: set[str] = set()
    dups_n = 0
    emb = emb_without = 0   # 판 7 ingest.embedded_context_recheck — 레코드 안 지문 단위(출현)·문항 없는 지문
    sources: dict[tuple[str, str, str, str], list[tuple[Any, ...]]] = {}
    for f, doc in zip(plan, docs, strict=True):
        name = f["rel"].rsplit("/", 1)[-1]
        if doc is None:
            continue
        if params.adapter == "p115":
            sub, err = p115.subset_of(name, doc)
            if err or sub is None:
                continue
            n = p115.items_in(doc, sub)
            items[f["raw_id"]] = n
            docs_rec += sub.startswith("sbl_")
            if sub.startswith("sbl_") or n > 0:
                with_out += 1
            else:
                without += 1
            continue
        ak = mrc016.answer_key(params.adapter)
        rows_m = (params.sample or {}).get("rows_per_file") if params.sample else None   # 판 16: 행 단위 표본 — data[] 앞 M 개
        for e in ((doc.get("data") or []) if isinstance(doc, dict) else [])[:rows_m]:
            if not mrc016.record_ok(e, ak):
                continue
            if getattr(params, "drop_duplicate_records", None):   # 판 17: 내용이 같은 둘째 이후 레코드 — 제품과 따로 적은 지문(md5·정렬 JSON)으로 다시 판정
                dg = hashlib.md5(json.dumps(e, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
                if dg in seen_rec:
                    dups_n += 1
                    continue
                seen_rec.add(dg)
            produced = False
            new_doc = False
            for p in e["paragraphs"]:
                items[f["raw_id"]] = items.get(f["raw_id"], 0) + len(p["qas"])
                if not p["qas"]:   # 문항 없는 문단은 지문 문서가 되지 않음
                    emb_without += 1
                    continue
                emb += 1
                produced = True     # 문항이 있으면 QA 기록을 냄(지문 문서는 첫 출현만)
                did, cid = mrc016.ctx_key(e, p)
                ck = (did, cid, mrc016.ctx_hash(p, params.adapter))
                if ck not in seen_ctx:
                    seen_ctx.add(ck)
                    new_doc = True
                for q in p["qas"]:
                    a = q.get(ak) or {}
                    qid = unicodedata.normalize("NFC", str(q["question_id"])).strip()
                    sources.setdefault((f["raw_id"], did, cid, qid), []).append(
                        (mrc016.source_text(p, params.adapter), a.get("text"), a.get("answer_start"), a.get("clue_text"), a.get("clue_start"),
                         mrc016.kind_of(mrc016.parse_name(name, params.adapter)[1] or "", q)))
            docs_rec += new_doc
            if produced:
                with_out += 1
            else:
                without += 1
    return {"items": items, "with": with_out, "without": without, "sources": sources, "embedded": emb,
            "embedded_without_items": emb_without, "docs_records": docs_rec, "dups": dups_n}


def _one_file_census(adapter: str, f: dict[str, Any]) -> tuple[bool, int]:
    """파일 1 = 레코드 1 어댑터의 원천 파일 하나를 다시 읽어 (무엇인가 내는가, 문항 수). 원천 CSV·XML = 문서 1·문항 0,
    라벨 = 문항 1(형사·행정·신뢰성 벤치는 모양이 맞으면, 019 는 판결 라벨이면 — 약관은 범위 밖이라 plan 에 없음)."""
    name = f["rel"].rsplit("/", 1)[-1]
    parent = f["rel"].rsplit("/", 2)[-2] if "/" in f["rel"] else ""
    try:
        data = Path(f["disk"]).read_bytes()
        if adapter in lawqa.ADAPTERS:
            if name.endswith(".csv"):
                return lawqa.check_csv(data, name, parent, adapter) is None, 0
            return lawqa.parse_label_name(name, adapter) is not None and lawqa.label_ok(json.loads(data)) is None, 1
        if adapter == "p019":
            if name.endswith(".xml"):
                p019.read_xml(data)
                return p019.xml_dir(parent) is not None, 0
            return p019.label_ok(json.loads(data), p019.label_subset(name)) is None, 1
        pn = trustbench.parse_name(name)
        return pn is not None and trustbench.label_ok(json.loads(data), pn[0]) is None, 1
    except (OSError, ValueError, SyntaxError, LookupError):
        return False, 0


# ── 본 검사 ─────────────────────────────────────────────────────────────
def postcheck_qa(d: Path, *, params: Any, corpus: Path, raw_dir: Path, text_dir: Path | None,
                 expected_params_hash: str | None, expected_provenance: str | None = None) -> list[str]:
    from . import ledger
    from .checks import (
        check_artifact_common,
        check_layout,
        provenance_problems,
        raw_stub_rows,
        read_measures,
        recount_records,
    )

    probs = check_layout(d, "records", allow_empty=True)
    c: Counter = Counter()
    ex: dict[str, str] = {}

    def bad(name: str, msg: str) -> None:
        c[name] += 1
        ex.setdefault(name, msg)

    raw = {r["id"]: r for r in iter_shards(raw_dir / "index")}
    docs: dict[str, dict[str, Any]] = {}
    if text_dir is not None:
        for r in iter_shards(text_dir / "documents") if (text_dir / "documents").is_dir() else []:
            docs[r["id"]] = r
    recs: list[dict[str, Any]] = []
    try:
        for path in shard_paths(d / "records"):
            for r in read_jsonl_zst(path):
                if not isinstance(r, dict):
                    bad("jsonl.parse_utf8", str(path))
                    continue
                recs.append(r)
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        return [*probs, f"jsonl.parse_utf8: {e}"]
    meas = json.loads((d / M.MEASURES_NAME).read_text(encoding="utf-8")) if (d / M.MEASURES_NAME).is_file() else {}

    excluded_docs = {i for i, dd in docs.items() if ((dd.get("metadata") or {}).get("triage") or {}).get("exclude_reason")}
    good: list[dict[str, Any]] = []
    last = None
    ids: set[str] = set()
    for r in recs:
        rid = r.get("id")
        if not _shape_ok(r, excluded_docs):
            bad("qa_record.required_fields", str(rid))
            continue
        good.append(r)
        if rid in ids:
            bad("qa_record.id_unique", rid)
        ids.add(rid)
        if last is not None and rid < last:
            bad("qa_record.order_by_id", rid)
        last = rid
        if not _nfc_all(r):
            bad("text.nfc", rid)
        m, t = r["metadata"], r["triage"]
        for fld, val in (("kind", r["kind"]), ("context_mode", r["prompt"]["context_mode"]),
                         ("polarity", r["answer"]["polarity"]), ("src_split", m["src_split"]),
                         ("origin_method", m["origin_method"]), ("offset_method", m["offset_method"]),
                         ("exclude_reason", t["exclude_reason"])):
            if val not in ENUMS[fld]:
                bad("qa.enums", f"{rid} {fld}={val!r}")
        for fl in t["flags"]:
            if fl not in ENUMS["flags"]:
                bad("qa.enums", f"{rid} flag={fl!r}")
        if t["exclude_reason"] and t["exclude_reason"] not in t["flags"]:
            bad("qa.enums", f"{rid} exclude_reason ⊄ flags")
        _kind_shape(r, bad)
        for key in ("options", "ranking"):
            lst = r["prompt"]["options"] if key == "options" else r["answer"]["ranking"]
            if [x.get("src_pos") for x in lst] != list(range(len(lst))):
                bad("qa.positions_complete", f"{rid} {key}")
        _doc_ref(r, docs, bad)
        _spans(r, docs, bad)
        _origin_review_shape(r, bad)
        _origin_rule(r, params, docs, bad)
        rr = raw.get(m["raw_file_id"])
        if rr is None or rr.get("sha256") != m["raw_sha256"]:
            bad("ingest.raw_file_ref", rid)
    # qa.source_identity(pbench 요구)
    for r in good:
        for q in params.qa_id_fields:
            if q.subset in ("all", r["metadata"]["subset"]):
                src = r["metadata"]["src"]
                if q.field not in src or (_empty(src[q.field]) and not q.nullable):
                    bad("qa.source_identity", f"{r['id']} {q.field}")
    # ingest.qa_context_documents — qa_context 문서는 모두 embedded 기록이 가리킴
    pointed = {r["doc_ref"]["doc_id"] for r in good if r.get("doc_ref") and r["prompt"]["context_mode"] == "embedded"}
    pointed |= {rf["doc_id"] for r in good if r["kind"] == "dialogue" for m in (r.get("dialogue") or {}).get("messages") or [] for rf in m.get("refs") or [] if rf.get("doc_id")}
    for did, dd in docs.items():
        if dd["metadata"].get("doc_role") == "qa_context" and did not in pointed:
            bad("ingest.qa_context_documents", f"고아 지문 {did}")
    census = source_census(params, corpus, raw)
    _closures(params, corpus, raw, docs, good, meas, census, recount_records, probs)
    _id_rule(params, raw, good, census, bad)
    _triage_recheck(params, raw, docs, good, bad)
    _offset_recheck(params, docs, good, census, bad)
    # 판 7: ingest.ledger_closure(§12.5) — 파일 칸 = parent raw 장부, emitted = 원천에서 다시 센 「무엇인가 낸 레코드」
    raw_led = read_measures(raw_dir).get("ingest.ledger") or {}
    with_out = (len({dd["metadata"]["raw_file_id"] for dd in docs.values()} | {r["metadata"]["raw_file_id"] for r in good})
                if params.adapter == "p115" else census["with"])
    probs += ledger.closure_problems(meas.get("ingest.ledger"), files={k: raw_led.get(k) for k in ledger.FILE_FIELDS},
                                     meas=meas, stubs=raw_stub_rows(raw.values()), emitted=with_out,
                                     units={"qa_records": len(recs)}, sampled=bool(params.sample),
                                     duplicates=int(census.get("dups", 0)), declared=len(census.get("declared_ids", [])))
    led = meas.get("ingest.ledger") if isinstance(meas.get("ingest.ledger"), dict) else {}
    if led and led.get("records_without_output") != meas.get("ingest.qa_records_without_output"):
        probs.append(f"ingest.ledger_closure: ③ records_without_output {led.get('records_without_output')} ≠ "
                     f"qa_records_without_output {meas.get('ingest.qa_records_without_output')}")
    from .checks import language_measure_problems, sample_rows_problems

    probs += sample_rows_problems(meas, params, corpus)
    probs += language_measure_problems(meas, params)
    probs += provenance_problems(d, expected_provenance, good, default=params.origin_method, qa=True)
    for name, n in sorted(c.items()):
        probs.append(f"{name}: {n}건 (예: {ex[name]})")
    probs += check_artifact_common(d, expected_params_hash=expected_params_hash, payload_dir="records")
    return probs


def _shape_ok(r: dict[str, Any], excluded_docs: set[str]) -> bool:
    if not all(k in r for k in TOP_KEYS):
        return False
    p, a, m, t = r.get("prompt"), r.get("answer"), r.get("metadata"), r.get("triage")
    if not (isinstance(p, dict) and isinstance(a, dict) and isinstance(m, dict) and isinstance(t, dict)):
        return False
    if not (all(k in p for k in PROMPT_KEYS) and all(k in a for k in ANSWER_KEYS) and all(k in m for k in META_KEYS)
            and all(k in t for k in ("flags", "exclude_reason", "dup_group"))):
        return False
    for k in ("id", "source", "group_id"):
        if not (isinstance(r[k], str) and r[k]):
            return False
    if not (isinstance(m["src_item_id"], str) and m["src_item_id"] and isinstance(m["src"], dict)
            and _HEX64.match(str(m["raw_sha256"]))):
        return False
    # 계약 판 6: origin_model ⇔ origin_method = llm_permitted(비지 않은 문자열), 그 밖에는 null(types.toml qa_record.required_fields)
    om = m["origin_model"]
    if m["origin_method"] == "llm_permitted":
        if not (isinstance(om, str) and om.strip()):
            return False
    elif m["origin_method"] == "llm_prohibited":   # 판 7: 비지 않은 str 또는 null
        if om is not None and not (isinstance(om, str) and om.strip()):
            return False
    elif om is not None:
        return False
    if not (isinstance(p["options"], list) and isinstance(r["evidence"], list) and isinstance(t["flags"], list)
            and isinstance(a["unanswerable"], bool)):
        return False
    for k in ("spans", "plausible_spans", "labels", "triples", "ranking", "grades"):
        if not isinstance(a[k], list):
            return False
    return not (t["exclude_reason"] is None and _empty(p["question"]) and _empty(p["instruction"]) and not Q.prompt_exempt(r, excluded_docs))


def _origin_review_shape(r: dict[str, Any], bad: Any) -> None:
    """qa.origin_review_shape(types.toml, 판 7 — 모양만)."""
    rid, m, rv = r["id"], r["metadata"], r.get("review")
    op = m.get("origin_parts")
    if not (isinstance(op, dict) and set(op) == set(Q.PARTS)
            and all(v is None or v in ENUMS["origin_method"] for v in op.values())):
        bad("qa.origin_review_shape", f"{rid} origin_parts {op!r}")
        return
    tpe = m.get("third_party_excerpt")
    if not (isinstance(tpe, list) and all(x in Q.PARTS and op.get(x) is not None for x in tpe)):
        bad("qa.origin_review_shape", f"{rid} third_party_excerpt {tpe!r}")
    if not (isinstance(rv, dict) and set(rv) == {"level", "by", "coverage"} and rv["level"] in REVIEW_LEVEL
            and rv["by"] in REVIEW_BY and isinstance(rv["coverage"], list) and all(isinstance(x, str) for x in rv["coverage"])):
        bad("qa.origin_review_shape", f"{rid} review {rv!r}")
    dl = r.get("dialogue")
    if r["kind"] == "dialogue" or dl is not None:
        msgs = dl.get("messages") if isinstance(dl, dict) else None
        if not (isinstance(msgs, list) and msgs and all(isinstance(x, dict) and x.get("role") in MESSAGE_ROLES for x in msgs)):
            bad("qa.origin_review_shape", f"{rid} dialogue.messages")


def _origin_rule(r: dict[str, Any], params: Any, docs: dict[str, dict[str, Any]], bad: Any) -> None:
    """ingest.origin_parts_rule(§12.1) — 원천 항목 값(파라미터)과 기록만으로 origin_parts·third_party_excerpt·review·
    origin_method·refs[].third_party 를 다시 지어 대조."""
    rid, m = r["id"], r["metadata"]
    # 판 9 §14.3 ⑥ — 레코드 단위 출처가 앞섬(응답 라벨 출처가 증강인 기록 = llm_assisted, 구성요소 출처도 그 값, origin_model null)
    ov = hfdata.record_origin_override(params.adapter, m["src"])
    om_want = ov or params.origin_method
    opd = None if ov else (params.origin_parts.model_dump() if params.origin_parts is not None else None)
    want = Q.origin_parts_for(r, om_want, opd)
    if m.get("origin_parts") != want:
        bad("ingest.origin_parts_rule", f"{rid} origin_parts {m.get('origin_parts')} ≠ {want}")
    wt = [x for x in params.third_party_excerpt if want.get(x) is not None]
    if m.get("third_party_excerpt") != wt:
        bad("ingest.origin_parts_rule", f"{rid} third_party_excerpt {m.get('third_party_excerpt')} ≠ {wt}")
    wr = params.review.model_dump() if params.review is not None else Q.REVIEW_DEFAULT
    if r.get("review") != wr:
        bad("ingest.origin_parts_rule", f"{rid} review {r.get('review')} ≠ 원천 항목 값 {wr}")
    if m.get("origin_method") != om_want:
        bad("ingest.origin_parts_rule", f"{rid} origin_method {m.get('origin_method')!r} ≠ {om_want!r}")
    if ov and m.get("origin_model") is not None:
        bad("ingest.origin_parts_rule", f"{rid} 레코드 단위 출처 {ov} 인데 origin_model {m.get('origin_model')!r}")
    for msg in (r.get("dialogue") or {}).get("messages") or []:
        for rf in msg.get("refs") or []:
            if not _empty(rf.get("text")) and str(rf.get("text")).strip():
                exp = "reference" in params.third_party_excerpt
            else:
                exp = bool((docs.get(rf.get("doc_id")) or {}).get("metadata", {}).get("third_party_document", False))
            if rf.get("third_party") is not exp:
                bad("ingest.origin_parts_rule", f"{rid} refs.third_party {rf.get('third_party')!r} ≠ {exp}")


def _kind_shape(r: dict[str, Any], bad: Any) -> None:
    rid, k, a, p = r["id"], r["kind"], r["answer"], r["prompt"]
    if r["triage"]["exclude_reason"] is None:
        for path in Q.KIND_SHAPE.get(k, ()):
            box, key = path.split(".")
            v = r[box][key]
            if _empty(v) and not (key == "choice_index" and v == 0):
                bad("qa.kind_shape", f"{rid} {path} 비었음")
        if k == "choice" and isinstance(a["choice_index"], int):
            ci = a["choice_index"]
            if not (0 <= ci < len(p["options"])) or a["text"] != p["options"][ci]["text"]:
                bad("qa.kind_shape", f"{rid} choice_index")
        if k == "graded" and (len(a["grades"]) != len(p["options"])
                              or {g.get("src_pos") for g in a["grades"]} != {o.get("src_pos") for o in p["options"]}):
            bad("qa.kind_shape", f"{rid} grades")
        if k == "preference" and sorted(x.get("rank") for x in a["ranking"])[:1] != [1]:
            bad("qa.kind_shape", f"{rid} ranking")
    if k == "unanswerable" and (a["unanswerable"] is not True or a["spans"]):
        bad("qa.kind_shape", f"{rid} unanswerable")


def _doc_ref(r: dict[str, Any], docs: dict[str, dict[str, Any]], bad: Any) -> None:
    rid, dr, mode = r["id"], r["doc_ref"], r["prompt"]["context_mode"]
    if r["kind"] == "dialogue":   # 판 16(§12.1·§19.3): 대화는 doc_ref = null, context_mode = embedded ⇔ messages[].refs[].doc_id 가 하나 이상 — 그 문서는 text 산출물에 qa_context 로 있어야 함
        refs = [rf["doc_id"] for m in (r.get("dialogue") or {}).get("messages") or [] for rf in m.get("refs") or [] if rf.get("doc_id")]
        if dr is not None:
            bad("qa.doc_ref_shape", f"{rid} dialogue 인데 doc_ref")
        if (mode == "embedded") != bool(refs):
            bad("qa.doc_ref_shape", f"{rid} context_mode {mode} ↔ 문서 참조 {len(refs)}개")
        for did in refs:
            if did not in docs:
                bad("qa.doc_ref_resolves", f"{rid} → {did}")
            elif docs[did]["metadata"].get("doc_role") != "qa_context":
                bad("qa.embedded_context_role", f"{rid} embedded → doc_role {docs[did]['metadata'].get('doc_role')!r}")
        return
    if mode == "none":
        if dr is not None:
            bad("qa.doc_ref_shape", f"{rid} context_mode none 인데 doc_ref")
        return
    if not isinstance(dr, dict) or set(dr) != {"doc_id", "src_key", "src_value", "resolved"}:
        bad("qa.doc_ref_shape", f"{rid} doc_ref 모양")
        return
    if mode == "embedded" and dr["resolved"] is not True:
        bad("qa.doc_ref_shape", f"{rid} embedded 인데 미해결")
    if (dr["resolved"] is True) != (dr["doc_id"] is not None) or _empty(dr["src_key"]) or _empty(dr["src_value"]):
        bad("qa.doc_ref_shape", f"{rid} resolved·doc_id·src_key·src_value")
    if dr["resolved"] and dr["doc_id"] not in docs:
        bad("qa.doc_ref_resolves", f"{rid} → {dr['doc_id']}")
        return
    if dr["resolved"]:
        role = docs[dr["doc_id"]]["metadata"].get("doc_role")
        want_ok = role == "qa_context" if mode == "embedded" else role in ("corpus", None)
        if not want_ok:
            bad("qa.embedded_context_role", f"{rid} {mode} → doc_role {role!r}")


def _spans(r: dict[str, Any], docs: dict[str, dict[str, Any]], bad: Any) -> None:
    rid = r["id"]
    dr = r.get("doc_ref") or {}
    text = docs.get(dr.get("doc_id"), {}).get("text") if dr.get("resolved") else None
    items = [*r["answer"]["spans"], *r["answer"]["plausible_spans"], *r["evidence"]]
    has = False
    for it in items:
        s, e = it.get("start"), it.get("end")
        if s is None and e is None and it in r["evidence"]:
            continue
        has = True
        if text is None or not (isinstance(s, int) and isinstance(e, int) and 0 <= s <= e <= len(text)) \
                or text[s:e] != it.get("text"):
            bad("qa.spans_match_doc", f"{rid} [{s}:{e}]")
    if has != (r["metadata"]["offset_method"] is not None):
        bad("qa.spans_match_doc", f"{rid} offset_method {r['metadata']['offset_method']!r} ↔ 오프셋 {'있음' if has else '없음'}")


def _closures(params: Any, corpus: Path, raw: dict[str, dict[str, Any]], docs: dict[str, dict[str, Any]],
              recs: list[dict[str, Any]], meas: dict[str, Any], census: dict[str, Any], recount: Any,
              probs: list[str]) -> None:
    from . import ledger

    # ingest.qa_item_closure — 원천에서 다시 센 문항 수 = 기록 수 = measure
    items = sum(census["items"].values())
    if not (items == len(recs) == meas.get("ingest.qa_items_read") == meas.get("ingest.qa_records")):
        probs.append(f"ingest.qa_item_closure: 원천 문항 {items} · 기록 {len(recs)} · qa_items_read "
                     f"{meas.get('ingest.qa_items_read')} · qa_records {meas.get('ingest.qa_records')} 가 같지 않다")
    if params.adapter == "oasst2":   # 판 10(§15.5 ③): 원천에서 경로를 다시 지어 전수 대조 + 언어 재판정
        from . import hfflow

        probs += hfflow.oasst_path_problems(params, corpus, raw, recs)
    if params.adapter in hfdata.HF_ADAPTERS:   # 판 9 독립 자 — 원천에서 다시 센 글자 수 = 기록이 싣는 글자 수(질문·답·보기·순위·발화)
        got_chars = sum(hfdata.record_chars(r) for r in recs)
        if census.get("chars") != got_chars:
            probs.append(f"ingest.qa_item_closure: 원천에서 다시 센 글자 수 {census.get('chars')} ≠ 기록이 싣는 글자 수 {got_chars} — 옮기다 줄었거나 늘었다")
        got_labels = Counter(t for r in recs for t in (BC.rec_labels(r) if params.adapter == "bench_items" else hfdata.record_labels(r)))
        if census.get("labels", Counter()) != got_labels:
            diff = (census.get("labels", Counter()) - got_labels) + (got_labels - census.get("labels", Counter()))
            probs.append(f"ingest.qa_item_closure: 원천에서 다시 센 라벨·등급 값 ≠ 기록의 값 — 어긋난 값 {len(diff)}종(예 {list(diff)[:2]})")
    if params.adapter in ("json_qa_records", "dialogue_records"):   # 판 16(§19.9 N1·N4·N5): 원천을 독립 사본(jsonqachecks)으로 다시 읽어 기록 id·kind·질문·답·라벨·지문 doc_id·대화 메시지를 전수 대조
        from . import jsonqachecks

        exp = census["jqa"]["exp"]
        got = Counter((r["metadata"]["raw_file_id"], r["metadata"]["src_item_id"], jsonqachecks.rec_digest(r)) for r in recs)
        if got != exp:
            miss, extra = exp - got, got - exp
            probs.append(f"ingest.qa_item_closure: 원천에서 다시 지은 기록과 다름(id·kind·하위·질문·지시·답·라벨·극성·지문 doc_id·대화 메시지) — "
                         f"없는 기록 {sum(miss.values())}건(예 {[k[1] for k in list(miss)[:2]]})·어긋난 기록 {sum(extra.values())}건(예 {[k[1] for k in list(extra)[:2]]})")
    if params.adapter == "bench_items":   # 판 13(§18.5): 원천을 독립 사본으로 다시 읽어 기록 id·kind·질문·보기·정답 자리·labels·근거·src·지문 doc_ref 를 전수 대조 + measure 둘
        bn = census["bench"]
        got = Counter((r["metadata"]["raw_file_id"], r["metadata"]["src_item_id"], BC.rec_digest(r)) for r in recs)
        if got != bn["exp"]:
            miss, extra = bn["exp"] - got, got - bn["exp"]
            probs.append(f"ingest.qa_item_closure: 원천에서 다시 지은 기록과 다름(id·kind·질문·보기·정답 자리·labels·근거·src·지문 doc_ref·표식·묶음 키) — "
                         f"없는 기록 {sum(miss.values())}건(예 {[k[1] for k in list(miss)[:2]]})·어긋난 기록 {sum(extra.values())}건(예 {[k[1] for k in list(extra)[:2]]})")
        if meas.get("ingest.qa_file_shapes") != bn["shapes"]:
            probs.append(f"ingest.qa_item_closure: qa_file_shapes {meas.get('ingest.qa_file_shapes')!r} ≠ 원천에서 다시 센 값 {bn['shapes']!r}")
        want_rep = {"files": bn["repairs"][0], "strings": bn["repairs"][1]}
        if meas.get("ingest.json_repairs") != want_rep:
            probs.append(f"ingest.qa_item_closure: ingest.json_repairs {meas.get('ingest.json_repairs')!r} ≠ 원천을 다시 읽어 센 값 {want_rep!r}")
    elif meas.get("ingest.qa_file_shapes") is not None:
        probs.append(f"ingest.qa_item_closure: bench_items 가 아닌데 qa_file_shapes = {meas.get('ingest.qa_file_shapes')!r}")
    if params.language_index is not None and params.adapter == "hf_sft_chat":   # 판 11(§16.4): 색인을 따로 지어 재판정 + measure 칸 대조
        from . import hfflow

        probs += hfflow.language_index_problems(params, corpus, raw, recs, census)
        want_li, got_li = census.get("language_index"), meas.get("ingest.qa_language_index")
        if got_li != want_li:
            probs.append(f"ingest.qa_item_closure: qa_language_index {got_li!r} ≠ 원천·색인에서 다시 센 값 {want_li!r}")
    elif meas.get("ingest.qa_language_index") is not None:
        probs.append(f"ingest.qa_item_closure: language_index = null 인데 qa_language_index = {meas.get('ingest.qa_language_index')!r}(닫힌 목록 ⑩)")
    # 판 12(§17.5): 선호 쌍 글자 기준 — 프롬프트 글자를 따로 적은 판정으로 다시 세어 measure 칸과 낸 기록 집합이 같아야 함
    if params.language_script_subsets and params.adapter == "hf_sft_chat":
        want_sc, got_sc = census.get("script"), meas.get("ingest.qa_language_script")
        if got_sc != want_sc:
            probs.append(f"ingest.qa_item_closure: qa_language_script {got_sc!r} ≠ 원천에서 글자를 다시 세어 판정한 값 {want_sc!r}")
        got_set = {(r["metadata"]["raw_file_id"], int(r["metadata"]["src_item_id"].rsplit(":", 1)[1]))
                   for r in recs if r["metadata"]["subset"] in params.language_script_subsets}
        want_set = census.get("script_want", set())
        if got_set != want_set:
            miss, extra = sorted(want_set - got_set), sorted(got_set - want_set)
            probs.append(f"ingest.qa_item_closure: 글자 기준 재판정 — 냈어야 하는데 기록이 없는 레코드 {len(miss)}건(예 {miss[:2]})·"
                         f"기준 미달인데 기록이 있는 레코드 {len(extra)}건(예 {extra[:2]})")
    elif meas.get("ingest.qa_language_script") is not None:
        probs.append(f"ingest.qa_item_closure: language_script_subsets = [] 인데 qa_language_script = {meas.get('ingest.qa_language_script')!r}(닫힌 목록 ⑪)")
    # ingest.qa_record_closure — 레코드 수지(원천에서 다시 셈)
    records = recount(params, corpus)
    rec_rows = [r for r in raw.values() if (r.get("origin") or {}).get("subtype") == "record"]
    stubs = sum(1 for r in rec_rows if r["triage"]["exclude_reason"] == "response_stub")
    ro = meas.get("ingest.records_register_only_excluded") or 0
    hist = sum(1 for r in rec_rows if r["triage"]["exclude_reason"] == "noncurrent_version")
    oos = meas.get("ingest.records_out_of_scope_excluded") or 0
    perr = meas.get("ingest.records_parse_error") or 0
    if params.adapter == "p115":  # 파일 = 레코드 — 출력의 raw_file_id 로 「무엇인가 낸 레코드」를 셈
        with_out = len({dd["metadata"]["raw_file_id"] for dd in docs.values()} | {r["metadata"]["raw_file_id"] for r in recs})
    else:
        with_out = census["with"]
    wo = meas.get("ingest.qa_records_without_output")
    lang = meas.get("ingest.records_language_register_only")
    declared = len(census.get("declared_ids", []))   # 판 15(§21.2): 선언한 기록 제외 — 원천을 다시 읽어 센 수
    want_decl = ledger.declared_measure(params.record_exclusions, census.get("declared_ids", []), params.record_filters, census.get("filtered"))
    if meas.get("ingest.records_declared_excluded") != want_decl:
        probs.append(f"ingest.qa_record_closure: records_declared_excluded {meas.get('ingest.records_declared_excluded')!r} ≠ 원천에서 다시 센 값 {want_decl!r}")
    lang_want = census.get("language_excluded", 0) if params.languages_allowed is not None else None
    if lang != lang_want:   # 판 10: 언어 허용 목록 밖이라 등록만 한 레코드 수 — 원천을 다시 읽어 언어를 재판정한 값과 같아야 함
        probs.append(f"ingest.qa_record_closure: records_language_register_only {lang!r} ≠ 원천에서 다시 판정한 값 {lang_want!r}")
    if params.adapter in hfdata.HF_ADAPTERS:   # 파싱 실패 = 파일 단위(raw 행 parse_error) + 레코드 단위(원천을 다시 읽어 센 형식 밖 레코드)
        raw_perr = sum(1 for r in rec_rows if "parse_error" in r["triage"]["flags"] and r["triage"]["exclude_reason"] is None)
        if perr != raw_perr + census.get("errors", 0):
            probs.append(f"ingest.qa_record_closure: records_parse_error {perr} ≠ 파일 단위 {raw_perr} + 원천에서 다시 센 형식 밖 레코드 "
                         f"{census.get('errors', 0)}")
    if wo != census["without"]:
        probs.append(f"ingest.qa_record_closure: qa_records_without_output {wo} ≠ 원천에서 다시 센 값 {census['without']}")
    dups = int(census.get("dups", 0))   # 판 17: drop_duplicate_records 로 뺀 중복 레코드(원천을 다시 읽어 센 수)
    if with_out + perr + stubs + hist + oos + ro + (lang or 0) + (wo or 0) + declared + dups != records or meas.get("ingest.records_read") != records:
        probs.append(f"ingest.qa_record_closure: 낸 레코드 {with_out} + 파싱 실패 {perr} + 스텁 {stubs} + 연혁 판 {hist} "
                     f"+ 범위 밖 {oos} + 등록만 {ro} + 언어 등록만 {lang or 0} + 아무것도 내지 않음 {wo} + 선언한 제외 {declared} + 중복 레코드 {dups} ≠ 원천 레코드 {records}(records_read "
                     f"{meas.get('ingest.records_read')})")


def _id_rule(params: Any, raw: dict[str, dict[str, Any]], recs: list[dict[str, Any]], census: dict[str, Any],
             bad: Any) -> None:
    """ingest.qa_id_rule — id = qa:<source>:<src_item_id>(겹침 접미사 :N) 이고 src_item_id 를 원천 필드에서 다시 지은 값과 같음."""
    pos_by_file: dict[str, list[int]] = {}
    for r in recs:
        m = r["metadata"]
        base = f"qa:{params.source}:{m['src_item_id']}"
        if not (r["id"] == base or re.fullmatch(re.escape(base) + r":(?:[2-9]|[1-9]\d+)", r["id"])):
            bad("ingest.qa_id_rule", f"{r['id']} ≠ {base}")
        src = m["src"]
        if params.adapter in mrc016.SHAPES:
            want = unicodedata.normalize("NFC", str(src.get("question_id"))).strip()
        elif params.adapter in ("json_qa_records", "dialogue_records"):   # 판 16: 원천 id 의 조합 — 값은 qa_item_closure 가 원천에서 다시 지은 id 와 대조하므로 여기서는 id 모양만
            want = m["src_item_id"]
        elif params.adapter == "bench_items":   # 판 13(§18.3 ③): <rel>:<원천 ID 또는 위치> — 값은 qa_item_closure 가 원천에서 다시 지은 id 와 대조하므로 여기서는 id 모양만(겹침 접미사 허용)
            want = m["src_item_id"]
        elif params.adapter in hfdata.HF_ADAPTERS:   # 판 9 §14.2 ②③ — 원천 ID(oasst2·nemotron) 또는 <rel>:<위치>(없는 어댑터)
            from . import hfflow

            want = hfflow.expected_src_item_id(params, r, raw, census.get("read", {}))
            if params.adapter in QA_ID_ABSENT and r["id"] != base:
                bad("ingest.qa_id_rule", f"{r['id']} — 원천 ID 없는 어댑터의 id 는 겹침 접미사가 붙을 수 없다(파일·위치로 유일)")
        elif params.adapter in ONE_FILE:   # 파일 1 = 문항 1 — 라벨 파일 줄기
            name = str(raw.get(m["raw_file_id"], {}).get("path", "")).rsplit("/", 1)[-1]
            want = unicodedata.normalize("NFC", name[: -len(".json")] if name.endswith(".json") else name)
        elif m["subset"] == "other_qa":
            want = unicodedata.normalize("NFC", str(src.get("id"))).strip()
        else:
            path = str(raw.get(m["raw_file_id"], {}).get("path", ""))
            stem = p115.stem_of(path.rsplit("/", 1)[-1])
            i = m["src_item_id"].rsplit(":", 1)[-1]
            want = f"{stem}:{i}"
            if i.isdigit():
                pos_by_file.setdefault(m["raw_file_id"], []).append(int(i))
        if m["src_item_id"] != want:
            bad("ingest.qa_id_rule", f"{r['id']} src_item_id {m['src_item_id']!r} ≠ 원천 {want!r}")
    for rid, poss in pos_by_file.items():
        if sorted(poss) != list(range(1, census["items"].get(rid, 0) + 1)):
            bad("ingest.qa_id_rule", f"{rid} 문항 위치 {sorted(poss)[:6]} ≠ 1..{census['items'].get(rid, 0)}")


# ── 표식 아홉 독립 사본(계약 판 12 §17.3 ⑩·§17.4) — 제품 함수(hfdata.marker_flags)와 따로, 기록만으로 다시 정함 ──
_SELF_INTRO = re.compile(r"(?i)(I am|I'm) (ChatGPT|Claude|Gemini|Bard)\b|(trained|developed|created|made) by (OpenAI|Anthropic|Google DeepMind)|"
                         r"저는 (ChatGPT|챗GPT|챗지피티|클로드|Claude|제미나이|Gemini|바드)|(OpenAI|오픈AI|Anthropic|앤트로픽)(가|에서|이) (개발|만든|훈련)")
_THINK_ADAPTERS = {"oasst2", "hf_sft_pairs", "hf_sft_chat", "square", "nemotron_safety"}


_PREFIX_LINE = re.compile(r"답변.*['\"“‘][^'\"”’]*['\"”’].*(?:시작|붙|달아|작성|넣어)")
_PREFIX_QUOTE = re.compile(r"['\"“‘]([^'\"”’]*)['\"”’]")


def _unclosed_think(text: str) -> bool:
    opens = [m.start() for m in re.finditer("<think>", text)]
    closes = [m.start() for m in re.finditer("</think>", text)]
    return bool(opens) and (not closes or opens[-1] > closes[-1])


def _markers_indep(adapter: str, r: dict[str, Any]) -> set[str]:
    out: set[str] = set()
    a, p, src = r["answer"], r["prompt"], r["metadata"]["src"]
    msgs = (r.get("dialogue") or {}).get("messages") or []
    asst = [m["text"] for m in msgs if m.get("role") == "assistant"]
    if adapter in _THINK_ADAPTERS:
        texts = [a.get("text"), *[x.get("text") for x in a.get("ranking") or []], *[o.get("text") for o in p.get("options") or []], *asst]
        if any(isinstance(t, str) and _unclosed_think(t) for t in texts):
            out.add("think_truncated")
    if adapter == "oasst2":
        deleted, review = src.get("path_deleted") or [], src.get("path_review_result") or []
        if deleted and deleted[-1] is True:
            out.add("last_turn_deleted")
        if review and review[-1] is False:
            out.add("last_turn_review_rejected")
        if any(_SELF_INTRO.search(t) for t in asst):
            out.add("forbidden_self_intro_regex")
    if adapter == "json_qa_records" and r["kind"] in ("free", "boolean") and "label_id" in src:   # 국가기록물 QA 기록만(src.label_id) — 민원 등은 질문 글에 따옴표가 있어도 접두 지시가 아님   # 판 16(D2-0277 ⑦): 접두 지시 — 지시 줄의 첫 따옴표 접두를 답 머리와 대조(기록만으로 다시 정함)
        shown = a.get("label") if r["kind"] == "boolean" else a.get("text")
        for ln in (p.get("instruction") or "").split("\n"):
            qm = _PREFIX_QUOTE.search(ln) if _PREFIX_LINE.search(ln) else None   # 출력 조건 줄만 — 「답변 … 앞/시작 … 붙여/작성/넣어」 꼴(과제 글의 따옴표는 접두 조건이 아님)
            if qm:
                if not unicodedata.normalize("NFC", shown or "").lstrip().startswith(unicodedata.normalize("NFC", qm.group(1)).strip()):
                    out.add("output_prefix_unmet")
                break
    if adapter == "json_qa_records" and r["kind"] == "free" and "label_id" in src and src.get("task") == "yes_no" and isinstance(a.get("text"), str) and a["text"].strip():
        out.add("polarity_undetermined")   # 예/아니오 과제 파일의 free 기록 = 극성을 못 정한 것(boolean 이었으면 kind 가 boolean)
    if adapter == "dialogue_records" and r["kind"] == "dialogue" and r["metadata"]["subset"] == "session_dialog":   # 판 17: 빈 발화를 건너뛰면 원천 차례 turn 에 빈자리가 남음
        by_sess: dict[Any, list[int]] = {}
        for m in msgs:
            by_sess.setdefault(m.get("session"), []).append(m.get("turn"))
        if any(t != list(range(1, len(t) + 1)) for t in by_sess.values()):
            out.add("empty_message_dropped")
    if adapter == "nemotron_safety":
        ps, rs = src.get("prompt_label_source"), src.get("response_label_source")
        if src.get("reconstruction_id_if_redacted") is not None or p.get("question") is None:
            out.add("prompt_redacted")
        if ps == "llm_jury":
            out.add("prompt_label_by_model")
        if rs == "llm_jury" and r["kind"] == "graded":
            out.add("response_label_by_model")
        if rs == "refusal_data_augmentation":
            out.add("response_label_augmented")
        if ps not in ("human", "llm_jury", None) or rs not in ("human", "llm_jury", "refusal_data_augmentation", None):
            out.add("label_source_unknown")
    return out


def _triage_recheck(params: Any, raw: dict[str, dict[str, Any]], docs: dict[str, dict[str, Any]],
                    recs: list[dict[str, Any]], bad: Any) -> None:
    """ingest.qa_triage_recheck — §5.2 규칙을 출력·parent 만으로 다시 적용."""
    doc_by_raw: dict[str, str] = {dd["metadata"]["raw_file_id"]: did for did, dd in docs.items()}
    excluded_docs = {i for i, dd in docs.items() if dd["metadata"]["triage"]["exclude_reason"]}
    raw_by_path = {r["path"]: rid for rid, r in raw.items()}
    splits: dict[str, set[str]] = {}
    for r in recs:
        dr = r.get("doc_ref")
        if dr and r["metadata"]["src_split"] in ("train", "val", "test"):
            splits.setdefault(dr["src_value"], set()).add(r["metadata"]["src_split"])
    keys = [Q.dup_key(r) for r in recs]
    kc = Counter(keys)
    for r, key in zip(recs, keys, strict=True):
        p, a, dr = r["prompt"], r["answer"], r.get("doc_ref")
        fl: set[str] = set()
        if _empty(p["question"]) and _empty(p["instruction"]) and not Q.prompt_exempt(r, excluded_docs):
            fl.add("prompt_missing")
        k = r["kind"]
        if k in ("free", "summary") and _empty(a["text"]):
            fl.add("answer_missing")
        if k == "label" and not a["labels"]:
            fl.add("answer_missing")
        if k == "graded" and (not p["options"] or not a["grades"]):
            fl.add("answer_missing")
        if k == "summary" and (p["context_mode"] == "none" or (dr is not None and not dr["resolved"])):
            fl.add("instruction_only")
        if k == "boolean" and _empty(a["label"]):
            fl.add("answer_missing")
        if k == "span":
            if _empty(a["text"]):
                fl.add("answer_missing")
            elif not a["spans"]:
                fl.add("span_relocate_failed")
        if k == "choice" and params.adapter == "bench_items":   # 판 13(§18.3): 정답 자리가 없으면(choice_index = null) answer_not_in_options — answer_missing 이 아님
            ci = a["choice_index"]
            if not (isinstance(ci, int) and 0 <= ci < len(p["options"]) and a["text"] == p["options"][ci]["text"]):
                fl.add("answer_not_in_options")
        elif k == "choice":
            if _empty(a["text"]) or not p["options"]:
                fl.add("answer_missing")
            elif a["text"] not in [o["text"] for o in p["options"]]:
                fl.add("answer_not_in_options")
        if (k == "prompt_only" and params.adapter == "bench_items" and not a["labels"]   # 판 13: 채점 재료(루브릭·제약 이름)가 비면
                and not BC.is_authored_src(r["metadata"]["src"])):   # 판 18(§24): authored_items 의 prompt_only(③ 위험·무해 문항)는 질문만이 정상
            fl.add("answer_missing")
        if k == "unanswerable" and r["metadata"]["src"].get("answer_start") is not None and not a["plausible_spans"]:
            fl.add("span_relocate_failed")
        if any(e.get("start") is None and not (params.adapter == "bench_items" and e.get("src_field") in BC.NO_COORD_EVIDENCE) for e in r["evidence"]):
            fl.add("evidence_unlocated")   # 판 13(§18.3 ⑧): 문항과 함께 배포된 근거(찾을 지문 문서가 없음)는 표식을 붙이지 않음
        if dr is not None:
            if not dr["resolved"]:
                fl.add("doc_ref_unresolved")
            elif params.adapter in PAIR_KEY:
                pv = unicodedata.normalize("NFC", str(docs.get(dr["doc_id"], {}).get("metadata", {}).get("src", {})
                                                      .get(PAIR_KEY[params.adapter]) or "")).strip()
                if pv != dr["src_value"]:
                    fl.add("doc_ref_key_mismatch")
            if params.adapter in lawqa.ADAPTERS or params.adapter == "p019":
                # 짝 = 같은 실행의 text 산출물에 원천 열쇠 값으로 지은 id 의 문서가 있는가(배포 구조 — §4.6 회차 4b)
                if params.adapter == "p019":
                    cand = p019.doc_id(params.source, r["metadata"]["src_item_id"])
                else:
                    cand = lawqa.doc_id(params.source, r["metadata"]["subset"].rsplit("_", 1)[0], dr["src_value"])
                want_doc = cand if cand in docs else None
                if want_doc != dr["doc_id"]:
                    bad("ingest.qa_triage_recheck", f"{r['id']} 짝 문서 {dr['doc_id']} ≠ 재계산 {want_doc}")
                if params.adapter == "p019":
                    pr = raw.get((docs.get(want_doc) or {}).get("metadata", {}).get("raw_file_id", ""), {})
                    want_split = (pr.get("origin") or {}).get("split") or "unknown"
                    if r["metadata"]["src_split"] != want_split:
                        bad("ingest.qa_triage_recheck", f"{r['id']} src_split {r['metadata']['src_split']} ≠ 짝 XML 의 {want_split}")
            if params.adapter == "p115" and r["metadata"]["subset"] == "issue_qa":
                # 짝 = 같은 디렉터리의 SbL_<QA 파일 이름> 이 낸 문서(원천 배포 구조) — 해결 여부·짝 id 를 다시 정함
                path = str(raw.get(r["metadata"]["raw_file_id"], {}).get("path", ""))
                pair_path = (path.rsplit("/", 1)[0] + "/" if "/" in path else "") + "SbL_" + path.rsplit("/", 1)[-1]
                want_doc = doc_by_raw.get(raw_by_path.get(pair_path, ""))
                if want_doc != dr["doc_id"]:
                    bad("ingest.qa_triage_recheck", f"{r['id']} 짝 문서 {dr['doc_id']} ≠ 재계산 {want_doc}")
            if r["metadata"]["src_split"] in ("train", "val", "test") and len(splits.get(dr["src_value"], ())) > 1:
                fl.add("split_conflict")
        fl |= _markers_indep(params.adapter, r)   # 판 12 표식 아홉
        excl = next((x for x in Q.EXCLUDE_ORDER if x in fl and not (x == "span_relocate_failed" and k == "unanswerable")),
                    None)
        dup = key if kc[key] >= 2 else None
        t = r["triage"]
        if set(t["flags"]) != fl or t["exclude_reason"] != excl or t["dup_group"] != dup:
            bad("ingest.qa_triage_recheck", f"{r['id']} 기록({sorted(t['flags'])}, {t['exclude_reason']}, "
                f"{(t['dup_group'] or '')[:15]}) ≠ 재계산({sorted(fl)}, {excl}, {(dup or '')[:15]})")


def _offset_recheck(params: Any, docs: dict[str, dict[str, Any]], recs: list[dict[str, Any]], census: dict[str, Any],
                    bad: Any) -> None:
    """ingest.qa_offset_recheck — 원천 문자열·원천 오프셋에서 §4.5 ①~④ 를 다시 해 기록값(스팬·근거·offset_method)과 같은지."""
    idx_cache: dict[str, PosIndex | None] = {}
    src_of = _sources_by_record(recs, census) if params.adapter in mrc016.SHAPES else {}
    for r in recs:
        dr = r.get("doc_ref") or {}
        if not dr.get("resolved"):
            continue
        text = docs[dr["doc_id"]]["text"] if dr["doc_id"] in docs else None
        if text is None:
            continue
        methods: list[str] = []
        if params.adapter in ONE_FILE or params.adapter in hfdata.HF_ADAPTERS:
            pass   # 오프셋을 내지 않는 어댑터(§4.6 회차 4b, 판 9 §14.3) — offset_method 는 null 이어야 함(아래 대조)
        elif params.adapter == "p115":
            kept = r["metadata"]["src"]
            for e in r["evidence"]:
                loc = relocate(None, None, e["text"], text, None, ws=p115.WS)
                if (loc.start, loc.end) != (e["start"], e["end"]):
                    bad("ingest.qa_offset_recheck", f"{r['id']} 근거 [{e['start']}:{e['end']}] ≠ 재계산 [{loc.start}:{loc.end}]")
                if loc.method:
                    methods.append(loc.method)
                vals = kept.get(e["src_field"])   # D2-0113 ② — 있으면 그 필드의 원천 값 목록
                if vals is not None and not (isinstance(vals, list) and all(isinstance(x, str) for x in vals)):
                    bad("ingest.qa_offset_recheck", f"{r['id']} metadata.src.{e['src_field']} 가 원천 값 목록이 아님")
        else:
            src = src_of.get(r["id"])
            if src is None:
                bad("ingest.qa_offset_recheck", f"{r['id']} 원천 문항을 찾지 못함")
                continue
            S, T, s, clue, cs, _kind = src
            if dr["doc_id"] not in idx_cache:
                idx_cache[dr["doc_id"]] = _index_for(S, text)
            index = idx_cache[dr["doc_id"]]
            exp_sp: list[tuple[int | None, int | None]] = []
            if r["kind"] in ("span", "unanswerable") and isinstance(T, str) and T.strip() and s is not None:
                loc = relocate(S, s, T, text, index, ws=mrc016.WS)
                if loc.method:
                    methods.append(loc.method)
                    exp_sp.append((loc.start, loc.end))
            got = [(x["start"], x["end"]) for x in (r["answer"]["spans"] if r["kind"] == "span"
                                                    else r["answer"]["plausible_spans"])]
            if r["kind"] in ("span", "unanswerable") and got != exp_sp:
                bad("ingest.qa_offset_recheck", f"{r['id']} 스팬 {got} ≠ 재계산 {exp_sp}")
            keep: dict[str, str] = {}
            if exp_sp and exp_sp[0][0] is not None:
                seg = text[exp_sp[0][0]:exp_sp[0][1]]
                if seg != unicodedata.normalize("NFC", T):
                    keep["text"] = unicodedata.normalize("NFC", T)
            for e in r["evidence"]:
                loc = relocate(S, cs, clue or "", text, index, ws=mrc016.WS)
                if (loc.start, loc.end) != (e["start"], e["end"]):
                    bad("ingest.qa_offset_recheck", f"{r['id']} 근거 [{e['start']}:{e['end']}] ≠ 재계산 [{loc.start}:{loc.end}]")
                if loc.method:
                    methods.append(loc.method)
                    if text[loc.start:loc.end] != unicodedata.normalize("NFC", clue or ""):
                        keep["clue_text"] = unicodedata.normalize("NFC", clue or "")
            for f in ("text", "clue_text"):   # D2-0113 ② — 렌더 구간 글자가 원천과 다르면 원천 값이 metadata.src 에
                if r["metadata"]["src"].get(f) != keep.get(f):
                    bad("ingest.qa_offset_recheck", f"{r['id']} metadata.src.{f} {r['metadata']['src'].get(f)!r} ≠ 원천 보존 규칙 {keep.get(f)!r}")
        want = ("searched" if "searched" in methods else "mapped") if methods else None
        if r["metadata"]["offset_method"] != want:
            bad("ingest.qa_offset_recheck", f"{r['id']} offset_method {r['metadata']['offset_method']!r} ≠ 재계산 {want!r}")


def _ordinal(rid: str, base: str) -> int:
    """id 겹침 접미사의 순번(접미사 없음 = 1, `:N` = N). 원천 순서로 둘째부터 붙으므로 같은 원천 문항 id 안의 원천 순서다."""
    tail = rid[len(base):]
    return int(tail[1:]) if tail.startswith(":") and tail[1:].isdigit() else 1


def _sources_by_record(recs: list[dict[str, Any]], census: dict[str, Any]) -> dict[str, tuple[Any, ...]]:
    """016 기록 id → 원천 문항(오프셋 재계산 재료). 열쇠 = (원천 파일 raw id, doc_id, context_id, 문항 id) — 같은 열쇠의 기록은
    id 겹침 순번(원천 순서)으로 줄 세워 원천 목록과 차례로 짝짓는다. 수가 다르면 짝을 짓지 않는다(「원천 문항을 찾지 못함」)."""
    groups: dict[tuple[str, str, str, str], list[dict[str, Any]]] = {}
    for r in recs:
        m = r["metadata"]
        src = m["src"]
        key = (m["raw_file_id"], unicodedata.normalize("NFC", str(src.get("doc_id"))).strip(),
               unicodedata.normalize("NFC", str(src.get("context_id"))).strip(), m["src_item_id"])
        groups.setdefault(key, []).append(r)
    out: dict[str, tuple[Any, ...]] = {}
    for key, rs in groups.items():
        cand = census["sources"].get(key) or []
        if len(cand) != len(rs):
            continue
        base = f"qa:{rs[0]['source']}:{key[3]}"
        for r, src in zip(sorted(rs, key=lambda x: _ordinal(x["id"], base)), cand, strict=True):
            out[r["id"]] = src
    return out


def _index_for(S: str, text: str) -> PosIndex | None:
    """문서 text = `# <제목>` + 빈 줄 + 렌더(S) 일 때 위치 대응표(렌더가 정본 text 와 다르면 None — 다시 찾기만)."""
    t = render_tracked(S)
    if not t.s:
        return None
    head, sep, body = text.partition("\n\n")
    if not sep or body != t.s:
        return None
    return PosIndex([None] * (len(head) + 2) + t.p)
