# SPDX-License-Identifier: Apache-2.0
"""SC-00 도우미 — tiny 레시피(stub-a·stub-b)를 돌려 run_key·base_key·derivation_key·content_id 를 모은다.

골든 fixture(`tests/fixtures/sc00/expected_keys.json`)는 `tests/fixtures/sc00/gen_golden.py` 가 이 함수로 떠서 쓴다
(spine 정리 회차 §5.18.0 — 키를 바꾸지 않는다는 약속의 고정값). stub 도구 소스(`stubs/`)를 고치면 소스 digest 가 바뀌어
골든이 달라지므로, stub 을 고친 사람은 골든을 다시 떠서 그 이유를 적는다.
"""

from __future__ import annotations

import glob
import hashlib
import json
from pathlib import Path

from . import smoke

STAGES = ("make", "evaluate")


def collect_keys(
    root: Path, *, extra_env: dict[str, str] | None = None, netblock: bool = True
) -> dict:
    """make → evaluate 를 돌리고 {단계/run: {run_key, base_key, components}, 도구/이름: {derivation_key, content_id}}."""
    for st in STAGES:
        r = smoke.pmodel(root, "run", st, "--json", extra_env=extra_env, netblock=netblock)
        if r.rc != 0:
            raise RuntimeError(f"{st} 실행 실패\n{r}")
    out: dict[str, dict] = {}
    for p in sorted(glob.glob(str(Path(root) / "output/_runs/*/*/attempt_*/plan.json"))):
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        out[f"{d['stage']}/{d['run_id']}"] = {
            "run_key": d["run_key"],
            "base_key": d["base_key"],
            "components": d["components"],
        }
    for p in sorted(glob.glob(str(Path(root) / "output/*/*/*/manifest.json"))):
        rel = Path(p).relative_to(Path(root) / "output").parts
        if any(x.startswith("_") for x in rel[:-1]):
            continue
        m = json.loads(Path(p).read_text(encoding="utf-8"))
        out[f"{m['producer']['tool']}/{m['name']}"] = {
            "derivation_key": m["derivation_key"],
            "content_id": m["content_id"],
        }
    return out


FROZEN_GLOBS = (
    "packages/pmodel-core/src/pmodel_core/manifest.py",
    "packages/pmodel-core/src/pmodel_core/keyindex.py",
    "tools/*/src/*/_vendor/manifest.py",
    "tools/*/src/*/_vendor/keyindex.py",
)


def frozen_sources(repo_root: Path) -> dict[str, str]:
    """§5.18.0 이 건드리지 않겠다고 약속한 파일들의 sha256(저장소 루트 상대 경로 → hex)."""
    out: dict[str, str] = {}
    for pat in FROZEN_GLOBS:
        for p in sorted(Path(repo_root).glob(pat)):
            out[p.relative_to(repo_root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out
