# SPDX-License-Identifier: Apache-2.0
"""문장 맞대기(엔진 설계 §E9.10 (나) GE68 · (마) 회차 4): 짝 표 결정성 · 판 2.14 부터 판정 칸이 문장 맞대기(변형 폴더 없음) · rp.align 이 generate 요청 쪽 플러그인. 네트워크 없음."""

from __future__ import annotations

import pytest
from pmodel_rephrase import packdata as PK
from pmodel_rephrase import plugins as PL
from pmodel_rephrase import rpalign as A
from pmodel_rephrase._vendor.pmodel_gen import rejudge as RJ
from pmodel_rephrase._vendor.pmodel_gen.errors import GenError

SRC = "경찰관은 즉시 보고하여야 한다. 다만 긴급한 경우에는 사후에 보고할 수 있다. 보고는 서면으로 한다."
OUT = "경찰관은 바로 보고해야 합니다. 보고는 서면으로 합니다. 새로 더한 문장입니다."


def test_pair_table_is_deterministic_and_marks_dropped_and_added():
    t1, n1 = A.pair_table(SRC, OUT)
    t2, n2 = A.pair_table(SRC, OUT)
    assert (t1, n1) == (t2, n2) == (t1, 4)
    lines = t1.splitlines()
    assert "↔ (후보에 없음)" in lines[1] and "다만 긴급한" in lines[1], "빠진 단서 문장"
    assert lines[3].startswith("짝 4: (원문에 없음)"), "덧붙인 문장"
    assert A.align([], []) == []
    # 순서를 지킴 — 앞뒤를 바꾼 두 문장은 엇갈린 짝 둘이 아니라 짝 하나 + 덧붙음 + 빠짐으로 나옴
    swapped = A.align(
        ["가나다라 마바사.", "아자차카 타파하."], ["아자차카 타파하.", "가나다라 마바사."]
    )
    assert [(s, o) for s, o, _ in swapped] == [([], [0]), ([0], [1]), ([1], [])]


def test_pack_214_moved_the_aligned_variant_into_the_judge_cell():
    """판 2.14(D2-0486 ① — 판정 비교 회차 4): 변형 폴더는 없어지고 판정 칸 프롬프트·스키마가 문장 맞대기 글이 됨(요청 지문에 듦)."""
    pk = PK.pack()
    assert pk.variant_files == {} and "judge_variants" not in pk.decl
    assert pk.decl["version"] == "2.14" and "judge" not in (pk.decl.get("loop") or {})
    tpl = pk.prompt("judge")
    assert "{aligned_pairs}" in tpl and "{pair_count}" in tpl
    assert "pairs" in pk.schema(pk.decl["flow"]["judge"]["schema"]).obj["required"]


def test_align_plugin_is_a_generate_request_plugin_from_pack_214():
    reg = PL.REGISTRY
    assert reg.get("context", "rp.align").fn is A.align_context
    res = reg.resolve(PK.pack())
    assert "rp.align" in {d["name"] for d in res.request_descriptors()}
    with pytest.raises(
        GenError
    ) as e:  # 변형을 판정 칸으로 옮겨 rejudge 의 aligned 갈래는 더 쓸 수 없음
        RJ.judge_variant_of(None, PK.pack(), "aligned", reg)
    assert e.value.error == "pack_invalid"
    assert RJ.judge_variant_of(None, PK.pack(), "single", reg) is None
