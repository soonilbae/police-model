# SPDX-License-Identifier: Apache-2.0
"""판 2.7 시험 — 독립 감사 2인 일치 결함 갈래 C1 검사 넷(rp.hedges · rp.legal_terms · rp.structure_added · rp.broken_chars, 검사기 fc-7)과 판정 점검 목록 열세 항목.

글은 모두 꾸민 것(실제 법령·기출 아님). 음성 대조: 원문 그대로는 통과 · 한 곳만 망가뜨리면 그 검사만 탈락 · 문턱 안쪽 변화(비슷한 말·능동↔피동·고쳐 쓴 제목)는 통과."""

from __future__ import annotations

import types
import typing

import pytest
import rephrase_testlib as T
from pmodel_rephrase import checks as CK
from pmodel_rephrase import gencore as G
from pmodel_rephrase import params as P
from pmodel_rephrase import rpchk as RPC
from pmodel_rephrase import units as U
from pmodel_rephrase._vendor.pmodel_gen import factcheck as FC

# ───────────────────────────── rp.hedges ─────────────────────────────

HSRC = (
    "이 수법은 다소 지능적이며 아주 드물게 쓰인다. 범행은 대체로 야간에 이루어진 것으로 알려진다. "
    "피해자 일부는 신고를 포기하는 경우가 많다. 증거는 거의 남지 않는다. 담당자는 증거를 보존할 수 있다."
)


def test_hedges_identity_and_synonym_classes_pass():
    assert FC.check_hedges(HSRC, HSRC).status == "pass"
    syn = (
        "이 수법은 어느 정도 지능적이며 매우 드물게 쓰인다. 범행은 대개 야간에 이루어진 것으로 알려진다. "
        "피해자 일부는 신고를 포기하는 경우가 많다. 증거는 거의 남지 않는다. 담당자는 증거를 보존할 수 있다."
    )
    assert FC.check_hedges(HSRC, syn).status == "pass", (
        "다소≈어느 정도 · 아주≈매우 · 대체로≈대개 는 같은 갈래"
    )
    assert FC.check_hedges("범행 사실을 확인한다.", "범행 사실을 확인한다.").status == "skip"


@pytest.mark.parametrize(
    ("old", "new", "label"),
    [
        ("다소 지능적이며", "지능적이며", "다소"),
        ("아주 드물게", "드물게", "아주"),
        ("대체로 야간에", "야간에", "대체로"),
        ("이루어진 것으로 알려진다", "이루어졌다", "알려진다"),
        ("피해자 일부는", "피해자는", "일부"),
        ("포기하는 경우가 많다", "포기한다", "경우가 많다"),
        ("증거는 거의 남지", "증거는 남지", "거의"),
    ],
)
def test_hedges_dropping_any_hedge_class_fails_and_names_it(old, new, label):
    out = HSRC.replace(old, new)
    assert out != HSRC
    r = FC.check_hedges(HSRC, out)
    assert r.failed and r.detail, label
    lines = FC.explain_failure("rp.hedges", HSRC, out)
    assert lines and "단정" in lines[0]


def test_hedges_modality_can_halves_and_new_epistemic_hedges_fail():
    src = "신고할 수 있다. 취소할 수 있다. 연기할 수 있다. 철회할 수 있다."
    assert (
        FC.check_hedges(src, "신고할 수 있다. 취소할 수 있다. 연기한다. 철회한다.").status == "pass"
    ), "절반 이상 남으면 통과(허용은 rp.modality 도 봄)"
    assert FC.check_hedges(src, "신고할 수 있다. 취소한다. 연기한다. 철회한다.").failed
    assert FC.check_hedges(
        "신고하여야 한다.", "신고하여야 한다. 이는 위법한 것으로 보인다."
    ).failed, "원문에 없던 「것으로 보인다」 가 생김 = 단정이 조심스럽게 바뀜"
    assert FC.check_hedges("신고하여야 한다.", "신고하여야 한다. 위반할 가능성이 있다.").failed
    assert not FC.check_hedges("신고하여야 한다.", "신고하여야 한다. 상당히 중요하다.").failed, (
        "정도어를 새로 붙인 것은 이 검사 밖(원문에 있던 갈래가 줄었는지만 봄)"
    )


