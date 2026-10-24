# SPDX-License-Identifier: Apache-2.0
"""rights.py 단위 시험 — 판 7 의 행위·격자를 그대로 쓰는지, 권리 상승 금지·목적 검사(계획 P0 「그 뒤」 2건 포함)."""

from __future__ import annotations

import pytest
from pmodel_core import manifest as M
from pmodel_core import rights as R

ALLOW = dict.fromkeys(M.RIGHT_ACTIONS, "allow")


def test_uses_manifest_lists_not_copies():
    assert R.RIGHT_ACTIONS is M.RIGHT_ACTIONS and R.RIGHT_LEVELS is M.RIGHT_LEVELS


def test_effective_fills_deny_and_rejects_unknown():
    e = R.effective({"train": "allow"})
    assert e["train"] == "allow" and e["store"] == "deny" and list(e) == list(M.RIGHT_ACTIONS)
    with pytest.raises(ValueError, match="권리 모양"):
        R.effective({"trian": "allow"})
    with pytest.raises(ValueError):
        R.effective({"train": "maybe"})


def test_meet_is_lattice_min():
    m = R.meet([ALLOW, {**ALLOW, "train": "poc_only"}, {**ALLOW, "store": "deny"}])
    assert m["train"] == "poc_only" and m["store"] == "deny" and m["evaluate"] == "allow"
    assert R.meet([]) == ALLOW  # parent 없음 = 상한 없음


def test_control_parent_not_in_ceiling():
    """계획 P0 「그 뒤」 ①: 제어 parent(id_registry, 권리 없음 = 전부 deny)를 받은 학습 산출물의 train 은 deny 가 아니다."""
    data_parent = {**ALLOW, "distribute": "deny"}
    child = {**ALLOW, "distribute": "deny"}
    assert R.ceiling_problems(child, [data_parent]) == []  # 호출자가 carries_rights 인 것만 넘김
    assert (
        R.ceiling_problems(child, [data_parent, {}]) != []
    )  # 음성 대조: 제어 parent 까지 넣으면 train 이 막힘


def test_poc_only_upstream_demo_bundle_allowed():
    """계획 P0 「그 뒤」 ②: poc_only 상류의 시연 묶음 serve_output = poc_only 는 허용, allow 로 올리면 도구 결함."""
    up = {**ALLOW, "serve_output": "poc_only"}
    assert R.ceiling_problems({**ALLOW, "serve_output": "poc_only"}, [up]) == []
    probs = R.ceiling_problems(ALLOW, [up])
    assert len(probs) == 1 and "serve_output" in probs[0] and "도구 결함" in probs[0]


def test_purpose_source_entry():
    r = {"train": "poc_only", "store": "allow"}
    assert R.purpose_problems(r, action=None, purpose="poc", where="register.law") == []
    p = R.purpose_problems(r, action=None, purpose="deploy", where="register.law")
    assert [x.code for x in p] == ["rights_purpose_blocked"] and "train" in p[0].message


def test_purpose_consumes_action():
    r = {"evaluate": "poc_only"}
    assert R.purpose_problems(r, action="evaluate", purpose="poc", where="w") == []
    assert (
        R.purpose_problems(r, action="evaluate", purpose="deploy", where="w")[0].code
        == "rights_purpose_blocked"
    )
    assert (
        R.purpose_problems({}, action="evaluate", purpose="poc", where="w")[0].code
        == "rights_purpose_blocked"
    )  # deny
    with pytest.raises(ValueError):
        R.purpose_problems(r, action="eval", purpose="poc", where="w")
