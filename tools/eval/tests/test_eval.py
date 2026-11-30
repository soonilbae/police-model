# SPDX-License-Identifier: Apache-2.0
"""eval 단위 시험(구현자 몫의 최소 시험 — 수용 시험 EV 전수·음성 대조는 test-engineer 의 *_te 시험).

빠른 묶음(workspace 환경): 가짜 엔진(로그 확률 표)으로 순환·엄격 순환·BPB 식, 재채점 음성 대조, 평가 묶음 경계 검사,
시작 전 검사 갈래(one_model·권리·엔진 없음). gpu 묶음: train-hf 하위 프로세스 전 경로 — zstandard 가 없으면 건너뜀.
"""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "cpt" / "tests"))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))
sys.path.insert(0, str(HERE.parent / "src"))

import ckpt_fx as KF  # noqa: E402
import cpt_fx as FX  # noqa: E402
from pmodel_eval import checks, toolspec  # noqa: E402
from pmodel_eval import scoring as S  # noqa: E402, N812
from pmodel_eval import suitecheck as SC  # noqa: E402, N812

LINE = "sha256:" + "ab" * 32


class BiasedA:
    """가짜 엔진 — 이어쓰기 " A" 에 가장 높은 로그 확률(위치 편향 모델). BPB 용 이어쓰기는 바이트당 -1."""

    def logprobs(self, requests):
        out = []
        for _p, c in requests:
            if c == list(b" A"):
                out.append((-0.5, len(c), True))
            elif len(c) == 2:
                out.append((-2.0, len(c), False))
            else:
                out.append((-1.0 * len(c), len(c), False))
        return out


def enc(text: str) -> list[int]:
    return list(text.encode("utf-8"))


def test_toolspec_and_copies_match_declaration():
    assert toolspec.compare() == []
    assert toolspec.copies_diff() == []


def test_rotation_removes_position_bias():
    items = FX.default_items(6)
    rows = S.score(items, "main", BiasedA(), enc, ci_seed=0)
    assert len(rows) == 6 * 4 and [(r["problem_idx"], r["repeat"]) for r in rows] == sorted(
        (i, r) for i in range(6) for r in range(4)
    )
    agg = S.aggregate(rows, items, "main", bootstrap_n=200, ci_seed=0)
    assert (
        agg["overall"]["accuracy"] == 0.25
        and agg["overall"]["accuracy_strict"] == 0.0
        and agg["chance"] == 0.25
    )
    # 음성 대조: 순환을 끈 채점(r = 0 만) → 편향 모델이 정답이 A 인 문항을 다 맞힘 — 순환이 그 이득을 지움
    r0 = [r for r in rows if r["repeat"] == 0]
    a_items = sum(1 for it in items if it["answer"]["choice_index"] == 0)
    assert sum(r["reward"] for r in r0) == a_items and a_items > 0


def test_bpb_formula_by_hand():
    items = FX.default_items(2)
    rows = S.score(items, "easy", BiasedA(), enc, ci_seed=0)
    cont = " " + items[0]["answer"]["text"]
    n = len(cont.encode("utf-8"))
    assert rows[0]["reward"] == pytest.approx(n / (math.log(2) * n))  # sum = -n → BPB = 1/ln2
    assert rows[0]["metadata"]["metric"] == "bpb" and len(rows) == 2


