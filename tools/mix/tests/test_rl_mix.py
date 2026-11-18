# SPDX-License-Identifier: Apache-2.0
"""mix 판 7 — `rl` 명령(구현 회차 M3, docs/tools/mix.md §19.4.3·§22) 최소 자기 시험.

정답은 rl_fixture 의 손 셈이다(입력별 레코드 수·거름 표본·외부 쌍 수). 계약·골든·음성 대조의 본 시험은 test-engineer 몫 — 여기는 구현자가
「돌고, 결정적이고, 거부해야 할 때 거부한다」를 보이는 데까지(음성 대조: 처분 없는 설정 잎·값 엇갈림·우연 정답률 문턱·검증기 소속·
별칭표·사전 검증 셋·외부 쌍 pending·상한 넘김·생각 구간 짝·보존 단위·id 겹침·사후 재셈 변조).
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

import census_fixture as CF
import pytest
import rl_fixture as R
from pmodel_mix import rlmix
from pmodel_mix.shards import iter_shards


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> R.RlWorld:
    return R.RlWorld(tmp_path_factory.mktemp("rl"))


@pytest.fixture(scope="module")
def base(world: R.RlWorld) -> dict[str, Path]:
    rc, st, err = R.run_rl(world, world.root / "run-base", world.params())
    assert rc == 0, err
    return {r: world.out / st[r] for r in rlmix.ROLES}


def _meas(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def _rows(d: Path) -> list[dict[str, Any]]:
    return list(iter_shards(d / "records"))


def _fail(st: dict[str, Any] | None) -> tuple[str, list[str]]:
    assert st is not None
    return st["error_type"], [x["item"] for x in st.get("failures") or []]


# ───────────────────────────── 정상 경로 ─────────────────────────────


def test_end_to_end_ledgers_and_shares(base: dict[str, Path]) -> None:
    t, p = base[rlmix.ROLE_TASKS], base[rlmix.ROLE_PAIRS]
    mt, mp = _meas(t), _meas(p)
    # 손 셈 — 과제: 입력 둘(법령 26 = 정상 20 + 거름 6 · 독해·라벨 21), 쌍: 규칙 13(차단 1) + 외부 4
    # 외부 쌍 몫 = 외부 ÷ 규칙 쌍(D2-0532 ②) ≤ 0.3 → 규칙 12 에 외부 ⌊0.3 × 12⌋ = 3(1 은 순서 끝에서 덜어냄)
    led = mt["mix.rl_ledger"]
    assert led["in"] == 47 and led["out"] == 41
    assert led["dropped"] == {
        "excluded_source": 1,
        "exclude_doc_v01": 1,
        "registered_unit_v01": 2,
        "blocklist": 2,
        "exposure_cap": 0,
        "external_cap": 0,
    }
    assert mt["mix.blocklist_dropped_by_source"] == {"blocklist": 1, "add": 1}
    st = mt["mix.shares"]["tasks_per_exposure_key"]
    assert (st["nominal"], st["realized"], st["keys_over"], st["dropped"], st["ok"]) == (
        30,
        1,
        0,
        0,
        True,
    )
    assert set(mt["mix.shares"]) == {"tasks_per_exposure_key"} and mt["mix.rl_pairs"] is None
    lp = mp["mix.rl_ledger"]
    assert lp["in"] == 17 and lp["out"] == 15 and lp["dropped"]["blocklist"] == 1
    assert lp["by_input"]["pairs_external[0]"] == {
        "in": 4,
        "out": 3,
        "dropped": {**dict.fromkeys(rlmix.REASONS, 0), "external_cap": 1},
    }
    sh = mp["mix.shares"]["external_pairs"]
    assert (sh["numerator"], sh["denominator"], sh["nominal"], sh["ok"]) == (3, 12, 0.3, True)
    assert mp["mix.rl_tasks"] is None and mp["mix.rl_pairs"]["by_bucket"] == {
        "external": 3,
        "rule": 12,
    }
    # 과제 내용 셈 — 갈래·꼴·검증기·우연 정답률(문턱 0.25 미만 — 가장 큰 값은 019 라벨 0.2)
    c = mt["mix.rl_tasks"]
    assert c["by_family"] == {"label": 3, "norm": 20, "reading": 18}
    assert c["by_form"]["unanswerable"] == 3
    assert c["chance"] == {"max": 0.2, "threshold": 0.25, "over_threshold": 0}
    assert c["by_verifier_ref"] == {"exact-1": 20, "mrc-1": 18, "set-f1-1": 3}
    # 기권률 보고용 표지 — 과제(독해 18 가운데 답 없음 3)·쌍(기권 선호 6 / 답 선호 9 — 규칙 6 + 외부 3)
    assert mt["mix.rl_abstention"]["tasks"] == {
        "reading": 18,
        "unanswerable": 3,
        "unanswerable_share": 3 / 18,
    }
    assert mt["mix.rl_abstention"]["pairs"] is None
    assert mp["mix.rl_abstention"]["pairs"] == {
        "abstain_preferred": 6,
        "answer_preferred": 9,
        "other": 0,
        "abstain_share": 6 / 15,
    }
    assert mt["mix.config_reads"]["unread"] == 0 and mt["mix.eval_marked_residual"] is None
    assert rlmix.postcheck(t) == [] and rlmix.postcheck(p) == []
    for d, n in ((t, 41), (p, 15)):
        rows = _rows(d)
        assert len(rows) == n and [r["id"] for r in rows] == sorted(r["id"] for r in rows)


def test_output_is_input_plus_meta_mix(world: R.RlWorld, base: dict[str, Path]) -> None:
    src = {r["id"]: r for rows in world.task_rows.values() for r in rows}
    for o in _rows(base[rlmix.ROLE_TASKS]):
        mx = o["meta"].pop("mix")
        assert set(mx) == set(rlmix.MIX_KEYS) and mx["repeat"] == 0
        assert mx["bucket"] == o["meta"]["task"]["family"]
        assert o == src[o["id"]]
    srcp = {r["id"]: r for r in world.pair_rows["pairs[0]"] + world.ext_rows}
    for o in _rows(base[rlmix.ROLE_PAIRS]):
        mx = o["meta"].pop("mix")
        assert mx["bucket"] == ("external" if o["id"].startswith("ext:") else "rule")
        assert o == srcp[o["id"]]


def test_exposure_ledgers_per_channel(base: dict[str, Path]) -> None:
    from pmodel_mix.shards import read_jsonl_zst  # noqa: PLC0415

    et = list(read_jsonl_zst(base[rlmix.ROLE_TASKS] / "exposure.jsonl.zst"))
    ep = list(read_jsonl_zst(base[rlmix.ROLE_PAIRS] / "exposure.jsonl.zst"))
    assert all(set(e["by_channel"]) == {"rl"} for e in et) and sum(e["count"] for e in et) == 41
    assert all(set(e["by_channel"]) == {"pref"} for e in ep) and sum(e["count"] for e in ep) == 15
    # 같은 QA 가 과제와 쌍에 같은 열쇠로 노출됨(합산은 보고 쪽 — 혼합은 합치지 않음)
    assert {e["exposure_key"] for e in et} & {e["exposure_key"] for e in ep} >= {"qa:qa-mrc-00"}


def test_deterministic_two_runs(tmp_path: Path) -> None:
    hashes = []
    for tag in ("a", "b"):
        w = R.RlWorld(tmp_path / tag)
        rc, st, err = R.run_rl(w, w.root / "run", w.params())
        assert rc == 0, err
        one = {}
        for r in rlmix.ROLES:
            d = w.out / st[r]
            one[r] = {
                p.relative_to(d).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(d.rglob("*"))
                if p.is_file()
                and p.name not in ("measures.json", "run_context.json", "manifest.json")
            }
            one[r]["content_id"] = json.loads((d / "manifest.json").read_text())["content_id"]
        hashes.append(one)
    assert hashes[0] == hashes[1]


def test_rerun_reuses_complete_outputs(world: R.RlWorld, base: dict[str, Path]) -> None:
    rc, st, err = R.run_rl(world, world.root / "run-again", world.params())
    assert rc == 0, err
    assert st["cached"] == {r: True for r in rlmix.ROLES}


def test_external_cap_drops_from_order_end(world: R.RlWorld) -> None:
    """외부 쌍 상한을 0.1 로 — 몫 = 외부 ÷ 규칙 쌍(D2-0532 ②)이라 규칙 쌍 12 에 허용 floor(0.1×12) = 1 개. 덜어내는 것은 sha256 순 끝(남는 하나 = 순서 맨 앞)."""
    v = R.config_views({"rl.external_preference.max_share": 0.1})
    rc, st, err = R.run_rl(world, world.root / "run-cap", world.params(v), name="rl-cap")
    assert rc == 0, err
    d = world.out / st[rlmix.ROLE_PAIRS]
    m = _meas(d)
    assert m["mix.rl_ledger"]["dropped"]["external_cap"] == 3
    assert (
        m["mix.shares"]["external_pairs"]["numerator"] == 1
        and m["mix.shares"]["external_pairs"]["ok"]
    )
    kept = [r["id"] for r in _rows(d) if r["id"].startswith("ext:")]
    seed = "mix-rl-1"
    order = sorted(
        (r["id"] for r in world.ext_rows),
        key=lambda i: hashlib.sha256(f"{seed}:pairs_external[0]\x1f{i}".encode()).hexdigest(),
    )
    assert kept == order[:1]
    assert rlmix.postcheck(d) == []
    print("음성 대조[상한] 0.3 → 외부 3(덜어냄 1) · 0.1 → 외부 1(덜어냄 3)")  # noqa: T201 — 보고에 붙임


def test_exposure_key_cap_drops_from_order_end(tmp_path: Path) -> None:
    """노출 열쇠당 과제 상한(D2-0532 ①) — 같은 조문(law:0005#제3조)에서 나온 과제 5 개에 상한 2 → 순서(sha256(seed:입력␟id)) 앞 2 개만 남고
    3 개는 장부 exposure_cap. 음성 대조: 상한 30(저장소 값)이면 덜어냄 0 · 상한 null 이면 시작 거부 · 사후 재셈이 상한 변조를 잡음."""
    same = [R.task_record("law", 300 + n, doc="law:0005", unit_key="제3조") for n in range(5)]
    w = R.RlWorld(tmp_path / "w", task_extra=same)
    rc, st, err = R.run_rl(w, w.root / "run30", w.params())
    assert rc == 0, err
    m30 = _meas(w.out / st[rlmix.ROLE_TASKS])
    s30 = m30["mix.shares"]["tasks_per_exposure_key"]
    assert (s30["realized"], s30["keys_over"], s30["dropped"]) == (5, 0, 0)
    assert m30["mix.rl_ledger"]["dropped"]["exposure_cap"] == 0
    v = R.config_views({"rl.mix.max_tasks_per_exposure_key": 2})
    rc, st, err = R.run_rl(w, w.root / "run2", w.params(v), name="rl-cap2")
    assert rc == 0, err
    d = w.out / st[rlmix.ROLE_TASKS]
    m = _meas(d)
    sh = m["mix.shares"]["tasks_per_exposure_key"]
    assert (sh["nominal"], sh["realized"], sh["keys_over"], sh["dropped"], sh["ok"]) == (
        2,
        2,
        1,
        3,
        True,
    )
    assert m["mix.rl_ledger"]["dropped"]["exposure_cap"] == 3
    assert m["mix.rl_ledger"]["by_input"]["tasks[1]"]["dropped"]["exposure_cap"] == 3
    order = sorted(
        (r["id"] for r in same),
        key=lambda i: hashlib.sha256(f"mix-rl-1:tasks[1]\x1f{i}".encode()).hexdigest(),
    )
    kept = sorted(r["id"] for r in _rows(d) if r["meta"]["exposure_key"] == "law:0005#제3조")
    assert kept == sorted(order[:2])
    assert m["mix.exposure"]["max_count"] == 2
    assert rlmix.postcheck(d) == []
    # 사후 재셈 음성 대조 — measure 의 상한 값을 넘게 고친 꼴(명목 1)이면 잡음
    meas = copy.deepcopy(m)
    meas["mix.shares"]["tasks_per_exposure_key"]["nominal"] = 1
    params = json.loads((w.root / "run2" / "params.json").read_text())["params"]
    params["max_tasks_per_exposure_key"] = 1
    probs = rlmix.postcheck(d, measures=meas, params_raw=params)
    assert any(n == "mix.shares_recount" for n, _m in probs), probs
    msg = "음성 대조[노출 열쇠 상한] 30 → 덜어냄 0 · 2 → 덜어냄 3 · 명목 1 로 고친 measure →"
    print(msg, probs[:2])  # noqa: T201
    v = R.config_views({"rl.mix.max_tasks_per_exposure_key": None})
    rc, st, _e = R.run_rl(w, w.root / "run-null", w.params(v), name="rl-capnull")
    err, items = _fail(st)
    assert rc == 2 and err == "param_value_missing" and "params.values_present" in items


def test_pending_without_external_is_share_zero(world: R.RlWorld) -> None:
    v = R.config_views({"rl.external_preference.max_share": "pending"})
    rc, st, err = R.run_rl(
        world, world.root / "run-pending-none", world.params(v, external=False), name="rl-nopair"
    )
    assert rc == 0, err
    d = world.out / st[rlmix.ROLE_PAIRS]
    sh = _meas(d)["mix.shares"]["external_pairs"]
    assert (sh["nominal"], sh["numerator"], sh["realized"], sh["ok"]) == ("pending", 0, 0.0, True)
    assert rlmix.postcheck(d) == []


def test_resume_after_crash(world: R.RlWorld, tmp_path: Path) -> None:
    p = world.params(R.config_views({"mix.seed": "mix-rl-resume"}))
    rc, _st, _e = R.run_rl(
        world,
        tmp_path / "r1",
        p,
        name="rl-resume",
        env={"PMODEL_MIX_BREAK": "crash_after_chunks:1"},
    )
    assert rc == 75
    rc, st, err = R.run_rl(world, tmp_path / "r2", p, name="rl-resume")
    assert rc == 0, err
    d = world.out / st[rlmix.ROLE_TASKS]
    assert json.loads((d / "manifest.json").read_text())["resumed_from"] is not None
    assert rlmix.postcheck(d) == [] and rlmix.postcheck(world.out / st[rlmix.ROLE_PAIRS]) == []


# ───────────────────────────── 음성 대조 ─────────────────────────────


def test_unread_owned_key_refuses_start(world: R.RlWorld) -> None:
    v = R.config_views()
    v["cfg_rl"]["external_preference"]["new_knob"] = (
        1  # 혼합 소유 접두(rl.external_preference) 안의 처분 없는 잎
    )
    rc, st, _e = R.run_rl(world, world.root / "neg-unread", world.params(v))
    err, items = _fail(st)
    assert rc == 2 and err == "config_key_unread" and "config.owned_keys_read" in items
    assert "rl.external_preference.new_knob" in st["failures"][0]["message"]
    print("음성 대조[처분 없는 잎] →", st["failures"][0]["message"])  # noqa: T201


def test_value_mismatch_refuses_start(world: R.RlWorld) -> None:
    rc, st, _e = R.run_rl(
        world, world.root / "neg-mismatch", world.params(external_preference_max_share=0.31)
    )
    err, _items = _fail(st)
    assert rc == 2 and err == "config_value_mismatch"


def test_pending_with_external_refuses(world: R.RlWorld) -> None:
    v = R.config_views({"rl.external_preference.max_share": "pending"})
    rc, st, _e = R.run_rl(world, world.root / "neg-pending", world.params(v))
    err, items = _fail(st)
    assert rc == 2 and err == "param_value_missing" and items == ["params.values_present"]
    assert "Q2-087" in st["failures"][0]["message"]
    print("음성 대조[상한 pending + 외부 쌍] →", st["failures"][0]["message"][:120])  # noqa: T201


def test_seed_null_refuses(world: R.RlWorld) -> None:
    v = R.config_views({"mix.seed": None})
    rc, st, _e = R.run_rl(world, world.root / "neg-seed", world.params(v))
    err, _items = _fail(st)
    assert rc == 2 and err == "param_value_missing"


def test_chance_over_threshold_refuses(tmp_path: Path) -> None:
    """우연 정답률 0.25 이상 과제가 섞이면 거부 — 음성 대조: 문턱 바로 아래(0.249)는 통과."""
    bad = R.task_record("aihub_019", 50, family="label", form="set", chance=0.25, ref="set-f1-1")
    w = R.RlWorld(tmp_path / "bad", task_extra=[bad])
    rc, st, _e = R.run_rl(w, w.root / "run", w.params())
    err, items = _fail(st)
    assert rc == 2 and err == "input_invalid" and "inputs.rl_chance" in items, (err, items)
    assert "0.25" in st["failures"][0]["message"]
    print("음성 대조[chance 0.25] →", st["failures"][0]["message"])  # noqa: T201
    ok = R.task_record("aihub_019", 50, family="label", form="set", chance=0.249, ref="set-f1-1")
    w2 = R.RlWorld(tmp_path / "ok", task_extra=[ok])
    rc, st, err = R.run_rl(w2, w2.root / "run", w2.params())
    assert rc == 0, err


def test_chance_threshold_matches_trainset() -> None:
    """RL_CHANCE_MAX 는 trainset 계약 상수(build.CHANCE_MAX)와 같은 값 — 두 곳 기재를 이 시험이 묶음."""
    text = (R.REPO / "tools/trainset/src/pmodel_trainset/build.py").read_text(encoding="utf-8")
    m = re.search(r"^CHANCE_MAX = ([0-9.]+)", text, re.M)
    assert m and float(m.group(1)) == rlmix.RL_CHANCE_MAX


def test_verifier_not_in_bundle_refuses(tmp_path: Path) -> None:
    bad = R.task_record(
        "aihub_019", 50, family="label", form="set", chance=0.2, ref="set-f1-1", sha="0" * 64
    )
    w = R.RlWorld(tmp_path / "w", task_extra=[bad])
    rc, st, _e = R.run_rl(w, w.root / "run", w.params())
    err, items = _fail(st)
    assert rc == 2 and err == "input_invalid" and "inputs.verifier_in_bundle" in items
    # 묶음에서 검증기 하나를 뺀 경우도 같은 검사가 잡음
    w2 = R.RlWorld(tmp_path / "w2", drop_ref="mrc-1")
    rc, st, _e = R.run_rl(w2, w2.root / "run", w2.params())
    assert rc == 2 and "inputs.verifier_in_bundle" in _fail(st)[1]


def test_alias_mismatch_refuses(tmp_path: Path) -> None:
    """보상 갈래(exact_match)와 다른 갈래의 검증기(set-f1-1)를 가리키는 과제 — 별칭표가 잡음."""
    bad = R.task_record(
        "aihub_019", 50, family="label", form="set", chance=0.2, ref="set-f1-1", rfam="exact_match"
    )
    w = R.RlWorld(tmp_path / "w", task_extra=[bad])
    rc, st, _e = R.run_rl(w, w.root / "run", w.params())
    assert rc == 2 and "inputs.verifier_in_bundle" in _fail(st)[1]


def test_bundle_with_failing_probe_refuses(tmp_path: Path) -> None:
    w = R.RlWorld(tmp_path / "w", bad_probe=True)
    rc, st, _e = R.run_rl(w, w.root / "run", w.params())
    err, _items = _fail(st)
    assert rc == 2 and err == "input_invalid" and "사전 검증 셋" in st["failures"][0]["message"]


def test_thinking_span_pairing(tmp_path: Path) -> None:
    """생각 구간 표시가 닫히지 않은 외부 쌍 — false(구간을 학습 신호에서 뺌)이면 거부, true 면 받음(검사가 값에 달림)."""
    w = R.RlWorld(tmp_path / "w", ext_think="open")
    rc, st, _e = R.run_rl(w, w.root / "run", w.params())
    err, items = _fail(st)
    assert rc == 2 and err == "input_invalid" and "inputs.thinking_span" in items
    v = R.config_views({"rl.external_preference.thinking_span_in_loss": True})
    rc, st, e = R.run_rl(w, w.root / "run2", w.params(v), name="rl-think")
    assert rc == 0, e
    w2 = R.RlWorld(tmp_path / "w2", ext_think="closed")
    rc, st, e = R.run_rl(w2, w2.root / "run", w2.params())
    assert rc == 0, e
    pc = _meas(w2.out / st[rlmix.ROLE_PAIRS])["mix.rl_pairs"]["thinking"]
    assert pc == {"pairs_with_think_tag": 1, "unbalanced": 0}


def test_v0_registered_task_refuses(tmp_path: Path) -> None:
    """보존 v0 문서(law:0099)에서 나온 과제 — 생산자 보증 위반이라 입력 결함(거름이 아님)."""
    bad = R.task_record("law", 90, doc="law:0099")
    w = R.RlWorld(tmp_path / "w", task_extra=[bad])
    rc, st, _e = R.run_rl(w, w.root / "run", w.params())
    err, items = _fail(st)
    assert rc == 2 and err == "input_invalid"
    assert any("split.no_registered" in x["message"] for x in st["failures"]), st["failures"]


def test_duplicate_ids_across_inputs_refuse(tmp_path: Path) -> None:
    dup = R.task_record(
        "aihub_019", 60, family="label", form="set", chance=0.2, ref="set-f1-1", rid="task:law:0000"
    )
    w = R.RlWorld(tmp_path / "w", task_extra=[dup])
    rc, st, _e = R.run_rl(w, w.root / "run", w.params())
    assert rc == 2 and "record.id_unique" in st["failures"][0]["message"]


def test_blocklist_add_with_id_layer_refused(tmp_path: Path) -> None:
    w = R.RlWorld(tmp_path, add_ids=True)
    rc, st, _e = R.run_rl(w, w.root / "neg-add", w.params())
    err, items = _fail(st)
    assert rc == 2 and err == "input_invalid" and "inputs.blocklist_add_derived_only" in items


def test_excluded_source_removing_everything_fails(world: R.RlWorld) -> None:
    """산출 0 은 실패 — 선호 쌍을 모두 원천 제외로 비우면 거부(디렉터리만 있고 내용이 없는 산출을 막음)."""
    v = R.config_views({"mix.excluded_sources": ["aihub_mrc016", "hf_smoltalk2_tulu"]})
    rc, st, _e = R.run_rl(world, world.root / "neg-empty", world.params(v))
    err, items = _fail(st)
    assert rc == 2 and err in ("input_invalid", "share_unmet") and "inputs.shares_feasible" in items


def test_recount_catches_tampered_measure(base: dict[str, Path]) -> None:
    mp = _meas(base[rlmix.ROLE_PAIRS])
    bad = copy.deepcopy(mp)
    bad["mix.shares"]["external_pairs"]["numerator"] += 1
    assert any(
        n == "mix.shares_recount" for n, _m in rlmix.postcheck(base[rlmix.ROLE_PAIRS], measures=bad)
    )
    bad = copy.deepcopy(mp)
    bad["mix.rl_ledger"]["dropped"]["blocklist"] -= 1
    assert any(
        n == "mix.rl_ledger_closure"
        for n, _m in rlmix.postcheck(base[rlmix.ROLE_PAIRS], measures=bad)
    )
    bad = copy.deepcopy(_meas(base[rlmix.ROLE_TASKS]))
    bad["mix.rl_tasks"]["chance"]["max"] = 0.01
    assert any(
        n == "mix.shares_recount" for n, _m in rlmix.postcheck(base[rlmix.ROLE_TASKS], measures=bad)
    )


def test_recount_catches_tampered_records(base: dict[str, Path], tmp_path: Path) -> None:
    """산출 과제의 우연 정답률을 문턱 위로 바꾼 사본(입력과도 달라짐) · 외부 쌍 bucket 을 규칙으로 바꾼 사본 — 사후 검사가 잡음."""
    d = tmp_path / "copy" / "mix" / "x" / "y"
    shutil.copytree(base[rlmix.ROLE_TASKS], d)
    rows = _rows(d)
    rows[0]["meta"]["task"]["chance"] = 0.9
    for p in (d / "records").glob("*.zst"):
        p.unlink()
    CF.write_sharded(d / "records", rows, 50_000)
    (d / "manifest.json").unlink()
    probs = rlmix.postcheck(d, out=base[rlmix.ROLE_TASKS].parents[2])
    assert any(n == "mixrec.fields" for n, _m in probs), probs
    d2 = tmp_path / "copy2" / "mix" / "x" / "y"
    shutil.copytree(base[rlmix.ROLE_PAIRS], d2)
    rows = _rows(d2)
    k = next(i for i, r in enumerate(rows) if r["id"].startswith("ext:"))
    rows[k]["meta"]["mix"]["bucket"] = "rule"
    for p in (d2 / "records").glob("*.zst"):
        p.unlink()
    CF.write_sharded(d2 / "records", rows, 50_000)
    (d2 / "manifest.json").unlink()
    probs = rlmix.postcheck(d2, out=base[rlmix.ROLE_PAIRS].parents[2])
    assert any(n == "mix.shares_recount" for n, _m in probs), probs


# ───────────────────────────── 선언 대조 ─────────────────────────────


def test_every_rl_read_parameter_is_declared() -> None:
    """§19.3 ③ — rl 이 읽는 처분(read)의 파라미터가 RlParams 에 있고 처분 표의 rl 항목이 설정 잎과 짝이 맞음."""
    from pmodel_mix import configreads as CR  # noqa: PLC0415
    from pmodel_mix.params import RlParams  # noqa: PLC0415

    reads = {
        pname
        for disp in CR.CONFIG_READS["leaves"].values()
        for cmd, pname in (CR.reads_of(disp) if "read" in disp else [])
        if cmd == "rl"
    }
    assert reads == {
        "excluded_sources",
        "external_preference_max_share",
        "thinking_span_in_loss",
        "seed",
        "max_tasks_per_exposure_key",
    }
    assert reads <= set(RlParams.model_fields)
    assert "planned_commands" not in CR.CONFIG_READS
    assert Counter(rlmix.TYPES.values())["preference_jsonl"] == 2
