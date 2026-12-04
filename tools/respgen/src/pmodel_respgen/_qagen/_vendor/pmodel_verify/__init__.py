# vendored from: packages/pmodel-verify/src/pmodel_verify/__init__.py
# sha256: c60db3dc22c7b1334f6cbcab7faf335bc9eb413ef391fbf4ed17b5bd9399ae17
# SPDX-License-Identifier: Apache-2.0
"""검증기 정본 `pmodel_verify` — 생성 검사·RL 보상·평가 채점이 함께 쓰는 이름-판 등록 검증기(엔진 설계 §E6, D2-0470 ④).

표준 라이브러리만. 모든 import 는 상대 import(사본이 `pmodel_<도구>._vendor.pmodel_verify` 로 import 됨). 생성 엔진과 **따로 판**을 둔다.
"""

from __future__ import annotations

from collections.abc import Mapping

from . import qa_roundtrip as _qa
from .qa_roundtrip import roundtrip_match
from .registry import VerifierInfo, VerifyResult, source_sha256

#: 검증기 정본 판 — 사본 대상 파일을 하나라도 바꾸면 올리고 RELEASES.json 에 행을 더한다(`devtools vendor release --package verify`).
VERIFY_VERSION = "vf-1"

#: 이름-판 → 검증기. 동작을 바꾸면 새 이름으로 더한다(옛 이름은 지우지 않음 — 옛 산출의 `verifier_ref` 가 가리킴).
REGISTRY: Mapping[str, VerifierInfo] = {
    "qa-roundtrip-1": VerifierInfo("qa-roundtrip-1", 1, _qa.verify, source_sha256(_qa.__file__)),
}

__all__ = [
    "REGISTRY",
    "VERIFY_VERSION",
    "VerifierInfo",
    "VerifyResult",
    "roundtrip_match",
    "source_sha256",
]
