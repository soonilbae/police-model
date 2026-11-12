# SPDX-License-Identifier: Apache-2.0
"""판정 칸(C2: 판정·왕복·망침 표본) 출력 토큰 상한 `judge_max_tokens` 시험 — 기본(null)은 옛 요청·열쇠 그대로, 값을 주면 판정·왕복·망침 표본 요청만 바뀜.

음성 대조: 값이 없는데 16384 가 새면 안 됨 · 값을 줘도 생성 칸·끝점 검사 요청은 그대로 · 범위 밖(255·32769)은 거부 ·
값을 주면 단위 열쇠·판정 호출 열쇠가 달라짐(같은 열쇠로 옛 판정을 재사용하지 않음). fake 엔진(네트워크 없음)."""

from __future__ import annotations

import pytest
import qagen_testlib as T
from pmodel_qagen import cli as CLI
from pmodel_qagen import gencore as G
from pmodel_qagen import params as P
from pmodel_qagen import units as U

OUTPUTS = {"items": "qagen-pilot", "units": "qagen-pilot-units"}
ONE_FORM = {"precedent": ["truefalse"], "law": ["value_question"], "manual": ["value_question"]}


def calls_of(tmp, **over):
    out = tmp / "output"
    c, r, b = T.standard_inputs(out, 2)
    rc, _, log = T.run(
        "generate", T.params(c, r, b, forms=ONE_FORM, **over), out, tmp / "run", outputs=OUTPUTS
    )
    assert rc == 0, log
    d = T.art_dir(out, "qagen", "qagen-pilot-units")
    return T.rows(d, "calls")


def judged(c):
    return c["cell"] in ("judge", "roundtrip") or (c["cell"] == "probe" and c["unit_id"])


def ident(c):
    return (c["cell"], c["unit_id"], c["attempt"], c["turn"])


def test_default_keeps_contract_constant_and_params_identity(tmp_path):
    assert G.JUDGE_SAMPLING["max_tokens"] == 2048
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 1)
    p = P.QagenParams.model_validate(T.params(c, r, b))
    assert p.judge_max_tokens is None
    assert "judge_max_tokens" not in CLI.params_for(p, "generate", "fake"), (
        "null 이면 정체성(params_hash)에 안 들어감 — 옛 해시 그대로"
    )
    p2 = P.QagenParams.model_validate(T.params(c, r, b, judge_max_tokens=16384))
    assert CLI.params_for(p2, "generate", "fake")["judge_max_tokens"] == 16384


@pytest.mark.parametrize("bad", [255, 32769, 0, -1])
def test_out_of_range_is_rejected(tmp_path, bad):
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 1)
    with pytest.raises(ValueError):
        P.QagenParams.model_validate(T.params(c, r, b, judge_max_tokens=bad))
    for ok in (256, 32768):
        P.QagenParams.model_validate(T.params(c, r, b, judge_max_tokens=ok))


def test_judge_sampling_property_default_and_set(tmp_path):
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 1)
    for over, want in (({}, 2048), ({"judge_max_tokens": 16384}, 16384)):
        env = U.RunEnv.__new__(U.RunEnv)
        env.p = P.QagenParams.model_validate(T.params(c, r, b, **over))
        assert env.judge_sampling == {"temperature": 0, "top_p": 1, "max_tokens": want}
    assert G.JUDGE_SAMPLING["max_tokens"] == 2048, "계약 상수는 손대지 않음(복사해서 씀)"


def test_default_is_same_as_explicit_null_and_2048_in_requests(tmp_path):
    base = calls_of(tmp_path / "a")
    null = calls_of(tmp_path / "b", judge_max_tokens=None)
    assert [(c["unit_key"], c["call_key"], c["request"]) for c in base] == [
        (c["unit_key"], c["call_key"], c["request"]) for c in null
    ], "null = 안 준 것 — 단위 열쇠·호출 열쇠·요청 몸통 같음"
    js = [c for c in base if judged(c)]
    assert len(js) >= 3
    assert all(
        c["request"]["sampling"] == {"temperature": 0, "top_p": 1, "max_tokens": 2048} for c in js
    )


def test_set_value_changes_only_judge_roundtrip_and_probe_cells(tmp_path):
    base = calls_of(tmp_path / "a")
    big = calls_of(tmp_path / "c", judge_max_tokens=16384)
    assert len(base) == len(big)
    by_base = {ident(c): c for c in base}
    n_judged = 0
    for c in big:
        o = by_base[ident(c)]
        if judged(c):
            n_judged += 1
            assert c["request"]["sampling"] == {"temperature": 0, "top_p": 1, "max_tokens": 16384}
            assert o["request"]["sampling"]["max_tokens"] == 2048
            assert c["call_key"] != o["call_key"], "요청이 달라 호출 열쇠도 달라야 함"
            assert c["unit_key"] != o["unit_key"], "판정 설정이 달라 단위 열쇠도 달라야 함"
            rq, ro = dict(c["request"]), dict(o["request"])
            rq.pop("sampling")
            ro.pop("sampling")
            assert rq == ro, "max_tokens 말고는 같은 요청"
        elif c["cell"] == "gen":
            assert c["request"] == o["request"] and c["call_key"] == o["call_key"], (
                "생성 칸 요청·호출 열쇠는 그대로(캐시 재사용)"
            )
        else:  # 끝점 0번 검사(probe, unit_id 없음)는 손대지 않음
            assert c["request"] == o["request"]
    assert n_judged >= 3


def test_roundtrip_cells_exist_and_carry_the_value(tmp_path):
    big = calls_of(tmp_path, judge_max_tokens=16384)
    rt = [c for c in big if c["cell"] == "roundtrip"]
    assert rt and all(c["request"]["sampling"]["max_tokens"] == 16384 for c in rt)
    assert {c["cell"] for c in big if judged(c)} >= {"judge", "roundtrip"}


def test_cross_judge_endpoint_carries_the_value_too(tmp_path):
    spec = {
        "repo": None,
        "revision": None,
        "kind": "instruct",
        "family": "gpt-oss",
        "license": "Apache-2.0",
        "thinking": {"default": "on", "off_method": "none", "reasoning_channel": "separate"},
        "chat_template_kwargs": {},
        "request_fields": {"reasoning_effort": "low"},
    }
    pair = {"paired_models": {"fake-a": "fake-j"}, "paired_model_specs": {"fake-j": spec}}
    cs = calls_of(tmp_path, judge_max_tokens=16384, **pair)
    js = [c for c in cs if judged(c)]
    assert js and all(c["request"]["model"] == "fake-judge-fake-j" for c in js)
    assert all(c["request"]["sampling"]["max_tokens"] == 16384 for c in js)
    assert all(c["request"]["sampling"]["max_tokens"] != 16384 for c in cs if c["cell"] == "gen")
