# SPDX-License-Identifier: Apache-2.0
"""배선 회차 — 4지 새 꼴·닫힌 책·꼴 상한(사람 결정 D2-0679 ①③ · D2-0672 · 계약 trainset.md §19.15 · mix.md §38.12) 의 레시피 시험.

저장소의 레시피·설정만 읽는다(output/·GPU 없음). 검사마다 「문제 목록」 함수 — 진짜 레시피 = 빈 목록 · 일부러 망가뜨린 사본 = 비지 않음(음성 대조).
① 4지 새 꼴 run(trainset_cpt_<원천>_choice): 꼴 목록 = 설정 trainset.cpt.choice_forms.<원천> · 그 목록은 4지 새 꼴만 ·
   입력(정제·조각·경계 재료)은 같은 원천의 옛 cpt 단계와 같은 참조(blend inputs.rule_qa_chunks_same) · 옛 forms 에 새 꼴이 없음(끝난 12 run 이 낡지 않음) ·
   산출이 blend_main·blend_pilot 의 rule_qa 에 들어감 · 흐름 research 의 uses 안.
② 꼴 몫 상한: cpt.qa_type_caps.judged_task_like_max = 0.35(D2-0679 ③) — blend 두 단계가 덩이째 읽음.
③ 닫힌 책: blend 두 단계가 closed_book_qa ← cpt.closed_book_qa(설정 값과 다르면 blend 가 config_value_mismatch 로 거부).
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

CHOICE_FORMS = {"value_choice", "cited_article_choice", "charge_choice"}  # trainset cptforms.CHOICE_FORMS(계약 §19.15)
#: 새 꼴 단계 → (옛 cpt 단계, 설정 원천 키) — 결정 글자의 원천만(법령·행정규칙 본문·판례, D2-0683)
PAIRS = {
    "trainset_cpt_law_choice": ("trainset_cpt_law", "law"),
    "trainset_cpt_admrul_choice": ("trainset_cpt_admrul", "admrul"),
    "trainset_cpt_precedent_choice": ("trainset_cpt_precedent", "precedent"),
}
BLEND = ("blend_main", "blend_pilot")
ART = re.compile(r"^art://([^/]+)/([^@]+)@(.+)$")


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
    if name in ("blend_main", "blend_pilot") and len(runs) >= 2:   # 〔D2-0710〕 Gemma 토크나이저 run(시범은 기반 판 run 하나 더) — 입력·설정은 qwen3-4b run 과 같음(rw_mix 시험이 대조)
        assert [r["id"] for r in runs[1:]] == (["gemma-4-12b", "gemma-4-12b-base"] if name == "blend_pilot" else ["gemma-4-12b"]), name
        return runs[0]
    assert len(runs) == 1, name
    return runs[0]


def p_choice(stages: dict, cfg: dict, flow: list[str]) -> list[str]:
    probs: list[str] = []
    rule_qa = {b: [ART.match(str(x))[2] for x in one(stages, b)["consumes"]["rule_qa"]] for b in BLEND}
    for new, (old, src) in PAIRS.items():
        if new not in stages:
            probs.append(f"{new} 없음")
            continue
        st, r, o = stages[new], one(stages, new), one(stages, old)
        if (st.get("tool"), st.get("command")) != ("trainset", "cpt"):
            probs.append(f"{new}: trainset cpt 가 아님")
        key = f"trainset.cpt.choice_forms.{src}"
        if r["params_from_config"].get("forms") != key:
            probs.append(f"{new}: forms ← {r['params_from_config'].get('forms')!r}(기대 {key})")
        forms = cfg_get(cfg, key)
        if not forms or not set(forms) <= CHOICE_FORMS:
            probs.append(f"{key} = {forms!r}(4지 새 꼴만이어야 함)")
        if set(cfg_get(cfg, o["params_from_config"]["forms"]) or []) & CHOICE_FORMS:
            probs.append(f"{old}: 옛 forms 에 4지 새 꼴 — 끝난 run 이 「낡음: 설정 변경」")
        if r["consumes"] != o["consumes"]:
            probs.append(f"{new}: 입력이 {old} 와 다름(inputs.rule_qa_chunks_same·같은 경계 재료)")
        rest = {k: v for k, v in r["params_from_config"].items() if k != "forms"}
        if rest != {k: v for k, v in o["params_from_config"].items() if k != "forms"}:
            probs.append(f"{new}: forms 밖 파라미터가 {old} 와 다름")
        if r.get("enabled_by") != o.get("enabled_by"):
            probs.append(f"{new}: enabled_by 가 {old} 와 다름")
        out = r["outputs"].get("cptqa")
        if out in {str(v) for x in stages.values() for rr in x.get("runs") or [] if rr is not r for v in (rr.get("outputs") or {}).values()}:
            probs.append(f"{new}: 산출 이름 {out} 이 다른 run 과 겹침(@approved 별칭이 섞임)")
        for b in BLEND:
            if out not in rule_qa[b]:
                probs.append(f"{b}: rule_qa 에 {out} 없음")
        if new not in flow:
            probs.append(f"{new}: 흐름 research 의 uses 에 없음")
    return probs


def p_caps_and_closed_book(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    if cfg_get(cfg, "cpt.qa_type_caps.judged_task_like_max") != 0.35:
        probs.append("cpt.qa_type_caps.judged_task_like_max ≠ 0.35(D2-0679 ③)")
    for b in BLEND:
        pfc = one(stages, b)["params_from_config"]
        if pfc.get("qa_type_caps") != "cpt.qa_type_caps":
            probs.append(f"{b}: qa_type_caps ← {pfc.get('qa_type_caps')!r}")
        if pfc.get("closed_book_qa") != "cpt.closed_book_qa":
            probs.append(f"{b}: closed_book_qa ← {pfc.get('closed_book_qa')!r}(기대 cpt.closed_book_qa)")
    if cfg_get(cfg, "cpt.closed_book_qa") is not True:
        probs.append("cpt.closed_book_qa 가 true 가 아님(D2-0672)")
    return probs


def test_choice_runs(stages, cfg, flow):
    assert p_choice(stages, cfg, flow) == []


def test_caps_and_closed_book(stages, cfg):
    assert p_caps_and_closed_book(stages, cfg) == []


def _drop_rule_qa(s: dict, name: str) -> None:
    rq = s["blend_pilot"]["runs"][0]["consumes"]["rule_qa"]
    rq[:] = [x for x in rq if name not in x]


BREAKS = {
    "옛 forms 에 새 꼴": ("cfg", lambda s, c: c["trainset"]["cpt"]["forms"]["law"].append("value_choice")),
    "새 꼴 목록에 옛 꼴": ("cfg", lambda s, c: c["trainset"]["cpt"]["choice_forms"]["precedent"].append("cited_article")),
    "조각 판 다름": ("stages", lambda s, c: s["trainset_cpt_admrul_choice"]["runs"][0]["consumes"].__setitem__("chunks", "art://chunk/admrul-chunks@approved")),
    "blend 하나에 rule_qa 빠짐": ("stages", lambda s, c: _drop_rule_qa(s, "precedent-choice-cptqa")),
    "forms 키 틀림": ("stages", lambda s, c: s["trainset_cpt_law_choice"]["runs"][0]["params_from_config"].__setitem__("forms", "trainset.cpt.forms.law")),
    "닫힌 책 배선 빠짐": ("stages", lambda s, c: s["blend_main"]["runs"][0]["params_from_config"].pop("closed_book_qa")),
    "상한 옛 값": ("cfg", lambda s, c: c["cpt"]["qa_type_caps"].__setitem__("judged_task_like_max", 0.15)),
}


@pytest.mark.parametrize("name", list(BREAKS))
def test_negative_controls(stages, cfg, flow, name):
    s, c = copy.deepcopy(stages), copy.deepcopy(cfg)
    BREAKS[name][1](s, c)
    assert p_choice(s, c, flow) + p_caps_and_closed_book(s, c), name
