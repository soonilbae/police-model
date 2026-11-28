# SPDX-License-Identifier: Apache-2.0
"""cpt 판 3 구현 회차 C3 자기 시험(docs/tools/cpt.md §15.2·§15.7·§15.8b) — 구현자의 최소 시험. 계약·골든·음성 대조 확장은 test-engineer 몫.

A 빠른 묶음(workspace 환경, torch 없음): 평가 지점·병합 지점 계획 · stable + 이은 pretrain 의 지점 목록 = 끊지 않은 pretrain · 명령별 파라미터 거부 ·
  제어 입력 필수 · 스트리밍 조립 = 메모리 조립(바이트) · 이어 학습 상태 대조(변조 거부) · 부분 산출 재개 상태의 서명 대조.
B CPU 묶음(train-hf 하위 프로세스, GPU 없음): stable → pretrain(resume_from) = 끊지 않은 pretrain(가중치·trace·지점 바이트) · 일부러 죽였다가 재개 =
  끊지 않은 run(한 장·분할 1 순위·분할 2 순위) · 병합 = 지점 bf16 의 fp32 평균(음성 대조: 텐서를 바꾼 사본) · 끝 토큰을 비운 저장 거부 · 재가열 거부 유지.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from array import array
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))
sys.path.insert(0, str(HERE.parent / "src"))

import ckpt_fx as KF  # noqa: E402
import cpt_fx as FX  # noqa: E402
import test_cpt_c1 as C1  # noqa: E402
from pmodel_cpt import binidx as BX  # noqa: E402
from pmodel_cpt import checks  # noqa: E402
from pmodel_cpt import series as SR  # noqa: E402
from pmodel_cpt._vendor.pmodel_train import state as ST  # noqa: E402 — C6: cpt 의 engines/state.py 를 지우고 공용 엔진 사본으로
from pmodel_cpt.params import TrainParams  # noqa: E402

LINE = C1.LINE
HAS_HF = KF.TRAIN_PY.exists()
needs_hf = pytest.mark.skipif(not HAS_HF, reason="train-hf 인터프리터 없음")
DRIVER = HERE / "cpu_cli_driver.py"
CKPTS = {"eval_points_tokens": [64, 160, 320], "eval_every_tokens_after": 640}


# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────


def test_merge_steps_even_spacing_last_is_t():
    assert SR.merge_steps(46, 56, 3) == [49, 52, 56]  # L = 11 → 45 + round(11/3, 22/3, 11)
    assert SR.merge_steps(10, 13, 3)[-1] == 13
    assert SR.merge_steps(10, 11, 3) == [10, 11]  # 겹치면 한 번만


def test_points_stable_plus_resumed_equal_uninterrupted():
    """stable(1…A−1)의 지점 + 이은 pretrain(A…T)의 지점 = 끊지 않은 pretrain 의 지점(§15.7)."""
    kw = {"total": 56, "anneal_start": 46, "step_tokens": 32, "limit": None}
    full = SR.plan_span("pretrain", resumed=False, **kw)
    st = SR.plan_span("stable", resumed=False, **kw)
    rs = SR.plan_span("pretrain", resumed=True, **kw)
    assert (st.first, st.last, rs.first, rs.last) == (1, 45, 46, 56)
    pts = lambda sp: SR.point_steps(sp, [64, 160, 320], 640, 3)  # noqa: E731
    assert pts(st) + pts(rs) == pts(full)
    assert 45 in pts(st) and 56 in pts(rs) and set(SR.merge_steps(46, 56, 3)) <= set(pts(rs))
    # 목록 마지막(320 토큰 = 걸음 10) 뒤로는 640 의 배수(걸음 20·40), 그 사이 다른 지점 없음
    assert [s for s in pts(full) if s < 45] == [2, 5, 10, 20, 40]
    # 표본(limit)은 마지막 걸음도 지점 · 병합은 닿은 지점만(없으면 마지막 걸음)
    smp = SR.plan_span("pretrain", resumed=False, **{**kw, "limit": 12})
    assert pts(smp)[-1] == 12 and SR.merge_members(smp, 3)["member_steps"] == [12]


def test_resume_digest_ignores_anneal_only_params():
    a = {"lr_peak": 1e-4, "schedule": {"seed": 0}, "decay_floor": "zero", "merge": "last_k_average"}
    b = {"lr_peak": 1e-4, "schedule": {"seed": 0}}
    assert SR.resume_digest(a) == SR.resume_digest(b)
    assert SR.resume_digest({**b, "lr_peak": 2e-4}) != SR.resume_digest(b)


def _ctrl(
    out: Path, b: Path, init: Path, gpus: int = 1, refs: list[list[float]] | None = None
) -> dict[str, dict[str, str]]:
    """제어 입력 대역(cpt_preflight·forgetting_probe). 점검 report.json 은 C4 의 edges.preflight_same 이 읽는 칸만(같은 학습 자료·init·장비 쪽 칸 —
    series_bundle 의 기본 설정), 망각 문항은 합성 문항(C5 — refs = init 으로 잰 기준 로그 확률, 없으면 가짜 값이라 precheck 시험에만)."""
    eq = checks.equipment_of(
        TrainParams.model_validate(
            {**C1.wsd_bundle(out, b, init, floor=None)["params"], "num_gpus": gpus, "gpus": gpus}
        )
    )
    rep = {
        "inputs": {
            "train": FX.ref(out, b)["content_id"],
            "init": FX.ref(out, init)["content_id"],
        },
        "equipment": eq,
    }
    pf = FX.commit(
        out,
        tool="cpt",
        name="c3-preflight" if gpus == 1 else f"c3-preflight-g{gpus}",
        type_="cpt_preflight",
        params={"k": "pf", "gpus": gpus},
        write=lambda d: (d / "report.json").write_text(json.dumps(rep)),
        parents=[],
    )
    if gpus != 1:  # 장 수가 다른 점검(분할 순위 둘 — 재개 시험 fsdp_n)
        return {"preflight": FX.ref(out, pf)}
    pr = FX.make_probe(out, init, name="c3-probe", refs=refs)
    return {"preflight": FX.ref(out, pf), "probe": FX.ref(out, pr)}


def series_bundle(
    out: Path,
    b: Path,
    init: Path,
    command: str,
    tag: str,
    ctrl: dict[str, Any],
    *,
    floor: str | None = "hundredth",
    **over: Any,
) -> dict[str, Any]:
    names = {r: f"c3-{tag}-{r.replace('_', '-')}" for r in checks.COMMAND_ROLES[command]}  # 산출물 이름에 밑줄 불가(역할 train_state)
    bd = C1.wsd_bundle(out, b, init, floor=floor if command != "stable" else None, names=names)
    p = bd["params"]
    p.update(ctrl)
    p["checkpoints"] = dict(CKPTS)
    if command == "pretrain":
        p["merge"] = "last_k_average"
    p.update(over)
    return bd


def _fails(plan) -> set[tuple[str, str]]:
    """환경(엔진·GPU 없음 — workspace 인터프리터) 몫은 뺌."""
    return {
        (f.item, f.error)
        for f in plan.failures
        if not f.item.startswith(("env.", "tokenizer.")) and f.error != "engine_missing"
    }


def test_command_fit_and_control_inputs(tmp_path):
    out = tmp_path / "o"
    b, init = C1._phased_world(out)
    ctrl = _ctrl(out, b, init)
    ok_st = series_bundle(out, b, init, "stable", "s", ctrl)["params"]
    ok_pt = series_bundle(out, b, init, "pretrain", "p", ctrl)["params"]
    assert not _fails(checks.precheck(ok_st, out, command="stable"))
    assert not _fails(checks.precheck(ok_pt, out, command="pretrain"))
    bad = {
        ("stable", "decay_floor"): {**ok_st, "decay_floor": "zero"},
        ("stable", "merge"): {**ok_st, "merge": "last_k_average"},
        ("stable", "checkpoints"): {**ok_st, "checkpoints": None},
        ("pretrain", "merge"): {**ok_pt, "merge": "none"},
        ("train", "checkpoints"): {**ok_pt, "merge": "none", "checkpoints": dict(CKPTS)},
    }
    for (cmd, why), raw in bad.items():
        raw = {
            k: v
            for k, v in raw.items()
            if not (cmd == "train" and k in ("probe", "preflight", "merge"))
        }
        f = _fails(checks.precheck(raw, out, command=cmd))
        assert ("params.command_fit", "param_invalid") in f, (cmd, why, f)
    for role in ("preflight", "probe"):
        raw = {k: v for k, v in ok_pt.items() if k != role}
        assert ("inputs.manifest", "input_missing") in _fails(
            checks.precheck(raw, out, command="pretrain")
        ), role
    # 기본값이면 새 파라미터는 정체에서 빠짐 · resume_every_tokens 는 cache_ignore
    tr = TrainParams.model_validate(C1.wsd_bundle(out, b, init)["params"])
    ident = checks.params_for_identity(tr)
    assert not {
        "checkpoints",
        "merge",
        "merge_k",
        "preflight",
        "probe",
        "resume_from",
        "resume_every_tokens",
    } & set(ident)
    tr2 = TrainParams.model_validate(
        {**C1.wsd_bundle(out, b, init)["params"], "resume_every_tokens": 64}
    )
    assert checks.params_for_identity(tr2) == ident


@pytest.mark.parametrize("prefix", [None, [5, 6]])
def test_assemble_file_equals_memory(tmp_path, prefix):
    """스트리밍 조립(파일·mmap)의 바이트·기록값 = 메모리 조립(C1·C2 의 assemble_phased)."""
    out = tmp_path / "o"
    main = C1._docs(3, 50, mean_len=20)
    ann = C1._docs(4, 14, mean_len=20)
    if prefix:
        main = [[*prefix, *d] for d in main]
        ann = [[*prefix, *d] for d in ann]
    b = C1.make_phased_binidx(out, main=main, anneal=ann, bos_prefix=prefix)
    mem = BX.assemble_phased(b, 7, 16, 3, prefix=prefix)
    f = tmp_path / "t.i32"
    fil = BX.assemble_phased_file(b, 7, 16, 3, prefix=prefix, path=f)
    want = array("i", mem["stream"])
    assert f.read_bytes() == want.tobytes() and fil["n_tokens"] == len(want)
    for k in (
        "steps_available",
        "anneal_start",
        "tokens_in",
        "tail",
        "order_sha256",
        "first_sha256",
        "prefix_inserted",
    ):
        assert fil[k] == mem[k], k
    assert list(fil["doc_starts"]) == list(mem["doc_starts"])
    strip = lambda ps: [{k: v for k, v in x.items() if k != "cover_end"} for x in ps]  # noqa: E731
    assert strip(fil["phases"]) == strip(mem["phases"])
    nof = BX.assemble_phased_file(b, 7, 16, 3, prefix=prefix, path=None)
    assert nof["order_sha256"] == mem["order_sha256"] and nof["first_sha256"] == mem["first_sha256"]


def _state_art(out: Path, meta: dict[str, Any], name: str, *, progress: bool = True) -> Path:
    def write(d: Path) -> None:
        (d / "state").mkdir()
        if progress:
            (d / "state" / "progress.json").write_text(json.dumps({"step": meta.get("step")}))
        (d / "state.json").write_text(json.dumps(meta))

    return FX.commit(
        out,
        tool="cpt",
        name=name,
        type_="cpt_train_state",
        params={"n": name},
        write=write,
        parents=[],
    )


def test_resume_same_rejects_tampered_state(tmp_path):
    """이어 학습 대조(edges.resume_same): 맞는 상태는 통과, 한 칸씩 바꾼 상태는 거부(장 수는 param_invalid)."""
    out = tmp_path / "o"
    b, init = C1._phased_world(out)
    ctrl = _ctrl(out, b, init)
    raw = series_bundle(out, b, init, "pretrain", "r", ctrl)["params"]
    p = TrainParams.model_validate(raw)
    plan0 = checks.precheck(raw, out, command="pretrain")
    a = plan0.schedule.anneal_start
    good = {
        "step": a - 1,
        "tokens_seen": (a - 1) * 32,
        "phase_at_end": "stable",
        "num_gpus": 1,
        "binidx": p.train.content_id,
        "init": p.init.content_id,
        "params_digest": SR.resume_digest(checks.params_for_identity(p)),
    }
    cases = {
        "good": (good, None),
        "digest": ({**good, "params_digest": "0" * 64}, "input_invalid"),
        "step": ({**good, "step": a - 2, "tokens_seen": (a - 2) * 32}, "input_invalid"),
        "binidx": ({**good, "binidx": "merkle:sha256:" + "1" * 64}, "input_invalid"),
        "phase": ({**good, "phase_at_end": "anneal"}, "input_invalid"),
        "gpus": ({**good, "num_gpus": 2}, "param_invalid"),
    }
    for tag, (meta, err) in cases.items():
        st = _state_art(out, meta, f"c3-state-{tag}")
        f = _fails(
            checks.precheck({**raw, "resume_from": FX.ref(out, st)}, out, command="pretrain")
        )
        got = {e for i, e in f if i == "edges.resume_same"}
        assert got == ({err} if err else set()), (tag, f)
    st = _state_art(out, good, "c3-state-noprog", progress=False)
    f = _fails(checks.precheck({**raw, "resume_from": FX.ref(out, st)}, out, command="pretrain"))
    assert ("edges.resume_same", "input_invalid") in f
    # 다른 run 의 params(정점 학습률을 바꿈)로 이으면 거부
    st = _state_art(out, good, "c3-state-lr")
    f = _fails(
        checks.precheck(
            {**raw, "lr_peak": 1e-3, "resume_from": FX.ref(out, st)}, out, command="pretrain"
        )
    )
    assert ("edges.resume_same", "input_invalid") in f


def test_partial_state_signature(tmp_path):
    """부분 산출 재개 상태: 서명이 다르거나 progress.json 이 없는(다 쓰지 않은) 상태는 이어 받지 않음."""
    root = tmp_path / "state"
    for step, sig, done in ((10, "A", True), (20, "B", True), (30, "A", False)):
        d = root / ST.STEP_DIR.format(step)
        d.mkdir(parents=True)
        if done:
            ST.write_progress(d, {"step": step, "sig": sig})
    hit = ST.latest_state(root, "A")
    assert hit is not None and hit[0] == 10
    assert ST.latest_state(root, "C") is None
    ST.prune(root, 1)
    assert [s for s, _ in ST.complete_states(root)] == [20]


# ───────────────────────────── B. CPU 묶음 ─────────────────────────────


def run_cmd(
    command: str,
    bundle: dict[str, Any],
    out: Path,
    run_dir: Path,
    *,
    path: str = "fsdp",
    env: dict[str, str] | None = None,
    precheck_only: bool = False,
) -> subprocess.CompletedProcess:
    pfile = run_dir / "params.json"
    run_dir.mkdir(parents=True, exist_ok=True)
    pfile.write_text(json.dumps(bundle), encoding="utf-8")
    e = {
        **os.environ,
        "PYTHONPATH": str(HERE.parent / "src"),
        "OMP_NUM_THREADS": "2",
        "CUDA_VISIBLE_DEVICES": "",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "CUBLAS_WORKSPACE_CONFIG": ":4096:8",
        "PMODEL_CPT_TEST_ENGINE_PATH": path,
        **(env or {}),
    }
    if not (env and "PMODEL_CPT_BREAK" in env):
        e.pop("PMODEL_CPT_BREAK", None)
    cmd = [
        str(KF.TRAIN_PY),
        "-P",
        str(DRIVER),
        command,
        "--params",
        str(pfile),
        "--out",
        str(out),
        "--run-dir",
        str(run_dir),
    ]
    if precheck_only:
        cmd.append("--precheck-only")
    return subprocess.run(
        cmd, env=e, cwd=str(out.parent), capture_output=True, text=True, timeout=1200, check=False
    )


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _weights(d: Path) -> dict[str, str]:
    return {f.name: _sha(f) for f in sorted(d.glob("*.safetensors"))}


@pytest.fixture(scope="module")
def c3_world(tmp_path_factory):
    if not HAS_HF:
        pytest.skip("train-hf 인터프리터 없음")
    w = tmp_path_factory.mktemp("c3_cpu")
    out = w / "output"
    out.mkdir()
    init = C1.real_init(w, out)
    line, sep = C1._init_line_sep(init)
    b = C1.make_phased_binidx(
        out,
        eos=sep,
        line=line,
        main=C1._docs(11, 120, eos=sep, mean_len=12),
        anneal=C1._docs(12, 30, eos=sep, mean_len=12),
    )
    refs = FX.model_refs(init, FX.probe_lines(), dtype="fp32", tmp=w / "probe-ref")  # eval 기준 점수와 같은 fp32(점검 ⑤b (ⅰ) — cpt.md §15.38)
    ctrl = _ctrl(out, b, init, refs=refs)
    _ctrl(out, b, init, gpus=2)
    return w, out, init, b, ctrl


def _fresh_root(w: Path, tag: str) -> Path:
    """같은 입력(content_id 같음)의 새 출력 루트 — 캐시 포인터·부분 산출이 섞이지 않게(재개 시험의 끊지 않은 대조와 따로)."""
    src = w / "output"
    dst = w / f"output-{tag}"
    if not dst.exists():
        dst.mkdir()
        for top in sorted(src.iterdir()):
            if top.name in ("_index", "_partial") or top.name.startswith("_tmp-"):
                continue
            if top.name != "cpt":
                shutil.copytree(top, dst / top.name, symlinks=True)
                continue
            for d in (
                top.iterdir()
            ):  # cpt 아래는 제어 입력 대역(c3-preflight)만 — 학습 산출은 루트마다 새로
                if d.name.startswith("c3-preflight"):
                    shutil.copytree(d, dst / "cpt" / d.name, symlinks=True)
    return dst


def _in(root: Path, art: Path) -> Path:
    """원래 출력 루트의 산출 경로 → 복사한 루트의 같은 산출."""
    return root / art.relative_to(art.parents[2])


def _ctrl_in(root: Path, w: Path, gpus: int = 1) -> dict[str, Any]:
    name = "c3-preflight" if gpus == 1 else f"c3-preflight-g{gpus}"
    return {
        "preflight": FX.ref(root, FX.art_dir(root / "cpt" / name)),
        "probe": FX.ref(root, FX.art_dir(root / "eval" / "c3-probe")),
    }


def _ok(r: subprocess.CompletedProcess) -> None:
    assert r.returncode == 0, r.stderr[-6000:] + r.stdout[-2000:]


def _status(run_dir: Path) -> dict[str, Any]:
    return json.loads((run_dir / "status.json").read_text())


@pytest.fixture(scope="module", params=["single", "fsdp"])
def chain(request, c3_world):
    """끊지 않은 pretrain(A) · stable(B) · B 의 상태에서 이은 pretrain(C) — 경로마다."""
    w, out, init, b, ctrl = c3_world
    path = request.param
    root = _fresh_root(w, f"chain-{path}")
    b, init, ctrl = _in(root, b), _in(root, init), _ctrl_in(root, w)
    runs = w / f"runs-{path}"
    ra = run_cmd(
        "pretrain", series_bundle(root, b, init, "pretrain", "a", ctrl), root, runs / "a", path=path
    )
    _ok(ra)
    rb = run_cmd(
        "stable", series_bundle(root, b, init, "stable", "b", ctrl), root, runs / "b", path=path
    )
    _ok(rb)
    sa, sb = _status(runs / "a"), _status(runs / "b")
    st = root / sb["train_state"]
    rc = run_cmd(
        "pretrain",
        series_bundle(root, b, init, "pretrain", "c", ctrl, resume_from=FX.ref(root, st)),
        root,
        runs / "c",
        path=path,
    )
    _ok(rc)
    return root, runs, sa, sb, _status(runs / "c"), path


@needs_hf
@pytest.mark.slow
def test_stable_then_resume_equals_uninterrupted(chain):
    root, runs, sa, sb, sc, path = chain
    fa, fc = root / sa["final"], root / sc["final"]
    assert _weights(fa / "model") == _weights(fc / "model"), path
    assert _sha(root / sa["trace"] / "trace.jsonl") == _sha(root / sc["trace"] / "trace.jsonl")
    ser = lambda s: json.loads((root / s["points"] / "series.json").read_text())["points"]  # noqa: E731
    assert ser(sb) + ser(sc) == ser(sa)
    for pt in ser(sa):
        src = root / (sb if pt["step"] < ser(sc)[0]["step"] else sc)["points"]
        assert _weights(
            root / sa["points"] / "points" / str(pt["tokens_seen"]) / "model"
        ) == _weights(src / "points" / str(pt["tokens_seen"]) / "model"), pt
    assert _weights(root / sa["merged"] / "model") == _weights(root / sc["merged"] / "model")
    meta = json.loads((root / sb["train_state"] / "state.json").read_text())
    assert meta["phase_at_end"] == "stable" and meta["format"] == (
        "torch_save" if path == "single" else "dcp"
    )
    # 단독 재검사(cli postcheck)도 통과 · 부분 산출 폴더는 commit 뒤 지워짐
    for s in (sa, sb, sc):
        for role, rel in s.items():
            if (
                role in ("cached", "seconds", "state_", "error_type", "exit_code")
                or not isinstance(rel, str)
                or "/" not in rel
            ):
                continue
            r = subprocess.run(
                [str(KF.TRAIN_PY), "-P", "-m", "pmodel_cpt", "postcheck", str(root / rel)],
                env={**os.environ, "PYTHONPATH": str(HERE.parent / "src")},
                capture_output=True,
                text=True,
                check=False,
            )
            assert r.returncode == 0, (role, r.stdout[-3000:])
    assert not any((root / "_partial").glob("*/state")) if (root / "_partial").exists() else True


@needs_hf
@pytest.mark.slow
def test_merged_is_fp32_mean_of_points(chain, tmp_path):
    """병합본의 모든 텐서 = 병합 지점 bf16 가중치를 fp32 로 더해 k 로 나눈 뒤 bf16(독립 셈 — train-hf 하위 프로세스).
    음성 대조: 첫 텐서를 바꾼 사본은 cpt.merge_recompute 가 잡음."""
    root, runs, sa, _sb, _sc, _path = chain
    meta = json.loads((root / sa["merged"] / "checkpoint.json").read_text())
    pts = root / sa["points"] / "points"
    members = [
        str(pts / str(s * 32) / "model" / "model.safetensors")
        for s in meta["merge"]["member_steps"]
    ]
    bad = tmp_path / "merged"
    shutil.copytree(root / sa["merged"], bad)
    script = tmp_path / "mean.py"
    script.write_text(
        """import json, sys, torch
