# SPDX-License-Identifier: Apache-2.0
"""1차 실패 → Gemma 재현 실험 방어(회차 V1-fail-design — D2-0728 ③ · D2-0732, 설계 docs/design/qwen3-4b-current-server.md §16)의 레시피 시험.

저장소의 레시피·설정만 읽는다(output/·GPU 없음). 검사마다 「문제 목록」 함수 — 진짜 레시피 = 빈 목록 · 망가뜨린 사본 = 비지 않음(음성 대조).
① 학습률 탐침(위험 1): cpt_lr_probe_gemma_lora = cpt train · 탐침 일정(warmup_stable · cpt.training.lr_probe_tokens) · 네 점(Gemma 셋 + 공유 1e-4)이 모두 다름 ·
   자료·init·점검 = 기반 LoRA 사전학습과 같음 · 장비 쪽 설정 = 점검 run 과 같음(edges.preflight_same) · 평가 ev_gemma_lora_lr = 점마다 묶음 다섯 · 보기 우도.
② Gemma 전용 키(위험 1·10): 기반 LoRA 사전학습의 정점·바닥 = cpt.gemma_lora.* · Qwen·full 경로는 공유 키 그대로(공유 값 불변).
③ 1차 실패 방어 설정이 켜져 있음(위험 3·6·8·9): 융합 손실(소프트캡 점검 ①) · 문서 경계 마스킹 · 시퀀스 첫 BOS · LoRA 대상 all_linear · 두 경보 · 예열 > 0 · 재개 저장 간격.
④ 평가 조건 통일(위험 5): 기준 it(A0m)와 첫 실험 후보의 생성 채점이 같은 설정 잎(eval.generation.*)을 읽음 · 생각 끔.
⑤ SFT 세 갈래 같은 갱신량(위험 2): b0·loracpt 의 설정 읽기·자료·틀 출처·점검이 같고 출발만 다름 · 지시학습 몫 = S 전부(1.0).
"""

from __future__ import annotations

import copy
import hashlib
import sys
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")
pytest.importorskip("pydantic")

ROOT = Path(__file__).resolve().parents[3]
REC = ROOT / "recipes" / "police"
for _p in ("packages/pmodel-core/src", "tools/cpt/src", "tools/eval/src"):
    sys.path.insert(0, str(ROOT / _p))
from pmodel_core.recipe import cfg_get, read_base_config  # noqa: E402
from pmodel_cpt import checks as CK  # noqa: E402
from pmodel_cpt.params import TrainParams  # noqa: E402
from pmodel_eval.params import EvalParams  # noqa: E402

PROBE_ST = "cpt_lr_probe_gemma_lora"
PROBE_EV = "ev_gemma_lora_lr"
PILOT = "cpt_pilot_lora_gemma"
PRE = "cpt_preflight_gemma_lora"
PROBE_IDS = ("base_lr1", "base_lr2", "base_lr3", "base_lr4")
SUITES = {"art://pbench/suite-tune-v0@approved", *(f"art://eval/watch-suite-{w}@approved" for w in ("kmmlu-redux", "kmmlu-pro", "haerae", "mmlu-pro"))}
GEN = {"scoring": "eval.generation.scoring", "engine": "eval.generation.engine", "thinking": "eval.generation.thinking"}
BASE_INIT = "art://ckpt/model-ckpt.gemma-4-12b@gate_passed"   # 〔LR-select〕 기준점 run 의 model(탐침 init 과 같음)
# 점검(preflight)과 학습 run 이 같아야 하는 장비 쪽 칸(cpt.md §15.9 · §15.24 ⑦ — 대조 칸에 training_method·lora) — 레시피에서 같은 설정 잎을 읽는지로 봄
DEVICE = ("training_method", "lora", "num_gpus", "gpus", "gpu_memory_gb", "headroom_share", "activation_checkpointing", "fused_loss", "doc_mask", "seq_start_bos",
          "kernel_determinism")   # 〔TP-wiring — cpt.md §15.40 ③④〕 결정 조건도 장비 쪽 칸
FLOORS = {"zero", "hundredth", "tenth"}


@pytest.fixture(scope="module")
def stages() -> dict:
    return yaml.safe_load((REC / "recipe.yaml").read_text(encoding="utf-8"))["stages"]


@pytest.fixture(scope="module")
def cfg() -> dict:
    return read_base_config(REC)


