# SPDX-License-Identifier: Apache-2.0
"""엔진 gc-9 — 여러 단계 묶음의 앞 단계 글 되살리기(docs/tools/sftgen.md §6.3 E1~E4)와 `gen.<단계>` 호출 칸의 정렬·계수·검사, 「사람이 정할 값」 칸 목록.

두 단계(질문 → 응답) + 판정(틀에 {question}) + 망침(n = 1) 묶음을 임시 폴더에 쓰고, 플러그인은 이 모듈 안에만 둔다(엔진 정본·도구 폴더는 건드리지 않음).
판정·망침 칸의 {question} 은 맥락 플러그인이 `ctx.state.steps["question"]` 에서 준다 — 망침 칸·판정 다시 하기에서 그 값이 비면 `_slots_for` 가 pack_invalid 로 멈추는 것이
gc-9 이전의 결함(GE98)이고, 음성 대조가 그것을 다시 보인다.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from conftest import ScriptEngine, make_ledger, run
from packkit import skill, structured
from pmodel_gen import GENCORE_VERSION, bound, cell_base, cell_rank, keys
from pmodel_gen import gencheck as GK
from pmodel_gen import measures as MS
from pmodel_gen import pack as P
from pmodel_gen import packflow as PF
from pmodel_gen import registry as R
from pmodel_gen import rejudge as RJ
from pmodel_gen.canon import canonical, sha_hex
from pmodel_gen.errors import GenError
from pmodel_gen.params import GenParamsBase

# ───────────── 묶음 파일 ─────────────

STEPS_TWO = """\
    steps:
      - {name: question, schema: schemas/question.schema.json, final_tool: QuestionOut}
      - {name: answer, schema: schemas/answer.schema.json, final_tool: AnswerOut, text_field: answer}
"""
STEPS_ONE = """\
    steps:
      - {name: answer, schema: schemas/answer.schema.json, final_tool: AnswerOut, text_field: answer}
"""


def pack_yaml(steps: str, *, judge: bool) -> str:
    j_compose = "  judge: [base]\n" if judge else ""
    j_prompt = "  judge: {id: j-1, user: prompts/judge.user.txt}\n" if judge else ""
    j_flow = (
        "  judge: {checklist: checklists/judge.yaml, schema: schemas/judge.schema.json, final_tool: JudgeOut, quote_recheck: true}\n"
        "  probe: {breaker: s.break, n: {param: judge_probes}}\n"
        if judge
        else ""
    )
    breaker = "  breaker: [s.break]\n" if judge else ""
    q_prompt = (
        "  gen.question: {id: q-1, user: prompts/question.user.txt}\n"
        "  gen.answer: {id: a-1, user: prompts/answer.user.txt}\n"
        if "question" in steps
        else "  gen: {id: a-1, user: prompts/answer1.user.txt}\n"
    )
    return (
        'schema: pack-1\nid: sft-mini\nversion: "1.0"\npurpose: sft\n'
        "output: {type: synthetic_jsonl, role: items}\nengine: {min: gc-4}\n"
        "plugins:\n  assign: [s.assign]\n  context: [s.context]\n"
        f"{breaker}  record: [s.record]\n"
        f"compose:\n  gen: [base]\n{j_compose}"
        f"prompts:\n{q_prompt}{j_prompt}"
        f"flow:\n  generate:\n{steps}  rewrite: {{after_c1: 1}}\n{j_flow}"
        "record: record.yaml\n"
    )


QUESTION_SCHEMA = {
    "type": "object",
    "properties": {"question": {"type": "string"}},
    "required": ["question"],
    "additionalProperties": False,
}
ANSWER_SCHEMA = {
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
id: s-judge
version: 1
reasons: [unsupported, other]
items:
  - {id: grounded, ask: "응답이 원문에 근거합니까?", fail_if_false: true}
"""


