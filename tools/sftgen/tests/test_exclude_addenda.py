# SPDX-License-Identifier: Apache-2.0
"""부칙 조각 제외 시험(사람 결정 D2-0493 ②) — 가짜 끝점(원격 0).

표지 = 조각 `metadata.doc_kind` 가 `law_addenda`·`admrul_addenda`. 켜면(기본) 부칙 조각은 생성 전 `skipped(addenda)` 로 장부·measure 에 세이고
본칙 조각(`law_main`)은 그대로 남는다(음성 대조). 끄면 같은 부칙 조각이 자리가 된다.
"""

from __future__ import annotations

import json
from pathlib import Path

import sftgen_testlib as L


def _inputs(out: Path):
    def mk(doc_id: str, kind: str):
        r = L.chunk_row(
            doc_id,
            1,
            L.LAW_TEXT,
            source="law",
            stratum="law",
            src={"법령명_한글": "경찰관 직무집행법", "소관부처": "경찰청"},
        )
        r["metadata"]["doc_kind"] = kind
        return r

    rs = [
        mk("law:1", "law_main"),
        mk("law:1:addenda", "law_addenda"),
        mk("admrul:9:addenda", "admrul_addenda"),
    ]
    rs[2]["metadata"]["chunk"]["pilot"]["stratum"] = "admrule"
    rs[2]["source"] = "admrul"
    rs[2]["metadata"]["src"] = {"행정규칙명": "경찰 규칙", "소관부처명": "경찰청"}
    return (
        L.make_chunks(out, "pilot-chunks", rs),
        L.make_registry(out, []),
        L.make_blocklist(out, []),
        L.make_near_index(out, []),
    )


def _go(tmp: Path, **over):
    out = tmp / "out"
    out.mkdir(parents=True, exist_ok=True)
    ch, reg, blk, near = _inputs(out)
    p = L.params(ch, reg, blk, near, max_items_per_chunk=6, **over)
    rc, st, log = L.run("generate", p, out, tmp / "run")
    assert rc == 0, log[-3000:]
    d = L.art_dir(out, "sftgen", "sftgen-pilot")
    u = L.art_dir(out, "sftgen", "sftgen-pilot-units")
    ms = json.loads((d / "measures.json").read_text(encoding="utf-8"))
    return L.rows(u, "units"), ms


def _skipped(lines):
    return {
        ln["unit_id"]: ln["reasons"][0]
        for ln in lines
        if ln["kind"] == "unit" and ln["status"] == "skipped"
    }


def test_addenda_excluded_by_default_and_main_chunk_stays(tmp_path):
    lines, ms = _go(tmp_path)
    sk = _skipped(lines)
    assert sk == {
        "law:1:addenda#kdeadbeef-00001": "addenda",
        "admrul:9:addenda#kdeadbeef-00001": "addenda",
    }
    # 음성 대조 — 본칙 조각은 빠지지 않고 자리가 있음
    slots = {ln["chunk_id"] for ln in lines if ln["kind"] == "slot"}
    assert slots == {"law:1#kdeadbeef-00001"}
    ea = ms["sftgen.excluded_addenda"]
    assert ea == {
        "enabled": True,
        "chunks": 2,
        "by_stratum": {"admrule": 1, "law": 1},
        "present_in_input": 2,
    }
    assert ms["sftgen.status"]["skipped"] == {"addenda": 2}
    assert ms["sftgen.chunk_ledger"]["dropped"]["skipped_addenda"] == 2


def test_addenda_kept_when_switched_off(tmp_path):
    lines, ms = _go(tmp_path, exclude_addenda=False)
    assert "addenda" not in set(_skipped(lines).values())
    slots = {ln["chunk_id"] for ln in lines if ln["kind"] == "slot"}
    assert "law:1:addenda#kdeadbeef-00001" in slots and "law:1#kdeadbeef-00001" in slots
    # 끈 경우: 거른 수 0, 입력에 있던 부칙 수는 그대로 셈(「없음」과 0 을 구분)
    assert ms["sftgen.excluded_addenda"] == {
        "enabled": False,
        "chunks": 0,
        "by_stratum": {},
        "present_in_input": 2,
    }
