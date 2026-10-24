# SPDX-License-Identifier: Apache-2.0
"""eval 단위 시험(구현자 몫의 최소 시험 — 수용 시험 EV 전수·음성 대조는 test-engineer 의 *_te 시험).

빠른 묶음(workspace 환경): 가짜 엔진(로그 확률 표)으로 순환·엄격 순환·BPB 식, 재채점 음성 대조, 평가 묶음 경계 검사,
시작 전 검사 갈래(one_model·권리·엔진 없음). gpu 묶음: train-hf 하위 프로세스 전 경로 — zstandard 가 없으면 건너뜀.
"""

from __future__ import annotations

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
    suite = FX.make_suite(out, tier="gate_once")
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
            gate = FX.make_suite(out, tier="gate_once", name="suite-gate")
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
