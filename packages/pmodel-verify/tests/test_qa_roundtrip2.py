# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 음성 대조 출력 증거
"""`qa-roundtrip-2`(판 vf-3) 구현자 자기 시험(최소) — 판 1 과 다른 곳은 앞 기호 떼기 하나뿐임을 보인다.

① 판 1 사전 검증 셋 전부에서 판 2 판정 = 판 1 판정, 단 박제된 결함 항목(「참.」)만 뒤집힘
② 판 1 은 「참.」을 지워 불일치(음성 대조 — 결함이 판 1 에 그대로 남아 있음)
③ 판 2 는 기호만 남는 답을 지우지 않음
"""

from __future__ import annotations

import pmodel_verify as V
from pmodel_verify import qa_roundtrip as Q1
from pmodel_verify import qa_roundtrip2 as Q2
from pmodel_verify.probes import qa_roundtrip_1 as P1

DEFECT_NOTE = "알려진 결함 박제"


def test_v2_equals_v1_on_v1_probes_except_known_defect():
    flipped = []
    for it in P1.PROBES:
        a = it["args"]
        r1 = Q1.verify(it["output"], it["expected"], a).match
        r2 = Q2.verify(it["output"], it["expected"], a).match
        if r1 != r2:
            flipped.append(it)
    print("판 1 → 판 2 뒤집힌 항목:", [(x["output"], x["expected"]) for x in flipped])
    assert len(flipped) == 1 and flipped[0]["note"].startswith(DEFECT_NOTE)


def test_negative_control_v1_still_erases_short_answer():
    assert Q1.roundtrip_match("truefalse", "참.", "참") is False
    assert Q2.roundtrip_match("truefalse", "참.", "참") is True
    assert Q2.roundtrip_match("truefalse", "거짓.", "참") is False


def test_marker_only_answer_is_kept():
    assert Q2.strip_lead("가.") == "가."
    assert Q2.strip_lead("가. 6시간") == "6시간"
    assert Q2.strip_lead("참.") == "참."
    assert Q2.strip_lead("① 6시간") == "6시간"


def test_registered_without_deps_and_old_name_untouched():
    i1, i2 = V.REGISTRY["qa-roundtrip-1"], V.REGISTRY["qa-roundtrip-2"]
    assert i2.deps == () and i2.family is None and i2.version == 2
    assert i1.fn is Q1.verify and i2.fn is Q2.verify
    assert int(V.VERIFY_VERSION.split("-")[1]) >= 3  # vf-3 에서 듦(뒤 판은 모듈만 더함 — vf-4 gold_items)
