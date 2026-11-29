# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한 글자 별칭 · 한글 문장부호
"""EG-fix 자기 시험(docs/tools/examgen.md §20.12 ④ 차례 2·3 · ⑥ X8 — 풀 규칙 판 ex-pool-2, 장부 D2-0809) — 구현자 최소 시험.

풀 전용 거름 다섯(법령 조 단위 시행 · 판례 개정표 대조 · 교재·매뉴얼 낡은 조직명 · 지시어 · 판례 사건 사실 문장)과
규칙판 경로 바이트 불변(같은 합성 입력에서 exam 의 관문 앞 문항 바이트가 HEAD 코드와 같음 — 지문을 박음).
fixture 는 실데이터 꼴(법령 조문참고자료 꼬리표 + 별도 부칙 문서 · 판례 참조조문 「구 X(… 개정되기 전의 것) 제N조」·「가.나.」 항목 표지)을 본뜬 지어낸 글."""

from __future__ import annotations

import hashlib
import json
from types import SimpleNamespace

import pytest
from pmodel_trainset import exam, exampool
from pmodel_trainset import poolcur as PC
from test_ex3_contract import boundary, inputs


def _c(text: str, doc: str = "d", unit: str | None = None) -> SimpleNamespace:
    return SimpleNamespace(text=text, origin=SimpleNamespace(doc_id=doc, unit_key=unit))


# ───────────────────────────── ㉯-1 법령 조 단위 시행(R2·R2′ 그대로) ─────────────────────────────


def _pool(base: str | None):
    return exampool.build(inputs(reference="보관 규정", r2=True), boundary(), seed=1, limit=None,
                          input_is_sample=False, subjects=None, in_force_on=base)  # fmt: skip


def test_law_article_not_in_force_dropped_from_pool() -> None:
    # 제2조 [본조신설 2029.1.1] → 같은 공포일 부칙 시행 2030-01-02 > 문서 시행일 2030-01-01(기준일 없으면 문서 시행일) → 풀에서 뺌
    pb = _pool(None)
    units = {r["meta"]["unit_key"] for r in pb.records}
    assert "제2조" not in units and len(units) == 4
    f = exampool.measures(pb)["trainset.exam_pool.filter"]
    assert f["rule"] == "ex-pool-2" and f["dropped"]["not_in_force_article"] == 1
    assert (
        f["dropped"]["stale_org"] is None and f["prec"] is None
    )  # 법령 갈래에 안 쓰는 거름 = 재지 않음(null)
    assert f["law_articles"]["not_in_force"] == 1
    # 음성: 기준일이 시행일이면 남음
    pb2 = _pool("2030-01-02")
    assert "제2조" in {r["meta"]["unit_key"] for r in pb2.records}
    assert (
        exampool.measures(pb2)["trainset.exam_pool.filter"]["dropped"]["not_in_force_article"] == 0
    )


def test_rule_based_exam_bytes_unchanged() -> None:
    """규칙판(exam.build)은 풀 전용 거름을 지나지 않음 — 관문 앞 문항 바이트 지문 = HEAD 코드(badd937·3569975)에서 잰 값."""
    want = {
        None: "5cc358a923e4b855a21bb87bf8594e35c2a157a17a1bbb8cb6f8decf70093e99",
        "2030-01-02": "1c77c673f23c9b45ed2b1469d1d7d87e93341632e2389f10649dc14d6de5c733",
    }
    for base, sha in want.items():
        o = exam.build(inputs(reference="보관 규정", r2=True), boundary(), exam.Review(), seed=1, limit=None,
                       max_items=None, input_is_sample=False, in_force_on=base)  # fmt: skip
        b = "".join(
            json.dumps(
                exam.record(it, 1), ensure_ascii=False, sort_keys=True, separators=(",", ":")
            )
            + "\n"
            for it in o.pre_gate
        ).encode()
        assert hashlib.sha256(b).hexdigest() == sha


# ───────────────────────────── ㉯-2 판례 개정표 대조 ─────────────────────────────

