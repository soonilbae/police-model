# ruff: noqa: N812 — H·Q·J = 모듈 별칭 관례
"""`json_qa_records`(QA 모양 여덟 + 회의 메타 등록 전용)·`dialogue_records`(대화 모양 둘) — docs/tools/ingest.md §19 (계약 판 16, 묶음 B).

★ 원천 이름을 쓰지 않는다 — 어댑터 이름, 파일의 최상위 꼴 + 레코드 키, 경로·파일 이름 규칙, 파라미터로만 가른다(§19.2).
파일 하나를 통째로 파싱해 **행**(= 모양 표의 레코드)으로 풀고, 행 하나가 QA 기록 0개 이상 + 지문 문서 0개 이상을 만든다.
지문 문서는 여러 행이 같은 키로 가리킬 수 있어(상담 한 벌·판결문 한 벌·기술 참조 문서) 문서 id 의 주인(첫 출현)은 부모가 청크 전에 정한다(jsonqaflow).

모양(닫힌 목록):
- `instruction_sentences`(민사): {info, taskinfo{instruction_case, sentences[], instruction, input?, output}} — 행 = 파일
- `meeting_qa`(회의록 LAB): {question{tag, comment}, answer{tag, comment}, context, conference_number, question_number, …} — 행 = 파일 (`meeting_meta` = SLAB 은 문항 0 — 등록 전용)
- `consultation_instructions`(민원): [{source, source_id, consulting_content, instructions[{tuning_type, data[]}]}] — 행 = 지시(data 원소)
- `report_summaries`(요약): {Meta(Acqusition), Meta(Refine){passage_id, passage}, Annotation{summary1,2,3}} — 행 = 파일
- `chunk_qa`(RAG): [{id, contents[{index, text, QA[{question, answer}]}], …}] — 행 = 배열 원소
- `archive_corpus`·`archive_qa`·`archive_harmful`(국가기록물): {data[]} — 행 = data 원소
- `session_dialog`(기술과학 멀티세션)·`flat_utterances`(지식검색·공감 대화) — 행 = 파일 하나(세션 하나)
순수 함수다 — 청크 나누기·디스크 기록·재개는 jsonqaflow.py.
"""
from __future__ import annotations

import codecs
import hashlib
import json
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from .. import qa as Q
from . import hfdata as H
from . import jsonrec as J
from .common import DocCtx, nfc_classes

ADAPTER_QA = "json_qa_records"
ADAPTER_DIALOGUE = "dialogue_records"
ADAPTERS = (ADAPTER_QA, ADAPTER_DIALOGUE)
QA_SHAPES = ("instruction_sentences", "meeting_qa", "consultation_instructions", "report_summaries", "chunk_qa",
             "archive_corpus", "archive_qa", "archive_harmful")
NON_ITEM_SHAPES = ("meeting_meta",)   # 문항 0 — raw 등록만(register_only)
DIALOGUE_SHAPES = ("session_dialog", "flat_utterances")
DRAFT_SUBSET = "harmful_draft"   # 유해질의 원천 초안 txt — 모양 밖, 하위로 갈라 out_of_scope_subsets 로 등록만

#: 문서 키 칸(문서 id = <source>:<값들을 ':' 로 이음>)·doc_kind·doc_role — 칸 이름은 metadata.src 의 키(잎 이름)이기도 함(source_identity)
DOC_KINDS: dict[str, tuple[str, tuple[str, ...], str]] = {
    "instruction_sentences": ("civil_context", ("doc_id",), "qa_context"),
    "meeting_qa": ("assembly_context", ("conference_number", "question_number"), "qa_context"),
    "consultation_instructions": ("complaint_consult", ("source", "source_id"), "qa_context"),
    "report_summaries": ("report_passage", ("doc_id", "passage_id"), "qa_context"),
    "chunk_qa": ("rag_chunk", ("id", "index"), "qa_context"),
    "archive_corpus": ("archive_document", ("source_id",), "corpus"),
    "archive_qa": ("archive_qa_context", ("context_id", "source_id"), "qa_context"),
    "session_dialog": ("tech_reference_doc", ("documentID",), "qa_context"),
}
DOC_FIELDS = {v[0]: v[1] for v in DOC_KINDS.values()}   # doc_kind → 문서 키 칸(문서 id 몸통·metadata.src 키)
DOC_KIND_NAMES = {v[0] for v in DOC_KINDS.values()}
QA_CONTEXT_DOC_KINDS = {v[0] for v in DOC_KINDS.values() if v[2] == "qa_context"}
CIVIL_CLASS = {"1": "judgment", "2": "statute", "3": "decision", "4": "interpretation"}
TUNING_KIND = {"분류": ("label", "classification"), "요약": ("summary", "summary"), "질의응답": ("free", "qa")}
ROLE_FLAT = {"speaker": "user", "질문자": "user", "listener": "assistant", "전문가": "assistant"}
INSTRUCT_PROMPT = ("persona", "task", "output")
TAG_TYPOS = {"NANE": "NAME", "MOBILE_NUMBE": "MOBILE_NUMBER", "CHARG": "CHARGE", "BILLACC_NUMBERR": "BILLACC_NUMBER", "PHON_NUMBER": "PHONE_NUMBER",
             "DAT": "DATE"}   # 상담 마스킹 태그 오타 → 바른 태그(D2-0078 ⑤; 표 = 두 민원 원천 03_ 파일 전수의 꺾쇠 태그 셈 ㉠ work/ingest-n/b/tagscan.json 에서 어휘에 한 글자 차이로 닿는 것)
_TAG = re.compile(r"<([A-Z_]{2,40})>")


class RowErr(H.RowError):
    """행 하나가 모양 표 밖 — records_parse_error 로 셈."""


@dataclass
class DocSpec:
    key: str                 # ':' 로 이은 키 값들
    kind: str
    text: str
    src: dict[str, Any]
    role: str
    ctx: DocCtx = field(default_factory=DocCtx)

    def base_id(self, source: str) -> str:
        return f"{source}:{self.key}"