from safetensors.torch import load_file, save_file
got_p, bad_p, members = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
got = load_file(got_p)
ws = [load_file(m) for m in members]
bad = []
for k, v in got.items():
    acc = ws[0][k].float()
    for x in ws[1:]:
        acc = acc + x[k].float()
    if not torch.equal(v, (acc / len(ws)).to(torch.bfloat16)):
        bad.append(k)
t = load_file(bad_p)
k0 = sorted(t)[0]
t[k0] = t[k0] + 1
save_file(t, bad_p, metadata={"format": "pt"})
print(json.dumps({"tensors": len(got), "mismatch": bad, "k": len(ws)}))
"""
    )
    r = subprocess.run(
        [
            str(KF.TRAIN_PY),
            "-I",
            str(script),
            str(root / sa["merged"] / "model" / "model.safetensors"),
            str(bad / "model" / "model.safetensors"),
            json.dumps(members),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-3000:]
    res = json.loads(r.stdout.strip().splitlines()[-1])
    assert res["mismatch"] == [] and res["tensors"] > 0 and res["k"] == len(members) == 3, res
    p = TrainParams.model_validate(json.loads((runs / "a" / "params.json").read_text())["params"])
    b = next(root.glob("mix/blend/*/"))
    probe = tmp_path / "probe.py"
    probe.write_text(
        """import json, sys