def run_of(stages: dict, s: str, rid: str) -> dict | None:
    return next((r for r in stages.get(s, {}).get("runs", []) if r["id"] == rid), None)


def raw_params(run: dict, cfg: dict) -> dict:
    out: dict = {}
    for role, ref in (run.get("consumes") or {}).items():
        def art(x: str) -> dict:
            h = hashlib.sha256(x.encode()).hexdigest()
            return {"ref": x, "content_id": f"merkle:sha256:{h}", "path": f"<output>/{h[:12]}"}
        out[role] = [art(x) for x in ref] if isinstance(ref, list) else art(ref)
    for k, key in (run.get("params_from_config") or {}).items():
        out[k] = copy.deepcopy(cfg_get(cfg, key))
    return out


# ── ① 학습률 탐침 ─────────────────────────────────────────────────────────


def p_lr_probe(stages: dict, cfg: dict) -> list[str]:
    st = stages.get(PROBE_ST)
    if not st:
        return [f"단계 없음: {PROBE_ST}"]
    probs: list[str] = []
    if (st["tool"], st["command"]) != ("cpt", "train"):
        probs.append(f"{PROBE_ST}: cpt train(탐침 꼴 — cpt.md §15.10)이어야 함")
    if [r["id"] for r in st["runs"]] != list(PROBE_IDS):
        probs.append(f"{PROBE_ST}: run = {PROBE_IDS}")
    pilot, pre = run_of(stages, PILOT, "base"), run_of(stages, PRE, "base")
    if pilot is None or pre is None:
        return [*probs, "기반 LoRA 점검·사전학습 run 없음"]
    lrs = []
    for r in st["runs"]:
        at, pfc, c = f"{PROBE_ST}/{r['id']}", r.get("params_from_config") or {}, r.get("consumes") or {}
        try:
            p = TrainParams.model_validate(raw_params(r, cfg))
        except Exception as e:  # noqa: BLE001 — pydantic 문구 그대로
            probs.append(f"{at}: cpt 파라미터 모델 거부 — {e}")
            continue
        bad, missing = CK.lr_param_problems(p, "train")
        fl_bad, fl_missing = CK.floor_values_problems(p, "train")
        probs += [f"{at}: {m}" for m in bad + missing + fl_bad + fl_missing + CK.command_fit_problems(p, "train")]
        if (why := CK.lora_pair_problem(p)) is not None:
            probs.append(f"{at}: {why}")
        lrs.append(p.lr_peak)
        sch = cfg_get(cfg, pfc.get("schedule", "")) or {}
        if pfc.get("schedule") != "cpt.training.arms.lr_probe_schedule" or sch.get("decay") != "warmup_stable" or sch.get("budget_tokens") != cfg_get(cfg, "cpt.training.lr_probe_tokens"):
            probs.append(f"{at}: 탐침 일정 = cpt.training.arms.lr_probe_schedule(warmup_stable · cpt.training.lr_probe_tokens)")
        # 걸음 크기 = 걸음당 시퀀스 수 = micro_batch × grad_accum(cpt.md §13.2 G · §15.40 ⑤ — 배치 4×16 도 64 시퀀스, D2-0597)
        if (sch.get("micro_batch") or 1) * (sch.get("grad_accum") or 0) != cfg_get(cfg, "cpt.lora_arm.grad_accum"):
            probs.append(f"{at}: 탐침 걸음 크기(micro_batch × grad_accum) ≠ LoRA 사전학습 걸음(cpt.lora_arm.grad_accum — 걸음당 시퀀스 수)")
        for role in ("train", "init", "preflight"):
            if c.get(role) != (pilot.get("consumes") or {}).get(role):
                probs.append(f"{at}: {role} ≠ 기반 LoRA 사전학습의 {role}(같은 자료·출발·점검에서 고름)")
        if "probe" in c or "decay_floor" in pfc:
            probs.append(f"{at}: 탐침은 망각 문항·감쇠 바닥을 받지 않음(cpt.md §15.4 〔PT1〕 · §15.8)")
        for k in DEVICE:
            if pfc.get(k) != (pre.get("params_from_config") or {}).get(k):
                probs.append(f"{at}: 장비 쪽 칸 {k} 가 점검 run 과 다른 잎(edges.preflight_same 에서 preflight_mismatch)")
    if len(set(lrs)) != len(PROBE_IDS) or cfg_get(cfg, "cpt.lora_arm.lr_peak") not in lrs:
        probs.append(f"{PROBE_ST}: 정점 네 점이 서로 달라야 하고 공유 1e-4(cpt.lora_arm.lr_peak)를 실측 점으로 포함 — 지금 {lrs}")
    if any(x is None or not 0 < x < cfg_get(cfg, "cpt.lora_arm.lr_peak") for x in (cfg_get(cfg, f"cpt.gemma_lora.lr_probe.lr{i}") for i in (1, 2, 3))):
        probs.append("cpt.gemma_lora.lr_probe 셋은 공유 1e-4 보다 낮은 값(1차 2e-4 붕괴 — 아래쪽을 잼)")
    # 평가: 탐침 final 마다 묶음 다섯 · 보기 우도(기반 — 채팅 틀 없음)
    ev = stages.get(PROBE_EV)
    if not ev:
        return [*probs, f"단계 없음: {PROBE_EV}"]
    finals = {f"art://cpt/{r['outputs']['final']}@approved" for r in st["runs"]}
    seen: dict[str, set[str]] = {}
    base_watch: set[str] = set()   # 〔LR-select 2026-11-29 — D2-0820〕 기준점 run(기반 모델 · 감시 넷 — cpt.md §15.41 ②)
    for r in ev["runs"]:
        at, c, pfc = f"{PROBE_EV}/{r['id']}", r["consumes"], r.get("params_from_config") or {}
        if "model_native" not in c:
            if not (r["id"].startswith("base_lr0_watch_") and c.get("model") == BASE_INIT
                    and r["outputs"]["results"] == f"ev-cpt-lora-lr-base-lr0-{c.get('suite', '').split('/')[-1].split('@')[0].replace('-suite', '')}-gemma-4-12b"):
                probs.append(f"{at}: model 을 읽는 run 은 기준점 base_lr0_watch_*(기반 모델 gate_passed · 이름 ev-cpt-lora-lr-base-lr0-watch-<묶음>-gemma-4-12b)만")
            base_watch.add(c.get("suite"))
            if any(k in pfc for k in GEN):
                probs.append(f"{at}: 기준점은 보기 우도(생성 채점 잎 없음)")
            continue
        try:
            EvalParams.model_validate(raw_params(r, cfg))
        except Exception as e:  # noqa: BLE001
            probs.append(f"{at}: eval 파라미터 모델 거부 — {e}")
        seen.setdefault(c.get("model_native"), set()).add(c.get("suite"))
        if any(k in pfc for k in GEN) or ev["command"] != "evaluate":
            probs.append(f"{at}: 기반 탐침 산출은 보기 우도(생성 채점 잎 없음)")
        if not r["outputs"]["results"].endswith("-gemma-4-12b"):
            probs.append(f"{at}: 이름 끝 -gemma-4-12b")
    if base_watch != {x for x in SUITES if "suite-tune" not in x}:
        probs.append(f"{PROBE_EV}: 기준점 run 은 감시 넷 전부(개발 기출 기준점 = baseline-tune-zero — cpt.md §15.41 ②) — 지금 {sorted(base_watch)}")
    if set(seen) != finals or any(v != SUITES for v in seen.values()):
        probs.append(f"{PROBE_EV}: 탐침 final 넷 × 묶음 다섯이어야 함 — 지금 {{{', '.join(f'{k}: {len(v)}' for k, v in seen.items())}}}")
    uses = yaml.safe_load((REC / "flows" / "research.yaml").read_text(encoding="utf-8"))["uses"]
    probs += [f"흐름 research uses 에 {s} 없음" for s in (PROBE_ST, PROBE_EV) if s not in uses]
    return probs


