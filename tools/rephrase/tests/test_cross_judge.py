# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험은 환경 변수·몽키패치 설정 뒤에 모듈을 불러야 하는 곳에서 지역 import 를 씀
"""판 2.5 시험 — 교차 판정(paired_models) · 모델 항목의 요청 칸/추론 칸 · 생각 샘 분리 · 판정 점검 목록 · 인용 맞춤(공용) · 새 C1 검사(fc-6).

음성 대조: 추론이 본문에 섞이면 여전히 샘 · 점검 목록 어긋남을 verdict=pass 로 속이면 fail · 낱말·숫자가 바뀐 인용은 맞춰지지 않음 · 같은 모델 판정과 교차 판정은 캐시를 나누지 않음.
fake 엔진(네트워크 없음) — 교차 판정 끝점은 `fake-judge-<판정 모델 이름>` 으로 구분된다."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
import rephrase_testlib as T
from pmodel_rephrase import checks as CK
from pmodel_rephrase import cli as CLI
from pmodel_rephrase import gencore as G
from pmodel_rephrase import params as P
from pmodel_rephrase import rpchk as RPC
from pmodel_rephrase import rpreq as RQ
from pmodel_rephrase import units as U
from pmodel_rephrase._vendor.pmodel_gen import factcheck as FC

OUTPUTS = {"pieces": "rephrase-pilot", "units": "rephrase-pilot-units"}
SEP = {"default": "on", "off_method": "none", "reasoning_channel": "separate"}
JUDGE_SPEC = {
    "repo": None,
    "revision": None,
    "kind": "instruct",
    "family": "gpt-oss",
    "license": "Apache-2.0",
    "thinking": SEP,
    "chat_template_kwargs": {},
    "request_fields": {"reasoning_effort": "low"},
}
PAIR = {"paired_models": {"fake-a": "fake-j"}, "paired_model_specs": {"fake-j": JUDGE_SPEC}}
JUDGE_SERVED = "fake-judge-fake-j"


def go(tmp, *, n=3, knobs=None, env=None, **over):
    out = tmp / "output"
    c, r, b = T.standard_inputs(out, n)
    rc, st, log = T.run(
        "generate",
        T.params(c, r, b, **over),
        out,
        tmp / "run",
        outputs=OUTPUTS,
        knobs=knobs,
        env=env,
    )
    return out, rc, st, log, (c, r, b)


def units_of(out):
    d = T.art_dir(out, "rephrase", "rephrase-pilot-units")
    return d, json.loads((d / "units.json").read_text()), T.rows(d, "units"), T.rows(d, "calls")


def measures(out):
    return json.loads(
        (T.art_dir(out, "rephrase", "rephrase-pilot-units") / "measures.json").read_text()
    )


def postcheck_all(out):
    p = T.art_dir(out, "rephrase", "rephrase-pilot")
    u = T.art_dir(out, "rephrase", "rephrase-pilot-units")
    return CK.postcheck(p, out=out), CK.postcheck(u, out=out)


# ───────────────────────────── 모델 항목: 요청 칸 · 추론 칸 ─────────────────────────────


def test_model_entry_request_fields_merge_into_extra_body_and_default_is_unchanged():
    old = P.GenModel.model_validate(T.model())
    assert old.extra_body() == {"chat_template_kwargs": {"enable_thinking": False}}, (
        "새 칸이 없으면 옛 동작(틀 변수 칸만) 그대로"
    )
    assert old.separate_channel is False
    gpt = P.PairedSpec.model_validate(JUDGE_SPEC)
    assert gpt.extra_body() == {"reasoning_effort": "low"}, (
        "gpt-oss 는 틀 변수 길이 안 통해 최상위 칸만 — 빈 chat_template_kwargs 는 보내지 않음"
    )
    assert gpt.separate_channel is True
    both = P.GenModel.model_validate(
        {
            **T.model(),
            "request_fields": {"reasoning_effort": "low"},
            "reasoning_channel": "separate",
        }
    )
    assert both.extra_body() == {
        "chat_template_kwargs": {"enable_thinking": False},
        "reasoning_effort": "low",
    }
    assert both.separate_channel is True, "최상위 reasoning_channel 로도 선언할 수 있음"
    assert (
        G.extra_body_of({"enable_thinking": False}, {"reasoning_effort": "low"})
        == both.extra_body()
    )
    assert G.extra_body_of(None, None) == {"chat_template_kwargs": {}}


def test_request_fields_cannot_override_reserved_request_keys():
    assert P._RESERVED_REQUEST_FIELDS == G.RESERVED_REQUEST_FIELDS, "두 곳의 예약 목록이 같아야 함"
    for k in ("temperature", "max_tokens", "tools", "chat_template_kwargs", "model"):
        with pytest.raises(ValueError, match="예약"):
            P.GenModel.model_validate({**T.model(), "request_fields": {k: 1}})
        with pytest.raises(G.GenError):
            G.extra_body_of({}, {k: 1})


def test_params_hash_inputs_unchanged_when_new_fields_are_absent(tmp_path):
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 1)
    p = P.RephraseParams.model_validate(T.params(c, r, b))
    d = CLI.params_for(p, "generate", "fake")
    assert "paired_models" not in d and "paired_model_specs" not in d
    assert "request_fields" not in d["model"] and "reasoning_channel" not in d["model"], (
        "새 칸이 비면 지워 옛 params_hash(파생 열쇠)가 그대로"
    )
    assert "instruct_pair" in d["model"], "옛 칸은 그대로"
    p2 = P.RephraseParams.model_validate(T.params(c, r, b, **PAIR))
    d2 = CLI.params_for(p2, "generate", "fake")
    assert d2["paired_models"] == {"fake-a": "fake-j"}
    assert d2["paired_model_specs"]["fake-j"]["request_fields"] == {"reasoning_effort": "low"}
    assert "name" not in d2["paired_model_specs"]["fake-j"], "생략된 name·use 는 적지 않음"


def test_paired_params_are_validated_closed(tmp_path):
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 1)
    with pytest.raises(ValueError, match="paired_model_specs"):
        P.RephraseParams.model_validate(T.params(c, r, b, paired_models={"fake-a": "nope"}))
    with pytest.raises(ValueError, match="paired_models"):
        P.RephraseParams.model_validate(
            T.params(c, r, b, paired_model_specs={"fake-j": JUDGE_SPEC})
        )
    with pytest.raises(ValueError):
        P.RephraseParams.model_validate(
            T.params(
                c,
                r,
                b,
                paired_models={"fake-a": "fake-j"},
                paired_model_specs={"fake-j": {**JUDGE_SPEC, "extra": 1}},
            )
        )
    assert G.paired_choice("other", {"fake-a": "fake-j"}, {"fake-j": 1}) is None
    assert G.paired_choice("fake-a", None, None) is None
    assert G.paired_choice("fake-a", {"fake-a": "fake-j"}, {"fake-j": 7}) == ("fake-j", 7)


# ───────────────────────────── 생각 샘 — 추론 칸 분리 · 도구 호출 인지 ─────────────────────────────


def _raw(content="", *, reasoning=None, tool_args=(), ct=10, rt=None, tool_name="check_draft"):
    msg: dict = {"role": "assistant", "content": content}
    if reasoning is not None:
        msg["reasoning"] = reasoning
    if tool_args:
        msg["tool_calls"] = [
            {"id": f"c{i}", "type": "function", "function": {"name": tool_name, "arguments": a}}
            for i, a in enumerate(tool_args)
        ]
    usage: dict = {"completion_tokens": ct, "prompt_tokens": 100}
    if rt is not None:
        usage["completion_tokens_details"] = {"reasoning_tokens": rt}
    return {"choices": [{"message": msg, "finish_reason": "stop"}], "usage": usage}


def test_think_leak_separate_channel_reasoning_field_is_not_a_leak():
    text = "경찰관은 신고를 하여야 한다."
    raw = _raw(text, reasoning="먼저 조건을 살펴보자…", ct=20)
    assert G.think_leak([raw], text) == "reasoning_content 가 비어 있지 않음", (
        "기존 모델은 그 칸이 차면 샘"
    )
    assert G.think_leak([raw], text, separate_channel=True) is None, (
        "추론 칸을 따로 쓰는 모델은 정상"
    )


def test_think_leak_separate_channel_still_catches_reasoning_inside_content_or_final_text():
    text = "경찰관은 신고를 하여야 한다."
    leaky = _raw("<think>먼저 살펴보자</think>" + text, reasoning="x")
    assert G.think_leak([leaky], text, separate_channel=True) == "응답에 <think> 꼴 표지"
    assert G.think_leak(
        [_raw(text, reasoning="x")], "<think>…</think> " + text, separate_channel=True
    ) == ("글에 <think> 꼴 표지")
    # 표지 없이 본문에 생각이 길게 섞임 — 추론 토큰으로 설명되지 않는 완성 토큰
    body = _raw(text, reasoning="x", ct=900, rt=0)
    assert G.think_leak([body], text, separate_channel=True) is not None


def test_think_leak_ratio_subtracts_reasoning_tokens_or_skips_when_unreported():
    text = "경찰관은 신고를 하여야 한다."  # 15자 — 상한 1.5 × 15 + 64 = 86.5
    assert G.think_leak([_raw(text, ct=400, rt=380)], text, separate_channel=True) is None
    assert G.think_leak([_raw(text, ct=400, rt=100)], text, separate_channel=True) is not None
    assert G.think_leak([_raw(text, ct=400)], text, separate_channel=True) is None, (
        "추론 토큰을 안 주는 끝점은 토큰 비 규칙을 재지 않음"
    )
    assert G.think_leak([_raw(text, ct=400, rt=380)], text) is not None, (
        "추론 칸을 따로 쓴다고 밝히지 않은 모델에는 빼 주지 않음"
    )


def test_think_leak_counts_tool_call_names_and_arguments_as_emitted_text():
    """판 2.5 — qagen 의 도구 호출 인지 비율을 공용으로: 한 턴에 도구를 여럿 부른 인수 토큰은 샘이 아니다."""
    text = "서남지구전투경찰대설치법은 언제 폐지되었습니까?"
    args = [json.dumps({"question": text}, ensure_ascii=False)] * 4
    assert G.think_leak([_raw("", tool_args=args, ct=170)], text) is None
    assert G.think_leak([_raw("", tool_args=args[:1], ct=900)], text) is not None, (
        "숨은 토큰이 많으면 여전히 샘"
    )
    assert G.think_leak([_raw("", tool_args=args, ct=170, reasoning="음…")], text) is not None


def test_separate_channel_generator_runs_and_declared_inline_generator_is_rejected(tmp_path):
    sep_model = {
        **T.model(),
        "thinking": SEP,
        "request_fields": {"reasoning_effort": "low"},
        "chat_template_kwargs": {},
    }
    out, rc, _, log, _ = go(tmp_path / "a", model=sep_model, knobs={"reasoning_always": True})
    assert rc == 0, log
    _, uj, lines, calls = units_of(out)
    assert uj["endpoint"]["think_off"] is None and uj["endpoint"]["reasoning_channel"] == "separate"
    assert all(
        f["check"] != "c1.think_leak"
        for ln in lines
        for a in ln["attempts"]
        for f in a.get("c1_failed", [])
    )
    assert all(c["request"]["extra_body"] == {"reasoning_effort": "low"} for c in calls), (
        "요청 칸이 호출 기록(열쇠)에 들고, 빈 틀 변수 칸은 안 보냄"
    )
    assert postcheck_all(out) == ([], [])
    # 음성 대조 — 같은 끝점인데 「따로 칸」이라고 선언하지 않으면 추론 칸이 찬 것이 샘이라 시작 검사에서 거절
    out2, rc2, st2, log2, _ = go(tmp_path / "b", knobs={"reasoning_always": True})
    assert rc2 != 0 and "thinking_not_off" in json.dumps(st2 or {}, ensure_ascii=False) + log2


# ───────────────────────────── 교차 판정 ─────────────────────────────


def test_cross_judge_routes_judge_cells_to_the_paired_endpoint_and_generation_to_the_main_one(
    tmp_path,
):
    out, rc, _, log, _ = go(tmp_path / "a", **PAIR)
    assert rc == 0, log
    assert postcheck_all(out) == ([], [])
    _, uj, lines, calls = units_of(out)
    assert uj["model"]["served_model"] == "fake-model"
    assert (
        uj["judge_model"]["name"] == "fake-j" and uj["judge_model"]["served_model"] == JUDGE_SERVED
    )
    cells = {c["cell"] for c in calls}
    assert {"gen", "judge"} <= cells
    for c in calls:
        judged = c["cell"] in ("judge", "roundtrip") or (c["cell"] == "probe" and c["unit_id"])
        if c["cell"] == "gen":
            assert c["request"]["model"] == "fake-model"
            assert c["request"]["extra_body"] == {
                "chat_template_kwargs": {"enable_thinking": False}
            }
        elif judged:
            assert c["request"]["model"] == JUDGE_SERVED, f"{c['cell']} 칸은 판정 모델로"
            assert c["request"]["extra_body"] == {"reasoning_effort": "low"}, (
                "판정 모델의 요청 칸을 씀"
            )
    assert {c["request"]["model"] for c in calls if c["cell"] == "probe" and not c["unit_id"]} == {
        "fake-model",
        JUDGE_SERVED,
    }, "끝점 0번 검사는 두 끝점 모두에"
    judged_lines = [ln for ln in lines if ln.get("c2")]
    assert judged_lines and all(
        ln["c2"]["judge_model"]["name"] == "fake-j"
        and ln["c2"]["judge_model"]["served_model"] == JUDGE_SERVED
        for ln in judged_lines
    )
    ms = measures(out)
    assert ms["rephrase.judge_model"] == {
        "paired": True,
        "name": "fake-j",
        "served_model": JUDGE_SERVED,
    }
    assert ms["rephrase.models_used"] == 2
    assert ms["rephrase.judge_probe"]["n"] >= 1, (
        "망침 표본도 판정 모델로 돎(위 모델 검사가 같이 확인)"
    )
    assert uj["judge_model"]["endpoint"]["served_model"] == JUDGE_SERVED


def test_same_model_judge_is_unchanged_and_cross_judge_never_shares_unit_keys_or_call_cache(
    tmp_path,
):
    out_a, rc, _, log, _ = go(tmp_path / "a")
    assert rc == 0, log
    _, uj_a, lines_a, calls_a = units_of(out_a)
    assert "judge_model" not in uj_a and all(
        "judge_model" not in (ln.get("c2") or {}) for ln in lines_a
    )
    ms_a = measures(out_a)
    assert ms_a["rephrase.judge_model"] == {
        "paired": False,
        "name": "fake-a",
        "served_model": "fake-model",
    }
    assert ms_a["rephrase.models_used"] == 1
    # 같은 생성 호출을 재사용(reuse)하며 판정만 교차로 — 같은 out 에 다른 이름으로 산출, 판정 쪽 열쇠는 전부 새로여야 함
    reuse = T.ref_of(out_a, T.art_dir(out_a, "rephrase", "rephrase-pilot-units"))
    pa = json.loads((tmp_path / "a" / "run" / "params.json").read_text())["params"]
    rc2, st2, log2 = T.run(
        "generate",
        {**pa, **PAIR, "reuse": reuse},
        out_a,
        tmp_path / "b" / "run",
        outputs={"pieces": "rp-paired", "units": "rp-paired-units"},
    )
    assert rc2 == 0, log2
    d_b = T.art_dir(out_a, "rephrase", "rp-paired-units")
    lines_b, calls_b = T.rows(d_b, "units"), T.rows(d_b, "calls")
    keys_a = {c["call_key"] for c in calls_a}
    judge_side = {c["call_key"] for c in calls_b if c["request"]["model"] == JUDGE_SERVED}
    gen_side = {
        c["call_key"]
        for c in calls_b
        if c["request"]["model"] == "fake-model" and c["cell"] == "gen"
    }
    assert judge_side and not (judge_side & keys_a), (
        "교차 판정의 호출 열쇠는 같은 모델 판정과 겹치지 않음(캐시 분리)"
    )
    assert gen_side and gen_side <= keys_a, "생성 호출은 같아 재사용됨"
    uk_a = {ln["unit_id"]: ln["attempts"][-1]["unit_key"] for ln in lines_a if ln["attempts"]}
    uk_b = {ln["unit_id"]: ln["attempts"][-1]["unit_key"] for ln in lines_b if ln["attempts"]}
    assert uk_a and all(uk_a[k] != uk_b[k] for k in uk_a), "unit_key 에 판정 모델이 들어 있음"
    ms_b = json.loads((d_b / "measures.json").read_text())
    assert (
        ms_b["rephrase.calls"]["cached_reuse"] > 0
        and ms_b["rephrase.judge_model"]["paired"] is True
    )


def test_cross_judge_verdicts_come_from_the_paired_model_not_the_generator(tmp_path):
    """음성 대조 — 판정 칸 손잡이(fail)가 판정 모델 끝점에서 돌아 그 단위 전부가 판정 탈락."""
    out, rc, _, log, _ = go(tmp_path, knobs={"judge": "fail"}, **PAIR)
    assert rc == 0, log
    _, _, lines, calls = units_of(out)
    assert all(ln["status"] == "check_failed" and ln["stage"] == "c2" for ln in lines)
    assert all(c["request"]["model"] == JUDGE_SERVED for c in calls if c["cell"] == "judge")
    assert postcheck_all(out) == ([], [])


def test_postcheck_catches_a_judge_call_that_went_to_the_generator(tmp_path):
    out, rc, _, log, _ = go(tmp_path, **PAIR)
    assert rc == 0, log
    d = T.art_dir(out, "rephrase", "rephrase-pilot-units")
    uj = json.loads((d / "units.json").read_text())
    uj["judge_model"]["served_model"] = (
        "fake-model"  # 판정 모델 장부 머리를 생성 모델로 바꿔치기 → 경로가 어긋남
    )
    (d / "units.json").write_text(json.dumps(uj, ensure_ascii=False), encoding="utf-8")
    p = P.RephraseParams.model_validate(
        json.loads((tmp_path / "run" / "params.json").read_text())["params"]
    )
    found = CK.post_units(d, out, p)
    assert {f.item for f in found} & {"calls.fields", "calls.paired_routing", "calls.single_model"}


def test_precheck_checks_the_paired_endpoint_like_the_main_one(tmp_path, monkeypatch):
    import httpx

    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 1)
    p = T.params(c, r, b, engine="openai_http", **PAIR)
    main = {
        "url": "http://main.invalid:8000/v1",
        "key_env": "PMODEL_KEY_M",
        "model": "served-m",
        "max_len": 4096,
    }
    pair = {
        "url": "http://pair.invalid:8000/v1",
        "key_env": "PMODEL_KEY_P",
        "model": "served-j",
        "max_len": 4096,
    }
    monkeypatch.setenv("PMODEL_ENDPOINT", json.dumps(main))
    monkeypatch.setenv("PMODEL_KEY_M", "k-main-1")
    monkeypatch.delenv("PMODEL_PAIRED_ENDPOINT", raising=False)

    def factory(models):
        def mk(info):
            def handler(req):
                sid = models[req.url.host.split(".")[0]]
                return httpx.Response(200, json={"data": [{"id": sid, "max_model_len": 4096}]})

            return G.HttpEngine(info, transport=httpx.MockTransport(handler))

        return mk

    monkeypatch.setattr(CK, "ENGINE_FACTORY", factory({"main": "served-m", "pair": "served-j"}))
    got = CK.precheck("generate", p, out)
    assert [(x.error, x.item) for x in got] == [
        ("endpoint_not_declared", "endpoint.paired_declared")
    ], "paired_models 가 이 모델을 가리키는데 판정 끝점 표가 없음 → 분명한 오류"
    assert "PMODEL_PAIRED_ENDPOINT" in got[0].message
    monkeypatch.setenv("PMODEL_PAIRED_ENDPOINT", json.dumps(pair))
    monkeypatch.delenv("PMODEL_KEY_P", raising=False)
    got = CK.precheck("generate", p, out)
    assert [(x.error, x.item) for x in got] == [
        ("endpoint_key_missing", "endpoint.paired_key_present")
    ]
    monkeypatch.setenv("PMODEL_KEY_P", "k-pair-1")
    assert CK.precheck("generate", p, out) == []
    monkeypatch.setattr(CK, "ENGINE_FACTORY", factory({"main": "served-m", "pair": "other-model"}))
    got = CK.precheck("generate", p, out)
    assert [(x.error, x.item) for x in got] == [
        ("endpoint_model_mismatch", "endpoint.paired_model_matches")
    ]
    assert "교차 판정 모델(fake-j)" in got[0].message
    # 이 run 의 모델이 paired_models 의 열쇠가 아니면 판정 끝점은 보지 않음(env 가 없어도 통과)
    monkeypatch.delenv("PMODEL_PAIRED_ENDPOINT", raising=False)
    monkeypatch.setattr(CK, "ENGINE_FACTORY", factory({"main": "served-m"}))
    p2 = T.params(
        c,
        r,
        b,
        engine="openai_http",
        paired_models={"someone-else": "fake-j"},
        paired_model_specs={"fake-j": JUDGE_SPEC},
    )
    assert CK.precheck("generate", p2, out) == []


# ───────────────────────────── 판정 점검 목록 · 인용 맞춤 ─────────────────────────────

SRC = "피고인은 2024. 3. 1. 서울 마포구에서 피해자에게 상해를 입혔다. 원심은 징역 1년 6개월을 선고하였다."


def _judged(
    checklist, verdict="pass", reasons=(), quote="서울 마포구에서 피해자에게 상해를 입혔다"
):
    d = {"verdict": verdict, "reasons": list(reasons), "quotes": [{"claim": "c", "quote": quote}]}
    if checklist is not None:
        d["checklist"] = checklist
    return d


def _full(ok=True, bad=None):
    return [{"item": i, "ok": (i != bad) and ok} for i in T.RJ_CHECKLIST_V2]


def test_check_judge_checklist_forces_fail_on_any_false_item_even_if_verdict_is_pass():
    r = G.check_judge(_judged(_full()), SRC, U.RJ_REASONS, checklist_items=T.RJ_CHECKLIST_V2)
    assert r.outcome == "pass" and r.checklist and not r.checklist_override
    r = G.check_judge(
        _judged(_full(bad="conditions")), SRC, U.RJ_REASONS, checklist_items=T.RJ_CHECKLIST_V2
    )
    assert (
        r.outcome == "fail"
        and r.verdict == "fail"
        and r.reasons == ["other"]
        and r.checklist_override
    ), "pass 라고 말해도 한 항목이라도 false 면 코드가 fail 로 내림(음성 대조)"
    r = G.check_judge(
        _judged(_full(bad="numbers"), verdict="fail", reasons=["condition_changed"]),
        SRC,
        U.RJ_REASONS,
        checklist_items=T.RJ_CHECKLIST_V2,
    )
    assert r.outcome == "fail" and r.reasons == ["condition_changed"] and not r.checklist_override


def test_check_judge_checklist_shape_is_enforced_but_absence_is_tolerated():
    kw = {"checklist_items": T.RJ_CHECKLIST_V2}
    assert G.check_judge(_judged(None), SRC, U.RJ_REASONS, **kw).outcome == "pass", (
        "옛 판정(점검 목록 없음)은 그대로"
    )
    assert G.check_judge(_judged(_full()[:-1]), SRC, U.RJ_REASONS, **kw).outcome == "c2.parse", (
        "어려운 항목만 건너뛴 목록으로 통과하지 못함"
    )
    assert G.check_judge(_judged([]), SRC, U.RJ_REASONS, **kw).outcome == "c2.parse"
    assert (
        G.check_judge(
            _judged(_full() + [{"item": "bogus", "ok": True}]), SRC, U.RJ_REASONS, **kw
        ).outcome
        == "c2.parse"
    )
    assert (
        G.check_judge(
            _judged([{"item": "facts_kept", "ok": "yes"}]), SRC, U.RJ_REASONS, **kw
        ).outcome
        == "c2.parse"
    )
    assert G.check_judge(_judged(_full()), SRC, U.RJ_REASONS).outcome == "pass", (
        "항목 이름을 주지 않으면 꼴만 봄"
    )


def test_judge_schema_and_skill_carry_the_same_checklist_items():
    props = U.JUDGE_SCHEMA["properties"]
    # 판 2.14(문장 맞대기 — D2-0486 ①): 문장 짝(pairs) → 점검 목록 → verdict 순 — 짝마다 대 본 뒤 항목에 답하게
    assert list(props)[:2] == ["pairs", "checklist"], "문장 짝·점검 목록이 verdict 앞"
    assert props["checklist"]["items"]["properties"]["item"]["enum"] == list(U.RJ_CHECKLIST_V3)
    assert props["pairs"]["items"]["properties"]["items"]["items"]["enum"] == list(
        U.RJ_CHECKLIST_V3
    )
    assert U.JUDGE_SCHEMA["required"] == ["pairs", "checklist", "verdict", "reasons", "quotes"]
    body = G.load_skill(U.SKILLS_DIR, "rj-base").body
    assert all(f"`{i}`" in body for i in U.RJ_CHECKLIST_V3), (
        "skill 이 일곱 항목을 모두 이름으로 요구"
    )
    for phrase in ("필요한 때", "~하기 위하여", "~에 한하여", "하여야 한다", "아니 된다"):
        assert phrase in body, f"점검 목록이 {phrase!r} 류의 조건·양태 문구를 짚음"


def test_fake_judge_fills_checklist_and_conflict_mode_is_forced_to_fail(tmp_path):
    out, rc, _, log, _ = go(tmp_path / "a")
    assert rc == 0, log
    _, _, lines, _ = units_of(out)
    ok = [ln for ln in lines if ln["status"] == "generated"]
    assert ok and all(
        [c["item"] for c in ln["c2"]["checklist"]] == list(U.RJ_CHECKLIST_V3)
        and all(c["ok"] for c in ln["c2"]["checklist"])
        for ln in ok
    )
    out2, rc, _, log, _ = go(tmp_path / "b", knobs={"judge": "checklist_conflict"})
    assert rc == 0, log
    _, _, lines2, _ = units_of(out2)
    assert all(
        ln["status"] == "check_failed" and ln["stage"] == "c2" and ln["c2"]["checklist_override"]
        for ln in lines2
    )
    assert postcheck_all(out2) == ([], [])


def test_snap_quote_is_shared_and_only_fixes_whitespace_and_punctuation():
    src = "피고인은 2024. 3. 1. 서울 마포구에서  피해자에게 상해를 입혔다. 원심은 징역 1년 6개월을 선고하였다."
    assert G.snap_quote("피고인은 2024, 3, 1, 서울 마포구에서 피해자에게", src) is not None
    real = G.snap_quote("‘서울 마포구에서 피해자에게 상해를’ 입혔다", src)
    assert real and real in src, "공백·따옴표 종류만 다르면 원문 실제 글로"
    assert G.snap_quote("서울 마포구에서  피해자에게 상해를 입혔다", src) is None, (
        "이미 정확히 일치하면 건드리지 않음"
    )
    assert G.snap_quote("징역 2년 6개월을 선고하였다", src) is None, (
        "숫자가 바뀐 인용은 맞추지 않음(음성 대조)"
    )
    assert G.snap_quote("서울 마포구", src) is None, "6자 미만(정규화 뒤)은 우연 일치가 많아 그대로"
    structured, log = G.snap_judge_quotes(
        {
            "verdict": "pass",
            "reasons": [],
            "quotes": [{"claim": "c", "quote": "서울 마포구에서, 피해자에게 상해를"}],
        },
        src,
    )
    assert log and structured["quotes"][0]["quote"] in src
    res = G.check_judge_snapped(
        {
            "verdict": "pass",
            "reasons": [],
            "quotes": [{"claim": "c", "quote": "서울 마포구에서, 피해자에게 상해를"}],
        },
        src,
        U.RJ_REASONS,
    )
    assert (
        res.outcome == "pass"
        and res.quotes[0]["snapped_from"] == "서울 마포구에서, 피해자에게 상해를"
    )
    bad = G.check_judge_snapped(
        {
            "verdict": "pass",
            "reasons": [],
            "quotes": [{"claim": "c", "quote": "징역 2년 6개월을 선고하였다"}],
        },
        src,
        U.RJ_REASONS,
    )
    assert bad.outcome == "c2.quote_missing"
    tool = RQ.verify_quote_tool(None, SimpleNamespace(text=src))
    r = tool.fn({"quotes": ["서울 마포구에서, 피해자에게 상해를", "징역 2년 6개월을 선고하였다"]})[
        "results"
    ]
    assert (
        r[0]["found"] is False
        and r[0]["close_match"]["quote_to_use"] in src
        and "close_match" not in r[1]
    )


def test_rephrase_judge_quote_with_different_punctuation_is_snapped_and_recorded(tmp_path):
    out, rc, _, log, _ = go(tmp_path, knobs={"judge": "snap_quote"})
    assert rc == 0, log
    _, _, lines, _ = units_of(out)
    assert lines and all(ln["status"] == "generated" for ln in lines)
    q = lines[0]["c2"]["quotes"][0]
    assert q["found"] and "snapped_from" in q and q["snapped_from"] != q["quote"]
    assert postcheck_all(out) == ([], []), "맞춘 인용은 원문 실제 글이라 postcheck 재대조도 통과"


# ───────────────────────────── 새 C1 검사 (fc-6) ─────────────────────────────

COND_SRC = (
    "경찰관은 필요한 때에는 동행을 요구할 수 있다. 사고가 발생한 경우에 한하여 신고하여야 한다. "
    "다만 인근 주민은 제외한다. 증거를 확보하기 위하여 압수할 수 있다. 계약이 체결된 경우 즉시 통보한다."
)


def test_conditions_check_preserves_condition_phrase_classes():
    ok = "경찰관은 필요하다고 인정하는 때에는 동행을 요구할 수 있다. 사고가 발생한 경우에 한해 신고하여야 한다. 다만 인근 주민은 제외한다. 증거를 확보하기 위해 압수할 수 있다. 계약을 체결한 때 즉시 통보한다."
    assert FC.check_conditions(COND_SRC, ok).status == "pass", (
        "같은 갈래 안의 표현 바꿈(필요한 때↔필요하다고 인정하는 때, 경우↔때, 위하여↔위해)은 허용"
    )
    r = FC.check_conditions(COND_SRC, ok.replace("필요하다고 인정하는 때에는 ", ""))
    assert r.failed and "필요한 때" in r.detail, "필요한 때 구절이 빠짐"
    r = FC.check_conditions(COND_SRC, ok.replace("인근 주민은 제외한다", "주민은 포함한다"))
    assert r.failed and ("인근" in r.detail or "제외" in r.detail)
    assert FC.check_conditions(COND_SRC, ok + " 또한 신고한 경우에 한하여 보상한다.").failed, (
        "한정(에 한하여)이 새로 생겨도 탈락"
    )
    assert FC.check_conditions(
        COND_SRC, ok.replace("증거를 확보하기 위해 압수할 수 있다", "증거를 압수할 수 있다")
    ).failed, "목적(하기 위하여)이 빠짐"
    assert FC.check_conditions("개념을 설명한다.", "개념을 풀이한다.").status == "skip"


def test_conditions_check_tolerates_small_when_drops_only_in_long_texts():
    five = "그 경우 A 한다. " + "B 한 경우 C 한다. " * 5
    assert FC.condition_counts(five)["when"] == 5
    assert (
        FC.check_conditions(five, five.replace("B 한 경우 C", "B 하면 C", 1)).status == "pass"
    )  # 다른 갈래 표현이어도 개수만 비교
    one_less = five.replace("B 한 경우 C 한다. ", "B C 한다. ", 1)
    assert FC.check_conditions(five, one_less).status == "pass", (
        "5개 중 1개는 문장을 합치며 줄 수 있음"
    )
    four = "B 한 경우 C 한다. " * 4
    assert FC.check_conditions(four, four.replace("B 한 경우 C 한다. ", "B C 한다. ", 1)).failed, (
        "4개 중 1개 감소는 탈락(음성 대조)"
    )


def test_table_rows_check_counts_content_rows_and_ignores_empty_cell_rows():
    src = "머리말\n\n| 구분 | 값 |\n| --- | --- |\n| A | 1 |\n| B | 2 |\n| | |\n\n맺음말"
    assert FC.table_rows(src) == 3
    assert FC.check_table_rows(src, src.replace("머리말", "도입")).status == "pass"
    assert FC.check_table_rows(src, src.replace("| B | 2 |\n", "")).failed, "표 줄이 빠짐"
    assert FC.check_table_rows(src, src + "\n| C | 3 |").failed, "표 줄이 늘어남"
    assert FC.check_table_rows(src, src.replace("| | |\n", "")).status == "pass", (
        "빈 칸 줄은 지워도 뜻이 같음"
    )
    assert FC.check_table_rows(src, "표를 문장으로 풀어 썼다.").failed
    assert FC.check_table_rows("표 없는 글", "표 없는 글").status == "skip"


def test_format_artifacts_check_catches_literal_escapes_tags_and_labels_unless_in_source():
    src = "경찰관은 신고하여야 한다."
    assert FC.check_format_artifacts(src, "경찰관은 신고를 하여야 한다.").status == "pass"
    for bad in (
        "경찰관은\\n신고하여야 한다.",
        "<rewritten>경찰관은 신고하여야 한다.</rewritten>",
        "경찰관은 신고하여야 한다. </text>",
        "[정답] 경찰관은 신고하여야 한다.",
        '{"text": "경찰관은 신고하여야 한다."}',
        "<원문>경찰관은 신고하여야 한다.</원문>",
    ):
        assert FC.check_format_artifacts(src, bad).failed, bad
    assert (
        FC.check_format_artifacts("경로 C:\\new\\table", "경로 C:\\new\\table 이다").status
        == "pass"
    ), "원문에 같은 표지가 있으면 그 수만큼은 허용"
    assert FC.check_format_artifacts("경로 C:\\new", "경로 C:\\new\\temp\\x").failed, (
        "원문보다 늘면 탈락"
    )


def test_new_checks_are_in_run_checks_and_the_config_switches():
    ids = [r.check for r in FC.run_checks(COND_SRC, COND_SRC, legal_quoted=False)]
    assert ids == list(FC.CHECK_IDS) and {
        "rp.conditions",
        "rp.table_rows",
        "rp.format_artifacts",
    } <= set(ids)
    assert {"rp.conditions", "rp.table_rows", "rp.format_artifacts"} <= set(RPC.C1_IDS)
    assert (
        "rp.format_artifacts" in RPC.ALWAYS_ON and RPC.CHECK_SHORT["conditions"] == "rp.conditions"
    )
    assert RPC.CHECK_SHORT["table_rows"] == "rp.table_rows"
    p_def = P.RephraseParams.model_construct(fact_checks=["numbers"], boundary_terms=["이상"])
    assert "rp.conditions" not in CK._enabled(p_def) and "rp.format_artifacts" in CK._enabled(p_def)
    p_on = P.RephraseParams.model_construct(
        fact_checks=["numbers", "conditions", "table_rows"], boundary_terms=["이상"]
    )
    assert {"rp.conditions", "rp.table_rows", "rp.format_artifacts"} <= CK._enabled(p_on)


def test_new_checks_have_plain_korean_feedback_lines():
    ok = COND_SRC.replace("필요한 때에는 ", "")
    lines = FC.explain_failure("rp.conditions", COND_SRC, ok)
    assert lines and "필요한 때" in lines[0] and "조건" in lines[0]
    assert "표" in FC.explain_failure("rp.table_rows", "| a | 1 |\n| b | 2 |", "| a | 1 |")[0]
    fa = FC.explain_failure("rp.format_artifacts", "원문", "본문\\n본문")
    assert fa and "본문만" in fa[0]
    assert (
        FC.CHECK_LABEL["rp.conditions"]
        and FC.CHECK_LABEL["rp.table_rows"]
        and FC.CHECK_LABEL["rp.format_artifacts"]
    )


def test_separate_channel_zero_reported_reasoning_tokens_is_not_a_leak():
    """vLLM gpt-oss 는 추론 칸이 차도 reasoning_tokens = 0 을 알림 — 짧은 답(「거짓」)을 토큰 비로 샘 판정하면 안 됨(2026-11-13 실험)."""
    from pmodel_rephrase import gencore as G

    raw = {
        "choices": [{"message": {"content": '{"answer": "거짓"}', "reasoning": "생각 " * 200}}],
        "usage": {
            "completion_tokens": 300,
            "completion_tokens_details": {"reasoning_tokens": 0},
        },  # 실측: 완성 206·추론 375자
    }
    assert G.think_leak([raw], "거짓", separate_channel=True) is None
    # 음성 대조: 따로 칸이 아닌 모델이면 추론 칸 자체가 샘
    assert G.think_leak([raw], "거짓", separate_channel=False) is not None
    # 음성 대조: 따로 칸이어도 본문에 생각 표지가 섞이면 샘
    bad = {**raw, "choices": [{"message": {"content": "<think>음</think>거짓", "reasoning": "x"}}]}
    assert G.think_leak([bad], "거짓", separate_channel=True) is not None
