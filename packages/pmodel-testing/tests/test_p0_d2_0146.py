# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415, T201 — 한글 문자열, 늦은 import, print 는 음성 대조 출력 증거
"""D2-0146(spine.md 17:40 판) 수용 시험 — 봉인 「이미 엶」 한 길(같은 run_key 소비·완료 포함)·토큰 파일만 있고 사건 없음·
실행 기록 손상 = run_record_invalid·완료 판정 함수 하나(executor.attempt_complete)·final_heldout 사전 등록 선택·
입력 오타 = input_invalid + 제안. test-engineer(S2-T).
"""

from __future__ import annotations

import ast
import json
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pmodel_testing import smoke
from test_p0_registry import choose, item
from test_p0_sealed import _access, open_decision

# slow = tiny 저장소 종단(CLI 로 단계 실행) — 기본 실행에서 빠지고 전체 명령·CI 전체 잡에서 돈다
pytestmark = [pytest.mark.disable_socket, pytest.mark.slow]
CORE = Path(__file__).resolve().parents[2].parent / "packages/pmodel-core/src/pmodel_core"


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


def disable_evaluate(root: Path) -> None:
    """next 가 pilot 에 닿게 evaluate 단계를 끈다(그 단계가 결정 대기·낡음이면 next 는 계약대로 그쪽을 고름)."""
    rd = smoke.recipe_dir(root)
    (rd / "config.yaml").write_text(
        (rd / "config.yaml")
        .read_text(encoding="utf-8")
        .replace("  enabled: true\n", "  enabled: true\n  evaluate_on: false\n"),
        encoding="utf-8",
    )
    rp = rd / "recipe.yaml"
    old = (
        '      - id: easy\n        enabled_by: stub.enabled\n        consumes: {suite: "art://stub-a/items-easy@gate_passed"}\n'
        "        outputs: {results: results-easy}"
    )
    text = rp.read_text(encoding="utf-8")
    assert old in text
    rp.write_text(
        text.replace(old, old.replace("stub.enabled", "stub.evaluate_on")), encoding="utf-8"
    )


def assert_one_path(root: Path, rid: str) -> None:
    """「이미 연 봉인은 한 길」: run(결정 있음·없음)·next = 끝 8·다음 `pmodel show access`, status = 막힘(같은 다음 명령)."""
    for r in (
        smoke.pmodel(root, "run", "pilot", "--open-sealed", rid, "--json"),
        smoke.pmodel(root, "run", "pilot", "--json"),
        smoke.pmodel(root, "next", "--json"),
    ):
        print("한 길:", r.doc and r.doc.get("command"), r.rc, r.codes, r.next)
        assert r.rc == 8 and r.codes[:1] == ["sealed_already_opened"], str(r)
        assert "pmodel show access" in r.next, r.next
    s = _stage(root, "pilot")
    assert s["ko"].startswith("막힘") and "pmodel show access" in s["text"], s


@pytest.fixture
def made(tmp_path) -> Path:
    root = smoke.make_repo(tmp_path)
    disable_evaluate(root)
    _ok(smoke.pmodel(root, "run", "make", "--json"))
    return root


# ── ① 같은 run_key 로 소비·완료된 봉인도 한 길(감사 재현 pc3) ─────────────────────


def test_same_run_key_consumed_then_crashed_is_one_path(made):
    rid = open_decision(made)
    r1 = smoke.pmodel(
        made,
        "run",
        "pilot",
        "--open-sealed",
        rid,
        "--json",
        extra_env={"PMODEL_STUB_CRASH": "after_access"},
    )
    assert r1.rc == 6, str(r1)
    assert_one_path(made, rid)


def test_same_run_key_completed_is_one_path(made):
    rid = open_decision(made)
    # 소비 없이 끝까지(skip_access 손잡이) — 「완료 attempt」 사유만 남게(소비 사유가 먼저 잡으면 이 판정이 안 보임)
    _ok(
        smoke.pmodel(
            made,
            "run",
            "pilot",
            "--open-sealed",
            rid,
            "--json",
            extra_env={"PMODEL_STUB_BREAK": "skip_access"},
        )
    )
    assert _access(made, "token_used") == []
    st = _stage(made, "pilot")
    # 끝난 것은 끝남(막는 게이트가 없는 report 단계라 산출물은 사람 승인 대기 = 결정 대기) — 다시 돌리려 할 때만 한 길
    assert st["ko"].startswith(("끝남", "결정 대기")), st
    from pmodel_core import retire

    d = smoke.only_artifact(made, "stub-b", "results-gate")
    home = retire.retired_home(made / "output", d)
    home.mkdir(parents=True, exist_ok=True)
    d.rename(home / d.name)  # 산출물을 은퇴해도(봉인 1회 판정은 은퇴 판도 끝남으로 셈)
    assert_one_path(made, rid)


