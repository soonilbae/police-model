# SPDX-License-Identifier: Apache-2.0
"""Gemma-4-12B LoRA 탐색 배선(사람 결정 D2-0710 ① — 설계 docs/design/qwen3-4b-current-server.md §14)의 레시피 시험.

저장소의 레시피·설정만 읽는다(output/·GPU 없음). 검사마다 「문제 목록」 함수 — 진짜 레시피 = 빈 목록 · 망가뜨린 사본 = 비지 않음(음성 대조).
① 파라미터: cpt·sft·eval 파라미터 모델(extra 거부)과 명령 적합·입력 조합을 지남. 비어도 되는 값은 사람 값 둘(cpt.decay_floor = probe · sft.gemma_lora.instruct_lineage_lr = null)뿐.
② 거울: Gemma run 의 설정 읽기 = 짝 Qwen run 과 같음(허용 차이 칸만 — 사전학습의 seq_start_bos 키·MFU 하한) · C 사슬은 Qwen C 사슬과 같은 run·같은 설정.
③ 토크나이저 짝: 사전학습 run 의 섞기를 낸 blend run 의 토크나이저 = init 과 같은 모델(기반 ↔ gemma-4-12b · 지시 ↔ gemma-4-12b-it — tokenizer_line·BOS 접두가 다름).
④ 스위치: 지시 출발 사전학습과 그 하류(지시→CPT→SFT·평가)는 experiments.gemma_lora.it_start 로만 켜짐(지금 false — BOS 회차 전).
⑤ 망각 문항: Gemma 학습 run 의 probe = forgetting_probe_gemma 의 같은 init run 산출 @v1(모든 참조가 같은 판).
⑥ 점검 짝 · ⑦ 평가 덮음(생성 = 채팅 틀 있는 산출, 우도 = 기반 CPT) · ⑧ 장비(LoRA 한 장·MFU 하한)·이름(-gemma-4-12b)·흐름.
"""

from __future__ import annotations

import copy
import hashlib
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
CPT = {"cpt_preflight_gemma_lora": "preflight", "cpt_pilot_lora_gemma": "pretrain"}
C_CHAIN = ("sft_gemma_c_seg1", "sft_gemma_c_seg2", "sft_gemma_c_seg3", "sft_gemma_c_final")
C_EVAL = ("ev_gemma_c_seg1", "ev_gemma_c_seg2", "ev_gemma_c_seg3")
SFT = ("sft_pre_gemma_lora", "sft_pre_gemma_c", *C_CHAIN, "sft_short_gemma_lora", "sft_short_gemma_cptit")
EV = (*C_EVAL, "ev_gemma_cpt", "ev_gemma_sft", "ev_gemma_sft_c")
PROBE = "forgetting_probe_gemma"
ALL = (PROBE, *CPT, *SFT, *EV)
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
    "cpt_preflight_gemma_lora": {"seq_start_bos": "cpt.gemma_lora.seq_start_bos"},
    "cpt_pilot_lora_gemma": {"seq_start_bos": "cpt.gemma_lora.seq_start_bos", "mfu_min_required": "cpt.training.gemma_compare_mfu_min"},
}
HUMAN_PENDING = {"cpt.decay_floor": "probe", "sft.gemma_lora.instruct_lineage_lr": None}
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
        if lr_missing:
            probs.append(f"{at}: 정점 학습률 빔 — {lr_missing}")
        if fl_missing and not (pfc.get("decay_floor") in HUMAN_PENDING and cfg_get(cfg, pfc["decay_floor"]) == HUMAN_PENDING[pfc["decay_floor"]]):
            probs.append(f"{at}: 바닥 빔 — {fl_missing}")
        if p.seq_start_bos is None:
            probs.append(f"{at}: seq_start_bos 빔 — Gemma 섞기는 BOS 접두가 있어 점검부터 param_value_missing")
        if p.num_gpus != 1:
            probs.append(f"{at}: LoRA 한 장(num_gpus 를 싣지 않음)")
    for s, r in runs(stages, SFT):
        at, cmd = f"{s}/{r['id']}", stages[s]["command"]
        try:
            p = SftParams.model_validate(raw_params(r, cfg))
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
        if p.num_gpus != 1:
            probs.append(f"{at}: LoRA 한 장")
    for s, r in runs(stages, (PROBE, *EV)):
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
    bad["cpt_pilot_lora_gemma"]["runs"][0]["params_from_config"]["num_gpus"] = "compute.gpus"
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
           (r"forgetting-probe\.qwen3-4b-instruct@v1", "forgetting-probe-gemma-4-12b-it@v1"),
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
            if gr.get("consumes") != {k: mapped(v) for k, v in (qr.get("consumes") or {}).items()}:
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
    # ⑤ probe = 같은 init 의 forgetting_probe_gemma 산출 @v1
    pm = {r["consumes"]["model"]: r["outputs"]["probe"] for r in stages.get(PROBE, {}).get("runs", [])}
    if set(pm) != {BASE, IT}:
        probs.append(f"{PROBE}: run = 기반·지시 둘")
    for s, r in runs(stages, (*CPT, *SFT)):
        c = r.get("consumes") or {}
        if "probe" in c:
            want = f"art://eval/{pm.get(c['init'])}@v1"
            if c["probe"] != want:
                probs.append(f"{s}/{r['id']}: probe {c['probe']} ≠ {want}(같은 init · 판 고정)")
    return probs


def test_gemma_tokenizer_pairing_switch_and_probe_pins(stages, cfg):
    assert p_tokenizer_switch_probe(stages, cfg) == []


def test_gemma_negative_tokenizer_switch_probe(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_lora_gemma"]["runs"][0]["consumes"]["train"] = "art://mix/blend-pilot-gemma-4-12b@approved"  # 기반 init 에 지시 판 섞기
    assert p_tokenizer_switch_probe(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_lora_gemma"]["runs"][1].pop("enabled_by")
    assert p_tokenizer_switch_probe(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_gemma_c_seg1"]["runs"][0]["consumes"]["probe"] = "art://eval/forgetting-probe-gemma-4-12b-it@v2"
    assert p_tokenizer_switch_probe(bad, cfg)


# ── ⑥ 점검 짝 · ⑦ 평가 덮음 · ⑧ 장비·이름·흐름 ────────────────────────────


def p_preflight_eval_names(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    idx = outputs_index(stages)
    for s, r in runs(stages, (*CPT, *SFT)):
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
