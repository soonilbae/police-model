# SPDX-License-Identifier: Apache-2.0
"""vendored manifest.py 동일성(docs/tools/spine.md §3).

복사본 = 머리 두 줄 + 원본 바이트 그대로:
    # vendored from: packages/pmodel-core/src/pmodel_core/manifest.py
    # sha256: <원본 파일 전체의 sha256 hex>
"""

from __future__ import annotations

import ast
import hashlib
import re
from pathlib import Path

ORIGIN_REL = "packages/pmodel-core/src/pmodel_core/manifest.py"
#: 도구가 `_vendor/` 에 복사해 쓸 수 있는 spine 파일(파일 이름 → 원본). keyindex.py 는 manifest.py 를 상대 import 하므로
#: 같은 `_vendor/` 에 manifest.py 가 함께 있어야 한다.
VENDORABLE = {
    "manifest.py": ORIGIN_REL,
    "keyindex.py": "packages/pmodel-core/src/pmodel_core/keyindex.py",
    "partial.py": "packages/pmodel-core/src/pmodel_core/partial.py",  # pdf2md 계약 판 1.3 — 부분 산출물(재개) 사본
}
_HEAD1 = re.compile(rb"^# vendored from: (\S+)\n")
_HEAD2 = re.compile(rb"^# sha256: ([0-9a-f]{64})\n")


def rules_version(src: bytes) -> object:
    """모듈 최상위 `MANIFEST_RULES_VERSION = <상수>` 값(AST 로 — import 하지 않는다)."""
    tree = ast.parse(src)
    for node in tree.body:
        targets = []
        if isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            targets = [node.target.id]
        if "MANIFEST_RULES_VERSION" in targets and node.value is not None:
            return ast.literal_eval(node.value)
    return None


def check_vendored(copy_path: Path, repo_root: Path) -> list[str]:
    """문제 목록(빈 목록 = 동일). 원본을 고쳤는데 복사본을 갱신하지 않으면 여기서 걸린다."""
    p: list[str] = []
    origin_rel = VENDORABLE.get(copy_path.name)
    if origin_rel is None:
        return [
            f"{copy_path}: 복사해 쓸 수 있는 spine 파일이 아니다(아는 것: {', '.join(VENDORABLE)})"
        ]
    if origin_rel != ORIGIN_REL and not (copy_path.parent / "manifest.py").is_file():
        p.append(f"{copy_path}: 같은 _vendor/ 에 manifest.py 가 없다(상대 import 대상)")
    origin = (repo_root / origin_rel).read_bytes()
    origin_sha = hashlib.sha256(origin).hexdigest()
    data = copy_path.read_bytes()
    m1 = _HEAD1.match(data)
    if not m1:
        return [f"{copy_path}: 첫 줄이 `# vendored from: <경로>` 가 아니다"]
    if m1.group(1).decode() != origin_rel:
        p.append(f"{copy_path}: 원본 경로 {m1.group(1).decode()!r} ≠ {origin_rel!r}")
    rest = data[m1.end() :]
    m2 = _HEAD2.match(rest)
    if not m2:
        return [*p, f"{copy_path}: 둘째 줄이 `# sha256: <64 hex>` 가 아니다"]
    head_sha = m2.group(1).decode()
    body = rest[m2.end() :]
    if head_sha != origin_sha:
        p.append(
            f"{copy_path}: 머리 sha256 {head_sha[:12]}… ≠ 현재 원본 {origin_sha[:12]}… (원본이 바뀌었는데 복사본 머리를 갱신하지 않음)"
        )
    body_sha = hashlib.sha256(body).hexdigest()
    if body_sha != origin_sha:
        p.append(
            f"{copy_path}: 머리를 뗀 본문 sha256 {body_sha[:12]}… ≠ 원본 {origin_sha[:12]}… (본문이 원본과 바이트 동일하지 않음)"
        )
    if origin_rel != ORIGIN_REL:
        return p
    rv_o, rv_c = rules_version(origin), rules_version(body)
    if rv_o is None:
        p.append(f"{ORIGIN_REL}: MANIFEST_RULES_VERSION 을 찾지 못함")
    if rv_c != rv_o:
        p.append(f"{copy_path}: MANIFEST_RULES_VERSION {rv_c!r} ≠ 원본 {rv_o!r}")
    return p


def find_vendored(repo_root: Path) -> list[Path]:
    return sorted(c for name in VENDORABLE for c in repo_root.glob(f"tools/*/src/*/_vendor/{name}"))
