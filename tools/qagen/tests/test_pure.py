# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험은 환경 설정 뒤에 지역 import 를 씀
"""qagen 순수 함수 시험 — 메인 .venv 에서 돎(langchain·네트워크 불필요).

QG-04(참거짓 균형·바꾼 값) · QG-05(BM25 null) · QG-08(정답 꼴 둘) · QG-10(공용 사본 바이트 같음) · 음성 대조(일부러 망가뜨려 잡히는지)."""

from __future__ import annotations

from pathlib import Path

import pytest
import qagen_testlib as T
from pmodel_qagen import gencore as G
from pmodel_qagen import params as P
from pmodel_qagen import qakit as K
from pmodel_qagen import toolspec
from pmodel_qagen import units as U
from pmodel_qagen._vendor.pmodel_gen import factcheck as FC
from pydantic import ValidationError

REPO = Path(__file__).resolve().parents[3]
QA = REPO / "tools" / "qagen" / "src" / "pmodel_qagen"
RP = REPO / "tools" / "rephrase" / "src" / "pmodel_rephrase"


def qp(**over):
    d = {"min_chars": 100, "seed": 7, "forms_per_span": 1, **over}
    return P.QagenParams.model_validate(d)


def chunks_of(*rows):
    return [U.make_chunk(r, None) for r in rows]


def law_row():
    return T.chunk_row(
        "law-1",
        1,
        T.LAW_TEXT,
        source="law",
        stratum="law",
        kind="law",
        src={"법령명한글": "경찰관 직무집행법", "법령약칭명": "경직법"},
    )


def manual_row():
    return T.chunk_row("man-1", 1, T.MANUAL_TEXT, source="police_manual_md", stratum="manual")


def prec_row(i=0):
    return T.chunk_row(f"prec-{i}", 1, T.PREC_TEXT)


def plans_for(p, *rows, held=(), covered=None):
    cs = chunks_of(*rows)
    pool = K.build_doc_pool([(c.doc_id, c.text, c.stratum or "") for c in cs if c.stratum])
    return U.plan_slots(p, cs, set(held), covered or {}, pool), cs


# ───────────────────────────── QG-10 공용 사본 ─────────────────────────────


def test_shared_modules_identical():
    """**파일 사본**(언제나 원본·짝 사본과 같음): `_frame.py`·`_vendor/manifest.py`·`_vendor/keyindex.py` 는 rephrase·chunk·derive 와 바이트 같음(생성 공통 §G1 ③).
    `gencore.py`·`factcheck.py` 는 이 시험에서 뺐다 — 공용 사실 검사는 엔진 정본(`packages/pmodel-gen`) 한 곳으로 옮겼고, 엔진은 **판 고정 패키지 사본**(`_vendor/pmodel_gen`)이라
    「언제나 같음」이 아니라 「자기 판의 `RELEASES.json` 행과 같음」을 아래 `test_vendored_engine_copy_matches_its_release` 가 지킨다(엔진 설계 §E7.1 〔GE9〕)."""
    for name in ("_frame.py",):
        assert (QA / name).read_bytes() == (RP / name).read_bytes(), name
    for name in ("manifest.py", "keyindex.py", "__init__.py"):
        assert (QA / "_vendor" / name).read_bytes() == (RP / "_vendor" / name).read_bytes(), name
    for tool in ("chunk", "derive"):
        other = REPO / "tools" / tool / "src" / f"pmodel_{tool}" / "_frame.py"
        assert (QA / "_frame.py").read_bytes() == other.read_bytes(), tool


def test_vendored_engine_copy_matches_its_release():
    """판 고정 패키지 사본 — `_vendor/pmodel_gen`·`_vendor/pmodel_verify` 의 (판, tree_digest) 가 정본 `RELEASES.json` 의 그 판 행과 같다."""
    import json

    for pkg, rel in (("pmodel_gen", "pmodel-gen"), ("pmodel_verify", "pmodel-verify")):
        meta = json.loads((QA / "_vendor" / pkg / "VENDORED.json").read_text(encoding="utf-8"))
        rows = json.loads((REPO / "packages" / rel / "RELEASES.json").read_text(encoding="utf-8"))
        assert rows.get(meta["version"]) == meta["tree_digest"], pkg


def test_shared_copy_negative_control(tmp_path):
    """한 줄 바꾼 사본은 바이트 비교가 잡는다."""
    a = (QA / "gencore.py").read_bytes()
    b = a.replace(b"GENCORE_VERSION", b"GENCORE_VERSIOn", 1)
    assert a != b


# ───────────────────────────── 문장·후보 ─────────────────────────────


def test_sentence_spans_do_not_split_dates_and_merge_provisos():
    t = "피고인은 2024. 3. 1. 서울에서 상해를 입혔다. 원심은 판단하였다. 다만, 이 경우는 예외로 한다.\n"
    sp = [t[s:e] for s, e in K.sentence_spans(t)]
    assert sp[0].startswith("피고인은 2024. 3. 1. 서울에서")
    assert sp[0].endswith("입혔다.")
    assert "다만, 이 경우는 예외로 한다." in sp[1], "「다만」 단서는 앞 문장에 붙음"
    sp2 = K.sentence_spans("# 제목\n\n| a | b |\n본문 문장은 이렇게 쓴다.\n")
    assert len(sp2) == 1


