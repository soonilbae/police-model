# SPDX-License-Identifier: Apache-2.0
"""보존 대조를 조항 단위로(사람 결정 D2-0497 ② — sftgen D2-0494 와 같은 규칙) — 가짜 끝점(원격 0).

문서째 보존(item_key null)은 그 문서 조각 전부를 빼고, 조 단위 보존(kind = item)은 **그 조에 걸친 조각만** 뺀다.
조각 ↔ 조 대응은 조각 글의 `## 제N조` 머리 줄과 조각 위치(start·end), 앞에서 이어지는 조각이 입력에 없으면 대응 불확실 → 뺌.
"""

from __future__ import annotations

import json

import qagen_testlib as T
import test_generate as TG
from pmodel_qagen import checks as CK
from pmodel_qagen import heldmap as HM
from pmodel_qagen import params as P
from pmodel_qagen import qakit as K
from pmodel_qagen import units as U
from pmodel_qagen._vendor.pmodel_gen.gencli import HeldUnits

LAW_SRC = {"법령명한글": "경찰관 직무집행법", "법령약칭명": "경직법"}
HEAD = "# 경찰관 직무집행법\n\n제1장 총칙\n\n"
A1 = "## 제1조(목적)\n\n이 법은 경찰관의 직무 수행에 필요한 사항을 규정함을 목적으로 한다.\n\n"
A2 = '## 제2조(정의)\n\n이 법에서 "경찰관"이란 경찰공무원을 말한다.\n\n'
A3_HEAD = "## 제3조(불심검문)\n\n- ① 경찰관은 수상한 사람을 정지시켜 질문할 수 있다.\n"
A3_CONT = "- ② 경찰관은 질문을 하기 위하여 해당인을 경찰관서로 동행할 것을 요구할 수 있다.\n\n"
ANNEX = "## [별표 1] 서식\n\n| 칸 | 값 |\n"


def _row(doc: str, n: int, text: str, start: int) -> dict:
    r = T.chunk_row(doc, n, text, source="law", stratum="law", kind="law", src=LAW_SRC)
    r["metadata"]["chunk"]["start"] = start
    r["metadata"]["chunk"]["end"] = start + len(r["text"])
    return r


def _doc(doc: str = "law:1") -> list[dict]:
    """조각 셋 — ① 문서 머리 + 제1조·제2조 ② 제3조 머리 ③ 제3조 이어짐(머리 줄 없음)."""
    t1, t2, t3 = HEAD + A1 + A2, A3_HEAD, A3_CONT
    return [_row(doc, 1, t1, 0), _row(doc, 2, t2, len(t1)), _row(doc, 3, t3, len(t1) + len(t2))]


def _chunks(rows):
    return [U.make_chunk(r, None) for r in rows]


def _units(items=(), docs=()) -> list[dict]:
    return [
        *({"doc_id": d, "item_key": None, "kind": "doc"} for d in docs),
        *({"doc_id": d, "item_key": k, "kind": "item"} for d, k in items),
    ]


def _verdicts(rows, units) -> dict[int, str | None]:
    chunks = _chunks(rows)
    hv = HM.held_view(HeldUnits.from_lines(units), chunks)
    return {c.n: hv.verdict(c)[0] for c in chunks}


def test_item_hold_drops_only_spanning_chunks():
    rows = _doc()
    assert _verdicts(rows, _units(items=[("law:1", "제3조")])) == {1: None, 2: "item", 3: "item"}
    # 음성 대조 — 제2조 보존이면 첫 조각만 빠지고 제3조 두 조각은 남음
    assert _verdicts(rows, _units(items=[("law:1", "제2조")])) == {1: "item", 2: None, 3: None}
    # 다른 문서의 조 보존은 이 문서에 영향 없음
    assert _verdicts(rows, _units(items=[("law:2", "제3조")])) == {1: None, 2: None, 3: None}


