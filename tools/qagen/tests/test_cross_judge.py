# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험은 환경 변수·몽키패치 설정 뒤에 모듈을 불러야 하는 곳에서 지역 import 를 씀
"""판 2.5 시험(qagen) — 교차 판정(왕복 답·판정·망침 표본이 판정 모델로) · 모델 항목의 요청 칸 · 판정 점검 목록 · 인용 맞춤(공용) ·
새 C1(풀리지 않은 지시어·형식·배울 가치 낮은 정답 거르기, qakit qk-3).

fake 엔진(네트워크 없음) — 교차 판정 끝점은 `fake-judge-<판정 모델 이름>` 으로 구분된다. 음성 대조는 시험마다 「일부러 망가뜨린 입력」이 잡히는지 봄."""

from __future__ import annotations

import json

import pytest
import qagen_testlib as T
from pmodel_qagen import checks as CK
from pmodel_qagen import cli as CLI
from pmodel_qagen import feedback as FB
from pmodel_qagen import gencore as G
from pmodel_qagen import params as P
from pmodel_qagen import qakit as K
from pmodel_qagen import units as U

OUTPUTS = {"items": "qagen-pilot", "units": "qagen-pilot-units"}
ONE_FORM = {"precedent": ["truefalse"], "law": ["value_question"], "manual": ["value_question"]}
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


def go(tmp, *, n=2, knobs=None, env=None, outputs=None, **over):
    out = tmp / "output"
    c, r, b = T.standard_inputs(out, n)
    rc, st, log = T.run(
        "generate",
        T.params(c, r, b, forms=ONE_FORM, **over),
        out,
        tmp / "run",
        outputs=outputs or OUTPUTS,
        knobs=knobs,
        env=env,
    )
    return out, rc, st, log, (c, r, b)


def units_of(out, name="qagen-pilot-units"):
    d = T.art_dir(out, "qagen", name)
    return d, json.loads((d / "units.json").read_text()), T.rows(d, "units"), T.rows(d, "calls")


def slots_of(out, name="qagen-pilot-units"):
    return [ln for ln in units_of(out, name)[2] if ln["kind"] == "slot"]


def measures(out, name="qagen-pilot-units"):
    return json.loads((T.art_dir(out, "qagen", name) / "measures.json").read_text())


def postcheck_all(out):
    return CK.postcheck(T.art_dir(out, "qagen", "qagen-pilot"), out=out), CK.postcheck(
        T.art_dir(out, "qagen", "qagen-pilot-units"), out=out
    )


# ───────────────────────────── 모델 항목 · 파라미터 ─────────────────────────────


def test_model_entry_request_fields_params_hash_and_validation(tmp_path):
    old = P.GenModel.model_validate(T.model())
    assert old.extra_body() == {"chat_template_kwargs": {"enable_thinking": False}}
    gpt = P.PairedSpec.model_validate(JUDGE_SPEC)
    assert gpt.extra_body() == {"reasoning_effort": "low"} and gpt.separate_channel is True
    assert P._RESERVED_REQUEST_FIELDS == G.RESERVED_REQUEST_FIELDS
    with pytest.raises(ValueError, match="예약"):
        P.GenModel.model_validate({**T.model(), "request_fields": {"max_tokens": 5}})
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 1)
    d = CLI.params_for(P.QagenParams.model_validate(T.params(c, r, b)), "generate", "fake")
    assert "paired_models" not in d and "request_fields" not in d["model"], (
        "새 칸이 비면 옛 params_hash 그대로"
    )
    with pytest.raises(ValueError, match="paired_model_specs"):
        P.QagenParams.model_validate(T.params(c, r, b, paired_models={"fake-a": "nope"}))
    with pytest.raises(ValueError, match="paired_models"):
        P.QagenParams.model_validate(T.params(c, r, b, paired_model_specs={"fake-j": JUDGE_SPEC}))


# ───────────────────────────── 교차 판정 ─────────────────────────────


