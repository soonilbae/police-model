# SPDX-License-Identifier: Apache-2.0
"""배선 회차 CP-w 의 레시피 시험(cpt.md §15.31 · 4B 배선 계획 docs/design/qwen3-4b-current-server.md §10 — W7·W8·W9·W14).

저장소의 레시피·설정·tool.toml 을 읽기만 한다(output/·GPU 없음). 검사마다 「문제 목록」을 돌려주는 함수로 두고,
진짜 레시피 = 빈 목록 · 일부러 망가뜨린 사본 = 비지 않음(음성 대조)을 함께 본다.
① 파라미터: cpt 단계 run 마다 config 에서 실은 값이 cpt 의 파라미터 모델·명령 적합 검사(params.schema·command_fit·lora 짝·구현 여부)를 지남.
   사람이 아직 정하지 않은 값(정점 학습률 cpt.training.lr_peak = null · 감쇠 바닥 cpt.decay_floor = probe)만 「값 없음」으로 남음.
② 갈래 덮어쓰기 사본(config cpt.training.arms)이 정본과 같음 — 탐침 점 = cpt.lr_peak_candidates · 탐침 일정 = 본 일정 + (lr_probe_tokens · warmup_stable) ·
   바닥 후보 = decay_floor 닫힌 값 셋(probe 뺌) · 둘째 시드 = 본 일정 + seed 만 다름 · LoRA 일정 = 본 일정 + micro_batch × grad_accum = cpt.lora_arm.grad_accum(시드는 전체와 짝).
③ 갈래 표(two-lines-post-training.md §7.1a — 2×2): 사전학습은 전체·LoRA 두 벌 × 시드 stop_rule.pilot_seeds · 방식 요인 cpt_method 를 바꾸는 갈래가 LoRA 사전학습 ·
   전체 run 은 base_model.training_method(full)·cpt.training.lr_peak, LoRA run 은 cpt.lora_arm 셋.
④ 되새김 0: 학습 자료는 blend_main·blend_pilot 산출뿐이고 그 둘은 cpt.replay_ratio(= 0.0)를 읽음 — 시범 단계는 시범 자료, 탐침·본 CPT 는 본 자료.
⑤ 망각 문항 원천 = A0-w 의 forgetting_probe base run(each_model base_model.replication — 〔D2-0716 ①〕 옛 primary) 산출의 판 고정 참조, 출발 = 같은 4B 기반 checkpoint.
⑥ 출발 전 점검 짝: 학습 run 의 점검 입력은 같은 학습 자료·같은 init 로 만든 점검 단계의 승인 산출이고 장비 쪽 칸(cpt checks.equipment_of)이 같음.
⑦ stable → pretrain 이음: 바닥 탐침 run 셋 = 바닥 후보 셋, 이어 받는 상태 = 첫 시드 stable 의 train_state 승인 산출, 나머지 입력·설정 = stable 과 같음.
⑧ 장비: 전체 학습 num_gpus ← compute.gpus(FSDP2 두 장) · LoRA 는 싣지 않음(= 한 장) · 점검의 gpu_peak_tflops ← compute.gpu_peak_bf16_tflops ·
   산출 이름 끝 -<Qwen 4B 줄(replication 첫 이름 — 옛 primary)의 기반 이름> · 새 단계는 흐름 research 의 uses 안.
"""

from __future__ import annotations

import copy
import hashlib
import re
import sys
import tomllib
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")
pytest.importorskip("pydantic")

ROOT = Path(__file__).resolve().parents[3]
REC = ROOT / "recipes" / "police"
sys.path.insert(0, str(ROOT / "packages" / "pmodel-core" / "src"))
sys.path.insert(0, str(ROOT / "tools" / "cpt" / "src"))
from pmodel_core.recipe import cfg_get, read_base_config  # noqa: E402
from pmodel_cpt import checks as CK  # noqa: E402
from pmodel_cpt.params import TrainParams  # noqa: E402

ART = re.compile(r"^art://([^/]+)/([^@]+)@(.+)$")
CPT_STAGES = {
    "cpt_preflight_main": "preflight",
    "cpt_lr_probe": "train",
    "cpt_preflight_pilot": "preflight",
    "cpt_preflight_pilot_lora": "preflight",
    "cpt_pilot_full_s1_stable": "stable",
    "cpt_pilot_full_s1_floor": "pretrain",
    "cpt_pilot_full_s2": "pretrain",
    "cpt_pilot_lora": "pretrain",
    "cpt_main": "pretrain",
}
PILOT_STAGES = ("cpt_preflight_pilot", "cpt_preflight_pilot_lora", "cpt_pilot_full_s1_stable",
                "cpt_pilot_full_s1_floor", "cpt_pilot_full_s2", "cpt_pilot_lora")
