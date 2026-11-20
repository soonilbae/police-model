"""bench_items(계약 판 13)의 postcheck 독립 사본 — 제품 함수(adapters/benchitems.py)를 부르지 않고 원천 파일을 **다시 읽어**
(JSON 고쳐 읽기 포함) 모양 판정·기록 id·질문·보기·정답 자리·채점 재료·근거·src·지문 문서를 계약 문안(ingest.md §18)에서 다시 지어 기록과 전수 대조한다.

같은 것을 쓰는 곳(공용이라 독립이 아닌 것): 지문 문서 md-v1 본문의 글 정리(common.clean·paragraphs — 어댑터 열 선택·순서·제목·방언·id 는 여기서 따로 정함),
parquet 읽기(pyarrow), 레코드 구조 뼈대의 키 이름(qa.KIND_SHAPE 같은 enum).
"""
from __future__ import annotations

import ast
import csv
import hashlib
import json
import math
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from .adapters.common import DocCtx, clean, paragraphs


class Bad(Exception):
    """원천 형식이 모양 표 밖인 레코드(records_parse_error 가 되는 것)."""


def N(s: str) -> str:
    return unicodedata.normalize("NFC", s)


# ── 읽기(고쳐 읽기 포함) ────────────────────────────────────────────────────
_TQ = re.compile(r'"""(.*?)"""', re.S)


def load(path: Path) -> tuple[list[dict[str, Any]], int]:
    """문항 파일 → (원소 목록 — 객체가 아닌 원소는 None, 삼중 따옴표를 바꾼 글 수). 읽지 못하면 예외."""
    ext = path.suffix.lower()
    if ext == ".parquet":
        return pq.read_table(path).to_pylist(), 0
    if ext == ".csv":   # 판 19(§25): 머리줄 = 열, 칸 수가 다른 줄은 None(형식 오류 하나)
        csv.field_size_limit(1 << 26)
        with open(path, encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.reader(fh, strict=True))
        if not rows or not rows[0] or len(set(rows[0])) != len(rows[0]) or any(not h for h in rows[0]):
            raise ValueError("csv 머리줄")
        head = rows[0]
        return [dict(zip(head, r, strict=True)) if len(r) == len(head) else None for r in rows[1:]], 0
    if ext == ".jsonl":
        out: list[Any] = []
        for ln in path.read_bytes().split(b"\n"):
            if ln.strip():
                try:
                    d = json.loads(ln)
                except ValueError:
                    d = None
                out.append(d if isinstance(d, dict) else None)
        return out, 0
    text = path.read_bytes().decode("utf-8")
    n = 0
    try:
        d = json.loads(text)
    except ValueError:
        fixed, n = _TQ.subn(lambda m: json.dumps(m.group(1), ensure_ascii=False), text)
        if n == 0:
            raise
        d = json.loads(fixed)
    if not isinstance(d, list):
        raise ValueError("최상위가 배열이 아님")
    return [x if isinstance(x, dict) else None for x in d], n


def is_item_file(path: Path) -> bool:
    return path.suffix.lower() in (".json", ".jsonl", ".parquet", ".csv")


def count(path: Path) -> int:
    """원천 레코드 수를 다시 센 값 — 문항 파일이 아니면 0, 읽지 못하면 1(장부가 파일을 레코드 하나로 셈). parquet 은 꼬리, jsonl 은 비지 않은 줄, JSON 은 배열 길이."""
    if not is_item_file(path):
        return 0
    try:
        if path.suffix.lower() == ".parquet":
            return int(pq.ParquetFile(path).metadata.num_rows)
        if path.suffix.lower() == ".jsonl":
            return sum(1 for ln in path.read_bytes().split(b"\n") if ln.strip())
        return len(load(path)[0])
    except Exception:  # noqa: BLE001
        return 1


# ── 모양 ───────────────────────────────────────────────────────────────────
_CTX = {"query", "query_case_appellant", "query_case_claim", "query_case_fact", "query_case_judicial_opinion",
        "retrieved_case_result", "retrieved_case_appellant", "retrieved_case_claim", "retrieved_case_fact",
        "retrieved_case_judicial_opinion", "facts_charged", "defendant_claim", "facts_accepted", "cause", "effect",
        "statement1", "statement2"}
