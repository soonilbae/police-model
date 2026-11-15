# vendored from: packages/pmodel-verify/src/pmodel_verify/registry.py
# sha256: b7515a3b039bb8a4364cfbf6aaa025fb116b37a67b2e15b2005a6003b75243d4
# SPDX-License-Identifier: Apache-2.0
"""검증기 이름-판 등록표(엔진 설계 §E6) — `VerifierInfo{name, version, fn, source_sha256}`.

검증기 이름은 `<이름>-<판>`(정수 판)이고 동작을 바꾸면 새 이름으로 더한다. `source_sha256` 은 그 검증기를 정의한 파일의 **본문** sha256 —
도구 안 사본(머리 두 줄 `# vendored from:`·`# sha256:` + 원본 바이트)에서도 정본과 같은 값이 나오게 머리 두 줄을 빼고 센다.

판 vf-2 지문 규칙(trainset 계약 §6.2 〔GE158〕): 검증기 모듈이 상수 `DEPS`(기대는 패키지 안 모듈 파일 이름)를 선언하면
등록표의 sha = sha256(JSON{파일 이름: 본문 sha256} — 정의 파일과 DEPS, 키 정렬, 공백 없는 꼴)이고, `DEPS` 가 없거나 비면 옛 식
그대로(정의 파일 본문 sha — `qa-roundtrip-1` 의 sha 가 vf-1 과 같음). 공용 정규화를 고치면 기대는 검증기의 sha 가 모두 바뀐다.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping, Sequence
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
    fn: Callable[[str, Any, Mapping[str, Any] | None], VerifyResult]
    source_sha256: str  # 지문(정의 파일 본문 sha, DEPS 가 있으면 정의 파일 + DEPS 의 본문 sha 묶음) — 레코드 `verifier_sha256`
    deps: tuple[str, ...] = ()  # 기대는 패키지 안 모듈(판 vf-2 — 지문에 듦)
    #: 보상 갈래(config rl.rlvr_rewards 의 이름) — 보상에 쓰지 않는 검증기는 None
    family: str | None = None
    answer_format: str = ""  # 출력 꼴(사람용 — 묶음 verifiers.json 에 실림)
    gold: Callable[[Any, Mapping[str, Any] | None], str] | None = None  # 기대 값 → 정답 꼴 출력

    @property
    def ref(self) -> str:
        return self.name


def source_sha256(module_file: str | Path) -> str:
    data = Path(module_file).read_bytes()
    return hashlib.sha256(_HEAD.sub(b"", data, count=1)).hexdigest()


def module_sha256(module_file: str | Path, deps: Sequence[str] = ()) -> str:
    """검증기 지문 — `deps` 가 비면 `source_sha256`(옛 식), 있으면 정의 파일·DEPS 의 본문 sha 를 묶은 sha256."""
    if not deps:
        return source_sha256(module_file)
    here = Path(module_file)
    files = {here.name: source_sha256(here)}
    for d in deps:
        files[d] = source_sha256(here.parent / d)
    blob = json.dumps(files, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()
