# SPDX-License-Identifier: Apache-2.0
"""판 3.7 사후 정답 검사 `qg.answer_shape`(D2-0513 「(가)」) — 규칙마다 양성·음성 합성 예, run 끝 탈락 배선, 장부 재생 재거름(보낸 호출 0).

규칙의 출처는 감사 일치 결함(audit25 M015·M023·M045·M061·M068·M080·M089·M118, audit21 M113)이고, 음성 예는 매뉴얼 대량 산출에서
처음 규칙이 잘못 잡았던 정상 문항(「그래서5,280 피트」·「한 차례만 연임」·「오단속률 0%」·「항공기정비업을 등록한 업체」)이다."""

from __future__ import annotations

import json

import qagen_testlib as T
from pmodel_qagen import qgpost as P


def shape(form, q, chunk, span, *, legal=False):
    start = chunk.index(span)
    return P.rule_names(
        P.answer_shape(
            form=form,
            question=q,
            span=span,
            chunk=chunk,
            start=start,
            end=start + len(span),
            legal=legal,
        )
    )


# ── 규칙마다 양성·음성


def test_generic_answer():
    c = "업데이트하는 것이다. 관련 자료는 국토안보부와 연방수사국에서 요청되는 국가정보요구서를 포함한다."
    assert shape("span_question", "국가정보요구서를 포함하는 것은 무엇입니까?", c, "관련 자료") == [
        "generic_answer"
    ]
    c2 = "핵심기능이란 특정기관이 수행하는 핵심공적기능을 말한다."
    assert (
        shape(
            "span_question", "특정기관이 수행하는 핵심공적기능을 무엇이라고 합니까?", c2, "핵심기능"
        )
        == []
    )


def test_one_count_answer():
    c = "또 한 가지 잘못된 생각은 심리검사가 영향이 없다는 것이다."
    assert shape("value_question", "몇 가지 잘못된 생각입니까?", c, "한 가지") == [
        "one_count_answer"
    ]
    law = "위촉위원의 임기는 2년으로 하며, 한 차례만 연임할 수 있다."
    assert shape("value_question", "몇 차례 연임할 수 있습니까?", law, "한 차례") == []
    lim = "설치 차단을 한번만 허용하고 진행한다."
    assert shape("value_question", "몇 번 허용합니까?", lim, "한번") == [], (
        "뒤에 「만」 = 한정 규정"
    )
    one = "상대방이 한 명의 대상자에게 동시에 사용하여서는 아니 된다."
    assert shape("value_question", "몇 명입니까?", one, "한 명", legal=True) == [], (
        "법령·행정규칙은 보지 않음"
    )


def test_answer_repeats_question():
    c = "(1) 해산명령은 종결선언요청, 자진해산요청과 구별된다. 해산명령을 할 때에는"
    q = "해산명령은 종결선언요청, 자진해산요청과 구별된다고 정한 내용은 무엇입니까?"
    assert shape("reverse_question", q, c, "종결선언요청, 자진해산요청과 구별된다") == [
        "answer_repeats_question"
    ]
    c2 = "5. “항공기정비업체”란 「항공사업법」 제42조에 따라 항공기정비업을 등록한 업체를 말한다."
    q2 = "「항공사업법」 제42조에 따라 항공기정비업을 등록한 업체를 무엇이라고 합니까?"
    assert shape("span_question", q2, c2, "항공기정비업체") == [], "구절 질문은 C1 몫·통째 포함만"


def test_glued_number():
    c = "0 DSLR 카메라380 사람의 눈과 똑같다."
    assert shape("value_question", "몇 nm까지 감지합니까?", c, "380") == ["glued_number"]
    c2 = "통행권에서 형광염료 시약인 1.2IND 채취해서 연구가 필요하다."
    assert shape("value_question", "시약인 1.2IND의 숫자 부분은 무엇입니까?", c2, "1.2") == [
        "glued_number"
    ]
    ok = "유럽에서 같다고 정하게 되었다. 그래서5,280 피트를 킬로미터로 바꾼다."
    assert shape("value_question", "1마일은 몇 피트입니까?", ok, "5,280") == [], (
        "띄어 쓴 단위가 뒤에 있음"
    )
    ok2 = "포화교통량이라고 하며 위의 예인 3,000vphg 가 여기에 해당된다."
    assert shape("value_question", "몇 vphg 입니까?", ok2, "3,000") == []


def test_period_dropped():
    c = "결과물을 테러정보관리시스템에 등재(월 2회 이상) 한다."
    assert shape("value_question", "등재하는 횟수는 어떻게 됩니까?", c, "2회 이상") == [
        "period_dropped"
    ]
    assert shape("value_question", "매월 등재하는 횟수는 어떻게 됩니까?", c, "2회 이상") == []
    c2 = "정기회의 : 지역경찰관서별 분기1회 개최"
    assert shape("value_question", "분기에 몇 회 개최됩니까?", c2, "1회") == []


