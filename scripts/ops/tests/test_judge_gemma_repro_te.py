# SPDX-License-Identifier: Apache-2.0
"""점수와 평가 조건만 있는 승인 산출로 Gemma 판정 명령을 시험한다."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "judge_gemma_repro.py"
BASE = "gemma-4-12b-it"


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def artifact(root, tool, name, alias, **files):
    digest = hashlib.sha256(name.encode()).hexdigest()
    cid = "merkle:sha256:" + digest
    group = root / tool / name
    write(
        group / "_aliases.json",
        {"aliases": [{"alias": alias, "content_id": cid, "revoked": False}]},
    )
    directory = group / digest[:12]
    manifest = {"content_id": cid, "name": name, **files.pop("manifest", {})}
    for key, value in {"manifest": manifest, **files}.items():
        write(directory / f"{key}.json", value)
    return cid


def score(root, name, model, suite, candidate, case):
    det = dict(
        engine="vllm", batch=1, tensor_parallel=1, prefix_caching=False, batch_invariant=True
    )
    if not candidate:
        det.update(batch_invariant_policy="best_effort", batch_invariant_reason="시험 사유")
    elif suite == "pool":
        if case == "batch_invariant":
            del det["batch_invariant"]
        elif case == "turn_end_stop":
            det["turn_end_stop"] = {"id": 17}
        else:
            det["turn_end_stop"] = {"id": None}
    rates = dict(
        extract_fail_rate=0, truncated_rate=0, abstain_rate=0, fallback_rate=0, multi_rate=0, n=100
    )
    accuracy = 0.75 if candidate else 0.5
    measures = {
        "eval.accuracy": accuracy,
        "eval.accuracy_ci_low": accuracy - 0.01,
        "eval.accuracy_ci_high": accuracy + 0.01,
        "eval.n": 100,
        "eval.determinism": det,
        "eval.fewshot": None,
        "eval.ledger": {"in": 100, "out": 100},
        "eval.sample": None,
        "eval.test_knobs": None,
        "eval.generation": {"overall": rates, "by_task": {"t1": rates}},
    }
    bundle = {
        "eval_suite_content_id": suite,
        "dropped_items": [],
        "model_content_id": model,
        "render": {
            "id": "render-7",
            "ans_inst_sha256": "a" * 64,
            "chat_template_sha256": "b" * 64,
            "thinking": {"mode": "off", "method": "template_kwarg", "value": False},
        },
        "extract_ref": "extract-2",
        "harness_version": "eval-3",
        "chance": 0.25,
        "gen_config": {"max_tokens": 16, "temperature": 0, "seed": 0},
        "seeds": [0],
    }
    evaluation = artifact(
        root,
        "eval",
        name,
        "approved",
        measures=measures,
        bundle=bundle,
        manifest={
            "producer": {"engine_versions": {"vllm": "1"}},
            "tokenizer_line": "sha256:" + "b" * 64,
        },
    )

    if candidate:
        model_path = "<output>/sft/sft-b0/" + model.rsplit(":", 1)[1][:12]
        directory = root / "eval" / name / evaluation.rsplit(":", 1)[1][:12]
        write(
            directory / "resolved_config.yaml",
            {"command": "evaluate", "params": {"model_native": {"path": model_path}}},
        )


@pytest.mark.parametrize(
    ("case", "expected"),
    [
        ("normalized", 0),
        ("batch_invariant", 3),
        ("turn_end_stop", 3),
        ("final-pool-extra", 3),
    ],
)
def test_judge_numeric_artifacts(tmp_path, case, expected):
    root = tmp_path / "output"
    ckpt = {"bos": {"prefix_ids": [2]}, "declaration": {"arch": "gemma4_unified"}}
    baseline = artifact(root, "ckpt", "model-ckpt." + BASE, "gate_passed", checkpoint=ckpt)
    candidate = artifact(root, "sft", "sft-b0", "approved", checkpoint=ckpt)
    stages = {"sft_short_gemma_lora": {"runs": [{"id": "b0", "outputs": {"final": "sft-b0"}}]}}
    for suite in ("pool", "tune", "kmmlu_redux", "kmmlu_pro", "haerae", "mmlu_pro"):
        suffix = suite if suite in ("pool", "tune") else "watch_" + suite
        base_stage = "a0m_gen_" + ("tune_pool" if suite == "pool" else suffix)
        name = "base-" + suite
        stages[base_stage] = {
            "runs": [
                {
                    "id": "m",
                    "each_model": {"list": "x", "use": "baseline"},
                    "consumes": {"model": "art://ckpt/model-ckpt@gate_passed"},
                    "outputs": {"results": name},
                }
            ]
        }
        score(root, name + "." + BASE, baseline, suite, False, case)
        pool = suite == "pool"
        name = "final-pool-b0" if pool else "candidate-" + suite
        stage = "ev_final_pool_gemma" if pool else "ev_gemma_sft"
        stages.setdefault(stage, {"runs": []})["runs"].append(
            {
                "id": "b0" if pool else "b0_" + suffix,
                "outputs": {"results": name},
                "consumes": {"model_native": "art://sft/sft-b0@approved"},
            }
        )
        score(root, name, candidate, suite, True, case)
    if case == "final-pool-extra":
        score(root, case, candidate, "pool", True, case)
    recipe, config, report = (tmp_path / n for n in ("recipe.yaml", "config.yaml", "report.json"))
    write(recipe, {"stages": stages})
    write(
        config,
        {
            "experiments": {
                "gemma_repro": {"success": {"exam_rel_gain_min": 0.1, "general_rel_drop_max": 0.1}}
            }
        },
    )
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            SCRIPT,
            "--output-root",
            root,
            "--arms",
            "b0",
            "--recipe",
            recipe,
            "--config",
            config,
            "--json",
            report,
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert result.returncode == expected, result.stderr + result.stdout
    body = report.read_text()
    parsed = json.loads(body)
    if expected:
        marker = "턴 끝" if case == "turn_end_stop" else case
        assert any(marker in reason for reason in parsed["problems"])
    else:
        assert parsed["exit_code"] == 0
        baseline_policy = parsed["baseline"]["evals"]["pool"]["engine_policy"]
        candidate_policy = parsed["arms"]["b0"]["evals"]["pool"]["engine_policy"]
        assert baseline_policy == {
            "batch_invariant_policy": "best_effort",
            "batch_invariant_reason": "시험 사유",
        }
        assert candidate_policy == {
            "batch_invariant_policy": "required",
            "batch_invariant_reason": None,
        }
