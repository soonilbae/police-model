# SPDX-License-Identifier: Apache-2.0
"""mix 판 7 — `sft` 명령·설정 읽기 장치·판 6 받기(구현 회차 M0·M1, docs/tools/mix.md §18·§19) 최소 자기 시험.

정답은 sft_fixture 의 손 셈(원천별 레코드 수·거름 표본)이다. 계약·골든·음성 대조의 본 시험은 test-engineer 몫 — 여기는 구현자가
「돌고, 결정적이고, 거부해야 할 때 거부한다」를 보이는 데까지(음성 대조: 처분 없는 설정 잎·값 엇갈림·몫 미달·pending·목록 밖 원천·
id 층 있는 덧붙는 차단목록·생성 모델 둘·생산자 설정 다름·사후 재셈 변조·cpt 의 지시학습 타입).
"""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

import census_fixture as CF
import pytest
import sft_fixture as S
from pmodel_mix import configreads as CR
from pmodel_mix import sftmix
from pmodel_mix.shards import iter_shards


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> S.World:
    return S.World(tmp_path_factory.mktemp("sft"))


@pytest.fixture(scope="module")
def base(world: S.World) -> Path:
    rc, st, err = S.run_sft(world, world.root / "run-base", world.params())
    assert rc == 0, err
    return world.out / st["mixed"]


