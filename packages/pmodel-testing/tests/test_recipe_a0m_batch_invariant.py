# SPDX-License-Identifier: Apache-2.0
"""측정 전용 생성 채점의 배치 불변 정책 배선 시험(계약 docs/tools/eval.md §39 · 장부 D2-0668 — 2026-11-24 contract-designer).

저장소의 레시피·설정만 읽는다(output/·GPU 없음). 「문제 목록」을 돌려주는 함수 하나를 두고 진짜 레시피 = 빈 목록,
일부러 망가뜨린 사본 = 비지 않음(음성 대조)을 함께 본다.
① 파라미터 batch_invariant 를 받는 run = 측정 전용 생성 채점 여섯(a0m_gen_*)뿐 — 그 밖의 모든 run(a0_* · ev_* · a0m_validity 등)은
   그 파라미터가 없어 도구 기본값 required(반드시 켬). 그 설정 잎(eval.measure_only.batch_invariant)을 읽는 run 도 여섯뿐.
② 여섯의 값 = best_effort, eval 파라미터 모델을 지남, 명령 evaluate · 생성 채점(generate_parse) · 엔진 vllm · 모델 목록 = 측정 전용 목록.
③ 여섯은 짝 A0 단계(a0_gen_*)와 batch_invariant 하나만 다름(같은 묶음·같은 설정 잎·같은 산출 이름).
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
sys.path.insert(0, str(ROOT / "packages" / "pmodel-core" / "src"))
sys.path.insert(0, str(ROOT / "tools" / "eval" / "src"))
from pmodel_core.recipe import cfg_get, read_base_config  # noqa: E402
from pmodel_eval.params import EvalParams  # noqa: E402

KEY = "eval.measure_only.batch_invariant"
LIST = "base_model.model_choice.measure_only"
PAIRS = {  # 측정 전용 생성 채점 → 짝 A0 단계
    "a0m_gen_tune": "a0_gen_tune",
    "a0m_gen_tune_pool": "a0_gen_tune_pool",
    "a0m_gen_watch_kmmlu_redux": "a0_gen_watch_kmmlu_redux",
    "a0m_gen_watch_kmmlu_pro": "a0_gen_watch_kmmlu_pro",
    "a0m_gen_watch_haerae": "a0_gen_watch_haerae",
    "a0m_gen_watch_mmlu_pro": "a0_gen_watch_mmlu_pro",
}


@pytest.fixture(scope="module")
def stages() -> dict:
    return yaml.safe_load((REC / "recipe.yaml").read_text(encoding="utf-8"))["stages"]


@pytest.fixture(scope="module")
def cfg() -> dict:
    return read_base_config(REC)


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


def problems(stages: dict, cfg: dict) -> list[str]:
    probs = [f"단계 없음: {s}" for s in (*PAIRS, *PAIRS.values()) if s not in stages]
    # ① 받는 run·읽는 run = 여섯뿐
    for s, st in stages.items():
        for r in st.get("runs") or []:
            pfc = r.get("params_from_config") or {}
            at = f"{s}/{r.get('id')}"
            reads = [k for k, v in pfc.items() if v == KEY or str(v).startswith("eval.measure_only")]
            if s in PAIRS:
                if pfc.get("batch_invariant") != KEY:
                    probs.append(f"{at}: batch_invariant ← {KEY} 배선 없음(측정 전용 생성 채점)")
                if reads != ["batch_invariant"]:
                    probs.append(f"{at}: 측정 전용 잎을 읽는 파라미터가 batch_invariant 하나가 아님 — {reads}")
            else:
                if "batch_invariant" in pfc:
                    probs.append(f"{at}: 측정 전용 밖의 run 이 batch_invariant 를 받음(기본 required 여야 함)")
                if reads:
                    probs.append(f"{at}: 측정 전용 밖의 run 이 {KEY} 를 읽음 — {reads}")
    # ② 값·파라미터 모델·명령·목록
    if cfg_get(cfg, KEY) != "best_effort":
        probs.append(f"{KEY} = {cfg_get(cfg, KEY)!r} — best_effort 여야 함(eval.md §39)")
    for s in PAIRS:
        st = stages.get(s) or {}
        if st.get("tool") != "eval" or st.get("command") != "evaluate":
            probs.append(f"{s}: eval evaluate 가 아님")
        for r in st.get("runs") or []:
            at = f"{s}/{r.get('id')}"
            if (r.get("each_model") or {}).get("list") != LIST:
                probs.append(f"{at}: 모델 목록이 {LIST} 가 아님")
            try:
                p = EvalParams.model_validate(raw_params(r, cfg))
            except Exception as e:  # noqa: BLE001 — pydantic 문구 그대로
                probs.append(f"{at}: eval 파라미터 모델 거부 — {e}")
                continue
            if p.batch_invariant != "best_effort":
                probs.append(f"{at}: batch_invariant = {p.batch_invariant}")
            if list(p.scoring or []) != ["generate_parse"] or p.engine != "vllm":
                probs.append(f"{at}: 생성 채점(generate_parse · vllm)이 아님 — {p.scoring} · {p.engine}")
    # ③ 짝 A0 와 batch_invariant 하나만 다름
    for m, a in PAIRS.items():
        if m not in stages or a not in stages:
            continue
        mr, ar = stages[m]["runs"], stages[a]["runs"]
        if len(mr) != 1 or len(ar) != 1:
            probs.append(f"{m}·{a}: run 수 {len(mr)}·{len(ar)}")
            continue
        mp = {k: v for k, v in (mr[0].get("params_from_config") or {}).items() if k != "batch_invariant"}
        if mp != (ar[0].get("params_from_config") or {}):
            probs.append(f"{m}: 짝 {a} 와 batch_invariant 밖의 설정 잎이 다름")
        if mr[0].get("consumes", {}).get("suite") != ar[0].get("consumes", {}).get("suite"):
            probs.append(f"{m}: 짝 {a} 와 묶음이 다름")
        if mr[0].get("outputs") != ar[0].get("outputs"):
            probs.append(f"{m}: 짝 {a} 와 산출 이름이 다름")
    return probs


def test_bi_only_the_six_measure_only_generation_runs_get_best_effort(stages, cfg):
    assert problems(stages, cfg) == []


def _first_run(stages: dict, s: str) -> dict:
    return stages[s]["runs"][0]


def test_bi_negative_controls(stages, cfg):
    cases = []
    # 여섯 가운데 하나에서 뺌
    s1 = copy.deepcopy(stages)
    del _first_run(s1, "a0m_gen_watch_haerae")["params_from_config"]["batch_invariant"]
    cases.append(("측정 전용 하나에서 뺌", s1, cfg))
    # 학습·연구 갈래 측정(A0)에 더함
    s2 = copy.deepcopy(stages)
    _first_run(s2, "a0_gen_tune")["params_from_config"]["batch_invariant"] = KEY
    cases.append(("A0 에 더함", s2, cfg))
    # 하네스 관문(엔진 없음)에 더함
    s3 = copy.deepcopy(stages)
    _first_run(s3, "a0m_validity")["params_from_config"]["batch_invariant"] = KEY
    cases.append(("a0m_validity 에 더함", s3, cfg))
    # 학습 산출 평가(ev_*) 하나에 더함
    s4 = copy.deepcopy(stages)
    ev = next(s for s, st in s4.items() if s.startswith("ev_") and st.get("command") == "evaluate")
    _first_run(s4, ev)["params_from_config"]["batch_invariant"] = KEY
    cases.append((f"{ev} 에 더함", s4, cfg))
    # 값이 required
    c5 = copy.deepcopy(cfg)
    c5["eval"]["measure_only"]["batch_invariant"] = "required"
    cases.append(("값 required", stages, c5))
    # 짝 A0 와 다른 잎을 읽음
    s6 = copy.deepcopy(stages)
    _first_run(s6, "a0m_gen_tune")["params_from_config"]["thinking"] = "eval.generation.scoring"
    cases.append(("짝과 다른 잎", s6, cfg))
    missed = [name for name, st, c in cases if not problems(st, c)]
    assert not missed, f"음성 대조가 잡히지 않음: {missed}"
