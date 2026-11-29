# SPDX-License-Identifier: Apache-2.0
"""엔진 gc-16 — examgen 채택 규칙 판 2(docs/tools/examgen.md §20.11 E1)가 쓰는 두 장치. 둘 다 선언·플러그인이 없으면 옛 동작.

① 단계 반복 표 `steps[].votes: k` — 첫 호출이 그 단계 검사를 통과하면 같은 요청 바이트로 k − 1 번 더 부름(배정 「r<k>」 씨앗 — 시드만 다름).
   구조 출력 묶음은 `ctx.state.memo["votes"][<단계>]`(검사·판정 결정 플러그인이 읽음) · 반복 호출에도 내장 c1.* · 단위 줄 시도에 `votes` 열쇠 칸.
② 판정 결정 훅 `plugins.judge_decide` — 판정 칸 최종 결과를 모델 verdict 대신 도구 규칙이 정함(verdict fail 도 pass 로 둘 수 있음, 이유는 남음). None 이면 옛 길.
음성 대조: votes 를 0·불리언으로 적음 → pack_invalid · 첫 호출 탈락이면 반복을 부르지 않음 · 선언 없는 묶음은 호출 수·시도 줄이 옛 꼴."""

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
from pmodel_gen.ledger import seed_for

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


def _pack(root, *, votes="2", decide=True, judge_check=False):
    root.mkdir(parents=True, exist_ok=True)
    vt = f", votes: {votes}" if votes else ""
    plug = "  judge_decide: [t.decide]\n" if decide else ""
    plug += "  judge_check: [t.jcheck]\n" if judge_check else ""
    (root / "pack.yaml").write_text(
        'schema: pack-1\nid: gc16-mini\nversion: "1.0"\npurpose: sft\noutput: {type: synthetic_jsonl, role: items}\nengine: {min: gc-16}\n'
        f"plugins:\n  feedback: [t.c1fb]\n  record: [t.record]\n{plug}"
        "compose:\n  gen.write: [base]\n  gen.assess: [base]\n  judge: [base]\n"
        "prompts:\n  gen.write: {id: w-1, user: prompts/write.user.txt}\n  gen.assess: {id: a-1, user: prompts/assess.user.txt}\n"
        "  judge: {id: j-1, user: prompts/judge.user.txt}\n"
        "flow:\n  generate:\n    steps:\n"
        "      - {name: write, schema: schemas/text.schema.json, final_tool: WriteOut}\n"
        f"      - {{name: assess, schema: schemas/text.schema.json, final_tool: AssessOut, sampling: judge{vt}}}\n"
        "  check: {bundle: checks.yaml}\n"
        "  rewrite: {after_c1: 1, c1_feedback: t.c1fb}\n"
        "  judge: {checklist: checklists/judge.yaml, schema: schemas/judge.schema.json, final_tool: JudgeOut, quote_recheck: true}\n"
        "record: record.yaml\n",
        encoding="utf-8",
    )
    (root / "checks.yaml").write_text(
        "checks:\n  - {name: t.w_ok, step: write, always: true}\n  - {name: t.a_ok, step: assess, always: true}\n"
        "  - {name: t.vote, step: assess, always: true}\n",
        encoding="utf-8",
    )
    (root / "record.yaml").write_text(
        "kind: sft_chat\nplugin: t.record\nfields: {text: 응답}\n", encoding="utf-8"
    )
    (root / "skills" / "base").mkdir(parents=True, exist_ok=True)
    (root / "skills" / "base" / "SKILL.md").write_text(skill("base"), encoding="utf-8")
    (root / "prompts").mkdir(exist_ok=True)
    for n in ("write", "assess"):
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
        "reasons: [not_false, minor, other]\nitems:\n  - {id: false_ok, text: 틀렸다}\n",
        encoding="utf-8",
    )
    return root


REG = R.Registry()
SEEN: dict = {}


@REG.register("feedback", "t.c1fb", version=1)
def c1fb(ctx, report, g):
    return None if ctx.state.step == "assess" else "[재시도 피드백] 고치십시오"