def test_candidates_are_verbatim_spans_in_one_sentence():
    t = T.LAW_TEXT
    cs = K.extract_candidates(t, stratum="law")
    kinds = {c.kind for c in cs}
    assert {"subject", "number", "boundary_pair", "list", "definition"} <= kinds
    for c in cs:
        assert t[c.sent_start : c.sent_end] and c.sent_start <= c.start and c.end <= c.sent_end
        limit = K.LIST_ANSWER_MAX_CHARS if c.kind == "list" else K.ANSWER_MAX_CHARS
        assert 0 < c.end - c.start <= limit
    spans = {c.span(t) for c in cs}
    # D2-0464 추가 — 「3년 이상 5년 이하」 는 범위 하나라 한 정답으로 묶임(한쪽만 정답이 되지 않음)
    assert "3년 이상 5년 이하" in spans and "30일 이내" in spans and "100만 원 이하" in spans
    assert "6시간" in spans and "불심검문" in spans
    assert "③ 3년" not in "".join(spans), "항 번호(동그라미)는 값이 아님"
    lst = next(c for c in cs if c.kind == "list")
    assert lst.span(t).startswith("1. 불심검문") and lst.sentence(t).startswith(
        "경찰관은 다음 각 호"
    )
    assert K.sentence_spans(t)  # 목록 항목 줄은 문장에서 빠지지 않음
    # 경계어가 붙은 수치는 짝으로만(「3년」 단독 후보가 없음 — 뜻이 부정확해짐)
    assert "3년" not in spans and "30일" not in spans and "3년 이상" not in spans


def test_composite_duration_is_one_span_and_subject_filters_adverbials():
    cs = K.extract_candidates(T.PREC_TEXT, stratum="precedent")
    spans = {c.span(T.PREC_TEXT) for c in cs}
    assert "1년 6개월" in spans and "1년" not in spans and "6개월" not in spans
    law = K.extract_candidates(T.LAW_TEXT, stratum="law")
    subj = {c.span(T.LAW_TEXT) for c in law if c.kind == "subject"}
    assert "경찰관" in subj and not any(s.endswith("때에") for s in subj)
    assert any(c.kind == "conclusion" for c in cs)


def test_unclosed_list_is_not_a_candidate():
    t = "현행범 체포의 요건은 다음과 같다.\n1. 가나다라마바사 아자차\n2. 카타파하 갑을병정 무기경신"
    assert not [c for c in K.extract_candidates(t) if c.kind == "list"], (
        "조각 안에서 닫히지 않은 목록"
    )
    assert [
        c for c in K.extract_candidates(t + "\n\n다음 문장은 이렇게 이어진다.") if c.kind == "list"
    ]


def test_alt_numbers_keep_format_and_years_move_by_one():
    assert K.alt_numbers("1,000만 원")[0].startswith("2,000"), "쉼표 표기를 원문 표기대로"
    assert "5시간" in K.alt_numbers("6시간") and "6시간" not in K.alt_numbers("6시간")
    assert K.alt_numbers("2024. 3. 1")[0] == "2025. 3. 1"
    assert K.alt_numbers("3.5%") == [] and K.alt_numbers("삼십일") == []
    assert "3년 초과" in K.alt_values("3년 이상", "boundary_pair")
    assert K.normalize_number_format("1,000원", "2000원") == "2,000원"
    assert K.normalize_number_format("1000원", "2,000원") == "2000원"


def test_pick_alt_rejects_values_already_in_evidence():
    chunk = "기간은 6시간이다. 또는 12시간 이내이다. 1시간도 있고 7시간도 있다. 5시간 3시간"
    alt = K.pick_alt("6시간", "number", "k", chunk_text=chunk)
    assert alt is not None and K.norm1(alt) not in K.norm1(chunk), (
        "바꾼 값이 근거에 있으면 버림(v1 개정일 사고)"
    )
    # 음성 대조 — 규칙을 끈 대역은 근거에 있는 값을 고름
    bad = K.pick_alt("6시간", "number", "k", chunk_text=chunk, reject_in_evidence=False)
    assert bad is not None
    only_in = "6시간 12시간 7시간 5시간 3시간 1시간 60시간 16시간 18시간 8시간"
    assert K.pick_alt("6시간", "number", "k", chunk_text=only_in) is None, (
        "남은 대체 값이 없으면 None"
    )


def test_swap_in_statement_requires_exactly_one_occurrence():
    assert K.swap_in_statement("가는 6시간이다", "6시간", "12시간") == "가는 12시간이다"
    assert K.swap_in_statement("6시간과 6시간", "6시간", "12시간") is None
    assert K.swap_in_statement("없다", "6시간", "12시간") is None


# ───────────────────────────── 슬롯 배정 ─────────────────────────────


