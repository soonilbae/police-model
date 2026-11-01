# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 시험 안에서 늦게 import, 한글 문자열, print 는 증거
"""P0 spine 2회차 ① — 문구 파일 ↔ 코드 폐포(정적) · 도움말 (spine.md §5.11.2·§5.11.3 (a)~(e)·(g)·(i)·(l) 코드 쪽).

test-engineer(T1). 계약만 보고 썼다(구현을 보지 않음). 기대는 모두 문구 파일 `spec/cli_ko.toml` 과 코드의 닫힌 목록에서 만든다 —
표가 넓어지면 검사도 넓어진다. 화면 시나리오 쪽 (f)·(h)·(h')·(j)·(k)·(l) 출력 쪽은 `test_p0_cli_screen.py`.
음성 대조(문구 항목 지움→(a) · ARGS 인자 추가→(c) · 이름 표 키 바꿈→(d) · add_help 되살림→(i))는
`test_p0_negative_controls.py` 의 표(slow).
"""

from __future__ import annotations

import ast
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest


def _text_path() -> Path:
    """문구 파일 — import 한 pmodel_core 옆(음성 대조 사본이 PYTHONPATH 앞이면 사본의 것)."""
    import pmodel_core

    return Path(pmodel_core.__file__).resolve().parent / "spec" / "cli_ko.toml"


def _src_dir() -> Path:
    import pmodel_core

    return Path(pmodel_core.__file__).resolve().parent


@pytest.fixture(scope="module")
def text() -> dict:
    p = _text_path()
    assert p.is_file(), f"문구 파일이 없다: {p}"
    return tomllib.loads(p.read_text(encoding="utf-8"))


def _codes_of(v) -> tuple[str, ...]:
    """EXIT_CODES 값의 문제 코드 묶음 — (뜻, 다음, 코드들) 꼴이든 코드 묶음만이든(글 칸을 지우는 것은 구현 선택, §5.11.3)."""
    if (
        isinstance(v, (tuple, list))
        and v
        and all(isinstance(x, str) for x in v)
        and not any(" " in x for x in v)
    ):
        return tuple(v)
    if isinstance(v, (tuple, list)) and v and isinstance(v[-1], (tuple, list)):
        return tuple(v[-1])
    if isinstance(v, (tuple, list)) and not v:
        return ()
    raise AssertionError(f"EXIT_CODES 값의 꼴을 읽지 못함: {v!r}")


def _exit_codes() -> dict[int, tuple[str, ...]]:
    from pmodel_core import cli

    return {int(n): _codes_of(v) for n, v in cli.EXIT_CODES.items()}


def _py_files() -> list[Path]:
    return sorted(p for p in _src_dir().rglob("*.py") if "__pycache__" not in p.parts)


def _docstring_nodes(tree: ast.AST) -> set[int]:
    out = set()
    for n in ast.walk(tree):
        if (
            isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            and n.body
        ):
            b = n.body[0]
            if (
                isinstance(b, ast.Expr)
                and isinstance(b.value, ast.Constant)
                and isinstance(b.value.value, str)
            ):
                out.add(id(b.value))
    return out


def _problem_codes_in_code() -> dict[str, list[str]]:
    """코드가 `Problem("<코드>", …)` 로 내는 문제·알림 코드 → 자리들(첫 인자가 글자 그대로인 것)."""
    out: dict[str, list[str]] = {}
    for f in _py_files():
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for n in ast.walk(tree):
            if (
                isinstance(n, ast.Call)
                and (
                    getattr(n.func, "id", None) == "Problem"
                    or getattr(n.func, "attr", None) == "Problem"
                )
                and n.args
                and isinstance(n.args[0], ast.Constant)
                and isinstance(n.args[0].value, str)
            ):
                out.setdefault(n.args[0].value, []).append(f"{f.name}:{n.lineno}")
    return out


# ── (a) 문제·끝 코드 ─────────────────────────────────────────────────────────


def test_a_problem_keys_equal_exit_code_problems(text):
    codes = {c for cs in _exit_codes().values() for c in cs}
    keys = set(text.get("problem") or {})
    print("(a) 문제 코드", len(codes), "· 문구", len(keys))
    assert keys == codes, (
        f"문구에만: {sorted(keys - codes)} · 코드에만(문구 없음): {sorted(codes - keys)}"
    )


