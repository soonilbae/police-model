# SPDX-License-Identifier: Apache-2.0
"""§22.32.9 독립 계약 시험. 모든 법령과 보기는 이 파일에서 생성한다."""

import hashlib
import json
import tomllib
from pathlib import Path

import pytest
from pmodel_trainset import exam, examcmd, examgate, exampool, examrules


def inputs(reference="본장", effective="20300101", r2=False):
    articles = [
        f"## 제1조(표지)\n\n기록물 관리 업무를 맡은 담당자는 보관 기간이 끝날 때까지 {reference}에 따른 표지를 기록실에 보관하여야 한다.",
        "## 제2조(도장)\n\n기록물 관리 업무를 맡은 담당자는 보관 기간이 끝날 때까지 도장의 색상을 장부에 표시하여야 한다.\n\n[본조신설 2029. 1. 1.]",
        "## 제3조(서랍)\n\n기록물 관리 업무를 맡은 담당자는 보관 기간이 끝날 때까지 서랍의 번호를 대장에 기재하여야 한다.",
        "## 제4조(색인)\n\n기록물 관리 업무를 맡은 담당자는 보관 기간이 끝날 때까지 색인의 위치를 기록하여야 한다.",
        "## 제5조(봉투)\n\n기록물 관리 업무를 맡은 담당자는 보관 기간이 끝날 때까지 봉투의 번호를 확인하여야 한다.",
        "## 부칙 <제123호, 2029. 1. 1.>\n\n이 법은 2030년 1월 2일부터 시행한다.",
    ]
    doc = {"id": "law:sample", "source": "law", "text": "\n\n".join(articles),
           "metadata": {"doc_kind": "law_main", "src": {
               "법령ID": "000001", "법령명_한글": "표지법", "시행일자": effective}}}
    docs = [doc]
    if r2:
        # 조율자 정정(계약 §22.32.9 ④ R2 의 입력 꼴): 조문참고자료는 ingest 가 metadata.amend_tags(reference_field) 로 싣고,
        # 부칙은 같은 법령키의 별도 문서(doc_kind law_addenda)다 — 본문 안 글로는 읽지 않음(실데이터 꼴).
        doc["metadata"]["src"]["법령키"] = "K000001"
        doc["metadata"]["amend_tags"] = [{"kind": "reference_field", "anchor": "제2조", "tag": "[본조신설 2029.1.1]"}]
        docs.append({"id": "law:sample:add", "source": "law",
                     "text": "# 표지법 부칙\n\n## 부칙 <제123호,2029.1.1>\n\n이 법은 2030년 1월 2일부터 시행한다.",
                     "metadata": {"doc_kind": "law_addenda", "src": {
                         "법령ID": "000001", "법령명_한글": "표지법", "법령키": "K000001", "시행일자": effective}}})
    return exam.ExamIn(docs, [], {}, {}, frozenset({"표지법", "000001", "law:sample", "law:sample:add"}))


def boundary():
    b = exam.B
    return b.Boundary(b.HeldView(), b.HeldView(), b.HeldView(), set(), None, None,
                      b.NH.NearIndex(), 3, [])


def selected(data):
    review = exam.Review()
    built = exam.build(data, boundary(), review, seed=1, limit=None, max_items=None,
                       input_is_sample=False)
    return exam.measures(built, review, "norm")["trainset.exam.ledger"]["item_select"]


@pytest.mark.parametrize("word", ["본장", "본절", "본관", "이 장", "이 절", "같은 장",
                                  "가목", "나목", "다목", "각 목", "보관 규정"])
def test_reference_selection(word):
    assert selected(inputs(word))["not_self_contained"] == int(word != "보관 규정")


@pytest.mark.parametrize("effective,count", [("20300101", 1), ("20300102", 0), ("20300103", 0)])
def test_effective_date(effective, count):
    assert selected(inputs(effective=effective, r2=True))["article_not_in_force"] == count


def test_pool_bytes():
    pool = exampool.build(inputs(), boundary(), seed=1, limit=None, input_is_sample=False,
                          subjects=None, in_force_on=None)
    # EG-fix(examgen.md §20.12 ④ 차례 3 · D2-0809): 풀 규칙 판 ex-pool-2 — 제1조 「본장에 따른」 문장이 풀 전용 지시어 거름(not_self_contained_v2)으로 빠져 5 → 4 · 레코드 rules.pool 판도 바뀜
    assert len(pool.records) == 4
    raw = b"".join((json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
                   for row in pool.records)
    assert hashlib.sha256(raw).hexdigest() == "79cd07a354611958bd37ed858a8028e06cf4e1ab5c48b7e42ef894753fafa177"


def modal(text):
    origin = examrules.Origin("합성", "제1조", 0, len(text))
    context = examrules.EditCtx(text, "law", frozenset(), "")
    return examrules.edit_modal(origin, text, context, 1)


@pytest.mark.parametrize("text", [
    "기록 담당자는 위원회의 허가를 받아 표지를 보관할 수 있다.",
    "기록 담당자는 표지가 파란 경우에만 서랍을 개방할 수 있다.",
    "표지의 신청은 기록 담당자에게 하여야 한다.",
])
def test_modal_veto(text, monkeypatch):
    with monkeypatch.context() as disabled:
        disabled.setattr(examrules, "EX_COHERE_V1", {})
        assert isinstance(modal(text), examrules.Edit)
    assert modal(text) == "edit_incoherent"


def test_modal_bytes_and_postcheck(tmp_path):
    options = []
    for i in range(4):
        text = f"기록 담당자는 표지 {i}개를 서랍에 보관할 수 있다."
        origin = examrules.Origin("합성", "제1조", 0, len(text))
        sent = examrules.Sent(origin, text, "law", "합성", "합성", "표지법", "제1조")
        edit = modal(text) if i == 0 else None
        shown = edit.apply(text, origin) if edit else text
        options.append(examgate.E.Opt(sent, edit, shown))
    assert options[0].text.encode() == "기록 담당자는 표지 0개를 서랍에 보관하여야 한다.".encode()
    item = examgate.E.Item("합성", "law", "neg", "합성", "합성", "law", options, 0)
    row = examgate.E.record(item, 1)
    path = tmp_path / "item.json"

    def checked():
        path.write_text(json.dumps(row, ensure_ascii=False), encoding="utf-8")
        return examcmd.options_problems([json.loads(path.read_bytes())])

    assert not any(checked().values())
    row["meta"]["exam"]["options"][1]["truth"] = False
    assert checked()["exam.key_consistent"]


def test_rule_versions():
    declaration = Path(__file__).resolve().parents[1] / "tool.toml"
    with declaration.open("rb") as stream:
        assert tomllib.load(stream)["tool"]["contract_version"] == 6  # TS-general 이 판 6 으로 올림(EX3 는 그때 5 그대로)
    # EX5-impl(D2-0791 · §22.32.11 ⑥): item 판 ex-item-8(R2′) — edit 판 그대로
    assert (examrules.EDIT_VERSION, examrules.ITEM_VERSION) == ("ex-edit-8", "ex-item-8")
