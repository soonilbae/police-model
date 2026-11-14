# SPDX-License-Identifier: Apache-2.0
"""**가짜 두 단계 묶음 엔진 시험**(엔진 설계 §E9.2 단계 5 의 예행 — GE49): 엔진을 고치지 않고 새 생성기(SFT 류 질문 → 응답)가 단계별 검사·고쳐 쓰기·후보 고르기를 쓸 수 있다.

묶음 파일은 임시 폴더(`packkit`)에, 플러그인은 이 시험 모듈 안에 있다. 엔진 정본·도구 폴더는 한 줄도 건드리지 않는다.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import packkit
import pytest
from conftest import ScriptEngine, make_ledger, run
from pmodel_gen import GENCORE_VERSION, keys
from pmodel_gen import pack as P
from pmodel_gen import packflow as PF
from pmodel_gen import registry as R
from pmodel_gen.errors import GenError, TransportFailure

# ───────────── 이 생성기의 코드 플러그인(엔진 밖) ─────────────
REG = R.Registry()
RECORDED: list = []


@REG.register("units", "t.units", version=1)
def units(*a, **k):  # 이 시험은 단위를 직접 만들어 돌림
    return []


@REG.register("assign", "t.assign", version=1)
def assign(unit, seed, params):
    return {"stratum": unit.stratum}


@REG.register("context", "t.context", version=1)
def context(unit, axes, params):
    return {"title": str(unit.meta.get("title", ""))}


@REG.register("check", "t.q_has_mark", version=1)
def q_has_mark(draft, unit, axes, args):
    return PF.CheckOne("t.q_has_mark", "?" in draft.text, {"text": draft.text})


@REG.register("check", "t.q_len", version=1, reads_params=["min_len"])
def q_len(draft, unit, axes, args):
    return PF.CheckOne("t.q_len", len(draft.text) >= args["min_len"], {"min": args["min_len"]})


@REG.register("check", "t.a_short", version=1)
def a_short(draft, unit, axes, args):
    return PF.CheckOne("t.a_short", len(draft.text) <= 10, {"len": len(draft.text)})


@REG.register("feedback", "t.feedback", version=1)
def feedback(draft, report, unit, axes):
    names = ",".join(c.check for c in report.failed)
    return f"[재시도] {names} 탈락 — 지난 글: {draft.text}"


@REG.register("select", "t.select", version=1)
def select(cands, unit):
    return [(-len(c.text),) for c in cands]  # 긴 글 먼저(정렬 열쇠 — 작을수록 먼저)


@REG.register("record", "t.record", version=1)
def record(outcome, unit, results, params):
    RECORDED.append(outcome.unit_id)
    return [{"id": unit.id, "q": results["question"].text, "a": results["answer"].text}]


# ───────────── 도우미 ─────────────


def mkrt(
    tmp_path, replies, *, n=1, min_len=2, fact_checks=("t.q_len",), pack_yaml=None, engine=None
):
    root = packkit.write_pack(tmp_path / "pack", **({"pack_yaml": pack_yaml} if pack_yaml else {}))
    params = SimpleNamespace(n_candidates=n, min_len=min_len, fact_checks=list(fact_checks))
    pk = P.load_pack(root, engine_version=GENCORE_VERSION, param_names=tuple(vars(params)))
    eng = engine or ScriptEngine(replies)
    ledger = make_ledger(eng)
    plugins = REG.resolve(pk)
    base = keys.unit_key_base(
        tool="t",
        pack=pk.identity(),
        plugins=plugins.request_descriptors(),
        gencore={"version": GENCORE_VERSION},
        harness={},
        roles={},
        params={},
        base_seed=7,
    )
    rt = PF.PackRuntime(
        tool="t",
        pack=pk,
        flow=P.resolve_refs(pk, params)["flow"],
        plugins=plugins,
        params=params,
        ledger=ledger,
        sampling={"temperature": 0.0, "max_tokens": 64},
        extra_body={},
        unit_key=lambda u, a: keys.unit_key_fn(
            base, unit_id=u.id, chunk_sha256=u.sha256, assignment=a
        ),
    )
    return rt, eng, ledger


UNIT = PF.PackUnit("u1", "sha-u1", "원문 글입니다", stratum="law", meta={"title": "제목"})


def cells(ledger):
    return [(r["cell"], r["attempt"]) for r in ledger.records]


# ───────────── 시험 ─────────────


def test_two_steps_run_in_order_with_step_cells_and_feed_forward(tmp_path):
    RECORDED.clear()
    rt, eng, ledger = mkrt(
        tmp_path, [packkit.structured(text="무엇입니까?"), packkit.structured(answer="답")]
    )
    out = run(PF.run_pack_unit(rt, UNIT))
    assert out.status == "generated" and out.text == "답"
    assert out.extra["steps"] == {"question": "무엇입니까?", "answer": "답"}
    assert out.extra["records"] == [{"id": "u1", "q": "무엇입니까?", "a": "답"}] and RECORDED == [
        "u1"
    ]
    assert cells(ledger) == [("gen.question", 0), ("gen.answer", 0)], (
        "단계가 둘이면 호출 칸 이름이 gen.<단계>"
    )
    q_req, a_req = (r["request"] for r in ledger.records)
    # 단계 1 요청: 이어 붙인 skill 두 개(base·src-law)·맥락 자리(제목)·구조 출력 스키마(파일 객체 그대로)
    assert (
        q_req["messages"][0]["content"] == "지시\n\n지시"
        and "제목: 제목" in q_req["messages"][1]["content"]
    )
    assert (
        q_req["response_format"]["json_schema"]["name"] == "QuestionOut"
        and q_req["response_format"]["json_schema"]["schema"] == packkit.QUESTION_SCHEMA
    )
    # 단계 2 요청: 앞 단계 결과가 프롬프트 자리로, 다른 compose(base·ans)·다른 스키마
    assert "질문: 무엇입니까?" in a_req["messages"][1]["content"]
    assert a_req["response_format"]["json_schema"]["schema"] == packkit.ANSWER_SCHEMA
    assert q_req["seed"] != a_req["seed"], "단계마다 칸 이름이 달라 시드가 겹치지 않음"
    assert out.attempts[0]["step"] == "question" and out.attempts[1]["step"] == "answer"


def test_step_check_failure_rewrites_with_feedback_plugin_then_passes(tmp_path):
    rt, eng, ledger = mkrt(
        tmp_path,
        [
            packkit.structured(text="물음표 없음"),
            packkit.structured(text="이제 됩니까?"),
            packkit.structured(answer="네"),
        ],
    )
    out = run(PF.run_pack_unit(rt, UNIT))
    assert out.status == "generated"
    assert cells(ledger) == [("gen.question", 0), ("gen.question", 1), ("gen.answer", 0)], (
        "고쳐 쓰기는 그 단계의 attempt 만 올린다 — 다음 단계는 새로 시작"
    )
    second = ledger.records[1]["request"]["messages"][1]["content"]
    assert "[재시도] t.q_has_mark 탈락 — 지난 글: 물음표 없음" in second, (
        "피드백 플러그인 글이 새 요청에 들어감(대화 이어 붙이기 아님)"
    )
    assert len(ledger.records[1]["request"]["messages"]) == 2
    a0 = out.attempts[0]
    assert (
        a0["attempt"] == 0
        and a0["c1_failed"][0]["check"] == "t.q_has_mark"
        and out.attempts[1]["attempt"] == 1
    )


def test_second_step_failure_after_rewrite_is_check_failed_with_step_and_first_step_not_rerun(
    tmp_path,
):
    rt, eng, ledger = mkrt(
        tmp_path,
        [
            packkit.structured(text="무엇입니까?"),
            packkit.structured(answer="아주아주아주긴응답입니다"),
            packkit.structured(answer="여전히너무긴응답입니다"),
        ],
    )
    out = run(PF.run_pack_unit(rt, UNIT))
    assert out.status == "check_failed" and out.stage == "c1" and out.reasons == ["t.a_short"]
    assert out.extra["step"] == "answer" and out.text is None
    assert cells(ledger) == [("gen.question", 0), ("gen.answer", 0), ("gen.answer", 1)], (
        "앞 단계는 다시 돌리지 않음"
    )
    assert "records" not in out.extra


def test_form_parse_is_builtin_c1_and_rewrite_once_only(tmp_path):
    bad = {
        "choices": [
            {"message": {"role": "assistant", "content": "JSON 아님"}, "finish_reason": "stop"}
        ]
    }
    rt, eng, ledger = mkrt(tmp_path, [bad, bad])
    out = run(PF.run_pack_unit(rt, UNIT))
    assert (
        out.status == "check_failed" and out.reasons == ["c1.form_parse"] and len(eng.bodies) == 2
    ), "재시도는 정확히 한 번(R1 = 1)"


def test_modes_come_from_params_record_only_checks_do_not_fail(tmp_path):
    """`t.q_len` 은 파라미터 fact_checks 에 든 때만 탈락 — 아니면 기록만(모드는 묶음이 아니라 파라미터가 정함 §E4.3)."""
    rt, eng, ledger = mkrt(
        tmp_path,
        [packkit.structured(text="짧다?"), packkit.structured(answer="네")],
        min_len=99,
        fact_checks=(),
    )
    out = run(PF.run_pack_unit(rt, UNIT))
    assert out.status == "generated"
    rt2, _, _ = mkrt(
        tmp_path / "b", [packkit.structured(text="짧다?")] * 2, min_len=99, fact_checks=("t.q_len",)
    )
    out2 = run(PF.run_pack_unit(rt2, UNIT))
    assert out2.status == "check_failed" and out2.reasons == ["t.q_len"]


def test_candidates_first_attempt_only_rank_is_failed_count_then_select_key_then_number(tmp_path):
    """n = 2 — 후보 0 은 배정 글 그대로·후보 1 은 `#c1` 시드. 순위 = (탈락 수, select 열쇠 튜플, 후보 번호) 〔GE7·GE32〕."""
    rt, eng, ledger = mkrt(
        tmp_path,
        [
            packkit.structured(text="짧은?"),
            packkit.structured(text="더 긴 질문입니까?"),
            packkit.structured(answer="네"),
            packkit.structured(answer="네"),
        ],
        n=2,
    )
    out = run(PF.run_pack_unit(rt, UNIT))
    assert out.status == "generated" and out.extra["steps"]["question"] == "더 긴 질문입니까?", (
        "둘 다 통과 → select 열쇠(긴 글 먼저)가 고름"
    )
    q = [r for r in ledger.records if r["cell"] == "gen.question"]
    assert len(q) == 2 and q[0]["request"]["seed"] != q[1]["request"]["seed"]
    # 탈락 수가 먼저 — 긴 글이어도 검사에 걸리면 짧은 통과 글이 이김
    rt2, _, _ = mkrt(
        tmp_path / "b",
        [
            packkit.structured(text="짧은?"),
            packkit.structured(text="아주 긴 글인데 물음표가 없습니다"),
            packkit.structured(answer="네"),
            packkit.structured(answer="네"),
        ],
        n=2,
    )
    out2 = run(PF.run_pack_unit(rt2, UNIT))
    assert out2.status == "generated" and out2.extra["steps"]["question"] == "짧은?"
    # 같은 열쇠면 후보 번호가 작은 쪽
    rt3, _, _ = mkrt(
        tmp_path / "c",
        [
            packkit.structured(text="가나다?"),
            packkit.structured(text="라마바?"),
            packkit.structured(answer="네"),
            packkit.structured(answer="네"),
        ],
        n=2,
    )
    assert run(PF.run_pack_unit(rt3, UNIT)).extra["steps"]["question"] == "가나다?"


def test_transport_failure_is_gen_failed_not_a_crash(tmp_path):
    class Dead(ScriptEngine):
        async def chat(self, body):
            raise TransportFailure("transport", "끊김")

    rt, _, _ = mkrt(tmp_path, [], engine=Dead([]))
    out = run(PF.run_pack_unit(rt, UNIT))
    assert out.status == "gen_failed" and out.reasons == ["transport"]


def test_skipped_unit_and_unsupported_cells_are_rejected_before_running(tmp_path):
    rt, _, ledger = mkrt(tmp_path, [])
    out = run(PF.run_pack_unit(rt, PF.PackUnit("u2", "s", "t", skip_reason="short")))
    assert out.status == "skipped" and out.reasons == ["short"] and not ledger.records
    judge_yaml = packkit.PACK_YAML.replace(
        "  select: {plugin: t.select}\n",
        "  select: {plugin: t.select}\n  judge: {checklist: checklists/x.yaml, schema: schemas/question.schema.json, final_tool: J}\n",
    )
    with pytest.raises(
        GenError
    ):  # 판정 칸을 선언한 묶음은 이 흐름이 아직 다루지 않음 — 선언 검사에서 막힘(파일 없음 포함)
        mkrt(tmp_path / "j", [], pack_yaml=judge_yaml)


def test_engine_tree_untouched_by_building_a_new_generator():
    """이 시험이 만든 것은 임시 묶음과 이 파일 안 플러그인뿐 — 엔진 정본 파일 집합에 시험·묶음 흔적이 없다."""
    import pmodel_gen  # noqa: PLC0415

    root = __import__("pathlib").Path(pmodel_gen.__file__).parent
    names = {p.name for p in root.rglob("*.py")}
    assert "t.py" not in names and not any("sft" in n or "mini" in n for n in names)
    assert (
        json.loads((root.parent.parent / "RELEASES.json").read_text(encoding="utf-8")) is not None
    )
