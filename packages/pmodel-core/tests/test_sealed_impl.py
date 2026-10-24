# SPDX-License-Identifier: Apache-2.0
"""access.py·sealed.py 단위 시험 — 1회용 토큰, spine 밖 호출 실패, 재발급 조건·기준 고정(감사 M1). 수용 A11·A12·A28 은 test-engineer."""

from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

import pytest
from pmodel_core import access as A
from pmodel_core import decisions as D
from pmodel_core import gates as G
from pmodel_core import sealed as S
from test_gates_impl import BASE, CFG, TOOLS, toml_of
from test_registry_impl import art

SUITE = "merkle:sha256:" + "5" * 64
OTHER = "merkle:sha256:" + "6" * 64


@pytest.fixture
def env(tmp_path):
    """frozen blocking 게이트가 있는 pilot 단계 + open_sealed 결정."""
    out, rd, run_dir = (
        tmp_path / "out",
        tmp_path / "recipe",
        tmp_path / "out" / "_runs" / "pilot" / "gate",
    )
    run_dir.mkdir(parents=True)
    spec = {**BASE, "stage": "pilot"}
    rec = {"stages": {"pilot": {"tool": "stub-a"}}}

    tmp = tmp_path / "g0.toml"
    tmp.write_text(toml_of({"pilot.acc": spec}))
    pre = G.current_version(
        G.load_gates(tmp, config=CFG, recipe=rec, tools=TOOLS).gates["pilot.acc"], CFG
    )
    gc = D.record(
        rd,
        kind="gate_change",
        decision="고정",
        evidence="사전 등록",
        approved_by="p",
        refs={"gate_id": "pilot.acc", "gate_version": pre},
    )
    p = tmp_path / "gates.toml"
    p.write_text(
        toml_of(
            {"pilot.acc": {**spec, "frozen": True, "frozen_version": pre, "frozen_decision": gc.id}}
        )
    )
    gates = G.load_gates(p, config=CFG, recipe=rec, tools=TOOLS)
    unfrozen = G.load_gates(tmp, config=CFG, recipe=rec, tools=TOOLS)
    op = D.record(
        rd,
        kind="open_sealed",
        decision="연다",
        evidence="e",
        approved_by="p",
        refs={
            "tier": "gate_once",
            "stage": "pilot",
            "eval_suites": [SUITE],
            "preregistration": gc.id,
        },
    )
    kw = {
        "tier": "gate_once",
        "suite_content_ids": [SUITE],
        "decision_id": op.id,
        "stage": "pilot",
        "run_key": "k1",
        "opens_sealed": "gate_once",
        "gates": gates,
        "config": CFG,
        "run_dir": run_dir,
    }
    return out, rd, run_dir, kw, unfrozen, gc


def _attempt(run_dir, n, key, rc=None, status=None, precheck=False):
    """attempt 하나(plan·handle·rc) + 선택 status.json(handle 보다 나중에 씀 — 도구가 쓴 것)."""
    a = run_dir / f"attempt_{n:03d}"
    a.mkdir()
    (a / "plan.json").write_text(
        json.dumps({"run_key": key, "sample": None, "precheck_only": precheck})
    )
    (a / "handle.json").write_text("{}")
    if rc is not None:
        (a / "rc").write_text(f"{rc}\n")
    if status is not None:
        time.sleep(0.01)
        (run_dir / "status.json").write_text(json.dumps(status))


def _codes(e):
    return [p.code for p in e.value.problems]


def test_read_tier(tmp_path):
    assert A.read_tier(tmp_path) is None
    (tmp_path / A.ACCESS_FILE).write_text('{"tier": "main"}')
    assert A.read_tier(tmp_path) == "main"
    (tmp_path / A.ACCESS_FILE).write_text('{"tier": "secret"}')
    with pytest.raises(A.AccessDenied):  # 모양이 틀리면 「봉인 아님」으로 치지 않음
        A.read_tier(tmp_path)


def test_access_is_stdlib_only():
    src = Path(A.__file__).read_text(encoding="utf-8")
    assert "from ." not in src and "pmodel_core" not in src.split('"""', 2)[2]


def test_issue_then_verify_once(env):
    out, _, _, kw, *_ = env
    tok = S.issue(out, env[1], **kw)
    h = A.token_hash(tok)
    assert oct(os.stat(out / A.TOKENS_DIR / f"{h}.json").st_mode)[-3:] == "600"
    assert tok not in (out / "_registry" / "access.jsonl").read_text()  # 토큰 자체는 장부에 없음
    with pytest.raises(A.AccessDenied, match="열지 않는다"):
        A.verify(out, tok, tier="gate_once", suite_content_id=OTHER)
    A.verify(out, tok, tier="gate_once", suite_content_id=SUITE)
    with pytest.raises(A.AccessDenied, match="이미 열었다"):
        A.verify(out, tok, tier="gate_once", suite_content_id=SUITE)
    assert list(S.consume_report(out, h)) == [SUITE]
    assert (out / A.TOKENS_DIR / f"{h}.{SUITE.rsplit(':', 1)[1][:12]}.used").is_file()
    S.consume_report(out, h)  # 두 번 불러도 사건은 한 줄
    assert S.access_summary(out)["gate_once"][SUITE] == {
        "token_issued": 1,
        "token_reissued": 0,
        "token_used": 1,
        "query": 0,
    }


