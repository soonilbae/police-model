# SPDX-License-Identifier: Apache-2.0
"""배선 회차 TB-w 의 레시피 시험(eval.md §34 · §35 ⑧ · mix.md §35.5 ② — 사람 결정 D2-0647 ⑦ · D2-0654 ④⑥ · D2-0660 ①).

저장소의 레시피·sources.toml·설정·흐름만 읽는다(output/·GPU 없음). 검사마다 「문제 목록」 함수 — 진짜 레시피 = 빈 목록, 일부러 망가뜨린 사본 = 비지 않음(음성 대조).
① 폐포(벤치 목록): sources.toml 의 평가 전용 행(권리 train = deny ∧ evaluate ≠ deny) ∧ 어댑터 bench_items ∧ sources.use 로 켜짐 ∧ 반입 단계가 qa 를 냄
   — 그 qa 산출 전부 = eval_trainblock 의 bench_qa = sft 두 단계의 bench_qa(같은 참조·같은 판). 기출 둘은 뺌(차단 목록 v0.1 이 이미 막음 — eval.md §34.2).
   bench_text 는 그 반입들의 text 산출만, 같은 판(mix 시작 전 검사 inputs.bench_passages — 지문 참조가 있는 반입의 text 가 빠지면 실행 때 거부되므로 여기서는 「반입 짝」만 봄).
② 폐포(차단): 혼합 넷 모두 blocklist_add 에 eval_trainblock 의 출력(@approved). blocklist_add 의 참조마다 레시피에 생산 단계가 있음.
③ 생성 갈래 조건(eval.md §34.4 ②): (가) 생성 갈래 봉인 단계의 gen_items 를 내는 단계가 레시피에 있으면 혼합 넷이 그 봉인 차단 목록을 받음
   (나) 생성 평가 묶음(eval gensuite) 출력이 있으면 ⊆ eval_trainblock suites 이고 혼합 넷이 근접 대조 산출(blocklist-near-v01)을 받음 — 지금은 둘 다 해당 없음.
④ 단계 꼴: eval_trainblock = eval trainblock · run 하나 · 출력 blocklist-ext-v01 · suites 없음 · 흐름 research uses 안 · 파라미터가 eval pydantic 모델을 통과.
⑤ 설정: 일반 몫 안 017 상한 sft.mix.general_source_caps.aihub_news_mrc = 0.10(D2-0654 ⑥) 이고 017 이 일반 원천 목록에 있음(안전·도메인 목록이면 mix 가 거부).
"""

from __future__ import annotations

import copy
import re
import sys
import tomllib
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parents[3]
REC = ROOT / "recipes" / "police"
sys.path.insert(0, str(ROOT / "packages" / "pmodel-core" / "src"))
sys.path.insert(0, str(ROOT / "tools" / "eval" / "src"))
from pmodel_core.recipe import cfg_get, read_base_config  # noqa: E402
from pmodel_eval.params import EvalParams  # noqa: E402

ART = re.compile(r"^art://([^/]+)/([^@]+)@(.+)$")
TB = "eval_trainblock"
TB_OUT = "blocklist-ext-v01"
MIX4 = ("sft_main", "sft_instruct_start", "blend_main", "blend_pilot")
SFT2 = ("sft_main", "sft_instruct_start")
NOT_IN_TB = {"polqa_v1", "polqa_v1_heldout"}  # 기출 둘 — 차단 목록 v0.1 의 외부 입력(eval.md §34.2 「넣지 않는 것」)
GEN_SEAL = "holdout_v01_gen"
GEN_SEAL_OUT = "blocklist-gen-v01"
NEAR_OUT = "blocklist-near-v01"


@pytest.fixture(scope="module")
def stages() -> dict:
    return yaml.safe_load((REC / "recipe.yaml").read_text(encoding="utf-8"))["stages"]