def test_results_rescore_negative(tmp_path):
    items = FX.default_items(6)
    rows = S.score(items, "main", BiasedA(), enc, ci_seed=0)
    agg = S.aggregate(rows, items, "main", bootstrap_n=200, ci_seed=0)
    d = tmp_path / "r"
    d.mkdir()
    (d / "results.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    )
    bundle = {
        "derivation_key": "sha256:" + "0" * 64,
        "eval_suite_content_id": "x",
        "model_content_id": "y",
        "harness_version": S.HARNESS_VERSION,
        "render": {"id": S.render_id("main")},
        "seeds": [0],
        "scores": agg["scores"],
        "chance": agg["chance"],
        "dropped_items": [],
    }
    (d / "bundle.json").write_text(json.dumps(bundle))
    assert checks.results_problems(d, items, tier="main", bootstrap_n=200, ci_seed=0) == []
    bad = json.loads(json.dumps(bundle))
    bad["scores"]["article_number"]["accuracy"] = 0.9
    (d / "bundle.json").write_text(json.dumps(bad))
    assert any(
        "eval.rescore" in p
        for p in checks.results_problems(d, items, tier="main", bootstrap_n=200, ci_seed=0)
    )
    (d / "bundle.json").write_text(json.dumps(bundle))
    (d / "results.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows[:-1])
    )
    p = checks.results_problems(d, items, tier="main", bootstrap_n=200, ci_seed=0)
    assert any("eval.rotations_complete" in x for x in p) and any("results.bundle" in x for x in p)


# ── D2-0831 results.bundle — 한 과제 안에 보기 수가 섞인 묶음 ─────────────────────


def _mixed_items():
    """과제 하나(mix)에 4지·3지·5지가 섞임(kmmlu_pro·mmlu_pro 꼴) + 다른 과제(solo) 4지 하나 — 기대 줄 4+3+5+3+4 = 19."""
    spec = [(4, "mix"), (3, "mix"), (5, "mix"), (3, "mix"), (4, "solo")]
    return [
        {
            "id": f"m{i}",
            "task": t,
            "prompt": {
                "question": f"질문 {i}",
                "options": [{"text": f"보기{j}"} for j in range(k)],
            },
            "answer": {"choice_index": i % k, "text": f"보기{i % k}"},
            "exposure": {"source_text": "in_training"},
        }
        for i, (k, t) in enumerate(spec)
    ]


def _write_run(d, rows, items, tier, dropped=()):
    agg = S.aggregate(rows, items, tier, bootstrap_n=50, ci_seed=0)
    d.mkdir(exist_ok=True)
    (d / "results.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    )
    bundle = {
        "derivation_key": "sha256:" + "0" * 64,
        "eval_suite_content_id": "x",
        "model_content_id": "y",
        "harness_version": S.HARNESS_VERSION,
        "render": {"id": S.render_id(tier)},
        "seeds": [0],
        "scores": agg["scores"],
        "chance": agg["chance"],
        "dropped_items": [{"item_id": i, "reason": "prompt_too_long"} for i in dropped],
    }
    (d / "bundle.json").write_text(json.dumps(bundle))


def _bundle_msgs(d, items, tier):
    return [
        p
        for p in checks.results_problems(d, items, tier=tier, bootstrap_n=50, ci_seed=0)
        if p.startswith("results.bundle")
    ]


def test_results_bundle_mixed_k_counts_per_item(tmp_path):
    """옛 식(과제 순환 번호 합집합 × n)은 mix 과제를 5×4 = 20 으로 과대계상 — 새 식은 문항마다 k 의 합(15 + 4 = 19)."""
    items = _mixed_items()
    rows = S.score(items, "main", BiasedA(), enc, ci_seed=0)
    assert len(rows) == 19
    d = tmp_path / "r"
    _write_run(d, rows, items, "main")
    assert checks.results_problems(d, items, tier="main", bootstrap_n=50, ci_seed=0) == []
    # 입력을 못 받는 경로(결과 줄의 보기 수로 셈)도 통과
    assert _bundle_msgs(d, None, "main") == []
    # 음성 대조 ① 줄 하나 뺌(마지막 = solo 의 순환 3)
    _write_run(d, rows[:-1], items, "main")
    msgs = _bundle_msgs(d, items, "main")
    assert msgs and "기대 줄 수 19" in msgs[0] and "solo 기대 4·실제 3" in msgs[0]
    # 음성 대조 ② 3지 문항(m1)의 마지막 순환 하나 뺌 — 과제 mix 의 줄 수가 모자람(bundle 은 온전한 run 그대로)
    _write_run(tmp_path / "full", rows, items, "main")
    cut = [r for r in rows if not (r["item_id"] == "m1" and r["repeat"] == 2)]
    (d / "results.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in cut))
    (d / "bundle.json").write_text((tmp_path / "full" / "bundle.json").read_text())
    msgs = _bundle_msgs(d, items, "main")
    assert msgs and "mix 기대 15·실제 14" in msgs[0]
    assert _bundle_msgs(d, None, "main")  # 입력 없는 경로도 잡음


def test_results_bundle_mixed_k_easy_and_dropped(tmp_path):
    """easy = 문항마다 한 줄(보기 수와 무관) · dropped_items 의 문항은 기대에서 뺌."""
    items = _mixed_items()
    rows = S.score(items, "easy", BiasedA(), enc, ci_seed=0)
    d = tmp_path / "e"
    _write_run(d, rows, items, "easy")
    assert len(rows) == 5 and _bundle_msgs(d, items, "easy") == []
    _write_run(d, rows[:-1], items, "easy")
    assert _bundle_msgs(d, items, "easy")
    keep = [it for it in items if it["id"] != "m2"]  # 5지 문항을 길이 초과로 뺀 run
    rows = S.score(keep, "main", BiasedA(), enc, ci_seed=0)
    _write_run(d, rows, keep, "main", dropped=["m2"])
    assert len(rows) == 14 and _bundle_msgs(d, items, "main") == []
    _write_run(d, rows[:-1], keep, "main", dropped=["m2"])
    assert _bundle_msgs(d, items, "main")


# ── D2-0428 ② render-2(easy) · main 바이트 불변 ───────────────────────────────


def _mk(i, q, opts, c):
    return {
        "id": f"g{i}",
        "task": f"k{len(opts)}",
        "prompt": {"question": q, "options": [{"text": o} for o in opts]},
        "answer": {"choice_index": c, "text": opts[c]},
        "exposure": {"source_text": "in_training"},
    }


GOLD_ITEMS = [
    _mk(0, "가상법 제1조의 목적은?", ["가", "나", "다", "라"], 2),
    _mk(1, "여러 줄\n질문입니다", ["제2조", "제3조", "제4조"], 0),
    _mk(2, "세 번째 질문", ["예", "아니오"], 1),
]
# 아래 해시는 변경 전 코드(HEAD d5c85e7 의 scoring.py — render-1·eval-1)로 같은 입력을 돌려 잰 것(㉠ 2026-11-11)
GOLD_MAIN_ROWS = "6eabaa5f53c3535a95e44946e8b90677822159511195dfdf788d28875d5835d2"
GOLD_MAIN_AGG = "2fc524187799545e57c680a322100ed577b2fe8eed9f5919f4bc5380791a597b"
OLD_EASY_ROWS = (
    "f84d7ed77d00ca5a38787d864e6a73e16fa4196e48bb2bc16ce79e0dd993398e"  # 옛 easy(render-1)
)


def _sha(obj) -> str:
    return hashlib.sha256(
        (
            "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in obj)
            if isinstance(obj, list)
            else json.dumps(obj, ensure_ascii=False, sort_keys=True)
        ).encode()
    ).hexdigest()


def test_main_unchanged_render1_golden():
    """main 불변(eval.md §15 ④): 변경 전 코드로 잰 results 줄·집계 해시와 같음 — render-1 문자열은 한 글자도 안 바뀜."""
    rows = S.score(GOLD_ITEMS, "main", BiasedA(), enc, ci_seed=0, prefix=[2])
    assert _sha(rows) == GOLD_MAIN_ROWS
    assert _sha(S.aggregate(rows, GOLD_ITEMS, "main", bootstrap_n=200, ci_seed=0)) == GOLD_MAIN_AGG
    assert rows[0]["prompt"] == "질문: 가상법 제1조의 목적은?\nA. 가\nB. 나\nC. 다\nD. 라\n답:"
    assert (
        S.render_id("main")
        == S.render_id("final_aux")
        == S.render_id("final_heldout")
        == "render-1"
    )
    assert S.HARNESS_VERSION == "eval-2"


def test_easy_render2_no_option_lines():
    rows = S.score(GOLD_ITEMS, "easy", BiasedA(), enc, ci_seed=0, prefix=[2])
    assert S.render_id("easy") == "render-2" and len(rows) == 3
    for r, it in zip(rows, GOLD_ITEMS, strict=True):
        q = it["prompt"]["question"]
        assert r["prompt"] == f"질문: {q}\n답:"
        assert (
            r["model_output"][0]["continuation"] == " " + it["answer"]["text"]
        )  # 이어쓰기는 그대로
        assert not any(f"\n{L}. " in r["prompt"] for L in "ABCD")  # 음성: 보기 줄이 없음
    # 옛 easy(보기 포함 render-1)와는 다른 산출 — 옛 점수와 새 점수를 섞지 않는 근거
    assert _sha(rows) != OLD_EASY_ROWS
    # 요청 바이트: 프롬프트 id = BOS 접두 + render-2 인코딩, 이어쓰기 id 는 " " + 정답 문자열
    rec = _Rec()
    S.score(GOLD_ITEMS, "easy", rec, enc, ci_seed=0, prefix=[2])
    assert rec.reqs[0] == ([2, *enc("질문: 가상법 제1조의 목적은?\n답:")], enc(" 다"))


class _Rec:
    def __init__(self):
        self.reqs = []

    def logprobs(self, reqs):
        self.reqs += [(list(p), list(c)) for p, c in reqs]
        return [(-1.0, len(c), False) for _p, c in reqs]


def _write_results(d: Path, items, tier: str, rows, *, render_id: str | None = None):
    d.mkdir(parents=True, exist_ok=True)
    (d / "results.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    )
    agg = S.aggregate(rows, items, tier, bootstrap_n=200, ci_seed=0)
    (d / "bundle.json").write_text(
        json.dumps(
            {
                "derivation_key": "sha256:" + "0" * 64,
                "eval_suite_content_id": "x",
                "model_content_id": "y",
                "harness_version": S.HARNESS_VERSION,
                "render": {"id": render_id or S.render_id(tier)},
                "seeds": [0],
                "scores": agg["scores"],
                "chance": agg["chance"],
                "dropped_items": [],
            }
        )
    )


def test_render_matches_tier_postcheck(tmp_path):
    kw = {"bootstrap_n": 200, "ci_seed": 0}
    main_rows = S.score(GOLD_ITEMS, "main", BiasedA(), enc, ci_seed=0)
    easy_rows = S.score(GOLD_ITEMS, "easy", BiasedA(), enc, ci_seed=0)
    _write_results(tmp_path / "m", GOLD_ITEMS, "main", main_rows)
    _write_results(tmp_path / "e", GOLD_ITEMS, "easy", easy_rows)
    assert checks.results_problems(tmp_path / "m", GOLD_ITEMS, tier="main", **kw) == []
    assert checks.results_problems(tmp_path / "e", GOLD_ITEMS, tier="easy", **kw) == []
    for tier in ("final_aux", "final_heldout"):  # 봉인 tier 는 main 과 같은 렌더
        assert checks.results_problems(tmp_path / "m", GOLD_ITEMS, tier=tier, **kw) == []

    def only(probs):
        return [p for p in probs if "eval.render_matches_tier" in p]

    # 음성 1: easy 묶음에 옛 render-1 프롬프트(보기 포함)가 남음 — 새 render-2 로 다시 렌더한 것과 다름
    old_rows = json.loads(json.dumps(easy_rows))
    for r, it in zip(old_rows, GOLD_ITEMS, strict=True):
        r["prompt"] = S.render(
            it["prompt"]["question"], [o["text"] for o in it["prompt"]["options"]]
        )
    _write_results(tmp_path / "e_old", GOLD_ITEMS, "easy", old_rows)
    got = only(checks.results_problems(tmp_path / "e_old", GOLD_ITEMS, tier="easy", **kw))
    assert got and "보기 줄" in got[0]
    # 음성 2: main 묶음에 보기 없는 render-2 프롬프트
    bad_main = json.loads(json.dumps(main_rows))
    for r in bad_main:
        r["prompt"] = S.render_easy(GOLD_ITEMS[r["problem_idx"]]["prompt"]["question"])
    _write_results(tmp_path / "m_bad", GOLD_ITEMS, "main", bad_main)
    assert only(checks.results_problems(tmp_path / "m_bad", GOLD_ITEMS, tier="main", **kw))
    # 음성 3: 순환 r 을 안 돌린 main 프롬프트(r=1 줄에 r=0 보기 순서)
    rot = json.loads(json.dumps(main_rows))
    for r in rot:
        if r["repeat"] == 1:
            r["prompt"] = main_rows[[x["repeat"] for x in main_rows].index(0)]["prompt"]
    _write_results(tmp_path / "m_rot", GOLD_ITEMS, "main", rot)
    assert only(checks.results_problems(tmp_path / "m_rot", GOLD_ITEMS, tier="main", **kw))
    # 음성 4: bundle.render.id 가 tier 와 안 맞음(easy 에 render-1) · render 칸 없음
    _write_results(tmp_path / "e_id", GOLD_ITEMS, "easy", easy_rows, render_id="render-1")
    assert only(checks.results_problems(tmp_path / "e_id", GOLD_ITEMS, tier="easy", **kw))
    b = json.loads((tmp_path / "e" / "bundle.json").read_text())
    del b["render"]
    (tmp_path / "e" / "bundle.json").write_text(json.dumps(b))
    assert any(
        "render" in p
        for p in checks.results_problems(tmp_path / "e", GOLD_ITEMS, tier="easy", **kw)
    )


def test_suite_boundary_negative(tmp_path):
    out = tmp_path / "o"
    good = FX.make_suite(out)
    assert SC.boundary_problems(good)[1] == []
    items = FX.default_items(2)
    items[0]["prompt"]["question"] += " 정답은 " + items[0]["answer"]["text"]
    bad = FX.make_suite(out, items=items, name="suite-bad")
    assert any("item.answer_not_in_prompt" in p for p in SC.boundary_problems(bad)[1])


def _fails(plan) -> set[tuple[str, str]]:
    return {(f.item, f.error) for f in plan.failures}


def _bundle(out: Path, suite: Path, **models):
    p = {"suite": FX.ref(out, suite), "position": "balanced_cyclic", "bootstrap_n": 200}
    p.update({k: FX.ref(out, v) for k, v in models.items()})
    return p


def test_precheck_one_model_and_rights(tmp_path):
    out = tmp_path / "o"
    suite = FX.make_suite(out)
    init = FX.make_fake_checkpoint(out, line=LINE)
    assert ("inputs.one_model", "input_invalid") in _fails(
        checks.precheck(_bundle(out, suite), out)
    )
    assert ("inputs.one_model", "input_invalid") in _fails(
        checks.precheck(_bundle(out, suite, model=init, model_native=init), out)
    )
    deny = FX.make_suite(out, name="suite-deny", rights={**FX.ALLOW, "evaluate": "deny"})
    assert ("rights.evaluate_allowed", "rights_action_denied") in _fails(
        checks.precheck(_bundle(out, deny, model=init), out)
    )
    assert ("params.implemented", "param_value_not_implemented") in _fails(
        checks.precheck({**_bundle(out, suite, model=init), "scoring": ["generate_parse"]}, out)
    )


def test_precheck_without_engine_is_engine_missing(tmp_path):
    import importlib.util  # noqa: PLC0415

    if importlib.util.find_spec("torch") is not None:
        pytest.skip("torch 가 있는 환경")
    out = tmp_path / "o"
    suite = FX.make_suite(out, tier="final_aux")
    init = FX.make_fake_checkpoint(out, line=LINE)
    plan = checks.precheck(_bundle(out, suite, model=init), out)
    assert {f.error for f in plan.failures} == {"engine_missing"}
    assert any("봉인" in n for n in plan.notes)  # 시작 전 검사는 토큰을 쓰지 않고 알리기만


# ── gpu: train-hf 하위 프로세스(전 경로) ─────────────────────────────────────


def _train_hf_has_zstd() -> bool:
    if not KF.TRAIN_PY.exists():
        return False
    return (
        subprocess.run(
            [str(KF.TRAIN_PY), "-c", "import zstandard"], capture_output=True, check=False
        ).returncode
        == 0
    )


@pytest.mark.gpu
@pytest.mark.skipif(
    not _train_hf_has_zstd(),
    reason="train-hf 인터프리터에 zstandard 가 없음(cp312 휠 내려받기 승인 대기) — 전 경로 시험 불가",
)
def test_evaluate_twice_same_and_sealed_denied(tmp_path):
    cids = []
    for tag in ("a", "b"):
        out = tmp_path / tag / "output"
        out.mkdir(parents=True)
        cache = KF.make_fake_hf_cache(tmp_path / tag / "hf")
        r = KF.run_tool(
            "ckpt",
            "import",
            KF.ckpt_bundle(),
            out,
            tmp_path / tag / "runs" / "ckpt",
            env={"HF_HUB_CACHE": str(cache)},
        )
        assert r.returncode == 0, r.stderr
        init = next(out.glob("ckpt/tiny-init/*/"))
        suite = FX.make_suite(out)
        b = {
            "bundle_version": 1,
            "origin": {},
            "recipe": None,
            "outputs": {"results": "res"},
            "params": _bundle(out, suite, model=init),
        }
        r = KF.run_tool(
            "eval",
            "evaluate",
            b,
            out,
            tmp_path / tag / "runs" / "eval",
            env={"CUDA_VISIBLE_DEVICES": "0"},
        )
        assert r.returncode == 0, r.stderr
        st = KF.status(tmp_path / tag / "runs" / "eval")
        cids.append(json.loads((out / st["results"] / "manifest.json").read_text())["content_id"])
        if tag == "a":
            gate = FX.make_suite(out, tier="final_aux", name="suite-gate")
            g = {**b, "outputs": {"results": "res-gate"}, "params": _bundle(out, gate, model=init)}
            r = KF.run_tool("eval", "evaluate", g, out, tmp_path / "a" / "runs" / "gate")
            assert (
                r.returncode == 2
                and KF.status(tmp_path / "a" / "runs" / "gate")["error_type"]
                == "sealed_access_denied"
            )
            assert not list(out.glob("eval/res-gate/*/manifest.json"))
    assert cids[0] == cids[1]


class Oracle:
    """양성 대조 — 정답 문자를 아는 가짜 엔진(요청 순서 = 문항 × 순환 × 보기)."""

    def __init__(self, items):
        self.want = []
        for it in items:
            k, c = len(it["prompt"]["options"]), it["answer"]["choice_index"]
            for r in range(k):
                self.want += [j == (c + r) % k for j in range(k)]

    def logprobs(self, requests):
        return [(-0.1 if w else -5.0, 1, w) for w, _ in zip(self.want, requests, strict=True)]


def test_oracle_engine_scores_one():
    items = FX.default_items(6)
    rows = S.score(items, "main", Oracle(items), enc, ci_seed=0)
    agg = S.aggregate(rows, items, "main", bootstrap_n=200, ci_seed=0)
    assert agg["overall"]["accuracy"] == 1.0 and agg["overall"]["accuracy_strict"] == 1.0


def test_rights_are_minimum_of_inputs():
    from pmodel_eval.runtime import rights_min  # noqa: PLC0415

    suite = {**FX.ALLOW, "distribute": "deny", "serve_output": "poc_only"}
    out = rights_min(suite, FX.ALLOW)
    assert (
        out["distribute"] == "deny"
        and out["serve_output"] == "poc_only"
        and out["evaluate"] == "allow"
    )
    assert rights_min({}, FX.ALLOW)["train"] == "deny"  # 없는 키 = deny


def _run_fake(tmp: Path, out: Path, params: dict, tag: str, env: dict | None = None):
    """workspace 인터프리터(zstandard 있음) + PMODEL_EVAL_ENGINE=fake 로 cli 전 경로(EV-02 의 시험 손잡이)."""
    b = {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": {"results": f"res-{tag}"},
        "params": params,
    }
    return KF.run_tool(
        "eval",
        "evaluate",
        b,
        out,
        tmp / "runs" / tag,
        python=Path(sys.executable),
        env={"PMODEL_EVAL_ENGINE": "fake", **(env or {})},
    )


def test_fake_engine_full_path_twice_same_and_marked(tmp_path):
    cids = []
    for tag in ("a", "b"):
        out = tmp_path / tag / "output"
        suite = FX.make_suite(out)
        init = FX.make_fake_checkpoint(out, line=LINE)
        r = _run_fake(tmp_path / tag, out, _bundle(out, suite, model=init), "main")
        assert r.returncode == 0, r.stderr + r.stdout
        st = KF.status(tmp_path / tag / "runs" / "main")
        art = out / st["results"]
        meas = json.loads((art / "measures.json").read_text())
        assert meas["eval.test_knobs"] == {"PMODEL_EVAL_ENGINE": "fake"} and meas["eval.n"] == 6
        assert not list(
            out.glob("_index/by-key/*")
        )  # 시험 손잡이 산출물은 캐시 포인터에 오르지 않음
        cids.append(json.loads((art / "manifest.json").read_text())["content_id"])
    assert cids[0] == cids[1]


def test_fake_engine_drops_too_long_items(tmp_path):
    out = tmp_path / "o"
    items = FX.default_items(4)
    items[1]["prompt"]["question"] = (
        "가상 질문 " * 40
    )  # 바이트 토크나이저 — 모델 최대 길이 128 을 넘음
    suite = FX.make_suite(out, items=items)
    init = FX.make_fake_checkpoint(out, line=LINE)
    r = _run_fake(tmp_path, out, _bundle(out, suite, model=init), "long")
    assert r.returncode == 0, r.stderr + r.stdout
    art = out / KF.status(tmp_path / "runs" / "long")["results"]
    bundle = json.loads((art / "bundle.json").read_text())
    meas = json.loads((art / "measures.json").read_text())
    assert [d["item_id"] for d in bundle["dropped_items"]] == [items[1]["id"]] and all(
        d["reason"] == "prompt_too_long" for d in bundle["dropped_items"]
    )
    led = meas["eval.ledger"]
    assert led["in"] == 4 and led["out"] + led["dropped"]["prompt_too_long"] == 4
    assert led["dropped"]["prompt_too_long"] == len(bundle["dropped_items"])


def test_extrapolation_shape_and_inheritance():
    from pmodel_eval import extrap  # noqa: PLC0415

    s = {"limit": 2, "units_in": 6, "units_taken": 2}
    e = extrap.extrapolate(
        s, by="문항", wall=3.0, peak=500.0, base=100.0, inputs_sample=False, upstream=None
    )
    assert e == {
        "basis": {"by": "문항", "ratio": 3.0, "inherited": False},
        "wall_seconds": 9.0,
        "peak_rss_mb": 500.0,
        "memory_rule": "streaming",
        "base_rss_mb": 100.0,
    }
    s1 = {"limit": 9, "units_in": 6, "units_taken": 6}
    assert extrap.extrapolate(
        s1, by="문항", wall=3.0, peak=1, base=1, inputs_sample=True, upstream=4.0
    )["basis"] == {"by": "문항", "ratio": 4.0, "inherited": True}
    s2 = {"limit": 9, "units_in": 6, "units_taken": 6}
    assert (
        extrap.extrapolate(
            s2, by="문항", wall=3.0, peak=1, base=1, inputs_sample=True, upstream=None
        )
        is None
    )
    assert "no_extrapolation" in s2


def test_precheck_only_failure_writes_precheck_json(tmp_path):
    out = tmp_path / "o"
    suite = FX.make_suite(out)
    b = {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": {"results": "r"},
        "params": _bundle(out, suite),
    }
    r = KF.run_tool(
        "eval",
        "evaluate",
        b,
        out,
        tmp_path / "runs" / "pc",
        python=Path(sys.executable),
        extra=["--precheck-only"],
    )
    assert r.returncode == 2
    pj = json.loads((tmp_path / "runs" / "pc" / "precheck.json").read_text())
    assert pj["error_type"] == "input_invalid" and pj["failures"][0]["item"] == "inputs.one_model"
    assert not (tmp_path / "runs" / "pc" / "status.json").exists()


def test_fake_engine_sample_run_extrapolates(tmp_path):
    out = tmp_path / "o"
    suite = FX.make_suite(out)
    init = FX.make_fake_checkpoint(out, line=LINE)
    r = _run_fake(tmp_path, out, {**_bundle(out, suite, model=init), "limit": 2}, "lim")
    assert r.returncode == 0, r.stderr + r.stdout
    st = KF.status(tmp_path / "runs" / "lim", sample=True)
    m = json.loads((out / st["results"] / "measures.json").read_text())
    assert m["eval.extrapolated_full"]["basis"] == {"by": "문항", "ratio": 3.0, "inherited": False}
    assert m["eval.ledger"]["dropped"]["beyond_limit"] == 4