def test_whole_doc_hold_drops_all_chunks():
    rows = _doc()
    assert _verdicts(rows, _units(docs=["law:1"])) == {1: "doc", 2: "doc", 3: "doc"}
    v = _verdicts(rows, _units(docs=["law:1"], items=[("law:1", "제9조")]))
    assert v == {1: "doc", 2: "doc", 3: "doc"}, "문서째와 조 단위가 함께 있으면 문서째가 앞섬"
    hv = HM.held_view({"law:1"}, _chunks(rows))  # 옛 문서 id 집합(엔진 gc-9 이전 꼴)은 전부 문서째
    assert {hv.verdict(c)[0] for c in _chunks(rows)} == {"doc"}


def test_unsure_continuation_is_dropped_only_in_item_docs():
    rows = _doc()
    alone = [rows[2]]  # 제3조 이어짐 조각만 — 앞 조각이 입력에 없어 어느 조인지 모름
    assert _verdicts(alone, _units(items=[("law:1", "제9조")])) == {3: "unsure"}
    assert _verdicts(alone, _units(items=[("law:2", "제9조")])) == {3: None}, "보존 조 없는 문서"
    bad = json.loads(json.dumps(rows[2]))
    del bad["metadata"]["chunk"]["start"]
    assert _verdicts([bad], _units(items=[("law:1", "제9조")])) == {3: "unsure"}
    keys, sure = HM.held_view(set(), _chunks(rows)).spans(_chunks(rows)[0])
    assert sure and keys == {"제1조", "제2조"}, "문서 머리(start 0)의 제목·장 줄은 조 밖 — 확실"


def test_non_article_heading_closes_article():
    t1, t2, t3 = HEAD + A1, ANNEX, "| 이어짐 | 값 |\n"
    rows = [
        _row("law:1", 1, t1, 0),
        _row("law:1", 2, t2, len(t1)),
        _row("law:1", 3, t3, len(t1) + len(t2)),
    ]
    assert _verdicts(rows, _units(items=[("law:1", "제1조")])) == {1: "item", 2: None, 3: None}


def test_heading_key_spacing_normalized():
    assert HM.article_key("## 제 10 조 의 4(무기의 사용)") == "제10조의4"
    assert HM.article_key("## 제10조의4(무기의 사용)") == "제10조의4"
    assert HM.article_key("## [별표 2] 신호") is None
    assert HM.article_key("### 제3조") is None


# ───────────────────────── 계획(plan_slots) ─────────────────────────


def test_plan_records_held_kind_and_sample_view_needs_all_chunks():
    """조각 판정은 입력 조각 전체로 지은 판정 꼴로 — 표본(limit)이 이어짐 조각만 골라도 앞 조각을 거슬러 봄."""
    rows = _doc()
    p = P.QagenParams.model_validate({"min_chars": 10, "seed": 7, "forms_per_span": 1})
    cs = _chunks(rows)
    pool = K.build_doc_pool([(c.doc_id, c.text, c.stratum or "") for c in cs if c.stratum])
    hv = HM.held_view(HeldUnits.from_lines(_units(items=[("law:1", "제3조")])), cs)
    plans = U.plan_slots(p, cs[1:], hv, {}, pool)  # 표본이 뒤 두 조각만 고른 경우
    assert {c.n: (pl.skip, pl.held, pl.held_keys) for c in cs[1:] for pl in [plans[c.id]]} == {
        2: ("held_out", "item", ("제3조",)),
        3: ("held_out", "item", ("제3조",)),
    }
    # 반대로 표본 조각만으로 판정 꼴을 지으면 이어짐 조각이 「불확실」로 빠짐 — 그래서 전체로 짓는다
    only = HM.held_view(HeldUnits.from_lines(_units(items=[("law:1", "제3조")])), cs[2:])
    assert only.verdict(cs[2])[0] == "unsure"
    # 옛 문서 id 집합을 넘겨도 plan_slots 는 그대로 돎(시험·옛 호출부 호환)
    plans2 = U.plan_slots(p, cs, {"law:1"}, {}, pool)
    assert {pl.held for pl in plans2.values()} == {"doc"}


# ───────────────────────── 종단(generate — 가짜 끝점) ─────────────────────────


def _law(doc: str):
    return T.chunk_row(doc, 1, T.LAW_TEXT, source="law", stratum="law", kind="law", src=LAW_SRC)


