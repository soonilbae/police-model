# vendored from: packages/pmodel-verify/src/pmodel_verify/registry.py
# sha256: 1196e1c4b9227790086bb248f32c6a48da3e6dbd139fa1007aa6782e3a08c2b2
# SPDX-License-Identifier: Apache-2.0
"""검증기 이름-판 등록표(엔진 설계 §E6) — `VerifierInfo{name, version, fn, source_sha256}`.

검증기 이름은 `<이름>-<판>`(정수 판)이고 동작을 바꾸면 새 이름으로 더한다. `source_sha256` 은 그 검증기를 정의한 파일의 **본문** sha256 —
도구 안 사본(머리 두 줄 `# vendored from:`·`# sha256:` + 원본 바이트)에서도 정본과 같은 값이 나오게 머리 두 줄을 빼고 센다.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_HEAD = re.compile(rb"\A# vendored from: \S+\n# sha256: [0-9a-f]{64}\n")


@dataclass(frozen=True)
class VerifyResult:
    """검증 결과 — 일치 여부·점수(0~1)·이유."""

    match: bool
    score: float
    detail: Mapping[str, Any]


@dataclass(frozen=True)
class VerifierInfo:
    name: str  # "<이름>-<판>" — 레코드 `verifier_ref`
    version: int
    fn: Callable[[str, str, Mapping[str, Any] | None], VerifyResult]
    source_sha256: str  # 이 검증기를 정의한 파일의 본문 sha256 — 레코드 `verifier_sha256`

    @property
    def ref(self) -> str:
        return self.name


def source_sha256(module_file: str | Path) -> str:
    data = Path(module_file).read_bytes()
    return hashlib.sha256(_HEAD.sub(b"", data, count=1)).hexdigest()
