# SPDX-License-Identifier: Apache-2.0
"""대량 생성 범위(엔진 gc-11 — 사람 결정 D2-0498) 최소 자기 시험 — 구현자 몫(계약·골든·음성 대조 보강은 test-engineer).

① 시범 몫(scope = all + part) 산출이 전체 run 산출의 부분집합이고, 전체 run 이 시범 장부를 reuse 로 읽으면 시범 자리는 캐시로 다시 나온다.
② 조항 단위 보존(held_granularity = item)·부칙 제외·소관 거름·원천 필드 거름이 단위 나누기에서 기대대로 뺀다(기본값이면 옛 동작)."""

from __future__ import annotations

import json

import rephrase_testlib as T
from pmodel_rephrase import params as P
from pmodel_rephrase import rpreq as RQ
from pmodel_rephrase._vendor.pmodel_gen import gencli as GC
from pmodel_rephrase._vendor.pmodel_gen import packflow as PF
from pmodel_rephrase._vendor.pmodel_gen import selection as SEL

STRATA = {"precedent": ["precedent"], "law": ["law"]}


def _lines(d, sub):
    return {r["id"]: r for r in T.F.iter_shards(d / sub)}


def _measures(d):
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def test_pilot_part_is_subset_of_full_run_and_reused(tmp_path):
    out = tmp_path / "output"
    rows = [
        T.chunk_row(f"prec-{i:02d}", 1, T.PREC_TEXT.replace("2024", str(2000 + i)), stratum=None)
        for i in range(12)
    ]
    c = T.make_chunks(out, "law-chunks", rows)
    r, b = T.make_registry(out), T.make_blocklist(out)
    part = {"of": 3, "take": [0]}
    common = {"scope": "all", "training_licenses": ["Apache-2.0"], "strata": STRATA}
    rc, _, log = T.run(
        "generate",
        T.params(c, r, b, part=part, **common),
        out,
        tmp_path / "pilot",
        outputs={"pieces": "rp-pilot", "units": "rp-pilot-units"},
    )
    assert rc == 0, log
    ua, pa = T.art_dir(out, "rephrase", "rp-pilot-units"), T.art_dir(out, "rephrase", "rp-pilot")
    rc, _, log = T.run(
        "generate",
        T.params(c, r, b, reuse=T.ref_of(out, ua), **common),
        out,
        tmp_path / "full",
        outputs={"pieces": "rp-full", "units": "rp-full-units"},
    )
    assert rc == 0, log
    ub, pb = T.art_dir(out, "rephrase", "rp-full-units"), T.art_dir(out, "rephrase", "rp-full")

    want = {row["id"] for row in rows if SEL.in_part(SEL.HashPart(**part), row)}
    la, lb = _lines(ua, "units"), _lines(ub, "units")
    assert 0 < len(la) < len(lb) == len(rows)
    assert set(la) == want, "시범 장부 = 몫 안 조각만(몫 밖은 줄 없음)"
    for uid, ln in la.items():
        assert lb[uid] == ln, f"{uid}: 시범 단위 줄이 전체 run 의 같은 줄과 다름"
    da, db = _lines(pa, "documents"), _lines(pb, "documents")
    assert da and set(da) <= set(db)
    for k, rec in da.items():
        assert db[k]["text"] == rec["text"]
        assert rec["metadata"]["gen"]["use"] == "train"
    # 시범 단위의 호출(망침 표본 칸 제외 — 채택 집합이 달라 고르는 단위가 다름)은 모두 전체 run 에 같은 열쇠로 있고 캐시로 나옴
    key = lambda x: (x["unit_id"], x["attempt"], x["cell"], x["turn"], x["call_key"])  # noqa: E731
    ca = [x for x in T.F.iter_shards(ua / "calls") if x["cell"] != "probe"]
    cb = {key(x) for x in T.F.iter_shards(ub / "calls")}
    assert ca and {key(x) for x in ca} <= cb
    ms = _measures(ub)
    assert ms["rephrase.calls"]["cached_reuse"] >= len(ca)
    assert ms["rephrase.selection"]["part"] is None
    assert ms["rephrase.selection"]["in_scope_chunks"] == len(rows)
    sa = _measures(ua)["rephrase.selection"]
    assert sa["in_scope_chunks"] == len(want) and sa["out_of_part"] == len(rows) - len(want)
    assert sa["part"] == {**part, "by": "chunk"}


def _p(**over):
    base = {
        "min_chars": 10,
        "strata": STRATA,
        "audiences": ["officer"],
        "styles": ["explanatory"],
    }
    return P.RephraseParams.model_validate({**base, **over})


def _law_rows():
    a1 = "# 시험법\n\n## 제1조(목적)\n이 법은 시험을 위하여 정한다. 경찰관은 이 법에 따라 직무를 수행한다.\n"
    a2 = "## 제2조(정의)\n이 법에서 쓰는 말의 뜻은 다음과 같다. 경찰관이란 경찰공무원을 말한다.\n"
    r1 = T.chunk_row(
        "L1", 1, a1, source="law", stratum=None, kind="law", src={"소관부처": "경찰청"}
    )
    r2 = T.chunk_row(
        "L1", 2, a2, source="law", stratum=None, kind="law", src={"소관부처": "경찰청"}
    )
    r2["metadata"]["chunk"]["start"] = len(a1)
    r2["metadata"]["chunk"]["end"] = len(a1) + len(a2)
    ad = T.chunk_row(
        "L2",
        1,
        "# 부칙\n이 법은 공포한 날부터 시행한다. 다만 제2조는 6개월이 지난 날부터 시행한다.\n",
        source="law",
        stratum=None,
        kind="law_addenda",
        src={"소관부처": "경찰청"},
    )
    other = T.chunk_row(
        "L3",
        1,
        "# 다른법\n\n## 제1조(목적)\n이 법은 다른 부처 소관의 법이다. 장관은 이 법을 집행한다.\n",
        source="law",
        stratum=None,
        kind="law",
        src={"소관부처": "법무부"},
    )
    return [r1, r2, ad, other]