# ── ② 토큰 파일만 있고 사건 없음(spine 이 파일을 쓰고 사건을 남기기 전에 죽음) ──────────────


def _write_grant(root: Path, *, run_key: str, suite: str, decision_id: str) -> Path:
    import hashlib
    import secrets

    tdir = root / "output/_registry/access/tokens"
    tdir.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256(secrets.token_hex(32).encode()).hexdigest()
    p = tdir / f"{h}.json"
    p.write_text(
        json.dumps(
            {
                "tier": "final_aux",
                "suite_content_ids": [suite],
                "decision_id": decision_id,
                "stage": "pilot",
                "run_key": run_key,
                "issued": datetime.now(UTC).isoformat(timespec="seconds"),
            }
        ),
        encoding="utf-8",
    )
    return p


def _pilot_run_key(root: Path, rid: str) -> str:
    _ok(smoke.pmodel(root, "run", "pilot", "--open-sealed", rid, "--precheck-only", "--json"))
    return smoke.read_json(smoke.attempts(root, "pilot", "gate")[-1] / "plan.json")["run_key"]


def test_token_file_without_event_other_run_key_is_spent(made):
    rid = open_decision(made)
    suite = smoke.manifest(smoke.only_artifact(made, "stub-a", "items-gate"))["content_id"]
    _write_grant(made, run_key="sha256:" + "9" * 64, suite=suite, decision_id=rid)
    assert _access(made, "token_issued") == []  # (준비) 사건 없음
    assert_one_path(made, rid)


def test_token_file_without_event_same_run_key_unused_reissues(made):
    rid = open_decision(made)
    suite = smoke.manifest(smoke.only_artifact(made, "stub-a", "items-gate"))["content_id"]
    _write_grant(made, run_key=_pilot_run_key(made, rid), suite=suite, decision_id=rid)
    r = smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--json")
    print(
        "같은 run_key 의 쓰지 않은 토큰 파일:",
        r.rc,
        r.codes,
        [e["event"] for e in smoke.ledger(made, "access")],
    )
    assert r.rc == 0, str(r)
    assert len(_access(made, "token_reissued")) == 1


def test_token_file_with_used_mark_without_event_is_spent(made):
    rid = open_decision(made)
    suite = smoke.manifest(smoke.only_artifact(made, "stub-a", "items-gate"))["content_id"]
    g = _write_grant(made, run_key=_pilot_run_key(made, rid), suite=suite, decision_id=rid)
    g.with_name(f"{g.stem}.{suite.split(':')[-1][:12]}.used").write_text("{}", encoding="utf-8")
    assert_one_path(made, rid)


# ── ③ 실행 기록을 못 읽음 = run_record_invalid(끝 2·그 파일) ──────────────────────


@pytest.mark.parametrize("which", ["plan.json", "status.json"])
@pytest.mark.parametrize("cmd", [("status",), ("run", "make", "--run", "easy"), ("next",)])
def test_unreadable_run_record_is_run_record_invalid(tmp_path, which, cmd):
    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json"))
    bad = (
        smoke.attempts(root, "make", "easy")[-1] / "plan.json"
        if which == "plan.json"
        else smoke.run_dir(root, "make", "easy") / "status.json"
    )
    bad.chmod(0o644)
    bad.write_text("{깨진 기록", encoding="utf-8")
    n = smoke.trace_count(root)
    r = smoke.pmodel(root, *cmd, "--json")
    print(
        f"기록 손상[{which}] {cmd[0]}:",
        r.rc,
        r.codes,
        [p["where"] for p in (r.doc or {}).get("problems", [])],
    )
    assert r.rc == 2 and "run_record_invalid" in r.codes, str(r)
    assert any(str(bad) in p["where"] or bad.name in p["where"] for p in r.doc["problems"]), r.doc[
        "problems"
    ]
    assert smoke.trace_count(root) == n, "기록을 못 읽는데 도구를 띄움"
    assert "Traceback" not in r.stdout + r.stderr


