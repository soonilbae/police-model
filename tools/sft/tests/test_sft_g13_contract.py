# SPDX-License-Identifier: Apache-2.0
"""G-13 ⓔ·양성 대조 계약 시험(docs/tools/sft.md §42.12 G-13 · §42.16 merge-rt-1 · §42.23 ② — D2-0875) — 시험자가 계약 문안만 보고 씀.

허용식: τ = max(2e-3, min(0.1 × 어댑터 효과, 1e-2)) · d = |L_병합 − L_어댑터| ÷ L_어댑터 ≤ τ · 효과 e = |L_어댑터 − L_init| ÷ L_어댑터.
  · 효과 0 → 바닥(floor) · 끈 손실을 못 잼 → 바닥(없음 ≠ 넓힘) · bf16 반올림 수준(상대 3e-3 · 효과 5%) 통과 ·
    배율 빠뜨림(효과의 절반) 실패 · 상한 1e-2 초과 실패 · 보고 칸 넷(왕복 loss_init·adapter_effect·loss_tol·loss_judged_by / 점검 ⑧ loss_init·adapter_effect·tolerance·judged_by).

빠른 묶음: 허용식 함수(왕복 (가)·점검 ⑧ 이 같이 부르는 함수)를 독립 오라클(이 파일이 식을 다시 씀)과 격자·무작위로 대조 + 점검 ⑧ 판정이 같은 식.
종단(slow): CPU 작은 무작위 Qwen3 LoRA — 효과 큰 쪽 정상 병합 통과(judged_by ≠ floor) · 배율 빠뜨림(lora_break:no_scale)은 같은 픽스처에서 실패 ·
  효과 0 어댑터(학습률 1e-9) → floor · 점검 ⑥·⑧ 보고 칸.

주의(2026-12-01 시험자 실측): 이 CPU 모형(어휘 151,936 · hidden 16 · 층 2)은 어댑터 효과가 2.5% 부근에서 포화한다(학습률·바퀴·alpha 를 키워도 — 로그 11.93 → 11.64).
  계약 문안(G-13 ⓔ)의 「효과 ≥ 5%」 는 이 모형으로 못 만든다 — 5% 이상은 허용식 단위 시험(아래 A 묶음)이 덮고, 종단은 비율 항(효과 > 2%)까지 덮는다.
"""

from __future__ import annotations

import copy
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import sft_fx as FX  # noqa: E402
import test_sft_v7 as V  # noqa: E402  (구현자의 점검 판정 입력 도우미 _detail_ok 재사용)
from pmodel_sft import preflight as PF  # noqa: E402

needs_assets = pytest.mark.skipif(
    not FX.have_assets(), reason="train-hf 인터프리터 또는 HF 캐시의 Qwen3 토크나이저 없음"
)
FLOOR, K, CAP = 2e-3, 0.1, 1e-2


# ───────────────────────────── 독립 오라클 ─────────────────────────────


def oracle(l_adapter: float, l_merged: float, l_init: float | None) -> dict[str, Any]:
    d = abs(l_merged - l_adapter) / l_adapter
    if l_init is None:
        return {"d": d, "e": None, "tau": FLOOR, "by": "floor", "ok": d <= FLOOR}
    e = abs(l_adapter - l_init) / l_adapter
    ratio = K * e
    if ratio <= FLOOR:
        tau, by = FLOOR, "floor"
    elif ratio >= CAP:
        tau, by = CAP, "cap"
    else:
        tau, by = ratio, "ratio"
    return {"d": d, "e": e, "tau": tau, "by": by, "ok": d <= tau}


def old_rule_ok(l_adapter: float, l_merged: float) -> bool:
    return abs(l_merged - l_adapter) / l_adapter <= FLOOR


def _loss_triplet(e: float, d: float, la: float = 0.58) -> tuple[float, float, float]:
    """효과 e · 어긋남 d 가 되는 (L_어댑터, L_병합, L_init)."""
    return la, la * (1 + d), la * (1 + e)


T = PF.merge_loss_tolerance


# ───────────────────────────── A. 허용식 (빠른 묶음) ─────────────────────────────


