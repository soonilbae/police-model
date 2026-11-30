# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭, 음성 대조 출력 증거
"""trainset 구현 회차 7 자기 시험(최소) — cpt(계약 판 2 §19 — CPT 규칙 문답, 법령·행정규칙 꼴) · 판 1 명령의 계약 판 고정.

계약 수용 시험(TS-22~27 정식 판)·골든·음성 대조 묶음은 test-engineer 몫. 여기는 끝 조건을 스스로 확인하는 최소 묶음(음성 대조 포함).
합성 fixture 는 `trainset_cptfix.py`(가상 법령 — 실데이터 없음).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import pytest
import trainset_cptfix as X
import trainset_testlib as L
from pmodel_trainset import _frame as F
from pmodel_trainset import checks as C
from pmodel_trainset import cli
from pmodel_trainset import cpt as CP
from pmodel_trainset import cptcmd as CC
from pmodel_trainset import cptforms as CF
from pmodel_trainset import doctasks as D
from pmodel_trainset import nearhash as NH
from pmodel_trainset import prepview as PV
from pmodel_trainset._vendor import manifest as M
from pmodel_trainset.params import CptParams

#: 판 1 fixture(trainset_testlib.make_world)의 build 산출 content_id — 판 2 코드 전 커밋(b122d9f)의 코드로 잰 값(TS-27 의 기준).
#: fixture 를 바꾸면 이 값도 그 커밋 코드로 다시 재야 함(판 2 코드로 재면 회귀 시험이 아님)
V1_BUILD_LAW = {
    "sft": "merkle:sha256:031b4d4b58072c77a9af7afbcb4f0aad824d06fe9f2e76486c03690e0a845974",
    "rl": "merkle:sha256:82c48dd646beb436ae6fdc1c1e4a593a5f16925b63e6f50235712043f516194c",
    "pref": "merkle:sha256:afc4e9616a050e6a2ece406e80e4c0419f11db8f7e7c0c25ff89080d7299d5a1",
}
V1_VERIFIERS = "merkle:sha256:d69f9a41842a30ddd649d446ec68cd60fdcef0ac7c2eb0897028ffaaa0e1c5d9"


@pytest.fixture(scope="module")
def wc(tmp_path_factory):
    out = tmp_path_factory.mktemp("cpt") / "output"
    w = X.make_world(out)
    rc, st, log = L.run("cpt", w["params"], out, out.parent / "run-cpt")
    assert rc == 0, log
    return out, w, st, X.records(out, st["cptqa"])


def _ctx(out: Path, params: dict) -> CC.CptCtx:
    return CC.build_ctx(CptParams.model_validate(params), out)


def _text(w: dict, did: str) -> str:
    return next(d["text"] for d in w["docs"] if d["id"] == did)


# ───────────────────────────── 실행·사후 검사 ─────────────────────────────


def test_cpt_runs_with_every_law_form(wc):
    out, _w, st, rows = wc
    forms = Counter(r["qa"]["form"] for r in rows)
    assert set(forms) == set(CF.LAW_FORMS), forms
    m = json.loads((out / st["cptqa"] / "measures.json").read_text())
    cpt = m["trainset.cpt"]
    assert cpt["records"] == len(rows)
    assert cpt["judged_task_like"] == forms["article_number"]
    assert cpt["structural_2hop"] == forms["cross_ref_title"]
    assert cpt["nonjudged_forms_with_records"] == 9 and cpt["nonjudged_forms_at_least_4"] is True
    assert not F.ledger_closure_problems(m["trainset.ledger"])
    man = M.read_manifest(out / st["cptqa"])
    assert man["contract_version"] == 2 and man["type"] == "cpt_qa_jsonl"
    rc = M.read_resolved_config(out / st["cptqa"] / M.RESOLVED_CONFIG_NAME)["body"]
    assert rc["contract_version"] == 2 and rc["command"] == "cpt"
    assert {p["role"] for p in man["parents"]} == {
        "clean",
        "chunks",
        "marks",
        "registry",
        "blocklist",
    }
    assert not C.postcheck(out / st["cptqa"], out=out)


def test_deterministic_same_content(wc, tmp_path):
    """같은 입력을 새 출력 루트에 다시 지으면 같은 content_id(결정성)."""
    out, _w, st, _rows = wc
    out2 = tmp_path / "output"
    w2 = X.make_world(out2)
    rc, st2, log = L.run("cpt", w2["params"], out2, tmp_path / "run")
    assert rc == 0, log
    assert (
        M.read_manifest(out / st["cptqa"])["content_id"]
        == M.read_manifest(out2 / st2["cptqa"])["content_id"]
    )


# ───────────────────────────── TS-22 꼴 표지 ─────────────────────────────


def test_ts22_flags_follow_form_table(wc):
    _out, _w, _st, rows = wc
    for r in rows:
        j, h = CF.CPT_FORMS_V1[r["qa"]["form"]]
        assert r["flags"] == {"judged_task_like": j, "structural_2hop": h, "model_generated": False}
    assert not CC.flags_problems(rows)
    # 음성 대조: 한 레코드의 표지를 꼴 표와 다르게 → 잡힘
    bad = json.loads(json.dumps(rows))
    i = next(k for k, r in enumerate(bad) if r["qa"]["form"] == "cross_ref")
    bad[i]["flags"]["judged_task_like"] = True
    got = CC.flags_problems(bad)
    print("음성 대조 TS-22:", got)
    assert got


# ───────────────────────────── TS-23 정답 다시 짓기 ─────────────────────────────


def _by(rows, form, did=X.C1_ID):
    return [r for r in rows if r["qa"]["form"] == form and r["meta"]["source_doc_id"] == did]


def test_ts23_answers_from_rules(wc):
    _out, w, _st, rows = wc
    t = _text(w, X.C1_ID)
    (d,) = _by(rows, "definition")
    assert d["qa"]["answer"] == "보관물을 맡은 공무원" and "보관자" in d["qa"]["question"]
    (dr,) = _by(rows, "definition_reverse")
    assert dr["qa"]["answer"] == "보관자"
    # 같은 문서에 정의가 둘인 「보관물」은 정·역방향 모두 없음(ambiguous)
    assert not [r for r in rows if "「보관물」의 뜻" in r["qa"]["question"]]
    (p,) = _by(rows, "proviso")
    assert (
        p["qa"]["answer"]
        == "천재지변이 있는 경우에는 그 사유가 끝난 날부터 7일 이내에 신고할 수 있다"
    )
    assert "제3조제1항" in p["qa"]["question"]
    (li,) = _by(rows, "list_items")
    assert li["qa"]["answer"].split("\n") == [
        "1. 보관 기간이 끝난 경우",
        "2. 보관물이 훼손된 경우",
        "3. 소유자가 소유권을 포기한 경우",
    ]
    (xr,) = _by(rows, "cross_ref")
    assert (xr["meta"]["unit_key"], xr["qa"]["answer"]) == ("제7조", "제4조")
    (xt,) = _by(rows, "cross_ref_title")
    assert xt["qa"]["answer"] == "처분의 사유(제4조)" and xt["flags"]["structural_2hop"] is True
    for r in rows:
        ev = r["qa"]["evidence"]
        if r["meta"]["source_doc_id"] == X.C1_ID:
            assert t[ev["start"] : ev["end"]] == ev["text"]
        if "target" in r["qa"] and r["qa"]["form"] == "value_cloze":
            tg = r["qa"]["target"]
            src = _text(w, r["meta"]["source_doc_id"])
            assert src[tg["start"] : tg["end"]] == r["qa"]["answer"]


def test_ts23_negative_greedy_definition(monkeypatch):
    """음성 대조: 정의 정규식이 「말한다」까지 먹게 한 판 → 정답이 달라짐(다시 짓기 대조가 잡는 차이)."""
    doc = X.c1_doc()
    good = {c.answer for c in CF.law_doc_cands(doc, {"definition"}, 0) if c.reason is None}
    monkeypatch.setattr(
        CF,
        "DEFINITION",
        re.compile(
            r"[\"“](?P<term>[^\"“”\n]{1,30})[\"”]\s*(?:이)?(?:란|라\s*함은)\s+(?P<phrase>[^\n]+?(?:을|를)\s*말한다)"
        ),
    )
    bad = {c.answer for c in CF.law_doc_cands(doc, {"definition"}, 0) if c.reason is None}
    print("음성 대조 TS-23:", good, "→", bad)
    assert good != bad


# ───────────────────────────── TS-24 참거짓 ─────────────────────────────


def _diff_span(a: str, b: str) -> tuple[int, int, int]:
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    j = 0
    while j < min(len(a), len(b)) - i and a[-1 - j] == b[-1 - j]:
        j += 1
    return i, len(a) - j, len(b) - j


def test_ts24_truefalse_one_place(wc):
    _out, _w, _st, rows = wc
    tf = [r for r in rows if r["qa"]["form"] == "value_truefalse"]
    assert tf
    for r in tf:
        stmt = r["qa"]["question"].split("\n", 1)[1]
        ev = r["qa"]["evidence"]
        if r["qa"]["answer"] == CF.TRUE:
            assert stmt == ev["text"]
            continue
        assert r["qa"]["answer"] == CF.FALSE and stmt != ev["text"]
        a0, a1, _b1 = _diff_span(ev["text"], stmt)
        tg = r["qa"]["target"]
        # 다른 자리 하나 = target(근거 좌표) 안
        assert ev["start"] + a0 >= tg["start"] and ev["start"] + a1 <= tg["end"], (r["id"], stmt)


def test_ts24_truth_balanced_and_collision():
    """참·거짓 판은 자리 열쇠 해시 짝홀(1:1 근처) · 바꾼 값이 같은 조 본문에 있으면 그 거짓 진술은 버림(tf_collision)."""
    arts = [
        (
            f"제{i}조",
            f"가상 조항 {i}",
            f"관청은 신청을 받은 날부터 {i + 1}일 이내에 처리하여야 한다.",
        )
        for i in range(1, 201)
    ]
    doc = L._doc("law:T1", "law", "law_main", L.law_text(arts), {"법령명_한글": "가상처리법"})  # noqa: SLF001
    cs = [c for c in CF.law_doc_cands(doc, {"value_truefalse"}, 0)]
    n_t = sum(c.truth == "t" for c in cs)
    assert 0.4 < n_t / len(cs) < 0.6, n_t
    # 충돌: 바꿀 수 있는 값(경계어 「30일 이상」·같은 문서 수치 60일·15일·×2 = 60일·÷2 = 15일)이 모두 같은 조 본문에 있어 거짓 진술을 못 지음
    body = "관청은 신청을 받은 날부터 30일 이내 처리하여야 한다. 신청인은 30일 이상 기다린 경우 60일 이내 또는 15일 이내 이의를 낼 수 있다."
    doc2 = L._doc(
        "law:T2",
        "law",
        "law_main",
        L.law_text([("제1조", "처리", body)]),
        {"법령명_한글": "가상법"},
    )  # noqa: SLF001
    first = doc2["text"].index("30일 이내")
    got: Counter[tuple[str | None, str | None]] = Counter()
    for seed in range(12):
        got.update(
            (c.truth, c.reason)
            for c in CF.law_doc_cands(doc2, {"value_truefalse"}, seed)
            if c.ev[0] <= first < c.ev[1] and c.reason != "duplicate_qa"
        )
    print("충돌 판정(첫 자리):", got)
    assert got[("f", "tf_collision")] > 0 and got[("f", None)] == 0


# ───────────────────────────── TS-25 붙일 자리 ─────────────────────────────


def test_ts25_attach_chunk_holds_end(wc):
    out, w, _st, rows = wc
    ctx = _ctx(out, w["params"])
    assert not CC.attach_problems(rows, ctx.ld.chunks.dir)
    chs = ctx.cin.chunks
    crossing = []
    for r in rows:
        at = r["attach"]["at"]
        c = next(x for x in chs[r["meta"]["source_doc_id"]] if x.id == r["attach"]["chunk_id"])
        assert c.start < at <= c.end and c.sha256 == r["attach"]["chunk_sha256"]
        ev = r["qa"]["evidence"]
        if CP.chunk_of_start(chs[r["meta"]["source_doc_id"]], ev["start"]) is not c:
            crossing.append(r)
    assert crossing, "조각 경계에 걸친 근거가 fixture 에 있어야 함"
    # 음성 대조: 근거 시작 자리로 조각을 고른 판 → 경계에 걸친 근거에서 사후 검사가 잡음
    bad = json.loads(json.dumps(rows))
    for r in bad:
        ev = r["qa"]["evidence"]
        c = CP.chunk_of_start(chs[r["meta"]["source_doc_id"]], ev["start"])
        r["attach"]["chunk_id"], r["attach"]["chunk_sha256"] = c.id, c.sha256
    got = CC.attach_problems(bad, ctx.ld.chunks.dir)
    print("음성 대조 TS-25:", len(crossing), got[:2])
    assert len(got) >= len(crossing)


def test_ts25_chunks_of_other_clean_rejected(wc, tmp_path):
    out, w, _st, _rows = wc
    p = dict(w["params"], chunks=w["chunks_other"])
    f = C.precheck("cpt", p, out)
    assert any(x.item == "inputs.chunks_of_clean" and x.error == "input_invalid" for x in f), f


# ───────────────────────────── TS-26 경계 ─────────────────────────────


def test_ts26_held_and_2hop_and_title_key(wc):
    out, w, _st, rows = wc
    c1 = [r for r in rows if r["meta"]["source_doc_id"] == X.C1_ID]
    units = {r["meta"]["unit_key"] for r in c1}
    wrong = D.held_wrong_of(X.C1_ID, _text(w, X.C1_ID), {X.HELD_C1})
    assert X.HELD_C1 not in units and not (wrong & units), (units, wrong)
    # 준용 대상이 보존 조(제5조)인 제9조의 준용 꼴 없음 · 제7조(대상 제4조)는 있음
    xr = {
        (r["qa"]["form"], r["meta"]["unit_key"])
        for r in c1
        if r["qa"]["form"].startswith("cross_ref")
    }
    assert xr == {("cross_ref", "제7조"), ("cross_ref_title", "제7조")}
    # 제목 열쇠 (수수료, 제8조) — 조문 번호뿐 아니라 제목 있는 모든 꼴이 빠짐
    assert not [r for r in c1 if r["meta"]["unit_key"] == X.BLOCKED_TITLE[1]]
    m = json.loads((out / _st["cptqa"] / "measures.json").read_text())
    bt = m["trainset.boundary"]["by_task"]
    assert bt["article_title"]["blocklist"] == 1 and bt["value_cloze"]["blocklist"] == 1


def test_ts26_negative_controls(wc, monkeypatch):
    """음성 대조: 대상 조 대조를 끈 판 → 보존 조를 준용하는 꼴이 나옴 · 제목 열쇠를 조문 번호에만 거는 판 → 다른 꼴이 나옴."""
    out, w, _st, _rows = wc
    ctx = _ctx(out, w["params"])
    orig = CF._cross_ref  # noqa: SLF001

    def no_target(*a, **k):
        for c in orig(*a, **k):
            c.also_units = ()
            yield c

    monkeypatch.setattr(CF, "_cross_ref", no_target)
    got = CC.build_of(ctx).records
    leak = [
        r
        for r in got
        if r["qa"]["form"].startswith("cross_ref") and r["meta"]["unit_key"] == "제9조"
    ]
    print("음성 대조 TS-26 대상 조:", [r["id"] for r in leak])
    assert leak
    monkeypatch.setattr(CF, "_cross_ref", orig)

    def keys_only_t9(question, answer, title, unit_key):
        return [NH.key_question(question), NH.key_question_answer(question, answer)] + (
            [NH.key_title_answer(title, unit_key)]
            if title and unit_key and question.endswith("조문은 무엇입니까?")
            else []
        )

    monkeypatch.setattr(CP, "block_keys", keys_only_t9)
    got = CC.build_of(_ctx(out, w["params"])).records
    leak = [
        r
        for r in got
        if r["meta"]["source_doc_id"] == X.C1_ID and r["meta"]["unit_key"] == X.BLOCKED_TITLE[1]
    ]
    print("음성 대조 TS-26 제목 열쇠:", [r["id"] for r in leak])
    assert leak and all(r["qa"]["form"] != "article_number" for r in leak)


# ───────────────────────────── TS-27 판 1 회귀 ─────────────────────────────


def test_ts27_v1_commands_keep_contract_v1(tmp_path):
    out = tmp_path / "output"
    p = L.make_world(out)
    rc, st, log = L.run("build", p["law"], out, tmp_path / "run-law")
    assert rc == 0, log
    for role, want in V1_BUILD_LAW.items():
        man = M.read_manifest(out / st[role])
        assert man["content_id"] == want, role
        assert man["contract_version"] == 1
        assert (
            M.read_resolved_config(out / st[role] / M.RESOLVED_CONFIG_NAME)["body"][
                "contract_version"
            ]
            == 1
        )
    rc, st, log = L.run("verifiers", {}, out, tmp_path / "run-v")
    assert rc == 0, log
    assert M.read_manifest(out / st["bundle"])["content_id"] == V1_VERIFIERS


def test_ts27_negative_unfrozen_changes_content_id(tmp_path):
    """음성 대조: 판 1 명령이 판 2 를 적는 판(frozen 을 벗긴 함수) → content_id 가 달라짐."""
    out = tmp_path / "output"
    L.make_world(out)
    res = cli.run_verifiers.__wrapped__(raw={}, out=out, bundle={}, argv=["t"], t0=0.0)
    man = M.read_manifest(out / res["bundle"])
    print("음성 대조 TS-27:", man["contract_version"], man["content_id"][-64:][:12])
    assert man["contract_version"] == F.CONTRACT_VERSION == 6 and man["content_id"] != V1_VERIFIERS
    assert F.CONTRACT_VERSION == 6  # 감싼 명령이 끝나면 틀의 판은 지금 판(판 6 — TS-general)으로 돌아옴
    res = cli.run_verifiers(raw={}, out=tmp_path / "o2", bundle={}, argv=["t"], t0=0.0)
    assert F.CONTRACT_VERSION == 6


# ───────────────────────────── 파라미터 ─────────────────────────────


def test_forms_params(wc):
    out, w, _st, _rows = wc
    f = C.precheck("cpt", dict(w["params"], forms=[]), out)
    assert any(x.error == "param_value_missing" for x in f), f
    f = C.precheck("cpt", {k: v for k, v in w["params"].items() if k != "forms"}, out)
    assert any(x.error == "param_value_missing" for x in f), f
    f = C.precheck("cpt", dict(w["params"], forms=["case_name"]), out)
    assert any(x.error == "param_invalid" and "case_name" in x.message for x in f), f
    f = C.precheck("cpt", dict(w["params"], tasks=["article_number"]), out)
    assert any(x.error == "param_invalid" for x in f), f
    assert not C.precheck("cpt", w["params"], out)


# ───────────────────────────── B5 이음매 ─────────────────────────────


def test_seams_match_prepview_cut():
    """지운 구간 → 뷰 글 이음매: prepview cut_spans 의 합침과 같고, 원문·뷰 글 차이(difflib — 대체 경로)와도 같음."""
    orig = "".join(
        chr(0xAC00 + 7 * i) for i in range(40)
    )  # 겹치는 글이 없는 원문(difflib 대체 경로가 같은 답을 내는 경우)
    spans = [(5, 10), (8, 12), (20, 25)]
    view = PV.cut_spans(orig, spans)
    got = CC.seams(spans)
    assert got == [5, 13]
    assert got == CP.cut_points(orig, view)


def test_duplicate_article_key_ids_distinct():
    """같은 조 열쇠가 둘인 문서(행정규칙 실데이터에서 나옴) — 제목·번호 꼴은 조마다 다른 id(duplicate_key 로 빠짐), 문장 꼴은 짓지 않음."""
    arts = [
        *X.C1_ARTS[2:6],
        (
            "제5조",
            "다른 조",
            "관청은 30일 이내에 알려야 한다. 다만, 급한 경우에는 그러하지 아니하다.",
        ),
    ]
    doc = L._doc("law:D1", "law", "law_main", L.law_text(arts), {"법령명_한글": "가상중복법"})  # noqa: SLF001
    cs = list(CF.law_doc_cands(doc, set(CF.LAW_FORMS), 0))
    ids = [c.rid for c in cs]
    assert len(ids) == len(set(ids))
    dup = [c for c in cs if c.unit_key == "제5조"]
    assert {c.form for c in dup} == {"article_title", "article_number"}
    assert all(c.reason == "duplicate_key" for c in dup)


def test_data_engineer_findings_rules():
    """data-engineer 검증(회차 7)이 찾은 꼴 — 문장에 붙은 호 · 위임 문구 용어 · 괄호 안에서 끊긴 정의 · 「내지」 준용 · 다른 법령·문서 밖 준용 대상."""
    arts = [
        (
            "제1조",
            "보고 사항",
            "보고서에는 다음 각 호의 사항이 포함되어야 한다.1. 제목2. 관련 과제명3. 정보 출처 다만, 긴급한 경우에는 구두로 할 수 있다.",
        ),
        (
            "제2조",
            "용어",
            '"대통령령으로 정하는 손실"이란 영업 손실을 말한다. "수상기"란 수상항공기(물 위에서 이동할 수 있는 항공기를 말한다)를 말한다.',
        ),
        ("제3조", "준용 하나", "심사에 관하여는 제1조 내지 제2조를 준용한다."),
        ("제4조", "준용 둘", "기록에 관하여는 같은 영 제2조를 준용한다."),
        ("제5조", "준용 셋", "보존에 관하여는 제9조를 준용한다."),
    ]
    doc = L._doc("law:E1", "law", "law_main", L.law_text(arts), {"법령명_한글": "가상검증법"})  # noqa: SLF001
    cs = list(CF.law_doc_cands(doc, set(CF.LAW_FORMS), 0))
    why = {(c.form, c.unit_key): c.reason for c in cs}
    assert why[("list_items", "제1조")] == "list_inline"
    (pv,) = [c for c in cs if c.form == "proviso"]
    assert pv.answer == "긴급한 경우에는 구두로 할 수 있다"  # 붙은 호 글을 삼키지 않음
    defs = {c.answer: c.reason for c in cs if c.form == "definition"}
    assert defs["영업 손실"] == "delegated_term"
    assert [r for a, r in defs.items() if a.startswith("수상항공기")] == ["no_term"], defs
    assert why[("cross_ref", "제3조")] == "ambiguous"
    assert why[("cross_ref", "제4조")] == "other_law_target"
    assert why[("cross_ref", "제5조")] == "other_law_target"  # 제9조가 문서에 없음
