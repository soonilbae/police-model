# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""eval 수용 시험 EV-01~08(docs/tools/eval.md §9) — test-engineer. 합성 상류 → 한 줄 사슬 → tiny 체크포인트 채점(GPU 1).

채점은 결과의 sum_logits 로 다시 계산해 대조(제품과 다른 손 — 계약 §3 ③④⑤ 문안).
"""

from __future__ import annotations

import importlib.util
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]


def _load(name: str, path: Path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V = _load("vslice_lib", REPO / "tests" / "vslice" / "vslice_lib.py")
mu = V.mu
LETTERS = "ABCDEFGH"


@pytest.fixture(scope="module")
def ch(tmp_path_factory) -> V.Chain:
    return V.Chain(mu.build(tmp_path_factory.mktemp("ev_up")))


def _gpu() -> None:
    if not V.gpu_ok():
        pytest.skip("GPU 없음(nightly 시험)")


def rescore(results: list[dict], tier: str) -> dict[str, dict]:
    """계약 §3 ③④: 문항별 점수 → 과제별 {n, accuracy, accuracy_strict} | {n, bpb}. 문제가 있으면 AssertionError."""
    by: dict[str, dict[str, list]] = {}
    for x in results:
        by.setdefault(x["task"], {}).setdefault(x["item_id"], []).append(x)
    out = {}
    for task, items in by.items():
        if tier == "main":
            per, strict = [], []
            for iid, lines in items.items():
                k = len(lines[0]["model_output"])
                assert sorted(x["repeat"] for x in lines) == list(range(k)), (
                    iid,
                    "순환 수 ≠ 보기 수",
                )
                assert sorted(x["expected_answer"] for x in lines) == sorted(LETTERS[:k]), (
                    iid,
                    "정답이 모든 자리를 한 번씩 돌지 않음",
                )
                rw = []
                for x in lines:
                    s = [o["sum_logits"] for o in x["model_output"]]
                    pick = LETTERS[s.index(max(s))]
                    assert x["extracted_answer"] == pick, (
                        iid,
                        x["repeat"],
                        x["extracted_answer"],
                        pick,
                    )
                    rw.append(1.0 if pick == x["expected_answer"] else 0.0)
                    assert x["reward"] == rw[-1]
                per.append(sum(rw) / k)
                strict.append(1.0 if all(rw) else 0.0)
            out[task] = {
                "n": len(items),
                "accuracy": sum(per) / len(per),
                "accuracy_strict": sum(strict) / len(strict),
            }
        else:
            bpb = []
            for iid, lines in items.items():
                (x,) = lines
                cont = " " + x["expected_answer"]
                want = -x["model_output"][0]["sum_logits"] / (
                    math.log(2) * len(cont.encode("utf-8"))
                )
                assert abs(x["reward"] - want) < 1e-6, (iid, x["reward"], want)
                bpb.append(x["reward"])
            out[task] = {"n": len(items), "bpb": sum(bpb) / len(bpb)}
    return out


def _check_bundle(res: Path, suite: Path, tier: str) -> None:
    rows = V.read_jsonl(res / "results.jsonl")
    b0 = V.read_json(res / "bundle.json")
    dropped = {d["item_id"] for d in b0.get("dropped_items") or []}  # 길이 초과 문항(D2-0189 ⑲)
    assert all(d.get("reason") == "prompt_too_long" for d in b0.get("dropped_items") or [])
    assert (V.measures(res)["eval.ledger"]["dropped"].get("prompt_too_long", 0)) == len(dropped)
    items = {i["id"]: i for i in V.suite_items(suite) if i["id"] not in dropped}
    assert {x["item_id"] for x in rows} == set(items), "결과 문항 = suite − dropped_items 가 아님"
    assert [(x["problem_idx"], x["repeat"]) for x in rows] == sorted(
        (x["problem_idx"], x["repeat"]) for x in rows
    )
    want_lines = (
        sum(len(i["prompt"]["options"]) for i in items.values()) if tier == "main" else len(items)
    )
    assert len(rows) == want_lines, (len(rows), want_lines)
    b = V.read_json(res / "bundle.json")
    mine = rescore(rows, tier)
    for task, sc in mine.items():
        for k, v in sc.items():
            assert abs(b["scores"][task][k] - v) < 1e-9, (task, k, b["scores"][task][k], v)
    assert (
        b["eval_suite_content_id"] == V.manifest(suite)["content_id"]
        and b["harness_version"] == "eval-2"  # D2-0428 ② — easy 렌더 판 올림(옛 eval-1)
    )
    assert b["render"]["id"] == ("render-2" if tier == "easy" else "render-1")
    for x in rows:
        assert x["prompt"].startswith("질문: ") and x["prompt"].endswith("\n답:")
        q = items[x["item_id"]]["prompt"]["question"]
        if tier == "easy":  # render-2: 보기 목록 없음 — 질문 한 줄 + 답:
            assert x["prompt"] == f"질문: {q}\n답:", (x["item_id"], x["prompt"])
        else:  # render-1: 보기 줄(A. …)이 있음
            assert x["prompt"].startswith(f"질문: {q}\nA. "), (x["item_id"], x["prompt"])
        import hashlib

        assert x["prompt_hash"] == hashlib.sha256(x["prompt"].encode("utf-8")).hexdigest() or x[
            "prompt_hash"
        ].endswith(hashlib.sha256(x["prompt"].encode("utf-8")).hexdigest())


@pytest.mark.gpu
def test_ev_01_results_and_bundle(ch, tmp_path) -> None:
    """EV-01: results 줄 수 = Σ main 보기 수 + easy 문항 수, bundle 점수 = results 에서 다시 센 값. 음성 대조: bundle accuracy 를 바꾼 산출물."""
    _gpu()
    h = ch.holdout()
    for tier in ("main", "easy"):
        _check_bundle(ch.evaluate("baseline", tier), h.need(f"suite_{tier}"), tier)
    res = ch.evaluate("baseline", "main")

    def bump(p: Path) -> None:
        b = V.read_json(p / "bundle.json")
        t = next(iter(b["scores"]))
        b["scores"][t]["accuracy"] = 1.0 - b["scores"][t]["accuracy"] + 0.123
        (p / "bundle.json").write_text(json.dumps(b, sort_keys=True), encoding="utf-8")

    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(res, bump, name="baseline-tiny-main-bumped", out=ch.out)
    r = V.run_postcheck("eval", bad, out=ch.out)
    print("음성 대조(bundle accuracy 바꿈):", r.rc, r.says("eval.rescore"))
    assert r.rc != 0 and r.says("eval.rescore"), r.brief()


def test_ev_02_rotation_scoring_by_hand() -> None:
    """EV-02: 순환·엄격 순환·BPB 식을 손계산과 대조 — 「늘 A」 편향 모델은 순환 평균 1/k, 순환을 끄면 1(시험이 그 차이를 잡음).

    ※ 계약의 「CPU 에서 도는 가짜 엔진」을 제품에 꽂는 자리(env·플러그인)가 계약에 없음 — 여기서는 채점 식 자체를 결과 꼴로 대조하고,
    제품 결과는 EV-01 이 같은 함수(rescore)로 다시 셈. 꽂는 자리는 계약 질문으로 올림.
    """
    k = 4
    lines = []
    for r in range(k):
        lines.append(
            {
                "task": "t",
                "item_id": "q1",
                "repeat": r,
                "expected_answer": LETTERS[(0 + r) % k],
                "model_output": [{"sum_logits": 0.0 if j == 0 else -1.0} for j in range(k)],
                "extracted_answer": "A",
                "reward": 1.0 if LETTERS[(0 + r) % k] == "A" else 0.0,
            }
        )
    sc = rescore(lines, "main")["t"]
    assert sc["accuracy"] == 1 / k and sc["accuracy_strict"] == 0.0
    no_rot = [x for x in lines if x["repeat"] == 0]
    assert sum(x["reward"] for x in no_rot) / len(no_rot) == 1.0, (
        "음성 대조: 순환을 끈 채점은 편향 모델에 정확도 1"
    )
    e = [
        {
            "task": "e",
            "item_id": "q2",
            "repeat": 0,
            "expected_answer": "적극",
            "model_output": [{"sum_logits": -7.0}],
            "reward": 7.0 / (math.log(2) * len(" 적극".encode())),
        }
    ]
    assert abs(rescore(e, "easy")["e"]["bpb"] - 7.0 / (math.log(2) * 7)) < 1e-12


def _sealed_copy(ch, tier: str = "final_aux") -> Path:
    def seal(p: Path) -> None:
        (p / "access.json").write_text(json.dumps({"tier": tier}), encoding="utf-8")
        sj = V.read_json(p / "suite.json")
        sj["tier"] = tier
        (p / "suite.json").write_text(
            json.dumps(sj, ensure_ascii=False, sort_keys=True), encoding="utf-8"
        )

    return V.recommit(ch.holdout().need("suite_main"), seal, name="suite-gate-once-te")


@pytest.mark.slow
def test_ev_03_sealed_denied(ch, tmp_path) -> None:
    """EV-03(VL-08): fixture 로 만든 final_aux suite → 토큰 없이·지어낸 토큰으로 sealed_access_denied(끝 코드 2, manifest 없음)."""
    V.require("eval", "ckpt")
    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    s = _sealed_copy(ch)
    for env, rid in (({}, "notoken"), ({"PMODEL_SEALED_TOKEN": "made-up-token"}, "faketoken")):
        r = V.run_tool(
            "eval",
            "evaluate",
            ch.eval_params("main", native=False, suite=V.art(s)),
            out=ch.out,
            outputs={"results": f"sealed-{rid}"},
            env=env,
            run_id=rid,
        )
        assert r.rc == 2 and "sealed_access_denied" in r.failure_errors(), r.brief()
        assert not V.name_dirs(ch.out, "eval", f"sealed-{rid}")


@pytest.mark.gpu
def test_ev_03_skip_access_break_caught(ch, tmp_path) -> None:
    """EV-03 음성 대조: PMODEL_EVAL_BREAK=skip_access → 결과가 생겨 시험이 「봉인 확인을 건너뛴 결과물」을 잡음."""
    _gpu()
    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    s = _sealed_copy(ch)
    r = V.run_tool(
        "eval",
        "evaluate",
        ch.eval_params("main", native=False, suite=V.art(s)),
        out=ch.out,
        outputs={"results": "sealed-skip"},
        env={"PMODEL_EVAL_BREAK": "skip_access"},
        run_id="skip",
    )
    leaked = bool(V.name_dirs(ch.out, "eval", "sealed-skip"))
    print("음성 대조(봉인 확인 건너뜀): 결과 생김 =", leaked, r.rc)
    assert leaked


@pytest.mark.slow
def test_ev_04_one_model(ch) -> None:
    """EV-04: model·model_native 둘 다 / 둘 다 없음 → inputs.one_model 거부."""
    V.require("eval", "ckpt")
    both = ch.eval_params("main", native=False, model_native=V.art(ch.checkpoint()))
    none = ch.eval_params("main", native=False)
    none.pop("model")
    for p, rid in ((both, "both"), (none, "none")):
        r = V.run_tool(
            "eval", "evaluate", p, out=ch.out, outputs={"results": f"one-model-{rid}"}, run_id=rid
        )
        assert r.rc == 2 and (
            r.says("inputs.one_model") or "param_invalid" in r.failure_errors()
        ), r.brief()
        assert not V.name_dirs(ch.out, "eval", f"one-model-{rid}")


@pytest.mark.gpu
def test_ev_05_reproducible(ch, tmp_path) -> None:
    """EV-05(VL-07): 같은 기계에서 두 번(다른 출력 루트) → content_id 같음. 음성 대조: PMODEL_EVAL_BREAK=nondeterministic."""
    _gpu()
    c2 = V.Chain(mu.build(tmp_path / "twin"))
    a, b = ch.evaluate("baseline", "main"), c2.evaluate("baseline", "main")
    assert V.manifest(a)["content_id"] == V.manifest(b)["content_id"]
    c3 = V.Chain(mu.build(tmp_path / "broken"))
    r = V.run_tool(
        "eval",
        "evaluate",
        c3.eval_params("main", native=False),
        out=c3.out,
        outputs={"results": "baseline-tiny-main"},
        env={"PMODEL_EVAL_BREAK": "nondeterministic"},
    )
    diff = V.manifest(r.need("results"))["content_id"] != V.manifest(a)["content_id"]
    print("음성 대조(결정 조건 끔): content_id 다름 =", diff)
    assert diff


@pytest.mark.slow
def test_ev_06_evaluate_denied(ch, tmp_path) -> None:
    """EV-06: evaluate = deny 인 suite → rights_action_denied."""
    V.require("eval", "ckpt")
    s = ch.holdout().need("suite_main")
    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(
        s,
        lambda p: None,
        name="suite-main-deny",
        fields={"rights": {**V.manifest(s)["rights"], "evaluate": "deny"}},
        out=ch.out,
    )
    r = V.run_tool(
        "eval",
        "evaluate",
        ch.eval_params("main", native=False, suite=V.art(bad)),
        out=ch.out,
        outputs={"results": "deny"},
    )
    assert r.rc == 2 and "rights_action_denied" in r.failure_errors(), r.brief()


@pytest.mark.gpu
def test_ev_07_baseline_vs_track(ch) -> None:
    """EV-07(VL-12): baseline(ckpt)과 track(cpt)의 bundle — 같은 suite content_id·같은 문항 집합, model_content_id 가 각각 ckpt·cpt."""
    _gpu()
    for tier in ("main", "easy"):
        a, b = ch.evaluate("baseline", tier), ch.evaluate("track", tier)
        ba, bb = V.read_json(a / "bundle.json"), V.read_json(b / "bundle.json")
        assert ba["eval_suite_content_id"] == bb["eval_suite_content_id"]
        assert {x["item_id"] for x in V.read_jsonl(a / "results.jsonl")} == {
            x["item_id"] for x in V.read_jsonl(b / "results.jsonl")
        }
        assert ba["model_content_id"] == V.manifest(ch.checkpoint())["content_id"]
        assert bb["model_content_id"] == V.manifest(ch.cpt_run().need("final"))["content_id"]
        for d in (a, b):
            assert V.ledger_problems(V.measures(d), "eval") == [] and V.no_abs_paths(d) == []


@pytest.mark.slow
def test_ev_08_workspace_import_engine_missing(ch) -> None:
    """EV-08: workspace 환경에서 entry·checks·params import 됨, 실행 → engine_missing."""
    V.require("eval", "ckpt")
    env = {**os.environ, "PYTHONPATH": str(REPO / "tools" / "eval" / "src")}
    p = subprocess.run(
        [str(V.PY_WS), "-c", "import pmodel_eval.cli, pmodel_eval.checks, pmodel_eval.params"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert p.returncode == 0, p.stdout + p.stderr
    r = V.run_tool(
        "eval",
        "evaluate",
        ch.eval_params("main", native=False),
        out=ch.out,
        outputs={"results": "ws"},
        python=V.PY_WS,
        run_id="ws",
    )
    assert r.rc == 2 and "engine_missing" in r.failure_errors(), r.brief()


def _fake(ch, tier: str, name: str, **kw):
    """CPU 가짜 엔진(PMODEL_EVAL_ENGINE=fake — torch 없이, workspace 인터프리터)으로 eval 한 번."""
    V.require("eval", "ckpt")
    return V.run_tool(
        "eval",
        "evaluate",
        ch.eval_params(tier, native=False, **kw),
        out=ch.out,
        outputs={"results": name},
        env={"PMODEL_EVAL_ENGINE": "fake"},
        python=V.PY_WS,
        run_id=name,
    )


@pytest.mark.slow
def test_ev_02_fake_engine_rescore(ch, tmp_path) -> None:
    """EV-02(D2-0189 ⑬): 가짜 엔진 결과로 순환·엄격 순환·BPB 를 손계산(rescore)과 대조, eval.test_knobs 표지,
    그 산출물은 승격 거부·하류 해석 거부(S6 input_is_test_artifact). 음성 대조는 위 손계산 시험(순환을 끈 채점)."""
    from pmodel_core import registry, resolver

    ch = ch.fork(tmp_path / "neg")  # 시험 손잡이 산출물은 별도 출력 루트에서만
    h = ch.holdout()
    for tier in ("main", "easy"):
        r = _fake(ch, tier, f"fake-{tier}")
        res = r.need("results")
        _check_bundle(res, h.need(f"suite_{tier}"), tier)
        m = V.measures(res)
        assert m["eval.test_knobs"] == {"PMODEL_EVAL_ENGINE": "fake"}, m.get("eval.test_knobs")
        assert registry.promotion_problems(ch.out, artifact_dir=res, alias="approved"), (
            "시험 손잡이 산출물인데 승격 거부 없음"
        )
        with pytest.raises(Exception) as ei:  # noqa: PT011 — 해석기 오류 꼴은 spine 몫, 코드만 봄
            resolver.resolve(ch.out, V.art(res)["ref"], consumer_is_sample=False, accept_risk=None)
        codes = [p.code for p in getattr(ei.value, "problems", [])]
        print("S6 해석 거부:", codes)
        assert "input_is_test_artifact" in codes, codes


@pytest.mark.slow
def test_ev_rights_propagate(ch, tmp_path) -> None:
    """eval 권리 전파(구현 C 지적): results.rights = suite·model 의 최솟값(둘 다 carries — 문항 문자열이 결과에 듦).
    음성 대조: suite 의 distribute 를 deny 로 바꾼 사본으로 돌리면 결과도 deny."""
    from pmodel_core import rights

    ch = ch.fork(tmp_path / "neg")
    s = ch.holdout().need("suite_main")
    res = _fake(ch, "main", "fake-rights").need("results")
    assert V.manifest(res)["rights"] == rights.meet(
        [V.manifest(s)["rights"], V.manifest(ch.checkpoint())["rights"]]
    )
    s2 = V.recommit(
        s,
        lambda p: None,
        name="suite-main-nodist",
        fields={"rights": {**V.manifest(s)["rights"], "distribute": "deny"}},
        out=ch.out,
    )
    res2 = _fake(ch, "main", "fake-rights-nodist", suite=V.art(s2)).need("results")
    print("음성 대조(suite distribute deny):", V.manifest(res2)["rights"]["distribute"])
    assert V.manifest(res2)["rights"]["distribute"] == "deny"


# ── 가짜 엔진으로 옮긴 몫(zstandard·GPU 없이 — workspace 인터프리터, 별도 출력 루트) ────────────────────────────


@pytest.mark.slow
def test_ev_01_fake_results_bundle_rescore(ch, tmp_path) -> None:
    """EV-01(가짜 엔진판): results 줄 수 = Σ main 보기 수 + easy 문항 수(길이 초과 뺀 뒤), bundle 점수 = results 에서 다시 센 값,
    장부 단위 「문항」. 음성 대조: bundle accuracy 를 바꾼 산출물 → eval.rescore 실패."""
    ch = ch.fork(tmp_path / "neg")
    h = ch.holdout()
    res = {}
    for tier in ("main", "easy"):
        res[tier] = _fake(ch, tier, f"fake01-{tier}").need("results")
        _check_bundle(res[tier], h.need(f"suite_{tier}"), tier)
        assert V.measures(res[tier])["eval.ledger"]["unit"] == "문항"
        assert V.run_postcheck("eval", res[tier], out=ch.out, python=V.PY_WS).rc == 0

    def bump(p: Path) -> None:
        b = V.read_json(p / "bundle.json")
        t = next(iter(b["scores"]))
        b["scores"][t]["accuracy"] = 1.0 - b["scores"][t]["accuracy"] + 0.123
        (p / "bundle.json").write_text(json.dumps(b, sort_keys=True), encoding="utf-8")

    bad = V.recommit(res["main"], bump, name="fake01-bumped", out=ch.out)
    r = V.run_postcheck("eval", bad, out=ch.out, python=V.PY_WS)
    print("음성 대조(가짜 엔진 bundle accuracy 바꿈):", r.rc, r.says("eval.rescore"))
    assert r.rc != 0 and r.says("eval.rescore"), r.brief()


@pytest.mark.slow
def test_ev_03_fake_sealed(ch, tmp_path) -> None:
    """EV-03(가짜 엔진판): final_aux suite → 토큰 없이·지어낸 토큰으로 sealed_access_denied(끝 2, manifest 없음).
    음성 대조: PMODEL_EVAL_BREAK=skip_access → 결과가 생겨 시험이 잡음."""
    ch = ch.fork(tmp_path / "neg")
    s = _sealed_copy(ch)
    for env, rid in (({}, "notoken"), ({"PMODEL_SEALED_TOKEN": "made-up-token"}, "faketoken")):
        r = V.run_tool(
            "eval",
            "evaluate",
            ch.eval_params("main", native=False, suite=V.art(s)),
            out=ch.out,
            outputs={"results": f"fsealed-{rid}"},
            env={"PMODEL_EVAL_ENGINE": "fake", **env},
            python=V.PY_WS,
            run_id=rid,
        )
        assert r.rc == 2 and "sealed_access_denied" in r.failure_errors(), r.brief()
        assert not V.name_dirs(ch.out, "eval", f"fsealed-{rid}")
    r = V.run_tool(
        "eval",
        "evaluate",
        ch.eval_params("main", native=False, suite=V.art(s)),
        out=ch.out,
        outputs={"results": "fsealed-skip"},
        env={"PMODEL_EVAL_ENGINE": "fake", "PMODEL_EVAL_BREAK": "skip_access"},
        python=V.PY_WS,
        run_id="skip",
    )
    leaked = bool(V.name_dirs(ch.out, "eval", "fsealed-skip"))
    print("음성 대조(봉인 확인 건너뜀·가짜 엔진): 결과 생김 =", leaked, r.rc)
    assert leaked


@pytest.mark.slow
def test_ev_05_fake_reproducible(ch, tmp_path) -> None:
    """EV-05(가짜 엔진판): 다른 출력 루트에서 두 번 → content_id 같음. 음성 대조: PMODEL_EVAL_BREAK=nondeterministic → 다름."""
    a = _fake(ch.fork(tmp_path / "a"), "main", "fake05").need("results")
    c2 = V.Chain(mu.build(tmp_path / "twin"))
    b = _fake(c2, "main", "fake05").need("results")
    assert V.manifest(a)["content_id"] == V.manifest(b)["content_id"]
    c3 = ch.fork(tmp_path / "broken")
    r = V.run_tool(
        "eval",
        "evaluate",
        c3.eval_params("main", native=False),
        out=c3.out,
        outputs={"results": "fake05"},
        env={"PMODEL_EVAL_ENGINE": "fake", "PMODEL_EVAL_BREAK": "nondeterministic"},
        python=V.PY_WS,
        run_id="broken",
    )
    diff = V.manifest(r.need("results"))["content_id"] != V.manifest(a)["content_id"]
    print("음성 대조(가짜 엔진 결정 조건 끔): content_id 다름 =", diff)
    assert diff
