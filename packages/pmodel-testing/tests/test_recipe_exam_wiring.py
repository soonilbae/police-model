# SPDX-License-Identifier: Apache-2.0
"""배선 회차 EX-w·EG-w — 기출꼴 문항 규칙판·생성판(사람 결정 D2-0689 ①·D2-0694·D2-0700 · 조율자 기록 D2-0695·D2-0701·D2-0703·D2-0704·D2-0705 ·
계약 docs/tools/trainset.md §22.11·§22.22.5·§22.25·§22.26 · docs/tools/examgen.md §9·§10·§17 · docs/tools/mix.md §40) 의 레시피 시험.

저장소의 레시피·설정만 읽는다(output/·네트워크·GPU 없음). 검사마다 「문제 목록」 함수 — 진짜 레시피 = 빈 목록 · 일부러 망가뜨린 사본 = 비지 않음(음성 대조).
① 규칙판: 시트·문항 단계 넷(법령·판례), 법령 문항의 exam_case ← 판례 문항 산출, 판정 파일 잎은 원천마다(시트 하나의 행 전부를 덮어야 함).
② 생성판: 원천 넷 × 풀 → examgen(네트워크 단계 · 풀과 같은 보존 목록) → 시트 → 문항, 같은 원천 사슬끼리 참조가 이어짐.
③ 같은 값 한 곳: 풀·시트·문항 run 이 subjects·in_force_on·extra_statutes·출제 법령 목록을 같은 키로 받음(시트 ↔ 문항 review_mismatch 방지).
④ 섞기: sft_main·sft_instruct_start 의 human 에 규칙판(법령) · 보류 다섯(판례 규칙판 · 생성판 넷 — D2-0818 ⓛ · D2-0826, mix.md §41.1)은 어느 역할에도 없음 · 덧붙임 목록에 exam_style · 도메인 닫힌 목록이 섞기 입력 원천을 모두 덮음.
⑤ 흐름 research 의 uses · compute.network_stages · 결정 값(헌법 001444 · 표본 80 · 상한 0.05 · 참 보기 판정 교재·매뉴얼 켬).
⑥ 판정 탐지력 보정(배선 회차 EJ1-w — examgen.md §20.3·§20.4·§20.9 · D2-0737 ③): examgen_judge_calibration 이 규칙판 법령 시트 + 생성판 시트 넷(판 고정 @v<N>) ·
   풀 넷을 받고, 정답지 판정 파일이 시트마다 둘(저장소 자리·sha) · 문턱 0.85/0.70 · 엔진 공통 칸이 생성 run 과 같은 키 · 네트워크 단계 · 흐름 안.
"""

from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parents[3]
REC = ROOT / "recipes" / "police"
sys.path.insert(0, str(ROOT / "packages" / "pmodel-core" / "src"))
from pmodel_core.recipe import cfg_get, read_base_config  # noqa: E402

ART = re.compile(r"^art://([^/]+)/([^@]+)@(.+)$")
GEN_MODEL = "qwen3-5-122b-a10b"
#: 원천 키 → (정제 산출 이름, 산출 이름 앞머리, 판례만 statute)
SRC = {
    "law": ("law-clean", "law", False),
    "precedent": ("precedent-clean", "precedent", True),
    "police_textbook": ("police-textbook-md-clean", "police-textbook-md", False),
    "police_manual": ("police-manual-md-clean", "police-manual-md", False),
}
RULE_SRC = ("law", "precedent")
SHAPE = {
    "subjects": "trainset.exam.subjects",
    "in_force_on": "trainset.exam.in_force_on",
    "extra_statutes": "trainset.exam.extra_statutes",
    "police_statute_ids_path": "sft.mix.police_statute_ids_path",
    "police_statute_ids_sha256": "sft.mix.police_statute_ids_sha256",
}
BOUND = {
    "marks": "art://prep/clean-marks@approved",
    "registry": "art://pbench/id-registry-study-v0@approved",
    "registry_final": "art://pbench/id-registry-v01@v2",
    "blocklist": "art://pbench/blocklist-v01@v2",
    "near_index": "art://pbench/near-index-v01@v2",
}
MIX = ("sft_main", "sft_instruct_start")
#: 〔SFT-contract 2026-11-29 — D2-0825·D2-0826 · mix.md §41.1〕 섞기 입력에서 보류한 기출꼴 산출 — 판례 규칙판(꼴 모두 표본 80 미만 · 관문 산출 없음) · 생성판 넷(D2-0818 ⓛ)
HELD_EXAM = frozenset({
    "art://trainset/precedent-exam@approved",
    "art://trainset/law-exam-gen@approved",
    "art://trainset/precedent-exam-gen@approved",
    "art://trainset/police-textbook-md-exam-gen@approved",
    "art://trainset/police-manual-md-exam-gen@approved",
})


