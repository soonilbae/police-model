# SPDX-License-Identifier: Apache-2.0
"""큰 원천 속도 고침(2026-11-19)의 결과 동등성 — 근접 중복 역색인·후보 뽑기 기억·사후 검사 입력 한 번 짓기가 옛 계산과 같은 답을 내는지.

옛 근접 중복은 남긴 것 전부와 짝을 짓는 제곱 계산이었다 — 여기 `_dedup_reference` 가 그 옛 식 그대로다(대조 기준)."""

from __future__ import annotations

import random
from types import SimpleNamespace

import qagen_testlib as T
from pmodel_qagen import gencore as G
from pmodel_qagen import qakit as K
from pmodel_qagen import qgchk as Q


def _dedup_reference(outcomes, units):
    """옛 `dedup_pass` 의 판정 그대로(남긴 것 전부와 순서대로 짝, 처음 문턱을 넘는 것)."""
    kept, dropped = [], {}
    for o in sorted(outcomes, key=lambda x: x.unit_id):
        if o.status != "generated" or not o.text:
            continue
        su = units[o.unit_id]
        q = Q.final_text(su, o.text)
        sq, sqa = K.shingles(q), K.shingles(q + " ⟂ " + su.expected_answer)
        hit = None
        for kid, kchunk, kq, kqa, kfact in kept:
            if kfact == su.fact_id:
                continue
            a, b = (sq, kq) if kchunk == su.chunk.id else (sqa, kqa)
            j = K.jaccard(a, b)
            if j >= K.DEDUP_JACCARD:
                hit = (kid, round(j, 3))
                break
        if hit:
            dropped[o.unit_id] = {"of": hit[0], "jaccard": hit[1]}
        else:
            kept.append((o.unit_id, su.chunk.id, sq, sqa, su.fact_id))
    return dropped


def _synthetic(seed: int, n: int):
    rng = random.Random(seed)
    base = [
        "경찰관 직무집행법에 따를 때 경찰관이 불심검문을 위하여 동행을 요구할 수 있는 시간의 상한은 얼마입니까?",
        "형사소송법상 현행범인을 체포한 경우 영장을 청구하여야 하는 기한은 언제까지입니까?",
        "도로교통법에 따를 때 음주운전으로 면허가 취소되는 혈중알코올농도 기준은 무엇입니까?",
        "짧은 질문",
        "가",
    ]
    answers = ["6시간", "48시간 이내", "0.08퍼센트 이상", "답", "가"]
    units, outs = {}, []
    for i in range(n):
        k = rng.randrange(len(base))
        q = list(base[k])
        for _ in range(rng.choice([0, 0, 1, 2, 5])):
            q[rng.randrange(len(q))] = rng.choice("가나다 ")
        chunk = f"c{rng.randrange(6)}"
        fact = f"{chunk}@{rng.randrange(3)}"
        uid = f"u{rng.randrange(10**6):06d}-{i}"
        units[uid] = SimpleNamespace(
            slot=SimpleNamespace(form="span_question", truth=None, swap_to=None),
            chunk=SimpleNamespace(id=chunk),
            fact_id=fact,
            expected_answer=answers[k] + ("다" if rng.random() < 0.2 else ""),
            span=answers[k],
        )
        o = G.UnitOutcome(
            uid,
            "generated" if rng.random() < 0.9 else "check_failed",
            text="".join(q),
            attempts=[{"attempt": 0, "c1": {"qg.dedup": "pass"}}],
        )
        o.extra = {}
        outs.append(o)
    return units, outs


def test_dedup_inverted_index_equals_quadratic_reference():
    """같은 조각(질문끼리)·다른 조각(질문 + 정답)·같은 사실 건너뜀·짧은 글(8 자 미만 한 덩이) 섞인 합성 입력에서 판정·짝·자카드가 옛 식과 같다."""
    total = 0
    for seed in range(6):
        units, outs = _synthetic(seed, 300)
        want = _dedup_reference(outs, units)
        got = Q.dedup_pass(outs, units)
        assert got == want, seed
        total += len(got)
        for o in outs:
            if o.unit_id in got:
                assert o.status == "check_failed" and o.reasons == ["qg.dedup"]
    assert total > 50, "대조가 의미 있으려면 중복이 충분히 나야 함"


def test_candidate_memo_same_candidates_and_counts():
    """기억 안 두 번째 호출도 같은 후보·같은 거른 이유 수(부른 쪽 사전에 더함)를 내고, 기억은 벗어나면 버려진다."""
    texts = [T.LAW_TEXT, T.MANUAL_TEXT, T.PREC_TEXT]
    plain = []
    for t in texts:
        d, r = {}, {}
        plain.append((K.extract_candidates(t, stratum="manual", drops=d, recorded=r), d, r))
    assert all(c for c, _d, _r in plain[:2]), "후보가 있는 글이어야 대조가 의미 있음"
    with K.candidate_memo():
        for _ in range(2):
            for t, (c0, d0, r0) in zip(texts, plain, strict=True):
                d, r = {}, {}
                assert K.extract_candidates(t, stratum="manual", drops=d, recorded=r) == c0
                assert (list(d.items()), r) == (list(d0.items()), r0)
                gen = iter(K.FC.DEFAULT_BOUNDARY_TERMS)  # 한 번만 읽히는 경계어도 같은 열쇠
                assert K.extract_candidates(t, boundary_terms=gen, stratum="manual") == c0
        assert K._CAND_MEMO  # 기억이 실제로 쓰임
    assert K._CAND_MEMO is None
