# SPDX-License-Identifier: Apache-2.0
"""판정 방식 비교 `judge_compare`(엔진 설계 §E9.10 (다)) 순수 부분 시험 — 손으로 셈한 작은 표(갈래 셋·단위 20, 두 번 판정된 단위 포함)·채택 규칙 경계 여섯·
산출만으로 다시 셈(음성 대조)·같은 조건 검사 음성 대조. 네트워크·도구 없음(실행 틀은 가짜로 묶음)."""

from __future__ import annotations

import copy
from dataclasses import dataclass
from types import SimpleNamespace

import pytest
from pmodel_gen import bound
from pmodel_gen import judgecmp as JC

LAW = [f"u{i:02d}" for i in range(10)]
PREC = [f"u{i:02d}" for i in range(10, 20)]
TWICE = [
    f"u{i:02d}" for i in range(10, 15)
]  # 기준 장부에서 두 번 판정된 단위(첫 판정 탈락 → 고쳐 쓴 둘째 시도)


def _item(u: str, a: int, out: str, *, tok=(100, 10), origin="base") -> dict:
    return {
        "item_id": f"{u}-{a}",
        "origin": origin,
        "unit_id": u,
        "attempt": a,
        "outcome": out,
        "row_ids": [],
        "tokens": {"prompt": tok[0], "completion": tok[1], "reasoning": 0},
        "latency_ms": 100.0 + a,
        "stratum": "law" if u in LAW else "prec",
    }


def _arm(
    name: str, kind: str, outcomes: dict[tuple[str, int], str], tok=(100, 10), dev="fail"
) -> dict:
    items = []
    for u in LAW + PREC:
        for a in (0, 1) if u in TWICE else (0,):
            items.append(_item(u, a, outcomes.get((u, a), "fail"), tok=tok))
    d = _item("d1", 0, dev, tok=tok, origin="audit")
    d["attempt"] = None
    items.append(d)
    return {
        "name": name,
        "kind": kind,
        "mode": name,
        "items": items,
        "head": {
            "probe": {
                "n": 4,
                "caught": 3,
                "caught_by_kind": {"num": 2},
                "by_kind": {"num": 2, "neg": 2},
            }
        },
    }


def _ref_outcomes() -> dict:
    o = {(u, 0): "pass" for u in LAW}
    o |= {(u, 1): "pass" for u in TWICE}  # 첫 시도 탈락, 둘째 통과
    return o


def _arms() -> list[dict]:
    ref = _arm("current", "reference", _ref_outcomes())
    so = {(u, 0): "pass" for u in LAW[:8]}  # u08·u09 를 떨어뜨림(고쳐 쓰기 없어 잃음 2)
    so |= {(u, 1): "pass" for u in ("u10", "u11", "u12")}
    so |= {
        ("u13", 0): "pass",
        ("u13", 1): "pass",
        ("u15", 0): "pass",
    }  # u13 은 첫 시도 채택(새 통과분), u15 새 통과분
    single = _arm("single", "cost", so, tok=(50, 5), dev="pass")
    ao = _ref_outcomes()
    ao[("u03", 0)] = "fail"  # 결함 글을 잡음
    ao[("u15", 0)] = "pass"
    aligned = _arm("aligned", "quality", ao)
    return [ref, single, aligned]


