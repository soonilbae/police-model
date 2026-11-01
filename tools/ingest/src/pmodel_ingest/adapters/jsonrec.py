# ruff: noqa: N812 — H = hfdata 관례
"""`json_records`(문서 모양 셋)·`register_files` — docs/tools/ingest.md §19 (계약 판 14, 묶음 A).

★ 원천 이름을 쓰지 않는다 — 어댑터 이름, 파일의 모양(최상위 꼴 + 레코드 키), 경로 규칙, 파라미터로만 가른다(§19.2).
모양(묶음 A, 닫힌 목록 셋 — QA 모양은 묶음 B):
- `info_list_contents`: 최상위 {dataset_info, data_info[]}, 레코드 = data_info 원소(본문 `contents`). 파일 단위 dataset_info 의 키를 레코드마다 채움.
- `array_text`: 최상위 배열, 레코드 = 원소(본문 `text`, 키 `nw`, `meta` 또는 `metadata`).
- `paragraph_sentences`: 최상위 {chunk_number, paragraphs[]}, 레코드 = 문단(id·info·sentences[].original_text — 문장을 공백 하나로 이음).

읽기는 파일 하나를 통째로 파싱한다(파일 크기 수십 MB 안쪽 — 점검 실측 ㉡). 모양만 보는 훑기(`head_shape`)는 파일 머리에서 첫 레코드의 키까지만 읽는다.
이 모듈은 순수 함수다 — 청크 나누기·디스크 기록·재개는 jsonflow.py.
"""
from __future__ import annotations

import codecs
import hashlib
import json
import re
import unicodedata
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from . import hfdata as H
from .common import DocCtx, DocOut, nfc_classes

ADAPTER = "json_records"
REGISTER_ADAPTER = "register_files"
DOC_SHAPES = ("info_list_contents", "array_text", "paragraph_sentences")
DOC_KIND_FALLBACK = "corpus_doc"
#: 증강 유형 ← 파일 이름 XXnn-AA-BB.json 의 AA(§11.6: 00 원본 None · 01~04 typeB · 05~12 typeA)
AUG_NAME = re.compile(r"^[^-]+-(\d{2})-\d+\.json$")
AUG_ORIGIN = {"None": "human", "typeA": "llm_assisted", "typeB": "machine_noise"}   # 레코드 단위 생성 출처(§19.2 ④)
AUG_VALUES = tuple(AUG_ORIGIN)
#: 위키문헌 판결 제목(§11.6 ⑪) — 사건번호 꼴 <연도 2~4자리><사건부호 한글 1~3자><번호>. 판정자는 원천 필드(data_institution·data_title)
WIKI_INSTITUTION = "위키문헌"
TITLE_CASE = re.compile(r"^\d{2,4}[가-힣]{1,3}\d+$")
SPLIT_TRAIN = re.compile(r"^(?:TS|TL)_")
SPLIT_VAL = re.compile(r"^(?:VS|VL)_")
BOOK_DIR = re.compile(r"^(?:TL|VL)_(.+)$")
UNSCRAMBLE = "unscramble"
NUMBERED = "numbered"
_WS = " \t\r\n"


def aug_expected(aa: str) -> str | None:
    n = int(aa)
    return "None" if n == 0 else "typeB" if 1 <= n <= 4 else "typeA" if 5 <= n <= 12 else None


def aug_name_problem(name: str, aug_type: Any) -> str | None:
    """파일 이름의 AA 와 dataset_info.augmentation_type 이 어긋나면 사유(§11.6: 그 파일을 실패로 셈), 이름이 꼴이 아니면 None(검사 안 함)."""
    m = AUG_NAME.match(unicodedata.normalize("NFC", name))
    if m is None:
        return None
    want = aug_expected(m.group(1))
    if want is None:
        return f"파일 이름의 증강 번호 {m.group(1)} 가 00~12 밖"
    if aug_type != want:
        return f"파일 이름의 증강 번호 {m.group(1)}(= {want}) 와 dataset_info.augmentation_type {aug_type!r} 가 다르다"
    return None


# ── 경로 규칙 ──────────────────────────────────────────────────────────────
def split_of(rel: str) -> str:
    """원천 split — 경로 성분 중 앞에서 처음 만나는 접두 TS_·TL_(train)·VS_·VL_(val). 없으면 none."""
    for part in unicodedata.normalize("NFC", rel).split("/"):
        if SPLIT_TRAIN.match(part):
            return "train"
        if SPLIT_VAL.match(part):
            return "val"
    return "none"


