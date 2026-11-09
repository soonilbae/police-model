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


# ── 사유 값 목록 예외(D2-0307)의 범위 — 예외는 좁고, 그 밖은 여전히 잡혀야 한다 ──────────────────────────────

_ENUM_TOML = (
    "[types.alpha]\n"
    "# 설명: annex_form 은 사유 값\n"
    "[types.alpha.enums]\n"
    'exclude_reason = ["empty_body", "annex_form"]   # 별표 서식 제외 — 값을 풀어 쓴 주석\n'
    'reason = ["duty_precedent"]\n'
    'kind = ["doc", "item"]\n'
)


def _spec_dir(tmp_path, text):
    d = tmp_path / "src/pmodel_core/spec"
    d.mkdir(parents=True)
    (d / "types.toml").write_text(text, encoding="utf-8")
    return tmp_path / "src"


def test_reason_list_exempt_positive(tmp_path):
    """사유 값 목록 자리(값·풀이 주석)와 같은 타입 주석의 값 이름은 통과한다."""
    assert static.domain_vocab_hits(_spec_dir(tmp_path, _ENUM_TOML)) == []


@pytest.mark.parametrize(
    ("label", "extra"),
    [
        # 같은 어휘가 다른 키(사유 목록이 아닌 열거·일반 키)에 들어감
        ("other_enum_key", 'kind2 = ["doc", "annex_form"]\n'),  # 기준 enums 표의 뒤에 이어 붙음
        ("plain_key", '[types.alpha.extra]\nnote = "duty_precedent"\n'),
        ("plain_list_key", '[types.beta]\nfields = ["duty_precedent"]\n'),
        # 사유 키 이름이어도 enums 표 밖이면 예외 아님
        ("reason_outside_enums", '[types.beta]\nreason = ["duty_precedent"]\n'),
        # 사유 값 이름이어도 다른 타입의 주석이면 예외 아님(E2 는 같은 타입만)
        ("comment_in_other_type", "[types.beta]\n# duty_precedent 와 같은 말\n"),
        # 값 이름이 아닌 분야 어휘는 같은 타입 주석이라도 잡힘
        ("other_vocab_in_comment", "[types.alpha.extra]\n# 별표 서식\n"),
        ("other_vocab_in_enum_comment", "# 부칙 설명\n"),
    ],
)
def test_neg_reason_exemption_is_narrow(tmp_path, label, extra):
    src = _spec_dir(tmp_path, _ENUM_TOML + extra)
    base = len(_ENUM_TOML.splitlines())
    hits = static.domain_vocab_hits(src)
    print("\n".join(hits))  # noqa: T201 — 음성 대조 출력 증거
    assert hits, label
    # 추가한 줄만 잡히고, 기준 줄은 계속 통과
    assert all(int(h.split(": ", 1)[0].rsplit(":", 1)[1]) > base for h in hits), hits


@pytest.mark.parametrize("name", ["other.toml", "x.py", "types.yaml"])
def test_neg_reason_list_outside_spine_types_toml_caught(tmp_path, name):
    """같은 모양의 사유 목록이라도 spec/types.toml 이 아닌 파일이면 예외가 아니다."""
    body = _ENUM_TOML if name.endswith(".toml") else 'REASON = ["duty_precedent"]\n'
    (tmp_path / name).write_text(body, encoding="utf-8")
    assert static.domain_vocab_hits(tmp_path), name


def test_neg_real_spine_copy_reason_words_elsewhere_caught(tmp_path):
    """실제 spine 사본: 사유 값 어휘를 .py·다른 키·다른 타입 주석에 넣으면 정확히 그 줄들만 잡힌다."""
    dst = tmp_path / "src"
    shutil.copytree(SPINE_SRC, dst, ignore=shutil.ignore_patterns("__pycache__"))
    types = dst / "pmodel_core/spec/types.toml"
    n = len(types.read_text(encoding="utf-8").splitlines())
    with types.open("a", encoding="utf-8") as fh:
        fh.write('[types.zz_probe]\n# annex_form\nnote = "duty_precedent"\n')
    py = next(p for p in sorted((dst / "pmodel_core").glob("*.py")) if p.name != "__init__.py")
    n_py = len(py.read_text(encoding="utf-8").splitlines()) + 1
    with py.open("a", encoding="utf-8") as fh:
        fh.write("REASON = 'duty_precedent'\n")
    hits = static.domain_vocab_hits(dst)
    print("\n".join(hits))  # noqa: T201
    lines = {h.split(": ", 1)[0].rsplit("/", 1)[-1] for h in hits}
    assert lines == {f"types.toml:{n + 2}", f"types.toml:{n + 3}", f"{py.name}:{n_py}"}, hits


# ── 판정 기록 타입 이름: 예외 없이 개명(감사 S2, D2-0398 — D2-0143 선례) ──────────────────────────────────────────


def test_judgement_record_type_is_renamed_no_exemption():
    """새 이름 outcome_record 는 분야 낱말이 아니고, 옛 이름 verdict_record 는 예외 없이 그대로 잡힌다."""
    assert static.domain_terms("[types.outcome_record]") == []
    assert not hasattr(static, "_NEUTRAL_IDENT")
    for line in ("[types.verdict_record]", "# verdict", "x = 'verdict_records'"):
        assert static.domain_terms(line), line


def test_neg_old_record_type_name_in_spine_copy_is_caught(tmp_path):
    """실제 spine 사본에 옛 이름을 되살리면(types.toml 한 줄) 정확히 그 줄이 잡힌다 — 예외를 다시 넣지 않았다는 증거."""
    dst = tmp_path / "src"
    shutil.copytree(SPINE_SRC, dst, ignore=shutil.ignore_patterns("__pycache__"))
    types = dst / "pmodel_core/spec/types.toml"
    n = len(types.read_text(encoding="utf-8").splitlines())
    with types.open("a", encoding="utf-8") as fh:
        fh.write("[types.verdict_record]\n")
    hits = static.domain_vocab_hits(dst)
    assert len(hits) == 1 and f"types.toml:{n + 1}:" in hits[0], hits
