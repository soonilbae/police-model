# SPDX-License-Identifier: Apache-2.0
"""§22.32.11의 합성 법령과 합성 판정표로 조 경계와 행별 결합을 검증한다."""

import hashlib
import json

import pytest
from pmodel_trainset import exam, examcmd, examgate, examrules, exampool

from test_ex3_contract import boundary, inputs

from test_ex2_contract import encoded, judgment, modal_item, shard


def 검증_시행일(위치, 기준, 제외):
    원천 = {"법령ID": "000001", "법령명_한글": "표지법", "법령키": "K000001", "시행일자": "20280101"}
    조 = "제2조의2"
    본문 = f"## {조}(표지)\n\n① 기록 담당자는 보관 기간이 끝날 때까지 보관함의 표지를 장부에 기록하여야 한다."
    꼬리표 = [{"kind": "inline_tag", "anchor": 자리, "tag": f"<개정 {날}>"}
           for 자리, 날 in [(위치, "2029.1.1"), (조, "2028.1.1")]]
    부칙 = "## 부칙 <제123호,2029.1.1>\n\n이 법은 2030년 1월 2일부터 시행한다."
    문서 = [
        {"id": "law:sample", "source": "law", "text": 본문, "metadata": {
            "doc_kind": "law_main", "src": 원천, "amend_tags": 꼬리표}},
        {"id": "law:add", "source": "law", "text": 부칙, "metadata": {
            "doc_kind": "law_addenda", "src": 원천}},
    ]
    입력 = exam.ExamIn(문서, [], {}, {}, frozenset({"표지법", "000001", "law:sample", "law:add"}))
    검수 = exam.Review()
    결과 = exam.build(입력, boundary(), 검수, seed=1, limit=None, max_items=None,
                    input_is_sample=False, in_force_on=기준)
    장부 = exam.measures(결과, 검수, "norm")["trainset.exam.ledger"]["item_select"]
    assert 장부["article_not_in_force"] == 제외


@pytest.mark.parametrize("위치,제외", [
    ("제2조의2 ② 5. 가.", 1), ("제2조의2 3.", 1), ("제2조의2 <16>", 1),
    ("제2조의23 3.", 0), ("제1장 총칙", 0),
])
@pytest.mark.parametrize("기준", ["2030-01-01", "2030-01-02"])
def test_시행일(위치, 제외, 기준):
    검증_시행일(위치, 기준, 제외 if 기준.endswith("01") else 0)


def test_항_인식_제거(monkeypatch):
    monkeypatch.setattr(examrules, "anchor_article", lambda 위치: 위치)
    with pytest.raises(AssertionError):
        검증_시행일("제2조의2 ①", "2030-01-01", 1)


def 관문(경로, 수, 방식=None, *, 누락=False):
    규칙 = {"edit": "ex-edit-8", "item": "ex-item-8", "true": examrules.TRUE_VERSION,
          "resp": "ex-resp-1"}
    행, 열쇠 = examgate.rows_of([("modal", modal_item())], 1)
    열쇠[0]["rules"] = 규칙
    shard(경로, "rows", 행)
    shard(경로, "key", 열쇠)
    (경로 / "sheet.json").write_bytes(encoded(dict(frame="exam_item", source="law")))
    판정 = [judgment(행[0]["row_id"], 이름, 코드)
          for 이름, 코드 in zip("갑을병정"[:수], ("가", "나", "", ""))]
    if 누락:
        판정[-1]["row_id"] = "row:" + "0" * 20
    파일 = 경로 / "filled.jsonl"
    파일.write_bytes(b"".join(encoded(표) + b"\n" for 표 in 판정))
    시트 = examgate.F.Input("exam_review", "합성", "1" * 64, 경로, {})
    return examgate.gate(str(파일), hashlib.sha256(파일.read_bytes()).hexdigest(),
                         시트, "law", ["modal"], 1, {"answer": .05, "easy": .20},
                         rules=규칙, **({} if 방식 is None else {"combine": 방식}))


@pytest.mark.parametrize("수,방식,결함", [
    (3, "union", 1), (3, "majority", 1), (4, "majority", 0), (3, "all", 0), (2, "all", 1),
])
def test_행별_결합(tmp_path, 수, 방식, 결함):
    결과, 오류, _ = 관문(tmp_path, 수, 방식)
    assert not 오류
    assert 결과.info["sheet_total"]["answer"] == 결함


@pytest.mark.parametrize("수,누락", [(2, False), (3, True)])
def test_불완전한_다수결(tmp_path, 수, 누락):
    _, 오류, _ = 관문(tmp_path, 수, "majority", 누락=누락)
    assert "review_mismatch" in [항목.error for 항목 in 오류]


def test_기본_합집합_골든(tmp_path):
    결과, 오류, _ = 관문(tmp_path, 2)
    assert not 오류
    assert 결과.info["reviewers_required"] == 2
    assert hashlib.sha256(encoded(결과.info)).hexdigest() == "4c2d90cee69ac4b200cb659f1c8353ae1150a592e475cad2b7c1ea0e918079c4"


def test_정답_사후_재계산(tmp_path):
    파일 = tmp_path / "record.json"
    행 = examgate.E.record(modal_item(), 1)
    파일.write_bytes(encoded(행))
    assert not any(examcmd.options_problems([json.loads(파일.read_bytes())]).values())
    행["meta"]["exam"]["options"][1]["truth"] = False
    파일.write_bytes(encoded(행))
    assert examcmd.options_problems([json.loads(파일.read_bytes())])["exam.key_consistent"]


def test_규칙판():
    assert (examrules.ITEM_VERSION, examrules.EDIT_VERSION, examrules.GEN_ITEM_VERSION) == (
        "ex-item-8", "ex-edit-8", "ex-item-5")


def test_후보풀_바이트():
    풀 = exampool.build(inputs(), boundary(), seed=1, limit=None, input_is_sample=False,
                       subjects=None, in_force_on=None)
    바이트 = b"".join(encoded(행) + b"\n" for 행 in 풀.records)
    # EG-fix(examgen.md §20.12 ④ 차례 3 · D2-0809): 풀 규칙 판 ex-pool-2 — 제1조 「본장에 따른」 문장이 풀 전용 지시어 거름(not_self_contained_v2)으로 빠져 5 → 4 · 레코드 rules.pool 판도 바뀜
    assert len(풀.records) == 4
    assert hashlib.sha256(바이트).hexdigest() == (
        "79cd07a354611958bd37ed858a8028e06cf4e1ab5c48b7e42ef894753fafa177")


def test_기본값과_명시적_합집합(tmp_path):
    기본, 오류, _ = 관문(tmp_path, 4)
    assert not 오류
    assert 기본.info["sheet_total"]["answer"] == 1
    명시, 오류, _ = 관문(tmp_path, 4, "union")
    assert not 오류
    assert encoded(기본.info) == encoded(명시.info)