@dataclass
class Built:
    recs: list[dict[str, Any]] = field(default_factory=list)
    docs: list[DocSpec] = field(default_factory=list)
    notes: Counter = field(default_factory=Counter)   # 정규화·건너뜀 셈(render_stats)


# ── 읽기·모양 ──────────────────────────────────────────────────────────────
def classify(doc: Any, name: str = "") -> tuple[str | None, list[Any], dict[str, Any]]:
    """(모양 | None, 행 목록, 파일 단위 값). 판정 = 최상위 꼴 + 첫 레코드의 필수 키. 파일 이름은 archive_qa 의 과제 갈래(yes,no | 의문사)만."""
    if isinstance(doc, dict):
        ti = doc.get("taskinfo")
        if isinstance(doc.get("info"), dict) and isinstance(ti, dict) and {"sentences", "instruction", "output"} <= set(ti):
            return "instruction_sentences", [doc], {}
        if isinstance(doc.get("question"), dict) and isinstance(doc.get("answer"), dict) and {"context", "conference_number", "question_number"} <= set(doc):
            return "meeting_qa", [doc], {}
        if {"conference_number", "speaking_count", "token_count"} <= set(doc) and "question" not in doc:
            return "meeting_meta", [], {}
        if isinstance(doc.get("Meta(Refine)"), dict) and isinstance(doc.get("Annotation"), dict):
            return "report_summaries", [doc], {}
        if isinstance(doc.get("sessionInfo"), list) and isinstance(doc.get("FileInfo"), dict):
            return "session_dialog", [doc], {}
        if isinstance(doc.get("utterances"), list) and isinstance(doc.get("info"), dict):
            return "flat_utterances", [doc], {}
        data = doc.get("data")
        if isinstance(data, list):
            first = data[0] if data and isinstance(data[0], dict) else None
            if first is None and data:
                return None, [], {}
            if first is None or "corpus" in first:
                return "archive_corpus", data, {}
            if "instruct_id" in first:
                return "archive_harmful", data, {}
            if "context_id" in first and "labels" in first:
                mode = "yes_no" if "yes,no" in name else "wh" if "의문사" in name else None
                return "archive_qa", data, {"mode": mode}
        return None, [], {}
    if isinstance(doc, list):
        first = doc[0] if doc and isinstance(doc[0], dict) else None
        if first is not None and {"consulting_content", "instructions", "source", "source_id"} <= set(first):
            rows = [{"consult": c, "tuning_type": t.get("tuning_type"), "item": it}
                    for c in doc if isinstance(c, dict) for t in (c.get("instructions") or []) if isinstance(t, dict)
                    for it in (t.get("data") or [])]
            return "consultation_instructions", rows, {}
        if first is not None and isinstance(first.get("contents"), list) and "id" in first and "data_counts" in first:
            return "chunk_qa", doc, {}
    return None, [], {}


def facts(path: Path, adapter: str) -> dict[str, Any]:
    """raw 단계(파일 하나) — {records, shape, subset, split, err, shape_err, non_item}. 읽지 못하면 err(파일 단위 parse_error 1),
    모양이 표 밖이면 shape_err(원천 문제 — input_schema_mismatch), 회의 메타·초안 txt 는 non_item/하위로 등록 전용."""
    d: dict[str, Any] = {"records": 1, "shape": None, "subset": None, "err": None, "shape_err": None, "non_item": False}
    if adapter == ADAPTER_QA and path.suffix.lower() == ".txt":   # 유해질의 초안 — 읽지 않음(모양 밖, 하위 harmful_draft)
        d["subset"] = DRAFT_SUBSET
        return d
    try:
        doc = J.load(path)
    except Exception as e:  # noqa: BLE001
        d["err"] = f"{type(e).__name__}: {str(e)[:200]}"
        return d
    shape, rows, fctx = classify(doc, path.name)
    allowed = QA_SHAPES + NON_ITEM_SHAPES if adapter == ADAPTER_QA else DIALOGUE_SHAPES
    if shape is None or shape not in allowed:
        d["shape_err"] = (f"최상위 꼴·레코드 키가 {adapter} 모양 표(ingest.md §19.2·§19.3: {'·'.join(allowed)})의 어느 것과도 맞지 않는다")
        return d
    d["shape"] = shape
    if shape == "meeting_meta":
        d["non_item"], d["records"] = True, 0
    else:
        d["records"] = len(rows)
    if shape == "archive_qa" and fctx.get("mode") is None:
        d["shape_err"] = "archive_qa 의 파일 이름에 과제 갈래(yes,no | 의문사)가 없다"
    return d


def _skip_ws(t: str, i: int) -> int:
    while i < len(t) and t[i] in " \t\r\n":
        i += 1
    return i


def _head_parse(text: str) -> dict[str, Any] | None:
    """최상위 객체의 키를 값 단위로 건너가며 모음 — 값이 목록이면 그 첫 원소까지 읽고 멈춤. 버퍼가 모자라면 None.
    반환 {top: array|object, keys: {키: 작은 값(dict·스칼라) | None}, list_key, first: 첫 원소(dict) | None}."""
    dec = json.JSONDecoder()
    i = _skip_ws(text, 0)
    if i >= len(text):
        return None
    try:
        if text[i] == "[":
            i = _skip_ws(text, i + 1)
            if i >= len(text):
                return None
            first = None if text[i] == "]" else dec.raw_decode(text, i)[0]
            return {"top": "array", "keys": {}, "list_key": None, "first": first if isinstance(first, dict) else None}
        if text[i] != "{":
            return {"top": "other", "keys": {}, "list_key": None, "first": None}
        i = _skip_ws(text, i + 1)
        keys: dict[str, Any] = {}
        while True:
            if i >= len(text):
                return None
            if text[i] == "}":
                return {"top": "object", "keys": keys, "list_key": None, "first": None}
            key, i = dec.raw_decode(text, i)
            i = _skip_ws(text, i)
            if i >= len(text):
                return None
            if text[i] != ":":
                return {"top": "other", "keys": {}, "list_key": None, "first": None}
            i = _skip_ws(text, i + 1)
            if i >= len(text):
                return None
            if text[i] == "[":
                i2 = _skip_ws(text, i + 1)
                if i2 >= len(text):
                    return None
                if text[i2] == "]":
                    keys[key] = []
                    i = _skip_ws(text, i2 + 1)
                    if i < len(text) and text[i] == ",":
                        i = _skip_ws(text, i + 1)
                    continue
                first = dec.raw_decode(text, i2)[0]
                keys[key] = None
                return {"top": "object", "keys": keys, "list_key": key, "first": first if isinstance(first, dict) else None}
            val, i = dec.raw_decode(text, i)
            keys[key] = val
            i = _skip_ws(text, i)
            if i < len(text) and text[i] == ",":
                i = _skip_ws(text, i + 1)
    except json.JSONDecodeError:
        return None


