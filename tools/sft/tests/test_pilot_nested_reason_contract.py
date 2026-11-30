"""§42.17 파일럿 짝의 하위 칸 진단과 D2-0837 결측값 정규화."""

import json
from pathlib import Path

import pytest


def assess(tmp_path, monkeypatch, left, right):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "src"))
    from pmodel_sft import checks
    from pmodel_sft.params import SftParams

    def ref(n):
        return {"ref": n, "path": "<output>/" + n, "content_id": "merkle:sha256:" + n * 64}

    params = SftParams.model_validate(
        {
            "records": ref("a"),
            "init": ref("b"),
            "chat_source": ref("c"),
            "pilot_model": ref("d"),
            "pilot_results": [ref("e")],
            "reference_results": [ref("f")],
            "pilot_gate": {"exam_gap_pp": 5, "acknowledged_pilot": None},
            "lr": 2e-5,
            "epochs": 2,
            "records_per_step": 4,
            "seq_len": 128,
            "seed": 0,
            "gpu_memory_gb": 80,
            "schedule": {"warmup_share": 0.03, "decay": "linear", "floor_share": 0},
        }
    )

    def put(folder, name, obj):
        folder.mkdir(exist_ok=True)
        (folder / name).write_text(json.dumps(obj))

    pilot = tmp_path / "pilot"
    bos = {"prefix_ids": [2]}
    put(
        pilot,
        "checkpoint.json",
        {
            "init": {"mode": "continued", "from_content_id": params.init.content_id},
            "bos": bos,
            "training": {
                "kind": "sft",
                "records": params.records.content_id,
                "init": params.init.content_id,
                "chat_source": params.chat_source.content_id,
                "pilot_digest": checks.pilot_digest(params),
            },
        },
    )
    plan = checks.Plan(
        params=params,
        root=tmp_path,
        src_meta={"bos": bos},
        src_dir=tmp_path / "src",
        src_m=ref("c"),
        init_m=ref("b"),
        records_m=ref("a"),
        control_dirs={"pilot_model": pilot},
    )
    put(plan.src_dir, "checkpoint.json", plan.src_meta)
    put(pilot, "resolved_config.json", {"params": params.model_dump(mode="json")})
    pilot_manifest = {**ref("d"), "parents": [{"role": "init", **ref("b")}]}
    put(pilot, "manifest.json", pilot_manifest)
    plan.control_lists["pilot_model"] = [(pilot, pilot_manifest)]
    for role, model, entry, det in (
        ("pilot_results", "d", "e", left),
        ("reference_results", "c", "f", right),
    ):
        folder = tmp_path / role
        manifest = {
            **ref(entry),
            "tokenizer_line": "synthetic",
            "producer": {"engine_versions": {}},
        }
        put(folder, "manifest.json", manifest)
        put(
            folder,
            "bundle.json",
            {
                "model_content_id": ref(model)["content_id"],
                "eval_suite_content_id": "synthetic",
                "render": {"id": "render-7", "thinking": {"mode": "off"}},
                "extract_ref": "synthetic",
                "gen_config": {"temperature": 0, "max_tokens": 8, "seed": 0},
                "scores": {"syn": {"n": 1, "accuracy": 1}},
                "dropped_items": [],
            },
        )
        put(folder, "measures.json", {"eval.determinism": det})
        put(folder, "results.jsonl", {"item_id": "syn", "reward": 1, "task": "syn"})
        plan.control_lists[role] = [(folder, manifest)]
    checks._pilot_s4(plan, params)
    return plan.failures


@pytest.mark.parametrize(
    ("left", "right", "field"),
    [
        (
            {"batch_invariant": True},
            {"batch_invariant": True, "batch_invariant_policy": "best_effort"},
            None,
        ),
        ({}, {}, "batch_invariant"),
        (
            {"batch_invariant": True},
            {"batch_invariant": True, "turn_end_stop": {"id": 106}},
            "turn_end_stop.id",
        ),
        ({"batch_invariant": True}, {"batch_invariant": False}, "batch_invariant"),
    ],
)
def test_pilot_pair(tmp_path, monkeypatch, left, right, field):
    failures = assess(tmp_path, monkeypatch, left, right)
    if field is None:
        assert not failures, failures
    else:
        assert any(
            f.error == "pilot_mismatch"
            and f.item == "edges.reference_is_pair"
            and field in f.message
            for f in failures
        ), (field, failures)