def test_v1fail_gemma_lora_lr_probe_is_wired_with_four_distinct_points(stages, cfg):
    assert p_lr_probe(stages, cfg) == []


def test_v1fail_negative_lr_probe(stages, cfg):
    bad = copy.deepcopy(stages)
    bad[PROBE_ST]["runs"][3]["params_from_config"]["lr_peak"] = "cpt.gemma_lora.lr_probe.lr1"   # 점 겹침 · 공유 1e-4 빠짐
    assert p_lr_probe(bad, cfg)
    bad = copy.deepcopy(stages)
    bad[PROBE_ST]["runs"][0]["params_from_config"].pop("num_gpus")   # 점검(8장)과 장 수가 다름
    assert p_lr_probe(bad, cfg)
    bad = copy.deepcopy(stages)
    bad[PROBE_ST]["runs"][0]["params_from_config"]["schedule"] = "cpt.training.arms.lora_seed_1_schedule"   # 본 일정(감쇠)으로 탐침
    assert p_lr_probe(bad, cfg)
    bad = copy.deepcopy(stages)
    bad[PROBE_EV]["runs"].pop()   # 한 점의 감시 묶음 하나 빠짐
    assert p_lr_probe(bad, cfg)
    c = copy.deepcopy(cfg)
    c["cpt"]["gemma_lora"]["lr_probe"]["lr3"] = 2.0e-4   # 1차 붕괴 값
    assert p_lr_probe(stages, c)