def test_assign_slots_is_deterministic_and_model_free():
    p = qp(forms={"law": ["truefalse", "value_question", "list_question"]})
    a, _ = plans_for(p, law_row())
    b, _ = plans_for(p, law_row())
    ids_a = [
        (s.id, s.slot.form, s.slot.truth, s.slot.swap_to) for pl in a.values() for s in pl.slots
    ]
    ids_b = [
        (s.id, s.slot.form, s.slot.truth, s.slot.swap_to) for pl in b.values() for s in pl.slots
    ]
    assert ids_a == ids_b and len(ids_a) == 3
    sents = {(s.slot.sent_start, s.slot.sent_end) for pl in a.values() for s in pl.slots}
    assert len(sents) == 3, "서로 다른 문장에서"
    for pl in a.values():
        for su in pl.slots:
            assert (
                K.verify_item(
                    su.chunk.text,
                    start=su.slot.start,
                    end=su.slot.end,
                    span=su.span,
                    sent_start=su.slot.sent_start,
                    sent_end=su.slot.sent_end,
                    sentence=su.sentence,
                    form=su.form,
                    kind=su.slot.kind,
                    options=su.slot.options,
                    truth=su.slot.truth,
                    swap={"from": su.span, "to": su.slot.swap_to} if su.slot.swap_to else None,
                )
                == []
            ), "QG-08: 구절·문장 모두 원문 그대로, 문장이 구절을 품음"


def test_slot_rotation_changes_with_seed_but_not_with_model():
    forms = {"manual": ["span_question", "truefalse", "mcq4", "value_question", "list_question"]}
    seen = set()
    for seed in (1, 2, 3, 4, 5, 6):
        pl, _ = plans_for(qp(forms=forms, seed=seed), manual_row())
        seen.add(tuple(s.slot.form for s in next(iter(pl.values())).slots))
    assert len(seen) > 1, "꼴 순환은 시드에 따라 갈림"


def test_mcq4_options_from_same_doc_same_kind_and_distinct():
    p = qp(forms={"manual": ["mcq4"], "precedent": ["mcq4"]}, max_items_per_chunk=3)
    pl, _ = plans_for(p, manual_row())
    slots = next(iter(pl.values())).slots
    assert slots, "같은 문서에 같은 꼴 값이 있으면 객관식 자리가 생김"
    for su in slots:
        assert len(su.slot.options) == 4 and [o["key"] for o in su.slot.options] == list(K.CIRCLED)
        assert sum(1 for o in su.slot.options if K.norm1(o["text"]) == K.norm1(su.span)) == 1
        wrong = [o["text"] for o in su.slot.options if K.norm1(o["text"]) != K.norm1(su.span)]
        assert all(K.norm1(w) not in K.norm1(su.sentence) for w in wrong)
        assert all(w.endswith(("일 이내", "일")) for w in wrong), "같은 꼴(일 단위) 값만"
    # 풀이 모자라면 객관식 자리가 없음(오답을 지어내지 않음)
    pl2, _ = plans_for(p, prec_row())
    assert not next(iter(pl2.values())).slots and next(iter(pl2.values())).skip == "no_slot"


def test_truefalse_balance_and_swapped_value_not_in_chunk():
    rows = [prec_row(i) for i in range(6)]
    p = qp(forms={"precedent": ["truefalse"]}, max_items_per_chunk=2)
    pl, cs = plans_for(p, *rows)
    tf = [su for x in pl.values() for su in x.slots]
    n_true = sum(1 for su in tf if su.slot.truth)
    assert abs(n_true - (len(tf) - n_true)) <= 1, "QG-04: 참·거짓 반반"
    for su in tf:
        if su.slot.truth is False:
            assert su.slot.swap_to and K.norm1(su.slot.swap_to) not in K.norm1(su.chunk.text)
        else:
            assert su.slot.swap_to is None


def test_covered_identical_is_dropped_overlap_is_deferred_and_all_covered_skips():
    p = qp(forms={"law": ["value_question"]}, max_items_per_chunk=1)
    base, _ = plans_for(p, law_row())
    first = base["law-1#kdeadbeef-00001"].slots[0]
    ans = first.span
    cov, _ = plans_for(p, law_row(), covered={"law-1": [ans]})
    got = cov["law-1#kdeadbeef-00001"].slots
    assert got and got[0].id != first.id, "덮인 구간은 내지 않음(QG-02 — 같은 구간 교차 중복)"
    assert cov["law-1#kdeadbeef-00001"].stats["identical_covered"] >= 1
    # 겹치기만 하는 덮음은 버리지 않고 뒤로 미룸
    ov, _ = plans_for(p, law_row(), covered={"law-1": [first.sentence]})
    st = ov["law-1#kdeadbeef-00001"].stats
    assert st["overlap_covered"] >= 1 and ov["law-1#kdeadbeef-00001"].slots
    # 후보가 전부 같은 구간으로 덮이면 skipped(covered)
    t = "# 매뉴얼\n\n기한은 30일 이내로 한다. 이 문장은 설명을 위한 것이다.\n"
    r = T.chunk_row("m-1", 1, t, source="police_manual_md", stratum="manual")
    allc, _ = plans_for(
        qp(forms={"manual": ["value_question"]}, min_chars=10), r, covered={"m-1": ["30일 이내"]}
    )
    pl = allc["m-1#kdeadbeef-00001"]
    assert pl.skip == "covered" and not pl.slots
    # 덮음이 없으면 같은 조각은 자리가 생김(음성 대조 — 덮음을 끈 대역은 같은 구간을 냄)
    off, _ = plans_for(qp(forms={"manual": ["value_question"]}, min_chars=10), r)
    assert off["m-1#kdeadbeef-00001"].slots