def test_cross_judge_routes_roundtrip_judge_and_probes_to_paired_endpoint(tmp_path):
    out, rc, _, log, _ = go(tmp_path, **PAIR)
    assert rc == 0, log
    assert postcheck_all(out) == ([], [])
    _, uj, lines, calls = units_of(out)
    assert (
        uj["judge_model"]["name"] == "fake-j" and uj["judge_model"]["served_model"] == JUDGE_SERVED
    )
    assert {"gen", "roundtrip", "judge"} <= {c["cell"] for c in calls}
    for c in calls:
        judged = c["cell"] in ("judge", "roundtrip") or (c["cell"] == "probe" and c["unit_id"])
        if c["cell"] == "gen":
            assert c["request"]["model"] == "fake-model"
            assert c["request"]["extra_body"] == {
                "chat_template_kwargs": {"enable_thinking": False}
            }
        elif judged:
            assert c["request"]["model"] == JUDGE_SERVED, f"{c['cell']} 칸은 판정 모델로"
            assert c["request"]["extra_body"] == {"reasoning_effort": "low"}
    sl = [s for s in lines if s["kind"] == "slot" and s.get("c2")]
    assert sl and all(s["c2"]["judge_model"]["name"] == "fake-j" for s in sl)
    ms = measures(out)
    assert ms["qagen.judge_model"] == {
        "paired": True,
        "name": "fake-j",
        "served_model": JUDGE_SERVED,
    }
    assert ms["qagen.models_used"] == 2 and ms["qagen.judge_probe"]["n"] >= 1


def test_cross_judge_roundtrip_mismatch_is_decided_by_the_judge_model_and_recorded(tmp_path):
    out, rc, _, log, _ = go(tmp_path, knobs={"roundtrip": "wrong"}, **PAIR)
    assert rc == 0, log
    sl = slots_of(out)
    assert sl and all(
        s["status"] == "check_failed" and s["c2"]["outcome"] == "c2.roundtrip_mismatch" for s in sl
    )
    assert all(s["c2"]["judge_model"]["served_model"] == JUDGE_SERVED for s in sl), (
        "판정 에이전트를 안 불러도 왕복 모델은 기록"
    )
    _, _, _, calls = units_of(out)
    assert all(c["request"]["model"] == JUDGE_SERVED for c in calls if c["cell"] == "roundtrip")
    assert not [c for c in calls if c["cell"] == "judge"], (
        "불일치면 판정 에이전트를 부르지 않음(옛 규칙 그대로)"
    )


def test_same_model_judge_is_unchanged_and_cross_judge_never_shares_keys_or_cache(tmp_path):
    out, rc, _, log, _ = go(tmp_path / "a")
    assert rc == 0, log
    _, uj_a, lines_a, calls_a = units_of(out)
    assert "judge_model" not in uj_a and all(
        "judge_model" not in (s.get("c2") or {}) for s in lines_a
    )
    ms = measures(out)
    assert ms["qagen.judge_model"] == {
        "paired": False,
        "name": "fake-a",
        "served_model": "fake-model",
    }
    assert ms["qagen.models_used"] == 1
    reuse = T.ref_of(out, T.art_dir(out, "qagen", "qagen-pilot-units"))
    pa = json.loads((tmp_path / "a" / "run" / "params.json").read_text())["params"]
    rc2, _, log2 = T.run(
        "generate",
        {**pa, **PAIR, "reuse": reuse},
        out,
        tmp_path / "b" / "run",
        outputs={"items": "qa-paired", "units": "qa-paired-units"},
    )
    assert rc2 == 0, log2
    d_b = T.art_dir(out, "qagen", "qa-paired-units")
    lines_b, calls_b = T.rows(d_b, "units"), T.rows(d_b, "calls")
    keys_a = {c["call_key"] for c in calls_a}
    judge_side = {c["call_key"] for c in calls_b if c["request"]["model"] == JUDGE_SERVED}
    gen_side = {
        c["call_key"]
        for c in calls_b
        if c["request"]["model"] == "fake-model" and c["cell"] == "gen"
    }
    assert judge_side and not (judge_side & keys_a), (
        "교차 판정의 호출 열쇠는 같은 모델 판정과 겹치지 않음"
    )
    assert gen_side and gen_side <= keys_a

    def uk(ls):
        return {
            s["unit_id"]: s["attempts"][-1]["unit_key"]
            for s in ls
            if s["kind"] == "slot" and s["attempts"]
        }

    ua, ub = uk(lines_a), uk(lines_b)
    assert ua and all(ua[k] != ub[k] for k in ua), "unit_key 에 판정 모델이 들어 있음"


