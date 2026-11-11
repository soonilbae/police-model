# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, T201 — 한글 문자열, print 는 음성 대조 출력 증거
"""P0 spine 수용 시험(A01~A29·D2-0145)의 음성 대조 — 저장소 안에서 CI 로 돈다(감사 L2). test-engineer(S2-T).

pmodel_core 소스를 임시 사본에 복사하고 구현 자리를 **하나씩** 일부러 깨뜨린 뒤(PYTHONPATH=<사본>/src — 시험이 띄우는 하위
프로세스 spine·stub 도 같은 사본을 씀) 그 결함을 맡은 수용 시험이 실제로 실패하는지 본다. 무변이 대조가 먼저다
(`test_unmodified_copy_passes_selected`). 깨뜨릴 문자열이 소스에서 사라지면 그 항목은 실패한다 — 구현이 바뀌었으니 대조표를
고치라는 신호(조용히 건너뛰지 않음). 고른 시험이 0 개(끝 코드 5)도 실패다. 소스 트리는 건드리지 않는다.
여러 개를 한꺼번에 빨리 돌리려면 `work/team/p0-spine/s2_negative_controls.py --jobs N`(같은 표를 읽음).
"""

from __future__ import annotations

import ast
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow  # 오래 걸림 — 기본 실행에서 빠지고 전체 명령·CI 전체 잡에서 돈다

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "packages/pmodel-core/src"
T = "packages/pmodel-testing/tests/"
U = "packages/pmodel-core/tests/test_p0_acceptance_units.py"
C = "packages/pmodel-core/tests/"


class Structural:
    """글자가 아니라 구조로 잡는 돌연변이(문구를 바꿔도 대조가 살아 있게). `__call__(소스) -> 바꾼 소스 | None`(자리를 못 찾음)."""

    def __init__(self, desc: str, fn):
        self.desc, self.fn = desc, fn

    def __call__(self, src: str) -> str | None:
        return self.fn(src)

    def __repr__(self) -> str:
        return f"<구조 돌연변이: {self.desc}>"


def _skip_in_except(exc: str, func: str) -> Structural:
    """함수 func 안의 `except <…exc>` 처리 몸 맨 앞에 `continue`(그 줄을 건너뜀 — 손상을 「없음」으로 삼킴)."""

    def fn(src: str) -> str | None:
        tree = ast.parse(src)
        hs = [
            h
            for f in ast.walk(tree)
            if isinstance(f, ast.FunctionDef) and f.name == func
            for h in ast.walk(f)
            if isinstance(h, ast.ExceptHandler)
            and h.type is not None
            and (getattr(h.type, "attr", None) == exc or getattr(h.type, "id", None) == exc)
        ]
        if len(hs) != 1:
            return None
        first, lines = hs[0].body[0], src.splitlines(keepends=True)
        indent = lines[first.lineno - 1][
            : len(lines[first.lineno - 1]) - len(lines[first.lineno - 1].lstrip())
        ]
        lines.insert(first.lineno - 1, indent + "continue\n")
        return "".join(lines)

    return Structural(f"{func} 의 except {exc} 몸 앞에 continue", fn)


def _skip_before_call_kw(func: str, callee: str, kw: str) -> Structural:
    """함수 func 안에서 `<callee>(…, <kw>=True)` 를 품은 문장 앞에 `continue`(그 기록을 남기지 않고 넘어감)."""

    def fn(src: str) -> str | None:
        tree = ast.parse(src)
        sts = [
            st
            for f in ast.walk(tree)
            if isinstance(f, ast.FunctionDef) and f.name == func
            for st in ast.walk(f)
            if isinstance(st, ast.Expr)
            and any(
                isinstance(c, ast.Call)
                and getattr(c.func, "id", None) == callee
                and any(k.arg == kw and getattr(k.value, "value", None) is True for k in c.keywords)
                for c in ast.walk(st)
            )
        ]
        if len(sts) != 1:
            return None
        lines = src.splitlines(keepends=True)
        ln = lines[sts[0].lineno - 1]
        lines.insert(sts[0].lineno - 1, ln[: len(ln) - len(ln.lstrip())] + "continue\n")
        return "".join(lines)

    return Structural(f"{func} 의 {callee}(…, {kw}=True) 앞에 continue", fn)