_EXACT = {
    "choice_option_fields": {"Code", "Test", "Subject", "Number", "Answer", "type1", "type2", "Question", "Context",
                             "Option_A", "Option_B", "Option_C", "Option_D"},
    "choice_answer_text": {"sample_id", "label_annotation", "context", "question", "choices", "biased_answer", "answer",
                           "bbq_id", "bbq_category", "prediction"},
    "rubric_essay": {"meta", "question", "rubrics", "score", "supporting_precedents"},
    "instruction_constraints": {"key", "prompt", "instruction_id_list", "kwargs"},
    # 판 18(§24) — 에이전트 저작 평가 문항(열 집합 정확히 이것)
    "authored_items": {"item_id", "branch", "form", "question", "context", "options", "answer_index", "answer_text", "evidence",
                       "elements", "pair", "extras", "authoring"},
    # 판 19(§25)
    "choice_query_literal": {"query", "options", "answer"},
}
#: 판 19(§25) — (필수 열, 허용 열) 모양 셋
_RANGED = {
    "question_answer_original": ({"question", "answer", "original"},
                                 {"original_answer", "category", "difficulty", "subject", "level", "type", "question-initial"}),
    "choice_option_index": ({"question", "options", "answer_index"}, {"question_id", "answer", "cot_content", "category", "src"}),
    "instruction_kwargs": ({"instruction", "instruction_id_list", "kwargs"}, {"key", "source_kwargs", "source_prompt"}),
}
#: 좌표 없이 실리는 근거의 src_field(판 13 supporting_precedents · 판 18 evidence) — evidence_unlocated 를 붙이지 않음
NO_COORD_EVIDENCE = frozenset({"supporting_precedents", "evidence"})
_AUTHORED_STRUCT = ("item_id", "branch", "form", "evidence", "elements", "pair", "extras", "authoring")


def is_authored_src(src: dict[str, Any]) -> bool:
    """기록의 metadata.src 가 authored_items 꼴인가 — 다른 모양의 src 에는 `authoring`·`extras` 같은 열이 없다."""
    return all(k in src for k in _AUTHORED_STRUCT)


def shapes(cols: set[str]) -> list[str]:
    out = [n for n, c in _EXACT.items() if cols == c]
    letters = [c for c in "ABCDE" if c in cols]
    if ("question" in cols and len(letters) >= 2 and letters == list("ABCDE"[:len(letters)])
            and len(cols & {"label", "gt"}) == 1
            and not (cols - {"question", "label", "gt", "doc-id", "doc_id", "no", "meta", "label_long", "supporting_precedents"}
                     - set(letters) - _CTX)):
        out.append("choice_letter_columns")
    if {"question", "options", "solution"} <= cols and not (cols - {"question", "options", "solution", "category", "license_name",
                                                                    "subject", "score", "year", "round", "session"}):
        out.append("choice_option_list")
    if {"content", "answer"} <= cols and not (cols - {"content", "answer", "category", "url_0", "url_1", "url_2", "url_3", "url_4",
                                                       "id", "answer_type", "translated_content", "translated_answer"}):
        out.append("short_answer")
    out += [n for n, (need, extra) in _RANGED.items() if need <= cols and not (cols - need - extra)]
    return out


def split_token(name: str) -> str:
    stem = N(name).rsplit(".", 1)[0]
    got = {{"validation": "val", "valid": "val"}.get(t, t) for t in re.split(r"[-_.]", stem) if t in ("train", "validation", "valid", "test")}
    return "unknown" if len(got) > 1 else (next(iter(got)) if got else "none")


# ── 행 → 기대값 ────────────────────────────────────────────────────────────
_IDCOL = {"choice_option_fields": "Code", "choice_answer_text": "sample_id", "short_answer": "id", "instruction_constraints": "key",
          "authored_items": "item_id"}
_QCOL = {"choice_letter_columns": "question", "choice_option_list": "question", "choice_option_fields": "Question",
         "choice_answer_text": "question", "short_answer": "content", "rubric_essay": "question", "instruction_constraints": "prompt",
         "authored_items": "question"}
_CTXCOLS = {"choice_letter_columns": _CTX, "choice_option_fields": {"Context"}, "choice_answer_text": {"context"},
            "authored_items": {"context"}}


