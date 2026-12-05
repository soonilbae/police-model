# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: E501
"""R-qv3(respgen.md §35.36 — 판정 필터 강화 qv-3) 구현자 최소 자기 시험 — 계약·골든·음성 대조의 정본 시험은 test-engineer 몫.

가짜 31B(qgen 판 2) → 가짜 gpt-oss(판 3 인용 축 넷 · 반복 판정 m = 3 · 심은 결함 plant-1) — 처분 줄 칸 · 반사실 처분 · 사본 격리 · 시작 전 검사.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import qg_compat_golden as GG
import qgen_fx as Q
import qverify_fx as V
import self_fx as SX

T1 = {"name": "t1", "report_only": ["qv.axis.scope_terms", "qv.axis.modality_quote", "qv.axis.source_identifiable",
                                     "qv.axis.question_determinate", "qv.axis.general_knowledge"], "votes_drop_at_k": None}  # fmt: skip


def _cands(tmp: Path, name: str) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    out = tmp / name / "out"
    out.mkdir(parents=True)
    pr = json.loads(json.dumps(Q.PROFILES["cpt"]))
    pr["forms"]["kci"] = ["span_q", "tf_fix", "reverse_q"]
    qp = Q.world(out, mode="cpt", profile=pr, gen_rule="qg-gen-2", rows=GG._rows_v2())  # noqa: SLF001
    code, st, log = SX.run("qgen", qp, out, tmp / name / "qg", env=GG._faults_v2())  # noqa: SLF001
    assert code == 0, log[-3000:]
    return out, qp, Q.read(out, st) | {"status": st}


def _v3(
    tmp: Path,
    name: str,
    *,
    knobs: dict[tuple[str, str, int | None], Any] | None = None,
    **over: Any,
) -> tuple[int, dict[str, Any], str, Path, dict[str, Any]]:
    out, qp, qg = _cands(tmp, name)
    vp = V.world(
        out,
        qp,
        qg,
        mode="cpt",
        verify_rule="qv-3",
        filter_table=dict(T1),
        votes_m=3,
        plant_rule="plant-1",
        plant_per_kind=1,
    )
    vp["profile"] = qp["profile"]
    vp.update(over)
    info = V.info_of(qg)
    with V.FakeVerifier(info) as srv:
        for k, v in (knobs or {}).items():
            srv.plan[k] = v
        code, st, log = V.run(vp, out, tmp / name / "qv", env=V.env(srv.port))
    return code, st, log, out, {"info": info, "qg": qg, "vp": vp}


def test_qv3_outcome_lines_cf_and_plants(tmp_path: Path) -> None:
    out, _qp, qg = _cands(tmp_path, "probe")
    live = [r for r in qg["cands"] if r["status"] == "candidate"]
    from pmodel_respgen import qvprompt as QP  # noqa: PLC0415

    target = sorted(live, key=lambda r: r["id"])[0]
    knobs = {("axis.scope_terms", QP.visible(target), None): "yes"}
    code, st, log, out, w = _v3(tmp_path, "w", knobs=knobs)
    assert code == 0, log[-3000:]
    got = V.read(out, st)
    rep, rows = got["report"], got["outcomes"]
    assert got["header"]["judge_pack"]["verify_rule"] == "qv-3"
    assert (
        got["header"]["rule_versions"].get("qv-3") == "qv-3"
        and "plant-1" in got["header"]["rule_versions"]
    )
    assert all(set(r) >= {"checks", "votes", "cf"} for r in rows)
    one = next(r for r in rows if r["id"] == target["id"])
    assert (
        one["votes"]["qv.axis.scope_terms"]["m"] == 3
        and one["votes"]["qv.axis.scope_terms"]["k"] >= 1
    )
    if one["status"] in ("pass", "pass_split"):
        # 보고만 — 실제 처분은 통과, 반사실(그 축이 탈락 권한을 가졌다면)은 탈락
        assert one["cf"]["qv.axis.scope_terms"]["status"] == "dropped"
        assert one["cf"]["qv.axis.scope_terms"]["reason"] == "qv.axis.scope_terms"
        assert "report_only:qv.axis.scope_terms" in one["tags"]
    # 심은 사본 — 보고에만 · 기록·처분 줄 밖
    pids = {x["plant_id"] for x in rep["planted"]}
    assert pids and all(p.startswith("plant:") for p in pids)
    assert not pids & {r["id"] for r in got["records"]} and not pids & {r["id"] for r in rows}
    assert got["measures"]["respgen.qverify.planted"]["planted"] == len(pids)
    assert got["measures"]["respgen.qverify.votes"]["by_call"]["qv.axis.scope_terms"]["m"] == 3
    # 끝점에는 사본 요청도 갔음(일반 문항과 같은 요청 꼴 — 요청 몸통에 id 없음)
    assert any(c["unit"].startswith("plant:") for c in got["calls"])
    assert all("plant" not in json.dumps(c["request"], ensure_ascii=False) for c in got["calls"])


def test_qv3_same_bytes_twice(tmp_path: Path) -> None:
    a = _v3(tmp_path, "a")
    b = _v3(tmp_path, "b")
    assert a[0] == 0 and b[0] == 0, (a[2][-2000:], b[2][-2000:])
    ra, rb = V.read(a[3], a[1]), V.read(b[3], b[1])
    assert ra["manifest"]["content_id"] == rb["manifest"]["content_id"]
    assert ra["rep_manifest"]["content_id"] == rb["rep_manifest"]["content_id"]


def test_qv3_precheck_promotion_and_plant_values(tmp_path: Path) -> None:
    bad_table = dict(
        T1,
        report_only=[
            "qv.axis.scope_terms",
            "qv.axis.modality_quote",
            "qv.axis.source_identifiable",
            "qv.axis.general_knowledge",
        ],
    )
    code, _st, log, _o, _w = _v3(tmp_path, "p1", filter_table=bad_table)
    assert code != 0 and "params.filter_table" in log and "qv.axis.question_determinate" in log
    code, _st, log, _o, _w = _v3(tmp_path, "p2", plant_per_kind=None)
    assert code != 0 and "plant_per_kind" in log
    code, _st, log, _o, _w = _v3(tmp_path, "p3", filter_table=None)
    assert code != 0 and "filter_table" in log


def test_plant_isolation_negative_control() -> None:
    from pmodel_respgen import qvrun as QR  # noqa: PLC0415

    rec = {
        "id": "plant:scope_widen:qg:x",
        "messages": [{"role": "user", "content": "질문"}, {"role": "assistant", "content": "답"}],
    }
    assert QR.plant_isolation([rec], ["plant:scope_widen:qg:x"], [("다른 글", "답")])
    ok = {
        "id": "qg:cpt:a",
        "messages": [{"role": "user", "content": "질문"}, {"role": "assistant", "content": "답"}],
    }
    assert not QR.plant_isolation(
        [ok], ["plant:scope_widen:qg:x"], [("질문", "다른 답")]
    )  # 값 바꿈 — 질문은 같고 답만 다름 = 격리됨
    assert QR.plant_isolation(
        [ok], ["plant:scope_widen:qg:x"], [("질문", "답")]
    )  # 같은 짝이 섞이면 잡음


# ───────────────────────────── 판정 시트·반입 판 3(qg-insp-3) · insp-tally ─────────────────────────────


def _ref(out: Path, rel: str, name: str) -> dict[str, str]:
    return {
        "ref": f"art://respgen/{name}",
        "content_id": json.loads((out / rel / "manifest.json").read_text())["content_id"],
        "path": "<output>/" + rel,
    }


def _cpt_world(tmp: Path) -> tuple[Path, dict[str, Any], dict[str, Any], dict[str, Any]]:
    """같은 후보에 기존판 qv-2 · 기존판 반복(씨앗만 다름) · 신규판 qv-3(심기 · m = 3) — 짝 대조 재료."""
    out, qp, qg = _cands(tmp, "w")
    info = V.info_of(qg)
    sts: dict[str, Any] = {}
    for tag, over in (("base", {"verify_rule": "qv-2"}), ("rerun", {"verify_rule": "qv-2", "verify": {**V.VERIFY, "seeds": [21, 22]}}),
                      ("new", {"verify_rule": "qv-3", "filter_table": dict(T1), "votes_m": 3, "plant_rule": "plant-1", "plant_per_kind": 1})):  # fmt: skip
        vp = V.world(out, qp, qg, mode="cpt", **over)
        vp["profile"] = qp["profile"]
        with V.FakeVerifier(info) as srv:
            code, st, log = V.run(vp, out, tmp / f"qv-{tag}", env=V.env(srv.port))
        assert code == 0, log[-3000:]
        sts[tag] = st
    return out, qp, qg, {"sts": sts, "vp": vp}


def test_qg_insp_3_sheet_import_tally(tmp_path: Path) -> None:
    out, _qp, _qg, w = _cpt_world(tmp_path)
    sts, vp = w["sts"], w["vp"]
    sp = {"target": _ref(out, sts["new"]["qverify"], "qv"), "verify_report": _ref(out, sts["new"]["qv_report"], "rep"), "cands": vp["cands"],
          "chunks": vp["chunks"], "leak_list": vp["leak_list"], "insp_seed": 3, "accepted_share": 0.2, "dropped_share": 0.1, "min_per_stratum": 5,
          "repeat_share": 0.3, "strata_by": "source", "axes_rule": "qg-insp-3",
          "compare_report": [_ref(out, sts["base"]["qv_report"], "b"), _ref(out, sts["rerun"]["qv_report"], "r")]}  # fmt: skip
    code, ss, log = SX.run(
        "inspect-sheet", sp, out, tmp_path / "sh", env={"PMODEL_RESPGEN_FAKE_NDB": "1"}
    )
    assert code == 0, log[-3000:]
    sdir = out / ss["insp_sheet"]
    sh = json.loads((sdir / "sheet.json").read_text())
    key = json.loads((sdir / "key.json").read_text())
    assert sh["rule"] == "qg-insp-3" and sh["planted_commit"] and sh["change"]["variants"]
    assert all(set(x) == {"insp_id", "kind"} for x in sh["items"])
    kids = {k["insp_id"] for k in key["items"]}
    hidden = {x["insp_id"] for x in sh["items"]} - kids
    assert hidden, "심은 사본이 시트에 섞여야 함(열쇠 밖)"
    assert not any("plant:" in json.dumps(k, ensure_ascii=False) for k in key["items"])
    assert all("code_checks" in k for k in key["items"] if k["kind"] == "verify")
    run_dir = tmp_path / "imp"
    files = GG._judge_v2(sdir, run_dir)  # noqa: SLF001 — 모든 축 pass 가짜 판정
    ip = {
        "sheet": _ref(out, ss["insp_sheet"], "sheet"),
        "judgements": files,
        "axes_rule": "qg-insp-3",
        "sensitivity_min": 0.5,
    }
    code, si, log = SX.run("inspect-import", ip, out, run_dir, env={"PMODEL_RESPGEN_FAKE_NDB": "1"})
    assert code == 0, log[-3000:]
    doc = json.loads((out / si["inspection"] / "inspection.json").read_text())
    assert doc["rule"] == "qg-insp-3"
    ins = doc["sensitivity"]["rows"]["inspector"]
    assert sum(d["planted"] for d in ins["by_kind"].values()) == len(hidden)
    assert ins["detected"] == 0  # 모두 pass 로 판정 — 놓침
    assert doc["grade"] in ("LOW", "UNDECIDED")
    fq = doc["filter_quality"]
    c = fq["counts"]["sample"]
    assert fq["n"] == c["a"] + c["b"] + c["c"] + c["d"]
    assert set(doc["change"]["variants"]) >= {"actual", "rerun"}
    assert doc["by_check"]
    # 묶음 — 같은 반입 둘을 받을 수 없고(같은 id) 하나로 셈
    tp = {"inspections": [_ref(out, si["inspection"], "insp")], "sensitivity_min": 0.5}
    code, st, log = SX.run(
        "insp-tally", tp, out, tmp_path / "tally", env={"PMODEL_RESPGEN_FAKE_NDB": "1"}
    )
    assert code == 0, log[-3000:]
    t = json.loads((out / st["insp_tally"] / "tally.json").read_text())
    assert len(t["groups"]) == 1
    g = next(iter(t["groups"].values()))
    assert all(
        x["authority_suggestion"] in ("keep", "promote", "demote", "insufficient")
        for x in g["by_check"].values()
    )


def test_qg_insp_3_sft_failed_responses_layer(tmp_path: Path) -> None:
    """SFT — qanswer 장부를 다시 돌린 1차 응답 탈락 층 ⓡb(리뷰 101120Z ④)가 시트에 들고 반입이 거름 전·후 결함률을 셈."""
    import qanswer_fx as W  # noqa: PLC0415

    out = tmp_path / "out"
    out.mkdir()
    pr = json.loads(json.dumps(W.PROFILE_SFT))
    qp = Q.world(out, mode="sft", profile=pr, gen_rule="qg-gen-2")
    code, st, log = SX.run("qgen", qp, out, tmp_path / "qg")
    assert code == 0, log[-3000:]
    qg = Q.read(out, st) | {"status": st}
    vp = V.world(
        out,
        qp,
        qg,
        mode="sft",
        verify_rule="qv-3",
        filter_table={
            **T1,
            "report_only": [x for x in T1["report_only"] if x != "qv.axis.general_knowledge"],
        },
    )
    vp["profile"] = pr
    with V.FakeVerifier(V.info_of(qg)) as srv:
        code, sv, log = V.run(vp, out, tmp_path / "qv", env=V.env(srv.port))
    assert code == 0, log[-3000:]
    w = {"out": out, "qp": qp, "vp": vp, "qg": qg, "qv": V.read(out, sv), "qv_status": sv}
    ap = W.world(w)
    with W.FakeClaims() as srv:
        code, sa, log = SX.run("qanswer", ap, out, tmp_path / "qa", env=W.env(srv.port))
    assert code == 0, log[-3000:]
    sp = {"target": _ref(out, sv["qverify"], "qv"), "answers": _ref(out, sa["qanswer"], "qa"), "verify_report": _ref(out, sv["qv_report"], "rep"),
          "cands": vp["cands"], "chunks": vp["chunks"], "leak_list": vp["leak_list"], "insp_seed": 3, "accepted_share": 0.2, "dropped_share": 0.1,
          "min_per_stratum": 5, "repeat_share": 0.3, "strata_by": "source", "axes_rule": "qg-insp-3"}  # fmt: skip
    code, ss, log = SX.run(
        "inspect-sheet", sp, out, tmp_path / "sh", env={"PMODEL_RESPGEN_FAKE_NDB": "1"}
    )
    assert code == 0, log[-3000:]
    sdir = out / ss["insp_sheet"]
    sh = json.loads((sdir / "sheet.json").read_text())
    assert sh["first_responses"]["responses"] > 0
    key = json.loads((sdir / "key.json").read_text())
    rb = [k for k in key["items"] if k["layer"] == "rb"]
    assert rb and all(k["route_p1"] in ("gen_failed", "claim_failed") for k in rb)
    assert "fact_error" in sh["axes"]["rationale"]["judged"]
    run_dir = tmp_path / "imp"
    files = GG._judge_v2(sdir, run_dir)  # noqa: SLF001
    ip = {
        "sheet": _ref(out, ss["insp_sheet"], "sheet"),
        "judgements": files,
        "axes_rule": "qg-insp-3",
    }
    code, si, log = SX.run("inspect-import", ip, out, run_dir, env={"PMODEL_RESPGEN_FAKE_NDB": "1"})
    assert code == 0, log[-3000:]
    doc = json.loads((out / si["inspection"] / "inspection.json").read_text())
    qf = doc["qanswer_filter"]
    assert qf["before"]["judged"] >= len([k for k in rb]) and qf["gen_filter"]["n"] >= 1
    assert doc["grade"] == "UNDECIDED"  # 심은 결함 없음


def test_exact_lower_and_residual_alarm() -> None:
    """사람 결정 D2-1283 ①② — 단측 95% 정확 이항 하한 · 잔존 결함 경보선."""
    from pmodel_respgen import insp3 as I3  # noqa: PLC0415

    assert I3.exact_lower(0, 8) == 0.0 and I3.exact_lower(3, 0) is None
    assert abs(I3.exact_lower(8, 8) - 0.05 ** (1 / 8)) < 1e-5  # 전부 탐지 — 하한 = α^(1/n)
    assert (
        I3.exact_lower(6, 8) < 0.5 < I3.exact_lower(8, 8)
    )  # 6/8 관측 0.75 여도 묶음 하나로는 기준 충족 아님
    t = I3._target({"cpt": {"residual_max": 0.20}}, "cpt")  # noqa: SLF001
    assert I3.residual_alarm({"residual_defect": 0.25}, t)["alarm"] is True
    assert I3.residual_alarm({"residual_defect": 0.20}, t)["alarm"] is False
    assert I3.residual_alarm({"residual_defect": None}, t)["alarm"] is None
    assert I3.residual_alarm({"residual_defect": 0.9}, I3._target(None, "cpt")) is None  # noqa: SLF001


def test_qg_insp_3_mass_fixed_counts(tmp_path: Path) -> None:
    """생산 묶음 고정 표본 수(D2-1283 ②) — 통과 원천별 ≤ 5 · 검증 탈락 사유별 ≤ 3 · 생성 탈락 사유별 ≤ 2 · 청크 층·같은 사실 쌍 없음."""
    out, _qp, _qg, w = _cpt_world(tmp_path)
    sts, vp = w["sts"], w["vp"]
    sp = {"target": _ref(out, sts["new"]["qverify"], "qv"), "verify_report": _ref(out, sts["new"]["qv_report"], "rep"), "cands": vp["cands"],
          "chunks": vp["chunks"], "leak_list": vp["leak_list"], "insp_seed": 3, "accepted_share": 0.2, "dropped_share": 0.1, "min_per_stratum": 5,
          "repeat_share": 0.2, "strata_by": "source", "axes_rule": "qg-insp-3",
          "mass": {"pass_per_source": 5, "vdrop_per_reason": 3, "gdrop_per_reason": 2}}  # fmt: skip
    code, ss, log = SX.run(
        "inspect-sheet", sp, out, tmp_path / "sh", env={"PMODEL_RESPGEN_FAKE_NDB": "1"}
    )
    assert code == 0, log[-3000:]
    sh = json.loads((out / ss["insp_sheet"] / "sheet.json").read_text())
    for k, st in sh["strata"].items():
        cap = {"a": 5, "b": 3, "p": 3, "c": 2}.get(st["layer"])
        if cap:
            assert st["drawn"] == min(cap, st["population"]), (k, st)
    assert not any(k.startswith("k|") or k == "p|same_fact" for k in sh["strata"])
    sp2 = dict(sp, axes_rule="qg-insp-2")
    code, _s, log = SX.run(
        "inspect-sheet", sp2, out, tmp_path / "sh2", env={"PMODEL_RESPGEN_FAKE_NDB": "1"}
    )
    assert code != 0  # 판 2 시트는 mass 를 받지 않음


def _sft_bias(tmp: Path, name: str, **over: Any) -> tuple[int, dict[str, Any], str, Path]:
    out = tmp / name / "out"
    out.mkdir(parents=True)
    pr = json.loads(json.dumps(Q.PROFILES["sft"]))  # 4지 꼴이 있는 프로필
    qp = Q.world(out, mode="sft", profile=pr, gen_rule="qg-gen-2")
    code, st, log = SX.run("qgen", qp, out, tmp / name / "qg")
    assert code == 0, log[-3000:]
    qg = Q.read(out, st) | {"status": st}
    t1 = {**T1, "report_only": [x for x in T1["report_only"] if x != "qv.axis.general_knowledge"]}
    vp = V.world(out, qp, qg, mode="sft", verify_rule="qv-3", filter_table=t1, **over)
    vp["profile"] = pr
    with V.FakeVerifier(V.info_of(qg)) as srv:
        code, sv, log = V.run(vp, out, tmp / name / "qv", env=V.env(srv.port))
    return code, sv, log, out


def test_qv3_bias_probe_swap(tmp_path: Path) -> None:
    """판정자 편향 짝 swap-1(장부 D2-1285 ②) — 4지 일반 후보만 보기 순서를 뒤집어 한 번 더 · 보고만(처분 불변) · 주지 않으면 칸 없음."""
    code, st, log, out = _sft_bias(tmp_path, "b", bias_probe="swap-1")
    assert code == 0, log[-3000:]
    g = V.read(out, st)
    b = g["header"]["bias"]
    assert (
        b["rule"] == "swap-1"
        and b["n"] >= 1
        and set(b["by_length_bin"]) <= {"le_-5", "mid", "ge_5", "unknown"}
    )
    assert g["report"]["bias"] == b and g["header"]["judge_pack"]["bias_probe"] == "swap-1"
    assert any(c["id"].split(":")[-1].startswith("bx#") for c in g["calls"])
    code2, st2, log2, out2 = _sft_bias(tmp_path, "nb")
    assert code2 == 0, log2[-3000:]
    g2 = V.read(out2, st2)
    assert g2["header"]["bias"] is None
    assert [r["status"] for r in g2["outcomes"]] == [
        r["status"] for r in g["outcomes"]
    ]  # 처분 불변
