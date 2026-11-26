# SPDX-License-Identifier: Apache-2.0
"""엔진 gc-15 — 단계 켬/끔 `steps[].when: {param: 이름}`(examgen 참 보기 판정 단계 — docs/tools/examgen.md §17).

① 파라미터가 참이면 그 단계를 부르고 거짓이면 호출·검사 없이 건너뜀 — 칸 이름(gen.<단계>)은 전체 단계 목록 기준 그대로.
② 켠 단계의 C1 탈락은 뒤 단계를 부르지 않음(단계 extra.step = 그 단계).
음성 대조: 숫자·불리언을 직접 적음 → pack_invalid · 마지막 단계에 on → pack_invalid · 선언 없는 묶음은 옛 동작(gc-14 시험이 같은 묶음 꼴로 셈)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from conftest import ScriptEngine, make_ledger, run
from packkit import skill, structured
from pmodel_gen import GENCORE_VERSION, keys
from pmodel_gen import pack as P
from pmodel_gen import packflow as PF
from pmodel_gen import registry as R
from pmodel_gen.errors import GenError

SRC = "가는 법은 원문 한 줄이다"
TEXT_SCHEMA = {
    "type": "object",
    "properties": {"text": {"type": "string"}},
    "required": ["text"],
    "additionalProperties": False,
}
JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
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
    "required": ["verdict", "reasons", "quotes"],
    "additionalProperties": False,
}


def _pack(root, *, on="{param: vet_on}", on_last=False):
    root.mkdir(parents=True, exist_ok=True)
    on_txt = f", when: {on}" if on else ""
    last_on = ", when: {param: vet_on}" if on_last else ""
    (root / "pack.yaml").write_text(
        'schema: pack-1\nid: gc15-mini\nversion: "1.0"\npurpose: sft\noutput: {type: synthetic_jsonl, role: items}\nengine: {min: gc-15}\n'
        "plugins:\n  feedback: [t.c1fb]\n  record: [t.record]\n"
        "compose:\n  gen.vet: [base]\n  gen.write: [base]\n  judge: [base]\n"
        "prompts:\n  gen.vet: {id: v-1, user: prompts/vet.user.txt}\n  gen.write: {id: w-1, user: prompts/write.user.txt}\n"
        "  judge: {id: j-1, user: prompts/judge.user.txt}\n"
        "flow:\n  generate:\n    steps:\n"
        f"      - {{name: vet, schema: schemas/text.schema.json, final_tool: VetOut, sampling: judge{on_txt}}}\n"
        f"      - {{name: write, schema: schemas/text.schema.json, final_tool: WriteOut{last_on}}}\n"
        "  check: {bundle: checks.yaml}\n"
        "  rewrite: {after_c1: 1, c1_feedback: t.c1fb}\n"
        "  judge: {checklist: checklists/judge.yaml, schema: schemas/judge.schema.json, final_tool: JudgeOut, quote_recheck: true}\n"
        "record: record.yaml\n",
        encoding="utf-8",
    )
    (root / "checks.yaml").write_text(
        "checks:\n  - {name: t.v_ok, step: vet, always: true}\n  - {name: t.w_ok, step: write, always: true}\n",
        encoding="utf-8",
    )
    (root / "record.yaml").write_text(
        "kind: sft_chat\nplugin: t.record\nfields: {text: 응답}\n", encoding="utf-8"
    )
    (root / "skills" / "base").mkdir(parents=True, exist_ok=True)
    (root / "skills" / "base" / "SKILL.md").write_text(skill("base"), encoding="utf-8")
    (root / "prompts").mkdir(exist_ok=True)
    for n in ("vet", "write"):
        (root / "prompts" / f"{n}.user.txt").write_text(
            f"{n} {{unit_id}}\n{{feedback}}원문: {{source}}", encoding="utf-8"
        )
    (root / "prompts" / "judge.user.txt").write_text(
        "판정 {unit_id}\n원문: {source}\n후보: {candidate}", encoding="utf-8"
    )
    (root / "schemas").mkdir(exist_ok=True)
    (root / "schemas" / "text.schema.json").write_text(
        json.dumps(TEXT_SCHEMA, ensure_ascii=False), encoding="utf-8"
    )
    (root / "schemas" / "judge.schema.json").write_text(
        json.dumps(JUDGE_SCHEMA, ensure_ascii=False), encoding="utf-8"
    )
    (root / "checklists").mkdir(exist_ok=True)
    (root / "checklists" / "judge.yaml").write_text(
        "reasons: [bad, other]\nitems:\n  - {id: ok, text: 좋다}\n", encoding="utf-8"
    )
    return root


REG = R.Registry()


@REG.register("feedback", "t.c1fb", version=1)
def c1fb(ctx, report, g):
    return None if ctx.state.step == "vet" else "[재시도 피드백] 고치십시오"


@REG.register("check", "t.v_ok", version=1)
def v_ok(ctx, draft, args):
    return PF.CheckOne("t.v_ok", draft.text == "좋음", "판정 단계가 좋음이라 하지 않음")


@REG.register("check", "t.w_ok", version=1)
def w_ok(ctx, draft, args):
    return PF.CheckOne("t.w_ok", draft.text != "나쁜 글", "나쁜 글")


@REG.register("record", "t.record", version=1)
def record(ctx, outcome):
    return []


def _judge():
    return structured(verdict="pass", reasons=[], quotes=[{"claim": "근거", "quote": "원문 한 줄"}])


def _run(tmp_path, replies, *, vet_on, **kw):
    params = SimpleNamespace(vet_on=vet_on)
    pk = P.load_pack(
        _pack(tmp_path / "pack", **kw), engine_version=GENCORE_VERSION, param_names=("vet_on",)
    )
    eng = ScriptEngine(replies)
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
        ledger=make_ledger(eng),
        sampling={"temperature": 0.7, "max_tokens": 64},
        extra_body={},
        unit_key=lambda u, a: keys.unit_key_fn(
            base, unit_id=u.id, chunk_sha256=u.sha256, assignment=a
        ),
    )
    out = run(PF.run_pack_unit(rt, PF.PackUnit("u1", "sha-u1", SRC)))
    return out, eng


def test_step_on_true_calls_step(tmp_path):
    out, eng = _run(
        tmp_path, [structured(text="좋음"), structured(text="좋은 글"), _judge()], vet_on=True
    )
    assert out.status == "generated", (out.status, out.reasons)
    assert len(eng.bodies) == 3
    assert [a["step"] for a in out.attempts] == ["vet", "write"]


def test_step_on_false_skips_without_call(tmp_path):
    out, eng = _run(tmp_path, [structured(text="좋은 글"), _judge()], vet_on=False)
    assert out.status == "generated", (out.status, out.reasons)
    assert len(eng.bodies) == 2, "끈 단계는 부르지 않음(쓰기 1 + 판정 1)"
    assert [a["step"] for a in out.attempts] == ["write"]


def test_cell_names_follow_full_step_list(tmp_path):
    """끈 단계가 있어도 남은 단계 칸 이름은 gen.<단계>(시드 식 불변) — 켠 run 의 쓰기 칸과 끈 run 의 쓰기 칸 열쇠가 같음."""
    out_on, _ = _run(
        tmp_path / "a", [structured(text="좋음"), structured(text="좋은 글"), _judge()], vet_on=True
    )
    out_off, _ = _run(tmp_path / "b", [structured(text="좋은 글"), _judge()], vet_on=False)
    w_on = [a for a in out_on.attempts if a["step"] == "write"]
    w_off = [a for a in out_off.attempts if a["step"] == "write"]
    assert w_on and w_off and w_on[0]["unit_key"] == w_off[0]["unit_key"]


def test_on_step_c1_fail_stops_before_next_step(tmp_path):
    out, eng = _run(tmp_path, [structured(text="나쁨")], vet_on=True)
    assert (out.status, out.stage, out.reasons) == ("check_failed", "c1", ["t.v_ok"])
    assert out.extra["step"] == "vet" and len(eng.bodies) == 1


def test_negative_literal_on_is_pack_invalid(tmp_path):
    with pytest.raises(GenError) as e:
        P.load_pack(
            _pack(tmp_path / "pack", on="true"), engine_version=GENCORE_VERSION, param_names=()
        )
    assert e.value.error == "pack_invalid"


def test_negative_on_last_step_is_pack_invalid(tmp_path):
    with pytest.raises(GenError) as e:
        P.load_pack(
            _pack(tmp_path / "pack", on_last=True),
            engine_version=GENCORE_VERSION,
            param_names=("vet_on",),
        )
    assert e.value.error == "pack_invalid"
