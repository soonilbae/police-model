# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: E501, PLR2004, PLC0415, SIM300 — 지어낸 글이 긴 줄 · 손으로 센 기대값 · 시험 안 지역 import · 상수와 견주는 사슬 비교
"""QG-attr(respgen.md §35.32 — 생성 판 3 qg-gen-3 · 출처 특정) 구현자 최소 시험. 계약 오라클·음성 대조 확장은 test-engineer 몫.

- 판 1·판 2 바이트(§35.29 ②): 판 1 경로는 test_qg_crit.GOLDEN_V1 이 잼 · 판 2 경로(gen_rule qg-gen-2 · qv-2 · qg-insp-2) content_id = 직전 소스 값(GOLDEN_V2) · 음성 대조.
- 판 1·판 2 상수 불변 · 판 2 지시문 바이트 그대로.
- 출처 특정 qg.source_specific: 원천별 통과·실패·건너뜀 · 정답이 속한 조 · 인용 판례(문장 안·승계·제목 줄 끊김) · 권한 표·보고만 행.
- 종단(가짜 엔진): 판 3 지시문에 원천별 표지 · 후보 source_mark·reasons_all · 깔때기 source_specific·source_material · qv-2 가 판 3 후보를 받음 · 상수 판.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import qg_compat_golden as QCG
import qgen_fx as Q
import qverify_fx as V
from pmodel_respgen import qgcheck as QC
from pmodel_respgen import qgforms as G
from pmodel_respgen import qgplan as P
from pmodel_respgen import qgprompt as QP
from pmodel_respgen import qgsource as QS
from pmodel_respgen import qvleak as LK
from pmodel_respgen import qvrun as QR

SRC = Path(__file__).resolve().parents[1] / "src"
#: 직전 소스(git archive 5f51e297 — QG-attr 직전 HEAD 의 tools/respgen/src)로 잰 판 2 경로 content_id(qg_compat_golden.py --v2).
#: 2026-12-05 직전 소스 두 번 · 새 소스 한 번 재어 같음
GOLDEN_V2 = {
    "cpt": {"insp_sheet": "merkle:sha256:87143d66e06e667877c24574d748a4f6fcb36461f395b3a9e838eab612016615",
            "inspection": "merkle:sha256:2a649ea58053dfeba4478c962388b8a860fdc0f9674dd124235ae668d41d5c18",
            "qg_report": "merkle:sha256:812cc5832e1f0bc77c09ac45732d7b376fbf494369fa877a3c24e107925d7955",
            "qgen": "merkle:sha256:42b8584e88f49194d474fbaffd52cfd70b716eda44393d62fe3826266c884ecd",
            "qv_report": "merkle:sha256:971f5e484d345236aeaaddb87e1d3231dff5717eb02e80647a51fa4fbd16c2c1",
            "qverify": "merkle:sha256:1b01dd7b4a37b46837ab5f4c39cf606c60449ddf930e7943b5e313ca72396d09"},
    "sft": {"qa_report": "merkle:sha256:fb82dee89b7c37f83c1ab0535eb82a4768d8a81dad6381f2591a168577ccee16",
            "qanswer": "merkle:sha256:1996184d597d81ae21572d3624aaaa51430fa39dedc6722aecb5131f2e98cdf6",
            "qg_report": "merkle:sha256:2b160656628df734deaacb5549b7b6d9fe99bd86028aa6458c4631f1d73bc7c3",
            "qgen": "merkle:sha256:0e0b19b9f61d729fd85ff50b0c9ebddb65d943bfd3c44934a8fc9a062b927204",
            "qv_report": "merkle:sha256:5ba3ad62cff15085a7646e4c7cd2a2d92192304121214f75c09978e230a1f3bb",
            "qverify": "merkle:sha256:f883802941a0b3936aef53693beec5fc43b5a113aa1d51144171f205609d81ad"},
}  # fmt: skip
#: 판 2 지시문 sha(직전 HEAD 의 qg_prompt_v2.txt — 판 2 열쇠에 듦)
PROMPT_V2_SHA = "cc664e4008dbf90e40130419a0bd8a53a1e7ad10b8bddf1de3dbdf3656155089"


@pytest.fixture(autouse=True)
def _fake_ndb(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(LK.FAKE_NDB_ENV, "1")


# ───────────────────────────── 판 1·판 2 바이트 ─────────────────────────────


def test_v1_v2_constants_unchanged() -> None:
    assert QC.check_ids(False) == QC.QG_CHECK_IDS and QC.check_ids(True) == (
        *QC.QG_CHECK_IDS,
        "qg.source_attributed",
    )
    assert (
        QC.drop_reasons(True) == (*QC.QG_DROP_REASONS_V1, *QC.QG_DROP_REASONS_V2_ADD)
        and len(QC.drop_reasons(True)) == 46
    )
    assert QC.QG_DROP_REASONS_ALL == (*QC.drop_reasons(True), "qg.source_specific")
    assert QR.QV_DROP_REASONS_ALL == (
        *QR.QV_DROP_REASONS_V1,
        *QC.QG_DROP_REASONS_V2_ADD,
        "qg.source_specific",
    )
    assert G.rules(True) == G.RULES_V2 and "qg-gen-3" not in G.RULES_V2
    assert G.RULES_V3 == (*(G.GEN_RULE_V3 if r == G.GEN_RULE_V2 else G.CHECK_RULE_V3 if r == G.CHECK_RULE_V2 else r for r in G.RULES_V2),
                          "src-mark-1", "dochead-1", "cite-scope-1", "art-of-span-1")  # fmt: skip
    assert QP.pack_sha256(True) == PROMPT_V2_SHA != QP.pack_sha256(True, True)
    v2 = G.const_versions("x", v2=True, prompt_v2_sha="y")
    v3 = G.const_versions("x", v3=True, prompt_v3_sha="z")
    assert (
        "qg-gen-3" not in v2
        and v3["QG_PROMPT_V3"] == "z"
        and "QG_PROMPT_V2" not in v3
        and "qg-gen-2" not in v3
    )
    assert {"QG_SOURCE_MARKS_V1", "QG_CASE_CODES_V1", "src-mark-1", "dochead-1"} <= set(v3)
    assert (
        G.gen_rev({"qg-gen-3": "qg-gen-3"}) == 3
        and G.gen_rev({"qg-gen-2": "qg-gen-2"}) == 2
        and G.gen_rev({}) == 1
    )


def test_v2_golden_same_as_head(tmp_path: Path) -> None:
    """[compat] 증거 — 판 2 경로(qgen·qverify·qanswer·시트·반입) content_id = 직전 소스 값."""
    assert QCG.golden_qg_v2(SRC, tmp_path / "g") == GOLDEN_V2


def test_v2_golden_negative_control(tmp_path: Path) -> None:
    """음성 대조 — 사본에서 판 2 지시문의 출처 줄 한 글자를 바꾸면 판 2 qgen 이 갈림(골든이 판 2 지시문 바이트를 실제로 잼)."""
    src = tmp_path / "src"
    shutil.copytree(SRC, src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_respgen" / "qg_prompt_v2.txt"
    t = f.read_text(encoding="utf-8")
    old = "출처 표지: $attrib"
    assert t.count(old) == 1
    f.write_text(t.replace(old, "출처 표지 : $attrib"), encoding="utf-8")
    got = QCG.golden_qg_v2(src, tmp_path / "g")
    assert (
        got["cpt"]["qgen"] != GOLDEN_V2["cpt"]["qgen"]
        and got["sft"]["qgen"] != GOLDEN_V2["sft"]["qgen"]
    )


# ───────────────────────────── 출처 특정(단위) ─────────────────────────────


def _row(doc: str, text: str, *, source: str, kind: str | None, src: dict[str, Any] | None = None, md: bool = False,
         doc_head: dict[str, Any] | None = None, stratum: str | None = None, n: int = 1) -> dict[str, Any]:  # fmt: skip
    meta: dict[str, Any] = {"chunk": {"rule": "chunk-1", "rule_digest": "fx000001", "doc_id": doc, "n": n, "start": 0, "end": len(text),
                                      "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "chars": len(text), "boundary": "paragraph", "short": False},
                            "source_doc_id": doc}  # fmt: skip
    if kind is not None:
        meta["doc_kind"] = kind
    if src is not None:
        meta["src"] = src
    if md:
        meta["render"] = {"dialect": "md-v1", "renderer": "prep.md", "version": "2"}
    if doc_head is not None:
        meta["doc_head"] = doc_head
    if stratum is not None:
        meta["chunk"]["pilot"] = {"stratum": stratum, "split": "opt"}
    return {"id": f"{doc}#kfx000001-{n:05d}", "source": source, "text": text, "metadata": meta}


def _slot(row: dict[str, Any], sentence: str, answer: str | None = None) -> Any:
    ch = P.make_chunk(row, None)
    s0 = ch.text.index(sentence)
    ans = None
    if answer is not None:
        a0 = ch.text.index(answer, s0)
        ans = (a0, a0 + len(answer))
    return SimpleNamespace(chunk=ch, answer=ans, sentence=(s0, s0 + len(sentence)))


PREC_SRC = {
    "법원명": "가상고등법원",
    "사건번호": "2020누1234",
    "선고일자": 20210305,
    "판결유형": "판결",
    "사건명": "가상처분취소",
}


def test_precedent_rows() -> None:
    row = _row(
        "prec:1",
        "## 판결요지\n\n행정청은 처분을 하려면 미리 당사자에게 통지하여야 한다.\n",
        source="precedent",
        kind="precedent",
        src=PREC_SRC,
    )
    m = QS.material_of(_slot(row, "행정청은 처분을 하려면 미리 당사자에게 통지하여야 한다."))
    assert m.row == "precedent" and m.date == (2021, 3, 5)
    assert QS.mark_text(m) == "가상고등법원 2021. 3. 5. 선고 2020누1234 판결"
    ok = QS.source_specific
    assert ok(m, "가상고등법원 2020누1234 판결에 따르면 행정청은 무엇을 하여야 합니까?")[:2] == (
        "pass",
        "case_no",
    )
    assert ok(m, "가상 고등법원 2021. 3. 5. 선고 판결에 따르면 무엇을?")[:2] == (
        "pass",
        "date_only",
    )
    assert ok(m, "가상고등법원 2021년 3월 5일 판결에서 무엇을?")[:2] == ("pass", "date_only")
    assert ok(m, "가상고등법원 판결에 따르면 무엇을?")[0] == "fail"  # 법원명만
    assert ok(m, "2020누1234 판결에 따르면 무엇을?")[0] == "fail"  # 사건번호만(법원명 빠짐)
    assert ok(m, "가상고등법원 2021. 3. 15. 선고 판결")[0] == "fail"  # 다른 날
    # 선고일 문자열 "None" · 사건번호 없음 → 재료 없음
    row2 = _row(
        "prec:2",
        row["text"],
        source="precedent",
        kind="precedent",
        src={**PREC_SRC, "사건번호": "", "선고일자": "None"},
    )
    m2 = QS.material_of(_slot(row2, "행정청은 처분을 하려면 미리 당사자에게 통지하여야 한다."))
    assert (
        m2.date is None
        and QS.source_specific(m2, "아무 질문")[::2] == ("skip", "no_material")
        and QS.mark_text(m2) == ""
    )


def test_law_admrule_annex_rows() -> None:
    text = "# 가상등록법\n\n## 제2조(기간)\n\n등록은 30일 이내에 한다.\n\n## 제3조의2(특례)\n\n특례 등록은 60일 이내에 한다.\n"
    row = _row(
        "law:1",
        text,
        source="law",
        kind="law_main",
        src={"법령명_한글": "가상 등록에 관한 법률", "법령명약칭": "가상등록법"},
    )
    m = QS.material_of(_slot(row, "특례 등록은 60일 이내에 한다.", "60일"))
    assert (
        m.article == "제3조의2"
        and QS.mark_text(m) == "가상 등록에 관한 법률(약칭 가상등록법) 제3조의2"
    )
    assert QS.source_specific(m, "가상등록법 제3조의2제1항에 따른 특례 등록 기간은?")[:2] == (
        "pass",
        "name_article",
    )
    assert (
        QS.source_specific(m, "가상등록법 제3조에 따른 특례 등록 기간은?")[0] == "fail"
    )  # 다른 조
    assert QS.source_specific(m, "제3조의2 에 따른 특례 등록 기간은?")[0] == "fail"  # 이름 없음
    m0 = QS.material_of(_slot(_row("law:2", "등록은 30일 이내에 한다. 제5조와 제6조를 따른다.", source="law", kind="law_main",
                                   src={"법령명_한글": "가상등록법"}), "등록은 30일 이내에 한다."))  # fmt: skip
    assert m0.article is None and QS.source_specific(m0, "가상등록법에 따른 등록 기간은?")[:2] == (
        "pass",
        "name_only",
    )
    m1 = QS.material_of(_slot(_row("law:3", "등록은 제7조에 따라 30일 이내에 한다.", source="law", kind="law_main", src={"법령명_한글": "가상등록법"}),
                              "등록은 제7조에 따라 30일 이내에 한다."))  # fmt: skip
    assert m1.article == "제7조"  # 조 머리 없이 조각 안 조 표기 하나뿐
    adm = _row("admrul:1", "# (가상청) 가상 근무 규칙\n\n## 제4조(근무)\n\n근무자는 교대하여야 한다.\n", source="admrul", kind="admrul_main",
               src={"행정규칙명": "(가상청) 가상 근무 규칙"})  # fmt: skip
    ma = QS.material_of(_slot(adm, "근무자는 교대하여야 한다."))
    assert QS.mark_text(ma) == "(가상청) 가상 근무 규칙 제4조"
    assert QS.source_specific(ma, "가상 근무 규칙 제4조에 따르면 근무자는?")[:2] == (
        "pass",
        "name_article",
    )  # 괄호 부기 뗀 이름도 같은 이름
    anx = _row("admrul:1:annex", "# 가상 근무 규칙\n\n## [별표 3] 근무 기준표\n\n야간 근무는 2명 이상으로 한다.\n", source="admrul", kind="admrul_annex",
               src={"행정규칙명": "(가상청) 가상 근무 규칙", "별표번호": "0003", "별표제목": "근무 기준표"})  # fmt: skip
    mx = QS.material_of(_slot(anx, "야간 근무는 2명 이상으로 한다."))
    assert (
        mx.row == "annex"
        and mx.annex_no == 3
        and QS.mark_text(mx) == "(가상청) 가상 근무 규칙 별표 3 근무 기준표"
    )
    assert QS.source_specific(mx, "가상 근무 규칙 [별표 3]에 따른 야간 근무 인원은?")[:2] == (
        "pass",
        "annex",
    )
    assert QS.source_specific(mx, "가상 근무 규칙 별표 30에 따른 야간 근무 인원은?")[0] == "fail"


def test_kci_and_cited_case_rows() -> None:
    dh = {
        "rule": "dochead-1",
        "title": "가상 경찰 재량 통제 연구 - 즉시강제를 중심으로",
        "authors": ["홍길동"],
        "basis": "first_heading",
    }
    text = "대법원 2019도5678 판결은 이 문제를 다루었다.\n\n경찰관은 위험이 임박한 경우에만 즉시강제를 할 수 있다고 본다.\n"
    row = _row("md:x/kci/a.pdf", text, source="kci", kind=None, md=True, doc_head=dh)
    m = QS.material_of(_slot(row, "경찰관은 위험이 임박한 경우에만 즉시강제를 할 수 있다고 본다."))
    assert (
        m.row == "kci"
        and m.main_title == "가상 경찰 재량 통제 연구"
        and m.cite is not None
        and m.cite.inherited
    )
    assert QS.mark_text(m) == "홍길동의 「가상 경찰 재량 통제 연구 - 즉시강제를 중심으로」 논문"
    assert QS.source_specific(
        m, "「가상 경찰 재량 통제 연구」 논문은 즉시강제를 언제 할 수 있다고 봅니까?"
    )[:2] == ("pass", "paper_main_title")
    assert QS.source_specific(m, "대법원 2019도5678 판결에 따르면 즉시강제는 언제?")[:2] == (
        "pass",
        "cite_inherited",
    )  # 어느 하나만
    assert QS.source_specific(m, "이 연구에 따르면 즉시강제는 언제?")[0] == "fail"
    m0 = QS.material_of(_slot(_row("md:x/kci/b.pdf", "경찰관은 즉시강제를 할 수 있다고 본다.", source="kci", kind=None, md=True),
                              "경찰관은 즉시강제를 할 수 있다고 본다."))  # fmt: skip
    assert QS.source_specific(m0, "아무 질문")[::2] == ("skip", "no_material")
    # 매뉴얼 — 근거 문장 안 인용 · 앞쪽 인용 승계 · 사이에 제목 줄이 끼면 무효 · 인용 없음 = 요구 없음
    man = "# 사례\n\n서울중앙지방법원 2018고단1111 판결\n\n경찰관은 현장에서 신분증을 제시하여야 한다.\n\n## 다른 절\n\n경찰관은 보고서를 써야 한다(대법원 2017도2222 참조).\n\n## 셋째 절\n\n경찰관은 기록을 남긴다.\n"
    r = _row("md:x/manual/m.pdf", man, source="police_manual", kind=None, md=True)
    a = QS.material_of(_slot(r, "경찰관은 현장에서 신분증을 제시하여야 한다."))
    assert a.row == "cited_case" and a.cite == QS.Cite("2018고단1111", "서울중앙지방법원", True)
    assert QS.mark_text(a) == "서울중앙지방법원 2018고단1111 판결"
    assert QS.source_specific(
        a, "서울중앙지방법원 2018고단1111 판결에 따르면 경찰관은 현장에서 무엇을?"
    )[:2] == ("pass", "cite_inherited")
    assert (
        QS.source_specific(a, "2018고단1111 판결에 따르면 경찰관은?")[0] == "fail"
    )  # 인용에 법원명이 있으면 법원명도
    b = QS.material_of(_slot(r, "경찰관은 보고서를 써야 한다(대법원 2017도2222 참조)."))
    assert b.cite == QS.Cite("2017도2222", "대법원", False)
    assert QS.source_specific(b, "대법원 2017도2222 판결에 따르면?")[:2] == (
        "pass",
        "cite_sentence",
    )
    c = QS.material_of(_slot(r, "경찰관은 기록을 남긴다."))
    assert c.cite is None and QS.source_specific(c, "경찰관은?")[::2] == (
        "skip",
        "not_required",
    )  # 제목 줄이 끼어 승계 무효
    assert QS.material_of(_slot(_row("md:x/manual/h.pdf", "헌법재판소 2019헌마123 결정에서 본 바와 같다.", source="police_manual", kind=None, md=True),
                                "헌법재판소 2019헌마123 결정에서 본 바와 같다.")).cite.case_no == "2019헌마123"  # fmt: skip


def test_drops_authority_and_report_only_rows() -> None:
    res = dict.fromkeys(QC.check_ids(True, True), "pass") | {"qg.source_specific": "fail"}
    assert QC.drops(res, mode="cpt", report_only=[], v2=True, v3=True) == [
        "qg.source_specific"
    ]  # 경로 구분 없이 처음부터 탈락
    assert QC.drops(res, mode="cpt", report_only=[], v2=True, v3=True, ss_report_only=True) == []
    assert QC.report_hits(res, [], v2=True, ss_report_only=True) == ["qg.source_specific"]
    res2 = res | {"qg.lang": "fail"}
    assert QC.drops(res2, mode="cpt", report_only=[], v2=True, v3=True) == [
        "qg.lang",
        "qg.source_specific",
    ]  # 사유 = 검사 id 순 첫째
    assert QC.drops(res, mode="cpt", report_only=[], v2=True) == []  # 판 2 run 은 칸 자체가 없음


# ───────────────────────────── 종단(가짜 엔진) ─────────────────────────────

PREC_TEXT = "## 판결요지\n\n행정청은 처분을 하려면 미리 당사자에게 통지하여야 한다.\n"
KCI_TEXT = "대법원 2019도5678 판결은 이 문제를 다루었다.\n\n경찰관은 위험이 임박한 경우에만 즉시강제를 할 수 있다.\n"
MAN_TEXT = "# 사건 사례\n\n대법원 2018다1111 판결\n\n경찰관은 현장에서 신분증을 제시하여야 한다.\n"


def _rows_v3() -> list[dict[str, Any]]:
    dh = {
        "rule": "dochead-1",
        "title": "가상 경찰 재량 통제 연구",
        "authors": ["홍길동"],
        "basis": "first_heading",
    }
    return [*Q.chunks(),
            _row("prec:FX1", PREC_TEXT, source="precedent", kind="precedent", src=PREC_SRC, stratum="precedent"),
            _row("md:fx/kci/a.pdf", KCI_TEXT, source="kci", kind=None, md=True, doc_head=dh, stratum="kci"),
            _row("md:fx/manual/m.pdf", MAN_TEXT, source="police_manual", kind=None, md=True, stratum="manual")]  # fmt: skip


def _plan(quote: str, scope: str, kind: str) -> dict[str, Any]:
    return {"text": json.dumps({"facts": [{"cand": None, "answer_quote": quote, "kind": kind, "scope": scope, "modality": "", "k_point": "기준", "a_point": ""}]},
                               ensure_ascii=False)}  # fmt: skip


def _qgen_v3(
    tmp: Path, extra_faults: dict[str, Any] | None = None, **over: Any
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    out = tmp / "out"
    out.mkdir(parents=True)
    pr = json.loads(json.dumps(Q.PROFILES["cpt"]))
    pr["forms"] |= {"precedent": ["span_q"], "kci": ["span_q"], "manual": ["span_q"]}
    qp = Q.world(out, mode="cpt", profile=pr, gen_rule="qg-gen-3", rows=_rows_v3(), **over)
    faults = {"plan:prec:FX1#kfx000001-00001#1": _plan("미리 당사자에게 통지하여야 한다", "행정청은 처분을 하려면", "holding"),
              "plan:md:fx/kci/a.pdf#kfx000001-00001#1": _plan("즉시강제를 할 수 있다", "위험이 임박한 경우에만", "definition"),
              "plan:md:fx/manual/m.pdf#kfx000001-00001#1": _plan("신분증을 제시하여야 한다", "경찰관은 현장에서", "procedure")}  # fmt: skip
    faults |= extra_faults or {}
    code, st, log = Q.run(qp, out, tmp / "qg", env=Q.faults(faults))
    assert code == 0, log[-3000:]
    return out, qp, Q.read(out, st) | {"status": st}


def test_qgen_v3_end_to_end(tmp_path: Path) -> None:
    kci_cand = "gen:qg:cpt:span_q:md:fx/kci/a.pdf#kfx000001-00001@"
    out, qp, qg = _qgen_v3(tmp_path, {f"{kci_cand}*~1#1": "no_mark"})
    h = qg["header"]
    assert h["rule_versions"] == {r: r for r in G.RULES_V3} and h[
        "prompt_pack_sha256"
    ] == QP.pack_sha256(True, True)
    cands = qg["cands"]
    assert all(set(c["checks"]) == set(QC.check_ids(True, True)) for c in cands)
    assert all(c["gen"]["prompt"]["id"].startswith("QG_PROMPT_V3:") for c in cands)
    by_row: dict[str, list[dict[str, Any]]] = {}
    for c in cands:
        by_row.setdefault(c["source_mark"]["row"], []).append(c)
    assert {"law", "precedent", "kci", "cited_case"} <= set(by_row)
    assert all(
        c["source_mark"]["result"] == "pass" and c["source_mark"]["path"] == "name_article"
        for c in by_row["law"]
        if c["status"] == "candidate"
    )
    assert {c["source_mark"]["path"] for c in by_row["precedent"]} == {"case_no"}
    assert {c["source_mark"]["path"] for c in by_row["cited_case"]} == {"cite_inherited"}
    assert by_row["kci"][0]["source_mark"]["mark"] == "홍길동의 「가상 경찰 재량 통제 연구」 논문"
    bad = [c for c in by_row["kci"] if c["source_mark"]["result"] == "fail"]
    assert bad and all(
        c["status"] == "dropped"
        and c["reason"] == "qg.source_specific"
        and c["reasons_all"] == ["qg.source_specific"]
        for c in bad
    )
    assert all(c["reasons_all"] == [] for c in cands if c["status"] == "candidate")
    # 지시문 — 판 3 칸에 원천별 표지(호출 장부의 요청 글 sha 로 대조: 다시 지은 지시문 sha 와 같아야 함은 qg.recheck 가 봄)
    fu = h["funnel"]
    ss, sm = fu["source_specific"], fu["source_material"]
    kci = ss["by_source"]["kci"]
    assert (
        kci["fail"] == len(bad) == kci["fail_only"] == kci["added_drop"]
        and ss["dropped"] == ss["added_drop"] >= 1
    )
    assert ss["pairs"]["kept_dropped"] == ss["added_drop"] and sum(ss["pairs"].values()) == len(
        cands
    )
    assert ss["by_source"]["precedent"]["paths"] == {
        "case_no": ss["by_source"]["precedent"]["pass"]
    }
    assert (
        sm["kci_title"] >= 1
        and sm["kci_authors"] >= 1
        and sm["cited_case"] >= 2
        and sm["precedent_date_none"] == 0
    )
    assert (
        sm["article_of_span"]["found"] == sm["slots"]["law"] and sm["article_of_span"]["none"] == 0
    )
    ms = json.loads((qg["dir"] / "measures.json").read_text())
    assert ms["respgen.qgen.counts"]["funnel"]["source_specific"] == ss
    cv = json.loads((qg["dir"] / "logs" / "contract_constants.json").read_text())
    assert cv["QG_PROMPT_V3"] == QP.pack_sha256(True, True) and cv["rules"] == list(G.RULES_V3)
    # 판 2 검증이 판 3 후보를 받음
    vp = V.world(out, qp, qg, mode="cpt", verify_rule="qv-2")
    with V.FakeVerifier(V.info_of(qg)) as srv:
        code, _sv, log = V.run(vp, out, tmp_path / "qv", env=V.env(srv.port))
    assert code == 0, log[-3000:]


def test_qgen_v3_report_only_row_and_param_guard(tmp_path: Path) -> None:
    kci_cand = "gen:qg:cpt:span_q:md:fx/kci/a.pdf#kfx000001-00001@"
    _out, _qp, qg = _qgen_v3(
        tmp_path, {f"{kci_cand}*~1#1": "no_mark"}, source_specific_report_only=["kci"]
    )
    bad = [c for c in qg["cands"] if c["source_mark"]["result"] == "fail"]
    assert bad and all(
        c["status"] == "candidate" and "report_only:qg.source_specific" in c["tags"] for c in bad
    )
    ss = qg["header"]["funnel"]["source_specific"]
    assert ss["report_only"] == len(bad) and ss["dropped"] == 0 and ss["pairs"]["kept_dropped"] == 0
    # 판 3 밖에서 주면 시작 전 검사가 막음
    out2 = tmp_path / "o2"
    out2.mkdir()
    qp2 = Q.world(out2, mode="cpt", gen_rule="qg-gen-2", source_specific_report_only=["kci"])
    code, _st, _log = Q.run(qp2, out2, tmp_path / "pre", extra=("--precheck-only",))
    pre = json.loads((tmp_path / "pre" / "precheck.json").read_text())
    assert code != 0 and any("source_specific_report_only" in x["message"] for x in pre["failures"])
