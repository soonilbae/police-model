# SPDX-License-Identifier: Apache-2.0
"""배선 회차 EX-w·EG-w — 기출꼴 문항 규칙판·생성판(사람 결정 D2-0689 ①·D2-0694·D2-0700 · 조율자 기록 D2-0695·D2-0701·D2-0703·D2-0704·D2-0705 ·
계약 docs/tools/trainset.md §22.11·§22.22.5·§22.25·§22.26 · docs/tools/examgen.md §9·§10·§17 · docs/tools/mix.md §40) 의 레시피 시험.

저장소의 레시피·설정만 읽는다(output/·네트워크·GPU 없음). 검사마다 「문제 목록」 함수 — 진짜 레시피 = 빈 목록 · 일부러 망가뜨린 사본 = 비지 않음(음성 대조).
① 규칙판: 시트·문항 단계 넷(법령·판례), 법령 문항의 exam_case ← 판례 문항 산출, 판정 파일 잎은 원천마다(시트 하나의 행 전부를 덮어야 함).
② 생성판: 원천 넷 × 풀 → examgen(네트워크 단계 · 풀과 같은 보존 목록) → 시트 → 문항, 같은 원천 사슬끼리 참조가 이어짐.
③ 같은 값 한 곳: 풀·시트·문항 run 이 subjects·in_force_on·extra_statutes·출제 법령 목록을 같은 키로 받음(시트 ↔ 문항 review_mismatch 방지).
④ 섞기: sft_main·sft_instruct_start 의 human 에 규칙판 둘 · generated 에 생성판 넷 · 덧붙임 목록에 exam_style · 도메인 닫힌 목록이 섞기 입력 원천을 모두 덮음.
⑤ 흐름 research 의 uses · compute.network_stages · 결정 값(헌법 001444 · 표본 80 · 상한 0.05 · 참 보기 판정 교재·매뉴얼 켬).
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
        if law["consumes"].get("exam_case") != f"art://trainset/{prec_out}@approved":
            probs.append("trainset_exam_law: exam_case 가 판례 문항 산출이 아님(법령 문항 ≤ 판례 × law_per_case_max)")
        if law["params_from_config"].get("law_per_case_max") != "trainset.exam.law_per_case_max":
            probs.append("trainset_exam_law: law_per_case_max 배선 없음")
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
        if rg["outputs"].get("exam_gen") != f"{pre}-exam-gen":
            probs.append(f"{ge}: 산출 이름 {rg['outputs'].get('exam_gen')!r}")
        if len({r.get("enabled_by") for r in (rp, re_, rs, rg)}) != 1:
            probs.append(f"{src}: 사슬 넷의 enabled_by 가 다름")
    return probs


def p_mix(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    rule = {f"art://trainset/{SRC[s][1]}-exam@approved" for s in RULE_SRC}
    gen = {f"art://trainset/{SRC[s][1]}-exam-gen@approved" for s in SRC}
    for m in MIX:
        c = one(stages, m)["consumes"]
        hum, gn = set(c.get("human") or []), set(c.get("generated") or [])
        if not rule <= hum:
            probs.append(f"{m}: human 에 규칙판 {sorted(rule - hum)} 없음")
        if not gen <= gn:
            probs.append(f"{m}: generated 에 생성판 {sorted(gen - gn)} 없음")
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
    sftgen = {"law": "law", "admrul": "admrul", "manual": "police_manual", "textbook": "police_textbook", "investigation-textbook": "police_investigation_textbook"}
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
    if cfg_get(cfg, "trainset.exam_gate.sample_n") != 80 or cfg_get(cfg, "trainset.exam_gate.max_upper_95") != 0.05:
        probs.append("검수 관문 값이 D2-0694(표본 80 · 95% 상한 0.05)와 다름")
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


def test_negative_law_exam_without_case_cap(stages, cfg):
    s = copy.deepcopy(stages)
    del s["trainset_exam_law"]["runs"][0]["consumes"]["exam_case"]
    assert any("exam_case" in p for p in p_rule(s, cfg))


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
    c["generated"].remove("art://trainset/law-exam-gen@approved")
    c["human"].append("art://trainset/law-exam-gen@approved")
    assert any("뒤바뀜" in p for p in p_mix(s, cfg))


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