def test_hedges_word_boundary_and_legal_ilbu_are_not_hedges():
    assert FC.hedge_counts("송달일부터 30일 이내에 청구한다.")["part"] == 0
    assert FC.hedge_counts("시행규칙 일부를 다음과 같이 개정한다.")["part"] == 0
    assert FC.hedge_counts("주민 일부가 이사했다.")["part"] == 1
    assert (
        FC.check_hedges(
            "송달일부터 30일 이내에 청구한다.", "송달한 날부터 30일 이내에 청구한다."
        ).status
        == "skip"
    )
    assert FC.hedge_counts("그것으로 보아 알 수 있다.")["epi"] == 0, "「것으로 보아」 는 근거 표지"


# ───────────────────────────── rp.legal_terms ─────────────────────────────

LSRC = (
    '제2조 중 "지방청"을 "시ㆍ도청"으로 한다. 제5조를 다음과 같이 한다. 구 규칙은 이를 폐지한다. '
    "이 규칙은 공포한 날부터 시행한다. 제7조의 규정은 이 경우에 준용한다."
)


def test_legal_terms_amendment_verbs_must_stay_in_legal_strata():
    assert FC.check_legal_terms(LSRC, LSRC, legal=True).status == "pass"
    for old, new in (
        ('"시ㆍ도청"으로 한다', '"시ㆍ도청"으로 변경한다'),
        ("다음과 같이 한다", "다음과 같이 바꾼다"),
        ("이를 폐지한다", "이로 대체한다"),
        ("공포한 날부터 시행한다", "공포한 날부터 효력을 발휘한다"),
        ("이 경우에 준용한다", "이 경우에 따른다"),
    ):
        r = FC.check_legal_terms(LSRC, LSRC.replace(old, new), legal=True)
        assert r.failed, new
    assert (
        FC.check_legal_terms(
            LSRC, LSRC.replace("이를 폐지한다", "이는 폐지된다"), legal=True
        ).status
        == "pass"
    ), "능동↔피동은 같은 어간"
    assert (
        FC.check_legal_terms(
            LSRC, LSRC.replace("공포한 날부터 시행한다", "공포한 날부터 시행된다"), legal=True
        ).status
        == "pass"
    )


def test_legal_terms_non_legal_strata_only_look_at_statutory_sentences():
    prose = "정부는 새 정책을 시행하고 있다. 제5조에 따라 이 제도를 시행한다."
    out = "정부는 새 정책을 실시하고 있다. 제5조에 따라 이 제도를 시행한다."
    assert FC.check_legal_terms(prose, out, legal=False).status == "pass", (
        "일반 문장의 「시행」 바꿈은 허용"
    )
    r = FC.check_legal_terms(
        prose, out.replace("이 제도를 시행한다", "이 제도를 가동한다"), legal=False
    )
    assert r.failed, "조문 번호가 든 문장의 시행은 법령 문장 — 바꾸면 탈락"


def test_legal_terms_curated_terms_and_defined_terms():
    src = '피의자는 수표를 지급제시하였고 문을 손괴하였으며 재물을 손괴하였다. 이하 "위원회"라 한다. "예방순찰"이란 순찰을 말한다.'
    assert FC.check_legal_terms(src, src, legal=False).status == "pass"
    assert FC.check_legal_terms(
        src, src.replace("지급제시하였고", "제시하였고"), legal=False
    ).failed
    r = FC.check_legal_terms(
        src, src.replace("문을 손괴하였으며", "문을 손상하였으며"), legal=False
    )
    assert r.failed and "손괴" in r.detail, "두 번 나온 용어 중 하나만 바뀌어도 탈락"
    r = FC.check_legal_terms(
        src,
        src.replace('"예방순찰"이란 순찰을 말한다', "순찰을 미리 도는 것을 말한다"),
        legal=False,
    )
    assert r.failed and "예방순찰" in r.detail, "정의한 용어가 사라짐"
    assert (
        FC.check_legal_terms(
            src, src.replace('이하 "위원회"라 한다', "이하 위원회라 한다"), legal=False
        ).status
        == "pass"
    ), "따옴표 모양만 바뀐 것은 허용(용어 이름은 남음)"
    assert (
        FC.check_legal_terms(
            src, src.replace("지급제시하였고", "지급 제시하였고"), legal=False
        ).status
        == "pass"
    ), "띄어쓰기만 바뀜"
    assert FC.check_legal_terms("그냥 글이다.", "그냥 글이다.", legal=False).status == "skip"
    assert FC.explain_failure(
        "rp.legal_terms", src, src.replace("지급제시하였고", "제시하였고"), style="plain_language"
    )


