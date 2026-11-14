# SPDX-License-Identifier: Apache-2.0
"""판 2.13 다르게쓰기 규칙 정리(D2-0469) 시험 — 검사 5쌍 통합·약한 하위 규칙 기록만·0발동 규칙 삭제·다양성 하한 record 모드·판정 점검표 7항목·법령 약칭 표 키.

모든 항목에 음성 대조 — 같은 글을 옛 검사(factcheck, 공용·qagen 과 같은 사본)가 걸고(그래서 정리가 의미 있음) 정리 뒤 검사는 탈락시키지 않거나(기록만·삭제),
탈락시켜야 할 글(통합된 갈래·완전 복사)은 여전히 탈락시키는지 본다."""

from __future__ import annotations

import json
import re
from pathlib import Path

import rephrase_testlib as T
from pmodel_rephrase import checks as CK
from pmodel_rephrase import cli
from pmodel_rephrase import diversity as D
from pmodel_rephrase import gencore as G
from pmodel_rephrase import rpcheck as RC
from pmodel_rephrase import rpchk as RPC
from pmodel_rephrase import rpreq as RQ
from pmodel_rephrase import rptypes as RT
from pmodel_rephrase import sentcheck as SC
from pmodel_rephrase import units as U
from pmodel_rephrase._vendor.pmodel_gen import factcheck as FC
from pmodel_rephrase.params import RephraseParams, canonical_fact_checks
from test_generate import go, measures, postcheck_all, units_of

SKILLS = Path(U.SKILLS_DIR)
ALL_ON = {
    "rp.numbers", "rp.modality", "rp.fluency", "rp.conditions", "rp.table_rows", "rp.hedges",
    "rp.legal_terms", *RPC.ALWAYS_ON,
}  # fmt: skip


def run(src, out, *, legal=False, style="plain_language", on=ALL_ON, level="handa", terms=True):
    return {
        r.check: r
        for r in RC.run(
            src,
            out,
            legal=legal,
            style=style,
            on=on,
            boundary_terms=FC.DEFAULT_BOUNDARY_TERMS,
            boundary_on=terms,
            speech_level=level,
        )
    }


# ───────────────────────────── 통합 5쌍 ─────────────────────────────


def test_merged_ids_are_fifteen_plus_form_eval_diversity_and_aliases_map():
    assert len(RC.PARENTS) == 15 and set(RC.MERGED_INTO) == {
        "rp.boundary_pairs",
        "rp.proviso",
        "rp.truncation",
        "rp.joined_words",
        "rp.qualifiers",
    }
    assert not set(RC.MERGED_INTO) & set(RC.PARENTS)
    assert len(RPC.C1_IDS) == 6 + 15 + 2 == 23, "c1 표 28 → 23"
    assert not set(RC.MERGED_INTO) & set(RPC.C1_IDS)
    assert set(RC.MERGED_INTO.values()) <= set(RC.PARENTS)
    assert canonical_fact_checks(
        ["numbers", "proviso", "fluency", "truncation", "joined_words", "qualifiers", "hedges"]
    ) == ["numbers", "conditions", "fluency", "hedges"]
    assert [
        RPC.CHECK_SHORT[k] for k in ("proviso", "truncation", "joined_words", "qualifiers")
    ] == [
        "rp.conditions",
        "rp.fluency",
        "rp.fluency",
        "rp.hedges",
    ]
    # 옛 이름이 든 옛 config 가 그대로 받아들여짐
    p = RephraseParams.model_validate(
        {"fact_checks": ["numbers", "proviso", "truncation", "joined_words", "qualifiers"]}
    )
    env_on = {RPC.CHECK_SHORT[k] for k in p.fact_checks}
    assert env_on == {"rp.numbers", "rp.conditions", "rp.fluency", "rp.hedges"}


