# SPDX-License-Identifier: Apache-2.0
"""sft 구현 회차 T3-S 자기 시험(docs/tools/sft.md §42.28 — 장부 D2-0923) — 구현자의 최소 시험. 계약 시험·골든·넓은 음성 대조는 test-engineer 몫.

A 빠른 묶음(workspace 환경 — torch 없음): 학습 파라미터의 명령별 필수(학습 명령 = 이전과 같은 거부·통과 · export-adapter = 받으면 거부) · 실행 열쇠 칸 ·
  train-adapter 의 full 거부(params.command_fit) · 디스크 어림 · 생성 표 · edges.export_same 거부 다섯 · adapter.files_present·adapter.meta_shape 음성 대조.
C CPU 종단(train-hf 하위 프로세스, GPU 없음 — slow): train 대 train-adapter 의 trace·data_order·adapter/ 바이트 같음 · 어댑터 산출 꼴·단독 재검사 ·
  adapter-rt-1 통과값 · 음성 대조(배율 빠뜨린 내보내기 → (가′) · 틀 지움 → (다)) · full 거부 · export-adapter 바이트 같음·거부 셋·학습 파라미터 거부 ·
  꺼낸 사본을 망가뜨리면 sft.export_bytes · 끊고 재개한 train-adapter = 끊지 않은 것.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import sft_fx as FX  # noqa: E402
from pmodel_sft import checks, export, toolspec  # noqa: E402
from pmodel_sft.ckcheck import adapter_problems  # noqa: E402
from pmodel_sft.params import TRAINING_REQUIRED, SftParams  # noqa: E402
from pydantic import ValidationError  # noqa: E402

needs_assets = pytest.mark.skipif(
    not FX.have_assets(), reason="train-hf 인터프리터 또는 HF 캐시의 Qwen3 토크나이저 없음"
)
LORA = {"r": 4, "alpha": 8.0, "targets": "all_linear", "dropout": 0.0}


# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────


def _ref(c: str) -> dict[str, str]:
    return {
        "ref": f"art://x/{c}@1",
        "content_id": "merkle:sha256:" + c * 64,
        "path": f"<output>/x/{c}/{c * 4}",
    }


BASE = {
    "records": _ref("a"),
    "init": _ref("b"),
    "lr": 2e-5,
    "epochs": 2,
    "records_per_step": 16,
    "schedule": {"warmup_share": 0.03, "decay": "linear", "floor_share": 0.0},
    "seq_len": 8192,
    "seed": 0,
    "gpu_memory_gb": 80,
}


@pytest.mark.parametrize(
    "cmd", [None, "train", "train-part", "train-keep", "preflight", "train-adapter"]
)
def test_training_commands_still_require_eight(cmd):
    ctx = {"command": cmd} if cmd else None
    SftParams.model_validate(BASE, context=ctx)
    SftParams.model_validate(
        {**BASE, "lr": None, "records_per_step": None}, context=ctx
    )  # null 허용 둘(이전과 같음)
    for k in TRAINING_REQUIRED:
        with pytest.raises(ValidationError):
            SftParams.model_validate({x: v for x, v in BASE.items() if x != k}, context=ctx)
    for k in ("records", "epochs", "schedule", "seq_len", "seed", "gpu_memory_gb"):
        with pytest.raises(ValidationError):
            SftParams.model_validate({**BASE, k: None}, context=ctx)


def test_export_rejects_training_params():
    ok = {"lora_final": _ref("c"), "init": _ref("b")}
    p = SftParams.model_validate(ok, context={"command": "export-adapter"})
    assert p.records is None and p.lr is None
    for k in TRAINING_REQUIRED:
        with pytest.raises(ValidationError, match="export-adapter 는 학습 파라미터"):
            SftParams.model_validate({**ok, k: BASE[k]}, context={"command": "export-adapter"})
    # 음성 대조: 같은 입력을 문맥 없이(학습 명령) 검증하면 여덟이 없어 거부
    with pytest.raises(ValidationError, match="학습 파라미터가 필요"):
        SftParams.model_validate(ok)


def test_identity_unchanged_for_training_and_clean_for_export():
    p = SftParams.model_validate(BASE)
    d = checks.params_for_identity(p)
    assert "lora_final" not in d
    assert all(k in d for k in TRAINING_REQUIRED if k not in checks.CACHE_IGNORE)
    e = SftParams.model_validate(
        {"lora_final": _ref("c"), "init": _ref("b")}, context={"command": "export-adapter"}
    )
    de = checks.params_for_identity(e)
    assert de["lora_final"]["content_id"].endswith("c" * 64)
    assert not [k for k in TRAINING_REQUIRED if k in de]
    assert [x["role"] for x in checks.parents_of(e)] == ["init", "lora_final"]
    assert checks.resolved_body(p, "trace", "train") != checks.resolved_body(
        p, "trace", "train-adapter"
    )


def test_command_fit_train_adapter_lora_only():
    plan = checks.Plan()
    checks._command_fit(plan, SftParams.model_validate(BASE), "train-adapter")
    assert [(f.item, f.error) for f in plan.failures] == [("params.command_fit", "param_invalid")]
    assert "train 을 씀" in plan.failures[0].message
    plan = checks.Plan()
    lp = SftParams.model_validate({**BASE, "training_method": "lora", "lora": LORA})
    checks._command_fit(plan, lp, "train-adapter")
    assert plan.failures == []
    plan = checks.Plan()
    checks._command_fit(plan, SftParams.model_validate({**BASE, "save_epoch": 1}), "train-adapter")
    assert any("save_epoch" in f.message for f in plan.failures)


def test_disk_adapter_only():
    assert checks.disk_need_bytes(10_000, 100, "train-adapter", None) == 200
    assert checks.disk_need_bytes(10_000, 100, "train", None) == (10_000 + 100) * 2


def test_toolspec_required_flags():
    t = toolspec.parameters_table()
    for k in TRAINING_REQUIRED:
        assert t[k]["required"] is False, k
    assert t["lora_final"]["required"] is False
    assert checks.COMMAND_ROLES["train-adapter"] == ("adapter", "trace")
    assert checks.COMMAND_ROLES["export-adapter"] == ("adapter",)
    assert checks.ROLES["adapter"] == "lora_adapter"


def _safetensors(path: Path, keys: list[str]) -> None:
    head = {
        k: {"dtype": "BF16", "shape": [1, 1], "data_offsets": [2 * i, 2 * i + 2]}
        for i, k in enumerate(keys)
    }
    hb = json.dumps(head).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<Q", len(hb)) + hb + b"\0\0" * len(keys))


def _fake_lora_final(
    d: Path,
    *,
    init_cid: str,
    method: str = "lora",
    sha: str | None = "auto",
    base: str | None = None,
) -> None:
    w = d / "adapter" / "adapter_model.safetensors"
    _safetensors(
        w,
        [
            "base_model.model.m.layers.0.self_attn.q_proj.lora_A.weight",
            "base_model.model.m.layers.0.self_attn.q_proj.lora_B.weight",
        ],
    )
    (d / "adapter" / "adapter_config.json").write_text(
        json.dumps(
            {
                "base_model_name_or_path": base or init_cid,
                "r": 1,
                "lora_alpha": 2.0,
                "peft_type": "LORA",
                "use_dora": False,
                "use_rslora": False,
            }
        )
    )
    tr = {"method": method, "lora": {"r": 1, "alpha": 2.0, "targets": "qv", "dropout": 0.0}}
    tr["adapter_sha256"] = hashlib.sha256(w.read_bytes()).hexdigest() if sha == "auto" else sha
    (d / "checkpoint.json").write_text(
        json.dumps({"init": {"mode": "continued", "from_content_id": init_cid}, "training": tr})
    )


def test_export_same_rejections(tmp_path):
    cid = "merkle:sha256:" + "b" * 64
    good = tmp_path / "good"
    _fake_lora_final(good, init_cid=cid)
    assert export.export_same_problems(good, cid) == []
    cases = {
        "full": dict(method="full"),
        "null": dict(sha=None),
        "sha": dict(sha="0" * 64),
        "base": dict(base="merkle:sha256:" + "e" * 64),
    }
    for name, kw in cases.items():
        d = tmp_path / name
        _fake_lora_final(d, init_cid=cid, **kw)
        assert export.export_same_problems(d, cid), name
    # 다른 init 을 주면 거부
    assert any("기반" in x for x in export.export_same_problems(good, "merkle:sha256:" + "f" * 64))


def _fake_adapter_art(d: Path, cid: str) -> None:
    w = d / "adapter" / "adapter_model.safetensors"
    _safetensors(
        w,
        [
            "base_model.model.m.layers.0.self_attn.q_proj.lora_A.weight",
            "base_model.model.m.layers.0.self_attn.q_proj.lora_B.weight",
        ],
    )
    (d / "adapter" / "adapter_config.json").write_text(
        json.dumps(
            {
                "base_model_name_or_path": cid,
                "r": 1,
                "lora_alpha": 2.0,
                "peft_type": "LORA",
                "use_dora": False,
                "use_rslora": False,
            }
        )
    )
    (d / "model").mkdir()
    (d / "model" / "config.json").write_text("{}")
    (d / "tokenizer").mkdir()
    for f in ("tokenizer.json", "tokenizer_config.json"):
        (d / "tokenizer" / f).write_text("{}")
    (d / "tokenizer-audit.json").write_text(json.dumps({"line": "sha256:x"}))
    meta = {
        "format": "peft_lora",
        "arch": "qwen3",
        "model_family": "qwen",
        "init": {"mode": "continued", "from_content_id": cid},
        "tokenizer_line": "sha256:x",
        "step": 3,
        "tokens_seen": 9,
        "training": {
            "method": "lora",
            "lora": {"r": 1, "alpha": 2.0},
            "adapter_sha256": hashlib.sha256(w.read_bytes()).hexdigest(),
        },
    }
    (d / "checkpoint.json").write_text(json.dumps(meta))


def test_adapter_type_checks_negative_controls(tmp_path):
    cid = "merkle:sha256:" + "b" * 64
    ok = tmp_path / "ok"
    _fake_adapter_art(ok, cid)
    assert adapter_problems(ok, manifest_line="sha256:x") == []
    assert any(
        "tokenizer_line_matches" in x for x in adapter_problems(ok, manifest_line="sha256:y")
    )
    # 몸통 가중치가 들어 있음
    d = tmp_path / "heavy"
    shutil.copytree(ok, d)
    _safetensors(d / "model" / "model.safetensors", ["w"])
    assert any("adapter.files_present" in x for x in adapter_problems(d, manifest_line="sha256:x"))
    # B 짝 없음
    d = tmp_path / "unpaired"
    shutil.copytree(ok, d)
    _safetensors(
        d / "adapter" / "adapter_model.safetensors",
        ["base_model.model.m.layers.0.self_attn.q_proj.lora_A.weight"],
    )
    assert any("짝" in x for x in adapter_problems(d, manifest_line="sha256:x"))
    # 형식·배율·기반 어긋남
    for k, v in (("format", "hf"), ("alpha", 4.0), ("base", "merkle:sha256:" + "c" * 64)):
        d = tmp_path / f"m-{k}"
        shutil.copytree(ok, d)
        m = json.loads((d / "checkpoint.json").read_text())
        if k == "format":
            m["format"] = v
        elif k == "alpha":
            m["training"]["lora"]["alpha"] = v
        else:
            m["init"]["from_content_id"] = v
        (d / "checkpoint.json").write_text(json.dumps(m))
        assert any(
            "adapter.meta_shape" in x for x in adapter_problems(d, manifest_line="sha256:x")
        ), k


# ───────────────────────────── C. CPU 종단(slow) ─────────────────────────────


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    if not FX.have_assets():
        pytest.skip("train-hf 또는 Qwen3 캐시 없음")
    base = tmp_path_factory.mktemp("sft_t3s")
    FX.make_tiny_model(base / "m0", seed=0, gen_config=None)
    out = base / "out"
    out.mkdir()
    recs = FX.make_records(out, FX.default_records(40))
    init = FX.make_ckpt(
        out,
        name="base-init",
        model_src=base / "m0",
        tok_src=FX.BASE_SNAP,
        declaration=FX.BASE_DECL,
        params_n=2_500_000,
    )
    cs = FX.make_ckpt(
        out,
        name="inst-src",
        model_src=base / "m0",
        tok_src=FX.INSTRUCT_SNAP,
        declaration=FX.INSTRUCT_DECL,
        gen_config_src=FX.INSTRUCT_SNAP / "generation_config.json",
        params_n=2_500_000,
    )
    over = {"training_method": "lora", "lora": LORA, "lr": 1e-2}
    r = FX.run_cli(
        out,
        base / "run-train",
        FX.bundle(out, recs, init, cs, names={"final": "t-final", "trace": "t-trace"}, **over),
    )
    assert r.returncode == 0, r.stderr[-4000:]
    r = FX.run_cli(
        out,
        base / "run-adapter",
        FX.bundle(out, recs, init, cs, names={"adapter": "a-adapter", "trace": "a-trace"}, **over),
        cmd="train-adapter",
    )
    assert r.returncode == 0, r.stderr[-4000:]
    return {"base": base, "out": out, "recs": recs, "init": init, "cs": cs, "over": over}


def _art(out: Path, name: str) -> Path:
    ds = sorted((out / "sft" / name).glob("[0-9a-f]*"))
    assert len(ds) == 1, ds
    return ds[0]


def _sha_tree(d: Path) -> dict[str, str]:
    return {
        p.relative_to(d).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(d.rglob("*"))
        if p.is_file()
    }


def _postcheck(art: Path) -> subprocess.CompletedProcess:
    e = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
    e.update({"HF_HUB_OFFLINE": "1", "CUDA_VISIBLE_DEVICES": ""})
    code = "import sys; sys.path.insert(0, sys.argv[2]); from pmodel_sft.cli import main; sys.exit(main(['postcheck', sys.argv[1]]))"
    return subprocess.run(
        [str(FX.TRAIN_PY), "-I", "-c", code, str(art), str(HERE.parent / "src")],
        capture_output=True,
        text=True,
        env=e,
        timeout=600,
        check=False,
    )


@pytest.mark.slow
@needs_assets
def test_train_adapter_same_training_as_train(world):
    out = world["out"]
    fin, ad = _art(out, "t-final"), _art(out, "a-adapter")
    ta, tb = _art(out, "t-trace"), _art(out, "a-trace")
    for f in ("trace.jsonl", "data_order.json"):
        assert (ta / f).read_bytes() == (tb / f).read_bytes(), f
    assert _sha_tree(fin / "adapter") == _sha_tree(ad / "adapter")
    assert _sha_tree(fin / "tokenizer") == _sha_tree(ad / "tokenizer")
    assert (fin / "tokenizer-audit.json").read_bytes() == (ad / "tokenizer-audit.json").read_bytes()
    assert (fin / "model" / "generation_config.json").read_bytes() == (
        ad / "model" / "generation_config.json"
    ).read_bytes()
    assert (ad / "model" / "config.json").read_bytes() == (
        world["init"] / "model" / "config.json"
    ).read_bytes()
    assert not list((ad / "model").glob("*.safetensors"))  # 몸통 없음
    fm, am = (
        json.loads((fin / "checkpoint.json").read_text()),
        json.loads((ad / "checkpoint.json").read_text()),
    )
    assert am["format"] == "peft_lora" and {**am, "format": "hf"} == fm
    st = json.loads((world["base"] / "run-adapter" / "status.json").read_text())
    assert set(st["cached"]) == {"adapter", "trace"} and "final" not in st
    ms = json.loads((ad / "measures.json").read_text())
    mr = ms["sft.merge_roundtrip"]
    assert (
        mr["rule"] == "adapter-rt-1" and mr["loss_tol"] == 2e-3 and mr["loss_judged_by"] == "floor"
    )
    assert mr["loss_rel"] is not None and mr["loss_rel"] <= 2e-3
    assert mr["adapter_effect"] is not None and mr["adapter_effect"] > 0
    assert mr["first_token_agree"] is None and mr["turn_end_stops"]["pre"] is None
    assert mr["template_sha_ok"] and mr["prompt_ids_ok"] and mr["bos_ok"] and mr["eos_ok"]
    fms = json.loads((fin / "measures.json").read_text())
    for k in ("sft.records", "sft.steps", "sft.lora", "sft.tokens", "sft.loss"):
        assert ms[k] == fms[k], k
    r = _postcheck(ad)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize(
    "knob,needle",
    [
        ("lora_break:no_scale", "adapter-rt-1(내보내기 왕복) (가′)"),
        ("merge_break:no_template", "adapter-rt-1(내보내기 왕복) (다)"),
    ],
)
def test_adapter_rt_negative_controls(world, knob, needle):
    out = world["base"] / f"neg-{knob.split(':')[1]}" / "out"
    shutil.copytree(world["out"], out, ignore=shutil.ignore_patterns("sft", "_*"))
    recs, init, cs = (
        out / p.relative_to(world["out"]) for p in (world["recs"], world["init"], world["cs"])
    )
    r = FX.run_cli(
        out,
        out.parent / "run",
        FX.bundle(
            out, recs, init, cs, names={"adapter": "n-adapter", "trace": "n-trace"}, **world["over"]
        ),
        cmd="train-adapter",
        env={"PMODEL_SFT_BREAK": knob},
    )
    assert r.returncode != 0
    st = json.loads((out.parent / "run" / "status.json").read_text())
    assert st["error_type"] == "postcheck_failed" and st["message"].startswith("후보 보류 —"), st[
        "message"
    ][:500]
    assert needle in st["message"], st["message"][:2000]


@pytest.mark.slow
@needs_assets
def test_train_adapter_rejects_full(world):
    out = world["out"]
    r = FX.run_cli(
        out,
        world["base"] / "run-full",
        FX.bundle(
            out,
            world["recs"],
            world["init"],
            world["cs"],
            names={"adapter": "f-adapter", "trace": "f-trace"},
        ),
        cmd="train-adapter",
    )
    assert r.returncode == 2
    st = json.loads((world["base"] / "run-full" / "status.json").read_text())
    assert st["error_type"] == "param_invalid" and any(
        f["item"] == "params.command_fit" for f in st["failures"]
    )


def _export_bundle(out: Path, lf: Path, init: Path, name: str, **over) -> dict:
    return {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": {"adapter": name},
        "params": {"lora_final": FX.ref(out, lf), "init": FX.ref(out, init), **over},
    }


@pytest.mark.slow
@needs_assets
def test_export_adapter_bytes_and_postcheck(world):
    out = world["out"]
    fin = _art(out, "t-final")
    r = FX.run_cli(
        out,
        world["base"] / "run-x",
        _export_bundle(out, fin, world["init"], "x-adapter"),
        cmd="export-adapter",
    )
    assert r.returncode == 0, r.stderr[-4000:]
    x = _art(out, "x-adapter")
    for rel in ("adapter", "tokenizer"):
        assert _sha_tree(x / rel) == _sha_tree(fin / rel), rel
    for rel in ("model/config.json", "model/generation_config.json", "tokenizer-audit.json"):
        assert (x / rel).read_bytes() == (fin / rel).read_bytes(), rel
    assert _sha_tree(x / "adapter") == _sha_tree(
        _art(out, "a-adapter") / "adapter"
    )  # 꺼낸 것 = 비병합 학습의 것
    fm = json.loads((fin / "checkpoint.json").read_text())
    xm = json.loads((x / "checkpoint.json").read_text())
    fcid = json.loads((fin / "manifest.json").read_text())["content_id"]
    assert xm == {**fm, "format": "peft_lora", "exported_from": fcid}
    mf = json.loads((x / "manifest.json").read_text())
    assert [p["role"] for p in mf["parents"]] == ["init", "lora_final"] and mf[
        "type"
    ] == "lora_adapter"
    ms = json.loads((x / "measures.json").read_text())
    assert all(v is None for v in ms.values()), {k: v for k, v in ms.items() if v is not None}
    assert _postcheck(x).returncode == 0
    # 음성 대조: 꺼낸 사본의 토크나이저 한 바이트를 바꾸면 sft.export_bytes
    bad = x.parent / "zz-broken"
    shutil.copytree(x, bad)
    t = bad / "tokenizer" / "tokenizer_config.json"
    b = t.read_bytes()
    t.unlink()
    t.write_bytes(b + b" ")
    r = _postcheck(bad)
    assert r.returncode != 0 and "sft.export_bytes" in r.stdout, r.stdout[-2000:]
    shutil.rmtree(bad)


def _tampered_final(out: Path, fin: Path, name: str, edit) -> Path:
    def write(d: Path) -> None:
        for f in sorted(fin.rglob("*")):
            rel = f.relative_to(fin)
            if f.is_dir() or rel.parts[0] in (
                "manifest.json",
                "resolved_config.yaml",
                "measures.json",
                "logs",
            ):
                continue
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, d / rel)
        m = json.loads((d / "checkpoint.json").read_text())
        edit(m)
        (d / "checkpoint.json").write_text(json.dumps(m, sort_keys=True))

    line = json.loads((fin / "manifest.json").read_text())["tokenizer_line"]
    return FX.commit(
        out,
        tool="sft",
        name=name,
        type_="checkpoint_native",
        params={"t": name},
        write=write,
        tokenizer_line=line,
    )


@pytest.mark.slow
@needs_assets
def test_export_adapter_rejections(world):
    out, base = world["out"], world["base"]
    fin = _art(out, "t-final")

    def full(m):
        m["training"] = {
            k: v for k, v in m["training"].items() if k not in ("lora", "scale", "adapter_sha256")
        }
        m["training"]["method"] = "full"

    def sha(m):
        m["training"]["adapter_sha256"] = "0" * 64

    cases = [
        (
            "rej-full",
            _tampered_final(out, fin, "lf-full", full),
            world["init"],
            {},
            "input_invalid",
            "edges.export_same",
        ),
        (
            "rej-sha",
            _tampered_final(out, fin, "lf-sha", sha),
            world["init"],
            {},
            "input_invalid",
            "edges.export_same",
        ),
        ("rej-init", fin, world["cs"], {}, "input_invalid", "edges.export_same"),
        ("rej-lr", fin, world["init"], {"lr": 1e-3}, "param_invalid", "params.schema"),
    ]
    for tag, lf, init, over, err, item in cases:
        r = FX.run_cli(
            out,
            base / tag,
            _export_bundle(out, lf, init, f"{tag}-adapter", **over),
            cmd="export-adapter",
        )
        assert r.returncode == 2, (tag, r.stderr[-2000:])
        st = json.loads((base / tag / "status.json").read_text())
        assert st["error_type"] == err and any(f["item"] == item for f in st["failures"]), (tag, st)
        assert not (out / "sft" / f"{tag}-adapter").exists()


@pytest.mark.slow
@needs_assets
def test_train_adapter_kill_and_resume(world):
    out = world["base"] / "kill" / "out"
    shutil.copytree(world["out"], out, ignore=shutil.ignore_patterns("sft", "_*"))
    recs, init, cs = (
        out / p.relative_to(world["out"]) for p in (world["recs"], world["init"], world["cs"])
    )
    b = FX.bundle(
        out,
        recs,
        init,
        cs,
        names={"adapter": "k-adapter", "trace": "k-trace"},
        resume_every_steps=4,
        **world["over"],
    )
    r = FX.run_cli(
        out,
        out.parent / "run-a",
        b,
        cmd="train-adapter",
        env={"PMODEL_SFT_BREAK": "kill_after_state:12"},
    )
    assert r.returncode != 0
    r = FX.run_cli(out, out.parent / "run-b", b, cmd="train-adapter")
    assert r.returncode == 0, r.stderr[-4000:]
    assert _sha_tree(_art(out, "k-adapter") / "adapter") == _sha_tree(
        _art(world["out"], "a-adapter") / "adapter"
    )
    assert (_art(out, "k-trace") / "trace.jsonl").read_bytes() == (
        _art(world["out"], "a-trace") / "trace.jsonl"
    ).read_bytes()
    rs = json.loads((_art(out, "k-trace") / "logs" / "resume.json").read_text())
    assert rs["restarted_at_step"] == 12
