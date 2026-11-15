# SPDX-License-Identifier: Apache-2.0
"""판 2.12 다르게쓰기 결함 검사(D2-0467) 시험 — 끊긴 문장(rp.truncation)·붙여 쓴 비문(rp.joined_words)·한정어·권장어 탈락(rp.qualifiers).

두 감사자 독립 감사(audit10, 채택 40개)의 일치 결함 갈래를 꾸민 짧은 글로 재현한다(코퍼스 글은 옮기지 않음). 모든 항목에 음성 대조 —
① 같은 모양의 정상 글은 통과(오탐 없음) ② 옛 검사(factcheck.run_checks, fc-10)는 결함 글을 통과시킴(그래서 새 검사가 필요했음).
오프라인 재생(work/p3-baseline/audit10·7·8)의 결과는 docs/tools/rephrase.md 판 2.12 절에 적는다."""

from __future__ import annotations

import json
import re
from pathlib import Path

import rephrase_testlib as T
from pmodel_rephrase import checks as CK
from pmodel_rephrase import cli
from pmodel_rephrase import gencore as G
from pmodel_rephrase import rpcheck as RC
from pmodel_rephrase import sentcheck as SC
from pmodel_rephrase import units as U
from pmodel_rephrase._vendor.pmodel_gen import factcheck as FC
from pmodel_rephrase.params import RephraseParams
from test_generate import go, postcheck_all, units_of

SKILLS = Path(U.SKILLS_DIR)
OLD_ALL = {
    "rp.numbers", "rp.polarity", "rp.modality", "rp.proviso", "rp.fluency", "rp.conditions",
    "rp.table_rows", "rp.hedges", "rp.legal_terms", "rp.boundary_pairs", "rp.no_new_entities",
    "rp.length_ratio", "rp.law_verbatim", "rp.format_artifacts", "rp.structure_added",
    "rp.broken_chars", "rp.structured_keep",
}  # fmt: skip


def old_fails(src: str, out: str, style: str = "plain_language") -> list[str]:
    """옛 검사(factcheck, fc-10) 전체가 이 글에서 걸리는 검사 id — 비어 있어야 「새 검사가 필요했다」."""
    return [
        r.check
        for r in FC.run_checks(
            src, out, legal_quoted=style == "quoted_explain", only=OLD_ALL, style=style
        )
        if r.failed
    ]


def st(res: list[FC.CheckResult]) -> dict[str, str]:
    return {r.check: r.status for r in res}


# ───────────────────────────── rp.truncation ─────────────────────────────

SRC_TR = (
    "부모의 역할은 10대 후반에까지 지속적으로 영향을 미치는 것을 의미한다.\n\n"
    "넷째, 적응유연성의 관점에서 선행연구와 상반되는 결과가 나타났다."
)


def test_truncation_ellipsis_cut_is_rejected_and_old_checks_miss_it():
    bad = (
        "부모의 역할은 10대 후반에까지 지속적…\n\n"
        "넷째, 적응유연성 관점에서 선행 연구와 상반되는 결과가 나타났다."
    )
    r = SC.check_truncation(SRC_TR, bad)
    assert r.failed and "끊김" in r.detail
    assert old_fails(SRC_TR, bad) == []  # 음성 대조: 옛 코드는 통과시킴
    good = (
        "부모의 역할은 10대 후반에까지 지속적으로 영향을 준다는 뜻이다.\n\n"
        "넷째, 적응유연성 관점에서 선행 연구와 상반되는 결과가 나타났다."
    )
    assert not SC.check_truncation(SRC_TR, good).failed


def test_truncation_ellipsis_already_in_source_is_allowed():
    src = "그는 말했다. 「그렇다면…」\n\n이어서 설명한다. 결론은 다음과 같다."
    out = "그는 「그렇다면…」 이라고 말했다.\n\n이어서 설명한다. 결론은 다음과 같다."
    assert not SC.check_truncation(src, out).failed
    # 줄 끝이 아닌 문장 속 말줄임은 따지지 않음
    assert not SC.check_truncation("하나 둘 셋이다.", "하나… 둘 셋이다.").failed


