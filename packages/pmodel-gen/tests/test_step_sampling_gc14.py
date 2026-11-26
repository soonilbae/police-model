# SPDX-License-Identifier: Apache-2.0
"""엔진 gc-14 — examgen(docs/tools/examgen.md §4 ②③④·§12 EG2e) 가 쓰는 세 장치. 셋 다 선언·플러그인이 없으면 옛 동작.

① 단계별 생성 샘플링 `steps[].sampling: judge` — 그 단계 요청은 판정 칸 계약 상수(temperature 0), 선언 없는 단계는 도구 생성 샘플링 그대로.
② C1 피드백 플러그인이 None 을 내면 고쳐 쓰지 않음(그 시도로 c1 탈락) — 글을 내면 옛 동작대로 한 번 고쳐 씀.
③ 판정 칸 코드 대조 `plugins.judge_check` — 판정 pass 를 도구 규칙 이름(`c2.<이름>`)으로 내림. 판정 fail 은 그대로.
음성 대조: 묶음에 모르는 샘플링 표지 → pack_invalid · 플러그인 없는 묶음은 같은 응답에 pass."""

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
from pmodel_gen.cells.judge import JUDGE_SAMPLING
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
        "label": {"type": "string"},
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
    "required": ["verdict", "label", "reasons", "quotes"],
    "additionalProperties": False,
}


def _pack(root, *, sampling="judge", judge_check=True):
    root.mkdir(parents=True, exist_ok=True)
    smp = f", sampling: {sampling}" if sampling else ""
    jc = "  judge_check: [t.jcheck]\n" if judge_check else ""
    (root / "pack.yaml").write_text(
        'schema: pack-1\nid: gc14-mini\nversion: "1.0"\npurpose: sft\noutput: {type: synthetic_jsonl, role: items}\nengine: {min: gc-14}\n'
        f"plugins:\n  feedback: [t.c1fb]\n  record: [t.record]\n{jc}"
        "compose:\n  gen.write: [base]\n  gen.assess: [base]\n  judge: [base]\n"
        "prompts:\n  gen.write: {id: w-1, user: prompts/write.user.txt}\n  gen.assess: {id: a-1, user: prompts/assess.user.txt}\n"
        "  judge: {id: j-1, user: prompts/judge.user.txt}\n"
        "flow:\n  generate:\n    steps:\n"
        "      - {name: write, schema: schemas/text.schema.json, final_tool: WriteOut}\n"
        f"      - {{name: assess, schema: schemas/text.schema.json, final_tool: AssessOut{smp}}}\n"
        "  check: {bundle: checks.yaml}\n"
        "  rewrite: {after_c1: 1, c1_feedback: t.c1fb}\n"
        "  judge: {checklist: checklists/judge.yaml, schema: schemas/judge.schema.json, final_tool: JudgeOut, quote_recheck: true}\n"
        "record: record.yaml\n",
        encoding="utf-8",
    )
    (root / "checks.yaml").write_text(
        "checks:\n  - {name: t.w_ok, step: write, always: true}\n  - {name: t.a_ok, step: assess, always: true}\n",
        encoding="utf-8",
    )
    (root / "record.yaml").write_text(
        "kind: sft_chat\nplugin: t.record\nfields: {text: 응답}\n", encoding="utf-8"
    )
    (root / "skills" / "base").mkdir(parents=True, exist_ok=True)
    (root / "skills" / "base" / "SKILL.md").write_text(skill("base"), encoding="utf-8")
    (root / "prompts").mkdir(exist_ok=True)
    for n in ("write", "assess", "judge"):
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
        "reasons: [not_false, other]\nitems:\n  - {id: false_ok, text: 틀렸다}\n", encoding="utf-8"
    )
    return root


REG = R.Registry()


@REG.register("feedback", "t.c1fb", version=1)
def c1fb(ctx, report, g):
    # 판정 꼴 단계(assess)는 고쳐 쓰지 않음 — None
    return None if ctx.state.step == "assess" else "[재시도 피드백] 고치십시오"


@REG.register("check", "t.w_ok", version=1)
def w_ok(ctx, draft, args):
    return PF.CheckOne("t.w_ok", draft.text != "나쁜 글", "나쁜 글")


@REG.register("check", "t.a_ok", version=1)
def a_ok(ctx, draft, args):
    return PF.CheckOne("t.a_ok", draft.text == "틀림", "판정 단계가 틀림이라 하지 않음")


@REG.register("judge_check", "t.jcheck", version=1)
def jcheck(ctx, structured_out, cell):
    return None if (structured_out or {}).get("label") == "false" else "c2.t_label"