def test_a_exit_keys_equal_exit_numbers(text):
    nums = {str(n) for n in _exit_codes()}
    assert set(text.get("exit") or {}) == nums, (sorted(text.get("exit") or {}), sorted(nums))
    for n, e in text["exit"].items():
        for k in ("name", "todo", "short"):
            assert isinstance(e.get(k), str) and e[k].strip(), f"[exit.{n}].{k} 가 비었다"


def test_a_problem_entries_have_three_sentences_without_placeholders(text):
    """문제마다 what·why·todo(세 줄의 고정 문장), [problem]·[alert] 문장에는 자리표시가 없음(§5.11.3 자리표시)."""
    bad = []
    for c, e in (text.get("problem") or {}).items():
        bad += [
            f"[problem.{c}].{k} 없음"
            for k in ("what", "why", "todo")
            if not str(e.get(k) or "").strip()
        ]
        bad += [
            f"[problem.{c}].{k} 에 자리표시 {v!r}"
            for k, v in e.items()
            if isinstance(v, str) and re.search(r"\{[^}]*\}", v)
        ]
    for c, e in (text.get("alert") or {}).items():
        bad += [
            f"[alert.{c}].{k} 없음" for k in ("what", "todo") if not str(e.get(k) or "").strip()
        ]
        bad += [
            f"[alert.{c}].{k} 에 자리표시 {v!r}"
            for k, v in e.items()
            if isinstance(v, str) and re.search(r"\{[^}]*\}", v)
        ]
    assert bad == [], bad


def test_a_every_code_the_code_emits_has_text(text):
    """코드가 글자 그대로 내는 문제·알림 코드는 모두 문구가 있음(문구 없는 코드 = 화면에 끝 코드 이름만 — 런타임 대신값)."""
    emitted = _problem_codes_in_code()
    have = set(text.get("problem") or {}) | set(text.get("alert") or {})
    missing = {c: w for c, w in emitted.items() if c not in have}
    print("(a) 코드가 내는 코드", len(emitted))
    assert missing == {}, missing


# ── (b) 알림 ────────────────────────────────────────────────────────────────

ALERTS = {
    "pilot_missing",
    "extrapolation_exceeded",
    "rights_pending",
    "tool_protocol_missing",
    "stage_unreadable",
}


def test_b_alert_keys_are_exactly_the_alert_codes(text):
    keys = set(text.get("alert") or {})
    assert keys == ALERTS, f"문구에만: {sorted(keys - ALERTS)} · 빠짐: {sorted(ALERTS - keys)}"


def test_b_every_alert_code_is_used_by_code(text):
    """「쓰이지 않는 것도 금지」 — 알림 코드마다 코드가 그 코드를 냄(stage_unreadable 은 decide 목록 가두기, §5.11.4)."""
    emitted = _problem_codes_in_code()
    unused = sorted(c for c in (text.get("alert") or {}) if c not in emitted)
    assert unused == [], f"코드가 내지 않는 알림 문구: {unused}"


# ── (c) 도움말 ↔ cli.COMMANDS·ARGS ───────────────────────────────────────────


def _arg_names(spec: str) -> list[str]:
    return [t.split(":")[0].rstrip("!+?*") for t in spec.split()]


def test_c_help_commands_equal_cli_commands(text):
    from pmodel_core import cli

    h = text.get("help") or {}
    cmds = {k for k, v in h.items() if isinstance(v, dict)}
    assert cmds == set(cli.COMMANDS), (sorted(cmds), cli.COMMANDS)
    assert set(cli.ARGS) == set(cli.COMMANDS)
    for k in (
        "description",
        "usage",
        "positionals",
        "options",
        "commands",
        "help",
        "epilog_head",
        "epilog_row",
        "json",
    ):
        assert isinstance(h.get(k), str) and h[k].strip(), f"[help].{k} 가 비었다"
    for c in cli.COMMANDS:
        for k in ("summary", "description"):
            assert str((h[c] or {}).get(k) or "").strip(), f"[help.{c}].{k} 가 비었다"


