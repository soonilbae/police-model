# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, N812
"""판정 방식 비교 `judge_compare` 종단(합성 judge_rerun·gen_audit·기준 장부 → 산출·postcheck) + compare 의 생성 칸 꼴 갈래(GE84) — 가짜 엔진, 네트워크 없음.

judge_compare 는 실행 틀 안에서(같은 프로세스) 부른다 — 입력 경계 재검사 함수(rejudge·audit 의 것)는 이 시험에서 빈 목록으로 갈음한다(각 모듈 시험이 따로 봄)."""

from __future__ import annotations

import json

import pytest
import rephrase_testlib as T
from pmodel_rephrase import _frame as F
from pmodel_rephrase import checks as CK
from pmodel_rephrase._vendor.pmodel_gen import audit as AUv
from pmodel_rephrase._vendor.pmodel_gen import gencli as GC
from pmodel_rephrase._vendor.pmodel_gen import judgecmp as JC
from pmodel_rephrase._vendor.pmodel_gen import rejudge as RJv
from pmodel_rephrase.cli import GENTOOL
from test_compare import arm, compare, report

UNITS = ["u0", "u1", "u2", "u3"]


def _base(out):
    def write(d):
        F.write_json(d / "units.json", {"tool": "rephrase", "model": {"name": "qwen-x"}})
        F.write_sharded(
            d / "units",
            [{"id": u, "unit_id": u, "status": "generated", "attempts": []} for u in UNITS],
        )
        F.write_sharded(
            d / "calls",
            [
                {
                    "cell": "gen",
                    "unit_id": u,
                    "response": {"raw": {"usage": {"prompt_tokens": 90, "completion_tokens": 10}}},
                }
                for u in UNITS
            ],
        )

    return T._write(out, "rephrase", "base-units", "generation_units", write, {"seed": 3})


def _audit(out):
    rows = [
        {"row_id": f"r{u}", "round": "audit14", "layer": "judge_pass", "text_sha256": f"s{u}"}
        for u in UNITS
    ]
    labels = [
        {"row_id": f"r{u}", "round": "audit14", "reviewer": r, "defect": u == "u1"}
        for u in UNITS
        for r in "AB"
    ]

    def write(d):
        F.write_json(
            d / "audit.json",
            {"tool": "rephrase", "rounds": [{"round": "audit14"}], "superseded": []},
        )
        F.write_sharded(d / "rows", rows)
        F.write_sharded(d / "labels", labels)

    return T._write(out, "rephrase", "dev-audit", "gen_audit", write, {"x": 1})


def _rerun(out, name, kind, outcomes, *, limit=None, tok=(100, 10)):
    items = [
        {
            "item_id": f"i{u}",
            "origin": "both",
            "unit_id": u,
            "attempt": 0,
            "outcome": outcomes[i],
            "row_ids": [f"r{u}"],
            "tokens": {"prompt": tok[0], "completion": tok[1], "reasoning": 0},
            "latency_ms": 10.0,
            "stratum": "law",
        }
        for i, u in enumerate(UNITS)
    ]

    def write(d):
        F.write_json(
            d / "rejudge.json",
            {
                "tool": "rephrase",
                "arm": {"name": name, "mode": name, "kind": kind},
                "items_digest": "D",
                "limit": limit,
                "base": {"content_id": BASE["content_id"]},
                "checker_version": "ck-1",
                "pack": {"request_digest": "R", "check_digest": "C"},
                "probe": {"n": 2, "caught": 1, "caught_by_kind": {"num": 1}, "by_kind": {"num": 2}},
            },
        )
        F.write_sharded(d / "items", items)
        F.write_sharded(d / "calls", [{"cell": "judge", "unit_id": u} for u in UNITS])

    return T._write(
        out, "rephrase", f"rejudge-{name}", "judge_rerun", write, {"arm": name, "limit": limit}
    )


BASE: dict = {}


@pytest.fixture
def jc(tmp_path, monkeypatch):
    out = tmp_path / "output"
    BASE.clear()
    BASE.update(_base(out))
    aud = _audit(out)
    cur = _rerun(out, "current", "reference", ["pass", "pass", "fail", "pass"])
    sng = _rerun(out, "single", "cost", ["pass", "fail", "fail", "pass"], tok=(40, 4))
    monkeypatch.setattr(RJv, "rerun_boundary_problems", lambda d: [], raising=False)
    monkeypatch.setattr(AUv, "dev_audit_boundary_problems", lambda d: [], raising=False)
    raw = {
        "judge_arms": [cur, sng],
        "audits": [aud],
        "base": dict(BASE),
        "acceptance_drop_max_pp": 3.0,
        "defect_rise_max_pp": 5.0,
        "require_cost_reduction": True,
        "quality_cost_cap": 1.5,
        "defect_decide_on": "point_with_bounds",
        "new_pass_topup_max": 40,
        "quality_target": {
            "defect_max_pct": {"rephrase": 10},
            "sample_size": [100, 120],
            "c1_rejected_layer": [40, 60],
        },
    }
    return out, raw


