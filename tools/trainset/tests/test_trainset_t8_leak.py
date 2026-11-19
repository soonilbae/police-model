# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭, 음성 대조 출력 증거
"""판례 참조조문(T8) 정답 노출 제외 — 사람 결정 D2-0555 ③ 자기 시험(최소, 계약 §18.12).

정식 수용 시험·골든 갱신은 test-engineer 몫. 여기는 끝 조건만: ① 판정 함수가 eval 정본과 글자 같은 사본 ② 판정 경계(조 열쇠 겹침·줄글 「이름+제N조」·「의M」)
③ 판례 T8 후보만 `reference_in_holding` 으로 빠지고(지시학습·강화학습 둘) 규칙 판이 이 과제만 올라감 ④ 장부의 새 이름은 판례 T8 이 돈 실행에만.
"""

from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path

import pytest
import trainset_testlib as L
from pmodel_trainset import build as BL
from pmodel_trainset import doctasks as D
from pmodel_trainset import precleak as PL
from pmodel_trainset import qatasks as QT

TOOLS = Path(__file__).resolve().parents[2]
EVAL_SRC = TOOLS / "eval" / "src" / "pmodel_eval"


def _segment(path: Path, name: str) -> str | None:
    src = path.read_text(encoding="utf-8")
    lines = src.split("\n")
    for node in ast.parse(src).body:
        if getattr(node, "name", None) == name:
            return "\n".join(lines[node.lineno - 1 : node.end_lineno])
    return None


def test_leak_judge_is_copy_of_eval_canon():
    """정본 = eval `precleak.py`(판 prec-leak-2 — D2-0557 ①) — 모듈 바이트가 같다(eval heldsuite 는 그 모듈의 함수를 가져다 씀).
    `compact` 는 qatasks·eval heldsrc 의 것과 같은 정의. 의존하는 검증기 사본 norms.py 도 바이트 같다."""
    assert Path(PL.__file__).read_bytes() == (EVAL_SRC / "precleak.py").read_bytes()
    assert "from .precleak import prec_answer_in_prompt" in (EVAL_SRC / "heldsuite.py").read_text(
        "utf-8"
    )
    assert (
        _segment(EVAL_SRC / "heldsuite.py", "prec_answer_in_prompt") is None
    )  # 정의는 precleak 하나뿐
    assert _segment(Path(QT.__file__), "compact") == _segment(EVAL_SRC / "heldsrc.py", "compact")
    assert _segment(Path(PL.__file__), "compact") == _segment(Path(QT.__file__), "compact")
    vend = Path(PL.__file__).parent / "_vendor" / "pmodel_verify" / "norms.py"
    assert vend.read_bytes() == (EVAL_SRC / "_vendor" / "pmodel_verify" / "norms.py").read_bytes()


def test_leak_judge_boundaries():
    keys = ["가나법|제3조", "다라법|제7조"]
    assert PL.prec_answer_in_prompt(keys, "가나법 제3조에 반하는지 여부")  # ① 열쇠 겹침
    assert PL.prec_answer_in_prompt(keys, "위와 같은 기재는 가나법 제3조에 반하는지 여부")  # ② 줄글
    assert not PL.prec_answer_in_prompt(keys, "위와 같은 기재는 가나법 제3조의2 에 반하는지 여부")
    assert not PL.prec_answer_in_prompt(keys, "계약의 효력 여부(소극)")
    assert not PL.prec_answer_in_prompt(keys, "마바법 제3조 위반 여부")  # 조만 같고 법령이 다름