@pytest.mark.parametrize("cmd", ["run", "tool", "next", "status", "decide", "show", "index"])
def test_c_help_args_equal_cli_args(text, cmd):
    from pmodel_core import cli

    spec = cli.ARGS[cmd]
    want = _arg_names(spec)
    args = ((text.get("help") or {}).get(cmd) or {}).get("args") or {}
    assert set(args) == set(want), (
        f"{cmd}: 문구에만 {sorted(set(args) - set(want))} · 도움말 없음 {sorted(set(want) - set(args))}"
    )
    for t in spec.split():
        n, a = t.split(":")[0].rstrip("!+?*"), args[t.split(":")[0].rstrip("!+?*")]
        assert str(a.get("text") or "").strip(), f"{cmd} {n}: text 없음"
        if t.endswith("!"):
            assert "metavar" not in a, f"{cmd} {n}: 켜기 선택지에 metavar"
        else:
            assert str(a.get("metavar") or "").strip(), f"{cmd} {n}: metavar 없음"


# ── (d) 이름 표 = 코드의 닫힌 목록 ───────────────────────────────────────────


def _func_literals(path: Path, *, skip: tuple[str, ...]) -> set[str]:
    """runner 의 run 결과 dict 에서 "state" 로 들어가는 글자(조건식 양쪽 포함) — stage_status(단계 상태) 등 skip 함수는 뺌."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out: set[str] = set()

    def lits(v: ast.AST) -> set[str]:
        if isinstance(v, ast.Constant) and isinstance(v.value, str):
            return {v.value}
        if isinstance(v, ast.IfExp):
            return lits(v.body) | lits(v.orelse)
        return set()

    for fn in [
        n
        for n in ast.walk(tree)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name not in skip
    ]:
        for n in ast.walk(fn):
            if isinstance(n, ast.Dict):
                for k, v in zip(n.keys, n.values, strict=True):
                    if isinstance(k, ast.Constant) and k.value == "state":
                        out |= lits(v)
            elif isinstance(n, ast.Call) and getattr(n.func, "attr", None) == "update":
                out |= {x for kw in n.keywords if kw.arg == "state" for x in lits(kw.value)}
            elif isinstance(n, ast.Assign) and any(
                isinstance(t, ast.Subscript)
                and isinstance(t.slice, ast.Constant)
                and t.slice.value == "state"
                for t in n.targets
            ):
                out |= lits(n.value)
    return out


RUN_STATES = {
    "completed",
    "reused",
    "failed",
    "precheck_ok",
    "precheck_failed",
    "cancelled",
    "skipped",
    "already_done",  # spine.md §5.20 ② — 「끝남」 run 을 다시 띄우지 않고 셈(§5.11.3 (d) 목록 문안은 아직 이 값을 적지 않음 — 계약 담당 몫)
}


def _decide_items() -> tuple[set[str], set[str]]:
    """runner 의 DecideItem(id, kind, stage, target, reason, choices, …) — 종류와 선택(글자 그대로 쓴 것)."""
    tree = ast.parse((_src_dir() / "runner.py").read_text(encoding="utf-8"))
    kinds, choices = set(), set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "DecideItem":
            if len(n.args) > 1 and isinstance(n.args[1], ast.Constant):
                kinds.add(n.args[1].value)
            for kw in n.keywords:
                if kw.arg == "kind" and isinstance(kw.value, ast.Constant):
                    kinds.add(kw.value.value)
            ch = (
                n.args[5]
                if len(n.args) > 5
                else next((kw.value for kw in n.keywords if kw.arg == "choices"), None)
            )
            if isinstance(ch, (ast.Tuple, ast.List)):
                choices |= {e.value for e in ch.elts if isinstance(e, ast.Constant)}
    return kinds, choices


def _executor_kinds() -> set[str]:
    tree = ast.parse((_src_dir() / "executor.py").read_text(encoding="utf-8"))
    out = set()
    for c in [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]:
        for s in c.body:
            if (
                isinstance(s, (ast.Assign, ast.AnnAssign))
                and isinstance(s.value, ast.Constant)
                and isinstance(s.value.value, str)
                and any(
                    getattr(t, "id", None) == "kind"
                    for t in (s.targets if isinstance(s, ast.Assign) else [s.target])
                )
                and s.value.value
            ):
                out.add(s.value.value)
    return out


def _closed_lists() -> dict[str, set[str]]:
    from pmodel_core import access, config, decisions, executor, gates, manifest, registry, runner

    kinds, choices = _decide_items()
    run_states = _func_literals(
        _src_dir() / "runner.py", skip=("stage_status", "_risked", "pending_decisions")
    )
    return {
        "stage_state": set(runner.STATES),
        "run_state": RUN_STATES | run_states,
        "executor_state": set(executor.STATES),
        "outcome": {gates.PASS, gates.FAIL, gates.INDETERMINATE},
        "decide_kind": kinds,
        "choice": choices,
        "decision_kind": set(decisions.KINDS),
        "tier": set(access.TIERS),
        "alias": {*registry.ALIASES, "v"},
        "rights_level": set(manifest.RIGHT_LEVELS),
        "rights_action": set(manifest.RIGHT_ACTIONS),
        "gate_status": set(gates.STATUSES),
        "path": set(config.PATH_KEYS),
        "executor": _executor_kinds(),
    }


def test_d_closed_lists_are_what_the_contract_names():
    """코드 쪽 목록 자체가 계약이 적은 것과 맞나(시험 도우미가 빈 집합을 만들어 (d) 가 거저 통과하지 않게)."""
    cl = _closed_lists()
    print("(d) 닫힌 목록:", {k: sorted(v) for k, v in cl.items()})
    # 되돌림 1회차(§5.11.3 (d)·§5.11.6 ⑦, D2-0155): 철회는 항목이 아니라 직접 결정 — 종류 5·선택 8(옛 기대: 종류 6·선택 ⊇ 8 + revoke)
    assert cl["decide_kind"] == {"approve", "revoked", "sealed", "frozen", "replay"}, cl[
        "decide_kind"
    ]
    assert cl["choice"] == {
        "approve",
        "reject",
        "accept_risk",
        "keep_blocked",
        "open",
        "accept_change",
        "apply",
        "ignore",
    }, cl["choice"]
    assert cl["executor"] == {"local", "ssh"}, cl["executor"]
    assert cl["run_state"] == RUN_STATES, (
        f"run 결과 state 가 계약 목록(§5.11.3 (d))과 다름: {sorted(cl['run_state'] ^ RUN_STATES)}"
    )
    assert all(cl.values()), [k for k, v in cl.items() if not v]


@pytest.mark.parametrize(
    "table",
    [
        "stage_state",
        "run_state",
        "executor_state",
        "outcome",
        "decide_kind",
        "choice",
        "decision_kind",
        "tier",
        "alias",
        "rights_level",
        "rights_action",
        "gate_status",
        "path",
        "executor",
    ],
)
def test_d_name_table_keys_equal_code_closed_list(text, table):
    keys = set(((text.get("name") or {}).get(table)) or {})
    want = _closed_lists()[table]
    if table in (
        "decide_kind",
        "choice",
    ):  # 철회는 항목·선택이 아님(§5.11.6 ⑦) — 이름 표에 되살리면 실패
        assert "revoke" not in keys, f"[name.{table}] 에 revoke(철회는 decide --revoke 직접 결정)"
    if table == "decision_kind":  # 장부의 결정 종류에는 남음
        assert "revoke" in keys
    assert keys == want, (
        f"[name.{table}] 에만: {sorted(keys - want)} · 코드에만: {sorted(want - keys)}"
    )
    for k, v in (text["name"][table]).items():
        assert isinstance(v, str) and v.strip(), f"[name.{table}].{k} 가 비었다"


def test_d_state_ko_equals_name_table(text):
    """`--json` 의 state_ko 불변 — runner.STATE_KO 의 값 = [name.stage_state](§5.11.3 한 곳)."""
    from pmodel_core import runner

    assert dict(runner.STATE_KO) == dict(text["name"]["stage_state"])
    assert dict(runner.STATE_KO) == {
        "running": "실행 중",
        "failed": "실패",
        "blocked": "막힘",
        "decision": "결정 대기",
        "awaiting_approval": "사람 승인 대기",  # §5.11.6 ① 10 (spine 정리 회차)
        "stale": "낡음",
        "ready": "실행 가능",
        "done": "끝남",
        "off": "꺼짐",
    }  # 회차 전 값 + 새 값 하나(--json 값 목록 §5.11.6 ① 10)


# ── (e) 막힘 짧은 이유 ───────────────────────────────────────────────────────


def test_e_blocked_reason_keys_are_problem_codes(text):
    codes = {c for cs in _exit_codes().values() for c in cs}
    br = text.get("blocked_reason") or {}
    assert br, "[blocked_reason] 이 비었다"
    assert set(br) <= codes, sorted(set(br) - codes)
    assert br.get("rights_purpose_blocked") == "권리"  # §5.11.4 — 「막힘(권리)」


# ── (g) 분야 중립 ────────────────────────────────────────────────────────────


def test_g_text_file_domain_vocab_zero():
    from pmodel_testing import static

    p = _text_path()
    hits = [
        f"{n}: {t!r}"
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        for t in static.domain_terms(line)
    ]
    assert hits == [], hits
    assert (
        p.parent.parent == _src_dir() and p.suffix in static.TEXT_SUFFIXES
    )  # spine 소스 전체 검사에도 듦


def test_g_text_file_schema_and_single_place(text):
    assert text.get("schema") == "pmodel.cli-text/1"


# ── (l) 코드 쪽 — 「같은 명령」 정규화 ───────────────────────────────────────

SAME = ("같은 명령", "옵션 없이 같은 명령")


def test_l_same_command_literals_are_normalized():
    """코드의 글자 가운데 「같은 명령」을 품은 것은 정확히 「같은 명령」 또는 「옵션 없이 같은 명령」(§5.11.1 ⑥ — docstring·주석 제외).

    f-string 안의 조각도 본다(예: 회복 문구 끝의 「— 같은 명령(이어서 함)」).
    """
    bad = []
    for f in _py_files():
        tree = ast.parse(f.read_text(encoding="utf-8"))
        docs = _docstring_nodes(tree)
        inside_f = {id(v) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) for v in n.values}
        for n in ast.walk(tree):
            if isinstance(n, ast.JoinedStr):
                parts = [
                    v.value
                    for v in n.values
                    if isinstance(v, ast.Constant) and isinstance(v.value, str)
                ]
                if any("같은 명령" in p for p in parts):
                    bad.append(f"{f.name}:{n.lineno}: f-string {''.join(parts)!r}")
            elif (
                isinstance(n, ast.Constant)
                and isinstance(n.value, str)
                and "같은 명령" in n.value
                and id(n) not in docs
                and id(n) not in inside_f
                and n.value not in SAME
            ):
                bad.append(f"{f.name}:{n.lineno}: {n.value!r}")
    print("(l) 정규화 안 된 「같은 명령」:", len(bad))
    assert bad == [], "\n".join(bad)


# ── (i) --help ───────────────────────────────────────────────────────────────

ENGLISH = (
    "usage:",
    "options:",
    "positional arguments",
    "optional arguments",
    "show this help",
    "error:",
)


def _help(tmp_path: Path, *args: str) -> subprocess.CompletedProcess:
    import os

    env = {**{k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}, "COLUMNS": "160"}
    return subprocess.run(
        [sys.executable, "-m", "pmodel_core.cli", *args, "--help"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def _flat(s: str) -> str:
    return " ".join(s.split())


def _epilog_rows(text: dict) -> list[str]:
    h = text["help"]
    return [
        _flat(
            h["epilog_row"].format(
                code=n, name=text["exit"][str(n)]["name"], todo=text["exit"][str(n)]["todo"]
            )
        )
        for n in sorted(int(k) for k in text["exit"])
    ]


def test_i_top_help_korean(tmp_path, text):
    r = _help(tmp_path)
    out = r.stdout + r.stderr
    print("(i) pmodel --help:", r.returncode, out.splitlines()[:3])
    assert r.returncode == 0, out
    low = out.lower()
    assert not [e for e in ENGLISH if e in low], [e for e in ENGLISH if e in low]
    flat = _flat(out)
    h = text["help"]
    assert _flat(h["description"]) in flat
    from pmodel_core import cli

    for c in cli.COMMANDS:
        assert _flat(h[c]["summary"]) in flat, f"하위 명령 {c} 의 요약이 없다"
    assert [x for x in (_flat(h["epilog_head"]),) if x in flat]
    missing = [row for row in _epilog_rows(text) if row not in flat]
    assert missing == [], f"끝 코드 표 행이 없다: {missing}"
    order = [out.find(f"  {c}") for c in cli.COMMANDS]
    assert all(i >= 0 for i in order) and order == sorted(order), (
        f"하위 명령 순서가 cli.COMMANDS 와 다름: {order}"
    )


@pytest.mark.parametrize("cmd", ["run", "tool", "next", "status", "decide", "show", "index"])
def test_i_subcommand_help_korean(tmp_path, text, cmd):
    from pmodel_core import cli

    r = _help(tmp_path, cmd)
    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    low = out.lower()
    assert not [e for e in ENGLISH if e in low], (cmd, [e for e in ENGLISH if e in low], out[:600])
    flat, h = _flat(out), text["help"]
    assert _flat(h[cmd]["description"]) in flat, f"{cmd}: description 없음"
    assert _flat(h["json"]) in flat, f"{cmd}: --json 문구 없음"
    assert _flat(h["help"]) in flat, f"{cmd}: -h 문구 없음"
    for name in _arg_names(cli.ARGS[cmd]):
        a = h[cmd]["args"][name]
        assert _flat(a["text"]) in flat, f"{cmd} {name}: 인자 문구가 도움말에 없다"
        if "metavar" in a:
            assert a["metavar"] in out, f"{cmd} {name}: metavar {a['metavar']!r} 없음"
    missing = [row for row in _epilog_rows(text) if row not in flat]
    assert missing == [], f"{cmd}: 끝 코드 표 행이 없다: {missing}"
    assert "Traceback" not in out


# ── (p) 문구 갈래 폐포(되돌림 2회차, spine.md §5.11.6 ⑨, D2-0159) ──────────────

VARIANT_KEYS = {"what", "why", "todo", "at"}


def _text_variants(text: dict) -> dict[tuple[str, str], dict]:
    """문구 파일의 갈래 표 — [problem.<코드>.<갈래>]·[alert.<코드>.<갈래>] → {(코드, 갈래): 표}."""
    return {
        (c, k): v
        for sec in ("problem", "alert")
        for c, e in (text.get(sec) or {}).items()
        for k, v in e.items()
        if isinstance(v, dict)
    }


def _code_variants() -> tuple[set[str], set[tuple[str, str]], list[str]]:
    """코드가 붙이는 갈래: `Problem(code, msg, where, next, "<갈래>")`·`…(variant="<갈래>")` 리터럴 → (이름들, (코드, 갈래) 짝들, 자리)."""
    names, pairs, where = set(), set(), []
    for f in _py_files():
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if not isinstance(n, ast.Call):
                continue
            v = next(
                (
                    k.value.value
                    for k in n.keywords
                    if k.arg == "variant" and isinstance(k.value, ast.Constant)
                ),
                None,
            )
            is_problem = (
                getattr(n.func, "id", None) == "Problem"
                or getattr(n.func, "attr", None) == "Problem"
            )
            if v is None and is_problem and len(n.args) > 4 and isinstance(n.args[4], ast.Constant):
                v = n.args[4].value
            if not v:
                continue
            names.add(v)
            where.append(f"{f.name}:{n.lineno}={v}")
            if is_problem and n.args and isinstance(n.args[0], ast.Constant):
                pairs.add((n.args[0].value, v))
    return names, pairs, where


def test_p_variant_tables_well_formed(text):
    tv = _text_variants(text)
    print("(p) 문구 갈래:", sorted(tv))
    bad = [
        f"{c}.{k}: 모르는 칸 {sorted(set(v) - VARIANT_KEYS)}"
        for (c, k), v in tv.items()
        if set(v) - VARIANT_KEYS or not v
    ]
    bad += [
        f"{c}.{k}.{f} 에 자리표시"
        for (c, k), v in tv.items()
        for f, x in v.items()
        if re.search(r"\{[^}]*\}", str(x))
    ]
    assert bad == [], bad


def test_p_code_variants_equal_text_variants(text):
    """코드가 붙이는 갈래 이름 ⊆ 문구 갈래 표, 그리고 반대(쓰이지 않는 갈래 금지). 코드를 알 수 있는 자리는 (코드, 갈래) 짝까지."""
    names, pairs, where = _code_variants()
    tv = set(_text_variants(text))
    print("(p) 코드 갈래:", where)
    assert names, "코드가 붙이는 갈래가 하나도 없다(시험 도우미가 찾지 못함)"
    assert names == {k for _, k in tv}, (
        f"코드에만: {sorted(names - {k for _, k in tv})} · 문구에만: {sorted({k for _, k in tv} - names)}"
    )
    assert pairs <= tv, f"문구 표 없는 (코드, 갈래): {sorted(pairs - tv)}"


def test_p_variant_not_in_problem_dict():
    """`--json` 의 problems[] 키에 variant 가 없음(as_dict 불변 — 화면 시나리오 쪽은 test_j_json_top_and_problem_shape)."""
    from pmodel_core.errors import Problem

    p = (
        Problem("decision_invalid", "m", "w", "n", "ref")
        if "variant" in Problem.__dataclass_fields__
        else Problem("decision_invalid", "m")
    )
    assert set(p.as_dict()) == {"code", "message", "where", "next"}, p.as_dict()