def test_separate_channel_judge_and_generator_do_not_trip_think_leak_in_roundtrip(tmp_path):
    gen = {
        **T.model(),
        "thinking": SEP,
        "chat_template_kwargs": {},
        "request_fields": {"reasoning_effort": "low"},
    }
    out, rc, _, log, _ = go(tmp_path / "a", model=gen, knobs={"reasoning_always": True}, **PAIR)
    assert rc == 0, log
    _, uj, lines, _ = units_of(out)
    assert (
        uj["endpoint"]["think_off"] is None and uj["judge_model"]["endpoint"]["think_off"] is None
    )
    sl = [s for s in lines if s["kind"] == "slot"]
    assert any(s["status"] == "generated" for s in sl)
    assert not [
        s for s in sl if s.get("c2") and (s["c2"].get("roundtrip") or {}).get("match") is False
    ]
    # 음성 대조 — 판정 모델이 「따로 칸」이라고 선언되지 않았는데 추론 칸이 차면 시작 검사에서 거절
    bad_spec = {**JUDGE_SPEC, "thinking": {"default": "on", "off_method": "none"}}
    out2, rc2, st2, log2, _ = go(
        tmp_path / "b",
        model=gen,
        knobs={"reasoning_always": True},
        paired_model_specs={"fake-j": bad_spec},
        paired_models={"fake-a": "fake-j"},
    )
    assert rc2 != 0 and "thinking_not_off" in json.dumps(st2 or {}, ensure_ascii=False) + log2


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
                return httpx.Response(
                    200,
                    json={
                        "data": [{"id": models[req.url.host.split(".")[0]], "max_model_len": 4096}]
                    },
                )

            return G.HttpEngine(info, transport=httpx.MockTransport(handler))

        return mk

    monkeypatch.setattr(CK, "ENGINE_FACTORY", factory({"main": "served-m", "pair": "served-j"}))
    got = CK.precheck("generate", p, out)
    assert [(x.error, x.item) for x in got] == [
        ("endpoint_not_declared", "endpoint.paired_declared")
    ]
    assert "PMODEL_PAIRED_ENDPOINT" in got[0].message
    monkeypatch.setenv("PMODEL_PAIRED_ENDPOINT", json.dumps(pair))
    monkeypatch.delenv("PMODEL_KEY_P", raising=False)
    assert [(x.error, x.item) for x in CK.precheck("generate", p, out)] == [
        ("endpoint_key_missing", "endpoint.paired_key_present")
    ]
    monkeypatch.setenv("PMODEL_KEY_P", "k-pair-1")
    assert CK.precheck("generate", p, out) == []
    monkeypatch.setattr(CK, "ENGINE_FACTORY", factory({"main": "served-m", "pair": "other-model"}))
    got = CK.precheck("generate", p, out)
    assert [(x.error, x.item) for x in got] == [
        ("endpoint_model_mismatch", "endpoint.paired_model_matches")
    ]
    monkeypatch.delenv("PMODEL_PAIRED_ENDPOINT", raising=False)
    monkeypatch.setattr(CK, "ENGINE_FACTORY", factory({"main": "served-m"}))
    p2 = T.params(
        c,
        r,
        b,
        engine="openai_http",
        paired_models={"someone": "fake-j"},
        paired_model_specs={"fake-j": JUDGE_SPEC},
    )
    assert CK.precheck("generate", p2, out) == [], (
        "이 모델이 paired_models 의 열쇠가 아니면 판정 끝점은 안 봄"
    )


# ───────────────────────────── 판정 점검 목록 · 인용 맞춤 ─────────────────────────────


