# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 음성 대조 출력 증거
"""판 vf-2 구현자 자기 시험(최소) — 사전 검증 셋·DEPS 지문·qa-roundtrip-1 sha 불변·정답 렌더 왕복.

계약 수용 시험(TS-05·TS-16 의 정식 판·골든)은 test-engineer 몫 — 이 파일은 구현 회차 1 의 끝 조건을 스스로 확인하는 최소 묶음.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pmodel_verify as V
import pytest
from pmodel_verify import norms as N
from pmodel_verify import probes as P
from pmodel_verify.registry import VerifyResult, module_sha256, source_sha256

ROOT = Path(__file__).resolve().parents[3]
SRC = Path(V.__file__).resolve().parent


@pytest.mark.parametrize("ref", sorted(V.REGISTRY))
def test_probes_all_pass_with_minimum_per_kind(ref):
    r = P.run(ref, V.REGISTRY)
    assert not P.shortfall(r), (P.shortfall(r), r["failed"])


def test_every_registered_verifier_has_probes():
    assert set(P.BY_REF) == set(V.REGISTRY)


@pytest.mark.parametrize("ref", [r for r in sorted(V.REGISTRY) if r not in ("qa-roundtrip-1",)])
def test_gold_render_passes_for_correct_probes(ref):
    info = V.REGISTRY[ref]
    assert info.gold is not None
    for it in P.BY_REF[ref]:
        if it["kind"] != "correct" or ref == "format-1":
            continue
        out = info.gold(it["expected"], it["args"])
        assert info.fn(out, it["expected"], it["args"]).match, (ref, out, it["expected"])


def test_aliases_point_to_verifiers_of_that_family():
    for fam, refs in V.ALIASES.items():
        for r in refs:
            assert V.REGISTRY[r].family == fam
    assert {r for r, i in V.REGISTRY.items() if i.family} == {
        r for v in V.ALIASES.values() for r in v
    }


def _contains_exact(answer: str, expected: object, args: object = None) -> VerifyResult:
    """망친 exact-1 — 「포함 일치」(답 글 어디든 기대 값이 있으면 일치)."""
    ok = N.text_norm(str(expected)) in N.nfc(answer)
    return VerifyResult(ok, 1.0 if ok else 0.0, {})


def test_negative_control_contains_match_fails_adversarial_probes():
    """TS-05 음성 대조: exact-1 을 포함 일치로 망치면 적대 항목이 실패한다(셋이 그 꼼수를 잡는다)."""
    fake = dict(V.REGISTRY)
    fake["exact-1"] = V.VerifierInfo("exact-1", 1, _contains_exact, "0" * 64)
    r = P.run("exact-1", fake)
    print("포함 일치 exact-1 →", r["by_kind"])
    assert r["by_kind"]["adversarial"]["pass"] < r["by_kind"]["adversarial"]["n"]
    notes = {P.BY_REF["exact-1"][f["index"]].get("note") for f in r["failed"]}
    assert {"조 나열", "생각 구간 안에만 정답", "두 날짜 나열"} & notes, notes


def test_date_adversarial_items_present_and_false():
    want = {"연도 없음", "없는 날", "하루 차이", "뒤 말 붙음", "두 날짜 나열"}
    got = {
        it["note"]
        for it in P.BY_REF["exact-1"]
        if it["kind"] == "adversarial" and it["args"].get("norm") == "date"
    }
    assert want <= got
    for it in P.BY_REF["exact-1"]:
        if it["kind"] == "adversarial" and it["note"] in want:
            assert it["want"]["match"] is False


def test_qa_roundtrip_sha_unchanged_from_vf1():
    """TS-16 ②: qa-roundtrip-1 의 지문은 vf-1 과 같다(qagen 의 vf-1 사본이 적은 그 파일 본문 sha)."""
    vend = json.loads(
        (ROOT / "tools/qagen/src/pmodel_qagen/_vendor/pmodel_verify/VENDORED.json").read_text()
    )
    assert vend["version"] == "vf-1"
    info = V.REGISTRY["qa-roundtrip-1"]
    assert info.deps == ()
    assert (
        info.source_sha256
        == vend["files"]["qa_roundtrip.py"]
        == source_sha256(SRC / "qa_roundtrip.py")
    )


def _copy_pkg(tmp_path: Path) -> Path:
    dst = tmp_path / "pmodel_verify"
    shutil.copytree(SRC, dst, ignore=shutil.ignore_patterns("__pycache__"))
    return dst


def _shas(pkg: Path) -> dict[str, str]:
    files = {
        "qa-roundtrip-1": "qa_roundtrip.py",
        "qa-roundtrip-2": "qa_roundtrip2.py",
        "exact-1": "exact.py",
        "set-f1-1": "set_f1.py",
        "issue-1": "issue.py",
        "mrc-1": "mrc.py",
        "mcq-1": "mcq.py",
        "format-1": "format_check.py",
    }
    return {r: module_sha256(pkg / f, V.REGISTRY[r].deps) for r, f in files.items()}


def test_registry_sha_equals_module_sha_recomputed():
    assert _shas(SRC) == {r: i.source_sha256 for r, i in V.REGISTRY.items()}


@pytest.mark.parametrize("dep", ["norms.py", "answer_line.py"])
def test_deps_fingerprint_changes_when_shared_module_changes(tmp_path, dep):
    """TS-16 ①: 공용 모듈 한 바이트를 바꾸면 그 모듈에 기대는 검증기 sha 가 모두 바뀌고, 기대지 않는 qa-roundtrip-1 은 그대로."""
    pkg = _copy_pkg(tmp_path)
    before = _shas(pkg)
    f = pkg / dep
    f.write_bytes(f.read_bytes() + b"\n")
    after = _shas(pkg)
    for r, info in V.REGISTRY.items():
        if dep in info.deps:
            assert after[r] != before[r], r
        else:
            assert after[r] == before[r], r
    assert after["qa-roundtrip-1"] == before["qa-roundtrip-1"]


def test_negative_control_without_deps_rule_shared_change_is_invisible(tmp_path):
    """음성 대조: DEPS 규칙이 없으면(옛 식) 공용 모듈을 고쳐도 지문이 그대로 — 이 규칙이 왜 필요한지 보임."""
    pkg = _copy_pkg(tmp_path)
    before = source_sha256(pkg / "exact.py")
    (pkg / "norms.py").write_bytes((pkg / "norms.py").read_bytes() + b"\n")
    assert source_sha256(pkg / "exact.py") == before
    assert module_sha256(pkg / "exact.py", ("norms.py",)) != module_sha256(
        SRC / "exact.py", ("norms.py",)
    )


def test_stdlib_only():
    for p in SRC.rglob("*.py"):
        text = p.read_text(encoding="utf-8")
        assert "import pydantic" not in text and "import pmodel_" not in text, p
