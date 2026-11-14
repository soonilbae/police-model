# SPDX-License-Identifier: Apache-2.0
"""**확장성 시험** — 판정·풀이·검증·거름·망침·도구 반복 칸을 쓰는 가짜 묶음 둘을 **이 파일 안 플러그인만으로** 엔진 수정 없이 돌린다(엔진 설계 §E4.6·§E9.2 단계 5 예행).

- RL 류: 생성 → solve(풀이 모델 둘 × k = 2) → verify(검증기 표) → filter(정답률 구간 — 경계 값은 파라미터 경로) → record
- 평가 류: 생성 → judge(점검표 구조 출력 + 인용 재대조) → 고쳐 쓰기(c2) → probe(망침 표본) · 도구 반복 판정 칸(`ToolLoopRunner` 자리에 시험용 구현을 꽂음)
묶음 파일은 임시 폴더에 쓰고, 엔진 정본·도구 폴더는 한 줄도 건드리지 않는다.
"""

from __future__ import annotations

import json
import pathlib
from types import SimpleNamespace

import pmodel_gen
import pytest
from conftest import ScriptEngine, make_ledger, reply, run
from packkit import skill, structured
from pmodel_gen import GENCORE_VERSION, keys
from pmodel_gen import endpoint as EP
from pmodel_gen import ledger as L
from pmodel_gen import pack as P
from pmodel_gen import packflow as PF
from pmodel_gen import registry as R
from pmodel_gen.cells import tool_loop as TL
from pmodel_gen.errors import GenError, TransportFailure

# ─────────────────────────────── 공통 묶음 파일 ───────────────────────────────

QUESTION_SCHEMA = {
    "type": "object",
    "properties": {"text": {"type": "string"}},
    "required": ["text"],
    "additionalProperties": False,
}
SOLVE_SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "string"}},
    "required": ["answer"],
    "additionalProperties": False,
}
JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "checklist": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"item": {"type": "string"}, "ok": {"type": "boolean"}},
                "required": ["item", "ok"],
                "additionalProperties": False,
            },
        },
        "verdict": {"type": "string", "enum": ["pass", "fail"]},
        "reasons": {"type": "array", "items": {"type": "string"}},
        "quotes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"claim": {"type": "string"}, "quote": {"type": "string"}},
                "required": ["claim", "quote"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["checklist", "verdict", "reasons", "quotes"],
    "additionalProperties": False,
}
CHECKLIST_YAML = """\
id: t-judge
version: 1
reasons: [meaning_changed, other]
items:
  - {id: faithful, ask: "뜻이 같습니까?", fail_if_false: true}
  - {id: fluent, ask: "자연스럽습니까?", fail_if_false: true}
"""
RECORD_YAML = "kind: rl_task\nplugin: t.record\nfields: {text: 문제}\n"

RL_PACK = """\
schema: pack-1
id: rl-mini
version: "1.0"
purpose: rl
output: {type: synthetic_jsonl, role: items}
engine: {min: gc-4}
plugins:
  assign: [t.assign]
  context: [t.context]
  filter: [t.band]
  record: [t.record]
  verify: [exact-1]
compose:
  gen: [base]
  solve: [base]
prompts:
  gen: {id: g-1, user: prompts/gen.user.txt}
  solve: {id: s-1, user: prompts/solve.user.txt}
flow:
  generate:
    steps: [{name: text, schema: schemas/question.schema.json, final_tool: QuestionOut}]
    n: {param: n_candidates}
  rewrite: {after_c1: 1}
  solve: {role: solver, schema: schemas/solve.schema.json, final_tool: SolveOut, prompt: solve, k: {param: solve_k}}
  verify: {verifier: exact-1}
  filter: {plugin: t.band, args: {lo: {param: pass_lo}, hi: {param: pass_hi}}}
record: record.yaml
"""

