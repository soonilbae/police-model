# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, T201, S603 — 한글 문자열은 의도, print 는 음성 대조 증거, 하위 pytest 는 의도
"""제품 소스 사본을 깨뜨리는 음성 대조(test-engineer, 구현 동결 r1 — 지문 work/team/hwp2md/freeze_impl_r1.sha).

사본 = `<tmp>/tools/hwp2md/`(tests 제외)에서 문자열 하나를 바꾸고, env PMODEL_TE_SRC_BASE 로 그 사본을 제품으로 삼아
그 성질을 지키는 시험 하나를 하위 pytest 로 돌린다 → **실패해야 함**. 원본 사본(바꾸지 않음)으로는 같은 시험이 통과(짝).
바꿀 문자열이 사라지면(구현이 바뀜) skip 하고 알린다 — 음성 대조를 조용히 잃지 않게. `slow`(전체 묶음·CI 전체 잡).
"""

from __future__ import annotations

import contextlib
import os
import re
import shutil
import signal
import subprocess
import sys

import hwp2md_te_lib as L
import pytest

pytestmark = [pytest.mark.slow, pytest.mark.usefixtures("tool_installed")]

T = "tools/hwp2md/tests/"
CASES = [
    (
        "NFC 정규화 제거",
        "body.py",
        't = unicodedata.normalize("NFC", s)',
        "t = s",
        T + "test_hwp2md_te_convert.py::test_nfd_engine_output_normalized",
    ),
    (
        "제어문자 제거 끔",
        "body.py",
        't = "".join(c for c in t if not _bad(c))',
        "t = t",
        T + "test_hwp2md_te_convert.py::test_c1_control_removed_and_counted",
    ),
    (
        # 감사 H52: 시간 초과 경로(_kill_group)만 깨면, 같은 묶음의 「정상 종료 뒤 남은 그룹 SIGKILL」(_kill_now — finally 의
        # 그룹 생존 확인)과 경합해 손자가 지워질 때가 있어 rc=0 이 났다 → 그룹 종료 입구 둘을 함께 깸(결정적).
        "그룹 대신 부모만 종료(입구 둘 다)",
        ("engine.py", "engine.py"),
        ("os.killpg(p.pid, sig)", "os.killpg(pgid, signal.SIGKILL)"),
        ("os.kill(p.pid, sig)", "os.kill(pgid, signal.SIGKILL)"),
        T + "test_hwp2md_te_convert.py::test_timeout_isolated_and_group_killed[hang_child]",
    ),
    (
        "실패 메시지 절대경로 지우기 끔",
        "convert.py",
        "            s = s.replace(p, name)\n",
        "            s = s\n",
        T + "test_hwp2md_te_convert.py::test_failure_detail_has_no_absolute_path",
    ),
    (
        "엔진 입력 이름 비ASCII",
        "convert.py",
        'link = tmp / f"input.{fmt}"',
        'link = tmp / f"원본.{fmt}"',
        T + "test_hwp2md_te_convert.py::test_engine_calls_closed_list_ascii_input_name",
    ),
    (
        "파일별 임시 디렉터리 안 지움(이중 방어 둘 다)",
        ("convert.py", "cli.py"),
        (
            '    finally:\n        shutil.rmtree(tmp, ignore_errors=True)\n    return {"record"',
            "    shutil.rmtree(tmp_root, ignore_errors=True)\n",
        ),
        ('    finally:\n        pass\n    return {"record"', "    pass\n"),
        T + "test_hwp2md_te_convert.py::test_work_dir_cleaned",
    ),
    (
        "권리 store 검사 끔",
        "checks.py",
        'if store not in ("allow", "poc_only"):',
        "if False:",
        T + "test_hwp2md_te_precheck.py::test_rights_store_denied",
    ),
    (
        "행동 대조 탐침 끔",
        "checks.py",
        "if got != probe.PROBE_DIGEST:",
        "if False:",
        T + "test_hwp2md_te_precheck.py::test_engine_probe_mismatch",
    ),
    (
        "승인 표본 대조 끔",
        "checks.py",
        "if p.sample is None and p.full_run_approval is not None and not eng:",
        "if False:",
        T + "test_hwp2md_te_precheck.py::test_approval_other_input",
    ),
    (
        "정본 아님 조건 끔",
        "select.py",
        'elif t.get("canonical") is not True:',
        "elif False:",
        T + "test_hwp2md_te_convert.py::test_selection_excludes_noncanonical_and_raw_excluded",
    ),
    (
        "열거 사본에서 값 하나 뺌",
        "checks.py",
        '    "text_stripped",\n',  # FLAG_ENUM 의 한 줄(checks.py 안에 한 번만 나옴)
        "",
        T + "test_hwp2md_te_enum_copies.py::test_enum_copies_equal_types_toml",
    ),
    (
        "postcheck 제어문자 검사 끔",
        "checks.py",
        'add("hwp2md.control_chars", "제어문자가 있음")',
        "pass",
        T + "test_hwp2md_te_golden.py::test_product_postcheck_catches[hwp2md.control_chars-1]",
    ),
    (
        "postcheck 장부 검사 끔",
        "checks.py",
        'add("hwp2md.ledger_closure", ledger_problems(records, measures))',
        "pass",
        T
        + "test_hwp2md_te_golden.py::test_product_postcheck_catches_measures[hwp2md.ledger_closure-_break_ledger]",
    ),
]


