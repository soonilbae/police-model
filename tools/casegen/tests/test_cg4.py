# SPDX-License-Identifier: Apache-2.0
"""구현 회차 CG4 최소 자기 시험(가짜 끝점·원격 0) — 사람 결정 D2-0602 「판결 범죄사실은 응답에 인용하지 않음」.

① 구조: 범죄사실 절 문장에는 `[J…]` 번호를 주지 않음(문항 칸 원천에 범죄사실 문장이 없음).
② 검사: `cg.k5_basis` 가 범죄사실 절 구간의 `judgment` 근거를 탈락으로(음성 대조) — 법령의 적용·판단 문장은 통과(양성 대조).
③ 종단: 가짜 끝점 generate 레코드의 근거에 범죄사실 구간이 0 · 레코드 근거를 범죄사실 문장으로 바꿔치면 사후 검사가 잡음.
계약·골든·음성 대조 전수는 test-engineer 몫."""

from __future__ import annotations

from pathlib import Path

import casegen_testlib as L
from pmodel_casegen import _frame as F
from pmodel_casegen import casecheck as CC
from pmodel_casegen import cgreq as RQ
from pmodel_casegen import cgtypes as T
from pmodel_casegen import checks as CK
from pmodel_casegen import judgment as J


def _fraud_view() -> J.JudgmentView:
    row = next(r for r in L.judgment_rows() if r["id"] == "prec:900001")
    return J.JudgmentView.of(row)


def test_facts_sentences_get_no_judgment_label():
    v = _fraud_view()
    fs = T.facts_span(v)
    assert fs is not None and v.facts is not None
    js = T.judgment_sents(v)
    assert js, "법령의 적용·판단 절 문장은 번호를 받음"
    assert all(not T.in_facts(fs, s.start, s.end) for s in js)
    assert [s.label for s in js] == [f"J{i}" for i in range(1, len(js) + 1)], (
        "번호는 1 부터 빈틈 없이"
    )
    # 범죄사실 문장 하나하나가 번호 붙은 원천 블록에 없음
    block = T.numbered(js)
    for a, b in T.split_spans(v.text, *fs):
        assert v.text[a:b] not in block


def _view(fs: tuple[int, int], doc_id: str = "prec:900001") -> CC.CaseView:
    marks = {"facts_span": {"doc_id": doc_id, "start": fs[0], "end": fs[1]}}
    return CC.CaseView((("수사보고", "피의자가 돈을 받았다."),), (), (), (), marks)


def _q(ev: CC.Evidence) -> CC.Question:
    return CC.Question("Q1", "evidence_eval", "물음", (), "", (ev,), "풀이", answer_kind="choice")


def test_k5_basis_rejects_facts_evidence_and_keeps_application():
    v = _fraud_view()
    fs = T.facts_span(v)
    assert fs is not None
    a, b = T.split_spans(v.text, *fs)[0]
    src = {v.doc_id: v.text}
    bad = CC.Evidence("judgment", v.doc_id, a, b, v.text[a:b])
    hits = CC.k5_basis(_view(fs), _q(bad), src)
    assert [h.check for h in hits] == ["cg.k5_basis"], hits
    assert "범죄사실" in hits[0].detail
    # 범죄사실 절에 한 글자만 걸쳐도 탈락(구간 겹침)
    edge = CC.Evidence("judgment", v.doc_id, fs[1] - 1, fs[1] + 3, v.text[fs[1] - 1 : fs[1] + 3])
    assert CC.k5_basis(_view(fs), _q(edge), src)
    # 양성 대조: 법령의 적용 문장 · 범죄사실 표지가 없는 옛 뷰는 통과
    j1 = T.judgment_sents(v)[0]
    ok = CC.Evidence("judgment", v.doc_id, j1.start, j1.end, j1.text)
    assert CC.k5_basis(_view(fs), _q(ok), src) == []
    no_marks = CC.CaseView((), (), (), (), {})
    assert CC.k5_basis(no_marks, _q(bad), src) == []
    # 다른 문서(법령)의 같은 좌표는 범죄사실이 아님
    other = CC.Evidence("law", "law:x", a, b, "가" * (b - a))
    assert CC.k5_basis(_view(fs), _q(other), {"law:x": "가" * (b + 5)}) == []


def _gen(tmp: Path, knobs=None):
    out = tmp / "out"
    out.mkdir(parents=True, exist_ok=True)
    files = L.make_files(tmp)
    ins = L.standard_inputs(out)
    p = L.params(*ins, files, min_facts_chars=120)
    rc, _st, log = L.run("generate", p, out, tmp / "run", cwd=tmp, knobs=knobs)
    assert rc == 0, log[-3000:]
    return out, L.art_dir(out, "casegen", "casegen-pilot")