def write_pack(root, *, two_steps: bool = True, judge: bool = True):
    root.mkdir(parents=True, exist_ok=True)
    (root / "pack.yaml").write_text(
        pack_yaml(STEPS_TWO if two_steps else STEPS_ONE, judge=judge), encoding="utf-8"
    )
    (root / "record.yaml").write_text(
        "kind: sft_chat\nplugin: s.record\nfields: {text: 응답}\n", encoding="utf-8"
    )
    (root / "skills" / "base").mkdir(parents=True, exist_ok=True)
    (root / "skills" / "base" / "SKILL.md").write_text(skill("base"), encoding="utf-8")
    (root / "prompts").mkdir(exist_ok=True)
    (root / "schemas").mkdir(exist_ok=True)
    (root / "schemas" / "answer.schema.json").write_text(
        json.dumps(ANSWER_SCHEMA, ensure_ascii=False), encoding="utf-8"
    )
    if two_steps:
        (root / "prompts" / "question.user.txt").write_text(
            "단위 {unit_id}\n{feedback}원문: {source}\n질문을 쓰십시오.", encoding="utf-8"
        )
        (root / "prompts" / "answer.user.txt").write_text(
            "단위 {unit_id}\n{feedback}원문: {source}\n질문: {question}\n응답을 쓰십시오.",
            encoding="utf-8",
        )
        (root / "schemas" / "question.schema.json").write_text(
            json.dumps(QUESTION_SCHEMA, ensure_ascii=False), encoding="utf-8"
        )
    else:
        (root / "prompts" / "answer1.user.txt").write_text(
            "단위 {unit_id}\n{feedback}원문: {source}\n응답을 쓰십시오.", encoding="utf-8"
        )
    if judge:
        (root / "prompts" / "judge.user.txt").write_text(
            "단위 {unit_id}\n원문: {source}\n질문: {question}\n후보: {candidate}\n{c1_summary}\n판정하십시오.",
            encoding="utf-8",
        )
        (root / "schemas" / "judge.schema.json").write_text(
            json.dumps(JUDGE_SCHEMA, ensure_ascii=False), encoding="utf-8"
        )
        (root / "checklists").mkdir(exist_ok=True)
        (root / "checklists" / "judge.yaml").write_text(CHECKLIST_YAML, encoding="utf-8")
    return root


# ───────────── 플러그인(엔진 밖) ─────────────

REG = R.Registry()


@REG.register("assign", "s.assign", version=1)
def assign(ctx):
    return {}


@REG.register("context", "s.context", version=1)
def context(ctx, cell, text):
    """판정·망침 칸에 앞 단계 질문을 줌 — 값이 없으면 자리를 주지 않아 엔진이 pack_invalid 로 멈춤(GE98 의 모양 그대로)."""
    if cell in ("judge", "probe") and "question" in ctx.state.steps:
        return {"question": ctx.state.steps["question"]}
    return {}


@REG.register("breaker", "s.break", version=1)
def breaker(ctx, text, per_kind):
    return ("swap", text.replace("5", "6")) if "5" in text else None


@REG.register("record", "s.record", version=1)
def record(ctx, outcome):
    return []


# ───────────── 도우미 ─────────────

UNIT = PF.PackUnit("u1", "sha-u1", "원문 5개의 항목이 있습니다")
QUESTION = "원문에 든 항목은 몇 개입니까?"
ANSWER = "항목은 5개입니다."


def verdict(ok=True):
    return structured(
        checklist=[{"item": "grounded", "ok": ok}],
        verdict="pass" if ok else "fail",
        reasons=[] if ok else ["unsupported"],
        quotes=[{"claim": "수", "quote": "원문 5개"}],
    )


def mkrt(tmp_path, replies, *, two_steps=True, judge=True):
    root = write_pack(tmp_path / "pack", two_steps=two_steps, judge=judge)
    params = SimpleNamespace(judge_probes=1)
    pk = P.load_pack(root, engine_version=GENCORE_VERSION, param_names=tuple(vars(params)))
    eng = ScriptEngine(replies)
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
    resolved = P.resolve_refs(pk, params)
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
    )
    return rt, eng, ledger


def user_of(body):
    return next(m["content"] for m in body["messages"] if m["role"] == "user")


def two_step_run(tmp_path, *, probe_verdict_ok=False, extra_replies=()):
    replies = [
        structured(question=QUESTION),
        structured(answer=ANSWER),
        verdict(),
        verdict(ok=probe_verdict_ok),
        *extra_replies,
    ]
    rt, eng, ledger = mkrt(tmp_path, replies)
    out = run(PF.run_pack_unit(rt, UNIT))
    return rt, eng, ledger, out


# ───────────── ① ② 망침 칸 E1 ─────────────


def test_two_step_judge_and_probe_run_without_pack_invalid(tmp_path):
    """① 두 단계 + 판정 틀 {question} + 망침 n = 1 — 본 흐름·망침 칸 모두 pack_invalid 없이 끝남(E1)."""
    rt, eng, ledger, out = two_step_run(tmp_path)
    assert out.status == "generated" and out.text == ANSWER
    assert out.extra["steps"] == {"question": QUESTION, "answer": ANSWER}
    probe = run(PF.run_pack_probes(rt, {"u1": UNIT}, [out]))
    assert probe is not None and probe["n"] == 1 and probe["caught"] == 1
    assert [r["cell"] for r in ledger.records] == ["gen.question", "gen.answer", "judge", "probe"]


