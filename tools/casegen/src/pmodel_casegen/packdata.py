# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M)
"""생성기 묶음 읽기 — 도구가 한 번 읽어 두고 쓰는 `Pack`(엔진 `load_pack` — 선언 검사·지문). 묶음 자리 = `tools/casegen/pack/`(엔진 설계 §E4.1)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from . import _frame as F
from ._vendor import manifest as M
from ._vendor import pmodel_gen as _core
from ._vendor.pmodel_gen import GENCORE_VERSION
from ._vendor.pmodel_gen.pack import Pack, load_pack
from .params import CasegenParams

# 엔진은 `_frame`·manifest 사본을 import 하지 않으므로(엔진 설계 §E2.4) 도구가 묶어 준다(sftgen·qagen 은 gencore 껍데기에서 — 이 도구는 껍데기가 없어 여기서)
_core.bind(frame=F, manifest=M)

#: 묶음 폴더 — 도구 `tool.toml [source].include` 에 들어 있어 묶음을 고치면 실행 열쇠가 바뀜
PACK_DIR = Path(__file__).resolve().parents[2] / "pack"
SKILLS_DIR = PACK_DIR / "skills"


@lru_cache(maxsize=1)
def pack() -> Pack:
    """묶음을 읽고 선언을 검사한다(`pack_invalid` 면 GenError). 파라미터 참조의 이름은 `CasegenParams` 칸이어야 한다."""
    return load_pack(
        PACK_DIR, engine_version=GENCORE_VERSION, param_names=CasegenParams.model_fields
    )