def test_boundary_pairs_is_a_part_of_numbers():
    src = "징역 3년 이상에 처한다."
    bad = "징역 3년 초과에 처한다."
    assert not FC.check_numbers(src, bad).failed  # 값 비교만으로는 못 잡고
    assert FC.check_boundary_pairs(
        src, bad, FC.DEFAULT_BOUNDARY_TERMS
    ).failed  # 옛 검사는 따로 잡았음
    r = run(src, bad)["rp.numbers"]
    assert r.failed and "3년+이상" in r.detail  # 합친 뒤 rp.numbers 한 줄이 같은 글을 잡음
    # 음성 대조: 경계어 설정이 비면(boundary_terms 없음) 그 갈래는 탈락 아닌 기록만
    off = run(src, bad, terms=False)["rp.numbers"]
    assert not off.failed and off.detail.startswith("기록만(config 에서 끔)")
    assert not run(src, "징역 3년 이상에 처하게 된다.")["rp.numbers"].failed


def test_proviso_is_a_family_of_conditions():
    src = "경찰관은 신고를 받으면 출동한다. 다만, 긴급하면 먼저 조치할 수 있다."
    bad = "경찰관은 신고를 받으면 출동한다."
    assert FC.check_proviso(src, bad).failed and not FC.check_conditions(src, bad).failed
    r = run(src, bad)["rp.conditions"]
    assert r.failed and "단서" in r.detail
    off = run(src, bad, on=ALL_ON - {"rp.conditions"})["rp.conditions"]
    assert off.status == "skip" and off.detail.startswith("기록만(config 에서 끔)")
    # 새로 생긴 단서도 탈락
    assert run(bad, src)["rp.conditions"].failed


def test_truncation_and_joined_words_are_parts_of_fluency():
    src = "부모의 역할은 10대 후반에까지 지속적으로 영향을 미친다. 선행연구와 상반되는 결과가 나타났다."
    cut = "부모의 역할은 10대 후반에까지 지속적…\n선행연구와 상반되는 결과가 나타났다."
    joined = "부모의 역할은 10대 후반에까지 지속적으로 영향을 미친다. 처벌에 대한기대가 나타났다."
    for bad in (cut, joined):
        r = run(src, bad)["rp.fluency"]
        assert r.failed, bad
        assert not [x for x in FC.run_checks(src, bad, legal_quoted=False) if x.failed]
    assert "끊김" in run(src, cut)["rp.fluency"].detail
    assert not run(src, "부모의 역할은 후반기까지 영향을 미친다. 선행 연구와 다른 결과가 나왔다.")[
        "rp.fluency"
    ].failed


def test_qualifiers_are_part_of_hedges_advise_only_hard():
    src = "경찰관은 사람을 조준할 때에는 가급적 대퇴부 이하를 향한다."
    bad = "경찰관은 사람을 조준할 때 대퇴부 이하를 겨냥해야 한다."
    assert run(src, bad)["rp.hedges"].failed
    # 급·대상이 된 은 기록만 — 탈락 아님
    src2 = "급제동 후 급핸들 조작을 하면 미끄러진다. 퇴학처분 대상이 된 사람은 제외한다."
    bad2 = "제동한 뒤 핸들을 돌리면 미끄러진다. 퇴학 처분을 받은 사람은 제외한다."
    r = run(src2, bad2)["rp.hedges"]
    assert not r.failed and r.detail.startswith("기록만(탈락시키지 않는 갈래)")
    assert "급" in r.detail and "대상이 된" in r.detail
    off = run(src, bad, on=ALL_ON - {"rp.hedges"})["rp.hedges"]
    assert not off.failed and off.detail.startswith("기록만(config 에서 끔)")


# ───────────────────────────── 약한 하위 규칙 기록만 ─────────────────────────────


def test_expected_speech_level_c_is_record_only_but_mixed_level_still_fails():
    src = "경찰관은 신고를 받으면 출동한다. 현장을 보존한다. 증거를 수집한다. 보고서를 작성한다."
    out = "경찰관은 신고를 받으면 출동합니다. 현장을 보존합니다. 증거를 수집합니다. 보고서를 작성합니다."
    assert FC.check_fluency(
        src, out, speech_level="handa"
    ).failed  # 옛 검사는 기대 어체 위반으로 탈락시켰음
    r = run(src, out)["rp.fluency"]
    assert not r.failed and r.status == "pass"
    assert r.detail.startswith("기록만(탈락시키지 않는 갈래)") and "c 기대 어체(한다체)" in r.detail
    # 음성 대조: 한 글 안에서 어체가 섞이면(b) 그대로 탈락
    mixed = (
        "경찰관은 신고를 받으면 출동한다. 현장을 보존한다. 증거를 수집합니다. 보고서를 작성합니다."
    )
    assert run(src, mixed)["rp.fluency"].failed


