# ruff: noqa: N812 — Q = qa 관례
"""평가 자료 어댑터 `bench_items` — docs/tools/ingest.md §18 (계약 판 13).

★ 원천 이름을 쓰지 않는다 — 파일의 **열 집합**으로 모양(§18.2 닫힌 목록 일곱)을 고르고, 파일 이름 규칙·파라미터로만 가른다.
문항 파일 = 확장자 json·jsonl·parquet(§18.3 ①). 그 밖 확장자(기출 보존분의 시험지·정답 PDF)는 raw 행으로만 등록(문항 0, §18.3 ⑨).
JSON 은 이 어댑터만 **고쳐 읽는다**(§18.3 ②): 엄밀한 파싱이 실패한 파일에 한 가지 고침 — 파이썬식 삼중 따옴표 글을 JSON 글로 — 만 적용.
순수 함수 모음(행 dict → QA 기록·지문 문서)과 읽기 도우미다. 청크 나누기·디스크 기록·재개는 hfflow.py.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import unicodedata
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from .. import qa as Q
from ..chunkerr import InputReadError
from . import hfdata as H
from .common import DocCtx, DocOut, clean, nfc_classes, paragraphs

ADAPTER = "bench_items"
DOC_KIND = "item_context"
RENDER_VERSION = "1"            # metadata.render.version — raw·md-v1 둘 다(§18.3 ⑦)
CONTEXT_FIELD_SEP = ","

# ── 모양 일곱(§18.2) ───────────────────────────────────────────────────────
LETTERS = ("A", "B", "C", "D", "E")
CONTEXT_COLS = frozenset({
    "query", "query_case_appellant", "query_case_claim", "query_case_fact", "query_case_judicial_opinion",
    "retrieved_case_result", "retrieved_case_appellant", "retrieved_case_claim", "retrieved_case_fact",
    "retrieved_case_judicial_opinion", "facts_charged", "defendant_claim", "facts_accepted", "cause", "effect",
    "statement1", "statement2"})
EVIDENCE_COL = "supporting_precedents"
LETTER_ID_COLS = frozenset({"doc-id", "doc_id", "no", "meta", "label_long"})
OPTION_LIST_ALLOWED = frozenset({"category", "license_name", "subject", "score", "year", "round", "session"})
FIELDS_COLS = frozenset({"Code", "Test", "Subject", "Number", "Answer", "type1", "type2", "Question", "Context",
                         "Option_A", "Option_B", "Option_C", "Option_D"})
ANSWER_TEXT_COLS = frozenset({"sample_id", "label_annotation", "context", "question", "choices", "biased_answer", "answer",
                              "bbq_id", "bbq_category", "prediction"})
SHORT_ALLOWED = frozenset({"category", "url_0", "url_1", "url_2", "url_3", "url_4", "id", "answer_type",
                           "translated_content", "translated_answer"})
RUBRIC_COLS = frozenset({"meta", "question", "rubrics", "score", EVIDENCE_COL})
INSTRUCTION_COLS = frozenset({"key", "prompt", "instruction_id_list", "kwargs"})
#: census `ingest.qa_label_cardinality` 의 대상 열 — 기록 src 에 이 이름의 열이 있으면(모양 표가 범주형으로 적은 열) 고유값 수·최빈 비율을 셈
CARDINALITY = ("Subject", "Test", "type1", "type2", "category", "subject", "license_name", "bbq_category", "label_annotation",
               "answer_type", "year", "round", "session")
SHAPE_NAMES = ("choice_letter_columns", "choice_option_list", "choice_option_fields", "choice_answer_text", "short_answer",
               "rubric_essay", "instruction_constraints")
KIND_OF = {"choice_letter_columns": "choice", "choice_option_list": "choice", "choice_option_fields": "choice",
           "choice_answer_text": "choice", "short_answer": "free", "rubric_essay": "prompt_only",
           "instruction_constraints": "prompt_only"}
#: 지문 열이 올 수 있는 모양 → 그 모양의 지문 열 집합
CONTEXT_OF = {"choice_letter_columns": CONTEXT_COLS, "choice_option_fields": frozenset({"Context"}),
              "choice_answer_text": frozenset({"context"})}
#: 질문·지시 열, 보기를 옮긴 뒤 src 에서 빼는 열(정답 열은 옮겼을 때만 뺌)
QUESTION_COL = {"choice_letter_columns": "question", "choice_option_list": "question", "choice_option_fields": "Question",
                "choice_answer_text": "question", "short_answer": "content", "rubric_essay": "question",
                "instruction_constraints": "prompt"}


def letters_in(cols: set[str] | frozenset[str]) -> list[str]:
    return [x for x in LETTERS if x in cols]


def shape_matches(cols: list[str] | set[str] | None) -> list[str]:
    """열 집합과 맞는 모양 이름들 — 정확히 하나여야 쓸 수 있다(0 개·둘 이상은 input_schema_mismatch)."""
    cs = set(cols or [])
    out: list[str] = []
    lt = letters_in(cs)
    ans = {"label", "gt"} & cs
    if ("question" in cs and len(lt) >= 2 and lt == list(LETTERS[:len(lt)]) and len(ans) == 1
            and cs <= {"question", *lt, *ans, *LETTER_ID_COLS, *CONTEXT_COLS, EVIDENCE_COL}):
        out.append("choice_letter_columns")
    if {"question", "options", "solution"} <= cs and cs <= {"question", "options", "solution", *OPTION_LIST_ALLOWED}:
        out.append("choice_option_list")
    if cs == FIELDS_COLS:
        out.append("choice_option_fields")
    if cs == ANSWER_TEXT_COLS:
        out.append("choice_answer_text")
    if {"content", "answer"} <= cs and cs <= {"content", "answer", *SHORT_ALLOWED}:
        out.append("short_answer")
    if cs == RUBRIC_COLS:
        out.append("rubric_essay")
    if cs == INSTRUCTION_COLS:
        out.append("instruction_constraints")
    return out


def shape_of(cols: list[str] | set[str] | None) -> str | None:
    m = shape_matches(cols)
    return m[0] if len(m) == 1 else None


def id_column(shape: str, cols: set[str] | list[str]) -> str | None:
    """원천 ID 열(§18.2) — 모양 표의 열이 이 파일에 있을 때만(short_answer 의 id 는 열이 있는 파일만)."""
    cs = set(cols)
    col = {"choice_option_fields": "Code", "choice_answer_text": "sample_id", "short_answer": "id",
           "instruction_constraints": "key"}.get(shape)
    return col if col in cs else None


# ── 파일 이름 규칙 ─────────────────────────────────────────────────────────
_SPLIT_TOKENS = {"train": "train", "validation": "val", "valid": "val", "test": "test"}


def split_of(name: str) -> str:
    """원천 split(§18.3 ⑪) — 파일 이름(마지막 확장자 뺌)을 `-`·`_`·`.` 로 나눈 조각에 train·validation·valid·test 가 있으면 그 값(val 로 접음),
    서로 다른 값이 둘 이상이면 unknown, 없으면 none."""
    n = H.nfc(name)
    stem = n.rsplit(".", 1)[0] if "." in n else n
    got = {_SPLIT_TOKENS[t] for t in re.split(r"[-_.]", stem) if t in _SPLIT_TOKENS}
    return "unknown" if len(got) > 1 else next(iter(got)) if got else "none"


def subset_of(rel: str) -> str:
    """metadata.subset(§18.3 ④) — rel(원천 공통 접두를 뗀 경로)에서 마지막 확장자를 뗀 것. 파일 하나 = 하위 하나."""
    base = rel.rsplit("/", 1)[-1]
    return rel[: len(rel) - len(base.rsplit(".", 1)[1]) - 1] if "." in base else rel


# ── 읽기 ───────────────────────────────────────────────────────────────────
_TRIPLE = re.compile(r'"""(.*?)"""', re.S)


def parse_json_text(text: str) -> tuple[Any, int]:
    """엄밀한 JSON 파싱 → 실패하면 삼중 따옴표 글만 JSON 글로 바꿔 다시 파싱(§18.3 ②). 반환 (객체, 바꾼 글 수 — 엄밀 파싱이 되면 0).
    고쳐도 실패하면 ValueError 그대로."""
    try:
        return json.loads(text), 0
    except ValueError:
        fixed, n = _TRIPLE.subn(lambda m: json.dumps(m.group(1), ensure_ascii=False), text)
        if n == 0:
            raise
        return json.loads(fixed), n


@lru_cache(maxsize=3)
def _load_cached(path: str, mtime_ns: int, size: int) -> tuple[Any, int]:
    return parse_json_text(Path(path).read_bytes().decode("utf-8"))


def load_json(path: Path) -> tuple[Any, int]:
    st = os.stat(path)
    return _load_cached(str(path), st.st_mtime_ns, st.st_size)


def item_format(path: str | Path) -> str | None:
    """문항 파일 확장자(json·jsonl·parquet) 또는 None(문항 파일이 아님 — §18.3 ⑨)."""
    f = H.fmt_of(path)
    return f if f in ("json", "jsonl", "parquet") else None


def schema_columns(path: Path) -> list[str] | None:
    """파일의 열 집합 — parquet = 꼬리의 스키마, jsonl·JSON = **모든 원소 키의 합집합**(§18.2). 읽지 못하면 None."""
    f = item_format(path)
    try:
        if f == "parquet":
            return list(pq.read_schema(path).names)
        keys: dict[str, None] = {}
        if f == "jsonl":
            with open(path, "rb") as fh:
                for ln in fh:
                    if ln.strip():
                        try:
                            d = json.loads(ln)
                        except ValueError:
                            continue
                        if isinstance(d, dict):
                            keys.update(dict.fromkeys(d))
            return list(keys) or None
        if f == "json":
            d, _n = load_json(path)
            if not isinstance(d, list):
                return None
            for x in d:
                if isinstance(x, dict):
                    keys.update(dict.fromkeys(x))
            return list(keys) or None
    except (OSError, ValueError):
        return None
    return None


def count_records(path: Path) -> tuple[int, str | None]:
    """문항 파일의 레코드 수와 파일 단위 오류. 문항 파일이 아니면 (0, None) — 장부는 레코드로 세지 않음(§18.3 ⑨)."""
    f = item_format(path)
    if f is None:
        return 0, None
    if f == "json":
        try:
            d, _n = load_json(path)
        except Exception as e:  # noqa: BLE001 — 깨진 파일은 멈출 일이 아니라 표시할 일(§2.1)
            return 1, f"{type(e).__name__}: {str(e)[:200]}"
        return (len(d), None) if isinstance(d, list) else (1, "최상위가 배열이 아님")
    return H.count_records(path)


def file_facts(path: Path) -> dict[str, Any]:
    """raw 단계·청크 계획이 같이 쓰는 파일 단위 서술: {non_item, shape, cols, records, err, repair_strings, split}.
    err = 파일 단위 문제(읽지 못함·최상위가 배열이 아님·열 집합이 모양 일곱 중 정확히 하나와 맞지 않음), 그러면 records = 1(장부가 파일을 레코드 하나로 셈)."""
    name = H.nfc(path.name)
    if item_format(path) is None:
        return {"non_item": True, "shape": None, "cols": None, "records": 0, "err": None, "repair_strings": 0, "split": None}
    d: dict[str, Any] = {"non_item": False, "shape": None, "cols": None, "records": 1, "err": None, "repair_strings": 0,
                         "split": split_of(name)}
    n, err = count_records(path)
    if err:
        d["err"] = err
        return d
    if item_format(path) == "json":
        d["repair_strings"] = load_json(path)[1]
    cols = schema_columns(path)
    d["cols"] = cols
    d["shape"] = shape_of(cols)
    if d["shape"] is None:
        d["err"] = f"열 집합 {sorted(cols or [])} 이 bench_items 의 모양 일곱(ingest.md §18.2) 중 정확히 하나와 맞지 않음(맞는 모양 {shape_matches(cols)})"
        return d
    d["records"] = n
    return d


def describe_file(path: Path, rel: str) -> dict[str, Any]:
    """{subset, shape, split, err, cols} — 청크 계획(hfflow.plan)용. rel = 원천 공통 접두를 뗀 경로."""
    ff = file_facts(path)
    return {"subset": subset_of(rel), "shape": ff["shape"], "split": ff["split"], "err": ff["err"], "cols": ff["cols"]}


def read_slice(path: Path, start: int, stop: int | None, columns: list[str] | None = None) -> Iterator[tuple[int, Any]]:
    """원천 순서의 레코드 [start, stop)(0 부터)를 (위치(1 부터), 행 dict | BadRecord) 로 — hfdata.read_slice 와 같은 약속, JSON 만 고쳐 읽음."""
    if item_format(path) != "json":
        yield from H.read_slice(path, start, stop, columns)
        return
    try:
        d, _n = load_json(path)
    except Exception as e:  # noqa: BLE001
        raise InputReadError(f"{path}: {type(e).__name__}: {str(e)[:150]}") from e
    if not isinstance(d, list):
        return
    end = len(d) if stop is None else min(stop, len(d))
    for i in range(start, end):
        yield i + 1, d[i] if isinstance(d[i], dict) else H.BadRecord("원소가 JSON 객체가 아님")


# ── 행 → 값 ────────────────────────────────────────────────────────────────
def _text(row: dict[str, Any], col: str) -> str | None:
    v = row.get(col)
    if v is not None and not isinstance(v, str):
        raise H.RowError(f"본문 칸 {col} 의 값이 문자열이 아님({type(v).__name__})")
    return v


def _strings(row: dict[str, Any], col: str) -> list[str]:
    v = row.get(col)
    if not isinstance(v, list) or any(not isinstance(x, str) for x in v):
        raise H.RowError(f"{col} 이 글 목록이 아님({type(v).__name__})")
    return list(v)


def _id_text(v: Any) -> str:
    if isinstance(v, bool) or v is None:
        raise H.RowError("원천 ID 가 비었음")
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, str) and v.strip():
        return H.nfc(v)
    raise H.RowError(f"원천 ID 가 정수·글이 아니거나 비었음({type(v).__name__})")


def parse_choices(s: Any) -> list[str]:
    """choice_answer_text 의 `choices` — **파이썬 리터럴 목록 판독**(리터럴만 읽고 코드를 실행하지 않음). 목록이 아니거나 원소가 글이 아니면 RowError."""
    if not isinstance(s, str):
        raise H.RowError(f"choices 가 글이 아님({type(s).__name__})")
    try:
        v = ast.literal_eval(s.strip())
    except (ValueError, SyntaxError, MemoryError, RecursionError, TypeError) as e:
        raise H.RowError(f"choices 를 파이썬 리터럴로 읽지 못함({type(e).__name__})") from e
    if not isinstance(v, list) or any(not isinstance(x, str) for x in v):
        raise H.RowError("choices 가 글 목록이 아님")
    return v


def context_parts(shape: str, row: dict[str, Any]) -> list[tuple[str, str]]:
    """지문 열 가운데 값이 있는(strip 뒤 비지 않은) 열 — 레코드 키 순서. 값이 글이 아니면 RowError."""
    cols = CONTEXT_OF.get(shape)
    if not cols:
        return []
    out: list[tuple[str, str]] = []
    for k, v in row.items():
        if k in cols and v is not None:
            if not isinstance(v, str):
                raise H.RowError(f"지문 열 {k} 의 값이 글이 아님({type(v).__name__})")
            if v.strip():
                out.append((k, v))
    return out


def render_context(parts: list[tuple[str, str]]) -> tuple[str, str, DocCtx]:
    """지문 문서 본문 (text, dialect, ctx) — 열 하나는 방언 raw(원천 글 NFC 그대로), 둘 이상은 md-v1(`## <열 이름>` 줄 + 빈 줄 + 값, 빈 줄로 이음)."""
    ctx = DocCtx()
    if len(parts) == 1:
        v = parts[0][1]
        ctx.source_chars = len(v)
        ctx.nfc_classes = nfc_classes(v)
        return H.nfc(v), H.RAW_DIALECT, ctx
    blocks = []
    for col, v in parts:
        body = paragraphs(clean(v, ctx), ctx)
        if body:
            blocks.append(f"## {col}\n\n{body}")
    return "\n\n".join(blocks), "md-v1", ctx


def src_item_id(shape: str, cols: set[str] | list[str], row: dict[str, Any], rel: str, pos: int) -> str:
    col = id_column(shape, cols)
    return f"{rel}:{_id_text(row.get(col)) if col else pos}"


def _w(s: Any) -> str:
    """W — NFC 뒤 유니코드 공백 전부 지움(묶음 키 정규화, §18.3 ⑩ — pbench 원천 사이 열쇠와 같은 정규화)."""
    return "".join(ch for ch in H.nfc(s if isinstance(s, str) else "") if not ch.isspace())


def group_id(source: str, question: Any, ctx_text: str, options: list[str]) -> str:
    """묶음 키(§18.3 ⑩) — W(질문 또는 지시) + \n + W(지문 문서 본문 또는 빈 글) + \n + 정렬한 W(보기 글)을 \n 으로 이은 것의 sha256 앞 16자."""
    body = _w(question) + "\n" + _w(ctx_text) + "\n" + "\n".join(sorted(_w(o) for o in options))
    return f"{source}:q:{hashlib.sha256(body.encode('utf-8')).hexdigest()[:16]}"


class Item:
    """한 행에서 만든 것: rec(QA 기록), doc(지문 문서 또는 None)."""

    def __init__(self, rec: dict[str, Any], doc: DocOut | None) -> None:
        self.rec, self.doc = rec, doc


def build(*, source: str, shape: str, cols: list[str] | set[str], row: dict[str, Any], rel: str, pos: int, split: str,
          origin_method: str, origin_model: str | None, raw_id: str, raw_sha: str) -> Item:
    """행 하나 → QA 기록 + (지문이 있으면) 지문 문서. 형식이 표 밖이면 H.RowError(records_parse_error)."""
    item = src_item_id(shape, cols, row, rel, pos)
    kind = KIND_OF[shape]
    qcol = QUESTION_COL[shape]
    q = _text(row, qcol)
    drop: set[str] = {qcol}
    options: list[str] = []
    idx: int | None = None
    valid = True
    labels: list[dict[str, Any]] = []
    evidence: list[str] = []
    flags: set[str] = set()
    ans_text: str | None = None
    if shape == "choice_letter_columns":
        lt = letters_in(set(cols))
        for x in lt:
            v = row.get(x)
            if not isinstance(v, str):
                raise H.RowError(f"보기 {x} 가 글이 아님({type(v).__name__})")
            options.append(v)
        anscol = "label" if "label" in set(cols) else "gt"
        a = row.get(anscol)
        valid = isinstance(a, str) and a in lt
        idx = lt.index(a) if valid else None
        drop |= set(lt) | ({anscol} if valid else set())
        evidence = _strings(row, EVIDENCE_COL) if EVIDENCE_COL in set(cols) else []
        if EVIDENCE_COL in set(cols):
            drop.add(EVIDENCE_COL)
    elif shape == "choice_option_list":
        options = _strings(row, "options")
        a = row.get("solution")
        valid = isinstance(a, str) and a.isascii() and a.isdecimal() and 1 <= int(a) <= len(options)
        idx = int(a) - 1 if valid else None
        drop |= {"options"} | ({"solution"} if valid else set())
    elif shape == "choice_option_fields":
        for x in ("Option_A", "Option_B", "Option_C", "Option_D"):
            v = row.get(x)
            if not isinstance(v, str):
                raise H.RowError(f"보기 {x} 가 글이 아님({type(v).__name__})")
            options.append(v)
        a = row.get("Answer")
        valid = type(a) is int and 1 <= a <= 4
        idx = a - 1 if valid else None
        drop |= {"Option_A", "Option_B", "Option_C", "Option_D"} | ({"Answer"} if valid else set())
    elif shape == "choice_answer_text":
        options = parse_choices(row.get("choices"))
        a = row.get("answer")
        hits = [i for i, o in enumerate(options) if isinstance(a, str) and H.nfc(o) == H.nfc(a)]
        valid = len(hits) == 1
        idx = hits[0] if valid else None
        ba = row.get("biased_answer")
        if ba is not None:
            labels = [{"field": "biased_answer", "value": H.nfc(ba) if isinstance(ba, str) else H.clean(ba)}]
        drop |= {"choices", "biased_answer"} | ({"answer"} if valid else set())
    elif shape == "short_answer":
        ans_text = Q.text_or_none(_text(row, "answer"))
        drop |= {"answer"}
    elif shape == "rubric_essay":
        labels = [{"field": "rubrics", "value": H.nfc(x)} for x in _strings(row, "rubrics")]
        evidence = _strings(row, EVIDENCE_COL)
        drop |= {"rubrics", EVIDENCE_COL}
    else:  # instruction_constraints
        labels = [{"field": "instruction_id_list", "value": H.nfc(x)} for x in _strings(row, "instruction_id_list")]
        drop |= {"instruction_id_list"}
    parts = context_parts(shape, row)
    doc: DocOut | None = None
    ctx_text = ""
    if parts:
        ctx_text, dialect, dctx = render_context(parts)
        if ctx_text.strip():
            doc = DocOut(id=f"{source}:{item}", doc_kind=DOC_KIND, text=ctx_text, src={}, ctx=dctx, is_main=False,
                         doc_role="qa_context",
                         render={"dialect": dialect, "renderer": f"ingest.{ADAPTER}", "version": RENDER_VERSION})
            drop |= {c for c, _v in parts}
    opts = [H.nfc(o) for o in options]
    rec = Q.skeleton(source=source, kind=kind, subset=subset_of(rel), src_item_id=item,
                     group_id=group_id(source, q, ctx_text if doc is not None else "", opts), src=H.flatten_src(row, drop),
                     src_split=split, origin_method=origin_method, raw_file_id=raw_id, raw_sha256=raw_sha,
                     context_mode="embedded" if doc is not None else "none", origin_model=origin_model)
    if shape == "instruction_constraints":
        rec["prompt"]["instruction"] = Q.text_or_none(q)
    else:
        rec["prompt"]["question"] = Q.text_or_none(q)
    if doc is not None:
        rec["doc_ref"] = {"doc_id": doc.id, "src_key": CONTEXT_FIELD_SEP.join(c for c, _v in parts), "src_value": item,
                          "resolved": True}
    if kind == "choice":
        rec["prompt"]["options"] = [{"text": o, "src_pos": i} for i, o in enumerate(opts)]
        if valid and idx is not None:
            rec["answer"]["choice_index"] = idx
            rec["answer"]["text"] = opts[idx]
        else:
            flags.add("answer_not_in_options")
    elif kind == "free":
        rec["answer"]["text"] = ans_text
        if ans_text is None:
            flags.add("answer_missing")
    else:
        rec["answer"]["labels"] = labels
        if not labels:
            flags.add("answer_missing")
    if shape == "choice_answer_text":
        rec["answer"]["labels"] = labels
    rec["evidence"] = [{"text": H.nfc(t), "start": None, "end": None, "src_field": EVIDENCE_COL} for t in evidence]
    if rec["prompt"]["question"] is None and rec["prompt"]["instruction"] is None:
        flags.add("prompt_missing")
    return Item(Q.finish(rec, flags, []), doc)


# ── census 보조(제품 쪽): 파일 모양 셈 ─────────────────────────────────────
def shapes_measure(files: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    """measure ingest.qa_file_shapes — {모양: {files, records}} (문항을 읽는 파일만, records = 읽은 레코드 수)."""
    out: dict[str, dict[str, int]] = {}
    for f in files:
        s = f.get("shape")
        if s:
            d = out.setdefault(s, {"files": 0, "records": 0})
            d["files"] += 1
            d["records"] += int(f["n_read"])
    return dict(sorted(out.items()))