@REG.register("record", "t.record", version=1)
def record(ctx, outcome):
    return []


def _judge(verdict="pass", label="false"):
    return structured(
        verdict=verdict,
        label=label,
        reasons=[] if verdict == "pass" else ["not_false"],
        quotes=[{"claim": "근거", "quote": "원문 한 줄"}],
    )


def _run(tmp_path, replies, **kw):
    pk = P.load_pack(_pack(tmp_path / "pack", **kw), engine_version=GENCORE_VERSION, param_names=())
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
    resolved = P.resolve_refs(pk, SimpleNamespace())
    rt = PF.PackRuntime(
        tool="t",
        pack=pk,
        flow=resolved["flow"],
        loop=resolved.get("loop", {}),
        plugins=plugins,
        params=SimpleNamespace(),
        ledger=make_ledger(eng),
        sampling={"temperature": 0.7, "max_tokens": 64},
        extra_body={},
        unit_key=lambda u, a: keys.unit_key_fn(
            base, unit_id=u.id, chunk_sha256=u.sha256, assignment=a
        ),
    )
    out = run(PF.run_pack_unit(rt, PF.PackUnit("u1", "sha-u1", SRC)))
    return out, eng


def _sampling(body):
    return {k: body[k] for k in ("temperature", "max_tokens") if k in body}


def test_judge_sampling_on_marked_step_only(tmp_path):
    out, eng = _run(tmp_path, [structured(text="좋은 글"), structured(text="틀림"), _judge()])
    assert out.status == "generated", (out.status, out.reasons)
    w, a, _j = eng.bodies
    assert _sampling(w) == {"temperature": 0.7, "max_tokens": 64}
    assert _sampling(a) == {
        "temperature": JUDGE_SAMPLING["temperature"],
        "max_tokens": JUDGE_SAMPLING["max_tokens"],
    }


def test_unmarked_step_keeps_generation_sampling(tmp_path):
    out, eng = _run(
        tmp_path, [structured(text="좋은 글"), structured(text="틀림"), _judge()], sampling=None
    )
    assert out.status == "generated"
    assert _sampling(eng.bodies[1]) == {"temperature": 0.7, "max_tokens": 64}


def test_none_feedback_means_no_rewrite(tmp_path):
    out, eng = _run(tmp_path, [structured(text="좋은 글"), structured(text="같음")])
    assert (out.status, out.stage, out.reasons) == ("check_failed", "c1", ["t.a_ok"])
    assert len(eng.bodies) == 2, "판정 꼴 단계를 다시 부르지 않음(생성 1 + 판정 꼴 1)"
    assert [a["attempt"] for a in out.attempts if a.get("step") == "assess"] == [0]


def test_text_feedback_still_rewrites_once(tmp_path):
    out, eng = _run(
        tmp_path,
        [structured(text="나쁜 글"), structured(text="좋은 글"), structured(text="틀림"), _judge()],
    )
    assert out.status == "generated"
    assert "[재시도 피드백]" in eng.bodies[1]["messages"][-1]["content"]


def test_judge_check_turns_pass_into_named_c2(tmp_path):
    out, _ = _run(
        tmp_path, [structured(text="좋은 글"), structured(text="틀림"), _judge(label="same")]
    )
    assert (out.status, out.stage, out.reasons) == ("check_failed", "c2", ["c2.t_label"])
    assert out.c2["verdict"] == "pass" and out.c2["outcome"] == "c2.t_label"


def test_judge_fail_is_untouched_by_judge_check(tmp_path):
    out, _ = _run(
        tmp_path,
        [structured(text="좋은 글"), structured(text="틀림"), _judge("fail", label="same")],
    )
    assert out.reasons == ["c2.verdict_fail"]


def test_negative_without_judge_check_plugin_passes(tmp_path):
    out, _ = _run(
        tmp_path,
        [structured(text="좋은 글"), structured(text="틀림"), _judge(label="same")],
        judge_check=False,
    )
    assert out.status == "generated"


def test_negative_unknown_step_sampling_is_pack_invalid(tmp_path):
    with pytest.raises(GenError) as e:
        P.load_pack(
            _pack(tmp_path / "pack", sampling="hot"), engine_version=GENCORE_VERSION, param_names=()
        )
    assert e.value.error == "pack_invalid"


def test_judge_check_kind_is_check_side():
    assert R.KEY_SIDE["judge_check"] == "check" and "judge_check" in P.PLUGIN_KINDS