def _copy(tmp_path, file=None, old=None, new=None):
    base = tmp_path / "prod"
    shutil.copytree(
        L.TOOL, base / "tools/hwp2md", ignore=shutil.ignore_patterns("tests", "__pycache__")
    )
    if file:
        triples = (
            zip(file, old, new, strict=True) if isinstance(file, tuple) else [(file, old, new)]
        )
        for f, o, n in triples:
            p = base / "tools/hwp2md/src/pmodel_hwp2md" / f
            s = p.read_text(encoding="utf-8")
            if o not in s:
                pytest.skip(
                    f"바꿀 문자열이 {f} 에 없음(구현이 바뀜) — 음성 대조 다시 지어야 함: {o!r}"
                )
            p.write_text(s.replace(o, n, 1), encoding="utf-8")
    return base / "tools/hwp2md/src"


def _pytest(src, nodeid):
    nodes = nodeid if isinstance(nodeid, list) else [nodeid]
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    env["PMODEL_TE_SRC_BASE"] = str(src)
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
        "--disable-socket",
        "-m",
        "not gpu and not network",
        *nodes,
    ]
    return subprocess.run(
        cmd, cwd=L.ROOT, env=env, capture_output=True, text=True, timeout=600, check=False
    )


def _reap_orphan_sleeps() -> None:
    """깨뜨린 사본(그룹 종료 끔)이 남긴 손자 sleep(가짜 엔진의 3000~3899초)을 치움 — 뒤 시험을 더럽히지 않게."""
    for d in L.Path("/proc").iterdir():
        if d.name.isdigit():
            try:
                cmd = (d / "cmdline").read_bytes().replace(b"\0", b" ").decode().strip()
            except OSError:
                continue
            if re.fullmatch(r"sleep 3[0-8]\d\d", cmd):
                with contextlib.suppress(OSError):
                    os.kill(int(d.name), signal.SIGKILL)


def test_unmutated_copy_passes(tmp_path):
    """짝(양성): 바꾸지 않은 사본으로는 대상 시험이 모두 통과 — 실패가 사본 자체 때문이 아님을 보임."""
    src = _copy(tmp_path)
    r = _pytest(src, " ".join(sorted({c[4] for c in CASES})).split())
    print(r.stdout.strip().splitlines()[-1])
    assert r.returncode == 0, r.stdout[-1500:]


@pytest.mark.parametrize(("name", "file", "old", "new", "node"), CASES, ids=[c[0] for c in CASES])
def test_mutated_product_caught(tmp_path, name, file, old, new, node):
    src = _copy(tmp_path, file, old, new)
    try:
        r = _pytest(src, node)
    finally:
        _reap_orphan_sleeps()
    tail = [
        ln
        for ln in r.stdout.splitlines()
        if ln.startswith(("FAILED", "E  ")) or "passed" in ln or "failed" in ln
    ]
    print(f"[음성 대조] {name} → rc={r.returncode}\n  " + "\n  ".join(tail[-6:]))
    assert r.returncode == 1, (
        f"{name}: 사본을 깨뜨렸는데 {node} 가 통과(rc={r.returncode}) — 시험이 이 결함을 잡지 못함"
    )


def test_worker_exception_is_internal_error(tmp_path, synth, need_rhwp):
    """D2-0187 ⑧: 작업 프로세스 안의 파이썬 예외(도구 결함)는 그 문서의 표시가 아니라 실행 전체 internal_error(traceback 을 status.json 에).
    제품 사본의 파일별 변환 함수에 예외를 심어 확인(결함을 「원천이 깨짐」 칸으로 세지 않는지)."""
    src = _copy(
        tmp_path,
        "convert.py",
        'link = tmp / f"input.{fmt}"',
        'raise RuntimeError("te-injected"); link = tmp / f"input.{fmt}"',  # 같은 줄에 심음(들여쓰기와 무관)
    )
    env = L.Env(tmp_path / "r").make()
    env.install_real(need_rhwp)
    c = L.Corpus(env.corpus)
    c.add(synth / "hwpx/basic.hwpx", "synthsrc/files/hwpx/basic.hwpx")
    d, cid = L.write_raw(env.output, c)
    old = os.environ.get("PMODEL_TE_SRC_BASE")
    os.environ["PMODEL_TE_SRC_BASE"] = str(src)
    try:
        r = L.run_convert(env, L.base_params(d, cid, sample={"files": 1}))
    finally:
        if old is None:
            os.environ.pop("PMODEL_TE_SRC_BASE")
        else:
            os.environ["PMODEL_TE_SRC_BASE"] = old
    st = L.status(env, sample=True)
    print(
        f"[음성 대조] 작업 프로세스 예외 → rc={r.returncode} error_type={st and st.get('error_type')}"
    )
    assert r.returncode == 1 and st["error_type"] == "internal_error"
    assert "te-injected" in (st.get("traceback") or "")
    assert L.md_artifacts(env) == []