@REG.register("check", "t.w_ok", version=1)
def w_ok(ctx, draft, args):
    return PF.CheckOne("t.w_ok", draft.text != "나쁜 글", "나쁜 글")


@REG.register("check", "t.a_ok", version=1)
def a_ok(ctx, draft, args):
    return PF.CheckOne("t.a_ok", draft.text in ("틀림", "쉬움"), "판정 단계가 틀림이라 하지 않음")


@REG.register("check", "t.vote", version=1)
def vote(ctx, draft, args):
    """반복 표가 있으면 두 답이 모두 「쉬움」일 때 탈락, 없으면 재지 않음."""
    vs = (ctx.state.memo.get("votes") or {}).get(draft.step)
    if not vs:
        return PF.CheckOne("t.vote", None, "반복 표 없음")
    return PF.CheckOne(
        "t.vote", not all((v or {}).get("text") == "쉬움" for v in vs), "두 번 모두 쉬움"
    )


@REG.register("judge_decide", "t.decide", version=1)
def decide(ctx, structured_out, res, cell):
    if cell != "judge":
        return None
    SEEN["votes"] = (ctx.state.memo.get("votes") or {}).get("assess")
    SEEN["quotes_ok"] = res.quotes_ok
    lab = (structured_out or {}).get("label")
    if lab == "none":
        return None  # 옛 길(judge_check)
    if lab != "false":
        return "c2.t_label"
    one_easy = any((v or {}).get("text") == "쉬움" for v in SEEN["votes"] or [])
    return "c2.t_vote" if one_easy and "minor" in (structured_out.get("reasons") or []) else "pass"


@REG.register("judge_check", "t.jcheck", version=1)
def jcheck(ctx, structured_out, cell):
    return "c2.t_jcheck"


@REG.register("record", "t.record", version=1)
def record(ctx, outcome):
    return []