def test_judge_and_probe_bodies_carry_the_question_and_probe_lacks_original_answer(tmp_path):
    """② 판정·망침 판정 요청 몸통 둘 다에 그 단위의 질문, 망침 몸통에는 망치기 전 응답이 없음(GE136 후반)."""
    rt, eng, ledger, out = two_step_run(tmp_path)
    run(PF.run_pack_probes(rt, {"u1": UNIT}, [out]))
    judge_body, probe_body = user_of(eng.bodies[2]), user_of(eng.bodies[3])
    assert f"질문: {QUESTION}" in judge_body and f"후보: {ANSWER}" in judge_body
    assert f"질문: {QUESTION}" in probe_body, "망침 판정에도 앞 단계 질문이 되살아나 들어감"
    assert "후보: 항목은 6개입니다." in probe_body
    assert ANSWER not in probe_body, "망침 몸통에 원래 응답 글이 섞이면 안 됨"


# ───────────── ③ 판정 다시 하기 경로 E2·GE136 ─────────────


def test_rejudge_path_restores_steps_and_judge_body_has_question(tmp_path):
    """③ 새 맥락 + restore_steps 뒤 judge_step 이 판정 몸통에 질문을 넣음 · Candidate 에 steps 칸."""
    rt, eng, _ledger = mkrt(tmp_path, [verdict()])
    cand = RJ.Candidate(unit=UNIT, text=ANSWER, steps={"question": QUESTION})
    assert cand.steps == {"question": QUESTION}
    ctx = PF._make_ctx(rt, cand.unit)
    PF.restore_steps(ctx, cand.steps)
    assert ctx.state.steps == {"question": QUESTION} and ctx.state.slots == {"question": QUESTION}
    ctx.state.step = "answer"
    jo = run(PF.judge_step(rt, ctx, cand.text, None, 0, rt.unit_key(cand.unit, ctx.assignment)))
    assert jo.result.outcome == "pass"
    assert f"질문: {QUESTION}" in user_of(eng.bodies[0])


def test_rejudge_candidate_without_steps_defaults_none():
    assert RJ.Candidate(unit=UNIT, text=ANSWER).steps is None


def test_judge_input_sha_old_formula_without_steps_and_differs_with_steps():
    """GE136 — steps 가 없으면 옛 식 그대로(한 단계 묶음의 판정 항목 id 불변), 있으면 앞 단계 글이 열쇠에 듦."""
    old = sha_hex(canonical({"unit_id": "u1", "assignment": "a", "text": ANSWER}))
    assert RJ.judge_input_sha("u1", "a", ANSWER) == old
    assert RJ.judge_input_sha("u1", "a", ANSWER, None) == old
    assert RJ.judge_input_sha("u1", "a", ANSWER, {}) == old
    with_q = RJ.judge_input_sha("u1", "a", ANSWER, {"question": QUESTION})
    assert with_q != old
    assert with_q != RJ.judge_input_sha("u1", "a", ANSWER, {"question": "다른 질문입니까?"})


# ───────────── ④ 음성 대조 — E1 을 끄면 망침 칸이 pack_invalid ─────────────


def test_negative_control_probe_without_restore_is_pack_invalid(tmp_path, monkeypatch):
    rt, eng, ledger, out = two_step_run(tmp_path)
    monkeypatch.setattr(PF, "restore_steps", lambda ctx, steps: None)
    with pytest.raises(GenError) as e:
        run(PF.run_pack_probes(rt, {"u1": UNIT}, [out]))
    assert e.value.error == "pack_invalid" and "question" in e.value.message


# ───────────── ⑤ E4 — 한 단계 묶음은 아무것도 바뀌지 않음 ─────────────


def test_single_step_has_no_steps_and_restore_is_noop(tmp_path):
    rt, eng, ledger = mkrt(tmp_path, [structured(answer=ANSWER)], two_steps=False, judge=False)
    out = run(PF.run_pack_unit(rt, UNIT))
    assert out.status == "generated" and "steps" not in out.extra
    assert [r["cell"] for r in ledger.records] == ["gen"], (
        "한 단계 묶음의 호출 칸 이름은 gen 그대로"
    )
    ctx = PF._make_ctx(rt, UNIT)
    for empty in (out.extra.get("steps"), None, {}):
        PF.restore_steps(ctx, empty)
        assert ctx.state.steps == {} and ctx.state.slots == {}