def test_qa_judge_schema_skill_and_override_use_the_qa_checklist():
    props = U.JUDGE_SCHEMA["properties"]
    # 판 3.5(묶음 3.6) — 대조 표 짝(pairs)을 먼저 적고 점검표 V5 를 적는다
    assert list(props)[:2] == ["pairs", "checklist"] and U.JUDGE_SCHEMA["required"][:2] == [
        "pairs",
        "checklist",
    ]
    assert props["checklist"]["items"]["properties"]["item"]["enum"] == list(U.QJ_CHECKLIST_V5)
    body = G.load_skill(U.SKILLS_DIR, "qj-base").body
    assert all(f"`{i}`" in body for i in U.QJ_CHECKLIST_V5)
    for phrase in (
        "동법",
        "이러한",
        "이 사건",
        "제3항에 따라",
        "변론종결일",
        "조각난",
        "자연스러운 한국어",
    ):
        assert phrase in body, phrase
    assert U.PROMPT_JUDGE_ID == "qj-8" and "checklist" in U.prompt_template("qj-8")
    src = "경찰관은 필요한 때에는 동행을 요구할 수 있다. 이 경우 6시간을 초과할 수 없다."
    full = [{"item": i, "ok": True} for i in U.QJ_CHECKLIST_V4]
    ok = {
        "checklist": full,
        "verdict": "pass",
        "reasons": [],
        "quotes": [{"claim": "c", "quote": "동행을 요구할 수 있다"}],
    }
    assert (
        G.check_judge(ok, src, U.QJ_REASONS_V3, checklist_items=U.QJ_CHECKLIST_V4).outcome == "pass"
    )
    bad = {**ok, "checklist": [{**c, "ok": c["item"] != "key_named"} for c in full]}
    r = G.check_judge(bad, src, U.QJ_REASONS_V3, checklist_items=U.QJ_CHECKLIST_V4)
    assert r.outcome == "fail" and r.checklist_override, (
        "pass 라고 해도 점검 항목 하나가 false 면 fail(음성 대조)"
    )
    assert (
        G.check_judge(
            {**ok, "checklist": [{"item": "facts_kept", "ok": True}]},
            src,
            U.QJ_REASONS_V3,
            checklist_items=U.QJ_CHECKLIST_V4,
        ).outcome
        == "c2.parse"
    )


def test_fake_judge_fills_the_qa_checklist_and_conflict_is_forced_to_fail(tmp_path):
    out, rc, _, log, _ = go(tmp_path / "a")
    assert rc == 0, log
    good = [s for s in slots_of(out) if s["status"] == "generated"]
    assert good and all(
        [c["item"] for c in s["c2"]["checklist"]] == list(U.QJ_CHECKLIST_V5) for s in good
    )
    out2, rc, _, log, _ = go(tmp_path / "b", knobs={"judge": "checklist_conflict"})
    assert rc == 0, log
    judged = [s for s in slots_of(out2) if s.get("c2") and s["c2"].get("verdict")]
    assert judged and all(
        s["status"] == "check_failed" and s["c2"]["checklist_override"] for s in judged
    )


def test_qagen_snap_is_the_shared_gencore_function(tmp_path):
    src = "경찰관은 필요한 때에는  동행을 요구할 수 있다. 다만 6시간을 초과하여서는 아니 된다."
    q = "필요한 때에는, 동행을 ‘요구할 수 있다’"
    assert U.snap_quote(q, src) == G.snap_quote(q, src) and G.snap_quote(q, src) in src
    assert U.snap_quote("필요한 때에는 동행을 요구할 수 없다", src) is None, (
        "낱말이 바뀐 인용은 맞춰지지 않음"
    )
    s1 = {"verdict": "pass", "reasons": [], "quotes": [{"claim": "c", "quote": q}]}
    assert U.snap_judge_quotes(s1, src) == G.snap_judge_quotes(s1, src)
    out, rc, _, log, _ = go(tmp_path)
    assert rc == 0, log


# ───────────────────────────── 새 C1 — 풀리지 않은 지시어 · 형식 · 배울 가치 ─────────────────────────────

DEIXIS_BAD = [
    "동법에 대해 1969년 2월 26일 연방헌법재판소는 공소시효를 정한 것에 지나지 않는다고 하였다.",
    "이러한 의무를 부담하는 주체는 누구입니까?",
    "2021. 11. 2. 11:30경 위 페이스북 계정의 대출광고를 보고 문의한 피해자에게 거짓말한 사람은 누구입니까?",
    "제3항에 따라 외국인을 긴급히 보호하면 즉시 긴급보호서를 작성하여 내보여야 하는 사람은 누구입니까?",
    "이 사건의 변론종결일은 2017. 1. 10.이다.",
    "본 발명의 다양한 실시예들 내의 예제 이미지들로부터 학습되는 것은 무엇입니까?",
    "이와 관련하여 다음과 같은 위협을 경고하는 사람은 누구입니까?",
    "이 논문의 심사일자는 2020. 4. 28이다.",
    "이점을 이용한 부정한 정보에 대한 정정 정보 대응에 관한 방식을 고안할 필요가 있는 주체는 누구입니까?",
]
DEIXIS_OK = [
    "경찰관 직무집행법에 따라 경찰관이 동행을 요구할 수 있는 경우는 언제입니까?",
    "경찰관 직무집행법 제3조 제1항에 따라 질문을 할 수 있는 사람은 누구입니까?",
    "빅토리아 주는 2002년 주 사법대학을 설립하고 위 대학에서 양형 교육을 한다.",  # 가리키는 말이 글 안에 앞서 있음
    "현행 국가보안법은 제1조 제2항을 신설하였고, 동법은 목적달성을 위해 필요한 최소한도로 적용한다.",
    "누드사진, 음란 비디오 등을 전송하였고 이러한 사진을 받은 적이 있는 학생은 90%이다.",  # 글 안에서 풀린 되풀이(글머리가 아님)
    "경찰관이 불심검문을 할 수 있는 장소는 어디입니까?",
]