MAIN_STAGES = ("cpt_preflight_main", "cpt_lr_probe", "cpt_main")
ROLE_PARAMS = ("train", "init", "preflight", "probe", "resume_from")
TWO_BY_TWO = ("cpt_then_sft_replay0", "lora_cpt_lora_sft_replay0", "lora_cpt_full_sft_replay0", "full_cpt_lora_sft_replay0")
#: 사람이 아직 정하지 않은 값 — 그 run 은 지금 「값 없음」(param_value_missing)으로 시작하지 않는 것이 정상(D2-0563 ③④)
HUMAN_PENDING = {"cpt.training.lr_peak": None, "cpt.decay_floor": "probe"}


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


def qwen_line(cfg: dict) -> str:
    """Qwen 4B 사슬의 기반 이름 — 〔D2-0716 ①〕 주 모델이 Gemma-4-12B 로 바뀐 뒤 이 사슬은 비교·재현 줄(base_model.replication 의 첫 이름 · 옛 primary).
    forgetting_probe 의 base run 이 이 목록을 each_model 로 펼침(설계 docs/design/qwen3-4b-current-server.md §15.1)."""
    return cfg_get(cfg, "base_model.replication")[0]


def suffix(cfg: dict) -> str:
    return str(qwen_line(cfg)).removesuffix("-base")


def runs_of(stages: dict) -> list[tuple[str, str, dict]]:
    return [(s, CPT_STAGES[s], r) for s in CPT_STAGES if s in stages for r in stages[s]["runs"]]


def producer(stages: dict, name: str) -> tuple[str, dict, str] | None:
    """산출 이름 → (단계, run, 역할) — cpt 단계 안에서."""
    for s, _cmd, r in runs_of(stages):
        for role, out in (r.get("outputs") or {}).items():
            if out == name:
                return s, r, role
    return None


def raw_params(run: dict, cfg: dict) -> dict:
    """spine 이 도구에 넘길 파라미터의 모양 — 역할 참조는 자리표시 ArtRef(같은 참조 = 같은 content_id), 나머지는 config 값."""
    out: dict = {}
    for role, ref in (run.get("consumes") or {}).items():
        h = hashlib.sha256(ref.encode()).hexdigest()
        out[role] = {"ref": ref, "content_id": f"merkle:sha256:{h}", "path": f"<output>/{h[:12]}"}
    for k, key in (run.get("params_from_config") or {}).items():
        out[k] = copy.deepcopy(cfg_get(cfg, key))
    return out


def built(run: dict, cfg: dict) -> TrainParams:
    return TrainParams.model_validate(raw_params(run, cfg))


# ── ① 파라미터 ───────────────────────────────────────────────────────────


def p_param_fit(stages: dict, cfg: dict) -> tuple[list[str], dict[str, list[str]]]:
    """(문제, run → 사람 값 대기 목록). 대기는 HUMAN_PENDING 키를 읽고 그 값이 지금 비어 있을 때만 허용."""
    probs: list[str] = []
    pending: dict[str, list[str]] = {}
    missing_stages = [s for s in CPT_STAGES if s not in stages]
    probs += [f"단계 없음: {s}" for s in missing_stages]
    for s, cmd, r in runs_of(stages):
        at = f"{s}/{r['id']}"
        if stages[s].get("tool") != "cpt" or stages[s].get("command") != cmd:
            probs.append(f"{at}: tool/command = {stages[s].get('tool')}/{stages[s].get('command')} — cpt/{cmd} 여야 함")
            continue
        try:
            p = built(r, cfg)
        except Exception as e:  # noqa: BLE001 — pydantic 오류 문구를 그대로 보임
            probs.append(f"{at}: 파라미터 모델 거부 — {e}")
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
        waits = []
        if lr_missing:
            if pfc.get("lr_peak") in HUMAN_PENDING and cfg_get(cfg, pfc["lr_peak"]) == HUMAN_PENDING[pfc["lr_peak"]]:
                waits.append(pfc["lr_peak"])
            else:
                probs.append(f"{at}: 예상 밖 값 없음 — {lr_missing}")
        if fl_missing:
            if pfc.get("decay_floor") in HUMAN_PENDING and cfg_get(cfg, pfc["decay_floor"]) == HUMAN_PENDING[pfc["decay_floor"]]:
                waits.append(pfc["decay_floor"])
            else:
                probs.append(f"{at}: 예상 밖 값 없음 — {fl_missing}")
        if waits:
            pending[at] = waits
    return probs, pending


