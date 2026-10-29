# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, RUF001, E501 — 생성기 출력·한글 문장
"""H15(ingest 계약 판 8 — PDF 원천 등록) 합성 원천 생성기 + 기대 출력(test-engineer, docs/tools/ingest.md §13.3·§13.4·§13.9).

순수 합성(실제 원천 발췌 없음 — 커밋 대상). 실데이터 corpus.sqlite 는 쓰지 않는다.

- `build_police(corpus)` — `police_pdf` 원천 셋을 sources.toml location 자리에(T1):
  매뉴얼 = 가짜 PDF 3(`%PDF` 머리 2 + HTML 스텁 1) + `.PDF` 대문자 1 + 같은 바이트 짝 1, 교재 1, 수사 교재 1.
- `build_kci(corpus)` — `kci_meta` 원천(T2): 작은 sqlite(`records` — 짝 있는 kci 행 6 + 짝 없는 행 3) + PDF 6.
  행 6 = 메타 등급 A·B·C(사이버)·C(다른 분야)·X·A(core) — 등급은 2026-10-15 규칙(scripts/research/2026-10-15_doc_screen)으로
  test_ingest_h15_dev.py 가 다시 확인한다. 언어 한국어·영어·빈 값·표 밖 값(라틴어)·일본어·중국어, ft_path 접두 두 가지.
- `expected()` — 계약 문안에서 지은 raw_files 행 기대값(제품 코드를 읽지 않음). `python make_h15.py` 가 expected_h15.json 을 다시 씀.

sqlite 파일 바이트는 sqlite 판마다 다를 수 있어(머리에 판 번호) 기대값에 해시를 넣지 않는다 — 시험이 만들 때마다 재서 sources.toml 에 넣음.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
EXPECTED = HERE / "expected_h15.json"

# ── sources.toml location 자리(복사한 레시피를 그대로 쓰므로 실제 자리와 같아야 함) ──
MANUAL_DIR = "policecorpus/manual/경찰매뉴얼"
TEXTBOOK_DIR = "policecorpus/textbook/경찰대학교재1"
INV_DIR = "policecorpus/textbook/수사교재"
KCI_PDF_DIR = "policecorpus/data/pdf/kci"
META_REL = "policecorpus/data/corpus.sqlite"
PREFIXES = ("/raid/Research/policecorpus/data/", "/DATA/police-model/corpus/policecorpus/data/")


def tiny_pdf(text: str) -> bytes:
    """글자층 있는 한 쪽짜리 올바른 PDF(xref 오프셋 정확) — pdf2md fake 엔진도 열 수 있게."""
    body = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("ascii")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(body)).encode() + b" >>\nstream\n" + body + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offs = []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    x = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for o in offs:
        out += f"{o:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n".encode()
    return bytes(out)


STUB = b'<html><head><meta charset="utf-8"></head><body><script>alert("\xec\xb2\xa8\xeb\xb6\x80\xed\x8c\x8c\xec\x9d\xbc\xec\x9d\xb4 \xec\x97\x86\xec\x8a\xb5\xeb\x8b\x88\xeb\x8b\xa4.")</script></body></html>\n'

# ── T1: police_pdf ──
#: (원천 키, corpus 상대경로, 바이트)
POLICE_FILES: list[tuple[str, str, bytes]] = [
    ("police_manual", f"{MANUAL_DIR}/manual1.pdf", tiny_pdf("manual one")),
    ("police_manual", f"{MANUAL_DIR}/manual2.pdf", tiny_pdf("manual two")),
    ("police_manual", f"{MANUAL_DIR}/manual3.pdf", STUB),  # HTML 스텁 → response_stub
    (
        "police_manual",
        f"{MANUAL_DIR}/manual4.PDF",
        tiny_pdf("manual four upper"),
    ),  # 확장자 대문자(location 둘째 glob)
    (
        "police_manual",
        f"{MANUAL_DIR}/manual5.pdf",
        tiny_pdf("manual one"),
    ),  # manual1 과 같은 바이트 → dup_group
    ("police_textbook", f"{TEXTBOOK_DIR}/교재1.pdf", tiny_pdf("textbook one")),
    ("police_investigation_textbook", f"{INV_DIR}/사례1.pdf", tiny_pdf("investigation one")),
]


def build_police(corpus: Path, sources: tuple[str, ...] | None = None) -> Path:
    for src, rel, data in POLICE_FILES:
        if sources is None or src in sources:
            p = corpus / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
    return corpus


# ── T2: kci_meta ──
def _meta(
    title_en: str = "",
    abstract: str = "",
    abstract_en: str = "",
    keywords: Any = (),
    category: str = "",
) -> str:
    m = {
        "title_en": title_en,
        "abstract": abstract,
        "abstract_en": abstract_en,
        "keywords": list(keywords),
        "category": category,
        "publisher": "합성",
    }
    return json.dumps(m, ensure_ascii=False)


#: 짝 있는 kci 행 — key = 시험 안 이름, tier·lang·convert 는 계약에서 지은 기대(config 지금 값 cpt_tiers [A, B], c_tier_include_domains [사이버범죄·디지털수사])
KCI_ROWS: list[dict[str, Any]] = [
    {
        "key": "A",
        "n": 100001,
        "sub": "ea",
        "prefix": 0,
        "language": "한국어",
        "lang": "ko",
        "title": "경찰 수사기관의 디지털 포렌식 증거 활용과 피의자 권리 보장",
        "journal": "한국공안행정학회보",
        "journal_tier": "",
        "meta": _meta(
            "Use of digital forensic evidence by police",
            "본 연구는 경찰의 범죄 수사 과정에서 디지털 포렌식 증거의 활용 실태와 피의자 권리 보장 문제를 검토한다. 압수 수색 절차와 증거능력 판단을 함께 살핀다.",
            keywords=["경찰", "디지털 포렌식", "피의자", "압수수색"],
            category="행정학",
        ),
        "domains": {"investigation": 9.0, "cybercrime": 4.0},
        "tier": "A",
        "convert": True,
    },
    {
        "key": "B",
        "n": 100002,
        "sub": "eb",
        "prefix": 1,
        "language": "영어",
        "lang": "en",
        "title": "조직 문화와 직무 만족",
        "journal": "합성 핵심 학술지",
        "journal_tier": "core",
        "meta": _meta("Organizational culture and job satisfaction", category="행정학"),
        "domains": {"policing": 2.0},
        "tier": "B",
        "convert": True,
    },
    {
        "key": "C_cyber",
        "n": 100003,
        "sub": "ec",
        "prefix": 0,
        "language": "",
        "lang": None,
        "title": "랜섬웨어 대응 연구",
        "journal": "정보보호학회논문지",
        "journal_tier": "",
        "meta": _meta(category="컴퓨터학"),
        "domains": {"cybercrime": 7.0, "criminology": 1.0},
        "tier": "C",
        "convert": True,
    },
    {
        "key": "C_other",
        "n": 100004,
        "sub": "ed",
        "prefix": 1,
        "language": "라틴어",
        "lang": None,
        "title": "딥페이크 기술의 사회적 영향",
        "journal": "합성 사회학 학술지",
        "journal_tier": "",
        "meta": _meta(category="사회학"),
        "domains": {"criminology": 3.0},
        "tier": "C",
        "convert": False,
    },
    {
        "key": "X",
        "n": 100005,
        "sub": "ee",
        "prefix": 0,
        "language": "일본어",
        "lang": "ja",
        "title": "조선 후기 토기 연구",
        "journal": "합성 고고학 학술지",
        "journal_tier": "",
        "meta": _meta(category="고고학"),
        "domains": {},
        "tier": "X",
        "convert": False,
    },
    {
        "key": "A_core",
        "n": 100006,
        "sub": "ef",
        "prefix": 1,
        "language": "중국어",
        "lang": "zh",
        "title": "경찰 정당성과 시민 신뢰",
        "journal": "합성 핵심 학술지",
        "journal_tier": "core",
        "meta": _meta("Police legitimacy and public trust", category="행정학"),
        "domains": {"policing": 5.0},
        "tier": "A",
        "convert": True,
    },
]
#: 짝 없는 행 — 메타 행에 파일이 없음(measure 만)·원문 없음·다른 원천
EXTRA_ROWS: list[dict[str, Any]] = [
    {
        "id": "kci:oai:kci.go.kr:ARTI/100007",
        "source": "kci",
        "ft_status": "ok",
        "ft_path": PREFIXES[0] + "pdf/kci/eg/oai_kci.go.kr_ARTI_100007.pdf",
        "language": "한국어",
        "domains": {"policing": 1.0},
    },
    {
        "id": "kci:oai:kci.go.kr:ARTI/100008",
        "source": "kci",
        "ft_status": "none",
        "ft_path": "",
        "language": "한국어",
        "domains": {"policing": 1.0},
    },
    {
        "id": "doaj:00000000000000000000000000000001",
        "source": "doaj",
        "ft_status": "ok",
        "ft_path": PREFIXES[1] + "pdf/doaj/aa/doaj_1.pdf",
        "language": "EN",
        "domains": {"policing": 1.0},
    },
]
COLUMNS = (
    "id",
    "source",
    "deleted",
    "title",
    "journal",
    "year",
    "language",
    "meta",
    "domains",
    "journal_tier",
    "ft_status",
    "ft_path",
    "ft_sha256",
    "selected",
)


def kci_pdf_rel(r: dict[str, Any]) -> str:
    return f"{KCI_PDF_DIR}/{r['sub']}/oai_kci.go.kr_ARTI_{r['n']}.pdf"


def kci_pdf_bytes(r: dict[str, Any]) -> bytes:
    return tiny_pdf(f"kci paper {r['n']}")


def record_id(r: dict[str, Any]) -> str:
    return f"kci:oai:kci.go.kr:ARTI/{r['n']}"


def kci_db_rows(*, overrides: dict[str, dict[str, Any]] | None = None) -> list[tuple]:
    rows = []
    for r in KCI_ROWS:
        rel = kci_pdf_rel(r)
        d = {
            "id": record_id(r),
            "source": "kci",
            "deleted": 0,
            "title": r["title"],
            "journal": r["journal"],
            "year": "2024",
            "language": r["language"],
            "meta": r["meta"],
            "domains": json.dumps(r["domains"], ensure_ascii=False),
            "journal_tier": r["journal_tier"],
            "ft_status": "ok",
            "ft_path": PREFIXES[r["prefix"]] + rel.split("/data/", 1)[1],
            "ft_sha256": hashlib.sha256(kci_pdf_bytes(r)).hexdigest(),
            "selected": 1,
        }
        d.update((overrides or {}).get(r["key"], {}))
        rows.append(tuple(d[c] for c in COLUMNS))
    for e in EXTRA_ROWS:
        d = {
            "id": e["id"],
            "source": e["source"],
            "deleted": 0,
            "title": "짝 없는 행",
            "journal": "합성",
            "year": "2024",
            "language": e["language"],
            "meta": _meta(),
            "domains": json.dumps(e["domains"], ensure_ascii=False),
            "journal_tier": "",
            "ft_status": e["ft_status"],
            "ft_path": e["ft_path"],
            "ft_sha256": "0" * 64 if e["ft_status"] == "ok" else "",
            "selected": 1,
        }
        rows.append(tuple(d[c] for c in COLUMNS))
    return rows


def write_sqlite(path: Path, rows: list[tuple], *, columns: tuple[str, ...] = COLUMNS) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    try:
        # 실제 corpus.sqlite 처럼 WAL 모드(-wal·-shm 짝) — `mode=ro` 만으로 열면 -shm 이 생겨 T7 이 immutable=1 을 가릴 수 있게
        con.execute("PRAGMA journal_mode=WAL")
        con.execute(
            f"CREATE TABLE records ({', '.join(c + (' TEXT PRIMARY KEY' if c == 'id' else '') for c in columns)})"
        )
        con.executemany(
            f"INSERT INTO records ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",
            [r[: len(columns)] if len(r) >= len(columns) else r for r in rows],
        )
        con.commit()
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        con.close()
    for suf in ("-wal", "-shm"):
        assert not path.with_name(path.name + suf).exists(), f"닫은 뒤 {suf} 가 남음"
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_kci(
    corpus: Path,
    *,
    wal: bytes | None = b"",
    overrides: dict[str, dict[str, Any]] | None = None,
    columns: tuple[str, ...] = COLUMNS,
) -> tuple[str, str]:
    """PDF 6 + sqlite. wal = `<sqlite>-wal` 내용(None 이면 파일 없음 — 실제 자리는 0 B 파일이 있음). 반환 (sqlite 상대경로, sha256)."""
    for r in KCI_ROWS:
        p = corpus / kci_pdf_rel(r)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(kci_pdf_bytes(r))
    rows = kci_db_rows(overrides=overrides)
    if columns != COLUMNS:
        idx = [COLUMNS.index(c) for c in columns]
        rows = [tuple(r[i] for i in idx) for r in rows]
    sha = write_sqlite(corpus / META_REL, rows, columns=columns)
    if wal is not None:
        (corpus / f"{META_REL}-wal").write_bytes(wal)
    return META_REL, sha


# ── 기대 출력(계약 문안 — ingest.md §3·§5·§13.2~§13.5) ──
def _entry(rel: str, source: str, data: bytes) -> dict[str, Any]:
    stub = data.lstrip().lower().startswith(b"<html")
    return {
        "id": f"raw:{rel}",
        "path": rel,
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "format": "pdf",
        "magic": "html" if stub else "pdf",
        "source": source,
        "rights_ref": source,
        "origin": {"dataset": source, "subtype": "record", "path": rel},
        "attached_to": [],
        "triage": {
            "flags": ["format_mismatch", "response_stub"] if stub else [],
            "exclude_reason": "response_stub" if stub else None,
            "dup_group": None,
            "canonical": True,
            "canonical_of": None,
            "convert": not stub,
            "route": "pdf2md",
            "relevance_tier_meta": None,
        },
    }


def expected() -> dict[str, Any]:
    police: dict[str, list[dict[str, Any]]] = {}
    for src, rel, data in POLICE_FILES:
        police.setdefault(src, []).append(_entry(rel, src, data))
    by_sha: dict[str, list[dict[str, Any]]] = {}
    for rows in police.values():
        for e in rows:
            by_sha.setdefault(e["sha256"], []).append(e)
    for sha, rows in by_sha.items():
        if len(rows) >= 2:
            for e in rows:
                e["triage"]["dup_group"] = f"sha256:{sha}"
    kci = []
    for r in KCI_ROWS:
        rel = kci_pdf_rel(r)
        e = _entry(rel, "kci", kci_pdf_bytes(r))
        e["origin"]["record_id"] = record_id(r)
        if r["lang"] is not None:
            e["origin"]["lang"] = r["lang"]
        e["triage"]["convert"] = r["convert"]
        e["triage"]["relevance_tier_meta"] = r["tier"]
        kci.append(e)
    for rows in (*police.values(), kci):
        rows.sort(key=lambda e: e["id"])
    return {
        "police": police,
        "kci": kci,
        "kci_meta_join": {
            "pdf_files": 6,
            "matched": 6,
            "rows_without_file": 1,
            "deleted": 0,
            "lang": {"ko": 1, "en": 1, "ja": 1, "zh": 1},
            "lang_unmapped": {"라틴어": 1},
            "primary_domain_missing": 1,
        },
        "kci_tier_counts": {"A": 2, "B": 1, "C": 2, "X": 1, "c_included_by_domain": 1},
    }


def main() -> int:
    EXPECTED.write_text(
        json.dumps(expected(), ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"썼음 {EXPECTED}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
