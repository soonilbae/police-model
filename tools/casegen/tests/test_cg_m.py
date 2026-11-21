# SPDX-License-Identifier: Apache-2.0
"""계약 질문 M (b) 최소 자기 시험(가짜 끝점·원격 0) — 조율자 선택 D2-0609.

판결의 판단 절 문장(J)이 범죄사실의 원천 날짜·원천 지명·기관명을 다시 적으면 그 문장을 근거로 쓴 풀이는
`cg.k5_basis` 탈락 — 생성 중(C1)과 generate 사후 검사(`cg.recheck`)가 같은 순수 함수(`casecheck.source_fact_leak`)를 씀.
계약·골든·음성 대조 전수는 test-engineer 몫."""

from __future__ import annotations

from pathlib import Path

import casegen_testlib as L
from pmodel_casegen import _frame as F
from pmodel_casegen import casecheck as CC
from pmodel_casegen import checks as CK
from pmodel_casegen import skeleton as SK

#: 판단 절 둘째 문장이 범죄사실의 원천 날짜(2015. 3. 2.)를 다시 적음 — 가짜 끝점은 첫 J 문장만 인용하므로 생성은 통과
LEAK_SENT = "피고인은 2015. 3. 2. 식당에서 피해자를 만나 돈을 받은 사실 자체는 인정하였다."


def _rows() -> list[dict]:
    rows = L.judgment_rows()
    rows[0] = L.judgment(
        "prec:900001",
        "사기",
        L.FRAUD_FACTS,
        "1. 범죄사실에 대한 해당법조\n\n형법 제347조 제1항, 제30조\n\n1. 누범가중\n\n형법 제35조\n\n1. 경합범가중\n\n형법 제37조 전단",
        judge_section="피고인은 돈을 갚으려 했다고 주장하나, 피고인의 당시 재산 상태에 비추어 받아들이지 않는다. "
        + LEAK_SENT,
        decided=20160520,
    )
    return rows


def _marks() -> dict:
    return {
        "fact_dates": ["2015-03-02", "2015-04-10"],
        "source_places": ["서초구", "서초경찰서"],
    }


def test_source_fact_leak_finds_dates_and_institutions_only():
    m = _marks()
    assert CC.source_fact_leak("피고인은 2015. 3. 2. 피해자를 만났다.", m) == ["2015.3.2."]
    assert CC.source_fact_leak("2015년 4월경 돈을 받았다.", m) == ["2015.4."], "연월만 맞아도"
    assert CC.source_fact_leak("서초경찰서에서 조사를 받았다.", m) == ["서초경찰서"]
    assert CC.source_fact_leak("서울특별시 서초구에 있는 식당", m) == ["서초구"]
    # 양성 대조: 다른 날짜 · 선례 사건번호 · 더 긴 낱말의 꼬리 · 법리 문장
    assert CC.source_fact_leak("대법원 2005. 4. 15. 선고 2004도7977 판결 참조", m) == []
    assert CC.source_fact_leak("남서초구역", m) == []
    assert CC.source_fact_leak("기망행위로 재물을 교부받은 이상 사기죄가 성립한다.", m) == []
    assert CC.source_fact_leak("2015. 3. 2.", {}) == [], "표지가 없는 옛 뷰는 통과"


def test_place_org_tokens_keeps_places_and_institutions_only():
    regions = (("서울특별시", "서초구"), ("부산광역시", "중구"))
    toks = [
        "서초구",
        "서울",
        "서초경찰서",
        "신한은행",
        "권선구",
        "매산로",
        "중구",
        "주식",
        "자금",
        "유상증자",
        "5억",
        "2016고단9999",
        "사거리",
        "지역구",
        "역시",
        "은행",
    ]
    assert SK.place_org_tokens(toks, regions) == sorted(
        ["서초구", "서울", "서초경찰서", "신한은행", "권선구", "매산로", "중구"]
    )


def _q(ev: CC.Evidence) -> CC.Question:
    return CC.Question("Q1", "evidence_eval", "물음", (), "", (ev,), "풀이", answer_kind="choice")


def test_k5_basis_rejects_judgment_sentence_restating_source_facts():
    v = CC.CaseView((("수사보고", "피의자가 돈을 받았다."),), (), (), (), _marks())
    txt = "가. " + LEAK_SENT + " 나. 기망행위로 재물을 교부받은 이상 사기죄가 성립한다."
    a = txt.index(LEAK_SENT)
    src = {"prec:1": txt}
    bad = CC.Evidence("judgment", "prec:1", a, a + len(LEAK_SENT), LEAK_SENT)
    hits = CC.k5_basis(v, _q(bad), src)
    assert [h.check for h in hits] == ["cg.k5_basis"], hits
    assert "원천 사실 조각" in hits[0].detail and "2015.3.2." in hits[0].detail
    ok_s = "기망행위로 재물을 교부받은 이상 사기죄가 성립한다."
    b = txt.index(ok_s)
    ok = CC.Evidence("judgment", "prec:1", b, b + len(ok_s), ok_s)
    assert CC.k5_basis(v, _q(ok), src) == []
    # 기록 문장(R)은 이 규칙 밖(기록 날짜는 이동 뒤 값 — cg.k8_changes 가 봄)
    rec = CC.Evidence("record", "record:1", 0, 4, "피의자가")
    assert CC.k5_basis(v, _q(rec), None) == []


def _gen(tmp: Path):
    out = tmp / "out"
    out.mkdir(parents=True, exist_ok=True)
    files = L.make_files(tmp)
    ins = L.standard_inputs(out, jrows=_rows())
    p = L.params(*ins, files, min_facts_chars=120)
    rc, _st, log = L.run("generate", p, out, tmp / "run", cwd=tmp)
    assert rc == 0, log[-3000:]
    return out, L.art_dir(out, "casegen", "casegen-pilot")


def test_generate_then_tamper_to_leaking_judgment_sentence_is_caught(tmp_path, monkeypatch):
    out, d = _gen(tmp_path)
    recs = L.rows(d, "records")
    assert recs
    target = next(
        (
            r
            for r in recs
            if r["meta"]["case"]["source_doc_id"] == "prec:900001"
            and any(e["source"] == "judgment" for e in r["meta"]["case"]["evidence"])
        ),
        None,
    )
    assert target is not None, "사기 자리 레코드가 판결 근거를 씀 — 시험이 빈 집합을 재지 않게"
    for r in recs:
        for e in r["meta"]["case"]["evidence"]:
            if e["source"] == "judgment":
                assert LEAK_SENT not in e["quote"], (r["id"], e)
    monkeypatch.chdir(tmp_path)
    assert CK.postcheck(d, out=out) == []
    # 음성 대조: 사기 자리 레코드의 첫 판결 근거를 원천 날짜를 다시 적은 판단 문장으로 바꿔치기(인용 글은 원천과 같게)
    text = next(x["text"] for x in _rows() if x["id"] == "prec:900001")
    a = text.index(LEAK_SENT)
    tampered = [dict(r) for r in recs]
    for r in tampered:
        if r["id"] != target["id"]:
            continue
        ev = r["meta"]["case"]["evidence"]
        k = next(i for i, e in enumerate(ev) if e["source"] == "judgment")
        ev[k] = {**ev[k], "start": a, "end": a + len(LEAK_SENT), "quote": LEAK_SENT}
    for sh in F.shard_paths(d / "records"):
        sh.unlink()
    F.write_sharded(d / "records", tampered)
    got = CK.postcheck(d, out=out)
    assert any(
        x.item == "cg.recheck" and "cg.k5_basis" in x.message and "원천 사실 조각" in x.message
        for x in got
    ), got
