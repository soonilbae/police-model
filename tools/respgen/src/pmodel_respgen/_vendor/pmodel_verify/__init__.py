# vendored from: packages/pmodel-verify/src/pmodel_verify/__init__.py
# sha256: b98cdf1b3d2a7f2b2644300432dd1a93df947519a01289465e7f237e3989138e
# SPDX-License-Identifier: Apache-2.0
"""검증기 정본 `pmodel_verify` — 생성 검사·RL 보상·평가 채점이 함께 쓰는 이름-판 등록 검증기(엔진 설계 §E6, D2-0470 ④).

표준 라이브러리만. 모든 import 는 상대 import(사본이 `pmodel_<도구>._vendor.pmodel_verify` 로 import 됨). 생성 엔진과 **따로 판**을 둔다.
판 vf-2(trainset 계약 판 1.1 §6): 보상·채점 검증기 여섯(`exact-1`·`set-f1-1`·`issue-1`·`mrc-1`·`mcq-1`·`format-1`)·답 줄 추출 `answer-line-1`·
공용 정규화 `norms.py`·`DEPS` 지문 규칙·보상 갈래 별칭표·사전 검증 셋(`probes/` 데이터 모듈).
판 vf-3(trainset 구현 회차 2): `qa-roundtrip-2` — 판 1 이 「참.」 같은 한 글자 + 마침표 답을 앞 목록 기호로 보고 지우던 결함을 고친 새 이름(판 1 은 그대로 둠).
판 vf-4(respgen 회차 R1b — D2-0588 ③): 항목 목록 정답 조각 읽기 `gold-items-1`(`gold_items.py` — 검증기가 아니라 도우미, 등록부 밖).
기존 검증기 모듈·지문은 그대로(`set_f1.py`·`issue.py`·`norms.py` 불변). trainset 새 검증기 판(`set-f1-2`·`issue-2`, 회차 T-vf)이 같은 함수를 쓴다.
"""

from __future__ import annotations

from collections.abc import Mapping

from . import exact as _exact
from . import format_check as _format
from . import gold_items as gold_items
from . import issue as _issue
from . import mcq as _mcq
from . import mrc as _mrc
from . import qa_roundtrip as _qa
from . import qa_roundtrip2 as _qa2
from . import set_f1 as _set
from .qa_roundtrip import roundtrip_match
from .registry import VerifierInfo, VerifyResult, module_sha256, source_sha256

#: 검증기 정본 판 — 사본 대상 파일을 하나라도 바꾸면 올리고 RELEASES.json 에 행을 더한다(`devtools vendor release --package verify`).
VERIFY_VERSION = "vf-4"


def _info(name: str, mod: object, family: str | None) -> VerifierInfo:
    deps = tuple(getattr(mod, "DEPS", ()))
    return VerifierInfo(
        name,
        int(name.rsplit("-", 1)[1]),
        mod.verify,  # type: ignore[attr-defined]
        module_sha256(mod.__file__, deps),  # type: ignore[attr-defined]
        deps,
        family,
        str(getattr(mod, "ANSWER_FORMAT", "")),
        getattr(mod, "gold", None),
    )


#: 이름-판 → 검증기. 동작을 바꾸면 새 이름으로 더한다(옛 이름은 지우지 않음 — 옛 산출의 `verifier_ref` 가 가리킴).
REGISTRY: Mapping[str, VerifierInfo] = {
    "qa-roundtrip-1": VerifierInfo(
        "qa-roundtrip-1",
        1,
        _qa.verify,
        source_sha256(_qa.__file__),  # DEPS 없음 — 옛 식 그대로(vf-1 과 같은 sha)
        answer_format="<왕복 답 글 전체 — 답 줄 추출 없음>",
    ),
    "qa-roundtrip-2": _info("qa-roundtrip-2", _qa2, None),  # DEPS 없음 — 지문 = 파일 본문 sha
    "exact-1": _info("exact-1", _exact, "exact_match"),
    "set-f1-1": _info("set-f1-1", _set, "set_f1"),
    "issue-1": _info("issue-1", _issue, "set_f1"),
    "mrc-1": _info("mrc-1", _mrc, "exact_match"),
    "mcq-1": _info("mcq-1", _mcq, None),
    "format-1": _info("format-1", _format, None),
}

#: 보상 갈래(config rl.rlvr_rewards 의 이름) → 그 갈래로 보상을 주는 검증기(엔진 설계 Q-E4 추천 (가) — config 를 고치지 않음)
ALIASES: Mapping[str, tuple[str, ...]] = {
    "exact_match": ("exact-1", "mrc-1"),
    "set_f1": ("set-f1-1", "issue-1"),
}

__all__ = [
    "ALIASES",
    "REGISTRY",
    "VERIFY_VERSION",
    "VerifierInfo",
    "VerifyResult",
    "gold_items",
    "module_sha256",
    "roundtrip_match",
    "source_sha256",
]
