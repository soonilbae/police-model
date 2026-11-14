# SPDX-License-Identifier: Apache-2.0
"""생성기 묶음 읽기 — 도구가 한 번 읽어 두고 쓰는 `Pack`(엔진 `load_pack` — 선언 검사·지문). 묶음 자리 = `tools/rephrase/pack/`(엔진 설계 §E4.1)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from ._vendor.pmodel_gen import GENCORE_VERSION
from ._vendor.pmodel_gen.pack import Pack, load_pack
from .params import RephraseParams

#: 묶음 폴더 — 도구 `tool.toml [source].include` 에 들어 있어 묶음을 고치면 실행 열쇠가 바뀜
PACK_DIR = Path(__file__).resolve().parents[2] / "pack"
SKILLS_DIR = PACK_DIR / "skills"


@lru_cache(maxsize=1)
def pack() -> Pack:
    """묶음을 읽고 선언을 검사한다(`pack_invalid` 면 GenError). 파라미터 참조의 이름은 `RephraseParams` 칸이어야 한다."""
    return load_pack(
        PACK_DIR, engine_version=GENCORE_VERSION, param_names=RephraseParams.model_fields
    )