def _s(v: Any, what: str) -> str | None:
    if v is not None and not isinstance(v, str):
        raise Bad(f"{what} 가 글이 아님")
    return v


def _list(v: Any, what: str) -> list[str]:
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise Bad(f"{what} 가 글 목록이 아님")
    return v


def _blank(v: str | None) -> bool:
    return v is None or not v.strip()


def _clean_value(x: Any) -> Any:
    if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
        return None
    if isinstance(x, dict):
        return {k: _clean_value(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean_value(v) for v in x]
    if isinstance(x, str):
        return N(x)
    return x


def _leaf_src(row: dict[str, Any], drop: set[str]) -> dict[str, Any]:
    """남은 열을 원래 이름으로, 중첩 객체는 잎 이름으로 펴고 잎 이름이 겹치면 `<부모>.<잎>`, 배열은 펴지 않음, NaN → null, NFC."""
    flat: list[tuple[str, str | None, Any]] = []

    def go(d: dict[str, Any], parent: str | None) -> None:
        for k, v in d.items():
            if parent is None and k in drop:
                continue
            if isinstance(v, dict):
                go(v, k)
            else:
                flat.append((k, parent, _clean_value(v)))
    go(row, None)
    seen = Counter(k for k, _p, _v in flat)
    return {(f"{p}.{k}" if (p is not None and seen[k] > 1) else k): v for k, p, v in flat}


def render_ctx(parts: list[tuple[str, str]]) -> tuple[str, str]:
    """(본문, 방언) — 열 하나 raw(NFC), 둘 이상 md-v1(`## 열`·빈 줄·값, 빈 줄로 이음)."""
    if len(parts) == 1:
        return N(parts[0][1]), "raw"
    c = DocCtx()
    blocks = []
    for col, v in parts:
        b = paragraphs(clean(v, c), c)
        if b:
            blocks.append(f"## {col}\n\n{b}")
    return "\n\n".join(blocks), "md-v1"


def _nfc_deep(x: Any) -> Any:
    if isinstance(x, str):
        return N(x)
    if isinstance(x, dict):
        return {k: _nfc_deep(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_nfc_deep(v) for v in x]
    return x


def _authored(cols: set[str], row: dict[str, Any], rel: str, pos: int, source: str) -> dict[str, Any]:
    """판 18(§24): authored_items 한 줄의 기대 기록 — 계약 문안에서 다시 지음(제품 benchitems.build_authored 를 부르지 않음)."""
    if set(row) < cols:
        raise Bad("열이 빠진 줄")
    for c in ("branch", "form"):
        if not isinstance(row[c], str):
            raise Bad(c)
    q, ctx, atext = _s(row["question"], "질문"), _s(row["context"], "context"), _s(row["answer_text"], "answer_text")
    opts, aidx, ev = row["options"], row["answer_index"], row["evidence"]
    if opts is not None and not (isinstance(opts, list) and all(isinstance(x, str) for x in opts)):
        raise Bad("options")
    if aidx is not None and (isinstance(aidx, bool) or not isinstance(aidx, int)):
        raise Bad("answer_index")
    if not (isinstance(ev, list) and all(isinstance(e, dict) and isinstance(e.get("quote"), str) for e in ev)):
        raise Bad("evidence")
    if row["elements"] is not None and not isinstance(row["elements"], list):
        raise Bad("elements")
    if row["pair"] is not None and not isinstance(row["pair"], dict):
        raise Bad("pair")
    if not isinstance(row["extras"], dict) or not isinstance(row["authoring"], dict):
        raise Bad("extras·authoring")
    iv = row["item_id"]
    if isinstance(iv, bool) or iv is None or not (isinstance(iv, int) or (isinstance(iv, str) and iv.strip()) or (isinstance(iv, float) and iv.is_integer())):
        raise Bad("item_id")
    item = f"{rel}:{int(iv) if isinstance(iv, float) else (N(iv) if isinstance(iv, str) else iv)}"
    kind = "choice" if isinstance(opts, list) else ("free" if isinstance(atext, str) else "prompt_only")
    moved = {"question"}
    options = [N(o) for o in opts] if kind == "choice" else []
    doc_text = N(ctx) if (ctx is not None and ctx.strip()) else ""   # 열 하나 → 방언 raw(NFC 그대로)
    if doc_text:
        moved.add("context")
    flags: set[str] = set()
    cidx = None
    ans = None
    if kind == "choice":
        moved.add("options")
        if aidx is not None and 0 <= aidx < len(options):
            cidx = aidx
            ans = options[aidx]
            moved.add("answer_index")
        else:
            flags.add("answer_not_in_options")
    elif kind == "free":
        moved.add("answer_text")
        ans = N(atext) if atext.strip() else None
        if ans is None:
            flags.add("answer_missing")
    qtext = None if _blank(q) else N(q)
    if qtext is None:
        flags.add("prompt_missing")
    excl = next((x for x in ("prompt_missing", "answer_missing", "answer_not_in_options") if x in flags), None)

    def w(x: Any) -> str:
        return "".join(ch for ch in N(x if isinstance(x, str) else "") if not ch.isspace())

    body = w(q) + "\n" + (w(doc_text) if doc_text else "") + "\n" + "\n".join(sorted(w(o) for o in options))
    return {
        "item": item, "kind": kind, "subset": rel.rsplit(".", 1)[0] if "." in rel.rsplit("/", 1)[-1] else rel,
        "question": qtext, "instruction": None, "options": options, "choice_index": cidx, "answer_text": ans,
        "labels": [], "evidence": [N(e["quote"]) for e in ev], "ev_field": "evidence", "flags": sorted(flags), "exclude": excl,
        "doc": ({"id": f"{source}:{item}", "text": doc_text, "dialect": "raw", "cols": ["context"]} if doc_text else None),
        "group": f"{source}:q:{hashlib.sha256(body.encode('utf-8')).hexdigest()[:16]}",
        "src": {k: _nfc_deep(_clean_value(v)) for k, v in row.items() if k not in moved},
    }


def _v19(shape: str, cols: set[str], row: dict[str, Any], rel: str, pos: int, source: str) -> dict[str, Any]:
    """판 19(§25) 모양 넷의 기대 기록 — 계약 문안에서 다시 지음(제품 benchitems.build_v19 를 부르지 않음). 지문 문서 없음."""
    ident = str(pos)
    if shape == "choice_option_index" and "question_id" in cols:
        v = row.get("question_id")
        if isinstance(v, bool) or v is None:
            raise Bad("원천 ID 가 비었음")
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        if isinstance(v, int):
            ident = str(v)
        elif isinstance(v, str) and v.strip():
            ident = N(v)
        else:
            raise Bad("원천 ID 형")
    item = f"{rel}:{ident}"
    qcol = {"choice_query_literal": "query", "question_answer_original": "question", "choice_option_index": "question",
            "instruction_kwargs": "instruction"}[shape]
    q = _s(row.get(qcol), "질문")
    moved = {qcol}
    opts: list[str] = []
    cidx: int | None = None
    ans: str | None = None
    labels: list[tuple[str, Any]] = []
    if shape == "choice_query_literal":
        ov = row.get("options")
        moved.add("options")
        a = _s(row.get("answer"), "answer")
        if ov is None or (isinstance(ov, str) and ov.strip() == "nan"):
            kind = "free"
            ans = None if _blank(a) else N(a)
            moved.add("answer")
        else:
            if not isinstance(ov, str):
                raise Bad("options")
            try:
                lit = ast.literal_eval(ov.strip())
            except (ValueError, SyntaxError, MemoryError, RecursionError, TypeError) as e:
                raise Bad("options 리터럴") from e
            if not isinstance(lit, list) or not lit or not all(isinstance(x, str) for x in lit):
                raise Bad("options 목록")
            kind, opts = "choice", lit
            m = re.fullmatch(r"\(([A-Z])\)", a or "")
            if m and ord(m.group(1)) - 65 < len(opts):
                cidx = ord(m.group(1)) - 65
                moved.add("answer")
    elif shape == "question_answer_original":
        kind = "free"
        a = _s(row.get("answer"), "answer")
        ans = None if _blank(a) else N(a)
        moved.add("answer")
    elif shape == "choice_option_index":
        kind = "choice"
        opts = _list(row.get("options"), "options")
        moved.add("options")
        ai, letter = row.get("answer_index"), row.get("answer")
        if letter is not None and not isinstance(letter, str):
            raise Bad("answer")
        if type(ai) is int and 0 <= ai < min(len(opts), 26) and (letter is None or letter == chr(65 + ai)):
            cidx = ai
            moved |= {"answer_index", "answer"} & cols | {"answer_index"}
    else:
        kind = "prompt_only"
        labels = [("instruction_id_list", N(x)) for x in _list(row.get("instruction_id_list"), "instruction_id_list")]
        moved.add("instruction_id_list")
    qtext = None if _blank(q) else N(q)
    flags: set[str] = set()
    if kind == "choice" and cidx is None:
        flags.add("answer_not_in_options")
    if kind == "free" and ans is None:
        flags.add("answer_missing")
    if kind == "prompt_only" and not labels:
        flags.add("answer_missing")
    if qtext is None:
        flags.add("prompt_missing")
    excl = next((x for x in ("prompt_missing", "answer_missing", "answer_not_in_options") if x in flags), None)

    def w(x: Any) -> str:
        return "".join(ch for ch in N(x if isinstance(x, str) else "") if not ch.isspace())

    body = w(q) + "\n" + "\n" + "\n".join(sorted(w(o) for o in opts))
    return {
        "item": item, "kind": kind, "subset": rel.rsplit(".", 1)[0] if "." in rel.rsplit("/", 1)[-1] else rel,
        "question": qtext if shape != "instruction_kwargs" else None,
        "instruction": qtext if shape == "instruction_kwargs" else None,
        "options": [N(o) for o in opts], "choice_index": cidx,
        "answer_text": N(opts[cidx]) if (kind == "choice" and cidx is not None) else (ans if kind == "free" else None),
        "labels": labels, "evidence": [], "ev_field": "supporting_precedents", "flags": sorted(flags), "exclude": excl,
        "doc": None, "group": f"{source}:q:{hashlib.sha256(body.encode('utf-8')).hexdigest()[:16]}",
        "src": _leaf_src(row, moved),
    }


def expect(shape: str, cols: set[str], row: dict[str, Any], rel: str, pos: int, source: str) -> dict[str, Any]:
    """기록의 기대 모양. 형식이 표 밖이면 Bad."""
    if shape == "authored_items":
        return _authored(cols, row, rel, pos, source)
    if shape in ("choice_query_literal", "question_answer_original", "choice_option_index", "instruction_kwargs"):   # 판 19
        return _v19(shape, cols, row, rel, pos, source)
    idc = _IDCOL.get(shape)
    if idc in cols:
        v = row.get(idc)
        if isinstance(v, bool) or v is None:
            raise Bad("원천 ID 가 비었음")
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        if isinstance(v, int):
            ident = str(v)
        elif isinstance(v, str) and v.strip():
            ident = N(v)
        else:
            raise Bad("원천 ID 형")
    else:
        ident = str(pos)
    item = f"{rel}:{ident}"
    kind = {"short_answer": "free", "rubric_essay": "prompt_only", "instruction_constraints": "prompt_only"}.get(shape, "choice")
    q = _s(row.get(_QCOL[shape]), "질문")
    moved = {_QCOL[shape]}
    opts: list[str] = []
    cidx: int | None = None
    ans_text: str | None = None
    labels: list[tuple[str, Any]] = []
    evid: list[str] = []
    if shape == "choice_letter_columns":
        letters = [c for c in "ABCDE" if c in cols]
        for c in letters:
            if not isinstance(row.get(c), str):
                raise Bad("보기")
            opts.append(row[c])
        moved |= set(letters)
        ac = "label" if "label" in cols else "gt"
        a = row.get(ac)
        if isinstance(a, str) and a in letters:
            cidx = letters.index(a)
            moved.add(ac)
        if "supporting_precedents" in cols:
            evid = _list(row.get("supporting_precedents"), "근거")
            moved.add("supporting_precedents")
    elif shape == "choice_option_list":
        opts = _list(row.get("options"), "options")
        moved.add("options")
        a = row.get("solution")
        if isinstance(a, str) and a.isascii() and a.isdecimal() and 1 <= int(a) <= len(opts):
            cidx = int(a) - 1
            moved.add("solution")
    elif shape == "choice_option_fields":
        for c in ("Option_A", "Option_B", "Option_C", "Option_D"):
            if not isinstance(row.get(c), str):
                raise Bad("보기")
            opts.append(row[c])
            moved.add(c)
        a = row.get("Answer")
        if type(a) is int and 1 <= a <= 4:
            cidx = a - 1
            moved.add("Answer")
    elif shape == "choice_answer_text":
        raw_c = row.get("choices")
        if not isinstance(raw_c, str):
            raise Bad("choices")
        try:
            lit = ast.literal_eval(raw_c.strip())
        except (ValueError, SyntaxError, MemoryError, RecursionError, TypeError) as e:
            raise Bad("choices 리터럴") from e
        if not isinstance(lit, list) or not all(isinstance(x, str) for x in lit):
            raise Bad("choices 목록")
        opts = lit
        moved |= {"choices", "biased_answer"}
        a = row.get("answer")
        hits = [i for i, o in enumerate(opts) if isinstance(a, str) and N(o) == N(a)]
        if len(hits) == 1:
            cidx = hits[0]
            moved.add("answer")
        if row.get("biased_answer") is not None:
            labels = [("biased_answer", _clean_value(row["biased_answer"]))]
    elif shape == "short_answer":
        ans_text = _s(row.get("answer"), "answer")
        moved.add("answer")
        ans_text = N(ans_text) if not _blank(ans_text) else None
    elif shape == "rubric_essay":
        labels = [("rubrics", N(x)) for x in _list(row.get("rubrics"), "rubrics")]
        evid = _list(row.get("supporting_precedents"), "근거")
        moved |= {"rubrics", "supporting_precedents"}
    else:
        labels = [("instruction_id_list", N(x)) for x in _list(row.get("instruction_id_list"), "instruction_id_list")]
        moved.add("instruction_id_list")
    parts = []
    cc = _CTXCOLS.get(shape, set())
    for k, v in row.items():
        if k in cc and v is not None:
            if not isinstance(v, str):
                raise Bad("지문 열")
            if v.strip():
                parts.append((k, v))
    doc_text, dialect = render_ctx(parts) if parts else ("", "")
    has_doc = bool(parts) and bool(doc_text.strip())
    if has_doc:
        moved |= {c for c, _v in parts}
    qtext = None if _blank(q) else N(q)
    flags: set[str] = set()
    if kind == "choice":
        if cidx is None:
            flags.add("answer_not_in_options")
    elif kind == "free":
        if ans_text is None:
            flags.add("answer_missing")
    elif not labels:
        flags.add("answer_missing")
    if qtext is None:
        flags.add("prompt_missing")
    excl = next((x for x in ("prompt_missing", "answer_missing", "answer_not_in_options") if x in flags), None)
    def w(x: Any) -> str:
        return "".join(ch for ch in N(x if isinstance(x, str) else "") if not ch.isspace())

    body = w(q) + "\n" + (w(doc_text) if has_doc else "") + "\n" + "\n".join(sorted(w(o) for o in opts))
    return {
        "item": item, "kind": kind, "subset": rel.rsplit(".", 1)[0] if "." in rel.rsplit("/", 1)[-1] else rel,
        "question": qtext if shape != "instruction_constraints" else None,
        "instruction": qtext if shape == "instruction_constraints" else None,
        "options": [N(o) for o in opts], "choice_index": cidx,
        "answer_text": N(opts[cidx]) if (kind == "choice" and cidx is not None) else (ans_text if kind == "free" else None),
        "labels": labels, "evidence": [N(t) for t in evid], "ev_field": "supporting_precedents", "flags": sorted(flags), "exclude": excl,
        "doc": ({"id": f"{source}:{item}", "text": doc_text, "dialect": dialect, "cols": [c for c, _v in parts]} if has_doc else None),
        "group": f"{source}:q:{hashlib.sha256(body.encode('utf-8')).hexdigest()[:16]}",
        "src": _leaf_src(row, moved),
    }


def _dg(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:24]


def expect_digest(e: dict[str, Any], split: str) -> str:
    """기록 digest — rec_digest 와 같은 칸."""
    d = e["doc"]
    return _dg([e["kind"], e["subset"], e["question"], e["instruction"], e["options"], e["choice_index"], e["answer_text"],
                [list(x) for x in e["labels"]], [[t, None, None, e["ev_field"]] for t in e["evidence"]], None,   # 근거: (글, start, end, src_field) — 좌표 null(판 18 GA4)·offset_method null
                d["id"] if d else None, ",".join(d["cols"]) if d else None, e["flags"], e["exclude"], e["group"], split, e["src"]])


def rec_digest(r: dict[str, Any]) -> str:
    a, p, dr, m = r["answer"], r["prompt"], r.get("doc_ref"), r["metadata"]
    return _dg([r["kind"], m["subset"], p["question"], p["instruction"], [o["text"] for o in p["options"]], a["choice_index"], a["text"],
                [[x["field"], x["value"]] for x in a["labels"]], [[x["text"], x["start"], x["end"], x["src_field"]] for x in r["evidence"]],
                m["offset_method"], dr["doc_id"] if dr else None,
                dr["src_key"] if dr else None, r["triage"]["flags"], r["triage"]["exclude_reason"], r["group_id"], m["src_split"], m["src"]])


def scan(path: Path, rel: str, raw_id: str, source: str, n_read: int, declared: frozenset[str] = frozenset(),
         filters: list[tuple[str, str, tuple[str, ...]]] | None = None) -> dict[str, Any]:
    """문항 파일 하나(앞 n_read 레코드)를 다시 읽어 센다: shape·repairs·errors·items·exp(Counter[(raw_id, 기록 키, digest)])·docs(Counter[(raw_id, 문서 id, 방언, text sha)])·declared(선언한 기록 제외로 뺀 src_item_id 목록, 판 15)·
    chars(질문·지시·보기·답 글자 수)·labels(Counter)·ctx_docs(문서를 내는 레코드 수)·ctx_chars(raw 문서 글자)."""
    rows, repairs = load(path)
    cols: set[str] = set()
    for r in rows:
        if r is not None:
            cols |= set(r)
    cand = shapes(cols)
    out: dict[str, Any] = {"shape": cand[0] if len(cand) == 1 else None, "repairs": repairs, "errors": 0, "items": 0, "chars": 0,
                           "labels": Counter(), "exp": Counter(), "docs": Counter(), "ctx_docs": 0, "ctx_chars_raw": 0, "n": len(rows),
                           "declared": [], "filtered": {}}
    if out["shape"] is None:
        return out
    split = "none" if out["shape"] == "authored_items" else split_token(path.name)   # 판 18(§24): src_split = none
    for pos, row in enumerate(rows[:n_read], start=1):
        if row is None:
            out["errors"] += 1
            continue
        try:
            e = expect(out["shape"], cols, row, rel, pos, source)
        except Bad:
            out["errors"] += 1
            continue
        if e["item"] in declared:   # 판 15(§21.2): 선언한 기록 제외 — 기록도 지문 문서도 내지 않음(읽은 레코드에는 들고 문항 수에는 안 듦)
            out["declared"].append(e["item"])
            continue
        hit = next((k for k, (fs, fld, vals) in enumerate(filters or []) if fs == e["subset"] and isinstance(row.get(fld), str)
                    and N(row[fld]) in {N(v) for v in vals}), None)   # 판 19(§25): 원천 칸 거름(규칙 번호)
        if hit is not None:
            out["declared"].append(e["item"])
            out["filtered"][e["item"]] = hit
            continue
        out["items"] += 1
        out["exp"][(raw_id, e["item"], expect_digest(e, split))] += 1
        out["chars"] += sum(len(x) for x in (e["question"], e["instruction"], e["answer_text"]) if x) + sum(len(o) for o in e["options"])
        out["labels"].update(("labels", f, _dg(v)) for f, v in e["labels"])
        if e["doc"]:
            out["ctx_docs"] += 1
            d = e["doc"]
            out["docs"][(raw_id, d["id"], d["dialect"], hashlib.sha256(d["text"].encode("utf-8")).hexdigest())] += 1
            if d["dialect"] == "raw":
                out["ctx_chars_raw"] += len(d["text"])
    return out


def doc_key(raw_id: str, doc: dict[str, Any]) -> tuple[str, str, str, str]:
    return (raw_id, doc["id"], doc["metadata"]["render"]["dialect"], hashlib.sha256(doc["text"].encode("utf-8")).hexdigest())


def rec_labels(r: dict[str, Any]) -> list[tuple[str, str, str]]:
    return [("labels", x["field"], _dg(x["value"])) for x in r["answer"]["labels"]]