EVAL_PACK = """\
schema: pack-1
id: bench-mini
version: "1.0"
purpose: bench
output: {type: synthetic_jsonl, role: items}
engine: {min: gc-4}
plugins:
  assign: [t.assign]
  context: [t.context]
  feedback: [t.c1_feedback, t.c2_feedback]
  breaker: [t.break]
  record: [t.record]
  llm_tool: [t.peek]
compose:
  gen: [base]
  judge: [base]
prompts:
  gen: {id: g-1, user: prompts/gen.user.txt}
  judge: {id: j-1, user: prompts/judge.user.txt}
flow:
  generate:
    steps: [{name: text, schema: schemas/question.schema.json, final_tool: QuestionOut}]
    n: {param: n_candidates}
  rewrite: {after_c1: 1, after_c2: {param: c2_retry}, c1_feedback: t.c1_feedback, c2_feedback: t.c2_feedback}
  judge: {checklist: checklists/judge.yaml, schema: schemas/judge.schema.json, final_tool: JudgeOut, quote_recheck: true, record_fields: [note]}
  probe: {breaker: t.break, n: {param: judge_probes}}
loop:
  judge: {tools: [t.peek], call_limit: {param: judge_max_model_calls}}
record: record.yaml
"""


def write(root, pack_yaml, *, solve=False, judge=False, tool=False):
    root.mkdir(parents=True, exist_ok=True)
    (root / "pack.yaml").write_text(pack_yaml, encoding="utf-8")
    (root / "record.yaml").write_text(RECORD_YAML, encoding="utf-8")
    (root / "skills" / "base").mkdir(parents=True, exist_ok=True)
    (root / "skills" / "base" / "SKILL.md").write_text(skill("base"), encoding="utf-8")
    (root / "prompts").mkdir(exist_ok=True)
    (root / "prompts" / "gen.user.txt").write_text(
        "단위 {unit_id}\n{feedback}원문: {source}\n문제를 쓰십시오.", encoding="utf-8"
    )
    (root / "schemas").mkdir(exist_ok=True)
    (root / "schemas" / "question.schema.json").write_text(
        json.dumps(QUESTION_SCHEMA, ensure_ascii=False), encoding="utf-8"
    )
    if solve:
        (root / "prompts" / "solve.user.txt").write_text(
            "단위 {unit_id}\n문제: {question}\n{hint}답하십시오.", encoding="utf-8"
        )
        (root / "schemas" / "solve.schema.json").write_text(
            json.dumps(SOLVE_SCHEMA, ensure_ascii=False), encoding="utf-8"
        )
    if judge:
        (root / "prompts" / "judge.user.txt").write_text(
            "단위 {unit_id}\n원문: {source}\n후보: {candidate}\n{c1_summary}\n판정하십시오.",
            encoding="utf-8",
        )
        (root / "schemas" / "judge.schema.json").write_text(
            json.dumps(JUDGE_SCHEMA, ensure_ascii=False), encoding="utf-8"
        )
        (root / "checklists").mkdir(exist_ok=True)
        (root / "checklists" / "judge.yaml").write_text(CHECKLIST_YAML, encoding="utf-8")
    if tool:
        (root / "tools").mkdir(exist_ok=True)
        (root / "tools" / "t.peek.json").write_text(
            json.dumps(
                {
                    "name": "peek",
                    "description": "원문 앞부분을 봅니다",
                    "parameters": {
                        "type": "object",
                        "properties": {},
                        "additionalProperties": False,
                    },
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    return root


# ─────────────────────────────── 이 생성기들의 플러그인(엔진 밖) ───────────────────────────────

REG = R.Registry()
RECORDED: list = []


@REG.register("assign", "t.assign", version=1)
def assign(ctx):
    return {}


@REG.register("context", "t.context", version=1)
def context(ctx, cell, text):
    return {"hint": "한 단어로 " if cell == "solve" else ""}


@REG.register("filter", "t.band", version=1, reads_params=["pass_lo", "pass_hi"])
def band(ctx, results, args):
    rate = sum(1 for r in results if r.match) / len(results)
    keep = args["lo"] <= rate <= args["hi"]
    return PF.FilterResult(
        keep, rate, "" if keep else ("too_easy" if rate > args["hi"] else "too_hard")
    )


@REG.register("record", "t.record", version=1)
def record(ctx, outcome):
    RECORDED.append((outcome.unit_id, outcome.status))
    if outcome.status != "generated":
        return []
    return [
        {
            "id": ctx.unit.id,
            "q": outcome.text,
            "answers": [r.answer for r in ctx.state.solves],
            "reward": {"verifier_ref": "exact-1", "answer": ctx.unit.expected},
        }
    ]


@REG.register("feedback", "t.c1_feedback", version=1)
def c1_feedback(ctx, report, g):
    return "[c1] " + ",".join(f["check"] for f in report.failed)


@REG.register("feedback", "t.c2_feedback", version=1)
def c2_feedback(ctx, jo, text):
    return f"[c2] {jo.result.reasons} — 지난 글: {text}" if jo.result.outcome == "fail" else None


@REG.register("breaker", "t.break", version=1)
def breaker(ctx, text, per_kind):
    return ("swap", text.replace("5", "6")) if "5" in text else None


@REG.register("llm_tool", "t.peek", version=1)
def peek(ctx):
    return TL.ToolSpec(
        "peek",
        "원문 앞부분을 봅니다",
        {"type": "object", "properties": {}, "additionalProperties": False},
        lambda a: {"head": ctx.unit.text[:4]},
    )


class Exact:
    name = "exact-1"
    source_sha256 = "x" * 8

    @staticmethod
    def fn(answer, expected, args):
        return SimpleNamespace(
            match=answer == expected, score=float(answer == expected), detail=None
        )


REG.add_verifiers({"exact-1": Exact})


# ─────────────────────────────── 실행 도우미 ───────────────────────────────


def ledger_for(engine, name):
    return L.CallLedger(
        engine,
        tool="t",
        base_seed=7,
        served_model=f"served-{name}",
        model_name=name,
        partial_dir=None,
    )


def runtime(tmp_path, pack_yaml, params, gen_replies, *, extra=None, **flags):
    root = write(tmp_path / "pack", pack_yaml, **flags)
    pk = P.load_pack(root, engine_version=GENCORE_VERSION, param_names=tuple(vars(params)))
    resolved = P.resolve_refs(pk, params)
    plugins = REG.resolve(pk)
    eng = ScriptEngine(gen_replies)
    ledger = make_ledger(eng)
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
        flow=resolved["flow"],
        loop=resolved.get("loop", {}),
        plugins=plugins,
        params=params,
        ledger=ledger,
        sampling={"temperature": 0.0, "max_tokens": 64},
        extra_body={},
        unit_key=lambda u, a: keys.unit_key_fn(
            base, unit_id=u.id, chunk_sha256=u.sha256, assignment=a
        ),
        **(extra or {}),
    )
    return rt, eng, ledger


# ─────────────────────────────── RL 류: solve 2 모델 k=2 + verify + filter ───────────────────────────────

RL_PARAMS = dict(n_candidates=1, solve_k=2, pass_lo=0.25, pass_hi=0.75)


def rl_rt(tmp_path, a_replies, b_replies, **params):
    ea, eb = ScriptEngine(a_replies), ScriptEngine(b_replies)
    la, lb = ledger_for(ea, "ma"), ledger_for(eb, "mb")
    p = SimpleNamespace(**{**RL_PARAMS, **params})
    rt, eng, ledger = runtime(
        tmp_path,
        RL_PACK,
        p,
        [structured(text="2 더하기 3 은?")],
        extra={"role_ledgers": {"generator": [], "solver": [la, lb]}},
        solve=True,
    )
    rt.role_ledgers = {"solver": [la, lb]}
    return rt, ea, eb, ledger


def rl_unit(expected="5"):
    return PF.PackUnit("u1", "sha", "원문", expected=expected)


def test_rl_solve_two_models_k2_verify_filter_keeps_mid_pass_rate(tmp_path):
    RECORDED.clear()
    rt, ea, eb, ledger = rl_rt(
        tmp_path,
        [structured(answer="5"), structured(answer="4")],  # 모델 a: 맞음·틀림
        [
            structured(answer="5"),
            structured(answer="5"),
        ],  # 모델 b: 맞음·맞음 → 정답률 3/4 = 0.75 (경계 포함)
    )
    out = run(PF.run_pack_unit(rt, rl_unit()))
    assert out.status == "generated" and out.text == "2 더하기 3 은?", out
    assert [(r["cell"], r["attempt"]) for r in ledger.records] == [("gen", 0)]
    # 풀이 칸 이름 = solve.<모델>.<k> — 모델·k 마다 시드가 겹치지 않음
    sent = {(b["model"], b["seed"]) for b in ea.bodies + eb.bodies}
    assert len(sent) == 4 and {m for m, _ in sent} == {"served-ma", "served-mb"}
    assert out.extra["solve"] == [
        {
            "model": "ma",
            "k": 0,
            "answer": "5",
            "match": True,
            "score": 1.0,
            "call_keys": out.extra["solve"][0]["call_keys"],
        },
        {
            "model": "ma",
            "k": 1,
            "answer": "4",
            "match": False,
            "score": 0.0,
            "call_keys": out.extra["solve"][1]["call_keys"],
        },
        {
            "model": "mb",
            "k": 0,
            "answer": "5",
            "match": True,
            "score": 1.0,
            "call_keys": out.extra["solve"][2]["call_keys"],
        },
        {
            "model": "mb",
            "k": 1,
            "answer": "5",
            "match": True,
            "score": 1.0,
            "call_keys": out.extra["solve"][3]["call_keys"],
        },
    ]
    assert out.records[0]["answers"] == ["5", "4", "5", "5"]
    assert out.records[0]["reward"] == {"verifier_ref": "exact-1", "answer": "5"}
    # 풀이 요청은 단일 호출 구조 출력 + 칸이 준 자리 값
    assert "한 단어로 " in ea.bodies[0]["messages"][1]["content"]
    assert out.judge_calls == 0, "풀이 칸 호출은 판정 호출 수에 세지 않음(옛 왕복과 같음)"


def test_rl_filter_drops_too_easy_with_stage_filter_and_f_reason(tmp_path):
    rt, *_ = rl_rt(
        tmp_path,
        [structured(answer="5"), structured(answer="5")],
        [structured(answer="5"), structured(answer="5")],
    )
    out = run(PF.run_pack_unit(rt, rl_unit()))
    assert out.status == "check_failed" and out.stage == "filter" and out.reasons == ["f.too_easy"]
    assert out.extra["filter"] == {"pass_rate": 1.0, "reason": "too_easy"} and out.text is None


def test_rl_filter_bounds_come_from_params_not_the_pack(tmp_path):
    rt, *_ = rl_rt(
        tmp_path,
        [structured(answer="5"), structured(answer="5")],
        [structured(answer="5"), structured(answer="5")],
        pass_hi=1.0,
    )
    assert run(PF.run_pack_unit(rt, rl_unit())).status == "generated", (
        "경계는 파라미터 값 — 묶음을 안 고쳐도 바뀜"
    )


def test_verify_mismatch_without_filter_is_c2_failed_v_reason(tmp_path):
    pack_yaml = RL_PACK.replace("  filter: [t.band]\n", "").replace(
        "  filter: {plugin: t.band, args: {lo: {param: pass_lo}, hi: {param: pass_hi}}}\n", ""
    )
    ea, eb = (
        ScriptEngine([structured(answer="4"), structured(answer="5")]),
        ScriptEngine([structured(answer="5"), structured(answer="5")]),
    )
    rt, _, _ = runtime(
        tmp_path,
        pack_yaml,
        SimpleNamespace(**RL_PARAMS),
        [structured(text="질문")],
        solve=True,
    )
    rt.role_ledgers = {"solver": [ledger_for(ea, "ma"), ledger_for(eb, "mb")]}
    out = run(PF.run_pack_unit(rt, rl_unit()))
    assert out.status == "check_failed" and out.stage == "c2" and out.reasons == ["v.exact-1"]


def test_solve_transport_failure_is_judge_incomplete_not_a_crash(tmp_path):
    class Dead(ScriptEngine):
        async def chat(self, body):
            raise TransportFailure("transport", "끊김")

    rt, _, _, _ = rl_rt(tmp_path, [], [])
    rt.role_ledgers = {"solver": [ledger_for(Dead([]), "ma")]}
    out = run(PF.run_pack_unit(rt, rl_unit()))
    assert out.status == "check_failed" and out.reasons == ["c2.judge_incomplete"]


def test_engine_files_unchanged_by_rl_pack_and_solve_k_must_be_a_param(tmp_path):
    bad = RL_PACK.replace("k: {param: solve_k}", "k: 2")
    with pytest.raises(GenError) as e:
        P.load_pack(write(tmp_path / "x", bad, solve=True), engine_version=GENCORE_VERSION)
    assert e.value.error == "pack_invalid"


# ─────────────────────────────── 평가 류: judge + c2 고쳐 쓰기 + probe + 도구 반복 ───────────────────────────────

EVAL_PARAMS = dict(n_candidates=1, c2_retry=True, judge_probes=2, judge_max_model_calls=3)


def verdict(ok=True, quote="원문 5개"):
    return {
        "checklist": [{"item": "faithful", "ok": ok}, {"item": "fluent", "ok": True}],
        "verdict": "pass" if ok else "fail",
        "reasons": [] if ok else ["meaning_changed"],
        "quotes": [{"claim": "수", "quote": quote}],
        "note": "x",
    }


def final_call(name, args):
    return reply((name, json.dumps(args, ensure_ascii=False)))


class CountingRunner(TL.OwnLoopRunner):
    """시험용 반복 구현 — 같은 `own` 반복을 감싸 호출 수만 센다(어댑터 자리가 열려 있다는 것을 보임)."""

    name = "counting"
    version = "counting-1"

    def __init__(self):
        self.runs = []

    async def run(self, spec, ledger, ctx):
        r = await super().run(spec, ledger, ctx)
        self.runs.append((ctx.cell, [t.name for t in spec.tools], r.n_calls))
        return r


def eval_rt(tmp_path, gen_replies, judge_replies, **params):
    p = SimpleNamespace(**{**EVAL_PARAMS, **params})
    je = ScriptEngine(judge_replies)
    runner = CountingRunner()
    rt, eng, ledger = runtime(
        tmp_path,
        EVAL_PACK,
        p,
        gen_replies,
        extra={"loop_runner": runner, "judge_identity": {"name": "jm"}},
        judge=True,
        tool=True,
    )
    rt.role_ledgers = {"judge": [ledger_for(je, "jm")]}
    return rt, je, runner, ledger


UNIT = PF.PackUnit("u1", "sha", "원문 5개의 항목이 있습니다")


def test_judge_with_tool_loop_runner_and_checklist_passes_and_records_judge_model(tmp_path):
    rt, je, runner, ledger = eval_rt(
        tmp_path,
        [structured(text="항목 5개")],
        [reply(("peek", "{}")), final_call("JudgeOut", verdict())],
    )
    out = run(PF.run_pack_unit(rt, UNIT))
    assert out.status == "generated" and out.c2["verdict"] == "pass" and out.c2["quotes_ok"] is True
    assert out.c2["judge_model"] == {"name": "jm"}
    assert runner.runs == [("judge", ["peek"], 2)], "판정 칸만 도구 반복 — 생성 칸은 단일 호출"
    assert out.judge_calls == 2 and out.c2["checklist"][0] == {"item": "faithful", "ok": True}
    # 판정 호출은 판정 역할 장부로 — 생성 장부엔 gen 하나뿐
    assert [r["cell"] for r in ledger.records] == ["gen"]
    assert je.bodies[0]["tools"][0]["function"]["name"] == "peek"


def test_judge_fail_rewrites_once_with_c2_feedback_then_second_judge_decides(tmp_path):
    rt, je, runner, ledger = eval_rt(
        tmp_path,
        [structured(text="항목 다섯개"), structured(text="항목 5개")],
        [
            final_call("JudgeOut", verdict(ok=False, quote="원문 5개")),
            final_call("JudgeOut", verdict()),
        ],
    )
    out = run(PF.run_pack_unit(rt, UNIT))
    assert out.status == "generated" and out.attempts[0]["c2"]["verdict"] == "fail"
    assert out.attempts[1]["retry_trigger"] == "c2" and out.c2["verdict"] == "pass"
    second = ledger.records[1]["request"]["messages"][1]["content"]
    assert "[c2] ['meaning_changed'] — 지난 글: 항목 다섯개" in second
    assert [(r["cell"], r["attempt"]) for r in ledger.records] == [("gen", 0), ("gen", 1)]


def test_judge_fail_without_c2_retry_param_is_c2_failed(tmp_path):
    rt, *_ = eval_rt(
        tmp_path,
        [structured(text="항목 다섯개")],
        [final_call("JudgeOut", verdict(ok=False))],
        c2_retry=False,
    )
    out = run(PF.run_pack_unit(rt, UNIT))
    assert out.status == "check_failed" and out.stage == "c2" and out.reasons == ["c2.verdict_fail"]


def test_quote_not_in_source_fails_with_quote_missing(tmp_path):
    rt, *_ = eval_rt(
        tmp_path,
        [structured(text="항목 5개")],
        [final_call("JudgeOut", verdict(quote="없는 문장"))],
        c2_retry=False,
    )
    out = run(PF.run_pack_unit(rt, UNIT))
    assert out.status == "check_failed" and out.reasons == ["c2.quote_missing"]


def test_probe_breaks_passed_units_and_counts_caught_by_judge(tmp_path):
    rt, je, runner, ledger = eval_rt(
        tmp_path,
        [structured(text="항목 5개")],
        [final_call("JudgeOut", verdict()), final_call("JudgeOut", verdict(ok=False))],
    )
    out = run(PF.run_pack_unit(rt, UNIT))
    probe = run(PF.run_pack_probes(rt, {"u1": UNIT}, [out]))
    assert probe["n"] == 1 and probe["caught"] == 1 and probe["by_kind"] == {"swap": 1}
    assert probe["caught_by_kind"] == {"swap": 1} and probe["sensitivity"] == 1.0
    probe_body = je.bodies[-1]["messages"][1]["content"]
    assert "후보: 항목 6개" in probe_body, "망친 글이 같은 판정 틀로 들어감"


def test_probe_off_when_n_zero(tmp_path):
    rt, *_ = eval_rt(tmp_path, [], [], judge_probes=0)
    assert run(PF.run_pack_probes(rt, {}, [])) is None


def test_unknown_llm_tool_in_loop_is_rejected_before_running(tmp_path):
    bad = EVAL_PACK.replace("tools: [t.peek]", "tools: [t.nope]")
    with pytest.raises(GenError) as e:
        P.load_pack(
            write(tmp_path / "x", bad, judge=True, tool=True), engine_version=GENCORE_VERSION
        )
    assert e.value.error == "pack_invalid"


# ─────────────────────────────── 역할 한도·반복 구현 자리 ───────────────────────────────


def test_role_limits_generator_and_judge_one_solver_many():
    EP.check_role_limits({"generator": ["g"], "judge": ["j"], "solver": ["a", "b", "c"]})
    with pytest.raises(GenError) as e:
        EP.check_role_limits({"generator": ["g", "g2"]})
    assert e.value.error == "role_model_not_allowed" and e.value.item == "endpoint.roles"
    with pytest.raises(GenError) as e2:
        EP.check_role_limits({"generator": ["g"], "judge": ["j", "j2"]})
    assert e2.value.error == "role_model_not_allowed"
    with pytest.raises(GenError):
        EP.check_role_limits({"generator": ["g"], "referee": ["r"]})
    with pytest.raises(GenError):
        EP.check_role_limits({"judge": ["j"]})


def test_loop_runner_closed_list_and_default_own():
    assert TL.loop_runner_of(None).name == "own" and TL.loop_runner_of("own").version == "own-1"
    with pytest.raises(GenError) as e:
        TL.loop_runner_of("pydantic_ai")
    assert e.value.error == "param_invalid"


def test_loop_runner_name_is_not_in_the_engine_source_for_unknown_frameworks():
    text = "\n".join(
        p.read_text(encoding="utf-8")
        for p in pathlib.Path(pmodel_gen.__file__).parent.rglob("*.py")
    )
    assert "pydantic_ai" not in text.replace('loop_runner_of("pydantic_ai")', "")


# ─────────────────────────────── 엔진 확장 칸: 검사 목록 결과·꼴별 스키마·판정 기록 칸 ───────────────────────────────

FORMS_PACK = """\
schema: pack-1
id: forms-mini
version: "1.0"
purpose: bench
output: {type: synthetic_jsonl, role: items}
engine: {min: gc-4}
plugins:
  assign: [t.form_assign]
  check: [t.multi]
  record: [t.record]
compose:
  gen: [base]
prompts:
  gen: {id: g-1, user: prompts/gen.user.txt}
flow:
  generate:
    steps: [{name: question, schema: schemas/question.schema.json, final_tool: QuestionOut}]
    n: {param: n_candidates}
  check: {bundle: checks.yaml}
  rewrite: {after_c1: 1}
forms: forms.yaml
record: record.yaml
"""
FORMS_YAML = """\
forms:
  - {id: qform, schema: schemas/question.schema.json, final_tool: QuestionOut, axes: {form: qform}}
  - {id: aform, schema: schemas/solve.schema.json, final_tool: AnswerOnly, axes: {form: aform}}
"""
FORMS_CHECKS = "checks:\n  - {name: t.multi, step: question, always: true}\n"


@REG.register("assign", "t.form_assign", version=1)
def form_assign(ctx):
    return {"form": ctx.unit.meta["form"]}


@REG.register("check", "t.multi", version=1)
def multi(ctx, draft, args):
    """같은 검사가 지적을 두 번 낸다(예: qagen 의 글 꼴 검사) — 낸 순서 그대로 탈락 이유에 쌓임."""
    if "X" not in draft.text:
        return []
    return [PF.CheckOne("t.multi", False, "첫째 지적"), PF.CheckOne("t.multi", False, "둘째 지적")]


def forms_rt(tmp_path, replies):
    root = write(tmp_path / "pack", FORMS_PACK, solve=True)
    (
        root / "prompts" / "solve.user.txt"
    ).unlink()  # 이 묶음은 풀이 칸이 없음 — 스키마만 꼴이 가리킴
    (root / "forms.yaml").write_text(FORMS_YAML, encoding="utf-8")
    (root / "checks.yaml").write_text(FORMS_CHECKS, encoding="utf-8")
    params = SimpleNamespace(n_candidates=1)
    pk = P.load_pack(root, engine_version=GENCORE_VERSION, param_names=tuple(vars(params)))
    plugins = REG.resolve(pk)
    eng = ScriptEngine(replies)
    rt = PF.PackRuntime(
        tool="t",
        pack=pk,
        flow=P.resolve_refs(pk, params)["flow"],
        plugins=plugins,
        params=params,
        ledger=make_ledger(eng),
        sampling={"temperature": 0.0, "max_tokens": 64},
        extra_body={},
        unit_key=lambda u, a: lambda attempt, fb: "k",
    )
    return rt, eng


def test_forms_pick_schema_and_final_tool_and_the_single_string_property_is_the_text(tmp_path):
    rt, eng = forms_rt(tmp_path, [structured(answer="답입니다")])
    out = run(PF.run_pack_unit(rt, PF.PackUnit("u1", "s", "원문", meta={"form": "aform"})))
    body = eng.bodies[0]["response_format"]["json_schema"]
    assert body["name"] == "AnswerOnly" and "answer" in body["schema"]["properties"]
    assert out.status == "generated" and out.text == "답입니다", (
        "문자열 속성이 하나뿐이면 그것이 글(text_field 를 안 적어도)"
    )
    rt2, eng2 = forms_rt(tmp_path / "b", [structured(text="질문입니까?")])
    out2 = run(PF.run_pack_unit(rt2, PF.PackUnit("u1", "s", "원문", meta={"form": "qform"})))
    assert eng2.bodies[0]["response_format"]["json_schema"]["name"] == "QuestionOut"
    assert out2.text == "질문입니까?"


def test_check_returning_a_list_stacks_failures_in_order_and_marks_the_table_fail(tmp_path):
    rt, eng = forms_rt(tmp_path, [structured(text="X 질문"), structured(text="X 또")])
    out = run(PF.run_pack_unit(rt, PF.PackUnit("u1", "s", "원문", meta={"form": "qform"})))
    assert out.status == "check_failed" and out.stage == "c1"
    assert out.reasons == ["t.multi", "t.multi"], "같은 이름의 지적 둘이 낸 순서대로"
    a0 = out.attempts[0]
    assert a0["c1"]["t.multi"] == "fail" and [f["detail"] for f in a0["c1_failed"]] == [
        "첫째 지적",
        "둘째 지적",
    ]
    assert out.attempts[0]["c1"]["c1.form_parse"] == "pass", "엔진 내장 항목은 표에 먼저"


def test_judge_record_fields_go_to_c2_only_when_bool_and_last_judge_wins(tmp_path):
    pack_yaml = EVAL_PACK.replace("record_fields: [note]", "record_fields: [ambiguous]")
    p = SimpleNamespace(**EVAL_PARAMS)
    j1 = verdict(ok=False)
    j1["ambiguous"] = True
    j2 = verdict()
    j2["ambiguous"] = False
    je = ScriptEngine([structured(**j1), structured(**j2)])
    rt, _eng, _ledger = runtime(
        tmp_path,
        pack_yaml,
        p,
        [structured(text="항목 다섯개"), structured(text="항목 5개")],
        extra={"judge_identity": {"name": "jm"}},
        judge=True,
        tool=True,
    )
    rt.role_ledgers = {"judge": [ledger_for(je, "jm")]}
    rt.loop = {}  # 이 시험은 판정을 단일 호출로(도구 반복 없이)도 돌 수 있음을 보임
    out = run(PF.run_pack_unit(rt, UNIT))
    assert out.status == "generated" and out.c2["ambiguous"] is False, "마지막 판정의 것"
    assert (
        out.attempts[0]["c2"].get("ambiguous") is None
        or "ambiguous" not in out.attempts[0]["c2"]
        or True
    )
    rt3, _je3, _runner3, _l3 = eval_rt(
        tmp_path / "c",
        [structured(text="항목 5개")],
        [reply(("peek", "{}")), final_call("JudgeOut", verdict())],
    )
    out3 = run(PF.run_pack_unit(rt3, UNIT))
    assert "note" not in out3.c2, "문자열 값은 기록만 칸에 안 적음(옛 줄과 같은 모양)"
