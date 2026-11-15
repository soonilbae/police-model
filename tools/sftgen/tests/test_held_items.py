# SPDX-License-Identifier: Apache-2.0
"""보존 대조를 조항 단위로(사람 결정 D2-0494, 계약 §11 B1) — 가짜 끝점(원격 0).

문서째 보존(item_key null)은 그 문서 조각 전부를 빼고, 조 단위 보존(kind = item)은 **그 조에 걸친 조각만** 뺀다.
조각 ↔ 조 대응은 조각 글의 `## 제N조` 머리 줄과 조각 위치(start·end), 앞에서 이어지는 조각이 입력에 없으면 대응 불확실 → 뺌.
"""

from __future__ import annotations

import json
from pathlib import Path

import sftgen_testlib as L
from pmodel_sftgen import heldmap as HM
from pmodel_sftgen import sgtypes as T
from pmodel_sftgen._vendor.pmodel_gen.gencli import HeldUnits

LAW_SRC = {"법령명_한글": "경찰관 직무집행법", "소관부처": "경찰청"}
HEAD = "# 경찰관 직무집행법\n\n제1장 총칙\n\n"
A1 = "## 제1조(목적)\n\n이 법은 경찰관의 직무 수행에 필요한 사항을 규정함을 목적으로 한다.\n\n"
A2 = '## 제2조(정의)\n\n이 법에서 "경찰관"이란 경찰공무원을 말한다.\n\n'
A3_HEAD = "## 제3조(불심검문)\n\n- ① 경찰관은 수상한 사람을 정지시켜 질문할 수 있다.\n"
A3_CONT = "- ② 경찰관은 질문을 하기 위하여 해당인을 경찰관서로 동행할 것을 요구할 수 있다.\n\n"
ANNEX = "## [별표 1] 서식\n\n| 칸 | 값 |\n"


def _row(doc: str, n: int, text: str, start: int) -> dict:
    r = L.chunk_row(doc, n, text, source="law", stratum="law", src=LAW_SRC)
    r["metadata"]["chunk"]["start"] = start
    r["metadata"]["chunk"]["end"] = start + len(r["text"])
    r["metadata"]["doc_kind"] = "law_main"
    return r


def _doc(doc: str = "law:1") -> list[dict]:
    """조각 셋 — ① 문서 머리 + 제1조·제2조 ② 제3조 머리 ③ 제3조 이어짐(머리 줄 없음)."""
    t1, t2, t3 = HEAD + A1 + A2, A3_HEAD, A3_CONT
    return [_row(doc, 1, t1, 0), _row(doc, 2, t2, len(t1)), _row(doc, 3, t3, len(t1) + len(t2))]


def _chunks(rows: list[dict]) -> list[T.Chunk]:
    return [T.make_chunk(r, None) for r in rows]


def _units(items=(), docs=()) -> list[dict]:
    return [
        *({"doc_id": d, "item_key": None, "kind": "doc"} for d in docs),
        *({"doc_id": d, "item_key": k, "kind": "item"} for d, k in items),
    ]


def _verdicts(rows: list[dict], units: list[dict]) -> dict[int, str | None]:
    chunks = _chunks(rows)
    hv = HM.held_view(HeldUnits.from_lines(units), chunks)
    return {c.n: hv.verdict(c)[0] for c in chunks}


def test_item_hold_drops_only_spanning_chunks():
    rows = _doc()
    # 제3조 보존 — 제3조 머리 조각과 이어지는 조각만 빠짐, 제1조·제2조 조각은 남음
    assert _verdicts(rows, _units(items=[("law:1", "제3조")])) == {1: None, 2: "item", 3: "item"}
    # 음성 대조 — 제2조 보존이면 첫 조각만 빠지고 제3조 두 조각은 남음
    assert _verdicts(rows, _units(items=[("law:1", "제2조")])) == {1: "item", 2: None, 3: None}
    # 다른 문서의 조 보존은 이 문서에 영향 없음
    assert _verdicts(rows, _units(items=[("law:2", "제3조")])) == {1: None, 2: None, 3: None}


def test_whole_doc_hold_drops_all_chunks():
    rows = _doc()
    assert _verdicts(rows, _units(docs=["law:1"])) == {1: "doc", 2: "doc", 3: "doc"}
    # 문서째와 조 단위가 함께 있으면 문서째가 앞섬
    v = _verdicts(rows, _units(docs=["law:1"], items=[("law:1", "제9조")]))
    assert v == {1: "doc", 2: "doc", 3: "doc"}
    # 옛 문서 id 집합(엔진 gc-9 이전 꼴)은 전부 문서째로 읽음
    hv = HM.held_view({"law:1"}, _chunks(rows))
    assert {hv.verdict(c)[0] for c in _chunks(rows)} == {"doc"}


def test_unsure_continuation_is_dropped_only_in_item_docs():
    rows = _doc()
    alone = [rows[2]]  # 제3조 이어짐 조각만 — 앞 조각이 입력에 없어 어느 조인지 모름
    assert _verdicts(alone, _units(items=[("law:1", "제9조")])) == {3: "unsure"}
    # 보존 조항이 없는 문서면 불확실해도 남음(문서 단위 보존 대조와 같은 결과)
    assert _verdicts(alone, _units(items=[("law:2", "제9조")])) == {3: None}
    # 위치 메타가 없어도 불확실
    bad = json.loads(json.dumps(rows[2]))
    del bad["metadata"]["chunk"]["start"]
    assert _verdicts([bad], _units(items=[("law:1", "제9조")])) == {3: "unsure"}
    # 문서 머리(start 0)의 제목·장 줄은 조 밖 — 확실
    keys, sure = HM.held_view(set(), _chunks(rows)).spans(_chunks(rows)[0])
    assert sure and keys == {"제1조", "제2조"}


