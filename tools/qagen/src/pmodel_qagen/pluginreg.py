# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(U·K·V)
"""이 도구의 플러그인 등록표 — 엔진 사본의 `Registry` 하나(엔진 설계 §E5.2). 요청 쪽·검사 쪽 플러그인 모듈이 같은 표에 올리고, 검증기 사본의 표(`pmodel_verify.REGISTRY`)를 받는다."""

from __future__ import annotations

from ._vendor import pmodel_verify as V
from ._vendor.pmodel_gen.registry import Registry

REGISTRY = Registry()
REGISTRY.add_verifiers(V.REGISTRY)
