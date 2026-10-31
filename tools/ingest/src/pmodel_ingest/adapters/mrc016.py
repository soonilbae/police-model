# ruff: noqa: N812, N806 — Q = qa 관례, S·T = 계약 §4.5 의 원천 문자열·답 기호
"""016 행정문서 기계독해 어댑터(원천 키 aihub_mrc016) — docs/tools/ingest.md §2.1·§3·§4.5·§4.6 「mrc016」.

파일 `{TL,VL}_<하위>.json` 12개. 하위(닫힌 목록, 모두 파일 단위): span_extraction·span_extraction_how·tableqa·
text_entailment·multiple_choice·unanswerable. 레코드 = `data[]` 원소, 문항 = `paragraphs[].qas[]` 원소,
지문 문서 = `paragraphs[]` 원소(키 = 원천 doc_id·context_id, 한 벌로 접음 — doc_role qa_context, CPT 제외).
원천 split = 파일 이름 접두(TL_ → train, VL_ → val) — 기록만(D2-0061 ②).

**순수 함수**(dict → DocOut·QA 기록). 오프셋은 렌더 뒤 text 기준으로 다시 잰다(§4.5, adapters/tracked.py).
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from .. import qa as Q
from .common import DocCtx, DocOut, clean, has_body, head, join_blocks, nfc, norm_src, paragraphs
from .tracked import PosIndex, relocate, render_tracked

ADAPTER = "mrc016"
SUBSETS = ("span_extraction", "span_extraction_how", "tableqa", "text_entailment", "multiple_choice", "unanswerable")
#: 같은 꼴의 다른 원천(017 뉴스 MRC — 회차 4b, ingest.md §4.6). 어댑터 이름 → (하위 닫힌 목록, 지문 doc_kind)
SHAPES = {"mrc016": (SUBSETS, "mrc016_context"),
          "news_mrc": (("span_extraction", "span_inference", "text_entailment", "unanswerable"), "news_mrc_context"),
          # 판 16(ingest.md §19.3): 151 금융·법률 MRC — 같은 읽기, 답 칸 이름이 `answer`(단수), 응답불가 없음
          "mrc_paragraphs": (("span_extraction", "span_extraction_how", "tableqa", "text_entailment", "multiple_choice"), "mrc151_context")}
#: 문항의 답 객체 칸 이름 — 016·017 은 `answers`, 151 은 `answer`
ANSWER_KEY = {"mrc_paragraphs": "answer"}


def answer_key(adapter: str) -> str:
    return ANSWER_KEY.get(adapter, "answers")
SPLIT_BY_PREFIX = {"TL": "train", "VL": "val"}
_NAME = re.compile(r"^(TL|VL)_([a-z_]+)\.json$")
KIND_BY_SUBSET = {"span_extraction": "span", "span_extraction_how": "span", "tableqa": "span", "span_inference": "span",
                  "text_entailment": "boolean", "multiple_choice": "choice"}
POLARITY = {"Yes": "yes", "No": "no"}
DOC_SRC_KEYS = ("doc_id", "doc_title", "doc_source", "doc_published", "created")
CARDINALITY = ("answer.label", "qa_type", "doc_source", "code")


def parse_name(name: str, adapter: str = ADAPTER) -> tuple[str | None, str | None]:
    """파일 이름 → (split, 하위). 모양이 다르거나 하위가 그 어댑터의 닫힌 목록 밖이면 (None, None)."""
    m = _NAME.match(name)
    if not m or m.group(2) not in SHAPES[adapter][0]:
        return None, None
    return SPLIT_BY_PREFIX[m.group(1)], m.group(2)


def record_ok(e: Any, ans_key: str = "answers") -> bool:
    """레코드(data[] 원소) 모양 — 아니면 그 레코드는 parse_error 로 센다(파일은 그대로)."""
    if not isinstance(e, dict) or not str(e.get("doc_id") or "").strip() or not isinstance(e.get("paragraphs"), list):
        return False
    for p in e["paragraphs"]:
        if not (isinstance(p, dict) and isinstance(p.get("context"), str) and str(p.get("context_id") or "").strip()
                and isinstance(p.get("qas"), list)):
            return False
        for q in p["qas"]:
            if not (isinstance(q, dict) and str(q.get("question_id") or "").strip() and isinstance(q.get(ans_key), dict)):
                return False
    return True


def ctx_key(e: dict[str, Any], p: dict[str, Any]) -> tuple[str, str]:
    return (unicodedata.normalize("NFC", str(e["doc_id"])).strip(), unicodedata.normalize("NFC", str(p["context_id"])).strip())


#: 표가 `context` 밖 `tbs[].table`(HTML)에 따로 있는 어댑터 — 오프셋 기준 S = `context` + 표 HTML 을 이어 붙인 것(§4.5 ⑥, 151)
TABLE_ADAPTERS = ("mrc_paragraphs",)


def source_text(p: dict[str, Any], adapter: str = ADAPTER) -> str:
    """오프셋 기준 문자열 S(§4.5 ①·⑥) — 016·017 은 `context` 그대로, 151 은 `context` 뒤에 `tbs[0].table`·`tbs[1].table`… 을 구분자 없이 이음."""
    s = p["context"]
    if adapter in TABLE_ADAPTERS and isinstance(p.get("tbs"), list):
        s += "".join(t["table"] for t in p["tbs"] if isinstance(t, dict) and isinstance(t.get("table"), str))
    return s


def ctx_hash(p: dict[str, Any], adapter: str = ADAPTER) -> str:
    return hashlib.sha256(source_text(p, adapter).encode("utf-8")).hexdigest()


def doc_base_id(source: str, key: tuple[str, str]) -> str:
    return f"{source}:{key[0]}:{key[1]}"


def doc_src(e: dict[str, Any], p: dict[str, Any]) -> dict[str, Any]:
    src: dict[str, Any] = {k: e.get(k) for k in DOC_SRC_KEYS}
    cls = e.get("doc_class") if isinstance(e.get("doc_class"), dict) else {}
    src["class"] = cls.get("class")
    src["code"] = cls.get("code")
    src["context_id"] = p.get("context_id")
    return src


@dataclass
class Rendered:
    doc: DocOut
    index: PosIndex | None      # 위치 대응표(렌더 정본 text 와 한 글자라도 다르면 None — 다시 찾기만)


def render_context(e: dict[str, Any], p: dict[str, Any], doc_id: str, doc_kind: str = "mrc016_context", adapter: str = ADAPTER) -> Rendered:
    """지문 문서: `# <doc_title>` + 빈 줄 + context 를 §4.1 로 렌더. 오프셋 기준 S = context 원문(헤딩 몫은 대응표가 흡수)."""
    ctx = DocCtx()
    title = head(nfc(e.get("doc_title"), ctx)) or f"[{e.get('doc_id')}]"
    S = source_text(p, adapter)
    body = paragraphs(clean(S, ctx), ctx)
    head_line = f"# {title}"
    text = join_blocks([head_line, body])
    index = None
    if body:
        t = render_tracked(S)
        if t.s == body and unicodedata.normalize("NFC", text) == text:
            index = PosIndex([None] * (len(head_line) + 2) + t.p)
    d = DocOut(id=doc_id, doc_kind=doc_kind, text=text, src=norm_src(doc_src(e, p), ctx), ctx=ctx, is_main=True,
               body_text=body, doc_role="qa_context")
    if not has_body(body):
        d.exclude_reason = "empty_body"
        d.flags.append("empty_body")
    return Rendered(d, index)


def kind_of(subset: str, q: dict[str, Any]) -> str:
    """원천 필드 is_impossible = true → unanswerable(하위와 무관하게 — 원천 필드가 먼저), 그 밖은 하위로."""
    if q.get("is_impossible") is True:
        return "unanswerable"
    return KIND_BY_SUBSET.get(subset, "span")


#: 답·근거 대조 방식(계약 판 7, D2-0069 ⑬) — 원천 줄바꿈·`<br>` 를 공백 하나로 접어 비교
WS = "fold"


def keep_source(rec: dict[str, Any], field: str, source_value: str, located: str) -> None:
    """스팬·근거 text(렌더 구간 글자)가 원천 문자열(NFC)과 다르면 원천 값을 metadata.src 에 원래 필드 이름으로(D2-0113 ②)."""
    v = unicodedata.normalize("NFC", source_value)
    if located != v:
        rec["metadata"]["src"][field] = v


def qa_items(e: dict[str, Any], p: dict[str, Any], rend: Rendered, *, subset: str, split: str, source: str,
             origin_method: str, raw_file_id: str, raw_sha256: str, origin_model: str | None = None, ans_key: str = "answers",
             adapter: str = ADAPTER) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """문단 하나의 문항들 → QA 기록. 스팬·근거는 §4.5 ①~④ 로 rend.doc.text 기준 오프셋."""
    S = source_text(p, adapter)
    text = unicodedata.normalize("NFC", rend.doc.text)
    dsrc = doc_src(e, p)
    side = {"offset_invalid": 0, "m_mapped": 0, "m_searched": 0, "span_failed": 0, "span_verified": 0}
    out: list[dict[str, Any]] = []
    for q in p["qas"]:
        a = q.get(ans_key) or {}
        kind = kind_of(subset, q)
        qid = unicodedata.normalize("NFC", str(q["question_id"])).strip()
        src = {**dsrc, "qa_type": q.get("qa_type"), "question_id": q.get("question_id"),
               "is_impossible": q.get("is_impossible"), "answer_start": a.get("answer_start"),
               "clue_start": a.get("clue_start")}
        rec = Q.skeleton(source=source, kind=kind, subset=subset, src_item_id=qid, group_id=rend.doc.id, src=src,
                         src_split=split, origin_method=origin_method, origin_model=origin_model,
                         raw_file_id=raw_file_id, raw_sha256=raw_sha256,
                         context_mode="embedded")
        rec["doc_ref"] = {"doc_id": rend.doc.id, "src_key": "doc_id", "src_value": unicodedata.normalize(
            "NFC", str(e["doc_id"])).strip(), "resolved": True}
        flags: set[str] = set()
        methods: list[str] = []
        rec["prompt"]["question"] = Q.text_or_none(q.get("question"))
        if rec["prompt"]["question"] is None:
            flags.add("prompt_missing")
        T = a.get("text") if isinstance(a.get("text"), str) else None
        ans = Q.text_or_none(T)

        def span_of(target: str | None, start: Any, methods: list[str] = methods) -> dict[str, Any] | None:
            if target is None:
                return None
            if start is None:  # 원천 오프셋이 없는 답 스팬 — 옮길 기준이 없음
                side["span_failed"] += 1
                return None
            loc = relocate(S, start, target, text, rend.index, ws=WS)
            if loc.source_invalid:
                side["offset_invalid"] += 1
            if loc.method is None:
                side["span_failed"] += 1
                return None
            side[f"m_{loc.method}"] += 1
            side["span_verified"] += 1
            methods.append(loc.method)
            keep_source(rec, "text", target, text[loc.start:loc.end])
            return {"start": loc.start, "end": loc.end, "text": text[loc.start:loc.end]}

        if kind == "span":
            if ans is None:
                flags.add("answer_missing")
            else:
                rec["answer"]["text"] = ans
                sp = span_of(T, a.get("answer_start"))
                if sp is None:
                    flags.add("span_relocate_failed")
                else:
                    rec["answer"]["spans"] = [sp]
        elif kind == "boolean":
            if ans is None:
                flags.add("answer_missing")
            else:
                rec["answer"]["label"] = ans
                rec["answer"]["polarity"] = POLARITY.get(ans.strip(), "unknown")
        elif kind == "choice":
            opts = a.get("options") if isinstance(a.get("options"), list) else []
            rec["prompt"]["options"] = [{"text": unicodedata.normalize("NFC", str(o)), "src_pos": i} for i, o in enumerate(opts)]
            if ans is None or not opts:
                flags.add("answer_missing")
                rec["answer"]["text"] = ans
            else:
                rec["answer"]["text"] = ans
                idx = next((i for i, o in enumerate(rec["prompt"]["options"]) if o["text"] == ans), None)
                if idx is None:
                    flags.add("answer_not_in_options")
                else:
                    rec["answer"]["choice_index"] = idx
        else:  # unanswerable — 답 「없음」 이 정답. 원천의 그럴듯한 오답 스팬은 plausible_spans(실패해도 제외하지 않음)
            rec["answer"]["unanswerable"] = True
            if a.get("answer_start") is not None:
                sp = span_of(T or "", a.get("answer_start")) if T else None
                if sp is None:
                    if not T:
                        side["span_failed"] += 1
                    flags.add("span_relocate_failed_plausible")
                else:
                    rec["answer"]["plausible_spans"] = [sp]
        clue = a.get("clue_text")
        if isinstance(clue, str) and clue.strip():
            ev: dict[str, Any] = {"text": unicodedata.normalize("NFC", clue), "start": None, "end": None,
                                  "src_field": "clue_text"}
            loc = relocate(S, a.get("clue_start"), clue, text, rend.index, ws=WS)
            if loc.source_invalid:
                side["offset_invalid"] += 1
            if loc.method:
                ev["start"], ev["end"] = loc.start, loc.end
                ev["text"] = text[loc.start:loc.end]   # 공백 접기로 찾으면 렌더 구간 글자(qa.spans_match_doc)
                keep_source(rec, "clue_text", clue, ev["text"])
                methods.append(loc.method)
                side[f"m_{loc.method}"] += 1
            else:
                flags.add("evidence_unlocated")
            rec["evidence"].append(ev)
        plausible_failed = "span_relocate_failed_plausible" in flags
        flags.discard("span_relocate_failed_plausible")
        rec = Q.finish(rec, flags, methods)
        if plausible_failed:  # flag 만(답 「없음」 은 유효 — exclude 아님, §4.5 ④)
            rec["triage"]["flags"] = sorted(set(rec["triage"]["flags"]) | {"span_relocate_failed"})
        out.append(rec)
    return out, side
