# SPDX-License-Identifier: Apache-2.0
"""mix 판 8 회차 M6(docs/tools/mix.md §30 — 사람 결정 D2-0578 ②③ · §29.4 정리) 최소 자기 시험.
계약·골든·음성 대조의 본 시험은 test-engineer 몫 — 여기는 「돌고, 고친 규칙이 실제로 갈린다」까지.

음성 대조: 정수 눈금 바닥을 0 으로 되돌리면 작은 갈래가 0 까지 무너짐(옛 동작 재현) · 규칙 문답 없는 갈래(생성뿐)는 바닥이 있어도 0(D2-0522 그대로) ·
근거 문장이 다른 같은 열쇠는 지우지 않음 · measure 의 floor_items·realized_ratio 를 고친 산출을 사후 검사가 잡음.
"""

from __future__ import annotations

import json
import shutil
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import blend_fixture as BF
import pytest
import test_mix_m5 as M5
from pmodel_mix import blendmix

# ───────────────────────────── 단위: 같은 사실 판정 ─────────────────────────────


def test_same_fact_needs_sentence_containment() -> None:
    n = blendmix.N.norm
    ev = {n("제3조의 기간은 3일 이내로 한다.")}
    assert blendmix.same_fact("제3조의 기간은 3일 이내로 한다.", ev)  # 같음
    assert blendmix.same_fact(
        "기간은 3일 이내로 한다", {n("제3조의 기간은 3일 이내로 한다.")}
    )  # 생성 ⊂ 규칙
    assert blendmix.same_fact("제3조(기간) 제3조의 기간은 3일 이내로 한다.", ev)  # 규칙 ⊂ 생성
    assert not blendmix.same_fact("신고는 3일 이내로 한다.", ev)  # 같은 답 · 다른 문장
    assert not blendmix.same_fact("", ev)  # 근거 문장이 없으면 지우지 않음
    assert not blendmix.same_fact("제3조의 기간은 3일 이내로 한다.", ())


# ───────────────────────────── 단위: 꼴 몫 정수 눈금 바닥 ─────────────────────────────

CAPS = SimpleNamespace(
    per_form_max=0.25, judged_task_like_max=0.15, structural_2hop_max=0.15, model_generated_max=0.30
)


def _fake(
    branches: dict[str, list[tuple[str, str, bool]]],
) -> tuple[Any, list[Any], dict[str, Any]]:
    """갈래 → [(문항 id, 꼴, 생성 여부)] — 문항마다 등장 하나·조각 하나에 붙인 쓰임 하나."""
    items: dict[str, Any] = {}
    units: list[Any] = []
    docs: dict[str, Any] = {}
    for br, rows in branches.items():
        for qid, form, gen in rows:
            items[qid] = blendmix.Item(
                id=qid,
                kind="gen" if gen else "rule",
                source=br,
                doc=f"d:{qid}",
                chunk=f"c:{qid}",
                form=form,
                judged=form == "article_number",
                two_hop=False,
                exposure_key=f"d:{qid}#",
            )
            docs[f"d:{qid}"] = SimpleNamespace(chunks=[{"id": f"c:{qid}"}])
            units.append(SimpleNamespace(doc=f"d:{qid}", occ=0, qa=[[qid]]))
    ctx = SimpleNamespace(params=SimpleNamespace(qa_type_caps=CAPS, seed="s"), docs=docs)
    return ctx, units, items


def _small() -> dict[str, list[tuple[str, str, bool]]]:
    # 형사 갈래 표본 흉내: 쓰임 11 — 꼴 둘(사건명 8 · 참조조문 3) → 「한 꼴 ≤ 0.25」를 정수로 맞출 수 없음
    return {
        "aihub_criminal": [(f"k{i}", "case_name", False) for i in range(8)]
        + [(f"r{i}", "cited_article", False) for i in range(3)],
        "gen_only": [(f"g{i}", "value_question", True) for i in range(5)],
        "big": [(f"b{f}{i}", f"form{f}", False) for f in range(4) for i in range(25)],
    }