def test_attempt_complete_does_not_swallow_code_defects(tmp_path, monkeypatch):
    """잡는 예외는 OSError·ValueError 만 — 코드 결함(TypeError)은 「못 읽음」 이나 「안 끝남」 으로 삼키지 않는다."""
    from pmodel_core import executor as E

    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json"))
    a = smoke.attempts(root, "make", "easy")[-1]
    assert E.attempt_complete(root / "output", a) is True

    def boom(*_a, **_k):
        raise TypeError("코드 결함 흉내")

    monkeypatch.setattr(E, "validate_manifest", boom, raising=False)
    monkeypatch.setattr(E, "read_manifest", boom, raising=False)
    monkeypatch.setattr(E.json, "loads", boom)
    with pytest.raises(TypeError):
        E.attempt_complete(root / "output", a)


def test_attempt_complete_unit_cases(tmp_path):
    from pmodel_core import executor as E

    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--precheck-only", "--json"))
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json"))
    pre, full = smoke.attempts(root, "make", "easy")
    out = root / "output"
    assert E.attempt_complete(out, pre) is False, "precheck-only attempt 를 완료로 셈"
    assert E.attempt_complete(out, full) is True
    d = smoke.only_artifact(root, "stub-a", "items-easy")
    from pmodel_core import retire

    home = retire.retired_home(out, d)
    home.mkdir(parents=True, exist_ok=True)
    d.rename(home / d.name)
    assert E.attempt_complete(out, full) is False, "은퇴한 판을 끝남으로 셈(봉인 1회 판정 밖)"
    assert E.attempt_complete(out, full, include_retired=True) is True
    (full / "plan.json").chmod(0o644)
    (full / "plan.json").write_text("[", encoding="utf-8")
    with pytest.raises(E.RunRecordUnreadable) as ei:
        E.attempt_complete(out, full)
    assert ei.value.code == "run_record_invalid"


# ── ④ 완료 판정 함수는 하나(runner·sealed 가 같이 씀) ──────────────────────────────


