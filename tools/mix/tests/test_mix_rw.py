# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 음성 대조 출력을 보고에 붙임
"""mix 판 9 회차 MX-rw(docs/tools/mix.md §31) — 구현자 최소 자기 시험.

① 경찰 몫 하한 분모 = 총 건수(규칙 police)·params.shares_sum ② 새 명령 sft-instruct-start(S_C) ③ 응답 재작성 산출(sft_rewritten_jsonl)을
human 역할로 받기(가짜 respgen 산출 — rw_fixture) ④ 되새김 0 이면 blend 가 되새김 입력 거부 ⑤ mix.sft_forms 보고.
계약·골든·음성 대조의 본 시험은 test-engineer 몫 — 여기는 「돌고, 거부해야 할 때 거부한다」까지(음성 대조 출력은 print 로 보고에 붙임).
"""

from __future__ import annotations

import copy
import json
import tomllib
from pathlib import Path
from typing import Any

import blend_fixture as BF
import census_fixture as CF
import pytest
import rw_fixture as RW
import sft_fixture as S
from pmodel_core import manifest as mf
from pmodel_mix import sftmix
from pmodel_mix.shards import iter_shards

SC = "sft-instruct-start"


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> S.World:
    w = S.World(tmp_path_factory.mktemp("rw"))
    w.model = RW.make_model(w.out)  # type: ignore[attr-defined]
    w.rw = RW.make_rewritten(w.out, "respgen-trainset", w.human, w.model)  # type: ignore[attr-defined]
    return w


