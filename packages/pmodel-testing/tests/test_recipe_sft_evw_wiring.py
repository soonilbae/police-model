# SPDX-License-Identifier: Apache-2.0
"""배선 회차 S5(sft)·EV-w(학습 산출 평가)의 레시피 시험(sft.md §35 · eval.md §33 · 4B 배선 계획 docs/design/qwen3-4b-current-server.md §11).

저장소의 레시피·설정·tool.toml 을 읽기만 한다(output/·GPU 없음). 검사마다 「문제 목록」을 돌려주는 함수로 두고,
진짜 레시피 = 빈 목록 · 일부러 망가뜨린 사본 = 비지 않음(음성 대조)을 함께 본다.
① 파라미터: sft 단계 run 마다 config 에서 실은 값이 sft 파라미터 모델(extra 거부)·명령 적합(_command_fit)·입력 조합(_inputs_s4 — probe 는 공식 지시 출발만,
   이음 넷·파일럿 셋은 함께, alarm_points 는 C 만)·LoRA 짝을 지남. 평가 run 은 eval 파라미터 모델을 지나고 evaluate = 묶음 하나 + 모델 하나, validity = 관문 값 + 결과.
② 갈래 표(sft.md §7): 2×2 넷 = experiments.arms 의 네 갈래(지시학습 방식 = 요인 sft_method · 출발 CPT 방식 = 요인 cpt_method) · 짧은 B0 둘(전체·LoRA) ·
   같은 자료 S · 시범 몫 = sft.training.short_share · 출발 = 그 CPT 시범 run 의 merged · 시드 = 출발 CPT 일정의 시드 잎(짝) · 시드 수 = stop_rule.pilot_seeds.
   전체 CPT 첫 시드(2×2 (1)(4) 의 s1)는 사람이 바닥을 고르기 전엔 주석(자리표 <고른 바닥>) — 고른 뒤엔 바닥 탐침 merged 가운데 하나를 두 갈래가 함께 받음.
③ 조각 사슬(sft.md §8.1 ①): 조각 수 = 경보 지점 수 + 1 · 조각 i 의 이음 넷 = 조각 i−1 의 train_state·point · 그 지점의 감시 넷 생성 채점 · A0 4B 지시의 감시 넷 ·
   학습률 = sft.instruct_start.lr_points(사본 — 정본 lr_probe 와 같음) · 공식 지시 출발 train 은 이음 넷을 받은 마지막 조각뿐(정식 판정 없이 끝까지 도는 배선 금지 — §8.1 ③).
④ 점검 짝: 학습 run 의 점검 = 같은 자료·같은 틀 출처·같은 모양(기반·CPT 출발은 4B 기반 점검, C 는 지시 출발 점검)·같은 장비 칸 · 점검은 승인 산출.
⑤ 파일럿 확인(sft.md §8.2): 본 B1 의 파일럿 셋 = 같은 자료·출발·설정(몫·시드만 다름)의 5% 파일럿 · 그 개발 기출 생성 채점 · A0(짝 = chat_source)의 같은 채점 · pilot_gate 덩이.
⑥ 평가(EV-w): 살아 있는 sft final 은 생성 채점 여섯 묶음 + 관문, 조각 point 는 감시 넷, cpt final·merged 는 우도 여섯 묶음 + 관문 · 봉인 묶음을 읽지 않음 ·
   경보 기준 묶음 = 감시 넷(watch_suite 산출 — cpt 경보·probe 와 같은 원천).
⑦ 장비·이름·흐름: 전체 = num_gpus ← compute.gpus · LoRA·C = 한 장 · 점검 gpu_peak_tflops·mfu_report_below · seq_len = cpt 와 같은 값 · 이름 끝 -qwen3-4b · 흐름 research uses.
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
sys.path.insert(0, str(ROOT / "packages" / "pmodel-core" / "src"))
sys.path.insert(0, str(ROOT / "tools" / "sft" / "src"))
sys.path.insert(0, str(ROOT / "tools" / "eval" / "src"))
from pmodel_core.recipe import cfg_get, read_base_config  # noqa: E402
from pmodel_sft import checks as SC  # noqa: E402
from pmodel_sft.params import SftParams  # noqa: E402
from pmodel_eval.params import EvalParams  # noqa: E402

ART = re.compile(r"^art://([^/]+)/([^@]+)@(.+)$")
SFX = "qwen3-4b"
PRE_STAGES = ("sft_pre_full", "sft_pre_lora", "sft_pre_c", "sft_pre_cf")
SHORT_ARMS = {  # 단계 → (experiments 갈래, 지시학습 방식, 출발 CPT 방식 | None = 기반)
    "sft_short_fullcpt_fullsft": ("cpt_then_sft_replay0", "full", "full"),
    "sft_short_loracpt_lorasft": ("lora_cpt_lora_sft_replay0", "lora", "lora"),
    "sft_short_loracpt_fullsft": ("lora_cpt_full_sft_replay0", "full", "lora"),
    "sft_short_fullcpt_lorasft": ("full_cpt_lora_sft_replay0", "lora", "full"),
    "sft_short_b0_full": ("sft_only", "full", None),
    "sft_short_b0_lora": ("sft_only", "lora", None),
}
C_STAGES = ("sft_c_seg1", "sft_c_seg2", "sft_c_seg3", "sft_c_final")
C_EVAL = ("ev_c_seg1", "ev_c_seg2", "ev_c_seg3")
# 〔D2-0673 ① — 2026-11-24〕 C 갈래 전체 SFT 사슬(LoRA C 와 나란히 — 같은 S_C·조각 사슬·멈춤 기준, 방식·학습률 점만 다름)
CF_STAGES = ("sft_cf_seg1", "sft_cf_seg2", "sft_cf_seg3", "sft_cf_final")
CF_EVAL = ("ev_cf_seg1", "ev_cf_seg2", "ev_cf_seg3")
CHAINS = ((C_STAGES, C_EVAL, "sft.instruct_start"), (CF_STAGES, CF_EVAL, "sft.instruct_start.full_arm"))  # (조각 단계, 지점 평가, 학습률 덩이)
MAIN_STAGES = ("sft_b1_pilot5", "sft_b1_main")
SFT_STAGES = (*PRE_STAGES, *SHORT_ARMS, *C_STAGES, *CF_STAGES, *MAIN_STAGES)
EV_GEN = ("ev_sft_short", "ev_sft_c", "ev_sft_cf", "ev_sft_main", "ev_sft_pilot5", *C_EVAL, *CF_EVAL)
EV_LIK = ("ev_cpt_init", "ev_cpt_lr_probe", "ev_cpt_floor", "ev_cpt_pilot", "ev_cpt_main")
EV_VAL = ("ev_cpt_validity", "ev_sft_validity")
EV_STAGES = (*EV_GEN, *EV_LIK, *EV_VAL)
DEV_SUITES = ("art://pbench/suite-tune-v0@approved",)  # 〔D2-0664 — 2026-11-24〕 개발 기출 = 299 만(505 는 최종 평가 몫 — eval.md §38)
POOL = "art://pbench/suite-tune-pool-v0@approved"
# 505 를 읽어도 되는 단계(eval.md §38.2 ①): 생산자 · 기준점(학습 전 모델 — 끝난 A0·측정 전용 A0m) · 끝난 소수 예시·시트(다시 개발 결정에 쓰지 않음) · 최종 후보
POOL_READERS = {"holdout_dev", "a0_gen_tune_pool", "a0m_gen_tune_pool", "baseline_tune_fs", "baseline_tune_fs_s1", "baseline_tune_fs_s2",
                "eval_item_forms", "ev_final_pool",
                "ev_final_pool_gemma"}   # 〔D2-0724 ①〕 Gemma 첫 실험의 최종 후보 둘(b0·loracpt — 실험 전에 정한 조건 전부, 고르기 없음 — test_recipe_gemma_lora_wiring ⑨ 가 꼴을 봄)
PLACEHOLDER = "<고른 바닥>"


@pytest.fixture(scope="module")
def stages() -> dict:
    return yaml.safe_load((REC / "recipe.yaml").read_text(encoding="utf-8"))["stages"]


@pytest.fixture(scope="module")
def text() -> str:
    return (REC / "recipe.yaml").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def cfg() -> dict:
    return read_base_config(REC)


def parse(ref: str) -> tuple[str, str, str]:
    m = ART.match(ref)
    assert m, ref
    return m[1], m[2], m[3]


def refs(v) -> list[str]:
    return [str(x) for x in (v if isinstance(v, list) else [v])] if v is not None else []


def cmd_of(stages: dict, s: str) -> str:
    return stages[s]["command"]


def runs(stages: dict, names) -> list[tuple[str, dict]]:
    return [(s, r) for s in names if s in stages for r in stages[s].get("runs") or []]


def outputs_index(stages: dict) -> dict[str, tuple[str, dict, str]]:
    """산출 이름 → (단계, run, 역할) — 레시피 전체(each_model 단계는 기본 이름)."""
    idx = {}
    for s, st in stages.items():
        for r in st.get("runs") or []:
            for role, out in (r.get("outputs") or {}).items():
                idx[out] = (s, r, role)
    return idx


def qwen_line(cfg: dict) -> str:
    """Qwen 4B 사슬의 기반 이름 — 〔D2-0716 ①〕 주 모델이 Gemma-4-12B 로 바뀐 뒤 이 사슬은 비교·재현 줄(base_model.replication 의 첫 이름 · 옛 primary).
    forgetting_probe 의 base run 이 이 목록을 each_model 로 펼침(설계 docs/design/qwen3-4b-current-server.md §15.1)."""
    return cfg_get(cfg, "base_model.replication")[0]


def instruct_ref(cfg: dict) -> str:
    pair = cfg_get(cfg, "base_model.instruct_pairs")[qwen_line(cfg)]
    return f"art://ckpt/model-ckpt.{pair}@gate_passed"


def base_ref(cfg: dict) -> str:
    return f"art://ckpt/model-ckpt.{qwen_line(cfg)}@gate_passed"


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


def is_instruct_start(run: dict, cfg: dict) -> bool:
    return (run.get("consumes") or {}).get("init") == instruct_ref(cfg)


# ── ① 파라미터 ───────────────────────────────────────────────────────────


def p_param_fit(stages: dict, cfg: dict) -> list[str]:
    probs = [f"단계 없음: {s}" for s in (*SFT_STAGES, *EV_STAGES) if s not in stages]
    for s, r in runs(stages, SFT_STAGES):
        at, cmd = f"{s}/{r['id']}", cmd_of(stages, s)
        if stages[s].get("tool") != "sft":
            probs.append(f"{at}: tool = {stages[s].get('tool')}")
            continue
        try:
            p = SftParams.model_validate(raw_params(r, cfg))
        except Exception as e:  # noqa: BLE001 — pydantic 문구 그대로
            probs.append(f"{at}: sft 파라미터 모델 거부 — {e}")
            continue
        plan = SC.Plan(params=p)
        plan.instruct_start = is_instruct_start(r, cfg)
        plan.init_meta = {"init": {"mode": "pretrained" if plan.instruct_start else "continued"}}
        SC._command_fit(plan, p, cmd)
        SC._inputs_s4(plan, p, cmd)
        probs += [f"{at}: {f.item} {f.error} — {f.message}" for f in plan.failures]
        if (why := SC.lora_pair_problem(p)) is not None:
            probs.append(f"{at}: {why}")
        if p.lr is None or p.records_per_step is None:
            probs.append(f"{at}: lr·records_per_step 값 없음(param_value_missing) — 사람 결정 D2-0597 로 정해진 값이어야 함")
    for s, r in runs(stages, EV_STAGES):
        at, cmd = f"{s}/{r['id']}", cmd_of(stages, s)
        if stages[s].get("tool") != "eval":
            probs.append(f"{at}: tool = {stages[s].get('tool')}")
            continue
        try:
            p = EvalParams.model_validate(raw_params(r, cfg))
        except Exception as e:  # noqa: BLE001
            probs.append(f"{at}: eval 파라미터 모델 거부 — {e}")
            continue
        if cmd == "evaluate":
            if p.suite is None or (p.model is None) == (p.model_native is None) or p.position is None:
                probs.append(f"{at}: evaluate 는 suite·position 과 model·model_native 가운데 정확히 하나")
        elif cmd == "validity":
            if p.model is None or p.validity is None or not (p.likelihood or p.generation):
                probs.append(f"{at}: validity 는 model·validity 와 결과(likelihood·generation) 필요")
        else:
            probs.append(f"{at}: 명령 {cmd}")
    return probs


# ── ② 갈래 표 ────────────────────────────────────────────────────────────


def cpt_producer(stages: dict, ref: str) -> tuple[str, dict, str] | None:
    pr = outputs_index(stages).get(parse(ref)[1])
    return pr if pr and stages[pr[0]].get("tool") == "cpt" else None


def p_arm_table(stages: dict, cfg: dict, text: str) -> list[str]:
    probs: list[str] = []
    seeds = cfg_get(cfg, "stop_rule.pilot_seeds")
    S = f"art://mix/{stages['sft_main']['runs'][0]['outputs']['mixed']}@approved"
    ac = cfg_get(cfg, "experiments.arm_changes")
    psa = set(cfg_get(cfg, "experiments.primary_size_arms"))
    floors = {f"art://cpt/{o}@approved" for r in stages["cpt_pilot_full_s1_floor"]["runs"] for k, o in r["outputs"].items() if k == "merged"}
    s1_full = set()
    for s, (arm, meth, cpt_meth) in SHORT_ARMS.items():
        if s not in stages:
            continue
        if arm not in psa or cfg_get(cfg, f"experiments.arms.{arm}") is not True:
            probs.append(f"{s}: 갈래 {arm} 가 primary_size_arms·arms 에서 켜져 있지 않음")
        ch = (ac.get(arm) or {}).get("changes", []) if arm != "sft_only" else []
        if arm != "sft_only" and (("sft_method" in ch) != (meth == "lora") or ("cpt_method" in ch) != (cpt_meth == "lora")):
            probs.append(f"{s}: 방식 ({meth} SFT · {cpt_meth} CPT) 이 experiments.arm_changes.{arm}.changes {ch} 와 다름")
        live = {}
        for r in stages[s]["runs"]:
            at, c, pfc = f"{s}/{r['id']}", r["consumes"], r["params_from_config"]
            if c.get("records") != S or pfc.get("records_share") != "sft.training.short_share":
                probs.append(f"{at}: 자료 = S({S}) 의 sft.training.short_share 여야 함")
            m = cfg_get(cfg, pfc["training_method"])
            if m != meth:
                probs.append(f"{at}: 지시학습 방식 {m} — {meth} 여야 함")
            if cpt_meth is None:
                if c.get("init") != base_ref(cfg):
                    probs.append(f"{at}: 짧은 B0 의 출발 = 4B 기반")
                want_seed = {"s1": "cpt.training.schedule.seed", "s2": "cpt.training.arms.full_seed_2_schedule.seed"}.get(r["id"])
            else:
                pr = cpt_producer(stages, c.get("init", ""))
                if pr is None or pr[2] != "merged":
                    probs.append(f"{at}: 출발 {c.get('init')} — cpt 시범 run 의 merged 여야 함")
                    continue
                cm = cfg_get(cfg, pr[1]["params_from_config"].get("training_method", "base_model.training_method"))
                if cm != cpt_meth or pr[0] in ("cpt_main", "cpt_lr_probe"):
                    probs.append(f"{at}: 출발 CPT {pr[0]}/{pr[1]['id']} 방식 {cm} — 시범 {cpt_meth} CPT 여야 함")
                want_seed = f"{pr[1]['params_from_config']['schedule']}.seed"
                if c["init"] in floors:
                    s1_full.add(c["init"])
            if pfc.get("seed") != want_seed:
                probs.append(f"{at}: seed ← {pfc.get('seed')} — 출발 CPT 와 짝 {want_seed}")
            live[cfg_get(cfg, pfc["seed"])] = r["id"]
        all_seeds = {cfg_get(cfg, "cpt.training.schedule.seed"), cfg_get(cfg, "cpt.training.arms.full_seed_2_schedule.seed")}
        if cpt_meth == "full" and len(live) == seeds - 1:
            block = text.split(f"\n  {s}:", 1)[1].split("\n  sft_", 1)[0]
            if PLACEHOLDER not in block or "#       - id: s1" not in block:
                probs.append(f"{s}: 첫 시드 run 이 없고 주석 자리표({PLACEHOLDER})도 없음")
        elif len(live) != seeds or set(live) != all_seeds:
            probs.append(f"{s}: 시드 {sorted(live)} — stop_rule.pilot_seeds {seeds} 개(전체 CPT 시드 값 {sorted(all_seeds)})")
    if len(s1_full) > 1:
        probs.append(f"2×2 (1)·(4) 의 첫 시드 출발이 갈림 {sorted(s1_full)} — 사람이 고른 바닥 하나")
    return probs


# ── ③ 조각 사슬 ───────────────────────────────────────────────────────────


def p_chain(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    pts = cfg_get(cfg, "sft.alarm.eval_points_share")
    a0w = {f"art://eval/{r['outputs']['results']}.{cfg_get(cfg, 'base_model.instruct_pairs')[qwen_line(cfg)]}@approved"
           for s, st in stages.items() if s.startswith("a0_gen_watch_") for r in st["runs"]}
    watch_suites = {f"art://eval/{r['outputs']['watch_suite']}@approved" for r in stages["watch_suite"]["runs"]}
    idx = outputs_index(stages)
    for CS, CE, LPK in CHAINS:
        if len(CS) != len(pts) + 1:
            probs.append(f"조각 단계 {len(CS)} ≠ 경보 지점 {len(pts)} + 1")
        lp, cands = cfg_get(cfg, f"{LPK}.lr_points"), list(cfg_get(cfg, f"{LPK}.lr_probe"))
        if [lp.get(f"p{i}") for i in range(1, len(cands) + 1)] != cands or len(lp) != len(cands):
            probs.append(f"{LPK}.lr_points {lp} — 정본 lr_probe {cands} 의 사본이어야 함")
        for i, s in enumerate(CS):
            if s not in stages:
                continue
            want_cmd = "train" if s == CS[-1] else "train-part"
            if cmd_of(stages, s) != want_cmd:
                probs.append(f"{s}: 명령 {cmd_of(stages, s)} — {want_cmd}")
            ids = sorted(r["id"] for r in stages[s]["runs"])
            if ids != [f"lr{n}" for n in range(1, len(cands) + 1)]:
                probs.append(f"{s}: run {ids} — 학습률 점마다 lr1…")
            for r in stages[s]["runs"]:
                at, c, pfc = f"{s}/{r['id']}", r["consumes"], r["params_from_config"]
                n = r["id"].removeprefix("lr")
                if pfc.get("lr") != f"{LPK}.lr_points.p{n}":
                    probs.append(f"{at}: lr ← {LPK}.lr_points.p{n}")
                if pfc.get("alarm_points") != "sft.alarm.eval_points_share":
                    probs.append(f"{at}: alarm_points ← sft.alarm.eval_points_share")
                if i == 0:
                    if any(k in c for k in SC.SG.QUAD):
                        probs.append(f"{at}: 첫 조각은 이음 없음")
                    continue
                prev = stages[CS[i - 1]]
                pr = next((x for x in prev["runs"] if x["id"] == r["id"]), None)
                if pr is None:
                    probs.append(f"{at}: 앞 조각에 같은 run 없음")
                    continue
                if c.get("resume") != f"art://sft/{pr['outputs']['train_state']}@approved" or c.get("alarm_model") != f"art://sft/{pr['outputs']['point']}@approved":
                    probs.append(f"{at}: resume·alarm_model = 앞 조각 {CS[i-1]} 의 train_state·point @approved")
                ar = refs(c.get("alarm_results"))
                ev_suites, ev_models = set(), set()
                for x in ar:
                    e = idx.get(parse(x)[1])
                    if e is None or e[0] != CE[i - 1] or parse(x)[2] != "approved":
                        probs.append(f"{at}: alarm_results {x} — {CE[i-1]} 의 승인 산출이어야 함")
                        continue
                    ev_suites.add(e[1]["consumes"]["suite"])
                    ev_models.add(e[1]["consumes"].get("model_native"))
                if ev_suites != watch_suites or len(ar) != len(watch_suites):
                    probs.append(f"{at}: 지점 채점 묶음 {sorted(ev_suites)} ≠ 감시 넷 {sorted(watch_suites)}")
                if ev_models != {c.get("alarm_model")}:
                    probs.append(f"{at}: 지점 채점 모델 {ev_models} ≠ alarm_model {c.get('alarm_model')}")
                if set(refs(c.get("alarm_reference"))) != a0w or len(refs(c.get("alarm_reference"))) != len(a0w):
                    probs.append(f"{at}: alarm_reference — A0-w 감시 넷의 4B 지시 행 {sorted(a0w)}")
                if pfc.get("alarm_judge") != "sft.alarm.instruct_start":
                    probs.append(f"{at}: 이음 조각은 alarm_judge ← sft.alarm.instruct_start")
                # 〔A2 — sft.md §8.1 ⑤〕 경찰 상승 짝(domain_*)도 조각마다 다른 제어 입력이라 이음 넷과 함께 뺌(짝 대조는 test-engineer A2-7)
                skip = (*SC.SG.QUAD, "domain_results", "domain_reference")
                if {k: v for k, v in c.items() if k not in skip} != {k: v for k, v in pr["consumes"].items() if k not in skip}:
                    probs.append(f"{at}: 이음 밖 입력이 앞 조각과 다름(edges.resume_same)")
                a, b = dict(pfc), dict(pr["params_from_config"])
                a.pop("alarm_judge", None), b.pop("alarm_judge", None)
                if a != b:
                    probs.append(f"{at}: 설정이 앞 조각과 다름 {sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))}(edges.resume_same)")
    # 공식 지시 출발 = 조각 사슬로만(sft.md §8.1 ③ · §19 S5)
    for s, r in runs(stages, SFT_STAGES):
        if not is_instruct_start(r, cfg) or cmd_of(stages, s) == "preflight":
            continue
        quad = all(k in (r.get("consumes") or {}) for k in SC.SG.QUAD)
        if cmd_of(stages, s) == "train" and not quad:
            probs.append(f"{s}/{r['id']}: 공식 지시 출발 train 이 이음 넷 없이 끝까지 돎 — train-part 조각 사슬 뒤의 마지막 조각만")
        if s not in (*C_STAGES, *CF_STAGES):
            probs.append(f"{s}/{r['id']}: 공식 지시 출발 학습은 C 조각 사슬 단계만")
    for s, r in runs(stages, SFT_STAGES):
        if not is_instruct_start(r, cfg) and "alarm_points" in (r.get("params_from_config") or {}):
            probs.append(f"{s}/{r['id']}: alarm_points 는 공식 지시 출발(C)만")
    return probs


def p_probe(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    pair = cfg_get(cfg, "base_model.instruct_pairs")[qwen_line(cfg)]
    fp = next(r for r in stages["forgetting_probe"]["runs"] if r["id"] == "instruct")
    pname = f"{fp['outputs']['probe']}.{pair}"
    pins = set()
    for s, r in runs(stages, SFT_STAGES):
        c = r.get("consumes") or {}
        if is_instruct_start(r, cfg):
            if "probe" not in c:
                probs.append(f"{s}/{r['id']}: 공식 지시 출발은 probe 필수(조기 신호)")
                continue
            t, n, a = parse(c["probe"])
            if (t, n) != ("eval", pname) or not re.fullmatch(r"v[1-9][0-9]*", a):
                probs.append(f"{s}/{r['id']}: probe {c['probe']} — art://eval/{pname}@v<N>")
            pins.add(c["probe"])
        elif "probe" in c:
            probs.append(f"{s}/{r['id']}: 기반·CPT 출발은 probe 를 받지 않음(sft.md §11)")
    if len(pins) > 1:
        probs.append(f"probe 참조가 갈림 {sorted(pins)}")
    return probs


# ── ④ 점검 짝 ────────────────────────────────────────────────────────────

EQUIP = ("seq_len", "records_per_step", "num_gpus", "training_method", "lora", "memory")


def p_preflight(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    idx = outputs_index(stages)
    for s, r in runs(stages, SFT_STAGES):
        if cmd_of(stages, s) == "preflight":
            continue
        at, c = f"{s}/{r['id']}", r["consumes"]
        ref = c.get("preflight")
        if ref is None:
            probs.append(f"{at}: 점검 입력 없음(배선으로 필수 — sft.md §7)")
            continue
        t, n, a = parse(ref)
        pr = idx.get(n)
        if t != "sft" or a != "approved" or pr is None or pr[0] not in PRE_STAGES:
            probs.append(f"{at}: 점검 {ref} — sft 점검 단계의 @approved 산출")
            continue
        pc = pr[1]["consumes"]
        for k in ("records", "chat_source"):
            if pc.get(k) != c.get(k):
                probs.append(f"{at}: {k} 가 점검 {pr[0]} 와 다름")
        want_init = instruct_ref(cfg) if is_instruct_start(r, cfg) else base_ref(cfg)
        if pc.get("init") != want_init:
            probs.append(f"{at}: 점검 {pr[0]} 의 출발 {pc.get('init')} — 같은 모양 {want_init}")
        try:
            a_, b_ = SftParams.model_validate(raw_params(r, cfg)), SftParams.model_validate(raw_params(pr[1], cfg))
        except Exception as e:  # noqa: BLE001
            probs.append(f"{at}: {e}")
            continue
        for k in EQUIP:
            if getattr(a_, k) != getattr(b_, k):
                probs.append(f"{at}: 대조 칸 {k} 가 점검 {pr[0]} 와 다름(preflight_mismatch)")
    return probs


# ── ⑤ 파일럿 확인 ─────────────────────────────────────────────────────────


def p_pilot(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    idx = outputs_index(stages)
    pair = cfg_get(cfg, "base_model.instruct_pairs")[qwen_line(cfg)]
    a0 = {f"art://eval/{stages[s]['runs'][0]['outputs']['results']}.{pair}@approved" for s in ("a0_gen_tune",)}
    for r in stages.get("sft_b1_main", {}).get("runs", []):
        at, c, pfc = f"sft_b1_main/{r['id']}", r["consumes"], r["params_from_config"]
        if any(k not in c for k in SC.SG.PILOT) or pfc.get("pilot_gate") != "sft.alarm.base_start_pilot":
            probs.append(f"{at}: 본 학습은 파일럿 셋 + pilot_gate ← sft.alarm.base_start_pilot")
            continue
        pm = idx.get(parse(c["pilot_model"])[1])
        if pm is None or pm[0] != "sft_b1_pilot5" or pm[2] != "final":
            probs.append(f"{at}: pilot_model — sft_b1_pilot5 의 final")
            continue
        prun = pm[1]
        for k in ("records", "init", "chat_source", "preflight"):
            if prun["consumes"].get(k) != c.get(k):
                probs.append(f"{at}: 파일럿과 {k} 가 다름(edges.pilot_same)")
        a = {k: v for k, v in pfc.items() if k not in ("seed", "records_share", "pilot_gate")}
        b = {k: v for k, v in prun["params_from_config"].items() if k not in ("seed", "records_share")}
        if a != b:
            probs.append(f"{at}: 파일럿 설정이 다름 {sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))}(pilot_digest)")
        if prun["params_from_config"].get("records_share") != "sft.alarm.pilot_share" or "records_share" in pfc:
            probs.append(f"{at}: 파일럿 몫 ← sft.alarm.pilot_share · 본 run 은 전부(records_share 없음)")
        got = set()
        for x in refs(c["pilot_results"]):
            e = idx.get(parse(x)[1])
            if e is None or e[1]["consumes"].get("model_native") != c["pilot_model"]:
                probs.append(f"{at}: pilot_results {x} — 파일럿 final 의 채점이어야 함")
                continue
            got.add(e[1]["consumes"]["suite"])
        if got != set(DEV_SUITES):
            probs.append(f"{at}: pilot_results 묶음 {sorted(got)} — 개발 기출(299 — D2-0664)")
        if set(refs(c["reference_results"])) != a0:
            probs.append(f"{at}: reference_results — A0 4B 지시({pair})의 개발 기출 채점 {sorted(a0)}")
        if c.get("chat_source") != instruct_ref(cfg):
            probs.append(f"{at}: chat_source = 짝 지시 반입(edges.reference_is_pair)")
    for s, r in runs(stages, SFT_STAGES):
        if s != "sft_b1_main" and any(k in (r.get("consumes") or {}) for k in SC.SG.PILOT):
            probs.append(f"{s}/{r['id']}: 파일럿 셋은 본 학습만(시범·파일럿 자신은 묶지 않음)")
    return probs


# ── ⑥ 평가 ───────────────────────────────────────────────────────────────


def p_eval_cover(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    watch = {f"art://eval/{r['outputs']['watch_suite']}@approved" for r in stages["watch_suite"]["runs"]}
    six = watch | set(DEV_SUITES)  # 〔D2-0664〕 이름은 옛 「여섯」 — 지금 다섯(개발 기출 299 + 감시 넷)
    gen_keys = {"scoring": "eval.generation.scoring", "engine": "eval.generation.engine", "thinking": "eval.generation.thinking"}
    by_model: dict[str, dict[str, tuple[str, dict]]] = {}
    for s, r in runs(stages, (*EV_GEN, *EV_LIK)):
        c, pfc = r["consumes"], r["params_from_config"]
        m = c.get("model_native") or c.get("model")
        if c["suite"] not in six:
            probs.append(f"{s}/{r['id']}: 묶음 {c['suite']} — 개발 기출 299·감시 넷 밖(봉인 묶음은 읽지 않음 — Q2-232 · 505 는 최종 몫 — D2-0664)")
        gen = all(pfc.get(k) == v for k, v in gen_keys.items())
        if (s in EV_GEN) != gen or (s in EV_LIK and any(k in pfc for k in gen_keys)):
            probs.append(f"{s}/{r['id']}: " + ("지시학습 산출은 생성 채점(eval.generation)" if s in EV_GEN else "사전학습 산출은 우도(생성 잎 없음 — 채팅 틀 없음)"))
        by_model.setdefault(m, {})[c["suite"]] = (s, r)
    idx = outputs_index(stages)
    for s, r in runs(stages, SFT_STAGES):
        for role, out in (r.get("outputs") or {}).items():
            ref = f"art://sft/{out}@approved"
            if role == "final":
                want = set(DEV_SUITES) if s == "sft_b1_pilot5" else six
            elif role == "point":
                want = watch | set(DEV_SUITES)   # 〔사람 결정 D2-0867 — sft.md §8.1 ⑤〕 지점 = 감시 넷(멈춤 판정) + 개발 기출 299(경찰 상승 보고)
            else:
                continue
            if set(by_model.get(ref, {})) != want:
                probs.append(f"{s}/{r['id']}: {role} {out} 의 평가 묶음 {sorted(by_model.get(ref, {}))} ≠ {sorted(want)}")
    for st in ("cpt_lr_probe", "cpt_pilot_full_s1_floor", "cpt_pilot_full_s2", "cpt_pilot_lora", "cpt_main"):
        for r in stages[st]["runs"]:
            role = "final" if st == "cpt_lr_probe" else "merged"
            ref = f"art://cpt/{r['outputs'][role]}@approved"
            if set(by_model.get(ref, {})) != six:
                probs.append(f"{st}/{r['id']}: {role} 의 우도 평가 묶음 {sorted(by_model.get(ref, {}))} ≠ 다섯(개발 기출 299 + 감시 넷)")
    # 관문: 평가한 학습 모델(생성 여섯·우도 여섯)마다 run 하나, 결과 = 그 모델의 감시 넷
    points = {f"art://sft/{r['outputs']['point']}@approved" for _, r in runs(stages, SFT_STAGES) if "point" in (r.get("outputs") or {})}
    want_val = {m for m, d in by_model.items() if set(d) == six and m not in points}   # 〔D2-0867〕 조각 지점도 다섯을 재지만 관문은 끝 산출만
    got_val = {}
    for s, r in runs(stages, EV_VAL):
        c = r["consumes"]
        role = "generation" if s == "ev_sft_validity" else "likelihood"
        res = refs(c.get(role))
        models = {(idx.get(parse(x)[1]) or (None, {}, None))[1].get("consumes", {}).get("model_native") or
                  (idx.get(parse(x)[1]) or (None, {}, None))[1].get("consumes", {}).get("model") for x in res}
        suites = {(idx.get(parse(x)[1]) or (None, {}, None))[1].get("consumes", {}).get("suite") for x in res}
        if models != {c.get("model")} or suites != watch or len(res) != len(watch):
            probs.append(f"{s}/{r['id']}: 관문 {role} 은 같은 모델({c.get('model')})의 감시 넷 결과 — 모델 {models} · 묶음 {sorted(map(str, suites))}")
        got_val[c.get("model")] = s
    if set(got_val) != want_val:
        probs.append(f"관문 run 모델 {sorted(set(got_val) ^ want_val)} 이 평가한 모델과 어긋남")
    return probs


# ── ⑦ 장비·이름·흐름 ──────────────────────────────────────────────────────


def p_device_names_flow(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    if cfg_get(cfg, "sft.training.seq_len") != cfg_get(cfg, "cpt.training.schedule.seq_len"):
        probs.append("sft.training.seq_len ≠ cpt.training.schedule.seq_len(갈래 사이 고정 길이 — sft.md §12)")
    for s, r in runs(stages, SFT_STAGES):
        at, pfc = f"{s}/{r['id']}", r["params_from_config"]
        lora = cfg_get(cfg, pfc["training_method"]) == "lora"
        if lora and "num_gpus" in pfc:
            probs.append(f"{at}: LoRA·C 는 한 장(num_gpus 를 싣지 않음)")
        if not lora and pfc.get("num_gpus") != "compute.gpus":
            probs.append(f"{at}: 전체 지시학습은 num_gpus ← compute.gpus(FSDP2)")
        for k, v in (("gpu_memory_gb", "compute.gpu_memory_gb"), ("headroom_share", "compute.train_memory_headroom_share"),
                     ("schedule", "sft.training.schedule"), ("seq_len", "sft.training.seq_len"), ("memory", "sft.training.memory"),
                     ("generation_template_required", "sft.generation_template_required")):
            if pfc.get(k) != v:
                probs.append(f"{at}: {k} ← {v}")
        pre = cmd_of(stages, s) == "preflight"
        if pre != (pfc.get("gpu_peak_tflops") == "compute.gpu_peak_bf16_tflops") or pre != (pfc.get("mfu_report_below") == "cpt.training.preflight.mfu_report_below"):
            probs.append(f"{at}: 점검만 gpu_peak_tflops·mfu_report_below(cpt 와 같은 잎)")
    names = []
    for s, r in runs(stages, (*SFT_STAGES, *EV_STAGES)):
        for role, out in (r.get("outputs") or {}).items():
            names.append(out)
            if not out.endswith(f"-{SFX}"):
                probs.append(f"{s}/{r['id']}: 산출 {role} = {out} — 이름 끝 -{SFX}")
    allnames = [o for st in stages.values() for r in st.get("runs") or [] for o in (r.get("outputs") or {}).values()]
    probs += [f"산출 이름 중복 {n}" for n in sorted({n for n in names if allnames.count(n) > 1})]
    uses = yaml.safe_load((REC / "flows" / "research.yaml").read_text(encoding="utf-8"))["uses"]
    probs += [f"흐름 research uses 에 {s} 없음" for s in (*SFT_STAGES, *EV_STAGES) if s not in uses]
    return probs


# ── 시험 ──────────────────────────────────────────────────────────────────


def test_s5_params_pass_the_sft_and_eval_models(stages, cfg):
    assert p_param_fit(stages, cfg) == []


def test_s5_negative_param_fit(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["sft_short_b0_full"]["runs"][0]["consumes"]["probe"] = "art://eval/forgetting-probe.qwen3-4b-instruct@v1"  # 기반 출발 probe
    assert p_param_fit(bad, cfg)
    bad = copy.deepcopy(stages)
    del bad["sft_c_seg2"]["runs"][0]["consumes"]["alarm_model"]  # 이음 넷 셋만
    assert p_param_fit(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_pre_full"]["runs"][0]["params_from_config"]["alarm_judge"] = "sft.alarm.base_start_pilot"  # 덩이 꼴이 다름(extra 거부)
    assert p_param_fit(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_b1_main"]["runs"][0]["params_from_config"]["pilot_gate"] = "sft.alarm"  # 덩이 통째(extra 거부)
    assert p_param_fit(bad, cfg)
    bad = copy.deepcopy(stages)
    del bad["sft_short_b0_lora"]["runs"][0]["params_from_config"]["lora"]  # LoRA 짝
    assert p_param_fit(bad, cfg)
    badc = copy.deepcopy(cfg)
    badc["sft"]["alarm"]["instruct_start"]["eval_points_share"] = [0.1]  # 판정 덩이에 지점이 섞이면 거부
    assert p_param_fit(stages, badc)


def test_s5_short_runs_match_the_arm_table(stages, cfg, text):
    assert p_arm_table(stages, cfg, text) == []


def test_s5_negative_arm_table(stages, cfg, text):
    bad = copy.deepcopy(stages)
    bad["sft_short_loracpt_fullsft"]["runs"][0]["params_from_config"]["seed"] = "cpt.training.arms.full_seed_2_schedule.seed"
    assert p_arm_table(bad, cfg, text)
    bad = copy.deepcopy(stages)
    bad["sft_short_fullcpt_lorasft"]["runs"][0]["consumes"]["init"] = "art://cpt/cpt-pilot-lora-s2-merged-qwen3-4b@approved"
    assert p_arm_table(bad, cfg, text)
    bad = copy.deepcopy(stages)
    bad["sft_short_b0_lora"]["runs"].pop()
    assert p_arm_table(bad, cfg, text)
    bad = copy.deepcopy(stages)
    bad["sft_short_loracpt_lorasft"]["runs"][0]["consumes"]["init"] = "art://cpt/cpt-pilot-lora-s1-qwen3-4b@approved"  # final(병합 평균 아님)
    assert p_arm_table(bad, cfg, text)
    bad = copy.deepcopy(stages)
    bad["sft_short_fullcpt_fullsft"]["runs"][0]["params_from_config"]["records_share"] = "sft.alarm.pilot_share"
    assert p_arm_table(bad, cfg, text)
    assert p_arm_table(stages, cfg, text.replace(PLACEHOLDER, "zero"))  # 자리표를 지우고 run 을 안 풀면 실패


def test_s5_instruct_start_trains_only_as_a_segment_chain(stages, cfg):
    assert p_chain(stages, cfg) == [] and p_probe(stages, cfg) == []


def test_s5_negative_chain(stages, cfg):
    bad = copy.deepcopy(stages)
    for k in ("resume", "alarm_model", "alarm_results", "alarm_reference"):
        del bad["sft_c_final"]["runs"][0]["consumes"][k]  # 정식 판정 없이 끝까지 도는 train
    assert p_chain(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_c_seg3"]["runs"][1]["consumes"]["resume"] = "art://sft/sft-c-lr1-seg2-state-qwen3-4b@approved"  # 다른 학습률 사슬
    assert p_chain(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_c_seg2"]["runs"][0]["consumes"]["alarm_reference"] = ["art://eval/a0-gen-tune.qwen3-4b-instruct@approved"]
    assert p_chain(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_short_b0_full"]["runs"][0]["params_from_config"]["alarm_points"] = "sft.alarm.eval_points_share"
    assert p_chain(bad, cfg)
    badc = copy.deepcopy(cfg)
    badc["sft"]["instruct_start"]["lr_points"]["p2"] = 3.0e-5
    assert p_chain(stages, badc)
    badc = copy.deepcopy(cfg)
    badc["sft"]["instruct_start"]["full_arm"]["lr_points"]["p1"] = 2.0e-6  # 전체 C 사본 어긋남(D2-0673 ①)
    assert p_chain(stages, badc)
    bad = copy.deepcopy(stages)
    bad["sft_cf_seg2"]["runs"][0]["consumes"]["resume"] = "art://sft/sft-c-lr1-seg1-state-qwen3-4b@approved"  # LoRA 사슬 상태로 이음
    assert p_chain(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_c_seg1"]["runs"][2]["consumes"]["probe"] = "art://eval/forgetting-probe.qwen3-4b-instruct@v2"  # 한 곳만 고친 판
    assert p_probe(bad, cfg)


def test_s5_training_runs_take_the_matching_approved_preflight(stages, cfg):
    assert p_preflight(stages, cfg) == []


def test_s5_negative_preflight(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["sft_short_b0_lora"]["runs"][0]["consumes"]["preflight"] = "art://sft/sft-preflight-full-qwen3-4b@approved"
    assert p_preflight(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_c_seg1"]["runs"][0]["consumes"]["preflight"] = "art://sft/sft-preflight-lora-qwen3-4b@approved"
    assert p_preflight(bad, cfg)
    bad = copy.deepcopy(stages)
    del bad["sft_b1_main"]["runs"][0]["consumes"]["preflight"]
    assert p_preflight(bad, cfg)


def test_s5_main_run_checks_the_five_percent_pilot(stages, cfg):
    assert p_pilot(stages, cfg) == []


def test_s5_negative_pilot(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["sft_b1_main"]["runs"][0]["consumes"]["reference_results"] = ["art://eval/a0-gen-tune.qwen3-8b-instruct@approved"]
    assert p_pilot(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_b1_pilot5"]["runs"][0]["params_from_config"]["lr"] = "sft.lora_arm.lr"
    assert p_pilot(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_b1_main"]["runs"][0]["consumes"]["pilot_results"] = []
    assert p_pilot(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_b1_main"]["runs"][0]["consumes"]["reference_results"] = ["art://eval/a0-gen-tune.qwen3-4b-instruct@approved",
                                                                       "art://eval/a0-gen-tune-pool.qwen3-4b-instruct@approved"]  # 505 를 파일럿 관문에(D2-0664 위반)
    assert p_pilot(bad, cfg)


def test_evw_every_training_output_is_evaluated_and_gated(stages, cfg):
    assert p_eval_cover(stages, cfg) == []


def test_evw_negative_eval_cover(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["ev_sft_c"]["runs"].pop()  # 한 묶음 빠짐
    assert p_eval_cover(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["ev_cpt_main"]["runs"][0]["params_from_config"] |= {"scoring": "eval.generation.scoring", "engine": "eval.generation.engine",
                                                              "thinking": "eval.generation.thinking"}  # CPT 를 생성 채점
    assert p_eval_cover(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["ev_sft_main"]["runs"][0]["consumes"]["suite"] = "art://pbench/suite-final-heldout-v0@approved"
    assert p_eval_cover(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["ev_sft_validity"]["runs"][0]["consumes"]["generation"] = bad["ev_sft_validity"]["runs"][1]["consumes"]["generation"]
    assert p_eval_cover(bad, cfg)


def test_s5_device_names_and_flow(stages, cfg):
    assert p_device_names_flow(stages, cfg) == []


def test_s5_negative_device_names_flow(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["sft_short_b0_lora"]["runs"][0]["params_from_config"]["num_gpus"] = "compute.gpus"
    assert p_device_names_flow(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_b1_main"]["runs"][0]["outputs"]["final"] = "sft-b1-s1"
    assert p_device_names_flow(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["sft_short_b0_full"]["runs"][0]["params_from_config"]["gpu_peak_tflops"] = "compute.gpu_peak_bf16_tflops"
    assert p_device_names_flow(bad, cfg)


# ── ⑧ 505 읽는 자리(D2-0664 · eval.md §38) ─────────────────────────────────


def p_pool_readers(stages: dict, cfg: dict) -> list[str]:
    """505(suite-tune-pool-v0)를 읽는 단계 ⊆ 허용 목록 · 최종 단계는 sft final 만·이름 접두 final-pool-· 생성 채점 · 학습 중 경보 재료(probe dev)에 없음."""
    probs: list[str] = []
    def mentions(v) -> bool:
        return any(POOL in str(x) for x in (v if isinstance(v, list) else [v]))
    for s, st in stages.items():
        for r in st.get("runs") or []:
            if any(mentions(v) for v in (r.get("consumes") or {}).values()) and s not in POOL_READERS:
                probs.append(f"{s}/{r['id']}: 505(최종 평가 몫)를 읽음 — 허용 {sorted(POOL_READERS)}")
    fin = stages.get("ev_final_pool")
    if not fin:
        return probs + ["단계 없음: ev_final_pool"]
    idx = outputs_index(stages)
    gen = {"scoring": "eval.generation.scoring", "engine": "eval.generation.engine", "thinking": "eval.generation.thinking"}
    for r in fin["runs"]:
        c, at = r["consumes"], f"ev_final_pool/{r['id']}"
        if c.get("suite") != POOL:
            probs.append(f"{at}: 묶음은 505 하나")
        e = idx.get(parse(c.get("model_native", "art://x/none@approved"))[1])
        if e is None or e[2] != "final" or e[0] not in ("sft_b1_main", "sft_b0_main", "sft_c_final"):
            probs.append(f"{at}: model_native 은 본 학습·C 의 final 이어야 함(시범·탐침·파일럿 아님)")
        if not r["outputs"]["results"].startswith("final-pool-"):
            probs.append(f"{at}: 출력 접두 final-pool-(조회 기록의 최종 접두 — eval.md §38.2 ②)")
        if any(r["params_from_config"].get(k) != v for k, v in gen.items()):
            probs.append(f"{at}: 생성 채점 잎(eval.generation — 기준점 A0 와 같은 설정)")
    uses = yaml.safe_load((REC / "flows" / "research.yaml").read_text(encoding="utf-8"))["uses"]
    if "ev_final_pool" not in uses:
        probs.append("흐름 research uses 에 ev_final_pool 없음")
    return probs


def test_d2_0664_pool_is_read_only_by_baseline_and_final(stages, cfg):
    assert p_pool_readers(stages, cfg) == []


def test_d2_0664_negative_pool_readers(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["ev_sft_c"]["runs"][0]["consumes"]["suite"] = POOL  # 학습률 고르기에 505
    assert p_pool_readers(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["forgetting_probe"]["runs"][0]["consumes"]["dev"] = ["art://pbench/suite-tune-v0@approved", POOL]  # 경보 재료에 505
    assert p_pool_readers(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["ev_final_pool"]["runs"][0]["consumes"]["model_native"] = "art://sft/sft-pilot5-b1-qwen3-4b@approved"  # 파일럿을 최종 묶음으로
    assert p_pool_readers(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["ev_final_pool"]["runs"][0]["outputs"]["results"] = "ev-sft-b1-s1-tune-pool-qwen3-4b"
    assert p_pool_readers(bad, cfg)
