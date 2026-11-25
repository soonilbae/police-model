# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F)
"""판 1 명령의 계약 판 고정 — build·verifiers·sheet 는 산출 본문(resolved_config)·manifest·도구 키에 계약 판 1 을 계속 적는다(계약 §19.10 〔GE188〕).

실행 틀 `_frame`(derive·pbench·chunk 와 바이트 같은 사본 — 고치지 않음)은 패키지의 `CONTRACT_VERSION`(= 2, tool.toml 과 같음)을 모듈 이름으로 읽는다.
그래서 판 1 명령은 실행하는 동안만 그 이름을 `FROZEN_CONTRACT_VERSION`(= 1)으로 바꿔 두고 끝나면 되돌린다(mix 의 `FROZEN_CONTRACT_VERSION` 과 같은 장치 —
mix 는 자기 틀이라 인수로 넘기고, 이 도구는 공유 사본이라 감쌈). 한 프로세스 안에서 명령은 차례로만 돈다(동시 실행 없음).
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any, TypeVar

from . import FROZEN_CONTRACT_VERSION
from . import _frame as F

T = TypeVar("T", bound=Callable[..., Any])


@contextmanager
def contract_version(v: int) -> Iterator[None]:
    old = F.CONTRACT_VERSION
    F.CONTRACT_VERSION = v
    try:
        yield
    finally:
        F.CONTRACT_VERSION = old


def frozen(fn: T) -> T:  # noqa: UP047 — 사본 틀과 같은 옛 꼴(TypeVar)
    """판 1 명령 감싸기 — 그 명령의 본문·도구 키·manifest 가 계약 판 1 을 적음."""

    @functools.wraps(fn)
    def run(*a: Any, **k: Any) -> Any:
        with contract_version(FROZEN_CONTRACT_VERSION):
            return fn(*a, **k)

    return run  # type: ignore[return-value]


def frozen_at(v: int) -> Callable[[T], T]:
    """판 v 명령 감싸기 — 판 2 의 cpt 가 판 3(exam)이 들어온 뒤에도 본문·도구 키·manifest 에 판 2 를 적음(§22.11 판·호환)."""

    def wrap(fn: T) -> T:
        @functools.wraps(fn)
        def run(*a: Any, **k: Any) -> Any:
            with contract_version(v):
                return fn(*a, **k)

        return run  # type: ignore[return-value]

    return wrap
