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
from pmodel_core import sealed as S
from test_registry_impl import art

SUITE = "merkle:sha256:" + "5" * 64
OTHER = "merkle:sha256:" + "6" * 64


@pytest.fixture
def env(tmp_path):
    """pilot 단계(final_aux)의 open_sealed 결정 — 함께 여는 final_heldout 열기 결정(report)이 먼저 있고 그 번호가 앞선 번호(D2-0428)."""
    out, rd, run_dir = (
        tmp_path / "out",
        tmp_path / "recipe",
        tmp_path / "out" / "_runs" / "pilot" / "gate",
    )
    run_dir.mkdir(parents=True)
    held = _open(rd, "final_heldout", "report", [OTHER], None)
    op = _open(rd, "final_aux", "pilot", [SUITE], held.id)
    kw = {
        "tier": "final_aux",
        "suite_content_ids": [SUITE],
        "decision_id": op.id,
        "stage": "pilot",
        "run_key": "k1",
        "opens_sealed": "final_aux",
        "run_dir": run_dir,
    }
    return out, rd, run_dir, kw, held


def _open(rd, tier, stage, suites, pre, supersedes=None):
    """open_sealed 결정 한 줄(final_heldout 은 앞선 번호 선택 — None 이면 refs 에 null)."""
    return D.record(
        rd,
        kind="open_sealed",
        decision="연다",
        evidence=f"e-{tier}-{pre}",
        approved_by="p",
        refs={"tier": tier, "stage": stage, "eval_suites": suites, "preregistration": pre},
        supersedes=supersedes,
    )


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
        A.verify(out, tok, tier="final_aux", suite_content_id=OTHER)
    A.verify(out, tok, tier="final_aux", suite_content_id=SUITE)
    with pytest.raises(A.AccessDenied, match="이미 열었다"):
        A.verify(out, tok, tier="final_aux", suite_content_id=SUITE)
    assert list(S.consume_report(out, h)) == [SUITE]
    assert (out / A.TOKENS_DIR / f"{h}.{SUITE.rsplit(':', 1)[1][:12]}.used").is_file()
    S.consume_report(out, h)  # 두 번 불러도 사건은 한 줄
    assert S.access_summary(out)["final_aux"][SUITE] == {
        "token_issued": 1,
        "token_reissued": 0,
        "token_used": 1,
        "query": 0,
    }


@pytest.mark.parametrize("token", [None, "", "0" * 64, "zz"])
def test_verify_without_spine_token_fails(env, token):
    out = env[0]
    with pytest.raises(A.AccessDenied):
        A.verify(out, token, tier="final_aux", suite_content_id=SUITE)


def test_refusals(env):
    out, rd, _, kw, _ = env
    with pytest.raises(S.SealedRefused) as e:
        S.issue(out, rd, **{**kw, "opens_sealed": None})
    assert _codes(e) == ["sealed_stage_mismatch"]
    assert [p.variant for p in e.value.problems] == [
        "sealed"
    ]  # 안내 갈래 — 레시피를 고치지 말 것(§5.7 ⑤)
    for bad in (None, "R-00000000"):
        with pytest.raises(S.SealedRefused) as e:
            S.issue(out, rd, **{**kw, "decision_id": bad})
        assert (
            _codes(e) == ["sealed_decision_missing"] and e.value.code == "sealed_decision_missing"
        )
    with pytest.raises(S.SealedRefused) as e:
        S.issue(out, rd, **{**kw, "suite_content_ids": [SUITE, OTHER]})  # 결정에 없는 문항
    assert _codes(e) == ["sealed_decision_missing"]
    assert not (out / A.TOKENS_DIR).exists() or not list((out / A.TOKENS_DIR).iterdir())


def test_no_gate_is_required_to_open(env):
    """D2-0428: 판정용 frozen 게이트 요구가 없다 — issue 는 게이트·config 를 받지도 않고, 게이트 없이 열린다."""
    out, rd, _, kw, _ = env
    assert "gates" not in kw and S.issue(out, rd, **kw)
    assert not hasattr(S, "sealed_gates_not_frozen")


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
        A.verify(out, t1, tier="final_aux", suite_content_id=SUITE)
    A.verify(out, t2, tier="final_aux", suite_content_id=SUITE)


