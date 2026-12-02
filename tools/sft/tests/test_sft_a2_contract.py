# SPDX-License-Identifier: Apache-2.0
"""sft 구현 회차 A2 계약 시험 A2-1~A2-8(docs/tools/sft.md §42.22 ⑨ ⑩ — 사람 결정 D2-0867) — 시험자(구현과 다른 손)가 계약 문안만 보고 씀.

구현 파일은 읽지 않고 **산출물·상태 파일·명령 줄만** 본다(CLI 검은 상자 · 선언 파일 tool.toml · 레시피 YAML · 판정 스크립트 실행).
독립 오라클: 걸음 식·누적 토큰·정확도·상승 %p 는 trace.jsonl·results.jsonl 에서 이 파일이 다시 셈(도구의 셈을 부르지 않음).
모든 시험에 음성 대조(저장점 지움·바퀴 범위 밖·짝 한쪽·렌더 다른 짝·299 붕괴에도 판정 불변·깨뜨린 사본·깨뜨린 스크립트)가 같이 있다.

| 시험 | 내용 |
|---|---|
| A2-0 | tool.toml 선언(명령·산출 역할·소비 역할·precheck/postcheck 항목·파라미터) — 빠른 묶음 |
| A2-1 | train-keep 의 final·trace·data_order 바이트 = train(LoRA·전체) · measure 는 save_point 칸만 더함 |
| A2-2 | epoch_point 걸음(⌊쓴 기록 ÷ 걸음당 기록⌋ 내림 — 반올림 아님)·save_point 칸·tokens_seen·measure · save_epoch 범위 밖·다른 명령 → param_invalid · 표본 reached · 깨뜨린 사본 → 단독 재검사 실패 |
| A2-3 | 파일럿(train) ↔ 본(train-keep) edges.pilot_same · 점검 ↔ 본 edges.preflight_same 통과(대조 열쇠 밖) + 학습 값이 다르면 어긋남 |
| A2-4 | 재개가 저장 걸음을 지났는데 저장점 없음 → resume_mismatch · 저장 걸음 전 끊김은 정상 · 저장점 복원 = 끊지 않은 학습과 같은 바이트 |
| A2-5 | domain_* 짝 어긋남(모델·묶음·렌더·생성 설정) → alarm_mismatch · 한쪽만 → input_invalid · 299 가 붕괴해도 감시 판정·산출 불변 · 감시가 떨어지면 299 가 올라도 멈춤 |
| A2-6 | domain 칸 독립 재계산(정확도·상승 %p·상대·문항 수·신뢰구간 부호) · 출발 0 이면 상대 없음(null ≠ 0) · 짝 없으면 칸 자체 없음 |
| A2-7 | 레시피 배선(train-keep·save_epoch·epoch_point·C 사슬 domain 짝 = 앞 지점 _tune·ev_sft_point_gemma 열 묶음·생성 잎·505 없음) + 깨뜨린 사본 |
| A2-8 | 판정 스크립트 「1바퀴 끝 대 final」 행 자기 시험 통과 + 깨뜨린 스크립트 사본은 자기 시험 실패 |

종단 시험은 CPU 작은 무작위 Qwen3(train-hf 하위 프로세스) — slow 표지. 무거운 실행은 모듈 fixture 에서 병렬로 한 번에 돌린다.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
SFT = HERE.parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SFT / "src"))

import sft_fx as FX  # noqa: E402
import test_sft_s4 as S4  # noqa: E402  (구현자 fixture 재사용 — world·seg1·pilot 과 짝 도우미)

# 구현자 fixture 를 이 모듈 이름으로 다시 노출(pytest 가 모듈 안 fixture 로 찾음)
world = S4.world
seg1 = S4.seg1
pilot = S4.pilot

needs_assets = pytest.mark.skipif(
    not FX.have_assets(), reason="train-hf 인터프리터 또는 HF 캐시의 Qwen3 토크나이저 없음"
)
LORA = {"r": 4, "alpha": 8.0, "targets": "all_linear", "dropout": 0.0}
LORA_OVER = {"training_method": "lora", "lora": LORA, "lr": 1e-2}
PLAIN = {"final": "t-final", "trace": "t-trace"}
KEEP = {"final": "k-final", "trace": "k-trace", "epoch_point": "k-ep"}


# ───────────────────────────── A2-0 선언(빠른 묶음) ─────────────────────────────

TOOL = tomllib.loads((SFT / "tool.toml").read_text(encoding="utf-8"))


def declaration_problems(doc: dict[str, Any]) -> list[str]:
    """§42.22 ⑨ 2 가 정한 선언 모양 — 틀린 곳마다 한 줄(빈 목록 = 맞음)."""
    probs: list[str] = []
    if "train-keep" not in doc["tool"]["commands"]:
        probs.append("tool.commands 에 train-keep 없음")
    prod = {p["role"]: p for p in doc["produces"]}
    ep = prod.get("epoch_point")
    if ep is None:
        probs.append("produces epoch_point 없음")
    else:
        if ep["commands"] != ["train-keep"]:
            probs.append(f"epoch_point.commands != [train-keep]: {ep['commands']}")
        if ep["type"] != "checkpoint_native":
            probs.append("epoch_point.type != checkpoint_native")
        if "sft.save_point_listed" not in ep["postcheck"]:
            probs.append("epoch_point 사후 검사에 sft.save_point_listed 없음")
        if "sft.alarm_points_listed" in ep["postcheck"]:
            probs.append("epoch_point 가 조각 칸 검사(sft.alarm_points_listed)에 묶임")
    for role in ("final", "trace"):
        if "train-keep" not in prod[role]["commands"]:
            probs.append(f"{role}.commands 에 train-keep 없음")
    if "sft.save_point_listed" in prod["final"]["postcheck"]:
        probs.append("final 사후 검사에 sft.save_point_listed 가 섞임")
    if prod["point"]["commands"] != ["train-part"]:
        probs.append("point(조각 지점) 명령이 바뀜")
    cons = {c["role"]: c for c in doc["consumes"]}
    for role in ("domain_results", "domain_reference"):
        c = cons.get(role)
        if c is None:
            probs.append(f"consumes {role} 없음")
            continue
        if c["type"] != "eval_results":
            probs.append(f"{role}.type != eval_results")
        if c.get("required") is not False:
            probs.append(f"{role} 는 선택 입력이어야 함")
        if not c.get("many"):
            probs.append(f"{role}.many 아님")
        if c.get("carries_rights"):
            probs.append(f"{role} 는 제어 입력(권리 안 옮김)")
        if not {"train", "train-part", "train-keep"} <= set(c["commands"]):
            probs.append(f"{role}.commands 에 train·train-part·train-keep 중 빠진 것")
    items = doc["precheck"]["items"]
    for it in ("params.save_epoch", "inputs.domain_pair", "edges.domain_same"):
        if it not in items:
            probs.append(f"precheck 항목 {it} 없음")
    if "params.command_fit" not in items:
        probs.append("params.command_fit 없음")
    par = doc["parameters"]
    se = par.get("save_epoch")
    if se is None:
        probs.append("파라미터 save_epoch 없음")
    else:
        if se.get("minimum") != 1 or se.get("required"):
            probs.append("save_epoch 는 선택 · 최솟값 1")
    for k in ("domain_results", "domain_reference"):
        if k not in par:
            probs.append(f"파라미터 {k} 없음")
    for m in ("sft.steps", "sft.alarm_check"):
        if m not in doc["measures"]["names"]:
            probs.append(f"measure {m} 없음")
    return probs


def test_a2_0_declaration_matches_contract():
    assert declaration_problems(TOOL) == []


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d["tool"]["commands"].remove("train-keep"),
        lambda d: next(p for p in d["produces"] if p["role"] == "epoch_point").update(
            commands=["train", "train-keep"]
        ),
        lambda d: next(p for p in d["produces"] if p["role"] == "epoch_point")["postcheck"].remove(
            "sft.save_point_listed"
        ),
        lambda d: next(p for p in d["produces"] if p["role"] == "final")["commands"].remove(
            "train-keep"
        ),
        lambda d: next(c for c in d["consumes"] if c["role"] == "domain_results").update(
            required=True
        ),
        lambda d: next(c for c in d["consumes"] if c["role"] == "domain_reference").update(
            carries_rights=True
        ),
        lambda d: d["precheck"]["items"].remove("edges.domain_same"),
        lambda d: d["precheck"]["items"].remove("params.save_epoch"),
        lambda d: d["parameters"]["save_epoch"].update(minimum=0),
        lambda d: d["parameters"].pop("domain_reference"),
    ],
)
def test_a2_0_declaration_negative_control(mutate):
    """음성 대조 — 선언 한 군데를 깨뜨린 사본이면 점검이 잡는다(점검이 늘 통과하는 헛 시험이 아님)."""
    doc = copy.deepcopy(TOOL)
    mutate(doc)
    assert declaration_problems(doc) != []


# ───────────────────────────── 공용 도우미 ─────────────────────────────


def _sha_tree(d: Path) -> dict[str, str]:
    return {
        p.relative_to(d).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(d.rglob("*"))
        if p.is_file()
    }


def _art(out: Path, name: str) -> Path:
    ds = sorted((out / "sft" / name).glob("[0-9a-f]*"))
    assert len(ds) == 1, (name, ds)
    return ds[0]


def _jl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def _postcheck(art: Path) -> subprocess.CompletedProcess:
    """단독 재검사(dev 명령 postcheck) — train-hf 인터프리터."""
    e = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
    e.update({"HF_HUB_OFFLINE": "1", "CUDA_VISIBLE_DEVICES": ""})
    code = (
        "import sys; sys.path.insert(0, sys.argv[2]); from pmodel_sft.cli import main; "
        "sys.exit(main(['postcheck', sys.argv[1]]))"
    )
    return subprocess.run(
        [str(FX.TRAIN_PY), "-I", "-c", code, str(art), str(SFT / "src")],
        capture_output=True,
        text=True,
        env=e,
        timeout=900,
        check=False,
    )


def _scene(base: Path, tag: str, n: int = 40):
    out = base / tag / "out"
    out.mkdir(parents=True)
    recs = FX.make_records(out, FX.default_records(n))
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
    return out, recs, init, cs


def _go(base: Path, tag: str, *, cmd: str, names: dict, env=None, extra=None, **over) -> dict:
    out, recs, init, cs = _scene(base, tag)
    run = out.parent / "run"
    r = FX.run_cli(
        out,
        run,
        FX.bundle(out, recs, init, cs, names=names, **over),
        cmd=cmd,
        env=env,
        extra=extra,
    )
    res: dict[str, Any] = {"out": out, "run": run, "rc": r.returncode, "stderr": r.stderr[-3000:]}
    if (run / "status.json").is_file():
        res["status"] = FX.status(run)
    if (run / "precheck.json").is_file():
        res["pre"] = json.loads((run / "precheck.json").read_text(encoding="utf-8"))
    return res


@pytest.fixture(scope="module")
def kworld(tmp_path_factory):
    if not FX.have_assets():
        pytest.skip("train-hf 또는 Qwen3 캐시 없음")
    base = tmp_path_factory.mktemp("sft_a2c")
    FX.make_tiny_model(base / "m0", seed=0, gen_config=None)
    return base


def _kill_scene(base: Path, tag: str, kill_at: int, *, remove_point: bool) -> dict:
    """끊고 이음 장면 — 재개 간격 4 · 저장 걸음 10. remove_point 면 걸음 12 상태까지 가서 저장점을 지운 채 잇고(어긋남) 복원해 다시 이음."""
    out, recs, init, cs = _scene(base, tag)
    b = FX.bundle(out, recs, init, cs, names=KEEP, save_epoch=1, resume_every_steps=4, **LORA_OVER)
    r1 = FX.run_cli(
        out,
        out.parent / "run-a",
        b,
        cmd="train-keep",
        env={"PMODEL_SFT_BREAK": f"kill_after_state:{kill_at}"},
    )
    res: dict[str, Any] = {"out": out, "rc_kill": r1.returncode}
    pts = sorted((out / "_partial").glob("*/epoch_point"))
    res["points_after_kill"] = [p.as_posix() for p in pts]
    if remove_point:
        assert len(pts) == 1, pts
        backup = out.parent / "ep-backup"
        shutil.copytree(pts[0], backup)
        shutil.rmtree(pts[0])
        r2 = FX.run_cli(out, out.parent / "run-b", b, cmd="train-keep")
        res["rc_missing"] = r2.returncode
        res["st_missing"] = FX.status(out.parent / "run-b") if r2.returncode else {}
        res["out_after_missing"] = [p.name for p in (out / "sft").glob("k-*")] if (out / "sft").is_dir() else []
        shutil.copytree(backup, pts[0])
    r3 = FX.run_cli(out, out.parent / "run-c", b, cmd="train-keep")
    res["rc_final"] = r3.returncode
    res["err_final"] = r3.stderr[-2500:]
    return res


@pytest.fixture(scope="module")
def kruns(kworld):
    """무거운 CPU 실행을 한 번에 병렬로(서로 다른 장면 폴더 — 같은 열쇠의 캐시 재사용이 끼지 않음)."""
    jobs: dict[str, Any] = {
        "t_lora": lambda: _go(kworld, "t_lora", cmd="train", names=PLAIN, **LORA_OVER),
        "k_lora": lambda: _go(
            kworld, "k_lora", cmd="train-keep", names=KEEP, save_epoch=1, **LORA_OVER
        ),
        "t_full": lambda: _go(kworld, "t_full", cmd="train", names=PLAIN),
        "k_full": lambda: _go(kworld, "k_full", cmd="train-keep", names=KEEP, save_epoch=1),
        # 쓴 기록 40 ÷ 걸음당 6 = 6.67 → 바퀴당 6 걸음(내림 — 반올림이면 7) · 3 바퀴 = T 18
        "k_r6e1": lambda: _go(
            kworld,
            "k_r6e1",
            cmd="train-keep",
            names=KEEP,
            save_epoch=1,
            records_per_step=6,
            epochs=3,
            **LORA_OVER,
        ),
        "k_r6e2": lambda: _go(
            kworld,
            "k_r6e2",
            cmd="train-keep",
            names=KEEP,
            save_epoch=2,
            records_per_step=6,
            epochs=3,
            **LORA_OVER,
        ),
        "s6": lambda: _go(
            kworld, "s6", cmd="train-keep", names=KEEP, save_epoch=1, limit=6, **LORA_OVER
        ),
        "s12": lambda: _go(
            kworld, "s12", cmd="train-keep", names=KEEP, save_epoch=1, limit=12, **LORA_OVER
        ),
        "kill12": lambda: _kill_scene(kworld, "kill12", 12, remove_point=True),
        "kill8": lambda: _kill_scene(kworld, "kill8", 8, remove_point=False),
    }
    with ThreadPoolExecutor(len(jobs)) as ex:
        futs = {k: ex.submit(f) for k, f in jobs.items()}
        return {k: f.result() for k, f in futs.items()}


# ───────────────────────────── A2-1 ─────────────────────────────


def _same_training(a: Path, b: Path, method: str) -> list[str]:
    """train 산출 a 와 train-keep 산출 b 의 학습 동일성 어긋남 목록(빈 목록 = 같음)."""
    diff = []
    subs = ("model", "adapter", "tokenizer") if method == "lora" else ("model", "tokenizer")
    for s in subs:
        if _sha_tree(a / s) != _sha_tree(b / s):
            diff.append(s)
    if (a / "checkpoint.json").read_bytes() != (b / "checkpoint.json").read_bytes():
        diff.append("checkpoint.json")
    return diff


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize("method", ["lora", "full"])
def test_a2_1_train_keep_equals_train(kruns, method):
    t, k = kruns[f"t_{method}"], kruns[f"k_{method}"]
    assert t["rc"] == 0, t["stderr"]
    assert k["rc"] == 0, k["stderr"]
    fa, fb = _art(t["out"], "t-final"), _art(k["out"], "k-final")
    assert _same_training(fa, fb, method) == []
    ta, tb = _art(t["out"], "t-trace"), _art(k["out"], "k-trace")
    for f in ("trace.jsonl", "data_order.json"):
        assert (ta / f).read_bytes() == (tb / f).read_bytes(), f
    # measure — save_point 칸만 더 있고 나머지 학습 칸은 같음(train 에는 칸 자체 없음)
    ma = json.loads((ta / "measures.json").read_text())["sft.steps"]
    mb = json.loads((tb / "measures.json").read_text())["sft.steps"]
    assert "save_point" not in ma, ma
    assert {x: v for x, v in mb.items() if x != "save_point"} == ma
    for name in ("sft.loss", "sft.tokens"):
        assert (
            json.loads((ta / "measures.json").read_text())[name]
            == json.loads((tb / "measures.json").read_text())[name]
        ), name
    # train 쪽에는 저장점 산출이 없음(음성 대조 — 저장은 train-keep 만의 산출)
    assert not (t["out"] / "sft" / "t-ep").exists()
    assert sorted(p.name for p in (t["out"] / "sft").iterdir()) == ["t-final", "t-trace"]
    assert sorted(p.name for p in (k["out"] / "sft").iterdir()) == ["k-ep", "k-final", "k-trace"]


@pytest.mark.slow
@needs_assets
def test_a2_1_negative_control_comparator_detects_change(kruns, tmp_path):
    """음성 대조 — 비교 함수가 늘 같다고 하지 않음: 한 바이트를 바꾼 사본·1바퀴 끝 가중치는 다르다고 나온다."""
    fb = _art(kruns["k_lora"]["out"], "k-final")
    ep = _art(kruns["k_lora"]["out"], "k-ep")
    assert _same_training(fb, ep, "lora") != []  # 1바퀴 끝 ≠ final
    cp = tmp_path / "copy"
    shutil.copytree(fb, cp)
    f = next(p for p in sorted((cp / "model").rglob("*.safetensors")))
    raw = bytearray(f.read_bytes())
    raw[-1] ^= 0x01
    f.write_bytes(bytes(raw))
    assert "model" in _same_training(fb, cp, "lora")


# ───────────────────────────── A2-2 ─────────────────────────────


def _trace_rows(out: Path) -> list[dict]:
    return _jl(_art(out, "k-trace") / "trace.jsonl")


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize(("tag", "save_epoch", "per_epoch"), [("k_r6e1", 1, 6), ("k_r6e2", 2, 6)])
def test_a2_2_step_rule_floor_not_round(kruns, tag, save_epoch, per_epoch):
    """저장 걸음 = save_epoch × ⌊40 ÷ 6⌋ = save_epoch × 6 (반올림이면 7·14). 칸·누적 토큰·measure 가 같은 값."""
    k = kruns[tag]
    assert k["rc"] == 0, k["stderr"]
    rows = _trace_rows(k["out"])
    assert len(rows) == 18  # 3 바퀴 × 6 걸음(바퀴 끝 나머지 4 기록은 버림)
    step = save_epoch * per_epoch
    ep = _art(k["out"], "k-ep")
    meta = json.loads((ep / "checkpoint.json").read_text())
    assert meta["step"] == step
    sp = meta["training"]["save_point"]
    assert sp == {"epoch": save_epoch, "step": step, "steps_total": 18}
    assert "segment_key" not in meta["training"] and "until_share" not in meta["training"]
    assert meta["tokens_seen"] == sum(r["tokens"] for r in rows[:step])
    ms = json.loads((ep / "measures.json").read_text())["sft.steps"]
    assert ms["T"] == 18 and ms["save_point"] == {
        "epoch": save_epoch,
        "step": step,
        "tokens_seen": meta["tokens_seen"],
        "loss": rows[step - 1]["loss"],
    }
    # final 은 마지막 걸음 · 저장점은 final 과 다른 가중치
    fmeta = json.loads((_art(k["out"], "k-final") / "checkpoint.json").read_text())
    assert fmeta["step"] == 18 and meta["step"] < fmeta["step"]
    assert meta["tokens_seen"] < fmeta["tokens_seen"]
    assert _sha_tree(ep / "model") != _sha_tree(_art(k["out"], "k-final") / "model")
    assert (ep / "adapter").is_dir()  # LoRA — 어댑터 동봉
    assert (ep / "tokenizer").is_dir()


MUTATIONS: dict[str, Any] = {
    # 이름: (checkpoint.json 고치는 함수, 단독 재검사 출력에 나와야 하는 항목 이름 후보)
    "save_point 칸 삭제": (lambda m: m["training"].pop("save_point"), ("sft.save_point_listed",)),
    "걸음 +1": (
        lambda m: m["training"]["save_point"].update(step=m["training"]["save_point"]["step"] + 1),
        ("sft.save_point_listed",),
    ),
    "바퀴 번호 2": (lambda m: m["training"]["save_point"].update(epoch=2), ("sft.save_point_listed",)),
    "전체 걸음 +1": (
        lambda m: m["training"]["save_point"].update(
            steps_total=m["training"]["save_point"]["steps_total"] + 1
        ),
        ("sft.save_point_listed",),
    ),
    "조각 칸 섞임": (
        lambda m: m["training"].update(segment_key="x" * 8),
        ("sft.save_point_listed",),
    ),
    "tokens_seen +1": (
        lambda m: m.update(tokens_seen=m["tokens_seen"] + 1),
        ("sft.trace_matches", "sft.save_point_listed"),
    ),
}


@pytest.mark.slow
@needs_assets
def test_a2_2_postcheck_positive_and_broken_copies(kruns):
    ep = _art(kruns["k_lora"]["out"], "k-ep")
    ok = _postcheck(ep)
    assert ok.returncode == 0, ok.stdout[-3000:] + ok.stderr[-3000:]
    for name, (fn, expect) in MUTATIONS.items():
        bad = ep.parent / "zz-broken"
        if bad.exists():
            shutil.rmtree(bad)
        shutil.copytree(ep, bad)
        m = json.loads((bad / "checkpoint.json").read_text())
        fn(m)
        (bad / "checkpoint.json").unlink()
        (bad / "checkpoint.json").write_text(json.dumps(m))
        r = _postcheck(bad)
        shutil.rmtree(bad)
        assert r.returncode != 0, f"{name}: 깨뜨린 사본이 통과함"
        assert any(e in r.stdout for e in expect), f"{name}: {expect} 가 보고되지 않음\n{r.stdout[-2000:]}"


@pytest.mark.slow
@needs_assets
def test_a2_2_train_artifacts_have_no_save_point_field(kruns):
    """음성 대조 — train 의 final 에는 저장점 칸이 없고, train-keep 의 final 에도 저장점 칸은 없다(저장점은 epoch_point 에만)."""
    for tag, name in (("t_lora", "t-final"), ("k_lora", "k-final")):
        meta = json.loads((_art(kruns[tag]["out"], name) / "checkpoint.json").read_text())
        assert "save_point" not in meta["training"], tag


def _pre(base: Path, tag: str, cmd: str, **over) -> dict:
    # 이름은 같은 장면 폴더 안 다른 run — 장면마다 새로(캐시 재사용 없음)
    return _go(
        base,
        tag,
        cmd=cmd,
        names=KEEP if cmd == "train-keep" else PLAIN,
        extra=["--precheck-only"],
        **over,
    )


@pytest.mark.slow
@needs_assets
def test_a2_2_param_bounds_and_command_fit(kworld):
    """save_epoch 범위(1 ≤ 값 < epochs) · train-keep 만·필수 → 어기면 param_invalid(경계 검사). 바른 값은 통과."""

    def run(tag, cmd, **over):
        r = _pre(kworld, "pre_" + tag, cmd, **over)
        errs = [f["error"] for f in (r.get("pre") or {}).get("failures", [])]
        return r["rc"], errs

    assert run("ok", "train-keep", save_epoch=1)[0] == 0
    for tag, cmd, over in (
        ("eq", "train-keep", {"save_epoch": 2}),  # = epochs(2) — 마지막 바퀴 끝은 final
        ("big", "train-keep", {"save_epoch": 5}),
        ("zero", "train-keep", {"save_epoch": 0}),
        ("neg", "train-keep", {"save_epoch": -1}),
        ("none", "train-keep", {}),  # 필수
        ("train", "train", {"save_epoch": 1}),  # 다른 명령에서 받음
        ("pf", "preflight", {"save_epoch": 1, "gpu_peak_tflops": 100.0}),
    ):
        rc, errs = run(tag, cmd, **over)
        assert rc == 2 and errs, (tag, rc, errs)  # 시작하지 않음 · 사유가 보고됨
        # 0·음수 는 스키마(최솟값 1) 단계에서 거부될 수 있어 오류 이름은 묻지 않음 — 나머지는 param_invalid
        assert "param_invalid" in errs or tag in ("zero", "neg"), (tag, errs)


@pytest.mark.slow
@needs_assets
def test_a2_2_sample_reached_flag(kruns):
    """표본(limit) — 바퀴 끝에 못 닿으면 limit 걸음에서 저장하고 reached = false · 닿으면 reached 참(또는 거짓 아님). 전체 run 에는 reached 거짓이 없다."""
    s6 = kruns["s6"]
    assert s6["rc"] == 0, s6["stderr"]
    ms = json.loads((_art(s6["out"], "k-ep") / "measures.json").read_text())["sft.steps"]
    assert ms["save_point"]["reached"] is False and ms["save_point"]["step"] == 6, ms
    meta = json.loads((_art(s6["out"], "k-ep") / "checkpoint.json").read_text())
    assert meta["step"] == 6
    rows = _jl(_art(s6["out"], "k-trace") / "trace.jsonl")
    assert meta["tokens_seen"] == sum(r["tokens"] for r in rows[:6])
    s12 = kruns["s12"]
    assert s12["rc"] == 0, s12["stderr"]
    ms12 = json.loads((_art(s12["out"], "k-ep") / "measures.json").read_text())["sft.steps"]
    assert ms12["save_point"]["step"] == 10 and ms12["save_point"].get("reached") is not False, ms12
    # 전체 run: reached 거짓 없음
    full = json.loads((_art(kruns["k_lora"]["out"], "k-ep") / "measures.json").read_text())
    assert full["sft.steps"]["save_point"].get("reached") is not False


# ───────────────────────────── A2-3 ─────────────────────────────


@pytest.fixture(scope="module")
def pf_ref(pilot, world):
    """점검 산출(preflight — 전체 학습 · 기본 값) — 파일럿 장면과 같은 입력."""
    out = pilot["out"]
    b = FX.bundle(
        out,
        pilot["recs"],
        pilot["init"],
        pilot["cs"],
        names={"report": "a2-pf"},
        gpu_peak_tflops=100.0,
    )
    r = FX.run_cli(out, out.parent / "run-a2pf", b, cmd="preflight")
    assert r.returncode == 0, r.stderr[-3000:]
    return _art(out, "a2-pf")


def _keep_pre(pl, tag, mutate, *, cmd="train-keep"):
    b = S4._pilot_bundle(pl, names=KEEP if cmd == "train-keep" else None)
    mutate(b["params"])
    return S4._pre(pl["out"], f"a2-{tag}", b, cmd=cmd)


@pytest.mark.slow
@needs_assets
def test_a2_3_pilot_same_ignores_save_epoch_but_not_learning_values(pilot):
    """저장 파라미터는 대조 열쇠 밖 — 파일럿(train)과 본(train-keep)의 pilot_same 통과. 학습 값(lr·epochs)이 다르면 pilot_mismatch."""
    r, doc = _keep_pre(pilot, "ok", lambda p: p.update(save_epoch=1))
    assert r.returncode == 0, (r.stdout + r.stderr)[-2000:]
    # 같은 파일럿에 train(저장 없음)도 통과 — 두 명령의 대조 열쇠가 같음
    r, doc = _keep_pre(pilot, "plain", lambda p: None, cmd="train")
    assert r.returncode == 0, (r.stdout + r.stderr)[-2000:]
    # 음성 대조: 학습을 정하는 값이 다르면 어긋남
    for tag, change in (
        ("lr", lambda p: p.update(save_epoch=1, lr=1e-3)),
        ("epochs", lambda p: p.update(save_epoch=1, epochs=3)),
    ):
        r, doc = _keep_pre(pilot, tag, change)
        errs = [f["error"] for f in doc["failures"]]
        assert r.returncode == 2 and "pilot_mismatch" in errs, (tag, doc)


@pytest.mark.slow
@needs_assets
def test_a2_3_preflight_same_ignores_save_epoch(pilot, pf_ref):
    out = pilot["out"]

    def bundle(**over):
        return FX.bundle(
            out,
            pilot["recs"],
            pilot["init"],
            pilot["cs"],
            names=KEEP,
            preflight=FX.ref(out, pf_ref),
            **over,
        )

    r, doc = S4._pre(out, "a2-pfok", bundle(save_epoch=1), cmd="train-keep")
    assert r.returncode == 0, (r.stdout + r.stderr)[-2000:]
    # 음성 대조: 점검(전체 학습)과 다른 방식(LoRA)의 본 run → preflight_mismatch
    r, doc = S4._pre(
        out,
        "a2-pfbad",
        bundle(save_epoch=1, training_method="lora", lora=LORA, lr=1e-2),
        cmd="train-keep",
    )
    assert r.returncode == 2 and "preflight_mismatch" in [f["error"] for f in doc["failures"]], doc


# ───────────────────────────── A2-4 ─────────────────────────────


@pytest.mark.slow
@needs_assets
def test_a2_4_resume_past_save_step_without_point_is_mismatch(kruns):
    k = kruns["kill12"]
    assert k["rc_kill"] != 0
    assert len(k["points_after_kill"]) == 1, "걸음 12(저장 걸음 10 지남)까지 갔는데 저장점이 없음"
    # 저장점을 지운 채 잇기 → resume_mismatch(처음부터) · 산출 없음
    assert k["rc_missing"] == 2, k["st_missing"]
    assert k["st_missing"]["error_type"] == "resume_mismatch", k["st_missing"]
    assert "저장점" in k["st_missing"]["message"]
    assert not any(n in k["out_after_missing"] for n in ("k-final", "k-ep"))
    # 복원하면 이어 끝까지 — final 은 끊지 않은 train 과 같은 바이트
    assert k["rc_final"] == 0, k["err_final"]
    ref = _art(kruns["t_lora"]["out"], "t-final")
    got = _art(k["out"], "k-final")
    for sub in ("model", "adapter"):
        assert _sha_tree(ref / sub) == _sha_tree(got / sub), sub
    assert json.loads((_art(k["out"], "k-ep") / "checkpoint.json").read_text())["step"] == 10


@pytest.mark.slow
@needs_assets
def test_a2_4_kill_before_save_step_is_normal_and_point_equals_uninterrupted(kruns):
    """양성 대조 — 저장 걸음 전(8)에 끊긴 재개 상태는 저장점이 없어도 정상 · 이어서 만든 저장점 = 끊지 않은 run 의 저장점."""
    k = kruns["kill8"]
    assert k["rc_kill"] != 0
    assert k["points_after_kill"] == [], "저장 걸음 10 전인데 저장점이 이미 있음"
    assert k["rc_final"] == 0, k["err_final"]
    a = _art(k["out"], "k-ep")
    b = _art(kruns["k_lora"]["out"], "k-ep")
    for sub in ("model", "adapter"):
        assert _sha_tree(a / sub) == _sha_tree(b / sub), sub
    assert (a / "checkpoint.json").read_bytes() == (b / "checkpoint.json").read_bytes()


# ───────────────────────────── A2-5 · A2-6 ─────────────────────────────


def _cid(art: Path) -> str:
    return json.loads((art / "manifest.json").read_text())["content_id"]


def _acc(art: Path) -> tuple[float, int, dict[str, float]]:
    rows = _jl(art / "results.jsonl")
    return (
        sum(r["reward"] for r in rows) / len(rows),
        len(rows),
        {r["item_id"]: r["reward"] for r in rows},
    )


def _dom_pair(
    out: Path,
    point: Path,
    init: Path,
    tag: str,
    *,
    right_point: int,
    right_init: int = 25,
    n: int = 50,
    res_model: str | None = None,
    ref_model: str | None = None,
    prefix: str = "q",
    **res_kw,
):
    res = FX.make_results(
        out,
        name=f"{tag}-dres",
        model_cid=res_model or _cid(point),
        suite="tune",
        rewards=FX.rewards(n, right=right_point, prefix=prefix),
        **res_kw,
    )
    ref = FX.make_results(
        out,
        name=f"{tag}-dref",
        model_cid=ref_model or _cid(init),
        suite="tune",
        rewards=FX.rewards(n, right=right_init),
    )
    return res, ref


def _fork(world, out0: Path, ins0: dict, p1: Path, s1: Path, tag: str):
    out = world["base"] / f"a2fork-{tag}" / "out"
    shutil.copytree(out0, out)
    ins = {n: out / v.relative_to(out0) for n, v in ins0.items()}
    return out, ins, out / p1.relative_to(out0), out / s1.relative_to(out0)


def _bundle_c(out, ins, p1, s1, tag, *, domain=None, right_watch=(25, 25)):
    res, ref = S4._evals(out, p1, ins["init"], tag, right_point=right_watch)
    extra: dict[str, Any] = {}
    if domain is not None:
        extra = {
            "domain_results": [FX.ref(out, domain[0])],
            "domain_reference": [FX.ref(out, domain[1])],
        }
    return S4._b(out, ins, S4._seg_names(2), **S4._quad(out, p1, s1, res, ref), **extra)


def _err_items(doc) -> list[tuple[str, str]]:
    return [(f["item"], f["error"]) for f in doc["failures"]]


@pytest.mark.slow
@needs_assets
def test_a2_5_domain_pair_boundary_checks(world, seg1):
    out, ins, p1, s1 = seg1

    def precheck(tag, **kw):
        dom = kw.pop("domain", None)
        b = _bundle_c(out, ins, p1, s1, tag, domain=dom, **kw)
        return S4._pre(out, f"a2d-{tag}", b)

    good = _dom_pair(out, p1, ins["init"], "g", right_point=40)
    r, doc = precheck("ok", domain=good)
    assert r.returncode == 0, (r.stdout + r.stderr)[-2000:]
    # 한쪽만 → input_invalid(inputs.domain_pair)
    for k in ("domain_results", "domain_reference"):
        b = _bundle_c(out, ins, p1, s1, "one", domain=good)
        b["params"].pop(k)
        r, doc = S4._pre(out, f"a2d-one-{k}", b)
        assert r.returncode == 2 and ("inputs.domain_pair", "input_invalid") in _err_items(doc), doc
    # 이음 넷 없이 짝만 → input_invalid
    b = S4._b(
        out,
        ins,
        S4._seg_names(2),
        domain_results=[FX.ref(out, good[0])],
        domain_reference=[FX.ref(out, good[1])],
    )
    r, doc = S4._pre(out, "a2d-noquad", b)
    assert r.returncode == 2 and "input_invalid" in [e for _, e in _err_items(doc)], doc
    # 짝 어긋남 — 모두 alarm_mismatch(edges.domain_same)
    bad = {
        "render": _dom_pair(out, p1, ins["init"], "b1", right_point=40, render="render-3"),
        "res_model(출발 모델 것)": _dom_pair(
            out, p1, ins["init"], "b2", right_point=40, res_model=_cid(ins["init"])
        ),
        "ref_model(지점 모델 것)": _dom_pair(out, p1, ins["init"], "b3", right_point=40, ref_model=_cid(p1)),
        "문항 다름": _dom_pair(out, p1, ins["init"], "b4", right_point=40, prefix="z"),
        "생성 설정": _dom_pair(
            out,
            p1,
            ins["init"],
            "b5",
            right_point=40,
            gen_config={"temperature": 0.7, "max_tokens": 2048, "seed": 0},
        ),
        "뺀 문항": _dom_pair(out, p1, ins["init"], "b6", right_point=40, dropped=["q001"]),
    }
    for i, (name, pair) in enumerate(bad.items()):
        r, doc = precheck(f"bad{i}", domain=pair)
        items = _err_items(doc)
        assert r.returncode == 2 and ("edges.domain_same", "alarm_mismatch") in items, (name, doc)


@pytest.fixture(scope="module")
def domain_runs(world, seg1):
    """같은 조각 2 를 네 장면으로(경찰 상승 짝: 오름 · 붕괴 · 출발 0 · 없음) — 병렬."""
    out0, ins0, p1, s1 = seg1

    def one(tag, right_point, right_init, with_pair=True):
        out, ins, q1, t1 = _fork(world, out0, ins0, p1, s1, tag)
        dom = (
            _dom_pair(out, q1, ins["init"], tag, right_point=right_point, right_init=right_init)
            if with_pair
            else None
        )
        b = _bundle_c(out, ins, q1, t1, tag, domain=dom)
        r = S4._run(out, f"a2r-{tag}", b, cmd="train-part")
        res: dict[str, Any] = {"out": out, "rc": r.returncode, "stderr": r.stderr[-3000:], "dom": dom}
        if r.returncode == 0:
            tr = _art(out, "t2")
            res["measures"] = json.loads((tr / "measures.json").read_text())
            res["judgment"] = json.loads((tr / "logs" / "alarm_judgment.json").read_text())
            res["point"] = _art(out, "p2")
        return res

    jobs = {
        "gain": lambda: one("gain", 40, 25),
        "crash": lambda: one("crash", 5, 25),
        "zero": lambda: one("zero", 10, 0),
        "none": lambda: one("none", 0, 0, with_pair=False),
    }
    with ThreadPoolExecutor(len(jobs)) as ex:
        futs = {k: ex.submit(f) for k, f in jobs.items()}
        return {k: f.result() for k, f in futs.items()}


def _oracle_domain(dom) -> dict[str, Any]:
    res, ref = dom
    p, n, pi = _acc(res)
    s, n2, si = _acc(ref)
    assert n == n2 and set(pi) == set(si)
    return {
        "start_acc": s,
        "point_acc": p,
        "gain_pp": (p - s) * 100.0,
        "gain_rel": (p / s - 1.0) if s > 0 else None,
        "questions": n,
    }


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize("tag", ["gain", "crash", "zero"])
def test_a2_6_domain_measure_independent_recompute(domain_runs, tag):
    r = domain_runs[tag]
    assert r["rc"] == 0, r["stderr"]  # 299 가 붕괴해도(crash) 멈추지 않음
    want = _oracle_domain(r["dom"])
    got = r["measures"]["sft.alarm_check"]["domain"]
    assert got["start_acc"] == pytest.approx(want["start_acc"])
    assert got["point_acc"] == pytest.approx(want["point_acc"])
    assert got["gain_pp"] == pytest.approx(want["gain_pp"])
    assert got["questions"] == want["questions"]
    if want["gain_rel"] is None:
        assert got["gain_rel"] is None  # 출발 0 → 상대 없음(0 이 아님 — 결측 ≠ 0)
    else:
        assert got["gain_rel"] == pytest.approx(want["gain_rel"])
    lo, hi = got["ci"]
    assert lo <= got["gain_pp"] <= hi
    if tag == "gain":
        assert lo > 0  # 15 문항이 오르고 내린 것 없음 → 0 을 안 품음
    if tag == "crash":
        assert hi < 0
    # logs 같은 줄에 나란히
    assert r["judgment"]["domain"]["gain_pp"] == pytest.approx(got["gain_pp"])


@pytest.mark.slow
@needs_assets
def test_a2_6_absent_pair_means_no_cell(domain_runs):
    """음성 대조 — 짝이 없으면 domain 칸 자체가 없다(null·0 으로 채우지 않음)."""
    r = domain_runs["none"]
    assert r["rc"] == 0, r["stderr"]
    assert "domain" not in r["measures"]["sft.alarm_check"]
    assert "domain" not in r["judgment"]


@pytest.mark.slow
@needs_assets
def test_a2_5_domain_collapse_does_not_change_alarm_or_weights(domain_runs):
    """판정 밖 음성 대조 — 299 가 붕괴(5/50)·상승(40/50)·짝 없음이어도 감시 판정·측정(domain 제외)·지점 가중치 바이트가 같다."""

    def strip(d):
        return {k: v for k, v in d.items() if k != "domain"}

    base = domain_runs["none"]
    for tag in ("gain", "crash", "zero"):
        r = domain_runs[tag]
        assert strip(r["judgment"]) == strip(base["judgment"]), tag
        assert strip(r["measures"]["sft.alarm_check"]) == strip(base["measures"]["sft.alarm_check"]), tag
        assert r["judgment"]["stopped"] is False and r["judgment"]["alarm"] is False
        assert _sha_tree(r["point"] / "model") == _sha_tree(base["point"] / "model"), tag
    # 측정 칸 전체(domain 만 더함)
    keys = ("sft.forgetting_probe", "sft.steps", "sft.loss", "sft.tokens")
    for k in keys:
        assert json.dumps(domain_runs["crash"]["measures"][k], sort_keys=True) == json.dumps(
            base["measures"][k], sort_keys=True
        ), k


@pytest.mark.slow
@needs_assets
def test_a2_5_watch_drop_still_stops_even_when_domain_rises(world, seg1):
    """반대 방향 음성 대조 — 감시 넷이 떨어지면(50% → 20%) 299 가 올라도 멈춘다(멈춤 판정은 감시만)."""
    out0, ins0, p1, s1 = seg1
    out, ins, q1, t1 = _fork(world, out0, ins0, p1, s1, "stop")
    dom = _dom_pair(out, q1, ins["init"], "stop", right_point=45)
    b = _bundle_c(out, ins, q1, t1, "stop", domain=dom, right_watch=(10, 10))
    r = S4._run(out, "a2r-stop", b, cmd="train-part")
    st = S4._st(out, "a2r-stop")
    assert r.returncode == 2 and st["error_type"] == "sft_forgetting_alarm", st
    assert not (out / "sft" / "p2").exists()


# ───────────────────────────── A2-7 레시피 배선(빠른 묶음) ─────────────────────────────

yaml = pytest.importorskip("yaml")
REC_DOC = None


def _recipe() -> dict:
    global REC_DOC  # noqa: PLW0603
    if REC_DOC is None:
        REC_DOC = yaml.safe_load((ROOT / "recipes" / "police" / "recipe.yaml").read_text("utf-8"))
    return REC_DOC


def _stages(doc: dict) -> dict:
    return doc.get("stages") or {}


def _runs(stage: dict) -> dict[str, dict]:
    return {r["id"]: r for r in stage["runs"]}


ART_RE = re.compile(r"^art://([^/]+)/([^@]+)@(.+)$")


def recipe_problems(doc: dict, config: dict) -> list[str]:
    """§42.22 ③④⑦ 의 배선 — 틀린 곳마다 한 줄(빈 목록 = 맞음). 레시피 사본을 받으므로 깨뜨린 사본으로 음성 대조가 된다."""
    probs: list[str] = []
    st = _stages(doc)
    keep_stages = {"sft_short_gemma_lora": ("b0", "loracpt"), "sft_short_gemma_it_lora": ("it",)}
    if {k for k, v in st.items() if v.get("command") == "train-keep"} != set(keep_stages):
        probs.append("train-keep 단계가 기반·지시 본 단계와 다름")
    ep_names: dict[str, str] = {}
    for stage, arms in keep_stages.items():
        for rid in arms:
            run = _runs(st.get(stage, {"runs": []})).get(rid)
            if run is None:
                probs.append(f"{stage} 에 run {rid} 없음")
                continue
            if run["params_from_config"].get("save_epoch") != "sft.gemma_lora.save_epoch":
                probs.append(f"{rid}: save_epoch 가 sft.gemma_lora.save_epoch 에서 오지 않음")
            ep = (run.get("outputs") or {}).get("epoch_point")
            if not ep:
                probs.append(f"{rid}: outputs.epoch_point 없음")
            else:
                ep_names[rid] = ep
            for o in ("final", "trace"):
                if not (run.get("outputs") or {}).get(o):
                    probs.append(f"{rid}: outputs.{o} 이름이 사라짐(판정 스크립트·ev_gemma_sft 가 읽음)")
    if len(set(ep_names.values())) != len(ep_names):
        probs.append("저장점 이름 충돌")
    # save_epoch 값: 정수 · 1 ≤ 값 < 바퀴 수
    sv = config.get("sft", {}).get("gemma_lora", {}).get("save_epoch")
    ep_cnt = config.get("sft", {}).get("lora_arm", {}).get("epochs")
    if not (isinstance(sv, int) and not isinstance(sv, bool) and isinstance(ep_cnt, int) and 1 <= sv < ep_cnt):
        probs.append(f"config sft.gemma_lora.save_epoch({sv}) 가 1 ≤ 값 < sft.lora_arm.epochs({ep_cnt}) 아님")
    # save_epoch 를 쓰는 다른 단계 없음
    for name, s in st.items():
        if s.get("tool") != "sft" or name in keep_stages:
            continue
        for run in s.get("runs", []):
            if "save_epoch" in (run.get("params_from_config") or {}) or "epoch_point" in (run.get("outputs") or {}):
                probs.append(f"{name}/{run['id']}: 저장점 파라미터·산출이 엉뚱한 단계에 있음")
    # (2) C 사슬 — alarm_model 을 받는 모든 run 의 domain 짝 = 앞 지점 _tune · 출발 모델 a0-gen-tune
    seen_c = 0
    for name, s in st.items():
        if s.get("tool") != "sft":
            continue
        for run in s.get("runs", []):
            cons = run.get("consumes") or {}
            am = cons.get("alarm_model")
            if am is None:
                if "domain_results" in cons or "domain_reference" in cons:
                    probs.append(f"{name}/{run['id']}: 이음 넷 없이 domain 짝만 있음")
                continue
            seen_c += 1
            m = ART_RE.match(am)
            point_name = m.group(2) if m else ""
            want_eval = re.sub(r"^sft-", "ev-", point_name)
            want_eval = re.sub(r"-point-", "-tune-", want_eval)
            dr = cons.get("domain_results")
            ref = cons.get("domain_reference")
            if not dr or not ref:
                probs.append(f"{name}/{run['id']}: domain_results·domain_reference 짝이 없음")
                continue
            if len(dr) != 1 or len(ref) != 1:
                probs.append(f"{name}/{run['id']}: domain 짝은 하나씩이어야 함")
                continue
            if f"art://eval/{want_eval}@" not in dr[0]:
                probs.append(f"{name}/{run['id']}: domain_results {dr[0]} 가 앞 지점({point_name})의 _tune({want_eval}) 이 아님")
            init = cons.get("init", "")
            im = ART_RE.match(init)
            if not im:
                probs.append(f"{name}/{run['id']}: init 참조를 못 읽음")
            else:
                base = im.group(2).removeprefix("model-ckpt.")
                if f"art://eval/a0-gen-tune.{base}@" not in ref[0]:
                    probs.append(f"{name}/{run['id']}: domain_reference {ref[0]} 가 출발 모델 {base} 의 a0-gen-tune 이 아님")
    if seen_c == 0:
        probs.append("alarm_model 을 받는 C 사슬 run 이 하나도 없음")
    # (3) ev_sft_point_gemma — 열 묶음 · 모델 = 저장점 · 생성 잎 = ev_gemma_sft 와 같음 · 505 없음
    ev = st.get("ev_sft_point_gemma")
    if ev is None:
        probs.append("ev_sft_point_gemma 단계 없음")
    else:
        runs = _runs(ev)
        want_ids = {
            f"{a}_{w}"
            for a in ("b0", "loracpt")
            for w in ("tune", "watch_kmmlu_redux", "watch_kmmlu_pro", "watch_haerae", "watch_mmlu_pro")
        }
        if set(runs) != want_ids:
            probs.append(f"ev_sft_point_gemma run 묶음이 다름: 빠짐 {sorted(want_ids - set(runs))} 더 있음 {sorted(set(runs) - want_ids)}")
        ref_leaf = None
        evg = st.get("ev_gemma_sft")
        if evg:
            first = evg["runs"][0]
            ref_leaf = first["params_from_config"]
        for rid, run in runs.items():
            arm = rid.split("_", 1)[0]
            mn = (run.get("consumes") or {}).get("model_native", "")
            if ep_names.get(arm) and f"art://sft/{ep_names[arm]}@" not in mn:
                probs.append(f"{rid}: model_native {mn} 가 {arm} 의 저장점 {ep_names.get(arm)} 이 아님")
            if ref_leaf is not None and run["params_from_config"] != ref_leaf:
                probs.append(f"{rid}: 생성 잎이 ev_gemma_sft 와 다름")
            blob = json.dumps(run, ensure_ascii=False)
            if "505" in blob or "final-pool" in blob or "final_pool" in blob:
                probs.append(f"{rid}: 봉인 최종 평가(505)를 읽음")
            suite = (run.get("consumes") or {}).get("suite", "")
            if rid.endswith("_tune") and "suite-tune" not in suite:
                probs.append(f"{rid}: 299 묶음이 아님({suite})")
            if "_watch_" in rid and rid.split("_watch_")[1].replace("_", "-") not in suite:
                probs.append(f"{rid}: 감시 묶음 이름이 다름({suite})")
    it_stage = st.get("ev_sft_point_it_gemma", {"runs": []})
    it_runs = _runs(it_stage)
    labels = ("tune", "watch_kmmlu_redux", "watch_kmmlu_pro", "watch_haerae", "watch_mmlu_pro")
    if len(it_stage["runs"]) != 5 or set(it_runs) != {f"it_{label}" for label in labels}:
        probs.append("지시 저장점 채점 묶음 불일치")
    point = "sft-short-it-lora-ep1-gemma-4-12b"
    if ep_names.get("it") != point or sv != 1:
        probs.append("지시 저장점 이름 또는 저장 바퀴 불일치")
    for label in labels:
        run = it_runs.get(f"it_{label}", {})
        ref = _runs(ev or {"runs": []}).get(f"b0_{label}", {})
        inputs = run.get("consumes", {})
        if inputs.get("model_native") != f"art://sft/{point}@approved":
            probs.append(f"it_{label}: 저장점 모델 불일치")
        if inputs.get("suite") != ref.get("consumes", {}).get("suite") or run.get("params_from_config") != ref.get("params_from_config"):
            probs.append(f"it_{label}: 기반 저장점 채점과 묶음·생성 잎 불일치")
    return probs


def _config() -> dict:
    return yaml.safe_load((ROOT / "recipes" / "police" / "config" / "sft.yaml").read_text("utf-8")) or {}


def _cfg_wrap() -> dict:
    # config 파일 하나는 sft 최상위 키 아래로 읽힘(read_base_config 의 모양을 흉내 — 최상위 'sft')
    raw = _config()
    return raw if "sft" in raw else {"sft": raw}


def test_a2_7_recipe_wiring():
    assert recipe_problems(_recipe(), _cfg_wrap()) == []


def _mut_run(doc, stage, rid):
    return _runs(_stages(doc)[stage])[rid]


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: _stages(d)["sft_short_gemma_lora"].update(command="train"),
        lambda d: _mut_run(d, "sft_short_gemma_lora", "b0")["params_from_config"].pop("save_epoch"),
        lambda d: _mut_run(d, "sft_short_gemma_lora", "loracpt")["outputs"].pop("epoch_point"),
        lambda d: _mut_run(d, "sft_short_gemma_lora", "loracpt")["outputs"].update(
            epoch_point=_mut_run(d, "sft_short_gemma_lora", "b0")["outputs"]["epoch_point"]
        ),
        lambda d: _stages(d)["ev_sft_point_it_gemma"]["runs"].pop(),
        lambda d: _stages(d)["ev_sft_point_gemma"]["runs"].pop(),
        lambda d: _stages(d)["ev_sft_point_gemma"]["runs"][0]["consumes"].update(
            model_native="art://sft/sft-short-b0-lora-gemma-4-12b@approved"
        ),
        lambda d: _stages(d)["ev_sft_point_gemma"]["runs"][1]["params_from_config"].update(
            engine="eval.other.engine"
        ),
        lambda d: _stages(d)["ev_sft_point_gemma"]["runs"][1]["consumes"].update(
            suite="art://pbench/suite-final-505@approved"
        ),
        lambda d: _stages(d)["sft_gemma_c_seg2"]["runs"][0]["consumes"].pop("domain_results"),
        lambda d: _stages(d)["sft_gemma_c_seg2"]["runs"][0]["consumes"].update(
            domain_results=["art://eval/ev-c-lr2-seg1-tune-gemma-4-12b@approved"]
        ),
        lambda d: _stages(d)["sft_gemma_c_seg2"]["runs"][0]["consumes"].update(
            domain_reference=["art://eval/a0-gen-watch-haerae.gemma-4-12b-it@approved"]
        ),
    ],
)
def test_a2_7_recipe_negative_control(mutate):
    doc = copy.deepcopy(_recipe())
    mutate(doc)
    assert recipe_problems(doc, _cfg_wrap()) != []


def test_a2_7_config_save_epoch_out_of_range_is_caught():
    cfg = copy.deepcopy(_cfg_wrap())
    cfg["sft"]["gemma_lora"]["save_epoch"] = cfg["sft"]["lora_arm"]["epochs"]
    assert recipe_problems(_recipe(), cfg) != []


# ───────────────────────────── A2-8 판정 스크립트(자기 시험) ─────────────────────────────

SCRIPT = ROOT / "scripts" / "ops" / "judge_gemma_repro.py"


def _selftest(path: Path, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-I", str(path), "--selftest"],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=900,
        check=False,
    )


@pytest.fixture(scope="module")
def selftest_out(tmp_path_factory):
    return _selftest(SCRIPT, tmp_path_factory.mktemp("judge_selftest"))


def test_a2_8_judge_selftest_includes_epoch_point_rows(selftest_out):
    r = selftest_out
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]
    lines = [x for x in r.stdout.splitlines() if "1바퀴 끝" in x and x.startswith("[")]
    assert len(lines) >= 3, r.stdout[-3000:]  # 없음 · 있음 · 조건 어긋남
    assert all(x.startswith("[통과]") for x in lines), lines
    m = re.search(r"자기 시험: (\d+)/(\d+) 통과", r.stdout)
    assert m and m.group(1) == m.group(2), r.stdout[-500:]
    assert any("아직 없음" in x for x in lines) and any("조건 어긋남" in x for x in lines)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('"아직 없음"', '"곧 있음"'),  # 행 없음 문구가 바뀜
        ('"1바퀴 끝 − final"', '"1바퀴 끝 대 final"'),  # 값 행 머리가 바뀜
        ("1바퀴 끝 — 조건 어긋남 — ", "1바퀴 끝 — 어긋남 — "),  # 어긋남 행 문구가 바뀜(자기 시험의 기대 문구는 그대로)
    ],
)
def test_a2_8_judge_selftest_catches_broken_script(tmp_path, old, new):
    """음성 대조 — 스크립트의 1바퀴 끝 행 문구를 한 군데 깨뜨린 사본은 자기 시험이 실패한다."""
    src = SCRIPT.read_text(encoding="utf-8")
    assert old in src, f"깨뜨릴 자리({old})를 못 찾음 — 시험을 맞춰 고쳐야 함"
    broken = tmp_path / "judge_broken.py"
    broken.write_text(src.replace(old, new), encoding="utf-8")
    r = _selftest(broken, tmp_path)
    assert r.returncode != 0, "깨뜨린 사본이 자기 시험을 통과함"
