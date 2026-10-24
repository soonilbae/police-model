# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 늦은 import, 한글 문자열, print 는 증거
"""P0 spine 2회차 되돌림 1회차 — spine.md §5.11.3 (m)·(o)·§5.11.6 ②③④⑤⑦⑧ (D2-0155~0157). test-engineer(T1), 계약만 보고 씀.

- (m) 결정 자리 글 그대로 → input_invalid·장부 줄 0
- (o) 철회 한 걸음: 한 번에 결정 revoke + 철회 사건, 목록에 철회 항목 없음; 근거 없음 → input_invalid·장부 줄 0;
  `--choose revoke` 는 무시, 다른 값은 거부
- decide 입력 실수: 받지 않는 선택 → input_invalid + 가까운 선택 · 없는 항목 → 다음 명령 `pmodel decide`
  (명령 줄의 결정 번호 문제는 decision_invalid 그대로 — 기존 시험 test_runner_impl:123·test_p0_d2_0145:150·test_p0_d2_0146:256)
- pmodel.toml 없음 → settings_missing(2) · PMODEL_CONFIG 가 없는 파일 → config_invalid
- `show <도구>/<이름>@<별칭>` 의 판이 아직 없음 → ref_unresolved(7)
- status: 레시피 출력 역할이 status.json 에 빠진 완료 → 「실패」, 승인 항목 없음(§5.11.6 ⑧)
화면 쪽 (h) 보충·(n) 은 `test_p0_cli_screen.py`. 음성 대조는 `test_p0_negative_controls.py`(slow).
"""

from __future__ import annotations

import json
import re
import stat
import tomllib
from pathlib import Path

import pytest
from pmodel_testing import cli_scenarios as S
from pmodel_testing import smoke

# slow = tiny 저장소 종단(CLI 로 단계 실행) — 기본 실행에서 빠지고 전체 명령·CI 전체 잡에서 돈다
pytestmark = [pytest.mark.disable_socket, pytest.mark.slow]


def jrun(root: Path, *args: str, **kw) -> smoke.Result:
    r = smoke.pmodel(root, *args, "--json", **kw)
    assert r.doc is not None and r.doc.get("schema") == "pmodel.cli/1", str(r)
    assert r.doc["exit_code"] == r.rc, str(r)
    return r


def text() -> dict:
    import pmodel_core

    return tomllib.loads(
        (Path(pmodel_core.__file__).resolve().parent / "spec/cli_ko.toml").read_text(
            encoding="utf-8"
        )
    )


def slot(name: str) -> str:
    """결정 명령 줄의 자리 글(따옴표 뺀 것 — 셸이 받은 값)."""
    return text()["screen"][name].strip('"')


def ledger_lines(root: Path) -> int:
    p = smoke.recipe_dir(root) / "ledger" / "decisions.jsonl"
    return (
        len([x for x in p.read_text(encoding="utf-8").splitlines() if x.strip()])
        if p.is_file()
        else 0
    )


def revoke_events(root: Path) -> list[dict]:
    return [e for e in smoke.ledger(root, "promotions") if e.get("event") == "revoke"]


def id12(cid: str) -> str:
    return cid.split(":")[-1][:12]


@pytest.fixture
def evaluated(tmp_path) -> Path:
    root = smoke.make_repo(tmp_path)
    assert jrun(root, "run", "make").rc == 0
    assert jrun(root, "run", "evaluate").rc == 0
    return root


def _approve(root: Path) -> dict:
    items = jrun(root, "decide").doc["result"]["items"]
    return next(i for i in items if i["kind"] == "approve" and i.get("stage") == "evaluate")


# ── (m) 결정 자리 글 그대로 → 거부 ──────────────────────────────────────────


def test_m_decide_line_shows_slots(evaluated):
    it = _approve(evaluated)
    r = jrun(evaluated, "decide")
    line = next(x for x in r.next if it["id"] in x)
    t = text()["screen"]
    print("(m) 결정 줄:", line)
    assert t["evidence_slot"] in line and t["by_slot"] in line, line
    assert "<" not in line and ">" not in line, f"셸이 파일로 받는 꺾쇠가 남음: {line}"


