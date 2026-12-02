# SPDX-License-Identifier: Apache-2.0
"""주 모델 Gemma-4-12B full 경로 배선(사람 결정 D2-0716 ① — 설계 docs/design/qwen3-4b-current-server.md §15)의 레시피 시험.

저장소의 레시피·설정만 읽는다(output/·GPU 없음). 검사마다 「문제 목록」 함수 — 진짜 레시피 = 빈 목록 · 망가뜨린 사본 = 비지 않음(음성 대조).
① 파라미터: cpt·sft·eval 파라미터 모델(extra 거부)과 명령 적합·입력 조합을 지남 · 전체 학습(training_method full · num_gpus ← compute.gpus).
   비어도 되는 값은 사람 값 셋(cpt.gemma_full.lr_peak = null · cpt.decay_floor = probe · sft.gemma_full.instruct_lineage_lr = null)뿐.
② 거울: Gemma run 의 설정 읽기 = 짝 Qwen 전체 학습 run 과 같음(허용 차이 칸만) · G1 조각 사슬 = Qwen CF 사슬의 이름 사상.
③ 토크나이저 짝: 사전학습 run 의 섞기를 낸 blend run 의 토크나이저 = init 과 같은 모델 · 시범 단계는 blend_pilot, 탐침·본은 blend_main ·
   blend_main 의 기반 판 run = 지시 판 run 과 토크나이저·산출 이름만 다름.
④ 스위치: 지시 출발 사전학습과 그 하류는 experiments.gemma_lora.it_start 로만 켜짐(지시 판 BOS 고침 전 false).
⑤ 망각 문항: Gemma 학습 run 의 probe = forgetting_probe_gemma 의 같은 init run 산출 판(LoRA 탐색과 같은 문항).
⑥ 점검 짝 · ⑦ 평가 덮음(생성 = 채팅 틀 있는 산출, 우도 = 기반 CPT) · ⑧ 이름(-gemma-4-12b)·MFU 하한·흐름·산출 이름 유일.
⑨ 설정: primary = gemma-4-12b · 짝·배포 출발 = gemma-4-12b-it · 학습 후보(candidates)에 듦(문서 끝 표지 선언) · Qwen 4B 사슬의 망각 문항 run 이 남음.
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
CPT = {"cpt_preflight_pilot_gemma": "preflight", "cpt_preflight_main_gemma": "preflight", "cpt_lr_probe_gemma": "train",
       "cpt_pilot_full_gemma": "pretrain", "cpt_main_gemma": "pretrain"}
PILOT = ("cpt_preflight_pilot_gemma", "cpt_pilot_full_gemma")
CF_CHAIN = ("sft_gemma_cf_seg1", "sft_gemma_cf_seg2", "sft_gemma_cf_seg3", "sft_gemma_cf_final")
CF_EVAL = ("ev_gemma_cf_seg1", "ev_gemma_cf_seg2", "ev_gemma_cf_seg3")
SFT = ("sft_pre_gemma_cf", *CF_CHAIN, "sft_pre_gemma_full", "sft_short_gemma_full", "sft_gemma_itcpt_full")
EV = (*CF_EVAL, "ev_gemma_sft_cf", "ev_gemma_full_lr", "ev_gemma_full_cpt", "ev_gemma_full_sft")
PROBE = "forgetting_probe_gemma"
ALL = (*CPT, *SFT, *EV)
# 짝 Qwen run(설정 읽기 거울) — (Gemma 단계, Gemma run) → (Qwen 단계, Qwen run)
MIRROR = {
    **{("cpt_preflight_pilot_gemma", s): ("cpt_preflight_pilot", "qwen3-4b") for s in ("base", "it")},
    **{("cpt_preflight_main_gemma", s): ("cpt_preflight_main", "qwen3-4b") for s in ("base", "it")},
    **{("cpt_lr_probe_gemma", f"{s}_lr{n}"): ("cpt_lr_probe", f"lr_probe_{n}") for s in ("base", "it") for n in (1, 2, 3)},
    **{("cpt_pilot_full_gemma", s): ("cpt_pilot_full_s2", "qwen3-4b") for s in ("base", "it")},
    **{("cpt_main_gemma", s): ("cpt_main", "qwen3-4b") for s in ("base", "it")},
    ("sft_pre_gemma_full", "base"): ("sft_pre_full", "qwen3-4b"),
    ("sft_short_gemma_full", "b0"): ("sft_short_b0_full", "s1"),
    ("sft_short_gemma_full", "fullcpt"): ("sft_short_fullcpt_fullsft", "s2"),
    **{("sft_gemma_itcpt_full", k): ("sft_short_gemma_cptit", "cptit") for k in ("pilot", "main")},
}
BOS = {"seq_start_bos": "cpt.gemma_lora.seq_start_bos"}
LR = {"lr_peak": "cpt.gemma_full.lr_peak"}
MFU = {"mfu_min_required": "cpt.training.gemma_compare_mfu_min"}
KD = {"kernel_determinism": "cpt.training.kernel_determinism"}   # 〔TP-wiring — cpt.md §15.40 ④〕 여러 장 Gemma 사슬만(Qwen 거울은 싣지 않음)
# 거울에서 Gemma 쪽만 다른 칸(키 → 값 · None = Gemma 쪽에 없음)
MIRROR_DIFF = {
    "cpt_preflight_pilot_gemma": {**BOS, **KD}, "cpt_preflight_main_gemma": {**BOS, **KD}, "cpt_lr_probe_gemma": {**BOS, **KD},
    "cpt_pilot_full_gemma": {**BOS, **LR, **MFU, **KD, "schedule": "cpt.training.schedule"},   # 시드 하나(첫 시드 일정 — Qwen s2 는 둘째 시드 사본)
    "cpt_main_gemma": {**BOS, **LR, **MFU, **KD},
    ("sft_short_gemma_full", "fullcpt"): {"seed": "cpt.training.schedule.seed"},
    "sft_gemma_itcpt_full": {"training_method": "sft.instruct_start.full_arm.training_method", "num_gpus": "compute.gpus",
                             "lr": "sft.gemma_full.instruct_lineage_lr", "lora": None},
}
HUMAN_PENDING = {"cpt.gemma_full.lr_peak": None, "cpt.decay_floor": "probe", "sft.gemma_full.instruct_lineage_lr": None}
SUITES = {"art://pbench/suite-tune-v0@approved", *(f"art://eval/watch-suite-{w}@approved" for w in ("kmmlu-redux", "kmmlu-pro", "haerae", "mmlu-pro"))}
GEN = {"scoring": "eval.generation.scoring", "engine": "eval.generation.engine", "thinking": "eval.generation.thinking"}
SEALED = ("suite-final-heldout", "suite-final-aux", "suite-tune-pool-v0", "held-")
QWEN_CF = ("sft_cf_seg1", "sft_cf_seg2", "sft_cf_seg3", "sft_cf_final", "ev_cf_seg1", "ev_cf_seg2", "ev_cf_seg3", "sft_pre_cf", "ev_sft_cf")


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
    if ref == BASE:
        return "base"
    if ref == IT:
        return "it"
    pr = outputs_index(stages).get(parse(ref)[1])
    assert pr, ref
    c = pr[1].get("consumes") or {}
    return lineage(stages, c.get("init") or c["init_points"])


def via_it_cpt(stages: dict, ref: str) -> bool:
    """체크포인트 참조가 지시 출발 사전학습을 거쳐 왔는가."""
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
    probs = [f"단계 없음: {s}" for s in (*ALL, PROBE) if s not in stages]
    gpus = cfg_get(cfg, "compute.gpus")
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
        if lr_missing and not (pfc.get("lr_peak") in HUMAN_PENDING and cfg_get(cfg, pfc["lr_peak"]) == HUMAN_PENDING[pfc["lr_peak"]]):
            probs.append(f"{at}: 정점 학습률 빔(사람 값 자리 밖) — {lr_missing}")
        if fl_missing and not (pfc.get("decay_floor") in HUMAN_PENDING and cfg_get(cfg, pfc["decay_floor"]) == HUMAN_PENDING[pfc["decay_floor"]]):
            probs.append(f"{at}: 바닥 빔 — {fl_missing}")
        if p.seq_start_bos is None:
            probs.append(f"{at}: seq_start_bos 빔 — Gemma 섞기는 BOS 접두가 있어 점검부터 param_value_missing")
        if p.training_method != "full" or p.num_gpus != gpus:
            probs.append(f"{at}: 전체 학습 {gpus} 장(training_method full · num_gpus ← compute.gpus) — 지금 {p.training_method}·{p.num_gpus}")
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
        plan.init_meta = {"init": {"mode": "pretrained" if c.get("init") == IT else "continued"}}   # LoRA 탐색 시험과 같은 꼴
        SC._command_fit(plan, p, cmd)
        SC._inputs_s4(plan, p, cmd)
        probs += [f"{at}: {f.item} {f.error} — {f.message}" for f in plan.failures]
        if (why := SC.lora_pair_problem(p)) is not None:
            probs.append(f"{at}: {why}")
        if lin == "base" and c.get("chat_source") != IT:
            probs.append(f"{at}: 기반 계보는 틀 출처(chat_source = Gemma 지시)가 필요(edges.chat_source_required)")
        if lin == "it" and "chat_source" in c:
            probs.append(f"{at}: 지시 계보는 틀 출처를 받지 않음(틀이 두 곳에서 오지 않게)")
        lr_key = (r.get("params_from_config") or {}).get("lr")
        if p.lr is None and not (lr_key in HUMAN_PENDING and cfg_get(cfg, lr_key) is None):
            probs.append(f"{at}: 학습률 빔(사람 값 자리 밖)")
        if p.training_method != "full" or p.num_gpus != gpus:
            probs.append(f"{at}: 전체 학습 {gpus} 장 — 지금 {p.training_method}·{p.num_gpus}")
    for s, r in runs(stages, EV):
        at = f"{s}/{r['id']}"
        try:
            p = EvalParams.model_validate(raw_params(r, cfg))
        except Exception as e:  # noqa: BLE001
            probs.append(f"{at}: eval 파라미터 모델 거부 — {e}")
            continue
        if p.suite is None or (p.model is None) == (p.model_native is None) or p.position is None:
            probs.append(f"{at}: evaluate 는 suite·position 과 model·model_native 가운데 정확히 하나")
    return probs


def test_gemma_full_params_pass_the_tool_models_and_only_human_values_are_pending(stages, cfg):
    assert p_params(stages, cfg) == []


def test_gemma_full_negative_params(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["cpt_main_gemma"]["runs"][0]["params_from_config"].pop("num_gpus")   # 한 장
    assert p_params(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_full_gemma"]["runs"][0]["params_from_config"]["seq_start_bos"] = "cpt.training.seq_start_bos"   # Qwen 키(null)
    assert p_params(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_short_gemma_full"]["runs"][0]["consumes"].pop("chat_source")
    assert p_params(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_gemma_itcpt_full"]["runs"][0]["consumes"]["chat_source"] = IT
    assert p_params(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_short_gemma_full"]["runs"][0]["params_from_config"]["lr"] = "sft.gemma_full.instruct_lineage_lr"   # 사람 값 자리를 다른 run 이
    bad["sft_short_gemma_full"]["runs"][0]["consumes"]["probe"] = "art://eval/forgetting-probe-gemma-4-12b@v1"   # 기반 출발에 probe
    assert p_params(bad, cfg)
    c = copy.deepcopy(cfg)
    c["sft"]["instruct_start"]["full_arm"]["training_method"] = "lora"
    assert p_params(stages, c)


# ── ② 거울 ───────────────────────────────────────────────────────────────

SUB = [(r"model-ckpt\.qwen3-4b-instruct@", "model-ckpt.gemma-4-12b-it@"),
       (r"forgetting-probe\.qwen3-4b-instruct@v1", "forgetting-probe-gemma-4-12b-it@v2"),
       (r"\.qwen3-4b-instruct@", ".gemma-4-12b-it@"),
       (r"(?<!sft-mix-c)(?<!sft-mix)-qwen3-4b@", "-gemma-4-12b@")]


def mapped(x):
    if isinstance(x, list):
        return [mapped(i) for i in x]
    for a, b in SUB:
        x = re.sub(a, b, x)
    return x


def p_mirror(stages: dict) -> list[str]:
    probs: list[str] = []
    for (gs, gr), (qs, qr) in MIRROR.items():
        g = next((r for r in stages.get(gs, {}).get("runs", []) if r["id"] == gr), None)
        q = next((r for r in stages.get(qs, {}).get("runs", []) if r["id"] == qr), None)
        if g is None or q is None:
            probs.append(f"{gs}/{gr} 또는 {qs}/{qr} 없음")
            continue
        a, b = dict(g.get("params_from_config") or {}), dict(q.get("params_from_config") or {})
        want = {**MIRROR_DIFF.get(gs, {}), **MIRROR_DIFF.get((gs, gr), {})}
        for k, v in want.items():
            if a.pop(k, None) != v:
                probs.append(f"{gs}/{gr}: {k} ← {v}")
            b.pop(k, None)
        if a != b:
            probs.append(f"{gs}/{gr}: 설정 읽기가 {qs}/{qr} 와 다름 {sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))}")
    # G1 = Qwen CF 사슬(같은 run · 같은 설정 · 입력은 이름 사상만 · 산출 이름 끝만 다름)
    for gs, qs in zip((*CF_CHAIN, *CF_EVAL, "sft_pre_gemma_cf", "ev_gemma_sft_cf"), QWEN_CF):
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
            if gr.get("outputs") != {k: re.sub(r"-qwen3-4b$", f"-{SFX}", v) for k, v in (qr.get("outputs") or {}).items()}:
                probs.append(f"{gs}/{gr['id']}: 산출 이름이 {qs} 의 이름 사상과 다름")
    return probs


def test_gemma_full_runs_mirror_the_qwen_full_runs_and_cf_chain(stages):
    assert p_mirror(stages) == []


def test_gemma_full_negative_mirror(stages):
    bad = copy.deepcopy(stages)
    bad["cpt_main_gemma"]["runs"][1]["params_from_config"]["lr_peak"] = "cpt.training.lr_peak"   # Qwen 정점(사람 값을 함께 쓰면 Qwen run 열쇠가 묶임)
    assert p_mirror(bad)
    bad = copy.deepcopy(stages)
    bad["sft_gemma_cf_seg2"]["runs"][1]["consumes"]["alarm_reference"] = ["art://eval/a0-gen-watch-kmmlu-redux.qwen3-4b-instruct@approved"]
    assert p_mirror(bad)
    bad = copy.deepcopy(stages)
    bad["ev_gemma_cf_seg1"]["runs"].pop()
    assert p_mirror(bad)
    bad = copy.deepcopy(stages)
    bad["sft_gemma_itcpt_full"]["runs"][0]["params_from_config"]["lora"] = "sft.instruct_start.adapter"
    assert p_mirror(bad)


# ── ③ 토크나이저 짝 · ④ 스위치 · ⑤ 망각 문항 ──────────────────────────────


def blend_twin_problems(stages: dict) -> list[str]:
    """blend_main 의 기반 판 run = 지시 판 run 과 토크나이저·산출 이름만 다름(blend_pilot 의 같은 run 과 같은 꼴)."""
    probs: list[str] = []
    for b in ("blend_main", "blend_pilot"):
        rr = {r["id"]: r for r in stages[b]["runs"]}
        it, base = rr.get("gemma-4-12b"), rr.get("gemma-4-12b-base")
        if it is None or base is None:
            probs.append(f"{b}: run gemma-4-12b·gemma-4-12b-base 둘이 있어야 함")
            continue
        a, c = copy.deepcopy(it), copy.deepcopy(base)
        if c["consumes"].pop("tokenizer") != "art://ckpt/model-tokenizer.gemma-4-12b@gate_passed":
            probs.append(f"{b}/gemma-4-12b-base: 토크나이저 = 기반 판")
        a["consumes"].pop("tokenizer")
        if c["outputs"] != {k: f"{v}-base" for k, v in a["outputs"].items()}:
            probs.append(f"{b}/gemma-4-12b-base: 산출 이름 = 지시 판 이름 + -base")
        for k in ("id", "outputs"):
            a.pop(k), c.pop(k)
        if a != c:
            probs.append(f"{b}/gemma-4-12b-base: 입력·설정이 지시 판 run 과 다름")
    return probs


def p_tokenizer_switch_probe(stages: dict, cfg: dict) -> list[str]:
    probs = blend_twin_problems(stages)
    idx = outputs_index(stages)
    for s, r in runs(stages, CPT):
        c, at = r["consumes"], f"{s}/{r['id']}"
        pr = idx.get(parse(c["train"])[1])
        want = "blend_pilot" if s in PILOT else "blend_main"
        if pr is None or pr[0] != want:
            probs.append(f"{at}: 학습 자료는 {want} 산출")
            continue
        tok = parse(pr[1]["consumes"]["tokenizer"])[1].removeprefix("model-tokenizer.")
        if tok != parse(c["init"])[1].removeprefix("model-ckpt."):
            probs.append(f"{at}: 섞기 토크나이저 {tok} ≠ init 모델 — tokenizer_line·BOS 접두 대조(edges.tokenizer_line·bos_prefix)에서 막힘")
    if cfg_get(cfg, SWITCH) is not False:
        probs.append(f"{SWITCH} 는 false 여야 함(지시 판 BOS 고침 전)")
    for s, r in runs(stages, (*CPT, *SFT, *EV)):
        c = r.get("consumes") or {}
        model = c.get("init") or c.get("init_points") or c.get("model_native")
        gated = (s in CPT and c.get("init") == IT) or (model is not None and via_it_cpt(stages, model))
        if gated != (r.get("enabled_by") == SWITCH):
            probs.append(f"{s}/{r['id']}: 지시 출발 사전학습·그 하류만 enabled_by {SWITCH}")
    pm = {r["consumes"]["model"]: r["outputs"]["probe"] for r in stages.get(PROBE, {}).get("runs", [])}
    it_run, = (r for r in stages["sft_short_gemma_it_lora"]["runs"] if r["id"] == "it")
    it_version = parse(it_run["consumes"]["probe"])[2]
    for s, r in runs(stages, (*CPT, *SFT)):
        c = r.get("consumes") or {}
        if "probe" in c:
            version = it_version if c["init"] == IT else "v1"
            want = f"art://eval/{pm.get(c['init'])}@{version}"
            if c["probe"] != want:
                probs.append(f"{s}/{r['id']}: probe {c['probe']} ≠ {want}(같은 init · 판 고정 · LoRA 탐색과 같은 문항)")
        elif CPT.get(s) in ("preflight", "pretrain"):
            probs.append(f"{s}/{r['id']}: 점검·사전학습은 probe 필수")
    return probs


def test_gemma_full_tokenizer_pairing_switch_and_probe_pins(stages, cfg):
    assert p_tokenizer_switch_probe(stages, cfg) == []


def test_gemma_full_negative_tokenizer_switch_probe(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["cpt_main_gemma"]["runs"][0]["consumes"]["train"] = "art://mix/blend-main-gemma-4-12b@approved"   # 기반 init 에 지시 판 섞기
    assert p_tokenizer_switch_probe(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_full_gemma"]["runs"][0]["consumes"]["train"] = "art://mix/blend-main-gemma-4-12b-base@approved"   # 시범에 본 자료
    assert p_tokenizer_switch_probe(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["ev_gemma_full_sft"]["runs"][-1].pop("enabled_by")
    assert p_tokenizer_switch_probe(bad, cfg)
    bad = copy.deepcopy(stages)
    run = bad["sft_gemma_cf_seg1"]["runs"][0]
    run["consumes"]["probe"] = "art://eval/forgetting-probe-gemma-4-12b-it@v1"
    problem, = p_tokenizer_switch_probe(bad, cfg)
    assert problem.startswith(f"sft_gemma_cf_seg1/{run['id']}: probe ")
    bad = copy.deepcopy(stages)
    next(r for r in bad["blend_main"]["runs"] if r["id"] == "gemma-4-12b-base")["params_from_config"]["seed"] = "mix.other_seed"
    assert p_tokenizer_switch_probe(bad, cfg)


# ── ⑥ 점검 짝 · ⑦ 평가 덮음 · ⑧ 이름·MFU·흐름 ────────────────────────────


def p_preflight_eval_names(stages: dict) -> list[str]:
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
    finals = {out for s, r in runs(stages, (*CPT, *SFT)) for role, out in (r.get("outputs") or {}).items()
              if role == "merged" or (role == "final" and (stages[s]["tool"] == "sft" or CPT.get(s) == "train"))}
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
    for s, r in runs(stages, (*CPT, *SFT)):
        for out in (r.get("outputs") or {}).values():
            if not out.endswith(f"-{SFX}"):
                probs.append(f"{s}/{r['id']}: 이름 {out} 끝 -{SFX}")
        if CPT.get(s) == "pretrain" and (r.get("params_from_config") or {}).get("mfu_min_required") != MFU["mfu_min_required"]:
            probs.append(f"{s}/{r['id']}: Gemma 사전학습은 MFU 하한(D2-0563 ⑧)")
    allouts = [o for st in stages.values() for r in st.get("runs") or [] for o in (r.get("outputs") or {}).values()]
    dup = sorted({o for o in allouts if allouts.count(o) > 1 and any(o == x for s, r in runs(stages, ALL) for x in (r.get("outputs") or {}).values())})
    if dup:
        probs.append(f"산출 이름 겹침: {dup}")
    uses = yaml.safe_load((REC / "flows" / "research.yaml").read_text(encoding="utf-8"))["uses"]
    probs += [f"흐름 research uses 에 {s} 없음" for s in ALL if s not in uses]
    return probs


def test_gemma_full_preflight_pairing_eval_cover_names_flow(stages):
    assert p_preflight_eval_names(stages) == []


def test_gemma_full_negative_preflight_eval_names(stages):
    bad = copy.deepcopy(stages)
    bad["sft_short_gemma_full"]["runs"][0]["consumes"]["preflight"] = "art://sft/sft-preflight-cf-gemma-4-12b@approved"   # 기반 계보에 지시 점검
    assert p_preflight_eval_names(bad)
    bad = copy.deepcopy(stages)
    bad["ev_gemma_full_cpt"]["runs"].pop(0)
    assert p_preflight_eval_names(bad)
    bad = copy.deepcopy(stages)
    bad["ev_gemma_full_cpt"]["runs"][0]["params_from_config"] |= GEN   # 기반 CPT 를 생성 채점
    assert p_preflight_eval_names(bad)
    bad = copy.deepcopy(stages)
    bad["ev_gemma_sft_cf"]["runs"][0]["consumes"]["suite"] = "art://pbench/suite-tune-pool-v0@approved"
    assert p_preflight_eval_names(bad)
    bad = copy.deepcopy(stages)
    bad["cpt_main_gemma"]["runs"][0]["params_from_config"].pop("mfu_min_required")
    assert p_preflight_eval_names(bad)
    bad = copy.deepcopy(stages)
    bad["cpt_main_gemma"]["runs"][0]["outputs"]["final"] = "cpt-main-qwen3-4b"   # Qwen 산출과 겹침
    assert p_preflight_eval_names(bad)


# ── ⑨ 설정 ───────────────────────────────────────────────────────────────


def p_config(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    prim = cfg_get(cfg, "base_model.primary")
    pair = (cfg_get(cfg, "base_model.instruct_pairs") or {}).get(prim)
    if prim != SFX:
        probs.append(f"base_model.primary = {prim!r} — D2-0716 ① 주 모델 gemma-4-12b")
    if pair != f"{SFX}-it":
        probs.append(f"짝 표 instruct_pairs[{prim}] = {pair!r} — gemma-4-12b-it")
    if cfg_get(cfg, "base_model.deploy_start") != pair:
        probs.append("배포 후보 갈래 출발(deploy_start) = 주 모델의 짝")
    if prim not in (cfg_get(cfg, "base_model.candidates") or []):
        probs.append("주 모델은 학습 후보(base_model.candidates — 후보 관문이 8장 전체 학습 가능 여부를 판정)에 듦")
    ent = (cfg_get(cfg, "base_model.models") or {}).get(prim) or {}
    if not (ent.get("tokenizer") or {}).get("doc_sep_token"):
        probs.append(f"등록부 {prim} 에 tokenizer.doc_sep_token(학습 후보 용도 필수 — ckpt declared_for_use)")
    for n in (pair, *(cfg_get(cfg, "base_model.replication") or [])):
        if n not in (cfg_get(cfg, "base_model.models") or {}):
            probs.append(f"등록부에 {n} 없음")
    # 옛 주 모델(Qwen 4B) 사슬의 망각 문항 run 이 남음 — forgetting_probe 의 primary 쪽 run 은 replication 을 읽음
    fp = {r["id"]: r for r in stages["forgetting_probe"]["runs"]}
    base = fp.get("base", {}).get("each_model") or {}
    if base != {"list": "base_model.replication", "use": "primary"} or "qwen3-4b-base" not in (cfg_get(cfg, "base_model.replication") or []):
        probs.append("forgetting_probe base run = each_model {list: base_model.replication, use: primary} 이고 replication 에 qwen3-4b-base(끝난 Qwen 4B run 보호)")
    if any((r.get("each_model") or {}).get("list") == "base_model.primary" for st in stages.values() for r in st.get("runs") or []):
        probs.append("primary 를 each_model 로 펼치는 run 이 있음 — Gemma 망각 문항은 forgetting_probe_gemma 한 곳(같은 문항 두 번 재지 않음)")
    # 지시 짝의 측정 run(감시 넷 — G1 멈춤 기준 재료)이 남음
    if pair not in (cfg_get(cfg, "base_model.model_choice.measure_only") or []):
        probs.append(f"measure_only 에서 {pair} 를 빼면 a0m 측정 run(G1·C 사슬의 멈춤 기준 a0-gen-watch-*.{pair})이 사라짐")
    return probs


def test_gemma_full_config_primary_pair_candidate_and_qwen_line_kept(stages, cfg):
    assert p_config(stages, cfg) == []


def test_gemma_full_negative_config(stages, cfg):
    for path, val in (("primary", "qwen3-4b-base"), ("deploy_start", None), ("replication", [])):
        c = copy.deepcopy(cfg)
        c["base_model"][path] = val
        assert p_config(stages, c), path
    c = copy.deepcopy(cfg)
    c["base_model"]["models"][SFX].pop("tokenizer", None)
    assert p_config(stages, c)
    c = copy.deepcopy(cfg)
    c["base_model"]["model_choice"]["measure_only"] = ["qwen3.5-9b"]
    assert p_config(stages, c)
    bad = copy.deepcopy(stages)
    next(r for r in bad["forgetting_probe"]["runs"] if r["id"] == "base")["each_model"]["list"] = "base_model.primary"
    assert p_config(bad, cfg)