def test_g13_floor_when_effect_zero():
    la, lm, li = _loss_triplet(0.0, 1e-3)
    r = T(la, lm, li)
    assert r["judged_by"] == "floor" and r["tol"] == pytest.approx(2e-3) and r["ok"]
    assert r["adapter_effect"] == pytest.approx(0.0)
    # 음성: 효과 0 인데 3e-3 어긋나면 실패(바닥은 옛 절대 문턱 그대로 — 넓히지 않음)
    assert not T(*_loss_triplet(0.0, 3e-3))["ok"]


def test_g13_floor_when_off_loss_unmeasurable_none_is_not_widening():
    r = T(0.58, 0.58 * 1.0015, None)
    assert r["judged_by"] == "floor" and r["tol"] == pytest.approx(2e-3) and r["adapter_effect"] is None
    assert r["ok"]
    bad = T(0.58, 0.58 * 1.003, None)  # 효과를 못 재면 3e-3 은 실패(없음 ≠ 넓힘)
    assert bad["tol"] == pytest.approx(2e-3) and not bad["ok"]
    # 효과 0 과 못 잼은 다른 값: 0.0 ≠ None
    assert T(0.58, 0.58, 0.58)["adapter_effect"] == 0.0


def test_g13_bf16_rounding_level_passes_with_ratio_term():
    r = T(*_loss_triplet(0.05, 3e-3))  # 상대 3e-3(실측 3.06e-3 꼴) · 효과 5%
    assert r["judged_by"] == "ratio" and r["tol"] == pytest.approx(5e-3) and r["ok"]
    # 같은 반올림이 옛 식에서는 걸리고(그래서 넓힘) 새 식은 통과 — 시험 입력이 두 식을 가른다는 증거
    la, lm, _ = _loss_triplet(0.05, 3e-3)
    assert not old_rule_ok(la, lm)


@pytest.mark.parametrize("effect", [0.05, 0.2, 0.5])
def test_g13_scale_missing_is_caught_because_ratio_term_scales(effect):
    """배율 빠뜨림 = 효과의 절반이 사라짐(d ≈ 0.5 e) → 비율 k = 0.1 의 5 배라 항상 실패(상한 1e-2 보다도 큼)."""
    la, lm, li = _loss_triplet(effect, 0.5 * effect)
    r = T(la, lm, li)
    assert not r["ok"], r
    # 대조: 절대 문턱만 1e-2 로 올린 길(버린 길)은 효과 1% 이하 배율 빠뜨림을 놓침 — 비율 항이 있어야 하는 까닭
    la, lm, li = _loss_triplet(0.015, 0.0075)
    assert abs(lm - la) / la <= 1e-2  # 옛 절대 1e-2 라면 통과
    assert not T(la, lm, li)["ok"]  # 새 식은 ratio·바닥(2e-3) 둘 다 넘어 실패


def test_g13_cap_binds_when_effect_is_huge():
    r = T(*_loss_triplet(0.8, 1.1e-2))
    assert r["judged_by"] == "cap" and r["tol"] == pytest.approx(1e-2) and not r["ok"]
    ok = T(*_loss_triplet(0.8, 0.9e-2))
    assert ok["judged_by"] == "cap" and ok["ok"]
    # 상한이 없었다면(0.1 × 0.8 = 8e-2) 1.1e-2 도 통과했을 것 — 입력이 상한 유무를 가른다
    assert K * 0.8 >= 1.1e-2


def test_g13_missing_measurement_is_never_a_pass():
    assert not T(None, 1.0, 1.0)["ok"]
    assert not T(1.0, None, 1.0)["ok"]