# ── ② Gemma 전용 키 · 공유 키 불변 ─────────────────────────────────────────


def p_gemma_keys(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    for r in stages.get(PILOT, {}).get("runs", []):
        pfc = r.get("params_from_config") or {}
        if pfc.get("lr_peak") != "cpt.gemma_lora.lr_peak" or pfc.get("decay_floor") != "cpt.gemma_lora.decay_floor":
            probs.append(f"{PILOT}/{r['id']}: 정점·바닥 = cpt.gemma_lora.lr_peak · cpt.gemma_lora.decay_floor(Gemma 전용)")
    if cfg_get(cfg, "cpt.gemma_lora.decay_floor") not in FLOORS:
        probs.append(f"cpt.gemma_lora.decay_floor 는 {sorted(FLOORS)} 가운데 하나(probe 면 Qwen 탐침 없이 시작 못 함)")
    lr = cfg_get(cfg, "cpt.gemma_lora.lr_peak")
    if lr is not None and not isinstance(lr, float):
        probs.append("cpt.gemma_lora.lr_peak = null(탐침 뒤 사람) 또는 실수")
    # Qwen 시범 LoRA·Gemma full 경로는 공유 키 그대로(Gemma 값이 다른 run 열쇠를 움직이지 않음)
    for s in ("cpt_pilot_lora",):
        for r in stages.get(s, {}).get("runs", []):
            pfc = r.get("params_from_config") or {}
            if pfc.get("lr_peak") != "cpt.lora_arm.lr_peak" or pfc.get("decay_floor") != "cpt.decay_floor":
                probs.append(f"{s}/{r['id']}: Qwen 시범 LoRA 는 공유 키 그대로")
    for s in ("cpt_pilot_full_gemma", "cpt_main_gemma"):
        for r in stages.get(s, {}).get("runs", []):
            if (r.get("params_from_config") or {}).get("decay_floor") != "cpt.decay_floor":
                probs.append(f"{s}/{r['id']}: Gemma full 경로(확장 때)는 공유 cpt.decay_floor 그대로")
    if cfg_get(cfg, "cpt.lora_arm.lr_peak") != 1.0e-4 or cfg_get(cfg, "cpt.decay_floor") != "probe":
        probs.append("공유 값(cpt.lora_arm.lr_peak 1e-4 · cpt.decay_floor probe)은 이 회차에서 바꾸지 않음")
    return probs


def test_v1fail_gemma_pilot_reads_its_own_peak_and_floor_and_shared_keys_are_untouched(stages, cfg):
    assert p_gemma_keys(stages, cfg) == []


def test_v1fail_negative_gemma_keys(stages, cfg):
    bad = copy.deepcopy(stages)
    bad[PILOT]["runs"][0]["params_from_config"]["lr_peak"] = "cpt.lora_arm.lr_peak"   # 공유 1e-4 로 되돌림
    assert p_gemma_keys(bad, cfg)
    c = copy.deepcopy(cfg)
    c["cpt"]["gemma_lora"]["decay_floor"] = "probe"
    assert p_gemma_keys(stages, c)
    c = copy.deepcopy(cfg)
    c["cpt"]["decay_floor"] = "hundredth"   # 공유 값을 Gemma 때문에 바꿈
    assert p_gemma_keys(stages, c)


# ── ③ 1차 실패 방어 설정이 켜져 있음 ──────────────────────────────────────


def p_defenses_on(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    want = {
        "cpt.training.memory.fused_loss": True,   # 위험 8 — 점검 ① 이 융합/일반 손실(소프트캡)을 대조
        "cpt.training.doc_boundary_mask": True,   # 위험 7·27 — 문서 경계 가림(점검 ⑦)
        "cpt.gemma_lora.seq_start_bos": "doc_prefix",   # 위험 3 — 점검 ⑧ 이 확정
        "cpt.lora_arm.adapter.targets": "all_linear",   # 위험 9 — 구조에서 고름(공유 K/V 층은 v_proj 없음)
        "cpt.training.forgetting_alarm.enabled": True,   # 위험 4
        "cpt.training.domain_alarm.enabled": True,
    }
    probs += [f"{k} = {cfg_get(cfg, k)!r} ≠ {v!r}" for k, v in want.items() if cfg_get(cfg, k) != v]
    sch = cfg_get(cfg, "cpt.training.arms.lora_seed_1_schedule") or {}
    if sch.get("decay") != "wsd" or not (sch.get("warmup_min_steps") or 0) > 0 or not (sch.get("warmup_share") or 0) > 0:
        probs.append(f"기반 LoRA 일정 = wsd · 예열 > 0(1차 예열 0·두 번 감쇠 — 위험 10): {sch}")
    rev = cfg_get(cfg, "cpt.training.resume_every_tokens")
    if not isinstance(rev, int) or rev > 100_000_000:
        probs.append(f"재개 저장 간격 ≤ 1억 토큰(위험 6): {rev}")
    for s in (PRE, PILOT, PROBE_ST):
        for r in stages.get(s, {}).get("runs", []):
            pfc = r.get("params_from_config") or {}
            for k, v in (("fused_loss", "cpt.training.memory.fused_loss"), ("doc_mask", "cpt.training.doc_boundary_mask"),
                         ("seq_start_bos", "cpt.gemma_lora.seq_start_bos"), ("lora", "cpt.lora_arm.adapter")):
                if pfc.get(k) != v:
                    probs.append(f"{s}/{r['id']}: {k} ← {v}")
    for r in stages.get(PRE, {}).get("runs", []):
        if (r.get("params_from_config") or {}).get("preflight_check") != "cpt.training.preflight":
            probs.append(f"{PRE}/{r['id']}: 점검 덩이 = cpt.training.preflight")
    return probs


def test_v1fail_defense_settings_are_on_in_the_gemma_path(stages, cfg):
    assert p_defenses_on(stages, cfg) == []


def test_v1fail_negative_defenses(stages, cfg):
    c = copy.deepcopy(cfg)
    c["cpt"]["training"]["memory"]["fused_loss"] = False
    assert p_defenses_on(stages, c)
    c = copy.deepcopy(cfg)
    c["cpt"]["training"]["arms"]["lora_seed_1_schedule"]["warmup_min_steps"] = 0
    c["cpt"]["training"]["arms"]["lora_seed_1_schedule"]["warmup_share"] = 0.0
    assert p_defenses_on(stages, c)
    bad = copy.deepcopy(stages)
    bad[PROBE_ST]["runs"][0]["params_from_config"]["seq_start_bos"] = "cpt.training.seq_start_bos"
    assert p_defenses_on(bad, cfg)


# ── ④ 평가 조건 통일 ──────────────────────────────────────────────────────

BASELINE = ("a0m_gen_tune", "a0m_gen_tune_pool", "a0m_gen_watch_kmmlu_redux", "a0m_gen_watch_kmmlu_pro", "a0m_gen_watch_haerae", "a0m_gen_watch_mmlu_pro")
CANDIDATE = ("ev_gemma_sft", "ev_final_pool_gemma")


def p_eval_conditions(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    if cfg_get(cfg, "eval.generation.thinking") != "off":
        probs.append("eval.generation.thinking = off(생각 끔 — 기준·후보 같음)")
    if "gemma-4-12b-it" not in (cfg_get(cfg, "base_model.model_choice.measure_only") or []):
        probs.append("기준 gemma-4-12b-it 가 측정 목록(measure_only)에 없음")
    for s in (*BASELINE, *CANDIDATE):
        if s not in stages:
            probs.append(f"단계 없음: {s}")
            continue
        for r in stages[s]["runs"]:
            pfc = dict(r.get("params_from_config") or {})
            got = {k: pfc.pop(k, None) for k in GEN}
            if got != GEN:
                probs.append(f"{s}/{r['id']}: 생성 채점 잎 = {GEN}(설정 한 곳) — 지금 {got}")
            pfc.pop("batch_invariant", None) if s in BASELINE else None   # 측정 전용만 best_effort(eval.md §39 — 지원 모델은 켬)
            if set(pfc) != {"position", "bootstrap_n"}:
                probs.append(f"{s}/{r['id']}: 생성 조건 밖 칸 {sorted(set(pfc) - {'position', 'bootstrap_n'})}(기준·후보가 갈림)")
    return probs


def test_v1fail_baseline_it_and_candidates_share_one_generation_setting(stages, cfg):
    assert p_eval_conditions(stages, cfg) == []


def test_v1fail_negative_eval_conditions(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["ev_gemma_sft"]["runs"][0]["params_from_config"]["thinking"] = "eval.generation_think_on"
    assert p_eval_conditions(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["ev_final_pool_gemma"]["runs"][0]["params_from_config"]["batch_invariant"] = "eval.measure_only.batch_invariant"
    assert p_eval_conditions(bad, cfg)
    c = copy.deepcopy(cfg)
    c["eval"]["generation"]["thinking"] = "on"
    assert p_eval_conditions(stages, c)


# ── ⑤ SFT 세 갈래 같은 갱신량 ─────────────────────────────────────────────


def p_sft_same_update(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    b0, lc = run_of(stages, "sft_short_gemma_lora", "b0"), run_of(stages, "sft_short_gemma_lora", "loracpt")
    if b0 is None or lc is None:
        return ["sft_short_gemma_lora 의 b0·loracpt 없음"]
    if b0.get("params_from_config") != lc.get("params_from_config"):
        probs.append("b0·loracpt 의 설정 읽기가 다름(같은 자료·학습률·걸음·시드 — D2-0728 ①)")
    a, b = dict(b0["consumes"]), dict(lc["consumes"])
    for rid, inputs in (("base", a), ("loracpt", b)):
        pre = run_of(stages, "sft_pre_gemma_lora", rid)
        if not pre or pre["consumes"]["init"] != inputs["init"] or inputs.pop("preflight", None) != f"art://sft/{pre['outputs']['report']}@approved":
            probs.append(f"{rid}: 자기 출발점의 점검 보고서 불일치")
    it = run_of(stages, "sft_short_gemma_it_lora", "it")
    shared = dict(b0["params_from_config"])
    shared.pop("pilot_gate", None)
    if not it or it["consumes"]["records"] != a["records"] or it["params_from_config"] != shared:
        probs.append("지시 출발의 자료 또는 갱신 예산 불일치")
    for k in ("init", "pilot_model", "pilot_results"):   # 〔SFT-contract — 5% 파일럿은 출발점마다 자기 것(sft.md §42.6) · 짝 검사는 test_recipe_gemma_lora_wiring p_pilot〕
        a.pop(k, None), b.pop(k, None)
    if a != b:
        probs.append("b0·loracpt 의 자료·틀 출처·점검이 다름(출발만 달라야 함)")
    if cfg_get(cfg, "sft.gemma_lora.records_share") != 1.0:
        probs.append(f"sft.gemma_lora.records_share = S 전부 1.0(사람 사전 실험 R16-4 꼴) — 지금 {cfg_get(cfg, 'sft.gemma_lora.records_share')}")
    if (cfg_get(cfg, "sft.lora_arm.epochs"), cfg_get(cfg, "sft.lora_arm.grad_accum"), cfg_get(cfg, "sft.lora_arm.lr")) != (2, 16, 2.0e-5):
        probs.append("sft.lora_arm = 2바퀴 · 걸음 16 · 2e-5(R16-4) — 이 회차는 공유 값을 바꾸지 않음")
    return probs


def test_v1fail_three_sft_arms_share_the_update_budget(stages, cfg):
    assert p_sft_same_update(stages, cfg) == []


def test_v1fail_negative_sft_same_update(stages, cfg):
    bad = copy.deepcopy(stages)
    run_of(bad, "sft_short_gemma_lora", "loracpt")["params_from_config"]["lr"] = "sft.training.lr"
    assert p_sft_same_update(bad, cfg)
    c = copy.deepcopy(cfg)
    c["sft"]["gemma_lora"]["records_share"] = 0.10
    assert p_sft_same_update(stages, c)
