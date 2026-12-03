# SPDX-License-Identifier: Apache-2.0
"""배선 회차 R2·MX-w 의 레시피 시험(respgen.md §17 · 4B 배선 계획 W3·W4·W5) — 저장소의 레시피·설정·tool.toml 을 읽기만 한다(output/·GPU 없음).

검사마다 「문제 목록」을 돌려주는 함수로 두고, 진짜 레시피 = 빈 목록 · 일부러 망가뜨린 사본 = 비지 않음(음성 대조)을 함께 본다.
① 재작성: trainset 지시학습 산출마다 정확히 한 길 — 대상 꼴 과제가 있는 원천은 respgen 단계 하나, 없는 원천(민사)만 혼합에 원 산출 그대로.
   respgen run 들은 같은 재작성 모델·같은 검증기 묶음을 받고, 조 글을 찾는 과제(대상 표 evidence = lookup)가 있는 원천은 evidence 를 받음.
② 혼합 S·S_C: 같은 입력(부분집합 아님 — mix.md §31.4 ②) · 재작성 산출과 그 원 산출을 함께 받지 않음 · sftgen 은 같은 원천의 bulk·extra 를 함께 받지 않고 시범 산출을 받지 않음.
③ 혼합 단계(sft·sft-instruct-start·blend)가 mix tool.toml [config_reads] 의 그 명령 read 를 모두 바로 그 키로 배선 + 보기 여덟 + response_form(S·S_C)
   + S_C 총 건수 = sft.instruct_start.max_records — 리터럴 없음(mix.md §19.3 ③ ③).
④ 경찰 출제 법령 몫 설정: 덧붙임 목록 = [law_statute_qa_police](casegen 없음 — D2-0634) · 기존 목록에는 넣지 않음(MX-ps §33.2 ①) · 목록 파일 sha 일치.
⑤ blend 본·시범: 같은 입력, 시범만 doc_sample_share 하나 더 · 되새김 0 이면 되새김 원천 정제 입력 없음 · 문답·규칙 문답의 생산 단계가 받은 조각 참조 ⊆ chunks.
⑥ 보존 목록 v0.1·차단목록 판 = 생산 단계(trainset·sftgen·qagen)가 받은 판(감사 GE179) · 새 단계는 흐름 research 의 uses 안.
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

ROOT = Path(__file__).resolve().parents[3]
REC = ROOT / "recipes" / "police"
sys.path.insert(0, str(ROOT / "packages" / "pmodel-core" / "src"))
sys.path.insert(0, str(ROOT / "tools" / "respgen" / "src"))
sys.path.insert(0, str(ROOT / "tools" / "mix" / "src"))
from pmodel_core.recipe import cfg_get, read_base_config  # noqa: E402
from pmodel_mix.params import BlendParams, SftParams  # noqa: E402
from pmodel_respgen.consts import RW_SCOPE_V1  # noqa: E402
from pmodel_respgen.params import RespgenParams  # noqa: E402

ART = re.compile(r"^art://([^/]+)/([^@]+)@(.+)$")
SFT_STAGES = {"sft_main": "sft", "sft_instruct_start": "sft-instruct-start"}
BLEND_STAGES = ("blend_main", "blend_pilot")
#: 판 14 §46.10 ①(회차 MX-rel2): 과목 관련성 재배합 시범 — 새 명령 blend-relevance(설정 덩이 cpt.relevance_pilot · cpt.epochs_* 는 읽지 않음)
REL_STAGES = {"blend_pilot_relevance": "blend-relevance"}
VIEWS = {
    "cfg_mix": "mix",
    "cfg_replay": "replay",
    "cfg_sft": "sft",
    "cfg_cpt": "cpt",
    "cfg_synth": "synth",
    "cfg_rl": "rl",
    "cfg_qa": "qa",
    "cfg_experiments": "experiments",
}
EXTRA_TAG = "law_statute_qa_police"


@pytest.fixture(scope="module")
def stages() -> dict:
    return yaml.safe_load((REC / "recipe.yaml").read_text(encoding="utf-8"))["stages"]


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
        # 〔D2-0710〕 Gemma 토크나이저 run 을 더함 — 두 run 은 토크나이저·산출 이름만 달라야 함(입력·설정 읽기 같음)
        return runs[0]   # 두 run 의 같음은 test_blend_gemma_run_mirrors_qwen 이 따로 대조
    assert len(runs) == 1, f"{name}: run 하나여야 함"
    return runs[0]


def qwen_line(cfg: dict) -> str:
    """Qwen 4B 사슬의 기반 이름 — 〔D2-0716 ①〕 주 모델이 Gemma-4-12B 로 바뀐 뒤 이 사슬은 비교·재현 줄(base_model.replication 의 첫 이름 · 옛 primary).
    forgetting_probe 의 base run 이 이 목록을 each_model 로 펼침(설계 docs/design/qwen3-4b-current-server.md §15.1)."""
    return cfg_get(cfg, "base_model.replication")[0]


def respgen_stages(stages: dict) -> dict[str, dict]:
    # 〔2026-12-03 D2-0938〕 respgen 판 3 부터 selfrw·selfgen 단계가 있어 재작성(rewrite) 단계만 고른다(조율자 한 줄 — test-engineer 확인)
    return {k: v for k, v in stages.items() if v.get("tool") == "respgen" and v.get("command", "rewrite") == "rewrite"}


def trainset_sft(stages: dict) -> dict[str, list[str]]:
    """{trainset build 의 sft 산출 이름: 그 run 의 과제 목록(설정 trainset.tasks.<원천>)} — 과제 목록은 아래 함수가 설정에서 읽음."""
    out = {}
    for st in stages.values():
        if st.get("tool") == "trainset" and st.get("command") == "build":
            for r in st["runs"]:
                out[r["outputs"]["sft"]] = r["params_from_config"]["tasks"]
    return out


def mix_reads(cmd: str) -> dict[str, str]:
    t = tomllib.loads((ROOT / "tools" / "mix" / "tool.toml").read_text(encoding="utf-8"))
    out = {}
    for leaf, v in t["config_reads"]["leaves"].items():
        r = v.get("read")
        for e in [r] if isinstance(r, str) else (r or []):
            c, p = e.split(":")
            if c == cmd:
                out[p] = leaf
    return out


# ───────────────────────────── 검사 함수(문제 목록) ─────────────────────────────


def p_rewrite_paths(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    rg = respgen_stages(stages)
    rw_of: dict[str, str] = {}  # 원 산출 → 재작성 산출
    models, verifiers = set(), set()
    for name in rg:
        r = one_run(stages, name)
        c = r["consumes"]
        rec = parse(c["records"])
        if rec[0] != "trainset":
            probs.append(f"{name}: records 가 trainset 산출이 아님 {c['records']}")
        rw_of[rec[1]] = r["outputs"]["rewritten"]
        models.add(c["model"])
        verifiers.add(c["verifier"])
    if len(models) != 1:
        probs.append(
            f"respgen 재작성 모델이 하나가 아님 {sorted(models)}(혼합 inputs.rewriter_single)"
        )
    if len(verifiers) != 1:
        probs.append(f"respgen 검증기 묶음이 하나가 아님 {sorted(verifiers)}")
    human = refs(one_run(stages, "sft_main")["consumes"].get("human"))
    direct = {parse(h)[1] for h in human if parse(h)[0] == "trainset"}
    via_rw = {parse(h)[1] for h in human if parse(h)[0] == "respgen"}
    lookup = {t for t, s in RW_SCOPE_V1.items() if s.get("evidence") == "lookup"}
    for out, tasks_key in trainset_sft(stages).items():
        tasks = set(cfg_get(cfg, tasks_key) or [])
        scoped = tasks & set(RW_SCOPE_V1)
        n = (out in rw_of) + (out in direct)
        if n != 1:
            probs.append(f"{out}: 혼합에 이르는 길이 {n} 개(재작성 하나 또는 원 산출 하나여야 함)")
        if scoped and out in direct:
            probs.append(
                f"{out}: 대상 꼴 과제 {sorted(scoped)} 가 있는데 원 산출을 혼합에 바로 넣음(response_form_unmet)"
            )
        if not scoped and out in rw_of:
            probs.append(f"{out}: 대상 꼴 과제가 없는데 재작성 단계를 둠(쓸모없는 GPU 실행)")
        if out in rw_of and rw_of[out] not in via_rw:
            probs.append(f"{out}: 재작성 산출 {rw_of[out]} 이 혼합 human 에 없음")
        if out in rw_of and tasks & lookup:
            st = next(
                n
                for n, s in rg.items()
                if parse(one_run(stages, n)["consumes"]["records"])[1] == out
            )
            if not refs(one_run(stages, st)["consumes"].get("evidence")):
                probs.append(
                    f"{st}: 조 글을 찾는 과제 {sorted(tasks & lookup)} 가 있는데 evidence 없음(evidence.covers)"
                )
    for name in rg:
        pfc = one_run(stages, name)["params_from_config"]
        for p, k in (
            ("form", "sft.response_form.form"),
            ("keep", "sft.response_form.keep"),
        ):
            if pfc.get(p) != k:
                probs.append(f"{name}: {p} ← {pfc.get(p)!r}(기대 {k})")
        for old in ("pairs", "primary", "deploy_start", "models"):  # QW2 — 옛 네 칸은 열쇠를 낡게 함
            if old in pfc:
                probs.append(f"{name}: 옛 파라미터 {old} 가 남음(QW2 — rewriter·rewriter_entry 로 바뀜)")
    return probs


def p_rewriter_wiring(stages: dict, cfg: dict) -> list[str]:
    """respgen.md §18 ③ 레시피 시험 ⓐⓑⓒ — 도구는 이름·항목 일치를 볼 수 없어 여기서 막는다."""
    probs: list[str] = []
    primary = qwen_line(cfg)   # 〔D2-0716 ①〕 재작성은 옛 주 모델(Qwen 4B 줄)의 짝 그대로 — Gemma 자기 재작성 여부는 사람 재질문(respgen.md §18 ③ 「= 주 모델」 문구는 그 결정 뒤)
    for name in respgen_stages(stages):
        r = one_run(stages, name)
        pfc = r["params_from_config"]
        rw_path, ent_path = pfc.get("rewriter"), pfc.get("rewriter_entry")
        if not isinstance(rw_path, str) or not isinstance(ent_path, str):
            probs.append(f"{name}: rewriter·rewriter_entry 배선이 없음({rw_path!r}, {ent_path!r})")
            continue
        rw_head, _, rw_base = rw_path.rpartition(".")
        ent_head, _, ent_name = ent_path.rpartition(".")
        rw_name = cfg_get(cfg, rw_path)
        if not isinstance(rw_name, str) or not rw_name:
            probs.append(f"{name}: rewriter {rw_path} 의 config 값이 비었음({rw_name!r})")
            continue
        # ⓐ 항목 경로 끝 이름 = 짝 표 칸의 값
        if ent_head != "base_model.models":
            probs.append(f"{name}: rewriter_entry 가 등록부 항목을 가리키지 않음 {ent_path}")
        if ent_name != rw_name:
            probs.append(f"{name}: ⓐ rewriter_entry 끝 이름 {ent_name!r} ≠ rewriter 값 {rw_name!r}")
        if cfg_get(cfg, ent_path) is None:
            probs.append(f"{name}: rewriter_entry {ent_path} 가 config 에 없음")
        # ⓑ 받는 체크포인트 갈래 = 그 이름에서 . → -
        ck = parse(r["consumes"]["model"])
        if ck[0] != "ckpt" or not ck[1].startswith("model-ckpt."):
            probs.append(f"{name}: model 입력이 model-ckpt 산출이 아님 {r['consumes']['model']}")
        elif ck[1][len("model-ckpt."):] != rw_name.replace(".", "-"):
            probs.append(f"{name}: ⓑ 체크포인트 갈래 {ck[1]!r} ≠ model-ckpt.{rw_name.replace('.', '-')}")
        # ⓒ 짝 표 칸의 기반 이름 = 주 모델
        if rw_head != "base_model.instruct_pairs":
            probs.append(f"{name}: rewriter 가 짝 표 칸을 가리키지 않음 {rw_path}")
        if rw_base != primary:
            probs.append(f"{name}: ⓒ 짝 표 기반 {rw_base!r} ≠ Qwen 4B 줄(base_model.replication 첫 이름 — 옛 primary) {primary!r}")
    return probs


def p_sft_inputs(stages: dict) -> list[str]:
    probs: list[str] = []
    a, b = (one_run(stages, s)["consumes"] for s in SFT_STAGES)
    if a != b:
        probs.append(
            "sft_main 과 sft_instruct_start 의 입력이 다름(같은 입력에서 따로 혼합 — mix.md §31.4 ②)"
        )
    rec_of = {
        one_run(stages, n)["outputs"]["rewritten"]: parse(
            one_run(stages, n)["consumes"]["records"]
        )[1]
        for n in respgen_stages(stages)
    }
    for s in SFT_STAGES:
        c = one_run(stages, s)["consumes"]
        names = {parse(h)[1] for h in refs(c.get("human"))}
        for rw, orig in rec_of.items():
            if rw in names and orig in names:
                probs.append(
                    f"{s}: 재작성 {rw} 와 원 산출 {orig} 를 함께 받음(inputs.rewrite_not_doubled)"
                )
        gens = [parse(g)[1] for g in refs(c.get("generated"))]
        for g in gens:
            if "-pilot-" in g:
                probs.append(f"{s}: sftgen 시범 산출 {g} 를 받음(시범 산출은 섞기 밖 — D2-0631)")
        srcs = [re.sub(r"^sftgen-(bulk|extra)-", "", g.split(".")[0]) for g in gens]
        dup = {x for x in srcs if srcs.count(x) > 1}
        if dup:
            probs.append(
                f"{s}: sftgen 같은 원천 {sorted(dup)} 의 bulk·extra 를 함께 받음(inputs.ids_disjoint — 교체 규칙 D2-0631)"
            )
        if not refs(c.get("blocklist_add")):
            probs.append(f"{s}: blocklist_add 없음(본 학습 명령 필수)")
    return probs


def p_config_reads(stages: dict) -> list[str]:
    probs: list[str] = []
    for s, cmd in [*SFT_STAGES.items(), *((b, "blend") for b in BLEND_STAGES), *REL_STAGES.items()]:
        if stages[s].get("command") != cmd:
            probs.append(f"{s}: command {stages[s].get('command')!r}(기대 {cmd})")
        pfc = one_run(stages, s)["params_from_config"]
        want = dict(mix_reads(cmd)) | VIEWS
        if cmd in SFT_STAGES.values():
            want["response_form"] = "sft.response_form.form"
        if cmd == "sft-instruct-start":
            want["sft_total_records"] = "sft.instruct_start.max_records"
        if s == "blend_pilot":
            want["doc_sample_share"] = "stop_rule.pilot_budget_share"
        for p, k in want.items():
            if pfc.get(p) != k:
                probs.append(f"{s}: {p} ← {pfc.get(p)!r}(기대 {k})")
        for p in set(pfc) - set(want):
            probs.append(f"{s}: 처분에 없는 파라미터 {p} ← {pfc[p]}")
    return probs


def p_police_statute(cfg: dict) -> list[str]:
    probs: list[str] = []
    extra = cfg_get(cfg, "sft.mix.police_share_extra_targets")
    if not isinstance(extra, list) or EXTRA_TAG not in extra or "casegen" in extra or set(extra) - {EXTRA_TAG, "exam_style"}:
        probs.append(
            f"sft.mix.police_share_extra_targets = {extra!r}(기대 [{EXTRA_TAG}] + 기출꼴 exam_style(EX-w·EG-w — D2-0704) — casegen 은 D2-0634 로 제외)"
        )
    if EXTRA_TAG in (cfg_get(cfg, "sft.mix.police_share_targets") or []):
        probs.append(f"{EXTRA_TAG} 를 기존 목록에 넣음(생산 단계 21 이 낡음 — MX-ps §33.2 ①)")
    path = cfg_get(cfg, "sft.mix.police_statute_ids_path")
    sha = str(cfg_get(cfg, "sft.mix.police_statute_ids_sha256") or "")
    f = ROOT / str(path)
    if not path or not f.is_file():
        probs.append(f"목록 파일 없음 {path!r}")
    elif "sha256:" + hashlib.sha256(f.read_bytes()).hexdigest() != (
        sha if sha.startswith("sha256:") else "sha256:" + sha
    ):
        probs.append("목록 파일 sha256 이 설정과 다름")
    return probs


def p_blend(stages: dict, cfg: dict) -> list[str]:
    probs: list[str] = []
    m, p = (one_run(stages, s) for s in BLEND_STAGES)
    if m["consumes"] != p["consumes"]:
        probs.append("blend_main 과 blend_pilot 의 입력이 다름(시범 = 같은 레시피의 문서 표집)")
    extra = {
        k: v for k, v in p["params_from_config"].items() if m["params_from_config"].get(k) != v
    }
    if set(extra) != {"doc_sample_share"}:
        probs.append(
            f"blend_pilot 이 본과 다른 파라미터 {sorted(extra)}(doc_sample_share 하나여야 함)"
        )
    if (cfg_get(cfg, "cpt.replay_ratio") or 0) == 0:
        replay = {
            s.replace("_", "-")
            for v in (cfg_get(cfg, "replay.channel_sources") or {}).values()
            for s in v
        }
        for ref in refs(m["consumes"].get("corpus")):
            n = parse(ref)[1]
            if any(n.startswith(r + "-") for r in replay):
                probs.append(f"blend: 되새김 0 인데 되새김 원천 정제 입력 {n}(replay_not_allowed)")
    chunks = set(refs(m["consumes"].get("chunks")))
    want_names = {parse(x)[1] for k in ("qa", "rule_qa") for x in refs(m["consumes"].get(k))}
    for name, st in stages.items():
        for r in st.get("runs") or []:
            outs = {str(v) for v in (r.get("outputs") or {}).values()}
            gen = r.get("each_model")
            hit = outs & want_names or (
                {f"{o}.qwen3-5-122b-a10b" for o in outs} & want_names if gen else set()
            )
            if hit and (c := (r.get("consumes") or {}).get("chunks")) and str(c) not in chunks:
                probs.append(
                    f"{name}: 생산 단계가 받은 조각 {c} 가 blend chunks 에 없음(inputs.rule_qa_chunks_same·chunk_lineage)"
                )
    tok = parse(m["consumes"]["tokenizer"])[1]
    prim = qwen_line(cfg)   # 〔D2-0716 ①〕 첫 run(qwen3-4b) = Qwen 4B 줄 — Gemma run 은 test_recipe_gemma_*_wiring 이 봄
    if tok != f"model-tokenizer.{prim}":
        probs.append(
            f"blend 토크나이저 {tok} 가 사전학습 출발(Qwen 4B 줄 = {prim})의 것이 아님"
        )
    return probs


def p_pins_and_flow(stages: dict) -> list[str]:
    probs: list[str] = []
    prod_v01 = {
        (r.get("consumes") or {}).get(k)
        for st in stages.values()
        if st.get("tool") in ("trainset", "sftgen", "qagen")
        for r in st.get("runs") or []
        for k in ("registry_final",)
        if (r.get("consumes") or {}).get(k)
    }
    prod_bl = {
        (r.get("consumes") or {}).get("blocklist")
        for st in stages.values()
        if st.get("tool") in ("trainset", "sftgen") and st.get("command") in ("build", "generate")
        for r in st.get("runs") or []
        if (r.get("consumes") or {}).get("blocklist")
    }
    for s in (*SFT_STAGES, *BLEND_STAGES):
        c = one_run(stages, s)["consumes"]
        if {c["registry_v01"]} != prod_v01:
            probs.append(f"{s}: registry_v01 {c['registry_v01']} ≠ 생산 단계 {sorted(prod_v01)}")
        if {c["blocklist"]} != prod_bl:
            probs.append(f"{s}: blocklist {c['blocklist']} ≠ 생산 단계 {sorted(prod_bl)}")
    uses = set(
        yaml.safe_load((REC / "flows" / "research.yaml").read_text(encoding="utf-8"))["uses"]
    )
    for s in (*respgen_stages(stages), *SFT_STAGES, *BLEND_STAGES):
        if s not in uses:
            probs.append(f"{s}: 흐름 research 의 uses 밖(decide·show 에 승인 항목이 안 뜸)")
    return probs


# ───────────────────────────── 진짜 레시피 = 문제 없음 ─────────────────────────────


def test_rewrite_paths(stages, cfg):
    assert p_rewrite_paths(stages, cfg) == []


def test_rewriter_wiring(stages, cfg):
    assert p_rewriter_wiring(stages, cfg) == []


def test_sft_inputs(stages):
    assert p_sft_inputs(stages) == []


def test_mix_config_reads_wired(stages):
    assert p_config_reads(stages) == []


def test_police_statute_config(cfg):
    assert p_police_statute(cfg) == []


def test_blend_pair(stages, cfg):
    assert p_blend(stages, cfg) == []


def test_pins_and_flow(stages):
    assert p_pins_and_flow(stages) == []


# ───────────────────────────── 음성 대조 ─────────────────────────────


def _mut(stages: dict, fn) -> dict:
    s = copy.deepcopy(stages)
    fn(s)
    return s


NEGATIVE = {
    "원 산출을 재작성과 함께": lambda s: [
        s[x]["runs"][0]["consumes"]["human"].append("art://trainset/law-sft@approved")
        for x in SFT_STAGES
    ],
    "대상 꼴 원천을 원 산출로": lambda s: [
        s[x]["runs"][0]["consumes"]["human"].__setitem__(0, "art://trainset/law-sft@approved")
        for x in SFT_STAGES
    ],
    "evidence 빠짐": lambda s: s["respgen_aihub_criminal"]["runs"][0]["consumes"].pop("evidence"),
    "재작성 모델 둘": lambda s: s["respgen_precedent"]["runs"][0]["consumes"].__setitem__(
        "model", "art://ckpt/model-ckpt.qwen3-8b-instruct@gate_passed"
    ),
    "S·S_C 입력 다름": lambda s: s["sft_instruct_start"]["runs"][0]["consumes"]["generated"].pop(),
    "bulk·extra 함께": lambda s: [
        s[x]["runs"][0]["consumes"]["generated"].append(
            "art://sftgen/sftgen-bulk-law.qwen3-5-122b-a10b@approved"   # 〔SFT-contract — D2-0826 ② 뒤 extra 가 배선됨 → 옛 bulk 를 함께 넣는 꼴〕
        )
        for x in SFT_STAGES
    ],
    "읽기 키 빠짐": lambda s: s["sft_main"]["runs"][0]["params_from_config"].pop(
        "police_statute_ids_path"
    ),
    "S_C 에 S 의 경찰 하한": lambda s: s["sft_instruct_start"]["runs"][0][
        "params_from_config"
    ].__setitem__("police_share_min", "sft.mix.police_share_min"),
    # 〔MX-rel2 — §46.10 ①〕 시범 재배합: 명령을 blend 로 되돌림 · 받지 않는 cpt.epochs_max 배선 · 덩이 잎 배선 빠짐
    "재배합 시범 명령 blend": lambda s: s["blend_pilot_relevance"].__setitem__("command", "blend"),
    "재배합 시범에 epochs_max": lambda s: s["blend_pilot_relevance"]["runs"][0][
        "params_from_config"
    ].__setitem__("epochs_max", "cpt.epochs_max"),
    "재배합 시범 담금질 몫 빠짐": lambda s: s["blend_pilot_relevance"]["runs"][0][
        "params_from_config"
    ].pop("anneal_qa_share"),
    "시범 blend 입력 다름": lambda s: s["blend_pilot"]["runs"][0]["consumes"]["corpus"].pop(),
    "되새김 원천 입력": lambda s: [
        s[b]["runs"][0]["consumes"]["corpus"].append("art://prep/aihub-121-corpus-clean@approved")
        for b in BLEND_STAGES
    ],
    "조각 빠짐": lambda s: [s[b]["runs"][0]["consumes"]["chunks"].pop(0) for b in BLEND_STAGES],
    "보존 목록 판 다름": lambda s: [
        s[x]["runs"][0]["consumes"].__setitem__(
            "registry_v01", "art://pbench/id-registry-v01@approved"
        )
        for x in SFT_STAGES
    ],
}


def _rw_run(s: dict) -> dict:
    return s["respgen_precedent"]["runs"][0]


# 재작성 배선 음성 대조 — 일부러 엇갈리게 만든 사본(stages 변이 또는 cfg 변이)이 p_rewriter_wiring 에 잡혀야 함
REWRITER_NEG_STAGES = {
    "ⓐ 항목 이름만 다른 모델": lambda s: _rw_run(s)["params_from_config"].__setitem__(
        "rewriter_entry", "base_model.models.qwen3-8b-instruct"
    ),
    "ⓐ 짝 표 칸만 다른 기반": lambda s: _rw_run(s)["params_from_config"].__setitem__(
        "rewriter", "base_model.instruct_pairs.qwen3-8b-base"
    ),
    "ⓑ 체크포인트 갈래만 다름": lambda s: _rw_run(s)["consumes"].__setitem__(
        "model", "art://ckpt/model-ckpt.qwen3-8b-instruct@gate_passed"
    ),
    "ⓒ 기반 이름이 primary 아님": lambda s: [
        s["respgen_precedent"]["runs"][0]["params_from_config"].__setitem__(
            "rewriter", "base_model.instruct_pairs.qwen3-8b-base"
        ),
        s["respgen_precedent"]["runs"][0]["params_from_config"].__setitem__(
            "rewriter_entry", "base_model.models.qwen3-8b-instruct"
        ),
        s["respgen_precedent"]["runs"][0]["consumes"].__setitem__(
            "model", "art://ckpt/model-ckpt.qwen3-8b-instruct@gate_passed"
        ),
    ],
    "rewriter 배선 빠짐": lambda s: _rw_run(s)["params_from_config"].pop("rewriter"),
    "옛 칸 남음": lambda s: _rw_run(s)["params_from_config"].__setitem__(
        "models", "base_model.models"
    ),
}


@pytest.mark.parametrize("case", sorted(REWRITER_NEG_STAGES))
def test_rewriter_negative_stages_caught(stages, cfg, case):
    s = _mut(stages, REWRITER_NEG_STAGES[case])
    got = p_rewriter_wiring(s, cfg) + p_rewrite_paths(s, cfg)
    print(case, "→", got[:2])  # noqa: T201
    assert got, f"음성 대조 「{case}」 를 못 잡음"


def test_rewriter_negative_config_caught(stages, cfg):
    """config 쪽을 엇갈리게: 짝 표 칸의 값이 다른 모델이 되면 항목·체크포인트와 어긋남(ⓐⓑ), Qwen 4B 줄(replication — 옛 primary)이 바뀌면 ⓒ."""
    c = copy.deepcopy(cfg)
    c["base_model"]["instruct_pairs"]["qwen3-4b-base"] = "qwen3-8b-instruct"
    got = p_rewriter_wiring(stages, c)
    assert any("ⓐ" in g for g in got) and any("ⓑ" in g for g in got), got
    c = copy.deepcopy(cfg)
    c["base_model"]["replication"] = ["qwen3-8b-base"]   # 〔D2-0716 ①〕 Qwen 4B 줄 이름이 바뀌면 ⓒ
    got = p_rewriter_wiring(stages, c)
    assert any("ⓒ" in g for g in got), got


@pytest.mark.parametrize("case", sorted(NEGATIVE))
def test_negative_controls_are_caught(stages, cfg, case):
    s = _mut(stages, NEGATIVE[case])
    got = (
        p_rewrite_paths(s, cfg)
        + p_sft_inputs(s)
        + p_config_reads(s)
        + p_blend(s, cfg)
        + p_pins_and_flow(s)
    )
    print(case, "→", got[:2])  # noqa: T201 — 음성 대조가 무엇으로 잡혔는지(-s 로 봄)
    assert got, f"음성 대조 「{case}」 를 못 잡음"
    assert not any("입력이 다름" in g for g in got) or case in (
        "S·S_C 입력 다름",
        "시범 blend 입력 다름",
    ), got  # 우연히 「입력 다름」으로만 잡히지 않게


def test_negative_police_statute_casegen_caught(cfg):
    c = copy.deepcopy(cfg)
    c["sft"]["mix"]["police_share_extra_targets"] = [EXTRA_TAG, "casegen"]
    assert p_police_statute(c)
    c = copy.deepcopy(cfg)
    c["sft"]["mix"]["police_statute_ids_sha256"] = "sha256:" + "0" * 64
    assert p_police_statute(c)


# ───────────────────────────── 파라미터 = 도구 pydantic 모델(입력은 가짜 참조) ─────────────────────────────


def built(stages: dict, cfg: dict, name: str) -> dict:
    """spine 처럼 run 파라미터를 지음 — params_from_config 값 + consumes 역할(가짜 참조 꼴)."""
    run = one_run(stages, name)

    def fake(ref: str) -> dict:
        return {"ref": ref, "content_id": "merkle:sha256:" + "0" * 64, "path": "<output>/x/y/z"}

    p = {k: cfg_get(cfg, v) for k, v in (run.get("params_from_config") or {}).items()}
    for role, v in (run.get("consumes") or {}).items():
        p[role] = [fake(x) for x in v] if isinstance(v, list) else fake(v)
    return p


@pytest.mark.parametrize("name", ["sft_main", "sft_instruct_start", "blend_main", "blend_pilot"])
def test_mix_params_validate(stages, cfg, name):
    model = SftParams if name.startswith("sft_") else BlendParams
    model.model_validate(built(stages, cfg, name))


def test_respgen_params_validate(stages, cfg):
    for name in respgen_stages(stages):
        RespgenParams.model_validate(built(stages, cfg, name))


def test_blend_gemma_run_mirrors_qwen(stages):
    """〔D2-0710〕 blend 두 단계의 gemma-4-12b run 은 qwen3-4b run 과 토크나이저·산출 이름만 다름."""
    st = stages
    want = {  # run → (토크나이저, 산출 이름) — 〔2026-11-27〕 시범에 기반 판 토크나이저 run(Gemma 기반 출발 — tokenizer_line·BOS 접두가 지시 판과 다름)
        "gemma-4-12b": "art://ckpt/model-tokenizer.gemma-4-12b-it@gate_passed",
        "gemma-4-12b-base": "art://ckpt/model-tokenizer.gemma-4-12b@gate_passed",
    }
    for name in ("blend_main", "blend_pilot"):
        a, *bs = st[name]["runs"]
        assert [a["id"], *(b["id"] for b in bs)] == ["qwen3-4b", "gemma-4-12b", "gemma-4-12b-base"], name   # 〔D2-0716 ①〕 본 섞기에도 기반 판 run
        ca = {k: v for k, v in a["consumes"].items() if k != "tokenizer"}
        stem = a["outputs"]["binidx"].removesuffix("-qwen3-4b")
        for b in bs:
            cb = {k: v for k, v in b["consumes"].items() if k != "tokenizer"}
            assert ca == cb, (name, b["id"])
            assert a["params_from_config"] == b["params_from_config"], (name, b["id"])
            assert b["consumes"]["tokenizer"] == want[b["id"]], (name, b["id"])
            assert b["outputs"] == {"binidx": f"{stem}-{b['id']}"}, (name, b["id"])