@pytest.mark.parametrize("which", ["evidence", "by", "both"])
def test_m_unfilled_slot_is_refused_no_ledger_line(evaluated, which):
    it = _approve(evaluated)
    n, ev = ledger_lines(evaluated), "시험 근거"
    args = [
        "--evidence",
        slot("evidence_slot") if which in ("evidence", "both") else ev,
        "--by",
        slot("by_slot") if which in ("by", "both") else "tester",
    ]
    r = jrun(evaluated, "decide", it["id"], "--choose", "approve", *args)
    print(f"(m) 자리 그대로[{which}]:", r.rc, r.codes)
    assert r.rc == 2 and r.codes[:1] == ["input_invalid"], str(r)
    assert ledger_lines(evaluated) == n, "자리 글 그대로인 결정이 장부에 남음"
    assert [e for e in smoke.ledger(evaluated, "promotions") if e.get("alias") == "approved"] == []


def test_m_unfilled_reason_slot_on_revoke_is_refused(evaluated):
    d = smoke.only_artifact(evaluated, "stub-a", "items-easy")
    n = ledger_lines(evaluated)
    r = jrun(
        evaluated,
        "decide",
        "--revoke",
        "/".join(d.parts[-3:]),
        "--reason",
        slot("reason_slot"),
        "--evidence",
        "e",
        "--by",
        "t",
    )
    assert r.rc == 2 and r.codes[:1] == ["input_invalid"], str(r)
    assert ledger_lines(evaluated) == n and revoke_events(evaluated) == []


# ── (o) 철회 한 걸음 ─────────────────────────────────────────────────────────


def test_o_revoke_is_one_step(evaluated):
    d = smoke.only_artifact(evaluated, "stub-a", "items-easy")
    cid = smoke.manifest(d)["content_id"]
    n = ledger_lines(evaluated)
    r = jrun(
        evaluated,
        "decide",
        "--revoke",
        f"stub-a/items-easy/{id12(cid)}",
        "--reason",
        "시험 철회",
        "--evidence",
        "시험 근거",
        "--by",
        "tester",
    )
    print("(o) 철회:", r.rc, (r.doc.get("result") or {}).get("decision", {}).get("kind"), r.next)
    assert r.rc == 0, str(r)
    assert (r.doc["result"].get("decision") or {}).get("kind") == "revoke", r.doc["result"]
    assert ledger_lines(evaluated) == n + 1
    assert [e for e in revoke_events(evaluated) if e.get("content_id") == cid], "철회 사건이 없다"
    kinds = {i["kind"] for i in jrun(evaluated, "decide").doc["result"]["items"]}
    assert "revoke" not in kinds, kinds


def test_o_revoke_screen_says_irreversible(evaluated):
    d = smoke.only_artifact(evaluated, "stub-a", "items-easy")
    p = S.call(
        evaluated,
        [
            "decide",
            "--revoke",
            "/".join(d.parts[-3:]),
            "--reason",
            "시험 철회",
            "--evidence",
            "e",
            "--by",
            "t",
        ],
    )
    head = text()["screen"]["decide"]["revoked"].split("{", 1)[0]
    assert p[0] == 0 and head in p[1], p[1]


@pytest.mark.parametrize("drop", ["--evidence", "--by", "--reason"])
def test_o_revoke_without_evidence_is_input_invalid(evaluated, drop):
    d = smoke.only_artifact(evaluated, "stub-a", "items-easy")
    full = {"--reason": "시험 철회", "--evidence": "시험 근거", "--by": "tester"}
    args = [x for k, v in full.items() if k != drop for x in (k, v)]
    n = ledger_lines(evaluated)
    r = jrun(evaluated, "decide", "--revoke", "/".join(d.parts[-3:]), *args)
    print(f"(o) {drop} 없음:", r.rc, r.codes, r.next)
    assert r.rc == 2 and r.codes[:1] == ["input_invalid"], str(r)
    assert ledger_lines(evaluated) == n and revoke_events(evaluated) == []
    t = text()["screen"]
    want = {"--evidence": t["evidence_slot"], "--by": t["by_slot"], "--reason": t["reason_slot"]}[
        drop
    ]
    assert any(x.startswith("pmodel decide --revoke") and f"{drop} {want}" in x for x in r.next), (
        f"빠진 옵션을 자리로 채운 한 줄이 없다: {r.next}"
    )