def test_generate_records_never_cite_facts_and_tamper_is_caught(tmp_path, monkeypatch):
    out, d = _gen(tmp_path)
    recs = L.rows(d, "records")
    assert recs
    views = {r["id"]: J.JudgmentView.of(r) for r in L.judgment_rows()}
    n_judgment = 0
    for r in recs:
        for e in r["meta"]["case"]["evidence"]:
            if e["source"] != "judgment":
                continue
            n_judgment += 1
            v = views[e["doc_id"]]
            assert not T.in_facts(T.facts_span(v), e["start"], e["end"]), (r["id"], e)
            # 응답(assistant)에 범죄사실 문장이 그대로 실리지 않음
            for a, b in T.split_spans(v.text, *T.facts_span(v)):  # type: ignore[misc]
                assert v.text[a:b] not in r["messages"][1]["content"], (r["id"], v.text[a:b])
    assert n_judgment > 0, "판결 근거(법령의 적용·판단)는 여전히 쓰임 — 시험이 빈 집합을 재지 않게"
    monkeypatch.chdir(tmp_path)
    assert CK.postcheck(d, out=out) == []
    # 음성 대조: 첫 판결 근거를 그 판결의 범죄사실 첫 문장으로 바꿔치기(인용 글도 원천과 같게) → 사후 검사가 잡음
    tampered = [dict(r) for r in recs]
    for r in tampered:
        ev = r["meta"]["case"]["evidence"]
        k = next((i for i, e in enumerate(ev) if e["source"] == "judgment"), None)
        if k is None:
            continue
        v = views[ev[k]["doc_id"]]
        a, b = T.split_spans(v.text, *T.facts_span(v))[0]  # type: ignore[misc]
        ev[k] = {**ev[k], "start": a, "end": b, "quote": v.text[a:b]}
        break
    for sh in F.shard_paths(d / "records"):
        sh.unlink()
    F.write_sharded(d / "records", tampered)
    got = CK.postcheck(d, out=out)
    assert any(
        x.item == "cg.recheck" and "cg.k5_basis" in x.message and "범죄사실" in x.message
        for x in got
    ), got


def test_judge_sees_facts_unnumbered_but_questions_cell_does_not():
    v = _fraud_view()
    js = T.judgment_sents(v)
    u = T.CaseUnit(
        id=v.doc_id,
        sha256="x",
        text="\n".join([v.body(v.facts), *(s.text for s in js)]),
        sents=tuple(js),
        facts=v.body(v.facts),
        facts_span=T.facts_span(v),
    )
    blk = RQ.source_block(u)
    first_fact = v.text[slice(*T.split_spans(v.text, *T.facts_span(v))[0])]  # type: ignore[misc]
    assert first_fact not in blk, "문항 칸 원천 블록에 범죄사실이 없음"
    assert first_fact in u.text, "판정 칸 인용 재대조 원천에는 범죄사실이 있음(번호 없이)"


def test_judge_quotes_from_facts_are_not_carried_into_records(tmp_path, monkeypatch):
    """판정 칸은 범죄사실을 보고 인용할 수 있지만, 그 인용은 레코드 meta.gen.judge.quotes 에 싣지 않음(data-engineer 검증 — CG4)."""
    out, d = _gen(tmp_path, knobs={"judge": "pass_quote_facts"})
    recs = L.rows(d, "records")
    assert recs
    views = {r["id"]: J.JudgmentView.of(r) for r in L.judgment_rows()}
    kept = 0
    for r in recs:
        v = views[r["meta"]["case"]["source_doc_id"]]
        for x in r["meta"]["gen"]["judge"]["quotes"]:
            assert not T.quote_in_facts(v.body(v.facts), x["quote"]), (r["id"], x)
            kept += 1
    assert kept >= len(recs), "범죄사실 밖 인용(법령의 적용·조문)은 그대로 실림"
    monkeypatch.chdir(tmp_path)
    assert CK.postcheck(d, out=out) == []
    # 음성 대조: 범죄사실 첫 문장을 판정 인용으로 끼워 넣으면 사후 검사가 잡음
    tampered = [dict(r) for r in recs]
    v = views[tampered[0]["meta"]["case"]["source_doc_id"]]
    a, b = T.split_spans(v.text, *T.facts_span(v))[0]  # type: ignore[misc]
    tampered[0]["meta"]["gen"]["judge"]["quotes"].append({"claim": "사실", "quote": v.text[a:b]})
    for sh in F.shard_paths(d / "records"):
        sh.unlink()
    F.write_sharded(d / "records", tampered)
    got = CK.postcheck(d, out=out)
    assert any(x.item == "cg.recheck" and "judge.quotes" in x.message for x in got), got
