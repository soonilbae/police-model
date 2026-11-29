# SPDX-License-Identifier: Apache-2.0
"""§20.12 생성판 풀과 규칙판의 경계. 입력은 합성 자료다."""

import hashlib
import json

import pytest
import zstandard
from pmodel_trainset import exam, examgate, exampool, examrules
from test_ex2_contract import encoded, modal_item
from test_ex3_contract import boundary, inputs
import test_trainset_examgen_eg1 as 자료


def 후보(입력, 기준=None):
    return exampool.build(입력, boundary(), seed=1, limit=None, input_is_sample=False,
                          subjects=None, in_force_on=기준).records


@pytest.mark.parametrize("표현,기대", [("본장", False), ("이 절차", True), ("보관 규정", True)])
def test_2012_법령_자족성(표현, 기대):
    행 = 후보(inputs(표현))
    assert any("색인의 위치" in r["anchor"]["text"] for r in 행)
    assert any("표지를 기록실" in r["anchor"]["text"] for r in 행) == 기대


@pytest.mark.parametrize("기준,시행", [("2030-01-01", False), ("2030-01-02", True)])
def test_2012_조_시행_경계(기준, 시행):
    행 = 후보(inputs("보관 규정", r2=True), 기준)
    assert any("색인의 위치" in r["anchor"]["text"] for r in 행)
    assert any("도장의 색상" in r["anchor"]["text"] for r in 행) == 시행


def test_2012_규칙판_바이트():
    행 = examgate.E.record(modal_item(), 1)
    assert hashlib.sha256(encoded(행)).hexdigest() == "1e8bd2bedeb0e8dc10b5cb73838a2dd872f808f5756733a713ef91d02454d66c"


@pytest.fixture
def 교재(tmp_path, monkeypatch):
    기존 = 자료._book

    def 교재본문(*args):
        본문 = 기존(*args)
        위치 = 본문.index("\n\n", 본문.index("### ")) + 2
        추가 = "\n\n".join(f"{기관} 담당자는 접수한 기록의 표지를 확인한 후 담당 부서에 전달하여야 한다."
                           for 기관 in ("안전행정부", "가상기록청"))
        return 본문[:위치] + 추가 + "\n\n" + 본문[위치:]

    monkeypatch.setattr(자료, "_book", 교재본문)
    out, params = 자료._world(tmp_path, monkeypatch)
    result = 자료._go("exam_pool", 자료.EPC.run_exam_pool, params, out, {"exam_pool": "tb-pool"})
    directory = out / result["exam_pool"]
    return out, directory, list(자료.F.iter_shards(directory / "records"))


def test_2012_교재_조직명과_장부(교재):
    _, directory, rows = 교재
    문장 = [r["anchor"]["text"] for r in rows]
    assert any("가상기록청" in s for s in 문장)
    assert not any("안전행정부" in s for s in 문장)
    측정 = json.loads((directory / "measures.json").read_bytes())
    거름 = 측정["trainset.exam_pool.filter"]
    assert 거름["rule"] == "ex-pool-2"
    assert 거름["dropped"]["stale_org"] == 2
    assert 측정["trainset.exam_pool.ledger"]["sentences"]["dropped"]["stale_org"] == 2
    for 이름 in ("prec_fact_sentence", "prec_stale_article", "not_in_force_article"):
        assert 거름["dropped"][이름] is None


def test_2012_풀_사후_재계산(교재):
    out, directory, rows = 교재
    assert 자료.C.postcheck(directory, out=out) == []
    대상, = (directory / "records").glob("*.jsonl.zst")
    next(r for r in rows if "가상기록청" in r["anchor"]["text"])["anchor"]["text"] = "안전행정부"
    대상.chmod(0o644)
    대상.write_bytes(zstandard.ZstdCompressor().compress(b"".join(encoded(r) + b"\n" for r in rows)))
    assert "trainset.exam_pool_rederive" in {f.item for f in 자료.C.postcheck(directory, out=out)}


def test_2012_판례_개정일과_과거형(monkeypatch):
    사례 = [
        ("이전", "가상법 제7조", "20190101", "한다"),
        ("당일", "가상법 제7조", "20200101", "한다"),
        ("결측", "가상법 제7조", "", "한다"),
        ("다른조", "가상법 제8조", "20190101", "한다"),
        ("과거", "가상법 제8조", "20210101", "하였다"),
        ("현재", "가상법 제8조", "20210101", "한다"),
    ]
    후보들, 문맥, 문서 = [], {}, []
    for 이름, 인용, 날짜, 끝 in 사례:
        글 = f"{이름} 기록 담당자는 보관된 문서의 표지를 확인{끝}."
        원점 = examrules.Origin(이름, None, 0, len(글))
        후보들.append(exampool.PoolCand(원점, 글, "case", "합성", "합성", "가상법", "제7조", "형사법", "합성", 이름))
        문맥[이름] = examrules.EditCtx(글, "합성", frozenset(), "", doc_text=글)
        문서.append({"id": 이름, "source": "precedent", "text": 글,
                    "metadata": {"doc_kind": "precedent", "src": {"참조조문": 인용, "선고일자": 날짜}}})
    문서.append({"id": "개정", "source": "precedent", "text": "표 작성 근거",
                "metadata": {"doc_kind": "precedent", "src": {"참조조문": "구 가상법(2020. 1. 1. 법률 제123호로 개정되기 전의 것) 제7조"}}})
    재료 = exampool.Material("case", 후보들, {"합성": [(c.origin.doc_id, c.text) for c in 후보들]},
                             문맥, exam.ExamBuilt())
    monkeypatch.setattr(exampool, "material", lambda *args, **kwargs: 재료)
    입력 = exam.ExamIn(문서, [], {}, {}, frozenset())
    assert {r["anchor"]["doc_id"] for r in 후보(입력)} == {"당일", "결측", "다른조", "현재"}


def test_2012_조직명_거름_해제(tmp_path, monkeypatch):
    from pmodel_trainset import poolcur

    원래 = 자료._book
    monkeypatch.setattr(자료, "_book", lambda *args: 원래(*args).replace("시간 안에", "시간 안에 안전행정부에"))
    out, params = 자료._world(tmp_path, monkeypatch)

    def 남은수():
        ctx = 자료.XC.build_ctx(자료.EPC.ExamPoolParams.model_validate(params), out)
        return sum("안전행정부" in r["anchor"]["text"] for r in 자료.EPC.build_of(ctx).records)

    assert 남은수() == 0
    monkeypatch.setattr(poolcur, "EX_POOL_STALE_ORG_V1", ())
    assert 남은수() > 0