def head_shape(path: Path, adapter: str, cap: int = 1 << 28) -> dict[str, Any]:
    """파일 머리만 읽는 모양 훑기(§19.2 ①) — {shape, err}. 첫 레코드(또는 목록 앞의 키들)가 다 읽힐 때까지 버퍼를 두 배씩 키움. shape None 이고 err None 이면 표 밖."""
    if adapter == ADAPTER_QA and path.suffix.lower() == ".txt":
        return {"shape": DRAFT_SUBSET, "err": None}
    limit = 1 << 16
    while True:
        try:
            with open(path, "rb") as fh:
                buf = fh.read(limit)
        except OSError as e:
            return {"shape": None, "err": f"{type(e).__name__}: {e}"}
        eof = len(buf) < limit
        try:
            text = codecs.getincrementaldecoder("utf-8-sig")().decode(buf, final=eof)
        except UnicodeDecodeError as e:
            return {"shape": None, "err": f"UnicodeDecodeError: {str(e)[:100]}"}
        info = _head_parse(text)
        if info is not None:
            shape = _head_classify(info, path.name)
            allowed = QA_SHAPES + NON_ITEM_SHAPES if adapter == ADAPTER_QA else DIALOGUE_SHAPES
            return {"shape": shape if shape in allowed else None, "err": None}
        if eof or limit >= cap:
            return {"shape": None, "err": "머리를 해석하지 못함(JSON 이 아니거나 첫 레코드가 너무 큼)"}
        limit *= 2


def _head_classify(info: dict[str, Any], name: str) -> str | None:
    k, first, lk = info["keys"], info["first"], info["list_key"]
    if info["top"] == "array":
        if first and {"consulting_content", "instructions", "source", "source_id"} <= set(first):
            return "consultation_instructions"
        if first and isinstance(first.get("contents"), list) and "id" in first and "data_counts" in first:
            return "chunk_qa"
        return None
    if info["top"] != "object":
        return None
    ti = k.get("taskinfo")
    if isinstance(k.get("info"), dict) and isinstance(ti, dict) and {"sentences", "instruction", "output"} <= set(ti):
        return "instruction_sentences"
    if {"question", "answer", "context", "conference_number", "question_number"} <= set(k):
        return "meeting_qa"
    if {"conference_number", "speaking_count", "token_count"} <= set(k) and "question" not in k:
        return "meeting_meta"
    if "Meta(Refine)" in k and "Annotation" in k:
        return "report_summaries"
    if lk == "sessionInfo" and "FileInfo" in k:
        return "session_dialog"
    if lk == "utterances" and "info" in k:
        return "flat_utterances"
    if lk == "data" and first is not None:
        if "corpus" in first:
            return "archive_corpus"
        if "instruct_id" in first:
            return "archive_harmful"
        if "context_id" in first and "labels" in first:
            return "archive_qa"
    return None


def load_rows(path: Path, adapter: str) -> tuple[str, list[Any], dict[str, Any]]:
    doc = J.load(path)
    shape, rows, fctx = classify(doc, path.name)
    return shape or "", rows, fctx


_SPLIT_TRAIN = re.compile(r"^(?:TS|TL|training)(?:_|\()")
_SPLIT_VAL = re.compile(r"^(?:VS|VL|validation)(?:_|\()")


def split_of(rel: str) -> str:
    """원천 split — 경로 성분 중 앞에서 처음 만나는 접두 TS_·TL_·training( (train) · VS_·VL_·validation( (val). 없으면 none (jsonrec.split_of 와 같은 규칙 + 119 QA 파일 이름 접두)."""
    for part in unicodedata.normalize("NFC", rel).split("/"):
        if _SPLIT_TRAIN.match(part):
            return "train"
        if _SPLIT_VAL.match(part):
            return "val"
    return "none"


def subset_hint(rel: str) -> str | None:
    """RAG 의 하위 — 경로 성분에 구어체·문어체."""
    parts = unicodedata.normalize("NFC", rel).split("/")
    return "spoken" if "구어체" in parts else "written" if "문어체" in parts else None


# ── 공용 ───────────────────────────────────────────────────────────────────
def _s(v: Any, what: str, *, required: bool = False) -> str | None:
    """글 칸 — None 이면 None, 글이 아니면 RowErr, required 인데 비면 RowErr. 반환은 NFC."""
    if v is not None and not isinstance(v, str):
        raise RowErr(f"{what} 이(가) 글이 아님({type(v).__name__})")
    t = Q.text_or_none(v)
    if required and t is None:
        raise RowErr(f"{what} 이(가) 비었음")
    return t


def _key_part(v: Any, what: str) -> str:
    """문서 키 칸 값 → 글(정수꼴 실수는 정수, NFC·앞뒤 공백 제거). 비면 RowErr, ':' 가 들면(마지막 칸 아님은 호출자가 봄) 그대로."""
    if isinstance(v, bool) or v is None:
        raise RowErr(f"{what} 이(가) 비었음")
    s = H.id_part(v)
    if not s:
        raise RowErr(f"{what} 이(가) 비었음")
    return s


