"""kci_meta 어댑터 — KCI 학술 논문 원문 + corpus.sqlite 메타데이터(계약 판 8 §13.4).

raw_files 전용. corpus.sqlite 를 읽기 전용으로 열어 PDF 파일과 짝짓고
origin.lang·record_id·triage.relevance_tier_meta·convert 를 채운다.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import unicodedata
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any

from .. import rawfiles
from . import academic_rules

SUBTYPE = "record"
"""origin.subtype 값."""

# §13.4 ④ LANG_KCI — KCI language 값 → ISO 639-1. 개발 시험이 이 표와 설계 표가 같은지 본다.
LANG_KCI: dict[str, str] = {
    "한국어": "ko",
    "영어": "en",
    "중국어": "zh",
    "일본어": "ja",
    "독일어": "de",
    "스페인어": "es",
    "아랍어": "ar",
}

_REQUIRED_COLS = frozenset({
    "id", "source", "deleted", "title", "journal", "language",
    "meta", "domains", "journal_tier", "ft_status", "ft_path", "ft_sha256",
})

# 구현된 source 값(다른 값은 param_value_not_implemented — 이번 판은 kci 만)
IMPLEMENTED_SOURCES = frozenset({"kci"})


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def open_meta(path: Path) -> sqlite3.Connection:
    """corpus.sqlite 를 읽기 전용 + immutable=1 로 열어 반환한다.

    `mode=ro` 만으로는 -shm 을 건드리므로(㉠ 2026-10-27 실측) `immutable=1` 을 함께 씀.
    """
    uri = path.as_uri() + "?mode=ro&immutable=1"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_meta(params: Any, corpus: Path) -> list[tuple[str, str]]:
    """precheck: sha256·-wal·표 모양·파일 짝 검사(§13.4 ②③). 반환: [(오류 이름, 설명)] 또는 [].

    시간이 걸리는 sha256 계산은 이 함수가 담당(미리 계산, 실행 단계에서는 캐시 역할).
    """
    mi = params.meta_index
    p = corpus / mi.path
    errs: list[tuple[str, str]] = []

    # 파일 존재 여부
    if not p.is_file():
        return [("input_missing", f"meta_index.path 가 없다: {mi.path} (corpus_dir {corpus} 아래)")]

    # -wal 파일이 0 바이트가 아닌지(쓰기 중인 데이터베이스)
    wal = p.with_suffix(".sqlite-wal")
    if not wal.exists():
        wal = Path(str(p) + "-wal")
    if wal.is_file() and wal.stat().st_size > 0:
        return [("meta_index_changed",
                 f"meta_index.path 의 WAL 파일({wal.name})이 0 바이트가 아닙니다 — "
                 "데이터베이스를 쓰는 프로세스가 있거나 비정상 종료됐습니다. "
                 "쓰는 프로세스를 끝낸 뒤 `PRAGMA wal_checkpoint(FULL)` 로 체크포인트한 다음 다시 확인합니다")]

    # sha256 대조
    got = _sha256_file(p)
    if got != mi.sha256:
        return [("meta_index_changed",
                 f"meta_index {mi.path} sha256 {got} ≠ sources.toml meta_index.sha256 {mi.sha256} — "
                 "반입을 다시 했다면 반입 기록 문서의 새 해시와 `sha256sum <그 파일>` 결과가 같은지 보고 "
                 "sources.toml 의 값을 그 해시로 고칩니다. 반입을 다시 하지 않았는데 다르면 "
                 "고치지 말고 관리자에게 알립니다")]

    # source 구현 여부
    if mi.source not in IMPLEMENTED_SOURCES:
        errs.append(("param_value_not_implemented",
                     f"meta_index.source = {mi.source!r} 는 이 판에서 구현되지 않음 — "
                     f"구현된 값: {', '.join(sorted(IMPLEMENTED_SOURCES))}"))

    # 표 모양 검사
    try:
        conn = open_meta(p)
        cur = conn.execute("PRAGMA table_info(records)")
        cols = {row[1] for row in cur}
        conn.close()
    except Exception as exc:  # noqa: BLE001
        return [("input_schema_mismatch", f"meta_index.path 의 records 표를 읽지 못했다: {exc}")]
    missing_cols = _REQUIRED_COLS - cols
    if missing_cols:
        errs.append(("input_schema_mismatch",
                     f"meta_index records 표에 열이 없다: {sorted(missing_cols)}"))
    if errs:
        return errs

    # 파일 짝 검사(§13.4 ③) — PDF 파일마다 ft_path 로 짝 행이 있어야 함
    # 표본 실행이면 고른 파일만 검사
    from .. import source_set
    _, picked = source_set.selected_inputs(params, corpus)
    if not picked:
        return errs  # 빈 원천은 아래 census_closure 가 잡음

    # ft_path 에서 corpus.sqlite 부모 디렉터리 이름까지를 뗀 상대경로 인덱스 구축
    data_parent = PurePosixPath(mi.path).parent.name  # 예: "data"
    try:
        conn = open_meta(p)
        rows = conn.execute(
            "SELECT ft_path FROM records WHERE source = ? AND ft_status = 'ok'",
            (mi.source,),
        ).fetchall()
        conn.close()
    except Exception as exc:  # noqa: BLE001
        return [("input_schema_mismatch", f"meta_index.path records 쿼리 실패: {exc}")]

    ft_index: set[str] = set()
    for row in rows:
        ft_path_str = row[0] or ""
        # ft_path 에서 /<data_parent>/ 이후 부분만 사용(수집 기계마다 절대경로 앞부분이 다름 — ㉠)
        sep = f"/{data_parent}/"
        idx = ft_path_str.rfind(sep)
        if idx >= 0:
            rel = ft_path_str[idx + len(sep):]
        else:
            rel = ft_path_str
        ft_index.add(_nfc(rel))

    # corpus.sqlite 의 meta_index.path 부모 디렉터리 기준으로 PDF 상대경로를 만든다
    meta_parent_rel = str(PurePosixPath(mi.path).parent)  # 예: "policecorpus/data"
    missing_files: list[str] = []
    for pdf_path in picked:  # 전수 확인(§13.4 ③ — sqlite 는 한 번 읽어 ft_index 집합으로, O(n))
        pdf_rel = _nfc(pdf_path.relative_to(corpus).as_posix())
        # meta_parent_rel/pdf_rel 에서 meta_parent_rel/ 부분을 뗌
        if pdf_rel.startswith(meta_parent_rel + "/"):
            key = pdf_rel[len(meta_parent_rel) + 1:]
        else:
            key = pdf_rel
        if key not in ft_index:
            missing_files.append(pdf_rel)

    if missing_files:
        sample = missing_files[:20]
        errs.append(("meta_record_missing",
                     f"PDF 파일 {len(missing_files)}개에 corpus.sqlite 짝 메타 행이 없습니다 — "
                     f"앞 20개: {sample}. "
                     f"corpus.sqlite 의 ft_path 와 PDF 경로가 같은 원천({mi.source!r})인지 확인합니다"))
    return errs


def load_rows(conn: sqlite3.Connection, source: str) -> list[dict[str, Any]]:
    """source 의 ft_status = 'ok' 인 행을 모두 읽어 반환(deleted=1 포함 — 파일 매칭용. convert 는 finish 에서 결정)."""
    cur = conn.execute(
        "SELECT id, source, deleted, title, journal, language, meta, domains, journal_tier, "
        "ft_status, ft_path, ft_sha256 "
        "FROM records WHERE source = ? AND ft_status = 'ok'",
        (source,),
    )
    cols = [desc[0] for desc in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def build_ft_index(rows: list[dict[str, Any]], data_parent: str) -> dict[str, dict[str, Any]]:
    """ft_path → 행 dict 인덱스. data_parent 뒤의 상대경로를 키로 씀."""
    sep = f"/{data_parent}/"
    idx: dict[str, dict[str, Any]] = {}
    for row in rows:
        ft = row.get("ft_path") or ""
        i = ft.rfind(sep)
        key = _nfc(ft[i + len(sep):] if i >= 0 else ft)
        idx[key] = row
    return idx


def finish(
    entries: list[dict[str, Any]],
    ft_index: dict[str, dict[str, Any]],
    params: Any,
    meta_parent_rel: str,
) -> dict[str, Any]:
    """entry 마다 route·convert·origin.lang·origin.record_id·triage.relevance_tier_meta 를 채운다.

    반환: meta_census 딕셔너리(ingest.meta_join measure 용).
    """
    academic_cpt_tiers: set[str] = set(params.academic_cpt_tiers or [])
    academic_c_domains: set[str] = set(params.academic_c_tier_domains or [])

    lang_counts: Counter = Counter()
    lang_unmapped: Counter = Counter()
    primary_domain_missing = 0
    deleted_matched = 0  # 짝 맞은 entries(표본) 중 deleted=1 인 것(§13.6)

    for e in entries:
        rawfiles.assign_route(e)

        pdf_rel = _nfc(e["path"])
        if pdf_rel.startswith(meta_parent_rel + "/"):
            key = pdf_rel[len(meta_parent_rel) + 1:]
        else:
            key = pdf_rel

        row = ft_index.get(key)
        if row is None:
            # 짝 없는 행 — precheck 가 먼저 잡아야 하지만 두 번째 방어선으로 convert=False 고정(§13.4 ③)
            e["triage"]["convert"] = False
            continue

        # origin 필드 — row['id'] 가 이미 "kci:oai:..." 꼴(원천 접두 포함)이므로 그대로 사용(§13.4 ③)
        e["origin"]["record_id"] = row["id"]
        lang_raw = row.get("language") or ""
        iso_lang = LANG_KCI.get(lang_raw)
        if iso_lang:
            e["origin"]["lang"] = iso_lang
            lang_counts[iso_lang] += 1
        elif lang_raw:
            lang_unmapped[lang_raw] += 1
        # lang_raw 가 빈 문자열이면 origin.lang 키를 넣지 않음(pdf2md 가 script_default = ko 를 씀)

        # 메타 등급 계산(§13.4 ⑤)
        scores = academic_rules.score_row(row)
        row_with_scores = {**row, **scores}
        tier, _reason = academic_rules.tier(row_with_scores)
        e["triage"]["relevance_tier_meta"] = tier

        # primary_domain
        dom = academic_rules.primary_domain(row.get("domains"))
        if dom is None:
            primary_domain_missing += 1

        # convert 결정(§13.4 ⑤)
        if e["triage"].get("exclude_reason") is not None:
            e["triage"]["convert"] = False
        elif row.get("deleted") == 1:
            # deleted=1 — 등급은 계산했지만 convert=false
            e["triage"]["convert"] = False
            deleted_matched += 1  # 짝 맞은 행 중 deleted=1 카운트
        elif tier in academic_cpt_tiers:
            e["triage"]["convert"] = True
        elif tier == "C" and dom is not None and dom in academic_c_domains:
            e["triage"]["convert"] = True
        else:
            e["triage"]["convert"] = False

    # relevance_tier_meta_counts
    tier_counts: Counter = Counter()
    c_included_by_domain = 0
    for e in entries:
        t = e["triage"].get("relevance_tier_meta")
        if t is not None:
            tier_counts[t] += 1
        if t == "C" and e["triage"].get("convert") is True:
            # C 등급 중 분야로 들어간 경우만 카운트
            pdf_rel2 = _nfc(e["path"])
            key2 = pdf_rel2[len(meta_parent_rel) + 1:] if pdf_rel2.startswith(meta_parent_rel + "/") else pdf_rel2
            row2 = ft_index.get(key2)
            if row2:
                dom2 = academic_rules.primary_domain(row2.get("domains"))
                if dom2 is not None and dom2 in academic_c_domains and t not in academic_cpt_tiers:
                    c_included_by_domain += 1

    return {
        "pdf_files": len(entries),
        "matched": sum(1 for e in entries if e.get("triage", {}).get("relevance_tier_meta") is not None),
        "rows_without_file": 0,   # register.py 에서 채움(고르기 전 전체 located 기준)
        "deleted": deleted_matched,  # 짝 맞은 entries 중 deleted=1 (§13.6)
        "lang": dict(lang_counts),
        "lang_unmapped": dict(lang_unmapped),
        "primary_domain_missing": primary_domain_missing,
        "c_included_by_domain": c_included_by_domain,  # register.py raw_measures 가 씀
    }


