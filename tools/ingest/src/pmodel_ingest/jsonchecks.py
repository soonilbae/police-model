"""`json_records` 의 postcheck 독립 사본 — 제품 함수(adapters/jsonrec.py·jsonflow.py)를 부르지 않고 원천 파일을 **다시 읽어**
문서를 낼 레코드·안 낸 레코드·형식 밖 레코드·재배열 판 중복을 다시 셈한다(ingest.md §19.2·§19.9 N1·N3). 판정 규칙을 일부러 다른 모양으로 적었다
(모양은 키 집합이 아니라 최상위 형 + 첫 원소의 키, 해시는 sha256, 재배열 판은 경로 규칙을 정규식으로).

문서 대조는 곱집합 전체를 메모리에 올리지 않도록 **파일별 (문서 수, 64비트 해시 합)** 으로 한다 — 해시 하나 = sha256(raw id, 글 sha256, 식별 칸 값들).
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path
from typing import Any

_TITLE = re.compile(r"^[0-9]{2,4}[가-힣]{1,3}[0-9]+$")
_HEON = re.compile(r"^[0-9]{2,4}헌")
_UNSCR = re.compile(r"^[TV]L_unscramble$")
_MASK = (1 << 64) - 1


def _nfc(x: str) -> str:
    return unicodedata.normalize("NFC", x)


def _read(path: Path) -> Any:
    return json.loads(Path(path).read_bytes().decode("utf-8-sig"))


def _unpack(doc: Any) -> tuple[str | None, list[Any], dict[str, Any]]:
    """(모양, 레코드 목록, 파일 단위 값) — 최상위 형과 첫 원소의 키로."""
    if isinstance(doc, list):
        first = doc[0] if doc else None
        if isinstance(first, dict) and "text" in first and "nw" in first and ("meta" in first or "metadata" in first):
            return "array_text", doc, {}
    elif isinstance(doc, dict):
        if isinstance(doc.get("data_info"), list) and isinstance(doc.get("dataset_info"), dict):
            lst = doc["data_info"]
            if not lst or (isinstance(lst[0], dict) and "contents" in lst[0]):
                return "info_list_contents", lst, doc["dataset_info"]
        if isinstance(doc.get("paragraphs"), list):
            lst = doc["paragraphs"]
            if not lst or (isinstance(lst[0], dict) and all(k in lst[0] for k in ("id", "info", "sentences"))):
                return "paragraph_sentences", lst, {}
    return None, [], {}


_AUG_NAME = re.compile(r"^[^-]+-([0-9]{2})-[0-9]+\.json$")


def _aug_mismatch(name: str, ff: dict[str, Any]) -> bool:
    """파일 이름 XXnn-AA-BB.json 의 AA(00 None · 01~04 typeB · 05~12 typeA)와 dataset_info.augmentation_type 이 어긋나거나 유형이 글이 아님(독립 판정)."""
    m = _AUG_NAME.match(_nfc(name))
    if m is None:
        return False
    n = int(m.group(1))
    want = "None" if n == 0 else "typeB" if 1 <= n <= 4 else "typeA" if 5 <= n <= 12 else None
    return ff.get("augmentation_type") != want


def count(path: Path) -> int:
    """원천 레코드 수(독립) — 모양 안이면 레코드 목록 길이, {data_info: 목록}·배열이면 그 길이, 그 밖 1. 읽지 못하면 1(파일 하나 = 레코드 하나).