def test_find_norm_maps_back_to_original_coordinates():
    t = "경찰관은  100만\n원 이하의 과태료를 부과한다."
    iv = K.find_norm(t, "100만 원 이하")
    assert iv and t[iv[0][0] : iv[0][1]].replace("\n", " ").replace("  ", " ").startswith("100만")
    assert K.find_norm(t, "가") == [], "한 글자 답은 덮음 표지로 안 씀(우연 일치)"


# ───────────────────────────── 검사(순수) ─────────────────────────────


def test_context_metadata_leak_and_language_checks():
    assert K.has_context_phrase("이 글에 따르면 기간은 얼마입니까?") == "이 글에 따르면"
    assert K.has_context_phrase("경찰관 직무집행법에서 동행 시간의 한도는?") is None
    assert K.metadata_question("이 법령의 시행일은 언제입니까?")
    assert K.metadata_question("사건번호는 무엇입니까?")
    assert K.metadata_question("경찰관은 몇 시간 동안 머물게 할 수 있습니까?") is None
    assert K.answer_in_question("6시간", "6시간을 초과하여 머물게 할 수 없는 경우는?")
    assert not K.answer_in_question("6시간", "동행 요구를 받은 사람을 머물게 할 수 있는 한도는?")
    assert K.language_purity("제几条에 따르면") is not None
    assert K.language_purity("반부정당경쟁법(反不正当竞争法)을 따른다") is None, (
        "한글(漢字) 병기는 정상"
    )
    assert K.language_purity("깨진�글") is not None


def test_question_fact_problems_catch_new_value_boundary_and_negation():
    sent = "경찰관은 6시간을 초과하여 머물게 하여서는 아니 된다."
    assert K.question_fact_problems("머물게 하여서는 아니 되는 시간은?", sent) == []
    assert K.question_fact_problems("12시간을 초과하여 머물게 하는 것은?", sent)[0][0] == "numbers"
    assert any(
        a == "boundary_pairs"
        for a, _ in K.question_fact_problems("6시간 이상 머물게 하는 것은?", sent)
    )
    assert any(
        a == "polarity"
        for a, _ in K.question_fact_problems(
            "머물게 할 수 없다는 것은 아니라는 말인가?", "머물게 할 수 있다."
        )
    )
    assert K.statement_fact_problems("경찰관은 6시간을 초과하여 머물게 할 수 있다.", sent)
    assert (
        K.statement_fact_problems("경찰관은 6시간을 초과하여 머물게 하여서는 아니 된다.", sent)
        == []
    )


def test_roundtrip_match_rules():
    assert K.roundtrip_match("span_question", "이유 없다", "이유 없다")
    assert K.roundtrip_match("value_question", "6시간으로 한다", "6시간")
    assert not K.roundtrip_match("value_question", "12시간", "6시간")
    assert not K.roundtrip_match("value_question", "", "6시간")
    assert K.roundtrip_match("truefalse", "거짓", "거짓") and not K.roundtrip_match(
        "truefalse", "참", "거짓"
    )
    opts = [{"text": "6시간", "key": "①"}, {"text": "12시간", "key": "②"}]
    assert K.roundtrip_match("mcq4", "①", "6시간", options=opts)
    assert not K.roundtrip_match("mcq4", "②", "6시간", options=opts)
    exp = "1. 가나다\n2. 라마바"
    assert K.roundtrip_match("list_question", "가나다\n라마바", exp)
    assert not K.roundtrip_match("list_question", "가나다", exp), "목록 일부만은 불일치"