# ── ② 갈래 덮어쓰기 사본 ───────────────────────────────────────────────────


def _diff(a: dict, b: dict) -> set[str]:
    return {k for k in set(a) | set(b) if a.get(k, object()) != b.get(k, object())}


def decay_floor_values() -> list[str]:
    tt = tomllib.loads((ROOT / "tools" / "cpt" / "tool.toml").read_text(encoding="utf-8"))
    return [v for v in tt["parameters"]["decay_floor"]["enum"] if v != "probe"]


def p_arms_copies(cfg: dict) -> list[str]:
    probs: list[str] = []
    arms = cfg_get(cfg, "cpt.training.arms", None) or {}
    base = cfg_get(cfg, "cpt.training.schedule")
    lp = arms.get("lr_probe_schedule") or {}
    if _diff(lp, base) != {"budget_tokens", "decay"}:
        probs.append(f"lr_probe_schedule 이 본 일정과 다른 칸 {sorted(_diff(lp, base))} — budget_tokens·decay 둘이어야 함")
    if lp.get("budget_tokens") != cfg_get(cfg, "cpt.training.lr_probe_tokens"):
        probs.append(f"lr_probe_schedule.budget_tokens {lp.get('budget_tokens')} ≠ cpt.training.lr_probe_tokens")
    if lp.get("decay") != "warmup_stable":
        probs.append(f"lr_probe_schedule.decay = {lp.get('decay')!r} — warmup_stable 이어야 함(cpt.md §15.4)")
    cands = list(cfg_get(cfg, "cpt.lr_peak_candidates"))
    got = [(arms.get(f"lr_probe_{i}") or {}).get("lr_peak") for i in range(1, len(cands) + 1)]
    extra = sorted(k for k in arms if re.fullmatch(r"lr_probe_\d+", k) and int(k.rsplit("_", 1)[1]) > len(cands))
    if got != cands or extra:
        probs.append(f"탐침 점 사본 {got}(+{extra}) ≠ cpt.lr_peak_candidates {cands}")
    floors = decay_floor_values()
    fk = sorted(k.removeprefix("floor_") for k in arms if k.startswith("floor_"))
    if fk != sorted(floors) or any((arms.get(f"floor_{f}") or {}).get("decay_floor") != f for f in floors):
        probs.append(f"바닥 후보 사본 {fk} — decay_floor 닫힌 값 {floors} 와 같고 값 = 이름이어야 함")
    s2 = arms.get("full_seed_2_schedule") or {}
    if _diff(s2, base) != {"seed"}:
        probs.append(f"full_seed_2_schedule 이 본 일정과 다른 칸 {sorted(_diff(s2, base))} — seed 하나여야 함")
    # cpt.lora_arm.grad_accum 의 뜻 = 걸음당 시퀀스 수(D2-0597 「걸음 = 64 시퀀스」) — 도구 칸으로는 micro_batch × grad_accum(cpt.md §13.2 G).
    # 〔TP-contract 2026-11-29 — §15.40 ⑤〕 배치 4×16 이 같은 걸음이므로 두 칸은 곱으로 대조하고 나머지 칸만 본 일정과 같게 봄
    ga = cfg_get(cfg, "cpt.lora_arm.grad_accum")
    step_keys = {"micro_batch", "grad_accum"}
    l1, l2 = arms.get("lora_seed_1_schedule") or {}, arms.get("lora_seed_2_schedule") or {}
    for nm, sch, want in (("lora_seed_1_schedule", l1, base), ("lora_seed_2_schedule", l2, {**base, "seed": s2.get("seed")})):
        if _diff(sch, want) - step_keys:
            probs.append(f"{nm} ≠ 본 일정(+ 시드): {sorted(_diff(sch, want) - step_keys)}")
        if (sch.get("micro_batch") or 1) * (sch.get("grad_accum") or 0) != ga:
            probs.append(f"{nm}: micro_batch × grad_accum = {(sch.get('micro_batch') or 1) * (sch.get('grad_accum') or 0)} ≠ cpt.lora_arm.grad_accum {ga}(걸음당 시퀀스 수)")
    return probs


# ── ③ 갈래 표 ────────────────────────────────────────────────────────────


