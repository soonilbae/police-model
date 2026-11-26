# vendored from: packages/pmodel-gen/src/pmodel_gen/scope.py
# sha256: 66d4d55f5bede7685348ab0cc06a6afcd2d3bb7a057ca13cae45eb04ea239443
# SPDX-License-Identifier: Apache-2.0
"""생성 공통 검사 범위 정본(엔진 설계 §E2.3 `COMMON_POSTCHECK`·GE29) — 표준 라이브러리만, 상대 import 없음.

계약 시험(`packages/pmodel-testing` 의 postcheck 이름 범위 검사)이 **이 파일을 경로로 읽어** 생성 도구(`tool.toml [tool] generation_engine = true`)의
`[[produces]].postcheck` 에 올 수 있는 공통 이름을 안다. 도구 고유 검사 앞머리(`rp`·`qg` 등)는 그 도구 `tool.toml [tool] check_prefixes` 가 선언한다.
검사 id 자체는 바꾸지 않는다(GE1) — 이 목록은 지금 두 도구가 이미 쓰는 이름의 정본화다. 단계 2 에서 `gencli` 가 이름마다 구현 함수를 단다.
"""

from __future__ import annotations

#: 생성 도구 산출 postcheck 의 공통 이름 — 단위 장부·호출 기록·레코드 출처·재생
COMMON_POSTCHECK: tuple[str, ...] = (
    "gen.fields",
    "gen.unit_lineage",
    "gen.no_held_out",
    "gen.single_model",
    "gen.use_matches_scope",
    "gen.no_secrets",
    "calls.fields",
    "calls.keys_resolve",
    "calls.single_model",
    "calls.paired_routing",
    "compare.recompute",
    "replay.sent_zero",
)

#: 생성 도구 precheck 의 공통 이름 가운데 엔진이 새로 더한 것(재생) — 나머지는 지금 두 도구의 `tool.toml [precheck]` 가 정본
COMMON_PRECHECK_REPLAY: tuple[str, ...] = ("replay.reuse_present",)
