# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415
"""판 2.3(fc-5) 종단 시험 — 표 몫 건너뜀 · 쉬운 말 되돌림 피드백(지난 초안 포함) · check_draft 결과 · 사용자 메시지의 보존 목록.
envs/gen-agent 에서 fake 엔진으로(네트워크 없음)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import rephrase_testlib as T
from pmodel_rephrase import gencore as G
from pmodel_rephrase import rpreq as RQ
from pmodel_rephrase import rptypes as RT
from pmodel_rephrase._vendor.pmodel_gen import factcheck as FC
from test_generate import go, measures, postcheck_all, units_of

TABLE = "| 구분 | 금액 |\n| --- | --- |\n" + "\n".join(
    f"| 항목{i} | {i}00원 |" for i in range(1, 12)
)


# ───────────────────────────── 3 table_heavy ─────────────────────────────


def test_table_heavy_chunk_is_skipped_before_generation_and_counted(tmp_path):
    rows = [
        T.chunk_row("a", 1, TABLE),  # 표 100%
        T.chunk_row("b", 1, T.PREC_TEXT),  # 표 없음
        T.chunk_row(
            "c",
            1,
            "표 아래 설명 한 줄이다. 값은 3년 이상이다.\n" + TABLE[:80] + "\n" + T.PREC_TEXT * 2,
        ),
    ]
    out, rc, _, log, _ = go(tmp_path, rows=rows)
    assert rc == 0, log
    got = {ln["unit_id"].split("#")[0]: (ln["status"], ln["reasons"]) for ln in units_of(out)[2]}
    assert got["a"] == ("skipped", ["table_heavy"])
    assert got["b"][0] == "generated" and got["c"][0] == "generated"
    ms = measures(out)
    assert ms["rephrase.status"]["skipped"] == {"table_heavy": 1}
    assert ms["rephrase.ledger"]["dropped"] == {"skipped_table_heavy": 1}
    assert postcheck_all(out) == ([], [])
    # 건너뛴 단위는 모델을 부르지 않음
    assert not [c for c in units_of(out)[3] if (c["unit_id"] or "").startswith("a#")]


def test_table_heavy_boundary_is_strictly_more_than_half(monkeypatch):
    t = "가" * 10 + "\n" + "|" + "나" * 8 + "\n"  # 줄바꿈 포함 11자 / 10자 → 표 몫 10/21 < 0.5
    assert FC.table_share(t) < RT.TABLE_HEAVY_SHARE
    t2 = "가" * 5 + "\n" + "|" + "나" * 9 + "\n"
    assert FC.table_share(t2) > RT.TABLE_HEAVY_SHARE


# ───────────────────────────── 4 되돌림 피드백 ─────────────────────────────


def test_retry_feedback_is_plain_korean_with_previous_draft(tmp_path):
    out, rc, _, log, _ = go(
        tmp_path, n=1, knobs={"gen": ["drop_number", "faithful"], "judge": "pass"}
    )
    assert rc == 0, log
    _, _, lines, calls = units_of(out)
    ln = lines[0]
    assert len(ln["attempts"]) == 2 and ln["attempts"][0]["c1_failed"]
    gen1 = [c for c in calls if c["cell"] == "gen" and c["attempt"] == 1 and c["turn"] == 0][0]
    user = gen1["request"]["messages"][1]["content"]
    assert "[재시도 피드백]" in user
    assert "아래 지난 초안에서 지적된 곳만 고쳐 다시 내십시오(나머지는 그대로)." in user
    assert "<지난초안>" in user and "</지난초안>" in user
    assert "[숫자]" in user and "초안에 없습니다" in user and "원문의 '" in user
    fb = user.split("[재시도 피드백]", 1)[1].split("<원문>", 1)[0]
    assert "rp.numbers" not in fb, "검사 id 만 내보내지 않음"
    # 지난 초안은 시도 0 의 글(숫자 하나가 빠진 글)이고, 원문과 달라야 함
    draft = fb.split("<지난초안>\n", 1)[1].split("\n</지난초안>", 1)[0]
    assert draft and "<원문>" not in draft
    assert len(fb) < 2400


def test_feedback_of_without_env_keeps_legacy_shape():
    res = G.C1Result(
        {"rp.numbers": "fail"}, [{"check": "rp.numbers", "detail": "원문에만 {'3년': 1}"}]
    )
    s = RQ.feedback_of(res, SimpleNamespace(text="x"))
    assert "- rp.numbers: 원문에만" in s and "<지난초안>" not in s


def fake_env(**kw):
    p = SimpleNamespace(
        boundary_terms=None,
        speech_levels=None,
        fact_checks=["numbers", "polarity", "modality", "proviso", "fluency"],
        **kw,
    )
    env = SimpleNamespace(p=p, law_names={})
    env.enabled_checks = lambda: set(FC.CHECK_IDS)
    return env


def fake_unit(text: str, style: str = "explanatory", stratum: str = "precedent"):
    return SimpleNamespace(
        text=text,
        style=style,
        audience="officer",
        stratum=stratum,
        legal=stratum in RT.LEGAL_STRATA,
    )


def test_hard_failure_feedback_omits_draft_and_explains_in_korean():
    env, unit = fake_env(), fake_unit(T.PREC_TEXT)
    res = G.C1Result(
        {"c1.truncated": "fail"}, [{"check": "c1.truncated", "detail": "finish_reason = length"}]
    )
    s = RQ.feedback_of(res, SimpleNamespace(text="앞부분만"), env=env, unit=unit, text="앞부분만")
    assert "중간에 잘렸습니다" in s and "<지난초안>" not in s and "처음부터 다시" in s
    # 생각 샘은 초안을 함께 줘도 됨(글은 있음)
    res = G.C1Result(
        {"c1.think_leak": "fail", "rp.numbers": "fail"},
        [{"check": "c1.think_leak", "detail": "x"}, {"check": "rp.numbers", "detail": "y"}],
    )
    s2 = RQ.feedback_of(res, SimpleNamespace(text="글"), env=env, unit=unit, text="글")
    assert "생각 과정" in s2 and "<지난초안>" in s2


def test_feedback_is_bounded_even_with_huge_failures():
    src = " ".join(f"{i}0일 이내에 신고하여야 한다." for i in range(1, 80))
    env, unit = fake_env(), fake_unit(src)
    text = "관계없는 글이다."
    res = G.C1Result(
        {"rp.numbers": "fail", "rp.boundary_pairs": "fail", "rp.length_ratio": "fail"},
        [
            {"check": "rp.numbers", "detail": "x"},
            {"check": "rp.boundary_pairs", "detail": "x"},
            {"check": "rp.length_ratio", "detail": "x"},
        ],
    )
    s = RQ.feedback_of(res, SimpleNamespace(text=text), env=env, unit=unit, text=text)
    items = [x for x in s.split("\n") if x.startswith("- ")]
    assert len(items) <= 9
    assert sum(len(x) for x in items) <= 1500 + 300
    assert "[길이]" in s and "[숫자]" in s and "[수치+경계어]" in s


# ───────────────────────────── 4 check_draft ─────────────────────────────


def test_check_draft_tool_returns_plain_korean_problems():
    env = fake_env()
    unit = fake_unit("제5조 신고는 30일 이내에 하여야 한다. 다만, 예외가 있다.")
    tool = RQ.check_draft_tool(env, unit)
    bad = tool.fn({"text": "신고는 20일 안에 한다."})
    assert bad["passed"] is False and bad["problems"]
    j = "\n".join(bad["problems"])
    assert "30일" in j and "초안에 없습니다" in j and "[숫자]" in j
    assert "지적된 곳만 고쳐" in bad["안내"]
    assert not any("rp." in x for x in bad["problems"])
    good = tool.fn({"text": unit.text})
    assert good == {"passed": True, "problems": []}


def test_check_draft_uses_style_length_floor():
    src = "가" * 100 + "다. " + "나" * 100 + "라."
    for style, want in (("structured_summary", True), ("explanatory", False)):
        env = fake_env()
        unit = fake_unit(src, style=style)
        r = RQ.check_draft_tool(env, unit).fn({"text": "가" * 80})
        lens = [x for x in r.get("problems", []) if x.startswith("[길이]")]
        assert (not lens) is want, (style, r)


# ───────────────────────────── 5 보존 목록 ─────────────────────────────


def test_user_prompt_carries_checklist_and_it_is_deterministic():
    unit = SimpleNamespace(
        id="u#1",
        audience="officer",
        style="explanatory",
        text="제5조 신고는 30일 이내에 하여야 한다. 다만, 예외가 있다.",
    )
    a = RQ.user_prompt(unit, None)
    assert "<보존 목록>" in a and "30일 이내" in a and "제5조" in a and "단서" in a
    assert a.index("</원문>") < a.index("<보존 목록>") < a.index("구조 출력 도구")
    assert a == RQ.user_prompt(unit, None)
    plain = SimpleNamespace(id="u#2", audience="officer", style="explanatory", text="그냥 글이다.")
    assert "<보존 목록>" not in RQ.user_prompt(plain, None)


def test_checklist_reaches_the_model_call_and_changes_the_key(tmp_path):
    out, rc, _, log, _ = go(tmp_path, n=1)
    assert rc == 0, log
    _, _, lines, calls = units_of(out)
    g0 = [c for c in calls if c["cell"] == "gen" and c["turn"] == 0][0]
    user = g0["request"]["messages"][1]["content"]
    block = user.split("<보존 목록>", 1)[1].split("</보존 목록>", 1)[0]
    assert "6개월" in block and "2020. 3. 1" in block and "- 값:" in block
    assert "기각" not in block, "목록은 값·꼴만 — 원문 문장을 옮기지 않음"
    json.dumps(lines[0])  # 직렬화 가능