def test_new_person_name_is_record_only_but_new_article_and_law_fail():
    src = "경찰관은 신고를 받으면 현장에 출동하여 사실을 확인한다."
    out = src + " 김철수 변호사가 입회한다."
    assert FC.person_names(out) - FC.person_names(src), "전제 — 옛 검사가 사람 이름으로 봄"
    assert FC.check_no_new_entities(src, out).failed
    r = run(src, out)["rp.no_new_entities"]
    assert not r.failed and "새 사람 이름" in r.detail
    assert run(src, out + " 제5조에 따른다.")["rp.no_new_entities"].failed  # 새 조문은 그대로 탈락


def test_legal_revision_marks_and_item_numbers_are_record_only():
    src = "① 경찰관은 신고를 받으면 출동한다. <개정 2020. 1. 1.>\n② 출동한 경찰관은 보고한다."
    out = "「경찰관은 신고를 받으면 출동한다」고 정하고, 출동한 경찰관은 보고하여야 한다는 뜻이다."
    old = FC.check_legal_terms(src, out, legal=True)
    assert old.failed and ("개정 이력" in old.detail or "항 번호" in old.detail)
    r = run(src, out, legal=True, style="quoted_explain")["rp.legal_terms"]
    assert not r.failed and r.detail.startswith("기록만(탈락시키지 않는 갈래)")
    # 음성 대조: 개정 어간이 바뀌는 것은 여전히 탈락
    src2 = "이 영은 공포한 날부터 시행한다. 종전의 영은 폐지한다."
    assert run(
        src2,
        "이 영은 공포한 날부터 효력을 발휘한다. 종전의 영은 폐지한다.",
        legal=True,
        style="quoted_explain",
    )["rp.legal_terms"].failed


# ───────────────────────────── 삭제 ─────────────────────────────


def test_condition_near_and_structured_heading_words_and_dangling_text_are_gone():
    src = "사고 현장 인근에서 신고하여야 한다."
    out = "사고 현장에서 신고하여야 한다."
    assert FC.check_conditions(src, out).failed  # 옛 검사: 인근·부근 갈래 탈락
    assert not RC.check_conditions(src, out).failed
    assert "near" not in RC.condition_counts(src)
    # 구조 요약 소제목 낱말(Q2)
    s2 = "# 제목\n\n경찰관은 현장에서 증거를 보존하여야 한다. 신고를 받으면 즉시 출동한다."
    o2 = "## 좌측 공격 대응\n\n- 경찰관은 현장에서 증거를 보존하여야 한다.\n- 신고를 받으면 즉시 출동한다."
    assert FC.heading_words_not_in_source(s2, o2), "전제 — 옛 검사는 소제목 낱말이 원문에 없다고 봄"
    assert not [w for w in RC.structured_findings(s2, o2) if "소제목" in w]
    # 끝맺지 못함·이어지다 만 문단(U2·U3) — sentcheck 에서 지움(U1 줄 끝 「…」만)
    assert not SC.truncation_findings(
        "이 조문은 절차를 정한 규정이다.",
        "이 조문은 범죄를 수사하는 경찰관이 지켜야 할 절차를 자세히 정하고 있으며",
    )
    assert not hasattr(SC, "_dangling") and not hasattr(SC, "LAST_LINE_MIN")


# ───────────────────────────── 되돌림 설명 ─────────────────────────────


