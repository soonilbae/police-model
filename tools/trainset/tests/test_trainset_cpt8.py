# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭, 음성 대조 출력 증거
"""trainset 구현 회차 8 자기 시험(최소) — cpt 의 판례 꼴·구조 필드가 적은 원천 꼴(계약 §19.4 둘째·셋째 표, TS-28~30).

계약 수용 시험의 정식 판·골든은 test-engineer 몫. 여기는 끝 조건을 스스로 확인하는 최소 묶음(음성 대조 포함).
합성 fixture 는 `trainset_cpt8fix.py`(지어낸 글 — 실데이터 없음).
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest
import trainset_cpt8fix as Y
import trainset_testlib as L
from pmodel_trainset import _frame as F
from pmodel_trainset import cptcmd as CC
from pmodel_trainset import cptdocs as CD
from pmodel_trainset import cptforms as CF
from pmodel_trainset import doctasks as D
from pmodel_trainset import qatasks as QT
from pmodel_trainset._vendor import manifest as M


def _run(tmp: Path, which: str, **kw):
    out = tmp / "output"
    w = Y.make_world(out, which)
    w["params"].update(kw)
    rc, st, log = L.run("cpt", w["params"], out, tmp / f"run-{which}")
    assert rc == 0, log
    rows = list(F.iter_shards(out / st["cptqa"] / "records"))
    m = json.loads((out / st["cptqa"] / "measures.json").read_text())
    return out, w, st, rows, m


@pytest.fixture(scope="module")
def prec(tmp_path_factory):
    return _run(tmp_path_factory.mktemp("p8"), "precedent")


@pytest.fixture(scope="module")
def manual(tmp_path_factory):
    return _run(tmp_path_factory.mktemp("m8"), "manual")


def _by(rows, form, did):
    return [r for r in rows if r["qa"]["form"] == form and r["meta"]["source_doc_id"] == did]


def _statute() -> QT.StatuteIndex:
    return QT.StatuteIndex.of_docs(L.law_docs())


# ───────────────────────────── 판례 — TS-28 ─────────────────────────────


def test_prec_runs_every_form(prec):
    out, _w, st, rows, m = prec
    forms = Counter(r["qa"]["form"] for r in rows)
    assert set(forms) == set(Y.PREC_FORMS), forms
    assert not F.ledger_closure_problems(m["trainset.ledger"])
    assert m["trainset.cpt"]["judged_task_like"] == forms["holding_polarity"]
    man = M.read_manifest(out / st["cptqa"])
    assert {p["role"] for p in man["parents"]} >= {"clean", "statute", "chunks"}


def test_ts28_cited_article_rules(prec):
    _out, _w, _st, rows, m = prec
    # R1: 참조조문 그대로 · 질문 = 판시사항 첫 항목(극성 표지 뗌)
    (r1,) = _by(rows, "cited_article", "prec:R1")
    assert r1["qa"]["answer"] == "가상법 제4조"
    assert "(적극)" not in r1["qa"]["question"] and "허가 없이 지정 구역에" in r1["qa"]["question"]
    assert r1["qa"]["evidence"]["text"] == "가상법 제4조"
    # R2: 조 넷 → 참조조문 꼴·참거짓 모두 없음
    assert not _by(rows, "cited_article", "prec:R2") and not _by(
        rows, "cited_article_truefalse", "prec:R2"
    )
    assert m["trainset.cpt"]["by_form"]["cited_article"]["dropped"].get("ref_count") == 1
    # R3: 「구 …법」 — 참조조문 꼴은 있고 참거짓은 없음(참 진술도)
    assert _by(rows, "cited_article", "prec:R3") and not _by(
        rows, "cited_article_truefalse", "prec:R3"
    )
    # R4: statute 에 없는 법령 — 참거짓 없음
    assert _by(rows, "cited_article", "prec:R4") and not _by(
        rows, "cited_article_truefalse", "prec:R4"
    )
    tf = m["trainset.cpt"]["by_form"]["cited_article_truefalse"]["dropped"]
    assert tf.get("tf_no_target") == 2 and tf.get("ref_count") == 1


def test_ts28_truefalse_other_article_exists_in_statute():
    """거짓 = 같은 법령 이름의 다른 조로 한 곳만 — 바꾼 조가 statute 의 가상법에 있음 · 진술 판은 씨앗마다 갈리되 참:거짓 모두 나옴."""
    doc = Y.prec_docs()[0]
    ix = _statute()
    arts = set(ix.by_name["가상법"][0].arts)
    seen = Counter()
    for seed in range(40):
        (c,) = [x for x in CD.prec_doc_cands(doc, {"cited_article_truefalse"}, seed, ix)]
        assert c.reason is None, c.reason
        seen[c.answer] += 1
        stmt = c.question.split("「", 1)[1].split("」입니다", 1)[0]
        if c.answer == CF.FALSE:
            assert stmt != "가상법 제4조" and stmt.startswith("가상법 제")
            new = stmt.removeprefix("가상법 ")
            assert new in arts and new not in (
                "제4조",
                "제11조",
            )  # 제11조 = 제목 없는 「삭제」 조(검증 WARN)
        else:
            assert stmt == "가상법 제4조"
    assert seen[CF.TRUE] and seen[CF.FALSE], seen


def test_ts28_negative_statute_check_off(monkeypatch):
    """음성 대조: statute 대조를 끈 판(어느 이름이든 가상법 조를 돌려줌)이면 R4(statute 에 없는 법령)에도 참거짓이 나옴."""
    ix = _statute()
    doc = Y.prec_docs()[3]
    (c,) = list(CD.prec_doc_cands(doc, {"cited_article_truefalse"}, 0, ix))
    assert c.reason == "tf_no_target"
    fake = QT.StatuteIndex(by_name={"가상없는법": ix.by_name["가상법"]})
    (c2,) = list(CD.prec_doc_cands(doc, {"cited_article_truefalse"}, 0, fake))
    print("음성 대조(statute 대조 끔):", c2.reason, c2.answer)
    assert c2.reason is None
    (c3,) = list(CD.prec_doc_cands(doc, {"cited_article_truefalse"}, 0, None))
    assert c3.reason == "tf_no_target"  # statute 가 없으면 진술을 버림


def test_prec_case_name_proviso_definition(prec):
    _out, _w, _st, rows, _m = prec
    (cn,) = _by(rows, "case_name", "prec:R1")
    assert (
        cn["qa"]["answer"] == "가상구역퇴거처분취소"
        and cn["qa"]["evidence"]["text"] == "가상구역퇴거처분취소"
    )
    pv = _by(rows, "proviso", "prec:R5")
    assert len(pv) == 2
    by_answer = {r["qa"]["answer"]: r["qa"]["question"] for r in pv}
    assert (
        "이해관계인이 기록의 열람을 청구할 수 있는지 여부"
        in by_answer["수사 중인 기록은 열람을 제한할 수 있다"]
    )
    assert (
        "열람 청구를 거부한 처분이 위법한지 여부"
        in by_answer["개인정보가 담긴 부분은 가리고 열람하게 할 수 있다"]
    )
    (df,) = _by(rows, "definition", "prec:R1")
    assert (
        df["qa"]["answer"] == "관청이 출입을 제한하려고 고시한 장소"
        and "「지정 구역」" in df["qa"]["question"]
    )


def test_prec_holding_polarity_same_as_t7():
    """holding_polarity 는 build T7(doctasks.precedent_cands)과 같은 항목·같은 질문·같은 정답(§19.11)."""
    for doc in [*Y.prec_docs(), *L.prec_docs()]:
        t7 = [c for c in D.precedent_cands(doc, {"holding_polarity"})]
        cp = list(CD.prec_doc_cands(doc, {"holding_polarity"}, 0, None))
        assert [(c.unit_key, c.reason, c.question, c.answer) for c in t7] == [
            (c.unit_key, c.reason, c.question, c.answer) for c in cp
        ]
        for c in cp:
            if c.reason is None:
                assert c.options == ["적극", "소극"] and c.options[ord(c.key) - 65] == c.answer


# ───────────────────────────── 구조 적은 원천 — TS-29 ─────────────────────────────


def test_ts29_doc_forms(manual):
    _out, _w, _st, rows, m = manual
    did = "md:fixture/manual1.pdf"
    forms = Counter(r["qa"]["form"] for r in rows)
    assert set(forms) == set(Y.DOC_FORMS), forms
    by = m["trainset.cpt"]["by_form"]
    # 통계 문장(규범어 없음)·표 칸 줄에서는 수치 꼴이 없음
    for r in _by(rows, "value_cloze", did) + _by(rows, "value_truefalse", did):
        assert (
            "검거율" not in r["qa"]["evidence"]["text"] and "|" not in r["qa"]["evidence"]["text"]
        )
    assert by["value_cloze"]["dropped"].get("not_normative") == 1
    assert by["value_cloze"]["dropped"].get("table_line") == 1
    (vc,) = _by(rows, "value_cloze", did)
    assert vc["qa"]["answer"] == "7일" and "( ) 이내에" in vc["qa"]["question"]
    # 용어를 못 뽑은 정의는 버림(no_term) · 따옴표 정의는 정·역방향
    assert by["definition"]["dropped"].get("no_term") == 1
    (df,) = _by(rows, "definition", did)
    assert (
        df["qa"]["answer"] == "사건현장의 상태를 처음 그대로 유지하는 것"
        and "「현장보존」" in df["qa"]["question"]
    )
    (dr,) = _by(rows, "definition_reverse", did)
    assert dr["qa"]["answer"] == "현장보존"
    assert sorted(r["qa"]["answer"] for r in _by(rows, "gloss", did)) == ["AFIS", "DNA"]
    (li,) = _by(rows, "list_items", did)
    assert li["qa"]["answer"] == "- 일회용 장갑을 낀다\n- 덧신을 신는다\n- 출입 기록을 남긴다"
    (pv,) = _by(rows, "proviso", did)
    assert pv["qa"]["answer"] == "부패할 우려가 있는 증거물은 즉시 의뢰하여야 한다"
    assert "7일 이내에 감정을 의뢰하여야 한다" in pv["qa"]["question"]
    assert all("「가상 현장수사 매뉴얼」" in r["qa"]["question"] for r in rows)


def test_ts29_judgment_no_value_forms():
    """AI Hub 판결류 — 금액·날짜가 든 규범 문장이 있어도 수치 꼴을 내지 않음(규칙 함수에 수치 꼴을 줘도)."""
    (doc,) = Y.judgment_docs()
    cs = list(CD.doc_doc_cands(doc, set(Y.DOC_FORMS), 0, judgment=True))
    assert not [c for c in cs if c.form.startswith("value_")]
    ok = Counter(c.form for c in cs if c.reason is None)
    assert ok["definition"] == 1 and ok["proviso"] == 1, ok
    # 같은 문서를 판결류가 아니라고 하면 수치 꼴이 생김(판결류 규칙이 막는 것을 보임)
    cs2 = list(CD.doc_doc_cands(doc, set(Y.DOC_FORMS), 0, judgment=False))
    assert [c for c in cs2 if c.form == "value_cloze" and c.reason is None]


def test_ts29_judgment_params_reject_value_forms(tmp_path):
    out = tmp_path / "output"
    w = Y.make_world(out, "judgment")
    w["params"]["forms"] = ["definition", "value_cloze"]
    rc, _st, log = L.run("cpt", w["params"], out, tmp_path / "run")
    assert rc == 2 and "param_invalid" in log, log


def test_ts29_negative_normative_rule_off(monkeypatch):
    """음성 대조: 규범 문장 규칙을 끈 판이면 통계 문장(「검거율 … 97% 이상」)에서 수치 꼴이 나옴."""
    (doc,) = Y.doc_docs()
    got = [c for c in CD.doc_doc_cands(doc, {"value_cloze"}, 0, judgment=False) if c.reason is None]
    assert not [c for c in got if c.answer == "97%"]
    monkeypatch.setattr(CD, "NORMATIVE", __import__("re").compile(r""))
    got2 = [
        c for c in CD.doc_doc_cands(doc, {"value_cloze"}, 0, judgment=False) if c.reason is None
    ]
    print("음성 대조(규범 문장 규칙 끔):", [c.answer for c in got2])
    assert [c for c in got2 if c.answer == "97%"]


def test_term_rules_unit():
    """용어 뽑기 — 받침 없는 말 뒤 「이란」(용어의 글자) · 괄호 뒤 「이란」(조사) · 앞말·따옴표 어긋남은 못 뽑음."""
    cases = {
        "아이란 열여덟 살 미만인 사람을 말한다.": "아이",
        "사건이란 수사의 대상이 된 일을 말한다.": "사건",
        "지문자동검색시스템(AFIS)이란 지문을 찾는 체계를 말한다.": "지문자동검색시스템(AFIS)",
        "여기서 범죄란 법이 벌하는 행위를 말한다.": None,
        "‛못쓰게 된 물건’이란 쓸모가 없는 물건을 말한다.": None,
        "“현장보존”이란 상태를 그대로 두는 것을 말한다.": "현장보존",
        "범죄란 법이 벌하는 행위를 말한다고 볼 수 있다.": "없음",
    }
    for st, want in cases.items():
        got = CD.definition_match(st)
        if want == "없음":
            assert got is None, st
        else:
            assert got is not None and got[1] == want, (st, got and got[1])
    # 한 문장에 정의 둘(「…을 말하고, ‘비용’이란 …」) — 구절을 하나로 자를 수 없어 버림(판례 표본에서 봄)
    m, term = CD.definition_match(
        "‘누설’이란 비밀을 알리는 행위를 말하고, ‘비밀’이란 알려지지 않은 사실을 말한다."
    )
    assert CD._def_reason(term, m.group("phrase"), "q", m.group("phrase"), False) == "no_term"  # noqa: SLF001


def test_heading_name_rules():
    first, heads = CD.headings("본문\n# " + "가" * 60 + "\n## 둘째 절\n# 뒤 제목\n")
    assert first == "" and [t for _p, t in heads] == ["둘째 절", "뒤 제목"]
    first2, _ = CD.headings("# 문서 제목\n본문\n# 다른 제목\n")
    assert first2 == "문서 제목"


# ───────────────────────────── 결정성 — TS-30 ─────────────────────────────


def test_ts30_deterministic_and_workers(tmp_path):
    a = _run(tmp_path / "a", "precedent")
    b = _run(tmp_path / "b", "precedent", num_workers=3)
    ma, mb = M.read_manifest(a[0] / a[2]["cptqa"]), M.read_manifest(b[0] / b[2]["cptqa"])
    assert ma["content_id"] == mb["content_id"]
    assert a[3] == b[3]
    c = _run(tmp_path / "c", "manual")
    d = _run(tmp_path / "d", "manual")
    assert (
        M.read_manifest(c[0] / c[2]["cptqa"])["content_id"]
        == M.read_manifest(d[0] / d[2]["cptqa"])["content_id"]
    )


def test_source_forms_table():
    # 4지 새 꼴(D2-0679 ① — §19.15)은 원천 칸에만 더해짐: 판례 = 참조조문·죄명 4지, 법령·행정규칙 = 수치 4지
    assert CF.SOURCE_FORMS["precedent"] == (*CF.PREC_FORMS, *CF.PREC_CHOICE_FORMS)
    assert not [f for f in CF.SOURCE_FORMS["aihub_115"] if f.startswith("value_")]
    assert set(CF.SOURCE_FORMS["admrul"]) == set(CF.LAW_FORMS) | {"gloss"} | set(
        CF.VALUE_CHOICE_FORMS
    )
    assert not CF.SOURCES_NEXT
    assert CC.form_problems.__doc__


def test_gloss_head_rules():
    """약어 — 용어가 명사구 머리일 때만(긴 이름의 끝 낱말·일반 낱말은 no_term), 소문자 섞인 풀이말은 후보 아님(실데이터 매뉴얼 표본)."""
    text = (
        "# 가상 문서\n\n미국의 연방수사국(FBI)이 맡는다. 위험 평가 척도(VTS)를 쓴다. "
        "탐지 시스템(FDS)을 쓴다. 포토샵(PhotoShop)을 쓴다.\n"
    )
    doc = L._doc("md:x", "police_manual", None, text, {})  # noqa: SLF001
    got = {c.answer: c.reason for c in CD.doc_doc_cands(doc, {"gloss"}, 0, judgment=False)}
    assert got == {"FBI": None, "VTS": "no_term", "FDS": "no_term"}, got


def test_line_wrapped_fragments():
    """쪽 줄바꿈에서 잘린 문장(PDF 한 줄이 한 문단 — AI Hub 019 판결문) — 잘린 뒤쪽에서 시작하는 문장의 수치·단서는 line_wrapped.
    같은 글이 온전한 문단이면 꼴이 생김(음성 대조)."""
    wrapped = "# 가상 판결\n\n상가임대차법이 적용되지 않으므로 이 사건 임대차기간이 만\n\n료한 후 임차인은 7일 이내에 신고하여야 한다. 다만, 급한 경우에는 그러하지 아니하다.\n"
    whole = "# 가상 판결\n\n상가임대차법이 적용되지 않으므로 이 사건 임대차기간이 만료한 후 임차인은 7일 이내에 신고하여야 한다. 다만, 급한 경우에는 그러하지 아니하다.\n"
    forms = {"value_cloze", "proviso"}
    for text, want in ((wrapped, "line_wrapped"), (whole, None)):
        doc = L._doc("md:w", "police_manual", None, text, {})  # noqa: SLF001
        got = {c.form: c.reason for c in CD.doc_doc_cands(doc, forms, 0, judgment=False)}
        assert got == {"value_cloze": want, "proviso": want}, (text, got)


def test_proviso_wrap_variants():
    """019 실데이터 꼴 — 목록 줄 자체가 잘림(「1. … 임원」 ⏎ 「, 직원 …」) · 바탕이 표지 조각뿐(「2) 다만, …」) · 괄호 안 「(다만, …」."""
    cases = [
        "1. 사업을 승계하여 계속하는 경우. 다만, 사업의 일부를 분리하여 당해 기업의 임원\n\n, 직원이 개시하는 경우는 제외한다.\n",
        "2) 다만, 피고인이 반성하고 있는 점은 유리한 정상으로 참작한다.\n",
        "위 금액을 지급하였다(다만, 일부는 공제하였다).\n",
    ]
    for body in cases:
        doc = L._doc("md:p", "police_manual", None, "# 가상 판결\n\n" + body, {})  # noqa: SLF001
        (c,) = [x for x in CD.doc_doc_cands(doc, {"proviso"}, 0, judgment=False)]
        assert c.reason in ("line_wrapped", "no_context"), (body, c.reason, c.question)


def test_doc_list_order_and_inline():
    """목록 — 번호가 1 부터 하나씩(끊기면 앞까지) · 첫 항목이 머리 문장에 붙음(list_inline) · 「삭제·생략」 항목(deleted) ·
    한글 목 표지는 가~하 열넷만(「거.」 줄은 목록이 아님 — 실데이터에서 표지 차례 계산이 멈춘 꼴)."""
    cases = {
        "확인할 사항은 다음과 같다.\n1. 장갑\n2. 덧신\n\n2.판단\n": ("1. 장갑\n2. 덧신", None),
        "다음 각 호의 사람은 벌한다.1.「형법」 위반자\n2.사기범\n3.횡령범\n": (None, "list_inline"),
        "다음 각 호의 사람은 벌한다.\n1.사기범\n2.~5.생략\n": (None, "deleted"),
        "확인할 사항은 다음과 같다.\n거. 첫째\n너. 둘째\n": (None, "list_size"),
    }
    for body, (ans, why) in cases.items():
        doc = L._doc("md:y", "police_manual", None, "# 가상 문서\n\n" + body, {})  # noqa: SLF001
        (c,) = [x for x in CD.doc_doc_cands(doc, {"list_items"}, 0, judgment=False)]
        assert c.reason == why, (body, c.reason)
        if ans is not None:
            assert c.answer == ans


def test_judgment_name_from_case_fields_r9():
    """회차 9(사람 결정 D2-0536 ②): AI Hub 판결류의 질문 머리 이름 = 문서 안 사건명 칸 — 첫 `# ` 머리줄의 번호(「판례 316312」·「[사건번호]」)는 쓰지 않음.
    115 = 원천 칸 사건명 · 019 = 판결문 머리(법원 줄 앞 줄 / 「(판례, 사건번호)」 줄) · 결정례 = 「사 건 …」 줄·「(전원재판부 …」 앞 줄 · 판례·법령·해석례 = 칸 없음."""
    d115 = L._doc(
        "aihub_115:prec:1",
        "aihub_115",
        "p115_precedent",
        "# 증여세부과처분취소 [84누613]\n\n본문.",
        {"사건명": "증여세부과처분취소"},
    )  # noqa: SLF001
    d019a = L._doc(  # noqa: SLF001
        "aihub_019:judgment:2014나1411", "aihub_019", "p019_judgment",
        "# [2014나1411]\n\n법제처 1 국가법령정보센터\n\n손해배상(기) (판례, 2014나1411)\n\n손해배상(기)\n\n광주고등법원, 2015. 2. 5., 2014나1411\n\n전문",
        {"file_stem": "2014나1411"},
    )  # fmt: skip
    d019b = L._doc(  # noqa: SLF001  여러 줄로 감긴 이름 + 잘린 「...」 → 이름 없음
        "aihub_019:judgment:2006노1833", "aihub_019", "p019_judgment",
        "# [2006노1833]\n\n법제처 1 국가법령정보센터\n\n특정범죄가중처벌등에관한법률위반(뇌물)... (판례, 2006노1833)\n\n특정범죄가중처벌등에관한법률위반(뇌물),특정경제범죄가중처벌등에관\n\n한법률위반(사기)\n\n서울고등법원, 2006. 12. 29., 2006노1833",
        {"file_stem": "2006노1833"},
    )  # fmt: skip
    ddec = L._doc(
        "aihub_admin:decision:1",
        "aihub_admin",
        "lawqa_decision",
        "# 결정례 1\n\n## 전문\n\n기소유예처분취소\n\n(전원재판부 2001.9.27.\n\n2001헌마373)\n\n【당 사 자】",
        {},
    )  # noqa: SLF001
    dprec = L._doc(
        "aihub_admin:prec:1",
        "aihub_admin",
        "lawqa_prec",
        "# 판례 102486\n\n## 판시사항\n\n가지급금 …",
        {"판례일련번호": "102486"},
    )  # noqa: SLF001
    got = {d["id"]: CD.judgment_name(d) for d in (d115, d019a, d019b, ddec, dprec)}
    assert got == {
        "aihub_115:prec:1": "증여세부과처분취소",
        "aihub_019:judgment:2014나1411": "손해배상(기)",
        "aihub_019:judgment:2006노1833": "",
        "aihub_admin:decision:1": "기소유예처분취소",
        "aihub_admin:prec:1": "",
    }, got
    # 이름 없는 판결류 문서의 꼴은 모두 no_title — 머리줄 번호(「판례 102486」)를 이름으로 쓰던 회차 8 규칙이 아님
    body = "# 판례 102486\n\n## 판례내용\n\n기망이란 상대방을 착오에 빠뜨리는 모든 행위를 말한다.\n"
    dp = L._doc("aihub_criminal:prec:2", "aihub_criminal", "lawqa_prec", body, {})  # noqa: SLF001
    cs = list(CD.doc_doc_cands(dp, {"definition"}, 0, judgment=True))
    assert [c.reason for c in cs] == ["no_title"], [(c.reason, c.question) for c in cs]
    # 음성 대조: 같은 문서를 판결류가 아니라고 하면 머리줄 번호가 이름이 됨(고친 규칙이 막는 것을 보임)
    cs2 = list(CD.doc_doc_cands(dp, {"definition"}, 0, judgment=False))
    print("음성 대조(판결류 이름 규칙 끔):", [c.question for c in cs2])
    assert cs2[0].reason is None and "「판례 102486」" in cs2[0].question


def test_judgment_name_more_header_forms_r9():
    """회차 9 data-engineer 검증 뒤: 019 「사 건 ⏎ <번호> <사건명>」·「<사건명>, 미간행」 꼴 · 결정례 사건명 뒤 같은 줄 당사자 칸 뗌 · 숫자로 시작하는 사건명."""
    t1 = "# [2009가단69278]\n\n부산지방법원 2010.5.13.선고 2009가단69278 판결\n\n건물철거등\n\n사 건\n\n2009가단69278 건물철거 등"
    t2 = "# [2005나48392]\n\n서울고등법원 2006. 3. 15. 선고 2005나48392 판결\n\n손해배상(지), 미간행\n\n전문"
    assert CD._name_019(t1, "2009가단69278") == "건물철거 등"  # noqa: SLF001
    assert CD._name_019(t2, "2005나48392") == "손해배상(지)"  # noqa: SLF001
    d1 = "# 결정례 1\n\n## 전문\n\n사 건 2003헌마1 산지관리법 시행령 제1조 위헌확인 청 구 인 이 ○ 자\n"
    d2 = "# 결정례 2\n\n## 전문\n\n사건 89헌마281 1980년해직공무원의보상등에관한특별조치법에 대한 헌법소원\n"
    assert CD._name_decision(d1) == "산지관리법 시행령 제1조 위헌확인"  # noqa: SLF001
    assert CD._name_decision(d2) == "1980년해직공무원의보상등에관한특별조치법에 대한 헌법소원"  # noqa: SLF001
