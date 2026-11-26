# vendored from: packages/pmodel-core/src/pmodel_core/keyindex.py
# sha256: 2f56987209de5539f2dcc4fbc8beaf7c33ba7ceff8cd16a837846a93f393416a
"""캐시 키 포인터 `output/_index/by-key/<derivation_key hex>` (설계 §6.3 「content_id 하나에 derivation_key 가 여럿일 때」, §7 산출물 저장소).

도구 코드·판이 바뀐 실행이 이미 있는 산출물과 같은 내용을 내면 commit 은 그 자리를 그대로 두므로(manifest 의
`derivation_key` = 처음 만든 실행의 키), manifest 만 훑는 조회는 새 키로 다시 돌 때마다 놓치고 다시 만든다.
포인터가 새 키 → 그 산출물을 이어 준다.

- `_index` 는 산출물이 아니다: manifest·content_id 가 없고, 지워도 된다. 지우면 manifest 의 키는 훑기로 다시 찾아
  포인터를 다시 적고, 포인터로만 있던 키는 한 번 다시 만들어(같은 content_id 에 정착) 다시 적힌다.
- 적중 조건(전부): 포인터를 읽을 수 있고 기록된 derivation_key 가 묻는 키와 같음, 가리키는 자리가
  `<tool>/<name>/<content_id 앞 12자>` 꼴이고 묻는 도구·이름과 같음(이름은 derivation_key 밖), 그 디렉터리에
  manifest 가 있고 그 content_id 가 포인터의 것과 같음. 하나라도 어긋나면 포인터는 **무시**한다(예외 없음, 이유는 돌려줌).
- 내용 재해시(verify_dir)는 하지 않는다 — 재사용 전 대조는 호출자 몫(설계 §2.4 ⑧).
- 포인터 파일 = 키 정렬 JSON `{content_id, derivation_key, path}`, path 는 output_dir 기준 상대(기계별 절대경로 금지).

stdlib 만 쓰고 같은 패키지의 manifest 만 상대 import 한다 — 도구가 `_vendor/` 에 manifest.py 와 나란히 복사해 쓸 수 있게.
"""
from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any

from .manifest import (
    CONTENT_ID_PREFIX,
    ID_DIR_LEN,
    KEY_PREFIX,
    TMP_SUFFIX,
    ManifestError,
    artifact_dir_for,
    check_name,
    check_tool_name,
    is_content_id,
    is_key,
    read_manifest,
)

INDEX_DIR = "_index"
BY_KEY_DIR = "by-key"

#: lookup 이 돌려주는 「어떻게 찾았나 / 왜 못 찾았나」 — 사람에게 보일 말(도구가 완료 줄에 그대로 찍는다).
FOUND_INDEX = "키 색인(output/_index)에서 찾음"
FOUND_SCAN = "산출물 목록을 훑어 찾음 — 색인을 다시 적음(정상)"
MISS_RETIRED = "색인이 가리키던 산출물이 은퇴됨 — 새로 만듦"
MISS_NONE = "색인·산출물 목록에 없음 — 새로 만듦"
_GONE = "가리키는 산출물이 없음(은퇴했거나 지워짐)"


def pointer_path(output_dir: Path, derivation_key: str) -> Path:
    if not is_key(derivation_key):
        raise ManifestError(f"derivation_key 형식이 틀렸다: {derivation_key!r}")
    return Path(output_dir) / INDEX_DIR / BY_KEY_DIR / derivation_key[len(KEY_PREFIX):]


def _read_pointer(p: Path) -> tuple[dict[str, Any] | None, str]:
    if not p.is_file():
        return None, "포인터 없음"
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return None, f"포인터를 읽지 못함({e})"
    if not isinstance(doc, dict) or set(doc) != {"content_id", "derivation_key", "path"}:
        return None, "포인터 모양이 틀림"
    return doc, ""