def test_feedback_omits_record_only_items_and_labels_each_merged_part():
    src = "징역 3년 이상에 처한다. 경찰관은 사람을 조준할 때에는 가급적 대퇴부 이하를 향한다."
    bad = "징역 3년 초과에 처한다. 경찰관은 사람을 조준할 때 대퇴부 이하를 겨냥한다…"
    on = ALL_ON
    res = [
        r
        for r in RC.run(src, bad, legal=False, style="plain_language", on=on, speech_level="handa")
        if r.failed
    ]
    ids = {r.check for r in res}
    assert {"rp.numbers", "rp.hedges", "rp.fluency"} <= ids
    lines = RC.explain_failures(
        [{"check": r.check, "detail": r.detail} for r in res],
        src,
        bad,
        legal=False,
        style="plain_language",
        speech_level="handa",
    )
    j = "\n".join(lines)
    assert "[수치+경계어]" in j and "[끊긴 문장]" in j and "[한정어·권장어]" in j
    assert "rp." not in j, "검사 id 만 내보내지 않음"
    assert len(lines) <= 9 and sum(len(x) for x in lines) <= 1800
    # 탈락시키지 않는 갈래의 줄은 되돌림에 없음 — 기대 어체
    s2 = "경찰관은 신고를 받으면 출동한다. 현장을 보존한다. 증거를 수집한다. 신고를 접수한다."
    o2 = "경찰관은 신고를 받으면 출동합니다. 현장을 보존합니다. 증거를 수집합니다. 3개월 이내에 신고를 접수합니다."
    f2 = [
        r
        for r in RC.run(
            s2, o2, legal=False, style="plain_language", on=ALL_ON, speech_level="handa"
        )
        if r.failed
    ]
    j2 = "\n".join(
        RC.explain_failures(
            [{"check": r.check, "detail": r.detail} for r in f2],
            s2,
            o2,
            legal=False,
            style="plain_language",
            speech_level="handa",
        )
    )
    assert f2 and "기대 어체" not in j2


# ───────────────────────────── 다양성 record 모드 ─────────────────────────────


def test_diversity_check_record_mode_fails_only_exact_copy():
    src = "경찰관은 신고를 받으면 현장에 출동하여 사실을 확인하고 필요한 조치를 한다. " * 3
    near = "참고로 " + src
    dv_near = D.measure(src, near, "plain_language")
    assert dv_near.status == "below_floor"
    assert D.check(dv_near).failed  # enforce(기본)는 하한 미달을 탈락시킴
    rec = D.check(dv_near, mode="record")
    assert not rec.failed and rec.status == "skip" and rec.detail.startswith("하한 미달(기록만)")
    assert not rec.detail.startswith("기록만"), "판정 요약의 참고로 올리지 않음"
    exact = D.measure(src, src, "plain_language")
    assert (
        D.check(exact, mode="record").failed and D.check(exact).failed
    )  # 완전 복사는 두 모드 모두 탈락
    assert (
        D.check(
            D.measure(
                src,
                "전혀 다른 말로 문장을 구성하여 의미를 보존해 풀어 쓴 새 글이다. " * 4,
                "plain_language",
            ),
            mode="record",
        ).status
        == "pass"
    )


def _run_with_gen(tmp_path, monkeypatch, gen, **over):
    rows = [T.chunk_row("prec-9", 1, T.PREC_TEXT)]
    out = tmp_path / "output"
    c = T.make_chunks(out, "pilot-chunks", rows)
    r, b = T.make_registry(out), T.make_blocklist(out)
    pf = tmp_path / "p.json"
    pf.write_text(
        json.dumps(
            {
                "params": T.params(c, r, b, styles=["plain_language"], judge_probes=0, **over),
                "outputs": {"pieces": "rephrase-pilot", "units": "rephrase-pilot-units"},
            }
        ),
        encoding="utf-8",
    )
    with monkeypatch.context() as m:
        m.setenv("PMODEL_FAKE_KNOBS", json.dumps({"gen": "faithful", "judge": "pass"}))
        m.setattr(G.FakeEngine, "gen_text", gen)
        rc = cli.main(
            ["generate", "--params", str(pf), "--out", str(out), "--run-dir", str(tmp_path / "run")]
        )
    assert rc == 0
    return out


CHECKS_DIV = ["numbers", "modality", "fluency", "conditions", "hedges", "diversity"]


def near_copy(self, mode, src, seed=None):
    return src.rstrip() + " 참고로 위 내용은 같은 뜻이다."