def _audit(arms: list[dict]) -> list[tuple[dict, list[dict], list[dict]]]:
    rows, labels = [], []

    def lab(iid: str, a: bool | None, b: bool | None, *, layer="judge_pass", single=False) -> None:
        rid = f"r-{iid}"
        rows.append({"row_id": rid, "round": "audit14", "layer": layer, "text_sha256": f"s-{iid}"})
        for arm in arms:
            for it in arm["items"]:
                if it["item_id"] == iid:
                    it["row_ids"] = [rid]
        labels.append({"row_id": rid, "round": "audit14", "reviewer": "A", "defect": a})
        if not single:
            labels.append({"row_id": rid, "round": "audit14", "reviewer": "B", "defect": b})

    lab("u00-0", True, True)
    lab("u01-0", False, False)
    lab("u02-0", False, False)
    lab("u03-0", True, True)
    lab("u04-0", True, True, single=True)  # 감사자 하나 — 뺌
    lab("u10-1", True, True)
    lab("u11-1", False, False)
    lab("u12-1", True, False)  # 갈림
    lab("u13-1", False, False)
    lab("d1-0", True, True, layer="judge_fail")
    # qa-v1 꼴(defect null) 라벨은 무시
    labels.append({"row_id": "r-u01-0", "round": "audit5", "reviewer": "C", "defect": None})
    head = {"rounds": [{"round": "audit14"}], "superseded": []}
    return [(head, rows, labels)]


GEN_CALLS = [
    {
        "cell": "gen",
        "unit_id": u,
        "response": {"raw": {"usage": {"prompt_tokens": 900, "completion_tokens": 100}}},
    }
    for u in LAW + PREC
] + [
    {
        "cell": "judge",
        "unit_id": "u00",
        "response": {"raw": {"usage": {"prompt_tokens": 7, "completion_tokens": 7}}},
    }
]
CRIT = {
    "acceptance_drop_max_pp": 3.0,
    "defect_rise_max_pp": 5.0,
    "require_cost_reduction": True,
    "quality_cost_cap": 1.5,
    "defect_decide_on": "point_with_bounds",
    "new_pass_topup_max": 40,
}


def _report() -> dict:
    arms = _arms()
    auds = _audit(arms)
    return JC.build_report(
        "rephrase",
        arms,
        auds,
        GEN_CALLS,
        CRIT,
        seed=0,
        quality_target={"defect_max_pct": {"rephrase": 10}},
        inputs=[],
    )


def _m(doc: dict, name: str) -> dict:
    return next(a for a in doc["arms"] if a["name"] == name)["metrics"]


