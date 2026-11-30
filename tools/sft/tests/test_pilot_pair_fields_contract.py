"""sft §42.17·D2-0837의 비교 조건을 합성 평가 쌍으로 검증한다."""

import json
import re

import pytest
import sft_fx
from pmodel_sft import checks
from pmodel_sft.params import ArtRef, PilotGate, SftParams


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    path.write_text(json.dumps(data))


@pytest.fixture
def pair(tmp_path):
    pilot = ArtRef.model_construct(content_id="a" * 64, path="pilot", ref="pilot")
    source = pilot.model_copy(update={"content_id": "b" * 64})
    params = SftParams.model_construct(
        records=pilot,
        init=pilot,
        chat_source=source,
        pilot_model=pilot,
        pilot_gate=PilotGate(exam_gap_pp=5),
    )
    bos = {"prefix_ids": [2]}
    plan = checks.Plan(root=tmp_path, src_meta={"bos": bos})
    model = tmp_path / "pilot"
    model.mkdir()
    plan.src_dir = tmp_path / "source"
    plan.src_dir.mkdir()
    write(plan.src_dir / "checkpoint.json", {"bos": bos})
    plan.init_dir = model
    plan.init_m = plan.records_m = {"content_id": pilot.content_id}
    plan.src_m = {"content_id": source.content_id}
    plan.control_dirs["pilot_model"] = model
    plan.control_lists["pilot_model"] = [(model, plan.init_m)]
    write(
        model / "checkpoint.json",
        {
            "bos": bos,
            "init": {"mode": "continued", "from_content_id": pilot.content_id},
            "training": {
                "records": pilot.content_id,
                "chat_source": source.content_id,
                "pilot_digest": checks.pilot_digest(params),
            },
        },
    )
    for role, ref in (("pilot_results", pilot), ("reference_results", source)):
        target = sft_fx.make_results(
            tmp_path,
            name=role.replace("_", "-"),
            model_cid=ref.content_id,
            suite="synthetic",
            rewards={"x": 1.0},
        )
        bundle = read(target / "bundle.json")
        bundle["render"].update(chat_template_sha256="c" * 64, ans_inst_sha256="d" * 64)
        write(target / "bundle.json", bundle)
        write(
            target / "measures.json",
            {
                "eval.ledger": {"in": 1, "out": 1},
                "eval.n": 1,
                "eval.fewshot": 0,
                "eval.determinism": {
                    "engine": "vllm",
                    "batch": 1,
                    "tensor_parallel": 1,
                    "prefix_caching": False,
                    "batch_invariant": True,
                },
            },
        )
        manifest = read(target / "manifest.json")
        manifest["producer"]["engine_versions"] = {"vllm": "1"}
        manifest["tokenizer_line"] = "e" * 64
        write(target / "manifest.json", manifest)
        plan.control_lists[role] = [(target, manifest)]
        params = params.model_copy(
            update={role: [ArtRef.model_construct(**sft_fx.ref(tmp_path, target))]}
        )
    plan.params = params
    return plan, params


def verdict(pair):
    plan, params = pair
    checks._pilot_s4(plan, params)
    return plan.failures


def change(pair, filename, fields, value, *, role="reference_results"):
    target, manifest = pair[0].control_lists[role][0]
    data = manifest if filename == "manifest" else read(target / f"{filename}.json")
    parent = data
    for field in fields[:-1]:
        parent = parent[field]
    if value is None:
        del parent[fields[-1]]
    else:
        parent[fields[-1]] = value
    write(target / f"{filename}.json", data)


@pytest.mark.parametrize(
    ("filename", "fields", "value", "leaf"),
    [
        (
            "bundle",
            ("eval_suite_content_id",),
            "merkle:sha256:" + "f" * 64,
            "eval_suite_content_id",
        ),
        (
            "bundle",
            ("dropped_items",),
            [{"item_id": "synthetic", "reason": "prompt_too_long"}],
            "dropped_items",
        ),
        ("bundle", ("render", "id"), "render-8", "id"),
        ("bundle", ("render", "thinking", "mode"), "on", "mode"),
        ("bundle", ("render", "thinking", "value"), True, "value"),
        ("bundle", ("extract_ref",), "extract-other", "extract_ref"),
        ("bundle", ("chance",), {"syn": 0.5}, "chance"),
        ("bundle", ("render", "ans_inst_sha256"), "0" * 64, "ans_inst_sha256"),
        ("bundle", ("render", "chat_template_sha256"), "0" * 64, "chat_template_sha256"),
        ("bundle", ("render", "thinking", "method"), "synthetic", "method"),
        ("bundle", ("gen_config", "max_tokens"), 12, "max_tokens"),
        ("bundle", ("gen_config", "temperature"), 0.5, "temperature"),
        ("bundle", ("gen_config", "seed"), 99, "seed"),
        ("bundle", ("harness_version",), "synthetic", "harness_version"),
        ("bundle", ("seeds",), [99], "seeds"),
        ("measures", ("eval.ledger", "out"), 0, "out"),
        ("measures", ("eval.ledger", "in"), 0, "in"),
        ("measures", ("eval.fewshot",), 2, "fewshot"),
        ("measures", ("eval.determinism", "engine"), "synthetic", "engine"),
        ("measures", ("eval.determinism", "batch"), 2, "batch"),
        ("measures", ("eval.determinism", "tensor_parallel"), 2, "tensor_parallel"),
        ("measures", ("eval.determinism", "prefix_caching"), True, "prefix_caching"),
        ("measures", ("eval.determinism", "batch_invariant"), False, "batch_invariant"),
        ("measures", ("eval.determinism", "turn_end_stop"), {"id": 106}, "turn_end_stop"),
        ("manifest", ("tokenizer_line",), "0" * 64, "tokenizer_line"),
        ("manifest", ("producer", "engine_versions"), {"vllm": "2"}, "engine_versions"),
    ],
)
def test_changed_field_named(pair, filename, fields, value, leaf):
    change(pair, filename, fields, value)
    findings = verdict(pair)
    assert any(
        f.item == "edges.reference_is_pair"
        and f.error == "pilot_mismatch"
        and re.search(rf"(?<![A-Za-z0-9_]){leaf}(?![A-Za-z0-9_])", f.message)
        for f in findings
    ), (leaf, findings)


def test_report_only_policy(pair):
    change(pair, "measures", ("eval.determinism", "batch_invariant_policy"), "best_effort")
    assert verdict(pair) == []


def test_missing_applied_value_on_both_sides(pair):
    for role in ("pilot_results", "reference_results"):
        change(pair, "measures", ("eval.determinism", "batch_invariant"), None, role=role)
    findings = verdict(pair)
    assert any(f.error == "pilot_mismatch" and "batch_invariant" in f.message for f in findings)


def test_same_pair(pair):
    assert verdict(pair) == []


def test_bos_mismatch(pair):
    checkpoint = pair[0].control_dirs["pilot_model"] / "checkpoint.json"
    metadata = read(checkpoint)
    metadata["bos"]["prefix_ids"] = []
    write(checkpoint, metadata)
    findings = verdict(pair)
    assert any(f.error == "pilot_mismatch" and "prefix_ids" in f.message for f in findings)