def test_leak_judge_normalized_names():
    """판 prec-leak-2 ③ 정규화 대조(D2-0557 ①) — 띄어쓰기·괄호 개정 연혁·「구」 접두·따옴표·「같은 법」·부칙. 지어낸 이름만."""
    hit = PL.prec_answer_in_prompt
    k = ["가나다라법|제5조"]
    assert hit(k, "가나 다라법 제5조 의 의미")  # 띄어쓰기는 비교에 쓰지 않음
    assert hit(
        k, "구 가나다라법(2009. 1. 30. 법률 제9401호로 개정되기 전의 것) 제5조 소정의 요건"
    )  # 판시사항에만 괄호 연혁·「구」
    assert hit(
        ["구가나다라법(2009.1.30.법률로전부개정되기전의것|제5조"], "가나다라법 제5조 의 의미"
    )  # 정답 열쇠에만 깨진 괄호·「구」
    assert hit(k, "‘가나다라법’ 제5조 를 적용할 수 있는지 여부")  # 닫는 따옴표 뒤의 조
    assert hit(
        k, "구 가나다라법 위반으로 기소된 사안에서, 같은 법 제5조 에 정한 죄"
    )  # 「같은 법」(줄글 뒤)
    assert hit(k, "가나다라법 제2조, 같은 법 제5조 의 관계")  # 「같은 법」(앞 조 언급)
    assert hit(k, "가나다라법 제2조 제1항, 제5조 의 관계")  # 이음만 — 앞 이름 이어받음
    assert hit(k, "가나다라법이 제5조 에서 정한 것")  # 이름 뒤 조사 하나
    assert hit(["가나다라법시행령|제5조"], "가나다라법 제2조, 같은 법 시행령 제5조")
    assert hit(k, "가나다라법 5조 1항 의 의미")  # 「제」 없는 조 표기
    assert not hit(k, "공사대금 5조 원의 지급 여부")  # 앞이 법령 이름이 아닌 수+조
    assert hit(k, "가나다라법 제2조 제2의7호, 제5조 의 관계")  # 「제N의M호」 이음 뒤 이어받음
    # 경계 — 다른 조·다른 법령·부칙·시행령은 맞지 않음
    assert not hit(k, "구 가나다라법 제5조의2 의 의미")
    assert not hit(k, "가나다라법 시행령 제5조 의 의미")
    assert not hit(k, "가나다라법 부칙 제5조 의 적용 여부")
    assert not hit(k, "마바사법 위반으로 기소된 사안에서, 같은 법 제5조 에 정한 죄")
    assert not hit(k, "가나다라법 제2조, 마바사법 제5조")
    # 부칙 조는 「이름+부칙」 열쇠로만(정답 글을 같은 규칙으로 읽은 열쇠 — trainset 이 합침)
    ref = "[1] 가나다라법 제2조 / [2] 가나다라법 부칙(1990. 1. 13.) 제5조 제2항, 같은법시행령 제7조"
    assert PL.ref_leak_keys(ref) == [
        "가나다라법|제2조",
        "가나다라법부칙|제5조",
        "가나다라법시행령|제7조",
    ]
    assert hit(PL.ref_leak_keys(ref), "가나다라법 부칙 제5조 제2항 의 적용 여부")
    assert not hit(
        ["가나다라법|제5조"], "가나다라법 부칙 제5조 제2항 의 적용 여부"
    )  # 본칙 열쇠는 부칙 조와 맞지 않음


def _prec(did: str, holding: str, refs: str) -> dict:
    return L._doc(
        did,
        "precedent",
        "precedent",
        L.prec_text(holding, "요지이다.", refs),
        {"판례정보일련번호": did},
    )


def _cands(docs):
    return [
        c
        for c, _w in BL.candidates(
            docs, set(D.TASKS) - {"article_number", "article_cloze"}, 0, None
        )
    ]


