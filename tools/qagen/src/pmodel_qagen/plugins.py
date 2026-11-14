# SPDX-License-Identifier: Apache-2.0
"""플러그인 등록 진입점 — 요청 쪽·검사 쪽 모듈을 import 해 이름을 등록표(`REGISTRY`)에 올린다(엔진 설계 §E5.2: 명시 import + 이름 등록표). qakit 은 등록 없이 두고 여기서 감싼다(GE16)."""

from __future__ import annotations

from . import plugins_check, plugins_request  # noqa: F401 — import 가 등록
from .pluginreg import REGISTRY

__all__ = ["REGISTRY"]