# ───────────────────────────── rp.structure_added ─────────────────────────────

SSRC = "첫째 문단은 사실관계를 설명한다. 둘째 줄이다.\n\n원심은 청구를 기각하였다.\n\n가. 사실 하나\n나. 사실 둘"


def test_structure_added_new_headings_bullets_and_latin_enumerators_fail():
    assert FC.check_structure_added(SSRC, SSRC).status == "pass"
    assert FC.check_structure_added(SSRC, "## 사실관계\n" + SSRC).failed
    assert FC.check_structure_added(SSRC, "사실관계의 정리\n" + SSRC).failed, (
        "마침표 없는 짧은 제목 줄"
    )
    bullets = "- 첫째 문단은 사실관계를 설명한다.\n- 원심은 청구를 기각하였다.\n\n가. 사실 하나\n나. 사실 둘"
    r = FC.check_structure_added(SSRC, bullets)
    assert r.failed and "글머리표" in r.detail
    latin = SSRC.replace("가. 사실 하나", "a. 사실 하나").replace("나. 사실 둘", "b. 사실 둘")
    r = FC.check_structure_added(SSRC, latin)
    assert r.failed and "영문자" in r.detail and "한글 목록" in r.detail, "가. 나. → a. b."
    assert FC.check_structure_added(SSRC, SSRC + "\n1) 새 항목").failed
    assert FC.explain_failure("rp.structure_added", SSRC, "## 사실관계\n" + SSRC)


def test_structure_added_tolerates_reworded_headings_marker_text_and_tables():
    src = "### 범인이 휴대전화를 이용하여 피해자 집에 전화하는 경우\n\n- 통화를 녹음한다\n- 위치를 확인한다"
    out = "### 범인이 휴대전화를 이용해 피해자 집에 전화하는 경우\n\n- 통화를 녹음한다.\n- 위치를 확인한다."
    assert FC.check_structure_added(src, out).status == "pass", (
        "고쳐 쓴 같은 제목 · 원문에도 있던 글머리표"
    )
    assert FC.check_structure_added(src, out + "\n\n- 새 항목").status == "pass", (
        "원문에 글머리표가 있으면 개수 증감은 판정 안 함"
    )
    table = "| 구분 | 값 |\n| --- | --- |\n| A | 1 |"
    assert FC.check_structure_added(table, table.replace("A", "에이")).status == "pass"
    src2 = "① 사법경찰관은 다음 각 호의 어느 하나에 해당하면 보고한다. 1. 체포한 때 2. 긴급체포를 한 때"
    out2 = "① 사법경찰관은 다음 각 호의 어느 하나에 해당하면 보고한다.\n1. 체포한 때\n2. 긴급체포를 진행한 경우"
    assert FC.check_structure_added(src2, out2).status == "pass", (
        "한 줄 안의 열거를 줄바꿈으로 푼 것은 제목이 아님"
    )
    src3 = "### 1) 법적 성격\n내용"
    assert FC.check_structure_added(src3, "1) 법적 성격\n내용").status == "pass", (
        "제목 표지만 떨어진 번호 줄"
    )


def test_structure_added_is_skipped_for_structured_summary_style_only():
    r = {
        x.check: x
        for x in FC.run_checks(
            SSRC, "## 정리\n- " + SSRC, legal_quoted=False, style="structured_summary"
        )
    }
    assert r["rp.structure_added"].status == "skip"
    r = {
        x.check: x
        for x in FC.run_checks(
            SSRC, "## 정리\n- " + SSRC, legal_quoted=False, style="plain_language"
        )
    }
    assert r["rp.structure_added"].failed


# ───────────────────────────── rp.broken_chars ─────────────────────────────