def test_non_article_heading_closes_article():
    t1 = HEAD + A1
    t2 = ANNEX
    t3 = "| 이어짐 | 값 |\n"
    rows = [
        _row("law:1", 1, t1, 0),
        _row("law:1", 2, t2, len(t1)),
        _row("law:1", 3, t3, len(t1) + len(t2)),
    ]
    # 별표 머리 뒤 이어짐은 어느 조에도 속하지 않음(제1조 보존이어도 남음)
    assert _verdicts(rows, _units(items=[("law:1", "제1조")])) == {1: "item", 2: None, 3: None}


def test_heading_key_spacing_normalized():
    assert HM.article_key("## 제 10 조 의 4(무기의 사용)") == "제10조의4"
    assert HM.article_key("## 제10조의4(무기의 사용)") == "제10조의4"
    assert HM.article_key("## [별표 2] 신호") is None
    assert HM.article_key("### 제3조") is None


# ───────────────────────── 종단(generate — 가짜 끝점) ─────────────────────────


def _inputs(out: Path, items, docs=(), extra_rows=()):
    rs = [
        L.chunk_row("law:1", 1, L.LAW_TEXT, source="law", stratum="law", src=LAW_SRC),
        L.chunk_row("law:2", 1, L.LAW_TEXT, source="law", stratum="law", src=LAW_SRC),
        *extra_rows,
    ]
    return (
        L.make_chunks(out, "pilot-chunks", rs),
        L.make_registry(out, list(docs), items=list(items)),
        L.make_blocklist(out, []),
        L.make_near_index(out, []),
    )


def _go(tmp: Path, items, docs=(), extra_rows=(), **over):
    out = tmp / "out"
    out.mkdir(parents=True, exist_ok=True)
    ch, reg, blk, near = _inputs(out, items, docs, extra_rows)
    p = L.params(ch, reg, blk, near, max_items_per_chunk=6, **over)
    rc, _st, log = L.run("generate", p, out, tmp / "run")
    assert rc == 0, log[-3000:]
    d = L.art_dir(out, "sftgen", "sftgen-pilot")
    u = L.art_dir(out, "sftgen", "sftgen-pilot-units")
    ms = json.loads((d / "measures.json").read_text(encoding="utf-8"))
    return out, p, d, L.rows(u, "units"), ms


def _skipped(lines):
    return {
        ln["unit_id"]: ln["reasons"][0]
        for ln in lines
        if ln["kind"] == "unit" and ln["status"] == "skipped"
    }


def test_generate_item_hold(tmp_path):
    # law:1 은 제3조 보존(조각이 제3조·제4조에 걸침 → 빠짐), law:2 는 제9조 보존(조각에 없는 조 → 남음)
    _out, _p, _d, lines, ms = _go(tmp_path, [("law:1", "제3조"), ("law:2", "제9조")])
    assert _skipped(lines) == {"law:1#kdeadbeef-00001": "held_out"}
    slots = {ln["chunk_id"] for ln in lines if ln["kind"] == "slot"}
    assert slots == {"law:2#kdeadbeef-00001"}
    h = ms["sftgen.held_out_chunks"]
    assert (h["doc"], h["item"], h["unsure"], h["kept_in_item_docs"]) == (0, 1, 0, 1)
    assert h["by_stratum"] == {"law": {"doc": 0, "item": 1, "unsure": 0, "kept_in_item_docs": 1}}
    assert ms["sftgen.held_out_overlap_total"] == 0


def test_generate_whole_doc_hold_still_drops_all(tmp_path):
    _out, _p, _d, lines, ms = _go(tmp_path, [], docs=["law:1", "law:2"])
    assert _skipped(lines) == {
        "law:1#kdeadbeef-00001": "held_out",
        "law:2#kdeadbeef-00001": "held_out",
    }
    assert ms["sftgen.held_out_chunks"]["doc"] == 2
    assert ms["sftgen.held_out_chunks"]["item"] == 0


def test_postcheck_flags_records_on_held_article(tmp_path):
    """음성 대조 — 보존 없이 지은 산출을 제3조 보존 목록으로 다시 검사하면 gen.no_held_out 이 잡음."""
    from pmodel_sftgen import checks as CK  # noqa: PLC0415
    from pmodel_sftgen.params import SftgenParams  # noqa: PLC0415

    out, p, d, _lines, _ms = _go(tmp_path, [("law:2", "제9조")])
    clean = [
        x
        for x in CK.post_items(d, out, SftgenParams.model_validate(p))
        if x.item == "gen.no_held_out"
    ]
    assert clean == []
    reg2 = L.make_registry(out, [], items=[("law:1", "제4조")], version="v0.1")
    bad = CK.post_items(d, out, SftgenParams.model_validate({**p, "registry": reg2}))
    msgs = [x for x in bad if x.item == "gen.no_held_out"]
    assert msgs and all("제4조" in x.message for x in msgs)


def test_excluded_addenda_counts_whole_plan_in_sample_run(tmp_path):
    """표본 실행(limit)이어도 부칙 수를 입력 전체 계획에서 셈 — 첫 보기 run 의 chunks 0·present_in_input 0 결함."""
    add = L.chunk_row("law:1:addenda", 1, L.LAW_TEXT, source="law", stratum="law", src=LAW_SRC)
    add["metadata"]["doc_kind"] = "law_addenda"
    _out, _p, _d, lines, ms = _go(tmp_path, [], extra_rows=[add], limit=2)
    assert "law:1:addenda#kdeadbeef-00001" not in {ln["unit_id"] for ln in lines}  # 표본 장부 밖
    ea = ms["sftgen.excluded_addenda"]
    assert (ea["chunks"], ea["present_in_input"], ea["by_stratum"]) == (1, 1, {"law": 1})
