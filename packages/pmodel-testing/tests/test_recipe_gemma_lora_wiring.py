# SPDX-License-Identifier: Apache-2.0
"""Gemma-4-12B LoRA 탐색 배선(사람 결정 D2-0710 ① — 설계 docs/design/qwen3-4b-current-server.md §14)의 레시피 시험.

레시피·설정과 지시 출발 probe의 등록 메타데이터를 읽는다. 검사마다 「문제 목록」 함수 — 진짜 레시피 = 빈 목록 · 망가뜨린 사본 = 비지 않음(음성 대조).
① 파라미터: cpt·sft·eval 파라미터 모델(extra 거부)과 명령 적합·입력 조합을 지남. 비어도 되는 값은 사람 값 둘(cpt.gemma_lora.lr_peak = null — 〔V1-fail-design〕 Gemma 학습률 탐침 뒤 · sft.gemma_lora.instruct_lineage_lr = null)뿐.
② 거울: Gemma run 의 설정 읽기 = 짝 Qwen run 과 같음(허용 차이 칸만 — 사전학습의 seq_start_bos 키·MFU 하한 · 〔V1-fail-design〕 정점 학습률·감쇠 바닥의 Gemma 전용 키) · C 사슬은 Qwen C 사슬과 같은 run·같은 설정.
③ 토크나이저 짝: 사전학습 run 의 섞기를 낸 blend run 의 토크나이저 = init 과 같은 모델(기반 ↔ gemma-4-12b · 지시 ↔ gemma-4-12b-it — tokenizer_line·BOS 접두가 다름).
④ 스위치: 지시 출발 사전학습과 그 하류(지시→CPT→SFT·평가)는 experiments.gemma_lora.it_start 로만 켜짐(지금 false — BOS 회차 전).
⑤ 망각 문항: Gemma 학습 run 의 probe = forgetting_probe_gemma 의 같은 init run 산출이며 지시 출발 판은 현재 반입본으로 측정했다.
⑥ 점검 짝 · ⑦ 평가 덮음(생성 = 채팅 틀 있는 산출, 우도 = 기반 CPT) · ⑧ 장비·MFU 하한·이름(-gemma-4-12b)·흐름.
   장비: 〔D2-0724 ② — 2026-11-28〕 첫 실험(기반 → LoRA CPT → LoRA SFT · 기반 → SFT)의 단계 넷(EXP8)은 8장 FSDP2(num_gpus ← compute.gpus), 나머지(지시 출발 C 사슬·cptit)는 한 장.
⑨ 첫 실험 비교표(D2-0724 ① · D2-0728): 505 최종 비교 ev_final_pool_gemma = b0·loracpt 끝 산출 둘 · 생성 채점 · 기준 A0m(gemma-4-12b-it) 측정 run 이 레시피에 있음 · 지시학습 몫 = sft.gemma_lora.records_share ·
   지점 꼴(cpt.training.checkpoints)·SFT 후보 규칙·성공 기준(상대 몫 둘)이 설정에 있음.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")
pytest.importorskip("pydantic")

ROOT = Path(__file__).resolve().parents[3]
REC = ROOT / "recipes" / "police"
for _p in ("packages/pmodel-core/src", "tools/cpt/src", "tools/sft/src", "tools/eval/src"):
    sys.path.insert(0, str(ROOT / _p))
from pmodel_core.recipe import cfg_get, read_base_config  # noqa: E402
from pmodel_cpt import checks as CK  # noqa: E402
from pmodel_cpt.params import TrainParams  # noqa: E402
from pmodel_eval.params import EvalParams  # noqa: E402
from pmodel_sft import checks as SC  # noqa: E402
from pmodel_sft.params import SftParams  # noqa: E402

ART = re.compile(r"^art://([^/]+)/([^@]+)@(.+)$")
SFX = "gemma-4-12b"
BASE = "art://ckpt/model-ckpt.gemma-4-12b@gate_passed"
IT = "art://ckpt/model-ckpt.gemma-4-12b-it@gate_passed"
SWITCH = "experiments.gemma_lora.it_start"
CPT = {"cpt_preflight_gemma_lora": "preflight", "cpt_lr_probe_gemma_lora": "train", "cpt_pilot_lora_gemma": "pretrain"}   # 〔V1-fail-design〕 학습률 탐침(train)
C_CHAIN = ("sft_gemma_c_seg1", "sft_gemma_c_seg2", "sft_gemma_c_seg3", "sft_gemma_c_final")
C_EVAL = ("ev_gemma_c_seg1", "ev_gemma_c_seg2", "ev_gemma_c_seg3")
SFT = ("sft_pre_gemma_lora", "sft_pre_gemma_c", *C_CHAIN, "sft_short_gemma_lora", "sft_short_gemma_cptit")
EV = (*C_EVAL, "ev_gemma_lora_lr", "ev_gemma_cpt", "ev_gemma_sft", "ev_gemma_sft_c")
IT_MAIN = "sft_short_gemma_it_lora"
IT_PILOT = "sft_pilot5_it_gemma_lora"
PROBE = "forgetting_probe_gemma"
PILOT = ("sft_pilot5_gemma_lora",)          # 〔SFT-contract 2026-11-29 — D2-0826 ⑤ · sft.md §42.6〕 첫 실험 두 출발점의 5% 파일럿
PILOT_EV = ("ev_sft_pilot5_gemma",)
EXP8 = ("cpt_preflight_gemma_lora", "cpt_lr_probe_gemma_lora", "cpt_pilot_lora_gemma", "sft_pre_gemma_lora", "sft_short_gemma_lora", *PILOT)   # 〔D2-0724 ②〕 첫 실험 — 8장(탐침은 점검과 장 수가 같아야 함 — edges.preflight_same)
NGPU = {"num_gpus": "compute.gpus"}
KD = {"kernel_determinism": "cpt.training.kernel_determinism"}
SKD = {"kernel_determinism": "sft.training.kernel_determinism"}   # 〔SFT-contract — D2-0826 ③ · sft.md §42.5〕 여러 장 Gemma 지시학습(점검·파일럿·본 run 같은 잎)
#: 구현 전 검증에서 제외하는 설정. 판 7에는 보류 항목이 없다(sft 판 7 구현 D2-0842 — 옛 보류 kernel_determinism 은 구현됨, D2-0826 ③·sft.md §42.5).
SFT_PENDING_IMPL = ()
ALL = (PROBE, *CPT, *SFT, *EV, *PILOT, *PILOT_EV)
# 짝 Qwen 단계(설정 읽기 거울) — Gemma 단계 → (Qwen 단계, Qwen run)
MIRROR = {
    ("cpt_preflight_gemma_lora", "base"): ("cpt_preflight_pilot_lora", "qwen3-4b"),
    ("cpt_preflight_gemma_lora", "it"): ("cpt_preflight_pilot_lora", "qwen3-4b"),
    ("cpt_pilot_lora_gemma", "base"): ("cpt_pilot_lora", "s1"),
    ("cpt_pilot_lora_gemma", "it"): ("cpt_pilot_lora", "s1"),
    ("sft_pre_gemma_lora", "base"): ("sft_pre_lora", "qwen3-4b"),
    ("sft_pre_gemma_c", "it"): ("sft_pre_c", "qwen3-4b"),
    ("sft_short_gemma_lora", "b0"): ("sft_short_b0_lora", "s1"),
    ("sft_short_gemma_lora", "loracpt"): ("sft_short_b0_lora", "s1"),
}
# 거울에서 Gemma 쪽만 다른 칸(키 → 값): 사전학습 = 시퀀스 첫 BOS 키(Qwen run 열쇠를 건드리지 않게 따로) · MFU 하한(D2-0563 ⑧ — Gemma 사전학습만)
MIRROR_DIFF = {
    "cpt_preflight_gemma_lora": {"seq_start_bos": "cpt.gemma_lora.seq_start_bos", **NGPU, **KD},
    "cpt_pilot_lora_gemma": {"seq_start_bos": "cpt.gemma_lora.seq_start_bos", "mfu_min_required": "cpt.training.gemma_compare_mfu_min", **NGPU, **KD,
                             "lr_peak": "cpt.gemma_lora.lr_peak", "decay_floor": "cpt.gemma_lora.decay_floor"},   # 〔V1-fail-design〕 Gemma 전용 정점·바닥
    "sft_pre_gemma_lora": {**NGPU, **SKD},   # 〔D2-0724 ②〕 8장(짝 Qwen LoRA 는 한 장) · 〔D2-0826 ③〕 결정 조건 끔
    "sft_short_gemma_lora": {**NGPU, "records_share": "sft.gemma_lora.records_share", **SKD, "pilot_gate": "sft.alarm.base_start_pilot",
                             "save_epoch": "sft.gemma_lora.save_epoch"},   # 〔A2 — D2-0867 · sft.md §42.22〕 train-keep 의 1바퀴 끝 저장점   # 〔D2-0724 ①〕 첫 실험의 지시학습 몫(사람 재질문) · 〔D2-0826 ③⑤〕
}
HUMAN_PENDING = {"cpt.gemma_lora.lr_peak": None, "sft.gemma_lora.instruct_lineage_lr": None}   # 〔V1-fail-design〕 옛 cpt.decay_floor(probe) → Gemma 는 cpt.gemma_lora.decay_floor(hundredth — 값 있음)
SUITES = {"art://pbench/suite-tune-v0@approved", *(f"art://eval/watch-suite-{w}@approved" for w in ("kmmlu-redux", "kmmlu-pro", "haerae", "mmlu-pro"))}
GEN = {"scoring": "eval.generation.scoring", "engine": "eval.generation.engine", "thinking": "eval.generation.thinking"}
SEALED = ("suite-final-heldout", "suite-final-aux", "suite-tune-pool-v0", "held-")


@pytest.fixture(scope="module")
def stages() -> dict:
    return yaml.safe_load((REC / "recipe.yaml").read_text(encoding="utf-8"))["stages"]


@pytest.fixture(scope="module")
def cfg() -> dict:
    return read_base_config(REC)


def parse(ref: str) -> tuple[str, str, str]:
    m = ART.match(ref)
    assert m, ref
    return m[1], m[2], m[3]


def runs(stages: dict, names) -> list[tuple[str, dict]]:
    return [(s, r) for s in names if s in stages for r in stages[s]["runs"]]


def outputs_index(stages: dict) -> dict[str, tuple[str, dict, str]]:
    idx: dict[str, tuple[str, dict, str]] = {}
    for s, st in stages.items():
        for r in st.get("runs") or []:
            for role, out in (r.get("outputs") or {}).items():
                idx[out] = (s, r, role)
    return idx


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


def lineage(stages: dict, ref: str) -> str:
    """체크포인트 참조 → 출발 계보(base | it) — 반입 이름이거나 그 계보의 학습 산출."""
    if ref in (BASE,):
        return "base"
    if ref in (IT,):
        return "it"
    pr = outputs_index(stages).get(parse(ref)[1])
    assert pr, ref
    return lineage(stages, (pr[1].get("consumes") or {}).get("init") or (pr[1].get("consumes") or {})["init_points"])


def via_it_cpt(stages: dict, ref: str) -> bool:
    """체크포인트 참조가 지시 출발 사전학습을 거쳐 왔는가(producer 사슬을 거슬러 봄)."""
    idx = outputs_index(stages)
    while ref not in (BASE, IT):
        pr = idx.get(parse(ref)[1])
        if pr is None:
            return False
        c = pr[1].get("consumes") or {}
        if stages[pr[0]]["tool"] == "cpt" and c.get("init") == IT:
            return True
        ref = c.get("init") or c.get("init_points")
        if ref is None:
            return False
    return False


# ── ① 파라미터 ───────────────────────────────────────────────────────────


def p_params(stages: dict, cfg: dict) -> list[str]:
    probs = [f"단계 없음: {s}" for s in ALL if s not in stages]
    for s, r in runs(stages, CPT):
        at, cmd = f"{s}/{r['id']}", CPT[s]
        try:
            p = TrainParams.model_validate(raw_params(r, cfg))
        except Exception as e:  # noqa: BLE001 — pydantic 문구 그대로
            probs.append(f"{at}: cpt 파라미터 모델 거부 — {e}")
            continue
        lr_bad, lr_missing = CK.lr_param_problems(p, cmd)
        fl_bad, fl_missing = CK.floor_values_problems(p, cmd)
        probs += [f"{at}: {m}" for m in lr_bad + fl_bad + CK.command_fit_problems(p, cmd)]
        if (why := CK.lora_pair_problem(p)) is not None:
            probs.append(f"{at}: {why}")
        for k, allowed in CK.IMPLEMENTED.items():
            if getattr(p, k) not in allowed:
                probs.append(f"{at}: {k} = {getattr(p, k)!r} 미구현")
        pfc = r.get("params_from_config") or {}
        if lr_missing and not (pfc.get("lr_peak") in HUMAN_PENDING and cfg_get(cfg, pfc["lr_peak"]) is HUMAN_PENDING[pfc["lr_peak"]]):
            probs.append(f"{at}: 정점 학습률 빔 — {lr_missing}")
        if fl_missing and not (pfc.get("decay_floor") in HUMAN_PENDING and cfg_get(cfg, pfc["decay_floor"]) == HUMAN_PENDING[pfc["decay_floor"]]):
            probs.append(f"{at}: 바닥 빔 — {fl_missing}")
        if p.seq_start_bos is None:
            probs.append(f"{at}: seq_start_bos 빔 — Gemma 섞기는 BOS 접두가 있어 점검부터 param_value_missing")
        want = cfg_get(cfg, "compute.gpus") if s in EXP8 else 1
        if p.num_gpus != want:
            probs.append(f"{at}: 장 수 {p.num_gpus} ≠ {want}(첫 실험 단계 = compute.gpus 8장 FSDP2 LoRA · 그 밖 LoRA = 한 장)")
    for s, r in runs(stages, (*SFT, *PILOT)):
        at, cmd = f"{s}/{r['id']}", stages[s]["command"]
        raw = raw_params(r, cfg)
        for k in SFT_PENDING_IMPL:
            if k not in SftParams.model_fields:
                raw.pop(k, None)
        try:
            p = SftParams.model_validate(raw)
        except Exception as e:  # noqa: BLE001
            probs.append(f"{at}: sft 파라미터 모델 거부 — {e}")
            continue
        c = r.get("consumes") or {}
        lin = lineage(stages, c.get("init") or c.get("init_points"))
        plan = SC.Plan(params=p)
        plan.instruct_start = lin == "it"
        plan.init_meta = {"init": {"mode": "pretrained" if c.get("init") == IT else "continued"}}
        SC._command_fit(plan, p, cmd)
        SC._inputs_s4(plan, p, cmd)
        probs += [f"{at}: {f.item} {f.error} — {f.message}" for f in plan.failures]
        if (why := SC.lora_pair_problem(p)) is not None:
            probs.append(f"{at}: {why}")
        if lin == "base" and "chat_source" not in c:
            probs.append(f"{at}: 기반 계보는 틀 출처(chat_source = Gemma 지시)가 필요(edges.chat_source_required)")
        if lin == "it" and "chat_source" in c:
            probs.append(f"{at}: 지시 계보는 틀 출처를 받지 않음(틀이 두 곳에서 오지 않게)")
        if lin == "base" and c.get("chat_source") not in (None, IT):
            probs.append(f"{at}: 틀 출처 = Gemma 지시")
        lr_key = (r.get("params_from_config") or {}).get("lr")
        if p.lr is None and not (lr_key in HUMAN_PENDING and cfg_get(cfg, lr_key) is None):
            probs.append(f"{at}: 학습률 빔(사람 값 자리 밖)")
        want = cfg_get(cfg, "compute.gpus") if s in EXP8 else 1
        if p.num_gpus != want:
            probs.append(f"{at}: 장 수 {p.num_gpus} ≠ {want}(첫 실험 = 8장 · C 사슬·cptit = 한 장)")
    for s, r in runs(stages, (PROBE, *EV, *PILOT_EV)):
        at = f"{s}/{r['id']}"
        try:
            p = EvalParams.model_validate(raw_params(r, cfg))
        except Exception as e:  # noqa: BLE001
            probs.append(f"{at}: eval 파라미터 모델 거부 — {e}")
            continue
        if stages[s]["command"] == "evaluate" and (p.suite is None or (p.model is None) == (p.model_native is None) or p.position is None):
            probs.append(f"{at}: evaluate 는 suite·position 과 model·model_native 가운데 정확히 하나")
        if stages[s]["command"] == "probe" and (p.model is None or not p.watch or not p.dev):
            probs.append(f"{at}: probe 는 model·watch·dev")
    return probs


def test_gemma_params_pass_the_tool_models_and_only_human_values_are_pending(stages, cfg):
    assert p_params(stages, cfg) == []


def test_gemma_negative_params(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_lora_gemma"]["runs"][0]["params_from_config"].pop("num_gpus")   # 첫 실험을 한 장으로
    assert p_params(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_gemma_c_seg1"]["runs"][0]["params_from_config"]["num_gpus"] = "compute.gpus"   # C 사슬은 한 장
    assert p_params(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["cpt_preflight_gemma_lora"]["runs"][0]["params_from_config"]["seq_start_bos"] = "cpt.training.seq_start_bos"  # Qwen 키(null)
    assert p_params(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_short_gemma_lora"]["runs"][0]["consumes"].pop("chat_source")
    assert p_params(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_short_gemma_cptit"]["runs"][0]["consumes"]["chat_source"] = IT
    assert p_params(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_short_gemma_lora"]["runs"][0]["params_from_config"]["lr"] = "sft.gemma_lora.instruct_lineage_lr"  # 사람 값 자리를 다른 run 이
    bad["sft_short_gemma_lora"]["runs"][0]["consumes"]["probe"] = "art://eval/forgetting-probe-gemma-4-12b@v1"  # 기반 출발에 probe
    assert p_params(bad, cfg)


# ── ② 거울 ───────────────────────────────────────────────────────────────


def p_mirror(stages: dict) -> list[str]:
    probs: list[str] = []
    for (gs, gr), (qs, qr) in MIRROR.items():
        g = next((r for r in stages.get(gs, {}).get("runs", []) if r["id"] == gr), None)
        q = next((r for r in stages.get(qs, {}).get("runs", []) if r["id"] == qr), None)
        if g is None or q is None:
            probs.append(f"{gs}/{gr} 또는 {qs}/{qr} 없음")
            continue
        a, b = dict(g.get("params_from_config") or {}), dict(q.get("params_from_config") or {})
        want = MIRROR_DIFF.get(gs, {})
        for k, v in want.items():
            if a.pop(k, None) != v:
                probs.append(f"{gs}/{gr}: {k} ← {v}")
            b.pop(k, None)
        if a != b:
            probs.append(f"{gs}/{gr}: 설정 읽기가 {qs}/{qr} 와 다름 {sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))}")
    # C 사슬 = Qwen C 사슬(같은 run · 같은 설정 · 입력은 이름 사상만)
    sub = [(r"model-ckpt\.qwen3-4b-instruct@", "model-ckpt.gemma-4-12b-it@"),
           (r"forgetting-probe\.qwen3-4b-instruct@", "forgetting-probe-gemma-4-12b-it@"),
           (r"\.qwen3-4b-instruct@", ".gemma-4-12b-it@"),
           (r"(?<!sft-mix-c)-qwen3-4b@", "-gemma-4-12b@")]
    def mapped(x):
        if isinstance(x, list):
            return [mapped(i) for i in x]
        for a_, b_ in sub:
            x = re.sub(a_, b_, x)
        return x
    for gs, qs in zip((*C_CHAIN, *C_EVAL, "sft_pre_gemma_c", "ev_gemma_sft_c"),
                      ("sft_c_seg1", "sft_c_seg2", "sft_c_seg3", "sft_c_final", "ev_c_seg1", "ev_c_seg2", "ev_c_seg3", "sft_pre_c", "ev_sft_c")):
        g, q = stages.get(gs), stages.get(qs)
        if not g or not q:
            probs.append(f"{gs}·{qs} 없음")
            continue
        if (g["tool"], g["command"]) != (q["tool"], q["command"]):
            probs.append(f"{gs}: 도구·명령이 {qs} 와 다름")
        gi = [r["id"] for r in g["runs"]]
        qi = [r["id"] if r["id"] != "qwen3-4b" else "it" for r in q["runs"]]
        if gi != qi:
            probs.append(f"{gs}: run {gi} ≠ {qs} {qi}")
            continue
        for gr, qr in zip(g["runs"], q["runs"]):
            if gr.get("params_from_config") != qr.get("params_from_config"):
                probs.append(f"{gs}/{gr['id']}: 설정 읽기가 {qs} 와 다름")
            expected = {k: mapped(v) for k, v in qr["consumes"].items()}
            actual = dict(gr["consumes"])
            # 모델별 판은 독립적으로 발행된다. 판의 일치와 반입본은 별도 시험에서 검사한다.
            for inputs in (expected, actual):
                if "probe" in inputs:
                    inputs["probe"] = inputs["probe"].partition("@")[0]
            if actual != expected:
                probs.append(f"{gs}/{gr['id']}: 입력이 {qs} 의 이름 사상과 다름")
    return probs


def test_gemma_runs_mirror_the_qwen_lora_and_c_chain_settings(stages):
    assert p_mirror(stages) == []


def test_gemma_negative_mirror(stages):
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_lora_gemma"]["runs"][0]["params_from_config"]["lr_peak"] = "cpt.training.lr_peak"
    assert p_mirror(bad)
    bad = copy.deepcopy(stages)
    bad["sft_gemma_c_seg2"]["runs"][3]["consumes"]["alarm_reference"][0] = "art://eval/a0-gen-watch-kmmlu-redux.qwen3-4b-instruct@approved"
    assert p_mirror(bad)
    bad = copy.deepcopy(stages)
    bad["ev_gemma_c_seg1"]["runs"].pop()
    assert p_mirror(bad)


# ── ③ 토크나이저 짝 · ④ 스위치 · ⑤ 망각 문항 ──────────────────────────────


def p_tokenizer_switch_probe(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    idx = outputs_index(stages)
    for s, r in runs(stages, CPT):
        c, at = r["consumes"], f"{s}/{r['id']}"
        pr = idx.get(parse(c["train"])[1])
        if pr is None or pr[0] != "blend_pilot":
            probs.append(f"{at}: 학습 자료는 시범 섞기(blend_pilot) 산출")
            continue
        tok = parse(pr[1]["consumes"]["tokenizer"])[1].removeprefix("model-tokenizer.")
        if tok != parse(c["init"])[1].removeprefix("model-ckpt."):
            probs.append(f"{at}: 섞기 토크나이저 {tok} ≠ init 모델 — tokenizer_line·BOS 접두 대조(edges.tokenizer_line·bos_prefix)에서 막힘")
    # ④ 지시 출발 사전학습과 그 하류는 스위치로만
    if cfg_get(cfg, SWITCH) is not False:
        probs.append(f"{SWITCH} 는 false 여야 함(BOS 회차 전)")
    for s, r in runs(stages, (*CPT, *SFT, *EV)):
        c = r.get("consumes") or {}
        model = c.get("init") or c.get("init_points") or c.get("model_native")
        gated = (s in CPT and c.get("init") == IT) or (model is not None and via_it_cpt(stages, model))
        if gated != (r.get("enabled_by") == SWITCH):
            probs.append(f"{s}/{r['id']}: 지시 출발 사전학습·그 하류만 enabled_by {SWITCH}")
    pm = {r["consumes"]["model"]: r["outputs"]["probe"] for r in stages[PROBE]["runs"]}
    if set(pm) != {BASE, IT}:
        probs.append(f"{PROBE}: run = 기반·지시 둘")
    expected = it_run(stages, IT_MAIN)["consumes"]["probe"]
    for stage, run in runs(stages, (*CPT, *SFT, IT_MAIN, IT_PILOT)):
        inputs = run["consumes"]
        if "probe" not in inputs:
            continue
        tool, name, version = parse(inputs["probe"])
        if tool != "eval" or name != pm.get(inputs["init"]) or not re.fullmatch(r"v[1-9][0-9]*", version):
            probs.append(f"{stage}/{run['id']}: probe 이름·판 불일치")
        elif inputs["init"] == BASE and version != "v1":
            probs.append(f"{stage}/{run['id']}: 기반 probe 판 불일치")
        elif inputs["init"] == IT and inputs["probe"] != expected:
            if stage not in ("sft_pre_gemma_c", *C_CHAIN) or version != "v1":
                probs.append(f"{stage}/{run['id']}: {version} ≠ {parse(expected)[2]}")
    return probs


def test_gemma_tokenizer_pairing_switch_and_probe_pins(stages, cfg):
    assert p_tokenizer_switch_probe(stages, cfg) == []


def test_gemma_negative_tokenizer_switch_probe(stages, cfg):
    known = set(p_tokenizer_switch_probe(stages, cfg))
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_lora_gemma"]["runs"][0]["consumes"]["train"] = "art://mix/blend-pilot-gemma-4-12b@approved"  # 기반 init 에 지시 판 섞기
    assert set(p_tokenizer_switch_probe(bad, cfg)) - known
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_lora_gemma"]["runs"][1].pop("enabled_by")
    assert set(p_tokenizer_switch_probe(bad, cfg)) - known
    bad = copy.deepcopy(stages)
    bad["sft_gemma_c_seg1"]["runs"][0]["consumes"]["probe"] = "art://eval/다른-문항@v2"
    assert set(p_tokenizer_switch_probe(bad, cfg)) - known


# ── ⑥ 점검 짝 · ⑦ 평가 덮음 · ⑧ 장비·이름·흐름 ────────────────────────────


def p_preflight_eval_names(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    idx = outputs_index(stages)
    for s, r in runs(stages, (*CPT, *SFT, *PILOT)):
        c, at = r.get("consumes") or {}, f"{s}/{r['id']}"
        if "preflight" not in c:
            if stages[s]["command"] != "preflight":
                probs.append(f"{at}: 학습 run 은 승인된 점검을 받음")
            continue
        _t, name, alias = parse(c["preflight"])
        pr = idx.get(name)
        if pr is None or alias != "approved" or stages[pr[0]]["command"] != "preflight":
            probs.append(f"{at}: 점검 {c['preflight']} — 점검 단계의 승인 산출이어야 함")
            continue
        pc = pr[1]["consumes"]
        data = c.get("train") or c.get("records")
        if (pc.get("train") or pc.get("records")) != data or lineage(stages, pc["init"]) != lineage(stages, c.get("init") or c["init_points"]):
            probs.append(f"{at}: 점검과 자료·계보가 다름(edges.preflight_same)")
    # 평가: 살아 있는 학습 산출(final·merged — 조각 point 는 C 평가)마다 묶음 다섯
    finals = {out: (s, r, role) for s, r in runs(stages, (*CPT, *SFT)) for role, out in (r.get("outputs") or {}).items()
              if role == "merged" or (role == "final" and stages[s]["tool"] == "sft")}
    seen: dict[str, set[str]] = {}
    for s, r in runs(stages, EV):
        c = r["consumes"]
        if any(x in str(c) for x in SEALED):
            probs.append(f"{s}/{r['id']}: 봉인·최종 묶음을 읽음")
        if "model_native" not in c:   # 〔LR-select 2026-11-29 — D2-0820〕 기반 모델 기준점 run(cpt.md §15.41 ②)만 model 을 읽음
            if not (s == "ev_gemma_lora_lr" and r["id"].startswith("base_lr0_watch_") and c.get("model") == BASE
                    and c.get("suite") in SUITES and "suite-tune" not in c["suite"]
                    and not any(k in (r.get("params_from_config") or {}) for k in GEN)):
                probs.append(f"{s}/{r['id']}: model 을 읽는 평가는 ev_gemma_lora_lr base_lr0_watch_*(기반 모델 · 감시 묶음 · 우도)만")
            continue
        m = parse(c["model_native"])[1]
        seen.setdefault(m, set()).add(c["suite"])
        pfc = r.get("params_from_config") or {}
        gen = all(pfc.get(k) == v for k, v in GEN.items())
        chat = m in idx and (stages[idx[m][0]]["tool"] == "sft" or lineage(stages, f"art://x/{m}@approved") == "it")
        if gen != chat:
            probs.append(f"{s}/{r['id']}: 채팅 틀 있는 산출 = 생성 채점, 기반 CPT = 우도")
        if not r["outputs"]["results"].endswith(f"-{SFX}"):
            probs.append(f"{s}/{r['id']}: 이름 끝 -{SFX}")
    for out in finals:
        if seen.get(out) != SUITES:
            probs.append(f"{out}: 평가 묶음 {sorted(seen.get(out, set()))} ≠ 다섯")
    for s, r in runs(stages, (PROBE, *CPT, *SFT)):
        for out in (r.get("outputs") or {}).values():
            if not (out.endswith(f"-{SFX}") or out.endswith(f"-{SFX}-it")):
                probs.append(f"{s}/{r['id']}: 이름 {out} 끝 -{SFX}")
    for s, r in runs(stages, ("cpt_pilot_lora_gemma",)):
        if (r.get("params_from_config") or {}).get("mfu_min_required") != "cpt.training.gemma_compare_mfu_min":
            probs.append(f"{s}/{r['id']}: Gemma 사전학습은 MFU 하한(D2-0563 ⑧)")
    uses = yaml.safe_load((REC / "flows" / "research.yaml").read_text(encoding="utf-8"))["uses"]
    probs += [f"흐름 research uses 에 {s} 없음" for s in ALL if s not in uses]
    return probs


def test_gemma_preflight_pairing_eval_cover_devices_names_flow(stages, cfg):
    assert p_preflight_eval_names(stages, cfg) == []


def test_gemma_negative_preflight_eval_names(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["sft_short_gemma_lora"]["runs"][0]["consumes"]["preflight"] = "art://sft/sft-preflight-c-gemma-4-12b@approved"
    assert p_preflight_eval_names(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["ev_gemma_sft"]["runs"].pop(0)
    assert p_preflight_eval_names(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["ev_gemma_cpt"]["runs"][0]["params_from_config"] |= GEN  # 기반 CPT 를 생성 채점
    assert p_preflight_eval_names(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["ev_gemma_sft"]["runs"][0]["consumes"]["suite"] = "art://pbench/suite-tune-pool-v0@approved"
    assert p_preflight_eval_names(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_lora_gemma"]["runs"][0]["params_from_config"].pop("mfu_min_required")
    assert p_preflight_eval_names(bad, cfg)


# ── ⑨ 첫 실험 비교표(D2-0724 ①) ───────────────────────────────────────────

POOL = "art://pbench/suite-tune-pool-v0@approved"


def p_first_experiment(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    fin = stages.get("ev_final_pool_gemma")
    if not fin:
        return ["단계 없음: ev_final_pool_gemma"]
    want = {"b0": "art://sft/sft-short-b0-lora-gemma-4-12b@approved", "loracpt": "art://sft/sft-short-loracpt-lorasft-gemma-4-12b@approved"}
    got = {r["id"]: r["consumes"].get("model_native") for r in fin["runs"]}
    if got != want:
        probs.append(f"ev_final_pool_gemma: run = b0·loracpt 끝 산출 둘(실험 전에 정한 조건 전부 — 505 로 고르지 않음) · 지금 {got}")
    for r in fin["runs"]:
        pfc = r.get("params_from_config") or {}
        if r["consumes"].get("suite") != POOL or any(pfc.get(k) != v for k, v in GEN.items()):
            probs.append(f"ev_final_pool_gemma/{r['id']}: 505 · 생성 채점(A0m 과 같은 잎)")
        if not r["outputs"]["results"].startswith("final-pool-"):
            probs.append(f"ev_final_pool_gemma/{r['id']}: 출력 접두 final-pool-")
    # 기준 = gemma-4-12b-it 그대로(A0m) — 측정 run 을 펼치는 목록에 있음
    if "gemma-4-12b-it" not in (cfg_get(cfg, "base_model.model_choice.measure_only") or []):
        probs.append("기준 gemma-4-12b-it 의 A0m 측정 run(a0m_*)이 레시피에서 사라짐(measure_only)")
    for s in ("a0m_gen_tune", "a0m_gen_tune_pool"):
        if s not in stages:
            probs.append(f"기준점 단계 없음: {s}")
    # 지점 꼴(D2-0728 ① — 0.1·0.2·0.4·0.8·1.6·3.2억 · 그 뒤 5억마다 · 끝) · 후보 규칙 · 성공 기준(상대 — D2-0728 ②)이 설정에 있음
    ck = cfg_get(cfg, "cpt.training.checkpoints") or {}
    if ck.get("eval_points_tokens") != [10_000_000, 20_000_000, 40_000_000, 80_000_000, 160_000_000, 320_000_000] or ck.get("eval_every_tokens_after") != 500_000_000:
        probs.append(f"cpt.training.checkpoints 가 D2-0728 지점 꼴이 아님: {ck}")
    rule = cfg_get(cfg, "cpt.gemma_lora.sft_candidate_rule") or {}
    if set(rule) != {"exam_delta_pp_max", "domain_ppl_rel_max", "consecutive_doublings"}:
        probs.append(f"cpt.gemma_lora.sft_candidate_rule 칸 셋(D2-0728 ①) — 지금 {sorted(rule)}")
    suc = cfg_get(cfg, "experiments.gemma_repro.success") or {}
    if set(suc) != {"exam_rel_gain_min", "general_rel_drop_max"} or not all(isinstance(v, float) and 0 < v < 1 for v in suc.values()):
        probs.append(f"experiments.gemma_repro.success = 상대 몫 둘(D2-0728 ②) — 지금 {suc}")
    r = next((r for r in stages["sft_short_gemma_lora"]["runs"] if r["id"] == "loracpt"), None)
    if r is None or r["consumes"].get("init") != "art://cpt/cpt-pilot-lora-base-merged-gemma-4-12b@approved":
        probs.append("loracpt 의 출발 = 기반 LoRA CPT 병합 산출")
    return probs


def test_gemma_first_experiment_comparison_table(stages, cfg):
    assert p_first_experiment(stages, cfg) == []


def test_gemma_negative_first_experiment(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["ev_final_pool_gemma"]["runs"].append({"id": "c", "consumes": {"suite": POOL, "model_native": "art://sft/sft-c-lr1-gemma-4-12b@approved"},
                                               "params_from_config": dict(GEN), "outputs": {"results": "final-pool-c-gemma-4-12b"}})   # 505 로 학습률 고르기
    assert p_first_experiment(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["ev_final_pool_gemma"]["runs"][0]["consumes"]["suite"] = "art://pbench/suite-tune-v0@approved"
    assert p_first_experiment(bad, cfg)
    c = copy.deepcopy(cfg)
    c["base_model"]["model_choice"]["measure_only"] = ["qwen3.5-9b"]
    assert p_first_experiment(stages, c)
    c = copy.deepcopy(cfg)
    c["experiments"]["gemma_repro"]["success"]["exam_rel_gain_min"] = 10   # 절대 점수로 적음
    assert p_first_experiment(stages, c)


# ── ⑩ 5% 파일럿 · 결정 조건 · cand 보류(SFT-contract 2026-11-29 — 사람 결정 D2-0826 ③⑤ · sft.md §42.5·§42.6) ─────────────

A0M_299 = "art://eval/a0-gen-tune.gemma-4-12b-it@approved"
PILOT_IN = ("pilot_model", "pilot_results", "reference_results")


def p_pilot(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    pil = {r["id"]: r for r in stages.get(PILOT[0], {}).get("runs", [])}
    evs = {r["consumes"].get("model_native"): r for r in stages.get(PILOT_EV[0], {}).get("runs", [])}
    mains = {r["id"]: r for r in stages["sft_short_gemma_lora"]["runs"]}
    if set(mains) != {"b0", "loracpt"}:
        probs.append(f"sft_short_gemma_lora run = b0·loracpt 둘(D2-0826 ⑤ — cand 는 첫 판정 뒤) · 지금 {sorted(mains)}")
    if set(pil) != set(mains):
        probs.append(f"{PILOT[0]}: run {sorted(pil)} ≠ 본 run {sorted(mains)}(출발점마다 파일럿 하나)")
    for rid, m in mains.items():
        p = pil.get(rid)
        if p is None:
            continue
        mc, pc = dict(m["consumes"]), dict(p["consumes"])
        got = {k: mc.pop(k, None) for k in PILOT_IN}
        if pc != mc:
            probs.append(f"{PILOT[0]}/{rid}: 입력(자료·출발·틀 출처·점검)이 본 run 과 다름(edges.pilot_same)")
        mp, pp = dict(m.get("params_from_config") or {}), dict(p.get("params_from_config") or {})
        if mp.pop("save_epoch", None) != "sft.gemma_lora.save_epoch":   # 〔A2 — §42.22 ②〕 본 run(train-keep)만 · 대조 열쇠(pilot_digest) 밖
            probs.append(f"{rid}: 본 run save_epoch ← sft.gemma_lora.save_epoch(파일럿은 train 그대로)")
        if mp.pop("pilot_gate", None) != "sft.alarm.base_start_pilot":
            probs.append(f"sft_short_gemma_lora/{rid}: pilot_gate ← sft.alarm.base_start_pilot")
        if mp.pop("records_share", None) != "sft.gemma_lora.records_share" or pp.pop("records_share", None) != "sft.alarm.pilot_share":
            probs.append(f"{rid}: 몫 = 본 sft.gemma_lora.records_share · 파일럿 sft.alarm.pilot_share")
        if mp != pp:
            probs.append(f"{PILOT[0]}/{rid}: 몫 밖 설정 읽기가 본 run 과 다름 {sorted(k for k in set(mp) | set(pp) if mp.get(k) != pp.get(k))}(pilot_digest)")
        fin = p["outputs"]["final"]
        if got["pilot_model"] != f"art://sft/{fin}@approved":
            probs.append(f"sft_short_gemma_lora/{rid}: pilot_model = 제 파일럿 final({fin})")
        ev = evs.get(f"art://sft/{fin}@approved")
        if ev is None:
            probs.append(f"{PILOT_EV[0]}: 파일럿 {fin} 채점 run 없음")
            continue
        epfc = ev.get("params_from_config") or {}
        if ev["consumes"].get("suite") != "art://pbench/suite-tune-v0@approved" or any(epfc.get(k) != v for k, v in GEN.items()):
            probs.append(f"{PILOT_EV[0]}/{ev['id']}: 개발 기출 299 · 생성 채점(A0m 과 같은 잎) — 505 는 최종 비교 몫")
        if got["pilot_results"] != [f"art://eval/{ev['outputs']['results']}@approved"]:
            probs.append(f"sft_short_gemma_lora/{rid}: pilot_results = 제 파일럿 채점 하나")
        if got["reference_results"] != [A0M_299]:
            probs.append(f"sft_short_gemma_lora/{rid}: reference_results = A0m 지시 그대로 299({A0M_299} — edges.reference_is_pair)")
    for s, r in runs(stages, ("sft_pre_gemma_lora", "sft_short_gemma_lora", *PILOT)):
        if (r.get("params_from_config") or {}).get("kernel_determinism") != SKD["kernel_determinism"]:
            probs.append(f"{s}/{r['id']}: kernel_determinism ← {SKD['kernel_determinism']}(점검·파일럿·본 run 같은 잎 — edges.preflight_same)")
    for s, r in runs(stages, (*SFT,)):
        if s not in EXP8 and "kernel_determinism" in (r.get("params_from_config") or {}):
            probs.append(f"{s}/{r['id']}: 한 장 run 에 kernel_determinism(tolerance 면 param_invalid)")
    if cfg_get(cfg, SKD["kernel_determinism"]) not in ("bitwise", "tolerance"):
        probs.append(f"{SKD['kernel_determinism']} = bitwise | tolerance")
    return probs


def test_gemma_pilot_and_kernel_determinism_wiring(stages, cfg):
    assert p_pilot(stages, cfg) == []


def test_gemma_negative_pilot(stages, cfg):
    bad = copy.deepcopy(stages)
    bad[PILOT[0]]["runs"][0]["params_from_config"]["lr"] = "sft.training.lr"   # 파일럿만 다른 학습률
    assert p_pilot(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_short_gemma_lora"]["runs"][0]["params_from_config"].pop("pilot_gate")
    assert p_pilot(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_short_gemma_lora"]["runs"][1]["consumes"]["pilot_model"] = bad["sft_short_gemma_lora"]["runs"][0]["consumes"]["pilot_model"]   # 남의 파일럿
    assert p_pilot(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_short_gemma_lora"]["runs"][0]["consumes"]["reference_results"] = ["art://eval/a0-gen-tune-pool.gemma-4-12b-it@approved"]   # 505 로 견줌
    assert p_pilot(bad, cfg)
    bad = copy.deepcopy(stages)
    bad[PILOT[0]]["runs"][0]["params_from_config"].pop("kernel_determinism")
    assert p_pilot(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_gemma_c_seg1"]["runs"][0]["params_from_config"]["kernel_determinism"] = SKD["kernel_determinism"]   # 한 장 C 사슬
    assert p_pilot(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_short_gemma_lora"]["runs"].append(copy.deepcopy(bad["sft_short_gemma_lora"]["runs"][0]) | {"id": "cand"})   # cand 를 첫 실험에
    assert p_pilot(bad, cfg)


# ── ⑪ 판정 스크립트가 레시피에서 읽는 이름 규약(SFT-contract 재시작 회차 2026-11-30 — sft.md §42.11 · §42.17 · §42.18 ③) ─────────────
#   scripts/ops/judge_gemma_repro.py 는 갈래 → 산출 이름 표를 복제하지 않고 레시피에서 읽음: 지시학습 끝 = sft_short_gemma_lora run <a> ·
#   505 = ev_final_pool_gemma run <a> · 299 = ev_gemma_sft run <a>_tune · 감시 = ev_gemma_sft run <a>_watch_<w> · 기준 = a0m_gen_tune(_pool)·a0m_gen_watch_<w>.

WATCH_IDS = ("kmmlu_redux", "kmmlu_pro", "haerae", "mmlu_pro")


def p_judge_names(stages: dict) -> list[str]:
    probs: list[str] = []
    arms = {r["id"]: f"art://sft/{r['outputs']['final']}@approved" for r in stages["sft_short_gemma_lora"]["runs"]}
    evs = {r["id"]: r for r in stages["ev_gemma_sft"]["runs"]}
    pool = {r["id"]: r for r in stages["ev_final_pool_gemma"]["runs"]}
    for a, fin in arms.items():
        want = {f"{a}_tune": "art://pbench/suite-tune-v0@approved",
                **{f"{a}_watch_{w}": f"art://eval/watch-suite-{w.replace('_', '-')}@approved" for w in WATCH_IDS}}
        for rid, suite in want.items():
            r = evs.get(rid)
            if r is None:
                probs.append(f"ev_gemma_sft: run {rid} 없음(판정 스크립트 이름 규약)")
                continue
            if r["consumes"].get("model_native") != fin or r["consumes"].get("suite") != suite:
                probs.append(f"ev_gemma_sft/{rid}: 모델 {fin} · 묶음 {suite} 여야 함")
            if any((r.get("params_from_config") or {}).get(k) != v for k, v in GEN.items()):
                probs.append(f"ev_gemma_sft/{rid}: 생성 채점(A0m 과 같은 잎 — evcond-1)")
        if pool.get(a, {}).get("consumes", {}).get("model_native") != fin:
            probs.append(f"ev_final_pool_gemma: run {a} 의 모델 = {fin}")
    for s in ("a0m_gen_tune", "a0m_gen_tune_pool", *(f"a0m_gen_watch_{w}" for w in WATCH_IDS)):
        if s not in stages:
            probs.append(f"기준 단계 없음: {s}(판정 스크립트가 읽음)")
    return probs


def test_gemma_judge_script_name_convention(stages):
    assert p_judge_names(stages) == []


def test_gemma_negative_judge_names(stages):
    bad = copy.deepcopy(stages)
    r = next(r for r in bad["ev_gemma_sft"]["runs"] if r["id"] == "b0_watch_haerae")
    r["id"] = "b0_watch_hae_rae"   # 이름 규약 깨짐
    assert p_judge_names(bad)
    bad = copy.deepcopy(stages)
    r = next(r for r in bad["ev_gemma_sft"]["runs"] if r["id"] == "loracpt_tune")
    r["consumes"]["model_native"] = "art://sft/sft-short-b0-lora-gemma-4-12b@approved"   # 남의 모델
    assert p_judge_names(bad)
    bad = copy.deepcopy(stages)
    bad.pop("a0m_gen_watch_mmlu_pro")
    assert p_judge_names(bad)

def it_run(stages, stage):
    run, = (r for r in stages[stage]["runs"] if r["id"] == "it")
    return run


def test_gemma_it_probe_manifest(stages):
    ref = it_run(stages, IT_MAIN)["consumes"]["probe"]
    assert it_run(stages, IT_PILOT)["consumes"]["probe"] == ref
    tool, name, version = parse(ref)
    assert (tool, name) == ("eval", "forgetting-probe-gemma-4-12b-it")
    assert re.fullmatch(r"v[1-9][0-9]*", version)
    directory = ROOT / "output" / tool / name
    versions = [json.loads(line) for line in (directory / "_versions.jsonl").read_text().splitlines()]
    cid, = (entry["content_id"] for entry in versions if entry["version"] == int(version[1:]))
    manifest = json.loads((directory / cid.split(":")[-1][:12] / "manifest.json").read_text())
    aliases = json.loads((ROOT / "output/ckpt/model-ckpt.gemma-4-12b-it/_aliases.json").read_text())
    current, = (a["content_id"] for a in aliases["aliases"] if a["alias"] == "gate_passed" and not a["revoked"])
    assert manifest["content_id"] == cid
    assert [p["content_id"] for p in manifest["parents"] if p["role"] == "model"] == [current]


@pytest.mark.parametrize(("stage", "rid"), [("sft_pre_gemma_c", "it")] + [
    (stage, f"lr{i}") for stage in C_CHAIN for i in range(1, 6)
])
def test_gemma_c_probe_version(stages, stage, rid):
    run = next(r for r in stages[stage]["runs"] if r["id"] == rid)
    assert run["consumes"]["probe"] == it_run(stages, IT_MAIN)["consumes"]["probe"]


def check_it_wiring(stages):
    pre = it_run(stages, "sft_pre_gemma_lora")
    report = "sft-preflight-lora-it-gemma-4-12b"
    assert pre["outputs"]["report"] == report
    pilot, main = (it_run(stages, stage) for stage in (IT_PILOT, IT_MAIN))
    for run in (pre, pilot, main):
        assert run["consumes"]["init"] == IT
        assert "chat_source" not in run["consumes"]
    for run in (pilot, main):
        assert run["consumes"]["preflight"] == f"art://sft/{report}@approved"
    assert not {"pilot_model", "pilot_results", "reference_results"}.intersection(main["consumes"])
    assert "pilot_gate" not in main["params_from_config"]
    assert main["outputs"]["trace"] == f"sft-short-it-lora-trace-{SFX}"
    suites = {"tune": "art://pbench/suite-tune-v0@approved"}
    suites.update({f"watch_{w}": f"art://eval/watch-suite-{w.replace('_', '-')}@approved" for w in WATCH_IDS})
    for stage, model, prefix in (
        ("ev_sft_pilot5_it_gemma", pilot["outputs"]["final"], "pilot5-it-lora"),
        ("ev_sft_point_it_gemma", main["outputs"]["epoch_point"], "sft-short-it-lora-ep1"),
        ("ev_gemma_sft_it", main["outputs"]["final"], "sft-short-it-lora"),
    ):
        expected_model = ("sft-" if stage == "ev_sft_pilot5_it_gemma" else "") + prefix
        assert model == f"{expected_model}-{SFX}"
        rows = stages[stage]["runs"]
        assert sorted(r["id"] for r in rows) == sorted(f"it_{label}" for label in suites)
        for row in rows:
            label = row["id"].removeprefix("it_")
            assert row["consumes"]["model_native"] == f"art://sft/{model}@approved"
            assert row["consumes"]["suite"] == suites[label]
            assert row["outputs"]["results"] == f"ev-{prefix}-{label.replace('_', '-')}-{SFX}"


def test_gemma_it_wiring(stages):
    check_it_wiring(stages)


def test_gemma_negative_it_wiring(stages):
    bad = copy.deepcopy(stages)
    it_run(bad, IT_MAIN)["consumes"]["pilot_model"] = it_run(bad, IT_MAIN)["consumes"]["init"]
    with pytest.raises(AssertionError, match="pilot_model"):
        check_it_wiring(bad)
