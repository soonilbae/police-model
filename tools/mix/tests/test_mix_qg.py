# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 별칭(Q·NS·RF·SW·NDB·BM)·사람이 읽는 시험 출력 줄
"""mix 판 16(docs/tools/mix.md §55 — 회차 MX-qg) 시험 — 모든 재료는 합성(봉인·개발 기출 글 없음).

① 교체 갈래(§55.2): 걸어 보기 §55.2.1 본 흐름(swap-plan → 대조군 trained-ids → swap-apply → 처리군 trained-ids → swap-exposure = comparable) ·
   다른 경우 셋(구성 다름 → not_comparable · 목록 판 다름 → leak_list_mismatch·swap_not_comparable · 식별자 다름 → inputs.control_link) ·
   pre_status 분기 · 양방향 각각 판정 · compare-ids 맞춰 보기 · 노출 0 처분 · 입력 잇기 · 결정성 · 음성 대조.
② 담금질(§55.1): qgen 문답 수용 — 구조 칸 복원으로 4지 보기 적중이 잡힘(질문만 대조하면 놓침 — 음성 대조) · 두 갈래 오류 · 용도·재검사 판정자.
③ ndb-text-1 의 O/X 지시 줄(D2-1105) · QG_FORMS_V1 사본 · 판 15 골든(qgen 입력 없는 run — 기준 커밋 HEAD 코드와 바이트 같음).
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import shutil
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

import mix_fixture as X
import ndb_support as NS
import pytest
import qg_fixture as Q
import rel_fixture as RF
from pmodel_core import manifest as mf
from pmodel_mix import blendmix as BM
from pmodel_mix import ndb as NDB
from pmodel_mix import swapmix as SW
from pmodel_mix.shards import iter_shards, read_jsonl_zst, write_jsonl_zst

REPO = X.REPO
TIME = ("mix.wall_seconds", "mix.peak_rss_mb", "mix.extrapolated_full", "mix.test_knobs")


def _cid(d: Path) -> str:
    return mf.read_manifest(d)["content_id"]


def _json(p: Path) -> Any:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def _items(st: dict[str, Any] | None) -> list[str]:
    return [x["item"] for x in (st or {}).get("failures") or []]


def _ids(d: Path) -> list[str]:
    return [r["id"] for r in iter_shards(d / "records")]


# ───────────────────────────── ① 교체 갈래 ─────────────────────────────


@pytest.fixture(scope="module")
def sw(tmp_path_factory: pytest.TempPathFactory) -> Q.SwapWorld:
    return Q.SwapWorld(tmp_path_factory.mktemp("qg-swap"))


@pytest.fixture(scope="module")
def walk(sw: Q.SwapWorld) -> dict[str, Any]:
    """걸어 보기 ②~⑥ — 계획 · 대조군 trained-ids(T0) · 처리군 혼합 · 처리군 trained-ids(T1). 공통 집합 C 에서 T0 은 셋(X), T1 은 둘(Y)을 바퀴 끝에 버림."""
    rc, st, err = Q.run_cmd(sw, "swap-plan", sw.plan_params(), "swap-plan-main")
    assert rc == 0, (st, err[-1500:])
    plan = sw.out / st["plan"]
    doc, pairs, mp = SW.read_plan(plan)
    s_ids = [p["out_id"] for p in pairs]
    in_ids = [p["in_id"] for p in pairs]
    common = [r["id"] for r in mp if r["place"] != "s"]
    shared = [r["id"] for r in mp if r["place"] == "shared"]
    x_drop, y_drop = shared[:3], shared[3:5]
    t0_rows = {i: (100, 30, 2) for i in s_ids} | {i: (50, 10, 0 if i in x_drop else 2) for i in common}
    t0 = sw.trained("t0-it-think31b", _cid(sw.base), t0_rows)
    rc, st, err = Q.run_cmd(sw, "swap-apply", {
        "base": sw.ref(sw.base), "swap_plan": sw.ref(plan), "gen_swap": [sw.ref(sw.gen)], "control_trained": sw.ref(t0), "tokenizer": sw.ref(sw.tok),
    }, "swap-apply-main")  # fmt: skip
    assert rc == 0, (st, err[-1500:])
    treat = sw.out / st["mixed"]
    t1_rows = {i: (101, 40, 2) for i in in_ids} | {i: (50, 10, 0 if i in y_drop else 2) for i in common}
    t1 = sw.trained("t1-it-think31b-qg", _cid(treat), t1_rows)
    return {"plan": plan, "doc": doc, "pairs": pairs, "map": mp, "t0": t0, "t1": t1, "treat": treat,
            "s": s_ids, "in": in_ids, "common": common, "shared": shared, "t0_rows": t0_rows, "t1_rows": t1_rows}  # fmt: skip


def _exp_params(sw: Q.SwapWorld, walk: dict[str, Any], **over: Any) -> dict[str, Any]:
    p = {
        "swap_plan": sw.ref(walk["plan"]), "control_trained": sw.ref(walk["t0"]), "treatment_trained": sw.ref(walk["t1"]),
        "treatment": sw.ref(walk["treat"]), "gen_swap_token_tol": Q.TOL,
    }  # fmt: skip
    p.update(over)
    return p


def test_walkthrough_plan(sw: Q.SwapWorld, walk: dict[str, Any]) -> None:
    """② swap-plan — 층별 n_s = min(반올림(0.10 × 기준 답 줄), 후보) · 지문 적중 후보 빠짐 · 빈 층 · map·짝 · 사후 검사."""
    doc, pairs, mp = walk["doc"], walk["pairs"], walk["map"]
    st = doc["strata"]
    assert {k: v["n_s"] for k, v in st.items()} == {"admrul|short": 0, "law|mcq4": 2, "law|short": 0, "precedent|ox": 1}
    assert st["precedent|ox"]["candidates"] == 2 and st["precedent|ox"]["leak_dropped"] == 1  # 심은 후보 하나(ox_stmt(1))가 빠짐
    assert doc["strata_empty"] == 2 and doc["pre_status"] == "ok"
    assert doc["boundary"] == {"registry_mismatch": 0, "blocklist_mismatch": 0, "lineage_missing": 0}
    # 학습 전 집계(D2-1118) — 층 합계: 기준 답 줄 35 · 후보 10(지문 적중 뺀 뒤) · 적중 1 · 교체 가능 3
    assert doc["totals"] == {"strata": 4, "strata_empty": 2, "base_answer_line": 35, "candidates": 10, "leak_dropped": 1, "n_s": 3}
    assert len(pairs) == 3 and Q.qg_rows(sw.l1_cid)[0]["id"] not in walk["s"]
    assert not {p["in_id"] for p in pairs} & {"qg:sft:ox_k:precedent-c001@k~0"}  # 지문 적중 후보는 들어가지 않음
    assert Counter(r["place"] for r in mp) == {"shared": 37, "s": 3, "replay": 4}  # 기준 44 = 답 줄 35 + 자유 글 5 + 되새김 4
    assert len(mp) == doc["base"]["records"] == 44
    assert all(abs(v["delta_share"]) <= Q.TOL for v in st.values() if v["n_s"])
    m = _json(walk["plan"] / "measures.json")[NDB.MEASURE]
    assert m["hits"]["exact"] == 1 and m["hits"]["by_part"]["dev_299"] == 1 and m["dropped"] == 1
    assert SW.postcheck(walk["plan"]) == []
    assert mf.read_manifest(walk["plan"])["contract_version"] == 16
    print(f"계획 → 층 {{k: n_s}} {{{', '.join(f'{k}: {v['n_s']}' for k, v in st.items())}}} · 짝 {len(pairs)} · pre_status {doc['pre_status']}")


def test_walkthrough_apply(sw: Q.SwapWorld, walk: dict[str, Any]) -> None:
    """③ swap-apply — 처리군 = 기준 혼합에서 짝 자리만 바뀜(순서·나머지 바이트 같음) · measure mix.gen_swap · 풀이 몫 gen_swap 줄."""
    treat = walk["treat"]
    base_lines = list(SW.iter_lines(sw.base))
    got = list(SW.iter_lines(treat))
    assert len(got) == len(base_lines) == 44
    by_out = {p["out_id"]: p["in_id"] for p in walk["pairs"]}
    for a, b in zip(base_lines, got, strict=True):
        ra, rb = json.loads(a), json.loads(b)
        if ra["id"] in by_out:
            assert rb["id"] == by_out[ra["id"]]
            assert rb["meta"]["mix"] == {**ra["meta"]["mix"], "generated": True, "input": "gen_swap[0]"}
        else:
            assert a == b  # 나머지 바이트 그대로
    gm = _json(treat / "measures.json")
    assert gm[SW.GEN_SWAP_MEASURE] == {
        "plan_content_id": _cid(walk["plan"]), "base_content_id": _cid(sw.base),
        "control_trained_content_id": _cid(walk["t0"]), "swapped": 3, "records": 44,
    }  # fmt: skip
    rat = gm["mix.overlay.rationale"]
    assert rat["by_origin"]["gen_swap"]["n"] == 3 and set(rat["by_origin"]["gen_swap"]["by_route"]) == {"teacher_correct", "rewritten_with_answer", "none"}
    assert sum(v["n"] for v in rat["by_origin"].values()) == 44
    assert SW.postcheck(treat) == []
    assert mf.read_manifest(treat)["contract_version"] == 16
    assert {p["role"] for p in mf.read_manifest(treat)["parents"]} == {"base", "swap_plan", "gen_swap", "control_trained", "tokenizer"}


def test_walkthrough_exposure_comparable(sw: Q.SwapWorld, walk: dict[str, Any]) -> None:
    """⑦ swap-exposure — 공통 C 양방향(대조만 2 · 처리만 3 ≤ 허용 2×(4−1)=6) · compare-ids 맞춰 보기 · 층별 노출 · loss_delta_share · comparable."""
    rc, st, err = Q.run_cmd(sw, "swap-exposure", _exp_params(sw, walk), "swap-exposure-main")
    assert rc == 0, (st, err[-1500:])
    d = sw.out / st["exposure"]
    e = _json(d / "exposure.json")
    nc = len(walk["common"])
    assert e["shared"] == {"both": nc - 5, "control_only": 2, "treatment_only": 3, "allowed_each": 6,
                           "compare_ids": {"both": nc - 5, "left_only": 2 + 3, "right_only": 3 + 3}}  # fmt: skip
    assert e["replay"] == {"control_only": 0, "treatment_only": 0}
    a = e["strata"]["law|mcq4"]
    assert a["control"] == {"trained_records": 2, "tokens_exposed": 400, "loss_tokens_exposed": 120}
    assert a["treatment"] == {"trained_records": 2, "tokens_exposed": 404, "loss_tokens_exposed": 160}
    assert a["delta_share"] == pytest.approx(0.01) and a["loss_delta_share"] == pytest.approx(1 / 3) and a["excluded"] is None
    assert e["steps"] == {"control": 24, "treatment": 24} and e["status"] == "comparable" and e["reasons"] == []
    assert e["control"]["checkpoint"]["role"] == "final" and e["plan"] == _cid(walk["plan"])
    assert SW.postcheck(d) == []
    # §55.2 〔D2-1122 ① (b)〕 입력 역할 이름 swap_plan(산출 역할 plan 과 갈라 선언 parents 에 실음)
    assert {p["role"] for p in mf.read_manifest(d)["parents"]} == {"swap_plan", "control_trained", "treatment_trained", "treatment"}
    print(f"노출 → 공통 양방향 {e['shared']['control_only']}·{e['shared']['treatment_only']} (허용 {e['shared']['allowed_each']}) · "
          f"compare-ids {e['shared']['compare_ids']} · 층 A Δ {a['delta_share']:+.4f} · 손실 Δ {a['loss_delta_share']:+.4f} → {e['status']}")  # fmt: skip


def _exposure(sw: Q.SwapWorld, walk: dict[str, Any], tag: str, t0_rows: dict, t1_rows: dict, **kw: Any) -> dict[str, Any]:
    """같은 계획·처리군으로 trained-ids 둘만 다르게 지어 swap-exposure 를 돌림 — T0 은 swap-apply 가 받은 것과 같은 산출이어야 하므로(ⓐ)
    T0 바꿈은 in-process 셈(compute_exposure)으로 · T1 만 바꾸면 하위 프로세스로."""
    t1 = sw.trained(f"t1-{tag}", _cid(walk["treat"]), t1_rows, **kw)
    if t0_rows is walk["t0_rows"]:
        rc, st, err = Q.run_cmd(sw, "swap-exposure", _exp_params(sw, walk, treatment_trained=sw.ref(t1)), f"exp-{tag}")
        assert rc == 0, (st, err[-1500:])
        return _json(sw.out / st["exposure"] / "exposure.json")
    t0 = sw.trained(f"t0-{tag}", _cid(sw.base), t0_rows)
    mat = {"plan_doc": walk["doc"], "pairs": walk["pairs"], "map": walk["map"],
           "c": SW._trained(t0), "t": SW._trained(t1)}  # fmt: skip
    return SW.compute_exposure(_cid(walk["plan"]), _cid(t0), _cid(t1), Q.TOL, mat)


def test_other_case_1_same_size_different_composition(sw: Q.SwapWorld, walk: dict[str, Any]) -> None:
    """다른 경우 1 — 두 갈래 모두 공통 7 건을 버려 C 안 학습 수는 같지만 구성이 다름(각 방향 7 > 6) → not_comparable(크기 차 0 이어도)."""
    sh = walk["shared"]
    x, y = set(sh[:7]), set(sh[7:14])
    t0 = {i: (100, 30, 2) for i in walk["s"]} | {i: (50, 10, 0 if i in x else 2) for i in walk["common"]}
    t1 = {i: (101, 40, 2) for i in walk["in"]} | {i: (50, 10, 0 if i in y else 2) for i in walk["common"]}
    e = _exposure(sw, walk, "case1", t0, t1)
    assert e["shared"]["control_only"] == e["shared"]["treatment_only"] == 7  # 크기 차이 0
    assert e["status"] == "not_comparable" and any("구성 다름" in r for r in e["reasons"])
    # 한 방향만 넘어도 불성립(방향별 판정 — 차이 크기를 쓰지 않음)
    t1b = {i: (101, 40, 2) for i in walk["in"]} | {i: (50, 10, 2) for i in walk["common"]}
    e2 = _exposure(sw, walk, "case1b", t0, t1b)
    assert (e2["shared"]["control_only"], e2["shared"]["treatment_only"]) == (0, 7) and e2["status"] == "not_comparable"
    # 음성 대조: 허용 안(각 3)이면 성립
    x3 = set(sh[:3])
    t0c = {i: (100, 30, 2) for i in walk["s"]} | {i: (50, 10, 0 if i in x3 else 2) for i in walk["common"]}
    assert _exposure(sw, walk, "case1c", t0c, t1b)["status"] == "comparable"


def test_exposure_zero_dispositions(sw: Q.SwapWorld, walk: dict[str, Any]) -> None:
    """노출 0 처분 — 한쪽만 0 → not_comparable · 양쪽 0 층 → 제외(strata_unexposed) · 모든 층 0 → exposure_none."""
    pb = {p["in_id"] for p in walk["pairs"] if p["stratum"] == "precedent|ox"}
    sb = {p["out_id"] for p in walk["pairs"] if p["stratum"] == "precedent|ox"}
    base_t1 = walk["t1_rows"]
    one = {i: (v[0], v[1], 0 if i in pb else v[2]) for i, v in base_t1.items()}
    e = _exposure(sw, walk, "zero1", walk["t0_rows"], one)
    assert e["strata"]["precedent|ox"]["excluded"] == "one_side_zero" and e["status"] == "not_comparable"
    t0z = {i: (v[0], v[1], 0 if i in sb else v[2]) for i, v in walk["t0_rows"].items()}
    e = _exposure(sw, walk, "zero2", t0z, one)
    assert e["strata"]["precedent|ox"]["excluded"] == "unexposed" and e["strata_unexposed"] == 1
    assert e["strata"]["precedent|ox"]["delta_share"] is None and e["status"] == "comparable"
    allin, allout = set(walk["in"]), set(walk["s"])
    t0n = {i: (v[0], v[1], 0 if i in allout else v[2]) for i, v in walk["t0_rows"].items()}
    t1n = {i: (v[0], v[1], 0 if i in allin else v[2]) for i, v in base_t1.items()}
    e = _exposure(sw, walk, "zero3", t0n, t1n)
    assert e["status"] == "exposure_none" and e["strata_unexposed"] == 2 and e["reasons"] == []


def test_exposure_steps_and_tokens(sw: Q.SwapWorld, walk: dict[str, Any]) -> None:
    """걸음 수 다름 → not_comparable · 층 노출 토큰 차 > tol → not_comparable."""
    e = _exposure(sw, walk, "steps", walk["t0_rows"], walk["t1_rows"], counted=12)
    assert e["status"] == "not_comparable" and any("걸음 수" in r for r in e["reasons"])
    big = {i: ((200, 40, 2) if i in set(walk["in"]) else v) for i, v in walk["t1_rows"].items()}
    e = _exposure(sw, walk, "tok", walk["t0_rows"], big)
    assert e["status"] == "not_comparable" and any("노출 토큰 차" in r for r in e["reasons"])


@pytest.mark.parametrize("case", ["role", "init", "lr", "tol", "records", "split_one_side", "chat_source_diff"])
def test_exposure_link_rejects(sw: Q.SwapWorld, walk: dict[str, Any], case: str) -> None:
    """입력 잇기 ⓑ~ⓓ — 저장점 역할 다름 · init 다름 · 학습 파라미터 본문 다름 · tol 잎 다름 · 처리 trained-ids 의 혼합 다름 ·
    부모 역할별 대조(D2-1118 — run.parents: 한쪽에만 split · chat_source content_id 다름) → input_invalid · 산출 없음."""
    kw: dict[str, Any] = {
        "role": {"role": "epoch_point"}, "init": {"init": "merkle:sha256:" + "9" * 64}, "lr": {"lr": 2e-5},
        "split_one_side": {"parents": {"split": "merkle:sha256:" + "5" * 64}},
        "chat_source_diff": {"parents": {"chat_source": "merkle:sha256:" + "6" * 64}},
    }.get(case, {})  # fmt: skip
    rec = _cid(sw.base) if case == "records" else _cid(walk["treat"])
    t1 = sw.trained(f"t1-link-{case.replace('_', '-')}", rec, walk["t1_rows"], **kw)
    over: dict[str, Any] = {"treatment_trained": sw.ref(t1)}
    if case == "tol":
        over["gen_swap_token_tol"] = 0.03
    rc, st, _e = Q.run_cmd(sw, "swap-exposure", _exp_params(sw, walk, **over), f"exp-link-{case.replace('_', '-')}")
    assert rc == 2 and st["error_type"] == "input_invalid" and "inputs.exposure_link" in _items(st), st
    if case in ("split_one_side", "chat_source_diff"):
        assert any("ⓓ" in x["message"] and ("역할" in x["message"]) for x in st["failures"]), st


def test_exposure_parents_records_only_differ_ok(sw: Q.SwapWorld, walk: dict[str, Any]) -> None:
    """음성 대조(D2-1118) — 두 학습이 같은 chat_source 를 가지면(records 만 다름) 잇기를 지남."""
    cs = {"chat_source": "merkle:sha256:" + "7" * 64}
    t0 = sw.trained("t0-cs", _cid(sw.base), walk["t0_rows"], parents=cs)
    t1 = sw.trained("t1-cs", _cid(walk["treat"]), walk["t1_rows"], parents=cs)
    mat = {"plan_doc": walk["doc"], "pairs": walk["pairs"], "map": walk["map"], "c": SW._trained(t0), "t": SW._trained(t1)}
    assert SW.compute_exposure(_cid(walk["plan"]), _cid(t0), _cid(t1), Q.TOL, mat)["status"] == "comparable"
    rp0, rp1 = SW._trained(t0)[0]["run"]["parents"], SW._trained(t1)[0]["run"]["parents"]
    assert set(rp0) == set(rp1) and [k for k in rp0 if rp0[k] != rp1[k]] == ["records"]


def test_exposure_none_is_valid_artifact(sw: Q.SwapWorld, walk: dict[str, Any]) -> None:
    """status 배타(D2-1118) — 사유 없이 모든 층이 양쪽 노출 0 → exposure_none 산출이 남음(reasons 빈 목록 · 사후 검사 통과)."""
    t0z = sw.trained("t0-allzero", _cid(sw.base), {i: (v[0], v[1], 0 if i in set(walk["s"]) else v[2]) for i, v in walk["t0_rows"].items()})
    rc, st, err = Q.run_cmd(sw, "swap-apply", {
        "base": sw.ref(sw.base), "swap_plan": sw.ref(walk["plan"]), "gen_swap": [sw.ref(sw.gen)], "control_trained": sw.ref(t0z), "tokenizer": sw.ref(sw.tok),
    }, "swap-apply-allzero")  # fmt: skip
    assert rc == 0, (st, err[-1500:])
    tr = sw.out / st["mixed"]
    t1z = sw.trained("t1-allzero", _cid(tr), {i: (v[0], v[1], 0 if i in set(walk["in"]) else v[2]) for i, v in walk["t1_rows"].items()})
    rc, st, err = Q.run_cmd(sw, "swap-exposure", _exp_params(sw, walk, control_trained=sw.ref(t0z), treatment_trained=sw.ref(t1z), treatment=sw.ref(tr)), "exp-allzero")
    assert rc == 0, (st, err[-1500:])
    d = sw.out / st["exposure"]
    e = _json(d / "exposure.json")
    assert e["status"] == "exposure_none" and e["reasons"] == [] and e["strata_unexposed"] == 2
    assert SW.postcheck(d) == []
    bad = {**e, "status": "comparable"}
    assert any(n == "exposure.fields" for n, _m in SW.exposure_shape_problems(bad))  # 음성 대조 — 노출 없는데 comparable 이면 잡음


@pytest.mark.parametrize("case", ["registry", "v0_only", "blocklist", "no_parent", "parent_drop"])
def test_boundary_mismatch(sw: Q.SwapWorld, walk: dict[str, Any], case: str) -> None:
    """보존 경계(D2-1118 · §55.2 ⑤) — 들어갈 qgen 기록의 계보(qanswer → qverify) 판이 기준 혼합과 다르거나 계보 누락 → boundary_mismatch ·
    swap-apply 는 swap_not_comparable(+ inputs.boundary_same) · 산출 없음. v0_only(〔193042Z ③〕) = 계보 목록이 기준 혼합의 v0 하나와만 같음 —
    기준 혼합이 쓴 v0.1 을 덮지 못함(v0.1 이 더한 보존 단위를 뺐다는 근거 없음) → registry_mismatch(옛 「둘 중 하나와 같으면 통과」였다면 통과)."""
    rows = Q.qg_rows(sw.l1_cid)
    kw: dict[str, Any] = {
        "registry": {"registry": Q.OTHER}, "v0_only": {"registry": sw.reg0_cid}, "blocklist": {"blocklist": Q.OTHER}, "no_parent": {"parent": False},
        "parent_drop": {"parent_drop": tuple(walk["in"][:2])},
    }[case]  # fmt: skip
    g = sw.make_gen(f"qgen-sft-bd-{case.replace('_', '-')}", rows, **kw)
    rc, st, err = Q.run_cmd(sw, "swap-plan", sw.plan_params(gen_swap=[sw.ref(g)]), f"swap-plan-bd-{case.replace('_', '-')}")
    assert rc == 0, (st, err[-1500:])
    plan = sw.out / st["plan"]
    doc = _json(plan / "plan.json")
    want = {"registry": {"registry_mismatch": 3}, "v0_only": {"registry_mismatch": 3}, "blocklist": {"blocklist_mismatch": 3},
            "no_parent": {"lineage_missing": 3}, "parent_drop": {"lineage_missing": 2}}[case]  # fmt: skip
    assert doc["boundary"] == {**dict.fromkeys(SW.BOUNDARY_KEYS, 0), **want} and doc["pre_status"] == "boundary_mismatch"
    assert SW.postcheck(plan) == []
    rc, st, _e = Q.run_cmd(sw, "swap-apply", {
        "base": sw.ref(sw.base), "swap_plan": sw.ref(plan), "gen_swap": [sw.ref(g)], "control_trained": sw.ref(walk["t0"]), "tokenizer": sw.ref(sw.tok),
    }, f"apply-bd-{case.replace('_', '-')}")  # fmt: skip
    assert rc == 2 and st["error_type"] == "swap_not_comparable" and {"inputs.plan_pre_status", "inputs.boundary_same"} <= set(_items(st)), st


@pytest.mark.parametrize("case", ["v01", "both_listed", "unproven"])
def test_boundary_registry_cover(sw: Q.SwapWorld, case: str) -> None:
    """〔193042Z ③ · §55.2 「구현이 정한 것 수록」〕 보존 목록 — 계보 목록이 기준 혼합이 쓴 **모든** 판(v0·v0.1)과 일치하거나 합집합 적용이 증명돼야 통과.
    v01 = 계보가 v0.1 하나(v0.1 registry.json inputs 에 v0 · 단위 ⊇ v0 → 합집합 적용 증명) → 0 · both_listed = qverify v0.1 + qanswer v0(둘 다 일치) → 0 ·
    unproven(음성 대조) = 기준 혼합·계보 모두 증명 없는 v0.1(inputs 에 v0 없음) — v0 를 덮었다는 근거 없음 → registry_mismatch 3."""
    rows = Q.qg_rows(sw.l1_cid)
    base, kw = {
        "v01": (sw.base, {}),
        "both_listed": (sw.base, {"answer_registry": sw.reg0_cid}),
        "unproven": (sw.make_base("base-mix-unproven", Q.base_rows(), sw.l1_cid, registry_v01=sw.reg01_unproven_cid),
                     {"registry": sw.reg01_unproven_cid}),
    }[case]  # fmt: skip
    g = sw.make_gen(f"qgen-sft-cover-{case.replace('_', '-')}", rows, **kw)
    rc, st, err = Q.run_cmd(sw, "swap-plan", sw.plan_params(base=sw.ref(base), gen_swap=[sw.ref(g)]), f"swap-plan-cover-{case.replace('_', '-')}")
    assert rc == 0, (st, err[-1500:])
    doc = _json(sw.out / st["plan"] / "plan.json")
    want = {"registry_mismatch": 3} if case == "unproven" else {}
    assert doc["boundary"] == {**dict.fromkeys(SW.BOUNDARY_KEYS, 0), **want}
    assert (doc["pre_status"] == "boundary_mismatch") == (case == "unproven"), doc["pre_status"]


def test_plan_fields_subkeys(walk: dict[str, Any]) -> None:
    """〔193042Z ②〕 plan.json 15 칸의 하위 칸(rules 다섯 · base 셋 · gen_swap 목록)도 plan.fields 가 봄 — 산출은 통과, 하나씩 망가뜨리면 잡음(음성 대조)."""
    doc, pairs, mp = SW.read_plan(walk["plan"])
    assert set(doc) == set(SW.PLAN_KEYS) and len(SW.PLAN_KEYS) == 15
    assert SW.plan_shape_problems(doc, pairs, mp) == []
    for bad in (
        {**doc, "rules": {k: v for k, v in doc["rules"].items() if k != "ndb_text"}},
        {**doc, "base": {**doc["base"], "records": str(doc["base"]["records"])}},
        {**doc, "base": {k: v for k, v in doc["base"].items() if k != "all_records_ordered_sha256"}},
        {**doc, "gen_swap": []},
    ):
        assert any(n == "plan.fields" for n, _m in SW.plan_shape_problems(bad, pairs, mp)), bad


def test_control_no_split(sw: Q.SwapWorld, walk: dict[str, Any]) -> None:
    """D2-1121 — 대조군 trained-ids 의 run.parents 에 split 이 있으면 swap-apply 시작 전 input_invalid(inputs.control_no_split) · 산출 없음."""
    t0 = sw.trained("t0-split", _cid(sw.base), walk["t0_rows"], parents={"split": "merkle:sha256:" + "8" * 64})
    rc, st, _e = Q.run_cmd(sw, "swap-apply", {
        "base": sw.ref(sw.base), "swap_plan": sw.ref(walk["plan"]), "gen_swap": [sw.ref(sw.gen)], "control_trained": sw.ref(t0), "tokenizer": sw.ref(sw.tok),
    }, "apply-split")  # fmt: skip
    assert rc == 2 and st["error_type"] == "input_invalid" and _items(st) == ["inputs.control_no_split"], st


def test_other_case_3_control_link(sw: Q.SwapWorld, walk: dict[str, Any]) -> None:
    """다른 경우 3 — 대조군 trained-ids 의 records_content_id 가 다른 산출(c0′) · 저장점 역할 다름 · 저장점 없음 → swap-apply 시작 전 inputs.control_link."""
    other = sw.make_base("base-mix-copy", [json.loads(s) for s in SW.iter_lines(sw.base)][::-1], sw.l1_cid)  # 같은 기록·다른 순서 = 다른 산출
    for tag, rec, kw in (("c0prime", _cid(other), {}), ("role", _cid(sw.base), {"role": "epoch_point"}), ("none", _cid(sw.base), {"role": None})):
        t0 = sw.trained(f"t0-link-{tag}", rec, walk["t0_rows"], **kw)
        rc, st, _e = Q.run_cmd(sw, "swap-apply", {
            "base": sw.ref(sw.base), "swap_plan": sw.ref(walk["plan"]), "gen_swap": [sw.ref(sw.gen)], "control_trained": sw.ref(t0), "tokenizer": sw.ref(sw.tok),
        }, f"apply-link-{tag}")  # fmt: skip
        assert rc == 2 and st["error_type"] == "input_invalid" and "inputs.control_link" in _items(st), (tag, st)
        assert not (sw.out / "mix" / f"apply-link-{tag}").exists()  # 처리군 혼합 없음 → GPU 배정 전


def test_other_case_2_leak_list_mismatch(sw: Q.SwapWorld, walk: dict[str, Any]) -> None:
    """다른 경우 2 — 기준 혼합은 L1 로 검사됐는데 계획은 L2 → pre_status leak_list_mismatch → swap-apply 가 swap_not_comparable(산출 없음)."""
    p = sw.plan_params(leak_list=sw.ref(sw.l2), gen_swap=[sw.ref(sw.gen_l2)])
    rc, st, err = Q.run_cmd(sw, "swap-plan", p, "swap-plan-l2")
    assert rc == 0, (st, err[-1500:])
    plan2 = sw.out / st["plan"]
    assert _json(plan2 / "plan.json")["pre_status"] == "leak_list_mismatch"
    rc, st, _e = Q.run_cmd(sw, "swap-apply", {
        "base": sw.ref(sw.base), "swap_plan": sw.ref(plan2), "gen_swap": [sw.ref(sw.gen_l2)], "control_trained": sw.ref(walk["t0"]), "tokenizer": sw.ref(sw.tok),
    }, "apply-l2")  # fmt: skip
    assert rc == 2 and st["error_type"] == "swap_not_comparable" and "inputs.plan_pre_status" in _items(st), st
    assert not (sw.out / "mix" / "apply-l2").exists()


@pytest.mark.parametrize("case", ["swap_none", "tokens_mismatch", "no_measure", "ok"])
def test_pre_status_branches(sw: Q.SwapWorld, case: str) -> None:
    """pre_status — Σ n_s 0 → swap_none · 층 토큰 차 > tol → tokens_mismatch · 기준 혼합 measure 에 목록 판 없음 → leak_list_mismatch."""
    over: dict[str, Any] = {}
    want = case
    if case == "swap_none":
        over["gen_swap_share"] = 0.01
    elif case == "tokens_mismatch":
        over["gen_swap"] = [sw.ref(sw.gen_long)]
    elif case == "no_measure":
        nb = sw.make_base("base-mix-nomeasure", [json.loads(s) for s in SW.iter_lines(sw.base)], None)
        over["base"] = sw.ref(nb)
        want = "leak_list_mismatch"
    f, ctx = SW.precheck(sw.plan_params(**over), sw.out, command="swap-plan")
    assert f == [] and ctx.plan is not None
    assert ctx.plan.doc["pre_status"] == want
    if case == "tokens_mismatch":
        assert ctx.plan.doc["strata"]["precedent|ox"]["delta_share"] > Q.TOL
        assert abs(ctx.plan.doc["strata"]["law|mcq4"]["delta_share"]) <= Q.TOL  # 빈 층 밖 어느 층이든 하나면 걸림


def test_plan_input_checks(sw: Q.SwapWorld) -> None:
    """inputs.qgen_mode(mode ≠ sft) · inputs.qgen_leak_same(후보의 전달 목록 ≠ 이 run 의 목록) · param_value_missing(사람 값 null)."""
    g_cpt = sw.make_gen("qgen-sft-modecpt", Q.qg_rows(sw.l1_cid), mode="cpt")
    f, _c = SW.precheck(sw.plan_params(gen_swap=[sw.ref(g_cpt)]), sw.out, command="swap-plan")
    assert "inputs.qgen_mode" in [x.item for x in f]
    f, _c = SW.precheck(sw.plan_params(gen_swap=[sw.ref(sw.gen_l2)]), sw.out, command="swap-plan")
    assert {x.item for x in f} == {"inputs.qgen_leak_same"} and all(x.error == "input_invalid" for x in f)
    f, _c = SW.precheck(sw.plan_params(gen_swap_share=None), sw.out, command="swap-plan")
    assert [(x.item, x.error) for x in f] == [("params.values_present", "param_value_missing")]


def test_apply_negative_controls(sw: Q.SwapWorld, walk: dict[str, Any], tmp_path: Path) -> None:
    """음성 대조 — 순서를 바꾼 기준 혼합 사본은 all_records_ordered_sha256 이 갈려 inputs.plan_link · 처리군 줄을 바꾼 사본은 mix.swap_applied."""
    lines = list(SW.iter_lines(sw.base))
    swapped = [lines[1], lines[0], *lines[2:]]
    assert SW.all_records_sha(swapped) != walk["doc"]["base"]["all_records_ordered_sha256"] == SW.all_records_sha(lines)
    # 처리군 산출 사본에서 두 줄 순서를 바꾸면 사후 검사가 잡음
    cp = tmp_path / "out"
    shutil.copytree(sw.out, cp)
    d = cp / walk["treat"].relative_to(sw.out)
    sh = d / "records" / "shard_000000.jsonl.zst"
    rows = list(read_jsonl_zst(sh))
    write_jsonl_zst(sh, [rows[1], rows[0], *rows[2:]])
    items = {n for n, _m in SW.postcheck(d, out=cp)}
    assert "mix.swap_applied" in items and "manifest.files_sha256" in items
    # 계획의 기준과 다른 기준(같은 기록·다른 순서)을 주면 계획 잇기 실패
    other = sw.make_base("base-mix-reordered", [json.loads(s) for s in swapped], sw.l1_cid)
    f, _c = SW.precheck({"base": sw.ref(other), "swap_plan": sw.ref(walk["plan"]), "gen_swap": [sw.ref(sw.gen)],
                         "control_trained": sw.ref(walk["t0"]), "tokenizer": sw.ref(sw.tok)}, sw.out, command="swap-apply")  # fmt: skip
    assert "inputs.plan_link" in [x.item for x in f]


def test_plan_deterministic_across_roots(sw: Q.SwapWorld, walk: dict[str, Any], tmp_path: Path) -> None:
    """결정성 — 같은 입력(새 출력 루트에 같은 재료를 다시 지음) → 계획 세 파일 바이트·content_id 같음."""
    w2 = Q.SwapWorld(tmp_path)
    assert _cid(w2.base) == _cid(sw.base) and _cid(w2.gen) == _cid(sw.gen) and _cid(w2.tok) == _cid(sw.tok)
    rc, st, err = Q.run_cmd(w2, "swap-plan", w2.plan_params(), "swap-plan-main")
    assert rc == 0, (st, err[-1500:])
    d2 = w2.out / st["plan"]
    for f in SW.PLAN_FILES:
        assert (d2 / f).read_bytes() == (walk["plan"] / f).read_bytes(), f
    assert _cid(d2) == _cid(walk["plan"])


def test_fit_and_groups_unit() -> None:
    """gswap-fit-1 바꿔 끼움(n 고정 · 후보 순 한 번 훑기) · gswap-group-1 꼴 묶음."""
    cands = [("a", 50), ("b", 50), ("c", 98), ("d", 101)]
    assert SW._fit(200, cands, 2, 0.02) == [("c", 98), ("d", 101)]  # 앞 둘(100)에서 출발 → c·d 로 바꿔 199(0.5%)
    assert SW._fit(100, cands, 2, 0.02) == [("a", 50), ("b", 50)]  # 이미 허용 안 — 그대로
    assert SW._fit(100, cands, 0, 0.02) == []
    assert len(SW._fit(1000, cands, 2, 0.02)) == 2  # 맞출 수 없어도 n 고정

    def rec(ans: str) -> dict[str, Any]:
        return {"messages": [{"role": "user", "content": "q"}, {"role": "assistant", "content": f"풀이\n답: {ans}"}]}

    assert [SW.group_of(rec(a)) for a in ("B", "③", "O", "X", "30일", "예")] == ["mcq4", "mcq4", "ox", "ox", "short", "short"]
    assert SW.group_of({"messages": [{"role": "user", "content": "q"}, {"role": "assistant", "content": "자유 글"}]}) is None


# ───────────────────────────── ③ ndb-text-1 · 사본 ─────────────────────────────


def test_ox_instruction_line_is_stripped() -> None:
    """D2-1105 — respgen O/X 사용자 턴(「질문: <지시>」 + 진술)에서 지시 줄을 떼어 진술만 대조 → 완전 일치 적중. 음성 대조: 표에서 그 줄을 빼면 놓침."""
    stmt = Q.ox_stmt(2)
    rows = NS.rows_with({"sealed_418": [NS.row("sealed_418", 7, stmt)]})

    class L:
        def __init__(self) -> None:
            self.rows, self.rules, self.near_dup = rows, NS.rules(), NS.NEAR_DUP

    turn = f"질문: {Q.OX_STEM}\n{stmt}{Q.ANS_INST}"
    assert NDB.split_turn(turn) == (stmt, ())
    assert NDB.ndb_rule(L(), turn) == (True, "exact:sealed_418")
    orig = NDB._INSTR_LINES
    try:
        NDB._INSTR_LINES = frozenset(x for x in orig if x != Q.OX_STEM)
        assert NDB.split_turn(turn)[0] == f"{Q.OX_STEM}\n{stmt}"
        assert NDB.ndb_rule(L(), turn)[1] != "exact:sealed_418"
    finally:
        NDB._INSTR_LINES = orig


def test_qgen_options_restored_from_struct() -> None:
    """§54.1 소비자 의무 — qgen 기록은 meta.qa.question(줄기) + meta.gen.options(보기)로 대조: 「줄기 + 정렬한 보기」 색인과 완전 일치.
    음성 대조: 질문만 대조하면(보기 복원을 끄면) 같은 문항을 놓침(길이 비 < 0.5 · 열쇠 다름)."""
    stem = "가상 법령 제3조의 가상 통지 규정에 관한 지어낸 설명으로 옳은 것은 무엇인가"
    rows = NS.rows_with({"dev_299": [NS.row("dev_299", 4, stem, list(Q.LONG_OPTS))]})
    judge = NDB.Judge(rows, NS.rules(), NS.NEAR_DUP)
    rec = {"meta": {"qa": {"question": stem}, "gen": {"options": [{"text": o, "from": "code"} for o in reversed(Q.LONG_OPTS)]}, "qgen": {"mode": "cpt"}}}
    for mode in NDB.MODES:
        t = NDB.record_texts(rec, mode)
        assert t[0].options == tuple(reversed(Q.LONG_OPTS))
        assert judge.hit(t[0].question, t[0].options) == ("exact", ["dev_299"])
    assert judge.hit(stem, ()) is None  # 질문만 — 놓침
    plain = {"meta": {"qa": {"question": stem}, "gen": {"options": [{"text": o} for o in Q.LONG_OPTS]}}}  # meta.qgen 없음 — 판 15 꺼내기 그대로
    assert NDB.record_texts(plain, "qa")[0].options == ()


def test_qg_forms_copy_matches_respgen() -> None:
    """QG_FORMS_V1 사본 — 꼴·보기 수가 respgen 원본과 같고, 원본 표의 정규 JSON sha256 이 기록값과 같음. 판정 과제 꼴 = 보기 넷."""
    src = (REPO / "tools/respgen/src/pmodel_respgen/qgforms.py").read_text(encoding="utf-8")
    node = next(
        n for n in ast.parse(src).body
        if isinstance(n, (ast.Assign, ast.AnnAssign)) and getattr(n.targets[0] if isinstance(n, ast.Assign) else n.target, "id", None) == "QG_FORMS_V1"
    )  # fmt: skip
    orig = ast.literal_eval(node.value)
    canon = json.dumps(orig, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    assert hashlib.sha256(canon.encode()).hexdigest() == BM.QG_FORMS_SOURCE_SHA256_V1
    assert {k: v["options"] for k, v in orig.items()} == {k: v[0] for k, v in BM.QG_FORMS_V1.items()}
    assert all(v[1] == (v[0] == 4) and v[2] is False for v in BM.QG_FORMS_V1.values())


# ───────────────────────────── ② 담금질(blend-relevance · blend) ─────────────────────────────


@pytest.fixture(scope="module")
def bq(tmp_path_factory: pytest.TempPathFactory) -> RF.World:
    w = RF.World(tmp_path_factory.mktemp("qg-blend"))
    rows = Q.qgen_cpt_rows(w.per)
    planted = rows[0]
    q = planted["meta"]["qa"]["question"]
    w.qg_planted = planted["id"]  # type: ignore[attr-defined]
    w.qg_list = NS.commit_list(w.out, NS.rows_with({"sealed_996": [NS.row("sealed_996", 2, q, list(Q.LONG_OPTS))]}), name="leak-qg")  # type: ignore[attr-defined]
    w.qg_list_other = NS.commit_list(w.out, NS.rows_with({}), name="leak-qg-other")  # type: ignore[attr-defined]
    w.qgen = Q.make_qgen_cpt(w, _cid(w.qg_list))  # type: ignore[attr-defined]
    return w


def _qp(w: RF.World, **over: Any) -> dict[str, Any]:
    p = RF.rel_params(w, RF.rel_views(relevance=RF.RELEVANCE))
    p.update(qa=[w.ref(w.qa), w.ref(w.qgen)], leak_list=w.ref(w.qg_list), near_block=True)  # type: ignore[attr-defined]
    p.update(over)
    return p


def test_blend_qgen_blocks_struct_options(bq: RF.World, monkeypatch: pytest.MonkeyPatch) -> None:
    """qgen 문답(4지 — 보기는 구조 칸)을 받은 blend-relevance: 심은 문항(줄기 + 보기)이 빠짐 · 판 16 · 사후 검사 통과.
    음성 대조(같은 입력·in-process): 보기 복원을 끄면 그 문항이 붙을 수 있는 문답으로 남음."""
    rc, st, err = RF.BF.run_blend(bq, bq.root / "runs" / "qg-on", _qp(bq), name="rel-qg-on")
    assert rc == 0, (st, err[-2000:])
    d = bq.out / st["binidx"]
    used = {r["id"] for r in read_jsonl_zst(d / "qa_items.jsonl.zst")}
    assert bq.qg_planted not in used  # type: ignore[attr-defined]
    assert any(i.startswith("qg:cpt:") for i in used)  # 다른 qgen 문답은 붙음
    m = _json(d / "measures.json")[NDB.MEASURE]
    assert m["hits"]["exact"] >= 1 and m["hits"]["by_part"]["sealed_996"] >= 1
    assert mf.read_manifest(d)["contract_version"] == 16 and mf.read_resolved_config(d / mf.RESOLVED_CONFIG_NAME)["body"]["contract_version"] == 16
    assert BM.postcheck(d) == []
    f, ctx = BM.precheck(_qp(bq), bq.out, command="blend-relevance")
    assert f == [] and bq.qg_planted not in {it.id for it in ctx.items}  # type: ignore[attr-defined]
    monkeypatch.setattr(NDB, "qgen_options", lambda rec: None)
    f, ctx = BM.precheck(_qp(bq), bq.out, command="blend-relevance")
    assert bq.qg_planted in {it.id for it in ctx.items}  # type: ignore[attr-defined]  # 질문만 대조 → 놓침


@pytest.mark.parametrize("case", ["near_off", "no_list", "list_other", "mode_sft", "answer_form", "reference", "no_counts", "outcome"])
def test_blend_qgen_rejects(bq: RF.World, case: str) -> None:
    """§55.1 — 두 갈래 오류(ⓐ param_invalid params.near_block_inputs · ⓑ input_invalid inputs.qgen_leak_same) · inputs.qgen_mode · inputs.refiltered."""
    w = bq
    want = {
        "near_off": ("params.near_block_inputs", "param_invalid"), "no_list": ("params.near_block_inputs", "param_invalid"),
        "list_other": ("inputs.qgen_leak_same", "input_invalid"), "mode_sft": ("inputs.qgen_mode", "input_invalid"),
        "answer_form": ("inputs.qgen_mode", "input_invalid"), "reference": ("inputs.qgen_mode", "input_invalid"),
        "no_counts": ("inputs.refiltered", "input_not_refiltered"), "outcome": ("inputs.refiltered", "input_not_refiltered"),
    }[case]  # fmt: skip
    over: dict[str, Any] = {}
    lc = _cid(w.qg_list)  # type: ignore[attr-defined]
    if case == "near_off":
        over = {"near_block": False, "leak_list": None}
    elif case == "no_list":
        over = {"leak_list": None}
    elif case == "list_other":
        over = {"leak_list": w.ref(w.qg_list_other)}  # type: ignore[attr-defined]
    else:
        kw = {"mode_sft": {"mode": "sft"}, "answer_form": {"answer_form": "span_only"}, "reference": {"reference": True},
              "no_counts": {"counts": False}, "outcome": {"outcome": "dropped"}}[case]  # fmt: skip
        g = Q.make_qgen_cpt(w, lc, name=f"qgen-cpt-{case.replace('_', '-')}", **kw)
        over = {"qa": [w.ref(w.qa), w.ref(g)]}
    f, _c = BM.precheck(_qp(w, **over), w.out, command="blend-relevance")
    assert want in {(x.item, x.error) for x in f}, [(x.item, x.error, x.message[:120]) for x in f]


def test_blend_accepts_qgen_and_rejects_without(bq: RF.World) -> None:
    """blend(본 혼합 명령) — qgen 문답이 있으면 near_block·leak_list 를 받음(§54.6 ⑤ 판 16) · qgen 이 없으면 판 15 그대로 거부(params.schema)."""
    w = bq
    p = w.params(RF.BF.config_views())
    p.update(qa=[w.ref(w.qa), w.ref(w.qgen)], leak_list=w.ref(w.qg_list), near_block=True)  # type: ignore[attr-defined]
    f, ctx = BM.precheck(p, w.out, command="blend")
    assert not [x for x in f if x.item in ("params.schema", "params.near_block_inputs", "inputs.qgen_leak_same", "inputs.qgen_mode")], [
        (x.item, x.message[:100]) for x in f
    ]
    assert ctx.qgen is True and BM.contract_of(ctx.params, ctx.qgen) == 16
    p.update(qa=[w.ref(w.qa)])
    f, _c = BM.precheck(p, w.out, command="blend")
    assert ("params.schema", "param_invalid") in {(x.item, x.error) for x in f}


# ───────────────────────────── 골든 — 기준 커밋(HEAD = 판 15) 코드와 바이트 같음 ─────────────────────────────


def _src_head(tmp: Path) -> Path | None:
    try:
        tar = subprocess.run(["git", "-C", str(REPO), "archive", "HEAD", "tools/mix/src", "tools/mix/tool.toml"],
                             capture_output=True, check=True, timeout=120).stdout  # fmt: skip
    except (OSError, subprocess.SubprocessError):
        return None
    d = tmp / "head"
    d.mkdir()
    subprocess.run(["tar", "-x", "-C", str(d)], input=tar, check=True)
    return d / "tools" / "mix" / "src"


def _same(a: Path, b: Path) -> None:
    def files(d: Path) -> list[str]:
        return sorted(x.relative_to(d).as_posix() for x in d.rglob("*")
                      if x.is_file() and x.relative_to(d).parts[0] != "logs" and x.name not in ("manifest.json", "measures.json"))  # fmt: skip

    assert files(a) == files(b)
    for f in files(a):
        assert (a / f).read_bytes() == (b / f).read_bytes(), f
    ma, mb = _json(a / "measures.json"), _json(b / "measures.json")
    for k in TIME:
        ma.pop(k, None), mb.pop(k, None)
    assert ma == mb
    fa, fb = mf.read_manifest(a), mf.read_manifest(b)
    assert (fa["contract_version"], fa["params_hash"], fa["content_id"]) == (fb["contract_version"], fb["params_hash"], fb["content_id"])


@pytest.mark.parametrize("case", ["blend", "blend_relevance_ndb"])
def test_golden_no_qgen_equals_head(bq: RF.World, tmp_path: Path, case: str) -> None:
    """qgen 입력 없는 run — HEAD(판 15) 코드와 판 16 코드의 산출 바이트·content_id·measures(시간 칸 밖) 같음(근접 차단을 켠 run 포함)."""
    src = _src_head(tmp_path)
    if src is None:
        pytest.skip("git archive HEAD 를 만들 수 없음(저장소 밖)")
    w = bq
    if case == "blend":
        p = w.params(RF.BF.config_views())
    else:
        p = RF.rel_params(w, RF.rel_views(relevance=RF.RELEVANCE))
        p.update(leak_list=w.ref(w.qg_list), near_block=True)  # type: ignore[attr-defined]
    got = {}
    for tag, env in (("head", {"PYTHONPATH": os.pathsep.join(filter(None, (str(src), os.environ.get("PYTHONPATH"))))}), ("new", None)):
        rc, st, err = RF.BF.run_blend(w, w.root / "runs" / f"gold-{case}-{tag}", p, name=f"gold-{case.replace('_', '-')}-{tag}", env=env)
        assert rc == 0, (tag, err[-1500:])
        got[tag] = w.out / st["binidx"]
    _same(got["head"], got["new"])


def test_blend_qgen_render_keeps_options(bq: RF.World) -> None:
    """D2-1118 ④ — qgen 4지 담금질 문답은 검증한 보기 순서 그대로 「A. …」 줄을 물음 뒤에 · qagen 문답 글은 그대로(판 15 바이트)."""
    rec = next(iter_shards(bq.qgen / "records"))  # type: ignore[attr-defined]
    t = BM.item_text(rec, True, "span_sentence")
    opts = [o["text"] for o in rec["meta"]["gen"]["options"]]
    want_q = rec["meta"]["qa"]["question"] + "".join(f"\n{'ABCD'[i]}. {o}" for i, o in enumerate(opts))
    assert t.startswith(f"{BM.QA_Q}{want_q}\n{BM.QA_A}B. {opts[1]}"), t
    plain = next(iter_shards(bq.qa / "records"))
    assert BM.item_text(plain, True, "span_sentence").startswith(f"{BM.QA_Q}{plain['meta']['qa']['question']}\n{BM.QA_A}")


def test_blend_qgen_disposition_tags(bq: RF.World) -> None:
    """D2-1118 ⑤ — 지금 규칙 그대로(share_unmet) · 규칙 문답을 뺀 qgen run 은 처분 ⓐ 「상한에서 멈춤 — Q2-277 까지 보류」로 표시."""
    w = bq
    f, _c = BM.precheck(_qp(w, qa=[w.ref(w.qgen)], rule_qa=[]), w.out, command="blend-relevance")  # type: ignore[attr-defined]
    su = [x for x in f if x.error == "share_unmet"]
    assert su and all(x.message.startswith("[qgen 처분 ⓐ 상한에서 멈춤") for x in su if x.message.find("꼴 몫 상한") >= 0), [x.message[:120] for x in f]
    assert any("Q2-277" in x.message for x in su)
