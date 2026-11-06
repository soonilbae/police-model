# SPDX-License-Identifier: Apache-2.0
"""어댑터가 이름 문자열로 적은 클래스를 찾는 자리 — 산출 쪽(hf.py)과 독립 재셈(verify_hf.py)이 같은 이름 표만 읽는다(함수는 따로).

제품 경로는 `transformers` 에서 이름으로 찾는다. `CLASS_REGISTRY` 는 시험이 어댑터 표 밖의 가짜 구조 클래스를 꽂는 자리다.
"""

from __future__ import annotations

from typing import Any

CLASS_REGISTRY: dict[str, Any] = {}


def resolve_class(name: str) -> Any:
    if name in CLASS_REGISTRY:
        return CLASS_REGISTRY[name]
    import transformers  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    cls = getattr(transformers, name, None)
    if cls is None:
        raise AttributeError(
            f"transformers 에 클래스 {name} 가 없음 — 어댑터 표의 클래스 이름을 확인"
        )
    return cls