def test_truncation_dangling_gone_in_2_13_but_ellipsis_cut_still_fails():
    """판 2.13 — 글 끝 끝맺지 못함(U2)·이어지다 만 문단(U3)은 모든 표본에서 발동 0 이라 지움. 줄 끝 「…」(U1)만 남음(음성 대조)."""
    src = "이 조문은 범죄를 수사하는 경찰관이 지켜야 할 절차를 자세히 정한 규정이다."
    bad = "이 조문은 범죄를 수사하는 경찰관이 지켜야 할 절차를 자세히 정하고 있으며"
    assert not SC.check_truncation(src, bad).failed
    src2 = "첫째 문단은 충분히 길게 쓴 글로서 마침표로 끝난다.\n\n둘째 문단도 충분히 길게 쓴 글로서 마침표로 끝난다."
    bad2 = "첫째 문단은 충분히 길게 쓴 글로서 설명하면서 이어지고\n\n둘째 문단도 충분히 길게 쓴 글로서 마침표로 끝난다."
    assert not SC.check_truncation(src2, bad2).failed
    assert SC.check_truncation(src, "이 조문은 범죄를 수사하는 경찰관이 지켜야 할 절차를…").failed


# ───────────────────────────── rp.joined_words ─────────────────────────────


def test_joined_daehan_glue_needs_same_left_word_in_source():
    src = "중한 처벌에 대한기대가 반영된 것으로 보인다. 다른 문장은 정상이다."
    bad = "살인죄가 인정되면 무겁게 처벌한다는 대한기대가 반영된 것으로 보인다."
    r = SC.check_joined_words(src, bad)
    assert r.failed and "대한기대" in r.detail  # 원문에도 「대한기대」 가 있지만 앞낱말이 달라 걸림
    assert old_fails(src, bad) == []
    same_left = "중한 처벌에 대한기대가 반영된 것으로 보인다."
    assert not SC.check_joined_words(
        src, same_left
    ).failed  # 원문의 붙임을 앞낱말까지 그대로 옮긴 것은 허용
    assert not SC.check_joined_words(src, "무거운 처벌에 대한 기대가 반영된 것으로 보인다.").failed


def test_joined_daehan_exceptions_are_not_flagged():
    ok = [
        "대한민국 경찰은 법을 집행한다.",
        "이 법에 의한다.",  # 의하다 활용
        "국민을 위한다는 취지다.",
        "이에 대한다고 보지 않는다.",
        "책무성에 대한 부분은 별도로 본다.",
    ]
    for t in ok:
        assert not SC.check_joined_words("", t).failed, t


def test_joined_ending_josa_double_particle_and_digit_verb():
    assert SC.check_joined_words("", "전표를 확인하려면도 계좌를 봐야 한다.").failed
    assert not SC.check_joined_words("", "전표를 확인하려면 계좌도 봐야 한다.").failed
    assert SC.check_joined_words("", "지휘건을을 보냈다.").failed
    assert not SC.check_joined_words("", "지휘건을 보냈다.").failed
    r = SC.check_joined_words("공조수사 실시2\n\n다음 줄", "공조수사를 실시2한다.")
    assert r.failed and "실시2한다" in r.detail
    assert old_fails("공조수사 실시2", "공조수사를 실시2한다.") == []
    # 숫자 단위는 아님
    assert not SC.check_joined_words("", "3년이 지난 뒤 2명이 신고했고 제2항에 따른다.").failed
    # 원문에 같은 붙임이 있으면 허용
    assert not SC.check_joined_words("확인하려면도 된다", "확인하려면도 된다").failed
    assert SC.check_joined_words("", "책무성의 대한 3대 요소로 나뉜다.").failed
    assert not SC.check_joined_words("", "책무성에 대한 3대 요소로 나뉜다.").failed


# ───────────────────────────── rp.qualifiers ─────────────────────────────


def test_qualifier_advise_dropped_is_rejected_and_synonym_is_allowed():
    src = "경찰관은 사람을 향해 조준할 때에는 가급적 대퇴부 이하를 향한다."
    bad = "경찰관은 사람을 조준할 때 대퇴부 이하를 겨냥해야 한다."
    r = SC.check_qualifiers(src, bad, "plain_language")
    assert r.failed and "권장" in r.detail
    assert not SC.check_qualifiers(
        src, "사람을 조준할 때는 되도록 대퇴부 이하를 향한다.", "plain_language"
    ).failed
    assert not SC.check_qualifiers(
        src, "사람을 조준할 때는 가능한 한 대퇴부 이하를 향한다.", "plain_language"
    ).failed
    # 정상 쓰임은 안 걸림 — 「3명 이상이 되도록 하며」(되도록 = 되게 하다)·「권장교육」(프로그램 이름)
    assert (
        SC.qualifier_counts("외부위원은 3명 이상이 되도록 하며 권장교육을 받는다.")["advise"] == 0
    )