def test_o_choose_revoke_ignored_other_choice_refused(evaluated):
    d = smoke.only_artifact(evaluated, "stub-a", "items-easy")
    tgt = "/".join(d.parts[-3:])
    n = ledger_lines(evaluated)
    bad = jrun(
        evaluated,
        "decide",
        "--revoke",
        tgt,
        "--reason",
        "r",
        "--choose",
        "approve",
        "--evidence",
        "e",
        "--by",
        "t",
    )
    assert bad.rc == 2 and bad.codes[:1] == ["input_invalid"] and ledger_lines(evaluated) == n, str(
        bad
    )
    ok = jrun(
        evaluated,
        "decide",
        "--revoke",
        tgt,
        "--reason",
        "r",
        "--choose",
        "revoke",
        "--evidence",
        "e",
        "--by",
        "t",
    )
    assert ok.rc == 0 and ledger_lines(evaluated) == n + 1, str(ok)


def test_o_two_part_revoke_target_points_to_versions(evaluated):
    r = jrun(
        evaluated,
        "decide",
        "--revoke",
        "stub-a/items-easy",
        "--reason",
        "r",
        "--evidence",
        "e",
        "--by",
        "t",
    )
    assert r.rc == 2 and r.codes[:1] == ["input_invalid"], str(r)
    assert "pmodel show stub-a/items-easy" in r.next, r.next


# ── decide 입력 실수(D2-0157) ────────────────────────────────────────────────


def test_decide_unknown_choice_is_input_invalid_with_near(evaluated):
    it = _approve(evaluated)
    n = ledger_lines(evaluated)
    r = jrun(evaluated, "decide", it["id"], "--choose", "aprove", "--evidence", "e", "--by", "t")
    print("받지 않는 선택:", r.rc, r.codes, r.next)
    assert r.rc == 2 and r.codes[:1] == ["input_invalid"], str(r)
    assert any("--choose approve" in x for x in r.next), r.next
    assert ledger_lines(evaluated) == n
    assert "decisions.jsonl" not in json.dumps(r.doc["problems"], ensure_ascii=False)


def test_decide_unknown_item_points_to_list(evaluated):
    r = jrun(
        evaluated,
        "decide",
        "approve-00000000",
        "--choose",
        "approve",
        "--evidence",
        "e",
        "--by",
        "t",
    )
    assert r.rc == 2 and r.codes[:1] == ["input_invalid"], str(r)
    assert "pmodel decide" in r.next, r.next
    assert "decisions.jsonl" not in json.dumps(r.doc["problems"], ensure_ascii=False)


def test_decision_number_problem_stays_decision_invalid_where_command_line(tmp_path):
    root = smoke.make_repo(tmp_path)
    assert jrun(root, "run", "make").rc == 0
    r = jrun(root, "run", "evaluate", "--accept-risk", "R-00000000")
    print("결정 번호 틀림:", r.rc, r.codes, [p["where"] for p in r.doc["problems"]], r.next)
    assert r.codes[:1] == ["decision_invalid"], str(r)
    w = r.doc["problems"][0]["where"]
    assert "decisions.jsonl" not in w and "ledger" not in w, (
        f"결정 번호 문제의 고칠 곳이 결정 장부: {w}"
    )
    assert "pmodel decide" in r.next, r.next


# ── pmodel.toml 없음(§5.11.6 ②) ─────────────────────────────────────────────


