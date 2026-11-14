# SPDX-License-Identifier: Apache-2.0
"""판 2.11 다르게쓰기 다양성(D2-0466) 시험 — C1 rp.diversity(자유 글 지표·문체별 하한·복사 되먹임)·skill 예시 고정·독자 목적 문장·params, 그리고 fake 엔진 종단(재시도 되먹임·below_floor·n-best·measure).

순수 시험은 합성 글만(코퍼스·기출 본문 없음). 음성 대조: 하한을 못 넘는 글·완전 복사·표만 있는 글·원문이 한 번뿐인 구절 되풀이 등이 실제로 탈락/재지 못함으로 가려지는지."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import rephrase_testlib as T
from pmodel_rephrase import checks as CK
from pmodel_rephrase import cli
from pmodel_rephrase import diversity as D
from pmodel_rephrase import rpreq as RQ
from pmodel_rephrase import rptypes as RT
from pmodel_rephrase import units as U
from pmodel_rephrase._vendor.pmodel_gen import factcheck as FC
from pmodel_rephrase.params import RephraseParams
from pydantic import ValidationError
from test_compare import arm, compare, report
from test_generate import go, measures, postcheck_all, units_of

SKILLS = Path(U.SKILLS_DIR)
SRC = (
    "시설을 운영하려는 자는 개시 7일 전까지 관할 기관에 신고하여야 한다. 신고한 사항을 변경하려는 때에도 같다. "
    "신고를 받은 기관은 접수한 날부터 5일 이내에 신고필증을 내주어야 한다. 다만, 임시 행사는 신고하지 아니할 수 있다."
)


# ───────────────────────────── 자유 글 ─────────────────────────────


def test_free_runs_exclude_quotes_tables_headings_and_keep_words():
    text = (
        "# 제목 줄\n\n| 구분 | 값 |\n| --- | --- |\n| 가 | 10 |\n"
        "- 이 조문은 「핵심 문장은 글자 그대로 옮긴다」 그 뜻을 풀어 쓴 설명이다.\n"
        "신고 기한은 7일 이상이며 ① 항에 따른다 그리고 <개정 2020. 3. 1.> 표지가 있다."
    )
    runs = D.free_runs(text)
    joined = " ".join(runs)
    assert (
        "핵심 문장" not in joined and "구분" not in joined and "제목" not in joined
    )  # 인용·표·제목
    for kept_out in ("7일", "이상이며", "①", "<개정", "2020."):  # 값·경계어·번호·이력 표지 어절
        assert kept_out not in joined
    assert "이 조문은" in joined and "풀어 쓴 설명이다." in joined and "신고 기한은" in joined
    # 글머리표 기호는 새로 붙인 표지라 글에서 빠짐
    assert D.free_runs("- 첫째 항목의 내용을 쓴다.\n* 둘째 항목의 내용을 쓴다.") == [
        "첫째 항목의 내용을 쓴다.",
        "둘째 항목의 내용을 쓴다.",
    ]


def test_novel_bigram_share_is_the_v1_multiset_ruler():
    """공백 제거 2-그램 다중집합 차 — 원문보다 더 자주 쓴 2-그램도 새것(집합 기준 자 A 와 다름)."""
    src = "가나다 가나다"  # 공백 제거 「가나다가나다」: 가나 2·나다 1·다가 1
    assert D.novel_bigram_share(src, ["가나다"]) == 0.0
    # 같은 글을 세 번 쓰면 「가나」 가 원문(2번)보다 많아 새것으로 셈 — 집합 기준이면 0 이 됨
    out = ["가나다가나다가나다"]
    share = D.novel_bigram_share(src, out)
    assert share is not None and share > 0
    assert D.novel_bigram_share(src, []) is None  # 자유 글이 없으면 재지 못함(0 이 아님)


def test_exact_copy_ignores_whitespace_and_fails_regardless_of_free_length():
    res = D.measure(SRC, SRC.replace(" ", "").replace(".", ". \n"), "explanatory")
    assert res.exact and res.status == "exact_copy" and res.failed
    assert D.check(res).failed and "글자가 같음" in D.check(res).detail
    # 자유 글이 80자 미만이어도 완전 복사는 탈락(재지 못함으로 숨지 않음)
    short = "신고는 7일 이내에 한다."
    assert D.measure(short, short, "explanatory").status == "exact_copy"


def test_per_style_floor_and_jaccard_boundary():
    src = SRC
    # 원문 어절에 새 이음말 한 구절만 앞에 붙인 글 — 새 2-그램 몫이 낮음
    low = "요컨대 " + src
    res = D.measure(src, low, "explanatory")
    assert res.status == "below_floor" and "low_novelty" in res.reasons and res.novel < 0.10
    # 같은 글의 하한: 구조 요약 0.08 은 통과, 설명형 0.10 은 탈락이 되도록 문장 앞 이음말 수를 맞춤
    mid = ". ".join(f"이와 함께 {s}" if i < 2 else s for i, s in enumerate(src.split(". ")))
    r_exp, r_str = D.measure(src, mid, "explanatory"), D.measure(src, mid, "structured_summary")
    assert r_exp.novel == r_str.novel
    assert 0.08 <= r_exp.novel < 0.10
    assert r_exp.status == "below_floor" and r_str.status == "ok"
    # params 로 하한을 바꿀 수 있음
    assert D.measure(src, mid, "explanatory", floors={"explanatory": 0.05}).status == "ok"
    # 자카드: 새 낱말이 많아도 원문 어절 5-그램을 크게 이어 쓰면 상한 초과(상한을 낮춰 경계 확인)
    res_j = D.measure(src, mid, "structured_summary", jaccard_max=0.05)
    assert res_j.status == "below_floor" and "high_jaccard" in res_j.reasons


def test_not_applicable_when_free_text_is_too_short():
    """표·인용만 있어 바꿀 글이 없는 단위 — 재지 못함(skip, 탈락 아님)이고 하한 통과로도 세지 않음."""
    src = "| 구분 | 값 |\n| --- | --- |\n| 가 | 10 |\n\n제3조(신고) 시설을 운영하려는 자는 개시 7일 전까지 관할 기관에 신고하여야 한다."
    out = "| 구분 | 값 |\n| --- | --- |\n| 가 | 10 |\n\n제3조(신고) 「시설을 운영하려는 자는 개시 7일 전까지 관할 기관에 신고하여야 한다」 풀이이다."
    res = D.measure(src, out, "quoted_explain")
    assert res.status == "not_applicable" and not res.failed and not res.met
    assert D.check(res).status == "skip"


def test_quoted_explain_floor_is_measured_on_the_explanation_outside_quotes():
    src = "제3조(신고) 시설을 운영하려는 자는 개시 7일 전까지 관할 기관에 신고하여야 한다. 신고한 사항을 변경하려는 때에도 같다."
    quote = "「시설을 운영하려는 자는 개시 7일 전까지 관할 기관에 신고하여야 한다」"
    # 인용을 아무리 길게 옮겨도 인용 밖 풀이가 원문과 같은 말이면 탈락(풀이에 자기 말이 없음)
    copy_expl = f"제3조(신고) {quote} 신고한 사항을 변경하려는 때에도 같다."
    assert D.measure(src, copy_expl, "quoted_explain", min_free_chars=0).status == "below_floor"
    own = f"제3조(신고) {quote} 쉽게 말하면 운영을 시작하기 7일 전까지 관할 기관에 알려야 한다는 뜻이다. 이미 알린 내용을 바꾸는 때에도 마찬가지다."
    assert D.measure(src, own, "quoted_explain", min_free_chars=0).status == "ok"


def test_copy_span_feedback_points_at_long_copied_spans():
    out = "요컨대 " + SRC
    res = D.measure(SRC, out, "explanatory")
    spans = D.copy_spans(SRC, D.free_runs(out))
    assert spans and all(len(s) >= D.COPY_SPAN_MIN for s in spans)
    lines = D.explain(SRC, out, res, "explanatory")
    text = "\n".join(lines)
    assert (
        "원문과 너무 비슷합니다" in text
        and "20자 이상 똑같은 구간" in text
        and "새로 쓰십시오" in text
    )
    assert sum("자가 원문과 똑같음" in x for x in lines) <= D.COPY_SPAN_SHOW
    # 완전 복사는 처음부터 다시 쓰라는 안내
    assert (
        "글자가 똑같습니다"
        in D.explain(SRC, SRC, D.measure(SRC, SRC, "explanatory"), "explanatory")[0]
    )
    # 문체별 안내
    assert "인용 뒤 풀이" in "\n".join(D.explain(SRC, out, res, "quoted_explain"))
    assert "요건·효과·예외·절차" in "\n".join(D.explain(SRC, out, res, "structured_summary"))


# ───────────────────────────── skill 예시·프롬프트 ─────────────────────────────

ALL_C1 = {
    "rp.numbers", "rp.modality", "rp.polarity", "rp.proviso", "rp.fluency", "rp.conditions", "rp.table_rows",
    "rp.hedges", "rp.legal_terms", "rp.boundary_pairs", "rp.no_new_entities", "rp.length_ratio", "rp.law_verbatim",
    "rp.format_artifacts", "rp.structure_added", "rp.broken_chars", "rp.structured_keep",
}  # fmt: skip
EXAMPLE_SKILLS = {
    "rp-style-explanatory": "explanatory",
    "rp-style-plain-language": "plain_language",
    "rp-style-structured-summary": "structured_summary",
    "rp-law-quoted-explain": "quoted_explain",
}


def _example(skill: str) -> tuple[str, str]:
    t = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
    m = re.search(
        r"원문:\s*`?(.+?)`?\n+답:\s*`?(.+?)`?\n```|원문:\s*`(.+?)`\s*\n\s*\n답:\s*`(.+?)`\s*$",
        t,
        re.S,
    )
    assert m, skill
    a, b = (m.group(1), m.group(2)) if m.group(1) is not None else (m.group(3), m.group(4))
    return a.strip(), b.strip()


@pytest.mark.parametrize("skill,style", EXAMPLE_SKILLS.items())
def test_skill_examples_pass_the_diversity_floor_and_every_c1_check(skill, style):
    """few-shot 예시를 모델이 따라 하므로 예시 답 자신이 다양성 하한을 넘고 모든 결정적 검사를 통과해야 한다(예시가 거의 복사였던 것이 복사의 원인 — D2-0466)."""
    src, ans = _example(skill)
    res = D.measure(src, ans, style, min_free_chars=0)  # 예시는 짧아 80자 규칙은 건너뜀
    assert res.status == "ok", (skill, res.as_dict())
    assert res.novel >= D.DEFAULT_FLOOR[style] + 0.05, "예시는 하한에 아슬아슬하지 않게"
    assert not res.exact
    bad = [
        (r.check, r.detail)
        for r in FC.run_checks(
            src,
            ans,
            legal_quoted=style == "quoted_explain",
            only=ALL_C1,
            speech_level=None,
            style=style,
        )
        if r.failed
    ]
    assert bad == [], (skill, bad)


def test_rp_base_no_longer_tells_the_model_to_stay_close_to_the_source():
    t = (SKILLS / "rp-base" / "SKILL.md").read_text(encoding="utf-8")
    assert "원문 가까이" not in t and "확신이 없는 문장" not in t
    assert "원문 문장을 그대로 두지 않습니다" in t and "20자 이상의 이어진 구간" in t
    # 재시도 안내: 사실 규칙은 그곳만, 다양성 규칙은 새로 쓴다
    assert "다양성" in t and "문장 구조부터 새로" in t
    for s in EXAMPLE_SKILLS:  # 스타일 skill 은 하는 일로 정의
        body = (SKILLS / s / "SKILL.md").read_text(encoding="utf-8")
        assert "원문 가까이" not in body
    assert "자기 말" in (SKILLS / "rp-style-explanatory" / "SKILL.md").read_text(encoding="utf-8")
    assert "요건 → 효과 → 예외" in (SKILLS / "rp-style-structured-summary" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    assert "1~3문장" in (SKILLS / "rp-law-quoted-explain" / "SKILL.md").read_text(encoding="utf-8")


def test_audience_is_passed_as_a_purpose_sentence_not_a_label():
    u = RT.Unit(
        "x#1", SRC, "precedent", "precedent", "x", 1, "0" * 64, None, "explanatory", "officer", {}
    )
    prompt = RQ.user_prompt(u, None)
    assert "독자: officer" not in prompt and "독자의 목적:" in prompt
    assert RQ.AUDIENCE_PURPOSE["officer"] in prompt and "현장 경찰관이" in prompt
    # 새 의무·허용·사실을 만들지 않는다는 금지가 목적 문장에 붙어 있음
    assert all(
        "원문에 없는 의무·허용·사실을 만들지 않는다" in v for v in RQ.AUDIENCE_PURPOSE.values()
    )
    assert set(RQ.AUDIENCE_PURPOSE) == {"officer", "examinee", "citizen"}
    assert len({RQ.AUDIENCE_PURPOSE[a] for a in RQ.AUDIENCE_PURPOSE}) == 3  # 독자마다 다른 초점


# ───────────────────────────── params ─────────────────────────────


def test_params_defaults_validation_and_identity_pruning():
    base = {"model": T.model(), "sampling": None}
    p = RephraseParams.model_validate({})
    assert p.n_candidates == 1 and p.jaccard_max == 0.5 and p.diversity_floor == D.DEFAULT_FLOOR
    assert "diversity" not in p.fact_checks
    for bad in ({"n_candidates": 0}, {"n_candidates": 9}, {"jaccard_max": 0}, {"jaccard_max": 1.5}):
        with pytest.raises(ValidationError):
            RephraseParams.model_validate(bad)
    for bad_floor in ({"explantory": 0.1}, {"explanatory": 1.5}, {"question_led": 0.1}):
        with pytest.raises(ValidationError):
            RephraseParams.model_validate({"diversity_floor": bad_floor})
    assert RephraseParams.model_validate({"fact_checks": ["diversity"]}).fact_checks == [
        "diversity"
    ]
    del base
    # 기본값이면 옛 params_hash 를 그대로 두려고 키를 지움
    d = cli.params_for(p, "generate", "fake")
    assert "n_candidates" not in d and "diversity_floor" not in d and "jaccard_max" not in d
    d3 = cli.params_for(
        RephraseParams.model_validate({"n_candidates": 3, "fact_checks": ["numbers", "diversity"]}),
        "generate",
        "fake",
    )
    assert (
        d3["n_candidates"] == 3
        and d3["diversity_floor"] == D.DEFAULT_FLOOR
        and d3["jaccard_max"] == 0.5
    )
    d_changed = cli.params_for(
        RephraseParams.model_validate({"jaccard_max": 0.4}), "generate", "fake"
    )
    assert d_changed["jaccard_max"] == 0.4  # 기본이 아니면 정체성에 들어감(캐시된 측정이 낡지 않게)


# ───────────────────────────── 종단(fake 엔진) ─────────────────────────────

CHECKS_ON = ["numbers", "polarity", "modality", "proviso", "fluency", "diversity"]
#: fake 의 다양화 대역은 문장마다 이음말을 붙임 — 구조 요약의 문장 보존(94%)과는 맞지 않아(그 갈등은 판 2.11 문서의 절충 항목) 설명형·쉬운 말로만 돌림
FREE_STYLES = {"styles": ["explanatory", "plain_language"]}


def test_diversity_check_off_records_but_does_not_reject(tmp_path):
    out, rc, st, log, _ = go(
        tmp_path, n=2, judge_probes=0
    )  # 기본: diversity 검사 없음, 글은 원문 그대로
    assert rc == 0, log
    _, _, lines, _ = units_of(out)
    assert [ln["status"] for ln in lines] == ["generated"] * 2
    assert all(
        "rp.diversity" not in a["c1"] for ln in lines for a in ln["attempts"]
    )  # 옛 c1 표 모양
    assert all(ln["diversity"]["status"] == "exact_copy" for ln in lines)  # 기록은 함
    m = measures(out)
    e = m["rephrase.effective_accept_rate"]
    assert (
        e["generated"] == 2 and e["floor_met"] == 0 and e["rate"] == 0.0 and e["accept_rate"] == 1.0
    )
    assert e["floor_enforced"] is False and m["rephrase.nbest"] is None
    free = (
        m["rephrase.diversity"]["explanatory"]["free"]
        if "explanatory" in m["rephrase.diversity"]
        else None
    )
    allfree = [v["free"] for v in m["rephrase.diversity"].values()]
    assert sum(f["exact_copy"] for f in allfree) == 2 and free is None or free["exact_copy"] >= 0
    assert postcheck_all(out) == ([], [])


def test_diversity_check_on_rejects_copies_and_records_below_floor(tmp_path):
    out, rc, st, log, _ = go(tmp_path, n=2, judge_probes=0, fact_checks=CHECKS_ON)
    assert rc == 0, log
    _, _, lines, calls = units_of(out)
    for ln in lines:  # 모델이 늘 원문을 그대로 내므로 두 시도 모두 rp.diversity 로 탈락
        assert (
            ln["status"] == "check_failed"
            and ln["stage"] == "c1"
            and ln["reasons"] == ["rp.diversity"]
        )
        assert ln["below_floor"] is True and ln["diversity"]["status"] == "exact_copy"
        assert len(ln["attempts"]) == 2 and all(
            a["c1"]["rp.diversity"] == "fail" for a in ln["attempts"]
        )
        assert ln["piece_ids"] == []
        # 재시도 되먹임: 복사 안내(완전 복사는 처음부터 다시) + 새로 쓰라는 마지막 안내
        user = next(
            c
            for c in calls
            if c["unit_id"] == ln["unit_id"] and c["cell"] == "gen" and c["attempt"] == 1
        )["request"]["messages"][1]["content"]
        assert (
            "[다양성]" in user and "글자가 똑같습니다" in user and "문장 구조부터 새로 쓰고" in user
        )
    m = measures(out)
    e = m["rephrase.effective_accept_rate"]
    assert (
        e["generated"] == 0
        and e["below_floor_units"] == 2
        and e["rate"] == 0.0
        and e["floor_enforced"]
    )
    assert m["rephrase.status"]["check_failed"]["c1"] == 2
    assert postcheck_all(out) == ([], [])


def test_diversity_check_on_accepts_diverse_text_and_measures_distribution(tmp_path):
    out, rc, st, log, _ = go(
        tmp_path,
        n=3,
        knobs={"gen": "diverse"},
        judge_probes=0,
        fact_checks=CHECKS_ON,
        **FREE_STYLES,
    )
    assert rc == 0, log
    _, _, lines, _ = units_of(out)
    assert [ln["status"] for ln in lines] == ["generated"] * 3
    assert all(ln["diversity"]["status"] == "ok" and not ln.get("below_floor") for ln in lines)
    assert all(a["c1"]["rp.diversity"] == "pass" for ln in lines for a in ln["attempts"])
    m = measures(out)
    e = m["rephrase.effective_accept_rate"]
    assert e["n"] == 3 and e["generated"] == 3 and e["floor_met"] == 3 and e["rate"] == 1.0
    d = m["rephrase.diversity"]
    assert sum(v["free"]["floor_met"] for v in d.values()) == 3
    for v in d.values():
        f = v["free"]
        assert (
            f["novel_bigram"]["p50"] >= 0.1 and f["jaccard5"]["p50"] <= 0.5 and f["exact_copy"] == 0
        )
        assert v["n"] == f["n"] and "novel_bigram_p50" in v  # 옛 칸 그대로
    pieces = T.rows(T.art_dir(out, "rephrase", "rephrase-pilot"), "documents")
    assert all(r["metadata"]["gen"]["checks"]["rp.diversity"] == "pass" for r in pieces)
    assert postcheck_all(out) == ([], [])


def test_nbest_picks_the_most_diverse_candidate_that_passes_all_checks(tmp_path):
    out, rc, st, log, _ = go(
        tmp_path,
        n=3,
        knobs={"gen": "diverse_seed"},
        judge_probes=0,
        fact_checks=CHECKS_ON,
        n_candidates=3,
        **FREE_STYLES,
    )
    assert rc == 0, log
    d, uj, lines, calls = units_of(out)
    assert [ln["status"] for ln in lines] == ["generated"] * 3
    picked_better = 0
    for ln in lines:
        nb = ln["nbest"]
        cs = nb["candidates"]
        assert nb["n"] == 3 and [c["cand"] for c in cs] == [0, 1, 2] and nb["transport_failed"] == 0
        gens0 = [
            c
            for c in calls
            if c["unit_id"] == ln["unit_id"] and c["cell"] == "gen" and c["attempt"] == 0
        ]
        assert len(gens0) == 3 and len({c["request"]["seed"] for c in gens0}) == 3  # 독립 시드
        # 기록은 모든 후보의 호출을 풀 수 있어야 함(postcheck calls.keys_resolve)
        assert set(ln["attempts"][0]["call_keys"]) == {k for c in cs for k in c["call_keys"]}
        ok = [c for c in cs if not c["c1_failed"]]
        best = max(ok, key=lambda c: (c["diversity"]["novel"], -(c["diversity"]["jaccard"] or 1.0)))
        assert nb["picked"] == best["cand"]  # 통과한 것 가운데 다양성이 가장 높은 것
        assert ln["diversity"]["novel"] == best["diversity"]["novel"]
        picked_better += best["diversity"]["novel"] > cs[0]["diversity"]["novel"]
        # 판정(C2)은 고른 하나만
        assert (
            len(
                [
                    c
                    for c in calls
                    if c["unit_id"] == ln["unit_id"] and c["cell"] == "judge" and c["attempt"] == 0
                ]
            )
            >= 1
        )
    m = measures(out)["rephrase.nbest"]
    assert m["n"] == 3 and m["units"] == 3 and m["c1_pass_any"] >= m["c1_pass_cand0"]
    assert m["novel_p50_picked"] >= m["novel_p50_cand0"]
    assert (
        m["gen_calls"] >= 9 and m["cost_vs_single"] >= 2.0
    )  # 후보 3개 — 생성 토큰이 후보 0 만의 약 3배
    assert (
        picked_better >= 1
    )  # 후보 0 이 아닌 후보가 더 다양해 뽑힌 단위가 있음(고르기가 실제로 일함)
    assert postcheck_all(out) == ([], [])
    # 단위 열쇠에 후보 수가 들어가 n=1 과 갈림
    out1, rc1, _, log1, _ = go(
        tmp_path / "n1",
        n=3,
        knobs={"gen": "diverse_seed"},
        judge_probes=0,
        fact_checks=CHECKS_ON,
        **FREE_STYLES,
    )
    assert rc1 == 0, log1
    _, _, l1, _ = units_of(out1)
    assert all("nbest" not in ln for ln in l1)
    assert measures(out1)["rephrase.nbest"] is None


def test_nbest_one_is_the_old_behaviour_and_same_identity(tmp_path):
    out, rc, _, log, _ = go(tmp_path / "a", n=2, judge_probes=0)
    out2, rc2, _, log2, _ = go(tmp_path / "b", n=2, judge_probes=0, n_candidates=1)
    assert rc == 0 and rc2 == 0, (log, log2)
    m1 = json.loads(
        (T.art_dir(out, "rephrase", "rephrase-pilot-units") / "manifest.json").read_text()
    )
    m2 = json.loads(
        (T.art_dir(out2, "rephrase", "rephrase-pilot-units") / "manifest.json").read_text()
    )
    assert m1["params_hash"] == m2["params_hash"] and m1["derivation_key"] == m2["derivation_key"]
    _, _, lines, calls = units_of(out)
    assert all("nbest" not in ln for ln in lines)
    assert sum(1 for c in calls if c["cell"] == "gen" and c["attempt"] == 0 and c["turn"] == 0) == 2


def test_nbest_retry_logic_is_unchanged_two_generation_rounds_at_most(tmp_path):
    """후보 묶음은 생성 한 바퀴 — 첫 바퀴의 후보가 모두 탈락하면 재시도는 한 번, 단일 생성(후보 1)."""
    out, rc, st, log, _ = go(
        tmp_path, n=2, judge_probes=0, fact_checks=CHECKS_ON, n_candidates=3
    )  # 모델이 원문을 그대로 냄 → 모든 후보가 다양성 탈락
    assert rc == 0, log
    _, _, lines, calls = units_of(out)
    for ln in lines:
        assert ln["status"] == "check_failed" and ln["below_floor"] and len(ln["attempts"]) == 2
        gens = [c for c in calls if c["unit_id"] == ln["unit_id"] and c["cell"] == "gen"]
        assert sum(1 for c in gens if c["attempt"] == 0 and c["turn"] == 0) == 3
        assert sum(1 for c in gens if c["attempt"] == 1 and c["turn"] == 0) == 1
        assert ln["nbest"]["picked"] in (0, 1, 2) and all(
            c["c1_failed"] for c in ln["nbest"]["candidates"]
        )
    assert postcheck_all(out) == ([], [])


def test_compare_shows_effective_accept_rate_as_the_main_metric(tmp_path):
    """판 비교표의 유효 채택률 — 다양한 글을 낸 갈래 1.0, 원문을 그대로 낸 갈래 0.0(채택률은 둘 다 1.0 이라 구별 못 함). 다양성 장부가 없는 옛 갈래는 재지 않음(null)."""
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 2)
    a = arm(
        out,
        c,
        r,
        b,
        tmp_path,
        "a",
        T.model("qwen-x"),
        knobs={"gen": "diverse"},
        **FREE_STYLES,
        judge_probes=0,
    )
    s = arm(out, c, r, b, tmp_path, "b", T.model("solar-x"), judge_probes=0, **FREE_STYLES)
    rc, st, log = compare(out, tmp_path, [a, s])
    assert rc == 0, log
    d, rep = report(out)
    rows = {row["model"]: row["metrics"] for row in rep["rows"]}
    assert (
        rows["qwen-x"]["effective_accept_rate"]["rate"] == 1.0
        and rows["qwen-x"]["accept_rate"]["rate"] == 1.0
    )
    assert (
        rows["solar-x"]["effective_accept_rate"]["rate"] == 0.0
        and rows["solar-x"]["accept_rate"]["rate"] == 1.0
    )
    assert "유효 채택률" in (d / "compare.md").read_text(encoding="utf-8")
    assert CK.postcheck(d, out=out) == []


def test_postcheck_negative_controls_for_diversity_ledger(tmp_path):
    """음성 대조 — 장부·산출을 일부러 어긋나게 하면 postcheck 가 잡음(다양성 검사를 켠 params 로 다시 재면 복사 산출이 rp.recheck 로, 줄 기록이 어긋나면 units.fields 로)."""
    out, rc, _, log, (c, r, b) = go(
        tmp_path, n=2, judge_probes=0
    )  # 검사를 끄고 돌려 원문 그대로가 채택됨
    assert rc == 0, log
    p_on = RephraseParams.model_validate(T.params(c, r, b, fact_checks=CHECKS_ON))
    found = CK.post_pieces(T.art_dir(out, "rephrase", "rephrase-pilot"), out, p_on)
    assert any(x.item == "rp.recheck" and "rp.diversity" in x.message for x in found), found
    p_off = RephraseParams.model_validate(T.params(c, r, b))
    assert not any(
        "rp.diversity" in x.message
        for x in CK.post_pieces(T.art_dir(out, "rephrase", "rephrase-pilot"), out, p_off)
    )

    ok = {
        "id": "u",
        "status": "generated",
        "stage": None,
        "reasons": [],
        "attempts": [{"call_keys": ["k1", "k2"]}],
        "diversity": {"status": "ok"},
    }
    on = p_on
    assert CK._diversity_problems({**ok, "diversity": {"status": "ok"}}, on) == []
    assert CK._diversity_problems({**ok, "diversity": {"status": "not_applicable"}}, on) == []
    bad = CK._diversity_problems({**ok, "diversity": {"status": "below_floor"}}, on)
    assert bad and bad[0].item == "units.fields"  # 검사를 켰는데 하한 미달이 채택됨
    assert (
        CK._diversity_problems({**ok, "diversity": {"status": "below_floor"}}, p_off) == []
    )  # 끈 run 은 기록만
    wrong = {**ok, "below_floor": True}  # below_floor 인데 generated
    assert CK._diversity_problems(wrong, on)
    fine = {
        **ok,
        "status": "check_failed",
        "stage": "c1",
        "reasons": ["rp.diversity"],
        "below_floor": True,
    }
    assert CK._diversity_problems(fine, on) == []
    nb = {
        "n": 2,
        "picked": 0,
        "transport_failed": 0,
        "candidates": [{"cand": 0, "call_keys": ["k1"]}, {"cand": 1, "call_keys": ["k2"]}],
    }
    assert CK._diversity_problems({**ok, "nbest": nb}, on) == []
    assert CK._diversity_problems({**ok, "nbest": {**nb, "picked": 5}}, on)  # 고른 후보가 없음
    assert CK._diversity_problems({**ok, "nbest": {**nb, "n": 3}}, on)  # 후보 수 불일치
    miss = {
        **nb,
        "candidates": [{"cand": 0, "call_keys": ["k1"]}, {"cand": 1, "call_keys": ["kX"]}],
    }
    assert CK._diversity_problems({**ok, "nbest": miss}, on)  # 첫 시도의 호출 열쇠로 풀리지 않음