def test_qualifier_urgent_subject_pair_edit_are_record_only_in_2_13():
    """판 2.13 — 급(W2)·대상이 된(W3)·병렬 항목(W6)·편집 표지(W7)는 탈락시키지 않고 기록만(soft). 옛 검사는 여전히 못 잡음."""
    src = "급제동 후 급핸들 조작을 하면 미끄러진다. 급커브에서도 같다."
    bad = "제동한 뒤 핸들을 돌리면 미끄러진다. 커브에서도 같다."
    assert not SC.check_qualifiers(src, bad, "plain_language").failed
    hard, soft, has = SC.qualifier_parts(src, bad, "plain_language")
    assert not hard and has and any("급" in x for x in soft)
    assert old_fails(src, bad) == []
    src2 = "퇴학처분 대상이 된 사람에게는 다시 교육한다."
    hard, soft, _ = SC.qualifier_parts(
        src2, "퇴학 처분을 받은 사람에게는 다시 교육한다.", "plain_language"
    )
    assert not hard and any("대상이 된" in x for x in soft)
    assert not SC.qualifier_parts(
        src2, "퇴학처분의 대상이 된 사람에게는 다시 교육한다.", "plain_language"
    )[1]
    # 병렬 항목
    src3 = "피해차량 주변에 주·정차한 차량은 없었는지 묻는다."
    hard, soft, _ = SC.qualifier_parts(
        src3, "피해차량 주변에 주차된 차량이 없었는지 묻는다.", "plain_language"
    )
    assert not hard and any("주·정차" in x for x in soft)
    assert not SC.qualifier_parts(
        src3, "피해차량 주변에 주차나 정차한 차량이 없었는지 묻는다.", "plain_language"
    )[1]
    assert not SC.qualifier_parts(
        "시설·인사를 보호한다.", "시설과 인물을 보호한다.", "plain_language"
    )[1]
    # 편집 표지 풀이
    src4 = "이 영은 공포한 날부터 시행한다. <단서 생략>\n\n제2조 생략"
    bad4 = "「이 영은 공포한 날부터 시행한다」 <단서 생략> 이 영은 공포일에 시행되며 단서 조항은 생략된다.\n\n제2조 생략"
    hard, soft, _ = SC.qualifier_parts(src4, bad4, "quoted_explain")
    assert not hard and any("편집 표지" in x for x in soft)
    assert old_fails(src4, bad4, "quoted_explain") == []
    s2 = "제5항을 삭제한다. 〈삭제〉 <생략>"
    assert SC.edit_mark_explained(s2, "제5항을 삭제한다. 항이 삭제된다. 〈삭제〉 <생략>") == 0


def test_qualifier_quoted_explain_checks_each_quote_with_nested_quotes():
    """인용 뒤 풀이 대조(W8)는 권장·완곡어만 탈락. 급·대상이 된 은 기록만(판 2.13)."""
    src = "「경찰공무원 교육훈련규정」 제20조에 따라 퇴학처분 대상이 된 사람에 대해서는 가급적 한 차례 다시 교육한다."
    bad = "「「경찰공무원 교육훈련규정」 제20조에 따라 퇴학처분 대상이 된 사람에 대해서는 가급적 한 차례 다시 교육한다」 퇴학처분 대상이 된 사람은 한 차례 다시 교육한다는 뜻이다."
    r = SC.check_qualifiers(src, bad, "quoted_explain")
    assert r.failed and "권장" in r.detail  # 법령명 「」 가 낀 바깥 인용 하나로 봄
    ok = bad.replace("한 차례 다시 교육한다는 뜻이다", "되도록 한 차례 다시 교육한다는 뜻이다")
    assert not SC.check_qualifiers(src, ok, "quoted_explain").failed
    # 대상이 된 이 풀이에서 빠진 것만으로는 탈락이 아니라 기록만
    soft_only = ok.replace("퇴학처분 대상이 된 사람은 되도록", "퇴학 처분을 받은 사람은 되도록")
    hard, soft, _ = SC.qualifier_parts(src, soft_only, "quoted_explain")
    assert not hard and any("대상이 된" in x for x in soft)
    # 음성 대조: 같은 글을 설명형으로 보면 인용 단위가 아니라 글 전체 개수를 비교(인용 안의 한 번이 있어 통과)
    assert not SC.check_qualifiers(src, bad, "explanatory").failed
    # 풀이가 없는(인용만 있는) 줄은 따지지 않음 — 다른 검사 몫
    assert not SC.check_qualifiers(src, "「" + src[:-1] + "」", "quoted_explain").failed