def book_subset(rel: str) -> str:
    """구매도서꼴 하위 — 첫 디렉터리가 TL_<x>·VL_<x> 이고 x = unscramble 이면 unscramble, 그 밖 numbered."""
    first = unicodedata.normalize("NFC", rel).split("/")[0]
    m = BOOK_DIR.match(first)
    return UNSCRAMBLE if (m and m.group(1) == UNSCRAMBLE) else NUMBERED


# ── 읽기 ───────────────────────────────────────────────────────────────────
def load(path: Path) -> Any:
    """JSON 파일 하나를 통째로(UTF-8, BOM 허용). 실패는 예외 그대로."""
    return json.loads(Path(path).read_bytes())


def classify(doc: Any) -> tuple[str | None, list[Any] | None, dict[str, Any]]:
    """(모양 | None, 레코드 목록, 파일 단위 값). 모양 판정 = 최상위 꼴 + 첫 레코드의 필수 키(§19.2)."""
    if isinstance(doc, dict):
        di, rows = doc.get("dataset_info"), doc.get("data_info")
        if isinstance(di, dict) and isinstance(rows, list):
            if not rows or (isinstance(rows[0], dict) and "contents" in rows[0]):
                return "info_list_contents", rows, di
            return None, None, {}
        pg = doc.get("paragraphs")
        if isinstance(pg, list) and (not pg or (isinstance(pg[0], dict) and {"id", "info", "sentences"} <= set(pg[0]))):
            return "paragraph_sentences", pg, {}
        return None, None, {}
    if isinstance(doc, list):
        if doc and isinstance(doc[0], dict) and {"text", "nw"} <= set(doc[0]) and ("meta" in doc[0] or "metadata" in doc[0]):
            return "array_text", doc, {}
        return None, None, {}
    return None, None, {}


def shape_of_head(first_keys: list[str] | None, top: str, list_key: str | None) -> str | None:
    """head_shape 용 — 최상위 꼴(top = array | object)·목록 키·첫 레코드 키로 모양."""
    k = set(first_keys or [])
    if top == "array":
        return "array_text" if ({"text", "nw"} <= k and ("meta" in k or "metadata" in k)) else None
    if list_key == "data_info":
        return "info_list_contents" if "contents" in k else None
    if list_key == "paragraphs":
        return "paragraph_sentences" if {"id", "info", "sentences"} <= k else None
    return None


def head_shape(path: Path, cap: int = 1 << 29) -> dict[str, Any]:
    """파일 머리만 읽는 모양 훑기(§19.2 ①) — {shape, err}. 첫 레코드가 다 읽힐 때까지만 버퍼를 두 배씩 키움(cap 바이트까지).
    shape None 이고 err None 이면 「모양이 표 밖」, err 가 있으면 읽지 못함(깨진 파일 — 파일 단위 parse_error 쪽)."""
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
        res = _head_parse(text)
        if res is not None:
            return res
        if eof or limit >= cap:
            return {"shape": None, "err": "머리를 해석하지 못함(JSON 이 아니거나 첫 레코드가 너무 큼)"}
        limit *= 2


def _skip(text: str, i: int) -> int:
    while i < len(text) and text[i] in _WS:
        i += 1
    return i


def _head_parse(text: str) -> dict[str, Any] | None:
    """버퍼가 모자라면 None(더 읽어야 함), 해석했으면 결과."""
    dec = json.JSONDecoder()
    i = _skip(text, 0)
    if i >= len(text):
        return None
    try:
        if text[i] == "[":
            i = _skip(text, i + 1)
            if i >= len(text):
                return None
            if text[i] == "]":
                return {"shape": None, "err": None}
            first, _ = dec.raw_decode(text, i)
            keys = list(first) if isinstance(first, dict) else []
            return {"shape": shape_of_head(keys, "array", None), "err": None}
        if text[i] != "{":
            return {"shape": None, "err": None}
        i = _skip(text, i + 1)
        while True:
            if i >= len(text):
                return None
            if text[i] == "}":
                return {"shape": None, "err": None}
            key, i = dec.raw_decode(text, i)
            i = _skip(text, i)
            if i >= len(text):
                return None
            if text[i] != ":":
                return {"shape": None, "err": None}
            i = _skip(text, i + 1)
            if i >= len(text):
                return None
            if text[i] == "[":
                i2 = _skip(text, i + 1)
                if i2 >= len(text):
                    return None
                if text[i2] == "]":
                    i = _skip(text, i2 + 1)
                    if i < len(text) and text[i] == ",":
                        i = _skip(text, i + 1)
                    continue
                first, _ = dec.raw_decode(text, i2)
                return {"shape": shape_of_head(list(first) if isinstance(first, dict) else [], "object", key), "err": None}
            _val, i = dec.raw_decode(text, i)
            i = _skip(text, i)
            if i < len(text) and text[i] == ",":
                i = _skip(text, i + 1)
    except json.JSONDecodeError:
        return None


