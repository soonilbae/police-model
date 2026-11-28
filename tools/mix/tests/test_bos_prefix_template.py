# SPDX-License-Identifier: Apache-2.0
"""BOS 접두 짝 규칙(D2-0716 ②, docs/tools/mix.md §15.8) — 구현자 몫의 최소 양성 시험.

토크나이저 = Gemma 지시 판 꼴(`<|bos|>` 특수 토큰·bos_token 있음·후처리기 없음 → 빈 문자열 인코딩 `[]`) + audit `bos_prefix` 칸(ckpt 가 틀 머리에서 얻은 기록).
규칙 2 → 접두 `[bos id]`. 음성 대조·결함 대역(칸 값이 BOS 가 아님·E 가 비지 않은데 칸 있음·꼴 깨짐)·규칙 끈 대역은 시험자(GB-T) 몫.
"""

from __future__ import annotations

import json
from array import array
from typing import Any

import census_fixture as CF
import pytest
from pmodel_mix import binidx as B
from pmodel_mix import checks


@pytest.fixture(scope="module")
def cw(tmp_path_factory: pytest.TempPathFactory) -> CF.World:
    return CF.World(tmp_path_factory.mktemp("chat_bos_world"), chat_bos=True)


def _bid(w: CF.World) -> int:
    return int(w.tokenizer().token_to_id("<|bos|>"))


def test_rule2_reads_audit_prefix(cw: CF.World):
    """재료 확인 + 규칙 2: 빈 문자열 인코딩은 비고, 함수는 audit 칸의 접두를 냄."""
    assert list(cw.tokenizer().encode("", add_special_tokens=True).ids) == []
    assert checks.bos_prefix_ids(cw.tok_art) == [_bid(cw)]


def test_cpt_and_count_use_template_head_prefix(cw: CF.World):
    """cpt-tiny 의 blend.json 접두 = [b]·모든 문서 머리 [b]·census tokens_kept = tokens_text + docs_kept × 2 = cpt 토큰 합."""
    b = _bid(cw)
    rc, st, err = CF.run_cpt(cw, cw.root / "run-cpt")
    assert rc == 0, err
    d = cw.out / st["binidx"]
    blend: dict[str, Any] = json.loads((d / "blend.json").read_text())
    assert blend["bos_prefix_ids"] == [b]
    n = 0
    for ds in blend["datasets"]:
        _p, idx = B.read_index(d / f"{ds['path']}.idx")
        raw = array("i")
        raw.frombytes((d / f"{ds['path']}.bin").read_bytes())
        for ptr, ln in zip(idx["pointers"], idx["lengths"], strict=True):
            doc = list(raw[ptr // 4 : ptr // 4 + ln])
            assert doc[0] == b and doc.count(b) == 1 and doc[-1] == blend["doc_sep_id"]
            n += 1
    assert n > 0
    rc, st2, err = CF.run_count(
        cw.out, cw.root / "run-count", cw.params(num_workers=1), name="chat-bos-count"
    )
    assert rc == 0, err
    c = CF.load_census(cw.out, st2)
    assert c["tokenizer"]["bos_prefix_ids"] == [b]
    t = c["totals"]
    assert t["tokens_kept"] == t["tokens_text"] + t["docs_kept"] * 2
    meas = json.loads((d / "measures.json").read_text())
    assert meas["mix.tokens_total"] == t["tokens_kept"]
