# SPDX-License-Identifier: Apache-2.0
"""sft 구현 회차 S-full 자기 시험(docs/tools/sft.md §42.30·§42.31 판 1.3·§42.32 — 구현 기록 §42.33) — 구현자의 최소 시험. 계약 시험·골든·넓은 음성 대조는 test-engineer 몫.

A 빠른 묶음(workspace 환경 — torch 없음): 새 파라미터의 명령별 수용·거부 · 받지 않으면 정체에서 빠짐(기존 run 열쇠 불변) · 대조 열쇠에 듦 ·
  분할 규칙 sft-val-1(십진 올림 · 결정성 · 입력 순서와 무관) · 식별자 집합 해시 · 분할 꼴 음성 대조 · parents.
C CPU 종단(train-hf 하위 프로세스, GPU 없음 — slow): split → train-keep(분할 · 감쇠) → trained-ids(저장점 있음·없음) → compare-ids ·
  ids.json 칸 전부 · 저장점 걸음까지만 셈 · 검증 기록이 학습에 없음 · 다른 run 저장점 거부 · trace 입력 어긋남 거부 · reconstruct_mismatch ·
  결정성(두 번 → 같은 content_id) · 단독 재검사 · 음성 대조(저장점 걸음 변조·목록 한 줄 삭제·분할 해시) · 감쇠 값이 있으면 가중치가 갈림.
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
from pmodel_sft import checks, ids, toolspec  # noqa: E402
from pmodel_sft import data as D  # noqa: E402
from pmodel_sft.params import SftParams  # noqa: E402
from pydantic import ValidationError  # noqa: E402

needs_assets = pytest.mark.skipif(
    not FX.have_assets(), reason="train-hf 인터프리터 또는 HF 캐시의 Qwen3 토크나이저 없음"
)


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


def test_new_params_absent_keep_identity():
    p = SftParams.model_validate(BASE)
    d = checks.params_for_identity(p)
    assert not {"weight_decay", "split", "val_share", "trace", "checkpoint", "left", "right"} & set(
        d
    )
    wd = SftParams.model_validate({**BASE, "weight_decay": 0.01})
    sp = SftParams.model_validate({**BASE, "split": _ref("c")})
    for q in (wd, sp):  # 학습을 정하는 값 — 대조 열쇠 둘에 듦
        assert checks.params_digest(q) != checks.params_digest(p)
        assert checks.pilot_digest(q) != checks.pilot_digest(p)
    assert checks.params_for_identity(sp)["split"]["content_id"].endswith("c" * 64)


def test_no_train_commands_accept_only_their_params():
    s = SftParams.model_validate(
        {"records": _ref("a"), "val_share": 0.05}, context={"command": "split"}
    )
    assert s.lr is None and [x["role"] for x in checks.parents_of(s)] == ["records"]
    t = SftParams.model_validate(
        {"trace": _ref("f"), "records": _ref("a"), "init": _ref("b"), "split": _ref("c")},
        context={"command": "trained-ids"},
    )
    assert [x["role"] for x in checks.parents_of(t)] == [
        "records",
        "init",
    ]  # trace 는 제어 입력(GE145)
    c = SftParams.model_validate(
        {"left": _ref("d"), "right": _ref("e")}, context={"command": "compare-ids"}
    )
    assert [x["role"] for x in checks.parents_of(c)] == ["left", "right"]
    with pytest.raises(ValidationError, match="학습 파라미터"):
        SftParams.model_validate(
            {"records": _ref("a"), "val_share": 0.05, "lr": 1e-5}, context={"command": "split"}
        )
    with pytest.raises(ValidationError):
        SftParams.model_validate(
            {"records": _ref("a"), "val_share": 0.3}, context={"command": "split"}
        )
    # 학습 명령 문맥에서는 여덟이 그대로 필수(음성 대조)
    with pytest.raises(ValidationError, match="학습 파라미터가 필요"):
        SftParams.model_validate({"left": _ref("d"), "right": _ref("e")})


@pytest.mark.parametrize(
    ("cmd", "over", "needle"),
    [
        ("train-part", {"split": _ref("c")}, "split"),
        ("train-adapter", {"split": _ref("c")}, "split"),
        ("preflight", {"weight_decay": 0.01, "gpu_peak_tflops": 1.0}, "weight_decay"),
        ("train", {"val_share": 0.05}, "val_share"),
        ("train", {"trace": _ref("f")}, "trace"),
    ],
)
def test_command_fit_rejects(cmd, over, needle):
    plan = checks.Plan()
    extra = {"save_epoch": 1} if cmd == "train-keep" else {}
    checks._command_fit(plan, SftParams.model_validate({**BASE, **extra, **over}), cmd)
    msgs = [f.message for f in plan.failures if f.item == "params.command_fit"]
    assert any(needle in m for m in msgs), msgs


def test_command_fit_accepts():
    for cmd in ("train", "train-keep", "preflight"):
        plan = checks.Plan()
        extra = {"save_epoch": 1} if cmd == "train-keep" else {}
        extra |= {"gpu_peak_tflops": 1.0} if cmd == "preflight" else {}
        checks._command_fit(
            plan, SftParams.model_validate({**BASE, **extra, "split": _ref("c")}), cmd
        )
        assert plan.failures == [], (cmd, plan.failures)
    plan = checks.Plan()
    checks._command_fit(
        plan, SftParams.model_validate({**BASE, "weight_decay": 0.01}), "train-part"
    )
    assert plan.failures == []


def test_val_rule():
    assert D.val_count(0.07, 100) == 7  # 부동소수 곱 7.000…01 이 8 로 올라가지 않음
    assert D.val_count(0.05, 1) == 1 and D.val_count(0.05, 20) == 1 and D.val_count(0.05, 21) == 2
    ids_ = [f"r{i:04d}" for i in range(200)]
    tr, va = D.val_split(ids_, 0.05)
    assert len(va) == 10 and len(tr) == 190 and not set(tr) & set(va)
    assert D.val_split(list(reversed(ids_)), 0.05) == (tr, va)  # 입력 순서와 무관
    h = lambda i: hashlib.sha256(f"pmodel-sft-val-1|{i}".encode()).hexdigest()  # noqa: E731
    assert sorted(va, key=h) == va and min(h(x) for x in va) > max(h(x) for x in tr)
    assert D.ids_sha(["b", "a"]) == hashlib.sha256(b"a\nb").hexdigest()


def test_read_split_negative(tmp_path):
    val = ["a", "c"]
    doc = {
        "rule": "sft-val-1",
        "records_content_id": "merkle:sha256:" + "a" * 64,
        "records_share": 1.0,
        "val_share": 0.1,
        "n": {"in": 10, "train": 8, "val": 2},
        "train_ids_sha256": "x",
        "val_ids_sha256": D.ids_sha(val),
    }
    (tmp_path / "split.json").write_text(json.dumps(doc))
    (tmp_path / "val_ids.json").write_text(json.dumps(val))
    assert ids.read_split(tmp_path)[2] == []
    (tmp_path / "val_ids.json").write_text(json.dumps(["a", "b"]))  # 해시 어긋남
    assert any("sha256" in x for x in ids.read_split(tmp_path)[2])
    (tmp_path / "val_ids.json").write_text(json.dumps(["c", "a"]))  # 정렬 아님
    assert any("정렬" in x for x in ids.read_split(tmp_path)[2])


def test_toolspec_copies():
    assert toolspec.compare() == [] and toolspec.copies_diff() == []


# ───────────────────────────── C. CPU 종단(slow) ─────────────────────────────


def _art(out: Path, name: str) -> Path:
    ds = sorted((out / "sft" / name).glob("[0-9a-f]*"))
    assert len(ds) == 1, (name, ds)
    return ds[0]


def _cid(d: Path) -> str:
    return json.loads((d / "manifest.json").read_text())["content_id"]


def _run(out: Path, base: Path, cmd: str, params: dict, names: dict, tag: str, env=None):
    b = {"bundle_version": 1, "origin": {}, "recipe": None, "outputs": names, "params": params}
    r = FX.run_cli(out, base / tag, b, cmd=cmd, env=env)
    st = base / tag / "status.json"
    doc = json.loads(st.read_text()) if st.is_file() else {}
    return r, doc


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


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    if not FX.have_assets():
        pytest.skip("train-hf 또는 Qwen3 캐시 없음")
    base = tmp_path_factory.mktemp("sft_sfull")
    FX.make_tiny_model(base / "m0", seed=0, gen_config=None)
    out = base / "out"
    out.mkdir()
    recs = FX.make_records(out, FX.default_records(48))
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
    r, doc = _run(
        out,
        base,
        "split",
        {"records": FX.ref(out, recs), "val_share": 0.1},
        {"partition": "sp"},
        "run-split",
    )
    assert r.returncode == 0, r.stderr[-3000:]
    sp = _art(out, "sp")
    names = {"final": "k-final", "epoch_point": "k-ep", "trace": "k-trace"}
    tb = FX.bundle(
        out, recs, init, cs, names=names, save_epoch=1, split=FX.ref(out, sp), weight_decay=0.01
    )
    r = FX.run_cli(out, base / "run-keep", tb, cmd="train-keep")
    assert r.returncode == 0, r.stderr[-4000:]
    # 분할 없는 다른 run(train — 저장점 거부의 짝 · 감쇠 대조의 짝)
    r = FX.run_cli(
        out,
        base / "run-plain",
        FX.bundle(out, recs, init, cs, names={"final": "p-final", "trace": "p-trace"}),
    )
    assert r.returncode == 0, r.stderr[-4000:]
    r = FX.run_cli(
        out,
        base / "run-wd",
        FX.bundle(
            out, recs, init, cs, names={"final": "w-final", "trace": "w-trace"}, weight_decay=0.5
        ),
    )
    assert r.returncode == 0, r.stderr[-4000:]
    common = {
        "trace": FX.ref(out, _art(out, "k-trace")),
        "records": FX.ref(out, recs),
        "init": FX.ref(out, init),
        "chat_source": FX.ref(out, cs),
        "split": FX.ref(out, sp),
    }
    r, _ = _run(
        out,
        base,
        "trained-ids",
        {**common, "checkpoint": FX.ref(out, _art(out, "k-ep"))},
        {"ids": "ids-ep"},
        "run-ids-ep",
    )
    assert r.returncode == 0, r.stderr[-3000:]
    r, _ = _run(out, base, "trained-ids", common, {"ids": "ids-all"}, "run-ids-all")
    assert r.returncode == 0, r.stderr[-3000:]
    return {
        "base": base,
        "out": out,
        "recs": recs,
        "init": init,
        "cs": cs,
        "sp": sp,
        "common": common,
    }


@pytest.mark.slow
@needs_assets
def test_split_artifact_and_determinism(world):
    out, base = world["out"], world["base"]
    sp = world["sp"]
    doc = json.loads((sp / "split.json").read_text())
    val = json.loads((sp / "val_ids.json").read_text())
    assert doc["n"] == {"in": 48, "train": 43, "val": 5} and doc["rule"] == "sft-val-1"
    assert D.ids_sha(val) == doc["val_ids_sha256"] and val == sorted(val)
    r, _ = _run(
        out,
        base,
        "split",
        {"records": FX.ref(out, world["recs"]), "val_share": 0.1},
        {"partition": "sp2"},
        "run-split2",
    )
    assert r.returncode == 0 and _cid(_art(out, "sp2")) == _cid(sp)  # 같은 입력 → 같은 바이트
    assert _postcheck(sp).returncode == 0


@pytest.mark.slow
@needs_assets
def test_train_with_split_measures(world):
    out = world["out"]
    ms = json.loads((_art(out, "k-trace") / "measures.json").read_text())
    assert (
        ms["sft.records"]["val"] == 5
        and ms["sft.records"]["picked"] == 48
        and ms["sft.records"]["used"] == 43
    )
    v = ms["sft.loss"]["val"]
    assert v["rule"] == "sft-val-1" and v["records"] == 5 and v["too_long"] == 0
    assert [(x["epoch"], x["step"]) for x in v["points"]] == [(1, 10), (2, 20)]
    assert all(x["loss"] > 0 for x in v["points"])
    assert ms["sft.steps"]["save_point"]["val_loss"] == v["points"][0]["loss"]
    # 분할 없는 run 은 칸 자체 없음(기존 꼴)
    mp = json.loads((_art(out, "p-trace") / "measures.json").read_text())
    assert "val" not in mp["sft.records"] and "val" not in mp["sft.loss"]


@pytest.mark.slow
@needs_assets
def test_trained_ids_fields(world):
    out = world["out"]
    ep, al = _art(out, "ids-ep"), _art(out, "ids-all")
    de, da = (json.loads((d / "ids.json").read_text()) for d in (ep, al))
    for d in (de, da):
        assert set(d) == set(ids.IDS_KEYS) and d["rule"] == "ids-1"
        assert set(d["run"]) == {
            "trace_content_id",
            "params_hash",
            "parents",
            "producer",
            "command",
        }
        assert (
            d["run"]["trace_content_id"] == _cid(_art(out, "k-trace"))
            and d["run"]["command"] == "train-keep"
        )
        assert set(d["counts"]) == set(ids.COUNT_KEYS) and set(d["hashes"]) == set(ids.HASH_KEYS)
        assert d["split_content_id"] == _cid(world["sp"])
        assert (
            d["counts"]["picked"] == 48
            and d["counts"]["val"] == 5
            and d["counts"]["eligible"] == 43
        )
    assert de["checkpoint"] == {
        "content_id": _cid(_art(out, "k-ep")),
        "role": "epoch_point",
        "step": 10,
    }
    assert da["checkpoint"] is None
    assert de["steps"] == {"total": 20, "counted": 10, "records_per_step": 4, "epochs_counted": 1}
    assert da["steps"] == {"total": 20, "counted": 20, "records_per_step": 4, "epochs_counted": 2}
    te, ta = (json.loads((d / "lists" / "trained.json").read_text()) for d in (ep, al))
    val = set(json.loads((world["sp"] / "val_ids.json").read_text()))
    assert set(te) < set(ta) and not (set(ta) & val)  # 검증 기록은 학습에 없음
    rows = {r["id"]: r for r in ids.read_rows(al)}
    only2 = set(ta) - set(te)
    assert only2 and all(
        rows[x]["epochs"] == [1] for x in only2
    )  # 1바퀴 끝 저장점에서 2바퀴째만 든 기록은 「본 기록」 밖
    assert de["counts"]["never_trained"] == 43 - len(te) == 3  # 1바퀴 끝 나머지(43 − 10 × 4)
    for d in (ep, al):  # 목록 해시 = 목록 파일 · 줄 수 = 학습 가능
        dj = json.loads((d / "ids.json").read_text())
        for n in ids.LISTS:
            assert (
                D.ids_sha(json.loads((d / "lists" / f"{n}.json").read_text()))
                == dj["hashes"][f"{n}_ids_sha256"]
            )
        assert len(ids.read_rows(d)) == 43
        assert _postcheck(d).returncode == 0
    assert sum(r["trained_times"] for r in rows.values()) == 20 * 4


@pytest.mark.slow
@needs_assets
def test_trained_ids_deterministic(world):
    out, base = world["out"], world["base"]
    r, _ = _run(out, base, "trained-ids", world["common"], {"ids": "ids-all2"}, "run-ids-all2")
    assert r.returncode == 0 and _cid(_art(out, "ids-all2")) == _cid(_art(out, "ids-all"))


@pytest.mark.slow
@needs_assets
def test_compare_ids_both_ways(world):
    out, base = world["out"], world["base"]
    lt, rt = _art(out, "ids-ep"), _art(out, "ids-all")
    r, _ = _run(
        out,
        base,
        "compare-ids",
        {"left": FX.ref(out, lt), "right": FX.ref(out, rt)},
        {"compare": "c1"},
        "run-c1",
    )
    assert r.returncode == 0, r.stderr[-3000:]
    r, _ = _run(
        out,
        base,
        "compare-ids",
        {"left": FX.ref(out, rt), "right": FX.ref(out, lt)},
        {"compare": "c2"},
        "run-c2",
    )
    assert r.returncode == 0, r.stderr[-3000:]
    c1, c2 = (json.loads((_art(out, n) / "compare.json").read_text()) for n in ("c1", "c2"))
    tl, tr = (set(json.loads((d / "lists" / "trained.json").read_text())) for d in (lt, rt))
    assert (
        c1["trained"]
        == {"left_only": len(tl - tr), "right_only": len(tr - tl), "both": len(tl & tr)}
        == {
            "left_only": 0,
            "right_only": 3,
            "both": 40,
        }
    )
    assert c2["trained"] == {"left_only": 3, "right_only": 0, "both": 40}
    assert c1["caution"] == {"rule": "ids-cmp-1", "share": round(3 / 43, 6), "flag": True}
    assert all(c1["same"].values())
    assert json.loads((_art(out, "c1") / "measures.json").read_text())["sft.ids_compare"] == c1
    assert _postcheck(_art(out, "c1")).returncode == 0


@pytest.mark.slow
@needs_assets
def test_checkpoint_other_run_rejected(world):
    out, base = world["out"], world["base"]
    p = {**world["common"], "checkpoint": FX.ref(out, _art(out, "p-final"))}
    r, doc = _run(out, base, "trained-ids", p, {"ids": "ids-bad"}, "run-ids-bad")
    assert r.returncode == 2 and [f["item"] for f in doc["failures"]] == [
        "edges.checkpoint_same_run"
    ], doc
    assert "params_hash" in doc["failures"][0]["message"]
    assert not list((out / "sft" / "ids-bad").glob("*/manifest.json"))
    # 분할·부모·걸음까지 같은 두 실행에서 가중치 감쇠만 바뀐 저장점도 거부한다.
    plain = {k: v for k, v in world["common"].items() if k != "split"}
    plain.update(
        trace=FX.ref(out, _art(out, "p-trace")), checkpoint=FX.ref(out, _art(out, "w-final"))
    )
    r, doc = _run(out, base, "trained-ids", plain, {"ids": "ids-wrong-wd"}, "run-ids-wrong-wd")
    assert r.returncode == 2
    failure, = doc["failures"]
    assert failure["item"] == "edges.checkpoint_same_run"
    assert "다른 칸: params_hash(" in failure["message"]
    assert not list((out / "sft" / "ids-wrong-wd").glob("*/manifest.json"))
    # trace 의 run 이 받은 분할을 빼면 edges.trace_inputs_same
    p = {k: v for k, v in world["common"].items() if k != "split"}
    r, doc = _run(out, base, "trained-ids", p, {"ids": "ids-nosplit"}, "run-ids-nosplit")
    assert r.returncode == 2 and doc["failures"][0]["item"] == "edges.trace_inputs_same", doc


def _tampered_trace(out: Path, tr: Path, name: str, edit) -> Path:
    """trace 사본(data_order.json 한 칸을 바꿈) — manifest 를 새로 씀(같은 parents·params_hash·producer)."""
    from pmodel_core import manifest as mf  # noqa: PLC0415

    m = json.loads((tr / "manifest.json").read_text())
    w = mf.ArtifactWriter(out, tool="sft", name=name)
    for f in tr.rglob("*"):
        if f.is_file() and f.name != "manifest.json":
            (w.path / f.relative_to(tr)).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, w.path / f.relative_to(tr))
    od = json.loads((w.path / "data_order.json").read_text())
    edit(od)
    (w.path / "data_order.json").write_text(json.dumps(od, indent=2, sort_keys=True) + "\n")
    keep = {
        k: m[k] for k in m if k not in ("content_id", "created", "host", "version", "files", "name")
    }
    return w.commit({**keep, "name": name, "derivation_key": "sha256:" + "1" * 64})


@pytest.mark.slow
@needs_assets
def test_reconstruct_mismatch(world):
    out, base = world["out"], world["base"]
    tr = _tampered_trace(
        out,
        _art(out, "k-trace"),
        "k-trace-bad",
        lambda od: od.__setitem__("epoch_order_sha256", ["0" * 64, od["epoch_order_sha256"][1]]),
    )
    p = {**world["common"], "trace": FX.ref(out, tr)}
    r, doc = _run(out, base, "trained-ids", p, {"ids": "ids-rec"}, "run-ids-rec")
    assert r.returncode == 2 and doc["error_type"] == "reconstruct_mismatch", doc
    assert "epoch_order_sha256" in doc["message"]
    assert not (out / "sft" / "ids-rec").exists()


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize(
    ("cmd", "knob", "needle"),
    [
        ("trained-ids", "ids_break:step_off", "ids.checkpoint_step_counted"),
        ("trained-ids", "ids_break:list_drop", "ids.hash_matches_lists"),
        ("split", "ids_break:hash_off", "split.ids_hash"),
    ],
)
def test_negative_controls(world, cmd, knob, needle):
    out, base = world["out"], world["base"]
    tag = knob.split(":")[1].replace("_", "-")
    if cmd == "split":
        p, names = (
            {"records": FX.ref(out, world["recs"]), "val_share": 0.1},
            {"partition": f"sp-{tag}"},
        )
    else:
        p, names = (
            {**world["common"], "checkpoint": FX.ref(out, _art(out, "k-ep"))},
            {"ids": f"ids-{tag}"},
        )
    r, doc = _run(out, base, cmd, p, names, f"run-neg-{tag}", env={"PMODEL_SFT_BREAK": knob})
    assert r.returncode != 0 and doc["error_type"] == "postcheck_failed", doc
    assert needle in doc["message"], doc["message"]


@pytest.mark.slow
@needs_assets
def test_weight_decay_changes_weights(world):
    out = world["out"]
    a, b = _art(out, "p-final"), _art(out, "w-final")
    ta = [json.loads(x) for x in (_art(out, "p-trace") / "trace.jsonl").read_text().splitlines()]
    tb = [json.loads(x) for x in (_art(out, "w-trace") / "trace.jsonl").read_text().splitlines()]
    assert ta[0]["loss"] == tb[0]["loss"]  # 첫 걸음 손실은 갱신 전 — 같음
    sa = (a / "model" / "model.safetensors").read_bytes()
    sb = (b / "model" / "model.safetensors").read_bytes()
    assert sa != sb  # 감쇠 값이 있으면 같은 시드 감쇠 0 학습과 가중치가 갈림
    from pmodel_core import manifest as mf  # noqa: PLC0415

    ra = mf.read_resolved_config(a / "resolved_config.yaml")["body"]
    rb = mf.read_resolved_config(b / "resolved_config.yaml")["body"]
    assert (
        "weight_decay" not in ra["params"] and rb["params"]["weight_decay"] == 0.5
    )  # null 이면 본문에서 빠짐


@pytest.mark.parametrize(("size", "flag"), [(299, True), (300, False), (301, False)])
def test_compare_one_percent(tmp_path, size, flag):
    records = [f"기록-{i:03d}" for i in range(size)]
    left, right = tmp_path / "left", tmp_path / "right"
    for path, trained in ((left, records[:3]), (right, [records[0], records[3]])):
        (path / "lists").mkdir(parents=True)
        metadata = {
            "records_content_id": _ref("a")["content_id"],
            "split_content_id": None,
            "hashes": {"eligible_ids_sha256": D.ids_sha(records), "val_scored_ids_sha256": None},
        }
        (path / "ids.json").write_text(json.dumps(metadata))
        for name, values in (("eligible", records), ("trained", trained), ("val_scored", [])):
            (path / "lists" / f"{name}.json").write_text(json.dumps(values))
    manifests = {left: _ref("b"), right: _ref("c")}
    for a, b, diff in ((left, right, (2, 1)), (right, left, (1, 2))):
        result = ids.compute_compare(a, b, manifests[a], manifests[b])
        assert result["left"] == manifests[a]["content_id"]
        assert result["right"] == manifests[b]["content_id"]
        assert result["trained"] == {"left_only": diff[0], "right_only": diff[1], "both": 1}
        assert result["eligible"] == {"left_only": 0, "right_only": 0, "both": size}
        assert result["caution"] == {"rule": "ids-cmp-1", "share": round(3 / size, 6), "flag": flag}


@pytest.mark.parametrize(("share", "count"), [(0.0099, 1), (0.01, 1), (0.0101, 2)])
def test_val_one_percent(share, count):
    train, val = D.val_split([str(i) for i in range(100)], share)
    assert (len(train), len(val)) == (100 - count, count)


@pytest.mark.slow
@pytest.mark.skipif(not FX.TRAIN_PY.exists(), reason="학습 환경 없음")
def test_val_forward_reference(tmp_path):
    code = """