def count_json_records(doc: Any) -> int:
    """register_files 의 레코드 수 — 최상위가 배열이면 길이, {data_info: 목록} 이면 그 길이, 그 밖은 파일 하나 = 레코드 하나."""
    if isinstance(doc, list):
        return len(doc)
    if isinstance(doc, dict) and isinstance(doc.get("data_info"), list):
        return len(doc["data_info"])
    return 1


def json_facts(path: Path) -> dict[str, Any]:
    """raw 단계(파일 하나) — {records, shape, aug_type, err, shape_err}. 경로 접두가 필요한 split·subset 은 호출자가 채운다(split_of·book_subset).
    err = 읽지 못함·증강 번호 어긋남(파일 단위 parse_error), shape_err = 모양이 표 밖(파일이 아니라 원천의 문제 — input_schema_mismatch 로 멈춤)."""
    d: dict[str, Any] = {"records": 1, "shape": None, "aug_type": None, "err": None, "shape_err": None, "err_records": False}
    try:
        doc = load(path)
    except Exception as e:  # noqa: BLE001 — 깨진 파일은 멈출 일이 아니라 표시할 일
        d["err"] = f"{type(e).__name__}: {str(e)[:200]}"
        return d
    shape, rows, ff = classify(doc)
    if shape is None:
        d["shape_err"] = ("최상위 꼴·레코드 키가 json_records 모양 표(ingest.md §19.2: info_list_contents·array_text·paragraph_sentences)의 "
                          "어느 것과도 맞지 않는다")
        return d
    d["shape"], d["records"] = shape, len(rows or [])
    if shape == "info_list_contents":
        at = ff.get("augmentation_type")
        d["aug_type"] = at if isinstance(at, str) else None
        d["err"] = aug_name_problem(path.name, at)
        d["err_records"] = d["err"] is not None   # 판 15(D2-0275 ㉯): 읽었지만 증강 번호가 어긋난 파일 = 그 파일의 레코드 수 전부가 parse_error(셀 수 있으므로)
        if d["err"] is None and AUG_NAME.match(unicodedata.normalize("NFC", path.name)) and d["aug_type"] is None:
            d["err"] = "dataset_info.augmentation_type 이 없거나 문자열이 아니다"
    return d


def register_facts(path: Path) -> dict[str, Any]:
    """register_files(raw 만) — {records, err}. JSON 이 아니면 레코드 1(파일째 읽지 못함 = parse_error 1)."""
    try:
        return {"records": count_json_records(load(path)), "err": None}
    except Exception as e:  # noqa: BLE001
        return {"records": 1, "err": f"{type(e).__name__}: {str(e)[:200]}"}


def iter_records(doc_shape: str, rows: list[Any], ff: dict[str, Any], start: int, stop: int | None) -> Iterator[tuple[int, Any]]:
    """레코드 [start, stop)(0 부터)를 (위치(1 부터), 행 dict | BadRecord) 로. info_list_contents 는 파일 단위 값을 레코드마다 채움(레코드 키가 앞섬)."""
    end = len(rows) if stop is None else min(stop, len(rows))
    for i in range(start, end):
        r = rows[i]
        if not isinstance(r, dict):
            yield i + 1, H.BadRecord("원소가 JSON 객체가 아님")
        elif doc_shape == "info_list_contents":
            yield i + 1, {**{k: v for k, v in ff.items() if k not in r}, **r}
        else:
            yield i + 1, r


# ── 문서 ───────────────────────────────────────────────────────────────────
BODY = {"info_list_contents": "contents", "array_text": "text"}
DROP = {"info_list_contents": {"contents"}, "array_text": {"text"}, "paragraph_sentences": {"sentences"}}


def paragraph_text(row: dict[str, Any]) -> str | None:
    """paragraph_sentences 의 본문 — 문장 `original_text`(NFC)를 공백 하나로 이음(비지 않은 문장만). 문장 목록·문장 모양이 틀리면 RowError."""
    ss = row.get("sentences")
    if not isinstance(ss, list):
        raise H.RowError("sentences 가 목록이 아님")
    parts: list[str] = []
    for s in ss:
        if not isinstance(s, dict):
            raise H.RowError("sentences 의 원소가 JSON 객체가 아님")
        t = s.get("original_text")
        if t is not None and not isinstance(t, str):
            raise H.RowError(f"original_text 가 문자열이 아님({type(t).__name__})")
        if H.nonblank(t):
            parts.append(H.nfc(t))
    return " ".join(parts) if parts else None


