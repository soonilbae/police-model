# SPDX-License-Identifier: Apache-2.0
"""pmodel-core — spine. 분야 중립: 산출물 타입·manifest·계보·실행.

무거운 모듈을 여기서 import 하지 않는다(도구가 `pmodel_core.manifest` 만 써도 가볍게).
"""
from pmodel_core.package_info import __version__

__all__ = ["__version__"]
