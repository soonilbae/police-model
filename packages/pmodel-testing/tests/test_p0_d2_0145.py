# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415, T201 — 한글 문자열, 늦은 import, print 는 음성 대조 출력 증거
"""D2-0145(spine.md 16:20 판) 새 규칙의 수용 시험 — 감사 K1~K5 의 재현을 기대 동작으로. test-engineer(S2-T).

precheck-only(§5.4)·완료 판정 = status completed + manifest 유효(§5.4)·봉인 단계 표본 거부(§5.4)·accept-risk 범위(§5.5)·
사전 등록 번호 대조(§5.7 ②)·이미 연 봉인 한 길(§5.7)·대화형 빈 입력/EOF = 5(§5.11)·show 의 철회 상류 표시(§5.5)·
부분 산출물 정리(§5.4)·smoke 문항의 start ≠ 0 span(A19 보강).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from pmodel_testing import smoke
from test_p0_registry import choose, cid_of, id12, item, promotes, revoke
from test_p0_sealed import _access, open_decision

# slow = tiny 저장소 종단(CLI 로 단계 실행) — 기본 실행에서 빠지고 전체 명령·CI 전체 잡에서 돈다
pytestmark = [pytest.mark.disable_socket, pytest.mark.slow]
R_ID = re.compile(r"R-[0-9a-f]{8}")


def _ok(r: smoke.Result, rc: int = 0) -> smoke.Result:
    assert r.rc == rc, str(r)
    assert r.doc is not None and r.doc.get("schema") == "pmodel.cli/1", str(r)
    return r


def _stage(root: Path, name: str) -> dict:
    s = next(
        x
        for x in smoke.pmodel(root, "status", "--json").doc["result"]["stages"]
        if x["stage"] == name
    )
    return {**s, "ko": s.get("state_ko", s["state"]), "text": json.dumps(s, ensure_ascii=False)}


def _plans(root: Path, stage: str, run_id: str) -> list[dict]:
    return [smoke.read_json(a / "plan.json") for a in smoke.attempts(root, stage, run_id)]


@pytest.fixture
def made(tmp_path) -> Path:
    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--json"))
    return root


# ── precheck-only(K1~K3) ──────────────────────────────────────────────────────


def test_precheck_only_is_not_completion(tmp_path):
    root = smoke.make_repo(tmp_path)
    r = smoke.pmodel(root, "run", "make", "--precheck-only", "--json")
    assert r.rc == 0, str(r)  # K3: rc 0 → 0(unclassified 아님)
    plans = _plans(root, "make", "easy")
    assert plans and all(p.get("precheck_only") is True for p in plans), plans
    rd = smoke.run_dir(root, "make", "easy")
    assert not (rd / "status.json").exists() and not (rd / "status.sample.json").exists(), (
        "precheck 가 status 를 씀"
    )
    assert smoke.artifacts(root) == set()
    s = _stage(root, "make")
    assert s["ko"].startswith("실행 가능"), s  # K2: 「끝남」 아님
    n = _ok(smoke.pmodel(root, "next", "--json"))
    assert n.doc["result"]["stage"] == "make", n.doc  # K2: next 가 건너뛰지 않음
    full = _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json"))
    assert (
        smoke.read_json(smoke.attempts(root, "make", "easy")[-1] / "plan.json").get("resume")
        is False
    )
    assert "pilot_missing" in full.alerts(), "precheck attempt 를 파일럿으로 셈"


def test_precheck_only_failure_is_2_with_tool_items(tmp_path):
    root = smoke.make_repo(tmp_path)
    shutil.rmtree(root / "corpus" / "tiny")
    r = smoke.pmodel(root, "run", "make", "--run", "easy", "--precheck-only", "--json")
    print("precheck 실패:", r.rc, r.codes)
    assert r.rc == 2, str(r)


def test_precheck_only_sealed_issues_no_token_and_keeps_the_one_chance(made):
    rid = open_decision(made)
    r = smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--precheck-only", "--json")
    assert r.rc == 0, str(r)
    assert _access(made, "token_issued") == [] and _access(made, "token_reissued") == [], (
        "precheck 에 토큰을 냄"
    )
    tdir = made / "output/_registry/access/tokens"
    assert not (tdir.is_dir() and list(tdir.glob("*.json"))), "precheck 에 토큰 파일을 씀"
    real = smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--json")
    print("precheck 뒤 실제 봉인 실행:", real.rc, real.codes)  # K1: 1회가 소진되지 않음
    assert real.rc == 0 and len(_access(made, "token_issued")) == 1, str(real)


def test_precheck_only_not_counted_as_query(made):
    _ok(smoke.pmodel(made, "run", "evaluate", "--precheck-only", "--json"))
    assert [e for e in smoke.ledger(made, "access") if e.get("event") == "query"] == []
    assert (
        promotes(made, "results-easy") == []
        and smoke.artifact_dir(made, "stub-b", "results-easy") == []
    )


# ── 완료 판정 = status completed + manifest 유효 ──────────────────────────────


def test_completion_needs_valid_manifest_not_rc0(made):
    _ok(smoke.pmodel(made, "run", "evaluate", "--json"))
    d = smoke.only_artifact(made, "stub-b", "results-easy")
    m = smoke.manifest(d)
    del m["rights"]  # 읽히지만 검사(validate_manifest)에 걸리는 manifest
    (d / "manifest.json").write_text(
        json.dumps(m), encoding="utf-8"
    )  # rc 0·status completed 그대로
    s = _stage(made, "evaluate")
    print("manifest 무효 뒤 evaluate:", s["ko"])
    assert not s["ko"].startswith("끝남"), s
    n = smoke.trace_count(made, "stub-b")
    r = smoke.pmodel(made, "run", "evaluate", "--json")
    assert smoke.trace_count(made, "stub-b") == n + 1, (
        "manifest 가 무효인데 「이미 끝남(재사용)」으로 넘어감"
    )
    print(
        "manifest 무효 뒤 다시 실행:", r.rc, r.codes
    )  # 끝 코드는 보지 않음(같은 자리의 깨진 manifest 를 도구가 만남) — 다시 띄웠는가만


def test_completion_needs_status_completed(made):
    _ok(smoke.pmodel(made, "run", "evaluate", "--json"))
    st = smoke.run_dir(made, "evaluate", "easy") / "status.json"
    doc = smoke.read_json(st)
    st.write_text(json.dumps({**doc, "state": "failed"}), encoding="utf-8")
    assert not _stage(made, "evaluate")["ko"].startswith("끝남")


# ── 봉인 단계 표본 거부 ───────────────────────────────────────────────────────


@pytest.mark.parametrize("opt", [("--limit", "2"), ("--sample", "files:1")])
def test_sealed_stage_refuses_sample(made, opt):
    rid = open_decision(made)
    r = smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, *opt, "--json")
    print(f"봉인 단계 {opt}:", r.rc, r.codes)
    assert r.rc == 2 and "sealed_sample_refused" in r.codes, str(r)
    assert _access(made, "token_issued") == [] and smoke.trace_count(made, "stub-b") == 0


def test_sealed_stage_has_no_pilot_missing_alert(made):
    rid = open_decision(made)
    r = _ok(smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--json"))
    assert "pilot_missing" not in r.alerts(), r.alerts()


# ── 사전 등록 번호 대조 ───────────────────────────────────────────────────────


@pytest.mark.parametrize("prereg", ["none", "PR-아무거나", "R-00000000", "approve"])
def test_final_aux_preregistration_must_be_the_final_heldout_opening(made, prereg):
    """D2-0428: final_aux 의 앞선 번호 = 같은 장부의 현행 final_heldout 열기 결정 번호(옛: 그 단계 frozen 게이트의 결정)."""
    held = open_decision(made, "report")  # 함께 여는 최종 보고용 열기 결정이 먼저
    r = smoke.pmodel(made, "run", "pilot", "--json")
    assert r.rc == 1 and "sealed_decision_missing" in r.codes, str(r)
    it = item(made, "sealed", '"stage": "pilot"')
    if prereg == "approve":  # 장부에 있지만 봉인 열기가 아닌 결정
        from pmodel_core import decisions as D

        prereg = D.record(
            smoke.recipe_dir(made),
            kind="approve",
            decision="다른 결정",
            evidence="e",
            approved_by="t",
            refs={"content_id": cid_of(made, "stub-a", "items-easy")},
        ).id
    bad = choose(
        made, it["id"], "open", *(() if prereg == "none" else ("--preregistration", prereg))
    )
    print(f"앞선 번호 {prereg}:", bad.rc, bad.codes)
    assert bad.rc == 2 and "decision_invalid" in bad.codes, str(bad)
    assert not any(
        d for d in _decisions(made) if d["kind"] == "open_sealed" and d["refs"]["stage"] == "pilot"
    )
    good = _ok(choose(made, it["id"], "open", "--preregistration", held))
    assert any("--open-sealed" in n for n in good.next)


def _decisions(root: Path) -> list[dict]:
    p = smoke.recipe_dir(root) / "ledger/decisions.jsonl"
    if (
        not p.is_file()
    ):  # 장부는 첫 결정을 쓸 때 생김(D2-0428 뒤 make_repo 는 사전 등록 결정을 미리 쓰지 않음)
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


# ── 이미 연 봉인은 한 길(끝 코드 8) ─────────────────────────────────────────────


def test_already_opened_one_path_run_next_status(made):
    # next 가 pilot 에 닿게: evaluate 단계를 꺼 둠(stub-b 코드를 바꾸면 evaluate 도 낡음이 되어 next 가 그쪽을 고르므로)
    rd = smoke.recipe_dir(made)
    (rd / "config.yaml").write_text(
        (rd / "config.yaml")
        .read_text(encoding="utf-8")
        .replace("  enabled: true\n", "  enabled: true\n  evaluate_on: false\n"),
        encoding="utf-8",
    )
    rp = rd / "recipe.yaml"
    rp.write_text(
        rp.read_text(encoding="utf-8").replace(
            '      - id: easy\n        enabled_by: stub.enabled\n        consumes: {suite: "art://stub-a/items-easy@gate_passed"}\n'
            "        outputs: {results: results-easy}",
            '      - id: easy\n        enabled_by: stub.evaluate_on\n        consumes: {suite: "art://stub-a/items-easy@gate_passed"}\n'
            "        outputs: {results: results-easy}",
        ),
        encoding="utf-8",
    )
    assert "stub.evaluate_on" in rp.read_text(encoding="utf-8")
    rid = open_decision(made)
    _ok(smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--json"))
    p = made / "tools/stub-b/src/pmodel_stub_b/cli.py"
    p.write_text(p.read_text(encoding="utf-8") + "# 모델·코드가 바뀜\n", encoding="utf-8")
    runs = [
        smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--json"),
        smoke.pmodel(made, "run", "pilot", "--json"),
        smoke.pmodel(made, "next", "--json"),
    ]
    for r in runs:
        print("봉인 한 길:", r.rc, r.codes, r.next)
        assert r.rc == 8 and "sealed_already_opened" in r.codes, str(r)
        assert "pmodel show access" in r.next, r.next
    s = _stage(made, "pilot")
    assert (
        s["ko"].startswith("막힘")
        and "봉인" in s["ko"] + s["text"]
        and "pmodel show access" in s["text"]
    ), s


# ── accept-risk 범위 ─────────────────────────────────────────────────────────


def test_decide_approve_needs_explicit_accept_risk(made):
    from pmodel_core import decisions as D

    _ok(smoke.pmodel(made, "run", "evaluate", "--json"))
    res = cid_of(made, "stub-b", "results-easy")
    it = item(made, "approve", res)
    revoke(made, "stub-a", "items-easy")
    old = D.record(
        smoke.recipe_dir(made),
        kind="accept_risk",
        decision="옛 위험 감수",
        evidence="e",
        approved_by="t",
        refs={
            "content_ids": [cid_of(made, "stub-a", "items-easy")],
            "actions": ["promote"],
            "stage": "evaluate",
        },
    )
    r = choose(made, it["id"], "approve")
    print("플래그 없는 승인(장부에 옛 accept_risk):", r.rc, r.codes)
    assert r.rc == 1 and "upstream_revoked" in r.codes, "장부의 옛 accept_risk 를 플래그 없이 씀"
    assert promotes(made, "results-easy") == []
    ok = choose(made, it["id"], "approve", "--accept-risk", old.id)
    assert ok.rc == 0, str(ok)
    assert [e["content_id"] for e in promotes(made, "results-easy", "approved")] == [res]
    assert any(
        e.get("event") == "accept_risk_used" and e.get("action") == "promote"
        for e in smoke.ledger(made, "promotions")
    )


def _add_pilot_blocking_gate(root: Path) -> None:
    """tiny 의 pilot 은 게이트가 없다(D2-0428) — 자동 승격(gate_passed)을 시험하는 이 둘은 막는 게이트(고정 아님)를 시험 안에서 더한다."""
    with open(smoke.recipe_dir(root) / "gates.toml", "a", encoding="utf-8") as f:
        f.write(
            '\n[gates."pilot.auto"]\nstage = "pilot"\nrole = "results"\nmeasure = "stub-b.accuracy"\nop = ">="\n'
            'threshold_ref = "gates_tiny.accuracy_advisory"\nblocking = true\nfrozen = false\nstatus = "active"\n'
            'basis = "시험"\nsummary = "자동 승격 시험용 막는 게이트"\n'
        )


def test_run_accept_risk_with_promote_covers_auto_promotion(made):
    from pmodel_core import decisions as D

    _add_pilot_blocking_gate(made)
    gate = cid_of(made, "stub-a", "items-gate")
    rid = open_decision(made)  # 봉인 열기 결정은 철회 전에(철회 뒤면 해석이 먼저 막힘)
    revoke(made, "stub-a", "items-gate")
    risk = D.record(
        smoke.recipe_dir(made),
        kind="accept_risk",
        decision="철회 상류 무시(pilot)",
        evidence="e",
        approved_by="t",
        refs={"content_ids": [gate], "actions": ["resolve", "report", "promote"], "stage": "pilot"},
    )
    r = smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--accept-risk", risk.id, "--json")
    print("pilot 위험 감수 + 자동 승격:", r.rc, r.codes)
    assert r.rc == 0, str(r)
    assert promotes(made, "results-gate", "gate_passed"), (
        "accept-risk(promote) 가 자동 승격에 쓰이지 않음"
    )
    used = {
        e.get("action")
        for e in smoke.ledger(made, "promotions")
        if e.get("event") == "accept_risk_used"
    }
    assert {"report", "promote"} <= used, (
        used
    )  # pilot 이 report 단계라 해석 경로 대신 report 경로(D2-0428)


def test_run_accept_risk_without_promote_does_not_auto_promote(made):
    from pmodel_core import decisions as D

    _add_pilot_blocking_gate(made)
    gate = cid_of(made, "stub-a", "items-gate")
    rid = open_decision(made)  # 봉인 열기 결정은 철회 전에(철회 뒤면 해석이 먼저 막힘)
    revoke(made, "stub-a", "items-gate")
    risk = D.record(
        smoke.recipe_dir(made),
        kind="accept_risk",
        decision="해석만",
        evidence="e",
        approved_by="t",
        refs={"content_ids": [gate], "actions": ["resolve", "report"], "stage": "pilot"},
    )
    r = smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--accept-risk", risk.id, "--json")
    print("pilot 위험 감수(해석만):", r.rc, r.codes)
    assert promotes(made, "results-gate") == [], "actions 에 promote 가 없는데 자동 승격"
    assert r.rc == 1, str(r)


# ── show @별칭: 철회 상류는 표시만 ────────────────────────────────────────────


def test_show_alias_of_revoked_is_displayed_not_blocked(made):
    revoke(made, "stub-a", "items-easy")
    r = smoke.pmodel(made, "show", "stub-a/items-easy@gate_passed", "--json")
    print("show @별칭(철회):", r.rc, r.codes)
    assert r.rc == 0, str(r)
    assert "철회" in json.dumps(r.doc, ensure_ascii=False)
    assert id12(cid_of(made, "stub-a", "items-easy")) in json.dumps(r.doc)


# ── 대화형: 터미널이 아니면 목록·계획만(끝 0, D2-0146) / 터미널에서 빈 입력·EOF = 취소(5, D2-0145) ─────────────


def _noninteractive(root: Path, args: list[str], stdin: str | None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "pmodel_core.cli", *args],
        cwd=root,
        env=smoke.env(root),
        input=stdin if stdin is not None else None,
        stdin=subprocess.DEVNULL if stdin is None else None,
        capture_output=True,
        text=True,
        timeout=120,
    )


def tty_run(
    root: Path, args: list[str], keys: list[bytes], *, timeout: float = 60
) -> tuple[int, str]:
    """표준 입력을 가짜 터미널(pty)로 — 프로그램이 대화형으로 본다. keys 를 차례로 보낸다(b"\\x04" = EOF, b"\\n" = Enter)."""
    import os
    import pty
    import time

    master, slave = pty.openpty()
    try:
        p = subprocess.Popen(
            [sys.executable, "-m", "pmodel_core.cli", *args],
            cwd=root,
            env=smoke.env(root),
            stdin=slave,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        os.close(slave)
        slave = -1
        for k in keys:
            time.sleep(0.8)
            os.write(master, k)
        out, _ = p.communicate(timeout=timeout)
        return p.returncode, out.decode("utf-8", "replace")
    finally:
        os.close(master)
        if slave >= 0:
            os.close(slave)


@pytest.mark.parametrize("stdin", [None, "", "\n"], ids=["devnull", "empty_stdin", "newline_pipe"])
@pytest.mark.parametrize("cmd", ["decide", "next"])
def test_non_tty_lists_only_exit_0(made, cmd, stdin):
    if cmd == "decide":
        _ok(smoke.pmodel(made, "run", "evaluate", "--json"))  # 승인 항목이 생김
    n_before = smoke.trace_count(made)
    r = _noninteractive(made, [cmd], stdin)
    print(
        f"비TTY {cmd}[{stdin!r}]: rc={r.returncode}",
        (r.stdout + r.stderr).strip().splitlines()[-1:],
    )
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]
    assert "Traceback" not in r.stdout + r.stderr
    assert smoke.trace_count(made) == n_before, "터미널이 아닌데 실행함(실행은 next --yes)"
    if cmd == "decide":
        assert not any(d["kind"] == "approve" for d in _decisions(made)), (
            "터미널이 아닌데 결정을 씀"
        )
        assert "approve-" in r.stdout, "목록이 찍히지 않음"


@pytest.mark.parametrize("key", [b"\x04", b"\n"], ids=["eof", "empty_enter"])
@pytest.mark.parametrize("cmd", ["decide", "next"])
def test_tty_empty_or_eof_is_cancel_5(made, cmd, key):
    if cmd == "decide":
        _ok(smoke.pmodel(made, "run", "evaluate", "--json"))
    n_before = smoke.trace_count(made)
    rc, out = tty_run(made, [cmd], [key])
    print(f"TTY {cmd}[{key!r}]: rc={rc}", out.strip().splitlines()[-1:])
    assert rc == 5, out[-1200:]
    assert "Traceback" not in out
    assert smoke.trace_count(made) == n_before
    if cmd == "decide":
        assert not any(d["kind"] == "approve" for d in _decisions(made))


# ── 부분 산출물 정리 ─────────────────────────────────────────────────────────


def test_partial_cleaned_after_success_kept_after_failure(tmp_path):
    root = smoke.make_repo(tmp_path)
    assert (
        smoke.pmodel(
            root,
            "run",
            "make",
            "--run",
            "easy",
            "--json",
            extra_env={"PMODEL_STUB_CRASH_AFTER": "1"},
        ).rc
        == 6
    )
    pr = root / "output/_partial"
    kept = [p for p in pr.iterdir()] if pr.is_dir() else []
    assert kept, "중단한 실행의 부분 산출물(재개 재료)이 지워짐"
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json"))
    left = [p for p in pr.iterdir()] if pr.is_dir() else []
    print("성공 뒤 _partial:", left)
    assert left == [], f"성공 뒤 _partial/<key>/ 가 남음: {left}"
    assert (
        smoke.manifest(smoke.only_artifact(root, "stub-a", "items-easy"))["resumed_from"]
        is not None
    )


# ── A19 보강: smoke 문항에 start ≠ 0 인 한글·이모지 span ────────────────────────


def test_a19_smoke_items_have_nonzero_spans_after_non_ascii(made):
    import sys as _s

    _s.path.insert(0, str(made / "tools/stub-a/src"))
    from pmodel_stub_a import checks

    recs = checks.read_records(smoke.only_artifact(made, "stub-a", "items-easy"))
    nz = [(r, s) for r in recs for s in r["spans"] if s["start"] > 0]
    assert nz, "start ≠ 0 인 span 이 없다"
    hard = [(r, s) for r, s in nz if len(r["text"][: s["start"]].encode("utf-8")) != s["start"]]
    astral = [(r, s) for r, s in nz if any(ord(c) > 0xFFFF for c in r["text"][: s["start"]])]
    assert hard and astral, "바이트·UTF-16 단위와 갈리는 span(앞에 한글·아스트랄 이모지)이 없다"
    assert checks.spans_problems(recs) == []