def test_settings_missing_and_pmodel_config_branch(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    r = smoke.pmodel(empty, "status", "--json")
    assert r.doc is not None and r.rc == 2 and r.codes[:1] == ["settings_missing"], str(r)
    assert r.doc["problems"][0]["message"].startswith("경로를 정할 수 없다"), r.doc["problems"]
    c = smoke.pmodel(
        empty, "status", "--json", extra_env={"PMODEL_CONFIG": str(tmp_path / "nope.toml")}
    )
    print("PMODEL_CONFIG 없는 파일:", c.rc, c.codes)
    assert c.doc is not None and c.rc == 2 and c.codes[:1] == ["config_invalid"], str(c)
    assert "PMODEL_CONFIG" in c.doc["problems"][0]["message"], c.doc["problems"]


def test_settings_missing_is_in_exit_code_2():
    from test_p0_cli_text import _exit_codes

    assert "settings_missing" in _exit_codes()[2]


# ── show @별칭 판 없음 → 7(§5.11.6 ① 6) ──────────────────────────────────────


def test_show_alias_without_version_is_ref_unresolved_7(tmp_path):
    root = smoke.make_repo(tmp_path)
    assert jrun(root, "run", "make").rc == 0
    r = jrun(root, "show", "stub-a/items-easy@approved")
    print("show @approved 판 없음:", r.rc, r.codes, r.next)
    assert r.rc == 7 and r.codes[:1] == ["ref_unresolved"], str(r)
    assert r.next and all(x.startswith("pmodel decide") for x in r.next[:1]), r.next
    assert jrun(root, "show", "stub-a/items-easy@gate_passed").rc == 0


# ── 출력 역할 빠진 완료 = 실패(§5.11.6 ⑧) ────────────────────────────────────


@pytest.mark.parametrize("how", ["dropped", "other_name"])
def test_completed_without_output_role_is_failed(evaluated, how):
    """역할이 빠짐(산출 경로 0) · 다른 이름으로 냄(산출 경로는 유효 — attempt_complete 는 통과, 레시피 역할은 없음: 감사 A4 의 꼴)."""
    sf = smoke.run_dir(evaluated, "evaluate", "easy") / "status.json"
    doc = smoke.read_json(sf)
    assert doc.get("state") == "completed" and "results" in doc, doc
    v = doc.pop("results")
    if how == "other_name":
        doc["results_other"] = v
    sf.chmod(sf.stat().st_mode | stat.S_IWUSR)
    sf.write_text(json.dumps(doc), encoding="utf-8")
    st = {s["stage"]: s for s in jrun(evaluated, "status").doc["result"]["stages"]}["evaluate"]
    print("역할 빠진 완료:", st["state"], st["runs"])
    assert st["state"] == "failed", st
    easy = next(r for r in st["runs"] if r["run_id"] == "easy")
    assert easy["state"] == "failed" and "results" in easy["reason"], easy
    items = [
        i
        for i in jrun(evaluated, "decide").doc["result"]["items"]
        if i["kind"] == "approve" and i.get("stage") == "evaluate"
    ]
    assert items == [], items


# ── 되돌림 2회차(§5.11.6 ⑨, D2-0159) ──────────────────────────────────────────


def test_tty_confirm_screen_uses_plain_pilot_missing(tmp_path):
    """실행 직전 화면(대화형 확인 질문 앞)은 갈래 없는 pilot_missing 문구 — 「이 계획대로 실행하면」 시제가 아님."""
    from test_p0_d2_0145 import tty_run

    root = smoke.make_repo(tmp_path)
    a = text()["alert"]["pilot_missing"]
    rc, out = tty_run(root, ["next"], [b"\n"])
    print("TTY next 확인 화면:", rc, out.strip().splitlines()[-3:])
    assert rc == 5, out[-1200:]
    assert a["what"] in out and a["plan"]["what"] not in out, out[-1500:]


def test_extrapolation_alert_names_factor_key_without_old_form(tmp_path):
    root = smoke.make_repo(tmp_path)
    assert jrun(root, "run", "make", "--run", "easy", "--sample", "files:1").rc == 0
    full = jrun(root, "run", "make", "--run", "easy", extra_env={"PMODEL_STUB_SLEEP": "3"})
    al = [
        a
        for a in [
            *full.doc["alerts"],
            *(x for r in full.doc["result"]["runs"] for x in r.get("alerts") or []),
        ]
        if isinstance(a, dict) and a.get("code") == "extrapolation_exceeded"
    ]
    print("외삽 알림:", [a["message"] for a in al])
    assert al, full.doc
    for a in al:
        m = a["message"]
        assert "compute.extrapolation_alert_factor" in m, m  # 배수 키 이름
        assert not re.search(r"배수\s*\([^)]*초\)", m), m  # 옛 꼴 「배수(…초)」 없음
        assert "외삽" not in m, m
