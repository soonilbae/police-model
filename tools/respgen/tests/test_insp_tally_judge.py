# SPDX-License-Identifier: Apache-2.0
"""장부 D2-1290 감사 조치(QF1·QF13) — insp-tally 승격 불가 축 · 판정자 지시서 판을 묶음 열쇠에.

① 보고만 축 가운데 탈락 사유 닫힌 목록에 자리가 없는 것(qvaxes.PROMOTABLE_V3 밖 qv.axis.* — 출처 특정·질문 결정성)은 승격 조건을 다 갖춰도
   promote 대신 insufficient(사유 「탈락 사유 닫힌 목록에 자리 없음 — 계약 보완 전」) — 음성 대조: 같은 수치의 승격 가능 축(scope_terms)은 promote.
② 판 3 반입이 판정자 지시서 {path, sha256} 를 judge.instructions 에 남기고 insp-tally 가 판정 모델·지시서 sha 로 묶음을 가름.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import qg_compat_golden as GG
import self_fx as SX
import test_qv3 as T3
from pmodel_respgen import insptally as TL
from pmodel_respgen import qvaxes as AX


def _doc(checks: dict[str, str], *, a: int = 30, c: int = 5, adopt: bool = True, model: str = "gpt-6.2-astra",
         sha: str | None = None) -> dict[str, Any]:  # fmt: skip
    """승격 조건(적중 ≥ 20 · 축 자기 일치 ≥ 0.80 · 탐지율 하한 ≥ 기준 · 정밀도 ≥ 0.5 · 짝 대조 채택)을 모두 갖춘 합성 판 3 반입."""
    by_check = {
        chk: {"axis": chk.split(".")[-1], "authority": auth,
              "counts": {"weighted": {"a": a, "b": 2, "c": c, "d": 60}, "sample": {"a": a, "b": 2, "c": c, "d": 60}}}
        for chk, auth in checks.items()
    }  # fmt: skip
    return {
        "rule": "qg-insp-3",
        "mode": "cpt",
        "verify_pack": {"verify_rule": "qv-3", "filter_table": {"name": "t1"}},
        "endpoint_model": "gpt-oss-120b",
        "judge": {
            "model": model,
            "role": "inspector",
            "sandbox": "read-only",
            "instructions": None
            if sha is None
            else {"path": ".claude/agents/inspector.md", "sha256": sha},
        },  # fmt: skip
        "self_agreement": {
            "by_axis": {chk.split(".")[-1]: {"n": 20, "agree": 19} for chk in checks}
        },
        "sensitivity": {"rows": {"inspector": {"effective": 20, "detected": 20, "rate": 1.0}}},
        "filter_quality": {
            "counts": {
                "weighted": {"a": 1, "b": 1, "c": 1, "d": 1},
                "sample": {"a": 1, "b": 1, "c": 1, "d": 1},
            }
        },
        "by_check": by_check,
        "change": {"variants": {chk: {"adopt": {"ok": adopt}} for chk in checks}},
    }


SRC_ID = "qv.axis.source_identifiable"
QD = "qv.axis.question_determinate"
SCOPE = "qv.axis.scope_terms"


def test_promotable_set_matches_qverify_precheck() -> None:
    """출처 특정·질문 결정성은 승격 가능 목록 밖(qverify 시작 전 검사 params.filter_table 이 탈락 권한을 거부하는 바로 그 목록)."""
    assert SRC_ID not in AX.PROMOTABLE_V3 and QD not in AX.PROMOTABLE_V3
    assert SCOPE in AX.PROMOTABLE_V3


def test_no_drop_reason_axis_is_insufficient_not_promote() -> None:
    doc = _doc({SRC_ID: "report_only", QD: "report_only", SCOPE: "report_only"})
    t = TL.tally([("c1", doc)], sensitivity_min=0.5, targets=None)
    bc = next(iter(t["groups"].values()))["by_check"]
    # 음성 대조 — 같은 수치의 승격 가능 축은 promote(조건이 실제로 다 갖춰졌음을 보임)
    assert bc[SCOPE]["authority_suggestion"] == "promote" and bc[SCOPE]["why"] == []
    for chk in (SRC_ID, QD):
        assert bc[chk]["authority_suggestion"] == "insufficient", chk
        assert bc[chk]["why"] == [TL.NO_DROP_REASON], chk
    assert TL.NO_DROP_REASON == "탈락 사유 닫힌 목록에 자리 없음 — 계약 보완 전"


def test_no_drop_reason_axis_low_precision_stays_keep() -> None:
    """정밀도가 문턱 밑이면 승격할 까닭이 없으니 그대로 keep(사유 없음) — 승격 불가 표시는 승격 후보였을 때만."""
    t = TL.tally(
        [("c1", _doc({SRC_ID: "report_only"}, a=21, c=40))], sensitivity_min=0.5, targets=None
    )
    x = next(iter(t["groups"].values()))["by_check"][SRC_ID]
    assert x["authority_suggestion"] == "keep" and x["why"] == []


def test_no_drop_reason_axis_unadopted_change_names_contract_gap() -> None:
    """짝 대조 채택이 없어도 승격 불가 축은 「계약 보완 전」 사유(짝 대조를 갖춰도 승격할 수 없으므로)."""
    t = TL.tally(
        [("c1", _doc({SRC_ID: "report_only", SCOPE: "report_only"}, adopt=False))],
        sensitivity_min=0.5,
        targets=None,
    )
    bc = next(iter(t["groups"].values()))["by_check"]
    assert bc[SRC_ID]["why"] == [TL.NO_DROP_REASON]
    assert bc[SCOPE]["authority_suggestion"] == "insufficient" and "짝 대조" in bc[SCOPE]["why"][0]


def test_no_drop_reason_appended_when_already_insufficient() -> None:
    t = TL.tally([("c1", _doc({SRC_ID: "report_only"}, a=3))], sensitivity_min=0.5, targets=None)
    x = next(iter(t["groups"].values()))["by_check"][SRC_ID]
    assert x["authority_suggestion"] == "insufficient"
    assert x["why"][0].startswith("적중 ") and x["why"][-1] == TL.NO_DROP_REASON


def test_judge_version_splits_groups() -> None:
    s1, s2 = "a" * 64, "b" * 64
    d1 = _doc({SCOPE: "report_only"}, sha=s1)
    d2 = _doc({SCOPE: "report_only"}, sha=s1)
    d3 = _doc({SCOPE: "report_only"}, sha=s2)
    d4 = _doc({SCOPE: "report_only"}, sha=s2, model="other-model")
    one = TL.tally([("c1", d1), ("c2", d2)], sensitivity_min=0.5, targets=None)
    assert len(one["groups"]) == 1 and one["change_points"] == []
    g = next(iter(one["groups"].values()))
    assert g["judge"] == {"model": "gpt-6.2-astra", "instructions_sha256": s1}
    many = TL.tally([("c1", d1), ("c3", d3), ("c4", d4)], sensitivity_min=0.5, targets=None)
    assert sorted(many["groups"]) == [
        "cpt|qv-3|t1|gpt-oss-120b|gpt-6.2-astra|aaaaaaaaaaaa",
        "cpt|qv-3|t1|gpt-oss-120b|gpt-6.2-astra|bbbbbbbbbbbb",
        "cpt|qv-3|t1|gpt-oss-120b|other-model|bbbbbbbbbbbb",
    ]
    assert [c["changed"] for c in many["change_points"]] == [["judge"], ["judge"]]
    # 지시서를 남기지 않은 반입은 「-」 묶음(지시서를 남긴 반입과 섞이지 않음)
    none = TL.tally(
        [("c1", d1), ("c5", _doc({SCOPE: "report_only"}))], sensitivity_min=0.5, targets=None
    )
    assert len(none["groups"]) == 2 and any(k.endswith("|-") for k in none["groups"])


def _sheet(tmp: Path) -> tuple[Path, dict[str, Any]]:
    out, _qp, _qg, w = T3._cpt_world(tmp)  # noqa: SLF001
    sts, vp = w["sts"], w["vp"]
    sp = {"target": T3._ref(out, sts["new"]["qverify"], "qv"), "verify_report": T3._ref(out, sts["new"]["qv_report"], "rep"), "cands": vp["cands"],
          "chunks": vp["chunks"], "leak_list": vp["leak_list"], "insp_seed": 3, "accepted_share": 0.2, "dropped_share": 0.1, "min_per_stratum": 5,
          "repeat_share": 0.3, "strata_by": "source", "axes_rule": "qg-insp-3"}  # fmt: skip
    code, ss, log = SX.run(
        "inspect-sheet", sp, out, tmp / "sh", env={"PMODEL_RESPGEN_FAKE_NDB": "1"}
    )
    assert code == 0, log[-3000:]
    return out, ss


def test_import_records_judge_instructions_and_tally_splits(tmp_path: Path) -> None:
    out, ss = _sheet(tmp_path)
    sdir = out / ss["insp_sheet"]
    env = {"PMODEL_RESPGEN_FAKE_NDB": "1"}
    cids = []
    for tag, body in (("v1", "# 판정자 지시서 판 1\n"), ("v2", "# 판정자 지시서 판 2\n")):
        run_dir = tmp_path / f"imp-{tag}"
        files = GG._judge_v2(sdir, run_dir)  # noqa: SLF001
        (run_dir / "agents").mkdir(parents=True, exist_ok=True)
        (run_dir / "agents" / "inspector.md").write_text(body, encoding="utf-8")
        sha = hashlib.sha256(body.encode("utf-8")).hexdigest()
        ip = {"sheet": T3._ref(out, ss["insp_sheet"], "sheet"), "judgements": files, "axes_rule": "qg-insp-3",  # noqa: SLF001
              "judge_instructions": {"path": "agents/inspector.md", "sha256": sha}}  # fmt: skip
        # sha 가 지시서 바이트와 다르면 시작 전 거부(판정자 판이 바뀐 것)
        bad = copy.deepcopy(ip)
        bad["judge_instructions"]["sha256"] = "0" * 64
        code, _s, log = SX.run("inspect-import", bad, out, tmp_path / f"bad-{tag}", env=env)
        assert code != 0 and "insp.judge_instructions" in log, log[-2000:]
        code, si, log = SX.run("inspect-import", ip, out, run_dir, env=env)
        assert code == 0, log[-3000:]
        doc = json.loads((out / si["inspection"] / "inspection.json").read_text())
        assert doc["judge"]["instructions"] == {"path": "agents/inspector.md", "sha256": sha}
        assert doc["judge"]["model"] == "gpt-6.2-astra"
        cids.append(si["inspection"])
    # 판정자 지시서 판이 다른 두 반입 → 두 묶음 · 변경점 하나(judge)
    tp = {
        "inspections": [T3._ref(out, c, f"i{i}") for i, c in enumerate(cids)],
        "sensitivity_min": 0.5,
    }  # noqa: SLF001
    code, st, log = SX.run("insp-tally", tp, out, tmp_path / "tally", env=env)
    assert code == 0, log[-3000:]
    t = json.loads((out / st["insp_tally"] / "tally.json").read_text())
    assert len(t["groups"]) == 2
    assert [c["changed"] for c in t["change_points"]] == [["judge"]]
    m = json.loads((out / st["insp_tally"] / "measures.json").read_text())
    mt = m.get("respgen.inspect.tally") or m.get("measures", {}).get("respgen.inspect.tally")
    assert mt["inputs"] == 2 and mt["change_points"] == 1 and len(mt["groups"]) == 2
    assert all(set(g) == {"inspections", "alarm", "suggestions"} for g in mt["groups"].values())
    # 판 3 이 아닌 반입은 judge_instructions 를 받지 않음
    run_dir = tmp_path / "imp-v2rule"
    files = GG._judge_v2(sdir, run_dir)  # noqa: SLF001
    (run_dir / "agents").mkdir(parents=True, exist_ok=True)
    (run_dir / "agents" / "inspector.md").write_text("x", encoding="utf-8")
    ip2 = {"sheet": T3._ref(out, ss["insp_sheet"], "sheet"), "judgements": files, "axes_rule": "qg-insp-2",  # noqa: SLF001
           "judge_instructions": {"path": "agents/inspector.md", "sha256": hashlib.sha256(b"x").hexdigest()}}  # fmt: skip
    code, _s, log = SX.run("inspect-import", ip2, out, run_dir, env=env)
    assert code != 0 and "judge_instructions" in log, log[-2000:]