def test_prec_ref_exposed_dropped_and_rule_version():
    docs = [
        _prec(
            "p:A",
            "위와 같은 처분은 가상법 제4조에 반하는지 여부(소극)",
            "가상법 제4조, 가상시설법 제2조",
        ),
        _prec("p:B", "관리자의 책임 범위에 관한 사례", "가상법 제4조"),
        _prec("p:C", "가상법 제4조의2 를 적용할 수 있는지 여부(적극)", "가상법 제4조"),
    ]
    cs = _cands(docs)
    ref = {c.doc_id: c for c in cs if c.task == "reference_articles"}
    print({k: (c.reason, c.rl_reason) for k, c in ref.items()})
    assert ref["p:A"].reason == "reference_in_holding"  # 정답 둘 가운데 하나만 드러나도
    assert ref["p:B"].reason is None and ref["p:C"].reason is None  # 「의2」 는 다른 조
    # 다른 판례 과제(T6·T7)는 이 판정을 받지 않음
    assert all(c.reason != "reference_in_holding" for c in cs if c.task != "reference_articles")
    rec = BL.sft_record(ref["p:B"])
    assert rec["meta"]["rule_version"] == BL.PREC_REF_RULE_VERSION == "trainset-1.2"
    other = next(c for c in cs if c.task == "holding_to_summary")
    assert BL.sft_record(other)["meta"]["rule_version"] == D.RULE_VERSION == "trainset-1"


def test_prec_ref_whole_answer_in_holding():
    """괄호 연혁이 든 옛 법령 이름 — 열쇠가 「제N호」를 떼어 함수 ①② 는 놓치지만, 참조조문 글 전체가 판시사항에 그대로라 뺌(건조 실행 118 꼴)."""
    ref = "구 가상세법(1981.12.31. 법률 제3481호로 개정되기 전의 것) 제16조"
    keys, _why = D.reference_keys(ref)
    holding = f"해외 사업 수입금의 은행이자가 {ref} 제1항 소정의 감면 대상인지 여부(소극)"
    assert keys and PL.prec_answer_in_prompt(
        keys, holding
    )  # 판 prec-leak-2 의 ③ 정규화 대조가 잡음(판 1 의 ①② 만으로는 놓쳤음)
    ref_c = [c for c in _cands([_prec("p:D", holding, ref)]) if c.task == "reference_articles"]
    assert ref_c[0].reason == "reference_in_holding"
    assert BL.whole_in_holding("가상법 제4조", "가상법 제4조 제1항의 의미")
    assert not BL.whole_in_holding("가상법 제4조", "가상법 제4조의2 의 의미")
    assert not BL.whole_in_holding("가상법 제4", "가상법 제40조의 의미")


def test_prec_ref_exposed_negative_control(monkeypatch):
    """음성 대조: 판정을 끄면 노출 후보가 남는다(이 시험이 판정의 효과를 재고 있음)."""
    docs = [
        _prec(
            "p:A",
            "위와 같은 처분은 가상법 제4조에 반하는지 여부(소극)",
            "가상법 제4조, 가상시설법 제2조",
        )
    ]
    monkeypatch.setattr(PL, "prec_answer_in_prompt", lambda keys, holding: False)
    ref = [c for c in _cands(docs) if c.task == "reference_articles"]
    print("판정 끔:", [(c.doc_id, c.reason) for c in ref])
    assert ref[0].reason is None


def _built(prec_ref_ran: bool) -> BL.Built:
    o = BL.Built()
    o.ran = {"reference_articles"}
    o.prec_ref_ran = prec_ref_ran
    for ch in ("sft", "rl"):
        o.found[("reference_articles", ch)] = 1
        o.dropped[("reference_articles", ch)] = Counter(
            {"reference_in_holding": 1} if prec_ref_ran else {"answer_missing": 1}
        )
    return o


@pytest.mark.parametrize("prec_ref_ran", [True, False])
def test_ledger_name_only_where_judged(prec_ref_ran):
    m = BL.measures(_built(prec_ref_ran), ["reference_articles"], [])
    led = m["trainset.ledger"]
    assert ("reference_in_holding" in led["dropped"]) is prec_ref_ran
    for ch in ("sft", "rl"):
        v = led["by_input"][f"reference_articles.{ch}"]
        assert ("reference_in_holding" in v["dropped"]) is prec_ref_ran
        assert v["in"] == v["out"] + sum(v["dropped"].values())
    if prec_ref_ran:
        assert led["dropped"]["reference_in_holding"] == 2