def test_example_value():
    c = "다만, 조치기간(ex. 사회봉사 0시간, 출석정지 0일 등)에 대한 공통된 기준은 없다."
    assert shape("value_question", "출석정지 기간은 몇 일입니까?", c, "0일") == ["example_value"]
    c2 = "- 제0내무반 총원 00명 사고 0명 현원 00명"
    assert shape("value_question", "총원은 몇 명입니까?", c2, "00명") == ["example_value"]
    ok = "무인영상장비(속도측정오차율 ±5%이하, 오단속률0%, 오인식률 2%미만)"
    assert shape("value_question", "오단속률은 얼마입니까?", ok, "0%") == [], "0 하나는 진짜 값"
    ok2 = "### 기타소득세 계산 방법 예시\n\n강사료는 소득금액에서 60% 공제한다."
    assert shape("value_question", "몇 퍼센트를 공제합니까?", ok2, "60%") == [], (
        "머리글 「예시」는 보지 않음"
    )


def test_cut_before_predicate():
    c = "5. “표기시행”이란 자동차의 차대번호를 차대에 표기하는 행위를 말한다."
    assert shape(
        "reverse_question",
        "표기시행이란 무엇입니까?",
        c,
        "자동차의 차대번호를 차대에 표기하는 행위를",
    ) == ["cut_before_predicate"]
    assert (
        shape(
            "reverse_question",
            "표기시행이란 무엇입니까?",
            c,
            "자동차의 차대번호를 차대에 표기하는 행위",
        )
        == []
    )


def test_application_and_truefalse_are_not_checked():
    c = "또 한 가지 잘못된 생각은 이것이다."
    assert shape("application", "충족합니까?", c, "한 가지") == []
    assert shape("truefalse", "진술", c, "한 가지") == []


# ── run 끝 배선 · 재거름(장부 재생)

TEXT = (
    "# 심리 면담 매뉴얼\n\n## 면담\n\n"
    "또 한 가지 잘못된 생각은 심리검사가 피검자에게 영향을 주지 않는다는 것이다. "
    "면담자는 조사를 마친 뒤 결과를 30일 이내에 보고하여야 한다.\n\n"
    "## 정의\n\n"
    "1. “표기시행”이란 자동차의 차대번호를 차대에 표기하는 행위를 말한다.\n"
    "2. “관련 자료”란 분석 대상 기관이 낸 문서를 말한다.\n"
)
FORMS = {"manual": ["value_question", "reverse_question", "span_question"]}


def _first(tmp_path):
    out = tmp_path / "output"
    rows = [
        T.chunk_row("man-x", 1, TEXT, source="police_manual_md", stratum="manual", kind="manual")
    ]
    c = T.make_chunks(out, "pilot-chunks", rows)
    base = T.params(
        c, T.make_registry(out, []), T.make_blocklist(out, []), forms=FORMS, judge_probes=2
    )
    rc, _st, log = T.run(
        "generate", base, out, tmp_path / "r1", outputs={"items": "qa-a", "units": "qa-a-units"}
    )
    assert rc == 0, log
    return out, base


def test_run_end_drop_after_judge_and_replay_refilter_sends_nothing(tmp_path):
    out, base = _first(tmp_path)
    ua = T.art_dir(out, "qagen", "qa-a-units")
    lines = {ln["unit_id"]: ln for ln in T.rows(ua, "units") if ln.get("kind") == "slot"}
    dropped = {u: ln for u, ln in lines.items() if ln["reasons"] == ["qg.answer_shape"]}
    assert {tuple(ln["answer_shape"]["rules"]) for ln in dropped.values()} == {
        ("generic_answer",),
        ("one_count_answer",),
    }
    for (
        ln
    ) in dropped.values():  # 판정을 통과한 뒤 run 끝에서 내림 — 요청은 사후 검사가 없을 때와 같다
        assert ln["status"] == "check_failed" and ln["stage"] == "c1"
        assert (ln.get("c2") or {}).get("outcome") == "pass" and ln["piece_ids"] == []
    calls = {r["unit_id"] for r in T.rows(ua, "calls") if r["cell"] == "judge"}
    assert set(dropped) <= calls, "내린 자리도 판정 호출이 장부에 있음"
    items = T.rows(T.art_dir(out, "qagen", "qa-a"), "records")
    assert items and not {x["meta"]["gen"]["slot_id"] for x in items} & set(dropped)
    ms = json.loads((ua / "measures.json").read_text(encoding="utf-8"))
    assert (
        ms["qagen.answer_shape"]["dropped"] == 2
        and ms["qagen.reasons"]["c1"]["qg.answer_shape"] == 2
    )
    # 재거름 — 같은 파라미터 + engine replay·judge_probes 0, reuse = 위 장부
    rc, _st, log = T.run(
        "generate",
        {**base, "engine": "replay", "reuse": T.ref_of(out, ua), "judge_probes": 0},
        out,
        tmp_path / "r2",
        outputs={"items": "qa-b", "units": "qa-b-units"},
        knobs={"die_after_sent": 0},
    )
    assert rc == 0, log
    ub = T.art_dir(out, "qagen", "qa-b-units")
    mb = json.loads((ub / "measures.json").read_text(encoding="utf-8"))
    assert mb["qagen.calls"]["sent"] == 0 and mb["qagen.judge_probe"] is None
    ib = T.rows(T.art_dir(out, "qagen", "qa-b"), "records")
    strip = ("engine", "unit_key", "gencore", "pack")
    norm = [
        {
            **x,
            "meta": {
                **x["meta"],
                "gen": {k: v for k, v in x["meta"]["gen"].items() if k not in strip},
            },
        }
        for x in (*items, *ib)
    ]
    assert norm[: len(items)] == norm[len(items) :], "재거름 산출 = 같은 문항(엔진 칸 빼고)"