def _go(tmp, items, docs=(), extra_rows=(), **over):
    out = tmp / "output"
    rows = [_law("law-1"), _law("law-2"), *extra_rows]
    c = T.make_chunks(out, "pilot-chunks", rows)
    r = T.make_registry(out, list(docs), items=list(items))
    b = T.make_blocklist(out, [])
    rc, _st, log = T.run(
        "generate",
        T.params(c, r, b, forms={"law": ["value_question"]}, **over),
        out,
        tmp / "run",
        outputs=TG.OUTPUTS,
    )
    assert rc == 0, log[-3000:]
    return out, (c, r, b), TG.units_of(out)[2], TG.measures(out)


def _skipped(lines):
    return {
        ln["unit_id"].split("#")[0]: ln["reasons"][0]
        for ln in lines
        if ln["kind"] == "unit" and ln["status"] == "skipped"
    }


def test_generate_item_hold(tmp_path):
    # law-1 은 제3조 보존(조각이 제3조에 걸침 → 빠짐), law-2 는 제9조 보존(조각에 없는 조 → 남음)
    out, _in, lines, ms = _go(tmp_path, [("law-1", "제3조"), ("law-2", "제9조")])
    assert _skipped(lines) == {"law-1": "held_out"}
    assert {ln["chunk_id"].split("#")[0] for ln in lines if ln["kind"] == "slot"} == {"law-2"}
    h = ms["qagen.held_out_chunks"]
    assert (h["doc"], h["item"], h["unsure"], h["kept_in_item_docs"]) == (0, 1, 0, 1)
    assert h["by_stratum"] == {"law": {"doc": 0, "item": 1, "unsure": 0, "kept_in_item_docs": 1}}
    assert ms["qagen.chunk_ledger"]["dropped"]["skipped_held_out"] == 1
    assert ms["qagen.held_out_overlap_total"] == 0
    assert not [r for r in TG.items_of(out) if r["meta"]["source_doc_id"] == "law-1"]
    assert TG.postcheck_all(out) == ([], [])


def test_generate_whole_doc_hold_still_drops_all(tmp_path):
    out, _in, lines, ms = _go(tmp_path, [], docs=["law-1", "law-2"])
    assert _skipped(lines) == {"law-1": "held_out", "law-2": "held_out"}
    h = ms["qagen.held_out_chunks"]
    assert (h["doc"], h["item"], h["unsure"], h["kept_in_item_docs"]) == (2, 0, 0, 0)
    assert TG.postcheck_all(out) == ([], [])


def test_generate_no_held_registry_is_zero_not_missing(tmp_path):
    """보존 목록이 비어도 measure 는 0 으로 남음(「없음」과 0 을 구분 — 칸이 있고 값이 0)."""
    _out, _in, _lines, ms = _go(tmp_path, [])
    h = ms["qagen.held_out_chunks"]
    assert (h["doc"], h["item"], h["unsure"], h["kept_in_item_docs"], h["by_stratum"]) == (
        0,
        0,
        0,
        0,
        {},
    )


def test_postcheck_flags_records_on_held_article(tmp_path):
    """음성 대조 — 보존 없이 지은 산출을 제3조 보존 목록으로 다시 검사하면 gen.no_held_out 이 잡음(조 단위)."""
    out, (c, _r, b), _lines, _ms = _go(tmp_path, [("law-2", "제9조")])
    d = TG.items_dir(out)
    p = T.params(c, T.make_registry(out, [], items=[("law-2", "제9조")]), b)
    p = P.QagenParams.model_validate({**p, "forms": {"law": ["value_question"]}})
    clean = [x for x in CK.post_items(d, out, p) if x.item == "gen.no_held_out"]
    assert clean == []
    reg2 = T.make_registry(out, [], items=[("law-1", "제3조")])
    bad = CK.post_items(d, out, P.QagenParams.model_validate({**p.model_dump(), "registry": reg2}))
    msgs = [x for x in bad if x.item == "gen.no_held_out"]
    assert msgs and all("제3조" in x.message for x in msgs)
    # 음성 대조의 음성 — 문서 단위 보존이어도 같은 산출을 잡음
    reg3 = T.make_registry(out, ["law-1"])
    bad3 = CK.post_items(d, out, P.QagenParams.model_validate({**p.model_dump(), "registry": reg3}))
    assert [x for x in bad3 if x.item == "gen.no_held_out"]
