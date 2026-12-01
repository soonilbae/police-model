# SPDX-License-Identifier: Apache-2.0
"""점검 ④ fp32 재셈 계약 시험(docs/tools/sft.md §42.7 〔2026-12-01〕 · §42.23 ① — D2-0871) — 시험자가 계약 문안만 보고 씀.

계약: 먼저 학습 계산 자료형(bf16)으로 잰다 → 그 값이 문턱(상대 2e-3 — 그대로)을 넘으면 init 을 fp32 로 다시 올려 **같은 묶음**을 재고 그 값으로 판정한다.
  보고 칸: judged_on(어느 자료형으로 판정했나) · bf16(처음 잰 값 — fp32 재셈일 때만). 누설 사본은 fp32 에서도 문턱을 넘어 실패한다.
시험(점검 명령 전 경로 · CPU 작은 무작위 Qwen3 · train-hf 하위 프로세스 · slow):
  plain        진짜 계산 — 재셈 없음(judged_on 에 fp32 없음 · bf16 칸 없음) 통과
  noise        학습 계산 자료형 값을 0.0084(12B bf16 실측 꼴)로 흔듦 → fp32 재셈 · 판정은 fp32 값(통과) · bf16 칸에 처음 값 보고
  noise_below  0.0019 (< 2e-3) → 재셈 없음(문턱 그대로 — 넘을 때만 다시 잼)
  leak         위치 번호를 안 다시 세는 누설 사본 → bf16·fp32 모두 문턱 초과 → 점검 실패(fp32 재셈 문구) · 산출 없음
주의(시험자 실측): CPU 에서는 진짜 bf16 값이 2e-5 수준이라 문턱을 못 넘는다 — 그래서 구동기(g_pack_driver.py)가 첫 번째 재기만 흔들고 두 번째(fp32)는 진짜 계산이다.
계약 문안과 구현의 문자열 차이(보고): 계약은 judged_on 을 `bf16`|`fp32` 로 적었으나 구현은 「학습 계산 자료형(bf16)」·「fp32(init 다시 올림)」 — 이 시험은 부분 문자열(bf16·fp32)로 본다.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import sft_fx as FX  # noqa: E402

needs_assets = pytest.mark.skipif(
    not FX.have_assets(), reason="train-hf 인터프리터 또는 HF 캐시의 Qwen3 토크나이저 없음"
)
THRESHOLD = 2e-3
SHARP = 30.0  # 머리(lm_head) 배율
SHARP_O = 20.0  # 주의 o_proj 배율
DRIVER = HERE / "g_pack_driver.py"


def _run(out: Path, run_dir: Path, bundle: dict, *, mode: str, timeout: int = 1800):
    run_dir.mkdir(parents=True, exist_ok=True)
    pfile = run_dir.parent / f"{run_dir.name}.params.json"
    pfile.write_text(json.dumps(bundle, ensure_ascii=False), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
    env.update(
        {
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_HUB_DISABLE_PROGRESS_BARS": "1",
            "CUDA_VISIBLE_DEVICES": "",
            "OMP_NUM_THREADS": "2",
            "TOKENIZERS_PARALLELISM": "false",
            "G_PACK_MODE": mode,
        }
    )
    argv = [
        str(FX.TRAIN_PY),
        "-I",
        str(DRIVER),
        "preflight",
        "--params",
        str(pfile),
        "--out",
        str(out),
        "--run-dir",
        str(run_dir),
    ]
    return subprocess.run(
        argv,
        cwd=str(out.parent),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _go(base: Path, mode: str) -> dict[str, Any]:
    out = base / mode / "out"
    out.mkdir(parents=True)
    recs = FX.make_records(out, FX.default_records(24))
    init = FX.make_ckpt(
        out,
        name="base-init",
        model_src=base / "m0",
        tok_src=FX.BASE_SNAP,
        declaration=FX.BASE_DECL,
        params_n=2_500_000,
    )
    cs = FX.make_ckpt(
        out,
        name="inst-src",
        model_src=base / "m0",
        tok_src=FX.INSTRUCT_SNAP,
        declaration=FX.INSTRUCT_DECL,
        gen_config_src=FX.INSTRUCT_SNAP / "generation_config.json",
        params_n=2_500_000,
    )
    run = out.parent / "run"
    b = FX.bundle(
        out, recs, init, cs, names={"report": "pk-pf"}, gpu_peak_tflops=100.0, epochs=1
    )
    r = _run(out, run, b, mode=mode)
    res: dict[str, Any] = {"out": out, "rc": r.returncode, "stderr": r.stderr[-3000:]}
    if (run / "status.json").is_file():
        res["status"] = FX.status(run)
    pf = sorted((out / "sft" / "pk-pf").glob("[0-9a-f]*"))
    if pf:
        res["report"] = json.loads((pf[0] / "report.json").read_text(encoding="utf-8"))
        res["detail"] = json.loads((pf[0] / "measures.json").read_text(encoding="utf-8"))[
            "sft.preflight"
        ]["detail"]
    return res


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    if not FX.have_assets():
        pytest.skip("train-hf 또는 Qwen3 캐시 없음")
    base = tmp_path_factory.mktemp("sft_pack")
    # 로그잇이 뾰족한 작은 모형 — 기본 작은 모형은 누설이 손실에 거의 안 보임(g_pack_model.py 머리말)
    r = subprocess.run(
        [str(FX.TRAIN_PY), "-I", str(HERE / "g_pack_model.py"), str(base / "m0"), "0", str(SHARP), str(SHARP_O)],
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-3000:]
    modes = ("plain", "noise", "noise_below", "leak")
    with ThreadPoolExecutor(len(modes)) as ex:
        futs = {m: ex.submit(_go, base, m) for m in modes}
        return {m: f.result() for m, f in futs.items()}


@pytest.mark.slow
@needs_assets
def test_c4_plain_measured_in_bf16_no_recount(runs):
    r = runs["plain"]
    assert r["rc"] == 0, (r.get("status"), r["stderr"])
    pack = r["detail"]["④"]["pack"]
    assert "bf16" in pack["judged_on"] and "fp32" not in pack["judged_on"], pack
    assert "bf16" not in pack  # 재셈이 없으면 처음 값 칸도 없음(없음 ≠ 0)
    assert pack["ok"] is True and pack["rel"] <= THRESHOLD and pack["tolerance"] == THRESHOLD
    assert r["report"]["checks"]["④"] == "pass"


@pytest.mark.slow
@needs_assets
def test_c4_bf16_over_threshold_recounts_in_fp32_and_reports_both(runs):
    r = runs["noise"]
    assert r["rc"] == 0, (r.get("status"), r["stderr"])
    pack = r["detail"]["④"]["pack"]
    assert "fp32" in pack["judged_on"], pack  # 판정 자료형 = fp32
    assert pack["rel"] <= 1e-5 and pack["ok"] is True  # fp32 값(진짜 계산 — 계산 동일성)
    assert pack["tolerance"] == THRESHOLD  # 문턱은 그대로(넓히지 않음)
    first = pack["bf16"]  # 처음 잰 값(보고)
    assert first["rel"] == pytest.approx(0.0084) and first["rel"] > THRESHOLD
    assert set(first) >= {"packed", "separate", "rel"}
    assert pack["packed"] != first["packed"]  # 판정에 쓴 묶음 값은 fp32 에서 다시 잰 것
    assert r["report"]["checks"]["④"] == "pass"


@pytest.mark.slow
@needs_assets
def test_c4_below_threshold_does_not_recount(runs):
    """경계 음성 대조 — 0.0019 는 문턱 아래라 다시 재지 않는다(넘을 때만)."""
    r = runs["noise_below"]
    assert r["rc"] == 0, (r.get("status"), r["stderr"])
    pack = r["detail"]["④"]["pack"]
    assert "fp32" not in pack["judged_on"] and "bf16" not in pack
    assert pack["rel"] == pytest.approx(0.0019) and pack["ok"] is True


@pytest.mark.slow
@needs_assets
def test_c4_leak_copy_still_fails_in_fp32(runs):
    r = runs["leak"]
    assert r["rc"] != 0, "누설 사본이 점검 ④ 를 통과함"
    assert "report" not in r  # 점검 산출 없음
    msg = (r.get("status") or {}).get("message", "") + r["stderr"]
    assert "fp32" in msg, msg[-1200:]  # 재셈 끝에 fp32 값으로 실패했다는 표시
    assert "이어 붙인" in msg or "패킹" in msg or "묶음" in msg, msg[-1200:]
    # 실패 값이 문턱 위 — 문구의 상대 값을 읽어 확인(「상대 0.xxx > 0.002」 꼴)
    import re  # noqa: PLC0415

    m = re.search(r"상대 ([0-9.eE+-]+) >", msg)
    if m:  # 문구 꼴을 알 때만 — 값이 문턱 위여야 함
        assert float(m.group(1)) > THRESHOLD, msg[-1200:]
