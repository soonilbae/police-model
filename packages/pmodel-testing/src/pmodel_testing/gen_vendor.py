# SPDX-License-Identifier: Apache-2.0
"""생성 엔진 사본 동일성 검사기(엔진 설계 §E7.1 ①~④·⑥·⑦, GE31) — 제품 코드(엔진·도구)를 import 하지 않는 독립 오라클(stdlib 만).

정본 `packages/pmodel-gen/src/pmodel_gen/` ↔ 도구 안 기계 사본 `tools/<도구>/src/pmodel_<도구>/_vendor/pmodel_gen/` + 판별 바이트 기록 `RELEASES.json`.
사본 파일 = 머리 두 줄(`# vendored from: <원본 경로>`·`# sha256: <원본 바이트 sha256>`) + 원본 바이트. 사본 폴더의 `VENDORED.json` =
{origin, version, files{상대 경로: sha256}, tree_digest}. `tree_digest` = sha256(canonical({상대 경로: 원본 sha256})). 사본 대상 = `.py` 가운데 `devtools.py`·`testing/` 제외.
(같은 정의를 `pmodel_gen.devtools` 도 구현한다 — 두 구현이 갈라지면 이 검사가 실패한다.)
"""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from pathlib import Path

#: 사본이 되는 정본 패키지 둘 — `gen`(생성 엔진, 판 `gc-N`) · `verify`(검증기 정본, 판 `vf-N`). 함수의 `pkg` 인자 기본값은 `gen`(단계 1 호출 그대로).
PKGS = {
    "gen": {
        "mod": "pmodel_gen",
        "origin": "packages/pmodel-gen/src/pmodel_gen",
        "releases": "packages/pmodel-gen/RELEASES.json",
        "version_var": "GENCORE_VERSION",
        "prefix": "gc",
    },
    "verify": {
        "mod": "pmodel_verify",
        "origin": "packages/pmodel-verify/src/pmodel_verify",
        "releases": "packages/pmodel-verify/RELEASES.json",
        "version_var": "VERIFY_VERSION",
        "prefix": "vf",
    },
}
ORIGIN_REL = PKGS["gen"]["origin"]
RELEASES_REL = PKGS["gen"]["releases"]
EXCLUDE_FILES = {"devtools.py"}
EXCLUDE_DIRS = {"testing", "__pycache__"}
_HEAD1 = re.compile(rb"^# vendored from: (\S+)\n")
_HEAD2 = re.compile(rb"^# sha256: ([0-9a-f]{64})\n")


def _version_re(pkg: str = "gen") -> re.Pattern[str]:
    k = PKGS[pkg]
    return re.compile(rf'^{k["version_var"]}\s*=\s*"({k["prefix"]}-\d+)"', re.M)