def test_diversity_record_mode_adopts_below_floor_and_keeps_the_flag(tmp_path, monkeypatch):
    """enforce 는 근접 복사를 C1 탈락(below_floor)시키고, record 는 채택하되 하한 미달을 기록(below_floor 표지·measure)."""
    out_e = _run_with_gen(tmp_path / "e", monkeypatch, near_copy, fact_checks=CHECKS_DIV)
    _, _, le, _ = units_of(out_e)
    assert le[0]["status"] == "check_failed" and le[0]["reasons"] == ["rp.diversity"]
    assert le[0]["below_floor"] is True
    assert measures(out_e)["rephrase.effective_accept_rate"]["floor_mode"] == "enforce"

    out_r = _run_with_gen(
        tmp_path / "r", monkeypatch, near_copy, fact_checks=CHECKS_DIV, diversity_mode="record"
    )
    _, uj, lr, _ = units_of(out_r)
    ln = lr[0]
    assert ln["status"] == "generated", "하한 미달은 탈락이 아님"
    assert ln["diversity"]["status"] == "below_floor" and ln["below_floor"] is True
    assert ln["attempts"][0]["c1"]["rp.diversity"] == "skip" and not ln["attempts"][0]["c1_failed"]
    e = measures(out_r)["rephrase.effective_accept_rate"]
    assert e["generated"] == 1 and e["floor_met"] == 0 and e["rate"] == 0.0
    assert (
        e["below_floor_units"] == 1 and e["floor_mode"] == "record" and e["floor_enforced"] is False
    )
    assert postcheck_all(out_r) == ([], [])
    # 음성 대조: 장부에서 below_floor 표지를 지우면 사후 검사가 잡음
    p = RephraseParams.model_validate({"fact_checks": CHECKS_DIV, "diversity_mode": "record"})
    assert CK._diversity_problems(ln, p) == []
    probs = CK._diversity_problems({**ln, "below_floor": False}, p)
    assert probs and "below_floor 표지가 없음" in probs[0].message
    del uj


def test_diversity_record_mode_still_rejects_exact_copy(tmp_path):
    out, rc, _, log, _ = go(
        tmp_path, n=2, judge_probes=0, fact_checks=CHECKS_DIV, diversity_mode="record"
    )  # 기본 fake 엔진은 원문을 그대로 냄
    assert rc == 0, log
    _, _, lines, _ = units_of(out)
    for ln in lines:
        assert ln["status"] == "check_failed" and ln["reasons"] == ["rp.diversity"]
        assert ln["diversity"]["status"] == "exact_copy" and ln["below_floor"] is True
    assert postcheck_all(out) == ([], [])


def test_diversity_mode_default_keeps_old_params_hash_and_record_changes_key(tmp_path):
    out, rc, _, log, _ = go(tmp_path / "a", n=2, judge_probes=0)
    out2, rc2, _, log2, _ = go(tmp_path / "b", n=2, judge_probes=0, diversity_mode="enforce")
    assert rc == 0 and rc2 == 0, (log, log2)

    def mf(o):
        return json.loads(
            (T.art_dir(o, "rephrase", "rephrase-pilot-units") / "manifest.json").read_text()
        )

    assert mf(out)["params_hash"] == mf(out2)["params_hash"]
    out3, rc3, _, log3, _ = go(
        tmp_path / "c", n=2, judge_probes=0, fact_checks=CHECKS_DIV, diversity_mode="record"
    )
    out4, rc4, _, log4, _ = go(tmp_path / "d", n=2, judge_probes=0, fact_checks=CHECKS_DIV)
    assert rc3 == 0 and rc4 == 0, (log3, log4)
    k3 = units_of(out3)[2][0]["attempts"][0]["unit_key"]
    k4 = units_of(out4)[2][0]["attempts"][0]["unit_key"]
    # diversity_mode 는 같은 요청을 다시 보낼지·탈락시킬지만 바꾸는 검사 쪽 파라미터(GE38) — 첫 시도 요청 열쇠는 같고 검사기 판이 갈린다(재시도 글이 달라지는 길은 feedback_sha256·call_key 가 잡음)
    assert k3 == k4
    assert units_of(out3)[1]["checker_version"] != units_of(out4)[1]["checker_version"]


# ───────────────────────────── 판정 점검표·skill ─────────────────────────────