def _if_raise_false(func: str, raised: str) -> Structural:
    """함수 func 안의 `if <조건>: raise <raised>(…)` 하나의 조건을 False 로(그 검사를 끔)."""

    def fn(src: str) -> str | None:
        tree = ast.parse(src)
        ifs = [
            n
            for f in ast.walk(tree)
            if isinstance(f, ast.FunctionDef) and f.name == func
            for n in ast.walk(f)
            if isinstance(n, ast.If)
            and n.body
            and isinstance(n.body[0], ast.Raise)
            and isinstance(n.body[0].exc, ast.Call)
            and getattr(n.body[0].exc.func, "id", None) == raised
        ]
        if len(ifs) != 1 or ifs[0].test.lineno != ifs[0].test.end_lineno:
            return None
        t, lines = ifs[0].test, src.splitlines(keepends=True)
        b = lines[t.lineno - 1].encode("utf-8")
        lines[t.lineno - 1] = (b[: t.col_offset] + b"False" + b[t.end_col_offset :]).decode("utf-8")
        return "".join(lines)

    return Structural(f"{func} 의 `if …: raise {raised}` 조건 → False", fn)


# (이름, 파일, 원본 문자열, 깨뜨린 문자열, 시험 파일들, -k 식)
MUTATIONS = [
    (
        "A10 조부모 철회를 못 봄(직계만)",
        "registry.py",
        "        queue += [(c, depth + 1) for c in new]",
        "        queue += [(c, depth + 1) for c in new] if depth < 1 else []",
        [T + "test_p0_registry.py"],
        "a10_grandparent",
    ),
    # 되돌림 2회차: 문구 대상 → 구조(옛: 「계보를 확인하지 못함」 글자 앞에 continue)
    (
        "A10 못 찾은 조상을 「철회 없음」으로",
        "registry.py",
        None,
        _skip_before_call_kw("revoked_ancestors", "Revoked", "unverified"),
        [T + "test_p0_registry.py"],
        "a10_missing_ancestor",
    ),
    (
        "A10 accept-risk 가 경로를 안 가림",
        "registry.py",
        '    elif ar is not None and action in (ar.refs.get("actions") or ()) and ar.refs.get("stage") in (None, stage):',
        "    elif ar is not None:",
        [T + "test_p0_registry.py"],
        "a10_four or a10_accept_risk_opens_only",
    ),
    (
        "A13 미측정을 0 으로",
        "gates.py",
        "    v = measures.get(gate.measure)\n    if v is None:",
        "    v = measures.get(gate.measure, 0)\n    if v is None:",
        [T + "test_p0_contract.py"],
        "a13_indeterminate",
    ),
    (
        "A13 모르는 연산자 받음",
        "gates.py",
        '"==": operator.eq}',
        '"==": operator.eq, "=>": operator.ge}',
        [T + "test_p0_contract.py"],
        "a13_negative_unknown_operator",
    ),
    (
        "A13 기준 null 을 판정",
        "gates.py",
        '    if t is None or ("n_measure" in s and n_min is None):',
        '    if "n_measure" in s and n_min is None:',
        [T + "test_p0_contract.py"],
        "a13_indeterminate",
    ),
    (
        "A14 frozen 무시",
        "gates.py",
        '    if gate.frozen and ver != s["frozen_version"]:',
        "    if False:",
        [U],
        "a14_frozen_change",
    ),
    (
        "A14 gate_version 에 basis 를 넣음",
        "gates.py",
        '"n_measure", "enabled_by", "blocking")',
        '"n_measure", "enabled_by", "blocking", "basis")',
        [U],
        "a14_gate_version",
    ),
    (
        "A14 결정 장부 확인 안 함",
        "gates.py",
        "        if not any(d.id == fd and covers(d, g.id, fv)",
        "        if False and not any(d.id == fd and covers(d, g.id, fv)",
        [U],
        "a14_negative_missing",
    ),
    # A28 ① 「판정용 frozen 게이트 요구」는 D2-0428 로 삭제(그 음성 대조도 함께). 대신 final_aux 의 「함께 열기」 번호 대조(A11 ⑥):
    (
        "A11 ⑥ final_aux 앞선 번호 대조 안 함(issue)",
        "sealed.py",
        '    if d is not None and tier == "final_aux" and (why := aux_prereg_why(ds, pre)):',
        '    if d is not None and tier == "final_aux" and False and (why := aux_prereg_why(ds, pre)):',
        [T + "test_p0_sealed.py", C + "test_sealed_impl.py"],
        "superseded or issue_checks or opening_needs",
    ),
    (
        "A11 ⑥ final_aux 앞선 번호 대조 안 함(decide)",
        "runner.py",
        'if it.refs["tier"] == "final_aux" and (why := sealed.aux_prereg_why(ds, preregistration)):',
        "if False and (why := sealed.aux_prereg_why(ds, preregistration)):",
        [T + "test_p0_sealed.py", T + "test_p0_d2_0145.py"],
        "decide_needs or final_aux_preregistration_must or superseded",
    ),
    (
        "A11 ⑥ 대체된 final_heldout 열기 결정을 현행으로 침",
        "sealed.py",
        "if pre in dec.superseded(ds) else None)",
        "if False else None)",
        [T + "test_p0_sealed.py", C + "test_sealed_impl.py"],
        "superseded",
    ),
    (
        "A11 ⑥ final_heldout 이 아닌 열기 결정도 받음",
        "sealed.py",
        'if hit.refs.get("tier") != "final_heldout"',
        "if False",
        [T + "test_p0_sealed.py", C + "test_sealed_impl.py"],
        "issue_checks or decide_needs or opening_needs",
    ),
    (
        "A11 ⑥ final_aux 열기 항목에 final_heldout 열기 결정 번호를 안 채움",
        "runner.py",
        'pre = _heldout_openings(ds)[-1:] if plan.sealed_tier == "final_aux" else [',
        'pre = [] if plan.sealed_tier == "final_aux" else [',
        [T + "test_p0_sealed.py", T + "test_p0_d2_0146.py"],
        "prefilled or bracket_default",
    ),
    (
        "A11 ⑦ final_aux·final_heldout 의 report 단계 전용 규칙을 뺌",
        "recipe.py",
        'if st.get("kind") != "report" else "")',
        'if False else "")',
        [T + "test_p0_sealed.py", C + "test_recipe_impl.py"],
        "only_in_report or recipe_shape",
    ),
    (
        "§5.7 ⑤ 봉인 tier 입력의 sealed_stage_mismatch 안내가 레시피를 고치라고 함(recipe.py)",
        "recipe.py",
        'where, "pmodel decide", "sealed"))',
        'where, "pmodel decide"))',
        [T + "test_p0_sealed.py"],
        "guidance",
    ),
    (
        "§5.7 ⑤ 봉인 tier 입력의 sealed_stage_mismatch 안내가 레시피를 고치라고 함(sealed.py)",
        "sealed.py",
        '"recipe.yaml 의 opens_sealed·입력", "pmodel decide", "sealed"))',
        '"recipe.yaml 의 opens_sealed·입력", "pmodel decide"))',
        [C + "test_sealed_impl.py"],
        "refusals",
    ),
    (
        "A28 ② 재발급 조건에서 「완료 attempt 없음」 뺌",
        "sealed.py",
        "executor.attempt_complete(output_dir, a, include_retired=True)",
        "False",
        [T + "test_p0_sealed.py"],
        "a28_finished",
    ),  # a28_finished 둘(소비한 것·소비 안 한 것)
    (
        "A28 ⑤ .used 파일 확인 뺌(사건만 봄)",
        "sealed.py",
        'if any(u for _, g, u in toks if mine(g) and g.get("run_key") == run_key) or any(',
        "if any(",
        [T + "test_p0_sealed.py"],
        "a28_used_file",
    ),
    # runner·issue 가 같은 판정(sealed.spent)을 쓰므로 한 자리(D2-0146) — 쌍 돌연변이 장치(`a.py+b.py`)는 그대로 둠
    (
        "A11 다른 run_key 로 다시 엶",
        "sealed.py",
        "    if keys - {run_key}:",
        "    if False:",
        [T + "test_p0_sealed.py"],
        "a11_second_open or a11_other_run_key",
    ),
    (
        "A11 토큰 한 번 소비(O_EXCL) 안 함",
        "access.py",
        "os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)",
        "os.O_WRONLY | os.O_CREAT, 0o600)",
        [T + "test_p0_sealed.py", U],
        "a11_open_once or a11_access_verify_consumes",
    ),
    (
        "A11 토큰 없이도 통과",
        "access.py",
        "    if not token or not _TOKEN.match(token):",
        "    if False:",
        [T + "test_p0_sealed.py", U],
        "a11_direct_call or a11_access_verify_consumes",
    ),
    (
        "A16 승격 전 표본 검사 건너뜀",
        "registry.py",
        "    msgs = config.promotion_problems(d)",
        "    msgs = []",
        [T + "test_p0_smoke.py"],
        "a16_sample_run",
    ),
    (
        "A16 해석 때 표본 검사 건너뜀",
        "resolver.py",
        "    if (why := mf.sample_input_problem(m, d, consumer_is_sample=consumer_is_sample)) is not None:",
        "    if False:",
        [T + "test_p0_smoke.py"],
        "a16_sample_run",
    ),
    (
        "A15 pending_tool 게이트를 셈",
        "gates.py",
        '    return [g for g in gates if g.status == "active" and g.stage == stage',
        "    return [g for g in gates if g.stage == stage",
        [T + "test_p0_registry.py"],
        "a15_pending",
    ),
    (
        "A17 meta 에 만든 시각",
        "index.py",
        '    rows["meta"].append(("index_rules_version", str(INDEX_RULES_VERSION)))',
        '    rows["meta"].append(("index_rules_version", str(INDEX_RULES_VERSION)))\n    rows["meta"].append(("built", __import__("time").strftime("%H:%M:%S") + str(__import__("time").time_ns())))',
        [T + "test_p0_registry.py"],
        "a17",
    ),
    (
        "A18 권리 상승 검사 없음",
        "rights.py",
        "    if not carrying_parents:\n        return []",
        "    if True:\n        return []",
        [T + "test_p0_registry.py"],
        "a18_rights_escalation",
    ),
    (
        "A18 제어 parent 까지 meet(통합)",
        "registry.py",
        'if carries_rights is None or carries_rights.get(p["role"], True)]',
        "if True]",
        [T + "test_p0_registry.py"],
        "a18_promote_control",
    ),
    (
        "A18 배포 목적 검사 없음",
        "rights.py",
        "        if purpose == DEPLOY and poc:",
        "        if False:",
        [T + "test_p0_registry.py"],
        "a18_deploy",
    ),
    (
        "A07 레시피 규칙 표를 읽지 않음",
        "outdated.py",
        "    return (*RULES, *out)",
        "    return RULES",
        [T + "test_p0_smoke.py"],
        "a07",
    ),
    (
        "A20 probe 에서 한글 뺌",
        "lines.py",
        '"ids": (ids := list(encode(t)))',
        '"ids": (ids := list(encode("".join(c for c in t if not 0xAC00 <= ord(c) <= 0xD7A3))))',
        [U],
        "a20_hangul_only",
    ),
    (
        "A20 special_token_ids 순서를 봄",
        "lines.py",
        '"special_token_ids": dict(sorted(special_token_ids.items())),',
        '"special_token_ids": list(special_token_ids.items()),',
        [U],
        "a20_hangul_only",
    ),
    # 되돌림 2회차: 대상이 문구(「JSON 이 깨졌다」)라 구현이 문구를 고치면 죽음 → 구조로(옛: 그 raise 줄 앞 글자에 continue)
    (
        "A23 깨진 줄 건너뜀",
        "decisions.py",
        None,
        _skip_in_except("JSONDecodeError", "_read"),
        [U],
        "a23_bad_ledger",
    ),
    (
        "A23 supersedes 실재 안 봄",
        "decisions.py",
        "                     if r not in ids]",
        "                     if False]",
        [U],
        "a23_bad_ledger",
    ),
    (
        "A04 pid 재사용 구별 안 함(start_time 무시)",
        "executor.py",
        "proc_start_time(h.pid) == h.start_time is not None",
        "proc_start_time(h.pid) is not None",
        [T + "test_p0_smoke.py"],
        "a04_negative_pid",
    ),
    (
        "A03 재개 판정 늘 아님",
        "runner.py",
        "        resume, token = last is not None and not done, None",
        "        resume, token = False, None",
        [T + "test_p0_smoke.py"],
        "a03_crash",
    ),
    (
        "A12 재사용도 조회로 셈",
        "runner.py",
        '            _event(last.dir, plan, "rejudged")\n',
        "            _event(last.dir, plan, \"rejudged\")\n            [sealed.record_query(bundle.settings.output_dir, tier=t, suite_content_id=plan.inputs[r], run_key=plan.run_key, stage=plan.stage, run_id=plan.run_id) for r, t in plan.input_tiers.items() if t in ('easy', 'main')]\n",
        [T + "test_p0_registry.py"],
        "a12",
    ),
    # 되돌림 2회차: 문구 대상 → 구조(옛: `if r.returncode != 0:` + 「원격(」 글자)
    (
        "A21 공유 디스크 탐침 안 함",
        "executor.py",
        None,
        _if_raise_false("probe", "_unavailable"),
        [T + "test_p0_smoke.py"],
        "a21_negative",
    ),
    (
        "A06 run_key 에 소스 digest 없음",
        "recipe.py",
        '                "source_digest": tree_digest([bundle.root / p for p in decl.source_include], bundle.root),',
        '                "source_digest": None,',
        [T + "test_p0_smoke.py"],
        "a06_code_change",
    ),
    (
        "A09 별칭을 「가장 최근」으로",
        "resolver.py",
        "    return registry.alias_target(output_dir, r.tool, r.name, r.alias, r.scope)",
        '    rows = read_versions(Path(output_dir) / r.tool / r.name)\n    return rows[-1]["content_id"] if rows else None',
        [T + "test_p0_registry.py"],
        "a09_alias",
    ),
    (
        "A05 ArtifactWriter 가 manifest 를 rename 뒤에 씀(사본)",
        "manifest.py",
        "            _write_json_atomic(self.path / MANIFEST_NAME, doc)  # ★ 마지막 쓰기\n            _fsync_dir(self.path)\n            try:\n                os.rename(self.path, final)",
        "            _fsync_dir(self.path)\n            try:\n                os.rename(self.path, final)\n                _write_json_atomic(final / MANIFEST_NAME, doc)",
        [U],
        "a05_every_step",
    ),
    (
        "A27 manifest.py 에 빈 줄",
        "manifest.py",
        "MANIFEST_RULES_VERSION = 7\n",
        "MANIFEST_RULES_VERSION = 7\n\n",
        [U],
        "a27_manifest",
    ),
    (
        "A08 생성기가 default 를 버림",
        "toolgen.py",
        '        if "default" in prop and prop["default"] is not None:',
        "        if False:",
        [T + "test_p0_contract.py"],
        "a08_spine_generator or a08_two_generators",
    ),
    # ── D2-0145(spine.md 16:20 판) — 각 돌연변이 = 감사 K1~K5 의 고치기 전 동작 ──
    (
        "K2 precheck attempt 를 마지막 attempt 로 셈",
        "runner.py",
        'if a.plan and not a.plan.get("precheck_only") and executor.is_sample_plan(a.plan) == sample]',
        "if a.plan and executor.is_sample_plan(a.plan) == sample]",
        [T + "test_p0_d2_0145.py"],
        "precheck_only_is_not_completion",
    ),
    (
        "K1 precheck 에 봉인 토큰을 냄",
        "sealed.py",
        '    if precheck_only:\n        return ""',
        '    if False:\n        return ""',
        [T + "test_p0_d2_0145.py"],
        "precheck_only_sealed",
    ),
    (
        "precheck 를 조회로 셈",
        "runner.py",
        'if tier in ("easy", "main") and not precheck_only:',
        'if tier in ("easy", "main"):',
        [T + "test_p0_d2_0145.py"],
        "precheck_only_not_counted",
    ),
    (
        "봉인 단계 표본 허용",
        "recipe.py",
        '    if st.get("opens_sealed") and (sample is not None or limit is not None):',
        "    if False:",
        [T + "test_p0_d2_0145.py"],
        "sealed_stage_refuses_sample",
    ),
    (
        "봉인 단계에도 pilot_missing",
        "runner.py",
        '    if plan.sealed_tier or (bundle.stage(plan.stage).get("opens_sealed")) or (',
        "    if (",
        [T + "test_p0_d2_0145.py"],
        "sealed_stage_has_no_pilot_missing",
    ),
    (
        "K5 자동 승격에 accept-risk(promote) 를 안 넘김",
        "runner.py",
        'accept_risk=ar if ar is not None and "promote" in (ar.refs.get("actions") or ()) else None)',
        "accept_risk=None)",
        [T + "test_p0_d2_0145.py"],
        "run_accept_risk_with_promote",
    ),
    # 「promote 없는 accept-risk 로 자동 승격」은 runner 가 넘겨도 guard 가 경로(action)로 다시 거름 — 그 거름의 돌연변이는
    # 「A10 accept-risk 가 경로를 안 가림」(registry 단위 시험이 잡음)
    (
        "final_heldout 의 선택 번호를 장부 대조 안 함(decide)",
        "runner.py",
        'if it.refs["tier"] != "final_aux" and preregistration and not any(',
        "if False and not any(",
        [T + "test_p0_d2_0146.py"],
        "final_heldout_open_without",
    ),
    (
        "대화형 EOF 를 취소로 안 침",
        "cli.py",
        "    except (EOFError, KeyboardInterrupt):",
        "    except KeyboardInterrupt:",
        [T + "test_p0_d2_0145.py"],
        "tty_empty_or_eof and decide and eof",
    ),
    (
        "위험 감수 run 을 끝남으로 안 봄",
        "runner.py",
        '            and set(risked) >= {r["id"] for r in bundle.stage(stage)["runs"]}:',
        "            and False:",
        [T + "test_p0_status_states.py"],
        "accept_risk_run_shows_finished",
    ),
    (
        "next 가 이미 연 봉인을 8 로 안 막음",
        "runner.py",
        '                "blocked": ["pmodel show access"] if any(p.code == "sealed_already_opened" for p in ss.problems) else [],',
        '                "blocked": [],',
        [T + "test_p0_d2_0145.py"],
        "already_opened_one_path",
    ),
    # ── D2-0146(spine.md 17:40 판) — 각 돌연변이 = 감사 지적의 고치기 전 동작 ──
    (
        "완료 판정이 manifest 유효를 안 봄(공용 함수)",
        "executor.py",
        "any(_is_full_valid(r.joinpath(*Path(v).parts[-3:])) for r in roots) for v in outs)",
        "True for v in outs)",
        [T + "test_p0_d2_0145.py"],
        "completion_needs_valid_manifest",
    ),
    # 「완료 판정이 precheck attempt 를 셈」은 관찰 불가 — precheck 는 status 를 쓰지 않으므로 「status 파일의 주인」(그 파일보다 먼저
    # 시작한 마지막 attempt)이 될 수 없다(셋째 방어). precheck 제외의 관찰 가능한 자리는 runner 의 「K2」 행이 맡음
    (
        "완료 판정이 늘 은퇴 판을 셈",
        "executor.py",
        '*([Path(output_dir) / "_retired"] if include_retired else [])',
        'Path(output_dir) / "_retired"',
        [T + "test_p0_d2_0146.py"],
        "attempt_complete_unit_cases",
    ),
    (
        "sealed 가 공용 판정 대신 rc 0 을 봄(둘이 갈라짐)",
        "sealed.py",
        "executor.attempt_complete(output_dir, a, include_retired=True)",
        '(a / "rc").is_file() and (a / "rc").read_text().strip() == "0"',
        [T + "test_p0_d2_0145.py"],
        "precheck_only_sealed",
    ),
    (
        "runner 가 공용 판정 대신 rc 0 을 봄(둘이 갈라짐)",
        "runner.py",
        "done = bool(same) and kin[-1] is last and executor.attempt_complete(out, last.dir)",
        "done = bool(same) and kin[-1] is last and last.rc == 0",
        [T + "test_p0_d2_0145.py"],
        "completion_needs_valid_manifest",
    ),
    (
        "이미 엶: .used 파일을 안 봄",
        "sealed.py",
        'if any(u for _, g, u in toks if mine(g) and g.get("run_key") == run_key) or any(',
        "if any(",
        [T + "test_p0_d2_0146.py"],
        "used_mark_without_event",
    ),
    (
        "이미 엶: 토큰 파일을 안 봄(사건만)",
        "sealed.py",
        'keys = {g["run_key"] for _, g, _ in toks if mine(g)} | {',
        "keys = set() | {",
        [T + "test_p0_d2_0146.py"],
        "token_file_without_event_other",
    ),
    (
        "이미 엶: 같은 run_key 완료를 안 봄",
        "sealed.py",
        "executor.attempt_complete(output_dir, a, include_retired=True)",
        "False",
        [T + "test_p0_d2_0146.py"],
        "same_run_key_completed",
    ),
    (
        "실행 기록 손상을 「없음」으로 삼킴",
        "executor.py",
        '    raise RunRecordUnreadable(Problem("run_record_invalid"',
        '    return None\n    raise RunRecordUnreadable(Problem("run_record_invalid"',
        [T + "test_p0_d2_0146.py"],
        "unreadable_run_record",
    ),
    (
        "실행 기록 읽기가 코드 결함까지 삼킴",
        "executor.py",
        "    except (OSError, ValueError) as e:\n        d = e",
        "    except Exception as e:  # noqa: BLE001\n        d = e",
        [T + "test_p0_d2_0146.py"],
        "does_not_swallow",
    ),
    (
        "터미널이 아닌 next 가 실행·질문",
        "cli.py",
        "        if a.json or not sys.stdin.isatty():",
        "        if a.json:",
        [T + "test_p0_d2_0145.py"],
        "non_tty_lists_only and next",
    ),
    (
        "터미널이 아닌 decide 가 질문",
        "cli.py",
        "        if a.json or not items or not sys.stdin.isatty():",
        "        if a.json or not items:",
        [T + "test_p0_d2_0145.py"],
        "non_tty_lists_only and decide",
    ),
    (
        "대괄호 기본값을 Enter 로 안 받음",
        "cli.py",
        "and default is not None:\n            return default",
        "and default is not None:\n            raise EOFError",
        [T + "test_p0_d2_0146.py"],
        "bracket_default",
    ),
    (
        "final_heldout 에도 앞선 번호 요구",
        "runner.py",
        'if it.refs["tier"] == "final_aux" and (why := sealed.aux_prereg_why(ds, preregistration)):',
        "if (why := sealed.aux_prereg_why(ds, preregistration)):",
        [T + "test_p0_d2_0146.py"],
        "final_heldout_open_without",
    ),
    (
        "show 없는 대상에 받는 꼴 목록 없음",
        "cli.py",
        "받는 꼴: config · gates · access · ",
        "",
        [T + "test_p0_d2_0146.py"],
        "show_unknown_target",
    ),
    # ── 3회차(마지막) — 깨진 토큰 파일·낡음 판정의 「지난 완료」 ──
    (
        "깨진 봉인 토큰 파일을 그냥 json 으로 읽음(traceback)",
        "sealed.py",
        "executor.read_record(p) or {}",
        '__import__("json").loads(p.read_text(encoding="utf-8"))',
        [T + "test_p0_d2_0146.py"],
        "broken_token_file",
    ),
    (
        "낡음 판정의 지난 완료 = 끝 코드 0",
        "runner.py",
        "[a for a in full[-1:] if executor.attempt_complete(bundle.settings.output_dir, a.dir)]",
        "[a for a in full if a.rc == 0]",
        [T + "test_p0_d2_0146.py"],
        "stale_uses_completed_attempt",
    ),
    # ── P0 spine 2회차 ①② — 문구 파일 폐포·화면·끝 코드 규약(spine.md §5.11.3·§5.11.4·§5.11.5, test-engineer T1) ──
    (
        "(a) 문구 파일의 문제 항목 하나 지움",
        "spec/cli_ko.toml",
        "[problem.index_failed]\n",
        "[zz_removed.index_failed]\n",
        [T + "test_p0_cli_text.py"],
        "test_a_problem_keys_equal",
    ),
    (
        "(d) 이름 표 키 하나 바꿈",
        "spec/cli_ko.toml",
        'easy = "쉬운 평가"',
        'eazy = "쉬운 평가"',
        [T + "test_p0_cli_text.py"],
        "test_d_name_table_keys_equal_code_closed_list and tier",
    ),
    (
        "(f) 자리표시 오타",
        "spec/cli_ko.toml",
        'head = "레시피 {recipe} — 단계 {n}개 ({counts})"',
        'head = "레시피 {recipee} — 단계 {n}개 ({counts})"',
        [T + "test_p0_cli_screen.py"],
        "test_f_no_unfilled",
    ),
    (
        "(h) 렌더러가 문제 코드를 화면에 냄",
        "cli.py",
        '        out.append(tx("screen.problem_title", what=what))',
        '        out.append(tx("screen.problem_title", what=what) + f" [{code}]")',
        [T + "test_p0_cli_screen.py"],
        "test_h_no_internal_keys",
    ),
    (
        "(c) ARGS 에 인자 하나 더하고 도움말 안 씀",
        "cli.py",
        '"next": "--yes!",',
        '"next": "--yes! --zz!",',
        [T + "test_p0_cli_text.py"],
        "test_c_help_args_equal_cli_args and next",
    ),
    (
        "(i) add_help 되살림(한국어 -h 대신 argparse 기본)",
        "cli.py+cli.py",
        (
            '"add_help": False',
            '        p.add_argument("-h", "--help", action="help", help=_h(tx("help.help")))',
        ),
        ('"add_help": True', "        pass"),
        [T + "test_p0_cli_text.py"],
        "test_i_top_help_korean or test_i_subcommand_help_korean",
    ),
    (
        "§5.11.4 status 가 결정 항목 찾기의 문제를 가두지 않음(1회차 결함)",
        "runner.py",
        "        ss.problems, items = ss.problems + [p for p in _trap(e) if p not in ss.problems], []",
        "        raise",
        [T + "test_p0_status_confine.py"],
        "rights_status_exit0",
    ),
    (
        "§5.11.4 decide 목록이 단계마다 가두지 않음",
        "runner.py",
        "            if alerts is None:\n                raise",
        "            raise",
        [T + "test_p0_status_confine.py"],
        "rights_decide_list",
    ),
    (
        "§5.11.4 앞 단계 승인 조회의 남의 문제를 이 단계에 가둠",
        "runner.py",
        "                    ids = _trap(e) and []",
        "                    raise",
        [T + "test_p0_status_confine.py"],
        "peer_stage_problem",
    ),
    # ── 되돌림 1회차(spine.md §5.11.3 (d)(m)·§5.11.6 ⑧, D2-0155~0157) ──
    (
        "(d) 이름 표에 철회 항목 종류(revoke)를 되살림",
        "spec/cli_ko.toml",
        'replay = "다른 곳의 승인 다시 적용"\n',
        'replay = "다른 곳의 승인 다시 적용"\nrevoke = "철회 요청"\n',
        [T + "test_p0_cli_text.py"],
        "test_d_name_table_keys_equal_code_closed_list and decide_kind",
    ),
    (
        "(m) 결정 자리 글 그대로를 받음(거부 없앰)",
        "cli.py",
        "    if same := [k for k in keys if getattr(a, k) == _slot(k).strip('\"')]:",
        "    if same := []:",
        [T + "test_p0_cli_r1.py"],
        "test_m_unfilled_slot_is_refused_no_ledger_line",
    ),
    (
        "§5.11.6 ⑧ 끝남 판정을 attempt_complete 만으로 되돌림(역할 빠진 완료를 끝남으로)",
        "runner.py",
        " \\\n                and completed_outputs(bundle, stage, plan.run_id, sample=so) is not None:",
        ":",
        [T + "test_p0_cli_r1.py"],
        "completed_without_output_role",
    ),
    # ── 되돌림 2회차(§5.11.6 ⑨, D2-0159) ──
    (
        "⑨ 결정 번호 갈래 문구를 지움(장부 손상 문구로 떨어짐)",
        "spec/cli_ko.toml",
        "[problem.decision_invalid.ref]",
        "[zz_removed_variant.ref]",
        [T + "test_p0_cli_screen.py"],
        "test_variant_decision_number_on_command_line",
    ),
    (
        "(p) 문구에만 있는 갈래(쓰이지 않는 갈래)",
        "spec/cli_ko.toml",
        "[alert.pilot_missing.plan]",
        '[alert.pilot_missing.zz_unused]\nwhat = "쓰이지 않음"\n\n[alert.pilot_missing.plan]',
        [T + "test_p0_cli_text.py"],
        "test_p_code_variants_equal_text_variants",
    ),
]
_CO = (
    "    if full and not executor.attempt_complete(bundle.settings.output_dir, full[-1].dir):\n        return None\n",
    "    return outs if outs is not None and (full or all(executor._is_full_valid(d) for d in outs.values())) else None",
)
_CO_OLD = (
    "",
    "    return outs",
)  # completed_outputs 를 옛 _outputs 판정으로 되돌림(완료 판정·manifest 유효 검사 없음)
MUTATIONS += [
    (
        f"§5.11.5 completed_outputs 를 _outputs 로 되돌림 → {sel}",
        "runner.py+runner.py",
        _CO,
        _CO_OLD,
        [T + "test_p0_status_confine.py"],
        sel,
    )
    for sel in ("unfinished_new_attempt", "invalid_manifest_hides", "tool_only_run_rule")
]