"""
    try:
        doc = _read(path)
    except Exception:  # noqa: BLE001
        return 1
    shape, lst, ff = _unpack(doc)
    if shape is not None:
        return len(lst)
    if isinstance(doc, list):
        return len(doc)
    if isinstance(doc, dict) and isinstance(doc.get("data_info"), list):
        return len(doc["data_info"])
    if isinstance(doc, dict) and isinstance(doc.get("data"), list):   # 판 16: 151 기계독해 — data[] 원소가 레코드
        return len(doc["data"])
    return 1


def _path_value(row: dict[str, Any], ff: dict[str, Any], fld: str, subset: str | None) -> Any:
    """식별 칸 값(독립) — `부모.잎` 이면 중첩 경로, 아니면 레코드 키 → 파일 단위 값 → 어댑터가 채우는 subset 순."""
    if "." in fld:
        cur: Any = row
        for part in fld.split("."):
            if not isinstance(cur, dict) or part not in cur:
                return _flat_leaf(row, fld.rsplit(".", 1)[1])
            cur = cur[part]
        return cur
    if fld in row:
        return row[fld]
    if fld in ff:
        return ff[fld]
    if fld == "subset":
        return subset
    return _flat_leaf(row, fld)


def _flat_leaf(row: dict[str, Any], leaf: str) -> Any:
    """잎 이름이 겹치지 않는 중첩 칸(예 info.kdc 를 kdc 로 부름) — 유일할 때만."""
    hits: list[Any] = []

    def walk(d: dict[str, Any]) -> None:
        for k, v in d.items():
            if isinstance(v, dict):
                walk(v)
            elif k == leaf:
                hits.append(v)

    walk(row)
    return hits[0] if len(hits) == 1 else None


def _idpart(v: Any) -> str:
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return _nfc(str(v if v is not None else "")).strip()


def _body(shape: str, row: dict[str, Any]) -> tuple[str | None, bool]:
    """(본문 | None, 형식 오류) — 문단은 문장 original_text 를 공백으로 이음."""
    if shape == "paragraph_sentences":
        ss = row.get("sentences")
        if not isinstance(ss, list):
            return None, True
        parts: list[str] = []
        for s in ss:
            if not isinstance(s, dict):
                return None, True
            t = s.get("original_text")
            if t is not None and not isinstance(t, str):
                return None, True
            if isinstance(t, str) and t.strip():
                parts.append(_nfc(t))
        return (" ".join(parts) if parts else None), False
    v = row.get("contents" if shape == "info_list_contents" else "text")
    if v is not None and not isinstance(v, str):
        return None, True
    return v, False


def _scan(args: tuple) -> dict[str, Any]:
    """파일 하나 — 레코드마다 결과(문서 해시·본문 글 해시·안 낸 사유·오류)를 모음."""
    disk, rel, raw_id, limit, id_fields, role, scope = args
    doc = _read(Path(disk))
    shape, lst, ff = _unpack(doc)
    out: dict[str, Any] = {"shape": shape, "errors": 0, "blank": 0, "title": 0, "read": 0, "emit": [], "unscr": []}
    if shape is None:
        out["errors"] = 1
        return out
    first = _nfc(rel).split("/")[0]
    subset = ("unscramble" if _UNSCR.match(first) else "numbered") if shape == "paragraph_sentences" else None
    out["subset"] = subset
    end = len(lst) if limit is None else min(limit, len(lst))
    for i in range(end):
        row = lst[i]
        out["read"] += 1
        if not isinstance(row, dict):
            out["errors"] += 1
            continue
        body, bad = _body(shape, row)
        if bad:
            out["errors"] += 1
            continue
        if shape == "info_list_contents":
            inst, title = row.get("data_institution"), row.get("data_title")
            if isinstance(inst, str) and _nfc(inst).strip() == "위키문헌" and isinstance(title, str) and _TITLE.match(_nfc(title).strip()) \
                    and not (scope == "court_only" and _HEON.match(_nfc(title).strip())):
                out["title"] += 1
                continue
        if body is None or not body.strip():
            out["blank"] += 1
            continue
        text = _nfc(body)
        vals = []
        miss = False
        for fld, nullable in id_fields:
            v = _path_value(row, ff, fld, subset)
            if not nullable and (v is None or not _idpart(v)):
                miss = True
            vals.append(_idpart(v))
        if miss:
            out["errors"] += 1
            continue
        th = hashlib.sha256(text.encode("utf-8")).digest()
        key = int.from_bytes(hashlib.sha256(("\t".join([raw_id, th.hex(), "\x1f".join(vals)])).encode("utf-8")).digest()[:8], "big")
        out["emit"].append((key, len(text), int.from_bytes(th[:8], "big")))
        if subset == "unscramble":
            out["unscr"].append(int.from_bytes(th[:8], "big"))
    return out


def census(params: Any, corpus: Path, raw: dict[str, dict[str, Any]], workers: int = 4) -> dict[str, Any]:
    """독립 재집계 — {read, errors, blank, title, dup, chars, by_file: {raw_id: (문서 수, 해시 합)}}.
    대상 = raw 행 중 record 이고 제외 사유·parse_error·response_stub 가 없는 파일(자기 판정 — plan_files 를 부르지 않음), 행 상한 = sample.rows_per_file."""
    limit = (params.sample or {}).get("rows_per_file") if params.sample else None
    idf = [(f.field, f.nullable) for f in params.id_fields]
    prefix = _prefix(params.inputs)
    rows = [r for r in sorted(raw.values(), key=lambda r: r["id"]) if (r.get("origin") or {}).get("subtype") == "record"
            and (r.get("triage") or {}).get("exclude_reason") is None
            and not {"parse_error", "response_stub"} & set((r.get("triage") or {}).get("flags") or [])]
    jobs = [(str(corpus / r.get("path_on_disk", r["path"])), _rel(r["path"], prefix), r["id"], limit, idf, None, getattr(params, "title_case_scope", None)) for r in rows]
    res = None
    if workers > 1 and len(jobs) > 1:
        try:
            with ProcessPoolExecutor(max_workers=min(workers, len(jobs))) as ex:
                res = list(ex.map(_scan, jobs, chunksize=1))
        except (OSError, BrokenProcessPool):   # 소켓이 막힌 환경 등 — 한 프로세스로
            res = None
    if res is None:
        res = [_scan(j) for j in jobs]
    uns: set[int] = set()
    for r in res:
        uns.update(r["unscr"])
    c = {"read": 0, "errors": 0, "blank": 0, "title": 0, "dup": 0, "chars": 0, "docs": 0}
    by_file: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for row, r in zip(rows, res, strict=True):
        c["read"] += r["read"]
        c["errors"] += r["errors"]
        c["blank"] += r["blank"]
        c["title"] += r["title"]
        for key, n, th in r["emit"]:
            if r.get("subset") == "numbered" and th in uns:
                c["dup"] += 1
                continue
            c["chars"] += n
            c["docs"] += 1
            e = by_file[row["id"]]
            e[0] += 1
            e[1] = (e[1] + key) & _MASK
    c["by_file"] = {k: (v[0], v[1]) for k, v in by_file.items()}
    return c


def doc_key(raw_id: str, text: str, parts: list[str]) -> int:
    """산출물의 문서 하나에서 같은 해시를 지음(대조용)."""
    th = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return int.from_bytes(hashlib.sha256(("\t".join([raw_id, th, "\x1f".join(parts)])).encode("utf-8")).digest()[:8], "big")


def _prefix(globs: list[str]) -> str:
    """원천 공통 접두 — glob 마다 첫 와일드카드 앞 디렉터리(와일드카드가 없으면 파일의 디렉터리), 그들의 가장 긴 공통 디렉터리."""
    dirs: list[list[str]] = []
    for g in globs:
        keep: list[str] = []
        parts = _nfc(g).split("/")
        for c in parts:
            if any(ch in c for ch in "*?["):
                break
            keep.append(c)
        else:
            keep = parts[:-1]
        dirs.append(keep)
    common = dirs[0] if dirs else []
    for d in dirs[1:]:
        n = 0
        while n < min(len(common), len(d)) and common[n] == d[n]:
            n += 1
        common = common[:n]
    return "/".join(common)


def _rel(path: str, prefix: str) -> str:
    p = _nfc(path)
    return p[len(prefix) + 1:] if prefix and p.startswith(prefix + "/") else p


def file_parse_errors(params: Any, corpus: Path, raw: dict[str, dict[str, Any]]) -> int:
    """raw 에서 parse_error 로 표시된 파일(제외 사유 없음)이 셈하는 레코드 수(독립) — 읽지 못한 파일은 1, 읽었지만 파일 이름의 증강 번호와 dataset_info 유형이 어긋난
    파일은 그 파일의 읽은 레코드 수 전부(행 단위 표본이면 앞 rows_per_file 개까지 — 판 15 D2-0275 ㉯)."""
    limit = (params.sample or {}).get("rows_per_file") if params.sample else None
    n = 0
    for r in raw.values():
        t = r.get("triage") or {}
        if (r.get("origin") or {}).get("subtype") != "record" or "parse_error" not in (t.get("flags") or []) or t.get("exclude_reason") is not None:
            continue
        try:
            shape, lst, ff = _unpack(_read(corpus / r.get("path_on_disk", r["path"])))
        except Exception:  # noqa: BLE001
            n += 1
            continue
        if shape == "info_list_contents" and _aug_mismatch(Path(r["path"]).name, ff):
            n += len(lst) if limit is None else min(len(lst), limit)
        else:
            n += 1
    return n