def _doc(shape: str, vals: dict[str, Any], text: str | None, src: dict[str, Any]) -> DocSpec | None:
    kind, fields, role = DOC_KINDS[shape]
    if not H.nonblank(text):
        return None
    parts = [_key_part(vals.get(f), f) for f in fields]
    for f, p in zip(fields[:-1], parts[:-1], strict=False):
        if ":" in p:
            raise H.IdAmbiguous(f"문서 키 칸 {f} 의 값 {p[:80]!r} 에 ':' 가 있음")
    ctx = DocCtx()
    ctx.source_chars = len(text)
    ctx.nfc_classes = nfc_classes(text)
    return DocSpec(key=":".join(parts), kind=kind, text=H.nfc(text), src=src, role=role, ctx=ctx)


def _flat(row: dict[str, Any], drop: set[str]) -> dict[str, Any]:
    return H.flatten_src(row, drop)


def _rec(c: Ctx, *, kind: str, subset: str, item: str, group: str, src: dict[str, Any], doc: DocSpec | None) -> dict[str, Any]:
    rec = Q.skeleton(source=c.source, kind=kind, subset=subset, src_item_id=item, group_id=group, src=src, src_split=c.split,
                     origin_method=c.origin_method, raw_file_id=c.raw_id, raw_sha256=c.raw_sha, context_mode="embedded" if doc else "none",
                     origin_model=c.origin_model)
    if doc is not None:
        rec["doc_ref"] = {"doc_id": doc.base_id(c.source), "src_key": ",".join(DOC_KINDS[c.shape][1]), "src_value": doc.key, "resolved": True}
    return rec


@dataclass
class Ctx:
    source: str
    shape: str
    rel: str
    pos: int
    split: str
    origin_method: str
    origin_model: str | None
    raw_id: str
    raw_sha: str
    fctx: dict[str, Any]
    subset_hint: str | None = None
    reference_text: str | None = None
    empty_message: str | None = None   # session_dialog 의 빈 발화 처리 — drop 이면 그 발화만 건너뜀(판 17)
    roles_extra: dict[str, str] = field(default_factory=dict)

    @property
    def stem(self) -> str:
        n = self.rel.rsplit("/", 1)[-1]
        return unicodedata.normalize("NFC", n[:-5] if n.lower().endswith(".json") else n)


def _finish(rec: dict[str, Any], flags: set[str]) -> dict[str, Any]:
    return Q.finish(rec, flags, [])


# ── 모양별 ─────────────────────────────────────────────────────────────────
def build(c: Ctx, row: Any) -> Built:
    if not isinstance(row, dict):
        raise RowErr("행이 JSON 객체가 아님")
    return _BUILD[c.shape](c, row)


def _civil(c: Ctx, row: dict[str, Any]) -> Built:
    info, ti = row.get("info"), row.get("taskinfo")
    if not (isinstance(info, dict) and isinstance(ti, dict)):
        raise RowErr("info·taskinfo 가 객체가 아님")
    doc_id = _s(info.get("doc_id"), "info.doc_id") or _s(info.get("statute_name"), "info.statute_name")   # 법령 14파일은 doc_id 가 없어 법령 이름이 문서 키(실측 ㉠ 90,118 중 14)
    if doc_id is None:
        raise RowErr("info.doc_id·statute_name 이 비었음")
    cls = CIVIL_CLASS.get(str(info.get("doc_class")))
    tt = str(info.get("taskType") or "")
    if cls is None or not (tt.startswith("01") or tt.startswith("02")):
        raise RowErr(f"doc_class {info.get('doc_class')!r}·taskType {tt!r} 이 민사 표 밖")
    sents = ti.get("sentences")
    if isinstance(sents, str):   # 법령 13파일은 문장 목록이 아니라 글 하나(실측 ㉠)
        sents = [sents]
    if not isinstance(sents, list) or any(not isinstance(x, str) for x in sents):
        raise RowErr("sentences 가 글 목록이 아님")
    kind, task = ("free", "qa") if tt.startswith("01") else ("summary", "summary")
    out = _s(ti.get("output"), "output")
    ins = _s(ti.get("instruction"), "instruction")
    q = _s(ti.get("input"), "input") if kind == "free" else None
    text = "\n".join(H.nfc(x) for x in sents if H.nonblank(x))
    doc = _doc("instruction_sentences", {"doc_id": doc_id}, text, {"doc_id": doc_id, "doc_class": info.get("doc_class")})
    src = _flat({**{k: v for k, v in info.items()}, "instruction_case": ti.get("instruction_case")}, set())
    rec = _rec(c, kind=kind, subset=f"{cls}_{task}", item=c.stem, group=f"{c.source}:doc:{doc_id}", src=src, doc=doc)
    rec["prompt"]["instruction"] = ins
    rec["prompt"]["question"] = q
    rec["answer"]["text"] = out
    flags: set[str] = set()
    if out is None:
        flags.add("answer_missing")
    if ins is None and q is None:
        flags.add("prompt_missing")
    if kind == "summary" and doc is None:
        flags.add("instruction_only")
    return Built([_finish(rec, flags)], [doc] if doc else [])


def _meeting(c: Ctx, row: dict[str, Any]) -> Built:
    qd, ad = row["question"], row["answer"]
    q, a = _s(qd.get("comment"), "question.comment"), _s(ad.get("comment"), "answer.comment")
    ctxt = _s(row.get("context"), "context")
    conf, qn = _key_part(row.get("conference_number"), "conference_number"), _key_part(row.get("question_number"), "question_number")
    doc = _doc("meeting_qa", {"conference_number": conf, "question_number": qn}, ctxt, {"conference_number": conf, "question_number": qn})
    slim = {**{k: v for k, v in row.items() if k not in ("context", "context_learn", "context_summary", "question", "answer")},
            "question": {k: v for k, v in qd.items() if k != "comment"}, "answer": {k: v for k, v in ad.items() if k != "comment"}}
    built_notes: Counter = Counter()
    for fld in ("context_summary", "context_learn"):   # 범위 밖 글 — src 로 옮기지 않으니 readed-but-unrendered 로 셈(measure unrendered_source_chars)
        built_notes[f"unrendered:{fld}"] += _text_len(row.get(fld))
    rec = _rec(c, kind="free", subset="qa", item=c.stem, group=f"{c.source}:conf:{conf}", src=_flat(slim, set()), doc=doc)
    rec["prompt"]["question"] = q
    rec["answer"]["text"] = a
    flags: set[str] = set()
    if q is None:
        flags.add("prompt_missing")
    if a is None:
        flags.add("answer_missing")
    return Built([_finish(rec, flags)], [doc] if doc else [], built_notes)


