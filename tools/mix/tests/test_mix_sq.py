# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 음성 대조 출력을 보고에 붙임
"""mix 지시학습 섞기 거름 규칙 넷 sq-1(지시학습 원재료 감사 2026-11-25 §7 — pmodel_mix.sftfilter) — 구현자 최소 자기 시험.

① 순수 함수(외국 문자·구간 답 근거·부칙 질문) ② 끈 실행(기본값) = 옛 거동(본문에 칸 없음·사유 0·measure 재지 않음)
③ 켠 실행: 사유별 빠짐 = 적중 = measure = 장부, 산출에 적중 0 ④ 설정 오타 시작 전 거부(표본 실행은 measure 로만)
⑤ 음성 대조: 끈 산출을 켠 설정으로 사후 검사하면 잡힘 · measure 를 고치면 잡힘.
계약·골든·음성 대조의 본 시험은 test-engineer 몫.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
import sft_fixture as S
from pmodel_mix import sftfilter as SQ
from pmodel_mix import sftmix
from pmodel_mix._vendor import manifest as M
from pmodel_mix.shards import iter_shards

#: 저장소 config 의 실키 가운데 sft_fixture 배선(WIRING)에 없는 셋 — 시험 재료의 끈 값으로 맞춤(HEAD 의 기존 sft 시험 실패와 같은 원인, 보고함)
BASE_OVER: dict[str, Any] = {
    "sft.mix.police_share_extra_targets": [],
    "sft.mix.police_statute_ids_path": None,
    "sft.mix.police_statute_ids_sha256": None,
}
ON: dict[str, Any] = {
    "sft.mix.excluded_tasks": {"law": ["reference_articles"]},
    "sft.mix.drop_foreign_script": True,
    "sft.mix.drop_span_answer_not_in_rationale": True,
    "sft.mix.addenda_question_sources": ["admrul"],
}
PARAM_OF = {
    "sft.mix.excluded_tasks": "excluded_tasks",
    "sft.mix.drop_foreign_script": "drop_foreign_script",
    "sft.mix.drop_span_answer_not_in_rationale": "drop_span_answer_not_in_rationale",
    "sft.mix.addenda_question_sources": "addenda_question_sources",
}


# ───────────────────────────── ① 순수 함수 ─────────────────────────────


def test_foreign_script_rules() -> None:
    fs = SQ.foreign_script
    assert fs("지문", "생산량이记载되어 있다.\n답: 예")  # 사용자 턴에 한자 없음
    assert fs("문서 名稱", "생산이记载되어 있다.\n답: 예")  # 지문에 한자가 있어도 지문에 없는 글자
    assert fs("지문", "시기について 규정한다.\n답: A")  # 가나
    assert not fs("지문", "조정소득금액이 음수이면 영(零)으로 처리한다.\n답: B")  # 괄호 속 병기
    assert not fs("지문", "甲이 신고한 토지의 양도가액이다.\n답: 판단: 긍정")  # 당사자 표지
    assert not fs("지문", "관리・감독 의무를 가진다.\n답: 연수책임자")  # 가운뎃점만
    assert not fs(
        "隆熙 연호", "삼림법(隆熙 2.1.21.)에 근거한다.\n답: 삼림법"
    )  # 사용자 턴에 같은 글자
    assert not fs(
        "지문", "삼림법에 근거한다.\n답: 삼림법 (隆熙 2.", "삼림법 (隆熙 2."
    )  # 원 정답 글
    assert fs("지문", "공포(公布)한 뒤 시행记载.\n답: 예")  # 병기는 지워도 남은 혼입은 잡음


def test_span_answer_in_rationale() -> None:
    ok = SQ.span_answer_in_rationale
    assert ok("근로자 실수령액은 62,961,970원이다.\n답: 62961970원")  # 쉼표·공백 정규화
    assert ok("「체인사업 법률제정」이 26.7%다.\n답: 체인사업 법률제정")
    assert not ok("비중은 25.7%이다.\n답: 5.8")  # 근거와 다른 값
    assert not ok("답: 대학로 마로니에공원")  # 근거 없음
    assert not ok("근거만 있고 답 줄이 없음")


def test_addenda_question() -> None:
    aq = SQ.addenda_question
    assert aq("이 규칙의 각 부칙은 언제부터 시행되는지 그 기준은 무엇입니까?")
    assert aq("법 부 칙 제11조에서 말하는 때는 언제입니까?")
    assert aq("이 훈령의 시행일은 언제입니까?")
    assert not aq("범죄인 인도법상 결정의 효력 발생 시점은 언제입니까?")
    assert not aq("경찰관 직무집행법의 목적은 무엇입니까?")


# ───────────────────────────── 재료 ─────────────────────────────


def _rw(rec: dict[str, Any], answer: str, response: str) -> dict[str, Any]:
    """다시 쓴 기록 꼴(respgen) — meta.rewrite.applied 참·응답 = 근거 + 답 줄."""
    r = copy.deepcopy(rec)
    r["messages"][-1]["content"] = response
    r["meta"]["qa"]["answer"] = answer
    r["meta"]["rewrite"] = {"applied": True, "prompt_ref": "rw-1"}
    return r


def extra_rows() -> list[dict[str, Any]]:
    rows = []
    # excluded_task 셋(law · reference_articles)
    for n in range(3):
        r = S.sft_record("law", 300 + n)
        r["task_name"] = "reference_articles"
        rows.append(r)
    # foreign_script 셋 + 통과 둘(병기 · 다시 쓰지 않은 원 응답의 한자)
    for n in range(3):
        rows.append(
            _rw(S.sft_record("law", 310 + n), "예", f"조문 {n} 이 그 내용을记载하고 있다.\n답: 예")
        )
    rows.append(_rw(S.sft_record("law", 313), "B", "음수이면 영(零)으로 처리한다.\n답: B"))
    rows.append(S.sft_record("law", 314, a="판결요지 원문 甲은 乙의 대리인이다(公示)."))
    # span 둘 + 통과 하나(aihub_mrc016 · form span)
    for n in range(2):
        rows.append(
            _rw(
                S.sft_record("aihub_mrc016", 320 + n, family="reading", form="span"),
                "40",
                "글에서는 그 값을 35라고 적었다.\n답: 40",
            )
        )
    rows.append(
        _rw(
            S.sft_record("aihub_mrc016", 322, family="reading", form="span"),
            "40",
            "글에서 그 값은 40이다.\n답: 40",
        )
    )
    # addenda_question 둘 + 통과 하나(admrul)
    rows.append(S.sft_record("admrul", 330, q="이 규칙의 각 부칙은 언제부터 시행됩니까?"))
    rows.append(S.sft_record("admrul", 331, q="이 훈령의 시행일은 언제입니까?"))
    rows.append(S.sft_record("admrul", 332, q="이 규칙에서 정한 보고 의무는 무엇입니까?"))
    return rows


EXPECT = {
    "excluded_task": 3,
    "foreign_script": 3,
    "span_answer_not_in_rationale": 2,
    "addenda_question": 2,
}


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> S.World:
    return S.World(tmp_path_factory.mktemp("sq"), human_extra=extra_rows())


def params(w: S.World, on: dict[str, Any] | None = None, **kw: Any) -> dict[str, Any]:
    v = S.config_views({**BASE_OVER, **(on or {})})
    p = w.params(v)
    for k, val in (on or {}).items():
        p[PARAM_OF[k]] = copy.deepcopy(val)
    p.update(kw)
    return p


def _meas(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def _ids(d: Path) -> set[str]:
    return {r["id"].split("~r")[0] for r in iter_shards(d / "records")}


@pytest.fixture(scope="module")
def off_run(world: S.World) -> Path:
    rc, st, err = S.run_sft(world, world.root / "run-off", params(world))
    assert rc == 0, err
    return world.out / st["mixed"]


@pytest.fixture(scope="module")
def on_run(world: S.World) -> Path:
    rc, st, err = S.run_sft(world, world.root / "run-on", params(world, ON), name="sft-mixed-on")
    assert rc == 0, err
    return world.out / st["mixed"]


# ───────────────────────────── ② 끈 실행 ─────────────────────────────


def test_off_is_old_behaviour(off_run: Path) -> None:
    m = _meas(off_run)
    led = m["mix.sft_ledger"]["dropped"]
    assert all(led[k] == 0 for k in SQ.REASONS)
    f = m["mix.sft_filters"]
    assert f["applied"] is False
    assert all(v is None for v in f["subject"].values())
    assert all(v is None for v in f["hits"].values())
    body = M.read_resolved_config(off_run / M.RESOLVED_CONFIG_NAME)["body"]
    assert not set(SQ.PARAMS) & set(body["params"]), (
        "끈 규칙은 실행 본문에 적지 않음(옛 판 본문 바이트)"
    )


# ───────────────────────────── ③ 켠 실행 ─────────────────────────────


def test_on_drops_by_reason(world: S.World, on_run: Path) -> None:
    m = _meas(on_run)
    f = m["mix.sft_filters"]
    led = m["mix.sft_ledger"]
    assert f["applied"] is True
    assert f["hits"] == EXPECT, f["hits"]
    assert f["dropped"] == EXPECT
    assert {k: led["dropped"][k] for k in SQ.REASONS} == EXPECT
    assert led["in"] == led["selected"] + led["not_selected"] + sum(led["dropped"].values())
    assert f["dropped_by_source_task"]["excluded_task"] == {"law": {"reference_articles": 3}}
    assert f["subject"]["span_answer_not_in_rationale"] == 3
    assert f["subject"]["addenda_question"] == sum(
        1 for r in world.human_rows if r["meta"]["source"] == "admrul"
    )
    out = _ids(on_run)
    gone = {
        "sft:law:0300", "sft:law:0301", "sft:law:0302",
        "sft:law:0310", "sft:law:0311", "sft:law:0312",
        "sft:aihub_mrc016:0320", "sft:aihub_mrc016:0321",
        "sft:admrul:0330", "sft:admrul:0331",
    }  # fmt: skip
    assert not gone & out
    print("켠 실행 measure mix.sft_filters:", json.dumps(f, ensure_ascii=False))


def test_on_off_same_otherwise(off_run: Path, on_run: Path) -> None:
    """켜도 앞 거름(원천·보존·차단) 셈은 그대로 — 규칙 넷이 그 뒤에 있음."""
    a, b = _meas(off_run)["mix.sft_ledger"]["dropped"], _meas(on_run)["mix.sft_ledger"]["dropped"]
    for k in ("excluded_source", "exclude_doc_v01", "registered_unit_v01", "blocklist"):
        assert a[k] == b[k], k


# ───────────────────────────── ④ 설정 오타 ─────────────────────────────


def test_unknown_task_rejected_full_but_measured_in_sample(world: S.World) -> None:
    on = {"sft.mix.excluded_tasks": {"law": ["no_such_task"], "nowhere": ["x"]}}
    rc, st, _err = S.run_sft(world, world.root / "run-typo", params(world, on), precheck_only=True)
    assert rc == 2 and st is not None
    items = [x["item"] for x in st.get("failures") or []]
    msgs = [x["message"] for x in st.get("failures") or []]
    assert st["error_type"] == "param_invalid" and "params.sft_filters_known" in items, st
    print("음성 대조(오타 거부):", msgs[0])
    rc2, st2, err2 = S.run_sft(world, world.root / "run-typo-sample", params(world, on, limit=400))
    assert rc2 == 0, err2
    um = _meas(world.out / st2["mixed"])["mix.sft_filters"]["unmatched"]
    assert um["excluded_tasks"] == ["law/no_such_task", "nowhere/x"]


# ───────────────────────────── ⑤ 음성 대조 ─────────────────────────────


def test_negative_postcheck_off_artifact_with_on_params(world: S.World, off_run: Path) -> None:
    """끈 산출을 켠 설정으로 사후 검사 — 산출에 남은 적중과 measure 어긋남을 잡아야 함."""
    p = params(world, ON)
    body_p = json.loads(json.dumps(p))
    probs = sftmix.postcheck(off_run, out=world.out, params_raw=body_p)
    names = [n for n, _m in probs]
    print(
        "음성 대조(끈 산출 + 켠 설정):",
        [m for n, m in probs if n == "mix.sft_filters_residual"][:3],
    )
    assert names.count("mix.sft_filters_residual") >= 2
    assert any("산출에 남음" in m for _n, m in probs)


def test_negative_postcheck_tampered_measure(world: S.World, on_run: Path) -> None:
    m = _meas(on_run)
    assert not [
        x
        for x in sftmix.postcheck(on_run, out=world.out, measures=m)
        if x[0] == "mix.sft_filters_residual"
    ]
    bad = copy.deepcopy(m)
    bad["mix.sft_filters"]["dropped"]["foreign_script"] = 2
    probs = [
        x
        for x in sftmix.postcheck(on_run, out=world.out, measures=bad)
        if x[0] == "mix.sft_filters_residual"
    ]
    print("음성 대조(measure 고침):", probs[:2])
    assert probs