def cpt_model_runs(stages: dict) -> list[tuple[str, dict]]:
    """시범 사전학습의 「모델이 되는」 run — stable 은 바닥 탐침이 이어 받아 그 run 이 시드 하나를 맡음."""
    return [(s, r) for s, cmd, r in runs_of(stages) if s in PILOT_STAGES and cmd == "pretrain"]


def p_arm_table(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    seeds = cfg_get(cfg, "stop_rule.pilot_seeds")
    psa = set(cfg_get(cfg, "experiments.primary_size_arms"))
    probs += [f"primary_size_arms 에 2×2 갈래 {a} 없음" for a in TWO_BY_TWO if a not in psa]
    probs += [f"experiments.arms.{a} 가 꺼짐" for a in TWO_BY_TWO if cfg_get(cfg, f"experiments.arms.{a}") is not True]
    ac = cfg_get(cfg, "experiments.arm_changes")
    lora_arms = {a for a in TWO_BY_TWO if "cpt_method" in (ac.get(a) or {}).get("changes", [])}
    if lora_arms != {"lora_cpt_lora_sft_replay0", "lora_cpt_full_sft_replay0"}:
        probs.append(f"LoRA 사전학습 갈래(요인 cpt_method) = {sorted(lora_arms)} — 표 (2)(3) 이어야 함")
    full, lora = {}, {}
    for s, r in cpt_model_runs(stages):
        pfc = r.get("params_from_config") or {}
        m = cfg_get(cfg, pfc.get("training_method", "base_model.training_method"))
        seed = cfg_get(cfg, pfc["schedule"])["seed"]
        if m == "lora":
            if (pfc.get("training_method"), pfc.get("lora"), pfc.get("lr_peak")) != (
                    "cpt.lora_arm.training_method", "cpt.lora_arm.adapter", "cpt.lora_arm.lr_peak"):
                probs.append(f"{s}/{r['id']}: LoRA run 은 cpt.lora_arm 의 training_method·adapter·lr_peak 를 읽어야 함")
            lora.setdefault(seed, []).append(f"{s}/{r['id']}")
        else:
            if (pfc.get("training_method"), pfc.get("lr_peak"), "lora" in pfc) != ("base_model.training_method", "cpt.training.lr_peak", False):
                probs.append(f"{s}/{r['id']}: 전체 run 은 base_model.training_method·cpt.training.lr_peak 를 읽고 lora 를 싣지 않음")
            if m != "full":
                probs.append(f"{s}/{r['id']}: base_model.training_method = {m!r}")
            full.setdefault(seed, []).append(f"{s}/{r['id']}")
    # 전체: 첫 시드 = 바닥 탐침 셋(사람이 하나를 고름 — 한 시드), 둘째 시드 = 한 run
    if len(full) != seeds or len(lora) != seeds:
        probs.append(f"시드 수 — 전체 {sorted(full)} · LoRA {sorted(lora)} · stop_rule.pilot_seeds {seeds}")
    if set(full) != set(lora):
        probs.append(f"LoRA 시드 {sorted(lora)} ≠ 전체 시드 {sorted(full)} — 같은 시퀀스 순서의 짝이어야 함(cpt.md §15.24 ③)")
    if any(len(v) != 1 for v in lora.values()):
        probs.append(f"LoRA 시드마다 run 하나: {lora}")
    floor_seed = {cfg_get(cfg, r["params_from_config"]["schedule"])["seed"] for r in stages.get("cpt_pilot_full_s1_floor", {}).get("runs", [])}
    if len(floor_seed) != 1 or any(len(v) != 1 for k, v in full.items() if k not in floor_seed):
        probs.append(f"전체 시드: 바닥 탐침 셋이 한 시드 {floor_seed}, 나머지 시드는 run 하나 — {full}")
    return probs


# ── ④ 되새김 0 ───────────────────────────────────────────────────────────


def p_replay0(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    if cfg_get(cfg, "cpt.replay_ratio") != 0.0:
        probs.append(f"cpt.replay_ratio = {cfg_get(cfg, 'cpt.replay_ratio')} — 시범 2×2·본 CPT 는 되새김 0(D2-0603 ①·D2-0590)")
    want = {}
    for b in ("blend_main", "blend_pilot"):
        r = stages[b]["runs"][0]
        if (r.get("params_from_config") or {}).get("replay_ratio") != "cpt.replay_ratio":
            probs.append(f"{b}: replay_ratio ← cpt.replay_ratio 여야 함")
        want[b] = f"art://mix/{r['outputs']['binidx']}@approved"
    for s, _cmd, r in runs_of(stages):
        t = (r.get("consumes") or {}).get("train")
        exp = want["blend_pilot"] if s in PILOT_STAGES else want["blend_main"]
        if t != exp:
            probs.append(f"{s}/{r['id']}: 학습 자료 {t} — {exp} 여야 함")
    return probs


# ── ⑤ 망각 문항 · 출발 ─────────────────────────────────────────────────────


def p_probe_source(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    primary = qwen_line(cfg)   # 〔D2-0716 ①〕 옛 primary — Qwen 4B 사슬의 출발
    fp = next((r for r in stages["forgetting_probe"]["runs"] if r["id"] == "base"), None)
    if fp is None or fp.get("each_model", {}).get("list") != "base_model.replication":
        return ["forgetting_probe 에 each_model base_model.replication 인 base run 이 없음(A0-w · D2-0716 ① 뒤 Qwen 4B 줄)"]
    pname = f"{fp['outputs']['probe']}.{primary}"
    mtool, mname, malias = parse(fp["consumes"]["model"])
    init = f"art://{mtool}/{mname}.{primary}@{malias}"
    for s, cmd, r in runs_of(stages):
        c = r.get("consumes") or {}
        if c.get("init") != init:
            probs.append(f"{s}/{r['id']}: init {c.get('init')} — probe 의 출발 모델 {init} 와 같아야 함")
        if cmd == "train":
            continue
        if "probe" not in c:
            probs.append(f"{s}/{r['id']}: probe 없음(stable·pretrain 필수 — 점검은 ⑤b 를 위해 받음)")
            continue
        tool, name, alias = parse(c["probe"])
        if (tool, name) != ("eval", pname) or not re.fullmatch(r"v[1-9][0-9]*", alias):
            probs.append(f"{s}/{r['id']}: probe {c['probe']} — art://eval/{pname}@v<N>(A0-w 산출의 판 고정)이어야 함")
    pins = sorted({(r.get("consumes") or {}).get("probe") for _s, _c, r in runs_of(stages)} - {None})
    if len(pins) > 1:
        probs.append(f"probe 참조가 갈림 {pins} — 같은 init 의 학습은 같은 문항·같은 기준 점수(판 번호를 고칠 때 한꺼번에)")
    return probs


# ── ⑥ 점검 짝 ────────────────────────────────────────────────────────────


def p_preflight_pairing(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    for s, cmd, r in runs_of(stages):
        if cmd == "preflight":
            continue
        ref = (r.get("consumes") or {}).get("preflight")
        if ref is None:
            probs.append(f"{s}/{r['id']}: 점검 입력 없음(본 크기 학습은 승인된 점검 필수 — 탐침도 배선으로 필수, cpt.md §15.2)")
            continue
        tool, name, alias = parse(ref)
        pr = producer(stages, name)
        if tool != "cpt" or alias != "approved" or pr is None or CPT_STAGES[pr[0]] != "preflight":
            probs.append(f"{s}/{r['id']}: 점검 {ref} — cpt 점검 단계의 @approved 산출이어야 함")
            continue
        ps, prun, _ = pr
        for k in ("train", "init"):
            if prun["consumes"].get(k) != r["consumes"].get(k):
                probs.append(f"{s}/{r['id']}: {k} 가 점검 {ps} 와 다름")
        try:
            a, b = CK.equipment_of(built(r, cfg)), CK.equipment_of(built(prun, cfg))
        except Exception as e:  # noqa: BLE001
            probs.append(f"{s}/{r['id']}: 파라미터 모델 거부 — {e}")
            continue
        if a != b:
            probs.append(f"{s}/{r['id']}: 장비 쪽 칸이 점검 {ps} 와 다름 {sorted(k for k in a if a[k] != b[k])}(preflight_mismatch)")
    lr = stages.get("cpt_lr_probe", {}).get("runs", [])
    if any(parse(r["consumes"]["preflight"])[1] != f"cpt-preflight-main-{suffix(cfg)}" for r in lr if "preflight" in (r.get("consumes") or {})):
        probs.append("학습률 탐침은 본 자료의 점검(cpt_preflight_main)을 받아야 함(cpt.md §15.10)")
    return probs


# ── ⑦ stable → pretrain ──────────────────────────────────────────────────


def p_chain(stages: dict) -> list[str]:
    probs: list[str] = []
    st = stages["cpt_pilot_full_s1_stable"]["runs"][0]
    state = f"art://cpt/{st['outputs']['train_state']}@approved"
    runs = stages["cpt_pilot_full_s1_floor"]["runs"]
    if sorted(r["id"] for r in runs) != sorted(decay_floor_values()):
        probs.append(f"바닥 탐침 run {sorted(r['id'] for r in runs)} ≠ 바닥 후보 {decay_floor_values()}")
    st_pfc = dict(st["params_from_config"])
    for r in runs:
        c = dict(r["consumes"])
        if c.pop("resume_from", None) != state:
            probs.append(f"floor/{r['id']}: resume_from — {state} 여야 함")
        if c != st["consumes"]:
            probs.append(f"floor/{r['id']}: 입력이 stable 과 다름 {sorted(_diff(c, st['consumes']))}")
        pfc = dict(r["params_from_config"])
        if pfc.get("decay_floor") != f"cpt.training.arms.floor_{r['id']}.decay_floor":
            probs.append(f"floor/{r['id']}: decay_floor ← cpt.training.arms.floor_{r['id']}.decay_floor 여야 함")
        for k in ("decay_floor", "merge", "merge_k"):
            pfc.pop(k, None)
        if pfc != st_pfc:
            probs.append(f"floor/{r['id']}: 설정이 stable 과 다름 {sorted(_diff(pfc, st_pfc))}(edges.resume_same)")
    for s in ("cpt_pilot_full_s2", "cpt_pilot_lora", "cpt_main"):
        for r in stages[s]["runs"]:
            if (r.get("params_from_config") or {}).get("decay_floor") != "cpt.decay_floor":
                probs.append(f"{s}/{r['id']}: 바닥은 사람이 고른 cpt.decay_floor(바닥 탐침을 다시 하지 않음)")
    return probs


# ── ⑧ 장비 · 이름 · 흐름 ─────────────────────────────────────────────────


def p_device_names_flow(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    sfx = suffix(cfg)
    for s, cmd, r in runs_of(stages):
        at, pfc = f"{s}/{r['id']}", r.get("params_from_config") or {}
        lora = cfg_get(cfg, pfc.get("training_method", "base_model.training_method")) == "lora"
        for k, v in (("gpus", "compute.gpus"), ("gpu_memory_gb", "compute.gpu_memory_gb"), ("headroom_share", "compute.train_memory_headroom_share")):
            if pfc.get(k) != v:
                probs.append(f"{at}: {k} ← {v}(cpt.md §14.3)")
        if lora and "num_gpus" in pfc:
            probs.append(f"{at}: LoRA 는 한 장(num_gpus 를 싣지 않음 — 시드 둘을 장마다)")
        if not lora and pfc.get("num_gpus") != "compute.gpus":
            probs.append(f"{at}: 전체 학습은 num_gpus ← compute.gpus(FSDP2 — cpt.md §14.4)")
        if cmd == "preflight" and (pfc.get("gpu_peak_tflops"), pfc.get("early_window_tolerance"), pfc.get("preflight_check")) != (
                "compute.gpu_peak_bf16_tflops", "mix.share_tolerance.share_abs", "cpt.training.preflight"):
            probs.append(f"{at}: 점검 설정 셋 — gpu_peak_tflops ← compute.gpu_peak_bf16_tflops · early_window_tolerance ← mix.share_tolerance.share_abs · preflight_check ← cpt.training.preflight")
        if cmd in ("stable", "pretrain") and (pfc.get("forgetting_alarm"), pfc.get("domain_alarm")) != (
                "cpt.training.forgetting_alarm", "cpt.training.domain_alarm"):
            probs.append(f"{at}: 학습 중 경보 둘 ← cpt.training.forgetting_alarm·domain_alarm")
        for role, out in (r.get("outputs") or {}).items():
            if not out.endswith(f"-{sfx}"):
                probs.append(f"{at}: 산출 {role} = {out} — 이름 끝 -{sfx}(모델에 묶인 산출 — 이전 뒤 다른 크기와 별칭이 섞이지 않게)")
    names = [o for _s, _c, r in runs_of(stages) for o in (r.get("outputs") or {}).values()]
    dup = sorted({n for n in names if names.count(n) > 1})
    probs += [f"산출 이름 중복 {n}" for n in dup]
    uses = yaml.safe_load((REC / "flows" / "research.yaml").read_text(encoding="utf-8"))["uses"]
    probs += [f"흐름 research uses 에 {s} 없음" for s in CPT_STAGES if s not in uses]
    return probs


# ── 시험 ──────────────────────────────────────────────────────────────────


def test_cpw_params_pass_the_cpt_parameter_model_and_only_human_values_are_pending(stages, cfg):
    probs, pending = p_param_fit(stages, cfg)
    assert probs == []
    # 지금 사람 값이 비어 있는 run — 학습률 탐침·점검은 기다릴 값이 없어야 함(순서: 점검 → 탐침 → 사람 학습률 → …)
    for at in pending:
        assert not at.startswith(("cpt_preflight", "cpt_lr_probe")), (at, pending[at])


def test_cpw_negative_param_fit(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["cpt_preflight_main"]["runs"][0]["params_from_config"]["lr_peak"] = "cpt.lora_arm.lr_peak"  # 점검은 정점을 받지 않음
    assert p_param_fit(bad, cfg)[0]
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_full_s1_stable"]["runs"][0]["params_from_config"]["decay_floor"] = "cpt.decay_floor"  # stable 은 바닥을 받지 않음
    assert p_param_fit(bad, cfg)[0]
    bad = copy.deepcopy(stages)
    del bad["cpt_pilot_lora"]["runs"][0]["params_from_config"]["lora"]  # training_method lora ↔ lora 짝
    assert p_param_fit(bad, cfg)[0]
    bad = copy.deepcopy(stages)
    bad["cpt_lr_probe"]["runs"][0]["params_from_config"]["checkpoints"] = "cpt.training.checkpoints"  # train 은 평가 지점을 받지 않음
    assert p_param_fit(bad, cfg)[0]


def test_cpw_arm_copies_equal_their_canonical_values(cfg):
    assert p_arms_copies(cfg) == []


def test_cpw_negative_arm_copies(cfg):
    for path, val in (("cpt.training.arms.lr_probe_2.lr_peak", 4.0e-5), ("cpt.training.arms.lora_seed_1_schedule.seq_len", 4096),
                      ("cpt.training.arms.full_seed_2_schedule.seed", 0), ("cpt.training.arms.lr_probe_schedule.decay", "wsd"),
                      ("cpt.training.arms.floor_tenth.decay_floor", "zero")):
        bad = copy.deepcopy(cfg)
        *head, leaf = path.split(".")
        cfg_get(bad, ".".join(head))[leaf] = val
        assert p_arms_copies(bad), path
    bad = copy.deepcopy(cfg)
    bad["cpt"]["training"]["schedule"]["warmup_share"] = 0.02  # 정본을 바꾸고 사본을 두면 실패
    assert p_arms_copies(bad)


def test_cpw_stages_match_the_two_by_two_arm_table(stages, cfg):
    assert p_arm_table(stages, cfg) == []


def test_cpw_negative_arm_table(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_lora"]["runs"].pop()  # LoRA 시드 하나
    assert p_arm_table(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_lora"]["runs"][1]["params_from_config"]["schedule"] = "cpt.training.arms.lora_seed_1_schedule"  # 시드 둘이 같음
    assert p_arm_table(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_full_s2"]["runs"][0]["params_from_config"]["lr_peak"] = "cpt.lora_arm.lr_peak"
    assert p_arm_table(bad, cfg)


def test_cpw_replay_zero_and_pilot_vs_main_material(stages, cfg):
    assert p_replay0(stages, cfg) == []


def test_cpw_negative_replay0(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_lora"]["runs"][0]["consumes"]["train"] = "art://mix/blend-main-qwen3-4b@approved"
    assert p_replay0(bad, cfg)
    badc = copy.deepcopy(cfg)
    badc["cpt"]["replay_ratio"] = 0.05
    assert p_replay0(stages, badc)


def test_cpw_probe_source_is_a0w_and_init_is_the_same_base(stages, cfg):
    assert p_probe_source(stages, cfg) == []


def test_cpw_negative_probe_source(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["cpt_main"]["runs"][0]["consumes"]["probe"] = "art://eval/forgetting-probe.qwen3-4b-base@approved"  # 판 고정 아님
    assert p_probe_source(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_full_s2"]["runs"][0]["consumes"]["probe"] = "art://eval/forgetting-probe.qwen3-4b-instruct@v1"
    assert p_probe_source(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_lora"]["runs"][0]["consumes"]["init"] = "art://ckpt/model-ckpt.qwen3-8b-base@gate_passed"
    assert p_probe_source(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_lora"]["runs"][1]["consumes"]["probe"] = "art://eval/forgetting-probe.qwen3-4b-base@v2"  # 한 곳만 고친 판 번호
    assert p_probe_source(bad, cfg)


def test_cpw_training_runs_take_the_matching_approved_preflight(stages, cfg):
    assert p_preflight_pairing(stages, cfg) == []


def test_cpw_negative_preflight_pairing(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_lora"]["runs"][0]["consumes"]["preflight"] = "art://cpt/cpt-preflight-pilot-qwen3-4b@approved"  # 전체 점검으로 LoRA
    assert p_preflight_pairing(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["cpt_lr_probe"]["runs"][0]["consumes"]["preflight"] = "art://cpt/cpt-preflight-pilot-qwen3-4b@approved"
    assert p_preflight_pairing(bad, cfg)
    bad = copy.deepcopy(stages)
    del bad["cpt_preflight_pilot"]["runs"][0]["params_from_config"]["num_gpus"]  # 점검 한 장 · 학습 두 장
    assert p_preflight_pairing(bad, cfg)


def test_cpw_floor_probes_continue_the_first_seed_stable_state(stages):
    assert p_chain(stages) == []


def test_cpw_negative_chain(stages):
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_full_s1_floor"]["runs"].pop()
    assert p_chain(bad)
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_full_s1_floor"]["runs"][0]["params_from_config"]["schedule"] = "cpt.training.arms.full_seed_2_schedule"
    assert p_chain(bad)
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_full_s2"]["runs"][0]["params_from_config"]["decay_floor"] = "cpt.training.arms.floor_zero.decay_floor"
    assert p_chain(bad)


def test_cpw_device_names_and_flow(stages, cfg):
    assert p_device_names_flow(stages, cfg) == []


def test_cpw_negative_device_names_flow(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_lora"]["runs"][0]["params_from_config"]["num_gpus"] = "compute.gpus"
    assert p_device_names_flow(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["cpt_main"]["runs"][0]["outputs"]["final"] = "cpt-main"
    assert p_device_names_flow(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["cpt_preflight_pilot"]["runs"][0]["params_from_config"]["gpu_peak_tflops"] = "compute.gpu_memory_gb"
    assert p_device_names_flow(bad, cfg)


# ── ⑨ 결정 조건 배선 범위(TP-wiring — cpt.md §15.40 ①④) ──────────────────────
KD_LEAF = "cpt.training.kernel_determinism"


def p_kernel_determinism_scope(stages: dict, cfg: dict) -> list[str]:
    """kernel_determinism 을 읽는 cpt run = 여러 장 Gemma 사슬(`*_gemma*` 단계 · num_gpus: compute.gpus) 전부, 그 밖은 0.
    한 장 run 이 읽으면 config 값 tolerance 가 param_invalid(§15.40 ①) — 레시피에서 미리 막음."""
    probs: list[str] = []
    for s, st in stages.items():
        if st.get("tool") != "cpt":
            continue
        for r in st["runs"]:
            pfc = r.get("params_from_config") or {}
            want = "gemma" in s and pfc.get("num_gpus") == "compute.gpus"
            got = pfc.get("kernel_determinism")
            if want and got != KD_LEAF:
                probs.append(f"{s}/{r['id']}: 여러 장 Gemma run 은 {KD_LEAF} 를 읽음(점검·탐침·사전학습 같은 잎 — edges.preflight_same)")
            if not want and got is not None:
                probs.append(f"{s}/{r['id']}: 여러 장 Gemma 사슬 밖 run 은 결정 조건을 싣지 않음(한 장 = bitwise 만 — §15.40 ①)")
    if cfg_get(cfg, KD_LEAF) == "tolerance" and not (cfg_get(cfg, "compute.gpus") or 1) >= 2:
        probs.append(f"{KD_LEAF} = tolerance 인데 compute.gpus < 2 — 읽는 run 이 한 장이 되어 param_invalid")
    return probs


def test_cpw_kernel_determinism_scope(stages, cfg):
    assert p_kernel_determinism_scope(stages, cfg) == []


def test_cpw_negative_kernel_determinism_scope(stages, cfg):
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_lora_gemma"]["runs"][0]["params_from_config"].pop("kernel_determinism")
    assert p_kernel_determinism_scope(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["cpt_pilot_lora"]["runs"][0]["params_from_config"]["kernel_determinism"] = KD_LEAF   # Qwen LoRA 한 장
    assert p_kernel_determinism_scope(bad, cfg)
    bad = copy.deepcopy(stages)
    bad["cpt_main"]["runs"][0]["params_from_config"]["kernel_determinism"] = KD_LEAF   # Qwen 전체 — ⓜ ① 범위 밖
    assert p_kernel_determinism_scope(bad, cfg)