def test_broken_chars_rare_syllables_and_odd_characters():
    src = "경찰관은 듣기 싫은 말을 해서는 아니 된다."
    assert FC.check_broken_chars(src, src).status == "pass"
    r = FC.check_broken_chars(src, src.replace("싫은", "싞은"))
    assert r.failed and "싞" in r.detail
    assert (
        FC.check_broken_chars(src.replace("싫은", "싞은"), src.replace("싫은", "싞은")).status
        == "pass"
    ), "원문에 있던 글자는 옮긴 것(원문의 오타는 원문 몫)"
    assert FC.check_broken_chars(src, src + " �").failed, "대체 문자"
    assert FC.check_broken_chars(src, src + " ㅋㅋ").failed, "낱자모"
    assert FC.check_broken_chars(src, src + " 가​나").failed, "폭 없는 문자"
    assert FC.check_broken_chars(src, src + " 갖췄다 마쳤다").status == "pass", (
        "흔한 음절(췄 등)은 통과"
    )
    assert FC.check_broken_chars(src, src + " 위원ㆍ간사").status == "pass", (
        "가운뎃점 아래아(U+318D)는 글자"
    )
    assert FC.explain_failure("rp.broken_chars", src, src.replace("싫은", "싞은"))


def test_broken_chars_common_syllable_table_is_sane():
    assert 1500 < len(FC._COMMON_SYLLABLES) < 2400 and len(set(FC._COMMON_SYLLABLES)) == len(
        FC._COMMON_SYLLABLES
    )
    assert all(0xAC00 <= ord(c) <= 0xD7A3 for c in FC._COMMON_SYLLABLES)
    assert list(FC._COMMON_SYLLABLES) == sorted(FC._COMMON_SYLLABLES)
    for c in "가나다경찰법원조항수사처분취췄":
        assert c in FC._COMMON_SET, c
    assert "싞" not in FC._COMMON_SET and "뷁" not in FC._COMMON_SET


# ───────────────────────────── 배선 ─────────────────────────────


def test_run_checks_wires_the_four_new_checks_in_order_and_labels():
    ids = [r.check for r in FC.run_checks(HSRC, HSRC, legal_quoted=False)]
    assert ids == list(FC.CHECK_IDS) and ids[-5:] == [
        "rp.hedges",
        "rp.legal_terms",
        "rp.structure_added",
        "rp.broken_chars",
        "rp.structured_keep",
    ]
    assert all(FC.CHECK_LABEL[i] for i in ids[-5:])
    assert set(ids[-5:]) <= set(RPC.C1_IDS)
    assert {"rp.structure_added", "rp.broken_chars", "rp.structured_keep"} <= set(RPC.ALWAYS_ON)
    assert "rp.hedges" not in RPC.ALWAYS_ON and RPC.CHECK_SHORT["hedges"] == "rp.hedges"
    assert RPC.CHECK_SHORT["legal_terms"] == "rp.legal_terms"
    p_def = P.RephraseParams.model_construct(fact_checks=["numbers"], boundary_terms=["이상"])
    on = CK._enabled(p_def)
    assert "rp.hedges" not in on and "rp.legal_terms" not in on
    assert {"rp.structure_added", "rp.broken_chars"} <= on, "항상 켬"
    p_on = P.RephraseParams.model_construct(
        fact_checks=["numbers", "hedges", "legal_terms"], boundary_terms=["이상"]
    )
    assert {"rp.hedges", "rp.legal_terms"} <= CK._enabled(p_on)
    assert {"hedges", "legal_terms"} <= set(P.FACT_CHECKS)
    lit = typing.get_args(
        typing.get_args(P.RephraseParams.model_fields["fact_checks"].annotation)[0]
    )
    assert set(lit) == set(P.FACT_CHECKS), "Literal 과 FACT_CHECKS 가 같은 목록"


def test_checks_digest_changes_with_the_new_tables(monkeypatch):
    a = FC.checks_digest()
    monkeypatch.setattr(FC, "LEGAL_TERMS", (*FC.LEGAL_TERMS, ("가나", "가나")))
    assert FC.checks_digest() != a
    monkeypatch.undo()
    monkeypatch.setattr(FC, "HEDGE_CLASSES", FC.HEDGE_CLASSES[:-1])
    assert FC.checks_digest() != a
    monkeypatch.undo()
    monkeypatch.setattr(FC, "_COMMON_SYLLABLES", FC._COMMON_SYLLABLES + "싞")
    assert FC.checks_digest() != a


# ───────────────────────────── 판정 점검 목록 열세 항목 ─────────────────────────────