def _meas(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def _rows(d: Path) -> list[dict[str, Any]]:
    return list(iter_shards(d / "records"))


def _fail(st: dict[str, Any] | None) -> tuple[str, list[str]]:
    assert st is not None
    return st["error_type"], [x["item"] for x in st.get("failures") or []]


# ───────────────────────────── 정상 경로 ─────────────────────────────


def test_end_to_end_shares_and_ledger(base: Path) -> None:
    m = _meas(base)
    assert all(s["ok"] for s in m["mix.shares"].values()), m["mix.shares"]
    led = m["mix.sft_ledger"]
    # 손 셈: 사람 125(안전 4·일반 30·도메인 65 + 거름 표본 6) + 생성 20 = 145 … 아래는 fixture 의 거름 표본 그대로
    assert led["in"] == len(S.human_rows()) + 20
    assert led["dropped"] == {
        "excluded_source": 1,
        "exclude_doc_v01": 1,
        "registered_unit_v01": 2,
        "blocklist": 2,
        "long_response": 0,
        "addenda_question": 0,
        "bench_overlap": 0,
        "excluded_task": 0,
        "foreign_script": 0,
        "span_answer_not_in_rationale": 0,
    }
    assert (
        led["out"] == 100
        and led["selected"] + led["not_selected"] + sum(led["dropped"].values()) == led["in"]
    )
    assert m["mix.blocklist_dropped_by_source"] == {"blocklist": 1, "add": 1}
    assert m["mix.v01"]["added_units"] == 3 and m["mix.v01"]["dropped_dup_cluster"] is None
    sh = m["mix.shares"]
    assert (
        sh["general"]["numerator"],
        sh["safety"]["numerator"],
        sh["safety_refuse"]["numerator"],
    ) == (30, 3, 2)
    assert (
        sh["police"]["numerator"] >= 40  # 판 9 §31.2 — 분모 = 총 건수(100 × 0.4)
        and sh["admin_reading_in_domain"]["numerator"] <= 10
    )
    assert m["mix.config_reads"]["unread"] == 0 and m["mix.eval_marked_residual"] is None
    rows = _rows(base)
    assert len(rows) == 100 and [r["id"] for r in rows] == sorted(r["id"] for r in rows)
    assert sftmix.postcheck(base) == []


def test_output_is_input_plus_meta_mix(world: S.World, base: Path) -> None:
    src = {r["id"]: r for r in world.human_rows + world.gen_rows}
    for o in _rows(base):
        mx = o["meta"].pop("mix")
        assert set(mx) == set(sftmix.MIX_KEYS)
        o["id"] = o["id"].split("~r")[0]
        assert o == src[o["id"]]


def test_deterministic_two_runs(tmp_path: Path) -> None:
    hashes = []
    for tag in ("a", "b"):
        w = S.World(tmp_path / tag)
        rc, st, err = S.run_sft(w, w.root / "run", w.params())
        assert rc == 0, err
        d = w.out / st["mixed"]
        hashes.append(
            {
                p.relative_to(d).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(d.rglob("*"))
                if p.is_file()
                and p.name not in ("measures.json", "run_context.json", "manifest.json")
            }
        )
        hashes[-1]["content_id"] = json.loads((d / "manifest.json").read_text())["content_id"]
    assert hashes[0] == hashes[1]


def test_repeats_within_cap(world: S.World) -> None:
    # 판 9(§31.2): 경찰 하한 분모 = 총 건수 — 200 × 0.4 = 80 은 fixture 경찰 재료(생성분 설명형 상한 안)로 모자라 0.35(70)로 둠
    v = S.config_views({"mix.sft_total_records": 200, "sft.mix.police_share_min": 0.35})
    rc, st, err = S.run_sft(world, world.root / "run-200", world.params(v))
    assert rc == 0, err
    d = world.out / st["mixed"]
    rows = _rows(d)
    rep = [r for r in rows if r["meta"]["mix"]["repeat"] > 0]
    assert (
        len(rows) == 200 and rep and max(r["meta"]["mix"]["repeat"] for r in rows) == 1
    )  # 반복 상한 2 = 사본 하나까지
    assert all(r["id"].endswith(f"~r{r['meta']['mix']['repeat']}") for r in rep)
    assert sftmix.postcheck(d) == []


def test_total_null_reports_capacity_and_stops(world: S.World, base: Path) -> None:
    v = S.config_views({"mix.sft_total_records": None})
    rc, st, _err = S.run_sft(world, world.root / "run-null", world.params(v))
    err, items = _fail(st)
    assert rc == 2 and err == "param_value_missing" and items == ["params.values_present"]
    cap = _meas(base)["mix.sft_capacity"]["max_total_records"]
    assert f"최대 총 건수 = {cap}" in st["failures"][0]["message"]
    # 그 최대값은 실제로 지켜짐(계획 함수가 같음)
    rc, st2, e2 = S.run_sft(
        world, world.root / "run-cap", world.params(S.config_views({"mix.sft_total_records": cap}))
    )
    assert rc == 0, e2


def test_resume_after_crash(world: S.World, base: Path, tmp_path: Path) -> None:
    v = S.config_views({"mix.seed": "mix-sft-resume"})
    p = world.params(v)
    rc, _st, _e = S.run_sft(
        world,
        tmp_path / "r1",
        p,
        name="sft-resume",
        env={"PMODEL_MIX_BREAK": "crash_after_chunks:1"},
    )
    assert rc == 75
    rc, st, err = S.run_sft(world, tmp_path / "r2", p, name="sft-resume")
    assert rc == 0, err
    d = world.out / st["mixed"]
    assert json.loads((d / "manifest.json").read_text())["resumed_from"] is not None
    assert sftmix.postcheck(d) == []


# ───────────────────────────── 음성 대조 ─────────────────────────────


def test_unread_owned_key_refuses_start(world: S.World) -> None:
    v = S.config_views()
    v["cfg_mix"]["new_knob"] = 1  # 혼합 소유 접두(mix) 안의 처분 없는 잎
    rc, st, _e = S.run_sft(world, world.root / "neg-unread", world.params(v))
    err, items = _fail(st)
    assert rc == 2 and err == "config_key_unread" and "config.owned_keys_read" in items
    assert "mix.new_knob" in st["failures"][0]["message"]
    print("음성 대조[처분 없는 잎] →", st["failures"][0]["message"])  # noqa: T201 — 음성 대조 출력을 보고에 붙임


def test_value_mismatch_refuses_start(world: S.World) -> None:
    rc, st, _e = S.run_sft(world, world.root / "neg-mismatch", world.params(general_ratio=0.31))
    err, _items = _fail(st)
    assert rc == 2 and err == "config_value_mismatch"


def test_police_shortfall_is_share_unmet(world: S.World) -> None:
    # 판 9: 일반 0.3 + 경찰 하한 ≤ 1 이어야 params.shares_sum 을 지남 — 0.65(경찰 재료 40 < 65)로 미달을 만듦
    v = S.config_views({"sft.mix.police_share_min": 0.65, "mix.sft_max_repeats": 1})
    rc, st, _e = S.run_sft(world, world.root / "neg-police", world.params(v))
    err, items = _fail(st)
    assert rc == 2 and err == "share_unmet" and items[0] == "inputs.shares_feasible"
    assert any("police 몫" in x["message"] for x in st["failures"])
    print("음성 대조[경찰 몫 미달] →", st["failures"][0]["message"])  # noqa: T201 — 음성 대조 출력을 보고에 붙임


def test_pending_long_response_refuses(world: S.World) -> None:
    v = S.config_views({"sft.mix.long_response_max_tokens": "pending"})
    rc, st, _e = S.run_sft(world, world.root / "neg-pending", world.params(v))
    err, _items = _fail(st)
    assert rc == 2 and err == "param_value_missing"


def test_source_outside_closed_lists(world: S.World) -> None:
    v = S.config_views({"sft.general_sources": ["aihub_knowledge_dialog", "aihub_news_mrc"]})
    rc, st, _e = S.run_sft(world, world.root / "neg-list", world.params(v))
    err, _items = _fail(st)
    assert rc == 2 and err == "source_not_in_list" and "hf_oasst2" in st["failures"][0]["message"]


def test_producer_config_mismatch(world: S.World) -> None:
    h2 = S.make_sft(
        world.out,
        "trainset-sft-other",
        world.human_rows,
        world.clean,
        world.reg0,
        params={"share_tags_known": ["other"]},
    )
    rc, st, _e = S.run_sft(world, world.root / "neg-producer", world.params(human=[world.ref(h2)]))
    err, _items = _fail(st)
    assert rc == 2 and err == "producer_config_mismatch"


def test_blocklist_add_with_id_layer_refused(tmp_path: Path) -> None:
    w = S.World(tmp_path, add_ids=True)
    rc, st, _e = S.run_sft(w, w.root / "neg-add", w.params())
    err, items = _fail(st)
    assert rc == 2 and err == "input_invalid" and "inputs.blocklist_add_derived_only" in items


def test_two_generators_refused(tmp_path: Path) -> None:
    w = S.World(tmp_path, generator_names=("qwen3-5-122b-a10b", "gpt-oss-120b"))
    rc, st, _e = S.run_sft(w, w.root / "neg-gen", w.params())
    err, _items = _fail(st)
    assert rc == 2 and err == "input_invalid" and "gen.single_model" in st["failures"][0]["message"]


def test_recount_catches_tampered_measure(base: Path) -> None:
    m = _meas(base)
    bad = copy.deepcopy(m)
    bad["mix.shares"]["police"]["numerator"] += 1
    probs = sftmix.postcheck(base, measures=bad)
    assert any(n == "mix.shares_recount" for n, _m in probs), probs
    bad = copy.deepcopy(m)
    bad["mix.sft_ledger"]["dropped"]["blocklist"] -= 1
    assert any(n == "mix.sft_ledger_closure" for n, _m in sftmix.postcheck(base, measures=bad))


def test_recount_catches_tampered_record(base: Path, tmp_path: Path) -> None:
    """산출 레코드의 meta.mix 를 바꾼 사본 — 독립 판정(원천 목록·share_tags)과 달라 잡힘."""
    d = tmp_path / "copy" / "mix" / "x" / "y"
    shutil.copytree(base, d)
    rows = _rows(d)
    rows[0]["meta"]["mix"]["police"] = not rows[0]["meta"]["mix"]["police"]
    for p in (d / "records").glob("*.zst"):
        p.unlink()
    CF.write_sharded(d / "records", rows, 50_000)
    (d / "manifest.json").unlink()
    probs = sftmix.postcheck(d, out=base.parents[2])
    assert any(n == "mix.shares_recount" for n, _m in probs), probs


def test_cpt_refuses_instruction_type_as_derived(tmp_path: Path) -> None:
    w = CF.World(tmp_path, marks=False)
    sft = S.make_sft(w.out, "trainset-sft", S.human_rows(), next(iter(w.cleans.values())), w.reg)
    p = w.params()
    p["derived"] = [w.ref(sft, "d")]
    p["blocklist"] = w.ref(CF.make_blocklist(w), "b")
    rc, st, _e = CF.run_tool("cpt", w.out, tmp_path / "cpt-neg", p, name="cpt-neg")
    err, items = _fail(st)
    assert rc == 2 and err == "input_invalid" and items == ["inputs.instruction_types_excluded"]


# ───────────────────────────── 선언 대조 ─────────────────────────────


def test_config_reads_cover_repo_config_except_removal_keys() -> None:
    """§19.3 ③ ①(정적) — 저장소 config 의 혼합 소유 잎 가운데 처분 없는 것 = 지울 키(표 F)뿐. 지울 키가 config 에서 빠지면 이 집합은 빈다."""
    from pmodel_core.recipe import read_base_config  # noqa: PLC0415

    cfg = read_base_config(S.RECIPE)
    tbl = CR.CONFIG_READS
    unread = {
        p
        for p in CR.leaves({t: cfg.get(t, {}) for t in tbl["views"].values()})
        if CR.owned(p, tbl) and CR.disposition_of(p, tbl) is None
    }
    assert unread <= set(S.REMOVE_KEYS), sorted(unread - set(S.REMOVE_KEYS))
    assert CR.table_problems(tbl) == []


# ───────────────────────────── M1 후속(D2-0525) ─────────────────────────────


def _rec(rid: str, src: str, bucket: str, *, gen: bool = False, order: str = "") -> sftmix.Rec:
    return sftmix.Rec(
        rid=rid,
        inp="generated[0]" if gen else "human[0]",
        role="generated" if gen else "human",
        source=src,
        bucket=bucket,
        police=False,
        generated=gen,
        reading=False,
        admin_reading=False,
        explanatory=False,
        safety=None,
        order=order or hashlib.sha256(rid.encode()).hexdigest(),
    )


def _p(world: S.World, **upd: Any) -> Any:
    from pmodel_mix.params import SftParams  # noqa: PLC0415

    return SftParams.model_validate(world.params()).model_copy(update=upd)


def test_domain_rest_human_first_generated_only_shortfall(world: S.World) -> None:
    """D2-0525 ①: 도메인 「나머지」도 사람 저작 먼저 — 생성분은 사람 저작이 모자라는 만큼만(생성 상한 안이라도 더 들어가지 않음).
    순서 열쇠를 생성분이 앞서게 두어(옛 코드는 순서대로 골라 생성 상한 5 까지 채움) 규칙이 순서를 이기는지 본다."""
    p = _p(world, general_ratio=0.0, general_safety=0.0, police_share_min=0.0, generated_share_max=0.5)
    human = [_rec(f"h{i}", "law", "domain", order=f"z{i}") for i in range(6)]
    gen = [_rec(f"g{i}", "law", "domain", gen=True, order=f"a{i}") for i in range(10)]
    pl = sftmix.plan([*gen, *human], p, 10)
    got = Counter(r.generated for r, _k in pl.picks)
    assert got == {False: 6, True: 4}, got  # 사람 저작 6 전부 + 모자란 4 만 생성(상한 5 보다 적게)
    assert all(k == 0 for _r, k in pl.picks)
    # 사람 저작이 넉넉하면 생성분 0
    many = [_rec(f"h{i}", "law", "domain", order=f"z{i:02d}") for i in range(12)]
    pl2 = sftmix.plan([*gen, *many], p, 10)
    assert sum(r.generated for r, _k in pl2.picks) == 0


def test_magpie_ko_cap_from_repo_config(world: S.World) -> None:
    """D2-0525 ④: 저장소 config 의 sft.mix.general_source_caps.hf_magpie_ko_reasoning = 0.5 를 읽어(배선) 일반 몫 안 Magpie-Ko 를 절반 이하로.
    음성 대조: 상한을 빼면 같은 재료에서 Magpie-Ko 가 절반을 넘는다."""
    src = "hf_magpie_ko_reasoning"
    caps = S.read_base_config(S.RECIPE)["sft"]["mix"]["general_source_caps"]
    views = S.config_views({"sft.mix.general_source_caps": caps})
    assert S.wired_params(views)["general_source_caps"][src] == 0.5
    p = _p(
        world,
        general_ratio=1.0,
        general_safety=0.0,
        general_source_caps=caps,
        general_sources=[src, "hf_oasst2"],
        domain_sources=[],
        police_share_min=0.0,
    )
    mag = [_rec(f"m{i}", src, "general", order=f"a{i:02d}") for i in range(10)]
    oas = [_rec(f"o{i}", "hf_oasst2", "general", order=f"z{i:02d}") for i in range(8)]
    pl = sftmix.plan([*mag, *oas], p, 10)
    n_mag = sum(r.source == src for r, _k in pl.picks)
    s = pl.shares[f"general_source.{src}"]
    assert n_mag == 5 and s["ok"] and s["nominal"] == 0.5 and s["kind"] == "cap", s
    assert pl.dropped_by_cap == {f"general_source.{src}": 5}
    loose = sftmix.plan([*mag, *oas], p.model_copy(update={"general_source_caps": {}}), 10)
    n_loose = sum(r.source == src for r, _k in loose.picks)
    assert n_loose == 10, n_loose  # 음성 대조 — 상한 없으면 순서대로 Magpie-Ko 가 일반 몫 전부
    print(f"음성 대조[Magpie-Ko 상한] 상한 0.5 → {n_mag}/10 · 상한 없음 → {n_loose}/10")  # noqa: T201

