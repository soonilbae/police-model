# ruff: noqa: N812 — Q = qa 관례
"""115 상황별 판례 어댑터(원천 키 aihub_115) — docs/tools/ingest.md §2.1·§3·§4.6 「p115」.

한 디렉터리에 세 묶음, 파일 1 = 레코드 1. 하위(닫힌 목록, 모두 파일 단위):
  issue_qa         `<사건번호>.json`(SbL_·Other_ 로 시작하지 않음) — 쟁점 QA(b 갈래 + 발췌), 문항 = jdgmnInfo[i]
  other_qa         `Other_QA_*.json` — 질의회신 QA(c 갈래), 문항 1
  sbl_precedent    `SbL_*.json` 중 `판례일련번호` 가 있는 것 — 판례 원문 → 문서(doc_role corpus)
  sbl_adjudication `SbL_*.json` 중 `행정심판재결례일련번호` 가 있는 것 — 재결례 원문 → 문서(doc_role corpus)
둘 다 있거나 둘 다 없는 SbL 은 parse_error. 판정자는 파일 이름(원천 배포 구조)과 원천 필드 — 내용 휴리스틱 없음.

**순수 함수**(dict → DocOut·QA 기록). 파일은 호출자가 읽는다.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

from .. import qa as Q
from ..adapters.tracked import relocate
from .common import DocCtx, DocOut, clean, has_body, head, join_blocks, nfc, norm_src, paragraphs
from .precedent import split_sections

ADAPTER = "p115"
PREC_ID, ADJUD_ID = "판례일련번호", "행정심판재결례일련번호"
PREC_BODY = ("판시사항", "판결요지", "참조조문", "참조판례", "판례내용")
PREC_SRC_SKIP = ("판시사항", "판결요지", "판례내용")          # metadata.src 에 넣지 않는 본문 필드(참조조문·참조판례는 src 에도)
ADJUD_BODY = ("재결요지", "주문", "청구취지", "이유")
POLARITY = {"긍정": "yes", "부정": "no", "불명": "unknown"}
ISSUE_SRC_GROUPS = (("Reference_info", ("reference_rules", "reference_court_case")),
                    ("Class_info", ("class_name", "instance_name")))
OTHER_PROMPT = ("question", "answer")
CARDINALITY = {"issue_qa": ("answer.label", "dataType", "courtType", "class_name", "instance_name"),
               "other_qa": ("keyword",)}



#: 근거 발췌 대조 방식(계약 판 7, D2-0069 ⑭) — 공백 무시까지만(가운뎃점 등 글자 동일시는 하지 않음)
WS = "ignore"

def subset_of(name: str, doc: Any) -> tuple[str | None, str | None]:
    """(하위, 파싱 실패 사유). name = NFC 파일 이름."""
    if not isinstance(doc, dict):
        return None, "최상위가 객체가 아님"
    if name.startswith("SbL_"):
        a, b = PREC_ID in doc, ADJUD_ID in doc
        if a == b:
            return None, f"SbL 에 {PREC_ID}·{ADJUD_ID} 가 {'둘 다' if a else '둘 다 없음'}"
        rid = doc.get(PREC_ID if a else ADJUD_ID)
        if rid is None or not str(rid).strip():
            return None, f"{PREC_ID if a else ADJUD_ID} 가 비었음"
        return ("sbl_precedent" if a else "sbl_adjudication"), None
    if name.startswith("Other_"):
        if not str(doc.get("id") or "").strip():
            return None, "Other_QA 에 id 가 없음"
        return "other_qa", None
    info = doc.get("info")
    if not isinstance(info, dict) or not str(info.get("caseNo") or "").strip():
        return None, "info.caseNo 가 없음"
    if not isinstance(doc.get("jdgmnInfo"), list):
        return None, "jdgmnInfo 가 목록이 아님"
    return "issue_qa", None


def stem_of(name: str) -> str:
    return name[:-5] if name.endswith(".json") else name


def _id_str(v: Any) -> str:
    """원천 숫자 id(int 또는 1234.0 처럼 float 로 온 것)를 10진 문자열로."""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return unicodedata.normalize("NFC", str(v)).strip()


def _section(field: str, value: Any, ctx: DocCtx) -> str:
    """원천 필드 값 → `## <필드>` 절. 값 첫머리의 `【<필드 이름>】` 표제 줄은 절 헤딩과 같아 지우고, 본문 안 다른 【 】 표제는
    `###`(§4.3 — 독립 줄만, 값 없는 표제는 싣지 않음). 비면 빈 문자열."""
    if value is None:
        return ""
    secs = split_sections(clean(value, ctx).replace("\r\n", "\n"))
    pre_lines = secs[0][1]
    if len(secs) > 1 and not any(ln.strip() for ln in pre_lines) and secs[1][0] == re.sub(r"\s+", "", field):
        secs = [(None, secs[1][1]), *secs[2:]]
    parts: list[str] = []
    for name, lines in secs:
        p = paragraphs("\n".join(lines), ctx)
        if name is None:
            if p:
                parts.append(p)
            continue
        if not p:
            ctx.stats["empty_section_heading"] += 1
            continue
        parts.append(join_blocks([f"### {name}", p]))
    if not parts:
        return ""
    return join_blocks([f"## {field}", *parts])


def doc_id(source: str, subset: str, doc: dict[str, Any]) -> str:
    if subset == "sbl_precedent":
        return f"{source}:prec:{_id_str(doc[PREC_ID])}"
    return f"{source}:adjud:{_id_str(doc[ADJUD_ID])}"


def render_sbl(doc: dict[str, Any], subset: str, source: str) -> DocOut:
    """SbL 원문 → 문서 하나(§4.6 문서 표). `# <사건명> [<사건번호>]` + 원천 필드 이름의 `##` 절(빈 필드 생략)."""
    ctx = DocCtx()
    name = head(nfc(doc.get("사건명"), ctx))
    case_no = head(nfc(doc.get("사건번호"), ctx))
    title = "# " + " ".join(x for x in (name, f"[{case_no}]" if case_no else "") if x)
    if title == "# ":
        title = f"# [{doc_id(source, subset, doc)}]"
    body_fields, skip = (PREC_BODY, PREC_SRC_SKIP) if subset == "sbl_precedent" else (ADJUD_BODY, ADJUD_BODY)
    body = join_blocks([_section(f, doc.get(f), ctx) for f in body_fields])
    src = norm_src({k: v for k, v in doc.items() if k not in skip and (v is None or isinstance(v, (str, int, float, bool)))},
                   ctx)
    d = DocOut(id=doc_id(source, subset, doc), doc_kind="p115_precedent" if subset == "sbl_precedent" else "p115_adjudication",
               text=join_blocks([title, body]), src=src, ctx=ctx, is_main=True, body_text=body)
    if not has_body(body):
        d.exclude_reason = "empty_body"
        d.flags.append("empty_body")
    return d


def _scalars(d: Any) -> dict[str, Any]:
    if not isinstance(d, dict):
        return {}
    return {k: v for k, v in d.items() if v is None or isinstance(v, (str, int, float, bool))}


def issue_items(doc: dict[str, Any], *, stem: str, source: str, origin_method: str, raw_file_id: str, raw_sha256: str,
                pair: DocOut | None, origin_model: str | None = None) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """쟁점 QA 파일 하나 → QA 기록(문항 = jdgmnInfo[i], i 는 1부터). pair = 같은 디렉터리 `SbL_<stem>.json` 이 낸 문서(없으면 None).

    근거 발췌(Summary 의 summ_contxt·summ_pass, 원천 순서, 빈 문자열 제외)는 짝 문서 text 에서 첫 출현(§4.5 ③ — 원천 오프셋 없음)."""
    info = doc.get("info") or {}
    src: dict[str, Any] = dict(_scalars(info))
    if "jdgmn" in doc:
        src["jdgmn"] = doc.get("jdgmn")
    for parent, leaves in ISSUE_SRC_GROUPS:
        g = doc.get(parent) if isinstance(doc.get(parent), dict) else {}
        for leaf in leaves:
            if leaf in g:
                src[leaf] = g.get(leaf)
    kw = doc.get("keyword_tagg")
    if isinstance(kw, list):
        src["keyword_tagg"] = [x.get("keyword") if isinstance(x, dict) else x for x in kw]
    case_no = unicodedata.normalize("NFC", str(info.get("caseNo") or "")).strip()
    evid_src: list[tuple[str, str]] = []
    for s in doc.get("Summary") or []:
        if isinstance(s, dict):
            for k, v in s.items():
                if k in ("summ_contxt", "summ_pass") and isinstance(v, str) and v.strip():
                    evid_src.append((k, v))
    side = {"offset_invalid": 0, "m_mapped": 0, "m_searched": 0, "span_failed": 0, "span_verified": 0}
    out: list[dict[str, Any]] = []
    for i, item in enumerate(doc.get("jdgmnInfo") or [], 1):
        item = item if isinstance(item, dict) else {}
        rec = Q.skeleton(source=source, kind="boolean", subset="issue_qa", src_item_id=f"{stem}:{i}",
                         group_id=f"{source}:{stem}", src=src, src_split="unknown", origin_method=origin_method,
                         origin_model=origin_model,
                         raw_file_id=raw_file_id, raw_sha256=raw_sha256, context_mode="ref")
        flags: set[str] = set()
        methods: list[str] = []
        rec["prompt"]["question"] = Q.text_or_none(item.get("question"))
        if rec["prompt"]["question"] is None:
            flags.add("prompt_missing")
        label = Q.text_or_none(item.get("answer"))
        if label is None:
            flags.add("answer_missing")
        else:
            rec["answer"]["label"] = label
            rec["answer"]["polarity"] = POLARITY.get(label.strip(), "unknown")
        resolved = pair is not None
        rec["doc_ref"] = {"doc_id": pair.id if pair else None, "src_key": "caseNo", "src_value": case_no,
                          "resolved": resolved}
        if not resolved:
            flags.add("doc_ref_unresolved")
        elif unicodedata.normalize("NFC", str(pair.src.get("사건번호") or "")).strip() != case_no:
            flags.add("doc_ref_key_mismatch")
        moved: set[str] = set()
        for fld, v in evid_src:
            ev: dict[str, Any] = {"text": unicodedata.normalize("NFC", v), "start": None, "end": None, "src_field": fld}
            if pair is not None:
                ptext = pair_text(pair)
                loc = relocate(None, None, v, ptext, None, ws=WS)
                if loc.method:
                    ev["start"], ev["end"] = loc.start, loc.end
                    ev["text"] = ptext[loc.start:loc.end]   # 공백 무시로 찾으면 렌더 구간 글자(qa.spans_match_doc)
                    if ev["text"] != unicodedata.normalize("NFC", v):
                        moved.add(fld)
                    methods.append(loc.method)
                    side[f"m_{loc.method}"] += 1
            if ev["start"] is None:
                flags.add("evidence_unlocated")
            rec["evidence"].append(ev)
        keep_sources(rec, evid_src, moved)
        out.append(Q.finish(rec, flags, methods))
    return out, side


def keep_sources(rec: dict[str, Any], evid_src: list[tuple[str, str]], moved: set[str]) -> None:
    """근거 text 가 원천 문자열과 다른 필드는 그 필드의 원천 값 전부(원천 순서, NFC)를 metadata.src 에 원래 필드 이름으로(D2-0113 ②)."""
    for fld in sorted(moved):
        rec["metadata"]["src"][fld] = [unicodedata.normalize("NFC", v) for f, v in evid_src if f == fld]


def pair_text(d: DocOut) -> str:
    """짝 문서의 최종 text(register.finalize_doc 와 같은 NFC)."""
    return unicodedata.normalize("NFC", d.text)


def other_items(doc: dict[str, Any], *, source: str, origin_method: str, raw_file_id: str, raw_sha256: str,
                origin_model: str | None = None) -> list[dict[str, Any]]:
    """질의회신 QA 파일 하나 → QA 기록 하나(free, 지문 없음). 해설 commentary 는 근거 발췌가 아니라 metadata.src."""
    qid = unicodedata.normalize("NFC", str(doc.get("id"))).strip()
    src = {k: v for k, v in _scalars(doc).items() if k not in OTHER_PROMPT}
    rec = Q.skeleton(source=source, kind="free", subset="other_qa", src_item_id=qid, group_id=f"{source}:{qid}", src=src,
                     src_split="none", origin_method=origin_method, raw_file_id=raw_file_id, raw_sha256=raw_sha256,
                     context_mode="none", origin_model=origin_model)
    flags: set[str] = set()
    rec["prompt"]["question"] = Q.text_or_none(doc.get("question"))
    if rec["prompt"]["question"] is None:
        flags.add("prompt_missing")
    rec["answer"]["text"] = Q.text_or_none(doc.get("answer"))
    if rec["answer"]["text"] is None:
        flags.add("answer_missing")
    return [Q.finish(rec, flags, [])]


def items_in(doc: dict[str, Any], subset: str) -> int:
    """원천 문항 수(qa_items_read·postcheck qa_item_closure 의 재료)."""
    if subset == "issue_qa":
        return len(doc.get("jdgmnInfo") or [])
    return 1 if subset == "other_qa" else 0
