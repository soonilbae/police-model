# SPDX-License-Identifier: Apache-2.0
"""mix 판 7 — `blend` 명령(구현 회차 M2, docs/tools/mix.md §19.4.1·§21) 최소 자기 시험.

정답은 blend_fixture 의 손 셈(문서 수·반복·거름 표본)이다. 계약·골든·음성 대조의 본 시험은 test-engineer 몫 — 여기는 구현자가
「돌고, 결정적이고, 끊었다 이어지고, 거부해야 할 때 거부한다」를 보이는 데까지(음성 대조: 저장소 꼴 몫 상한·장르 판정 표 없음·재거름 아닌 문답·
지시학습 타입·재서술 입력·원천 배정 없음·예산 엇갈림·예산 null·처분 없는 설정 잎·사후 재셈 변조).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import blend_fixture as BF
import census_fixture as CF
import pytest
import sft_fixture as S
from pmodel_core import manifest as mf
from pmodel_mix import blendmix
from pmodel_mix.shards import read_jsonl_zst


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> BF.World:
    return BF.World(tmp_path_factory.mktemp("blend"))


@pytest.fixture(scope="module")
def base(world: BF.World) -> Path:
    _v, p = world.with_budget()
    rc, st, err = BF.run_blend(world, world.root / "run-base", p)
    assert rc == 0, (st, err[-2000:])
    return world.out / st["binidx"]


def _meas(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def _fail(st: dict[str, Any] | None) -> tuple[str, list[str], str]:
    assert st is not None
    return (
        st["error_type"],
        [x["item"] for x in st.get("failures") or []],
        " | ".join(x["message"] for x in st.get("failures") or []),
    )


# ───────────────────────────── 정상 경로 ─────────────────────────────


def test_end_to_end_shares_epochs_and_ledgers(base: Path) -> None:
    m = _meas(base)
    sh = m["mix.shares"]
    assert all(s["ok"] for s in sh.values() if s["enforced"]), {
        k: s for k, s in sh.items() if s["enforced"] and not s["ok"]
    }
    # 손 셈: 법령 8 − v0.1 exclude_doc 1 = 7 문서 × 4 · 판례 6 − 저관련 2(상한 0.10 — 하나만 남겨도 넘음) = 4 × 2 · 논문 2 × 1
    assert m["mix.domain_epochs"] == {
        "kci": {"cap": 1, "docs": 2, "occurrences": 2},
        "law": {"cap": 4, "docs": 7, "occurrences": 28},
        "precedent": {"cap": 2, "docs": 4, "occurrences": 8},
    }
    led = m["mix.blend_ledger"]["docs"]
    assert led["dropped"]["exclude_doc_v01"] == 1 and led["dropped"]["low_relevance"] == 2
    assert led["in"] == led["out"] + sum(led["dropped"].values())
    qa = m["mix.blend_ledger"]["qa"]
    assert (
        qa["in"] == 72 + 72 and qa["dropped"]["exclude_doc_v01"] == 9 + 9
    )  # 규칙(판 8 §23 — rule_qa) 3 조 × 3 꼴 + 생성 3 조각 × 3 꼴(law:0007)
    # 꼴 몫 상한(풀어 둔 값)은 지켜지고, 붙인 문답이 있음
    assert m["mix.qa_attach"]["total"]["attached"] > 0
    assert sh["qa_type.law.model_generated"]["realized"] <= 0.7 + 1e-9
    # 빈 채널(code)은 몫을 버리고 총량을 줄임(D2-0116 ⑨) — 되새김 실현은 명목보다 작음
    rp = m["mix.replay_plan"]
    assert rp["code"]["eligible"] == 0 and rp["code"]["lost"] == rp["code"]["planned"] > 0
    assert sh["replay"]["realized"] < sh["replay"]["nominal"]
    assert m["mix.exposure"]["keys"] > 0 and m["mix.rephrase"] == {"share": 0.0, "records": 0}
    bl = json.loads((base / "blend.json").read_text(encoding="utf-8"))
    assert [p["name"] for p in bl["phases"]] == ["main", "anneal"]


def test_phase_order_and_qa_after_chunk(world: BF.World, base: Path) -> None:
    """문답은 그 조각 글 바로 뒤(「물음: …」), 조각 순서는 문서 순서, 등장 수 = 반복 상한."""
    rows = list(read_jsonl_zst(base / "docs.jsonl.zst"))
    qrows = {r["id"]: r for r in read_jsonl_zst(base / "qa_items.jsonl.zst")}
    r = next(r for r in rows if r["qa_ids"] and r["kind"] == "domain")
    assert all(qrows[q]["doc"] == r["doc_id"] for q in r["qa_ids"])
    occ: dict[str, int] = {}
    for x in rows:
        if x["kind"] == "domain":
            occ[x["doc_id"]] = occ.get(x["doc_id"], 0) + 1
    assert occ["law:0000"] == 4 and occ.get("law:0007") is None


def test_deterministic_two_worlds(tmp_path: Path, base: Path) -> None:
    w2 = BF.World(tmp_path / "w2")
    _v, p = w2.with_budget()
    rc, st, err = BF.run_blend(w2, tmp_path / "run2", p)
    assert rc == 0, err[-1500:]
    a, b = mf.read_manifest(base), mf.read_manifest(w2.out / st["binidx"])
    assert a["content_id"] == b["content_id"]


def test_resume_after_crash(tmp_path: Path, base: Path) -> None:
    w = BF.World(tmp_path / "w")
    _v, p = w.with_budget()
    rc, _st, _e = BF.run_blend(
        w, tmp_path / "crash", p, env={"PMODEL_MIX_BREAK": "crash_after_chunks:1"}
    )
    assert rc == 75
    rc, st, err = BF.run_blend(w, tmp_path / "resume", p)
    assert rc == 0, err[-1500:]
    m = mf.read_manifest(w.out / st["binidx"])
    assert m["resumed_from"] is not None and m["content_id"] == mf.read_manifest(base)["content_id"]


# ───────────────────────────── 음성 대조 ─────────────────────────────


def _repo_caps() -> dict[str, Any]:
    from pmodel_core.recipe import read_base_config  # noqa: PLC0415

    return read_base_config(S.RECIPE)["cpt"]["qa_type_caps"]


def test_repo_qa_type_caps_refuse_generated_only_branch(world: BF.World) -> None:
    """저장소 값(판정 과제 꼴 ≤ 0.15 · 모델 생성 ≤ 0.30)은 합이 1 이 안 돼 규칙 문답이 없는 법령 갈래에 문답을 붙일 수 없음 → share_unmet
    (D2-0522 Q2-175 ①). 판 8 §23(회차 M5) 뒤: 규칙 문답(rule_qa)을 주면 같은 상한으로 붙음 — 이 시험은 rule_qa 를 뺀 음성 대조."""
    v = BF.config_views({"cpt.qa_type_caps": _repo_caps(), "cpt.budget_tokens": 1})
    rc, st, _e = BF.run_blend(world, world.root / "neg-caps", world.params(v, rule_qa=[]))
    err, items, msg = _fail(st)
    assert rc == 2 and err == "share_unmet" and "inputs.shares_feasible" in items
    assert "law" in msg and "하나도 붙일 수 없습니다" in msg
    print("음성 대조[저장소 꼴 몫 상한] →", msg[:300])  # noqa: T201


def test_genre_caps_without_judge_table_refused(world: BF.World) -> None:
    from pmodel_core.recipe import read_base_config  # noqa: PLC0415

    gc = read_base_config(S.RECIPE)["replay"]["genre_caps"]
    v = BF.config_views({"replay.genre_caps": gc, "cpt.budget_tokens": 1})
    rc, st, _e = BF.run_blend(world, world.root / "neg-genre", world.params(v))
    err, _items, msg = _fail(st)
    assert rc == 2 and err == "param_value_not_implemented" and "장르 판정 표" in msg


def test_budget_is_reference_not_gate(world: BF.World) -> None:
    """판 8(§27.1 — D2-0562): 예산 null 이 정상이고, 10% 엇갈린 값도 거부하지 않고 점검표 배수 칸에만(판 7 은 param_value_missing·share_unmet)."""
    rc, st, err = BF.run_blend(world, world.root / "budget-null", world.params(), name="blend-null")
    assert rc == 0, err[-1500:]
    m = json.loads((world.out / st["binidx"] / "measures.json").read_text(encoding="utf-8"))
    total = m["mix.adequacy"]["required_tokens"]["total"]
    assert m["mix.adequacy"]["budget_reference"] is None and "budget" not in m["mix.shares"]
    v2 = BF.config_views({"cpt.budget_tokens": int(total * 1.1)})
    rc, st, err = BF.run_blend(world, world.root / "budget-off", world.params(v2), name="blend-off")
    assert rc == 0, err[-1500:]
    m2 = json.loads((world.out / st["binidx"] / "measures.json").read_text(encoding="utf-8"))
    assert m2["mix.adequacy"]["budget_reference"]["ratio"] == total / int(total * 1.1)


def test_not_refiltered_qa_refused(world: BF.World) -> None:
    raw = BF.make_qa(world.out, world.chunks, world.reg01, world.per, refiltered=False)
    v = BF.config_views({"cpt.budget_tokens": 1})
    rc, st, _e = BF.run_blend(
        world, world.root / "neg-refilter", world.params(v, qa=[world.ref(raw)])
    )
    err, items, _m = _fail(st)
    assert rc == 2 and err == "input_not_refiltered" and items == ["inputs.refiltered"]


def test_instruction_type_as_qa_refused(world: BF.World, tmp_path: Path) -> None:
    sw = S.World(tmp_path / "sw")
    # 다른 출력 루트의 산출을 이 루트로 옮겨 참조(지시학습 타입 sft_jsonl)
    dst = world.out / "trainset" / "trainset-sft"
    if not dst.exists():
        shutil.copytree(sw.human.parent, dst)
    d = dst / sw.human.name
    v = BF.config_views({"cpt.budget_tokens": 1})
    rc, st, _e = BF.run_blend(world, world.root / "neg-instr", world.params(v, qa=[world.ref(d)]))
    err, items, _m = _fail(st)
    assert rc == 2 and err == "input_invalid" and items == ["inputs.instruction_types_excluded"]


def test_rephrase_input_refused(world: BF.World) -> None:
    v = BF.config_views({"cpt.budget_tokens": 1})
    rc, st, _e = BF.run_blend(
        world, world.root / "neg-rephrase", world.params(v, rephrase=[world.ref(world.domain)])
    )
    err, _items, _m = _fail(st)
    assert rc == 2 and err in (
        "rephrase_not_allowed",
        "input_missing",
    )  # 타입도 틀림(정제) — 몫 0 검사가 먼저 이름을 냄
    assert any(x["error"] == "rephrase_not_allowed" for x in st["failures"])


def test_source_unassigned_refused(world: BF.World) -> None:
    from pmodel_core.recipe import read_base_config  # noqa: PLC0415

    eg = {
        g: [s for s in ss if s != "kci"]
        for g, ss in read_base_config(S.RECIPE)["cpt"]["epochs_group"].items()
    }
    v = BF.config_views({"cpt.epochs_group": eg, "cpt.budget_tokens": 1})
    rc, st, _e = BF.run_blend(world, world.root / "neg-assign", world.params(v))
    err, _items, msg = _fail(st)
    assert rc == 2 and err == "source_unassigned" and "kci" in msg


def test_unread_owned_key_refused(world: BF.World) -> None:
    v = BF.config_views({"cpt.budget_tokens": 1})
    v["cfg_replay"]["new_knob"] = 1
    rc, st, _e = BF.run_blend(world, world.root / "neg-unread", world.params(v))
    err, _items, _m = _fail(st)
    assert rc == 2 and err == "config_key_unread"


def test_recount_catches_tampered_measure(base: Path) -> None:
    m = _meas(base)
    m["mix.shares"]["replay"]["numerator"] += 1
    probs = blendmix.postcheck(base, measures=m)
    assert any(n == "mix.shares_recount" for n, _x in probs), probs
    m2 = _meas(base)
    m2["mix.shares"]["qa_type.law.model_generated"]["numerator"] -= 1
    assert any(n == "mix.shares_recount" for n, _x in blendmix.postcheck(base, measures=m2))
    assert blendmix.postcheck(base) == []


def test_cpt_count_measure_sets_unchanged() -> None:
    """blend 의 measure 이름이 cpt·count 의 집합에 새지 않음(동결 명령 바이트 불변의 전제)."""
    from pmodel_mix import checks  # noqa: PLC0415

    assert not (checks.CPT_MEASURES & checks.BLEND_ONLY_MEASURES)
    assert not (checks.COUNT_MEASURES & checks.BLEND_ONLY_MEASURES)
    assert CF is not None