def test_judge_checklist_is_seven_items_and_keeps_the_knowledge_checks():
    assert (
        len(U.RJ_CHECKLIST_V3) == 7 and len(T.RJ_CHECKLIST_V2) == 13
    )  # 공용 V2 는 그대로(qagen 사본)
    props = U.JUDGE_SCHEMA["properties"]["checklist"]["items"]["properties"]["item"]
    assert props["enum"] == list(U.RJ_CHECKLIST_V3)
    body = G.load_skill(SKILLS, "rj-base").body
    assert all(f"`{i}`" in body for i in U.RJ_CHECKLIST_V3)
    assert not any(
        f"`{i}`" in body
        for i in (
            "list_items",
            "hedges_kept",
            "negation",
            "proviso",
            "no_added_structure",
            "no_format_artifacts",
        )
    )
    # 틀린 지식 점검(사실·세기·조건·법률 용어·인용 뒤 풀이·한정어)이 줄인 뒤에도 빠지지 않음
    for phrase in (
        "원문의 모든 문장·사실·항목",  # 사실
        "의무(하여야 한다)",  # 세기
        "정도어·완곡",
        "조건·요건·단서·한정어",  # 조건·한정어
        "급핸들",
        "법률 용어",  # 법률 용어
        "인용 뒤 풀이가 인용과 같은 뜻",  # 인용 뒤 풀이
        "「다만」 단서",
    ):
        assert phrase in body, phrase
    law = G.load_skill(SKILLS, "rj-law-verbatim").body
    assert sum(1 for ln in law.splitlines() if ln.startswith("- ")) == 3
    assert "인용마다 대 봅니다" in law and "한정어" in law and "조문 빠짐" in law


def test_judge_skills_per_stratum_after_pruning():
    assert sorted(p.name for p in SKILLS.iterdir() if p.name.startswith("rj-")) == [
        "rj-base",
        "rj-law-verbatim",
        "rj-src-kci",
        "rj-src-precedent",
    ]
    assert U.judge_skill_names("law") == ["rj-base", "rj-law-verbatim"]
    assert U.judge_skill_names("admrule") == ["rj-base", "rj-law-verbatim"]
    assert U.judge_skill_names("kci") == ["rj-base", "rj-src-kci"]
    assert U.judge_skill_names("precedent") == ["rj-base", "rj-src-precedent"]
    assert U.judge_skill_names("manual") == ["rj-base"] == U.judge_skill_names("textbook")
    for st in RT.STRATA_ALL:
        for n in U.judge_skill_names(st):
            assert (SKILLS / n / "SKILL.md").is_file(), n
    ver = {
        n: int(re.search(r"version: (\d+)", (SKILLS / n / "SKILL.md").read_text()).group(1))
        for n in ("rj-base", "rj-law-verbatim", "rj-src-kci", "rj-src-precedent")
    }
    assert ver == {"rj-base": 10, "rj-law-verbatim": 5, "rj-src-kci": 3, "rj-src-precedent": 3}


def test_item_feedback_labels_cover_every_checklist_item():
    for it in U.RJ_CHECKLIST_V3:
        assert it in RQ.ITEM_LABEL
        assert it in RQ.ITEM_FIX or it in RQ.ITEM_FIX_BY_STYLE
    assert set(RQ.ITEM_LABEL) == set(U.RJ_CHECKLIST_V3)


# ───────────────────────────── 법령 약칭 표 키 ─────────────────────────────


def test_law_name_table_reads_underscore_keys_and_old_keys():
    def row(src):
        return {"metadata": {"src": src}}

    t = RT.law_name_table(
        [
            row(
                {
                    "법령명_한글": "총포ㆍ도검ㆍ화약류 등의 안전관리에 관한 법률",
                    "법령명약칭": "총포화약법",
                }
            ),
            row({"법령명한글": "경찰관 직무집행법", "법령약칭명": "경직법"}),
            row({"법령명_한글": "도로교통법", "법령명약칭": ""}),
            row({"행정규칙명": "경찰 수사 규칙", "법령명약칭": "수사규칙"}),
        ]
    )
    assert t == {
        "총포화약법": "총포ㆍ도검ㆍ화약류 등의 안전관리에 관한 법률",
        "경직법": "경찰관 직무집행법",
        "수사규칙": "경찰 수사 규칙",
    }


def test_checker_digest_changes_and_common_files_untouched():
    assert FC.CHECKER_VERSION == "fc-10" and RC.RPCHECK_VERSION == "rc-1"
    assert SC.SENTCHECK_VERSION == "sc-2"
    assert CK.MEASURE_NAMES and "rephrase.effective_accept_rate" in CK.MEASURE_NAMES