def check_pointer(output_dir: Path, derivation_key: str, *, tool: str, name: str) -> tuple[Path | None, str]:
    """(적중한 산출물 디렉터리 | None, 무시한 이유). 이유는 사람에게 보일 짧은 말이고 적중이면 빈 문자열."""
    output_dir = Path(output_dir)
    doc, why = _read_pointer(pointer_path(output_dir, derivation_key))
    if doc is None:
        return None, why
    cid = doc["content_id"]
    if doc["derivation_key"] != derivation_key:
        return None, "포인터의 derivation_key 가 묻는 키와 다름"
    if not is_content_id(cid):
        return None, "포인터의 content_id 형식이 틀림"
    try:
        want = artifact_dir_for(output_dir, tool, name, cid)
    except ManifestError as e:
        return None, f"묻는 도구·이름이 틀림({e})"
    if doc["path"] != want.relative_to(output_dir).as_posix():
        return None, f"포인터가 다른 자리를 가리킴({doc['path']})"
    try:
        m = read_manifest(want)
    except ManifestError:
        return None, "가리키는 산출물의 manifest 를 읽지 못함"
    if m is None:
        return None, _GONE
    if m.get("content_id") != cid:
        return None, "가리키는 산출물의 content_id 가 포인터와 다름"
    return want, ""


def record(output_dir: Path, derivation_key: str, artifact_dir: Path) -> Path:
    """키 → 완성 산출물 포인터를 (덮어)쓴다. commit 이 돌려준 자리마다 부른다 — 이미 있던 같은 내용으로 정착했어도."""
    output_dir = Path(output_dir)
    artifact_dir = Path(artifact_dir)
    m = read_manifest(artifact_dir)
    if m is None:
        raise ManifestError(f"완성되지 않은 디렉터리(manifest 없음)는 포인터로 가리킬 수 없다: {artifact_dir}")
    cid = m.get("content_id")
    if not is_content_id(cid):
        raise ManifestError(f"manifest.content_id 형식이 틀렸다: {artifact_dir}")
    try:
        rel = artifact_dir.resolve().relative_to(output_dir.resolve()).as_posix()
    except ValueError as e:
        raise ManifestError(f"산출물이 output_dir 밖에 있다: {artifact_dir} (output_dir {output_dir})") from e
    parts = rel.split("/")
    if len(parts) != 3 or parts[2] != cid[len(CONTENT_ID_PREFIX):][:ID_DIR_LEN]:
        raise ManifestError(f"산출물 자리가 <tool>/<name>/<content_id 앞 {ID_DIR_LEN}자> 꼴이 아니다: {rel}")
    artifact_dir_for(output_dir, parts[0], parts[1], cid)  # 도구·이름 문법 검사
    p = pointer_path(output_dir, derivation_key)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f"{p.name}.{uuid.uuid4().hex}{TMP_SUFFIX}")
    data = json.dumps({"content_id": cid, "derivation_key": derivation_key, "path": rel}, sort_keys=True) + "\n"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)
    return p


def lookup(output_dir: Path, derivation_key: str, *, tool: str, name: str) -> tuple[Path | None, str]:
    """같은 derivation_key 의 완성본 — (디렉터리 | None, 어떻게 찾았나/왜 못 찾았나 — FOUND_*·MISS_* 또는 그 변형).

    포인터를 먼저 보고, 못 쓰면 `<tool>/<name>/*/manifest.json` 의 derivation_key 를 훑는다. 훑어서 찾으면
    포인터를 다시 적는다(지워진 `_index` 의 재생성). 포인터를 다시 적지 못해도(읽기 전용 등) 찾은 것은 돌려준다.
    """
    output_dir = Path(output_dir)
    check_tool_name(tool)
    check_name(name)
    hit, why = check_pointer(output_dir, derivation_key, tool=tool, name=name)
    if hit is not None:
        return hit, FOUND_INDEX
    name_dir = output_dir / tool / name
    if name_dir.is_dir():
        for child in sorted(name_dir.iterdir()):
            if not child.is_dir() or child.name.startswith("_"):
                continue
            try:
                m = read_manifest(child)
            except ManifestError:
                continue
            if m and m.get("derivation_key") == derivation_key:
                try:
                    record(output_dir, derivation_key, child)
                except (OSError, ManifestError) as e:
                    return child, f"산출물 목록을 훑어 찾음 — 색인을 다시 적지 못함({e}), 찾은 것은 그대로 씀"
                return child, FOUND_SCAN
    if why == _GONE:
        return None, MISS_RETIRED
    if why == "포인터 없음":
        return None, MISS_NONE
    return None, f"색인이 어긋나 무시함({why}) — 산출물 목록에도 없음, 새로 만듦"