def test_g13_formula_matches_independent_oracle_random_grid():
    rng = random.Random(20261201)
    n_cmp = 0
    for _ in range(4000):
        la = rng.uniform(0.2, 3.0)
        e = rng.choice([0.0, rng.uniform(0, 0.03), rng.uniform(0.0, 0.3), rng.uniform(0.3, 2.0)])
        d = rng.choice([rng.uniform(0, 4e-3), rng.uniform(0, 3e-2), rng.uniform(0, 0.5 * e + 1e-3)])
        sign_e = rng.choice([1, -1])
        l_init = la * (1 + sign_e * e)
        l_merged = la * (1 + rng.choice([1, -1]) * d)
        want = oracle(la, l_merged, l_init)
        # 경계 가까운 표본은 부동소수 오차 때문에 빼고 셈(상대 1e-9)
        if abs(want["d"] - want["tau"]) < 1e-9 * want["tau"]:
            continue
        got = T(la, l_merged, l_init)
        assert got["ok"] == want["ok"], (la, l_merged, l_init, want, got)
        assert got["tol"] == pytest.approx(want["tau"], rel=1e-9), (want, got)
        assert got["judged_by"] == want["by"], (want, got)
        n_cmp += 1
    assert n_cmp > 3500
    # 없음(못 잼)
    for _ in range(500):
        la = rng.uniform(0.2, 3.0)
        lm = la * (1 + rng.uniform(0, 5e-3))
        want = oracle(la, lm, None)
        if abs(want["d"] - FLOOR) < 1e-12:
            continue
        got = T(la, lm, None)
        assert (got["ok"], got["tol"], got["judged_by"]) == (want["ok"], FLOOR, "floor")


def test_g13_widening_only_old_passes_still_pass():
    """옛 식(d ≤ 2e-3)으로 통과하던 것은 어떤 효과에서도 새 식으로 통과(넓히기만 함)."""
    rng = random.Random(7)
    for _ in range(1500):
        la = rng.uniform(0.2, 3.0)
        d = rng.uniform(0, 2e-3 * 0.999)
        e = rng.choice([None, 0.0, rng.uniform(0, 1.0)])
        li = None if e is None else la * (1 + e)
        assert T(la, la * (1 + d), li)["ok"]


def test_g13_preflight_c8_judge_uses_same_formula():
    """점검 ⑧ 판정이 같은 식 — 왕복 (가)와 같은 병합본이 한 자리에서만 걸리지 않는다."""
    rng = random.Random(11)
    base = V._detail_ok()
    n = 0
    for _ in range(600):
        la = rng.uniform(0.3, 2.5)
        e = rng.choice([None, 0.0, rng.uniform(0, 0.04), rng.uniform(0.04, 1.0)])
        d = rng.choice([rng.uniform(0, 4e-3), rng.uniform(0, 3e-2)])
        li = None if e is None else la * (1 + e)
        lm = la * (1 + d)
        want = oracle(la, lm, li)
        if abs(want["d"] - want["tau"]) < 1e-9 * want["tau"]:
            continue
        det = copy.deepcopy(base)
        det["⑧"] = {"applicable": True, "loss_adapter": la, "loss_merged": lm, "loss_init": li}
        verdict, _why = PF.judge(det)
        assert (verdict["⑧"] == "pass") == want["ok"], (la, lm, li, want, verdict["⑧"])
        assert verdict["⑧"] == ("pass" if T(la, lm, li)["ok"] else "fail")
        n += 1
    assert n > 500


# ───────────────────────────── B. 종단(CPU · slow) ─────────────────────────────

BIG = {
    "training_method": "lora",
    "lora": {"r": 8, "alpha": 128.0, "targets": "all_linear", "dropout": 0.0},
    "lr": 1e-2,
    "epochs": 10,
    "records_per_step": 1,
}
PF_BIG = {**BIG, "epochs": 3, "records_per_step": 2}


@pytest.fixture(scope="module")
def kworld(tmp_path_factory):
    if not FX.have_assets():
        pytest.skip("train-hf 또는 Qwen3 캐시 없음")
    base = tmp_path_factory.mktemp("sft_g13")
    FX.make_tiny_model(base / "m0", seed=0, gen_config=None)
    return base


def _scene(base: Path, tag: str):
    out = base / tag / "out"
    out.mkdir(parents=True)
    recs = FX.make_records(out, FX.default_records(40))
    init = FX.make_ckpt(
        out,
        name="base-init",
        model_src=base / "m0",
        tok_src=FX.BASE_SNAP,
        declaration=FX.BASE_DECL,
        params_n=2_500_000,
    )
    gen = json.loads((FX.INSTRUCT_SNAP / "generation_config.json").read_text())
    gen["eos_token_id"] = [151645]  # 합성 Qwen의 턴 끝
    config = out.parent / "generation_config.json"
    config.write_text(json.dumps(gen))
    cs = FX.make_ckpt(
        out,
        name="inst-src",
        model_src=base / "m0",
        tok_src=FX.INSTRUCT_SNAP,
        declaration=FX.INSTRUCT_DECL,
        gen_config_src=config,
        params_n=2_500_000,
    )
    return out, recs, init, cs


