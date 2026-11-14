# vendored from: packages/pmodel-gen/src/pmodel_gen/errors.py
# sha256: f244f2c7b8f841565ac05be54ab1be610c7233b4e1ee449236d0301316024532
# SPDX-License-Identifier: Apache-2.0
"""생성 공통 오류 예외 — 도구 오류(GenError)·전송 결함(TransportFailure)·인증 거절(AuthFailure)(§E2.2 `errors`)."""

from __future__ import annotations


class GenError(Exception):
    """도구 오류(run 전체) — error 는 tool.toml [errors] 의 이름."""

    def __init__(self, error: str, message: str, item: str | None = None) -> None:
        super().__init__(message)
        self.error, self.message, self.item = error, message, item or error


class TransportFailure(Exception):  # noqa: N818 — 이름은 계약 문안(생성 공통 §G3)의 「전송 결함」
    """단위 하나의 전송 결함 — kind ∈ transport | http_4xx. 단위 상태 gen_failed 로 내림(run 은 계속)."""

    def __init__(self, kind: str, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.kind, self.status = kind, status


class AuthFailure(Exception):  # noqa: N818 — 401/403 거절
    """401/403 — run 전체를 멈춤(endpoint_auth_failed)."""