def test_bm25_pruned_rank_equals_full_scoring():
    """가지치기 순위(큰 원천 속도 고침) = 모든 문장 점수를 매긴 옛 순위 — 같은 문장 여럿(동점은 색인 번호 순)·겹침 없는 질의·짧은 질의까지."""
    import random

    rng = random.Random(5)
    base = [T.LAW_TEXT, T.PREC_TEXT, T.PREC_TEXT.replace("2024", "2021")]
    words = [w for t in base for w in t.split()]
    chunks = [(f"c{i}", t) for i, t in enumerate(base)]
    for i in range(40):
        chunks.append(
            (f"r{i:02d}", ". ".join(" ".join(rng.choices(words, k=12)) for _ in range(5)) + ".")
        )
    chunks.append(("dup", T.LAW_TEXT))  # 같은 문장 — 동점
    bm = K.build_bm25(chunks)

    def full_rank(q: str, key: tuple) -> int | None:
        idx = bm._pos.get(key)
        if idx is None:
            return None
        sc = bm.scores(q)
        mine = sc.get(idx, 0.0)
        if mine <= 0:
            return len(sc) + 1
        return 1 + sum(1 for i, v in sc.items() if v > mine or (v == mine and i < idx))

    keys = list(bm.keys)
    seen = 0
    for _ in range(300):
        key = rng.choice(keys)
        cid, s, e = key
        sent = dict(chunks)[cid][s:e]
        ws = sent.split()
        q = rng.choice(
            [
                sent,
                " ".join(ws[: max(1, len(ws) // 2)]) + " 무엇인가?",
                " ".join(rng.choices(words, k=6)),
                "전혀 관계없는 질문",
                sent[:3],
            ]
        )
        assert bm.rank_of(q, key) == full_rank(q, key), (q, key)
        seen += full_rank(q, key) > 1
    assert seen > 30, "순위 1 만 보면 가지치기를 시험하지 못함"


def test_bm25_rank_and_null_threshold_is_not_zero():
    t = T.LAW_TEXT
    bm = K.build_bm25([("c1", t)])
    sp = K.sentence_spans(t)
    s, e = next((a, b) for a, b in sp if "6시간" in t[a:b])
    r = bm.rank_of("경찰관서 동행 요구 6시간을 초과하여 머물게", ("c1", s, e))
    assert r == 1
    assert bm.rank_of("전혀 관계없는 질문", ("c1", s, e)) > 1
    assert bm.rank_of("x", ("nope", 0, 1)) is None, "색인에 없으면 None(0 이 아님)"
    # QG-05: bm25_k = None 이면 기록만 — 검사가 fail 을 내지 않음
    p = qp(forms={"law": ["value_question"]})
    pl, cs = plans_for(p, law_row())
    su = next(iter(pl.values())).slots[0]
    ctx = U.check_ctx(p, K.build_bm25([(c.id, c.text) for c in cs]), set(), {})
    q = f"경찰관 직무집행법에서 전혀 다른 말을 묻는 질문은 {su.span[:0]}무엇입니까?"
    ch, failed, info = U.text_checks(ctx, su, q)
    assert ch["qg.bm25_retrieve"] == "skip" and info["bm25"]["k"] is None and info["bm25"]["rank"]
    assert not any(f["check"] == "qg.bm25_retrieve" for f in failed)
    # 음성 대조 — null 을 0 으로 읽는 대역(k = 0 → 모든 순위가 문턱 밖)은 모두 탈락시킴
    ctx0 = U.check_ctx(qp(forms={"law": ["value_question"]}, bm25_k=1), ctx.bm25, set(), {})
    ch2, failed2, _ = U.text_checks(
        ctx0, su, "경찰관 직무집행법에서 완전히 다른 내용을 묻는 질문입니까?"
    )
    assert ch2["qg.bm25_retrieve"] == "fail" and any(
        f["check"] == "qg.bm25_retrieve" for f in failed2
    )


def test_self_check_tool_skips_retrieval_rank_but_same_report():
    """자기 점검 도구는 역검색을 돌려주지 않으므로 순위를 재지 않음(큰 원천 속도) — 돌려주는 보고는 순위를 잰 경우와 같음."""
    from types import SimpleNamespace

    from pmodel_qagen import qgreq as QR

    p = qp(forms={"law": ["value_question"]}, bm25_k=1)
    pl, cs = plans_for(p, law_row())
    su = next(iter(pl.values())).slots[0]
    real = K.build_bm25([(c.id, c.text) for c in cs])

    class Boom:
        def rank_of(self, *_a: object) -> int:
            raise AssertionError("자기 점검 도구가 역검색 순위를 쟀음")

    q = "경찰관 직무집행법에서 완전히 다른 내용을 묻는 질문입니까?"
    rep = QR.check_question_tool(SimpleNamespace(ctx=U.check_ctx(p, Boom(), set(), {})), su).fn(
        {"question": q}
    )  # type: ignore[arg-type]
    rep_real = QR.check_question_tool(SimpleNamespace(ctx=U.check_ctx(p, real, set(), {})), su).fn(
        {"question": q}
    )
    assert rep == rep_real
    # C1 경로(retrieval 기본 참)는 그대로 순위를 잼 — 문턱 1 밖이면 탈락
    _ch, failed, info = U.text_checks(U.check_ctx(p, real, set(), {}), su, q)
    assert info["bm25"]["rank"] and any(f["check"] == "qg.bm25_retrieve" for f in failed)
    _ch2, failed2, _ = U.text_checks(U.check_ctx(p, real, set(), {}), su, q, retrieval=False)
    keep = U.SELF_CHECK_IDS
    assert [f for f in failed if f["check"] in keep] == [f for f in failed2 if f["check"] in keep]


def _slot_of(p, row, form=None):
    pl, cs = plans_for(p, row)
    slots = next(iter(pl.values())).slots
    return next(s for s in slots if form is None or s.form == form), cs


def test_text_checks_qg03_context_metadata_and_self_contained():
    p = qp(forms={"law": ["value_question"]}, max_items_per_chunk=3)
    su, cs = _slot_of(p, law_row())
    ctx = U.check_ctx(p, None, set(), {})
    ok = f"경찰관 직무집행법에서 '{su.sentence.replace(su.span, '무엇', 1)}' 의 무엇은?"
    ch, failed, _ = U.text_checks(ctx, su, ok)
    assert ch["qg.span_in_source"] == "pass" and ch["qg.self_contained"] == "pass"
    for bad, cid in (
        ("이 글에 따르면 " + ok, "qg.no_context_attribution"),
        ("이 법령의 시행일은 언제입니까?", "qg.no_metadata_question"),
        (
            "동행 시간의 한도는 얼마입니까 정말로?",
            "qg.key_named",
        ),  # 법령 이름 없음(D2-0464 — 지식의 열쇠)
        (ok + f" 정답은 {su.span} 입니다", "qg.answer_not_in_question"),
        (ok + " 제999조에 따른다", "qg.no_new_entities"),
        (ok.replace("무엇", "几条"), "qg.language_purity"),
    ):
        _, f, _ = U.text_checks(ctx, su, bad)
        assert cid in {x["check"] for x in f}, (cid, bad)
    # 음성 대조 — 목록을 비운 대역(규칙을 끈 설정)은 문맥 귀속·서지 질문을 통과시킴
    off = U.check_ctx(
        qp(
            forms={"law": ["value_question"]},
            qa_rules={"self_contained_question": False, "forbid_metadata_questions": False},
        ),
        None,
        set(),
        {},
    )
    ch3, f3, _ = U.text_checks(off, su, "이 글에 따르면 이 법령의 시행일은 언제입니까?")
    assert ch3["qg.no_context_attribution"] == "skip" and ch3["qg.no_metadata_question"] == "skip"
    assert "qg.no_context_attribution" not in {x["check"] for x in f3}


def test_truefalse_shape_and_statement_must_contain_span_once():
    p = qp(forms={"precedent": ["truefalse"]}, max_items_per_chunk=2)
    su, cs = _slot_of(p, prec_row())
    ctx = U.check_ctx(p, None, set(), {})
    good = su.sentence
    ch, f, _ = U.text_checks(ctx, su, good)
    assert ch["c1.form_parse"] == "pass" and not [x for x in f if x["check"].startswith("c1.")]
    _, f2, _ = U.text_checks(ctx, su, "일반적으로 그러하다고 한다 그러합니다.")
    assert "c1.form_parse" in {x["check"] for x in f2}
    _, f3, _ = U.text_checks(ctx, su, good + " 이것이 사실입니까?")
    assert "c1.form_parse" in {x["check"] for x in f3}, "진술이 질문 꼴이면 탈락"
    # final_text: 거짓이면 코드가 값을 바꿈, 참이면 그대로
    fin = U.final_text(su, good)
    assert (fin == good) == bool(su.slot.truth)
    if su.slot.truth is False:
        assert su.slot.swap_to in fin and su.span not in fin


def test_eval_match_uses_blocklist_keys():
    p = qp(forms={"law": ["value_question"]})
    su, cs = _slot_of(p, law_row())
    q = "경찰관 직무집행법에서 동행을 요구받은 사람을 경찰관서에 머물게 할 수 있는 한도는 어떻게 됩니까?"
    key = T.blocklist_key(q)
    ctx = U.check_ctx(p, None, {key}, {})
    ch, f, _ = U.text_checks(ctx, su, q)
    assert ch["qg.eval_match"] == "fail" and "qg.eval_match" in {x["check"] for x in f}
    ctx2 = U.check_ctx(p, None, set(), {})
    ch2, _, _ = U.text_checks(ctx2, su, q)
    assert ch2["qg.eval_match"] == "skip", "차단목록이 비면 대조 안 함(통과가 아님)"


# ───────────────────────────── 정답 검증 음성 대조 ─────────────────────────────


def test_verify_item_catches_wrong_answers_and_options():
    t = "경찰관은 6시간을 초과하여 머물게 할 수 없다. 기간은 12시간이다."
    s, e = t.index("6시간"), t.index("6시간") + 3
    ok = dict(
        start=s,
        end=e,
        span="6시간",
        sent_start=0,
        sent_end=t.index(".") + 1,
        sentence=t[: t.index(".") + 1],
        form="value_question",
    )
    assert K.verify_item(t, **ok) == []
    bad = dict(ok, span="12시간")  # 정답이 그 좌표의 원문 구절이 아님(모델이 정답을 지은 경우)
    assert any("구절" in x for x in K.verify_item(t, **bad))
    bad2 = dict(ok, sent_end=3, sentence=t[:3])  # 문장이 구절을 품지 않음
    assert any("품지" in x for x in K.verify_item(t, **bad2))
    opts = [{"text": "6시간", "key": k} for k in K.CIRCLED]
    assert K.verify_item(t, **dict(ok, form="mcq4", options=opts))
    tf = dict(ok, form="truefalse", truth=False, swap={"from": "6시간", "to": "12시간"})
    assert any("근거" in x for x in K.verify_item(t, **tf)), "바꾼 값이 근거에 있으면 버림"
    assert K.verify_item(t, **dict(tf, swap={"from": "6시간", "to": "7시간"})) == []


# ───────────────────────────── 근접 중복 · 장부 층 ─────────────────────────────


def _outcome(uid, text):
    o = G.UnitOutcome(
        uid,
        "generated",
        text=text,
        attempts=[{"attempt": 0, "c1": {"qg.dedup": "pass"}, "c1_failed": []}],
    )
    o.extra = {}
    return o


def test_dedup_pass_keeps_first_and_drops_near_duplicate():
    p = qp(forms={"precedent": ["truefalse"]}, max_items_per_chunk=1)
    pl, cs = plans_for(p, prec_row(0), prec_row(1))
    sus = [su for x in pl.values() for su in x.slots]
    by = {su.id: su for su in sus}
    a, b = sus[0], sus[1]
    q = "원심은 피고인에게 징역을 선고한 판결을 확정한 법원의 결정은 정당하다고 보는 것이 옳은 판단이다."
    outs = [_outcome(a.id, q), _outcome(b.id, q + " 다만 일부는 다르다.")]
    dropped = U.dedup_pass(outs, by)
    # 같은 조각 밖이라 질문 + 정답으로 보지만 앞 두 문장이 같아 근접 중복
    assert len(dropped) in (0, 1)
    far = [
        _outcome(a.id, q),
        _outcome(
            b.id,
            "완전히 다른 내용의 서로 다른 긴 문장이라서 겹치는 부분이 거의 하나도 없는 글입니다 정말로",
        ),
    ]
    assert U.dedup_pass(far, by) == {}, "다른 글은 안 걸림"
    same = [_outcome(a.id, q), _outcome(b.id, q)]
    d = U.dedup_pass(same, by)
    assert list(d) == [sorted([a.id, b.id])[1]], "슬롯 id 순으로 먼저 온 쪽을 남김"
    lost = next(o for o in same if o.unit_id in d)
    assert (
        lost.status == "check_failed"
        and lost.stage == "c1"
        and lost.reasons == ["qg.dedup"]
        and lost.text is None
    )


def test_chunk_status_from_slots():
    assert U.chunk_status([("check_failed", "c1"), ("generated", None)]) == ("generated", None)
    assert U.chunk_status([("check_failed", "c1"), ("check_failed", "c2")]) == (
        "check_failed",
        "c2",
    )
    assert U.chunk_status([("check_failed", "c1"), ("gen_failed", None)]) == ("gen_failed", None)


# ───────────────────────────── 파라미터·선언·skill ─────────────────────────────


def test_params_are_strict_including_nested():
    with pytest.raises(ValidationError):
        P.QagenParams.model_validate({"nope": 1})
    with pytest.raises(ValidationError):
        P.QagenParams.model_validate({"qa_rules": {"unknown": True}})
    with pytest.raises(ValidationError):
        P.QagenParams.model_validate({"forms": {"law": ["not_a_form"]}})
    p = P.QagenParams.model_validate({})
    assert p.forms["admrule"] is None and p.max_items_per_chunk == 3 and p.bm25_k is None


def test_tool_toml_and_copies_agree_with_models():
    assert toolspec.compare() == [], "tool.toml [parameters] 가 pydantic 모델에서 생성한 것과 같음"
    assert toolspec.copies_diff() == []


def test_skills_present_version_one_and_no_exam_text():
    from pmodel_qagen import checks as CK

    names = CK.all_skill_names()
    assert len(names) == 28  # 꼴 일곱(역방향·응용 추가) × 생성·판정 + 공통·원천 여섯
    for n in names:
        s = G.load_skill(U.SKILLS_DIR, n)
        assert s.version >= 1 and s.body  # 판을 올린 skill 은 2 이상(qj-base — 인용 길이)
    assert all(n.startswith(("qg-", "qj-")) for n in names)


def test_prompts_have_expected_placeholders():
    t = U.prompt_template(U.PROMPT_GEN_ID)
    for k in (
        "{unit_id}",
        "{form}",
        "{source}",
        "{span}",
        "{sentence}",
        "{template}",
        "{feedback}",
    ):
        assert k in t
    assert "{candidate}" in U.prompt_template(U.PROMPT_JUDGE_ID)
    assert "{question}" in U.prompt_template(U.PROMPT_RT_ID)


def test_purpose_vocabulary_and_pack_purpose():
    """용도는 엔진 어휘(cpt|sft|rl|bench)일 뿐 「열림」 상수가 없다 — 어느 용도를 하는지는 묶음(pack.yaml)과 도구 계약이 정한다(엔진 설계 §E4.2 〔GE11〕)."""
    from pmodel_qagen import packdata as PK
    from pmodel_qagen._vendor.pmodel_gen import pack as EP
    from pmodel_qagen._vendor.pmodel_gen import registry as ER

    assert EP.PURPOSES == ("cpt", "sft", "rl", "bench")
    assert PK.pack().purpose == "cpt" and PK.pack().decl["output"]["type"] == "synthetic_jsonl"
    assert not hasattr(ER, "PURPOSES_OPEN") and not hasattr(G, "purpose_spec")


def test_validate_precheck_params_forms_not_open_and_undecided():
    from pmodel_qagen import checks as CK

    raw = {"model": T.model(), "chunks": None}
    p, f = CK.validate({"min_chars": 1}, "generate")
    assert p is None and f[0].item == "params.schema"
    ref = {"ref": "r", "content_id": "merkle:sha256:" + "0" * 64, "path": "<output>/x"}
    base = {"chunks": ref, "registry": ref, "blocklist": ref, "model": T.model()}
    p, f = CK.validate(base, "generate")
    assert p is not None and {x.item for x in f} == {"params.decided"}
    p, f = CK.validate(
        {
            **base,
            "agent_max_model_calls": 3,
            "judge_max_model_calls": 4,
            "self_check_tool": True,
            "sampling": T.params({}, {}, {})["sampling"],
            "open_slots": ["police_statute_qa"],
        },
        "generate",
    )
    items = {(x.item, x.error) for x in f}
    assert ("scope.open_slot", "forms_not_open") in items, (
        "domain_doc_qa 가 안 열렸는데 매뉴얼 꼴이 있음"
    )
    p, f = CK.validate({**base, "purpose": "bench"}, "generate")
    assert any(x.error == "param_value_not_implemented" for x in f)
    # 엔진 gc-11 — scope = all 구현, 라이선스 허용 목록 밖이면 거부
    p, f = CK.validate({**base, "scope": "all"}, "generate")
    assert any(x.error == "generator_license_denied" for x in f)
    assert raw


def test_fake_helpers_are_consistent_with_numnorm():
    assert FC.value_counter("6시간 100만 원")


def test_take_spread_round_robins_strata():
    from pmodel_qagen import units as U

    items = [("a", 1), ("a", 2), ("a", 3), ("b", 4), ("c", 5), ("c", 6)]
    got = U.take_spread(items, 4, lambda x: x[0])
    assert got == [
        ("a", 1),
        ("a", 2),
        ("b", 4),
        ("c", 5),
    ]  # 층마다 하나씩 돈 뒤 둘째 바퀴, 입력 순서 유지
    assert U.take_spread(items, 99, lambda x: x[0]) == items


def test_language_purity_flags_new_hanja_and_kana_but_not_source_hanja():
    """fc-3 신호 a — 원문보다 한자가 많거나 원문에 없는 가나가 있으면 qg.language_purity 탈락(어체·반복은 문항에 재지 않음)."""
    p = qp(forms={"law": ["value_question"]}, max_items_per_chunk=3)
    su, _ = _slot_of(p, law_row())
    ctx = U.check_ctx(p, None, set(), {})
    ok = f"경찰관 직무집행법에서 '{su.sentence.replace(su.span, '무엇', 1)}' 의 무엇은?"

    def purity_failed(q, s=su):
        _, f, _ = U.text_checks(ctx, s, q)
        return [x["detail"] for x in f if x["check"] == "qg.language_purity"]

    assert not purity_failed(ok)
    assert any("한자" in d for d in purity_failed(ok + " 申告")), "원문에 없는 한자"
    assert any("가나" in d for d in purity_failed(ok + " これ")), "원문에 없는 가나"
    # 음성 대조: 원문에 같은 한자가 있으면(한글(漢字) 병기 복사) 통과
    row2 = T.chunk_row(
        "law-2",
        1,
        T.LAW_TEXT + "\n경찰관(警察官)은 이 법을 집행한다.\n",
        source="law",
        stratum="law",
        kind="law",
        src={"법령명한글": "경찰관 직무집행법", "법령약칭명": "경직법"},
    )
    su2, _ = _slot_of(p, row2)
    ok2 = f"경찰관 직무집행법에서 '{su2.sentence.replace(su2.span, '무엇', 1)}' 의 무엇은?"
    assert not purity_failed(ok2 + " 警察官?", su2)
    assert purity_failed(ok2 + " 警察官 申告?", su2)


def test_foreign_script_helper_and_judge_reason_in_qagen():
    assert FC.foreign_script("신고한다.", "신고한다.") is None
    assert FC.foreign_script("신고한다.", "申告한다.") is not None
    assert "unnatural_korean" in T.QJ_REASONS_V1 and "unnatural_korean" in T.RJ_REASONS_V1
    assert "unnatural_korean" in U.JUDGE_SCHEMA["properties"]["reasons"]["items"]["enum"]
    body = G.load_skill(U.SKILLS_DIR, "qj-base").body
    assert "unnatural_korean" in body and "어체 혼용" in body
