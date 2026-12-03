# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: S101 — assert
"""계약 판 3·4 의 [compat] rewrite·selfgen 증거(docs/tools/respgen.md §21.10 · §22.9 · §24.5 — 커밋 조건).

판 2 소스(git archive f5eef9f — R-srw 회차 직전 HEAD 의 tools/respgen/src)로 같은 fixture 를 돌린 rewrite 산출 기록·보고의 content_id(아래 GOLDEN — 2026-12-03
compat_golden.py 로 잼)를 지금 소스가 그대로 내야 한다. content_id 는 내용 파일 + resolved_config 본문(계약 판·params·cache_ignore 포함)이라, 이것이 같으면
승인된 재작성 run 아홉의 산출 규칙이 같다. 음성 대조: rewrite 의 계약 판 고정을 풀면(판 3 이 본문에 적힘) 골든이 깨진다.

판 4(§24.5): 판 3 소스(git archive 0ed2ff5 — R-srw2 회차 직전 HEAD)로 같은 fixture 를 돌린 selfgen 산출 기록·보고의 content_id(SG_GOLDEN — 2026-12-03
compat_golden.py --selfgen 으로 잼, 두 번 재어 같음)를 지금 소스가 그대로 내야 한다. 음성 대조: selfgen 의 계약 판 고정(SELFGEN_CONTRACT_VERSION = 3)을 풀면 깨진다.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import compat_golden as G

SRC = Path(__file__).resolve().parents[1] / "src"
#: 판 2 소스(f5eef9f)의 값 — 재현: python tools/respgen/tests/compat_golden.py <archive>/tools/respgen/src <작업 폴더>
GOLDEN = {
    "faults": {
        "report": "merkle:sha256:73a6446f60c6da5511f239f04cdc0ef13992bef10bea09fbfed8936488e3cece",
        "rewritten": "merkle:sha256:9a5d4cdb8dfc899a7cc55f28f305bc4f855cd7640d0a25fe29cba710de5f4ff8",
    },
    "sample": {
        "report": "merkle:sha256:876fa716e7a7671d3608985133ed81567cf984603af6681c0ae7d2a6bd083ba5",
        "rewritten": "merkle:sha256:54b6e65d15162e63066b13d61efe6f2bd80dd0cf832841781a242379d1f3e492",
    },
    "two_shards": {
        "report": "merkle:sha256:deb13af41250fcc3d2ab5f951a12fb83b294528f1057548e223525fb3965bfe8",
        "rewritten": "merkle:sha256:865b112a4614f0425297f0cecd63b48908422521ebffa033c58218d6d3d888a7",
    },
}


def test_rewrite_bytes_same_as_contract_v2(tmp_path: Path) -> None:
    assert G.golden(SRC, tmp_path / "g") == GOLDEN


def test_golden_catches_unfrozen_contract(tmp_path: Path) -> None:
    """음성 대조 — 사본 소스에서 rewrite 의 계약 판 고정(REWRITE_CONTRACT_VERSION = 2)을 3 으로 바꾸면 content_id 가 달라짐."""
    src = tmp_path / "src"
    shutil.copytree(SRC, src, ignore=shutil.ignore_patterns("__pycache__"))
    init = src / "pmodel_respgen" / "__init__.py"
    text = init.read_text(encoding="utf-8")
    assert "REWRITE_CONTRACT_VERSION = 2" in text
    init.write_text(
        text.replace("REWRITE_CONTRACT_VERSION = 2", "REWRITE_CONTRACT_VERSION = 3"),
        encoding="utf-8",
    )
    got = G.golden(src, tmp_path / "g", cases=("faults",))
    assert got["faults"]["rewritten"] != GOLDEN["faults"]["rewritten"]
    assert got["faults"]["report"] != GOLDEN["faults"]["report"]


#: 판 3 소스(0ed2ff5)의 selfgen 값 — 재현: python tools/respgen/tests/compat_golden.py <archive>/tools/respgen/src <작업 폴더> <결과 json> --selfgen
SG_GOLDEN = {
    "faults": {
        "selfgen": "merkle:sha256:9eaac9682bcbdee8f1ca1ea387e39db74be57c9deb50a2a5498ccf8c862e3a27",
        "sg_report": "merkle:sha256:9657160620958c34a07b2314ce256c02a246a27bee78a43c84d39b3d381c5ec3",
    },
    "sample": {
        "selfgen": "merkle:sha256:b6ca3a5949864001b4ce45f37d5b047a301c3c8400fab0d5b242b415addcd0a2",
        "sg_report": "merkle:sha256:916d051ede96d7ca13235d3e11fcb692fcb26d525387a66fcc049b874f91c26e",
    },
}


def test_selfgen_bytes_same_as_contract_v3(tmp_path: Path) -> None:
    assert G.golden_selfgen(SRC, tmp_path / "g") == SG_GOLDEN


def test_selfgen_golden_catches_unfrozen_contract(tmp_path: Path) -> None:
    """음성 대조 — 사본 소스에서 selfgen 의 계약 판 고정(SELFGEN_CONTRACT_VERSION = 3)을 4 로 바꾸면 content_id 가 달라짐."""
    src = tmp_path / "src"
    shutil.copytree(SRC, src, ignore=shutil.ignore_patterns("__pycache__"))
    init = src / "pmodel_respgen" / "__init__.py"
    text = init.read_text(encoding="utf-8")
    assert "SELFGEN_CONTRACT_VERSION = 3" in text
    init.write_text(
        text.replace("SELFGEN_CONTRACT_VERSION = 3", "SELFGEN_CONTRACT_VERSION = 4"),
        encoding="utf-8",
    )
    got = G.golden_selfgen(src, tmp_path / "g", cases=("faults",))
    assert got["faults"]["selfgen"] != SG_GOLDEN["faults"]["selfgen"]
    assert got["faults"]["sg_report"] != SG_GOLDEN["faults"]["sg_report"]
