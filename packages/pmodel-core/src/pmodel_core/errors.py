# SPDX-License-Identifier: Apache-2.0
"""예외 계층 — 실패를 종류로 가른다(v1 retry_policy 의 분류에서 가져옴, 자동 재시도는 버림).

분류되지 않는 실패는 PmodelError 로 감싸지 않고 그대로 올린다 — 삼키지 않는다.
"""
from __future__ import annotations

from dataclasses import dataclass


class PmodelError(Exception):
    """spine 이 아는 실패의 뿌리."""


class UserError(PmodelError):
    """사용자가 고칠 수 있는 입력 문제. 메시지는 세 줄(무엇이·왜·다음 명령)."""


class ConfigError(UserError):
    """설정 파일(pmodel.toml·레시피)의 문제."""


class EnvironmentError(PmodelError):  # noqa: A001 — 설계 문서의 이름을 그대로 쓴다
    """기계에 있어야 할 것이 없다(실행 파일·모델 캐시·디스크)."""


class ArtifactError(PmodelError):
    """산출물·manifest 규약 위반."""


class RetryableError(PmodelError):
    """다시 해 볼 수 있는 일시적 실패(수집기 네트워크만). spine 은 자동 재시도하지 않는다."""


@dataclass(frozen=True)
class Problem:
    """공통 문제 자료형(spine.md §5.1) — 세 줄(무엇이 없나·어디를 채우나·다음 명령) + 문제 코드(§5.11 표의 이름)."""

    code: str
    message: str
    where: str = ""
    next: str = ""
    variant: str = ""       # 문구 갈래(spine.md §5.11.6 ⑨) — 화면 문구만 가름, --json 에 싣지 않음

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message, "where": self.where, "next": self.next}


class ProblemsMixin:
    """문제 목록을 들고 가는 예외의 공통 몸 — `.problems`(Problem 목록)·`.code`(첫 문제 코드). 예: `class X(ProblemsMixin, UserError)`."""

    def __init__(self, problems: Problem | list[Problem]):
        self.problems = [problems] if isinstance(problems, Problem) else list(problems)
        self.code = self.problems[0].code if self.problems else ""
        super().__init__("\n".join(f"[{p.code}] {p.message}" + (f" — {p.where}" if p.where else "") for p in self.problems))