def body_of(shape: str, row: dict[str, Any]) -> str | None:
    if shape == "paragraph_sentences":
        return paragraph_text(row)
    v = row.get(BODY[shape])
    if v is not None and not isinstance(v, str):
        raise H.RowError(f"본문 칸 {BODY[shape]} 의 값이 문자열이 아님({type(v).__name__})")
    return v


CONSTITUTIONAL_CASE = re.compile(r"^\d{2,4}헌")   # 헌법재판소 사건부호는 「헌」 으로 시작(헌가·헌나·헌다·헌라·헌마·헌바·헌사·헌아)


def is_title_case(row: dict[str, Any], scope: str | None = None) -> bool:
    """위키문헌 판결 제목 문서인가(§11.6 ⑪) — data_institution = 위키문헌 이고 data_title 이 사건번호 꼴.
    scope = court_only 면 헌법재판소 결정(사건부호 「헌」)은 거르지 않음(판 17 ingest.md §22.4 ③ — 판례 원천과 겹치는 것은 법원 판결뿐). None = 지금 동작(전부 거름)."""
    inst, title = row.get("data_institution"), row.get("data_title")
    if not (isinstance(inst, str) and H.nfc(inst).strip() == WIKI_INSTITUTION and isinstance(title, str)
            and TITLE_CASE.match(H.nfc(title).strip()) is not None):
        return False
    return not (scope == "court_only" and CONSTITUTIONAL_CASE.match(H.nfc(title).strip()) is not None)


def text_hash(text: str) -> int:
    """문단 글 해시 — 재배열 판 중복 판정(여덟 바이트 blake2b)."""
    return int.from_bytes(hashlib.blake2b(text.encode("utf-8"), digest_size=8).digest(), "big")


def src_of(shape: str, row: dict[str, Any], id_fields: list[tuple[str, bool]], subset: str | None) -> dict[str, Any]:
    """metadata.src — 본문 칸을 뺀 나머지를 잎 이름으로 폄(잎 이름이 겹치면 `부모.잎`, §12.8 ① — D2-0275 로 id_fields 도 잎 이름). 어댑터가 채우는 칸 `subset`.
    식별 칸이 비면(nullable = false) RowError, nullable = true 는 키를 null 로 둠."""
    src = H.flatten_src(row, DROP[shape])
    if subset is not None and "subset" not in src:
        src["subset"] = subset
    for fld, nullable in id_fields:
        if fld not in src:
            if not nullable:
                raise H.RowError(f"식별 칸 {fld} 가 레코드에 없음")
            src[fld] = None
        elif not nullable and (src[fld] is None or not H.id_part(src[fld])):
            raise H.RowError(f"식별 칸 {fld} 가 비어 있음")
    return src


def build_doc(*, source: str, shape: str, row: dict[str, Any], doc_kind: str, id_fields: list[tuple[str, bool]],
              subset: str | None, title_scope: str | None = None) -> tuple[DocOut | None, str | None]:
    """레코드 하나 → (문서 | None, 안 낸 사유 | None). 사유: blank(본문이 공백뿐·없음) · title_case(위키문헌 판결 제목, §11.6 ⑪).
    형식이 틀리면 RowError(records_parse_error 로 셈). 방언 raw — 원천 문자열의 NFC 그대로(§14.2 ⑤)."""
    body = body_of(shape, row)
    if shape == "info_list_contents" and is_title_case(row, title_scope):
        return None, "title_case"
    if not H.nonblank(body):
        return None, "blank"
    src = src_of(shape, row, id_fields, subset)   # 식별 칸 검사는 문서를 낼 레코드만(안 내는 레코드의 id 는 쓰이지 않음)
    did = H.doc_id(source, [f for f, _n in id_fields], src)   # 앞 칸에 ':' 가 있으면 IdAmbiguous
    ctx = DocCtx()
    ctx.source_chars = len(body)
    ctx.nfc_classes = nfc_classes(body)
    return DocOut(id=did, doc_kind=doc_kind, text=H.nfc(body), src=src, ctx=ctx, is_main=True, doc_role="corpus"), None


def record_origin(src: dict[str, Any]) -> str | None:
    """레코드 단위 생성 출처(§19.2 ④) — 증강 유형이 있으면 그 값의 대응(None → human), 없으면 None(원천 항목 값)."""
    at = src.get("augmentation_type")
    return AUG_ORIGIN.get(at) if isinstance(at, str) else None
