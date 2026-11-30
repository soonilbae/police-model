# SPDX-License-Identifier: Apache-2.0
"""낡음 이유 표시(`runner.stale_whys`) — 바뀐 것 모두·상류부터·호환으로 용서된 코드 차이는 「(호환)」 표지(ux 2026-11-30, 감사 SM1·SM14).
판정(낡음 여부·run_key)은 건드리지 않고 이유 문자열만 본다."""

from types import SimpleNamespace

from pmodel_core.runner import _compat_why, stale_whys

OLD = {
    "contract_version": 1,
    "tool_version": "1",
    "source_digest": "a",
    "command": "probe",
    "params": {"x": 1, "rights": "r"},
    "inputs": {"model": "sha256:752abff3deadbeef", "data": "sha256:11111111aaaa"},
}
COMPAT = SimpleNamespace(compatible_from=1, compat_commands=("probe",))
PLAIN = SimpleNamespace(compatible_from=None, compat_commands=None)


def new(**kw):
    return {**OLD, **kw}


def test_upstream_only():
    n = new(inputs={**OLD["inputs"], "model": "sha256:42dc1e07cafe0000"})
    assert stale_whys(COMPAT, OLD, n) == "상류 판 변경(입력 model 752abff3→42dc1e07)"


def test_code_only_not_compat():
    assert stale_whys(PLAIN, OLD, new(source_digest="b")) == "코드 판 변경"


def test_code_only_compat_marked():
    assert stale_whys(COMPAT, OLD, new(source_digest="b")) == "코드 판 변경(호환)"


def test_both_changed_upstream_first_code_marked():
    n = new(source_digest="b", inputs={**OLD["inputs"], "model": "sha256:42dc1e07cafe0000"})
    assert (
        stale_whys(COMPAT, OLD, n)
        == "상류 판 변경(입력 model 752abff3→42dc1e07); 코드 판 변경(호환)"
    )
    assert stale_whys(PLAIN, OLD, n) == "상류 판 변경(입력 model 752abff3→42dc1e07); 코드 판 변경"


def test_params_between_and_rights_separate_and_tool_dedupe():
    n = new(
        params={"x": 2, "rights": "r2"}, tool_version="2", contract_version=2, source_digest="b"
    )
    assert stale_whys(PLAIN, OLD, n) == "권리 변경; 설정 변경; 코드 판 변경; 도구 판 변경"
    assert stale_whys(PLAIN, OLD, new(params={"x": 1, "rights": "r2"})) == "권리 변경"
    assert (
        stale_whys(PLAIN, OLD, new(command="other")) == "설정 변경"
    )  # 알려진 키 밖 — 기존 대체 문구


def test_judgement_untouched_by_display():
    """호환 판정(`_compat_why`)은 입력이 바뀌면 여전히 None(낡음) — 코드만 바뀌면 호환."""
    assert _compat_why(COMPAT, OLD, new(source_digest="b")) is not None
    assert _compat_why(COMPAT, OLD, new(inputs={"model": "sha256:other"})) is None


def test_art_param_not_double_counted():
    """입력 산출 참조 파라미터(content_id 를 담은 값)는 상류 판 변경이 이미 말함 — 「설정 변경」 중복 없음. 일반 파라미터 변경은 그대로."""
    o = {**OLD, "params": {"x": 1, "model": {"content_id": "merkle:sha256:752abff3", "path": "p1"}}}
    n = {
        **o,
        "params": {"x": 1, "model": {"content_id": "merkle:sha256:42dc1e07", "path": "p2"}},
        "inputs": {**OLD["inputs"], "model": "merkle:sha256:42dc1e07"},
    }
    oo = {**o, "inputs": {**OLD["inputs"], "model": "merkle:sha256:752abff3"}}
    assert stale_whys(PLAIN, oo, n) == "상류 판 변경(입력 model 752abff3→42dc1e07)"
    n2 = {**n, "params": {**n["params"], "x": 2}}
    assert stale_whys(PLAIN, oo, n2) == "상류 판 변경(입력 model 752abff3→42dc1e07); 설정 변경"