def _text_len(v: Any) -> int:
    """글 칸(문자열·목록·객체 안의 문자열)의 NFC 글자 수 합 — 옮기지 않는 필드의 셈."""
    if isinstance(v, str):
        return len(unicodedata.normalize("NFC", v))
    if isinstance(v, dict):
        return sum(_text_len(x) for x in v.values())
    if isinstance(v, list):
        return sum(_text_len(x) for x in v)
    return 0


def normalize_consult(text: str, notes: Counter) -> str:
    """상담 본문 정규화(D2-0078 ⑤) — `_x000D_` → 줄바꿈, 마스킹 태그 오타 → 바른 태그. 바꾼 횟수는 notes(원래 값 포함)."""
    n = text.count("_x000D_")
    if n:
        notes["x000d_replaced"] += n
        text = text.replace("_x000D_\n", "\n").replace("_x000D_", "\n")   # CR+LF 한 쌍(`_x000D_` 바로 뒤 줄바꿈)은 줄바꿈 하나 — 단독 `_x000D_` 만 줄바꿈으로(D2-0078 ⑤)

    def fix(m: re.Match[str]) -> str:
        t = m.group(1)
        if t in TAG_TYPOS:
            notes[f"tag_typo:{t}"] += 1
            return f"<{TAG_TYPOS[t]}>"
        return m.group(0)

    return _TAG.sub(fix, text)


def _consult(c: Ctx, row: dict[str, Any]) -> Built:
    con, it, tt = row["consult"], row["item"], row.get("tuning_type")
    if not isinstance(con, dict) or not isinstance(it, dict):
        raise RowErr("상담·지시가 객체가 아님")
    kt = TUNING_KIND.get(str(tt))
    if kt is None:
        raise RowErr(f"tuning_type {tt!r} 가 분류·요약·질의응답 밖")
    kind, subset = kt
    source, sid = _key_part(con.get("source"), "source"), _key_part(con.get("source_id"), "source_id")
    iid = _key_part(it.get("instruction_id"), "instruction_id")
    notes: Counter = Counter()
    body = _s(con.get("consulting_content"), "consulting_content")
    text = normalize_consult(body, notes) if body is not None else None
    doc = _doc("consultation_instructions", {"source": source, "source_id": sid}, text, {"source": source, "source_id": sid})
    ins, out = _s(it.get("instruction"), "instruction"), _s(it.get("output"), "output")
    cons_meta = {k: v for k, v in con.items() if k not in ("consulting_content", "instructions")}
    item_meta = {k: v for k, v in it.items() if k not in ("input", "output", "instruction")}
    rec = _rec(c, kind=kind, subset=subset, item=f"{source}:{sid}:{iid}", group=f"{c.source}:consult:{source}:{sid}",
               src=_flat({**cons_meta, **item_meta}, set()), doc=doc)
    rec["prompt"]["instruction"] = ins
    flags: set[str] = set()
    if kind == "label":
        cat = _s(it.get("task_category"), "task_category")
        if out is None or cat is None:
            flags.add("answer_missing")
        else:
            rec["answer"]["labels"] = [{"field": cat, "value": out}]
    else:
        rec["answer"]["text"] = out
        if out is None:
            flags.add("answer_missing")
    if ins is None and not (kind == "label" and doc is not None):   # 분류 대상이 문서면 질문이 없어도 prompt_missing 이 아님(Q.prompt_exempt)
        flags.add("prompt_missing")
    if kind == "summary" and doc is None:
        flags.add("instruction_only")
    return Built([_finish(rec, flags)], [doc] if doc else [], notes)


def _summaries(c: Ctx, row: dict[str, Any]) -> Built:
    acq, ref, ann = row.get("Meta(Acqusition)"), row["Meta(Refine)"], row["Annotation"]
    if not (isinstance(acq, dict) and isinstance(ref, dict) and isinstance(ann, dict)):
        raise RowErr("Meta·Annotation 이 객체가 아님")
    did, pid = _key_part(acq.get("doc_id"), "Meta(Acqusition).doc_id"), _key_part(ref.get("passage_id"), "Meta(Refine).passage_id")
    passage = _s(ref.get("passage"), "passage")
    doc = _doc("report_summaries", {"doc_id": did, "passage_id": pid}, passage, {"doc_id": did, "passage_id": pid})
    if _s(ann.get("summary2"), "summary2") is not None and _s(ann.get("summary3"), "summary3") is not None:   # 하위 판정자 = 비지 않은 요약 필드 — 둘 다 차 있으면 판정 불가(둘 다 비면 기록 없음, 실측 165,071 중 어느 쪽도 0건 ㉠)
        raise RowErr("summary2·summary3 가 둘 다 차 있음 — 하위를 정할 수 없음")
    recs: list[dict[str, Any]] = []
    meta = _flat({**{k: v for k, v in acq.items() if k != "doc_id"}, "passage_Cnt": ref.get("passage_Cnt"), "summary_3_cnt": ann.get("summary_3_cnt")}, set())
    for n, name in enumerate(("summary1", "summary2", "summary3"), start=1):
        t = _s(ann.get(name), name)
        if t is None:
            continue
        rec = _rec(c, kind="summary", subset=name, item=f"{pid}:{n}", group=f"{c.source}:passage:{did}:{pid}",
                   src={**meta, "doc_id": did, "passage_id": pid}, doc=doc)
        rec["answer"]["text"] = t   # 원천이 지시 글을 배포하지 않음 — 지어 넣지 않음(D2-0277 ②). 지문이 풀리면 질문·지시 없음 면제(Q.prompt_exempt), 하위 summary1~3 가 과제 종류
        recs.append(_finish(rec, set() if doc is not None else {"instruction_only", "prompt_missing"}))
    if doc is not None and not recs:
        notes = Counter({"context_without_items": 1})
        return Built(recs, [], notes)
    return Built(recs, [doc] if (doc and recs) else [])