def test_judge_checklist_v2_adds_three_items_and_keeps_v1():
    v1, v2 = T.RJ_CHECKLIST_V1, T.RJ_CHECKLIST_V2
    assert len(v1) == 10 and len(v2) == 13 and set(v1) < set(v2)
    assert set(v2) - set(v1) == {"hedges_kept", "legal_terms_kept", "no_added_structure"}
    # 판 2.13 — 공용 V2(열세 항목)는 그대로(qagen 사본), 다르게쓰기 판정은 rephrase 전용 V3(일곱 항목)
    assert U.JUDGE_SCHEMA["properties"]["checklist"]["items"]["properties"]["item"]["enum"] == list(
        U.RJ_CHECKLIST_V3
    )
    assert U.PROMPT_JUDGE_ID == "rj-9" and "일곱 항목" in U.prompt_template(
        "rj-9"
    )  # 판 2.14: rj-8 → rj-9(문장 맞대기)


def test_judge_skill_v10_names_all_seven_items_with_invented_examples():
    sk = G.load_skill(U.SKILLS_DIR, "rj-base")
    assert sk.version == 10 and "일곱 항목" in sk.body
    for i in U.RJ_CHECKLIST_V3:
        assert f"`{i}`" in sk.body, i
    for phrase in (
        "다소",
        "것으로 알려져 있다",
        "경우가 많다",
        "「…로 한다」",
        "시행한다",
        "지급제시",
        "손괴",
        "이하",
        "소제목",
        "a. b. c.",
    ):
        assert phrase in sk.body, phrase


def test_check_judge_requires_the_new_items_and_fails_on_each():
    src = "범행은 대체로 야간에 이루어진 것으로 알려진다."
    quote = "범행은 대체로 야간에 이루어진 것으로 알려진다"

    def full(bad=None):
        return [{"item": i, "ok": i != bad} for i in T.RJ_CHECKLIST_V2]

    def judged(cl, verdict="pass"):
        return {
            "checklist": cl,
            "verdict": verdict,
            "reasons": [] if verdict == "pass" else ["meaning_changed"],
            "quotes": [{"claim": "c", "quote": quote}],
        }

    kw = {"checklist_items": T.RJ_CHECKLIST_V2}
    assert G.check_judge(judged(full()), src, U.RJ_REASONS, **kw).outcome == "pass"
    for new in ("hedges_kept", "legal_terms_kept", "no_added_structure"):
        r = G.check_judge(judged(full(bad=new)), src, U.RJ_REASONS, **kw)
        assert r.outcome == "fail" and r.checklist_override, (
            f"{new}=false 인데 pass 라고 한 판정은 fail 로 내림"
        )
        short = [c for c in full() if c["item"] != new]
        assert G.check_judge(judged(short), src, U.RJ_REASONS, **kw).outcome == "c2.parse", (
            f"{new} 를 건너뛴 목록은 받지 않음(열 항목 옛 목록으로는 통과 못 함)"
        )
    old_ten = [{"item": i, "ok": True} for i in T.RJ_CHECKLIST_V1]
    assert G.check_judge(judged(old_ten), src, U.RJ_REASONS, **kw).outcome == "c2.parse"


def test_run_fact_checks_records_off_checks_as_notes_and_always_on_checks_fail():
    """config 에서 hedges 를 끄면 지적은 「기록만」 으로 남고(재시도 안 함), structure_added 는 항상 켜져 탈락."""
    out = HSRC.replace("다소 ", "")
    unit = types.SimpleNamespace(text=HSRC, legal=False, audience="officer", style="plain_language")

    def env(fact_checks):
        p = types.SimpleNamespace(fact_checks=fact_checks, boundary_terms=None, speech_levels=None)
        return types.SimpleNamespace(
            p=p,
            law_names={},
            enabled_checks=lambda: {RPC.CHECK_SHORT[k] for k in fact_checks} | set(RPC.ALWAYS_ON),
        )

    res = {r.check: r for r in RPC.run_fact_checks(env(["numbers"]), unit, out)}
    assert res["rp.hedges"].status == "skip" and res["rp.hedges"].detail.startswith("기록만")
    res = {r.check: r for r in RPC.run_fact_checks(env(["numbers", "hedges"]), unit, out)}
    assert res["rp.hedges"].failed
    res = {
        r.check: r for r in RPC.run_fact_checks(env(["numbers"]), unit, "## 사건의 개요\n" + HSRC)
    }
    assert res["rp.structure_added"].failed and not res["rp.hedges"].failed
    res = {r.check: r for r in RPC.run_fact_checks(env(["numbers"]), unit, HSRC)}
    assert all(not r.failed for r in res.values()), "원문 그대로는 모든 검사를 통과(음성 대조)"
