# SPDX-License-Identifier: Apache-2.0
"""이 도구의 플러그인 등록표 — 엔진 사본의 `Registry` 하나(엔진 설계 §E5.2). 요청 쪽·검사 쪽 플러그인 모듈이 같은 표에 올린다(검증기 없음 — 자유 응답, 엔진 카드 ③)."""

from __future__ import annotations

from ._vendor.pmodel_gen.registry import Registry

REGISTRY = Registry()