def test_hand_computed_table_units_not_items():
    doc = _report()
    ref, sg, al = _m(doc, "current"), _m(doc, "single"), _m(doc, "aligned")
    # 단위 셈(GE56) — 두 번 판정된 단위 5개가 있어도 분모는 단위 20
    assert [x["accept_rate"] for x in (ref, sg, al)] == [
        {"n": 20, "accepted": 15, "rate": 0.75},
        {"n": 20, "accepted": 13, "rate": 0.65},
        {"n": 20, "accepted": 15, "rate": 0.75},
    ]
    assert (ref["no_rewrite_lost"], sg["no_rewrite_lost"], al["no_rewrite_lost"]) == (0, 2, 1)
    assert ref["items_judged"] == {"n": 25, "pass": 15} and sg["items_judged"] == {
        "n": 25,
        "pass": 14,
    }
    # 결함 포착률 — 일치 결함 u00·u03·u10(1)·d1, 감사자 하나(u04)·갈림(u12)·qa-v1 꼴 라벨은 뺌
    assert ref["capture"] == {"k": 1, "n": 4, "rate": 0.25}
    assert sg["capture"] == {"k": 0, "n": 4, "rate": 0.0}
    assert al["capture"] == {"k": 2, "n": 4, "rate": 0.5}
    assert ref["normal_pass"] == {"k": 4, "n": 4, "rate": 1.0} and ref["label_split_excluded"] == 1
    # 판정 통과분 결함률 — 기준: 공통 = 채택 15, 라벨 law 2/4 · prec 1/3, 층 몫 law 10/15 · prec 5/15
    pd = ref["pass_defect"]
    assert pd["common"] == {
        "k": 3,
        "n": 7,
        "units": 15,
        "weighted": 0.444444,
        "unweighted": 0.428571,
        "filled_strata": [],
    }
    assert (pd["new_pass_n"], pd["point"], pd["optimistic"], pd["conservative"]) == (
        0,
        0.444444,
        0.444444,
        0.444444,
    )
    # single: 공통 11(law 8·prec 3, 라벨 law 2/4·prec 1/2), 새 통과분 2(u13 첫 시도·u15) — 라벨 없음 → 두 끝만, 추가 라벨 대상 2
    ps = sg["pass_defect"]
    assert ps["common"]["units"] == 11 and ps["common"]["weighted"] == 0.5 and ps["new_pass_n"] == 2
    assert (ps["optimistic"], ps["conservative"], ps["point"]) == (0.423077, 0.576923, None)
    assert sorted(ps["topup_pick"]) == ["u13-0", "u15-0"] and ps["topup"] is None
    assert ps["dev_estimate"] == {
        "k": 1,
        "n": 1,
        "rate": 1.0,
    }  # 개발 묶음 판정 탈락 층 「기준 탈락·X 통과」
    # aligned: 공통 14, 라벨 law 1/3·prec 1/3 → 1/3, 새 통과분 1
    pa = al["pass_defect"]
    assert pa["common"]["weighted"] == 0.333333 and pa["new_pass_n"] == 1
    assert (pa["optimistic"], pa["conservative"]) == (
        0.311111,
        0.377777,
    )  # 공통 몫은 반올림한 값(산출 json 값)으로 셈 — recompute 와 같은 식
    # 비용 — 판정 토큰 = prompt + completion, 채택 1건당 = (채택 단위 생성 토큰 + 기준 장부 항목 전부 판정 토큰) ÷ 채택 단위
    assert ref["tokens_per_item"] == 110.0 and sg["tokens_per_item"] == 55.0
    assert ref["tokens_per_accepted"] == round((15 * 1000 + 25 * 110) / 15, 1)
    assert sg["tokens_per_accepted"] == round((13 * 1000 + 25 * 55) / 13, 1)
    assert ref["probe"]["by_kind"] == {"neg": {"n": 2, "caught": 0}, "num": {"n": 2, "caught": 2}}
    # 차이 — 결함률 두 끝 차·토큰 비는 json 만으로
    dd = {(d["arm"], d["metric"]): d for d in doc["diffs"]}
    assert dd[("single", "pass_defect")] == {
        "arm": "single",
        "metric": "pass_defect",
        "est": None,
        "lo": -0.021367,
        "hi": 0.132479,
    }
    acc = dd[("single", "accept_rate")]
    assert acc["n_pairs"] == 20 and acc["est"] == -0.1 and acc["lo"] <= -0.1 <= acc["hi"]
    assert doc["quality_target_ref"]["defect_max_pct"] == 10
    assert JC.recompute_problems(doc) == [] and JC.fields_problems(doc) == []


def test_report_is_deterministic():
    assert _report() == _report()


def _decide(kind: str, acc_est: float, lo, hi, est=None, ratio=0.8, *, full=False):
    # 채택률 차는 점 추정(est)으로 봄(D2-0486 ③ — gc-8). 부트스트랩 아래 끝은 일부러 기준 밖(−0.10)에 두어 쓰이지 않음을 함께 확인
    diffs = [
        {"arm": "x", "metric": "accept_rate", "est": acc_est, "lo": -0.10, "hi": 0.01},
        {"arm": "x", "metric": "pass_defect", "est": est, "lo": lo, "hi": hi},
        {"arm": "x", "metric": "tokens_per_accepted", "est": ratio, "lo": None, "hi": None},
    ]
    got = JC.decide({"name": "x", "kind": kind}, diffs, CRIT)
    return got if full else got["outcome"]


@pytest.mark.parametrize(
    ("kind", "args", "want"),
    [
        ("cost", (-0.02, -0.01, 0.04), "adopt"),  # 보수 끝으로도 +5%p 안
        ("cost", (-0.02, 0.06, 0.20), "reject"),  # 낙관 끝으로도 밖
        ("cost", (-0.02, 0.00, 0.20), "needs_labels"),  # 사이
        ("quality", (-0.02, -0.20, -0.01), "adopt"),  # 보수 끝으로도 낮음(개선)
        ("quality", (-0.02, 0.00, 0.10), "reject"),  # 낙관 끝으로도 낮지 않음
        ("quality", (-0.02, -0.10, 0.05), "needs_labels"),  # 사이
    ],
)
def test_adoption_rule_boundaries(kind, args, want):
    assert _decide(kind, *args) == want


