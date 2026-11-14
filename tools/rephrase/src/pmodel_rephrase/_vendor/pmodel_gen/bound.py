# vendored from: packages/pmodel-gen/src/pmodel_gen/bound.py
# sha256: f93be60eead82c3eb45c3c6139afa6a0d2028c4a7640f67b8b3228e000ba8aad
# SPDX-License-Identifier: Apache-2.0
"""도구가 주입하는 실행 틀(`_frame`)·manifest 사본에 늦게 닿는 이름 — 엔진은 둘을 import 할 수 없다(§E2.4). `bind()` 가 채운다.

`from .bound import F, M` 한 뒤 `F.load_input(...)`·`M.read_manifest(...)` 처럼 쓴다(옛 도구 코드의 모듈 별칭 그대로). 묶기 전에 쓰면 `GenError`."""

from __future__ import annotations

from typing import Any

from .errors import GenError

_STATE: dict[str, Any] = {"frame": None, "manifest": None}


class _Late:
    def __init__(self, key: str) -> None:
        self._key = key

    def __getattr__(self, name: str) -> Any:
        mod = _STATE[self._key]
        if mod is None:
            raise GenError(
                "engine_unbound",
                f"엔진에 도구의 {self._key} 가 아직 묶이지 않았습니다(bind 를 먼저 부름)",
                "engine.bound",
            )
        return getattr(mod, name)


#: 도구 실행 틀 모듈(`_frame`)과 manifest 사본의 늦은 참조
F: Any = _Late("frame")
M: Any = _Late("manifest")


def bind(*, frame: Any, manifest: Any) -> None:
    _STATE["frame"], _STATE["manifest"] = frame, manifest