from pathlib import Path
from pmodel_cpt import checks
from pmodel_cpt.params import TrainParams
p = TrainParams.model_validate(json.loads(sys.argv[1]))
print(json.dumps(checks.merge_recompute_problems(Path(sys.argv[2]), p, "pretrain", Path(sys.argv[3]), Path(sys.argv[4])), ensure_ascii=False))
"""
    )
    outs = {}
    for tag, d in (("good", root / sa["merged"]), ("bad", bad)):
        r = subprocess.run(
            [
                str(KF.TRAIN_PY),
                "-P",
                str(probe),
                p.model_dump_json(),
                str(d),
                str(b),
                str(root / sa["points"]),
            ],
            env={**os.environ, "PYTHONPATH": str(HERE.parent / "src")},
            capture_output=True,
            text=True,
            check=False,
        )
        assert r.returncode == 0, r.stderr[-3000:]
        outs[tag] = json.loads(r.stdout.strip().splitlines()[-1])
    assert outs["good"] == [], outs["good"]
    assert any("첫 텐서" in x for x in outs["bad"]), outs["bad"]


@needs_hf
@pytest.mark.slow
@pytest.mark.parametrize("path,gpus", [("single", 1), ("fsdp", 1), ("fsdp_n", 2)])
def test_kill_and_resume_equals_uninterrupted(c3_world, path, gpus):
    """일부러 죽였다가(SIGKILL — 상태를 쓴 직후) 같은 명령을 다시 돌리면 끊지 않은 run 과 같은 산출(v1 16.6 GPU-h 사고 — §15.7 재개 동일성)."""
    w, _out, init, b, ctrl = c3_world
    over = {"num_gpus": gpus, "gpus": gpus, "resume_every_tokens": 10 * 32}
    ref_root = _fresh_root(w, f"kill-ref-{path}")
    rr = w / f"runs-kill-ref-{path}"
    bd_ref = series_bundle(
        ref_root,
        _in(ref_root, b),
        _in(ref_root, init),
        "pretrain",
        "k",
        _ctrl_in(ref_root, w, gpus),
        **over,
    )
    _ok(run_cmd("pretrain", bd_ref, ref_root, rr, path=path))
    root = _fresh_root(w, f"kill-{path}")
    rk = w / f"runs-kill-{path}"
    bd = series_bundle(
        root, _in(root, b), _in(root, init), "pretrain", "k", _ctrl_in(root, w, gpus), **over
    )
    r1 = run_cmd(
        "pretrain", bd, root, rk / "1", path=path, env={"PMODEL_CPT_BREAK": "kill_after_state:20"}
    )
    assert r1.returncode != 0 and not (rk / "1" / "status.json").exists(), r1.stdout[-2000:]
    states = sorted(p.name for p in root.glob("_partial/*/state/step-*"))
    assert states == ["step-000000010", "step-000000020"], states
    assert any(root.glob("_partial/*/points/*/model"))  # 죽기 전 내보낸 지점도 남음
    r2 = run_cmd("pretrain", bd, root, rk / "2", path=path)
    _ok(r2)
    s_ref, s2 = _status(rr), _status(rk / "2")
    res = json.loads((root / s2["trace"] / "logs" / "resume.json").read_text())
    assert res["restarted_at_step"] == 20, res  # C4: 끊긴 같은 run 의 재시작 걸음(옛 이름 resumed_from_step — cpt.md §15.22 ③)
    tr_ref = (ref_root / s_ref["trace"] / "trace.jsonl").read_text()
    tr2 = (root / s2["trace"] / "trace.jsonl").read_text()
    if gpus == 1:  # 한 장·한 순위 — 바이트 같음(§15.7)
        assert tr2 == tr_ref
        for role in ("final", "merged"):
            assert _weights(root / s2[role] / "model") == _weights(
                ref_root / s_ref[role] / "model"
            ), role
    else:  # 여러 순위 — 손실 곡선 허용오차(§13.5)
        la = [json.loads(x)["loss"] for x in tr_ref.splitlines()]
        lb = [json.loads(x)["loss"] for x in tr2.splitlines()]
        assert len(la) == len(lb) and all(
            abs(x - y) <= 1e-5 * max(1.0, abs(x)) for x, y in zip(la, lb, strict=True)
        )
    m = json.loads((root / s2["final"] / "manifest.json").read_text())
    assert m["resumed_from"]  # 재개한 run 표시(정체 밖)
    if gpus == 1:  # 재개 표시·만든 시각 등은 정체 밖 — content_id 가 같음
        m_ref = json.loads((ref_root / s_ref["final"] / "manifest.json").read_text())
        assert m["content_id"] == m_ref["content_id"]
    assert not (root / "_partial").exists() or not any((root / "_partial").iterdir())
    # 죽은 run 의 찌꺼기(학습 열 파일·분할 자리·빈 쓰기 자리)가 출력 루트 `_tmp-` 로 남지 않음(데이터 검증 C3 ⑧)
    assert not list(root.glob("_tmp-*")), sorted(x.name for x in root.glob("_tmp-*"))


@needs_hf
@pytest.mark.slow
def test_drop_eos_refused_and_rewarm_refused(c3_world, chain):
    w, _out, init, b, ctrl = c3_world
    root = _fresh_root(w, "eos")
    gen = init / "model" / "generation_config.json"
    b, init, ctrl = _in(root, b), _in(root, init), _ctrl_in(root, w)
    assert gen.is_file() and json.loads(gen.read_text()).get("eos_token_id") is not None, (
        "init 에 끝 토큰 생성 설정이 있어야 음성 대조가 뜻이 있음"
    )
    rd = w / "runs-eos"
    r = run_cmd(
        "pretrain",
        series_bundle(root, b, init, "pretrain", "e", ctrl, limit=4),
        root,
        rd,
        env={"PMODEL_CPT_BREAK": "drop_eos"},
    )
    assert r.returncode == 1, r.stderr[-3000:]
    st = json.loads((rd / "status.sample.json").read_text())
    assert st["error_type"] == "postcheck_failed" and "checkpoint.eos_preserved" in st["message"], st[
        "message"
    ][:500]
    # 재가열 거부 유지 — 바닥까지 내린 final(phase_at_end = anneal)에서 pretrain 을 처음부터(예열) → rewarm_forbidden
    croot, _runs, sa, _sb, _sc, _path = chain
    fin = croot / sa["final"]
    r2 = run_cmd(
        "pretrain",
        series_bundle(croot, _in(croot, b), fin, "pretrain", "rw", _ctrl_in(croot, w)),
        croot,
        w / "runs-rewarm",
        precheck_only=True,
    )
    assert r2.returncode == 2 and "rewarm_forbidden" in r2.stderr, r2.stderr[-2000:]