def test_adoption_rule_other_conditions():
    assert _decide("cost", -0.05, -0.01, 0.04) == "reject", "채택률 차 점 추정이 −3%p 밖"
    assert _decide("cost", -0.03, -0.01, 0.04) == "adopt", (
        "점 추정이 −3%p 경계 위(아래 끝 −0.10 은 안 봄)"
    )
    q = _decide("quality", -0.20, -0.2, -0.01, full=True)
    assert q["outcome"] == "adopt" and "기록만" in q["why"], (
        "품질 개선 갈래는 채택률 하락을 거르지 않고 기록만(D2-0479 ①·D2-0483)"
    )
    assert _decide("cost", -0.02, -0.01, 0.04, ratio=1.0) == "reject", "비용이 줄지 않음"
    assert _decide("quality", -0.02, -0.2, -0.01, ratio=1.6) == "reject", (
        "품질 갈래 비용 상한 1.5 초과"
    )
    assert _decide("cost", -0.02, 0.0, 0.2, est=0.03) == "adopt", "사이 — 추가 라벨 점 추정으로"
    assert _decide("quality", -0.02, -0.1, 0.05, est=0.01) == "reject"


def test_topup_label_turns_bounds_into_point():
    arms = _arms()
    auds = _audit(arms)
    # 새 통과분(u13 첫 시도·u15) 두 감사자 라벨 — 새 판 층위 new_pass
    h, rows, labels = auds[0]
    for iid, d in (("u13-0", False), ("u15-0", True)):
        rows.append({"row_id": f"n-{iid}", "round": "audit16", "layer": "new_pass"})
        for arm in arms:
            for it in arm["items"]:
                if it["item_id"] == iid:
                    it["row_ids"] = [f"n-{iid}"]
        labels += [
            {"row_id": f"n-{iid}", "round": "audit16", "reviewer": r, "defect": d} for r in "AB"
        ]
    doc = JC.build_report(
        "rephrase", arms, auds, GEN_CALLS, CRIT, seed=0, quality_target=None, inputs=[]
    )
    ps = _m(doc, "single")["pass_defect"]
    assert ps["topup"] == {"n": 2, "k": 1, "round": "audit16"} and ps["topup_pick"] == []
    assert ps["point"] == round((0.5 * 11 + 1) / 13, 6)
    assert JC.recompute_problems(doc) == []


def test_topup_pick_skips_labelled_and_partial_labels_give_no_point():
    """D2-0486 ③ (a): 새 통과분 일부에 다른 판 라벨이 있으면 라벨 없는 것만 고르고, 표본이 덜 라벨됐으면 점 추정을 내지 않음(라벨 하나로 넓혀 세지 않음)."""
    arms = _arms()
    auds = _audit(arms)
    _h, rows, labels = auds[0]
    rows.append({"row_id": "n-u13-0", "round": "audit9", "layer": "judge_pass"})
    for arm in arms:
        for it in arm["items"]:
            if it["item_id"] == "u13-0":
                it["row_ids"] = ["n-u13-0"]
    labels += [
        {"row_id": "n-u13-0", "round": "audit9", "reviewer": r, "defect": False} for r in "AB"
    ]
    doc = JC.build_report(
        "rephrase", arms, auds, GEN_CALLS, CRIT, seed=0, quality_target=None, inputs=[]
    )
    ps = _m(doc, "single")["pass_defect"]
    assert ps["topup_pick"] == ["u15-0"] and ps["topup"] is None and ps["point"] is None
    assert JC.recompute_problems(doc) == []