def _inject_build_faults(tmp_path):
    """body.build 를 감싸 1번째 호출 = ValueError(쪽 거꾸로), 2번째 = TableMismatch(쪽 없이 다시 짓는 길의 표 불일치) — 감사 r4 의 길."""
    src = _copy(tmp_path, "body.py", "def build(", "def _te_real_build(")
    p = src / "pmodel_hwp2md/body.py"
    p.write_text(
        p.read_text(encoding="utf-8")
        + (
            "\n\n_te_calls = [0]\n\n\ndef build(*a, **k):  # te: 결함 주입(시험용 사본)\n"
            "    _te_calls[0] += 1\n"
            "    if _te_calls[0] == 1:\n        raise ValueError('te: 쪽 거꾸로')\n"
            "    if _te_calls[0] == 2:\n        raise TableMismatch('te: 표 1: 엔진 격자와 그린 HTML 이 다름(cols)')\n"
            "    return _te_real_build(*a, **k)\n"
        ),
        encoding="utf-8",
    )
    return src


def _run_one(tmp_path, synth, rhwp, src):
    env = L.Env(tmp_path / "r").make()
    env.install_real(rhwp)
    c = L.Corpus(env.corpus)
    t = c.add(synth / "hwpx/basic.hwpx", "synthsrc/files/hwpx/basic.hwpx")
    d, cid = L.write_raw(env.output, c)
    old = os.environ.get("PMODEL_TE_SRC_BASE")
    os.environ["PMODEL_TE_SRC_BASE"] = str(src)
    try:
        r = L.run_convert(env, L.base_params(d, cid, sample={"files": 1}))
    finally:
        if old is None:
            os.environ.pop("PMODEL_TE_SRC_BASE")
        else:
            os.environ["PMODEL_TE_SRC_BASE"] = old
    return env, t, r


def test_whitebox_fallback_table_mismatch_marks_document(tmp_path, synth, need_rhwp):
    """H56 화이트박스: 쪽 없이 다시 짓는 길에서 TableMismatch → 그 문서만 conversion_error(layout_mismatch), 실행 끝 코드 0."""
    env, t, r = _run_one(tmp_path, synth, need_rhwp, _inject_build_faults(tmp_path))
    st = L.status(env, sample=True)
    assert r.returncode == 0, f"실행 전체가 실패함: {st and st.get('error_type')} {r.stderr[-400:]}"
    rec = L.read_records(env.output / st["md"])[0]
    print(f"[화이트박스] {rec['triage']} {rec.get('failure')}")
    assert (
        rec["triage"]["exclude_reason"] == "conversion_error"
        and rec["failure"]["code"] == "layout_mismatch"
    )


def test_whitebox_fallback_negative_control(tmp_path, synth, need_rhwp):
    """짝(음성 대조): 그 길의 `except B.TableMismatch` 와 바깥 안전망(ENGINE_OUTPUT_ERRORS 의 ValueError — TableMismatch 는
    ValueError 하위)을 함께 지운 사본 → 실행 전체 internal_error. 이중 방어라 한쪽만 지우면 위 시험은 여전히 통과(2026-10-23 확인)."""
    src = _inject_build_faults(tmp_path)
    p = src / "pmodel_hwp2md/convert.py"
    s = p.read_text(encoding="utf-8")
    old = "built = B.build(parsed.blocks, pages_total=None)\n                except B.TableMismatch as e:"
    if old not in s:
        pytest.skip("쪽 없이 다시 짓는 길의 코드 꼴이 바뀜 — 음성 대조 다시 지어야 함")
    s = s.replace(
        old,
        "built = B.build(parsed.blocks, pages_total=None)\n                except KeyboardInterrupt as e:",
        1,
    )
    guard = "ENGINE_OUTPUT_ERRORS = (ValueError, KeyError, IndexError, TypeError)"
    if guard not in s:
        pytest.skip("바깥 안전망 꼴이 바뀜 — 음성 대조 다시 지어야 함")
    s = s.replace(guard, "ENGINE_OUTPUT_ERRORS = (KeyError, IndexError, TypeError)", 1)
    p.write_text(s, encoding="utf-8")
    env, _t, r = _run_one(tmp_path, synth, need_rhwp, src)
    st = L.status(env, sample=True)
    print(f"[음성 대조] 그 길의 except 지움 → rc={r.returncode} {st and st.get('error_type')}")
    assert r.returncode == 1 and st["error_type"] == "internal_error"
