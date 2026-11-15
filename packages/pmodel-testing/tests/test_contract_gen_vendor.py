# SPDX-License-Identifier: Apache-2.0
"""생성 엔진 사본 동일성(엔진 설계 §E7.1 ①~④·⑥·⑦·GE31) — 정본 `packages/pmodel-gen` ↔ 도구 안 기계 사본 ↔ `RELEASES.json`.

규칙: 사본은 자기 판의 `RELEASES` 행과 같다(최신 정본과 달라도 됨 — 뒤처짐은 보고만). 정본을 고치면 판 올림 + 행 추가가 강제된다.
단계 1 에서는 `gencore.py` 호환 껍데기가 두 도구에서 바이트 같다(§E7.1 〔GE9〕 파일 사본 갈래)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from pmodel_testing import gen_vendor as GV
from pmodel_testing import repo

ROOT = repo.find_root(Path(__file__))
VENDORS = GV.vendor_dirs(ROOT)


def test_some_generation_tool_has_a_vendored_engine():
    assert VENDORS, "생성 엔진 사본(_vendor/pmodel_gen/VENDORED.json)이 하나도 없다"


@pytest.mark.parametrize("tool", sorted(VENDORS))
def test_vendored_copy_integrity(tool):
    """① 무결성 — 몸 sha256 = 머리 sha256, 파일 집합 = VENDORED.json, tree_digest 재계산."""
    probs = GV.integrity_problems(VENDORS[tool], tool)
    assert not probs, "\n".join(probs)


@pytest.mark.parametrize("tool", sorted(VENDORS))
def test_vendored_copy_is_the_recorded_release(tool):
    """③ 사본 = 그 판의 기록 + 같은 판이면 정본과 같음."""
    probs = GV.copy_vs_release_problems(
        ROOT, VENDORS[tool], tool
    ) + GV.source_matches_copy_problems(ROOT, VENDORS[tool], tool)
    assert not probs, "\n".join(probs)


def test_source_equals_recorded_release_and_records_are_append_only_shaped():
    """② 정본 = 기록 · ④ 기록 꼴 — 정본을 고치고 판을 안 올리면 여기서 실패한다."""
    probs = GV.releases_problems(ROOT)
    assert not probs, "\n".join(probs)


def test_source_static_rules():
    """⑥ 정본 안 절대 import 없음, httpx 는 transport.py 함수 안에서만."""
    probs = GV.static_problems(ROOT / GV.ORIGIN_REL)
    assert not probs, "\n".join(probs)


def test_generation_tools_have_the_vendored_engine():
    """⑦ `generation_engine = true` 도구는 사본이 있어야 한다."""
    gen = GV.generation_tools(ROOT)
    assert gen, "generation_engine = true 를 선언한 도구가 없다"
    missing = [t for t in gen if t not in VENDORS]
    assert not missing, f"엔진 사본이 없는 생성 도구: {missing}"


def _files_of(d: Path) -> list[str]:
    return sorted(
        p.relative_to(d).as_posix()
        for p in d.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    )


def test_same_release_vendored_engines_are_byte_identical():
    """GE31 — **같은 판**인 두 도구의 엔진 사본은 서로 바이트 같다(판이 다르면 비교 대상이 아님 — 뒤처짐은 위 ③·⑤ 가 지킨다).

    전에는 rephrase·qagen 두 도구가 늘 같은 판이라 두 사본을 짝지어 비교했다. 도구별로 판이 갈릴 수 있게 되어(엔진 gc-10 — sftgen 에 이어 qagen) 판별로 묶어 같은 묶음 안을 비교한다.
    판마다 묶음 크기가 1 이면 비교할 쌍이 없을 뿐 — 짝이 하나라도 있는 판이 적어도 하나는 있어야(전부 갈라서 아무것도 비교 안 하는 일을 막음)."""
    by_version: dict[str, list[str]] = {}
    for t, d in sorted(VENDORS.items()):
        by_version.setdefault(json.loads((d / "VENDORED.json").read_text())["version"], []).append(
            t
        )
    pairs = [(v, ts) for v, ts in by_version.items() if len(ts) > 1]
    assert pairs, f"같은 판 사본 쌍이 하나도 없다 — {by_version}"
    for version, tools in pairs:
        base = VENDORS[tools[0]]
        for other in tools[1:]:
            o = VENDORS[other]
            assert _files_of(base) == _files_of(o), (version, tools[0], other)
            diff = [r for r in _files_of(base) if (base / r).read_bytes() != (o / r).read_bytes()]
            assert diff == [], (version, tools[0], other, diff)


def test_gencore_shim_is_byte_identical_in_rephrase_and_qagen():
    """GE31 — gencore.py 호환 껍데기는 판과 무관하게 rephrase·qagen 이 바이트 같다."""
    sa = ROOT / "tools/rephrase/src/pmodel_rephrase/gencore.py"
    sb = ROOT / "tools/qagen/src/pmodel_qagen/gencore.py"
    assert sa.read_bytes() == sb.read_bytes()


def test_lagging_copies_are_reported_not_failed(capsys):
    """⑤ 뒤처짐은 보고만 — 사본 판이 정본보다 낮은 도구 목록."""
    version, _ = GV.source_state(ROOT)
    lag = [
        t
        for t, d in VENDORS.items()
        if json.loads((d / "VENDORED.json").read_text())["version"] != version
    ]
    print(f"엔진 정본 {version} — 뒤처진 사본: {lag or '없음'}")  # noqa: T201 — 뒤처짐은 실패가 아니라 보고(§E7.1 ⑤)


# ── 음성 대조 — 일부러 망가뜨려 같은 검사가 실제로 잡는지(임시 사본에서)
@pytest.mark.parametrize("how", ["edit_body", "add_file", "drop_file", "edit_meta"])
def test_negative_control_integrity_catches_tampering(tmp_path, how):
    dst = tmp_path / "pmodel_gen"
    shutil.copytree(VENDORS["rephrase"], dst, ignore=shutil.ignore_patterns("__pycache__"))
    assert GV.integrity_problems(dst, "x") == []
    if how == "edit_body":
        p = dst / "canon.py"
        p.write_bytes(p.read_bytes() + "\n# 손으로 고침\n".encode())
    elif how == "add_file":
        (dst / "extra.py").write_text("x = 1\n", encoding="utf-8")
    elif how == "drop_file":
        (dst / "quotes.py").unlink()
    else:
        mp = dst / "VENDORED.json"
        mp.write_text(
            mp.read_text(encoding="utf-8").replace(
                '"version": "gc-', '"tree_digest": "0", "version": "gc-', 1
            ),
            encoding="utf-8",
        )
    assert GV.integrity_problems(dst, "x"), f"{how} 를 못 잡음"


def test_negative_control_source_edit_without_release_fails(tmp_path):
    """정본을 고치고 판을 안 올리면 `releases_problems` 가 실패한다(임시 저장소 사본)."""
    root = tmp_path / "repo"
    shutil.copytree(
        ROOT / GV.ORIGIN_REL, root / GV.ORIGIN_REL, ignore=shutil.ignore_patterns("__pycache__")
    )
    (root / "packages/pmodel-gen").mkdir(exist_ok=True)
    shutil.copy2(ROOT / GV.RELEASES_REL, root / GV.RELEASES_REL)
    assert GV.releases_problems(root) == []
    p = root / GV.ORIGIN_REL / "canon.py"
    p.write_bytes(p.read_bytes() + "\n# 정본만 고침\n".encode())
    probs = GV.releases_problems(root)
    assert probs and "정본 tree_digest" in probs[0]


# ───────────── 검증기 정본 `pmodel-verify` 의 판 고정 패키지 사본(엔진 설계 §E6·§E7.1 〔GE9〕) ─────────────
VENDORS_V = GV.vendor_dirs(ROOT, "verify")


def test_verify_package_has_a_vendored_copy_in_qagen():
    """왕복 일치 규칙(qa-roundtrip-1)을 쓰는 qagen 은 `_vendor/pmodel_verify` 사본이 있어야 한다."""
    assert "qagen" in VENDORS_V, "qagen 에 _vendor/pmodel_verify 사본이 없다"


@pytest.mark.parametrize("tool", sorted(VENDORS_V))
def test_verify_copy_integrity_and_is_the_recorded_release(tool):
    probs = (
        GV.integrity_problems(VENDORS_V[tool], tool, "verify")
        + GV.copy_vs_release_problems(ROOT, VENDORS_V[tool], tool, "verify")
        + GV.source_matches_copy_problems(ROOT, VENDORS_V[tool], tool, "verify")
    )
    assert not probs, "\n".join(probs)


def test_verify_source_equals_recorded_release_and_is_stdlib_only():
    probs = GV.releases_problems(ROOT, "verify")
    assert not probs, "\n".join(probs)
    probs = GV.static_problems(ROOT / GV.PKGS["verify"]["origin"])
    assert not probs, "\n".join(probs)


def test_negative_control_verify_source_edit_without_release_fails(tmp_path):
    root = tmp_path / "repo"
    o = GV.PKGS["verify"]["origin"]
    shutil.copytree(ROOT / o, root / o, ignore=shutil.ignore_patterns("__pycache__"))
    (root / "packages/pmodel-verify").mkdir(exist_ok=True)
    shutil.copy2(ROOT / GV.PKGS["verify"]["releases"], root / GV.PKGS["verify"]["releases"])
    assert GV.releases_problems(root, "verify") == []
    p = root / o / "qa_roundtrip.py"
    p.write_bytes(p.read_bytes() + "\n# 정본만 고침\n".encode())
    probs = GV.releases_problems(root, "verify")
    assert probs and "정본 tree_digest" in probs[0] and "VERIFY_VERSION" in probs[0]