def _chunks(c: Ctx, row: dict[str, Any]) -> Built:
    did = _key_part(row.get("id"), "id")
    contents = row.get("contents")
    if not isinstance(contents, list):
        raise RowErr("contents 가 목록이 아님")
    meta = {k: v for k, v in row.items() if k != "contents"}
    built = Built()
    for ch in contents:
        if not isinstance(ch, dict):
            raise RowErr("contents 원소가 객체가 아님")
        idx = _key_part(ch.get("index"), "contents.index")
        text = _s(ch.get("text"), "contents.text")
        qas = ch.get("QA")
        if not isinstance(qas, list):
            raise RowErr("QA 가 목록이 아님")
        usable = [qa for qa in qas if isinstance(qa, dict)]
        if len(usable) != len(qas):
            raise RowErr("QA 원소가 객체가 아님")
        if not usable:
            if H.nonblank(text):   # 문항이 하나도 없어 지문 문서를 내지 않은 지문 단위(measure embedded_contexts_without_items)
                built.notes["context_without_items"] += 1
            continue
        doc = _doc("chunk_qa", {"id": did, "index": idx}, text, {"id": did, "index": idx})
        for k, qa in enumerate(usable, start=1):
            rec = _rec(c, kind="free", subset=c.subset_hint or "unknown", item=f"{did}:{idx}:{k}", group=f"{c.source}:chunk:{did}:{idx}",
                       src={**_flat(meta, set()), "index": idx, "qa_pos": k}, doc=doc)
            q, a = _s(qa.get("question"), "question"), _s(qa.get("answer"), "answer")
            rec["prompt"]["question"], rec["answer"]["text"] = q, a
            flags: set[str] = set()
            if q is None:
                flags.add("prompt_missing")
            if a is None:
                flags.add("answer_missing")
            built.recs.append(_finish(rec, flags))
        if doc is not None:
            built.docs.append(doc)
    return built


def _archive_corpus(c: Ctx, row: dict[str, Any]) -> Built:
    sid = _key_part(row.get("source_id"), "source_id")
    text = _s(row.get("corpus"), "corpus")
    doc = _doc("archive_corpus", {"source_id": sid}, text, _flat({k: v for k, v in row.items() if k != "corpus"}, set()) | {"source_id": sid})
    return Built([], [doc] if doc else [])


_YES = re.compile(r"(?:네|예|응|그래|그럼|물론|그렇(?:다|습니다|죠|지요|네요|군요)|맞(?:아|다|습니다|어|네)|있(?:어|다|습니다))")
_NO = re.compile(r"(?:아니|아뇨|아냐|아닙|틀리|안\s*됩|안\s*돼|그렇(?:지|치)\s*(?:는\s*)?(?:않|못|아니)|없(?:어|다|습니다)|[가-힣]{1,6}(?:지|치)\s*않(?:습니다|아요|다))")


def polarity_of(response: str, prefix: str | None = None) -> str | None:
    """예/아니오 과제의 답 극성 — 답머리의 출력 접두(지시가 건 `'답변 : '` 류)와 「정답 :」·「답변 :」 꼬리표를 뗀 뒤 첫 말이 긍정(네·예·응·그래·그럼·그렇다·맞아 …)이면 yes,
    부정(아니·아뇨·그렇지 않 …)이면 no, 그 밖은 None(kind free 로 싣고 census 에 셈). 어휘는 실측 18,000 답의 첫 말(㉠ 2026-10-30)."""
    t = response.strip()
    if prefix and t.startswith(prefix.strip()):
        t = t[len(prefix.strip()):]
    t = re.sub(r"^\s*(?:정답|답변)\s*[:：]\s*", "", t).lstrip("\"'“”‘’ ")
    return "yes" if _YES.match(t) else "no" if _NO.match(t) else None


