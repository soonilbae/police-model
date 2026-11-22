# SPDX-License-Identifier: Apache-2.0
"""A0 배선 회차 A0-w 의 레시피 시험(eval.md §32 ④ — 4B 배선 계획 W2·W6) — 저장소의 레시피·설정을 읽기만 한다(output/·GPU 없음).

① 망각 감시 묶음(watch_suite)의 반입 원천 집합 = 망각 문항(forgetting_probe)의 watch 원천 집합(run 마다) — 같은 반입·같은 씨앗이어야 같은 문항(§31 ④ (다))
② A0 생성 채점 단계의 감시 묶음 = watch_suite 가 내는 네 묶음 전부(빠짐·남는 것 없음) · 하네스 관문(a0_validity)의 generation = 그 네 단계의 결과
③ sft 의 경보 입력(alarm_results·alarm_reference)은 감시 넷을 채점한 결과만(sft.md §8.1 ① — 지금은 sft 단계가 없어 빈 검사, 배선 회차 S5 가 단계를 더하면 걸림)
④ 생성 채점 run 의 thinking 값이 문자열(YAML 1.1 의 따옴표 없는 off = 거짓 함정) · scoring = [generate_parse] · engine = vllm
⑤ probe·watchsuite 가 같은 씨앗 키를 읽고, 그 키는 실키(문자열)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parents[3]
REC = ROOT / "recipes" / "police"
sys.path.insert(0, str(ROOT / "packages" / "pmodel-core" / "src"))
from pmodel_core.recipe import cfg_get, read_base_config  # noqa: E402

ART = re.compile(r"^art://([^/]+)/([^@]+)@")
WATCH_STAGE, PROBE_STAGE, VALID_STAGE = "watch_suite", "forgetting_probe", "a0_validity"


@pytest.fixture(scope="module")
def stages() -> dict:
    return yaml.safe_load((REC / "recipe.yaml").read_text(encoding="utf-8"))["stages"]


@pytest.fixture(scope="module")
def cfg() -> dict:
    return read_base_config(REC)


def refs(v) -> list[str]:
    return [str(x) for x in (v if isinstance(v, list) else [v])]


def name_of(ref: str) -> tuple[str, str]:
    m = ART.match(ref)
    assert m, ref
    return m[1], m[2]


def watch_outputs(stages: dict) -> set[str]:
    return {r["outputs"]["watch_suite"] for r in stages[WATCH_STAGE]["runs"]}


def a0_watch_stages(stages: dict) -> dict[str, str]:
    """{단계: 감시 묶음 이름} — evaluate 단계 가운데 suite 가 watch_suite 산출인 A0 단계(공식 지시 후보를 each_model 로 펼치는 것).
    〔배선 S5·EV-w 2026-11-22〕 학습 산출 평가(ev_*)도 같은 감시 넷을 읽으므로 each_model 단계로 좁힘(그쪽 대조는 test_recipe_sft_evw_wiring)."""
    outs, got = watch_outputs(stages), {}
    for sname, st in stages.items():
        if st.get("tool") != "eval" or st.get("command") != "evaluate":
            continue
        if not any("each_model" in r for r in st.get("runs") or []):
            continue
        for r in st.get("runs") or []:
            s = (r.get("consumes") or {}).get("suite")
            if s and name_of(s)[1] in outs:
                got[sname] = name_of(s)[1]
    return got


def test_watch_suite_sources_equal_probe_sources(stages):
    ws = stages[WATCH_STAGE]
    assert ws["tool"] == "eval" and ws["command"] == "watchsuite"
    per_run = [refs(r["consumes"]["watch"]) for r in ws["runs"]]
    assert all(len(x) == 1 for x in per_run), "watchsuite 는 run 마다 반입 정확히 하나(inputs.one_source_each)"
    suite_src = {x[0] for x in per_run}
    assert len(suite_src) == len(per_run) == 4
    pr = stages[PROBE_STAGE]
    assert pr["tool"] == "eval" and pr["command"] == "probe"
    for r in pr["runs"]:
        assert set(refs(r["consumes"]["watch"])) == suite_src, f"probe run {r['id']} 의 watch 가 감시 묶음 원천과 다름"


def test_a0_generation_covers_exactly_the_four_watch_suites(stages):
    got = a0_watch_stages(stages)
    assert set(got.values()) == watch_outputs(stages), got
    val = stages[VALID_STAGE]["runs"]
    assert len(val) == 1
    gen = {name_of(x)[1] for x in refs(val[0]["consumes"]["generation"])}
    produced = {stages[s]["runs"][0]["outputs"]["results"] for s in got}
    assert gen == produced, f"관문 generation {sorted(gen)} ≠ 감시 넷 생성 채점 결과 {sorted(produced)}"


def test_sft_alarm_inputs_read_only_watch_generation_results(stages):
    """sft 경보 묶음 = 감시 넷(sft.md §8.1 ①). sft 단계가 생기면(S5) 그 run 의 alarm_* 참조가 감시 넷 채점 결과만 가리켜야 함."""
    by_out = {}
    for sname, st in stages.items():
        if st.get("tool") == "eval" and st.get("command") == "evaluate":
            for r in st.get("runs") or []:
                s = (r.get("consumes") or {}).get("suite")
                if s and (o := (r.get("outputs") or {}).get("results")):
                    by_out[o] = name_of(s)[1]
    outs = watch_outputs(stages)
    for sname, st in stages.items():
        if st.get("tool") != "sft":
            continue
        for r in st.get("runs") or []:
            for role in ("alarm_results", "alarm_reference"):
                for ref in refs((r.get("consumes") or {}).get(role) or []):
                    base = name_of(ref)[1].split(".")[0]
                    assert by_out.get(base) in outs, f"{sname}/{r['id']} {role} {ref} — 감시 넷 생성 채점 결과가 아님"


def test_generation_runs_read_string_thinking(stages, cfg):
    gen_runs = [
        (s, r)
        for s, st in stages.items()
        if st.get("tool") == "eval" and st.get("command") == "evaluate"
        for r in st.get("runs") or []
        if "scoring" in (r.get("params_from_config") or {})
    ]
    assert len(gen_runs) >= 6
    for s, r in gen_runs:
        pfc = r["params_from_config"]
        assert "thinking" in pfc and "engine" in pfc, f"{s}: 생성 채점 run 은 thinking·engine 도 읽음"
        assert cfg_get(cfg, pfc["scoring"]) == ["generate_parse"], s
        assert cfg_get(cfg, pfc["engine"]) == "vllm", s
        th = cfg_get(cfg, pfc["thinking"])
        assert isinstance(th, str) and th == "off", f"{s}: thinking = {th!r} — 따옴표 있는 문자열 \"off\" 여야 함"
        for need in ("position", "bootstrap_n"):
            assert need in pfc, f"{s}: evaluate 필수 {need}"


def test_probe_and_watchsuite_share_the_seed_key(stages, cfg):
    keys = {
        r["params_from_config"]["qc_seed"]
        for s in (WATCH_STAGE, PROBE_STAGE)
        for r in stages[s]["runs"]
    }
    assert len(keys) == 1, keys
    v = cfg_get(cfg, next(iter(keys)))
    assert isinstance(v, str) and v, v
