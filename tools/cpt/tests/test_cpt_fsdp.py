# SPDX-License-Identifier: Apache-2.0
"""cpt 분할 학습(FSDP2, num_gpus ≥ 2) 시험 — docs/tools/cpt.md §13. 작은 가짜 모델(수만 매개변수)만 쓴다. 실데이터·실모델 없음.

세 묶음
  A 빠른 묶음(workspace 환경, torch 없음): 파라미터·정체(params 해시)·메모리 식·시작 전 검사.
  B CPU gloo 묶음(train-hf 인터프리터 하위 프로세스, 순위 2~3 개): 손실 곡선 동등·저장 이름·모양·순위 0 만 쓰기·실패 정리·부모 죽음 정리·음성 대조.
  C GPU 묶음: 한 장 FSDP 와 지금 경로(GPU 1번 — 0번은 외부 서비스가 씀)의 동등. 실제 2장 시험은 PMODEL_CPT_TEST_2GPU=1 일 때만(이 기계에서는 돌리지 않음).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import tomllib
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))
sys.path.insert(0, str(HERE.parent / "src"))

import ckpt_fx as KF  # noqa: E402
import cpt_fx as FX  # noqa: E402
from pmodel_cpt import checks  # noqa: E402
from pmodel_cpt._vendor import manifest as M  # noqa: E402
from pmodel_cpt.params import ADDED_PARAMS_OMIT_IF_DEFAULT, TrainParams  # noqa: E402
from pydantic import ValidationError  # noqa: E402

SRC = HERE.parent / "src"
DRIVER = HERE / "fsdp_driver.py"
LINE = "sha256:" + "ab" * 32
EOS = 257


# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────


def _params(out: Path, **over: Any) -> dict[str, Any]:
    reg, blk = FX.make_registry(out), FX.make_blocklist(out)
    b = FX.make_binidx(
        out,
        registry=reg,
        blocklist=blk,
        tokenizer_line=LINE,
        eos=EOS,
        vocab=258,
        datasets={"d": FX.synth_docs(1, 20, vocab=258, eos=EOS, mean_len=100)},
    )
    init = FX.make_fake_checkpoint(out, line=LINE)
    p = FX.cpt_bundle(out, b, init, micro_batch=over.pop("micro_batch", 4))["params"]
    p.update(over)
    return p


def test_added_params_default_keeps_identity(tmp_path):
    """기본값(num_gpus=1·activation_checkpointing=false)이면 params 해시 입력이 옛 모양 그대로 — [compat] 근거."""
    raw = _params(tmp_path / "o")
    p = TrainParams.model_validate(raw)
    assert p.num_gpus == 1 and p.activation_checkpointing is False
    ident = checks.params_for_identity(p)
    assert not set(ADDED_PARAMS_OMIT_IF_DEFAULT) & set(ident)
    # headroom_share(D2-0429)는 cache_ignore — 옛 모양에 없던 칸이지만 정체에 들지 않으므로 log_level 처럼 빠짐
    old = {
        k: v
        for k, v in p.model_dump(mode="json").items()
        if k not in ("log_level", "headroom_share", "resume_every_tokens", "forgetting_alarm", "domain_alarm", "gpus", "gpu_memory_gb")  # cache_ignore(C3 재개 간격·C5 학습 중 경보 둘·R-M1 장비 선언 둘 포함 — gpu_peak_tflops 는 §15.30 ② 부터 정체 안·기본 null 이면 빠짐)
    }
    for k in ADDED_PARAMS_OMIT_IF_DEFAULT:
        old.pop(k)
    old["schedule"] = raw["schedule"]  # 판 3(cpt.md §15.12): schedule 새 칸(lr_peak 선택·warmup_*)은 준 것만 — tiny 일정 9칸 그대로
    assert ident == old  # 판 변경 전의 모양(로그 수준·여유 몫만 빠진 모든 칸)
    assert checks.resolved_body(p, "final")["params"] == old
    # 기본값을 명시해도 같은 정체
    q = TrainParams.model_validate({**raw, "num_gpus": 1, "activation_checkpointing": False})
    assert M.params_hash(checks.params_for_identity(q)) == M.params_hash(ident)
    # 기본값 밖이면 정체가 달라진다(옛 산출물 재사용 방지)
    for over in ({"num_gpus": 2, "gpus": 2}, {"activation_checkpointing": True}):
        r = TrainParams.model_validate({**raw, **over})
        assert M.params_hash(checks.params_for_identity(r)) != M.params_hash(ident), over
        assert set(over) - {"gpus"} <= set(checks.params_for_identity(r))


def test_num_gpus_validation(tmp_path):
    raw = _params(tmp_path / "o", micro_batch=3)  # 한 걸음 3 시퀀스(micro_batch 3 × grad_accum 1)
    ok = TrainParams.model_validate({**raw, "num_gpus": 3, "gpus": 3})
    assert ok.num_gpus == 3
    with pytest.raises(ValidationError, match="나누어떨어지지"):
        TrainParams.model_validate({**raw, "num_gpus": 2, "gpus": 2})
    with pytest.raises(ValidationError, match="gpus"):
        TrainParams.model_validate({**raw, "num_gpus": 3, "gpus": 2})
    with pytest.raises(ValidationError):
        TrainParams.model_validate({**raw, "num_gpus": 0})
    with pytest.raises(ValidationError):  # extra = forbid 는 그대로
        TrainParams.model_validate({**raw, "num_gpu": 2})
    plan = checks.precheck({**raw, "num_gpus": 2, "gpus": 2}, tmp_path / "o")
    assert ("params.schema", "param_invalid") in {(f.item, f.error) for f in plan.failures}


def test_memory_formula_single_gpu_is_the_old_formula():
    kw = {"params": 8_190_000_000, "vocab": 151_936, "hidden": 4096, "layers": 36}
    for seq, mb in ((512, 8), (4096, 1), (2048, 2)):
        old = (
            kw["params"] * 16
            + seq * mb * kw["vocab"] * 4 * 3
            + seq * mb * kw["hidden"] * kw["layers"] * 34
        )
        assert checks.memory_estimate_bytes(seq_len=seq, micro_batch=mb, **kw) == old
        assert checks.memory_estimate_bytes(seq_len=seq, micro_batch=mb, num_gpus=1, **kw) == old


def test_memory_formula_sharded_terms():
    """장당 = 분할 상태(×16 ÷ num_gpus) + 모은 매개변수 순간 몫 + 로짓 + 활성값 — 항마다 손 계산과 같음(cpt.md §13.3)."""
    n_par, voc, hid, lay, seq, mb = 8_190_000_000, 151_936, 4096, 36, 4096, 1
    kw = {
        "params": n_par,
        "vocab": voc,
        "hidden": hid,
        "layers": lay,
        "seq_len": seq,
        "micro_batch": mb,
    }
    root = voc * hid * 2  # 안 묶인 임베딩 + lm_head
    layer = (n_par - root) // lay
    logits = seq * mb * voc * 4 * 3
    acts = seq * mb * hid * lay * 34
    two = checks.memory_estimate_bytes(num_gpus=2, tie_embeddings=False, **kw)
    assert two == n_par * 16 // 2 + (root + 2 * layer) * (2 + 4) + logits + acts
    fp32 = checks.memory_estimate_bytes(num_gpus=2, tie_embeddings=False, bf16=False, **kw)
    assert fp32 - two == (root + 2 * layer) * 2  # 모은 가중치가 2 → 4 바이트
    tied = checks.memory_estimate_bytes(num_gpus=2, tie_embeddings=True, **kw)
    assert tied < two  # 묶이면 뿌리 묶음이 절반
    ck = checks.memory_estimate_bytes(
        num_gpus=2, activation_checkpointing=True, tie_embeddings=False, **kw
    )
    assert two - ck == acts - (seq * mb * hid * lay * 2 + seq * mb * hid * 34)  # 활성값 항만 바뀜
    one_ck = checks.memory_estimate_bytes(activation_checkpointing=True, **kw)
    assert one_ck == n_par * 16 + logits + seq * mb * hid * lay * 2 + seq * mb * hid * 34
    # 장이 늘수록 줄어든다
    sizes = [checks.memory_estimate_bytes(num_gpus=n, **kw) for n in (1, 2, 4, 8)]
    assert sizes == sorted(sizes, reverse=True) and len(set(sizes)) == 4


def test_precheck_memory_is_per_gpu_not_total(tmp_path):
    """12B 급 init: 한 장 80GB 로는 거부, 장비가 허락하면 num_gpus 로 분할해 통과 — 판정은 장당 추정."""
    out = tmp_path / "o"
    raw = _params(out, micro_batch=8)
    init_dir = next(out.glob("ckpt/fake-init/*/"))
    cfg = json.loads((init_dir / "model" / "config.json").read_text())
    cfg.update(hidden_size=5120, num_hidden_layers=40, vocab_size=262_144, tie_word_embeddings=True)
    cfg["max_position_embeddings"] = 8192
    (init_dir / "model" / "config.json").write_text(json.dumps(cfg))
    meta = json.loads((init_dir / "checkpoint.json").read_text())
    meta["params"] = 12_000_000_000
    (init_dir / "checkpoint.json").write_text(json.dumps(meta))

    def fails(**over: Any) -> set[tuple[str, str]]:
        p = {**raw, **over}
        p["schedule"] = {**p["schedule"], "seq_len": 64}
        plan = checks.precheck(p, out)
        return {(f.item, f.error) for f in plan.failures}

    bad = ("env.memory_estimate", "gpu_memory_insufficient")
    assert bad in fails(gpu_memory_gb=80)  # 12B × 16 = 192GB
    assert bad in fails(gpu_memory_gb=80, gpus=2, num_gpus=2)  # 96GB + 여유 > 72GB
    assert bad not in fails(
        gpu_memory_gb=141, gpus=2, num_gpus=2
    )  # H200 141GB 두 장 — 96GB 몫 + 모음 ≤ 126.9GB


def test_toolspec_lists_new_params():
    t = tomllib.loads((HERE.parent / "tool.toml").read_text(encoding="utf-8"))
    assert t["parameters"]["num_gpus"]["default"] == 1
    assert t["parameters"]["activation_checkpointing"]["default"] is False
    assert t["compat"]["compatible_from"] == 1 and t["tool"]["contract_version"] == 4  # 판 4(§15.33 — C-cb) — 판 1 산출 호환 유지


# ───────────────────────────── B. CPU gloo 묶음 ─────────────────────────────

HAS_HF = KF.TRAIN_PY.exists()
needs_hf = pytest.mark.skipif(
    not HAS_HF, reason="train-hf 인터프리터 없음 — 분할 학습 하위 프로세스 시험 불가"
)
RTOL = 2e-3  # 손실 곡선 허용오차(상대) — 순위 수가 달라 줄이는 순서가 다름(FSDP 는 바이트 결정성 대신 허용오차 동등, cpt.md §13.4)


def _drive(work: Path, **kw: Any) -> dict[str, Any]:
    """하위 프로세스(train-hf)로 구동기를 돌려 결과 JSON 을 받는다. 작업 디렉터리·src 는 시험이 정함."""
    work.mkdir(parents=True, exist_ok=True)
    a = {
        "work": str(work / "run"),
        "init": str(work / "init"),
        "seq_len": 16,
        "micro_batch": 2,
        "grad_accum": 2,
        "steps": 8,
        "dtype": "bf16",
        "mode": "fsdp",
        "world": 2,
        "device": "cpu",
        **kw,
    }
    src = Path(a.pop("src", SRC))
    env = {
        **os.environ,
        "PYTHONPATH": str(src),
        "OMP_NUM_THREADS": "4",
        "CUDA_VISIBLE_DEVICES": a.pop("cuda", ""),
        "HF_HUB_OFFLINE": "1",
    }
    r = subprocess.run(
        [str(KF.TRAIN_PY), "-P", str(DRIVER), json.dumps(a)],
        env=env,
        cwd=work,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    if r.returncode != 0:
        raise AssertionError(f"구동기 실패({r.returncode}): {r.stderr[-12000:]}")
    return json.loads(r.stdout.strip().splitlines()[-1])


def _loss(res: dict[str, Any]) -> list[float]:
    return [t["loss"] for t in res["res"]["trace"]]


def _close(a: list[float], b: list[float], rtol: float = RTOL) -> bool:
    return len(a) == len(b) and all(
        abs(x - y) <= rtol * max(abs(x), abs(y)) for x, y in zip(a, b, strict=True)
    )


_SHOW = r"""
import json, sys
from safetensors import safe_open
out = {}
for d in sys.argv[1:]:
    with safe_open(d + "/model.safetensors", "pt") as f:
        out[d] = {k: [list(f.get_slice(k).get_shape()), f.get_slice(k).get_dtype()] for k in f.keys()}