def test_no_reissue_after_use(env):
    """spine·도구가 함께 죽어 token_used 사건 없이 `.used` 만 남은 경우도 소비로 본다(spine.md §5.7 ③ 14:54 판)."""
    out, rd, _, kw, *_ = env
    t = S.issue(out, rd, **kw)
    A.verify(
        out, t, tier="final_aux", suite_content_id=SUITE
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


def test_final_aux_opening_needs_a_current_final_heldout_opening_decision(env):
    """§5.7 ② — 앞선 번호는 장부에 있는 현행 open_sealed 이고 refs.tier = final_heldout 이어야 한다. 아니면 decision_invalid(문장에 이유)."""
    out, rd, _, kw, held = env
    other = D.record(
        rd,
        kind="approve",
        decision="승인",
        evidence="e",
        approved_by="p",
        refs={"content_id": SUITE},
    )
    aux_dec = kw["decision_id"]  # final_aux 열기 결정(final_heldout 이 아님)
    for pre, why in (
        ("R-00000000", "장부에 없음"),
        (other.id, "봉인 열기 결정이 아님"),
        (aux_dec, "열기 결정이 아님"),
    ):
        bad = _open(rd, "final_aux", "pilot", [SUITE], pre)
        with pytest.raises(S.SealedRefused) as e:
            S.issue(out, rd, **{**kw, "decision_id": bad.id})
        assert _codes(e) == ["decision_invalid"] and why in e.value.problems[0].message
        assert why in (
            S.aux_prereg_why(D.load(rd), pre) or ""
        )  # decide 가 쓰는 같은 함수가 같은 이유를 냄
    assert (
        S.aux_prereg_why(D.load(rd), held.id) is None
        and S.aux_prereg_why(D.load(rd), None) == "번호가 없음"
    )


def test_final_aux_opening_refuses_superseded_final_heldout_decision(env):
    out, rd, _, kw, held = env
    new = _open(rd, "final_heldout", "report", [OTHER], None, supersedes=held.id)
    stale = _open(rd, "final_aux", "pilot", [SUITE], held.id)  # 대체된 옛 번호
    with pytest.raises(S.SealedRefused) as e:
        S.issue(out, rd, **{**kw, "decision_id": stale.id})
    assert _codes(e) == ["decision_invalid"] and "대체" in e.value.problems[0].message
    fresh = _open(rd, "final_aux", "pilot", [SUITE], new.id)  # 대체한 현행 번호는 통과
    assert S.issue(out, rd, **{**kw, "decision_id": fresh.id})


def test_final_heldout_needs_no_preregistration_nor_gate(env):
    """final_heldout 은 앞선 번호가 선택(없어도 열림), 주면 장부에 있어야 함(D2-0146 ④) — 게이트는 보지 않음."""
    out, rd, _, kw, held = env
    base = {
        **kw,
        "tier": "final_heldout",
        "suite_content_ids": [OTHER],
        "stage": "report",
        "opens_sealed": "final_heldout",
    }
    assert S.issue(out, rd, **{**base, "decision_id": held.id})
    bad = _open(rd, "final_heldout", "report", [OTHER], "R-00000000")
    with pytest.raises(S.SealedRefused) as e:
        S.issue(out, rd, **{**base, "decision_id": bad.id, "run_key": "k1"})
    assert _codes(e) == ["decision_invalid"]


def test_query_counts(env):
    out = env[0]
    S.record_query(
        out, tier="easy", suite_content_id=SUITE, run_key="a", stage="evaluate", run_id="r"
    )
    S.record_query(out, tier="easy", suite_content_id=SUITE, run_key="b", stage="evaluate")
    assert S.access_summary(out)["easy"][SUITE]["query"] == 2
    with pytest.raises(ValueError):
        S.record_query(out, tier="final_aux", suite_content_id=SUITE, run_key="a", stage="x")


def test_several_sealed_suites_one_token(env):
    """한 실행에 봉인 문항 산출물 여럿 — 문항마다 `.used` 하나, 같은 문항 두 번은 거부, 하나라도 쓰였으면 재발급 없음."""
    out, rd, _, kw, held = env
    op = _open(rd, "final_aux", "pilot", [SUITE, OTHER], held.id)
    kw = {**kw, "suite_content_ids": [SUITE, OTHER], "decision_id": op.id}
    t = S.issue(out, rd, **kw)
    A.verify(out, t, tier="final_aux", suite_content_id=SUITE)
    with pytest.raises(S.SealedRefused) as e:  # 하나만 쓰였어도 「토큰이 쓰였다」
        S.issue(out, rd, **kw)
    assert _codes(e) == ["sealed_already_opened"]  # 한 길 — sealed.spent 하나(D2-0146 ②)
    A.verify(out, t, tier="final_aux", suite_content_id=OTHER)
    with pytest.raises(A.AccessDenied):
        A.verify(out, t, tier="final_aux", suite_content_id=OTHER)
    assert sorted(S.consume_report(out, A.token_hash(t))) == sorted([SUITE, OTHER])
    assert S.access_summary(out)["final_aux"][OTHER]["token_used"] == 1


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