import json
import sys
sys.path.insert(0, sys.argv[1])
import torch
from torch.nn import functional as F
from pmodel_sft.engine import _Val

class Model(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.table = torch.nn.Embedding(8, 8)

    def forward(self, x, labels, pos):
        return F.cross_entropy(self.table(x[0, :-1]), labels[0, 1:], reduction="sum")

torch.manual_seed(31)
model = Model()
rows = {"가": ([1, 2, 3], [0, 0, 1]), "나": ([4, 5, 6, 7], [0, 1, 0, 1])}

class Cache(dict):
    val_where = tuple(rows)

cache = Cache(rows)
cache["학습"] = ([7, 6, 5], [0, 1, 1])
point = _Val({"points": [1], "dir": sys.argv[2]}, model, cache, torch.device("cpu"),
             False, 0, 1, False, print)
point.at(1)
measured = json.loads(point.path(1).read_text())
expected = []
for tokens, mask in rows.values():
    logp = model.table(torch.tensor(tokens)).log_softmax(-1)
    expected.extend(-logp[i - 1, tokens[i]].item() for i in range(1, len(tokens)) if mask[i])
assert measured["records"] == 2 and measured["loss_tokens"] == len(expected) == 3
assert abs(measured["loss"] - sum(expected) / len(expected)) < 1e-6, (measured, expected)
"""
    subprocess.run(
        [str(FX.TRAIN_PY), "-I", "-c", code, str(HERE.parent / "src"), str(tmp_path)], check=True
    )