def _meas(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def _fail(st: dict[str, Any] | None) -> tuple[str, list[str], list[str]]:
    assert st is not None
    fs = st.get("failures") or []
    return st["error_type"], [x["item"] for x in fs], [x["message"] for x in fs]


def sc_params(w: S.World, over: dict[str, Any] | None = None, **kw: Any) -> dict[str, Any]:
    """S_C 배선 흉내 — 세 값만 S_C 키(sft.mix.instruct_start_*·sft.instruct_start.max_records)에서."""
    v = S.config_views({"sft.instruct_start.max_records": 50, **(over or {})})
    sft = v["cfg_sft"]
    p = w.params(v)
    p.update(
        police_share_min=sft["mix"]["instruct_start_police_share_min"],
        general_ratio=sft["mix"]["instruct_start_general_ratio"],
        sft_total_records=sft["instruct_start"]["max_records"],
    )
    p.update(kw)
    return p


def rw_params(w: S.World, human: list[Path], **kw: Any) -> dict[str, Any]:
    p = w.params(response_form=RW.FORM, human=[w.ref(h) for h in human])
    p.update(kw)
    return p


# ───────────────────────────── ① 전체 기준 · 몫 합 ─────────────────────────────


def test_police_denominator_is_total_and_composition(world: S.World) -> None:
    rc, st, err = S.run_sft(world, world.root / "s-base", world.params())
    assert rc == 0, err
    d = world.out / st["mixed"]
    m = _meas(d)
    pol = m["mix.shares"]["police"]
    assert (
        pol["denominator"] == 100
        and pol["numerator"] >= 40
        and pol["key"] == "sft.mix.police_share_min"
    )
    comp = m["mix.sft_composition"]
    assert sum(v["records"] for v in comp.values()) == 100
    assert comp["police"]["records"] == pol["numerator"]
    assert (
        comp["general"]["records"] + comp["safety"]["records"]
        == m["mix.shares"]["general"]["numerator"]
    )
    assert m["mix.line"] == "S" and m["mix.rewrite"] == {"by_input": {}, "applied_share": None}
    fm = m["mix.sft_forms"]
    assert set(fm["by_bucket"]) == {"domain", "general", "safety"} and fm["mcq"]["records"] == 0
    assert sum(sum(c.values()) for c in fm["by_bucket"].values()) == 100
    assert sftmix.postcheck(d) == []
    # 음성 대조: 구성·꼴·갈래 표시 measure 를 바꾸면 사후 재셈이 잡음
    for k, f in (
        (
            "mix.sft_composition",
            lambda x: x["police"].__setitem__("records", x["police"]["records"] + 1),
        ),
        ("mix.sft_forms", lambda x: x["mcq"].__setitem__("records", 1)),
        ("mix.line", None),
    ):
        bad = copy.deepcopy(m)
        if f is None:
            bad[k] = "S_C"
        else:
            f(bad[k])
        probs = sftmix.postcheck(d, measures=bad)
        assert any(n == "mix.shares_recount" for n, _m in probs), (k, probs)
        print(
            "음성 대조[measure 변조",
            k,
            "] →",
            [x for x in probs if x[0] == "mix.shares_recount"][:1],
        )


@pytest.mark.parametrize(
    ("over", "why"),
    [
        ({"sft.mix.police_share_min": 0.75}, "일반 0.3 + 경찰 0.75 > 1"),
        ({"sft.general_ratio": 0.02}, "안전 0.03 > 일반 0.02"),
    ],
)
def test_shares_sum_refuses(world: S.World, over: dict[str, Any], why: str) -> None:
    v = S.config_views(over)
    rc, st, _e = S.run_sft(
        world, world.root / f"neg-sum-{why[:6]}", world.params(v), precheck_only=True
    )
    err, items, msgs = _fail(st)
    assert rc == 2 and err == "param_invalid" and "params.shares_sum" in items, (err, items)
    print("음성 대조[몫 합 —", why, "] →", msgs[items.index("params.shares_sum")])


# ───────────────────────────── ② S_C ─────────────────────────────


def test_instruct_start_runs_with_its_own_keys(world: S.World) -> None:
    rc, st, err = S.run_sft(world, world.root / "sc", sc_params(world), name="sft-sc", command=SC)
    assert rc == 0, err
    d = world.out / st["mixed"]
    m = _meas(d)
    assert m["mix.line"] == "S_C"
    sh = m["mix.shares"]
    assert (
        sh["police"]["nominal"] == 0.8
        and sh["police"]["key"] == "sft.mix.instruct_start_police_share_min"
    )
    assert sh["police"]["numerator"] >= 40 and sh["total"]["realized"] == 50
    assert sh["total"]["key"] == "sft.instruct_start.max_records"
    assert (
        sh["general"]["key"] == "sft.mix.instruct_start_general_ratio"
        and sh["general"]["nominal"] == 0.1
    )

    body = mf.read_resolved_config(d / "resolved_config.yaml")["body"]
    with (Path(__file__).resolve().parents[1] / "tool.toml").open("rb") as f:
        version = tomllib.load(f)["tool"]["contract_version"]
    # 판 12(mix.md §42.4 — 회차 MX-ov): sft·sft-instruct-start 는 출력 규칙이 정해진 판 11 을 그대로 적음(도구 판은 12 — [compat] 골든)
    import pmodel_mix  # noqa: PLC0415

    assert version == pmodel_mix.CONTRACT_VERSION
    assert (
        body["command"] == SC and body["contract_version"] == pmodel_mix.RULES_V11_CONTRACT_VERSION
    )
    assert sftmix.postcheck(d) == []


def test_instruct_start_pending_general_ratio(world: S.World) -> None:
    p = sc_params(world, {"sft.mix.instruct_start_general_ratio": "pending"})
    rc, st, _e = S.run_sft(world, world.root / "sc-pending", p, command=SC, precheck_only=True)
    err, items, msgs = _fail(st)
    assert rc == 2 and err == "param_value_missing", (err, msgs)
    assert any("sft.mix.instruct_start_general_ratio" in x for x in msgs)
    print("음성 대조[S_C 일반 몫 pending] →", msgs[0])


def test_instruct_start_rejects_s_value(world: S.World) -> None:
    """S_C 에 S 의 경찰 하한(0.4 — sft.mix.police_share_min)을 넘기면 S_C 키(0.80)와 대조해 거부."""
    p = sc_params(world, police_share_min=0.4)
    rc, st, _e = S.run_sft(world, world.root / "sc-wrong", p, command=SC, precheck_only=True)
    err, _items, msgs = _fail(st)
    assert rc == 2 and err == "config_value_mismatch", (err, msgs)
    assert any("instruct_start_police_share_min" in x for x in msgs)


# ───────────────────────────── ③ 재작성 받기 ─────────────────────────────


def test_rewritten_input_runs(world: S.World) -> None:
    rc, st, err = S.run_sft(
        world, world.root / "rw-ok", rw_params(world, [world.rw]), name="sft-rw"
    )
    assert rc == 0, err
    d = world.out / st["mixed"]
    m = _meas(d)
    rw = m["mix.rewrite"]
    ((k, v),) = rw["by_input"].items()
    assert (
        k == "human[0]"
        and v["records_seen"] == v["applied"] + v["passed_through"]
        and v["applied"] > 0
    )
    assert (
        v["rewriter_content_id"]
        == json.loads((world.model / "manifest.json").read_text())["content_id"]
    )
    assert v["producer_dropped"] == {"answer_mismatch": 0} and isinstance(v["source"], list)
    rows = list(iter_shards(d / "records"))
    # 생성 입력(sftgen) 기록에는 meta.rewrite 가 없음 — 재작성 입력에서 온 기록만 봄
    hum = [r for r in rows if r["meta"]["mix"]["input"] == "human[0]"]
    assert hum and all("rewrite" in r["meta"] for r in hum)
    applied = sum(1 for r in hum if r["meta"]["rewrite"]["applied"])
    assert applied > 0 and rw["applied_share"] == applied / len(rows)
    assert all(
        r["meta"]["rewrite"]["applied"]
        for r in hum
        if r["meta"]["task"]["form"] in sftmix.RW_FORMS_V1
    )
    assert sftmix.postcheck(d) == []
    bad = copy.deepcopy(m)
    bad["mix.rewrite"]["applied_share"] = 0.5
    assert any(n == "mix.shares_recount" for n, _m in sftmix.postcheck(d, measures=bad))


def test_original_plus_rewritten_refused(world: S.World) -> None:
    rc, st, _e = S.run_sft(
        world, world.root / "rw-dbl", rw_params(world, [world.human, world.rw]), precheck_only=True
    )
    err, items, msgs = _fail(st)
    assert rc == 2 and err == "input_invalid" and "inputs.rewrite_not_doubled" in items
    print("음성 대조[원 산출 + 재작성 함께] →", msgs[items.index("inputs.rewrite_not_doubled")])


def test_raw_target_forms_refused(world: S.World) -> None:
    rc, st, _e = S.run_sft(
        world, world.root / "rw-raw", rw_params(world, [world.human]), precheck_only=True
    )
    err, items, msgs = _fail(st)
    assert rc == 2 and err == "response_form_unmet" and items == ["inputs.response_form"], (
        err,
        items,
    )
    print("음성 대조[재작성 안 된 대상 꼴] →", msgs[0])
    # 꼴 설정이 비면(배선 전) 이 검사는 하지 않음 — 판 8 과 같은 길
    rc, st, err = S.run_sft(world, world.root / "rw-raw-null", world.params(), precheck_only=True)
    assert rc == 0, (st, err)


def test_keep_style_records_meet_form(world: S.World) -> None:
    """respgen D2-0654 ③ — 원 응답 유지 꼴(applied true · prompt_ref rw-keep-1 · model·engine null)은 「꼴 충족」으로 받음(response_form_unmet 아님).
    respgen 대상 표의 date 꼴(deadline_calc)이 RW_FORMS_V1 안에 그대로 있음 — 사본 표는 바뀌지 않음."""
    assert "date" in sftmix.RW_FORMS_V1
    kept = RW.make_rewritten(world.out, "respgen-keep", world.human, world.model, keep_style=5)
    rows = list(iter_shards(kept / "records"))
    assert sum(1 for r in rows if (r["meta"]["rewrite"].get("prompt_ref") == "rw-keep-1")) == 5
    rc, st, err = S.run_sft(
        world, world.root / "rw-keep", rw_params(world, [kept]), precheck_only=True
    )
    # 꼴 검사만 봄(이 fixture 는 HEAD 에서 설정 실키 police_share_extra 등과 어긋나 config_value_mismatch 로 이미 실패 — 이 회차와 무관)
    items = [x["item"] for x in (st or {}).get("failures") or []]
    assert rc == 0 or "inputs.response_form" not in items, (st, err)
    assert "inputs.response_form" not in items, items
    # 음성 대조 — 같은 재료에서 유지 꼴 기록의 applied 를 거짓으로 두면 꼴 검사가 잡음
    bad = RW.make_rewritten(world.out, "respgen-keep-unap", world.human, world.model, unapplied=5)
    rc, st, _e = S.run_sft(
        world, world.root / "rw-keep-unap", rw_params(world, [bad]), precheck_only=True
    )
    items = [x["item"] for x in (st or {}).get("failures") or []]
    assert rc == 2 and "inputs.response_form" in items, items


def test_unapplied_target_in_rewritten_refused(world: S.World) -> None:
    bad = RW.make_rewritten(world.out, "respgen-unapplied", world.human, world.model, unapplied=2)
    rc, st, _e = S.run_sft(
        world, world.root / "rw-unap", rw_params(world, [bad]), precheck_only=True
    )
    err, items, msgs = _fail(st)
    assert rc == 2 and err == "response_form_unmet" and "applied" in msgs[0], msgs


def test_two_rewriters_refused(world: S.World) -> None:
    m2 = RW.make_model(world.out, "rw-model-2")
    other = S.make_sft(
        world.out,
        "trainset-sft-b",
        [S.sft_record("law", 300 + n, tags=["criminal_statute_qa"]) for n in range(5)],
        world.clean,
        world.reg0,
    )
    rw2 = RW.make_rewritten(world.out, "respgen-b", other, m2)
    rc, st, _e = S.run_sft(
        world, world.root / "rw-two", rw_params(world, [world.rw, rw2]), precheck_only=True
    )
    err, items, msgs = _fail(st)
    assert rc == 2 and err == "input_invalid" and "inputs.rewriter_single" in items, (err, items)
    print("음성 대조[재작성 모델 둘] →", msgs[items.index("inputs.rewriter_single")])


def test_sample_rewritten_refused(world: S.World) -> None:
    smp = RW.make_rewritten(world.out, "respgen-sample", world.human, world.model, sample=10)
    rc, st, _e = S.run_sft(
        world, world.root / "rw-smp", rw_params(world, [smp]), precheck_only=True
    )
    err, items, _m = _fail(st)
    assert rc == 2 and err == "input_is_sample" and "inputs.not_sample" in items


def test_form_mismatch_refused(world: S.World) -> None:
    fm = RW.make_rewritten(world.out, "respgen-form", world.human, world.model, form="other_form")
    rc, st, _e = S.run_sft(
        world, world.root / "rw-form", rw_params(world, [fm]), precheck_only=True
    )
    _err, items, msgs = _fail(st)
    assert "inputs.producer_config_same" in items and any(
        "sft.response_form.form" in x for x in msgs
    ), msgs


def test_parent_registry_checked_through_records(world: S.World) -> None:
    """재작성 산출에는 보존 목록 부모가 없음 — 부모 records(trainset)의 보존 목록 부모를 봄(§31.5 ⑤)."""
    reg_x = CF.make_registry(world.out, [("law", "law:0098")])
    t = S.make_sft(world.out, "trainset-sft-x", [S.sft_record("law", 400)], world.clean, reg_x)
    rwx = RW.make_rewritten(world.out, "respgen-x", t, world.model)
    rc, st, _e = S.run_sft(
        world, world.root / "rw-reg", rw_params(world, [rwx]), precheck_only=True
    )
    err, items, msgs = _fail(st)
    assert rc == 2 and err == "input_invalid" and "inputs.registry_same" in items, (
        err,
        items,
        msgs,
    )


def test_dropped_noted_in_share_unmet(world: S.World) -> None:
    """실패분은 되채우지 않음 — 몫 미달 문구에 「재작성에서 빠진 기록」(§31.5 ④)."""
    dr = RW.make_rewritten(world.out, "respgen-drop", world.human, world.model, drop_every=2)
    v = S.config_views({"sft.mix.police_share_min": 0.65, "mix.sft_max_repeats": 1})
    p = world.params(v, response_form=RW.FORM, human=[world.ref(dr)])
    rc, st, _e = S.run_sft(world, world.root / "rw-drop", p, precheck_only=True)
    err, _items, msgs = _fail(st)
    assert rc == 2 and err == "share_unmet" and any("재작성에서 빠진 기록" in x for x in msgs), msgs
    print("음성 대조[재작성 실패분 · 몫 미달] →", msgs[0][-120:])


# ───────────────────────────── ④ 되새김 0 ─────────────────────────────


@pytest.fixture(scope="module")
def bworld(tmp_path_factory: pytest.TempPathFactory) -> BF.World:
    return BF.World(tmp_path_factory.mktemp("rwblend"))


def test_replay_zero_refuses_replay_input(bworld: BF.World) -> None:
    v = BF.config_views({"cpt.replay_ratio": 0.0})
    from pmodel_mix import blendmix  # noqa: PLC0415

    f, _ctx = blendmix.precheck(bworld.params(v), bworld.out)
    assert any(x.error == "replay_not_allowed" and x.item == "inputs.replay_unused" for x in f), [
        (x.item, x.error) for x in f
    ]
    print(
        "음성 대조[되새김 0 에 되새김 입력] →",
        next(x.message for x in f if x.error == "replay_not_allowed"),
    )


def test_replay_zero_runs_without_replay(bworld: BF.World) -> None:
    from pmodel_mix import blendmix  # noqa: PLC0415

    over = {"cpt.replay_ratio": 0.0, "replay.channel_sources": None, "replay.english_channel": None}
    v = BF.config_views(over)
    p = bworld.params(v, corpus=[bworld.ref(bworld.domain)])
    f, ctx = blendmix.precheck(p, bworld.out)
    assert ctx.plan is not None, [(x.item, x.error, x.message) for x in f]
    total = sum(u.tokens for u in ctx.plan.units)
    v = BF.config_views({**over, "cpt.budget_tokens": total})
    p = bworld.params(v, corpus=[bworld.ref(bworld.domain)])
    rc, st, err = BF.run_blend(bworld, bworld.root / "run-r0", p, name="blend-r0")
    assert rc == 0, (st, err[-1500:])
    d = bworld.out / st["binidx"]
    m = _meas(d)
    assert m["mix.replay_plan"] == {}
    rep = m["mix.shares"]["replay"]
    assert rep["nominal"] == 0.0 and rep["realized"] == 0 and rep["ok"] is True
    assert not any(k.startswith("channel.") or k == "gutenberg" for k in m["mix.shares"])
    fr = m["mix.adequacy"]["forgetting_risk"]
    assert fr["replay_nominal"] == 0.0 and fr["replay_realized"] == 0 and fr["channels"] == {}
    assert m["mix.adequacy"]["required_tokens"]["replay"] == 0
    assert m["mix.blend_ledger"]["units"]["replay_docs"] == 0
    assert blendmix.postcheck(d) == []
    bad = copy.deepcopy(m)
    bad["mix.replay_plan"] = {"code": {"planned": 0, "eligible": 0, "realized": 0, "lost": 0}}
    assert any("replay_plan" in x for _n, x in blendmix.postcheck(d, measures=bad))