_REF_OLD = "가.나. 구 표지법(2015. 12. 31. 법률 제100호로 개정되기 전의 것) 제3조 제1항, 제4조 / 다. 형법 제30조"
_REF_NEW = "가.나.다. 표지법 제3조 제1항 / 라. 같은 법 제7조, 형사소송법 제312조"
_REF_LONG = "[1] 기록물 관리 및 보관 등에 관한 특별법 제5조 제2항"
_REF_LONG_OLD = (
    "[2] 구 기록물 관리 및 보관 등에 관한 특별법(2020. 3. 4. 법률 제200호로 개정되기 전의 것) 제5조"
)


def _prec(i: str, ref: str, date: int | None) -> dict:
    return {
        "id": i,
        "metadata": {"doc_kind": "precedent", "src": {"참조조문": ref, "선고일자": date}},
    }


def test_amend_keys_and_plain_cites() -> None:
    assert PC.amend_keys(_REF_OLD) == [(("표지법", "제3조"), 20151231)]
    assert PC.plain_cites(_REF_NEW) == [
        ("표지법", "제3조"),
        ("표지법", "제7조"),
        ("형사소송법", "제312조"),
    ]
    # 「구」 조각과 그 뒤 이름 없는 조각(「제4조」)은 「구」 없는 인용이 아님
    assert PC.plain_cites(_REF_OLD) == [("형법", "제30조")]
    # 다섯 낱말 넘는 법령 이름도 끝까지 한 이름(설계 시제품은 네 낱말까지만 읽어 놓침)
    assert PC.plain_cites(_REF_LONG) == [("기록물관리및보관등에관한특별법", "제5조")]
    assert PC.amend_keys(_REF_LONG_OLD) == [(("기록물관리및보관등에관한특별법", "제5조"), 20200304)]


def test_prec_stale_against_amend_table() -> None:
    docs = [_prec("p:old", _REF_OLD, 20160105), _prec("p:before", _REF_NEW, 20140101), _prec("p:after", _REF_NEW, 20160101),
            _prec("p:nodate", _REF_NEW, None), _prec("p:other", "형법 제30조", 20000101)]  # fmt: skip
    t = PC.amend_table(docs)
    assert t == {("표지법", "제3조"): 20151231}
    srcs = {d["id"]: d["metadata"]["src"] for d in docs}
    assert PC.stale_hits(srcs["p:before"], t) == (
        [("표지법", "제3조", 20151231)],
        False,
    )  # 개정 전 선고 → 낡음
    assert PC.stale_hits(srcs["p:after"], t) == ([], False)  # 개정 뒤 선고(음성)
    assert PC.stale_hits(srcs["p:nodate"], t) == ([], True)  # 선고일자 결측 — 대조 못 함(남기고 셈)
    assert PC.stale_hits(srcs["p:other"], t) == ([], False)
    ein = SimpleNamespace(docs=docs)
    cands = [
        _c("법원은 기록물을 보관하여야 한다고 판단하는 것이 타당하다.", d)
        for d in ("p:before", "p:after", "p:nodate", "p:other")
    ]
    pf = PC.apply("case", cands, ein, {}, None)  # type: ignore[arg-type]
    assert [c.origin.doc_id for c in pf.keep] == ["p:after", "p:nodate", "p:other"]
    m = pf.measure()
    assert m["dropped"]["prec_stale_article"] == 1 and m["prec"] == {
        "amend_keys": 1,
        "undated_kept": 1,
    }
    assert m["dropped"]["not_in_force_article"] is None and m["law_articles"] is None


# ───────────────────────────── ㉯-3 낡은 조직명 · ㉲ 지시어·사건 사실 ─────────────────────────────


