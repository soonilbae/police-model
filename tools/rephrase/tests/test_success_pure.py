# SPDX-License-Identifier: Apache-2.0
"""판 2.3 다르게쓰기 성공률 최적화(fc-5) 순수 시험 — 검사 오탐 고침 · 문체별 길이 · 쉬운 말 설명 · 보존 목록 · skill 예시.
외부 의존 없음(메인 .venv 에서도 돈다). 음성 대조는 「고친 규칙을 옛 꼴로 되돌린 대역」이 같은 입력에서 오탐을 내는지로 보인다."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from pmodel_rephrase._vendor.pmodel_gen import factcheck as FC

SKILLS = Path(__file__).resolve().parents[1] / "pack" / "skills"


def mod(src: str, out: str):
    return FC.check_modality(src, out)


# ───────────────────────────── 1a 금지 표지 ─────────────────────────────


def test_prohibition_does_not_match_topic_markers():
    assert FC.modality_classes("이 경우에 대해서는 따로 정한다.") == set()
    assert FC.modality_classes("미성년자에 한해서는 예외로 한다.") == set()
    assert FC.modality_classes("신청에 관하여서는 따른다.") == set()
    assert FC.modality_classes("영장 없이 체포하여서는 아니 된다.") == {"prohibition"}
    assert FC.modality_classes("영장 없이 체포해서는 안 된다.") == {"prohibition"}
    assert FC.modality_classes("영장 없이 체포해서는 결코 곤란하다.") == {"prohibition"}
    assert FC.modality_classes("영장 없이 체포를 금지한다.") == {"prohibition"}
    # 주제 표지 문장이 다른 꼴로 바뀌어도 변화가 아님(옛 규칙은 원문·출력 한쪽만 걸려 탈락)
    assert not mod("이 경우에 대해서는 따로 정한다.", "이 경우는 따로 정한다.").failed
    # 진짜 금지가 사라지면 여전히 탈락
    assert mod("체포하여서는 아니 된다.", "체포할 수 있다.").failed


def test_prohibition_negative_control_old_pattern_flags_topic_marker(monkeypatch):
    old = re.compile(
        r"아니\s*된다|아니\s*되|안\s*된다|안\s*됩|하여서는|해서는|할\s*수\s*없|하지\s*못|금지"
    )
    monkeypatch.setitem(FC._MODALITY, "prohibition", old)
    assert FC.modality_classes("이 경우에 대해서는 따로 정한다.") == {"prohibition"}
    assert mod("이 경우에 대해서는 따로 정한다.", "이 경우는 따로 정한다.").failed


# ───────────────────────────── 1b 간주 ─────────────────────────────


@pytest.mark.parametrize(
    "a,b",
    [
        ("신고한 것으로 본다.", "신고한 것으로 간주한다."),
        ("신고한 것으로 본다.", "신고한 것으로 간주하여 처리한다."),
        ("그 토지는 부속토지로 본다.", "그 토지는 부속토지로 간주한다."),
        ("신고한 것으로 봄.", "신고한 것으로 본다."),
        ("신고한 것으로 간주한다.", "신고한 것으로 본다."),
    ],
)
def test_deeming_forms_are_one_category(a, b):
    assert FC.modality_classes(a) == {"deeming"} == FC.modality_classes(b)
    assert not mod(a, b).failed


def test_deeming_not_matched_for_judging_from_or_opinion():
    # 「~한 것으로 보아」는 근거 표지, 「~로 봄이 상당하다」는 판단 문형 — 간주가 아님
    assert FC.modality_classes("작성된 것으로 보아 위조로 의심된다.") == set()
    assert FC.modality_classes("그렇게 봄이 상당하다.") == set()
    assert mod("신고한 것으로 본다.", "신고한 것으로 정한다.").failed  # 간주가 사라지면 탈락


# ───────────────────────────── 1c 사람 이름 ─────────────────────────────

ORDINARY = (
    "퇴직하는 검사는 말했다",
    "해당 검사가 확인하였다",
    "공무원은 검사를 받아야 한다",
    "본인이 판사에게 제출한다",
    "피고인 본인이 부인하였다",
    "피고인 일부가 다투었다",
    "피고인 측의 주장이다",
    "기소는 검사가 한다",
    "신고 경위를 밝힌다",
    "사건의 경위를 본다",
    "이 경우 검사는 송부받은 서류를 본다",
    "피고인 정당방위를 주장한다",
    "신체 검사를 하고 증거를 수집한다",
    "돈이 오간 경위를 조사한다",
    "피해자 구호나 교통질서를 확인한다",
    "피고인 모든 사실을 인정한다",
)


@pytest.mark.parametrize("text", ORDINARY)
def test_person_names_ignore_ordinary_words(text):
    assert FC.person_names(text) == set(), text


def test_person_names_catch_anchored_names():
    assert FC.person_names("김철수 경위가 왔다") == {"김철수"}
    assert FC.person_names("박영희 씨는 부인했다") == {"박영희"}
    assert FC.person_names("남궁민수 검사가 기소했다") == {"남궁민수"}
    assert FC.person_names("홍길동 변호사를 선임했다") == {"홍길동"}
    assert FC.person_names("피고인 홍길동은 부인했다") == {"홍길동"}
    assert FC.person_names("피해자 이수진을 폭행했다") == {"이수진"}
    assert FC.person_names("피고인 김철수가 말했다") == {"김철수"}
    # 외자 이름(2 음절)은 「씨」 앞에서만
    assert FC.person_names("김철 씨") == {"김철"}
    assert FC.person_names("소유 판사가") == set()


def test_no_new_entities_flags_fabricated_name_but_not_ordinary_words():
    src = "피고인은 퇴직하는 공무원이다. 해당 검사는 본인이 확인하였다."
    out = "피고인은 퇴직하는 공무원이다. 해당 검사는 본인이 확인하였다. 이 경우 검사를 받는다."
    assert not FC.check_no_new_entities(src, out).failed
    assert FC.check_no_new_entities(src, out + " 박민수 경감이 왔다.").failed
    assert FC.check_no_new_entities(src, out + " 피고인 최영호는 부인했다.").failed


def test_person_names_negative_control_without_guards(monkeypatch):
    """이름 글자·일반어·조사 끝 거름을 모두 끈 대역 → 일반어가 이름으로 잡힘(거름이 일을 하고 있다는 증거)."""
    monkeypatch.setattr(FC, "_PERSON_STOP", frozenset())
    monkeypatch.setattr(FC, "_PERSON_BAD_END", ())
    monkeypatch.setattr(FC, "_GIVEN", frozenset(chr(c) for c in range(0xAC00, 0xD7A4)))
    hits = [t for t in ORDINARY if FC.person_names(t)]
    assert len(hits) >= 4, hits


# ───────────────────────────── 2 문체별 길이 ─────────────────────────────


def test_length_ratio_per_style():
    src = "가" * 1000
    ok = "나" * 400
    assert FC.check_length_ratio(src, ok, "structured_summary").status == "pass"
    assert FC.check_length_ratio(src, ok, "explanatory").failed
    assert FC.check_length_ratio(src, ok).failed  # 문체 모름 = 기본 0.5
    assert FC.check_length_ratio(src, "나" * 340, "structured_summary").failed  # 0.34 < 0.35
    assert FC.check_length_ratio(src, "나" * 350, "structured_summary").status == "pass"
    assert FC.check_length_ratio(
        src, "나" * 2001, "structured_summary"
    ).failed  # 상한 2.0 은 그대로
    assert FC.length_range("plain_language") == (0.5, 2.0)
    assert FC.length_range("structured_summary") == (0.35, 2.0)
    res = FC.run_checks(src, ok, legal_quoted=False, style="structured_summary")
    assert next(r for r in res if r.check == "rp.length_ratio").status == "pass"
    res = FC.run_checks(src, ok, legal_quoted=False, style="explanatory")
    assert next(r for r in res if r.check == "rp.length_ratio").failed


def test_checks_digest_records_length_table(monkeypatch):
    a = FC.checks_digest()
    monkeypatch.setattr(FC, "LENGTH_RATIO_BY_STYLE", {"structured_summary": (0.3, 2.0)})
    assert FC.checks_digest() != a
    monkeypatch.setattr(FC, "LENGTH_RATIO_BY_STYLE", {})
    assert FC.checks_digest() != a


# ───────────────────────────── 3 표 몫 ─────────────────────────────


def test_table_share():
    table = "| 구분 | 값 |\n| --- | --- |\n| 가 | 3년 |"
    assert FC.table_share("") == 0.0
    assert FC.table_share("표가 없는 글이다.") == 0.0
    assert FC.table_share(table) == 1.0
    half = "가" * 20 + "\n" + "|" + "나" * 19  # 21자(줄바꿈 포함)와 20자 → 표 몫 20/41
    assert 0.48 < FC.table_share(half) < 0.5
    assert FC.table_share("  | 들여쓴 표 줄 |\n본문 글자") > 0.5


# ───────────────────────────── 4 쉬운 말 설명 ─────────────────────────────

SRC = (
    "제5조(보관) ① 시설의 장은 물품을 접수한 날부터 30일 이내에 목록을 작성하여야 한다. "
    "다만, 천재지변이 있는 경우에는 그러하지 아니하다. ② 보관 기간은 3개월을 초과할 수 없다."
)


def explain(check, out, **kw):
    return FC.explain_failure(check, SRC, out, **kw)


def test_explain_numbers_has_location_and_value():
    out = SRC.replace("30일", "20일")
    lines = explain("rp.numbers", out)
    joined = "\n".join(lines)
    assert "30일" in joined and "원문의 '" in joined and "초안에 없습니다" in joined
    assert "20일" in joined and "원문에 없는 값" in joined
    # 앞뒤 12자 안팎의 이웃 글이 들어 있다
    assert "목록을 작성" in joined or "접수한 날부터" in joined
    assert "rp.numbers" not in joined


def test_explain_numbers_table_hint_and_bound():
    rows = "\n".join(f"| 항목{i} | {1000 + i}원 |" for i in range(12))
    src = "표는 다음과 같다.\n" + rows
    out = "표는 다음과 같다. 항목들은 모두 다르다."
    lines = FC.explain_failure("rp.numbers", src, out)
    assert any("표" in x and "그대로" in x for x in lines)
    assert any("더 있습니다" in x for x in lines)
    failed = [{"check": "rp.numbers", "detail": "x"}]
    fl = FC.format_failures(failed, src, out)
    assert len(fl) <= 9 and sum(len(x) for x in fl) <= 1500 + 100
    assert fl[0].startswith("[숫자]")


def test_explain_modality_boundary_proviso_entities():
    m = explain("rp.modality", SRC.replace("작성하여야 한다", "작성할 수 있다"))
    assert any("의무" in x and "사라졌" in x and "작성하여야" in x for x in m)
    assert any("허용" in x and "생겼" in x for x in m)
    b = explain("rp.boundary_pairs", SRC.replace("30일 이내", "30일"))
    assert b and "30일 이내" in b[0] and "짝" in b[0]
    p = explain("rp.proviso", SRC.replace("다만, 천재지변이 있는 경우에는 그러하지 아니하다.", ""))
    assert p and "단서" in p[0] and "다만" in p[0]
    e = explain("rp.no_new_entities", SRC + " 제9조에 따라 김철수 경위가 형사소송법을 적용한다.")
    j = "\n".join(e)
    assert "제9조" in j and "김철수" in j and "형사소송법" in j


def test_explain_law_verbatim_points_to_closest_sentence():
    out = "제5조는 「시설의 장은 물품을 접수한 날부터 31일 이내에 목록을 작성하여야 한다」라고 정한다."
    lines = explain("rp.law_verbatim", out)
    assert "글자가 다릅니다" in lines[0] and "가장 가까운 원문 문장" in lines[0]
    assert "30일 이내에 목록을 작성하여야 한다" in lines[0]
    none = explain("rp.law_verbatim", "인용이 없다.")
    assert "하나도 없습니다" in none[0]


def test_explain_length_has_ratio_and_target_range():
    out = "가" * (len(SRC) // 5)
    line = explain("rp.length_ratio", out)[0]
    assert "0.19배" in line and "0.5~2.0배" in line and "자)" in line
    s = explain("rp.length_ratio", out, style="structured_summary")[0]
    assert "0.35~2.0배" in s


def test_explain_fluency_mixed_level_and_repeat():
    out = (
        "물품을 접수하면 목록을 만든다. 보관 기간은 3개월을 넘지 않는다. 천재지변이면 예외입니다. "
        "그 밖의 경우에는 따릅니다. 이 문장은 한 번만 써야 하는 길이가 긴 문장이다. "
        "이 문장은 한 번만 써야 하는 길이가 긴 문장이다."
    )
    lines = FC.explain_failure("rp.fluency", "원문이다.", out)
    j = "\n".join(lines)
    assert "섞였습니다" in j and "한다체 4" in j and "합니다체 2" in j and "되풀이" in j
    wrong = FC.explain_failure(
        "rp.fluency",
        "원문이다.",
        "목록을 만듭니다. 기간을 정합니다. 신고를 받습니다.",
        speech_level="handa",
    )
    assert "기대 어체" in wrong[0] and "한다체" in wrong[0]


def test_format_failures_is_bounded_and_never_prints_bare_ids():
    src = "".join(f"제{i}조 값 {i}0일 이내. 하여야 한다. " for i in range(1, 30))
    out = "아무 관계없는 글이다. 제99조 1억 원을 낸다."
    failed = [
        {"check": c, "detail": "원래 detail"}
        for c in ("rp.numbers", "rp.boundary_pairs", "rp.modality", "rp.no_new_entities")
    ]
    lines = FC.format_failures(failed, src, out, max_items=8, max_chars=1500)
    assert len(lines) <= 9
    assert sum(len(x) for x in lines) <= 1500 + 200
    assert not any(re.search(r"\brp\.\w+", x) for x in lines)
    # 검사마다 한 줄 이상 — 숫자가 지면을 다 차지하지 않음
    labels = {x.split("]")[0] + "]" for x in lines if x.startswith("[")}
    assert {"[숫자]", "[수치+경계어]", "[의무·허용·금지·간주]"} <= labels
    small = FC.format_failures(failed, src, out, max_items=2, max_chars=300)
    assert len(small) <= 3 and small[-1].startswith("(그 밖에")


def test_explain_covers_every_failing_check_on_replay_like_cases():
    """설명이 비면 안 된다 — 걸린 검사마다 한 줄 이상(없으면 detail 로 떨어지기 전에 잡음)."""
    cases = {
        "rp.numbers": SRC.replace("30일", "20일"),
        "rp.boundary_pairs": SRC.replace("30일 이내", "30일"),
        "rp.modality": SRC.replace("작성하여야 한다", "작성할 수 있다"),
        "rp.proviso": SRC.replace("다만, ", "").replace("그러하지 아니하다", "예외다"),
        "rp.no_new_entities": SRC + " 제9조 참조.",
        "rp.length_ratio": "짧다.",
    }
    for cid, out in cases.items():
        res = {r.check: r for r in FC.run_checks(SRC, out, legal_quoted=False)}
        if res[cid].failed:
            assert FC.explain_failure(cid, SRC, out), cid


# ───────────────────────────── 5 보존 목록 ─────────────────────────────


def test_checklist_has_values_pairs_modality_proviso_articles():
    lines = FC.preservation_checklist(SRC)
    j = "\n".join(lines)
    assert "30일 이내" in j and "수치와 경계어" in j
    assert "3개월" in j
    assert "제5조" in j and "조문 번호" in j
    assert "의무" in j and "금지" in j
    assert "단서" in j
    assert "부정" in j
    assert FC.preservation_checklist(SRC) == lines  # 결정적


def test_checklist_is_bounded_deduped_and_skips_table_values():
    nums = " ".join(f"{i}0일 이내에 신고하고 {i}00원을 낸다." for i in range(1, 25))
    lines = FC.preservation_checklist(nums + " 5일 이내에 7일 이내에")
    shown = sum(
        len(x.split(": ", 1)[1].split(" · ")) for x in lines if x.startswith(("- 수치", "- 값"))
    )
    assert shown <= FC.CHECKLIST_MAX_ITEMS
    assert any("그 밖의 값" in x for x in lines)
    dup = FC.preservation_checklist("3년 이상 징역. 3년 이상 벌금. 3년 이상 구금.")
    assert dup[0].count("3년 이상") == 1
    tab = "본문 3일 이내.\n| 구분 | 값 |\n| --- | --- |\n| 가 | 77만 원 |\n| 나 | 88만 원 |"
    t = "\n".join(FC.preservation_checklist(tab))
    assert "3일 이내" in t and "77" not in t and "88" not in t and "표 줄" in t and "2줄" not in t
    assert "4줄" in t
    assert FC.preservation_checklist("그냥 글이다.") == []


def test_checklist_bare_numbers_show_where_they_are():
    j = "\n".join(FC.preservation_checklist("위반 시 벌점 100 을 부과하고 점수 85 를 뺀다."))
    assert "벌점 100" in j and "점수 85" in j


def test_checklist_negative_control_missing_item_means_check_fails():
    """목록에 있는 항목을 글에서 빼면 같은 값을 결정적 검사도 잡는다(목록과 검사가 같은 자로 잰다는 증거)."""
    j = "\n".join(FC.preservation_checklist(SRC))
    assert "30일 이내" in j
    assert FC.check_boundary_pairs(
        SRC, SRC.replace("30일 이내", "30일"), FC.DEFAULT_BOUNDARY_TERMS
    ).failed
    assert FC.check_numbers(SRC, SRC.replace("30일", "")).failed


# ───────────────────────────── 6 skill 예시 ─────────────────────────────


def _examples(name: str) -> list[tuple[str, str]]:
    body = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
    out = []
    for blk in re.findall(r"```\n(원문: .*?)\n```", body, re.S):
        src, ans = blk.split("\n답: ", 1)
        out.append((src.removeprefix("원문: "), ans))
    return out


@pytest.mark.parametrize(
    "name",
    ["rp-style-explanatory", "rp-style-plain-language", "rp-style-structured-summary"],
)
def test_style_skill_examples_pass_every_c1_check(name):
    ex = _examples(name)
    assert len(ex) == 1, f"{name}: 꾸민 예시가 하나 있어야 함"
    style = name.removeprefix("rp-style-").replace("-", "_")
    src, ans = ex[0]
    res = FC.run_checks(src, ans, legal_quoted=False, style=style, speech_level="handa")
    bad = [(r.check, r.detail) for r in res if r.failed]
    assert not bad, bad
    assert src != ans


def test_example_negative_control_broken_example_fails():
    src, ans = _examples("rp-style-plain-language")[0]
    assert FC.check_boundary_pairs(
        src, ans.replace("1개월 이내", "1개월"), FC.DEFAULT_BOUNDARY_TERMS
    ).failed
    assert FC.check_modality(src, ans.replace("연장할 수 있다", "연장 가능하다")).failed


def test_skills_mention_new_rules_and_versions():
    def meta(name: str) -> tuple[int, str]:
        t = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
        return int(re.search(r"version: (\d+)", t).group(1)), t

    v, t = meta("rp-base")
    assert (
        v >= 4 and "보존 목록" in t and "0.35배" in t and "그곳만 고치고" in t
    )  # 판 2.11: 사실 규칙은 그곳만, 다양성 규칙은 새로 씀
    for n in ("rp-style-explanatory", "rp-style-plain-language", "rp-style-structured-summary"):
        assert meta(n)[0] >= 2
    assert "0.35" in meta("rp-style-structured-summary")[1]
    assert "복사에 가까운 글은 쓸모가 없습니다" not in t
    for n in SKILLS.iterdir():
        if n.name.startswith("rp-src-"):
            assert meta(n.name)[0] >= 2