@pytest.fixture(scope="module")
def stages() -> dict:
    return yaml.safe_load((REC / "recipe.yaml").read_text(encoding="utf-8"))["stages"]


@pytest.fixture(scope="module")
def cfg() -> dict:
    return read_base_config(REC)


@pytest.fixture(scope="module")
def flow() -> list[str]:
    return yaml.safe_load((REC / "flows" / "research.yaml").read_text(encoding="utf-8"))["uses"]


def one(stages: dict, name: str) -> dict:
    runs = stages[name]["runs"]
    assert len(runs) == 1, name
    return runs[0]


def names(stages: dict) -> list[str]:
    out = []
    for s in RULE_SRC:
        out += [f"trainset_exam_sheet_{s}", f"trainset_exam_{s}"]
    for s in SRC:
        out += [f"trainset_exam_pool_{s}", f"examgen_{s}", f"trainset_exam_gen_sheet_{s}", f"trainset_exam_gen_{s}"]
    return out


def _common(r: dict, src: str, name: str, *, clean_role: str = "clean") -> list[str]:
    probs: list[str] = []
    cl, _pre, statute = SRC[src]
    c = r.get("consumes") or {}
    pfc = r.get("params_from_config") or {}
    want_clean = [f"art://prep/{cl}@approved"] if clean_role == "sheet_clean" else f"art://prep/{cl}@approved"
    if c.get(clean_role) != want_clean:
        probs.append(f"{name}: {clean_role} = {c.get(clean_role)!r}(기대 {want_clean!r})")
    for k, v in BOUND.items():
        if c.get(k) != v:
            probs.append(f"{name}: {k} = {c.get(k)!r}(기대 {v} — 같은 원천 다른 trainset 단계와 같은 경계 재료)")
    if statute != ("statute" in c):
        probs.append(f"{name}: statute 입력 유무가 원천({src})과 맞지 않음(판례만)")
    for k, v in SHAPE.items():
        if pfc.get(k) != v:
            probs.append(f"{name}: {k} ← {pfc.get(k)!r}(기대 {v} — 풀·시트·문항이 같은 값 한 곳)")
    if pfc.get("near_dup") != "holdout.near_dup":
        probs.append(f"{name}: near_dup ← {pfc.get('near_dup')!r}")
    return probs


