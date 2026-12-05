# SPDX-License-Identifier: Apache-2.0
"""D2-0975 — 점검 ④ 재개 대조를 두 겹으로(cpt.md §15.40 ③ · sft.md §42.24 와 같은 판정) 자기 시험(구현자 최소 — 계약·음성 대조 정본은 시험자 몫).

빠른 묶음(합성 trace — `_resume_check` 직접): sft G-16 꼴 ⓐ 첫 걸음만 1e-3 → first_step · ⓑ 이후 걸음만 2e-3(옛 한 문턱이면 실패) → 통과 ·
ⓒ 이후 걸음 2e-2 → later_steps · ⓓ 토큰 수 다름 → tokens · ⓕ tokens 칸 없음 → 통과 아님 · 바이트 대조(한 장 bitwise) 그대로 ·
기록 대조(D2-0975 전체 파라미터 · LoRA 승인 점검 둘) · 같은 상태 두 재개의 잡음 기준 · 실패 진단 파일.
CPU 묶음(train-hf, slow): ⓔ 순위 둘(gloo) tolerance 점검 + 옵티마이저 상태 안 불러옴 → ④ 실패 · 부분 산출 logs/ 에 세 run 의 trace.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))
sys.path.insert(0, str(HERE.parent / "src"))

from pmodel_cpt import preflight as PF  # noqa: E402, N812

#: 〔C-fp — cpt.md §15.54〕 손실 겹만 보는 합성 대조에 넘기는 「저장·되살린 지문 같음」(지문 겹 자체는 test_cpt_cfp.py)
_FP_DOC = {
    "fp": "state-fp-1",
    "rank": 0,
    "world": 1,
    "step": 0,
    "categories": dict.fromkeys(("weights", "optim", "optim_groups", "rng", "data", "data_next"), "h"),
    "n_tensors": {"weights": 1, "optim": 3},
}
FP_SAME = {"saved": {"0": _FP_DOC}, "restored": {"0": _FP_DOC}, "problems": []}

K, N = 3, 6
TOK = 524288  # 걸음당 토큰(64 × 8192)


def _tr(losses: dict[int, float], *, tokens: bool = True, lr_scale: float = 1.0) -> list[dict]:
    rows = []
    for s, loss in sorted(losses.items()):
        r = {"step": s, "loss": loss, "grad_norm": 10.0 + s, "lr": 2.5e-6 * s * lr_scale}
        if tokens:
            r["tokens"] = s * TOK
        rows.append(r)
    return rows


BASE = {1: 1.3191, 2: 1.2412, 3: 1.3280, 4: 1.4745, 5: 1.3500, 6: 1.2865}


def _resumed(**over: float) -> dict[int, float]:
    return {s: BASE[s] * (1 + over.get(f"s{s}", 0.0)) for s in range(K + 1, N + 1)}


def _check(b: dict[int, float], **kw) -> dict:
    return PF._resume_check(_tr(BASE), _tr(b, **kw), K, N, exact=False, state_fp=FP_SAME)


def test_two_layer_pass_same():
    c = _check(_resumed())
    assert c["problems"] == [] and c["judged_by"] is None
    assert c["first_step_rel"] == 0.0 and c["mode"] == "tolerance"
    assert c["tolerance"] == {"first_step": 1e-4, "later_steps": 1e-2, "lr": 1e-6}
    assert set(c["per_step"]) == {"4", "5", "6"}
    assert all(v["tokens_same"] is True and v["lr_rel"] == 0.0 for v in c["per_step"].values())


def test_a_first_step_off_fails():
    c = _check(_resumed(s4=1e-3))
    assert c["judged_by"] == ["first_step"] and c["problems"]
    assert "되살린 가중치" in c["problems"][0]


def test_b_later_2e3_passes_old_rule_would_fail():
    c = _check(_resumed(s5=2e-3, s6=-2e-3))
    assert c["problems"] == [] and c["judged_by"] is None
    assert c["max_rel_diff"] > 2e-3 * 0.99  # 옛 한 문턱(bf16 2e-3)이면 실패하던 꼴


def test_c_later_2e2_fails():
    c = _check(_resumed(s6=2e-2))
    assert c["judged_by"] == ["later_steps"]
    assert "최적화기 상태 복원 확인" in c["problems"][0]


def test_d_tokens_differ_fails():
    a = _tr(BASE)
    b = _tr(_resumed())
    b[1]["tokens"] += 1
    c = PF._resume_check(a, b, K, N, exact=False, state_fp=FP_SAME)
    assert c["judged_by"] == ["tokens"]


def test_lr_differ_fails():
    c = _check(_resumed(), lr_scale=1 + 1e-5)
    assert c["judged_by"] == ["lr"]


def test_f_tokens_missing_not_pass():
    c = _check(_resumed(), tokens=False)
    assert c["judged_by"] == ["tokens"] and c["problems"]


def test_missing_trace_row_not_pass():
    b = _resumed()
    del b[5]
    c = _check(b)
    assert "tokens" in c["judged_by"] and any(
        "걸음 5 의 trace 줄이 없음" in x for x in c["problems"]
    )


def test_exact_mode_unchanged():
    """〔C-fp〕 바이트 대조(한 장 bitwise)는 비교 걸음 전부 바이트 같음 그대로 — detail 에 두 run 원값(16진)이 더 실림."""
    a = _tr(BASE)
    c = PF._resume_check(a, _tr(_resumed()), K, N, exact=True, state_fp=FP_SAME)
    assert c["mode"] == "bytes" and c["regime"]["name"] == "bytes"
    assert c["judged_by"] is None and c["problems"] == [] and c["later_steps_judged"] is True
    assert c["steps_compared"] == [4, 5, 6] and all(v["bytes_same"] for v in c["per_step"].values())
    c2 = PF._resume_check(a, _tr(_resumed(s6=1e-12)), K, N, exact=True, state_fp=FP_SAME)
    assert c2["judged_by"] == ["bytes"] and "바이트 같아야" in c2["problems"][0]


def test_record_d2_0975_full_param():
    """㉡ output/_runs/cpt_preflight_relevance_gemma/base/attempt_001/stdout.log — 걸음 6 1.2865 대 재개 1.2942(옛 판정 0.596% 실패).
    1 회의 걸음 4·5 는 기록에 없음 → 걸음 4 는 재개 값과 같다고 둔 꼴(복원이 정확할 때)이 새 판정에서 통과함을 봄."""
    a = _tr({4: 1.4745, 5: 1.35, 6: 1.2865})
    b = _tr({4: 1.4745, 5: 1.35, 6: 1.2942})
    c = PF._resume_check(a, b, K, N, exact=False, state_fp=FP_SAME)
    assert c["problems"] == [] and 5e-3 < c["max_rel_diff"] < 1e-2


def test_record_lora_approved_preflights_pass():
    """㉡ LoRA 승인 점검 — d3226b57f3de(bitwise 8장) ④ max 0.0 · 8c75e4c36fa4(tolerance 8장) max 1.6057e-3, 재개 걸음 23 · 비교 24…26.
    걸음별 값은 기록에 없음 — max 만으로: 0.0 은 세 겹 모두 통과 · 1.6e-3 은 (ㄷ) 통과(첫 걸음 (ㄱ) 은 기록으로 확인 못 함 — 보고)."""
    k, n = 23, 26
    a = [
        {"step": s, "loss": 2.0, "grad_norm": 1.0, "lr": 1e-5, "tokens": s * TOK}
        for s in range(k + 1, n + 1)
    ]
    same = PF._resume_check(a, [dict(r) for r in a], k, n, exact=False, state_fp=FP_SAME)
    assert same["problems"] == []
    b = [dict(r) for r in a]
    b[-1]["loss"] = 2.0 * (1 + 1.6057467049752465e-3)
    later = PF._resume_check(a, b, k, n, exact=False, state_fp=FP_SAME)
    assert later["problems"] == [] and later["judged_by"] is None


def test_same_state_noise_report():
    """D2-0975 의 2 회(끔) 대 3 회(켬) — 같은 상태 3 에서 걸음 4 같음 · 걸음 6 1.2942 대 1.3163(1.7%)."""
    r2 = _tr({4: 1.4745, 5: 1.35, 6: 1.2942})
    r3 = _tr({4: 1.4745, 5: 1.36, 6: 1.3163})
    z = PF._same_state_noise(r2, r3, K, N, other="결정 조건 켬")
    assert z["first_step_rel"] == 0.0 and z["judged"] is False
    assert 0.017 < z["max_rel"] < 0.0172
    assert set(z["per_step"]) == {"4", "5", "6"} and "결정 조건 켬" in z["pair"]
    z2 = PF._same_state_noise(r2, r3[:1], K, N, other="x")
    assert z2["max_rel"] is None and z2["per_step"]["6"]["rel"] is None  # 없음 ≠ 0


def test_failed_detail_writer(tmp_path):
    p = tmp_path / "logs" / PF.FAILED_DETAIL_NAME
    PF._write_failed_detail(p, {"x": float("nan"), "p": Path("/a")})
    assert json.loads(p.read_text(encoding="utf-8").replace("NaN", "null"))["p"] == "/a"
    PF._write_failed_detail(tmp_path / "f" / "x.json", {"a": 1})  # 부모 없으면 만듦
    (tmp_path / "blocked").write_text("")
    PF._write_failed_detail(
        tmp_path / "blocked" / "x.json", {"a": 1}
    )  # 쓰기 실패는 삼킴(점검 실패 보고를 가리지 않음)


# ───────────────────────────── CPU 묶음(train-hf) ─────────────────────────────


@pytest.fixture(scope="module")
def rl_world(tmp_path_factory):
    import test_cpt_c1 as C1  # noqa: PLC0415
    import test_cpt_c3 as C3  # noqa: PLC0415
    import test_cpt_c4 as C4  # noqa: PLC0415

    if not C3.HAS_HF:
        pytest.skip("train-hf 인터프리터 없음")
    w = tmp_path_factory.mktemp("rl_cpu")
    out = w / "output"
    out.mkdir()
    init = C1.real_init(w, out)
    line, sep = C1._init_line_sep(init)
    b = C4.make_blend_binidx(
        out,
        eos=sep,
        line=line,
        main=C1._docs(11, 120, eos=sep, mean_len=12),
        anneal=C1._docs(12, 30, eos=sep, mean_len=12),
    )
    return w, out, init, b


def _run(rl_world, tag: str, env: dict | None = None, lr_peak: float | None = None):
    import test_cpt_c3 as C3  # noqa: PLC0415
    import test_cpt_c4 as C4  # noqa: PLC0415

    w, out, init, b = rl_world
    root = w / f"out-{tag}"
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(out, root, symlinks=True)
    b, init = C3._in(root, b), C3._in(root, init)
    bd = C4.preflight_bundle(
        root, b, init, tag=tag, num_gpus=2, gpus=2, kernel_determinism="tolerance"
    )
    if lr_peak is not None:
        bd["params"]["preflight_check"]["lr_peak"] = lr_peak
    rd = w / f"runs-{tag}"
    r = C3.run_cmd("preflight", bd, root, rd, path="fsdp_n", env=env)
    return root, rd, r


@pytest.mark.slow
def test_cpu_two_ranks_tolerance_resume_two_layer(rl_world):
    """정상 재개 — 두 겹 통과 · 첫 걸음 0(CPU 결정적) · 잡음 기준 칸 · 1 회는 처음부터(run_restarted_at_step null)."""
    import test_cpt_c3 as C3  # noqa: PLC0415

    root, rd, r = _run(rl_world, "ok")
    C3._ok(r)
    st = json.loads((rd / "status.json").read_text())
    meas = json.loads((root / st["report"] / "measures.json").read_text())
    d4 = meas["cpt.preflight"]["detail"]["④"]
    assert meas["cpt.preflight"]["checks"]["④"] == "pass", d4
    assert d4["mode"] == "tolerance" and d4["judged_by"] is None and d4["first_step_rel"] == 0.0
    assert d4["run_restarted_at_step"] is None
    z = d4["same_state_noise"]
    assert z["judged"] is False and z["first_step_rel"] is not None and z["max_rel"] is not None


@pytest.mark.slow
def test_cpu_two_ranks_skip_optim_fails_and_keeps_detail(rl_world):
    """ⓔ 음성 대조 — 재개에서 옵티마이저 상태를 안 불러오면 ④ 실패(이후 걸음 겹) · 산출 없음 · 부분 산출 logs/ 에 세 run 의 trace.
    검출 범위(㉠ 2026-12-03 이 픽스처): 점검 학습률 정점 3e-3 이면 옵티마이저 상태를 잃은 효과가 이후 걸음 손실 상대 1.4e-3(걸음 16 —
    기울기 노름은 0.2·0.69 갈림)이라 1e-2 도 옛 2e-3 도 못 잡음 → 정점 3e-2 로 키움(1.4e-2·2.1e-2 — 잡힘). (ㄷ) 은 큰 결함만 거름."""
    root, rd, r = _run(rl_world, "neg", env={"PMODEL_CPT_BREAK": "skip_optim_resume"}, lr_peak=3e-2)
    assert r.returncode == 2, r.stderr[-3000:]
    st = json.loads((rd / "status.json").read_text())
    assert st["error_type"] == "preflight_check_failed" and "④" in st["message"], st
    assert "later_steps" in st["message"] and "first_step" not in st["message"], st["message"]
    files = list(root.glob(f"_partial/*/logs/{PF.FAILED_DETAIL_NAME}"))
    assert len(files) == 1, files
    doc = json.loads(files[0].read_text(encoding="utf-8"))
    assert doc["checks"]["④"] == "fail"
    k = doc["detail"]["④"]["resume_step"]
    n = doc["detail"]["④"]["steps_compared"][-1]
    # 재개 run 의 trace 는 상태의 앞 줄(1…k)을 이어 받은 누적(cpt.md §15.22 ⑤) — 끝이 k+1…n
    assert [x["step"] for x in doc["runs"]["2"]["trace"]][-(n - k) :] == list(range(k + 1, n + 1))
    assert [x["step"] for x in doc["runs"]["1"]["trace"]] == list(range(1, n + 1))
    # 〔C-fp — §15.54〕 지문 겹(옵티마이저 상태 다름)이 먼저 잡음 · 2장 전체 파라미터는 이후 걸음도 판정(D2-1166 ① — 보고만은 8장만)
    assert set(doc["detail"]["④"]["judged_by"]) == {"state_fp", "later_steps"}
    assert (
        doc["runs"]["3"]["trace"] and doc["detail"]["④"]["same_state_noise"]["max_rel"] is not None
    )