@pytest.mark.parametrize("text", DEIXIS_BAD)
def test_unresolved_deixis_is_flagged(text):
    assert K.unresolved_deixis(text), text


@pytest.mark.parametrize("text", DEIXIS_OK)
def test_resolved_or_absent_deixis_is_not_flagged(text):
    assert K.unresolved_deixis(text) is None, text


def test_format_problem_catches_footnotes_blanks_dangling_ends_and_bare_question_words():
    assert K.format_problem("피의자13) 허○○이 가입한 시기는 2001. 12. 말이다.", truefalse=True)
    assert K.format_problem(
        "공소시효를 정한 것에 지나지 않는다.17) 자치경찰제 논의가 있었다.", truefalse=True
    )
    assert K.format_problem(
        "판시 사실 중 해외여행비 명목으로 30만원을 받은 사실은 단 1회뿐이지 2회가 아니었고,",
        truefalse=True,
    )
    assert K.format_problem("무엇은 희생자의 신원확인 과정에 유용한 단서가 됩니까?")
    assert K.format_problem(
        "피의자는 2012. 1월경부터 2016. ?까지 진료받은 사실이 있다.", truefalse=True
    )
    assert K.format_problem("경찰관은 신고를 하여야 한다.\\n그러하다.", truefalse=True), (
        "글자 그대로의 \\n"
    )
    # 음성 대조 — 정상 글·소수점 괄호(β=.139)·영문은 걸리지 않음
    assert (
        K.format_problem("경찰관 직무집행법에서 동행을 요구할 수 있는 시간은 몇 시간입니까?")
        is None
    )
    assert (
        K.format_problem(
            "변수의 영향력은 상대적으로 크다(β=.139), 그리고 유의하다.", truefalse=True
        )
        is None
    )
    assert K.format_problem("경찰관은 신고를 하여야 한다.", truefalse=True) is None


def test_low_value_reason_blocks_procedural_dates_role_words_and_partial_dates():
    r = K.low_value_reason
    assert r("number", "2018. 4. 19", "변론종결일은 2018. 4. 19이다.", "precedent") == "case_date"
    # 판 3.4 — 익명 표지 날짜(옛 anonymized_case_value)는 0발동이라 삭제: 같은 문장은 문장째 거르는 case_fact 가 먼저 막음
    anon = "근로자 대표 박○○는 2014. 07. 24 근무를 시작하였다."
    assert K.case_fact_reason(anon, "manual") == "case_party"  # 이 문장을 막는 것은 case_fact 한 곳
    assert (
        r("number", "2022. 4. 28", "이 논문의 심사일자는 2022. 4. 28이다.", "kci") == "case_date"
    )  # 판 3.4 — 절차 날짜(옛 procedural_date)는 case_date 한 이유
    assert r("subject", "피의자", "피의자는 거짓말하였다.", "precedent") == "role_or_deictic_answer"
    assert r("subject", "본법", "본법은 시행한다.", "law") == "role_or_deictic_answer"
    assert (
        r("number", "2015", "甲은 2015. 7.경까지 접대를 하였다.", "manual", ". 7.경까지")
        == "event_date"
    )  # 판 3.4 — 날짜의 일부(옛 partial_date)는 event_date 한 이유
    # 음성 대조 — 지식인 값은 막지 않음(기간·금액·개수·경찰 매뉴얼 날짜 없는 값)
    assert r("number", "3년", "징역 3년을 선고한다.", "precedent") is None
    assert r("number", "7개", "○○○○투자그룹은 형식상 7개의 법인으로 구분된다.", "manual") is None, (
        "익명 문장의 개수는 지식일 수 있어 막지 않음"
    )
    assert (
        r("number", "2018. 8. 23", "경찰청은 2018. 8. 23. 추진단을 설치하였다.", "textbook") is None
    ), "교재의 역사 날짜는 막지 않음"
    assert r("subject", "경찰관", "경찰관은 신고하여야 한다.", "law") is None
    assert K.QAKIT_VERSION.startswith("qk-")