print(json.dumps(out))
"""


def _tensors(*dirs: Path) -> list[dict[str, Any]]:
    r = subprocess.run(
        [str(KF.TRAIN_PY), "-P", "-c", _SHOW, *map(str, dirs)],
        capture_output=True,
        text=True,
        check=True,
        cwd=dirs[0],
    )
    got = json.loads(r.stdout)
    return [got[str(d)] for d in dirs]


def _same_layout(a: Path, b: Path) -> None:
    """저장 이름·모양·dtype·파일 목록·config 가 같다(내용 바이트는 허용오차 동등이라 대조 밖)."""
    assert sorted(p.name for p in a.iterdir()) == sorted(p.name for p in b.iterdir())
    for n in ("config.json", "generation_config.json"):
        assert (a / n).read_bytes() == (b / n).read_bytes(), n
    ta, tb = _tensors(a, b)
    assert ta == tb and ta
    assert {v[1] for v in ta.values()} == {"BF16"}


@pytest.fixture(scope="module")
def pair(tmp_path_factory):
    """같은 init·같은 데이터로 FSDP 한 순위(기준)와 두 순위."""
    if not HAS_HF:
        pytest.skip("train-hf 인터프리터 없음")
    w = tmp_path_factory.mktemp("fsdp_pair")
    (w / "one").mkdir()
    (w / "two").mkdir()
    one = _drive(w / "one", world=1, init=str(w / "init"))
    two = _drive(w / "two", world=2, init=str(w / "init"))
    return w, one, two


@needs_hf
def test_world2_matches_world1_loss_curve_and_layout(pair):
    w, one, two = pair
    l1, l2 = _loss(one), _loss(two)
    assert _close(l1, l2), (l1, l2)
    assert l1[-1] < l1[0] - 0.15  # 배우고 있다 — 곡선 비교가 의미 있는 시험
    g1 = [t["grad_norm"] for t in one["res"]["trace"]]
    g2 = [t["grad_norm"] for t in two["res"]["trace"]]
    assert _close(g1, g2, 1e-2)
    # 한 걸음 토큰 수·학습률·스텝은 순위 수와 무관
    assert [(t["step"], t["tokens"], t["lr"]) for t in one["res"]["trace"]] == [
        (t["step"], t["tokens"], t["lr"]) for t in two["res"]["trace"]
    ]
    assert two["res"]["trace"][-1]["tokens"] == 8 * 4 * 16
    _same_layout(w / "one" / "run" / "model", w / "two" / "run" / "model")
    assert two["files"] == one["files"]
    assert two["res"]["determinism"]["single_device"] is False
    assert two["res"]["determinism"]["ok"] is False and one["res"]["determinism"]["single_device"]
    # 임시 자리(토큰 파일·순위 결과)는 호출자 몫 — 순위 0 의 결과 파일이 있고 순위 1 의 오류 파일은 없음
    scratch = w / "two" / "run" / "scratch"
    assert (scratch / "result.json").is_file() and not list(scratch.glob("err_rank*.json"))


@needs_hf
@pytest.mark.slow
def test_fp32_policy_and_checkpointing_equal(tmp_path):
    base = _drive(tmp_path / "a", world=1, dtype="fp32", init=str(tmp_path / "init"))
    two = _drive(tmp_path / "b", world=2, dtype="fp32", init=str(tmp_path / "init"))
    ac = _drive(tmp_path / "c", world=2, dtype="bf16", ac=True, init=str(tmp_path / "init"))
    ref = _drive(tmp_path / "d", world=1, dtype="bf16", init=str(tmp_path / "init"))
    assert _close(_loss(base), _loss(two), 1e-4)  # fp32 는 거의 비트 동등
    assert _close(_loss(ref), _loss(ac))  # 활성값 체크포인팅은 같은 값을 다시 계산할 뿐


@needs_hf
@pytest.mark.slow
@pytest.mark.parametrize("world", [2, 3])
def test_uneven_micro_batch_split_is_exact(tmp_path, world):
    """micro_batch 2 × grad_accum 3 = 한 걸음 6 시퀀스 — 순위 몫(3 또는 2)이 micro_batch 로 안 나뉘어도(가중 평균) 손실이 같다."""
    kw = {"micro_batch": 2, "grad_accum": 3, "dtype": "fp32", "init": str(tmp_path / "init")}
    one = _drive(tmp_path / "a", world=1, **kw)
    many = _drive(tmp_path / "b", world=world, **kw)
    assert _close(_loss(one), _loss(many), 1e-4), (_loss(one), _loss(many))


@needs_hf
@pytest.mark.slow
@pytest.mark.parametrize("arch", ["gemma4", "gemma4_wrap"])
def test_gemma4_shape_buffers_softcap_tied(tmp_path, arch):
    """gemma4 꼴(저장 버퍼 layer_scalar·층별 임베딩·로짓 소프트캡·묶인 임베딩)도 한 순위와 곡선이 같고 저장 이름이 같다.
    gemma4_wrap = 비전 타워가 붙은 다중모달 래퍼 — 글자만 학습하면 타워가 한 번도 안 불려도(FSDP 묶음이 안 쓰임) 학습·저장이 된다."""
    kw = {"arch": arch, "ac": True, "init": str(tmp_path / "init")}
    one = _drive(tmp_path / "a", world=1, **kw)
    two = _drive(tmp_path / "b", world=2, **kw)
    assert _close(_loss(one), _loss(two), 5e-3), (_loss(one), _loss(two))
    _same_layout(tmp_path / "a" / "run" / "model", tmp_path / "b" / "run" / "model")
    names = _tensors(tmp_path / "b" / "run" / "model")[0]
    assert any(k.endswith("layer_scalar") for k in names)
    assert arch != "gemma4_wrap" or any(
        "vision" in k for k in names
    )  # 안 쓰인 타워 가중치도 그대로 저장


@needs_hf
@pytest.mark.slow
def test_untied_embeddings(tmp_path):
    kw = {"tie": False, "init": str(tmp_path / "init")}
    one = _drive(tmp_path / "a", world=1, **kw)
    two = _drive(tmp_path / "b", world=2, **kw)
    assert _close(_loss(one), _loss(two))
    assert "lm_head.weight" in _tensors(tmp_path / "b" / "run" / "model")[0]


@needs_hf
@pytest.mark.slow
@pytest.mark.skipif(shutil.which("strace") is None, reason="strace 없음 — 쓰기 주체 추적 불가")
def test_only_rank0_writes_model_files(tmp_path):
    """실제로 가중치 폴더에 쓰는 프로세스를 추적(strace -f): 순위 0 만 모델 폴더에 파일을 만든다."""
    log = tmp_path / "strace.log"
    a = {
        "work": str(tmp_path / "run"),
        "init": str(tmp_path / "init"),
        "seq_len": 16,
        "micro_batch": 2,
        "grad_accum": 2,
        "steps": 3,
        "dtype": "bf16",
        "mode": "fsdp",
        "world": 2,
        "device": "cpu",
    }
    env = {**os.environ, "PYTHONPATH": str(SRC), "OMP_NUM_THREADS": "2", "CUDA_VISIBLE_DEVICES": ""}
    r = subprocess.run(
        [
            "strace",
            "-f",
            "-v",
            "-s",
            "2000",
            "-e",
            "trace=execve,openat,mkdir,rename,renameat,renameat2",
            "-o",
            str(log),
            str(KF.TRAIN_PY),
            "-P",
            str(DRIVER),
            json.dumps(a),
        ],
        env=env,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=900,
        check=False,
    )
    if r.returncode != 0 and "ptrace" in r.stderr:
        pytest.skip(f"strace 를 쓸 수 없음: {r.stderr[:200]}")
    assert r.returncode == 0, r.stderr[-2000:]
    rank_of: dict[str, int] = {}
    writers: dict[int, set[str]] = {0: set(), 1: set()}
    text = log.read_text(encoding="utf-8", errors="replace")
    for line in text.splitlines():
        pid, _, rest = line.partition(" ")
        if "execve(" in rest and "pmodel_cpt.engines.fsdp" in rest:
            m = re.search(r'"RANK=(\d)"', rest)
            if m:
                rank_of[pid] = int(m.group(1))
    assert sorted(rank_of.values()) == [0, 1], rank_of
    model_dir = str(tmp_path / "run" / "model")
    for line in text.splitlines():
        pid, _, rest = line.partition(" ")
        if (
            pid in rank_of
            and model_dir in rest
            and re.search(r"openat|mkdir|rename", rest)
            and ("O_WRONLY" in rest or "O_CREAT" in rest or rest.startswith(("mkdir", "rename")))
        ):
            writers[rank_of[pid]].add(rest[:80])
    assert writers[0], "순위 0 이 모델 폴더에 쓰지 않음 — 추적이 빗나갔거나 저장을 안 함"
    assert not writers[1], writers[1]


@needs_hf
@pytest.mark.slow
def test_rank_failure_is_reported_and_cleans_up(tmp_path):
    """한 순위만 죽으면(어휘 밖 토큰) 나머지를 정리하고 원인(그 순위의 오류)을 앞에 적어 실패 — 멈춰 서 있지 않음."""
    t0 = time.monotonic()
    with pytest.raises(AssertionError) as e:
        _drive(tmp_path, world=2, bad_token_rank1=True, init=str(tmp_path / "init"))
    assert time.monotonic() - t0 < 120
    msg = str(e.value)
    assert "분할 학습 순위 프로세스 실패" in msg and "IndexError" in msg
    assert msg.index("IndexError") < msg.find("Connection closed") or "Connection closed" not in msg
    time.sleep(0.5)
    left = subprocess.run(
        ["pgrep", "-f", str(tmp_path / "run" / "scratch")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert left.stdout.strip() == "", left.stdout  # 순위 프로세스가 남지 않음


@needs_hf
@pytest.mark.slow
def test_children_die_with_parent(tmp_path):
    """부모(도구 프로세스)가 SIGKILL 로 죽으면 순위 프로세스도 같이 죽는다 — GPU 를 쥔 고아를 남기지 않음(PR_SET_PDEATHSIG)."""
    a = {
        "work": str(tmp_path / "run"),
        "init": str(tmp_path / "init"),
        "seq_len": 16,
        "micro_batch": 2,
        "grad_accum": 2,
        "steps": 4000,
        "dtype": "bf16",
        "mode": "fsdp",
        "world": 2,
        "device": "cpu",
    }
    env = {**os.environ, "PYTHONPATH": str(SRC), "OMP_NUM_THREADS": "2", "CUDA_VISIBLE_DEVICES": ""}
    parent = subprocess.Popen(
        [str(KF.TRAIN_PY), "-P", str(DRIVER), json.dumps(a)],
        env=env,
        cwd=tmp_path,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    key = str(tmp_path / "run" / "scratch")
    try:
        t_end = time.monotonic() + 120
        pids: list[str] = []
        while time.monotonic() < t_end and len(pids) < 2:
            time.sleep(0.5)
            out = subprocess.run(
                ["pgrep", "-f", key], capture_output=True, text=True, check=False
            ).stdout
            pids = out.split()
        assert len(pids) == 2, "순위 프로세스 둘이 뜨지 않음"
        time.sleep(3)  # 학습 중
        os.kill(parent.pid, signal.SIGKILL)
        parent.wait(timeout=30)
        gone = False
        for _ in range(60):
            time.sleep(0.5)
            if not subprocess.run(
                ["pgrep", "-f", key], capture_output=True, text=True, check=False
            ).stdout.strip():
                gone = True
                break
        assert gone, "부모가 죽었는데 순위 프로세스가 남음"
    finally:
        if parent.poll() is None:
            parent.kill()
        subprocess.run(["pkill", "-9", "-f", key], check=False)


@needs_hf
@pytest.mark.slow
def test_negative_control_wrong_split_is_caught(tmp_path):
    """음성 대조 — 순위 1 이 순위 0 과 같은 시퀀스를 보도록 도구 사본을 깨뜨리면 손실 곡선 동등 검사가 실패해야 한다."""
    broken = tmp_path / "src"
    shutil.copytree(SRC, broken, ignore=shutil.ignore_patterns("__pycache__"))
    f = broken / "pmodel_cpt" / "engines" / "fsdp.py"
    s = f.read_text(encoding="utf-8")
    old = "mine = tokens[s - 1, rank * local : (rank + 1) * local]"
    assert old in s
    f.write_text(s.replace(old, "mine = tokens[s - 1, 0:local]"), encoding="utf-8")
    good = _drive(tmp_path / "g", world=2, init=str(tmp_path / "init"))
    bad = _drive(tmp_path / "b", world=2, init=str(tmp_path / "init"), src=str(broken))
    ref = _drive(tmp_path / "r", world=1, init=str(tmp_path / "init"))
    assert _close(_loss(good), _loss(ref))
    assert not _close(_loss(bad), _loss(ref)), "깨뜨린 사본인데 곡선이 같다 — 시험이 둔하다"


# ───────────────────────────── C. GPU 묶음 ─────────────────────────────


def _gpu1_ok() -> bool:
    if not HAS_HF:
        return False
    r = subprocess.run(
        [
            str(KF.TRAIN_PY),
            "-P",
            "-c",
            "import torch,sys; sys.exit(0 if torch.cuda.device_count() else 1)",
        ],
        env={**os.environ, "CUDA_VISIBLE_DEVICES": "1"},
        capture_output=True,
        check=False,
    )
    return r.returncode == 0


@pytest.mark.gpu
@pytest.mark.skipif(not _gpu1_ok(), reason="GPU 1번이 없음")
def test_gpu_fsdp_world1_matches_legacy_path(tmp_path):
    """한 장: 지금 경로(num_gpus=1, fp32 가중치 + autocast)와 FSDP 한 순위(MixedPrecisionPolicy)가 같은 곡선·같은 저장 꼴. GPU 1번만 씀."""
    kw = {"cuda": "1", "init": str(tmp_path / "init")}
    legacy = _drive(tmp_path / "a", mode="legacy", device="cuda", **kw)
    fsdp = _drive(tmp_path / "b", world=1, device="cuda", **kw)
    assert _close(_loss(legacy), _loss(fsdp), 5e-3), (_loss(legacy), _loss(fsdp))
    _same_layout(tmp_path / "a" / "run" / "model", tmp_path / "b" / "run" / "model")
    assert fsdp["res"]["peak_gpu_mb"] > 0


@pytest.mark.gpu
@pytest.mark.skipif(
    os.environ.get("PMODEL_CPT_TEST_2GPU") != "1",
    reason="실제 GPU 2장 시험 — 두 장이 모두 비어 있는 기계(H200 ×2)에서 PMODEL_CPT_TEST_2GPU=1 로만 돎",
)
def test_gpu_two_ranks_nccl_matches_one(tmp_path):
    kw = {"init": str(tmp_path / "init"), "device": "cuda"}
    one = _drive(tmp_path / "a", world=1, cuda="0", **kw)
    two = _drive(tmp_path / "b", world=2, cuda="0,1", **kw)
    assert _close(_loss(one), _loss(two), 5e-3)
    _same_layout(tmp_path / "a" / "run" / "model", tmp_path / "b" / "run" / "model")