def _go(base: Path, tag: str, *, cmd: str, names: dict, env=None, **over) -> dict:
    out, recs, init, cs = _scene(base, tag)
    run = out.parent / "run"
    r = FX.run_cli(
        out, run, FX.bundle(out, recs, init, cs, names=names, **over), cmd=cmd, env=env
    )
    res: dict[str, Any] = {"out": out, "rc": r.returncode, "stderr": r.stderr[-3000:]}
    if (run / "status.json").is_file():
        res["status"] = FX.status(run)
    if (run / "precheck.json").is_file():
        res["pre"] = json.loads((run / "precheck.json").read_text(encoding="utf-8"))
    return res


def _first(out: Path, name: str) -> Path:
    ds = sorted((out / "sft" / name).glob("[0-9a-f]*"))
    assert len(ds) == 1, (name, ds)
    return ds[0]


@pytest.fixture(scope="module")
def g13runs(kworld):
    names = {"final": "g-final", "trace": "g-trace"}
    pf_names = {"report": "g-pf"}
    jobs = {
        "ok": lambda: _go(kworld, "ok", cmd="train", names=names, **BIG),
        "no_scale": lambda: _go(
            kworld,
            "no_scale",
            cmd="train",
            names=names,
            env={"PMODEL_SFT_BREAK": "lora_break:no_scale"},
            **BIG,
        ),
        "zero": lambda: _go(
            kworld,
            "zero",
            cmd="train",
            names=names,
            **{**BIG, "lr": 1e-9, "epochs": 2, "records_per_step": 4},
        ),
        "pf": lambda: _go(
            kworld, "pf", cmd="preflight", names=pf_names, gpu_peak_tflops=100.0, **PF_BIG
        ),
        "pf_no_scale": lambda: _go(
            kworld,
            "pf_no_scale",
            cmd="preflight",
            names=pf_names,
            gpu_peak_tflops=100.0,
            env={"PMODEL_SFT_BREAK": "lora_break:no_scale"},
            **PF_BIG,
        ),
    }
    with ThreadPoolExecutor(len(jobs)) as ex:
        futs = {k: ex.submit(f) for k, f in jobs.items()}
        return {k: f.result() for k, f in futs.items()}


def _mrt(res: dict) -> dict:
    fin = _first(res["out"], "g-final")
    return json.loads((fin / "measures.json").read_text(encoding="utf-8"))["sft.merge_roundtrip"]


@pytest.mark.slow
@needs_assets
def test_g13_positive_control_normal_merge_passes_and_not_floor(g13runs):
    """양성 대조 — 효과가 2% 를 넘는 어댑터의 정상 병합(bf16 저장)은 통과하고 비율 항이 판정한다(바닥 아님). 보고 칸 넷이 있고 식과 맞는다."""
    r = g13runs["ok"]
    assert r["rc"] == 0, r["status"] if "status" in r else r["stderr"]
    m = _mrt(r)
    for k in ("loss_init", "adapter_effect", "loss_tol", "loss_judged_by", "loss_rel"):
        assert m.get(k) is not None, (k, m)
    e = m["adapter_effect"]
    assert e > 0.02, f"시험 전제: 이 픽스처의 효과가 2% 위(바닥 아님) — 실제 {e}"
    want_tol = max(FLOOR, min(K * e, CAP))
    assert m["loss_tol"] == pytest.approx(want_tol, rel=1e-9)
    assert m["loss_judged_by"] in ("ratio", "cap") and m["loss_judged_by"] != "floor"
    assert m["loss_judged_by"] == ("cap" if K * e >= CAP else "ratio")
    assert m["loss_rel"] <= m["loss_tol"]
    # 독립 재계산: loss_init 과 효과 사이 일관성은 도구가 보고한 L_어댑터 없이도 효과 > 0 이면 loss_init ≠ L_어댑터
    assert m["loss_init"] > 0