@pytest.mark.parametrize(
    ("text", "hit"),
    [
        ("지방경찰청장은 관할 경찰서장을 지휘·감독하여야 한다.", "지방경찰청"),
        (
            "가해학생에 대한 조치는 학교폭력대책자치위원회의 심의를 거쳐야 한다.",
            "학교폭력대책자치위원회",
        ),
        ("분쟁이 생기면 당사자는 자치위원회에 조정을 신청할 수 있다.", "자치위원회"),
        ("행정자치부장관은 지침을 정할 수 있다.", "행정자치부"),
        ("지방경찰정장은 관할 경찰서장을 지휘한다.", "지방경찰정"),  # 원문 오기(D2-0813 ②)
        ("시·도경찰청장은 관할 경찰서장을 지휘·감독하여야 한다.", None),  # 지금 이름(음성)
        ("학교폭력대책심의위원회는 교육지원청에 둔다.", None),
    ],
)
def test_stale_org(text: str, hit: str | None) -> None:
    assert PC.stale_org(text) == hit


@pytest.mark.parametrize(
    ("text", "hit"),
    [
        ("위와 같은 경우에는 관할 경찰서장에게 보고하여야 한다.", "위와 같은"),
        ("피고인이 위 금액을 교부받은 것은 뇌물수수에 해당한다.", "위 금액을"),
        ("이 절에서 정하지 아니한 사항은 대통령령으로 정한다.", "이 절"),
        ("본장의 죄를 범한 자는 10년 이하의 징역에 처한다.", "본장"),
        ("과징금은 다음 산식에 따라 계산한다.", "다음 산식"),
        ("반대로 처분이 취소되면 처분청은 손실을 보상하여야 한다.", "반대로"),
        ("여기에는 적극적 측면과 소극적 측면이 함께 있다.", "여기에는"),
        ("이 경우 관할 관청은 지체 없이 공고하여야 한다.", "이 경우"),
        # 음성 — 다른 낱말 안의 같은 글자(「범위와 같은」·「이 절차」·「행위 등은」·「기본장」)
        ("공소사실의 동일성이 인정되는 범위와 같은 범위 안에서 심판한다.", None),
        ("이 절차에 따라 신청인은 서류를 제출하여야 한다.", None),
        ("업무방해 행위 등은 정당행위에 해당하지 않는다.", None),
        ("기본장비의 관리는 경찰서장이 맡는다.", None),
    ],
)
def test_demonstrative(text: str, hit: str | None) -> None:
    assert PC.demonstrative(text) == hit


def test_prec_past_and_apply_text_and_disabled_control(monkeypatch: pytest.MonkeyPatch) -> None:
    assert PC.prec_past("피고인은 피해자의 지갑을 가지고 달아났었다.")
    assert PC.prec_past("집행정지결정이 이루어졌다.")
    assert not PC.prec_past("절도죄는 타인의 재물을 절취함으로써 성립한다.")
    ein = SimpleNamespace(docs=[])
    cands = [
        _c("지방경찰청장은 경찰서장을 지휘한다."),
        _c("위와 같은 경우에는 보고하여야 한다."),
        _c("시·도경찰청장은 경찰서장을 지휘한다."),
    ]
    pf = PC.apply("text", cands, ein, {}, None)  # type: ignore[arg-type]
    assert [c.text for c in pf.keep] == ["시·도경찰청장은 경찰서장을 지휘한다."]
    assert pf.measure()["dropped"] == {"not_in_force_article": None, "prec_stale_article": None, "stale_org": 1,
                                       "not_self_contained_v2": 1, "prec_fact_sentence": None}  # fmt: skip
    # 규칙 끄면(음성 대조) 하나도 안 빠짐 — 시험이 규칙을 재는지
    monkeypatch.setattr(PC, "APPLIES", {})
    assert len(PC.apply("text", cands, ein, {}, None).keep) == 3  # type: ignore[arg-type]


def test_pool_ledger_closure_and_version() -> None:
    pb = _pool(None)
    led = exampool.measures(pb)["trainset.exam_pool.ledger"]["sentences"]
    assert led["in"] == led["out"] + sum(led["dropped"].values())
    assert set(PC.POOL2_DROPS) <= set(led["dropped"])
    assert exampool.POOL_VERSION == "ex-pool-2" and all(
        r["rules"]["pool"] == "ex-pool-2" for r in pb.records
    )