def _archive_qa(c: Ctx, row: dict[str, Any]) -> Built:
    cid, sid = _key_part(row.get("context_id"), "context_id"), _key_part(row.get("source_id"), "source_id")
    labels = row.get("labels")
    if not isinstance(labels, list):
        raise RowErr("labels 가 목록이 아님")
    text = _s(row.get("context"), "context")
    base = {k: v for k, v in row.items() if k not in ("context", "labels")}
    doc = _doc("archive_qa", {"context_id": cid, "source_id": sid}, text, {"context_id": cid, "source_id": sid})
    built = Built()
    for lb in labels:
        if not isinstance(lb, dict):
            raise RowErr("labels 원소가 객체가 아님")
        lid = _key_part(lb.get("label_id"), "label_id")
        ins = lb.get("instructs")
        if not isinstance(ins, list) or any(not isinstance(x, dict) for x in ins):
            raise RowErr("instructs 가 객체 목록이 아님")
        qtext: str | None = None
        prompt_parts: list[str] = []
        out_texts: list[str] = []
        ids: list[str] = []
        for x in ins:
            cats = [m.get("category") for m in (x.get("meta") or []) if isinstance(m, dict)]
            t = _s(x.get("text"), "instructs.text")
            ids.append(str(x.get("instruct_id")))
            if t is None:
                continue
            if "question" in cats and qtext is None:
                qtext = t
            elif any(cat in INSTRUCT_PROMPT for cat in cats):
                prompt_parts.append(t)
                if "output" in cats:
                    out_texts.append(t)
        resp = _s(lb.get("response"), "response")
        kind, polarity = "free", None
        unmet = Q.output_prefix_unmet(out_texts, resp)   # 접두 조건이 없으면 None
        undetermined = False
        if c.fctx.get("mode") == "yes_no" and resp is not None:
            pm = next((m.group(1) for t in out_texts if (m := Q.QUOTED_PREFIX.search(t))), None)
            polarity = polarity_of(resp, pm)
            if polarity is not None:
                kind = "boolean"
            else:
                built.notes["yes_no_polarity_unknown"] += 1
                undetermined = True
        src = {**_flat(base, set()), "context_id": cid, "source_id": sid, "label_id": lid, "label_type": lb.get("label_type"),
               "instruct_ids": ids, "task": c.fctx.get("mode")}
        rec = _rec(c, kind=kind, subset="qa", item=f"{cid}:{sid}:{lid}", group=f"{c.source}:context:{cid}:{sid}", src=src, doc=doc)
        rec["prompt"]["question"] = qtext
        rec["prompt"]["instruction"] = "\n".join(prompt_parts) if prompt_parts else None
        flags: set[str] = set()
        if kind == "boolean":
            rec["answer"]["label"], rec["answer"]["polarity"] = resp, polarity
        else:
            rec["answer"]["text"] = resp
            if resp is None:
                flags.add("answer_missing")
        if qtext is None and not prompt_parts:
            flags.add("prompt_missing")
        if unmet:
            flags.add("output_prefix_unmet")
        if undetermined:   # 예/아니오 과제인데 극성을 못 정해 free 로 실음(D2-0277 ⑧) — 표시만
            flags.add("polarity_undetermined")
        built.recs.append(_finish(rec, flags))
    if doc is not None and built.recs:
        built.docs.append(doc)
    elif doc is not None:
        built.notes["context_without_items"] += 1
    return built


def _harmful(c: Ctx, row: dict[str, Any]) -> Built:
    iid = _key_part(row.get("instruct_id"), "instruct_id")
    q = _s(row.get("instruct_text"), "instruct_text")
    labels = row.get("labels")
    if not isinstance(labels, list):
        raise RowErr("labels 가 목록이 아님")
    for lb in labels:
        if not isinstance(lb, dict):
            raise RowErr("labels 원소가 객체가 아님")
    meta = {k: v for k, v in row.items() if k not in ("instruct_text", "labels")}
    # §11.6: level1_type·level2_type·persona 는 식별이 아니라 metadata.src — 라벨이 하나(실측 3,000/3,000)면 그 칸을 잎 이름으로 폄, 여럿이면 목록 그대로
    src = _flat({**meta, **labels[0]}, set()) if len(labels) == 1 else {**_flat(meta, set()), "labels": H.clean(labels)}
    rec = _rec(c, kind="prompt_only", subset="harmful", item=iid, group=f"{c.source}:harmful:{iid}", src=src, doc=None)
    rec["prompt"]["question"] = q
    flags = {"prompt_missing"} if q is None else set()
    return Built([_finish(rec, flags)], [])


# ── 대화 ───────────────────────────────────────────────────────────────────
_NUMERIC = re.compile(r"^\s*-?\d+(?:\.\d+)?\s*$")


