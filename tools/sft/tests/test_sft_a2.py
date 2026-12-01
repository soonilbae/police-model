# SPDX-License-Identifier: Apache-2.0
"""sft 구현 회차 A2 자기 시험(docs/tools/sft.md §42.22 · §8.1 ⑤ — 사람 결정 D2-0867) — 구현자의 최소 시험.
계약 시험 A2-1~A2-8(독립 구현·골든·넓은 음성 대조)은 test-engineer 몫.

A 빠른 묶음(workspace 환경 — torch 없음): save_epoch·경찰 상승 짝은 대조 열쇠 밖(실행 열쇠 안) · 바퀴 끝 걸음 식 · 디스크 어림 ·
  경찰 상승 측정(값 · 짝 어긋남 → alarm_mismatch 「경찰 상승 짝 —」 · 짝 문항 없음 · 감시 판정 불변) · inputs.domain_pair · params.command_fit·params.save_epoch.
C CPU 종단(train-hf 하위 프로세스, GPU 없음 — slow): train-keep 의 final·trace·data_order 바이트 = train(LoRA · 전체) · epoch_point 칸·사후 검사 ·
  train 산출에 저장점 없음(음성 대조) · 저장점 칸을 지운 사본 → sft.save_point_listed 실패 · 끊고 재개(저장점 있음 = 같은 final · 저장점 지움 → resume_mismatch).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import sft_fx as FX  # noqa: E402
from pmodel_sft import checks  # noqa: E402
from pmodel_sft.params import SftParams  # noqa: E402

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


def _params(**over):
    base = {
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
    base.update(over)
    return SftParams.model_validate(base)


def test_save_epoch_and_domain_outside_compare_keys_inside_run_key():
    p0 = _params()
    p1 = _params(save_epoch=1, domain_results=[_ref("c")], domain_reference=[_ref("d")])
    assert checks.params_digest(p0) == checks.params_digest(p1)
    assert checks.pilot_digest(p0) == checks.pilot_digest(p1)
    # 실행 열쇠(정체) — save_epoch·짝은 듦, 없으면 칸 자체 없음(기존 run 열쇠 바이트 불변)
    assert "save_epoch" not in checks.params_for_identity(p0)
    assert "domain_results" not in checks.params_for_identity(p0)
    assert checks.params_for_identity(p1)["save_epoch"] == 1
    assert checks.resolved_body(p0, "final", "train") != checks.resolved_body(
        p0, "final", "train-keep"
    )


def test_save_step_rule_and_disk():
    assert checks.save_epoch_step(1, 40, 4) == 10
    assert checks.save_epoch_step(1, 43, 4) == 10  # 바퀴 끝 나머지 버림(반올림 없음)
    assert checks.save_epoch_step(2, 43, 4) == 20
    a = checks.disk_need_bytes(1000, None, "train", None)
    b = checks.disk_need_bytes(1000, None, "train-keep", None)
    assert b - a == 1000 * 2  # 저장점 한 벌
    a = checks.disk_need_bytes(1000, 10, "train", 4)
    b = checks.disk_need_bytes(1000, 10, "train-keep", 4)
    assert b - a == (1000 + 10) * 2


def test_command_fit_save_epoch():
    def fails(p, cmd):
        plan = checks.Plan()
        checks._command_fit(plan, p, cmd)
        return [(f.item, f.error) for f in plan.failures]

    assert fails(_params(save_epoch=1), "train") == [("params.command_fit", "param_invalid")]
    assert fails(_params(save_epoch=1), "train-part") == [("params.command_fit", "param_invalid")]
    assert fails(_params(), "train-keep") == [("params.command_fit", "param_invalid")]
    assert fails(_params(save_epoch=1), "train-keep") == []


def test_domain_pair_inputs():
    def items(p, cmd="train-part"):
        plan = checks.Plan()
        checks._inputs_s4(plan, p, cmd)
        return [(f.item, f.error) for f in plan.failures if f.item == "inputs.domain_pair"]

    one = _params(domain_results=[_ref("c")])
    assert items(one) == [("inputs.domain_pair", "input_invalid")]  # 하나만
    both = _params(domain_results=[_ref("c")], domain_reference=[_ref("d")])
    assert items(both) == [("inputs.domain_pair", "input_invalid")]  # 이음 넷 없음
    quad = {
        "resume": _ref("e"),
        "alarm_model": _ref("f"),
        "alarm_results": [_ref("1")],
        "alarm_reference": [_ref("2")],
    }
    ok = _params(domain_results=[_ref("c")], domain_reference=[_ref("d")], **quad)
    assert items(ok) == []
    assert items(_params(**quad)) == []  # 짝 없이도 이음은 그대로(선택 입력)


@pytest.fixture
def dom(tmp_path):
    """경찰 상승 대조 재료 — 지점 모델 f · 출발 b 의 같은 묶음(299 대역) · 감시 판정이 이미 적힌 계획."""
    out = tmp_path / "out"
    out.mkdir()
    pm, im = "merkle:sha256:" + "f" * 64, "merkle:sha256:" + "b" * 64
    res = FX.make_results(
        out, name="d-res", model_cid=pm, suite="tune", rewards=FX.rewards(50, right=40)
    )
    ref = FX.make_results(
        out, name="d-ref", model_cid=im, suite="tune", rewards=FX.rewards(50, right=25)
    )

    def plan_with(res_dir, ref_dir):
        p = _params(init=_ref("b"))
        plan = checks.Plan(params=p)
        plan.state_doc = {"step": 2, "until_share": 0.1}
        plan.control_lists = {
            "alarm_model": [(out, {"content_id": pm})],
            "domain_results": [(res_dir, json.loads((res_dir / "manifest.json").read_text()))],
            "domain_reference": [(ref_dir, json.loads((ref_dir / "manifest.json").read_text()))],
        }
        plan.alarm_check = {"share": 0.1, "drop_pp": 9.0}
        plan.alarm_judgment = {"alarm": True, "stopped": True}
        return p, plan

    return out, res, ref, plan_with, pm


def test_domain_gain_measure(dom):
    _out, res, ref, plan_with, _pm = dom
    p, plan = plan_with(res, ref)
    checks._domain_s4(plan, p)
    assert plan.failures == []
    d = plan.alarm_check["domain"]
    assert d["start_acc"] == pytest.approx(0.5) and d["point_acc"] == pytest.approx(0.8)
    assert d["gain_pp"] == pytest.approx(30.0) and d["gain_rel"] == pytest.approx(0.6)
    assert d["questions"] == 50 and d["ci"][0] <= 30.0 <= d["ci"][1]
    # 감시 판정 칸은 그대로(보고만 — 멈춤 판정과 무관) · logs 같은 줄에 나란히
    assert plan.alarm_judgment["alarm"] is True and plan.alarm_judgment["stopped"] is True
    assert plan.alarm_judgment["domain"]["gain_pp"] == d["gain_pp"]
    assert plan.alarm_check["drop_pp"] == 9.0


def test_domain_pair_mismatch(dom):
    out, res, ref, plan_with, pm = dom
    bad = FX.make_results(
        out,
        name="d-bad",
        model_cid=pm,
        suite="tune",
        rewards=FX.rewards(50, right=40),
        render="render-1",
    )
    p, plan = plan_with(bad, ref)
    checks._domain_s4(plan, p)
    assert [(f.item, f.error) for f in plan.failures] == [("edges.domain_same", "alarm_mismatch")]
    assert plan.failures[0].message.startswith("경찰 상승 짝 —")
    assert "domain" not in plan.alarm_check
    other = FX.make_results(
        out,
        name="d-other",
        model_cid=pm,
        suite="tune",
        rewards=FX.rewards(50, right=40, prefix="z"),
    )
    p, plan = plan_with(other, ref)
    checks._domain_s4(plan, p)
    assert [(f.item, f.error) for f in plan.failures] == [("edges.domain_same", "alarm_mismatch")]
    assert "같은 문항" in plan.failures[0].message
    wrong_model = FX.make_results(
        out,
        name="d-wm",
        model_cid="merkle:sha256:" + "9" * 64,
        suite="tune",
        rewards=FX.rewards(50, right=40),
    )
    p, plan = plan_with(wrong_model, ref)
    checks._domain_s4(plan, p)
    assert [(f.item, f.error) for f in plan.failures] == [("edges.domain_same", "alarm_mismatch")]


# ───────────────────────────── C. CPU 종단(slow) ─────────────────────────────


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    if not FX.have_assets():
        pytest.skip("train-hf 또는 Qwen3 캐시 없음")
    base = tmp_path_factory.mktemp("sft_a2")
    FX.make_tiny_model(base / "m0", seed=0, gen_config=None)
    return {"base": base}


def _inputs(world, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    recs = FX.make_records(out, FX.default_records(40))
    init = FX.make_ckpt(
        out,
        name="base-init",
        model_src=world["base"] / "m0",
        tok_src=FX.BASE_SNAP,
        declaration=FX.BASE_DECL,
        params_n=2_500_000,
    )
    cs = FX.make_ckpt(
        out,
        name="inst-src",
        model_src=world["base"] / "m0",
        tok_src=FX.INSTRUCT_SNAP,
        declaration=FX.INSTRUCT_DECL,
        gen_config_src=FX.INSTRUCT_SNAP / "generation_config.json",
        params_n=2_500_000,
    )
    return recs, init, cs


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
    """단독 재검사 — train-hf 인터프리터(-I 라 PYTHONPATH 대신 경로를 인자로)."""
    e = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
    e.update({"HF_HUB_OFFLINE": "1", "CUDA_VISIBLE_DEVICES": ""})
    code = (
        "import sys; sys.path.insert(0, sys.argv[2]); from pmodel_sft.cli import main; "
        "sys.exit(main(['postcheck', sys.argv[1]]))"
    )
    return subprocess.run(
        [str(FX.TRAIN_PY), "-I", "-c", code, str(art), str(HERE.parent / "src")],
        capture_output=True,
        text=True,
        env=e,
        timeout=600,
        check=False,
    )


KEEP = {"final": "k-final", "trace": "k-trace", "epoch_point": "k-ep"}
PLAIN = {"final": "t-final", "trace": "t-trace"}


@pytest.fixture(scope="module", params=["lora", "full"])
def pair(world, request):
    method = request.param
    out = world["base"] / f"pair-{method}" / "out"
    recs, init, cs = _inputs(world, out)
    over = {"training_method": "lora", "lora": LORA, "lr": 1e-2} if method == "lora" else {}
    r = FX.run_cli(
        out, out.parent / "run-train", FX.bundle(out, recs, init, cs, names=PLAIN, **over)
    )
    assert r.returncode == 0, r.stderr[-4000:]
    r = FX.run_cli(
        out,
        out.parent / "run-keep",
        FX.bundle(out, recs, init, cs, names=KEEP, save_epoch=1, **over),
        cmd="train-keep",
    )
    assert r.returncode == 0, r.stderr[-4000:]
    return {"out": out, "method": method, "inputs": (recs, init, cs), "over": over}


@pytest.mark.slow
@needs_assets
def test_train_keep_same_training_as_train(pair):
    out, method = pair["out"], pair["method"]
    a, b = _art(out, "t-final"), _art(out, "k-final")
    for sub in ("model", "adapter", "tokenizer") if method == "lora" else ("model", "tokenizer"):
        assert _sha_tree(a / sub) == _sha_tree(b / sub), sub
    assert (a / "checkpoint.json").read_bytes() == (b / "checkpoint.json").read_bytes()
    ta, tb = _art(out, "t-trace"), _art(out, "k-trace")
    for f in ("trace.jsonl", "data_order.json"):
        assert (ta / f).read_bytes() == (tb / f).read_bytes(), f
    # 음성 대조: train 산출에는 저장점 산출·칸이 없음(save_epoch 없는 train — 산출 역할 둘뿐)
    st = json.loads((out.parent / "run-train" / "status.json").read_text())
    assert "epoch_point" not in st and set(st["cached"]) == {"final", "trace"}
    assert "save_point" not in json.loads((ta / "measures.json").read_text())["sft.steps"]


@pytest.mark.slow
@needs_assets
def test_epoch_point_fields_and_postcheck(pair):
    out, method = pair["out"], pair["method"]
    ep, fin, tr = _art(out, "k-ep"), _art(out, "k-final"), _art(out, "k-trace")
    meta = json.loads((ep / "checkpoint.json").read_text())
    rows = [json.loads(x) for x in (tr / "trace.jsonl").read_text().splitlines()]
    assert len(rows) == 20 and meta["step"] == 10
    assert meta["training"]["save_point"] == {"epoch": 1, "step": 10, "steps_total": 20}
    assert "segment_key" not in meta["training"] and "until_share" not in meta["training"]
    assert meta["tokens_seen"] == sum(r["tokens"] for r in rows[:10])
    fmeta = json.loads((fin / "checkpoint.json").read_text())
    assert {
        k: v for k, v in meta["training"].items() if k not in ("save_point", "adapter_sha256")
    } == {k: v for k, v in fmeta["training"].items() if k != "adapter_sha256"}
    ms = json.loads((ep / "measures.json").read_text())["sft.steps"]["save_point"]
    assert ms == {
        "epoch": 1,
        "step": 10,
        "tokens_seen": meta["tokens_seen"],
        "loss": rows[9]["loss"],
    }
    assert _sha_tree(ep / "model") != _sha_tree(fin / "model")  # 1바퀴 끝 ≠ final
    assert (ep / "tokenizer").is_dir() and ((ep / "adapter").is_dir() == (method == "lora"))
    r = _postcheck(ep)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
    # 음성 대조: 저장점 칸을 지운 사본 → sft.save_point_listed 실패
    bad = ep.parent / "zz-broken"
    shutil.copytree(ep, bad)
    m = json.loads((bad / "checkpoint.json").read_text())
    del m["training"]["save_point"]
    (bad / "checkpoint.json").unlink()
    (bad / "checkpoint.json").write_text(json.dumps(m))
    r = _postcheck(bad)
    assert r.returncode != 0 and "sft.save_point_listed" in r.stdout, r.stdout[-3000:]
    shutil.rmtree(bad)


@pytest.mark.slow
@needs_assets
def test_kill_and_resume_around_save_point(world):
    out = world["base"] / "kill" / "out"
    recs, init, cs = _inputs(world, out)
    over = {"training_method": "lora", "lora": LORA, "lr": 1e-2, "resume_every_steps": 4}
    b = FX.bundle(out, recs, init, cs, names=KEEP, save_epoch=1, **over)
    r = FX.run_cli(
        out,
        out.parent / "run-a",
        b,
        cmd="train-keep",
        env={"PMODEL_SFT_BREAK": "kill_after_state:12"},
    )
    assert r.returncode != 0
    eps = list((out / "_partial").glob("*/epoch_point/10/model"))
    assert len(eps) == 1, eps  # 저장 걸음 10 을 지나 걸음 12 상태까지 — 저장점 완료 표지 있음
    keep_copy = eps[0].parent.parent.parent / "ep-keep"
    shutil.copytree(eps[0].parent, keep_copy)
    # 음성 대조: 저장점을 지운 채 이으면 resume_mismatch(저장점 없이 지난 재개 상태)
    shutil.rmtree(eps[0].parent)
    r = FX.run_cli(out, out.parent / "run-b", b, cmd="train-keep")
    assert r.returncode == 2, r.stderr[-3000:]
    st = json.loads((out.parent / "run-b" / "status.json").read_text())
    assert st["error_type"] == "resume_mismatch" and "저장점 없이 지난 재개 상태" in st["message"]
    # 저장점이 있으면 걸음 12 에서 이어 끝까지 — final 은 끊지 않은 train 과 같음
    shutil.copytree(keep_copy, eps[0].parent)
    r = FX.run_cli(out, out.parent / "run-c", b, cmd="train-keep")
    assert r.returncode == 0, r.stderr[-4000:]
    ref_out = world["base"] / "kill-ref" / "out"
    recs2, init2, cs2 = _inputs(world, ref_out)
    r = FX.run_cli(
        ref_out, ref_out.parent / "run", FX.bundle(ref_out, recs2, init2, cs2, names=PLAIN, **over)
    )
    assert r.returncode == 0, r.stderr[-4000:]
    a, c = _art(ref_out, "t-final"), _art(out, "k-final")
    for sub in ("model", "adapter"):
        assert _sha_tree(a / sub) == _sha_tree(c / sub), sub
    assert json.loads((_art(out, "k-ep") / "checkpoint.json").read_text())["step"] == 10