@pytest.mark.parametrize("token", [None, "", "0" * 64, "zz"])
def test_verify_without_spine_token_fails(env, token):
    out = env[0]
    with pytest.raises(A.AccessDenied):
        A.verify(out, token, tier="gate_once", suite_content_id=SUITE)


def test_refusals(env):
    out, rd, _, kw, unfrozen, _ = env
    with pytest.raises(S.SealedRefused) as e:
        S.issue(out, rd, **{**kw, "opens_sealed": None})
    assert _codes(e) == ["sealed_stage_mismatch"]
    for bad in (None, "R-00000000"):
        with pytest.raises(S.SealedRefused) as e:
            S.issue(out, rd, **{**kw, "decision_id": bad})
        assert (
            _codes(e) == ["sealed_decision_missing"] and e.value.code == "sealed_decision_missing"
        )
    with pytest.raises(S.SealedRefused) as e:
        S.issue(out, rd, **{**kw, "suite_content_ids": [SUITE, OTHER]})  # 결정에 없는 문항
    assert _codes(e) == ["sealed_decision_missing"]
    with pytest.raises(S.SealedRefused) as e:
        S.issue(out, rd, **{**kw, "gates": unfrozen})
    assert _codes(e) == ["sealed_gates_not_frozen"]
    empty = G.GateSet(kw["gates"].path, {})
    with pytest.raises(S.SealedRefused) as e:
        S.issue(out, rd, **{**kw, "gates": empty})
    assert _codes(e) == ["sealed_gates_not_frozen"]
    with pytest.raises(S.SealedRefused) as e:
        S.issue(
            out, rd, **{**kw, "config": {"q": {**CFG["q"], "min": 0.1}}}
        )  # frozen 인데 기준이 바뀜
    assert set(_codes(e)) == {"sealed_gates_not_frozen"}
    assert not (out / A.TOKENS_DIR).exists() or not list((out / A.TOKENS_DIR).iterdir())


def test_once_other_run_key_refused(env):
    out, rd, _, kw, *_ = env
    S.issue(out, rd, **kw)
    with pytest.raises(S.SealedRefused) as e:
        S.issue(out, rd, **{**kw, "run_key": "k2"})
    assert _codes(e) == ["sealed_already_opened"]


def test_reissue_same_run_key_when_unused_and_unfinished(env):
    out, rd, run_dir, kw, *_ = env
    _attempt(run_dir, 1, "k1", rc=75)  # 도구가 시작하기 전에 죽음(.used 없음·완료 없음)
    t1 = S.issue(out, rd, **kw)
    t2 = S.issue(out, rd, **kw)
    assert [e["event"] for e in S.registry.read(out, "access")] == [
        "token_issued",
        "token_reissued",
    ]
    with pytest.raises(A.AccessDenied):  # 앞 토큰은 무효
        A.verify(out, t1, tier="gate_once", suite_content_id=SUITE)
    A.verify(out, t2, tier="gate_once", suite_content_id=SUITE)


def test_no_reissue_after_use(env):
    """spine·도구가 함께 죽어 token_used 사건 없이 `.used` 만 남은 경우도 소비로 본다(spine.md §5.7 ③ 14:54 판)."""
    out, rd, _, kw, *_ = env
    t = S.issue(out, rd, **kw)
    A.verify(
        out, t, tier="gate_once", suite_content_id=SUITE
    )  # 소비 뒤 도구 안에서 죽음(consume_report 를 부르지 않음)
    assert not any(e["event"] == "token_used" for e in S.registry.read(out, "access"))
    with pytest.raises(S.SealedRefused) as e:
        S.issue(out, rd, **kw)
    assert _codes(e) == ["sealed_already_opened"]


def test_no_reissue_after_completed_even_if_retired(env):
    out, rd, run_dir, kw, *_ = env
    S.issue(out, rd, **kw)
    res = art(out, "stub-b", "pilot-results", "r")
    _attempt(
        run_dir, 1, "k1", rc=0, status={"state": "completed", "results": "/".join(res.parts[-3:])}
    )
    home = out / "_retired" / "stub-b" / "pilot-results"
    home.mkdir(parents=True)
    shutil.move(str(res), str(home / res.name))  # 끝난 시험의 산출물을 은퇴해도
    with pytest.raises(S.SealedRefused, match="끝까지") as e:
        S.issue(out, rd, **kw)
    assert _codes(e) == ["sealed_already_opened"]


@pytest.mark.parametrize(
    "st", [None, {"state": "failed"}, {"state": "completed", "results": "stub-b/x/000000000000"}]
)
def test_rc0_without_valid_completion_is_not_completed(env, st):
    """rc 0 만으론 완료가 아님(§5.4) — status 없음·failed·manifest 없는 경로면 같은 run_key 로 재발급."""
    out, rd, run_dir, kw, *_ = env
    S.issue(out, rd, **kw)
    _attempt(run_dir, 1, "k1", rc=0, status=st)
    S.issue(out, rd, **kw)
    assert [e["event"] for e in S.registry.read(out, "access")][-1] == "token_reissued"