@pytest.mark.slow
@needs_assets
def test_g13_e_scale_missing_fails_on_the_same_high_effect_fixture(g13runs):
    """ⓔ — 같은 픽스처에서 배율 빠뜨림은 실패(비율 항이 놓치지 않음). 실패 문구에 d·효과·허용 · 어느 항이 정했는지 · 안내가 있고 산출은 없다."""
    ok, bad = g13runs["ok"], g13runs["no_scale"]
    assert ok["rc"] == 0 and bad["rc"] == 1, (ok["rc"], bad["rc"], bad["stderr"])
    st = bad["status"]
    assert st["error_type"] == "postcheck_failed", st
    msg = st["message"]
    assert "merge-rt-2" in msg and "(가)" in msg and "후보 보류" in msg, msg[:900]
    assert "어댑터 효과" in msg and "허용" in msg and "alpha ÷ r" in msg, msg[:900]
    assert any(w in msg for w in ("ratio 항", "floor 항", "cap 항", "상한 항")), msg[:900]
    assert not list((bad["out"] / "sft").glob("g-final/[0-9a-f]*"))


@pytest.mark.slow
@needs_assets
def test_g13_zero_effect_adapter_uses_floor(g13runs):
    r = g13runs["zero"]
    assert r["rc"] == 0, r["stderr"]
    m = _mrt(r)
    assert m["adapter_effect"] == pytest.approx(0.0, abs=1e-6)  # 없음(None)이 아니라 0 에 가까운 값(학습률 1e-9 라 B 가 0 은 아님 — 실측 2e-8)
    assert m["loss_judged_by"] == "floor" and m["loss_tol"] == pytest.approx(2e-3)
    assert m["loss_rel"] <= 2e-3


@pytest.mark.slow
@needs_assets
def test_g13_preflight_c6_c8_report_cells_and_same_formula(g13runs):
    r = g13runs["pf"]
    assert r["rc"] == 0, r["stderr"]
    pf = _first(r["out"], "g-pf")
    rep = json.loads((pf / "report.json").read_text(encoding="utf-8"))
    assert rep["checks"]["⑥"] == "pass" and rep["checks"]["⑧"] == "pass", rep["checks"]
    det = json.loads((pf / "measures.json").read_text(encoding="utf-8"))["sft.preflight"]["detail"]
    mrt = det["⑥"]["merge_roundtrip"]
    for k in ("loss_init", "adapter_effect", "loss_tol", "loss_judged_by"):
        assert k in mrt and mrt[k] is not None, (k, mrt)
    assert mrt["other_stop"] == {"pre": 0, "post": 0}
    c8 = det["⑧"]
    for k in ("loss_init", "adapter_effect", "tolerance", "judged_by"):
        assert k in c8 and c8[k] is not None, (k, c8)
    for e, tol, by in (
        (mrt["adapter_effect"], mrt["loss_tol"], mrt["loss_judged_by"]),
        (c8["adapter_effect"], c8["tolerance"], c8["judged_by"]),
    ):
        want = oracle(1.0, 1.0, 1.0 + e)  # 효과 e 만 쓰는 식
        assert tol == pytest.approx(want["tau"], rel=1e-6) and by == want["by"], (e, tol, by)
    # ⑧ 판정은 보고된 재료로 다시 셌을 때도 같음
    la, lm, li = c8["loss_adapter"], c8["loss_merged"], c8["loss_init"]
    assert oracle(la, lm, li)["ok"] is True


@pytest.mark.slow
@needs_assets
def test_g13_preflight_c8_scale_missing_still_fails(g13runs):
    """기존 ⑧ 음성 대조(lora_break:no_scale) — 새 허용식에서도 점검이 멈춘다."""
    r = g13runs["pf_no_scale"]
    assert r["rc"] == 2, (r["rc"], r["stderr"])
    items = [f["item"] for f in r["status"]["failures"]]
    assert "preflight.⑧" in items, items
    assert not list((r["out"] / "sft").glob("g-pf/[0-9a-f]*"))
