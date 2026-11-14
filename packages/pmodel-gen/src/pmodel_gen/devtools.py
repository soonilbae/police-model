# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 개발 명령의 사람용 출력
"""개발 명령(엔진 설계 §E7.2) — 정본 → 도구 안 기계 사본 동기화·검사·판 기록. **사본에 싣지 않는다**(이 파일은 사본 대상이 아님).

    python -m pmodel_gen.devtools vendor sync    --tool <도구> [--verify]
    python -m pmodel_gen.devtools vendor check   [--tool <도구>]
    python -m pmodel_gen.devtools vendor status
    python -m pmodel_gen.devtools vendor release

개발 시점의 소스 작업 명령이다(데이터 산출을 내는 단계 실행이 아님 — §E7.2 〔GE20〕). 표준 라이브러리만 쓴다.

사본 규칙: 사본 대상 = `src/pmodel_gen/` 의 `.py` 가운데 `devtools.py`·`testing/` 을 뺀 전부. 사본 파일 = 머리 두 줄(`# vendored from: <원본 경로>` ·
`# sha256: <원본 바이트 sha256>`) + 원본 바이트. 사본 폴더의 `VENDORED.json` = {origin, version, files{상대 경로: sha256}, tree_digest}.
`tree_digest` = sha256(canonical({상대 경로: 원본 sha256})). 판별 바이트 기록 `RELEASES.json` = {"gc-N": tree_digest} — 덧붙이기만.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ORIGIN_REL = "packages/pmodel-gen/src/pmodel_gen"
RELEASES_REL = "packages/pmodel-gen/RELEASES.json"
EXCLUDE_FILES = {"devtools.py"}
EXCLUDE_DIRS = {"testing", "__pycache__"}
_HEAD1 = re.compile(rb"^# vendored from: (\S+)\n")
_HEAD2 = re.compile(rb"^# sha256: ([0-9a-f]{64})\n")
_VERSION = re.compile(r'^GENCORE_VERSION\s*=\s*"(gc-\d+)"', re.M)
_REL_NAME = re.compile(r"^gc-(\d+)$")


def repo_root(start: Path | None = None) -> Path:
    here = (start or Path(__file__)).resolve()
    for d in (here, *here.parents):
        if (d / "pmodel.toml.example").is_file() and (d / "pyproject.toml").is_file():
            return d
    raise RuntimeError("저장소 루트를 찾지 못했다(pmodel.toml.example)")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def tree_digest(files: dict[str, str]) -> str:
    return sha(canonical(files).encode("utf-8"))


def source_files(src: Path) -> dict[str, bytes]:
    """사본 대상 — 상대 경로(posix) → 바이트."""
    out: dict[str, bytes] = {}
    for p in sorted(src.rglob("*.py")):
        rel = p.relative_to(src)
        if rel.name in EXCLUDE_FILES and len(rel.parts) == 1:
            continue
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        out[rel.as_posix()] = p.read_bytes()
    return out


def engine_version(src: Path) -> str:
    m = _VERSION.search((src / "__init__.py").read_text(encoding="utf-8"))
    if not m:
        raise RuntimeError("GENCORE_VERSION 을 찾지 못함")
    return m.group(1)


def source_state(root: Path) -> tuple[str, dict[str, str], str]:
    src = root / ORIGIN_REL
    shas = {rel: sha(b) for rel, b in source_files(src).items()}
    return engine_version(src), shas, tree_digest(shas)


def vendor_dir(root: Path, tool: str) -> Path:
    return root / "tools" / tool / "src" / f"pmodel_{tool}" / "_vendor" / "pmodel_gen"


def sync(root: Path, tool: str) -> list[str]:
    """정본을 그 도구 `_vendor/pmodel_gen` 으로 복사. 옛 사본의 남는 파일은 지운다. 바뀐 파일 목록을 돌려줌."""
    src = root / ORIGIN_REL
    version, shas, digest = source_state(root)
    dst = vendor_dir(root, tool)
    dst.mkdir(parents=True, exist_ok=True)
    changed: list[str] = []
    files = source_files(src)
    for rel, body in files.items():
        data = f"# vendored from: {ORIGIN_REL}/{rel}\n# sha256: {shas[rel]}\n".encode() + body
        p = dst / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.is_file() or p.read_bytes() != data:
            p.write_bytes(data)
            changed.append(rel)
    for p in sorted(dst.rglob("*.py")):
        rel = p.relative_to(dst).as_posix()
        if rel not in files:
            p.unlink()
            changed.append(f"-{rel}")
    for d in sorted((x for x in dst.rglob("*") if x.is_dir()), reverse=True):
        if d.name != "__pycache__" and not any(d.iterdir()):
            d.rmdir()
    meta = {"origin": ORIGIN_REL, "version": version, "files": shas, "tree_digest": digest}
    text = json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    mp = dst / "VENDORED.json"
    if not mp.is_file() or mp.read_text(encoding="utf-8") != text:
        mp.write_text(text, encoding="utf-8")
        changed.append("VENDORED.json")
    return changed


def read_releases(root: Path) -> dict[str, str]:
    p = root / RELEASES_REL
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def check_releases(releases: dict[str, str]) -> list[str]:
    """기록 덧붙이기 규칙 — 판 이름 gc-<정수>·정수가 1 부터가 아니라 처음 행 이후 빈틈없이 오름·값이 sha256 꼴."""
    probs: list[str] = []
    nums: list[int] = []
    for k, v in releases.items():
        m = _REL_NAME.match(k)
        if not m:
            probs.append(f"RELEASES.json: 판 이름 {k!r} 이 gc-<정수> 꼴이 아님")
            continue
        nums.append(int(m.group(1)))
        if not re.fullmatch(r"[0-9a-f]{64}", str(v)):
            probs.append(f"RELEASES.json: {k} 의 값이 sha256 꼴이 아님")
    if nums and sorted(nums) != list(range(min(nums), min(nums) + len(nums))):
        probs.append(f"RELEASES.json: 판 번호가 빈틈없이 오르지 않음 {sorted(nums)}")
    return probs


def check(root: Path, tool: str) -> list[str]:
    """§E7.1 1·3 — 사본 무결성, 사본 = 그 판의 기록. (정본 = 기록 2·정적 4·6 은 시험이 본다.)"""
    probs: list[str] = []
    dst = vendor_dir(root, tool)
    mp = dst / "VENDORED.json"
    if not mp.is_file():
        return [f"{tool}: 사본 폴더에 VENDORED.json 이 없음({dst})"]
    meta = json.loads(mp.read_text(encoding="utf-8"))
    files: dict[str, str] = meta.get("files", {})
    have = {
        p.relative_to(dst).as_posix() for p in dst.rglob("*.py") if "__pycache__" not in p.parts
    }
    if have != set(files):
        probs.append(
            f"{tool}: 파일 집합이 VENDORED.json 과 다름 — 남는 {sorted(have - set(files))} · 빠진 {sorted(set(files) - have)}"
        )
    bodies: dict[str, str] = {}
    for rel in sorted(have & set(files)):
        data = (dst / rel).read_bytes()
        m1 = _HEAD1.match(data)
        if not m1:
            probs.append(f"{tool}/{rel}: 첫 줄이 `# vendored from:` 이 아님")
            continue
        if m1.group(1).decode() != f"{ORIGIN_REL}/{rel}":
            probs.append(f"{tool}/{rel}: 원본 경로가 {m1.group(1).decode()!r}")
        rest = data[m1.end() :]
        m2 = _HEAD2.match(rest)
        if not m2:
            probs.append(f"{tool}/{rel}: 둘째 줄이 `# sha256:` 이 아님")
            continue
        body = rest[m2.end() :]
        bodies[rel] = sha(body)
        if bodies[rel] != m2.group(1).decode():
            probs.append(f"{tool}/{rel}: 본문 sha256 ≠ 머리 sha256(사본을 손으로 고침)")
        if bodies[rel] != files[rel]:
            probs.append(f"{tool}/{rel}: 본문 sha256 ≠ VENDORED.json")
    if tree_digest(bodies) != meta.get("tree_digest") and not probs:
        probs.append(f"{tool}: tree_digest 가 사본 몸들로 다시 센 값과 다름")
    rel_row = read_releases(root).get(str(meta.get("version")))
    if rel_row is None:
        probs.append(f"{tool}: RELEASES.json 에 판 {meta.get('version')} 행이 없음")
    elif rel_row != meta.get("tree_digest"):
        probs.append(f"{tool}: 사본 tree_digest ≠ RELEASES[{meta.get('version')}]")
    return probs


def tools_with_vendor(root: Path) -> list[str]:
    return sorted(
        p.parents[4].name for p in root.glob("tools/*/src/*/_vendor/pmodel_gen/VENDORED.json")
    )


def release(root: Path) -> str:
    version, _shas, digest = source_state(root)
    rel = read_releases(root)
    if version in rel:
        if rel[version] != digest:
            raise SystemExit(
                f"판 {version} 은 이미 기록돼 있고 바이트가 다릅니다(정본을 고쳤으면 GENCORE_VERSION 을 올리십시오)"
            )
        return f"{version}: 이미 기록됨"
    rel[version] = digest
    (root / RELEASES_REL).write_text(
        json.dumps(rel, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return f"{version}: {digest[:12]}… 기록"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pmodel_gen.devtools")
    sub = ap.add_subparsers(dest="group", required=True)
    v = sub.add_parser("vendor")
    vs = v.add_subparsers(dest="cmd", required=True)
    s = vs.add_parser("sync")
    s.add_argument("--tool", required=True)
    s.add_argument("--verify", action="store_true")
    c = vs.add_parser("check")
    c.add_argument("--tool")
    vs.add_parser("status")
    vs.add_parser("release")
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    root = repo_root()
    if a.cmd == "sync":
        ch = sync(root, a.tool)
        print(f"{a.tool}: 사본 갱신 {len(ch)}건" + (f" — {', '.join(ch[:6])}…" if ch else ""))
        if a.verify:
            probs = check(root, a.tool)
            for x in probs:
                print("  ✗", x)
            return 1 if probs else 0
        return 0
    if a.cmd == "check":
        tools = [a.tool] if a.tool else tools_with_vendor(root)
        probs = check_releases(read_releases(root))
        for t in tools:
            probs += check(root, t)
        for x in probs:
            print("✗", x)
        print(f"사본 검사 {len(tools)}개 도구 — 문제 {len(probs)}건")
        return 1 if probs else 0
    if a.cmd == "status":
        version, shas, digest = source_state(root)
        print(f"정본 {version} tree {digest[:12]}… 파일 {len(shas)}개")
        for t in tools_with_vendor(root):
            meta = json.loads((vendor_dir(root, t) / "VENDORED.json").read_text(encoding="utf-8"))
            diff = sum(1 for k, h in shas.items() if meta["files"].get(k) != h) + sum(
                1 for k in meta["files"] if k not in shas
            )
            tag = "정본과 같음" if diff == 0 else f"정본과 다른 파일 {diff}개(뒤처짐 — 실패 아님)"
            print(f"  {t}: {meta['version']} {tag}")
        return 0
    print(release(root))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