def _defs_and_calls(path: Path) -> tuple[set[str], set[str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    defs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    calls = {
        n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
        for n in ast.walk(tree)
        if isinstance(n, ast.Call)
    }
    return defs, calls


#: 계약이 이름 지은 감싸개(spine.md §5.11.5, D2-0152) — 「이 run 의 끝난 산출물」을 내는 runner 함수 하나. 따로 지은 판정이 아니라
#: 공용 `executor.attempt_complete` 를 부르는지(아래)를 본다. (P0 spine 2회차에 갱신 — 옛 기대: runner 에 complet* 함수 0개)
WRAPPERS = {"runner.py": {"completed_outputs"}}


def _own_completion(path: Path, mod: str) -> list[str]:
    """그 모듈이 따로 지은 완료 판정 함수 — 계약 감싸개는 빼되, 감싸개가 공용 판정을 부르지 않으면 「따로 지음」으로 친다."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = []
    for f in [
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.FunctionDef) and re.search(r"complet", n.name)
    ]:
        body_calls = {
            n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
            for n in ast.walk(f)
            if isinstance(n, ast.Call)
        }
        if f.name in WRAPPERS.get(mod, ()) and "attempt_complete" in body_calls:
            continue
        out.append(f.name)
    return sorted(out)


def test_one_completion_function_shared():
    for mod in ("runner.py", "sealed.py"):
        defs, calls = _defs_and_calls(CORE / mod)
        assert "attempt_complete" in calls, f"{mod} 가 executor.attempt_complete 를 부르지 않음"
        own = _own_completion(CORE / mod, mod)
        assert not own, (
            f"{mod} 에 따로 지은 완료 판정 함수: {own} — 판정이 둘이 됨(§5.4 「어디서나 같음」)"
        )
    defs, _ = _defs_and_calls(CORE / "executor.py")
    assert "attempt_complete" in defs


def test_one_completion_function_negative_detects_private_copy(tmp_path):
    """음성 대조: runner 사본에 따로 지은 `_complete` 를 넣으면 위 판정 도우미가 잡는다."""
    cp = tmp_path / "runner.py"
    cp.write_text(
        (CORE / "runner.py").read_text(encoding="utf-8") + "\n\ndef _complete(x):\n    return x\n",
        encoding="utf-8",
    )
    assert _own_completion(cp, "runner.py") == ["_complete"]
    # 감싸개가 공용 판정을 부르지 않게 바꾼 사본(rc 0 만 봄)도 「따로 지음」으로 잡는다
    src = (CORE / "runner.py").read_text(encoding="utf-8")
    cp2 = tmp_path / "runner2.py"
    cp2.write_text(
        src.replace("def completed_outputs(", "def completed_outputs_old(", 1)
        + "\n\ndef completed_outputs(bundle, stage, run_id):\n    return None if (bundle or {}).get('rc') else {}\n",
        encoding="utf-8",
    )
    assert "completed_outputs" in _own_completion(cp2, "runner.py")


# ── ⑥ final_heldout 은 사전 등록 번호를 요구하지 않음(제자리 반복 없음) ─────────────────


def test_final_heldout_open_without_preregistration(tmp_path):
    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--json"))
    r = smoke.pmodel(root, "run", "report", "--json")
    assert r.rc == 1 and "sealed_decision_missing" in r.codes, str(r)
    it = item(root, "sealed", "report")
    bad = choose(
        root, it["id"], "open", "--preregistration", "R-deadbeef"
    )  # 장부에 없는 번호는 거부
    assert bad.rc == 2 and "decision_invalid" in bad.codes, str(bad)
    d = _ok(choose(root, it["id"], "open"))  # 번호 없이 열림
    rid = re.search(r"R-[0-9a-f]{8}", " ".join(d.next)).group(0)
    rr = smoke.pmodel(root, "run", "report", "--open-sealed", rid, "--json")
    print("final_heldout 번호 없이:", rr.rc, rr.codes)
    assert rr.rc == 0, str(rr)


def test_final_heldout_existing_ledger_number_accepted(tmp_path):
    from pmodel_core import decisions as D

    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--json"))
    assert smoke.pmodel(root, "run", "report", "--json").rc == 1
    reg = D.record(
        smoke.recipe_dir(root),
        kind="gate_change",
        decision="보고 사전 등록",
        evidence="e",
        approved_by="t",
        refs={"gate_id": "report.none", "gate_version": "sha256:" + "0" * 64},
    )
    it = item(root, "sealed", "report")
    _ok(choose(root, it["id"], "open", "--preregistration", reg.id))


# ── ⑦ 입력 오타 = input_invalid + 제안 ────────────────────────────────────────


def test_stage_typo_is_input_invalid_with_suggestion(tmp_path):
    root = smoke.make_repo(tmp_path)
    r = smoke.pmodel(root, "run", "mkae", "--json")
    print("단계 오타:", r.rc, r.codes, [p["message"] for p in r.doc["problems"]])
    assert r.rc == 2 and r.codes[:1] == ["input_invalid"], str(r)
    p0 = r.doc["problems"][0]
    assert "make" in p0["message"], p0  # 가까운 단계 이름 제안
    assert "recipe.yaml" not in p0["where"], (
        f"오타인데 고칠 곳을 레시피로 가리킴(§5.11: 명령 줄): {p0}"
    )
    assert "pmodel run make" in p0["next"] + " ".join(r.next), (
        f"다음 명령에 고친 한 줄이 없음: {p0}, {r.next}"
    )


def test_show_unknown_target_is_input_invalid_with_forms(tmp_path):
    root = smoke.make_repo(tmp_path)
    r = smoke.pmodel(root, "show", "nothing-here", "--json")
    print("show 없는 대상:", r.rc, r.codes)
    assert r.rc == 2 and r.codes[:1] == ["input_invalid"], str(r)
    text = json.dumps(r.doc["problems"], ensure_ascii=False)
    for form in ("config", "gates", "access"):
        assert form in text, (form, text)


def test_revoke_bad_target_is_input_invalid(tmp_path):
    root = smoke.make_repo(tmp_path)
    r = smoke.pmodel(
        root,
        "decide",
        "--revoke",
        "stub-a-items",
        "--reason",
        "x",
        "--choose",
        "revoke",
        "--evidence",
        "e",
        "--by",
        "t",
        "--json",
    )
    assert r.rc == 2 and r.codes[:1] == ["input_invalid"], str(r)
    assert "<도구>/<이름>/<id12>" in json.dumps(r.doc["problems"], ensure_ascii=False)


# ── ⑤ 대화형 기본값: 대괄호로 보이고 Enter 는 그 값으로 받음 ─────────────────────────


def test_tty_bracket_default_accepted_by_enter(made):
    from test_p0_d2_0145 import _decisions, tty_run

    held = open_decision(
        made, "report"
    )  # final_aux 는 함께 여는 final_heldout 열기 결정이 먼저(D2-0428)
    r = smoke.pmodel(made, "run", "pilot", "--json")
    assert r.rc == 1 and "sealed_decision_missing" in r.codes, str(r)
    items = smoke.pmodel(made, "decide", "--json").doc["result"]["items"]
    num = next(
        k for k, i in enumerate(items, 1) if i["kind"] == "sealed" and i.get("stage") == "pilot"
    )  # 화면 번호 = 목록 순서
    rc, out = tty_run(
        made, ["decide"], [f"{num}\n".encode(), b"open\n", b"\n", "근거\n".encode(), b"tester\n"]
    )
    print("TTY decide(기본값 Enter):", rc, out.strip().splitlines()[-3:])
    assert f"[{held}]" in out, (
        "앞선 번호 질문에 기본값(함께 여는 final_heldout 열기 결정 번호)이 대괄호로 보이지 않음"
    )
    assert rc == 0, out[-1500:]
    opened = [
        d for d in _decisions(made) if d["kind"] == "open_sealed" and d["refs"]["stage"] == "pilot"
    ]
    assert len(opened) == 1 and opened[0]["refs"]["preregistration"] == held, opened


# ── 3회차 ① 깨진 봉인 토큰 파일 = run_record_invalid(끝 2·그 파일, traceback 없음) ──────────


@pytest.mark.parametrize(
    "cmd", [("run", "pilot", "--open-sealed", "{rid}"), ("status", "--stage", "pilot"), ("next",)]
)
def test_broken_token_file_is_run_record_invalid(made, cmd):
    rid = open_decision(made)
    r1 = smoke.pmodel(
        made,
        "run",
        "pilot",
        "--open-sealed",
        rid,
        "--json",
        extra_env={"PMODEL_STUB_CRASH": "after_access"},
    )
    assert r1.rc == 6, str(r1)
    toks = sorted((made / "output/_registry/access/tokens").glob("*.json"))
    assert toks, "(준비) 토큰 파일이 없다"
    toks[0].write_text("{깨진 토큰", encoding="utf-8")
    n = smoke.trace_count(made)
    r = smoke.pmodel(made, *[x.format(rid=rid) for x in cmd], "--json")
    print(
        f"깨진 토큰 파일 {cmd[0]}:",
        r.rc,
        r.codes,
        [p["where"][-60:] for p in (r.doc or {}).get("problems", [])],
    )
    assert "Traceback" not in r.stdout + r.stderr, r.stderr[-800:]
    assert r.rc == 2 and "run_record_invalid" in r.codes, str(r)
    assert any(toks[0].name in p["where"] for p in r.doc["problems"]), r.doc["problems"]
    assert smoke.trace_count(made) == n


# ── 3회차 ② 낡음 판정의 「지난 완료」 = attempt_complete(끝 코드 0 만으로는 아님) ───────────────


@pytest.mark.parametrize("how", ["manifest_invalid", "status_failed"])
def test_stale_uses_completed_attempt_not_rc0(tmp_path, how):
    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json"))
    a = smoke.attempts(root, "make", "easy")[-1]
    assert (a / "rc").read_text().strip() == "0"
    if how == "manifest_invalid":
        d = smoke.only_artifact(root, "stub-a", "items-easy")
        m = smoke.manifest(d)
        m["contract_version"] = (
            0  # 읽히지만 validate_manifest 에 걸림(권리는 건드리지 않음 — 하류 해석의 권리 검사가 끼지 않게)
        )
        (d / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
    else:
        st = smoke.run_dir(root, "make", "easy") / "status.json"
        st.write_text(json.dumps({**smoke.read_json(st), "state": "failed"}), encoding="utf-8")
    smoke.set_local(root, {"stub": {"score": 0.37}})  # 지금 run_key ≠ 그 attempt 의 run_key
    run = next(x for x in _stage(root, "make")["runs"] if x["run_id"] == "easy")
    print(f"지난 attempt rc 0 이지만 완료 아님[{how}]:", run)
    assert run["state"] not in ("stale", "낡음") and "낡음" not in run["reason"], (
        f"끝 코드 0 이지만 완료가 아닌 attempt 를 「지난 완료」로 쳐 낡음이라 함: {run}"
    )
    assert run["state"] in ("ready", "실행 가능") or "실행 가능" in run["reason"], run


def test_stale_still_reported_when_previous_attempt_completed(tmp_path):
    """대조의 바탕: 지난 attempt 가 정말 완료면 같은 설정 변경이 「낡음: 설정 변경」."""
    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json"))
    smoke.set_local(root, {"stub": {"score": 0.37}})
    run = next(x for x in _stage(root, "make")["runs"] if x["run_id"] == "easy")
    assert "낡음" in run["reason"] and "설정 변경" in run["reason"], run
