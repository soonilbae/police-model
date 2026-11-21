# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 개발 명령의 사람용 출력
"""개발 명령(엔진 설계 §E7.2) — 정본 → 도구 안 기계 사본 동기화·검사·판 기록, 묶음 뽑기. **사본에 싣지 않는다**(이 파일은 사본 대상이 아님).

    python -m pmodel_gen.devtools vendor sync    --tool <도구> [--package gen|verify] [--verify]
    python -m pmodel_gen.devtools vendor check   [--tool <도구>] [--package gen|verify]
    python -m pmodel_gen.devtools vendor status
    python -m pmodel_gen.devtools vendor release [--package gen|verify]
    python -m pmodel_gen.devtools pack extract   --from <장부 폴더> --tool <도구> [--names 최종도구=파일이름,…]

개발 시점의 소스 작업 명령이다(데이터 산출을 내는 단계 실행이 아님 — §E7.2 〔GE20〕). 표준 라이브러리만 쓴다(`pack extract` 의 장부 읽기만 zstandard).

사본 규칙: 사본 대상 = 정본 `src/<패키지>/` 의 `.py` 가운데 `devtools.py`·`testing/` 을 뺀 전부. 사본 파일 = 머리 두 줄(`# vendored from: <원본 경로>` ·
`# sha256: <원본 바이트 sha256>`) + 원본 바이트. 사본 폴더의 `VENDORED.json` = {origin, version, files{상대 경로: sha256}, tree_digest}.
`tree_digest` = sha256(canonical({상대 경로: 원본 sha256})). 판별 바이트 기록 `RELEASES.json` = {"<접두>-N": tree_digest} — 덧붙이기만.
두 패키지: `gen`(생성 엔진 `pmodel_gen`, 판 `GENCORE_VERSION` = `gc-N`) · `verify`(검증기 정본 `pmodel_verify`, 판 `VERIFY_VERSION` = `vf-N`).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Pkg:
    """사본이 되는 정본 패키지 하나."""

    key: str  # gen | verify
    mod: str  # pmodel_gen | pmodel_verify
    origin: str  # 저장소 기준 정본 src 경로
    releases: str  # 저장소 기준 판별 바이트 기록
    version_var: str  # __init__.py 의 판 상수 이름
    prefix: str  # 판 이름 접두(gc | vf | tr)

    @property
    def version_re(self) -> re.Pattern[str]:
        return re.compile(rf'^{self.version_var}\s*=\s*"({self.prefix}-\d+)"', re.M)

    @property
    def rel_name(self) -> re.Pattern[str]:
        return re.compile(rf"^{self.prefix}-(\d+)$")


PACKAGES = {
    "gen": Pkg(
        "gen",
        "pmodel_gen",
        "packages/pmodel-gen/src/pmodel_gen",
        "packages/pmodel-gen/RELEASES.json",
        "GENCORE_VERSION",
        "gc",
    ),
    "verify": Pkg(
        "verify",
        "pmodel_verify",
        "packages/pmodel-verify/src/pmodel_verify",
        "packages/pmodel-verify/RELEASES.json",
        "VERIFY_VERSION",
        "vf",
    ),
    # 공용 학습 엔진(docs/tools/sft.md §17 — 첫 판 tr-1, sft 구현 회차 S1). 같은 사본 규칙(머리 두 줄 + 원본 바이트 · VENDORED.json · RELEASES.json)
    "train": Pkg(
        "train",
        "pmodel_train",
        "packages/pmodel-train/src/pmodel_train",
        "packages/pmodel-train/RELEASES.json",
        "TRAIN_VERSION",
        "tr",
    ),
}
ORIGIN_REL = PACKAGES["gen"].origin
RELEASES_REL = PACKAGES["gen"].releases
EXCLUDE_FILES = {"devtools.py"}
EXCLUDE_DIRS = {"testing", "__pycache__"}
_HEAD1 = re.compile(rb"^# vendored from: (\S+)\n")
_HEAD2 = re.compile(rb"^# sha256: ([0-9a-f]{64})\n")


def pkg_of(name: str | Pkg) -> Pkg:
    return name if isinstance(name, Pkg) else PACKAGES[name]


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


def engine_version(src: Path, pkg: str | Pkg = "gen") -> str:
    p = pkg_of(pkg)
    m = p.version_re.search((src / "__init__.py").read_text(encoding="utf-8"))
    if not m:
        raise RuntimeError(f"{p.version_var} 을 찾지 못함")
    return m.group(1)


def source_state(root: Path, pkg: str | Pkg = "gen") -> tuple[str, dict[str, str], str]:
    p = pkg_of(pkg)
    src = root / p.origin
    shas = {rel: sha(b) for rel, b in source_files(src).items()}
    return engine_version(src, p), shas, tree_digest(shas)


def vendor_dir(root: Path, tool: str, pkg: str | Pkg = "gen") -> Path:
    return root / "tools" / tool / "src" / f"pmodel_{tool}" / "_vendor" / pkg_of(pkg).mod


def sync(root: Path, tool: str, pkg: str | Pkg = "gen") -> list[str]:
    """정본을 그 도구 `_vendor/<패키지>` 로 복사. 옛 사본의 남는 파일은 지운다. 바뀐 파일 목록을 돌려줌."""
    p = pkg_of(pkg)
    src = root / p.origin
    version, shas, digest = source_state(root, p)
    dst = vendor_dir(root, tool, p)
    dst.mkdir(parents=True, exist_ok=True)
    changed: list[str] = []
    files = source_files(src)
    for rel, body in files.items():
        data = f"# vendored from: {p.origin}/{rel}\n# sha256: {shas[rel]}\n".encode() + body
        f = dst / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        if not f.is_file() or f.read_bytes() != data:
            f.write_bytes(data)
            changed.append(rel)
    for f in sorted(dst.rglob("*.py")):
        rel = f.relative_to(dst).as_posix()
        if rel not in files:
            f.unlink()
            changed.append(f"-{rel}")
    for d in sorted((x for x in dst.rglob("*") if x.is_dir()), reverse=True):
        if d.name != "__pycache__" and not any(d.iterdir()):
            d.rmdir()
    meta = {"origin": p.origin, "version": version, "files": shas, "tree_digest": digest}
    text = json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    mp = dst / "VENDORED.json"
    if not mp.is_file() or mp.read_text(encoding="utf-8") != text:
        mp.write_text(text, encoding="utf-8")
        changed.append("VENDORED.json")
    return changed


def read_releases(root: Path, pkg: str | Pkg = "gen") -> dict[str, str]:
    p = root / pkg_of(pkg).releases
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def check_releases(releases: dict[str, str], pkg: str | Pkg = "gen") -> list[str]:
    """기록 덧붙이기 규칙 — 판 이름 <접두>-<정수>·정수가 처음 행 이후 빈틈없이 오름·값이 sha256 꼴."""
    pk = pkg_of(pkg)
    probs: list[str] = []
    nums: list[int] = []
    for k, v in releases.items():
        m = pk.rel_name.match(k)
        if not m:
            probs.append(f"RELEASES.json: 판 이름 {k!r} 이 {pk.prefix}-<정수> 꼴이 아님")
            continue
        nums.append(int(m.group(1)))
        if not re.fullmatch(r"[0-9a-f]{64}", str(v)):
            probs.append(f"RELEASES.json: {k} 의 값이 sha256 꼴이 아님")
    if nums and sorted(nums) != list(range(min(nums), min(nums) + len(nums))):
        probs.append(f"RELEASES.json: 판 번호가 빈틈없이 오르지 않음 {sorted(nums)}")
    return probs


def check(root: Path, tool: str, pkg: str | Pkg = "gen") -> list[str]:
    """§E7.1 1·3 — 사본 무결성, 사본 = 그 판의 기록. (정본 = 기록 2·정적 4·6 은 시험이 본다.)"""
    pk = pkg_of(pkg)
    label = f"{tool}/{pk.mod}"
    probs: list[str] = []
    dst = vendor_dir(root, tool, pk)
    mp = dst / "VENDORED.json"
    if not mp.is_file():
        return [f"{label}: 사본 폴더에 VENDORED.json 이 없음({dst})"]
    meta = json.loads(mp.read_text(encoding="utf-8"))
    files: dict[str, str] = meta.get("files", {})
    have = {
        x.relative_to(dst).as_posix() for x in dst.rglob("*.py") if "__pycache__" not in x.parts
    }
    if have != set(files):
        probs.append(
            f"{label}: 파일 집합이 VENDORED.json 과 다름 — 남는 {sorted(have - set(files))} · 빠진 {sorted(set(files) - have)}"
        )
    bodies: dict[str, str] = {}
    for rel in sorted(have & set(files)):
        data = (dst / rel).read_bytes()
        m1 = _HEAD1.match(data)
        if not m1:
            probs.append(f"{label}/{rel}: 첫 줄이 `# vendored from:` 이 아님")
            continue
        if m1.group(1).decode() != f"{pk.origin}/{rel}":
            probs.append(f"{label}/{rel}: 원본 경로가 {m1.group(1).decode()!r}")
        rest = data[m1.end() :]
        m2 = _HEAD2.match(rest)
        if not m2:
            probs.append(f"{label}/{rel}: 둘째 줄이 `# sha256:` 이 아님")
            continue
        body = rest[m2.end() :]
        bodies[rel] = sha(body)
        if bodies[rel] != m2.group(1).decode():
            probs.append(f"{label}/{rel}: 본문 sha256 ≠ 머리 sha256(사본을 손으로 고침)")
        if bodies[rel] != files[rel]:
            probs.append(f"{label}/{rel}: 본문 sha256 ≠ VENDORED.json")
    if tree_digest(bodies) != meta.get("tree_digest") and not probs:
        probs.append(f"{label}: tree_digest 가 사본 몸들로 다시 센 값과 다름")
    rel_row = read_releases(root, pk).get(str(meta.get("version")))
    if rel_row is None:
        probs.append(f"{label}: RELEASES.json 에 판 {meta.get('version')} 행이 없음")
    elif rel_row != meta.get("tree_digest"):
        probs.append(f"{label}: 사본 tree_digest ≠ RELEASES[{meta.get('version')}]")
    return probs


def tools_with_vendor(root: Path, pkg: str | Pkg = "gen") -> list[str]:
    mod = pkg_of(pkg).mod
    return sorted(
        p.parents[4].name for p in root.glob(f"tools/*/src/*/_vendor/{mod}/VENDORED.json")
    )


def release(root: Path, pkg: str | Pkg = "gen") -> str:
    pk = pkg_of(pkg)
    version, _shas, digest = source_state(root, pk)
    rel = read_releases(root, pk)
    if version in rel:
        if rel[version] != digest:
            raise SystemExit(
                f"판 {version} 은 이미 기록돼 있고 바이트가 다릅니다(정본을 고쳤으면 {pk.version_var} 을 올리십시오)"
            )
        return f"{version}: 이미 기록됨"
    rel[version] = digest
    (root / pk.releases).write_text(
        json.dumps(rel, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return f"{version}: {digest[:12]}… 기록"


# ───────────────────────────── 묶음 뽑기(§E9.4 〔GE26〕) ─────────────────────────────


def _snake(name: str) -> str:
    base = name[:-3] if name.endswith("Out") else name
    return re.sub(r"(?<!^)(?=[A-Z])", "_", base).lower()


def extract_pack(
    ledger_dir: Path, pack_dir: Path, tool: str, names: dict[str, str] | None = None
) -> dict[str, object]:
    """기준 장부 호출 기록의 요청에서 LLM 도구 정의(`tools/<이름>.json`)와 최종 답 스키마(`schemas/<이름>.schema.json`)를 **바이트 그대로의 값**으로 뽑는다.

    최종 답 도구 = 도구 목록의 마지막(엔진이 `[도구들…, 최종]` 으로 지음) 또는 구조 출력 `response_format` 의 이름. 같은 이름이 요청마다 다르면 실패(손으로 다시 쓰지 않는다). 이미 있는 묶음 파일은 덮지 않고 canonical 같음으로 대조만 한다."""
    import zstandard  # noqa: PLC0415

    names = names or {}
    tools: dict[str, dict[str, object]] = {}
    finals: dict[str, object] = {}
    n_calls = 0
    for shard in sorted((ledger_dir / "calls").glob("*.jsonl.zst")):
        with open(shard, "rb") as f:
            data = zstandard.ZstdDecompressor().stream_reader(f).read().decode("utf-8")
        for line in data.splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get("unit_id") is None:  # 끝점 0번 검사 호출(엔진 내장 — 묶음 자료가 아님)
                continue
            req = rec["request"]
            n_calls += 1
            tl = req.get("tools") or []
            for i, t in enumerate(tl):
                fn = t["function"]
                is_final = i == len(tl) - 1
                if is_final:
                    prev = finals.setdefault(fn["name"], fn["parameters"])
                    if prev != fn["parameters"]:
                        raise SystemExit(f"최종 답 도구 {fn['name']} 의 스키마가 호출마다 다름")
                else:
                    prev = tools.setdefault(
                        fn["name"],
                        {
                            "name": fn["name"],
                            "description": fn["description"],
                            "parameters": fn["parameters"],
                        },
                    )
                    if prev != {
                        "name": fn["name"],
                        "description": fn["description"],
                        "parameters": fn["parameters"],
                    }:
                        raise SystemExit(f"도구 {fn['name']} 의 정의가 호출마다 다름")
            rf = req.get("response_format")
            if rf:
                js = rf["json_schema"]
                prev = finals.setdefault(js["name"], js["schema"])
                if prev != js["schema"]:
                    raise SystemExit(f"구조 출력 {js['name']} 의 스키마가 호출마다 다름")
    (pack_dir / "tools").mkdir(parents=True, exist_ok=True)
    (pack_dir / "schemas").mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    same: list[str] = []
    mismatch: list[str] = []
    todo = [(f"tools/{nm}.json", obj) for nm, obj in sorted(tools.items())] + [
        (f"schemas/{names.get(nm, _snake(nm))}.schema.json", obj)
        for nm, obj in sorted(finals.items())
    ]
    for rel, obj in todo:
        p = pack_dir / rel
        if p.is_file():  # 이미 있는 파일은 덮지 않고 대조만 — 장부는 키를 정렬해 저장하므로 속성 순서(구조 출력의 뜻)를 잃은 값으로 덮으면 안 됨
            (
                same
                if canonical(json.loads(p.read_text(encoding="utf-8"))) == canonical(obj)
                else mismatch
            ).append(rel)
            continue
        p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written.append(rel)
    cid = json.loads((ledger_dir / "manifest.json").read_text(encoding="utf-8")).get("content_id")
    info = {
        "tool": tool,
        "content_id": cid,
        "calls": n_calls,
        "same_as_ledger": same,
        "differs_from_ledger": mismatch,
        "note": "새로 쓴 파일의 키 순서는 정렬이다 — 구조 출력은 속성 순서가 뜻을 가지므로 코드 값 순서로 고쳐 쓸 것",
    }
    py = pack_dir / "pack.yaml"
    if py.is_file():
        text = py.read_text(encoding="utf-8")
        line = f'extracted_from: {{tool: {tool}, content_id: "{cid}", calls: {n_calls}}}'
        if re.search(r"^extracted_from:.*$", text, re.M):
            py.write_text(re.sub(r"^extracted_from:.*$", line, text, flags=re.M), encoding="utf-8")
    return {"written": written, **info}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pmodel_gen.devtools")
    sub = ap.add_subparsers(dest="group", required=True)
    v = sub.add_parser("vendor")
    vs = v.add_subparsers(dest="cmd", required=True)
    s = vs.add_parser("sync")
    s.add_argument("--tool", required=True)
    s.add_argument("--package", default="gen", choices=list(PACKAGES))
    s.add_argument("--verify", action="store_true")
    c = vs.add_parser("check")
    c.add_argument("--tool")
    c.add_argument("--package", default=None, choices=list(PACKAGES))
    vs.add_parser("status")
    r = vs.add_parser("release")
    r.add_argument("--package", default="gen", choices=list(PACKAGES))
    pk = sub.add_parser("pack")
    pks = pk.add_subparsers(dest="cmd", required=True)
    ex = pks.add_parser("extract")
    ex.add_argument("--from", dest="src", required=True)
    ex.add_argument("--tool", required=True)
    ex.add_argument("--names", default="")
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    root = repo_root()
    if a.group == "pack":
        nm = dict(x.split("=", 1) for x in a.names.split(",") if x)
        res = extract_pack(Path(a.src), root / "tools" / a.tool / "pack", a.tool, nm)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    if a.cmd == "sync":
        ch = sync(root, a.tool, a.package)
        print(
            f"{a.tool}/{a.package}: 사본 갱신 {len(ch)}건"
            + (f" — {', '.join(ch[:6])}…" if ch else "")
        )
        if a.verify:
            probs = check(root, a.tool, a.package)
            for x in probs:
                print("  ✗", x)
            return 1 if probs else 0
        return 0
    if a.cmd == "check":
        probs: list[str] = []
        n = 0
        for key in [a.package] if a.package else list(PACKAGES):
            probs += check_releases(read_releases(root, key), key)
            for t in [a.tool] if a.tool else tools_with_vendor(root, key):
                probs += check(root, t, key)
                n += 1
        for x in probs:
            print("✗", x)
        print(f"사본 검사 {n}건 — 문제 {len(probs)}건")
        return 1 if probs else 0
    if a.cmd == "status":
        for key, pkg in PACKAGES.items():
            if not (root / pkg.origin).is_dir():
                continue
            version, shas, digest = source_state(root, key)
            print(f"[{key}] 정본 {version} tree {digest[:12]}… 파일 {len(shas)}개")
            for t in tools_with_vendor(root, key):
                meta = json.loads(
                    (vendor_dir(root, t, key) / "VENDORED.json").read_text(encoding="utf-8")
                )
                diff = sum(1 for k, h in shas.items() if meta["files"].get(k) != h) + sum(
                    1 for k in meta["files"] if k not in shas
                )
                tag = (
                    "정본과 같음" if diff == 0 else f"정본과 다른 파일 {diff}개(뒤처짐 — 실패 아님)"
                )
                print(f"  {t}: {meta['version']} {tag}")
        return 0
    print(release(root, a.package))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