def p_rule(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    for src in RULE_SRC:
        pre = SRC[src][1]
        sh, ex = f"trainset_exam_sheet_{src}", f"trainset_exam_{src}"
        if sh not in stages or ex not in stages:
            probs.append(f"{sh}/{ex} 없음")
            continue
        if (stages[sh]["tool"], stages[sh]["command"]) != ("trainset", "sheet") or (stages[ex]["tool"], stages[ex]["command"]) != ("trainset", "exam"):
            probs.append(f"{src}: 도구·명령이 trainset sheet/exam 이 아님")
        rs, rx = one(stages, sh), one(stages, ex)
        probs += _common(rs, src, sh, clean_role="sheet_clean") + _common(rx, src, ex)
        if rs["params_from_config"].get("frame") != "trainset.sheet_frames.exam_item" or cfg_get(cfg, "trainset.sheet_frames.exam_item") != "exam_item":
            probs.append(f"{sh}: frame 이 exam_item 이 아님")
        if rs["params_from_config"].get("review_sample_n") != "trainset.exam_gate.sample_n":
            probs.append(f"{sh}: review_sample_n ← {rs['params_from_config'].get('review_sample_n')!r}")
        sheet_out = rs["outputs"].get("sheet")
        if rx["consumes"].get("exam_review") != f"art://trainset/{sheet_out}@approved":
            probs.append(f"{ex}: exam_review 가 같은 원천 시트({sheet_out})가 아님")
        px = rx["params_from_config"]
        want = {
            "max_items": f"trainset.exam.max_items.{src}",
            "share_tags_known": "sft.mix.police_share_extra_targets",
            "review_filled_path": f"trainset.exam_gate.filled_path.{src}",
            "review_filled_sha256": f"trainset.exam_gate.filled_sha256.{src}",
            "review_sample_n": "trainset.exam_gate.sample_n",
            "review_max_upper": "trainset.exam_gate.max_upper_95",
            # EX2-w(trainset.md §22.32.8 ⑨ — D2-0737 ①② · D2-0764): 셈 단위 둘(공통) · 보류 꼴(원천마다)
            "review_answer_defect_unit": "trainset.exam_gate.answer_defect_unit",
            "review_easy_defect_unit": "trainset.exam_gate.easy_defect_unit",
            "review_shapes_deferred": f"trainset.exam_gate.shapes_deferred.{src}",
        }
        for k, v in want.items():
            if px.get(k) != v:
                probs.append(f"{ex}: {k} ← {px.get(k)!r}(기대 {v})")
        if rx["outputs"].get("exam") != f"{pre}-exam":
            probs.append(f"{ex}: 산출 이름 {rx['outputs'].get('exam')!r}")
        if rs.get("enabled_by") != rx.get("enabled_by"):
            probs.append(f"{src}: 시트·문항 enabled_by 가 다름")
    if "trainset_exam_law" in stages and "trainset_exam_precedent" in stages:
        law = one(stages, "trainset_exam_law")
        prec_out = one(stages, "trainset_exam_precedent")["outputs"].get("exam")
        # 법령 상한의 판례 연동 해제(D2-0708 ①, 2026-11-28 적용 — trainset.md §22.20 ⑪ · §22.32.8): 판례 문항 0 이면 법령 상한도 0 이 되던 연동을 풂
        if "exam_case" in law["consumes"] or any(str(v) == f"art://trainset/{prec_out}@approved" for v in law["consumes"].values()):
            probs.append("trainset_exam_law: exam_case(판례 문항 산출)를 받음 — 판례 연동은 해제됨(D2-0708 ①)")
        if "law_per_case_max" in law["params_from_config"]:
            probs.append("trainset_exam_law: law_per_case_max 배선 — 판례 연동은 해제됨(D2-0708 ①)")
        prec = one(stages, "trainset_exam_precedent")
        if "exam_case" in prec["consumes"]:
            probs.append("trainset_exam_precedent: exam_case 는 법령 run 만(판례 run 에 주면 inputs.exam_case input_invalid)")
    return probs


def p_gen(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    for src, (_cl, pre, _st) in SRC.items():
        pl, eg, gs, ge = (f"trainset_exam_pool_{src}", f"examgen_{src}", f"trainset_exam_gen_sheet_{src}", f"trainset_exam_gen_{src}")
        if any(n not in stages for n in (pl, eg, gs, ge)):
            probs.append(f"{src}: 생성판 사슬 단계가 빠짐")
            continue
        kinds = [(stages[n]["tool"], stages[n]["command"]) for n in (pl, eg, gs, ge)]
        if kinds != [("trainset", "exam_pool"), ("examgen", "generate"), ("trainset", "sheet"), ("trainset", "exam_gen")]:
            probs.append(f"{src}: 도구·명령 {kinds}")
        rp, re_, rs, rg = (one(stages, n) for n in (pl, eg, gs, ge))
        probs += _common(rp, src, pl) + _common(rs, src, gs, clean_role="sheet_clean") + _common(rg, src, ge)
        pool_ref = f"art://trainset/{rp['outputs'].get('exam_pool')}@approved"
        false_ref = f"art://examgen/{re_['outputs'].get('false')}.{GEN_MODEL}@approved"
        if re_["consumes"].get("pool") != pool_ref:
            probs.append(f"{eg}: pool 이 같은 원천 풀이 아님")
        if re_["consumes"].get("registry") != rp["consumes"].get("registry"):
            probs.append(f"{eg}: registry 가 풀의 보존 목록과 다름(시작 전 inputs.pool_registry_same)")
        if re_.get("each_model") != {"list": "synth.generation.gen_models", "use": "generator"}:
            probs.append(f"{eg}: each_model 배선이 생성 공통과 다름")
        pe = re_["params_from_config"]
        if pe.get("true_vet") != f"examgen.true_vet.{src}" or pe.get("anchor_quota") != f"examgen.anchor_quota.{src}":
            probs.append(f"{eg}: true_vet·anchor_quota 가 원천 잎이 아님")
        if "c2_retry" in pe:
            probs.append(f"{eg}: c2_retry 를 이음(계약 상수 거짓 — 시작 전 param_invalid)")
        if pe.get("scope") != "synth.generation.bulk.scope_value":
            probs.append(f"{eg}: scope ← {pe.get('scope')!r}(전체 산출이 학습 재료 gen.use = train 이어야 섞기에 들어감)")
        for n, r in ((gs, rs), (ge, rg)):
            if r["consumes"].get("pool") != pool_ref or r["consumes"].get("gen_false") != false_ref:
                probs.append(f"{n}: pool·gen_false 가 같은 원천 사슬이 아님")
        if rs["params_from_config"].get("frame") != "trainset.sheet_frames.exam_gen_item" or cfg_get(cfg, "trainset.sheet_frames.exam_gen_item") != "exam_gen_item":
            probs.append(f"{gs}: frame 이 exam_gen_item 이 아님")
        if rg["consumes"].get("exam_gen_review") != f"art://trainset/{rs['outputs'].get('sheet')}@approved":
            probs.append(f"{ge}: exam_gen_review 가 같은 원천 시트가 아님")
        pg = rg["params_from_config"]
        want = {
            "max_items": f"trainset.exam_gen.max_items.{src}",
            "share_tags_known": "sft.mix.police_share_extra_targets",
            "review_filled_path": f"trainset.exam_gen_gate.filled_path.{src}",
            "review_filled_sha256": f"trainset.exam_gen_gate.filled_sha256.{src}",
            "review_sample_n": "trainset.exam_gate.sample_n",
            "review_max_upper": "trainset.exam_gate.max_upper_95",
        }
        for k, v in want.items():
            if pg.get(k) != v:
                probs.append(f"{ge}: {k} ← {pg.get(k)!r}(기대 {v})")
        for k in ("review_answer_defect_unit", "review_easy_defect_unit", "review_shapes_deferred"):
            if k in pg:  # EX2-w: 생성판은 갈래 = 시트 전체라 셈 단위·보류 꼴을 받지 않음(도구 exam 전용 파라미터 — 주면 param_invalid)
                probs.append(f"{ge}: {k} 는 규칙판 문항 run 전용(exam_gen 은 받지 않음)")
        if rg["outputs"].get("exam_gen") != f"{pre}-exam-gen":
            probs.append(f"{ge}: 산출 이름 {rg['outputs'].get('exam_gen')!r}")
        if len({r.get("enabled_by") for r in (rp, re_, rs, rg)}) != 1:
            probs.append(f"{src}: 사슬 넷의 enabled_by 가 다름")
    return probs


def p_mix(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    rule = {f"art://trainset/{SRC[s][1]}-exam@approved" for s in RULE_SRC}
    gen = {f"art://trainset/{SRC[s][1]}-exam-gen@approved" for s in SRC}
    held = HELD_EXAM   # 〔SFT-contract 2026-11-29〕 보류 — 승인 산출이 없어 넣으면 단계 전체가 막힘. 관문을 지나 승인되면 이 목록에서 빼고 레시피 주석 줄을 되살림
    for m in MIX:
        c = one(stages, m)["consumes"]
        hum, gn = set(c.get("human") or []), set(c.get("generated") or [])
        if not (rule - held) <= hum:
            probs.append(f"{m}: human 에 규칙판 {sorted((rule - held) - hum)} 없음")
        if not (gen - held) <= gn:
            probs.append(f"{m}: generated 에 생성판 {sorted((gen - held) - gn)} 없음")
        if held & (hum | gn):
            probs.append(f"{m}: 보류 산출 {sorted(held & (hum | gn))} 을 받음(D2-0818 ⓛ · 판례 규칙판 관문 산출 없음 — mix.md §41.1)")
        if (rule | gen) & (hum & gn):
            probs.append(f"{m}: 기출꼴 산출이 두 역할에 겹침")
        if rule & gn or gen & hum:
            probs.append(f"{m}: 규칙판은 human(exam_sft_jsonl ⊂ sft_jsonl) · 생성판은 generated(⊂ synthetic_sft_jsonl) — 역할이 뒤바뀜(생성분 상한 우회)")
        if one(stages, m)["params_from_config"].get("police_share_extra") != "sft.mix.police_share_extra_targets":
            probs.append(f"{m}: police_share_extra 배선이 덧붙임 목록이 아님")
    extra = cfg_get(cfg, "sft.mix.police_share_extra_targets") or []
    if "exam_style" not in extra:
        probs.append("sft.mix.police_share_extra_targets 에 exam_style 없음(mix 생산자 기록값 대조 — producer_config_mismatch)")
    if "exam_style" in (cfg_get(cfg, "sft.mix.police_share_targets") or []):
        probs.append("exam_style 이 기존 목록 police_share_targets 에 들어감(그 목록을 받는 끝난 trainset·sftgen 단계가 낡음)")
    dom = set(cfg_get(cfg, "sft.mix.domain_sources") or [])
    for s in SRC:
        if s not in dom:
            probs.append(f"sft.mix.domain_sources 에 기출꼴 원천 {s} 없음")
    return probs


def p_domain_closed_list_covers_inputs(stages: dict, cfg: dict) -> list[str]:
    """도메인 닫힌 목록이 섞기 입력의 도메인 원천을 모두 덮어야 함 — 아니면 시작 전 source_not_in_list(목록 셋 어디에도 없음).
    입력 원천은 산출 이름으로 셈(재작성 접미·모델 접미를 걷은 원천 이름 — trainset·respgen·sftgen 이름 규칙)."""
    probs: list[str] = []
    lists = set(cfg_get(cfg, "sft.general_sources") or []) | set(cfg_get(cfg, "sft.general_safety_sources") or []) | set(cfg_get(cfg, "sft.mix.domain_sources") or [])
    sftgen = {"law": "law", "law-ext": "law", "admrul": "admrul", "manual": "police_manual", "textbook": "police_textbook", "investigation-textbook": "police_investigation_textbook"}
    for m in MIX:
        c = one(stages, m)["consumes"]
        for ref in [*(c.get("human") or []), *(c.get("generated") or [])]:
            tool, name, _ = ART.match(ref).groups()
            if tool == "sftgen":
                src = sftgen[name.split(".")[0].removeprefix("sftgen-bulk-").removeprefix("sftgen-extra-")]
            else:
                base = re.sub(r"(-sft-rw-qwen3-4b|-sft|-exam-gen|-exam)$", "", name).removesuffix("-md")
                src = base.replace("-", "_")
            if src not in lists:
                probs.append(f"{m}: 입력 {name} 의 원천 {src} 가 일반·안전·도메인 목록 어디에도 없음(source_not_in_list)")
    return probs


def p_misc(stages: dict, cfg: dict, flow: list[str]) -> list[str]:
    probs: list[str] = []
    for n in names(stages):
        if n not in flow:
            probs.append(f"{n}: 흐름 research 의 uses 에 없음")
    net = set(cfg_get(cfg, "compute.network_stages") or [])
    for s in SRC:
        if f"examgen_{s}" not in net:
            probs.append(f"examgen_{s}: compute.network_stages 에 없음(끝점 호출이 오프라인 env 에 막힘)")
    for n in names(stages):
        if not n.startswith("examgen_") and n in net:
            probs.append(f"{n}: 오프라인 단계가 network_stages 에 있음")
    if cfg_get(cfg, "trainset.exam.extra_statutes") != ["001444"]:
        probs.append("trainset.exam.extra_statutes ≠ [001444](대한민국헌법 — D2-0700 ②)")
    if cfg_get(cfg, "trainset.exam_gate.sample_n") != 80 or cfg_get(cfg, "trainset.exam_gate.max_upper_95") != {"answer": 0.05, "easy": 0.20}:
        probs.append("검수 관문 값이 D2-0694·D2-0723 ①(표본 80 · 95% 상한 정답 0.05 · 쉬움 0.20)과 다름")
    if (cfg_get(cfg, "trainset.exam_gate.answer_defect_unit"), cfg_get(cfg, "trainset.exam_gate.easy_defect_unit")) != ("sheet", "shape"):
        probs.append("결함 셈 단위가 D2-0737 ①(정답 = 시트 전체 · 쉬움 = 꼴마다)과 다름")
    if set(cfg_get(cfg, "trainset.exam_gate.shapes_deferred") or {}) != set(RULE_SRC):
        probs.append("trainset.exam_gate.shapes_deferred: 규칙판 원천마다 잎이 아님(시트가 원천마다)")
    if not {"agent", "penalty_swap"} <= set(cfg_get(cfg, "trainset.exam_gate.shapes_deferred.law") or []):
        probs.append("trainset.exam_gate.shapes_deferred.law 에 agent·penalty_swap 없음(시트 행 < 80 — D2-0737 ②)")
    if cfg_get(cfg, "examgen.true_vet") != {"law": False, "precedent": False, "police_textbook": True, "police_manual": True}:
        probs.append("examgen.true_vet 이 처분(교재·매뉴얼 켬 · 법령·판례 끔 — D2-0703 ①)과 다름")
    for k in ("trainset.exam_gate.filled_path", "trainset.exam_gate.filled_sha256"):
        if set(cfg_get(cfg, k) or {}) != set(RULE_SRC):
            probs.append(f"{k}: 원천마다 잎이 아님(판정 파일은 원천 시트 하나의 행 전부를 덮음)")
    for k in ("trainset.exam_gen_gate.filled_path", "trainset.exam_gen_gate.filled_sha256", "trainset.exam_gen.max_items", "examgen.anchor_quota"):
        if set(cfg_get(cfg, k) or {}) != set(SRC):
            probs.append(f"{k}: 원천 넷의 잎이 아님")
    outs = [str(v) for st in stages.values() for r in st.get("runs") or [] for v in (r.get("outputs") or {}).values()]
    dup = sorted({o for o in outs if outs.count(o) > 1 and "exam" in o})
    if dup:
        probs.append(f"기출꼴 산출 이름이 겹침(@approved 별칭이 섞임): {dup}")
    return probs


CALIB = "examgen_judge_calibration"
#: 생성 run(examgen_<원천>)과 같은 키를 읽어야 하는 엔진 공통 칸 — 같은 판정 = 같은 요청 바이트(§20.3 ②)
CALIB_SHARED = ("paired_models", "paired_model_specs", "sampling", "judge_max_tokens", "judge_max_model_calls", "http_retries",
                "abort_after_consecutive_failures", "seed", "concurrency")
#: calibrate 가 받지 않거나(params.not_accepted) 보정에 뜻이 없는 generate 전용 칸
CALIB_FORBIDDEN = ("pool", "limit", "anchor_quota", "subject_targets", "subject_other_max", "article_share_max", "scope", "c2_retry", "true_vet")


def p_calib(stages: dict, cfg: dict, flow: list[str]) -> list[str]:
    probs: list[str] = []
    if CALIB not in stages:
        return [f"{CALIB} 없음"]
    st = stages[CALIB]
    if (st.get("tool"), st.get("command")) != ("examgen", "calibrate"):
        probs.append(f"{CALIB}: 도구·명령이 examgen calibrate 가 아님")
    r = one(stages, CALIB)
    if r.get("each_model") != {"list": "synth.generation.gen_models", "use": "generator"}:
        probs.append(f"{CALIB}: each_model 이 생성 run 과 다름(판정 짝을 같은 표로 찾음)")
    c = r.get("consumes") or {}
    want_sheets = {one(stages, "trainset_exam_sheet_law")["outputs"]["sheet"]} | {
        one(stages, f"trainset_exam_gen_sheet_{s}")["outputs"]["sheet"] for s in SRC
    }
    got = {}
    for ref in c.get("sheets") or []:
        m = ART.match(ref)
        if not m or m.group(1) != "trainset" or not re.fullmatch(r"v\d+", m.group(3)):
            probs.append(f"{CALIB}: 시트 {ref} 가 trainset 산출 판 고정(@v<N>)이 아님 — 표본 시트는 승인 별칭이 없고 정답지 행 집합이 판마다 다름")
            continue
        got[m.group(2)] = m.group(3)
    if set(got) != want_sheets:
        probs.append(f"{CALIB}: 시트 {sorted(got)} ≠ 규칙판 법령 + 생성판 넷 {sorted(want_sheets)}")
    want_pools = {f"art://trainset/{one(stages, f'trainset_exam_pool_{s}')['outputs']['exam_pool']}@approved" for s in SRC}
    if set(c.get("pools") or []) != want_pools:
        probs.append(f"{CALIB}: pools 가 풀 넷 승인 판이 아님")
    pfc = r.get("params_from_config") or {}
    for k in ("answer_sets", "targets", "split", "repeats"):
        if pfc.get(k) != f"examgen.judge_calibration.{k}":
            probs.append(f"{CALIB}: {k} ← {pfc.get(k)!r}(기대 examgen.judge_calibration.{k})")
    gen = one(stages, "examgen_law")["params_from_config"]
    for k in CALIB_SHARED:
        if pfc.get(k) != gen.get(k):
            probs.append(f"{CALIB}: {k} ← {pfc.get(k)!r} — 생성 run 과 다른 키(같은 판정이 아님)")
    bad = sorted(k for k in CALIB_FORBIDDEN if k in pfc or k in c)
    if bad:
        probs.append(f"{CALIB}: generate 전용 칸 {bad} 을 이음(calibrate params.not_accepted · 원문 점검은 시트 key 로 정함)")
    sets = cfg_get(cfg, "examgen.judge_calibration.answer_sets") or {}
    if set(sets) != want_sheets:
        probs.append(f"examgen.judge_calibration.answer_sets 열쇠 {sorted(sets)} ≠ 입력 시트 산출 이름 {sorted(want_sheets)}")
    for name, files in sets.items():
        if not isinstance(files, list) or len(files) != 2:
            probs.append(f"answer_sets.{name}: 판정 파일이 둘(판정자 A·B)이 아님")
            continue
        for who, f in zip("AB", files):
            path, sha = str(f.get("path") or ""), str(f.get("sha256") or "")
            if not re.fullmatch(rf"recipes/police/reviews/examgen/calib/[0-9a-f]{{12}}-{who}\.jsonl", path):
                probs.append(f"answer_sets.{name}: 판정자 {who} 경로 {path!r} 가 자리(recipes/police/reviews/examgen/calib/<시트 id 앞 12>-{who}.jsonl)가 아님")
            if not re.fullmatch(r"[0-9a-f]{64}", sha):
                probs.append(f"answer_sets.{name}: 판정자 {who} sha256 꼴이 아님")
        if len({str(f.get("path"))[:-8] for f in files if isinstance(f, dict)}) != 1:
            probs.append(f"answer_sets.{name}: 두 판정 파일이 다른 시트 id 를 가리킴")
    if cfg_get(cfg, "examgen.judge_calibration.targets") != {"recall_min": 0.85, "specificity_min": 0.70, "positives_min": 80}:
        probs.append("examgen.judge_calibration.targets 가 D2-0737 ③(재현율 0.85 · 특이도 0.70)·양성 하한 80 과 다름")
    if cfg_get(cfg, "examgen.judge_calibration.split") != "half":
        probs.append("examgen.judge_calibration.split ≠ half")
    rp = cfg_get(cfg, "examgen.judge_calibration.repeats")
    if not isinstance(rp, int) or rp < 2:
        probs.append(f"examgen.judge_calibration.repeats = {rp!r} — 2 이상이어야 일치율을 잼(비결정 9/1,173 — D2-0750)")
    if CALIB not in set(cfg_get(cfg, "compute.network_stages") or []):
        probs.append(f"{CALIB}: compute.network_stages 에 없음(끝점 호출이 오프라인 env 에 막힘)")
    if CALIB not in flow:
        probs.append(f"{CALIB}: 흐름 research 의 uses 에 없음")
    return probs


def test_rule_wiring(stages, cfg):
    assert p_rule(stages, cfg) == []


def test_gen_wiring(stages, cfg):
    assert p_gen(stages, cfg) == []


def test_mix_inputs(stages, cfg):
    assert p_mix(stages, cfg) == []


def test_domain_closed_list_covers_mix_inputs(stages, cfg):
    assert p_domain_closed_list_covers_inputs(stages, cfg) == []


def test_flow_network_and_decision_values(stages, cfg, flow):
    assert p_misc(stages, cfg, flow) == []


# ── 음성 대조(일부러 망가뜨린 사본) ──


def test_negative_law_exam_with_case_cap_relinked(stages, cfg):
    # D2-0708 ① 판례 연동 해제 — 연동을 되살린 사본은 잡혀야 함
    s = copy.deepcopy(stages)
    prec_out = s["trainset_exam_precedent"]["runs"][0]["outputs"]["exam"]
    s["trainset_exam_law"]["runs"][0]["consumes"]["exam_case"] = f"art://trainset/{prec_out}@approved"
    assert any("exam_case" in p for p in p_rule(s, cfg))
    s = copy.deepcopy(stages)
    s["trainset_exam_law"]["runs"][0]["params_from_config"]["law_per_case_max"] = "trainset.exam.law_per_case_max"
    assert any("law_per_case_max" in p for p in p_rule(s, cfg))


def test_negative_shared_gate_file_leaf(stages, cfg):
    s = copy.deepcopy(stages)
    s["trainset_exam_precedent"]["runs"][0]["params_from_config"]["review_filled_path"] = "trainset.exam_gate.filled_path.law"
    assert any("review_filled_path" in p for p in p_rule(s, cfg))


def test_negative_sheet_shape_drift(stages, cfg):
    s = copy.deepcopy(stages)
    s["trainset_exam_sheet_law"]["runs"][0]["params_from_config"]["extra_statutes"] = "trainset.cpt.forms.law"
    assert any("extra_statutes" in p for p in p_rule(s, cfg))


def test_negative_examgen_registry_differs_from_pool(stages, cfg):
    s = copy.deepcopy(stages)
    s["examgen_police_manual"]["runs"][0]["consumes"]["registry"] = "art://pbench/id-registry-v01@v2"
    assert any("pool_registry_same" in p for p in p_gen(s, cfg))


def test_negative_gen_chain_crossed(stages, cfg):
    s = copy.deepcopy(stages)
    s["trainset_exam_gen_police_textbook"]["runs"][0]["consumes"]["gen_false"] = f"art://examgen/police-manual-md-exam-false.{GEN_MODEL}@approved"
    assert any("같은 원천 사슬" in p for p in p_gen(s, cfg))


def test_negative_c2_retry_wired(stages, cfg):
    s = copy.deepcopy(stages)
    s["examgen_law"]["runs"][0]["params_from_config"]["c2_retry"] = "synth.generation.c2_retry"
    assert any("c2_retry" in p for p in p_gen(s, cfg))


def test_negative_generated_exam_in_human(stages, cfg):
    s = copy.deepcopy(stages)
    c = s["sft_main"]["runs"][0]["consumes"]
    c["human"].append("art://trainset/law-exam-gen@approved")   # 〔SFT-contract〕 생성판은 지금 보류라 generated 에 없음 — human 에 넣는 꼴만
    assert any("뒤바뀜" in p for p in p_mix(s, cfg))


def test_negative_held_exam_wired(stages, cfg):
    """〔SFT-contract〕 보류 산출(판례 규칙판)을 되살리면 — 승인 산출이 없어 단계 전체가 막히는 꼴 — 잡아야 함."""
    s = copy.deepcopy(stages)
    s["sft_main"]["runs"][0]["consumes"]["human"].append("art://trainset/precedent-exam@approved")
    assert any("보류" in p for p in p_mix(s, cfg))


def test_negative_exam_style_missing(stages, cfg):
    c = copy.deepcopy(cfg)
    c["sft"]["mix"]["police_share_extra_targets"] = ["law_statute_qa_police"]
    assert any("exam_style" in p for p in p_mix(stages, c))


def test_negative_domain_list_only_exam_sources(stages, cfg):
    """조율자 기록 글자대로 넷만 적으면 나머지 도메인 입력(aihub_*·admrul·수사 교재)이 막힘 — 이 시험이 잡아야 함."""
    c = copy.deepcopy(cfg)
    c["sft"]["mix"]["domain_sources"] = list(SRC)
    probs = p_domain_closed_list_covers_inputs(stages, c)
    assert any("aihub_criminal" in p for p in probs) and any("police_investigation_textbook" in p for p in probs)


def test_negative_examgen_not_networked(stages, cfg, flow):
    c = copy.deepcopy(cfg)
    c["compute"]["network_stages"] = [x for x in c["compute"]["network_stages"] if x != "examgen_law"]
    assert any("examgen_law" in p for p in p_misc(stages, c, flow))


def test_judge_calibration_wiring(stages, cfg, flow):
    assert p_calib(stages, cfg, flow) == []


def test_negative_calibration_sheet_alias_not_pinned(stages, cfg, flow):
    s = copy.deepcopy(stages)
    sh = s[CALIB]["runs"][0]["consumes"]["sheets"]
    sh[1] = sh[1].rsplit("@", 1)[0] + "@approved"
    assert any("판 고정" in p for p in p_calib(s, cfg, flow))


def test_negative_calibration_answer_set_missing_sheet(stages, cfg, flow):
    c = copy.deepcopy(cfg)
    c["examgen"]["judge_calibration"]["answer_sets"].pop("trainset-exam-sheet-law")
    assert any("answer_sets 열쇠" in p for p in p_calib(stages, c, flow))


def test_negative_calibration_engine_key_differs(stages, cfg, flow):
    s = copy.deepcopy(stages)
    s[CALIB]["runs"][0]["params_from_config"]["judge_max_tokens"] = "synth.generation.judge_max_model_calls"
    assert any("judge_max_tokens" in p for p in p_calib(s, cfg, flow))


def test_negative_calibration_generate_only_key(stages, cfg, flow):
    s = copy.deepcopy(stages)
    s[CALIB]["runs"][0]["params_from_config"]["anchor_quota"] = "examgen.anchor_quota.law"
    assert any("generate 전용" in p for p in p_calib(s, cfg, flow))


def test_negative_calibration_not_networked(stages, cfg, flow):
    c = copy.deepcopy(cfg)
    c["compute"]["network_stages"] = [x for x in c["compute"]["network_stages"] if x != CALIB]
    assert any("network_stages" in p for p in p_calib(stages, c, flow))


def test_negative_calibration_threshold_drift(stages, cfg, flow):
    c = copy.deepcopy(cfg)
    c["examgen"]["judge_calibration"]["targets"] = {"recall_min": 0.85, "specificity_min": 0.0, "positives_min": 80}
    assert any("D2-0737" in p for p in p_calib(stages, c, flow))
