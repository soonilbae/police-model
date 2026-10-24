# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 제품·무거운 모듈은 시험 안에서 늦게 import(수집만으로 실패하지 않게), print 는 음성 대조 출력 증거
"""vendored manifest 동일성과 도구 독립성(docs/tools/spine.md §3, 설계 §2.3 규칙 1)."""

from __future__ import annotations

from pathlib import Path

import pytest
from pmodel_testing import repo, static, vendor

ROOT = repo.find_root(Path(__file__))
TOOLS = repo.tool_dirs(ROOT)


def _deps(td: Path) -> list[str]:
    return static.dep_names(
        repo.load_toml(td / "pyproject.toml").get("project", {}).get("dependencies", [])
    )


@pytest.mark.parametrize("td", TOOLS, ids=lambda p: p.name)
def test_tool_without_core_dep_has_vendored_manifest(td):
    """pmodel-core 를 의존하지 않는 도구는 manifest 를 쓰려면 _vendor/manifest.py 복사본이 있어야 한다."""
    if "pmodel-core" in _deps(td):
        pytest.skip("pmodel-core 를 의존하는 도구")
    hits = list((td / "src").glob("*/_vendor/manifest.py"))
    assert hits, f"{td.name}: pmodel-core 의존이 없는데 src/*/_vendor/manifest.py 가 없다"


@pytest.mark.parametrize(
    "copy",
    vendor.find_vendored(ROOT) or [None],
    ids=lambda p: str(p.relative_to(ROOT)) if p else "none",
)
def test_vendored_manifest_identical(copy):
    if copy is None:
        pytest.fail("vendored manifest.py 가 하나도 없다(tools/*/src/*/_vendor/manifest.py)")
    probs = vendor.check_vendored(copy, ROOT)
    assert not probs, "\n".join(probs)


def test_ingest_does_not_import_pmodel_core():
    hits = static.forbidden_imports(ROOT / "tools/ingest/src", "pmodel_core")
    assert not hits, "ingest 가 pmodel_core 를 참조한다(설계 §2.3 규칙 1):\n" + "\n".join(hits)


def test_ingest_pyproject_has_no_core_dep():
    deps = _deps(ROOT / "tools/ingest")
    assert "pmodel-core" not in deps, f"tools/ingest/pyproject.toml 의존에 pmodel-core: {deps}"
    srcs = (
        repo.load_toml(ROOT / "tools/ingest/pyproject.toml")
        .get("tool", {})
        .get("uv", {})
        .get("sources", {})
    )
    assert "pmodel-core" not in srcs, "tools/ingest/pyproject.toml [tool.uv.sources] 에 pmodel-core"


def test_vendored_manifest_is_stdlib_only():
    """복사본은 혼자 돌아야 한다(spine.md §3) — pmodel_core 의 다른 모듈·서드파티를 import 하지 않음."""
    import sys as _s

    std = set(_s.stdlib_module_names) | {"__future__"}
    probs = []
    for copy in vendor.find_vendored(ROOT):
        for ln, mod in static.imports_of(copy):
            if mod.split(".")[0] not in std:
                probs.append(f"{copy}:{ln}: {mod}")
    assert not probs, "\n".join(probs)


# ── vendor.py 확장(keyindex.py 사본)의 음성 대조 — spine.md §3, spine-builder 요청 ─────────────────────
def _fake_repo(tmp: Path) -> tuple[Path, Path]:
    """가짜 저장소 루트: spine 원본 두 파일 + 빈 도구 _vendor/."""
    import shutil

    for rel in vendor.VENDORABLE.values():
        (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, tmp / rel)
    v = tmp / "tools/x/src/pmodel_x/_vendor"
    v.mkdir(parents=True)
    return tmp, v


def _put(
    root: Path, v: Path, name: str, body: bytes | None = None, *, head_sha: str | None = None
) -> Path:
    import hashlib

    o = (root / vendor.VENDORABLE[name]).read_bytes()
    sha = head_sha or hashlib.sha256(o).hexdigest()
    p = v / name
    p.write_bytes(
        f"# vendored from: {vendor.VENDORABLE[name]}\n# sha256: {sha}\n".encode()
        + (o if body is None else body)
    )
    return p


def test_vendor_keyindex_copy_identical(tmp_path):
    root, v = _fake_repo(tmp_path)
    _put(root, v, "manifest.py")
    k = _put(root, v, "keyindex.py")
    assert (
        vendor.check_vendored(k, root) == []
        and vendor.check_vendored(v / "manifest.py", root) == []
    )
    assert sorted(p.name for p in vendor.find_vendored(root)) == ["keyindex.py", "manifest.py"]


def test_vendor_negative_keyindex_without_manifest(tmp_path):
    """keyindex.py 는 manifest 를 상대 import — 같은 _vendor/ 에 manifest.py 가 없으면 잡힌다."""
    root, v = _fake_repo(tmp_path)
    probs = vendor.check_vendored(_put(root, v, "keyindex.py"), root)
    print("음성 대조[manifest 없는 keyindex 사본] →", probs)
    assert len(probs) == 1 and "manifest.py 가 없다" in probs[0]


def test_vendor_negative_keyindex_body_diverged(tmp_path):
    """머리는 맞는데 본문을 고친 keyindex 사본 → 본문 sha 불일치로 잡힌다(머리만 보는 검사였다면 통과했을 것)."""
    root, v = _fake_repo(tmp_path)
    _put(root, v, "manifest.py")
    orig = (root / vendor.VENDORABLE["keyindex.py"]).read_bytes()
    body = orig + b"\n# local tweak\n"
    probs = vendor.check_vendored(_put(root, v, "keyindex.py", body), root)
    print("음성 대조[keyindex 본문 갈라짐] →", probs)
    assert len(probs) == 1 and "본문이 원본과 바이트 동일하지 않음" in probs[0]


def test_vendor_negative_keyindex_origin_moved_on(tmp_path):
    """원본 keyindex 를 고쳤는데 사본(머리·본문)을 갱신하지 않음 → 머리 sha·본문 sha 둘 다 잡힌다."""
    root, v = _fake_repo(tmp_path)
    _put(root, v, "manifest.py")
    k = _put(root, v, "keyindex.py")
    o = root / vendor.VENDORABLE["keyindex.py"]
    o.write_bytes(o.read_bytes() + b"\n# origin changed\n")
    probs = vendor.check_vendored(k, root)
    print("음성 대조[원본만 바뀜] →", probs)
    assert (
        len(probs) == 2
        and any("머리 sha256" in x for x in probs)
        and any("본문 sha256" in x for x in probs)
    )


def test_vendor_negative_unknown_file_and_wrong_origin(tmp_path):
    root, v = _fake_repo(tmp_path)
    (v / "config.py").write_text(
        "# vendored from: packages/pmodel-core/src/pmodel_core/config.py\n", encoding="utf-8"
    )
    assert (
        "복사해 쓸 수 있는 spine 파일이 아니다" in vendor.check_vendored(v / "config.py", root)[0]
    )
    _put(root, v, "manifest.py")
    k = _put(root, v, "keyindex.py")
    k.write_bytes(k.read_bytes().replace(b"pmodel_core/keyindex.py", b"pmodel_core/manifest.py", 1))
    probs = vendor.check_vendored(k, root)
    print("음성 대조[keyindex 사본 머리가 manifest 를 가리킴] →", probs)
    assert any("원본 경로" in x for x in probs)