def test_new_pass_rows_attach_by_origin_item_id():
    """D2-0486 ③ (d): 새 통과분 추가 라벨 판의 행은 rejudge 의 row_ids 밖에서 행 origin.item_id 로 항목에 붙음(rejudge 를 다시 돌리지 않음)."""
    arms = _arms()
    auds = _audit(arms)
    _h, rows, labels = auds[0]
    for iid, d in (("u13-0", False), ("u15-0", True)):
        rows.append(
            {
                "row_id": f"n-{iid}",
                "round": "audit16",
                "layer": "new_pass",
                "origin": {"item_id": iid},
            }
        )
        labels += [
            {"row_id": f"n-{iid}", "round": "audit16", "reviewer": r, "defect": d} for r in "AB"
        ]
    before = copy.deepcopy(arms)
    doc = JC.build_report(
        "rephrase", arms, auds, GEN_CALLS, CRIT, seed=0, quality_target=None, inputs=[]
    )
    assert arms == before, "입력 갈래 항목을 고치지 않음(사본에 붙임)"
    ps = _m(doc, "single")["pass_defect"]
    assert ps["topup"] == {"n": 2, "k": 1, "round": "audit16"} and ps["topup_pick"] == []
    assert ps["point"] == round((0.5 * 11 + 1) / 13, 6)


def test_recompute_catches_tampered_values():
    doc = _report()
    for path in (
        ("arms", 1, "metrics", "accept_rate", "rate"),
        ("arms", 1, "metrics", "pass_defect", "optimistic"),
        ("decision", 0, "outcome"),
        ("chosen",),
    ):
        bad = copy.deepcopy(doc)
        node = bad
        for k in path[:-1]:
            node = node[k]
        node[path[-1]] = (
            0.123
            if path[-1] != "outcome" and path[-1] != "chosen"
            else "adopt"
            if path[-1] == "outcome"
            else "zzz"
        )
        if bad == doc:
            continue
        assert JC.recompute_problems(bad), path
    bad = copy.deepcopy(doc)
    bad["arms"][1]["kind"] = "reference"
    assert JC.fields_problems(bad), "기준 갈래가 둘"


@dataclass
class _Finding:
    item: str
    error: str
    message: str


@pytest.fixture
def fake_frame(monkeypatch):
    monkeypatch.setitem(bound._STATE, "frame", SimpleNamespace(Finding=_Finding))


def _heads() -> list[dict]:
    arms = _arms()
    for a in arms:
        a["head"] = {
            "limit": None,
            "base": {"content_id": "B"},
            "items_digest": "D",
            "checker_version": "ck-1",
            "pack": {"request_digest": "R", "check_digest": "C", "variant_digest": a["name"]},
        }
        a["calls"] = [{"cell": "judge"}]
    return arms


def test_setup_checks_pass_and_each_has_a_negative_control(fake_frame):
    assert JC.setup_findings(_heads(), "B") == [], "variant_digest 는 판정 갈래마다 달라도 됨"
    cases = {
        "judge_compare.no_limit": lambda a: a[1]["head"].update(limit=20),
        "judge_compare.same_base": lambda a: a[1]["head"]["base"].update(content_id="X"),
        "judge_compare.same_items": lambda a: a[2]["head"].update(items_digest="E"),
        "judge_compare.same_setup": lambda a: a[1]["head"]["pack"].update(request_digest="R2"),
        "judge_compare.has_reference": lambda a: a[1].update(kind="reference"),
        "judge_compare.no_rewrite": lambda a: a[1]["calls"].append({"cell": "gen"}),
    }
    for item, spoil in cases.items():
        arms = _heads()
        spoil(arms)
        got = JC.setup_findings(arms, "B")
        assert {f.item for f in got} == {item}, (item, got)
        assert all(f.error == "judge_compare_setup_mismatch" for f in got)
    arms = _heads()
    arms[1]["items"].append(dict(arms[1]["items"][0]))
    assert {f.item for f in JC.setup_findings(arms, "B")} == {"judge_compare.no_rewrite"}, (
        "같은 항목 두 번 판정"
    )