def _reasons(p, rows, held):
    units, skipped = RQ.units_from(PF.PluginCtx.for_build(p), rows, held)
    out = {u.id: None for u in units}
    out.update({o.unit_id: o.reasons[0] for o in skipped})
    return out


def test_item_held_addenda_ministry_and_defaults_keep_old_behaviour():
    rows = _law_rows()
    ids = [r["id"] for r in rows]
    held = GC.HeldUnits.from_lines(
        [{"doc_id": "L1", "item_key": "제2조", "kind": "item", "unit_id": "item:L1:제2조"}]
    )
    # 기본값(문서째·부칙 포함·소관 거름 없음) = 옛 동작 — 보존 조항이 있는 문서는 문서째 빠짐
    old = _reasons(_p(), rows, held)
    assert old == {ids[0]: "held_out", ids[1]: "held_out", ids[2]: None, ids[3]: None}
    assert _reasons(_p(), rows, {"L1"}) == old, "옛 문서 id 집합과 같은 판정"
    new = _reasons(
        _p(held_granularity="item", exclude_addenda=True, police_ministries=["경찰청"]), rows, held
    )
    assert new == {ids[0]: None, ids[1]: "held_out", ids[2]: "addenda", ids[3]: "ministry"}


def test_src_filter_and_subsets_are_configurable():
    rows = [
        T.chunk_row(
            f"P{i}", 1, T.PREC_TEXT, stratum=None, src={"사건종류명": "형사" if i % 2 else "민사"}
        )
        for i in range(8)
    ]
    got = _reasons(_p(src_filters={"precedent": {"사건종류명": ["형사"]}}), rows, set())
    assert {k for k, v in got.items() if v == "src_field"} == {
        r["id"] for r in rows if r["metadata"]["src"]["사건종류명"] == "민사"
    }
    p = _p(subsets={"precedent": {"of": 2, "take": [0], "by": "doc"}})
    kept, sel = RQ.run_rows(p, rows)
    assert 0 < len(kept) < len(rows) and sel.out_of_subset["precedent"] == len(rows) - len(kept)
    assert RQ.run_rows(p, kept)[0] == kept, "멱등"


def _item_registry(out, units):
    def write(d):
        T.F.write_sharded(d / "units", units)
        T.F.write_json(
            d / "registry.json",
            {
                "version": "v0",
                "purpose": "wiring",
                "counts": {"item": len(units)},
                "sources": ["law"],
                "inputs": [],
            },
        )

    return T._write(out, "pbench", "id-registry-v01", "id_registry", write, {"fixture": "items"})


def test_generate_end_to_end_with_item_held_addenda_ministry_passes_postcheck(tmp_path):
    out = tmp_path / "output"
    rows = _law_rows()
    start = 0
    for i, r in enumerate(
        rows
    ):  # 생성이 도는 길이로(시험 하한 100자) — L1 두 조각은 이어 붙은 위치
        r["text"] = r["text"] + T.LAW_TEXT.replace("# 경찰관 직무집행법\n\n", "")
        ch = r["metadata"]["chunk"]
        ch["sha256"] = T.hashlib.sha256(r["text"].encode()).hexdigest()
        ch["start"] = start if i == 1 else 0
        ch["end"] = ch["start"] + len(r["text"])
        start = ch["end"] if i == 0 else start
    c = T.make_chunks(out, "law-chunks", rows)
    reg = _item_registry(
        out,
        [
            {
                "unit_id": "item:L1:제2조",
                "kind": "item",
                "source": "law",
                "doc_id": "L1",
                "item_key": "제2조",
                "group_id": "g:L1",
                "reason": "time_split",
                "train_policy": "exclude_item",
            }
        ],
    )
    b = T.make_blocklist(out)
    rc, _st, log = T.run(
        "generate",
        T.params(
            c,
            reg,
            b,
            scope="all",
            training_licenses=["Apache-2.0"],
            strata=STRATA,
            police_ministries=["경찰청"],
            exclude_addenda=True,
            held_granularity="item",
        ),
        out,
        tmp_path / "run",
        outputs={"pieces": "rp-bulk", "units": "rp-bulk-units"},
    )
    assert rc == 0, log
    u = T.art_dir(out, "rephrase", "rp-bulk-units")
    lines = _lines(u, "units")
    ids = [r["id"] for r in rows]
    why = {k: ln["reasons"][0] for k, ln in lines.items() if ln["status"] == "skipped"}
    assert why == {ids[1]: "held_out", ids[2]: "addenda", ids[3]: "ministry"}
    assert lines[ids[1]]["held"] == "item"
    ms = _measures(u)
    assert ms["rephrase.excluded_addenda"] == {
        "enabled": True,
        "chunks": 1,
        "by_stratum": {"law": 1},
        "present_in_input": 1,
    }
    assert ms["rephrase.selection"]["gated"] == {"ministry": 1}
    assert ms["rephrase.held_out_overlap"]["doc"] == 0
