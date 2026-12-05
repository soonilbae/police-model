# SPDX-License-Identifier: Apache-2.0
"""C-fp — 점검 ⑤ 상태 지문 대조 state-fp-1 자기 시험(구현자 최소 — 계약·음성 대조 정본은 시험자 몫, sft.md §42.36·§42.37 · cpt.md §15.54).

CPU 묶음(train-hf, slow): 한 장(바이트 체제) 정상 → 통과·산출 logs/state_fp/ · 음성 대조 fp_break(optim·data·rng·weights·groups) → ⑤ 의 state_fp 실패(항목 이름) ·
두 순위(gloo · FSDP2) 정상 → 통과(sft 는 이후 걸음도 판정 — later_judged) · fp_break:optim → 순위 1 만 실패.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import sft_fx as FX  # noqa: E402
import test_sft_s2 as S2  # noqa: E402
from test_sft_s2 import inst_probe, world  # noqa: E402, F401 — 모듈 범위 픽스처 재사용

needs_assets = S2.needs_assets


def _one(world, tag: str, env: dict | None = None):  # noqa: F811
    out = world["base"] / f"cfp-{tag}" / "out"
    recs, init, cs = S2._base_inputs(world, out, n=24)
    run = world["base"] / f"cfp-{tag}" / "run"
    r = FX.run_cli(
        out, run, S2._pf_bundle(out, recs, init, cs, epochs=1), cmd="preflight", env=env or {}
    )
    return out, run, r


@pytest.mark.slow
@needs_assets
def test_one_rank_pass_and_files(world):  # noqa: F811
    out, _run, r = _one(world, "ok")
    assert r.returncode == 0, r.stderr[-4000:]
    rep = S2._report(out)
    d5 = json.loads((rep / "report.json").read_text())["measures"]["sft.preflight"]["detail"]["⑤"]
    assert d5["problems"] == [] and d5["regime"]["name"] == "bytes" and d5["state_fp"]["ok"]
    assert d5["first_step_uninterrupted"] is True and d5["judged_by"] is None
    k = d5["resume_step"]
    assert d5["state_fp"]["file"] == "state_fp.json" and d5["state_fp"]["ok"]
    fp = json.loads((rep / "state_fp.json").read_text())
    assert fp["rule"] == "state-fp-1" and fp["world"] == 1 and set(fp["saved"]) == {"rank0"}
    assert fp["reference_first_step"]["saved_by"] == "uninterrupted"
    for side in ("saved", "restored"):
        doc = fp[side]["rank0"]
        assert doc["fp"] == "state-fp-1" and doc["n_tensors"]["optim"] > 0
        assert doc["data_next"]["step"] == k + 1 and doc["data_next"]["keys"]
    assert fp["saved"]["rank0"]["categories"] == fp["restored"]["rank0"]["categories"]
    assert not (rep / "logs" / "state_fp").exists()
    assert S2.PF.shape_problems(rep) == []
    bad = rep.parent.parent / "zz-bad-copy"
    import shutil  # noqa: PLC0415

    shutil.copytree(rep, bad)
    (bad / "state_fp.json").unlink()
    assert any("state_fp.json 이 없음" in x for x in S2.PF.shape_problems(bad))


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize(
    "what,cat",
    [
        ("optim", "optim"),
        ("data", "data_next"),
        ("rng", "rng"),
        ("weights", "weights"),
        ("groups", "optim_groups"),
    ],
)
def test_one_rank_negative(world, what, cat):  # noqa: F811
    _out, run, r = _one(world, f"neg-{what}", env={"PMODEL_SFT_BREAK": f"fp_break:{what}"})
    st = FX.status(run)
    assert r.returncode == 2 and st["error_type"] == "preflight_check_failed", st
    msgs = [f["message"] for f in st["failures"] if f["item"] == "preflight.⑤"]
    assert msgs and "state_fp" in msgs[0] and f"순위 0 항목 {cat} 다름" in msgs[0], msgs


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize("knob", [None, "fp_break:optim"])
def test_two_rank(world, inst_probe, knob):  # noqa: F811
    out, recs, init = inst_probe["out"], inst_probe["recs"], inst_probe["init"]
    tag = "ok" if knob is None else "optim"
    pr = FX.make_probe(out, init, inst_probe["refs"], inst_probe["lines"], name=f"probe-cfp-{tag}")
    b = S2._pf_bundle(out, recs, init, None, epochs=1, num_gpus=2, probe=FX.ref(out, pr))
    b["outputs"] = {"report": f"fx-cfp-2r-{tag}"}
    run = world["base"] / "pfc" / f"run-cfp-2r-{tag}"
    env = {"PMODEL_SFT_TEST_GPUS": "2", **({"PMODEL_SFT_BREAK": knob} if knob else {})}
    r = FX.run_cli(out, run, b, cmd="preflight", env=env)
    if knob is None:
        assert r.returncode == 0, r.stderr[-4000:]
        rep = next((out / "sft" / f"fx-cfp-2r-{tag}").glob("[0-9a-f]*"))
        d5 = json.loads((rep / "measures.json").read_text())["sft.preflight"]["detail"]["⑤"]
        assert d5["regime"]["name"] == "later_judged" and d5["later_steps_judged"] is True
        fp = json.loads((rep / "state_fp.json").read_text())
        assert d5["state_fp"]["ok"] and set(fp["saved"]) == set(fp["restored"]) == {
            "rank0",
            "rank1",
        }
        return
    st = FX.status(run)
    assert r.returncode == 2 and st["error_type"] == "preflight_check_failed", st
    msg = next(f["message"] for f in st["failures"] if f["item"] == "preflight.⑤")
    assert "순위 1 항목 optim 다름" in msg and "순위 0 항목" not in msg, msg