def test_precheck_only_issues_no_token_and_does_not_count(env):
    out, rd, run_dir, kw, *_ = env
    assert S.issue(out, rd, **kw, precheck_only=True) == ""
    assert S.registry.read(out, "access") == [] and not list((out / A.TOKENS_DIR).glob("*.json"))
    S.issue(out, rd, **kw)
    _attempt(run_dir, 1, "k1", rc=75)  # 도구 시작 전에 죽음
    _attempt(
        run_dir, 2, "k1", rc=0, precheck=True, status={"state": "completed"}
    )  # precheck attempt 는 완료가 아님
    assert S.issue(out, rd, **kw)
    assert [e["event"] for e in S.registry.read(out, "access")] == [
        "token_issued",
        "token_reissued",
    ]


def test_preregistration_must_be_frozen_decision(env):
    out, rd, _, kw, _, gc = env
    for pre in ("D2-0000", kw["decision_id"]):  # 아무 문자열·다른 종류의 결정
        bad = D.record(
            rd,
            kind="open_sealed",
            decision="연다",
            evidence=pre,
            approved_by="p",
            refs={
                "tier": "gate_once",
                "stage": "pilot",
                "eval_suites": [SUITE],
                "preregistration": pre,
            },
        )
        with pytest.raises(S.SealedRefused) as e:
            S.issue(out, rd, **{**kw, "decision_id": bad.id})
        assert _codes(e) == ["decision_invalid"]


def test_final_heldout_needs_no_gate(env):
    out, rd, _, kw, *_ = env
    op = D.record(
        rd,
        kind="open_sealed",
        decision="연다",
        evidence="e",
        approved_by="p",
        refs={
            "tier": "final_heldout",
            "stage": "report",
            "eval_suites": [OTHER],
            "preregistration": env[5].id,
        },
    )
    S.issue(
        out,
        rd,
        **{
            **kw,
            "tier": "final_heldout",
            "suite_content_ids": [OTHER],
            "decision_id": op.id,
            "stage": "report",
            "opens_sealed": "final_heldout",
            "gates": G.GateSet(kw["gates"].path, {}),
        },
    )


def test_query_counts(env):
    out = env[0]
    S.record_query(
        out, tier="easy", suite_content_id=SUITE, run_key="a", stage="evaluate", run_id="r"
    )
    S.record_query(out, tier="easy", suite_content_id=SUITE, run_key="b", stage="evaluate")
    assert S.access_summary(out)["easy"][SUITE]["query"] == 2
    with pytest.raises(ValueError):
        S.record_query(out, tier="gate_once", suite_content_id=SUITE, run_key="a", stage="x")


def test_several_sealed_suites_one_token(env):
    """한 실행에 봉인 문항 산출물 여럿 — 문항마다 `.used` 하나, 같은 문항 두 번은 거부, 하나라도 쓰였으면 재발급 없음."""
    out, rd, _, kw, *_ = env
    op = D.record(
        rd,
        kind="open_sealed",
        decision="연다",
        evidence="e",
        approved_by="p",
        refs={
            "tier": "gate_once",
            "stage": "pilot",
            "eval_suites": [SUITE, OTHER],
            "preregistration": env[5].id,
        },
    )
    kw = {**kw, "suite_content_ids": [SUITE, OTHER], "decision_id": op.id}
    t = S.issue(out, rd, **kw)
    A.verify(out, t, tier="gate_once", suite_content_id=SUITE)
    with pytest.raises(S.SealedRefused) as e:  # 하나만 쓰였어도 「토큰이 쓰였다」
        S.issue(out, rd, **kw)
    assert _codes(e) == ["sealed_already_opened"]  # 한 길 — sealed.spent 하나(D2-0146 ②)
    A.verify(out, t, tier="gate_once", suite_content_id=OTHER)
    with pytest.raises(A.AccessDenied):
        A.verify(out, t, tier="gate_once", suite_content_id=OTHER)
    assert sorted(S.consume_report(out, A.token_hash(t))) == sorted([SUITE, OTHER])
    assert S.access_summary(out)["gate_once"][OTHER]["token_used"] == 1


def test_completed_then_precheck_still_completed(env):
    """끝난 attempt 뒤의 precheck attempt(도구는 status 를 쓰지 않음)는 완료를 지우지 않는다 — 다시 열지 않음."""
    out, rd, run_dir, kw, *_ = env
    S.issue(out, rd, **kw)
    res = art(out, "stub-b", "pilot-results", "r2")
    _attempt(
        run_dir, 1, "k1", rc=0, status={"state": "completed", "results": "/".join(res.parts[-3:])}
    )
    time.sleep(0.01)
    _attempt(run_dir, 2, "k1", rc=0, precheck=True)
    with pytest.raises(S.SealedRefused) as e:
        S.issue(out, rd, **kw)
    assert _codes(e) == ["sealed_already_opened"]
