# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: F811 — pytest가 가져온 고정물을 같은 이름의 인자로 주입한다.
"""지시학습 판 7 독립 계약 시험 (§42.12). 문항 대신 합성 대화만 쓴다."""

import hashlib
import json
import math
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import sft_fx as FX
import test_sft_v7 as V
from pmodel_sft import checks, cli
from pmodel_sft._vendor.pmodel_train.lora import safetensors_shapes
from test_sft_s1 import _inputs, baseline, render_result, world  # noqa: F401 — 판 6 골든 생성에 쓴 동일한 고정물
from test_sft_v7 import gemma  # noqa: F401 — 토크나이저 측정은 한 번만 수행


@pytest.fixture(scope="module")
def tiny(tmp_path_factory):
    if not FX.TRAIN_PY.is_file():
        pytest.skip("학습 시험 환경 없음")
    root = tmp_path_factory.mktemp("gemma_g")
    result = subprocess.run(
        [
            str(FX.TRAIN_PY),
            "-I",
            str(Path(__file__).with_name("gemma_g_model.py")),
            str(root / "model"),
        ],
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 0, result.stderr
    return root, json.loads(result.stdout.splitlines()[-1])


def checkpoint(out, source, model, name, old_bos=False):
    meta = json.loads((source / "checkpoint.json").read_text())
    meta.update(
        params=sum(math.prod(dims) for dims in safetensors_shapes(model).values()), dtype="bf16"
    )
    if old_bos:
        meta["bos"] = {**meta["bos"], "prefix_ids": []}

    def write(path):
        shutil.copytree(model, path / "model")
        (path / "model/generation_config.json").unlink(missing_ok=True)
        shutil.copytree(source / "tokenizer", path / "tokenizer")
        shutil.copyfile(source / "tokenizer-audit.json", path / "tokenizer-audit.json")
        (path / "checkpoint.json").write_text(json.dumps(meta))

    return FX.commit(
        out,
        tool="ckpt",
        name=name,
        type_="checkpoint_hf",
        params={"fx": name},
        tokenizer_line=meta["tokenizer_line"],
        write=write,
    )


def synthetic_dialogues():
    rows = FX.default_records(8)
    for i, rec in enumerate(rows):
        rec["messages"] = [
            {"role": "system", "content": "간단히 답하세요."},
            *[
                msg
                for j in range(3)
                for msg in (
                    {"role": "user", "content": f"질문 {i}의 {j}번"},
                    {"role": "assistant", "content": f"대답 {i}의 {j}번"},
                )
            ],
        ]
        if i % 4 != 3:
            rec["meta"]["source"] = ("가", "나", "다")[i % 4]
    return rows


@pytest.fixture(scope="module")
def scene(tiny):
    pair = V._gemma_dirs()
    if pair is None:
        pytest.skip("Gemma 토크나이저 묶음 없음")
    root, _ = tiny
    it, base = pair
    out = root / "out"
    rows = synthetic_dialogues()
    inputs = (
        FX.make_records(out, rows),
        checkpoint(out, base, root / "model", "base"),
        checkpoint(out, it, root / "model", "src"),
    )
    return root, out, inputs


def run(scene, tag, *, knob="", pre=False, inputs=None, cmd="train"):
    root, out, normal = scene
    names = {"final": tag, "trace": tag + "-trace", "report": tag + "-report"}
    bundle = FX.bundle(
        out,
        *(inputs or normal),
        names=names,
        epochs=1,
        **({"gpu_peak_tflops": 100} if cmd == "preflight" else {}),
        **V.LORA_OVER,
    )
    result = FX.run_cli(
        out,
        root / tag,
        bundle,
        cmd=cmd,
        extra=["--precheck-only"] if pre else [],
        env={
            "PMODEL_SFT_BREAK": knob,
            "PMODEL_SFT_TEST_SAVE_TAP": str(root / "tap.json"),
            **({"PMODEL_SFT_TEST_DOUBLE_BOS": "1"} if knob == "merge_break:bos_twice" else {}),
        },
    )
    status_file = root / tag / ("precheck.json" if pre else "status.json")
    assert status_file.is_file(), result.stderr[-2000:]
    return result, json.loads(status_file.read_text())


@pytest.fixture(scope="module")
def final(scene):
    result, status = run(scene, "positive")
    assert result.returncode == 0, (status, result.stderr[-1000:])
    return next((scene[1] / "sft/positive").glob("[0-9a-f]*"))


@V.needs_gemma
@pytest.mark.slow
def test_g01_render(gemma):
    assert {k: row["loss_text"] for k, row in gemma["forms"].items()} == {
        "single": "답 하나<turn|>",
        "system": "답\n둘째 줄<turn|>",
        "multi3": "a1<turn|>a2<turn|>a3<turn|>",
    }
    V.test_gemma_render_prime_three_forms(gemma)
    V.test_gemma_negative_controls(gemma)


@V.needs_gemma
@pytest.mark.slow
def test_g02_bos(gemma, scene):
    V.test_bos_rule_and_once()
    assert gemma["always_bos"][0] == "template.bos_once"
    root, out, (recs, init, _) = scene
    src = checkpoint(out, V._gemma_dirs()[0], root / "model", "old", old_bos=True)
    r, st = run(scene, "old-bos", pre=True, inputs=(recs, init, src))
    assert r.returncode == 2 and "edges.bos_same" in {f["item"] for f in st["failures"]}


@V.needs_gemma
@pytest.mark.slow
def test_g03_tokenizers(gemma, final, scene):
    V.test_gemma_tokenizer_rule_widening(gemma)
    assert gemma["matched_records"] == 100
    measure = json.loads((final / "measures.json").read_text())["sft.tokenizer_rule"]
    assert measure == {
        "merges_equal": False,
        "only_init": 1,
        "only_source": 0,
        "records_checked": 8,
        "records_differ": 0,
    }
    _, out, (_, init, src) = scene
    rows = FX.default_records(8)
    rows[0]["messages"][-1]["content"] = "partialowner 입니다"
    records = FX.make_records(out, rows, name="id-diff")
    r, st = run(scene, "id-diff", inputs=(records, init, src), pre=True)
    assert r.returncode == 2
    failures = [f for f in st["failures"] if f["error"] == "chat_source_mismatch"]
    assert len(failures) == 1 and rows[0]["id"] in failures[0]["message"]
    assert "partialowner" not in failures[0]["message"]


@pytest.fixture(scope="module")
def report(scene):
    r, st = run(scene, "preflight", cmd="preflight")
    assert r.returncode == 0, st
    return next((scene[1] / "sft/preflight-report").glob("[0-9a-f]*"))


@pytest.mark.slow
def test_g04_window(tiny, report):
    d = tiny[1]
    assert d["clean"]["rel"] <= 1e-6
    assert d["leaked"]["rel"] > 1e-6 and d["cache"]["rel"] > 1e-6
    assert d["single"]["ok"] is None
    detail = json.loads((report / "measures.json").read_text())["sft.preflight"]["detail"]
    window = detail["④"]["window"]
    assert window["layer_types"] == {"full_attention": 2, "sliding_attention": 4}
    assert window["sliding_window"] == 4 and window["boundaries"] >= 1
    window["boundaries"] = 0
    assert V.PF.judge(detail)[0]["④"] == "fail"


def test_g05_fused(tiny):
    d = tiny[1]
    assert d["loss"] == pytest.approx(d["reference"], rel=1e-5)
    assert d["uncapped"] != pytest.approx(d["reference"], rel=1e-5)


@pytest.mark.slow
def test_g06_lora(final, report):
    detail = json.loads((report / "measures.json").read_text())["sft.preflight"]["detail"]
    assert detail["⑧"]["rel_diff"] <= detail["⑧"]["tolerance"]
    detail["⑧"]["rel_diff"] = 1.0
    assert V.PF.judge(detail)[0]["⑧"] == "pass"
    detail["⑧"]["loss_merged"] = 2 * detail["⑧"]["loss_adapter"]
    assert V.PF.judge(detail)[0]["⑧"] == "fail"
    keys = safetensors_shapes(final / "adapter")
    for i in range(6):
        names = [k for k in keys if f"layers.{i}." in k]
        for leaf in ("q_proj", "k_proj", "o_proj", "up_proj", "down_proj", "gate_proj"):
            assert any(f".{leaf}." in k for k in names)
        assert any(".v_proj." in k for k in names) == (i % 3 != 2)


@V.needs_gemma
@pytest.mark.slow
def test_g07_eval_render(gemma):
    for form in gemma["forms"].values():
        assert form["eval_prefix"] and not form["raw_prefix"]


@pytest.mark.slow
def test_g08_eos(final, scene, tmp_path):
    # 이미 있는 설정은 공백과 키 순서까지 보존한다.
    src, dest = tmp_path / "source", tmp_path / "export"
    for d in (src, dest):
        (d / "model").mkdir(parents=True)
    (src / "tokenizer").mkdir()
    (src / "tokenizer-audit.json").write_text("{}")
    raw = b'{ "pad_token_id": 0, "eos_token_id": [1, 106] }\n'
    (src / "model/generation_config.json").write_bytes(raw)
    copied = cli._copy_template_source(src, dest)
    assert copied["generation_config"] == "copied"
    assert (dest / "model/generation_config.json").read_bytes() == raw
    assert json.loads((final / "model/generation_config.json").read_text())["eos_token_id"] == [
        1,
        106,
    ]
    result, st = run(scene, "missing-eos", knob="drop_eos")
    assert result.returncode == 1 and "sft.turn_end_eos" in st["message"]


@pytest.mark.slow
def test_g09_kernel(tmp_path, scene, report):
    V.test_kernel_determinism_param()
    V.test_equipment_kernel_field(tmp_path)
    base = V._params(num_gpus=2)
    docs = [
        checks.resolved_body(V.SftParams.model_validate({**base, **kw}), "final")
        for kw in ({}, {"kernel_determinism": "bitwise"}, {"kernel_determinism": "tolerance"})
    ]
    assert docs[0] == docs[1] and docs[2]["params"]["kernel_determinism"] == "tolerance"

    root, out, inputs = scene
    doc = json.loads((report / "report.json").read_text())
    doc["equipment"]["num_gpus"] = 2
    ref = FX.commit(
        out,
        tool="sft",
        name="two-rank-pf",
        type_="sft_preflight",
        params={"fx": "점검"},
        write=lambda path: (path / "report.json").write_text(json.dumps(doc)),
    )
    for policy in ("bitwise", "tolerance"):
        d = root / f"kernel-{policy}"
        bundle = FX.bundle(
            out,
            *inputs,
            preflight=FX.ref(out, ref),
            num_gpus=2,
            kernel_determinism=policy,
            **V.LORA_OVER,
        )
        result = FX.run_cli(
            out,
            d,
            bundle,
            cmd="train",
            extra=["--precheck-only"],
            env={"PMODEL_SFT_TEST_GPUS": "2"},
        )
        if policy == "bitwise":
            assert result.returncode == 0, result.stderr
        else:
            gate = json.loads((d / "precheck.json").read_text())
            assert result.returncode == 2 and len(gate["failures"]) == 1, gate
            failure = gate["failures"][0]
            assert (
                failure["error"] == "preflight_mismatch"
                and "kernel_determinism" in failure["message"]
            )


@V.needs_assets
@pytest.mark.slow
def test_g10_qwen(baseline, render_result):
    # 판 7 구현 전 42bd9e6의 동일한 합성 고정물에서 CPU로 생성한 지문.
    expected = {
        "single": "dbd1ab981d23ca38b9c1c213bf2eb470ad5e64ff55e490d0eb9b109dd70ad388",
        "system": "b1d4b7e443840762b614576e286094dfee69e23b816b8b5f316573e4fb4635a9",
        "multi3": "c3b174fa80cc8ee83d9671defbe3e0464e7ac919b4dd365e04c69a9741c3eec3",
        "multi2_lead_nl_mid": "4a32c97124ee4146c6c42d2388c8cdda11dc5fff45a5ef765b34dff303dc55d1",
    }
    assert {k: render_result["cases"][k]["render_mask_ids_sha256"] for k in expected} == expected
    assert (
        hashlib.sha256((baseline["fin"] / "model/model.safetensors").read_bytes()).hexdigest()
        == "4bc9a82cbc1422f0672eb081b6d20e7cc5d59157393fabee0e51543b7f5da60f"
    )
    assert (
        hashlib.sha256((baseline["tr"] / "trace.jsonl").read_bytes()).hexdigest()
        == "7fe674a79d14427554e3ff7fb30d7e763c1f5b6445cb87d44f58c12d47267ec2"
    )
    table = V.C.marks_table()["entries"][FX.QWEN3_TEMPLATE_SHA]
    assert table["gen_head_extra"] == ""
    marked = (V.C.RULES_DIR / table["marked_file"]).read_bytes()
    golden = "822f3d46ed9ae8e37e2f1ae588702aeccf8210f79a5732b0c5e9b3fa907e9267"
    assert hashlib.sha256(marked).hexdigest() == golden
    assert render_result["broken"]["end_moved"]["multi3"] == [
        "template.mask_agrees",
        "mask_mismatch",
    ]


def measured_tap(root, src):
    records = root / "tap-records.json"
    records.write_text(json.dumps(synthetic_dialogues()))
    result = subprocess.run(
        [
            str(FX.TRAIN_PY),
            "-I",
            str(Path(__file__).with_name("gemma_g_tap.py")),
            str(root / "tap.json"),
            str(src),
            str(records),
        ],
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.fixture(scope="module")
def gemma_tap(scene, report):
    root, _, (_, _, src) = scene
    return measured_tap(root, src)


@V.needs_gemma
@pytest.mark.slow
def test_g11_gemma_labels(gemma_tap, gemma, report):
    tap = json.loads((report / "measures.json").read_text())["sft.preflight"]["detail"]["⑩"]
    assert tap["sequences"] and tap["problems"] == [] and tap["label_share"] == tap["plan_share"]
    assert set(gemma_tap) == {r["id"] for r in synthetic_dialogues()}
    V.test_gemma_label_tap_compare(gemma)


@V.needs_assets
@pytest.mark.slow
def test_g11_qwen_labels(world):
    root = world["base"] / "label-tap"
    out = root / "out"
    inputs = _inputs(world, out, rows=synthetic_dialogues())
    r, st = run((root, out, inputs), "qwen-preflight", cmd="preflight")
    assert r.returncode == 0, st
    assert len(measured_tap(root, inputs[-1])) == 8


@pytest.mark.slow
def test_g11_padding_labels(tiny, tmp_path):
    root, _ = tiny
    work = tmp_path / "ranks"
    result = subprocess.run(
        [
            str(FX.TRAIN_PY),
            "-I",
            str(Path(__file__).with_name("gemma_g_pad.py")),
            str(root / "small"),
            str(work),
        ],
        text=True,
        capture_output=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    counts = [json.loads((work / f"labels-{i}.json").read_text()) for i in range(2)]
    # 첫 순위는 두 번 다 실제 기록. 둘째는 기록 둘을 묶어 첫 호출에서 다 쓰고 두 번째 호출은 채움.
    assert counts == [[8, 8], [10, 0]]
    trace = json.loads((work / "result.json").read_text())["trace"]
    assert trace[0]["loss_tokens"] == sum(map(sum, counts)) == 26
    broken = json.loads((work / "broken/labels-1.json").read_text())
    assert broken == [10, 1]


def test_g12_training_loss(tiny):
    d = tiny[1]
    for field in ("train_loss", "train_uncapped"):
        agrees = abs(d[field] / d["reference"] - 1) <= 1e-5
        assert agrees == (field == "train_loss")
    for case in ("cache", "leaked"):
        assert abs(d[case]["packed"] / d["reference"] - 1) > 1e-5


@pytest.mark.parametrize(
    "knob", ["merge_break:no_template", "merge_break:bos_twice", "lora_break:no_scale"]
)
@pytest.mark.slow
def test_g13_roundtrip(scene, final, knob):
    measure = json.loads((final / "measures.json").read_text())["sft.merge_roundtrip"]
    assert all(measure[k] for k in ("template_sha_ok", "prompt_ids_ok", "eos_ok", "bos_ok"))
    assert measure["other_stop"]["post"] <= measure["other_stop"]["pre"]
    assert measure["length_cap"]["post"] <= measure["length_cap"]["pre"] + 4
    assert measure["empty"]["post"] <= measure["empty"]["pre"]
    assert measure["loss_rel"] <= 2e-3 and measure["first_token_agree"] >= 0.9
    tag = knob.replace(":", "-").replace("_", "-")
    r, st = run(scene, tag, knob=knob)
    assert r.returncode == 1 and st["error_type"] == "postcheck_failed", st
    expected = {
        "merge_break:no_template": "틀 없음",
        "merge_break:bos_twice": "BOS 접두가 한 번이 아님",
        "lora_break:no_scale": "checkpoint.lora_merged",
    }
    assert expected[knob] in st["message"], st["message"]
    assert "merge-rt-2" in st["message"] and not list(
        (scene[1] / "sft" / tag).glob("*/manifest.json")
    )


def test_g14_pilot_mismatch(tmp_path):
    raw = V._params()
    p = V.SftParams.model_validate(
        {**raw, "chat_source": raw["init"], "pilot_gate": {"exam_gap_pp": 5}}
    )
    pilot_id = "merkle:sha256:" + "b" * 64
    pilot = V._ckpt_bos(tmp_path / "pilot-model", [2])
    src = V._ckpt_bos(tmp_path / "src", [2])
    (pilot / "checkpoint.json").write_text(
        json.dumps(
            {
                "bos": {"prefix_ids": [2]},
                "init": {"from_content_id": p.init.content_id},
                "training": {
                    "records": p.records.content_id,
                    "chat_source": p.chat_source.content_id,
                    "pilot_digest": checks.pilot_digest(p),
                },
            }
        )
    )

    def results(name, model, **overrides):
        d, manifest = V._eval_art(tmp_path / name, name, model=model, **overrides)
        (d / "results.jsonl").write_text('{"item_id":"synthetic","reward":1}\n')
        return d, manifest

    reference = results("reference", p.chat_source.content_id)

    def gate(candidate):
        plan = checks.Plan(
            params=p,
            src_dir=src,
            control_dirs={"pilot_model": pilot},
            control_lists={
                "pilot_model": [(pilot, {"content_id": pilot_id})],
                "pilot_results": [candidate],
                "reference_results": [reference],
            },
        )
        checks._pilot_s4(plan, p)
        return plan.failures

    assert gate(results("same", pilot_id)) == []
    missing = []
    aliases = {
        "bundle.dropped_items": "dropped",
        "bundle.render.id": "render",
        "bundle.render.thinking.mode": "thinking",
    }
    for i, (name, (path, value)) in enumerate(V.EVCOND_OVERRIDES.items()):
        failures = gate(results(f"changed-{i}", pilot_id, **{path: value}))
        assert len(failures) == 1 and failures[0].error == "pilot_mismatch", (name, failures)
        key = aliases.get(name, path.split("__")[-1])
        if key not in failures[0].message:
            missing.append((name, failures[0].message))
    assert missing == [], f"어긋난 세부 칸 이름 누락: {missing}"


def test_g14_eval_conditions(tmp_path):
    V.test_evcond_every_required_field(tmp_path)
    judge = Path(__file__).resolve().parents[3] / "scripts/ops/judge_gemma_repro.py"
    assert judge.is_file(), "§42.11 판정 스크립트가 없어 조건 불일치의 끝 코드 3을 검증할 수 없음"
    fake = runpy.run_path(str(judge))
    scores = {"b0": fake["_accs"](0.7, 0.7)}
    out, recipe, config = fake["_fake_tree"](tmp_path, scores)
    names = fake["recipe_names"](
        fake["_fake_recipe"](tuple(scores)), list(scores), fake["BASE_ARM"]
    )
    name = names["arms"]["b0"]["evals"][fake["POOL"]]
    artifact, _ = fake["find_alias"](out, "eval", name, "approved")

    def judge_code():
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                str(judge),
                "--output-root",
                str(out),
                "--recipe",
                str(recipe),
                "--config",
                str(config),
                "--arms",
                "b0",
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return result.returncode

    assert judge_code() == 0
    for field, (key, value) in V.EVCOND_OVERRIDES.items():
        document, *path = key.split("__")
        target = artifact / (document + ".json")
        saved = target.read_bytes()
        doc = json.loads(saved)
        node = doc
        for part in path[:-1]:
            node = node[part]
        assert node[path[-1]] != value, field
        node[path[-1]] = value
        target.write_text(json.dumps(doc))
        assert judge_code() == 3, field
        target.write_bytes(saved)
    r = subprocess.run(
        [sys.executable, "-I", str(judge), "--selftest"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.slow
def test_g15_sources(report, gemma_tap):
    plan = json.loads((report / "plan.json").read_text())
    sources = plan["by_source"]
    assert set(sources) == {"가", "나", "다", "none"}
    for source, stats in sources.items():
        group = [
            gemma_tap[row["id"]]
            for row in synthetic_dialogues()
            if row["meta"].get("source", "none") == source
        ]
        assert stats["records"] == len(group) == 2
        for field in ("tokens", "prompt_tokens", "response_tokens"):
            low, high = sorted(row[field] for row in group)
            expected = {"p50": low, "p90": high, "max": high}
            if field == "response_tokens":
                expected["sum"] = low + high
            assert stats[field] == expected
        assert stats["dropped_long"] == 0
        assert stats["response_share"] == round(
            sum(row["response_tokens"] for row in group) / sum(row["tokens"] for row in group), 6
        )
    loss = sum(v["response_tokens"]["sum"] for v in sources.values())
    assert loss == plan["tokens"]["loss"]
    assert plan["step_denominator"] == {
        "steps": 2,
        "records_per_step": 4,
        "epochs": 1,
        "loss_tokens_total": loss,
        "loss_tokens_per_step_mean": loss / 2,
    }
    V.test_by_source_sums_and_none_row()
    detail = V._detail_ok()
    for key in ("records_sum", "response_sum"):
        balance = detail["①"]["by_source_balance"]
        original = balance.pop(key)
        assert V.PF.judge(detail)[0]["①"] == "fail"
        balance[key] = original + 1
        assert V.PF.judge(detail)[0]["①"] == "fail"
        balance[key] = original