def _pytest(
    work: Path, files: list[str], sel: str | None, timeout: int = 900
) -> tuple[int, str, float]:
    env = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(
            [str(work / "src"), *filter(None, [os.environ.get("PYTHONPATH")])]
        ),
    }
    # -m 명시: cwd=ROOT 라 루트 addopts(not slow)를 물려받는데 대상 파일(tiny 종단)이 slow 다 — 없으면 고른 시험 0개(끝 코드 5)
    marks = ["-m", "not gpu and not network"]
    args = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *marks, "-x", *files]
    if sel:
        args += ["-k", sel]
    t0 = time.monotonic()
    r = subprocess.run(args, cwd=ROOT, env=env, capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout, time.monotonic() - t0


def _copy(tmp: Path, tag: str) -> Path:
    w = tmp / tag
    shutil.copytree(SRC, w / "src", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return w


def _summary(out: str) -> str:
    lines = [
        ln
        for ln in out.splitlines()
        if ln.startswith(("FAILED", "ERROR")) or " passed" in ln or " failed" in ln
    ]
    return " | ".join(lines[-3:])[:400]


SELECTIONS = sorted({(tuple(m[4]), m[5]) for m in MUTATIONS})


@pytest.mark.parametrize("files, sel", SELECTIONS, ids=[s for _, s in SELECTIONS])
def test_unmodified_copy_passes_selected(tmp_path, files, sel):
    """대조의 바탕: 깨뜨리지 않은 사본에서 고른 시험이 고른 대로(≥ 1 개) 통과."""
    rc, out, sec = _pytest(_copy(tmp_path, "nomut"), list(files), sel)
    print(f"[무변이] {sel}: 끝 코드 {rc} ({sec:.0f}초) {_summary(out)}")
    assert rc == 0, f"무변이 사본에서 끝 코드 {rc}(5 = 고른 시험 0 개)\n{out[-1500:]}"


def _apply(w: Path, fname: str, old, new) -> str | None:
    """돌연변이 적용 — fname 이 `a.py+b.py` 면 old·new 는 같은 길이의 튜플(쌍 돌연변이). 대상 문자열이 없으면 그 이유를 돌려줌."""
    names = fname.split("+")
    olds, news = (old, new) if isinstance(old, tuple) else ((old,), (new,))
    for n, o, x in zip(names, olds, news, strict=True):
        f = w / "src/pmodel_core" / n
        s = f.read_text(encoding="utf-8")
        if isinstance(x, Structural):
            if (out := x(s)) is None or out == s:
                return f"구조 돌연변이 자리를 {n} 에서 하나로 찾지 못함 — 구현이 바뀜, 대조표를 고칠 것: {x!r}"
            f.write_text(out, encoding="utf-8")
            continue
        if o not in s:
            return f"대조 대상 문자열이 {n} 에 없음 — 구현이 바뀜, 대조표를 고칠 것: {o[:60]!r}"
        f.write_text(s.replace(o, x, 1), encoding="utf-8")
    return None


@pytest.mark.parametrize(
    "label, fname, old, new, files, sel", MUTATIONS, ids=[m[0] for m in MUTATIONS]
)
def test_mutation_is_caught(tmp_path, label, fname, old, new, files, sel):
    w = _copy(tmp_path, "mut")
    why = _apply(w, fname, old, new)
    assert why is None, why  # 낡은 대상 = 「검사 불능」 실패(놓침과 따로, 조용히 건너뛰지 않음)
    rc, out, sec = _pytest(w, files, sel)
    print(f"음성 대조[{label}] → {sel}: 끝 코드 {rc} ({sec:.0f}초) {_summary(out)}")
    assert rc == 1, (
        f"놓침: 「{label}」 을 깨뜨렸는데 {sel!r} 가 실패하지 않음(끝 코드 {rc}, 5 = 고른 시험 0 개)\n{out[-1500:]}"
    )
