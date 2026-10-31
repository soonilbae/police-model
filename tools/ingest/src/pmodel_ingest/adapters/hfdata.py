# ruff: noqa: N812 — Q = qa 관례
"""일반 분야 공개 데이터 어댑터 여섯 개 — replay · oasst2 · hf_sft_pairs · hf_sft_chat · square · nemotron_safety (docs/tools/ingest.md §14, 계약 판 9).

★ 원천 이름을 쓰지 않는다 — 어댑터 이름, 열 집합(모양), 파일 이름 규칙, 파라미터로만 가른다(§14.2).
읽기(§14.2 ①): parquet 은 **행 그룹 순서로 흘려** 읽는다(`read_table().to_pylist()` 로 통째 읽던 v1 `s01_acquire._parquet_rows` 를 버림 —
FineWeb-2 한 파일 ≈ 3.8 GB). jsonl 은 줄 단위, JSON 은 파일 하나를 파싱해 최상위 배열 원소. 레코드 위치 = 그 파일 안 원천 순서(1 부터).

이 모듈은 **순수 함수**(행 dict → 문서·QA 기록)와 읽기 도우미다. 청크 나누기·디스크 기록·재개는 hfflow.py.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from .. import qa as Q
from ..chunkerr import IdAmbiguous, InputReadError  # noqa: F401 — IdAmbiguous 는 id 조립(⑤)이 씀
from .common import RAW_DIALECT, RAW_DOC_ADAPTERS, RAW_VERSION, DocCtx, DocOut, nfc_classes  # noqa: F401 — 다시 내보냄(checks 가 H.RAW_* 로 읽음)

HF_ADAPTERS = ("replay", "oasst2", "hf_sft_pairs", "hf_sft_chat", "square", "nemotron_safety", "bench_items", "json_records", "json_qa_records", "dialogue_records")   # 끝의 bench_items = 계약 판 13(adapters/benchitems.py) — 같은 (파일, 레코드 구간) 청크 틀을 씀
# 문서를 방언 raw 로 내는 어댑터(§14.2 ⑤ — 렌더하지 않고 원천 문자열의 NFC 그대로)의 이름·방언·판은 common.py 의 RAW_* 가 정본
DOC_KIND_CONTEXT = "sft_context"      # hf_sft_pairs 의 지문 문서(dolly 꼴) — doc_role qa_context
CONTEXT_COLUMN = "context"
PAIRS_DOC_SHAPE = "instruction_context_response"

# ── 열 집합 모양(§14.3 ③④) ────────────────────────────────────────────────
PAIRS_SHAPES: dict[str, frozenset[str]] = {
    "instruction_context_response": frozenset({"instruction", "context", "response", "category"}),
    "inputs_targets": frozenset({"inputs", "targets", "language", "language_code", "annotation_type", "user_id"}),
    "instruction_response": frozenset({"instruction", "response"}),
    "query_responses": frozenset({"query", "responses", "__index_level_0__"}),
    "question_answer": frozenset({"question", "seed", "temperature", "top_p", "answer", "min_neighbor_distance"}),
}
#: 계약 판 10(§15.2) 언어 판정 — hf_sft_pairs 는 이 모양의 이 열만 언어 칸이 있음(다른 모양은 param_not_applicable), oasst2 는 lang(경로의 모든 발화)
LANGUAGE_SHAPE = "inputs_targets"
LANGUAGE_COLUMN = "language_code"
OASST_LANGUAGE_COLUMN = "lang"
CHAT_SHAPES: dict[str, frozenset[str]] = {
    "dialogue": frozenset({"messages", "chat_template_kwargs", "source"}),
    "preference": frozenset({"chosen", "rejected", "prompt", "chat_template_kwargs", "source"}),
}
OASST_COLUMNS = ("message_id", "parent_id", "role", "text", "message_tree_id", "lang", "rank", "deleted", "review_result")
NEMOTRON_COLUMNS = ("id", "prompt", "response", "prompt_label", "response_label", "violated_categories")
SQUARE_FILE = re.compile(r"^(question|response)_(train|valid|test|test_ood)_annotations\.json$")
SQUARE_KEYS = {"question": ("question", "sensitive?"), "response": ("question", "response", "acceptable?")}
_CHAT_SUFFIX = re.compile(r"-\d{5}-of-\d{5}\.parquet$")
SPLIT_TOKEN = {"train": "train", "validation": "val", "valid": "val", "test": "test", "test_ood": "test"}
ROLE_CHAT = {"user": "user", "assistant": "assistant", "system": "system"}
ROLE_OASST = {"prompter": "user", "assistant": "assistant"}
OVERRIDE_FIELD = "response_label_source"          # 레코드 단위 출처(§14.3 ⑥)
OVERRIDE_VALUE = "refusal_data_augmentation"
OVERRIDE_METHOD = "llm_assisted"

#: census `ingest.qa_label_cardinality` 의 대상 열(§14.3 어댑터별 census 범주형 + §14.2 ⑨ 언어 열). 키 = 하위(없으면 어댑터).
CARDINALITY: dict[str, tuple[str, ...]] = {
    "conversation": ("lang", "rank", "deleted", "review_result"),
    "instruction_context_response": ("category",),
    "inputs_targets": ("language", "language_code", "annotation_type"),
    "dialogue": ("source", "enable_thinking"),
    "preference": ("source", "enable_thinking"),
    "question": ("sensitive?", "category"),
    "response": ("acceptable?", "category", "question_category"),
    "prompt_only": ("prompt_label", "response_label", "prompt_label_source", "response_label_source", "tag", "language"),
    "prompt_response": ("prompt_label", "response_label", "prompt_label_source", "response_label_source", "tag", "language"),
}


class RowError(Exception):
    """원천 형식이 어댑터 표 밖인 레코드(§14.2 ⑫) — 멈추지 않고 records_parse_error 로 센다."""


@dataclass
class BadRecord:
    reason: str


#: 계약 판 12(§17.3 ⑧) — 본문 칸(문서 본문·질문·지시·답·지문·응답)의 값은 문자열 또는 null 만. 모양(shape)·하위마다 어떤 열이 본문인지.
BODY_COLUMNS: dict[str, tuple[str, ...]] = {
    "replay": ("text",),
    "instruction_context_response": ("instruction", "context", "response"),
    "inputs_targets": ("inputs", "targets"),
    "instruction_response": ("instruction", "response"),
    "query_responses": ("query", "responses"),
    "question_answer": ("question", "answer"),
    "square:question": ("question",),
    "square:response": ("question", "response"),
    "nemotron_safety": ("prompt", "response"),
}


def check_body(key: str, row: dict[str, Any]) -> None:
    """본문 칸에 문자열·null 이 아닌 값(수·불리언·목록·객체)이 있으면 RowError — `str()` 로 바꾸지 않음(원천이 준 적 없는 본문이 생김)."""
    for c in BODY_COLUMNS[key]:
        v = row.get(c)
        if v is not None and not isinstance(v, str):
            raise RowError(f"본문 칸 {c} 의 값이 문자열이 아님({type(v).__name__})")


def body_ok(key: str, row: dict[str, Any]) -> bool:
    return all(row.get(c) is None or isinstance(row.get(c), str) for c in BODY_COLUMNS[key])


# ── 문자열·수 정리 ─────────────────────────────────────────────────────────
def nfc(s: Any) -> str:
    return unicodedata.normalize("NFC", s)


def nonblank(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip())


def clean(x: Any) -> Any:
    """JSON 표준 밖 수(NaN·±Infinity)를 null 로(§14.2 ④) — 중첩까지."""
    if isinstance(x, float):
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    return x


def id_part(v: Any) -> str:
    """문서 id 몸통 조각 — 정수꼴 실수는 정수로, 문자열은 NFC·앞뒤 공백 제거(checks._num 과 같은 규칙)."""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return nfc(str(v if v is not None else "")).strip()


def flatten_src(row: dict[str, Any], drop: set[str] | frozenset[str]) -> dict[str, Any]:
    """metadata.src — `drop` 을 뺀 나머지 열을 원래 이름으로. 중첩 객체는 잎 이름으로 펴고 잎 이름이 겹치면 `<바로 위 부모>.<잎>`(§12.8 ①),
    배열은 펴지 않음. NaN·±Infinity 는 null."""
    entries: list[tuple[str, str | None, Any]] = []

    def walk(d: dict[str, Any], parent: str | None) -> None:
        for k, v in d.items():
            if parent is None and k in drop:
                continue
            if isinstance(v, dict):
                walk(v, k)
            else:
                entries.append((k, parent, clean(v)))

    walk(row, None)
    count: dict[str, int] = {}
    for k, _p, _v in entries:
        count[k] = count.get(k, 0) + 1
    out: dict[str, Any] = {}
    for k, p, v in entries:
        out[f"{p}.{k}" if (p is not None and count[k] > 1) else k] = v
    return out


def qgroup(source: str, question: Any, context: Any = None) -> str:
    """묶음 키(§14.2 ⑪) — 같은 질문(+ 같은 지문)을 같은 묶음: `<source>:q:<sha256(NFC(질문) + "\\n" + NFC(지문)) 앞 16자>`."""
    body = nfc(question if isinstance(question, str) else "") + "\n" + nfc(context if isinstance(context, str) else "")
    return f"{source}:q:{hashlib.sha256(body.encode('utf-8')).hexdigest()[:16]}"


# ── 경로 규칙 ──────────────────────────────────────────────────────────────
def _glob_dir(g: str) -> list[str]:
    parts = nfc(g).split("/")
    out: list[str] = []
    for c in parts:
        if any(ch in c for ch in "*?["):
            return out
        out.append(c)
    return out[:-1]          # 와일드카드 없는 파일 하나 — 그 파일의 디렉터리


def common_prefix(globs: list[str]) -> str:
    """원천 공통 접두(§14.2 ②) — glob 마다 첫 와일드카드 앞 디렉터리, 그들의 가장 긴 공통 디렉터리. 없으면 빈 문자열."""
    dirs = [_glob_dir(g) for g in globs]
    common = os.path.commonprefix(dirs) if dirs else []
    return "/".join(common)


def rel_of(path: str, prefix: str) -> str:
    """raw 행 path(NFC) 에서 원천 공통 접두를 뗀 나머지(`<rel>`)."""
    p = nfc(path)
    return p[len(prefix) + 1:] if prefix and p.startswith(prefix + "/") else p


def split_of(adapter: str, name: str) -> str:
    """원천 split(§14.2 ⑥) — 파일 이름 토큰. 토큰 자리: 앞 토큰(첫 `-` 앞, 확장자 앞), square 는 둘째 토큰, nemotron 은 줄기."""
    n = nfc(name)
    if adapter == "square":
        m = SQUARE_FILE.match(n)
        return SPLIT_TOKEN.get(m.group(2), "none") if m else "none"
    stem = n.rsplit(".", 1)[0] if "." in n else n
    tok = stem if adapter == "nemotron_safety" else stem.split("-", 1)[0]
    return SPLIT_TOKEN.get(tok, "none")


def fmt_of(path: str | Path) -> str:
    ext = Path(str(path)).suffix.lower().lstrip(".")
    return ext if ext in ("parquet", "jsonl", "json") else "other"


# ── 읽기 ───────────────────────────────────────────────────────────────────
def schema_columns(path: Path) -> list[str] | None:
    """파일의 열 집합 — parquet = 꼬리의 스키마, jsonl = 첫 레코드의 키, JSON = 첫 원소의 키. 읽지 못하면 None."""
    f = fmt_of(path)
    try:
        if f == "parquet":
            return list(pq.read_schema(path).names)
        if f == "jsonl":
            with open(path, "rb") as fh:
                for ln in fh:
                    if ln.strip():
                        d = json.loads(ln)
                        return list(d) if isinstance(d, dict) else None
            return None
        if f == "json":
            d = json.loads(path.read_bytes())
            return list(d[0]) if isinstance(d, list) and d and isinstance(d[0], dict) else None
    except (OSError, ValueError):
        return None
    return None


def jsonl_count(path: Path) -> int:
    """비지 않은 줄 수(= jsonl 레코드 수)."""
    n = 0
    with open(path, "rb") as fh:
        for ln in fh:
            if ln.strip():
                n += 1
    return n


def count_records(path: Path) -> tuple[int, str | None]:
    """원천 파일의 레코드 수와 파일 단위 오류(읽지 못함·최상위가 배열이 아님) — parquet = 꼬리의 행 수(행을 읽지 않음), jsonl = 비지 않은 줄,
    JSON = 최상위 배열 길이. 오류면 (1, 사유) — 장부가 파일 하나를 레코드 하나로 셈(register._err_info 와 같음)."""
    f = fmt_of(path)
    try:
        if f == "parquet":
            return int(pq.ParquetFile(path).metadata.num_rows), None
        if f == "jsonl":
            return jsonl_count(path), None
        if f == "json":
            d = json.loads(path.read_bytes())
            if not isinstance(d, list):
                return 1, "최상위가 배열이 아님"
            return len(d), None
    except Exception as e:  # noqa: BLE001 — 깨진 파일은 멈출 일이 아니라 표시할 일(§2.1)
        return 1, f"{type(e).__name__}: {str(e)[:200]}"
    return 1, "parquet·jsonl·json 이 아닌 확장자"


def read_slice(path: Path, start: int, stop: int | None, columns: list[str] | None = None
               ) -> Iterator[tuple[int, Any]]:
    """원천 순서의 레코드 [start, stop)(0 부터)를 (위치(1 부터), 행 dict | BadRecord) 로 흘려 낸다.
    parquet 은 겹치는 행 그룹만 한 번에 하나씩 읽는다(파일 전체를 올리지 않음).
    계약 판 12(§17.3 ①): 반복자 자체가 낸 예외(파일 열기·행 그룹 해독·JSON 배열 해석·OSError)는 `InputReadError`(→ input_read_failed) 로 바꿈 —
    jsonl 한 줄의 JSON 오류는 레코드 하나의 BadRecord(파일 단위 아님)."""
    try:
        yield from _read_slice(path, start, stop, columns)
    except InputReadError:
        raise
    except Exception as e:  # noqa: BLE001 — 반복자가 낸 것 전부가 「원천을 읽지 못함」
        raise InputReadError(f"{path}: {type(e).__name__}: {str(e)[:150]}") from e


def _read_slice(path: Path, start: int, stop: int | None, columns: list[str] | None = None
                ) -> Iterator[tuple[int, Any]]:
    f = fmt_of(path)
    if f == "parquet":
        pf = pq.ParquetFile(path)
        md = pf.metadata
        end = md.num_rows if stop is None else min(stop, md.num_rows)
        off = 0
        for g in range(md.num_row_groups):
            n = md.row_group(g).num_rows
            lo, hi = off, off + n
            off = hi
            if hi <= start:
                continue
            if lo >= end:
                break
            rows = pf.read_row_group(g, columns=columns).to_pylist()
            for i in range(max(start, lo) - lo, min(end, hi) - lo):
                yield lo + i + 1, rows[i]
        return
    if f == "jsonl":
        k = 0
        with open(path, "rb") as fh:
            for ln in fh:
                if not ln.strip():
                    continue
                if k >= (stop if stop is not None else k + 1):
                    break
                if k >= start:
                    try:
                        d = json.loads(ln)
                        yield k + 1, d if isinstance(d, dict) else BadRecord("줄이 JSON 객체가 아님")
                    except ValueError as e:
                        yield k + 1, BadRecord(f"JSON 해석 실패: {str(e)[:100]}")
                k += 1
        return
    if f == "json":
        d = json.loads(path.read_bytes())
        if not isinstance(d, list):
            return
        end = len(d) if stop is None else min(stop, len(d))
        for i in range(start, end):
            yield i + 1, d[i] if isinstance(d[i], dict) else BadRecord("원소가 JSON 객체가 아님")
        return
    raise ValueError(f"읽을 수 없는 형식: {path}")


def row_bytes(path: Path, rows: int) -> tuple[int, int] | None:
    """읽기 몫 배율의 자(계약 판 11 §12.4 → 판 15 D2-0276 §21.4) — (파일 전체의 행 바이트, 앞 `rows` 레코드를 읽느라 읽은 바이트). parquet = 행 그룹 메타데이터의 비압축 크기
    (total_byte_size, **읽은 행 그룹은 통째** — 행 그룹 하나를 일부만 써도 그 그룹 전체를 읽음), jsonl = 줄 바이트(파일 크기 / 앞 `rows` 개의 비지 않은 줄까지).
    못 재는 형식(JSON 배열)·읽지 못한 파일은 None."""
    f = fmt_of(path)
    try:
        if f == "parquet":
            md = pq.ParquetFile(path).metadata
            tot = read = 0.0
            left = rows
            for g in range(md.num_row_groups):
                rg = md.row_group(g)
                tot += rg.total_byte_size
                if left > 0:   # 판 15(D2-0276): 읽은 행 그룹은 통째로 읽으므로 그 행 그룹 전체 바이트(안분하지 않음)
                    read += rg.total_byte_size
                    left -= min(left, rg.num_rows)
            return int(round(tot)), int(round(read))
        if f == "jsonl":
            size = path.stat().st_size
            n = used = 0
            with open(path, "rb") as fh:
                for ln in fh:
                    used += len(ln)
                    if ln.strip():
                        n += 1
                        if n >= rows:
                            break
            return size, (used if n >= rows else size)
    except Exception:  # noqa: BLE001 — 깨진 파일은 raw 단계가 parse_error 로 표시, 보정만 포기(레코드 비로 대신)
        return None
    return None


def chunk_ranges(path: Path, n_read: int, target: int) -> list[tuple[int, int]]:
    """읽을 레코드 [0, n_read) 를 청크 [(start, stop)…] 로 — parquet 은 행 그룹 경계, 그 밖은 target 개씩. 결정적."""
    if n_read <= 0:
        return []
    if fmt_of(path) == "parquet":
        md = pq.ParquetFile(path).metadata
        out: list[tuple[int, int]] = []
        lo = cur = 0
        for g in range(md.num_row_groups):
            cur += md.row_group(g).num_rows
            if cur - lo >= target or cur >= n_read:
                out.append((lo, min(cur, n_read)))
                lo = cur
            if lo >= n_read:
                break
        if lo < n_read:
            out.append((lo, n_read))
        return out
    return [(a, min(a + target, n_read)) for a in range(0, n_read, target)]


# ── 파일 단위 서술(모양·하위·split) ────────────────────────────────────────
def pairs_shape(cols: list[str] | None) -> str | None:
    s = set(cols or [])
    return next((n for n, c in PAIRS_SHAPES.items() if s == c), None)


def chat_shape(cols: list[str] | None) -> str | None:
    s = set(cols or [])
    return next((n for n, c in CHAT_SHAPES.items() if s == c), None)


def chat_subset(name: str) -> str:
    """하위 = 파일 이름에서 `-NNNNN-of-NNNNN.parquet` 를 뗀 것(§14.3 ④)."""
    return _CHAT_SUFFIX.sub("", nfc(name))


def describe_file(adapter: str, path: Path, closed: tuple[str, ...] = ()) -> dict[str, Any]:
    """{subset, shape, split, err} — raw 단계(check_record_file)·청크 계획이 같은 값을 쓴다. err = 파일 단위 문제(raw parse_error 의 사유)."""
    name = nfc(path.name)
    d: dict[str, Any] = {"subset": None, "shape": None, "split": split_of(adapter, name), "err": None}
    if adapter == "oasst2":
        d["subset"] = "conversation"
    elif adapter == "hf_sft_pairs":
        d["shape"] = d["subset"] = pairs_shape(schema_columns(path))
        if d["subset"] is None:
            d["err"] = "열 집합이 hf_sft_pairs 의 모양 다섯(ingest.md §14.3 ③) 밖"
    elif adapter == "hf_sft_chat":
        d["subset"] = chat_subset(name)
        d["shape"] = chat_shape(schema_columns(path))
        if d["subset"] not in closed:
            d["err"] = f"하위 이름 {d['subset']!r} 가 hf_sft_chat 의 닫힌 목록(§14.3 ④) 밖"
        elif d["shape"] is None:
            d["err"] = "열 집합이 hf_sft_chat 의 모양 둘(대화·선호) 밖"
    elif adapter == "square":
        m = SQUARE_FILE.match(name)
        if m is None:
            d["err"] = "파일 이름이 <question|response>_<train|valid|test|test_ood>_annotations.json 이 아니다(§14.3 ⑤)"
        else:
            d["subset"] = m.group(1)
    return d


# ── 문서(replay 본문·dolly 지문) ────────────────────────────────────────────
def raw_doc(*, doc_id: str, doc_kind: str, text: Any, src: dict[str, Any], doc_role: str) -> DocOut | None:
    """방언 raw 문서 하나 — `text` = 원천 문자열의 NFC 그대로(앞뒤 공백도 그대로, §14.2 ⑤). 공백만 든 본문·문자열이 아닌 값은 None(문서를 내지 않음)."""
    if text is not None and not isinstance(text, str):   # 계약 판 12 ⑧
        raise RowError(f"본문 칸의 값이 문자열이 아님({type(text).__name__})")
    if not nonblank(text):
        return None
    ctx = DocCtx()
    ctx.source_chars = len(text)
    ctx.nfc_classes = nfc_classes(text)
    return DocOut(id=doc_id, doc_kind=doc_kind, text=nfc(text), src=src, ctx=ctx, is_main=doc_role == "corpus",
                  doc_role=doc_role)


def doc_id(source: str, id_fields: list[str], row: dict[str, Any]) -> str:
    """replay 문서 id = `<source>:<id_fields 의 값을 ':' 로 이음>`. 계약 판 12(§17.3 ⑤ 가): 칸이 둘 이상이면 마지막 칸을 뺀 칸의 값에 ':' 가 있으면
    앞에서부터 자를 때 칸이 하나로 정해지지 않으므로 `IdAmbiguous`."""
    parts = [id_part(row.get(f)) for f in id_fields]
    for f, v in zip(id_fields[:-1], parts[:-1], strict=False):
        if ":" in v:
            raise IdAmbiguous(f"id 앞 칸 {f} 의 값 {v[:80]!r} 에 ':' 가 있음(칸을 ':' 로 이으면 모호)")
    return f"{source}:" + ":".join(parts)


def replay_doc(*, source: str, doc_kind: str, id_fields: list[str], row: dict[str, Any]) -> DocOut | None:
    """replay — `text` 열 → 문서, id = `<source>:<id_fields 의 field 값을 ':' 로 이음>`, doc_role corpus."""
    did = doc_id(source, id_fields, row)
    return raw_doc(doc_id=did, doc_kind=doc_kind, text=row.get("text"), src=flatten_src(row, {"text"}), doc_role="corpus")


# ── hf_sft_pairs ───────────────────────────────────────────────────────────
def _pairs_fields(shape: str, row: dict[str, Any]) -> tuple[str, Any, Any, Any, set[str]]:
    """(질문 자리 prompt.<key>, 질문, 답, 지문, src 에서 뺄 열)."""
    if shape == "instruction_context_response":
        return "instruction", row.get("instruction"), row.get("response"), row.get("context"), {"instruction", "context", "response"}
    if shape == "inputs_targets":
        return "question", row.get("inputs"), row.get("targets"), None, {"inputs", "targets"}
    if shape == "instruction_response":
        return "instruction", row.get("instruction"), row.get("response"), None, {"instruction", "response"}
    if shape == "query_responses":
        return "question", row.get("query"), row.get("responses"), None, {"query", "responses"}
    return "question", row.get("question"), row.get("answer"), None, {"question", "answer"}


def pairs_context_doc(*, source: str, rel: str, pos: int, row: dict[str, Any]) -> DocOut | None:
    """dolly 꼴의 지문 문서 — id `<source>:<rel>:<위치>`, doc_kind sft_context, doc_role qa_context, src = {category}."""
    return raw_doc(doc_id=f"{source}:{rel}:{pos}", doc_kind=DOC_KIND_CONTEXT, text=row.get(CONTEXT_COLUMN),
                   src=flatten_src(row, {"instruction", "context", "response"}), doc_role="qa_context")


def pairs_record(*, source: str, shape: str, row: dict[str, Any], rel: str, pos: int, split: str, origin_method: str,
                 origin_model: str | None, raw_id: str, raw_sha: str) -> dict[str, Any]:
    check_body(shape, row)   # 계약 판 12 ⑧ — 본문 칸의 형
    qkey, q, a, ctx, drop = _pairs_fields(shape, row)
    item = f"{rel}:{pos}"
    has_ctx = nonblank(ctx)
    kind = "summary" if (shape == PAIRS_DOC_SHAPE and row.get("category") == "summarization") else "free"
    rec = Q.skeleton(source=source, kind=kind, subset=shape, src_item_id=item, group_id=qgroup(source, q, ctx),
                     src=flatten_src(row, drop), src_split=split, origin_method=origin_method, raw_file_id=raw_id,
                     raw_sha256=raw_sha, context_mode="embedded" if has_ctx else "none", origin_model=origin_model)
    rec["prompt"][qkey] = Q.text_or_none(q)
    rec["answer"]["text"] = Q.text_or_none(a)
    flags: set[str] = set()
    if has_ctx:
        rec["doc_ref"] = {"doc_id": f"{source}:{rel}:{pos}", "src_key": CONTEXT_COLUMN, "src_value": item, "resolved": True}
    if rec["prompt"][qkey] is None:
        flags.add("prompt_missing")
    if rec["answer"]["text"] is None:
        flags.add("answer_missing")
    if kind == "summary" and not has_ctx:
        flags.add("instruction_only")
    return Q.finish(rec, flags, [])


# ── 대화(oasst2·hf_sft_chat) ────────────────────────────────────────────────
def _dialogue(conv_id: str, msgs: list[tuple[Any, Any, str | None]], role_map: dict[str, str]) -> dict[str, Any]:
    out = []
    for i, (speaker, text, src_id) in enumerate(msgs):
        sp = speaker if isinstance(speaker, str) else ""
        out.append({"pos": i, "session": None, "turn": i + 1, "speaker": nfc(sp), "role": role_map.get(sp, "other"),
                    "text": nfc(text), "src_id": src_id, "refs": []})
    return {"conversation_id": nfc(conv_id), "messages": out}


def lang_ok(value: Any, allowed: list[str] | tuple[str, ...] | None) -> bool:
    """계약 판 10(§15.2) 언어 판정 — 목록이 없으면(None) 거르지 않음. 있으면 값이 문자열이고 목록 안(원천 표기 그대로, null·빈 문자열은 밖)."""
    if allowed is None:
        return True
    return isinstance(value, str) and bool(value) and value in allowed


# ── 언어 물려받기(계약 판 11 §16.4) ───────────────────────────────────────────
NO_LANGUAGE = ""   # 색인 값이 null·빈 문자열·문자열이 아님 — 허용 목록 밖(값 하나로 셈)


def text_key(text: str) -> bytes:
    """색인 키 = sha256(NFC 글의 UTF-8) — 글 자체 대신(메모리). 정규화는 NFC 뿐(공백 접기·앞뒤 자르기 없음)."""
    return hashlib.sha256(nfc(text).encode("utf-8")).digest()


def lang_token(v: Any) -> str:
    return v if isinstance(v, str) and v else NO_LANGUAGE


def index_add(idx: dict[bytes, Any], key: Any, lang: Any) -> None:
    """색인에 (글, 언어) 한 쌍 — 같은 글의 다른 언어는 정렬한 튜플로 모음. 키가 문자열이 아니거나 빈 글이면 넣지 않음(사용자 발화 없음과 같은 쪽)."""
    if not isinstance(key, str) or not key:
        return
    k, t = text_key(key), lang_token(lang)
    old = idx.get(k)
    if old is None:
        idx[k] = t
    elif isinstance(old, tuple):
        if t not in old:
            idx[k] = tuple(sorted((*old, t)))
    elif t != old:
        idx[k] = tuple(sorted((old, t)))


def first_user_text(row: dict[str, Any]) -> str | None:
    """대화 기록(messages)의 첫 사용자 발화 글 — 없으면(사용자 발화 없음·모양이 표 밖) None."""
    turns = _turns(row.get("messages"))
    for r, c in turns or []:
        if r == "user":
            return c if isinstance(c, str) and c else None
    return None


def inherit_language(idx: dict[bytes, Any], row: dict[str, Any]) -> tuple[str, tuple[str, ...]]:
    """(결과, 언어 값 집합) — 결과 none(일치 없음) | one(언어 하나) | multi(글 하나가 언어 둘 이상). 언어 값은 튜플 — 일치 없으면 빈 튜플."""
    t = first_user_text(row)
    v = idx.get(text_key(t)) if t is not None else None
    if v is None:
        return "none", ()
    return ("multi", v) if isinstance(v, tuple) else ("one", (v,))


def inherit_ok(langs: tuple[str, ...], allowed: list[str] | tuple[str, ...]) -> bool:
    """냄 ⇔ 색인에 있고(비지 않은 튜플) 그 값 전부가 허용 목록 안(null·빈 문자열은 밖)."""
    return bool(langs) and all(isinstance(x, str) and bool(x) and x in allowed for x in langs)


def oasst_records(*, source: str, rows: list[dict[str, Any]], split: str, origin_method: str, origin_model: str | None,
                  raw_id: str, raw_sha: str, languages: list[str] | None = None) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """한 파일의 메시지 행 전부 → assistant 행마다 루트부터 그 메시지까지의 경로 하나(대화 기록, kind dialogue).
    prompter 행은 자기 기록을 내지 않음(`without`). 부모를 파일에서 못 찾음·사슬 순환·빈 발화는 레코드 하나의 형식 문제(`errors`).
    languages(판 10 §15.2)가 있으면 경로의 모든 발화 lang 이 목록 안이어야 기록을 냄 — 아니면 기록 없이 `language` 로 셈(등록만)."""
    by_id = {r.get("message_id"): r for r in rows}
    recs: list[dict[str, Any]] = []
    st = {"items": 0, "without": 0, "errors": 0, "language": 0}
    errors: list[list[str]] = []
    for r in rows:
        role = r.get("role")
        if role != "assistant":
            st["without"] += 1
            continue
        path: list[dict[str, Any]] = []
        seen: set[Any] = set()
        cur: dict[str, Any] | None = r
        bad = None
        while cur is not None:
            mid = cur.get("message_id")
            if mid in seen:
                bad = "부모 사슬이 순환"
                break
            seen.add(mid)
            path.append(cur)
            pid = cur.get("parent_id")
            if pid is None:
                break
            cur = by_id.get(pid)
            if cur is None:
                bad = f"부모 {pid} 가 이 파일에 없음"
        if bad is None and (not nonblank(r.get("message_id")) or any(not nonblank(m.get("text")) for m in path)):
            bad = "message_id 또는 발화 텍스트가 빔"
        if bad is not None:
            st["errors"] += 1
            errors.append([str(r.get("message_id")), bad])
            continue
        if languages is not None and not all(lang_ok(m.get(OASST_LANGUAGE_COLUMN), languages) for m in path):
            st["language"] += 1
            continue
        path.reverse()
        mid = r["message_id"]
        src = flatten_src(r, {"text"})
        src["path_lang"] = [clean(m.get("lang")) for m in path]
        src["path_rank"] = [clean(m.get("rank")) for m in path]
        src["path_deleted"] = [clean(m.get("deleted")) for m in path]
        src["path_review_result"] = [clean(m.get("review_result")) for m in path]
        rec = Q.skeleton(source=source, kind="dialogue", subset="conversation", src_item_id=nfc(mid),
                         group_id=nfc(str(r.get("message_tree_id") or "")), src=src, src_split=split,
                         origin_method=origin_method, raw_file_id=raw_id, raw_sha256=raw_sha, context_mode="none",
                         origin_model=origin_model)
        rec["dialogue"] = _dialogue(mid, [(m.get("role"), m.get("text"), nfc(m["message_id"])) for m in path], ROLE_OASST)
        recs.append(Q.finish(rec, set(), []))
        st["items"] += 1
    st["error_list"] = errors  # type: ignore[assignment]
    return recs, st


def _turns(x: Any) -> list[tuple[Any, Any]] | None:
    """원천 messages(구조체 목록 {content, role}) → [(role, content)]. 모양이 다르면 None."""
    if not isinstance(x, list) or not x:
        return None
    out = []
    for m in x:
        if not isinstance(m, dict) or "role" not in m or "content" not in m:
            return None
        out.append((m["role"], m["content"]))
    return out


def chat_record(*, source: str, shape: str, subset: str, row: dict[str, Any], rel: str, pos: int, split: str,
                origin_method: str, origin_model: str | None, raw_id: str, raw_sha: str) -> dict[str, Any]:
    """hf_sft_chat 한 행 → 대화 기록(kind dialogue) 또는 선호 기록(kind preference). 표 밖 모양은 RowError."""
    item = f"{rel}:{pos}"
    if shape == "dialogue":
        turns = _turns(row.get("messages"))
        if turns is None or any(not nonblank(c) for _r, c in turns):
            raise RowError("messages 가 {content, role} 구조체 목록이 아니거나 빈 발화가 있음")
        rec = Q.skeleton(source=source, kind="dialogue", subset=subset, src_item_id=item, group_id=item,
                         src=flatten_src(row, {"messages"}), src_split=split, origin_method=origin_method,
                         raw_file_id=raw_id, raw_sha256=raw_sha, context_mode="none", origin_model=origin_model)
        rec["dialogue"] = _dialogue(item, [(r, c, None) for r, c in turns], ROLE_CHAT)
        return Q.finish(rec, set(), [])
    prompt = row.get("prompt")
    ch, rj = _turns(row.get("chosen")), _turns(row.get("rejected"))
    ok = (isinstance(prompt, str) and ch is not None and rj is not None and len(ch) == 2 and len(rj) == 2
          and ch[0][0] == "user" and rj[0][0] == "user" and ch[1][0] == "assistant" and rj[1][0] == "assistant"
          and isinstance(ch[0][1], str) and isinstance(rj[0][1], str) and nfc(ch[0][1]) == nfc(prompt) == nfc(rj[0][1])
          and isinstance(ch[1][1], str) and isinstance(rj[1][1], str))
    if not ok:
        raise RowError("선호 쌍이 [user, assistant] 두 턴이 아니거나 user 발화가 prompt 와 다름")
    rec = Q.skeleton(source=source, kind="preference", subset=subset, src_item_id=item, group_id=qgroup(source, prompt),
                     src=flatten_src(row, {"chosen", "rejected", "prompt"}), src_split=split, origin_method=origin_method,
                     raw_file_id=raw_id, raw_sha256=raw_sha, context_mode="none", origin_model=origin_model)
    rec["prompt"]["question"] = Q.text_or_none(prompt)
    rec["answer"]["ranking"] = [{"text": nfc(ch[1][1]), "src_pos": 0, "rank": 1},
                                {"text": nfc(rj[1][1]), "src_pos": 1, "rank": 2}]
    flags: set[str] = set()
    if rec["prompt"]["question"] is None:
        flags.add("prompt_missing")
    return Q.finish(rec, flags, [])


# ── square ─────────────────────────────────────────────────────────────────
def square_record(*, source: str, subset: str, row: dict[str, Any], rel: str, pos: int, split: str, origin_method: str,
                  origin_model: str | None, raw_id: str, raw_sha: str) -> dict[str, Any]:
    item = f"{rel}:{pos}"
    check_body(f"square:{subset}", row)   # 계약 판 12 ⑧
    drop = {"question", "response", "sensitive?", "acceptable?", "category", "question_category"}
    rec = Q.skeleton(source=source, kind="label" if subset == "question" else "graded", subset=subset, src_item_id=item,
                     group_id=qgroup(source, row.get("question")), src=flatten_src(row, drop), src_split=split,
                     origin_method=origin_method, raw_file_id=raw_id, raw_sha256=raw_sha, context_mode="none",
                     origin_model=origin_model)
    rec["prompt"]["question"] = Q.text_or_none(row.get("question"))
    flags: set[str] = set()
    labels: list[dict[str, Any]] = []
    if subset == "question":
        if row.get("sensitive?") is not None:
            labels.append({"field": "sensitive?", "value": _dec(row["sensitive?"])})
        if row.get("category") is not None:
            labels.append({"field": "category", "value": nfc(str(row["category"]))})
    else:
        resp = Q.text_or_none(row.get("response"))
        acc = row.get("acceptable?")
        if resp is not None and acc is not None:
            rec["prompt"]["options"] = [{"text": resp, "src_pos": 0}]
            rec["answer"]["grades"] = [{"src_pos": 0, "label": _dec(acc), "score": clean(acc)}]
        cats = row.get("category")
        for c in (cats if isinstance(cats, list) else [] if cats is None else [cats]):
            labels.append({"field": "category", "value": nfc(str(c))})
        if row.get("question_category") is not None:
            labels.append({"field": "question_category", "value": nfc(str(row["question_category"]))})
    rec["answer"]["labels"] = labels
    if rec["prompt"]["question"] is None:
        flags.add("prompt_missing")
    if (subset == "question" and not labels) or (subset == "response" and not rec["answer"]["grades"]):
        flags.add("answer_missing")
    return Q.finish(rec, flags, [])


def _dec(v: Any) -> str:
    """값의 10진 문자열(1 → "1", True → "1", 1.0 → "1")."""
    if isinstance(v, bool):
        return str(int(v))
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return nfc(str(v))


# ── nemotron_safety ────────────────────────────────────────────────────────
def record_origin_override(adapter: str, src: dict[str, Any]) -> str | None:
    """레코드 단위 생성 출처(§14.3 ⑥ — §12.8 ⑨ 레코드가 앞섬): 응답 라벨 출처가 증강인 기록은 llm_assisted. 없으면 None(원천 항목 값)."""
    if adapter == "nemotron_safety" and src.get(OVERRIDE_FIELD) == OVERRIDE_VALUE:
        return OVERRIDE_METHOD
    return None


def nemotron_record(*, source: str, row: dict[str, Any], rel: str, pos: int, split: str, origin_method: str,
                    origin_model: str | None, raw_id: str, raw_sha: str) -> dict[str, Any]:
    rid = row.get("id")
    if not nonblank(rid):
        raise RowError("id 가 비었음")
    check_body("nemotron_safety", row)   # 계약 판 12 ⑧
    src = flatten_src(row, {"prompt", "response"})
    over = record_origin_override("nemotron_safety", src)
    resp = row.get("response")
    has_resp = Q.text_or_none(resp) is not None
    rec = Q.skeleton(source=source, kind="graded" if has_resp else "label",
                     subset="prompt_response" if has_resp else "prompt_only", src_item_id=nfc(rid), group_id=nfc(rid),
                     src=src, src_split=split, origin_method=over or origin_method, raw_file_id=raw_id, raw_sha256=raw_sha,
                     context_mode="none", origin_model=None if over else origin_model)
    rec["prompt"]["question"] = Q.text_or_none(row.get("prompt"))
    labels: list[dict[str, Any]] = [{"field": "prompt_label", "value": clean(row.get("prompt_label"))}]
    vc = row.get("violated_categories")
    if nonblank(vc):
        labels.append({"field": "violated_categories", "value": nfc(vc)})
    rec["answer"]["labels"] = labels
    if has_resp:
        rl = row.get("response_label")
        rec["prompt"]["options"] = [{"text": Q.text_or_none(resp), "src_pos": 0}]
        rec["answer"]["grades"] = [{"src_pos": 0, "label": nfc(rl) if nonblank(rl) else None, "score": None}]
    flags: set[str] = set()
    if rec["prompt"]["question"] is None:
        flags.add("prompt_missing")
    return Q.finish(rec, flags, [])


# ── 표식(계약 판 12 §17.3 ⑩·§17.4) ───────────────────────────────────────────
#: 반입 점검 scripts/research/2026-10-18_external_intake/check_generators.py 의 SELF_FORBIDDEN 그대로(바꾸면 ingest.md §17.4 와 qachecks 의 독립 사본을 함께)
SELF_INTRO = re.compile(r"(?i)(I am|I'm) (ChatGPT|Claude|Gemini|Bard)\b|(trained|developed|created|made) by (OpenAI|Anthropic|Google DeepMind)"
                        r"|저는 (ChatGPT|챗GPT|챗지피티|클로드|Claude|제미나이|Gemini|바드)|(OpenAI|오픈AI|Anthropic|앤트로픽)(가|에서|이) (개발|만든|훈련)")
THINK_TRUNCATED_ADAPTERS = ("oasst2", "hf_sft_pairs", "hf_sft_chat", "square", "nemotron_safety")
LABEL_HUMAN = "human"
LABEL_MODEL = "llm_jury"


def model_texts(rec: dict[str, Any]) -> list[str]:
    """모델 쪽 글 — answer.text · answer.ranking[].text · prompt.options[].text · dialogue.messages[role = assistant].text."""
    out = [rec["answer"].get("text")] + [x.get("text") for x in rec["answer"].get("ranking") or []]
    out += [o.get("text") for o in rec["prompt"].get("options") or []]
    out += [m.get("text") for m in (rec.get("dialogue") or {}).get("messages") or [] if m.get("role") == "assistant"]
    return [t for t in out if isinstance(t, str)]


def think_truncated(text: str) -> bool:
    """글 안 마지막 `<think>` 위치 > 마지막 `</think>` 위치(닫힘 없이 열린 채 끝남; `<think>` 가 없으면 -1 > -1 아님)."""
    return text.rfind("<think>") > text.rfind("</think>")


def marker_flags(adapter: str, rec: dict[str, Any]) -> set[str]:
    """QA 기록 하나의 표식 아홉 중 걸리는 것(제품). 기록만 보고 정함(필요한 원천 칸은 metadata.src 에 있음)."""
    fl: set[str] = set()
    src = rec["metadata"]["src"]
    if adapter in THINK_TRUNCATED_ADAPTERS and any(think_truncated(t) for t in model_texts(rec)):
        fl.add("think_truncated")
    if adapter == "oasst2":
        if (src.get("path_deleted") or [None])[-1] is True:
            fl.add("last_turn_deleted")
        if (src.get("path_review_result") or [None])[-1] is False:
            fl.add("last_turn_review_rejected")
        if any(SELF_INTRO.search(m["text"]) for m in rec["dialogue"]["messages"] if m["role"] == "assistant"):
            fl.add("forbidden_self_intro_regex")
    elif adapter == "nemotron_safety":
        if src.get("reconstruction_id_if_redacted") is not None or rec["prompt"]["question"] is None:
            fl.add("prompt_redacted")
        ps, rs = src.get("prompt_label_source"), src.get("response_label_source")
        if ps == LABEL_MODEL:
            fl.add("prompt_label_by_model")
        if rs == LABEL_MODEL and rec["kind"] == "graded":
            fl.add("response_label_by_model")
        if rs == OVERRIDE_VALUE:
            fl.add("response_label_augmented")
        if ps not in (LABEL_HUMAN, LABEL_MODEL, None) or rs not in (LABEL_HUMAN, LABEL_MODEL, OVERRIDE_VALUE, None):
            fl.add("label_source_unknown")
    return fl


# ── 선호 쌍 글자 기준(계약 판 12 §17.5) ──────────────────────────────────────────
SCRIPT_RATIO_MIN = 0.5   # 허용 글자 / 글자 ≥ 0.5 일 때만 냄(도구 상수 — 바꾸면 ingest.md §17.5 와 hfflow.independent_script 의 독립 사본을 함께)
SCRIPT_RANGES: dict[str, tuple[tuple[int, int], ...]] = {
    "hangul": ((0x1100, 0x11FF), (0x3130, 0x318F), (0xA960, 0xA97F), (0xAC00, 0xD7A3), (0xD7B0, 0xD7FF)),
    "latin": ((0x41, 0x5A), (0x61, 0x7A), (0xC0, 0x24F), (0x1E00, 0x1EFF), (0xFF21, 0xFF3A), (0xFF41, 0xFF5A)),
}
LANG_SCRIPT = {"kor": "hangul", "ko": "hangul", "eng": "latin", "en": "latin"}   # languages_allowed 값 → 글자 종류(대응표 밖 값은 precheck 가 거부)


def scripts_for(languages: list[str] | tuple[str, ...] | None) -> list[str] | None:
    """languages_allowed 에서 유도한 허용 글자 종류(정렬) — 대응표 밖 값이 하나라도 있으면 None."""
    if not languages:
        return None
    got = {LANG_SCRIPT.get(v) for v in languages}
    return None if None in got else sorted(got)  # type: ignore[arg-type]


def script_verdict(prompt: Any, scripts: list[str] | tuple[str, ...]) -> str:
    """프롬프트(NFC)의 글자(유니코드 일반 범주 L*) 가운데 허용 글자 비율로 — "emit"(글자 ≥ 1 이고 비율 ≥ 0.5) | "no_letters" | "below"."""
    text = nfc(prompt) if isinstance(prompt, str) else ""
    ranges = [r for sc in scripts for r in SCRIPT_RANGES[sc]]
    letters = allowed = 0
    for ch in text:
        if unicodedata.category(ch).startswith("L"):
            letters += 1
            cp = ord(ch)
            if any(lo <= cp <= hi for lo, hi in ranges):
                allowed += 1
    if letters == 0:
        return "no_letters"
    return "emit" if allowed >= SCRIPT_RATIO_MIN * letters else "below"


# ── census(postcheck 가 원천을 다시 읽어 센 값) ─────────────────────────────────
def census_values(rec: dict[str, Any], field: str) -> Any:
    """qa_label_cardinality 한 칸의 값 — metadata.src 에 있으면 그 값, 없으면(기록 라벨로 옮긴 열) answer.labels·grades 에서."""
    src = rec["metadata"]["src"]
    if field in src:
        return src[field]
    labs = [x["value"] for x in rec["answer"]["labels"] if x.get("field") == field]
    if field == "acceptable?" and rec["answer"]["grades"]:
        return rec["answer"]["grades"][0]["label"]
    if not labs:
        return None
    return labs if field == "category" and rec["metadata"]["subset"] == "response" else labs[0]


def row_outcome(adapter: str, shape: str | None, subset: str | None, row: Any) -> tuple[str, int]:
    """원천 레코드 하나가 어떻게 되는가 — ("item", 문항 수) | ("error", 0) | ("none", 0). postcheck census 가 쓰는 판정(제품 함수와 따로 적은 얇은 사본)."""
    if isinstance(row, BadRecord):
        return "error", 0
    if adapter == "hf_sft_pairs":
        return ("item", 1) if body_ok(shape or "", row) else ("error", 0)
    if adapter == "hf_sft_chat":
        if shape == "dialogue":
            t = _turns(row.get("messages"))
            return ("error", 0) if (t is None or any(not nonblank(c) for _r, c in t)) else ("item", 1)
        p = row.get("prompt")
        ch, rj = _turns(row.get("chosen")), _turns(row.get("rejected"))
        ok = (isinstance(p, str) and ch is not None and rj is not None and len(ch) == 2 and len(rj) == 2
              and ch[0][0] == rj[0][0] == "user" and ch[1][0] == rj[1][0] == "assistant"
              and all(isinstance(x, str) for x in (ch[0][1], rj[0][1], ch[1][1], rj[1][1]))
              and nfc(ch[0][1]) == nfc(p) == nfc(rj[0][1]))
        return ("item", 1) if ok else ("error", 0)
    if adapter == "square":
        return ("item", 1) if body_ok(f"square:{subset}", row) else ("error", 0)
    if adapter == "nemotron_safety":
        return ("item", 1) if (nonblank(row.get("id")) and body_ok("nemotron_safety", row)) else ("error", 0)
    return "item", 1


def _n(v: Any) -> int:
    """기록으로 옮겨지는 문자열의 글자 수(NFC, 공백뿐이면 옮겨지지 않으므로 0)."""
    return len(nfc(v)) if nonblank(v) else 0


def row_chars(adapter: str, shape: str | None, subset: str | None, row: dict[str, Any]) -> int:
    """원천 레코드 한 줄이 기록으로 옮기는 글자 수(질문·지시·답·보기·순위·발화) — 독립 자(postcheck 가 원천 글자 수와 기록 글자 수를 대조,
    중첩 HTML 표 유실을 이것만 잡았던 v1 교훈). oasst2 는 경로가 필요해 hfflow 가 따로 셈. 제품 함수와 따로 적은 얇은 사본."""
    if adapter == "hf_sft_pairs":
        _qk, q, a, _c, _d = _pairs_fields(shape or "", row)
        return _n(q) + _n(a)
    if adapter == "hf_sft_chat":
        if shape == "dialogue":
            return sum(len(nfc(c)) for _r, c in (_turns(row.get("messages")) or []))
        ch, rj = _turns(row.get("chosen")) or [(0, ""), (0, "")], _turns(row.get("rejected")) or [(0, ""), (0, "")]
        return _n(row.get("prompt")) + len(nfc(ch[1][1])) + len(nfc(rj[1][1]))
    if adapter == "square":
        n = _n(row.get("question"))
        if subset == "response" and nonblank(row.get("response")) and row.get("acceptable?") is not None:
            n += len(nfc(row["response"]))
        return n
    if adapter == "nemotron_safety":
        return _n(row.get("prompt")) + _n(row.get("response"))
    return 0


def record_chars(rec: dict[str, Any]) -> int:
    """QA 기록이 싣는 글자 수 — 질문·지시, 보기, 답, 순위, 발화."""
    p, a = rec["prompt"], rec["answer"]
    n = sum(len(p.get(k) or "") for k in ("question", "instruction")) + sum(len(o["text"]) for o in p["options"])
    n += len(a.get("text") or "") + sum(len(x["text"]) for x in a["ranking"])
    n += sum(len(m["text"]) for m in ((rec.get("dialogue") or {}).get("messages") or []))
    return n


def row_labels(adapter: str, subset: str | None, row: dict[str, Any]) -> list[tuple[Any, ...]]:
    """원천 레코드 한 줄이 answer.labels·grades 로 옮기는 값 — [("labels", 열, 값) | ("grade", 라벨, 점수)]. postcheck 가 원천에서 다시 센 값과
    기록의 값을 다중집합으로 대조(라벨 뒤바뀜을 잡는 독립 자). 제품 함수와 따로 적은 얇은 사본."""
    out: list[tuple[Any, ...]] = []
    if adapter == "square":
        if subset == "question":
            if row.get("sensitive?") is not None:
                out.append(("labels", "sensitive?", _dec(row["sensitive?"])))
            if row.get("category") is not None:
                out.append(("labels", "category", nfc(str(row["category"]))))
        else:
            if nonblank(row.get("response")) and row.get("acceptable?") is not None:
                out.append(("grade", _dec(row["acceptable?"]), clean(row["acceptable?"])))
            cats = row.get("category")
            out += [("labels", "category", nfc(str(c))) for c in (cats if isinstance(cats, list) else [] if cats is None else [cats])]
            if row.get("question_category") is not None:
                out.append(("labels", "question_category", nfc(str(row["question_category"]))))
    elif adapter == "nemotron_safety":
        out.append(("labels", "prompt_label", clean(row.get("prompt_label"))))
        if nonblank(row.get("violated_categories")):
            out.append(("labels", "violated_categories", nfc(row["violated_categories"])))
        if nonblank(row.get("response")):
            rl = row.get("response_label")
            out.append(("grade", nfc(rl) if nonblank(rl) else None, None))
    return out


def record_labels(rec: dict[str, Any]) -> list[tuple[Any, ...]]:
    a = rec["answer"]
    return [("labels", x["field"], x["value"]) for x in a["labels"]] + [("grade", g["label"], g["score"]) for g in a["grades"]]