def test_qualifier_lines_for_generation_prompt():
    lines = SC.qualifier_lines("가급적 서행하고 급제동을 피하며 주·정차한 차량에 유의한다.")
    assert (
        len(lines) == 1 and "가급적" in lines[0] and "급제동" in lines[0] and "주·정차" in lines[0]
    )
    assert SC.qualifier_lines("평범한 문장이다.") == []


# ───────────────────────────── 사실이 아닌 것은 건드리지 않음(오탐 음성 대조) ─────────────────────────────


def test_clean_rewrite_passes_all_three():
    src = (
        "시설을 운영하려는 자는 개시 7일 전까지 관할 기관에 신고하여야 한다. 가급적 서면으로 하되 주·정차한 차량은 제외한다.\n\n"
        "신고를 받은 기관은 접수한 날부터 5일 이내에 신고필증을 내주어야 한다."
    )
    out = (
        "시설을 운영하려는 사람은 운영을 시작하기 7일 전까지 관할 기관에 신고하여야 한다. 되도록 서면으로 신고하고, 주·정차한 차량은 제외한다.\n\n"
        "기관은 신고를 접수한 날부터 5일 이내에 신고필증을 내주어야 한다."
    )
    assert [r.status for r in SC.run_checks(src, out, style="plain_language")] == ["pass"] * 3


def test_checks_skip_when_nothing_to_check_for_qualifiers():
    r = SC.check_qualifiers("평범한 문장이다.", "다른 평범한 문장이다.", "plain_language")
    assert r.status == "skip"


# ───────────────────────────── 배선(params·c1 표·프롬프트·skill) ─────────────────────────────

ON = ["numbers", "polarity", "modality", "proviso", "truncation", "joined_words", "qualifiers"]


def test_params_accept_new_names_and_default_is_unchanged():
    p = RephraseParams.model_validate({"fact_checks": ON})
    assert p.fact_checks == ON
    assert RephraseParams.model_validate({}).fact_checks == [
        "numbers",
        "polarity",
        "modality",
        "proviso",
    ]
    assert set(SC.SHORT) <= set(
        RephraseParams.model_json_schema()["properties"]["fact_checks"]["items"]["enum"]
    )


def test_prompt_and_skill_versions_bumped():
    assert (
        U.PROMPT_GEN_ID == "rp-6" and U.PROMPT_JUDGE_ID == "rj-9"
    )  # 판 2.13: rj-7 → rj-8, 판 2.14: rj-9(문장 맞대기)
    # 판 2.14 판정 틀은 판정 비교 aligned 갈래의 글 그대로(한정어 강조 문장은 없음 — 점검 항목 conditions 의 「한정어」가 같은 몫)
    assert "가급적" in U.prompt_template("rp-6") and "{aligned_pairs}" in U.prompt_template("rj-9")

    def ver(name: str) -> int:
        t = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
        return int(re.search(r"version: (\d+)", t).group(1))

    assert (ver("rj-base"), ver("rj-law-verbatim"), ver("rp-base")) == (
        10,
        5,
        7,
    )  # 판 2.13: rj 둘만 올림
    assert (
        ver("rp-style-plain-language"),
        ver("rp-style-explanatory"),
        ver("rp-law-quoted-explain"),
    ) == (4, 4, 7)
    rj = (SKILLS / "rj-base" / "SKILL.md").read_text(encoding="utf-8")
    assert (
        "급핸들" in rj
        and "대상이 된" in rj
        and "주·정차" in rj
        and "가급적" in rj
        and "<단서 생략>" in rj
    )
    for n in ("rp-style-plain-language", "rp-style-explanatory"):
        s = (SKILLS / n / "SKILL.md").read_text(encoding="utf-8")
        assert "한정어" in s and "가급적" in s and "좋은 답" in s


def test_skill_good_answers_keep_qualifiers_and_bad_answers_do_not():
    """skill 의 꾸민 예: 좋은 답은 새 검사를 통과하고 나쁜 답은 걸린다(예시가 규칙을 어기지 않음 — 음성 대조)."""
    for n in ("rp-style-plain-language", "rp-style-explanatory"):
        t = (SKILLS / n / "SKILL.md").read_text(encoding="utf-8")
        m = re.search(r"원문\(예\): (.+?)\n나쁜 답: (.+?)\s+←.*?\n좋은 답: (.+?)\n```", t, re.S)
        assert m, n
        src, bad, good = (x.strip() for x in m.groups())
        style = "plain_language" if "plain" in n else "explanatory"
        assert not SC.qualifier_findings(src, good, style), (n, good)
        assert SC.qualifier_findings(src, bad, style), (
            n,
            bad,
        )  # 판 2.13: 탈락이든 기록만이든 결함으로 짚힘


