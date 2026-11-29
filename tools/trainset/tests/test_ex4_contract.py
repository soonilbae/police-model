# SPDX-License-Identifier: Apache-2.0
"""§22.32.10 독립 계약 시험. 입력과 기대 출력은 합성 자료만 쓴다."""

import hashlib
import json
import tomllib
from pathlib import Path

import pytest
from pmodel_trainset import exam, examcmd, examgate, exampool, examrules

from test_ex3_contract import boundary, inputs, modal, selected


@pytest.mark.parametrize("말,제외", [
    ("다음 각 기간", 1), ("다음 서류등", 1),
    # 조율자 정정: 「다음 사항」은 EX1e 목록 머리 규칙(LIST_HEADER_EX1E)이 앞에서 먼저 빼므로 R1′ 셈(not_self_contained)에 들지 않음 — 빠지는 결과는 같음
    ("다음 날", 0), ("다음 해", 0), ("다음 달", 0), ("다음 연도", 0),
])
def test_list_reference(말, 제외):
    assert selected(inputs(말))["not_self_contained"] == 제외


@pytest.mark.parametrize("조건", ["서고에만", "서면으로만", "문서로만", "점검 중에만", "닫을 때에만"])
def test_modal_rule_and_disabled_control(조건, monkeypatch):
    문장 = f"기록 담당자는 {조건} 표지를 보관할 수 있다."
    with monkeypatch.context() as 대역:
        대역.setattr(examrules, "EX_COHERE_V1", {})
        assert isinstance(modal(문장), examrules.Edit)
    assert modal(문장) == "edit_incoherent"


def test_modal_bytes_and_independent_key_check(tmp_path):
    보기 = []
    for 번호 in range(4):
        문장 = f"기록 담당자는 보관 규정에 따라 표지 {번호}개를 보관할 수 있다."
        원점 = examrules.Origin("합성", "제1조", 0, len(문장))
        원문 = examrules.Sent(원점, 문장, "law", "합성", "합성", "표지법", "제1조")
        편집 = modal(문장) if 번호 == 0 else None
        보기.append(examgate.E.Opt(원문, 편집, 편집.apply(문장, 원점) if 편집 else 문장))
    assert 보기[0].text.encode() == "기록 담당자는 보관 규정에 따라 표지 0개를 보관하여야 한다.".encode()
    문항 = examgate.E.Item("합성", "law", "neg", "합성", "합성", "law", 보기, 0)
    행 = examgate.E.record(문항, 1)
    경로 = tmp_path / "row.json"

    def 검사():
        경로.write_text(json.dumps(행, ensure_ascii=False), encoding="utf-8")
        return examcmd.options_problems([json.loads(경로.read_bytes())])

    assert not any(검사().values())
    행["meta"]["exam"]["options"][1]["truth"] = False
    assert 검사()["exam.key_consistent"]


부칙 = """# 표지법 부칙

## 부칙 <제123호,2029.1.1>

제1조(시행일) 이 법은 공포한 날부터 시행한다. 다만, 다음 각 호의 개정규정은 해당 각 호의 구분에 따른 날부터 시행한다.
1. 제1조 및 제2조의 개정규정: 2030년 1월 2일
2. 제3조의 개정규정: 대통령령으로 정하는 날
"""


@pytest.mark.parametrize("조,상태", [("제1조", "not_in_force"), ("제2조", "not_in_force"),
                                    ("제3조", "unparsed"), ("제4조", "in_force")])
def test_numbered_proviso(조, 상태):
    결과 = examrules.article_in_force(조, "[본조신설 2029.1.1]", examrules.addenda_blocks(부칙), "20300101")
    assert 결과[0] == 상태