def test_judge_compare_end_to_end_and_postcheck(jc):
    out, raw = jc
    assert GC.precheck(GENTOOL, "judge_compare", raw, out) == []
    res = JC.run_judge_compare(GENTOOL, raw=raw, out=out, bundle={"outputs": {}}, argv=[], t0=0.0)
    d = out / res["judge_report"]
    doc = json.loads((d / "judge_compare.json").read_text())
    assert doc["reference_arm"] == "current" and [a["name"] for a in doc["arms"]] == [
        "current",
        "single",
    ]
    sg = doc["arms"][1]["metrics"]
    assert sg["accept_rate"] == {"n": 4, "accepted": 2, "rate": 0.5} and sg["capture"] == {
        "k": 1,
        "n": 1,
        "rate": 1.0,
    }
    assert doc["decision"][0]["arm"] == "single" and doc["decision"][0]["outcome"] in (
        "reject",
        "needs_labels",
        "adopt",
    )
    assert {x["role"] for x in doc["inputs"]} == {"judge_arms", "audits", "base"}
    md = (d / "judge_compare.md").read_text(encoding="utf-8")
    assert "참고 — 개발 묶음 추정" in md and "채택 판정" in md
    ms = json.loads((d / "measures.json").read_text())
    assert ms["rephrase.judge_compare.decision"] == {"single": doc["decision"][0]["outcome"]}
    assert CK.postcheck(d, out=out) == []
    # 같은 입력 다시 → 캐시
    res2 = JC.run_judge_compare(GENTOOL, raw=raw, out=out, bundle={"outputs": {}}, argv=[], t0=0.0)
    assert res2["cached"] == {"judge_report": True}
    # 음성 대조 — 산출 값 하나를 바꾸면 recompute 가 잡음
    doc["arms"][1]["metrics"]["accept_rate"]["rate"] = 0.9
    (d / "judge_compare.json").write_text(json.dumps(doc), encoding="utf-8")
    assert "judge_compare.recompute" in {x.item for x in CK.postcheck(d, out=out)}


def test_judge_compare_precheck_negative_controls(jc):
    out, raw = jc
    lim = _rerun(out, "single", "cost", ["pass"] * 4, limit=20)
    got = GC.precheck(
        GENTOOL, "judge_compare", {**raw, "judge_arms": [raw["judge_arms"][0], lim]}, out
    )
    assert {f.item for f in got} == {"judge_compare.no_limit"} and got[
        0
    ].error == "judge_compare_setup_mismatch"
    got = GC.precheck(GENTOOL, "judge_compare", {**raw, "defect_rise_max_pp": None}, out)
    assert [(f.item, f.error) for f in got] == [("params.decided", "params_undecided")]
    got = GC.precheck(GENTOOL, "judge_compare", {**raw, "audits": None}, out)
    assert any(f.item == "params.schema" for f in got), "audits 필수(GE94)"


def test_judge_compare_runs_boundary_recheck(jc, monkeypatch):
    out, raw = jc
    monkeypatch.setattr(
        RJv, "rerun_boundary_problems", lambda d: ["rejudge.fields: 깨짐"], raising=False
    )
    got = GC.precheck(GENTOOL, "judge_compare", raw, out)
    assert {f.item for f in got} == {"inputs.boundary_recheck"} and len(got) == 2


# ───────────── compare — 생성 칸 꼴 비교(GE84): 같은 모델이면 하네스로 갈래를 가름 ─────────────


def test_compare_accepts_same_model_two_harnesses_and_rejects_duplicates(tmp_path):
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 3)
    ag = arm(out, c, r, b, tmp_path, "ag", T.model("qwen-x"))
    sc = arm(out, c, r, b, tmp_path, "sc", T.model("qwen-x"), harness="single_call")
    rc, st, log = compare(out, tmp_path, [ag, sc])
    assert rc == 0, log
    d, rep = report(out)
    assert sorted(x["arm"] for x in rep["rows"]) == ["qwen-x·agent", "qwen-x·single_call"]
    assert {x["harness"] for x in rep["rows"]} == {"agent", "single_call"}
    assert {(x["a"], x["b"]) for x in rep["diff"]} == {("qwen-x·agent", "qwen-x·single_call")}
    assert all(x["pair_labels"] is None for x in rep["rows"]), "짝 라벨 입력이 없으면 null"
    assert CK.postcheck(d, out=out) == []
    # 음성 대조 — 같은 모델·같은 하네스 둘은 거부
    ag2 = arm(
        out, c, r, b, tmp_path, "ag2", T.model("qwen-x"), knobs={"gen": ["refuse", "faithful"]}
    )
    rc, st, log = compare(out, tmp_path, [ag, ag2])
    assert rc == 2 and st["error_type"] == "compare_setup_mismatch", log
    assert "같은 모델·같은 하네스" in json.dumps(st["failures"], ensure_ascii=False)
    # 음성 대조 — 같은 모델인데 하네스 밖 설정(경계어)이 다르면 거부
    sc2 = arm(
        out,
        c,
        r,
        b,
        tmp_path,
        "sc2",
        T.model("qwen-x"),
        harness="single_call",
        boundary_terms=["이상"],
    )
    rc, st, log = compare(out, tmp_path, [ag, sc2])
    assert rc == 2 and st["error_type"] == "compare_setup_mismatch", log
