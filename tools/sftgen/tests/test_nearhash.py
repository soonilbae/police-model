# SPDX-License-Identifier: Apache-2.0
"""근접 대조 해시 사본(계약 §11 B4 · GE130·GE131) — 출처 pbench 의 함수와 같은 결과인지 **시험에서만** pbench 를 import 해 대조한다(제품 코드는 import 하지 않음).

① 고정 글의 정규화·조각·밴드 열쇠·완전 일치 열쇠·짧은 글 규칙이 pbench `norm`·`near`·`mhash` 와 같음
② final_gen 판정(`gen.near_human` 의 질문 대조 부분)과 같은 결론 — 같은 글 → 근접 · 한 낱말 바꾼 긴 글 → 밴드로 근접 · 무관한 글 → 아님 · 짧은 글 → 대조 안 함
③ 음성 대조: 밴드 매개변수를 바꾼 색인 규칙은 precheck 재료(`rules_problems`)가 거부
④ (있으면) 승인된 근접 색인의 실제 항목 — 색인 행으로 지은 NearIndex 에서 그 항목 자신의 열쇠가 완전 일치로 잡힘
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from pmodel_sftgen import nearhash as NH

REPO = Path(__file__).resolve().parents[3]
PBENCH = REPO / "tools" / "pbench" / "src"
if str(PBENCH) not in sys.path:
    sys.path.insert(0, str(PBENCH))

from pmodel_pbench import gen as PG  # noqa: E402
from pmodel_pbench import mhash as PMH  # noqa: E402
from pmodel_pbench import near as PN  # noqa: E402
from pmodel_pbench import norm as PNORM  # noqa: E402

TEXTS = [
    "「경찰관 직무집행법」에 따라 경찰관이 불심검문을 할 때 지켜야 할 절차는 무엇입니까?",
    "유실물을 접수한 경찰관은 7일 이내에 공고하여야 하는가?",
    "보호조치의 기간은 24시간을 초과할 수 없다는 규정의 취지를 설명하십시오.",
    "짧은 글",
    "",
]
ND = SimpleNamespace(short_min_words=3, answer_token_vocab=["O", "X", "예", "아니오"])


def test_constants_match_pbench():
    assert (NH.SHINGLE_N, NH.BANDS, NH.ROWS, NH.GEN_MIN_BAND_HITS, NH.GEN_LEN_RATIO) == (
        PN.SHINGLE_N,
        PN.BANDS,
        PN.ROWS,
        PN.GEN_MIN_BAND_HITS,
        PN.GEN_LEN_RATIO,
    )
    assert NH.NORM_VERSION == PNORM.NORM_VERSION


@pytest.mark.parametrize("t", TEXTS)
def test_hash_functions_match_pbench(t):
    assert NH.norm(t) == PNORM.norm(t)
    n = NH.norm(t)
    assert NH.shingle_hashes(n) == PN.shingle_hashes(n)
    assert NH.bands_of(n) == PN.bands_of(n)
    assert NH.exact_key(n) == PN.exact_key(n)
    assert NH.key_question(t) == PNORM.key_question(t)
    sig = NH.oph_signature(NH.shingle_hashes(n), NH.SLOTS)
    assert sig == PMH.oph_signature(PN.shingle_hashes(n), PN.SLOTS)
    if sig is not None:
        assert NH.band_keys(sig, NH.BANDS, NH.ROWS) == PMH.band_keys(sig, PN.BANDS, PN.ROWS)
    assert NH.skip_reason(t, ND.short_min_words, ND.answer_token_vocab) == PN.skip_reason(t, [], ND)


def _rows(texts):
    out = []
    for i, t in enumerate(texts):
        n = NH.norm(t)
        out.append(
            {
                "bands": NH.bands_of(n),
                "eval_ref": f"e{i}",
                "exact_key": NH.exact_key(n),
                "len_norm": len(n),
                "suite": "x",
            }
        )
    return out


def _pbench_near(q: str, rows, rules) -> bool:
    idx = PG.NearIdx(rows, rules)
    it = {"prompt": {"question": q, "options": []}, "answer": {"text": ""}}
    nd = SimpleNamespace(
        short_min_words=ND.short_min_words,
        answer_token_vocab=ND.answer_token_vocab,
        missing=lambda: False,
    )
    return PG.near_human(it, idx, set(), nd)


SEALED = [
    "경찰관이 불심검문을 하면서 신분증을 제시하지 아니한 경우 그 효력은 어떻게 되는지 판례의 입장을 설명하시오.",
    "유실물법에 따라 습득물을 경찰서에 제출한 습득자가 보상금을 청구할 수 있는 기간은 언제까지인가?",
]


@pytest.mark.parametrize(
    "q, want",
    [
        (SEALED[0], True),  # 같은 글
        (SEALED[0].replace("판례의", "법원의"), True),  # 한 낱말 바꾼 긴 글 — 밴드 충돌
        ("교통사고 조사 보고서의 작성 요령을 단계별로 설명하십시오.", False),  # 무관
        ("짧은 질문", False),  # 짧은 글 규칙 — 대조 안 함
    ],
)
def test_near_decision_matches_pbench_final_gen(q, want):
    rules = {**NH.RULES, "tmpl": {"affixes": {}}}
    idx = NH.NearIndex.from_rows(_rows(SEALED), rules)
    got = NH.near_check(
        q, idx, short_min_words=ND.short_min_words, answer_token_vocab=ND.answer_token_vocab
    )
    assert got.near is want
    assert _pbench_near(q, _rows(SEALED), rules) is want


def test_template_affix_variant_matches_pbench():
    """색인의 틀 조각(머리 해시)을 뗀 변형으로 완전 일치 — pbench gen.gen_variants 와 같은 규칙."""
    head = "다음중옳은것은"
    core = NH.norm("경찰관 직무집행법상 보호조치의 최장 기간")
    rules = {
        **NH.RULES,
        "tmpl": {
            "affixes": {"x": {"head": {"chars": len(head), "sha256": NH.sha(head)}, "tail": None}}
        },
    }
    rows = [
        {
            "bands": NH.bands_of(core),
            "eval_ref": "e0",
            "exact_key": NH.exact_key(core),
            "len_norm": len(core),
            "suite": "x",
        }
    ]
    q = "다음 중 옳은 것은? 경찰관 직무집행법상 보호조치의 최장 기간"
    idx = NH.NearIndex.from_rows(rows, rules)
    assert NH.near_check(q, idx, short_min_words=3, answer_token_vocab=[]).near
    assert _pbench_near(q, rows, rules)


def test_negative_control_band_params_rejected():
    assert NH.rules_problems({**NH.RULES}) == []
    assert NH.rules_problems({**NH.RULES, "bands": 20})
    assert NH.rules_problems({**NH.RULES, "shingle": {"n": 20, "unit": "char"}})


def test_approved_near_index_item_matches_itself():
    d = Path("/DATA/police-model/output/pbench/near-index-v01/7c231ef9215f")
    if not (d / "items").is_dir():
        pytest.skip("승인 근접 색인이 이 기계에 없음")
    import json  # noqa: PLC0415

    import zstandard  # noqa: PLC0415

    with open(d / "items" / "shard_000000.jsonl.zst", "rb") as fh:
        rows = [
            json.loads(x)
            for x in zstandard.ZstdDecompressor().stream_reader(fh).read().decode().splitlines()
            if x
        ]
    rules = json.loads((d / "index.json").read_text(encoding="utf-8"))["rules"]
    assert NH.rules_problems(rules) == [], (
        "승인 색인의 규칙 판이 이 사본과 같아야 함(precheck inputs.near_rules_known)"
    )
    idx = NH.NearIndex.from_rows(rows, rules)
    assert len(idx.exact) == len({r["exact_key"] for r in rows}) and idx.has_bands
