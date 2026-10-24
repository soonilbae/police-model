# SPDX-License-Identifier: Apache-2.0
"""spine 도메인 어휘 탐지기(static.domain_vocab_hits) 자체의 시험 — 감사 M3(2026-10-16) 재발 방지.

예전 목록(판례|죄명|polqa|치안|법령|경찰)은 types.toml 의 「행정규칙·별표·부칙·조문」을 놓쳤다. 여기서는
(1) 분야 어휘를 일부러 넣은 임시 파일이 잡히는지(음성 대조), (2) spine 이 정당하게 쓰는 일반어·분야 중립 타입 이름이
잡히지 않는지, (3) 실제 spine 사본에 한 줄을 넣으면 정확히 그 줄만 잡히는지를 본다.
"""

from __future__ import annotations

import shutil

import pytest
from pmodel_testing import repo, static

ROOT = repo.find_root(__import__("pathlib").Path(__file__))
SPINE_SRC = ROOT / "packages/pmodel-core/src"

# 감사 M3 가 지적한 말 + 원천 필드명 + 경찰·판례 분야 말(한국어)
KO_TERMS = [
    "행정규칙",
    "별표",
    "부칙",
    "조문",
    "현행여부",
    "판례정보일련번호",
    "법령일련번호",
    "행정규칙일련번호",
    "시행일자",
    "공포일자",
    "소관부처",
    "판례",
    "판결",
    "사건번호",
    "사건종류코드",
    "법원",
    "죄명",
    "피고인",
    "경찰",
    "치안",
    "범죄",
    "법률",
    "조례",
    "훈령",
    "예규",
    "법제처",
]
# 영문 식별자 꼴(snake·camel·점·대문자)
EN_IDENTS = [
    "law_id",
    "LawText",
    "precedent",
    "PRECEDENT_SERIAL",
    "admrul",
    "admrul.toml",
    "annex_rows",
    "addenda",
    "addendumNo",
    "article_no",
    "ArticleTitle",
    "police",
    "POLQA",
    "court_name",
    "verdict",
    "statute",
    "criminal_code",
    "case_id",
    "caseNo",
    "case_type",
    "court_case",
    "crime_case",
]
# spine 이 정당하게 쓰는 일반어·분야 중립 이름 — 잡히면 거짓 양성
NEUTRAL = [
    "document",
    "documents",
    "record",
    "source",
    "sources",
    "rights",
    "rights_ref",
    "qa_jsonl",
    "text_jsonl",
    "clean_text_jsonl",
    "raw_files",
    "precheck",
    "postcheck",
    "lowercase",
    "casefold",
    "snake_case",
    "use_case",
    "test case",
    "edge_case",
    "in any case",
    "precision",
    "flaw",
    "lawn",
    "articulate",
    "LLM judge",
    "suspect",
    "항목",
    "목록",
    "호출",
    "일련번호",
    "참고 시",
    "검사",
    "조항",
    "연혁",
    "공포",
    "별도",
    "부분",
    "조건",
    "사건(event)",
    "Unless required by applicable law or agreed to in writing",
]


def test_spine_baseline_zero():
    """현재 spine(pmodel_core/**/*.py + spec/types.toml)에서 어휘 0 — 아래 음성 대조의 기준선."""
    hits = static.domain_vocab_hits(SPINE_SRC)
    assert hits == [], "\n".join(hits)


@pytest.mark.parametrize("term", KO_TERMS)
def test_neg_korean_term_caught(tmp_path, term):
    (tmp_path / "spec").mkdir()
    (tmp_path / "spec/types.toml").write_text(
        f'requires = ["x"]  # {term} 기준\n', encoding="utf-8"
    )
    hits = static.domain_vocab_hits(tmp_path)
    assert len(hits) >= 1 and all("types.toml:1:" in h for h in hits), hits


@pytest.mark.parametrize("ident", EN_IDENTS)
def test_neg_english_identifier_caught(tmp_path, ident):
    (tmp_path / "m.py").write_text(f"x = 1\ny = {ident!r}\n", encoding="utf-8")
    hits = static.domain_vocab_hits(tmp_path)
    assert len(hits) == 1 and "m.py:2:" in hits[0], hits


@pytest.mark.parametrize("word", NEUTRAL)
def test_neutral_word_not_flagged(word):
    assert static.domain_terms(f"# {word}") == [], word
    assert static.domain_terms(f"name = {word!r}") == [], word


def test_korean_field_name_as_toml_key_caught(tmp_path):
    """원천 필드명(한국어 키)이 선언에 새는 꼴 — 줄과 말을 함께 보고한다."""
    (tmp_path / "t.toml").write_text(
        '[types.x]\nid_fields = ["판례정보일련번호"]\n', encoding="utf-8"
    )
    hits = static.domain_vocab_hits(tmp_path)
    assert len(hits) == 1 and "t.toml:2:" in hits[0] and "'판례'" in hits[0], hits


def test_neg_injected_line_in_spine_copy(tmp_path):
    """실제 spine 사본의 types.toml 과 .py 에 한 줄씩 넣으면 정확히 그 두 줄만 잡힌다(기준선 0 + 2)."""
    dst = tmp_path / "src"
    shutil.copytree(SPINE_SRC, dst, ignore=shutil.ignore_patterns("__pycache__"))
    types = dst / "pmodel_core/spec/types.toml"
    n_types = len(types.read_text(encoding="utf-8").splitlines()) + 1
    with types.open("a", encoding="utf-8") as fh:
        fh.write("# 부칙·별표는 조문 뒤에 둔다\n")
    py = next(p for p in sorted((dst / "pmodel_core").glob("*.py")) if p.name != "__init__.py")
    n_py = len(py.read_text(encoding="utf-8").splitlines()) + 1
    with py.open("a", encoding="utf-8") as fh:
        fh.write("ADMRUL_KIND = 'annex'\n")
    hits = static.domain_vocab_hits(dst)
    print("\n".join(hits))  # noqa: T201 — 음성 대조 출력 증거
    lines = {h.split(": ", 1)[0].rsplit("/", 1)[-1] for h in hits}
    assert lines == {f"types.toml:{n_types}", f"{py.name}:{n_py}"}, hits