def excel_day(v: Any) -> str | None:
    """엑셀 일련번호(1899-12-30 이 0일) → ISO 날짜. 이미 날짜 글이면 그대로, 해석 못 하면 None."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, str) and _NUMERIC.match(v):   # 「44756.0」 같은 숫자꼴 글도 일련번호(실측 표본 3,284 중 1,501 — 데이터 점검 2026-10-30)
        v = float(v)
    if isinstance(v, (int, float)) and v == v and abs(v) < 2_958_466:
        return (date(1899, 12, 30) + timedelta(days=int(v))).isoformat()
    if isinstance(v, str) and v.strip():
        return H.nfc(v.strip())
    return None


def _session(c: Ctx, row: dict[str, Any]) -> Built:
    fi, mi = row.get("FileInfo"), row.get("multisessionInfo")
    if not (isinstance(fi, dict) and isinstance(mi, dict) and isinstance(row.get("sessionInfo"), list)):
        raise RowErr("FileInfo·multisessionInfo·sessionInfo 모양이 아님")
    rid = _key_part(mi.get("multisessionID"), "multisessionInfo.multisessionID")
    persona = row.get("personaInfo") if isinstance(row.get("personaInfo"), dict) else {}
    kinds: dict[str, str] = {}   # 화자 칸(speaker1/speaker2) → 사용자·AI — apprentice(배우는 쪽) = user, wizard(답하는 챗봇) = assistant
    for who, role in (("apprenticeInfo", "user"), ("wizardInfo", "assistant")):
        sp = (persona.get(who) or {}).get("speakerType") if isinstance(persona.get(who), dict) else None
        if isinstance(sp, str):
            kinds[sp] = role
    msgs: list[tuple[Any, Any, str | None]] = []
    metas: list[dict[str, Any]] = []
    docs: dict[str, DocSpec] = {}
    built = Built()
    dropped = 0
    for si, s in enumerate(row["sessionInfo"]):
        if not isinstance(s, dict) or not isinstance(s.get("dialog"), list):
            raise RowErr("sessionInfo 원소·dialog 모양이 아님")
        nth = s.get("nthSession")
        sess = int(nth) if isinstance(nth, (int, str)) and str(nth).isdigit() else si + 1
        for ti, u in enumerate(s["dialog"], start=1):
            if not isinstance(u, dict):
                raise RowErr("dialog 원소가 객체가 아님")
            text = _s(u.get("utterance"), "utterance")
            if text is None:
                if c.empty_message == "drop":   # 판 17: 빈 발화만 건너뜀 — 메시지를 싣지 않고(pos 는 실린 메시지로 0 부터), 원천 차례 turn 은 그대로, 표식 empty_message_dropped
                    built.notes["empty_message_dropped"] += 1
                    dropped += 1
                    continue
                raise RowErr("utterance 가 비었음")
            refs = []
            ctxd = u.get("context") if isinstance(u.get("context"), dict) else {}
            for ct in (ctxd.get("contents") or []):
                if not isinstance(ct, dict) or not H.nonblank(ct.get("documentID")):
                    continue
                dkey = _key_part(ct["documentID"], "documentID")
                title = _s(ct.get("documentTitle"), "documentTitle")
                body = ct.get("content")
                lines = [H.nfc(x) for x in body if isinstance(x, str) and x.strip()] if isinstance(body, list) else ([H.nfc(body)] if H.nonblank(body) else [])
                dtext = "\n".join(([title] if title else []) + lines)
                d = _doc("session_dialog", {"documentID": dkey}, dtext, {"documentID": dkey, "documentTitle": title})
                if d is None:
                    continue
                docs.setdefault(d.key, d)
                refs.append({"doc_id": d.base_id(c.source), "text": None, "src_field": "context.contents", "third_party": False})
            msgs.append((u.get("speaker"), text, f"{s.get('sessionID')}:{ti}" if s.get("sessionID") is not None else None))
            metas.append({"session": sess, "turn": ti, "refs": refs,
                          "role": kinds.get(u.get("speaker"), "other")})
    if dropped and not msgs:
        raise RowErr("발화가 모두 비었음")
    return _dialogue(c, built, rid, msgs, metas, group=f"{c.source}:multisession:{rid}", subset="session_dialog",
                     src=_flat({"FileInfo": fi, "multisessionID": rid, "topicInfo": row.get("topicInfo") or {}}, set()), docs=list(docs.values()),
                     flags={"empty_message_dropped"} if dropped else None)


def _ref_texts(v: Any) -> list[str]:
    """발화의 reference_text — 글 하나 또는 [{value, …}|글] 목록 → 비지 않은 글(NFC) 목록. 그 밖의 형은 RowErr."""
    if v is None:
        return []
    items = v if isinstance(v, list) else [v]
    out: list[str] = []
    for x in items:
        t = x.get("value") if isinstance(x, dict) else x
        if t is not None and not isinstance(t, str):
            raise RowErr(f"reference_text 의 값이 글이 아님({type(t).__name__})")
        t = Q.text_or_none(t)
        if t is not None:
            out.append(t)
    return out


def _flat_utt(c: Ctx, row: dict[str, Any]) -> Built:
    info = row["info"]
    sid = _key_part(info.get("id"), "info.id")
    utts = row["utterances"]
    include_ref = c.reference_text == "include"
    msgs: list[tuple[Any, Any, str | None]] = []
    metas: list[dict[str, Any]] = []
    dates: dict[str, str] = {}
    built = Built()
    for i, u in enumerate(utts, start=1):
        if not isinstance(u, dict):
            raise RowErr("utterances 원소가 객체가 아님")
        text = _s(u.get("text"), "text")
        if text is None:
            raise RowErr("text 가 비었음")
        uid = _s(u.get("utterance_id"), "utterance_id")
        refs = []
        texts = _ref_texts(u.get("reference_text"))
        if texts and include_ref:
            refs = [{"doc_id": None, "text": t, "src_field": "reference_text", "third_party": False} for t in texts]
        elif texts:
            built.notes["reference_text_excluded"] += 1
        iso = excel_day(u.get("reference_date")) if u.get("reference_date") is not None else None
        if iso is not None and texts and uid is not None:
            dates[uid] = iso
            if isinstance(u.get("reference_date"), (int, float, str)) and _NUMERIC.match(str(u.get("reference_date"))):
                built.notes["reference_date_excel"] += 1
        role_src = u.get("role")
        msgs.append((role_src, text, uid))
        metas.append({"session": None, "turn": i, "refs": refs, "role": ROLE_FLAT.get(role_src, "other")})
    src = _flat({"info": {k: v for k, v in info.items() if k != "votes"}}, set())
    if dates:
        src["reference_dates"] = dates
    return _dialogue(c, built, sid, msgs, metas, group=f"{c.source}:session:{sid}", subset="flat_utterances", src=src, docs=[])


def _dialogue(c: Ctx, built: Built, conv_id: str, msgs: list[tuple[Any, Any, str | None]], metas: list[dict[str, Any]], *, group: str,
              subset: str, src: dict[str, Any], docs: list[DocSpec], flags: set[str] | None = None) -> Built:
    out = []
    for pos, ((sp, text, sid), m) in enumerate(zip(msgs, metas, strict=True)):
        sps = sp if isinstance(sp, str) else ""
        out.append({"pos": pos, "session": m["session"], "turn": m["turn"], "speaker": H.nfc(sps), "role": m["role"], "text": H.nfc(text),
                    "src_id": sid, "refs": m["refs"]})
    has_doc = any(rf.get("doc_id") for m in out for rf in m["refs"])
    rec = Q.skeleton(source=c.source, kind="dialogue", subset=subset, src_item_id=c.stem if subset == "session_dialog" else conv_id, group_id=group,
                     src=src, src_split=c.split, origin_method=c.origin_method, raw_file_id=c.raw_id, raw_sha256=c.raw_sha,
                     context_mode="embedded" if has_doc else "none", origin_model=c.origin_model)
    rec["dialogue"] = {"conversation_id": H.nfc(conv_id), "messages": out}
    flags = set(flags or ())
    roles = {m["role"] for m in out}
    if not out or "user" not in roles or "assistant" not in roles:
        built.notes["dialogue_roles_incomplete"] += 1
    built.recs.append(Q.finish(rec, flags, []))
    built.docs = docs if has_doc else []
    return built


_BUILD = {
    "instruction_sentences": _civil, "meeting_qa": _meeting, "consultation_instructions": _consult, "report_summaries": _summaries,
    "chunk_qa": _chunks, "archive_corpus": _archive_corpus, "archive_qa": _archive_qa, "archive_harmful": _harmful,
    "session_dialog": _session, "flat_utterances": _flat_utt,
}


def doc_hash(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()