# ───────────── ⑥ 호출 칸 정렬·계수·검사 ─────────────


def test_cell_rank_and_base():
    assert cell_rank("gen") == cell_rank("gen.question") == cell_rank("gen.answer") == 0
    assert cell_rank("judge") == 1 and cell_rank("roundtrip") == 2 and cell_rank("probe") == 3
    assert cell_base("gen.question") == "gen" and cell_base("judge") == "judge"
    with pytest.raises(ValueError):
        cell_rank("solve.x.0")
    with pytest.raises(ValueError):
        cell_rank("generate")


def test_gen_measures_count_step_cells_under_gen(tmp_path):
    rt, eng, ledger, out = two_step_run(tmp_path)
    run(PF.run_pack_probes(rt, {"u1": UNIT}, [out]))
    m = MS.gen_measures("t", [out], ledger.records, wall=1.0, ledger_counts={}, concurrency=1)
    assert m["t.calls"]["gen"] == 2 and m["t.calls"]["judge"] == 1 and m["t.calls"]["probe"] == 1
    assert set(m["t.tokens_by_cell"]) == {"gen", "judge", "roundtrip", "probe"}
    assert m["t.tokens_by_cell"]["gen"]["in"] > 0


@pytest.fixture
def _bind_stub_frame():
    class _Finding:
        def __init__(self, item, error, message):
            self.item, self.error, self.message = item, error, message

    old = (bound._STATE["frame"], bound._STATE["manifest"])
    bound.bind(frame=SimpleNamespace(Finding=_Finding), manifest=SimpleNamespace())
    yield
    bound._STATE["frame"], bound._STATE["manifest"] = old


def test_calls_problems_accepts_step_cells(tmp_path, _bind_stub_frame):
    rt, eng, ledger, out = two_step_run(tmp_path)
    run(PF.run_pack_probes(rt, {"u1": UNIT}, [out]))
    calls = sorted(
        ledger.records,
        key=lambda r: (
            str(r["unit_id"] or ""),
            r["attempt"],
            cell_rank(r["cell"]),
            r["turn"],
            r["call_key"],
        ),
    )
    uj = {"model": {"served_model": "served-x", "name": "n"}}
    assert GK.calls_problems(calls, uj) == []
    bad = [dict(calls[0], cell="gen_question")]  # 음성 대조 — 모르는 칸 이름은 여전히 거부
    probs = GK.calls_problems(bad, uj)
    assert probs and probs[0].item == "calls.fields"


# ───────────── ⑦ 「사람이 정할 값」 칸 목록 ─────────────


class MiniParams(GenParamsBase):
    """생성 칸 도구가 없는 생성기의 작은 파라미터 모델 — self_check_tool 칸이 없음."""


def _raw(**over):
    return {
        "model": {
            "name": "m1",
            "use": "generator",
            "family": "f",
            "license": "apache-2.0",
            "chat_template_kwargs": {},
        },
        "sampling": {
            "m1": {
                "temperature": 0.7,
                "top_p": 0.9,
                "top_k": 20,
                "presence_penalty": 0.0,
                "max_tokens_ratio": 1.5,
            }
        },
        "purpose": "sft",
        **over,
    }


def _validate(raw, **kw):
    return GK.validate_params(
        raw,
        "generate",
        params_cls=MiniParams,
        outdated={},
        pack=lambda: SimpleNamespace(purpose="sft", id="sft-mini"),
        need={"generate": []},
        **kw,
    )


def test_validate_params_undecided_keys_without_self_check_tool(_bind_stub_frame):
    p, f = _validate(_raw(judge_max_model_calls=3), undecided_keys=("judge_max_model_calls",))
    assert p is not None and not [x for x in f if x.item == "params.decided"], [
        (x.item, x.message) for x in f
    ]
    p, f = _validate(_raw(), undecided_keys=("judge_max_model_calls",))
    dec = [x for x in f if x.item == "params.decided"]
    assert len(dec) == 1 and "judge_max_model_calls" in dec[0].message
    assert "agent_max_model_calls" not in dec[0].message


def test_validate_params_default_keys_need_self_check_tool(_bind_stub_frame):
    """기본 칸 목록(옛 두 도구)은 self_check_tool 을 읽음 — 그 칸이 없는 모델에 기본 목록을 쓰면 AttributeError(그래서 undecided_keys 가 필요)."""
    with pytest.raises(AttributeError):
        _validate(_raw(judge_max_model_calls=3, agent_max_model_calls=2))