def _judge(verdict="pass", label="false", reasons=None):
    return structured(
        verdict=verdict,
        label=label,
        reasons=(reasons or []) if verdict == "pass" else (reasons or ["not_false"]),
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
    SEEN.clear()
    out = run(PF.run_pack_unit(rt, PF.PackUnit("u1", "sha-u1", SRC)))
    return out, eng


def test_votes_second_call_same_bytes_seed_r1(tmp_path):
    out, eng = _run(
        tmp_path,
        [structured(text="좋은 글"), structured(text="틀림"), structured(text="틀림"), _judge()],
    )
    assert out.status == "generated", (out.status, out.reasons)
    w, a1, a2, _j = eng.bodies
    assert a1["messages"] == a2["messages"] and a1["temperature"] == a2["temperature"] == 0
    assert a1["seed"] != a2["seed"]
    assert a2["seed"] == seed_for("t", 7, "u1", "r1", 0, "gen.assess", 0)
    assert a1["seed"] == seed_for("t", 7, "u1", "", 0, "gen.assess", 0)
    att = [x for x in out.attempts if x["step"] == "assess"][0]
    assert len(att["call_keys"]) == 1 and [v["vote"] for v in att["votes"]] == [1]
    assert att["votes"][0]["call_keys"] and att["votes"][0]["call_keys"] != att["call_keys"]
    assert [v["text"] for v in SEEN["votes"]] == ["틀림", "틀림"]


def test_first_call_fail_skips_votes(tmp_path):
    out, eng = _run(tmp_path, [structured(text="좋은 글"), structured(text="같음")])
    assert (out.status, out.stage, out.reasons) == ("check_failed", "c1", ["t.a_ok"])
    assert len(eng.bodies) == 2, "첫 호출이 탈락하면 반복·판정을 부르지 않음"
    assert "votes" not in [x for x in out.attempts if x["step"] == "assess"][0]


def test_vote_check_rejects_before_judge(tmp_path):
    out, eng = _run(
        tmp_path, [structured(text="좋은 글"), structured(text="쉬움"), structured(text="쉬움")]
    )
    assert (out.status, out.stage, out.reasons) == ("check_failed", "c1", ["t.vote"])
    assert len(eng.bodies) == 3, "두 표 탈락이면 판정 칸을 부르지 않음"


def test_vote_builtin_form_failure_is_c1(tmp_path):
    bad = {
        "choices": [
            {"message": {"role": "assistant", "content": '{"text": '}, "finish_reason": "stop"}
        ]
    }
    out, eng = _run(tmp_path, [structured(text="좋은 글"), structured(text="틀림"), bad])
    assert (out.status, out.stage, out.reasons) == ("check_failed", "c1", ["c1.form_parse"])
    att = [x for x in out.attempts if x["step"] == "assess"][0]
    assert any("반복 1" in str(f["detail"]) for f in att["c1_failed"])
    assert att["c1"]["t.vote"] == "skip", "반복 호출 형식 실패면 묶음 검사를 돌리지 않음"


def test_no_votes_declared_is_old_shape(tmp_path):
    out, eng = _run(
        tmp_path, [structured(text="좋은 글"), structured(text="틀림"), _judge()], votes=None
    )
    assert out.status == "generated"
    assert len(eng.bodies) == 3
    assert all("votes" not in x for x in out.attempts)
    assert out.c2["outcome"] == "pass" and SEEN["votes"] is None


def test_votes_one_is_old_behavior(tmp_path):
    out, eng = _run(
        tmp_path, [structured(text="좋은 글"), structured(text="틀림"), _judge()], votes="1"
    )
    assert out.status == "generated" and len(eng.bodies) == 3


def test_judge_decide_can_pass_a_fail_verdict(tmp_path):
    out, _ = _run(
        tmp_path,
        [
            structured(text="좋은 글"),
            structured(text="틀림"),
            structured(text="틀림"),
            _judge("fail", reasons=["minor"]),
        ],
    )
    assert out.status == "generated", (out.status, out.reasons)
    assert (
        out.c2["verdict"] == "fail"
        and out.c2["reasons"] == ["minor"]
        and out.c2["outcome"] == "pass"
    )


def test_judge_decide_names_and_reads_votes(tmp_path):
    out, _ = _run(
        tmp_path,
        [
            structured(text="좋은 글"),
            structured(text="쉬움"),
            structured(text="틀림"),
            _judge("fail", reasons=["minor"]),
        ],
    )
    assert (out.status, out.stage, out.reasons) == ("check_failed", "c2", ["c2.t_vote"])
    out2, _ = _run(
        tmp_path / "b",
        [
            structured(text="좋은 글"),
            structured(text="틀림"),
            structured(text="틀림"),
            _judge(label="same"),
        ],
    )
    assert out2.reasons == ["c2.t_label"]


def test_judge_decide_none_falls_back_to_judge_check(tmp_path):
    out, _ = _run(
        tmp_path,
        [
            structured(text="좋은 글"),
            structured(text="틀림"),
            structured(text="틀림"),
            _judge(label="none"),
        ],
        judge_check=True,
    )
    assert out.reasons == ["c2.t_jcheck"]
    out2, _ = _run(
        tmp_path / "b",
        [structured(text="좋은 글"), structured(text="틀림"), structured(text="틀림"), _judge()],
        judge_check=True,
    )
    assert out2.status == "generated", "결정 훅이 정하면 judge_check 를 부르지 않음"


def test_negative_without_decide_plugin_fail_stays_fail(tmp_path):
    out, _ = _run(
        tmp_path,
        [
            structured(text="좋은 글"),
            structured(text="틀림"),
            structured(text="틀림"),
            _judge("fail", reasons=["minor"]),
        ],
        decide=False,
    )
    assert out.reasons == ["c2.verdict_fail"]


@pytest.mark.parametrize("bad", ["0", "true", "1.5", "-1"])
def test_negative_bad_votes_is_pack_invalid(tmp_path, bad):
    with pytest.raises(GenError) as e:
        P.load_pack(
            _pack(tmp_path / "pack", votes=bad), engine_version=GENCORE_VERSION, param_names=()
        )
    assert e.value.error == "pack_invalid"


def test_judge_decide_kind_is_check_side():
    assert R.KEY_SIDE["judge_decide"] == "check" and "judge_decide" in P.PLUGIN_KINDS
    assert PF.vote_assignment("", 1) == "r1" and PF.vote_assignment("form=a", 2) == "form=a#r2"