def test_checker_digest_changes_with_the_new_rules_but_old_digest_is_untouched():
    assert SC.checks_digest_part() != ""
    assert RC.checks_digest_part() != "" and RC.RPCHECK_VERSION == "rc-1"
    assert FC.CHECKER_VERSION == "fc-10"  # 공용 사본은 건드리지 않음


# ───────────────────────────── 종단(fake 엔진) ─────────────────────────────


def test_c1_table_has_merged_ids_only(tmp_path):
    """판 2.13 — c1 표는 합친 검사 id 만(boundary_pairs·proviso·truncation·joined_words·qualifiers 줄 없음). 옛 이름은 fact_checks 별칭."""
    gone = ("rp.boundary_pairs", "rp.proviso", "rp.truncation", "rp.joined_words", "rp.qualifiers")
    out, rc, _, log, _ = go(tmp_path, n=2, judge_probes=0)
    assert rc == 0, log
    _, _, lines, _ = units_of(out)
    assert all(k not in a["c1"] for ln in lines for a in ln["attempts"] for k in gone)
    out2, rc2, _, log2, _ = go(
        tmp_path / "on", n=2, judge_probes=0, fact_checks=ON, knobs={"gen": "faithful"}
    )
    assert rc2 == 0, log2
    _, _, lines2, calls2 = units_of(out2)
    assert all(k not in a["c1"] for ln in lines2 for a in ln["attempts"] for k in gone)
    assert all(
        a["c1"][k] in ("pass", "skip")
        for ln in lines2
        for a in ln["attempts"]
        for k in ("rp.fluency", "rp.hedges", "rp.conditions", "rp.numbers")
    )
    assert postcheck_all(out2) == ([], [])
    # 켜면(hedges = qualifiers 포함) 생성 요청의 보존 목록에 한정어 줄이 원문이 가졌을 때만 들어감(합성 원문에는 한정어가 없어 줄이 없음)
    g = [c for c in calls2 if c["cell"] == "gen"][0]["request"]["messages"][1]["content"]
    assert "한정어·권장어(쉽게" not in g


def test_truncated_draft_is_rejected_with_feedback_and_postcheck_passes(tmp_path, monkeypatch):
    rows = [T.chunk_row("prec-9", 1, T.PREC_TEXT)]
    out = tmp_path / "output"
    c = T.make_chunks(out, "pilot-chunks", rows)
    r, b = T.make_registry(out), T.make_blocklist(out)
    pf = tmp_path / "p.json"
    pf.write_text(
        json.dumps(
            {
                "params": {
                    **T.params(c, r, b, styles=["plain_language"], fact_checks=ON),
                },
                "outputs": {"pieces": "rephrase-pilot", "units": "rephrase-pilot-units"},
            }
        ),
        encoding="utf-8",
    )
    orig = G.FakeEngine.gen_text

    def cut(self, mode, src, seed=None):
        t = orig(self, mode, src, seed)
        return t[: len(t) // 2].rstrip() + "…" if "검수자" not in t else t

    with monkeypatch.context() as m:
        m.setenv("PMODEL_FAKE_KNOBS", json.dumps({"gen": "faithful", "judge": "pass"}))
        m.setattr(G.FakeEngine, "gen_text", cut)
        rc = cli.main(
            ["generate", "--params", str(pf), "--out", str(out), "--run-dir", str(tmp_path / "run")]
        )
    assert rc == 0
    d, _, lines, calls = units_of(out)
    ln = lines[0]
    assert (
        ln["status"] == "check_failed"
        and ln["stage"] == "c1"
        and "rp.fluency" in ln["reasons"]  # 판 2.13: truncation → fluency
    )
    retry = next(c for c in calls if c["cell"] == "gen" and c["attempt"] == 1)
    assert "[끊긴 문장]" in retry["request"]["messages"][1]["content"]
    assert postcheck_all(out) == ([], [])


def test_measures_unchanged_keys():
    """새 검사는 새 measure 칸을 만들지 않음 — 칸 이름 목록은 판 2.11 그대로."""
    assert "rephrase.effective_accept_rate" in CK.MEASURE_NAMES and not any(
        "sentcheck" in m for m in CK.MEASURE_NAMES
    )