def _rel_re(pkg: str = "gen") -> re.Pattern[str]:
    return re.compile(rf"^{PKGS[pkg]['prefix']}-(\d+)$")


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _tree(files: dict[str, str]) -> str:
    return _sha(
        json.dumps(files, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )


def source_files(src: Path) -> dict[str, bytes]:
    out: dict[str, bytes] = {}
    for p in sorted(src.rglob("*.py")):
        rel = p.relative_to(src)
        if len(rel.parts) == 1 and rel.name in EXCLUDE_FILES:
            continue
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        out[rel.as_posix()] = p.read_bytes()
    return out


def source_state(root: Path, pkg: str = "gen") -> tuple[str, str]:
    """(정본 판, 정본 tree_digest)."""
    src = root / PKGS[pkg]["origin"]
    m = _version_re(pkg).search((src / "__init__.py").read_text(encoding="utf-8"))
    version = m.group(1) if m else ""
    return version, _tree({k: _sha(v) for k, v in source_files(src).items()})


def releases(root: Path, pkg: str = "gen") -> dict[str, str]:
    p = root / PKGS[pkg]["releases"]
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def vendor_dirs(root: Path, pkg: str = "gen") -> dict[str, Path]:
    """사본 폴더가 있는 도구 → 폴더."""
    mod = PKGS[pkg]["mod"]
    return {
        p.parents[4].name: p.parent
        for p in sorted(root.glob(f"tools/*/src/*/_vendor/{mod}/VENDORED.json"))
    }


def generation_tools(root: Path) -> list[str]:
    """`[tool] generation_engine = true` 를 선언한 도구(= 사본이 있어야 하는 도구 — §E7.1 ⑦)."""
    out = []
    for p in sorted(root.glob("tools/*/tool.toml")):
        t = tomllib.loads(p.read_text(encoding="utf-8")).get("tool", {})
        if t.get("generation_engine") is True:
            out.append(p.parent.name)
    return out


def integrity_problems(dst: Path, name: str = "", pkg: str = "gen") -> list[str]:
    """§E7.1 ① — 사본 파일마다 몸 sha256 = 머리 sha256, 파일 집합 = VENDORED.json.files, tree_digest 재계산."""
    p: list[str] = []
    mp = dst / "VENDORED.json"
    if not mp.is_file():
        return [f"{name}: VENDORED.json 없음"]
    meta = json.loads(mp.read_text(encoding="utf-8"))
    files: dict[str, str] = meta.get("files", {})
    have = {
        x.relative_to(dst).as_posix() for x in dst.rglob("*.py") if "__pycache__" not in x.parts
    }
    if have != set(files):
        p.append(
            f"{name}: 파일 집합이 VENDORED.json 과 다름 — 남는 {sorted(have - set(files))} · 빠진 {sorted(set(files) - have)}"
        )
    bodies: dict[str, str] = {}
    for rel in sorted(have & set(files)):
        data = (dst / rel).read_bytes()
        m1 = _HEAD1.match(data)
        if not m1:
            p.append(f"{name}/{rel}: 첫 줄이 `# vendored from:` 이 아님")
            continue
        if m1.group(1).decode() != f"{PKGS[pkg]['origin']}/{rel}":
            p.append(f"{name}/{rel}: 원본 경로 {m1.group(1).decode()!r} 가 어긋남")
        rest = data[m1.end() :]
        m2 = _HEAD2.match(rest)
        if not m2:
            p.append(f"{name}/{rel}: 둘째 줄이 `# sha256:` 이 아님")
            continue
        body_sha = _sha(rest[m2.end() :])
        bodies[rel] = body_sha
        if body_sha != m2.group(1).decode():
            p.append(f"{name}/{rel}: 본문 sha256 ≠ 머리 sha256 — 사본을 손으로 고쳤다")
        if body_sha != files[rel]:
            p.append(f"{name}/{rel}: 본문 sha256 ≠ VENDORED.json")
    if not p and _tree(bodies) != meta.get("tree_digest"):
        p.append(f"{name}: tree_digest 가 사본 몸들로 다시 센 값과 다름")
    return p


def source_matches_copy_problems(
    root: Path, dst: Path, name: str = "", pkg: str = "gen"
) -> list[str]:
    """사본의 몸이 **지금 정본**과 같은 판일 때 그 판의 정본 바이트와 같은지(뒤처진 사본은 판 기록 대조 §E7.1 ③ 이 본다)."""
    meta = json.loads((dst / "VENDORED.json").read_text(encoding="utf-8"))
    version, digest = source_state(root, pkg)
    if meta.get("version") != version:
        return []
    if meta.get("tree_digest") != digest:
        return [f"{name}: 같은 판 {version} 인데 사본 tree_digest 가 정본과 다름 — 동기화 필요"]
    return []


def releases_problems(root: Path, pkg: str = "gen") -> list[str]:
    """§E7.1 ② ④ — 정본 = 기록(정본을 고치고 판을 안 올리면 실패) · 기록 덧붙이기 꼴."""
    p: list[str] = []
    rel = releases(root, pkg)
    nums = []
    for k, v in rel.items():
        m = _rel_re(pkg).match(k)
        if not m:
            p.append(f"RELEASES.json: 판 이름 {k!r} 이 {PKGS[pkg]['prefix']}-<정수> 꼴이 아님")
            continue
        nums.append(int(m.group(1)))
        if not re.fullmatch(r"[0-9a-f]{64}", str(v)):
            p.append(f"RELEASES.json: {k} 의 값이 sha256 꼴이 아님")
    if nums and sorted(nums) != list(range(min(nums), min(nums) + len(nums))):
        p.append(f"RELEASES.json: 판 번호가 빈틈없이 오르지 않음 {sorted(nums)}")
    version, digest = source_state(root, pkg)
    if rel.get(version) != digest:
        p.append(
            f"정본 tree_digest({digest[:12]}…) ≠ RELEASES[{version}]({str(rel.get(version))[:12]}…) — 정본을 고쳤으면 {PKGS[pkg]['version_var']} 을 올리고 `vendor release` 로 행을 더한다"
        )
    return p


def copy_vs_release_problems(root: Path, dst: Path, name: str = "", pkg: str = "gen") -> list[str]:
    """§E7.1 ③ — 사본 (판, tree_digest) 가 그 판의 RELEASES 행과 같음(뒤처진 사본도 기준이 있다)."""
    meta = json.loads((dst / "VENDORED.json").read_text(encoding="utf-8"))
    row = releases(root, pkg).get(str(meta.get("version")))
    if row is None:
        return [f"{name}: RELEASES.json 에 사본 판 {meta.get('version')} 행이 없음"]
    if row != meta.get("tree_digest"):
        return [f"{name}: 사본 tree_digest ≠ RELEASES[{meta.get('version')}]"]
    return []


_IMPORT = re.compile(r"^\s*(?:from|import)\s+(pmodel_gen|pmodel_core|pmodel_[a-z0-9]+)\b", re.M)


def static_problems(src: Path) -> list[str]:
    """§E7.1 ⑥ — 정본 안 절대 import `pmodel_gen`·`pmodel_core`·`pmodel_<도구>` 없음, `httpx` 는 transport.py 의 함수 안에서만."""
    p: list[str] = []
    for rel, body in source_files(src).items():
        text = body.decode("utf-8")
        for m in _IMPORT.finditer(text):
            p.append(f"{rel}: 절대 import {m.group(1)} — 엔진은 상대 import 만 쓴다")
        for m in re.finditer(r"^(\s*)(?:from|import)\s+httpx\b", text, re.M):
            if rel != "transport.py" or not m.group(1):
                p.append(
                    f"{rel}: httpx 를 {'모듈 맨 위에서' if not m.group(1) else '허용 밖 모듈에서'} import (transport.py 함수 안에서만)"
                )
    return p
