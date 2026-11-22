# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(M·K·A·P·T·S)·계약 예외 이름(Fail)
"""입력 산출물 다루기 — 참조 풀기·manifest·조상 찾기·철회 사건·권리 최솟값·표본 판정(spine 을 import 하지 않음).

규칙은 spine 의 같은 함수와 같게 둔다: 조상 찾기 = `pmodel_core.registry.find_dir`(`<out>/<도구>/<이름>/<id12>` 와
`_retired/` 아래), 철회 = `_registry/promotions.jsonl` 의 `event = revoke`(조상까지, 못 찾은 조상은 「철회 없음」이 아님).
"""

from __future__ import annotations

import contextlib
import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from ._vendor import manifest as M

OUTPUT_TOKEN = "<output>/"
RETIRED_DIR = "_retired"
REGISTRY_DIR = "_registry"


def art_dir(out: Path, path_token: str) -> Path:
    """파라미터의 `<output>/…` 자리표시를 이 실행의 출력 루트로 바꾼다."""
    if not path_token.startswith(OUTPUT_TOKEN):
        raise ValueError(f"산출물 경로가 `<output>/` 로 시작하지 않는다: {path_token!r}")
    return Path(out) / path_token[len(OUTPUT_TOKEN) :]


def rel_token(out: Path, d: Path) -> str:
    return OUTPUT_TOKEN + Path(d).resolve().relative_to(Path(out).resolve()).as_posix()


def find_dir(out: Path, cid: str) -> Path | None:
    id12 = cid[len(M.CONTENT_ID_PREFIX) :][: M.ID_DIR_LEN]
    o = Path(out)
    cands = sorted(
        (
            *o.glob(f"[!_]*/[!_]*/{id12}/{M.MANIFEST_NAME}"),
            *(o / RETIRED_DIR).glob(f"[!_]*/[!_]*/{id12}/{M.MANIFEST_NAME}"),
        ),
        key=lambda x: (RETIRED_DIR in x.parts, x),
    )
    for m in cands:
        with contextlib.suppress(M.ManifestError, OSError, ValueError):
            if (M.read_manifest(m.parent) or {}).get("content_id") == cid:
                return m.parent
    return None


def _revoked(out: Path) -> dict[str, dict[str, Any]]:
    p = Path(out) / REGISTRY_DIR / "promotions.jsonl"
    if not p.is_file():
        return {}
    rows: dict[str, dict[str, Any]] = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            if r.get("event") == "revoke":
                rows[r["content_id"]] = r
    return rows


def revoked_problems(out: Path, cids: Iterable[str]) -> list[str]:
    """입력과 그 조상 가운데 철회된 것·manifest 를 찾지 못한 것(spine 해석 ④ 와 같은 규칙)."""
    revs = _revoked(out)
    probs: list[str] = []
    seen: set[str] = set()
    queue = [c for c in cids]
    seen.update(queue)
    while queue:
        cid = queue.pop(0)
        if cid in revs:
            probs.append(f"{cid} 가 철회됨(이유: {revs[cid].get('reason') or '-'})")
        d = find_dir(out, cid)
        if d is None:
            probs.append(f"{cid} 의 manifest 를 찾지 못함 — 계보를 확인하지 못함(철회 여부 모름)")
            continue
        for p in (M.read_manifest(d) or {}).get("parents") or []:
            c = p.get("content_id")
            if isinstance(c, str) and c not in seen:
                seen.add(c)
                queue.append(c)
    return probs


def ancestors(out: Path, cid: str, cache: dict[str, list[str]] | None = None) -> set[str]:
    """산출 cid 의 조상 content_id 전부(자기 제외 — manifest parents 를 거슬러 감, 못 찾은 manifest 는 거기서 멈춤)."""
    cache = {} if cache is None else cache
    seen: set[str] = set()
    queue = [cid]
    while queue:
        c = queue.pop(0)
        if c not in cache:
            d = find_dir(out, c)
            ps = (M.read_manifest(d) or {}).get("parents") or [] if d is not None else []
            cache[c] = [
                str(x.get("content_id")) for x in ps if isinstance(x.get("content_id"), str)
            ]
        for pc in cache[c]:
            if pc not in seen:
                seen.add(pc)
                queue.append(pc)
    seen.discard(cid)
    return seen


def rights_min(rights_list: Iterable[Mapping[str, str]]) -> dict[str, str]:
    """권리의 격자 최솟값(없는 행위 = deny)."""
    lv = {v: i for i, v in enumerate(M.RIGHT_LEVELS)}
    out = {a: "allow" for a in M.RIGHT_ACTIONS}
    for r in rights_list:
        for a in M.RIGHT_ACTIONS:
            v = r.get(a, "deny")
            if lv.get(v, 0) < lv[out[a]]:
                out[a] = v if v in lv else "deny"
    return out


def resolved_params(d: Path) -> dict[str, Any]:
    """산출물 resolved_config 본문의 params(없으면 빈 객체)."""
    p = Path(d) / M.RESOLVED_CONFIG_NAME
    if not p.is_file():
        return {}
    return dict(M.read_resolved_config(p)["body"].get("params") or {})


def is_sample(m: Mapping[str, Any], d: Path) -> bool:
    return M.is_sample_artifact(m, d)


def read_measures(d: Path) -> dict[str, Any]:
    p = Path(d) / M.MEASURES_NAME
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def content_paths(d: Path) -> list[str]:
    """정체성에 드는 파일의 상대경로(manifest·measures·logs·*.tmp 제외 — manifest.content_files 규칙)."""
    return [rel for rel, _p in M.content_files(Path(d))]