@pytest.mark.parametrize("종류,꼬리표,위치", [
    # 조율자 정정(D2-0787): 항·호 단위 anchor(「제2조 ①」)의 본문 꼬리표는 계약 질문(D2-0786 ①)이라 xfail 이었음.
    # EX5-impl(D2-0791 · 계약 §22.32.11 ③④ R2′ — 조 단위 (b)): 계약이 항·호 anchor 꼬리표도 그 조의 재료로 정해 xfail 을 뗌(기대는 처음 그대로)
    ("inline_tag", "<개정 2028.1.1, 2029.1.1>", "제2조 ①"),
    ("inline_tag", "<신설 2029.1.1>", "제2조 ①"),
    ("reference_field", "[개정 2029.1.1]", "제2조"),
    ("reference_field", "[신설 2029.1.1]", "제2조"),
])
@pytest.mark.parametrize("기준,제외", [(None, 1), ("2030-01-01", 1), ("2030-01-02", 0)])
def test_tag_and_cutoff(종류, 꼬리표, 위치, 기준, 제외):
    원천 = {"법령ID": "000001", "법령명_한글": "표지법", "법령키": "K000001", "시행일자": "20290101"}
    본문 = "\n\n".join(
        f"## 제{번호}조(표지)\n\n① 기록 담당자는 보관 기간이 끝날 때까지 제{번호} 보관함의 표지를 장부에 기록하여야 한다."
        for 번호 in range(1, 6)
    )
    문서 = [{"id": "law:sample", "source": "law", "text": 본문, "metadata": {
        "doc_kind": "law_main", "src": 원천,
        "amend_tags": [{"kind": 종류, "anchor": 위치, "tag": 꼬리표}]}},
        {"id": "law:add", "source": "law", "text": "## 부칙 <제123호,2029.1.1>\n\n이 법은 2030년 1월 2일부터 시행한다.", "metadata": {
            "doc_kind": "law_addenda", "src": 원천}}]
    입력 = exam.ExamIn(문서, [], {}, {}, frozenset({"표지법", "000001", "law:sample", "law:add"}))
    검수 = exam.Review()
    결과 = exam.build(입력, boundary(), 검수, seed=1, limit=None, max_items=None,
                    input_is_sample=False, in_force_on=기준)
    장부 = exam.measures(결과, 검수, "norm")["trainset.exam.ledger"]["item_select"]
    assert 장부["article_not_in_force"] == 제외


def test_pool_golden():
    풀 = exampool.build(inputs(), boundary(), seed=1, limit=None, input_is_sample=False,
                       subjects=None, in_force_on=None)
    # EG-fix(examgen.md §20.12 ④ 차례 3 · D2-0809): 풀 규칙 판 ex-pool-2 — 제1조 「본장에 따른」 문장이 풀 전용 지시어 거름(not_self_contained_v2)으로 빠져 5 → 4 · 레코드 rules.pool 판도 바뀜
    assert len(풀.records) == 4
    바이트 = "".join(json.dumps(행, ensure_ascii=False, separators=(",", ":")) + "\n"
                  for 행 in 풀.records).encode()
    assert hashlib.sha256(바이트).hexdigest() == "79cd07a354611958bd37ed858a8028e06cf4e1ab5c48b7e42ef894753fafa177"


def test_versions():
    with (Path(__file__).resolve().parents[1] / "tool.toml").open("rb") as 파일:
        선언 = tomllib.load(파일)
    assert 선언["tool"]["contract_version"] == 6  # TS-general(§21 general)이 판 6 으로 올림 — EX4 는 판을 올리지 않았음(그때 5)
    assert 선언["compat"]["compatible_from"] == 1
    # EG-fix(D2-0809): 풀 출력이 바뀌어 exam_pool 을 [compat] 에서 빼고, 규칙판 출력 불변이라 exam 을 더함(tool.toml [compat] 주석)
    assert set(선언["compat"]["commands"]) == {"build", "verifiers", "sheet", "cpt", "exam"}
    assert examrules.GEN_ITEM_VERSION == "ex-item-5"
    # EX5-impl(D2-0791 · §22.32.11 ⑥): item 판 ex-item-8(R2′) — edit 판 그대로
    assert (examrules.ITEM_VERSION, examrules.EDIT_VERSION) == ("ex-item-8", "ex-edit-8")
