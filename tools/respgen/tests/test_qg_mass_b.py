# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: E501, SLF001
"""R-qg-mass-b(respgen.md §35.35 ③ ⑥ 5 · §35.37 ①④ · 설계 리뷰 135845Z ①) 구현자 최소 자기 시험 — 계약·골든·음성 대조의 정본 시험은 test-engineer 몫.

① qverify measure respgen.qverify.cpt_len(cpt-len-1) — 칸 · 합 · 꼬리표 사본(mix blendmix) · 판 1 후보면 not_computable
② qg-tally — 표 · 합계 · scope all 분할 검사(음성 대조: 샤드 표지 없는 소표본을 all 로 묶으면 tally.partition 실패)
③ qg-compare --agg — 같은 산출 둘 = 폭 안 · 상대 차 규칙(둘 다 0 · 기준만 0 · 모름)
④ inspect-sheet quality_from base — 층 ⓠ(기존판 채택 집합 · 첫 판독 재사용) · 청크 층 문항 = 기존판 채택 · 반입 quality_base
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import qg_compat_golden as GG
import self_fx as SX
import test_qv3 as T3
from pmodel_respgen import qgcompare as QGC
from pmodel_respgen import qglen as QL

ENV = {"PMODEL_RESPGEN_FAKE_NDB": "1"}


def _meas(out: Path, rel: str) -> dict[str, Any]:
    return json.loads((out / rel / "measures.json").read_text(encoding="utf-8"))


def test_label_copy_matches_mix() -> None:
    """꼬리표 상수 · 렌더 조각이 mix blendmix._qa_text(span_sentence)와 같은 글을 이룸(사본 대조)."""
    from pmodel_mix import blendmix as BM  # noqa: PLC0415

    assert (QL.QA_Q, QL.QA_A, QL.QA_E) == (BM.QA_Q, BM.QA_A, BM.QA_E)
    recs = [
        {"messages": [{"role": "user", "content": "x"}, {"role": "assistant", "content": "B. 둘"}],
         "meta": {"qa": {"question": "물음 글", "answer": "B. 둘"}, "qgen": {"mode": "cpt"},
                  "gen": {"options": [{"text": "하나"}, {"text": "둘"}], "answer": {"sentence": "근거 문장 둘."}}}},
        {"messages": [{"role": "user", "content": "q"}, {"role": "assistant", "content": "근거 문장"}],
         "meta": {"qa": {"question": "q", "answer": "근거 문장"}, "qgen": {"mode": "cpt"}, "gen": {"answer": {"sentence": "근거 문장."}}}},
    ]  # fmt: skip
    for r in recs:
        q, a, ev = QL.pieces(r)
        want = BM._qa_text(r, "span_sentence")
        got = f"{QL.QA_Q}{q}\n{QL.QA_A}{a}" + (f"\n{QL.QA_E}{ev}" if ev is not None else "")
        assert got == want
    assert QL.pieces(recs[1])[2] is None  # 근거가 답에 들어 있으면 근거 조각 없음(norm-1)


def test_bins_left_closed() -> None:
    assert (
        QL.bin_of(0, 10) == "0" and QL.bin_of(5, 10) == "0.5-0.75" and QL.bin_of(10, 10) == "1-1.25"
    )
    assert QL.bin_of(30, 10) == "3+" and QL.bin_of(1, 0) == "3+" and QL.bin_of(1, 1000) == "0-0.25"


def _world(tmp: Path) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    out, _qp, _qg, w = T3._cpt_world(tmp)
    return out, w["sts"], w["vp"]


def test_cpt_len_measure_and_qg_tally(tmp_path: Path) -> None:
    out, sts, vp = _world(tmp_path)
    cl = _meas(out, sts["base"]["qverify"])["respgen.qverify.cpt_len"]
    from pmodel_respgen.engines.fake import FAKE_STUDENT_VERSION  # noqa: PLC0415

    assert cl["rule"] == "cpt-len-1" and cl["tokenizer"]["engine"] == FAKE_STUDENT_VERSION
    assert cl["k_label"] == len(QL.QA_Q.encode()) + len(
        ("\n" + QL.QA_A).encode()
    )  # 가짜 학생 = UTF-8 바이트
    assert (
        sum(cl["bins"].values())
        == cl["chunks"]
        == sum(x["chunks"] for x in cl["by_source"].values())
    )
    assert cl["qa_tokens"] == sum(x["qa_tokens"] for x in cl["by_source"].values())
    assert cl["src_tokens"] == sum(x["src_tokens"] for x in cl["by_source"].values()) > 0
    assert cl["qa_tokens_no_evidence"] <= cl["qa_tokens"]
    acc = _meas(out, sts["base"]["qverify"])["respgen.qverify.counts"]["dispositions"]
    assert (cl["qa_tokens"] > 0) == (acc["pass"] + acc["pass_split"] > 0)
    assert cl["vs_plan"]["cap"] == vp["profile"]["max_facts_per_chunk"]
    # 같은 후보 · 다른 판정판 = 같은 다룬 청크·원문 토큰(분모는 판정과 무관)
    cl3 = _meas(out, sts["new"]["qverify"])["respgen.qverify.cpt_len"]
    assert (cl3["chunks"], cl3["src_tokens"], cl3["excluded"]) == (
        cl["chunks"],
        cl["src_tokens"],
        cl["excluded"],
    )
    # qg-tally — 소표본(샤드 표지 없음) upto
    lst = vp["chunks"][0]
    tp = {"verified": [T3._ref(out, sts["base"]["qverify"], "v")], "list": lst, "scope": "upto", "ratio_band": [0.7, 1.5],
          "band_sources": sorted(cl["by_source"]), "gpus": 8}  # fmt: skip
    code, st, log = SX.run("qg-tally", tp, out, tmp_path / "tally", env=ENV)
    assert code == 0, log[-3000:]
    t = json.loads((out / st["qg_tally"] / "tally.json").read_text(encoding="utf-8"))
    tt = t["totals"]
    assert tt["cpt_len"]["qa_tokens"] == cl["qa_tokens"] and tt["cpt_len"]["bins"] == cl["bins"]
    assert tt["accepted"] == acc["pass"] + acc["pass_split"]
    assert tt["chunks"]["remaining"] == tt["chunks"]["list"] - tt["chunks"]["done"]
    assert (
        t["noderiv"]["amount"]["band"] == [0.7, 1.5]
        and t["noderiv"]["amount"]["band_ratio"] == cl["ratio"]
    )
    assert (
        t["noderiv"]["coverage"]["judge"] is None and t["noderiv"]["coverage"]["judge_why"]
    )  # 반입 없음 = 재지 않음(0 아님)
    assert t["shards"][0]["effective_accepted"]["value"] is None
    m = _meas(out, st["qg_tally"])["respgen.qg_tally"]
    assert m["accepted"] == tt["accepted"] and m["scope"] == "upto"
    # 결정적 — 같은 입력 다시(캐시 아님 — 새 출력 루트에 같은 산출 사본)
    code2, st2, _log = SX.run("qg-tally", tp, out, tmp_path / "tally2", env=ENV)
    assert code2 == 0 and st2["qg_tally"] == st["qg_tally"]
    # 음성 대조 — 샤드 표지 없는 소표본을 all 로 묶으면 분할 검사 실패(산출을 내지 않음)
    code3, _s3, log3 = SX.run(
        "qg-tally", {**tp, "scope": "all"}, out, tmp_path / "tally-all", env=ENV
    )
    assert code3 != 0 and "tally.partition" in log3, log3[-2000:]
    # 판 3 반입이 아닌 SFT·다른 용도는 받지 않음 — 여기선 같은 산출 두 번(중복) 거부
    code4, _s4, log4 = SX.run(
        "qg-tally", {**tp, "verified": tp["verified"] * 2}, out, tmp_path / "tally-dup", env=ENV
    )
    assert code4 != 0 and "inputs.tally_unique" in log4


def test_cpt_len_not_computable_for_gen1(tmp_path: Path) -> None:
    """판 1 qgen 후보(머리 chunk_status 없음) — cpt_len = not_computable(0 이 아님)."""
    import qgen_fx as Q  # noqa: PLC0415
    import qverify_fx as V  # noqa: PLC0415

    out = tmp_path / "out"
    out.mkdir()
    qp = Q.world(out, mode="cpt")
    code, st, log = SX.run("qgen", qp, out, tmp_path / "qg")
    assert code == 0, log[-3000:]
    qg = Q.read(out, st) | {"status": st}
    vp = V.world(out, qp, qg, mode="cpt")
    with V.FakeVerifier(V.info_of(qg)) as srv:
        code, sv, log = V.run(vp, out, tmp_path / "qv", env=V.env(srv.port))
    assert code == 0, log[-3000:]
    cl = _meas(out, sv["qverify"])["respgen.qverify.cpt_len"]
    assert cl["status"] == "not_computable" and "chunk_status" in cl["why"]


def test_rel_diff_rules() -> None:
    assert QGC.rel_diff(0, 0) == (0.0, "zero_both")
    assert QGC.rel_diff(0, 3) == (None, "zero_base")
    assert QGC.rel_diff(4, 0) == (1.0, "ratio")
    assert QGC.rel_diff(None, 1) == (None, "unknown")
    assert QGC.rel_diff(100, 115) == (0.15, "ratio")


def test_qg_compare_agg(tmp_path: Path) -> None:
    out, _sts, vp = _world(tmp_path)
    cands = out / vp["cands"]["path"].removeprefix("<output>/")
    b = tmp_path / "copy"
    shutil.copytree(cands, b)
    r = QGC.compare_agg(cands, b)
    assert (
        r["within"]
        and r["ids"]["only_a"] == r["ids"]["only_b"] == 0
        and r["ids"]["both"] == r["common"]["n"]
    )
    assert QGC.main([str(cands), str(b), "--agg"]) == 0
    # 음성 대조 — B 의 통과 후보 수를 20% 줄이면 폭 밖 = 경보(사람 결정 D2-1296 — 실패 아님 · 끝 코드 0)
    h = json.loads((b / "qgen.json").read_text(encoding="utf-8"))
    h["counts"]["kept"] = int(h["counts"]["kept"] * 0.8)
    (b / "qgen.json").write_text(json.dumps(h, ensure_ascii=False), encoding="utf-8")
    r2 = QGC.compare_agg(cands, b)
    assert (
        not r2["within"]
        and r2["metrics"]["kept"]["verdict"] == "out"
        and r2["alarm"] == ["kept 상대 차가 허용 폭 0.15 밖"]
    )
    assert QGC.main([str(cands), str(b), "--agg"]) == 0
    assert QGC.compare_agg(cands, b, 0.5)["alarm"] == []
    assert QGC.main([str(cands), str(b), "--agg", "--tol", "x"]) == 2


def test_sheet_quality_from_base(tmp_path: Path) -> None:
    out, sts, vp = _world(tmp_path)
    sp = {"target": T3._ref(out, sts["new"]["qverify"], "qv"), "verify_report": T3._ref(out, sts["new"]["qv_report"], "rep"), "cands": vp["cands"],
          "chunks": vp["chunks"], "leak_list": vp["leak_list"], "insp_seed": 3, "accepted_share": 0.2, "dropped_share": 0.1, "min_per_stratum": 5,
          "repeat_share": 0.3, "strata_by": "source", "axes_rule": "qg-insp-3",
          "compare_report": [T3._ref(out, sts["base"]["qv_report"], "b"), T3._ref(out, sts["rerun"]["qv_report"], "r")]}  # fmt: skip
    code, s0, log = SX.run("inspect-sheet", sp, out, tmp_path / "sh0", env=ENV)
    assert code == 0, log[-3000:]
    code, ss, log = SX.run(
        "inspect-sheet", {**sp, "quality_from": "base"}, out, tmp_path / "sh", env=ENV
    )
    assert code == 0, log[-3000:]
    assert ss["insp_sheet"] != s0["insp_sheet"]
    k0 = json.loads((out / s0["insp_sheet"] / "key.json").read_text())
    assert not any("quality" in k for k in k0["items"])  # 주지 않으면 열쇠에 칸 없음
    sdir = out / ss["insp_sheet"]
    sh = json.loads((sdir / "sheet.json").read_text())
    key = json.loads((sdir / "key.json").read_text())
    qs = {k: v for k, v in sh["strata"].items() if v["layer"] == "q"}
    assert qs and all(v["reused"] + v["added"] == v["drawn"] for v in qs.values())
    qk = [k for k in key["items"] if k.get("quality")]
    assert len(qk) == sum(v["drawn"] for v in qs.values())
    assert sum(1 for k in qk if k["layer"] == "q") == sum(v["added"] for v in qs.values())
    # 청크 층 문항 = 기존판 채택(신규판 채택이 아님)
    from pmodel_respgen import _frame as F  # noqa: PLC0415

    base_acc = {
        str(o["id"])
        for o in F.iter_shards(out / sts["base"]["qv_report"] / "outcomes")
        if o["status"] in ("pass", "pass_split")
    }
    ch_items = {i for k in key["items"] if k["kind"] == "chunk" for i in k["items"]}
    assert ch_items <= base_acc
    # 시작 전 검사 — 기존판이 없으면 거부
    bad = {**sp, "quality_from": "base"}
    del bad["compare_report"]
    code, _s, log = SX.run("inspect-sheet", bad, out, tmp_path / "sh-bad", env=ENV)
    assert code != 0 and "params.quality_from" in log
    # 반입 — quality_base 칸
    run_dir = tmp_path / "imp"
    files = GG._judge_v2(sdir, run_dir)
    ip = {
        "sheet": T3._ref(out, ss["insp_sheet"], "sheet"),
        "judgements": files,
        "axes_rule": "qg-insp-3",
        "sensitivity_min": 0.5,
    }
    code, si, log = SX.run("inspect-import", ip, out, run_dir, env=ENV)
    assert code == 0, log[-3000:]
    doc = json.loads((out / si["inspection"] / "inspection.json").read_text())
    qb = doc["quality_base"]
    assert qb["rule"] == "qg-insp-q-1" and qb["sampled"] == len(qk)
    assert qb["by_axis"]["answer_correct"]["sample"]["fail"] == 0  # 가짜 판정 = 모든 축 pass
    assert qb["unmapped"]["items"] >= 0
    # qg-tally 가 반입을 받으면 포괄·품질 칸이 참
    tp = {"verified": [T3._ref(out, sts["new"]["qverify"], "v")], "list": vp["chunks"][0], "scope": "upto",
          "inspections": [T3._ref(out, si["inspection"], "i")]}  # fmt: skip
    code, st, log = SX.run("qg-tally", tp, out, tmp_path / "tally", env=ENV)
    assert code == 0, log[-3000:]
    t = json.loads((out / st["qg_tally"] / "tally.json").read_text())
    assert t["noderiv"]["coverage"]["judge"] is not None
    assert t["noderiv"]["quality"]["inspections"][0]["quality_base"]["rule"] == "qg-insp-q-1"
    assert t["shards"][0]["effective_accepted"]["basis"] in ("shard", None)