def test_small_branch_floor_keeps_one_use_and_gen_only_still_zero(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ctx, units, items = _fake(_small())
    counts, removed = blendmix._caps_violations(ctx, units, items)
    t = {br: c["_total"] for br, c in counts.items()}
    assert t["aihub_criminal"] > 0, counts["aihub_criminal"]
    assert all(
        n <= max(0.25 * t["aihub_criminal"], 1)
        for k, n in counts["aihub_criminal"].items()
        if k.startswith("form.")
    )
    assert (
        t["gen_only"] == 0
    )  # 규칙 문답 없는 갈래 — 모델 생성 몫은 바닥 없음(D2-0522 Q2-175 ① 그대로)
    assert t["big"] == 100 and removed["big"] == 0  # 상한 × 쓰임 ≥ 1 — 바닥이 상한을 바꾸지 않음
    print("바닥 1:", t, dict(removed))  # noqa: T201
    # 음성 대조: 바닥을 0 으로 되돌리면 작은 갈래가 0 까지 무너짐(M5 표본 건조 실행의 share_unmet 재현)
    monkeypatch.setattr(blendmix, "CAP_FLOOR_ITEMS", 0)
    ctx, units, items = _fake(_small())
    counts0, removed0 = blendmix._caps_violations(ctx, units, items)
    t0 = {br: c["_total"] for br, c in counts0.items()}
    assert t0["aihub_criminal"] == 0 and t0["big"] == 100
    print("음성 대조[바닥 0] →", t0, dict(removed0))  # noqa: T201


def test_floor_only_binds_below_one_item() -> None:
    caps = CAPS
    assert blendmix._cap_allow(caps, "form.x", 3) == 1.0  # 0.75 → 1
    assert blendmix._cap_allow(caps, "form.x", 8) == 2.0  # 상한 × 쓰임 ≥ 1 이면 그대로
    assert blendmix._cap_allow(caps, "judged_task_like", 6) == 1.0
    assert blendmix._cap_allow(caps, "judged_task_like", 20) == pytest.approx(3.0)
    assert blendmix._cap_allow(caps, "model_generated", 1) == pytest.approx(0.3)  # 바닥 없음


# ───────────────────────────── 종단: 작은 갈래 · 같은 사실 좁힘 ─────────────────────────────


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> BF.World:
    return BF.World(tmp_path_factory.mktemp("blend-m6"))


def _meas(w: BF.World, st: dict[str, Any]) -> dict[str, Any]:
    return json.loads((w.out / st["binidx"] / "measures.json").read_text("utf-8"))


@pytest.fixture(scope="module")
def small_run(world: BF.World) -> tuple[Path, dict[str, Any]]:
    """한 문서의 빈칸 꼴 규칙 문답만 다른 원천 갈래(aihub_criminal)로 — 꼴 하나뿐인 작은 갈래, 저장소 꼴 몫 상한."""

    def mutate(rows: list[dict[str, Any]]) -> None:
        for r in rows:
            if r["meta"]["source_doc_id"] == "law:0003" and r["qa"]["form"] == "value_cloze":
                r["meta"]["source"] = "aihub_criminal"

    art = M5._rule_art(world, "blend-cptqa-small", mutate)
    v = BF.config_views({"cpt.qa_type_caps": M5._repo("cpt.qa_type_caps")})
    rc, st, err = BF.run_blend(
        world,
        world.root / "run-small",
        world.params(v, rule_qa=[world.ref(art)]),
        name="blend-small",
    )
    assert rc == 0, (st, err[-2000:])
    SMALL_PARAMS["p"] = world.params(v, rule_qa=[world.ref(art)])
    return world.out / st["binidx"], _meas(world, st)


SMALL_PARAMS: dict[str, Any] = {}


def test_small_branch_negative_control_floor_zero(
    world: BF.World, small_run: tuple[Path, dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """음성 대조(종단 계획): 같은 입력에서 바닥을 0 으로 되돌리면 시작 전 계획이 그 갈래를 share_unmet 으로 멈춤(M5 의 실패 꼴)."""
    monkeypatch.setattr(blendmix, "CAP_FLOOR_ITEMS", 0)
    f, _ctx = blendmix.precheck(SMALL_PARAMS["p"], world.out)
    msgs = [x.message for x in f if x.error == "share_unmet"]
    assert any("aihub_criminal" in m for m in msgs), [x.message for x in f]
    print("음성 대조[종단 바닥 0] →", msgs[0][:160])  # noqa: T201


def test_small_branch_attaches_within_floor(small_run: tuple[Path, dict[str, Any]]) -> None:
    d, m = small_run
    sh = m["mix.shares"]
    rows = {k: s for k, s in sh.items() if k.startswith("qa_type.aihub_criminal.")}
    assert "qa_type.aihub_criminal.attachable" not in sh
    by = m["mix.qa_attach"]["total"]["by_source"]["aihub_criminal"]
    assert by["attached"] >= 1 and by["attached_without_caps"] > by["attached"], by
    assert all(s["ok"] and s["floor_items"] == 1 for s in rows.values()), rows
    assert sh["qa_type.law.model_generated"]["floor_items"] == 0
    for ph in ("main", "anneal"):
        s = sh[f"qa_per_1k.{ph}"]
        assert s["realized_ratio"] == round(s["realized"] / s["nominal"], 6)
    assert m["mix.exposure"]["doc_level_keys"]["keys"] >= 0
    assert blendmix.postcheck(d) == []
    print("작은 갈래 →", by, rows)  # noqa: T201


@pytest.mark.parametrize(
    ("tag", "path", "value", "want"),
    [
        ("floor", ("qa_type.aihub_criminal.form.value_cloze", "floor_items"), 5, "floor_items"),
        ("ratio", ("qa_per_1k.main", "realized_ratio"), 1.0, "realized_ratio"),
    ],
)
def test_tampered_floor_and_ratio_caught(
    small_run: tuple[Path, dict[str, Any]],
    tmp_path: Path,
    tag: str,
    path: tuple[str, str],
    value: Any,
    want: str,
) -> None:
    d0, _m = small_run
    d = tmp_path / tag
    shutil.copytree(d0, d)
    mp = d / "measures.json"
    m = json.loads(mp.read_text("utf-8"))
    m["mix.shares"][path[0]][path[1]] = value
    mp.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    probs = blendmix.postcheck(d, out=d0.parents[2])
    assert any(n == "mix.shares_recount" and want in msg for n, msg in probs), probs
    print(f"음성 대조[{tag}] →", [msg for n, msg in probs if want in msg][:1])  # noqa: T201


def test_same_key_different_sentence_kept(world: BF.World) -> None:
    """열쇠(문서|답)는 같으나 규칙 근거 문장이 다른 문장이면 생성 문답을 지우지 않고 dup_key_kept_by_form 으로 셈(D2-0578 ②).
    대조: 근거 문장까지 같은 M5 시험(test_truefalse_does_not_remove_generated_and_dup_rule_counted)은 9 를 지움."""

    def mutate(rows: list[dict[str, Any]]) -> None:
        text = world.texts["law:0000"]
        cs = world.per["law:0000"]
        for r in rows:
            did = r["meta"]["source_doc_id"]
            if r["qa"]["form"] == "value_cloze" and did == "law:0000":
                k = int(r["meta"]["unit_key"][1])
                r["qa"]["answer"] = f"{k}일 이내"
                r["meta"]["fact_key"] = f"{did}|" + blendmix.N.norm(f"{k}일 이내")
                other = f"{k}항 0호: 야간 순찰차량 운행기록과 출동 시각을 매일 대조하여 보관한다."
                s_ = text.index(other)
                e_ = s_ + len(other)
                r["qa"]["evidence"] = {"start": s_, "end": e_, "text": other}
                ch = next(
                    x
                    for x in cs
                    if x["metadata"]["chunk"]["start"] < e_ <= x["metadata"]["chunk"]["end"]
                )
                r["attach"].update(
                    at=e_, chunk_id=ch["id"], chunk_sha256=ch["metadata"]["chunk"]["sha256"]
                )
                r.pop("target", None)
                r["qa"].pop("target", None)

    art = M5._rule_art(world, "blend-cptqa-keyonly", mutate)
    rc, st, err = BF.run_blend(
        world,
        world.root / "run-keyonly",
        world.params(rule_qa=[world.ref(art)]),
        name="blend-keyonly",
    )
    assert rc == 0, (st, err[-1500:])
    m = _meas(world, st)
    assert m["mix.blend_ledger"]["qa"]["dropped"]["dup_rule"] == 0
    assert m["mix.qa_attach"]["dup_rule_by_form"] == {}
    assert m["mix.qa_attach"]["dup_key_kept_by_form"] == {"value_cloze": 9}
    print("열쇠만 같음 →", m["mix.qa_attach"]["dup_key_kept_by_form"])  # noqa: T201


def test_dup_counts_split_when_same_sentence(world: BF.World) -> None:
    """근거 문장까지 같으면 지우고(dup_rule_by_form), 남긴 수(dup_key_kept_by_form)는 비어 있음."""
    art = M5._rule_art(
        world,
        "blend-cptqa-samesent",
        lambda rows: [
            (
                r["qa"].update(answer=f"{int(r['meta']['unit_key'][1])}일 이내"),
                r["meta"].update(
                    fact_key="law:0000|"
                    + blendmix.N.norm(f"{int(r['meta']['unit_key'][1])}일 이내")
                ),
            )
            for r in rows
            if r["qa"]["form"] == "value_cloze" and r["meta"]["source_doc_id"] == "law:0000"
        ],
    )
    rc, st, err = BF.run_blend(
        world, world.root / "run-samesent", world.params(rule_qa=[world.ref(art)]), name="blend-ss"
    )
    assert rc == 0, (st, err[-1500:])
    qa = _meas(world, st)["mix.qa_attach"]
    assert qa["dup_rule_by_form"] == {"value_cloze": 9} and qa["dup_key_kept_by_form"] == {}
    assert Counter(qa["dup_rule_by_form"]).total() == 9