@pytest.fixture(scope="module")
def sources() -> dict:
    return tomllib.loads((REC / "sources.toml").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def cfg() -> dict:
    return read_base_config(REC)


def refs(v) -> list[str]:
    return [str(x) for x in (v if isinstance(v, list) else [v])] if v is not None else []


def parse(ref: str) -> tuple[str, str, str]:
    m = ART.match(ref)
    assert m, ref
    return m[1], m[2], m[3]


def one_run(stages: dict, name: str) -> dict:
    runs = stages[name]["runs"]
    if name in ("blend_main", "blend_pilot") and len(runs) >= 2:
        # 〔D2-0710〕 Gemma 토크나이저 run(들) — 입력은 qwen3-4b run 과 토크나이저만 다름(test_recipe_rw_mix_wiring.test_blend_gemma_run_mirrors_qwen 이 대조)
        return runs[0]
    assert len(runs) == 1, f"{name}: run 하나여야 함"
    return runs[0]


def outputs_of(stages: dict) -> set[tuple[str, str]]:
    """{(도구, 산출 이름)} — 레시피 모든 run 의 outputs."""
    return {
        (st.get("tool"), name)
        for st in stages.values()
        for r in st.get("runs") or []
        for name in (r.get("outputs") or {}).values()
    }


def eval_only_bench_intake(stages: dict, sources: dict, cfg: dict) -> dict[str, tuple[str, str]]:
    """{원천 키: (qa 산출 이름, text 산출 이름)} — eval.md §34.2 의 판정 그대로."""
    want = {}
    for key, row in sources.items():
        if not isinstance(row, dict) or key in NOT_IN_TB:
            continue
        # 권리는 행에 행위 이름 그대로(적히지 않은 행위 = deny — D2-0064 ④)
        if row.get("train", "deny") != "deny" or row.get("evaluate", "deny") == "deny":
            continue
        if row.get("adapter") != "bench_items" or cfg_get(cfg, f"sources.use.{key}") is not True:
            continue
        want[key] = None
    for st in stages.values():
        for r in st.get("runs") or []:
            k = r.get("source_entry")
            if k in want and (r.get("outputs") or {}).get("qa"):
                want[k] = (r["outputs"]["qa"], r["outputs"].get("text"))
    return want


# ───────────────────────────── 검사 함수(문제 목록) ─────────────────────────────


def p_stage(stages: dict) -> list[str]:
    probs: list[str] = []
    st = stages.get(TB)
    if not st:
        return [f"{TB} 단계 없음"]
    if (st.get("tool"), st.get("command")) != ("eval", "trainblock"):
        probs.append(f"{TB}: 도구·명령 {st.get('tool')}/{st.get('command')}(기대 eval/trainblock)")
    r = one_run(stages, TB)
    if (r.get("outputs") or {}) != {"blocklist": TB_OUT}:
        probs.append(f"{TB}: 출력 {r.get('outputs')}(기대 blocklist: {TB_OUT})")
    if refs((r.get("consumes") or {}).get("suites")) and not gensuite_outputs(stages):
        probs.append(f"{TB}: suites 를 받음 — 생성 평가 묶음이 레시피에 없으면 받지 않음(eval.md §34.4 ②)")
    uses = set(yaml.safe_load((REC / "flows" / "research.yaml").read_text(encoding="utf-8"))["uses"])
    if TB not in uses:
        probs.append(f"{TB}: 흐름 research 의 uses 밖(decide·show 에 승인 항목이 안 뜸)")
    return probs


def p_bench_closure(stages: dict, sources: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    want = eval_only_bench_intake(stages, sources, cfg)
    for k, v in sorted(want.items()):
        if v is None:
            probs.append(f"평가 전용 켜진 벤치 {k}: qa 를 내는 반입 run 이 레시피에 없음")
    want_qa = {v[0] for v in want.values() if v}
    if TB not in stages:
        return [*probs, f"{TB} 단계 없음"]
    tb = refs(one_run(stages, TB)["consumes"].get("bench_qa"))
    for label, lst in [(TB, tb), *((s, refs(one_run(stages, s)["consumes"].get("bench_qa"))) for s in SFT2)]:
        got = [parse(x) for x in lst]
        names = {n for _, n, _ in got}
        if any(t != "ingest" for t, _, _ in got):
            probs.append(f"{label}: bench_qa 에 반입(ingest) 밖 산출")
        if names != want_qa:
            probs.append(
                f"{label}: bench_qa 가 평가 전용 벤치 목록과 다름 — 빠짐 {sorted(want_qa - names)} · 더함 {sorted(names - want_qa)}(정본 sources.toml — eval.md §34.2)"
            )
        if len(names) != len(lst):
            probs.append(f"{label}: bench_qa 에 같은 반입이 두 번")
        if any(a == "approved" for _, _, a in got):
            probs.append(f"{label}: bench_qa 는 판 고정(@v<N>) — @approved 는 반입 새 판 승인 때 혼합과 차단 목록이 갈릴 수 있음")
    for s in SFT2:
        if sorted(refs(one_run(stages, s)["consumes"].get("bench_qa"))) != sorted(tb):
            probs.append(f"{s}: bench_qa 가 {TB} 의 bench_qa 와 참조·판이 다름(mix inputs.bench_overlap_matches_ext 가 거부)")
        pins = {n: a for _, n, a in map(parse, refs(one_run(stages, s)["consumes"].get("bench_qa")))}
        text_of = {v[1]: v[0] for v in want.values() if v and v[1]}
        bt = [parse(x) for x in refs(one_run(stages, s)["consumes"].get("bench_text"))]
        if not bt:
            probs.append(f"{s}: bench_text 없음(지문 + 발문 꼴 벤치 — KBL·KoBBQ 지문을 13 어절 대조에 넣어야 함, mix.md §35.5 ②)")
        for t, n, a in bt:
            if t != "ingest" or n not in text_of:
                probs.append(f"{s}: bench_text {n} 가 평가 전용 벤치 반입의 text 산출이 아님")
            elif pins.get(text_of[n]) != a:
                probs.append(f"{s}: bench_text {n}@{a} 의 판이 짝 qa {text_of[n]}@{pins.get(text_of[n])} 와 다름(같은 반입 run 의 판이어야 함)")
    return probs


def p_blocklist_add(stages: dict) -> list[str]:
    probs: list[str] = []
    outs = outputs_of(stages)
    for s in MIX4:
        bl = [parse(x) for x in refs(one_run(stages, s)["consumes"].get("blocklist_add"))]
        if ("eval", TB_OUT, "approved") not in bl:
            probs.append(f"{s}: blocklist_add 에 art://eval/{TB_OUT}@approved 없음(eval.md §34.4 ①)")
        for t, n, _ in bl:
            if (t, n) not in outs:
                probs.append(f"{s}: blocklist_add {t}/{n} 를 내는 단계가 레시피에 없음(영영 막힘)")
    return probs


def gensuite_outputs(stages: dict) -> set[str]:
    return {
        n
        for st in stages.values()
        if st.get("tool") == "eval" and st.get("command") == "gensuite"
        for r in st.get("runs") or []
        for n in (r.get("outputs") or {}).values()
    }


def p_gen_branch(stages: dict) -> list[str]:
    """eval.md §34.4 ② — D2-0448 의 조건을 좁힌 것(생성 평가 묶음을 실제로 쓰기로 할 때만 생성 갈래 봉인 필수)을 레시피로 지킴."""
    probs: list[str] = []
    outs = outputs_of(stages)
    gen_items = [parse(x) for x in refs(one_run(stages, GEN_SEAL)["consumes"].get("gen_items"))] if GEN_SEAL in stages else []
    live = any((t, n) in outs for t, n, _ in gen_items)
    gs = gensuite_outputs(stages)
    for s in MIX4:
        names = {n for _, n, _ in map(parse, refs(one_run(stages, s)["consumes"].get("blocklist_add")))}
        if not live and GEN_SEAL_OUT in names:
            probs.append(f"{s}: blocklist_add 에 {GEN_SEAL_OUT} — 그 봉인 단계는 입력을 내는 단계가 없어 영영 막혀 혼합도 막힘(eval.md §34.4 ① 「뺀다」)")
        if live and GEN_SEAL_OUT not in names:
            probs.append(f"{s}: 생성 갈래 봉인의 입력을 내는 단계가 생겼는데 blocklist_add 에 {GEN_SEAL_OUT} 없음(eval.md §34.4 ② ①)")
        if gs and NEAR_OUT not in names:
            probs.append(f"{s}: 생성 평가 묶음이 배선됐는데 blocklist_add 에 근접 대조 {NEAR_OUT} 없음(eval.md §34.4 ② ②)")
    if gs and TB in stages:
        sut = {parse(x)[1] for x in refs(one_run(stages, TB)["consumes"].get("suites"))}
        if not gs <= sut:
            probs.append(f"{TB}: 생성 평가 묶음 {sorted(gs - sut)} 가 suites 밖(eval.md §21.2.3 ⑩)")
    return probs


def p_cfg(cfg: dict) -> list[str]:
    probs: list[str] = []
    caps = cfg_get(cfg, "sft.mix.general_source_caps") or {}
    # 〔SFT-contract 2026-11-29 — 사람 결정 D2-0826 ④〕 첫 Gemma 실험 한정 잠정 완화: 일반 몫·안전 몫·017 상한 세 값은 함께 움직임(mix.md §41.2).
    #   원 규칙(D2-0654 ⑥ 017 ≤ 0.10 · 일반 0.3 · 안전 0.03) 또는 잠정 규칙(017 상한 1.0 · 일반 0.10 · 안전 0.0) 가운데 하나여야 함 — 셋 중 하나만 바뀌면 실패
    trio = (caps.get("aihub_news_mrc"), cfg_get(cfg, "sft.general_ratio"), cfg_get(cfg, "sft.general_safety"))
    if trio not in ((0.10, 0.3, 0.03), (1.0, 0.10, 0.0)):
        probs.append(f"(017 상한, 일반 몫, 안전 몫) = {trio!r} — 원 규칙 (0.10, 0.3, 0.03 — D2-0654 ⑥) 또는 첫 실험 잠정 (1.0, 0.10, 0.0 — D2-0826 ④) 가운데 하나")
    if "aihub_news_mrc" not in (cfg_get(cfg, "sft.general_sources") or []):
        probs.append("aihub_news_mrc 가 sft.general_sources 밖 — 상한이 아무 기록에도 안 걸림(mix params.general_source_caps_known)")
    return probs


# ───────────────────────────── 진짜 레시피 = 문제 없음 ─────────────────────────────


def test_trainblock_stage(stages):
    assert p_stage(stages) == []


def test_bench_list_closure(stages, sources, cfg):
    """TB2 폐포 ① — sources.toml 의 평가 전용 벤치가 eval_trainblock 입력과 sft 두 단계 bench_qa 에 모두 든다."""
    assert eval_only_bench_intake(stages, sources, cfg), "평가 전용 벤치가 하나도 안 잡힘 — 판정이 틀렸음"
    assert len(eval_only_bench_intake(stages, sources, cfg)) == 11  # 2026-11-23 열하나(eval.md §34.2) — 벤치를 들이면 이 수와 레시피를 함께 고침
    assert p_bench_closure(stages, sources, cfg) == []


def test_mix_four_take_ext_blocklist(stages):
    """TB2 폐포 ② — 혼합 넷 모두 blocklist-ext-v01 을 받고, 덧붙는 차단 목록마다 생산 단계가 있다."""
    assert p_blocklist_add(stages) == []


def test_gen_branch_condition(stages):
    assert p_gen_branch(stages) == []


def test_news_mrc_cap(cfg):
    assert p_cfg(cfg) == []


def test_trainblock_params_validate(stages):
    run = one_run(stages, TB)

    def fake(ref: str) -> dict:
        return {"ref": ref, "content_id": "merkle:sha256:" + "0" * 64, "path": "<output>/x/y/z"}

    p = {k: cfg_get(read_base_config(REC), v) for k, v in (run.get("params_from_config") or {}).items()}
    for role, v in (run.get("consumes") or {}).items():
        p[role] = [fake(x) for x in v] if isinstance(v, list) else fake(v)
    got = EvalParams.model_validate(p)
    assert got.bench_qa and len(got.bench_qa) == 11 and not got.suites


# ───────────────────────────── 음성 대조 ─────────────────────────────


def _mut(stages: dict, fn) -> dict:
    s = copy.deepcopy(stages)
    fn(s)
    return s


def _c(s: dict, name: str) -> dict:
    return s[name]["runs"][0]["consumes"]


NEGATIVE = {
    "벤치 하나를 trainblock 에서 뺌": lambda s: _c(s, TB)["bench_qa"].pop(),
    "벤치 하나를 sft 둘에서 뺌": lambda s: [_c(s, x)["bench_qa"].pop(0) for x in SFT2],
    "sft 판이 trainblock 과 다름": lambda s: _c(s, "sft_main")["bench_qa"].__setitem__(
        0, _c(s, "sft_main")["bench_qa"][0].rsplit("@", 1)[0] + "@v2"
    ),
    "@approved 로 걸음": lambda s: [
        _c(s, x)["bench_qa"].__setitem__(0, _c(s, x)["bench_qa"][0].rsplit("@", 1)[0] + "@approved")
        for x in (TB, *SFT2)
    ],
    "기출을 넣음": lambda s: [_c(s, x)["bench_qa"].append("art://ingest/polqa-v1-heldout-qa@v1") for x in (TB, *SFT2)],
    "학습 원천 넣음": lambda s: [_c(s, x)["bench_qa"].append("art://ingest/aihub-trustbench-qa@v1") for x in (TB, *SFT2)],
    "bench_text 빠짐": lambda s: _c(s, "sft_instruct_start").pop("bench_text"),
    "bench_text 판 다름": lambda s: _c(s, "sft_main")["bench_text"].__setitem__(0, "art://ingest/bench-kbl-text@v2"),
    "bench_text 에 학습 원천": lambda s: _c(s, "sft_main")["bench_text"].append("art://prep/law-clean@approved"),
    "blend 하나가 ext 없음": lambda s: _c(s, "blend_pilot").__setitem__("blocklist_add", ["art://pbench/blocklist-gen-v01@approved"]),
    "막힌 봉인 목록을 다시 받음": lambda s: _c(s, "sft_main")["blocklist_add"].append("art://pbench/blocklist-gen-v01@approved"),
    "trainblock 이 suites 를 받음": lambda s: _c(s, TB).__setitem__("suites", ["art://eval/suite-x@approved"]),
    "trainblock 출력 이름 다름": lambda s: s[TB]["runs"][0].__setitem__("outputs", {"blocklist": "blocklist-ext"}),
    "단계 없음": lambda s: s.pop(TB),
}


@pytest.mark.parametrize("case", sorted(NEGATIVE))
def test_negative_controls_are_caught(stages, sources, cfg, case):
    s = _mut(stages, NEGATIVE[case])
    got = p_stage(s) + p_bench_closure(s, sources, cfg) + p_blocklist_add(s) + p_gen_branch(s)
    print(case, "→", got[:2])  # noqa: T201 — 무엇으로 잡혔는지(-s 로 봄)
    assert got, f"음성 대조 「{case}」 를 못 잡음"


def test_negative_gen_branch_live(stages):
    """생성 갈래 봉인의 입력을 내는 단계가 생기면(자리표시 이름이 실제 출력) 혼합 넷이 봉인 목록을 받아야 함."""
    s = copy.deepcopy(stages)
    t, n, _ = parse(refs(_c(s, GEN_SEAL)["gen_items"])[0])
    s["x_gen_review"] = {"tool": t, "command": "review", "runs": [{"id": "x", "outputs": {"reviewed": n}}]}
    assert len([g for g in p_gen_branch(s) if GEN_SEAL_OUT in g]) == len(MIX4)


def test_negative_gensuite_wired(stages):
    s = copy.deepcopy(stages)
    s["x_gensuite"] = {"tool": "eval", "command": "gensuite", "runs": [{"id": "x", "outputs": {"suite": "gen-suite-x"}}]}
    got = p_gen_branch(s)
    assert any(NEAR_OUT in g for g in got) and any("suites 밖" in g for g in got), got


def test_negative_cfg(cfg):
    c = copy.deepcopy(cfg)
    c["sft"]["mix"]["general_source_caps"].pop("aihub_news_mrc")
    assert p_cfg(c)
    c = copy.deepcopy(cfg)
    c["sft"]["general_sources"] = [x for x in c["sft"]["general_sources"] if x != "aihub_news_mrc"]
    assert p_cfg(c)
    c = copy.deepcopy(cfg)
    c["sft"]["general_safety"] = 0.03   # 잠정 셋 가운데 하나만 되돌림
    assert p_cfg(c)


def test_negative_new_bench_row_breaks_closure(stages, sources, cfg):
    """sources.toml 에 평가 전용 벤치 행이 새로 켜지면(반입 run 이 qa 를 냄) 목록에 더하기 전까지 실패."""
    src = copy.deepcopy(sources)
    src["bench_new"] = {"adapter": "bench_items", "evaluate": "allow", "train": "deny"}
    c = copy.deepcopy(cfg)
    c["sources"]["use"]["bench_new"] = True
    s = copy.deepcopy(stages)
    s["intake_bench"]["runs"].append({"id": "bench_new", "source_entry": "bench_new", "outputs": {"raw": "bench-new-raw", "qa": "bench-new-qa"}})
    assert any("bench-new-qa" in g for g in p_bench_closure(s, src, c))