def test_extract_candidates_drops_low_value_targets_in_precedent_but_keeps_them_elsewhere(
    monkeypatch,
):
    text = (
        "경찰청은 2024년 3월에 보호 지침을 마련하였다. "
        "법원은 형의 집행을 1년 6개월 동안 유예할 수 있다고 정한 규정이 적용된다."
    )
    prec = {c.span(text) for c in K.extract_candidates(text, stratum="precedent")}
    assert not any("2024" in s for s in prec), "판례의 날짜는 사건 사실이라 후보가 아님"
    assert any("1년" in s or "2년" in s for s in prec), "기간·형량은 그대로 후보"
    other = {c.span(text) for c in K.extract_candidates(text, stratum="textbook")}
    assert any("2024" in s for s in other), "판례 밖 갈래(절차 날짜 문장이 아닌 경우)에서는 유지"
    monkeypatch.setattr(K, "low_value_reason", lambda *a, **k: None)
    monkeypatch.setattr(
        K, "case_fact_reason", lambda *a, **k: None
    )  # 판 2.8 — 판례의 연도 문장 거름도 같은 음성 대조
    off = {c.span(text) for c in K.extract_candidates(text, stratum="precedent")}
    assert any("2024" in s for s in off), (
        "거름을 끄면 날짜 후보가 돌아옴(음성 대조 — 거름이 실제로 일함)"
    )


def _text_checks(p, su, q):
    ctx = U.check_ctx(p, None, set(), {})
    return U.text_checks(ctx, su, q)


def test_text_checks_flags_deixis_in_self_contained_and_format_in_language_purity():
    from test_tuning import _law_su

    p, su = _law_su()
    good = f"경찰관 직무집행법에서 '{su.sentence.replace(su.span, '무엇', 1)}' 의 무엇은?"
    ch, f, _ = _text_checks(p, su, good)
    assert ch["qg.self_contained"] == "pass"
    bad = "동법 " + good
    ch2, f2, _ = _text_checks(p, su, bad)
    assert ch2["qg.self_contained"] == "fail" and any(
        x["check"] == "qg.self_contained" and "풀리지 않은 지시어" in x["detail"] for x in f2
    )
    ch3, f3, _ = _text_checks(p, su, good.replace("무엇은?", "무엇은 정해진다.17) 입니까?"))
    assert ch3["qg.language_purity"] == "fail" and any(
        "각주" in x["detail"] for x in f3 if x["check"] == "qg.language_purity"
    )
    # 규칙을 끄면(self_contained_question=false) 지시어 검사도 꺼짐
    p_off = P.QagenParams.model_validate(
        {
            "min_chars": 100,
            "seed": 7,
            "forms": {"law": ["value_question"]},
            "max_items_per_chunk": 3,
            "qa_rules": {"self_contained_question": False},
        }
    )
    ch4, _, _ = _text_checks(p_off, su, bad)
    assert ch4["qg.self_contained"] == "skip"


def test_feedback_lines_for_new_c1_details_are_plain_korean():
    draft = "동법 제3조에 따라 동행을 요구할 수 있는 사람은 누구입니까?"
    fb = FB.build_feedback(
        [{"check": "qg.self_contained", "detail": "풀리지 않은 지시어 동법('동법')"}],
        text=draft,
        span="경찰관",
        titles=["경찰관 직무집행법"],
    )
    assert "[재시도 피드백]" in fb and "동법" in fb and "직접 풀어 쓰십시오" in fb
    assert "qg." not in fb, "검사 id 를 그대로 보이지 않음"
    fb2 = FB.build_feedback(
        [{"check": "qg.language_purity", "detail": "원문 각주 번호가 글에 남음('13)')"}],
        text="피의자13) 허○○이 가입하였다.",
        span="2002",
        out_key="statement",
        form="truefalse",
    )
    assert "각주 번호" in fb2 and "형식이 깨졌습니다" in fb2 and "qg." not in fb2
