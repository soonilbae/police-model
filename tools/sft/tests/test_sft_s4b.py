# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: F811 — 모듈 fixture(world·seg1)를 test_sft_s4 에서 가져와 인자 이름으로 씀
"""sft 구현 회차 S4b + 공용 엔진 tr-5 자기 시험(docs/tools/sft.md §30 〔판 4〕 · §19 S4b·tr-5 줄) — 구현자의 최소 시험. 계약·골든·음성 대조 확장은 test-engineer 몫.

A 빠른 묶음(workspace 환경 — torch 없음): 공용 forget.over(하락 2.0 정확히 = 통과 · cpt 꼴 forgetting_alarmed 도) · MFU 표시(문턱 없음·못 잼·낮음) ·
  mfu_report_below 는 정체·대조 열쇠 밖 · 경보 평균 벤치 고르기 · 걸음 시간 기록 자리(완료 표지 밖 · 정리) · sft.lora 여덟 칸.
C CPU 종단(train-hf 하위 프로세스, GPU 없음 — slow): preflight MFU 표시(logs·화면만 — report.json 에 문턱 없음, 문턱만 바꾸면 같은 산출 재사용) ·
  다른 명령의 mfu_report_below → param_invalid · 기반 출발 probe → input_invalid(train·preflight) · 경보 평균 벤치 없는 probe → input_invalid ·
  짝지을 문항 없음 → edges.alarm_same 의 alarm_mismatch · 조각 상태 산출(train_state) 두 번 바이트 같음 + progress.json 에 걸음 시간 없음.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import sft_fx as FX  # noqa: E402
from pmodel_sft import checks, preflight  # noqa: E402
from pmodel_sft import probe as PR  # noqa: E402
from pmodel_sft import segment as SG  # noqa: E402
from pmodel_sft._vendor.pmodel_train import forget as FG  # noqa: E402
from pmodel_sft._vendor.pmodel_train import state as ST  # noqa: E402
from pmodel_sft.params import Lora, SftParams  # noqa: E402
from test_sft_s4 import (  # noqa: E402, F401 — 모듈 fixture 재사용(world·seg1)
    POINTS,
    _art,
    _b,
    _evals,
    _pre,
    _quad,
    _run,
    _scene,
    _seg_names,
    _sha_tree,
    needs_assets,
    seg1,
    world,
)

# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────


def test_over_shared_and_boundary():
    """tr-5 ③: 문턱 비교는 공용 forget.over — sft segment 의 이름은 같은 함수. 0.50 − 0.48 = 0.020000000000000018 → 2.0%p 정확히 = 통과."""
    assert SG.over is FG.over and SG.OVER_EPS_PP == FG.OVER_EPS_PP == 1e-9
    d = (0.50 - 0.48) * 100
    assert d > 2.0  # 여유 없는 > 라면 경보로 읽힘(음성 대조 — 이 경계가 시험의 까닭)
    assert not FG.over(d, 2.0)
    assert FG.over(2.0 + 1e-6, 2.0) and not FG.over(None, 2.0)
    # cpt 꼴 판정 함수(공용 — cpt 는 C6 에서 씀)도 같은 경계
    alarm = {"after_tokens": 0, "drop_pp": 2.0, "ci_excludes_zero": False}
    assert not FG.forgetting_alarmed({"drop_pp": d, "tokens": 10, "ci": [0.1, 3.0]}, alarm)
    assert FG.forgetting_alarmed({"drop_pp": 2.01, "tokens": 10, "ci": [0.1, 3.0]}, alarm)


def test_mfu_flags():
    assert preflight.mfu_flags(0.1, None)["flags"] == []  # 문턱 없음 = 표시 없음
    assert preflight.mfu_flags(None, 0.3)["flags"] == []  # 못 잰 MFU 는 ⑦ 의 보고가 따로
    assert preflight.mfu_flags(0.3, 0.3)["flags"] == []  # 낮을 때만
    f = preflight.mfu_flags(0.1, 0.3)
    assert len(f["flags"]) == 1 and "원인 확인 필요" in f["flags"][0]["message"]
    assert f["mfu_report_below"] == 0.3


def _params(**over):
    cid = "merkle:sha256:" + "a" * 64
    base = {
        "records": {"ref": "art://mix/x@1", "content_id": cid, "path": "<output>/mix/x/aaaa"},
        "init": {
            "ref": "art://ckpt/y@1",
            "content_id": "merkle:sha256:" + "b" * 64,
            "path": "<output>/ckpt/y/bbbb",
        },
        "lr": 2e-5,
        "epochs": 2,
        "records_per_step": 4,
        "schedule": {"warmup_share": 0.1, "decay": "linear", "floor_share": 0.0},
        "seq_len": 256,
        "seed": 0,
        "gpu_memory_gb": 80,
        "gpu_peak_tflops": 100.0,
    }
    base.update(over)
    return SftParams.model_validate(base)


def test_mfu_threshold_outside_identity():
    """mfu_report_below 는 cache_ignore — 정체(params_for_identity)·대조 열쇠(params_digest·pilot_digest)가 문턱만 바꿔도 같음."""
    a, b = _params(), _params(mfu_report_below=0.35)
    assert "mfu_report_below" in checks.CACHE_IGNORE
    assert checks.params_for_identity(a) == checks.params_for_identity(b)
    assert checks.params_digest(a) == checks.params_digest(b)
    assert checks.pilot_digest(a) == checks.pilot_digest(b)
    with pytest.raises(ValueError):
        _params(mfu_report_below=1.5)


def test_alarm_avg_benches():
    doc = {
        "benches": [
            {"name": "w1", "part": "forgetting_watch", "in_alarm_avg": False},
            {"name": "d1", "part": "domain_watch", "in_alarm_avg": True},
        ]
    }
    assert PR.alarm_avg_benches(doc) == []  # 개발 기출만 평균 표시 → 경보 평균 벤치 없음
    doc["benches"].append({"name": "w2", "part": "forgetting_watch", "in_alarm_avg": True})
    assert PR.alarm_avg_benches(doc) == ["w2"]


def test_step_seconds_outside_progress(tmp_path):
    """tr-5 ①: 걸음 시간은 완료 표지 밖 logs/step_seconds/ — 읽기·정리(지운 상태의 기록도 지움)."""
    root = tmp_path / "state"
    for s in (1, 2, 3):
        d = root / ST.STEP_DIR.format(s)
        d.mkdir(parents=True)
        ST.write_progress(d, {"step": s, "sig": "x", "world": 1, "trace": []})
        ST.write_step_seconds(root, s, [0.5] * s)
    assert ST.step_seconds_dir(root) == tmp_path / "logs" / "step_seconds"
    assert ST.read_step_seconds(root, 2) == [0.5, 0.5]
    assert ST.read_step_seconds(root, 9) == []  # 없음 → 빈 목록(학습과 무관)
    ST.prune(root, 2)
    assert [s for s, _ in ST.complete_states(root)] == [2, 3]
    assert sorted(f.name for f in ST.step_seconds_dir(root).iterdir()) == [
        "step-000000002.json",
        "step-000000003.json",
    ]
    assert all("step_seconds" not in ST.read_progress(p) for _, p in ST.complete_states(root))


def test_lora_measure_eight_fields():
    p = _params(
        training_method="lora", lora={"r": 4, "alpha": 8.0, "targets": "qv", "dropout": 0.0}
    )
    plan = SimpleNamespace(
        lora_params=96, lora_shapes={"a": (4, 4), "b": (4, 8)}, init_meta={"params": 1000}
    )
    m = checks.lora_measure(plan, p)
    assert list(m) == [
        "r",
        "alpha",
        "targets",
        "dropout",
        "scale",
        "target_layers",
        "trainable_params",
        "trainable_share",
    ]
    assert m["scale"] == 2.0 and m["target_layers"] == 2 and m["trainable_share"] == 0.096
    assert isinstance(p.lora, Lora)


# ───────────────────────────── C. CPU 종단 ─────────────────────────────


@pytest.mark.slow
@needs_assets
def test_preflight_mfu_flag_logs_only(world):
    """문턱 1.0(늘 낮음) → logs/preflight_flags.json·화면 한 줄 · report.json·measures 에 문턱·표시 없음. 문턱만 0.0 으로 바꾸면 같은 산출 재사용(열쇠 밖)·화면 표시 없음."""
    out, ins = _scene(world, "mfu")
    b = FX.bundle(
        out,
        ins["recs"],
        ins["init"],
        None,
        names={"report": "pf"},
        probe=FX.ref(out, ins["probe"]),
        epochs=1,
        gpu_peak_tflops=100.0,
        mfu_report_below=1.0,
    )
    r = FX.run_cli(out, out.parent / "run-pf1", b, cmd="preflight")
    assert r.returncode == 0, r.stderr[-4000:]
    assert "원인 확인 필요" in r.stdout, r.stdout[-2000:]
    pf = _art(out, "pf")
    flags = json.loads((pf / "logs" / "preflight_flags.json").read_text())
    assert flags["mfu_report_below"] == 1.0 and flags["flags"][0]["kind"] == "mfu_low"
    rep = (pf / "report.json").read_text()
    assert "mfu_low" not in rep and "mfu_report_below" not in rep
    assert "mfu_report_below" not in (pf / "measures.json").read_text()
    ctx = json.loads((pf / "logs" / "run_context.json").read_text())
    assert ctx["params_ignored"].get("mfu_report_below") == 1.0, ctx.get("params_ignored")
    b2 = json.loads(json.dumps(b))
    b2["params"]["mfu_report_below"] = 0.0
    r2 = FX.run_cli(out, out.parent / "run-pf2", b2, cmd="preflight")
    assert r2.returncode == 0, r2.stderr[-4000:]
    assert "원인 확인 필요" not in r2.stdout
    st = json.loads((out.parent / "run-pf2" / "status.json").read_text())
    assert st["cached"] == {"report": True} and _art(out, "pf") == pf
    # 학습 명령은 문턱을 받지 않음
    b3 = _b(out, ins, _seg_names(1), mfu_report_below=0.3)
    r3, doc = _pre(out, "mfu-train", b3)
    assert r3.returncode == 2 and doc["failures"][0]["item"] == "params.command_fit", doc


@pytest.mark.slow
@needs_assets
def test_probe_input_rejections(world, monkeypatch):
    """기반 출발이 probe 를 받으면 input_invalid(train·preflight — probe 대조는 하지 않음) · 경보 평균 벤치 없는 probe → edges.probe_same input_invalid."""
    out, ins = _scene(world, "probe-rej")
    m0 = world["base"] / "m0"
    binit = FX.make_ckpt(
        out,
        name="base-init",
        model_src=m0,
        tok_src=FX.BASE_SNAP,
        declaration=FX.BASE_DECL,
        params_n=2_500_000,
    )
    cs = FX.make_ckpt(
        out,
        name="inst-src",
        model_src=m0,
        tok_src=FX.INSTRUCT_SNAP,
        declaration=FX.INSTRUCT_DECL,
        gen_config_src=FX.INSTRUCT_SNAP / "generation_config.json",
        params_n=2_500_000,
    )
    pref = FX.ref(out, ins["probe"])
    for cmd, extra, names in (
        ("train", {}, {"final": "bx", "trace": "bx-tr"}),
        ("preflight", {"gpu_peak_tflops": 100.0, "epochs": 1}, {"report": "bpf"}),
    ):
        b = FX.bundle(out, ins["recs"], binit, cs, names=names, probe=pref, **extra)
        r, doc = _pre(out, f"base-probe-{cmd}", b, cmd=cmd)
        assert r.returncode == 2 and doc is not None, r.stderr[-2000:]
        items = [(f["item"], f["error"]) for f in doc["failures"]]
        assert ("inputs.probe_for_instruct_start", "input_invalid") in items, items
        assert not any(i == "edges.probe_same" for i, _ in items), items
    # 경보 평균에 드는 일반 능력 벤치가 없는 probe(일반 능력 벤치를 모두 평균 밖으로)
    monkeypatch.setattr(
        FX,
        "PROBE_BENCHES",
        tuple(
            (n, p, False if p == "forgetting_watch" else a, *rest)
            for n, p, a, *rest in FX.PROBE_BENCHES
        ),
    )
    lines = FX.probe_lines()
    refs = [[0.0] * len(ln["option_ids"]) for ln in lines]
    bad = FX.make_probe(out, ins["init"], refs, lines, name="probe-noavg")
    b = FX.bundle(
        out,
        ins["recs"],
        ins["init"],
        None,
        names={"report": "npf"},
        probe=FX.ref(out, bad),
        gpu_peak_tflops=100.0,
        epochs=1,
    )
    r, doc = _pre(out, "noavg", b, cmd="preflight")
    assert r.returncode == 2 and doc is not None, r.stderr[-2000:]
    f = [x for x in doc["failures"] if x["item"] == "edges.probe_same"]
    assert f and f[0]["error"] == "input_invalid" and "경보 평균" in f[0]["message"], doc


@pytest.mark.slow
@needs_assets
def test_no_pairable_items_is_alarm_same(world, seg1):
    """두 결과에 같은 item_id 가 없음 → edges.alarm_same 의 alarm_mismatch(계약 문구)."""
    out, ins, p1, s1 = seg1
    pm = json.loads((p1 / "manifest.json").read_text())["content_id"]
    im = json.loads((ins["init"] / "manifest.json").read_text())["content_id"]
    res = [
        FX.ref(
            out,
            FX.make_results(
                out,
                name="np-res",
                model_cid=pm,
                suite="bench-a",
                rewards=FX.rewards(10, right=5, prefix="p"),
            ),
        )
    ]
    ref = [
        FX.ref(
            out,
            FX.make_results(
                out,
                name="np-ref",
                model_cid=im,
                suite="bench-a",
                rewards=FX.rewards(10, right=5, prefix="r"),
            ),
        )
    ]
    r, doc = _pre(out, "nopair", _b(out, ins, _seg_names(2), **_quad(out, p1, s1, res, ref)))
    assert r.returncode == 2 and doc is not None, r.stderr[-2000:]
    f = [x for x in doc["failures"] if x["error"] == "alarm_mismatch"]
    assert f and f[0]["item"] == "edges.alarm_same", doc
    assert "같은 문항(item_id)이 하나도 없어" in f[0]["message"]


@pytest.mark.slow
@needs_assets
def test_train_state_bytes_repeat(world, seg1):
    """tr-5 ①②: 같은 조각을 다른 프로세스로 다시 돌린 train_state 의 state/ 바이트가 같고(걸음 시간·파이썬 난수가 끼지 않음), progress.json 에 걸음 시간 칸이 없음."""
    _o, _i, _p1, s1 = seg1
    out, ins = _scene(world, "repeat")
    r = _run(out, "rep", _b(out, ins, _seg_names(1), resume_every_steps=1), cmd="train-part")
    assert r.returncode == 0, r.stderr[-4000:]
    s1b = _art(out, "s1")
    assert _sha_tree(s1b / "state") == _sha_tree(s1 / "state")
    prog = json.loads((s1b / "state" / "progress.json").read_text())
    assert "step_seconds" not in prog and prog["step"] == round(POINTS[0] * 20)
    assert not list((s1b / "state").glob("*step_seconds*"))
    shutil.rmtree(out.parent, ignore_errors=True)
