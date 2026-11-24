# SPDX-License-Identifier: Apache-2.0
"""cpt 판 3 구현 회차 C1 — 구현자 몫의 최소 자기 시험(docs/tools/cpt.md §15.3·§15.4·§15.13·§15.15). 계약 전수·골든·음성 대조 확장은 test-engineer 몫.

A 빠른 묶음(workspace 환경, torch 없음): 일정 식·구간별 순서·시작 전 검사 갈래(재가열·감쇠 몫 대조·명령 맞춤·빈 값)·일정 재계산 음성 대조·판 2 정체.
B CPU 전 경로(train-hf 인터프리터, GPU 없음 — tests/cpu_cli_driver.py): wsd·warmup_stable 학습 → 산출 검사 → 재가열 거부, 판 2 경로 바이트 = 옛 코드 골든.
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
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))
sys.path.insert(0, str(HERE.parent / "src"))

import ckpt_fx as KF  # noqa: E402
import cpt_fx as FX  # noqa: E402
from pmodel_cpt import binidx as BX  # noqa: E402
from pmodel_cpt import checks  # noqa: E402
from pmodel_cpt import schedule as SC  # noqa: E402
from pmodel_cpt.params import TrainParams  # noqa: E402
from pydantic import ValidationError  # noqa: E402

LINE = "sha256:" + "ab" * 32
EOS = 257
GOLDEN = HERE / "fixtures" / "c1_legacy_golden.json"
DRIVER = HERE / "cpu_cli_driver.py"


# ───────────────────────────── 재료 ─────────────────────────────


def _idx(lengths: list[int]) -> bytes:
    n = len(lengths)
    ptr, acc = [], 0
    for x in lengths:
        ptr.append(acc)
        acc += 4 * x
    return (
        b"MMIDIDX\x00\x00"
        + struct.pack("<Q", 1)
        + struct.pack("<B", 4)
        + struct.pack("<QQ", n, n + 1)
        + struct.pack(f"<{n}i", *lengths)
        + struct.pack(f"<{n}q", *ptr)
        + struct.pack(f"<{n + 1}q", *range(n + 1))
    )


def make_phased_binidx(
    out: Path,
    *,
    eos: int = EOS,
    line: str = LINE,
    main: list[list[int]],
    anneal: list[list[int]],
    name: str = "blend",
    nominal: float = 0.2,
    tolerance: float | None = None,
    realized: float | None = None,
    ok: bool | None = None,
    shares: bool = True,
    bos_prefix: list[int] | None = None,
    doc_unit: str | None = "occurrence",
) -> Path:
    """mix blend 산출 꼴(mix.md §19.4.1 ⑪·§27.3)을 손으로 지은 작은 구간 있는 binidx — 실제 mix 코드·실데이터를 쓰지 않음.
    measures 의 mix.shares.anneal_tokens 는 기본으로 산출에서 센 값(정상 산출), 인자로 일부러 어긋나게 할 수 있음(음성 대조).
    bos_prefix(판 3 C2 — 문서 접두 칸 값, 문서에는 호출자가 이미 붙여 줌)·doc_unit(None = 칸 없음 — 마스킹 단위 음성 대조)."""
    reg, blk = FX.make_registry(out, name=f"{name}-ids"), FX.make_blocklist(out, name=f"{name}-blk")
    t_main = sum(len(d) for d in main)
    t_ann = sum(len(d) for d in anneal)
    total = t_main + t_ann
    real = t_ann / total if realized is None else realized
    tol = max(0.02, max(len(d) for d in main + anneal) / total) if tolerance is None else tolerance

    def write(p: Path) -> None:
        (p / "data").mkdir()
        rows, phases = [], []
        for ph, docs in (("main", main), ("anneal", anneal)):
            flat = [t for d in docs for t in d]
            (p / "data" / f"{ph}.bin").write_bytes(struct.pack(f"<{len(flat)}i", *flat))
            (p / "data" / f"{ph}.idx").write_bytes(_idx([len(d) for d in docs]))
            tok = sum(len(d) for d in docs)
            phases.append(
                {
                    "name": ph,
                    "token_share": tok / total,
                    "datasets": [
                        {
                            "name": ph,
                            "path": f"data/{ph}",
                            "docs": len(docs),
                            "tokens": tok,
                            "parent_role": "corpus",
                            "doc_role": "corpus",
                            "weight": 1.0,
                        }
                    ],
                }
            )
            rows += [
                {
                    "dataset": ph,
                    "index": i,
                    "doc_id": f"{ph}-doc-{i:04d}",
                    "tokens": len(d),
                    "doc_role": "corpus",
                    "phase": ph,
                    "occurrence": 0,
                }
                for i, d in enumerate(docs)
            ]
        blend = {
            "format": "megatron-mmidx-1",
            "dtype": "int32",
            "tokenizer_line": line,
            "doc_sep_id": eos,
            "bos_prefix_ids": list(bos_prefix or []),
            "seq_len_hint": None,
            "render": "test",
            **({"doc_unit": doc_unit} if doc_unit is not None else {}),
            "phases": phases,
            "anneal_share": nominal,
        }
        (p / "blend.json").write_text(json.dumps(blend, sort_keys=True, indent=1))
        (p / "docs.jsonl.zst").write_bytes(FX._zst(rows))
        (p / "qa_items.jsonl.zst").write_bytes(FX._zst([]))
        (p / "exposure.jsonl.zst").write_bytes(FX._zst([]))

    params: dict[str, Any] = {
        "registry": FX.ref(out, reg),
        "blocklist": FX.ref(out, blk),
        "anneal_share": nominal,
    }
    row = {
        "key": "cpt.anneal_share",
        "kind": "target",
        "nominal": nominal,
        "realized": real,
        "tolerance": tol,
        "basis": "tokens",
        "ok": (abs(real - nominal) <= tol + 1e-12) if ok is None else ok,
    }
    meas = {"mix.blocklist_residual": 0, "mix.blocklist_dropped": 0}
    if shares:
        meas["mix.shares"] = {"anneal_tokens": row}
    return FX.commit(
        out,
        tool="mix",
        name=name,
        type_="binidx",
        params=params,
        write=write,
        parents=[
            {"role": "registry", "content_id": params["registry"]["content_id"]},
            {"role": "blocklist", "content_id": params["blocklist"]["content_id"]},
        ],
        measures=meas,
        tokenizer_line=line,
        command="blend",
    )


def _docs(seed: int, n: int, *, eos: int = EOS, mean_len: int = 60) -> list[list[int]]:
    return FX.synth_docs(seed, n, vocab=258, eos=eos, mean_len=mean_len)


def wsd_bundle(
    out: Path,
    train: Path,
    init: Path,
    *,
    decay: str = "wsd",
    floor: str | None = "zero",
    lr: float | None = 3e-3,
    budget: int | None = None,
    seq_len: int = 16,
    micro_batch: int = 2,
    warmup_min: int = 2,
    limit: int | None = None,
    names: dict[str, str] | None = None,
) -> dict[str, Any]:
    b = FX.cpt_bundle(out, train, init, seq_len=seq_len, micro_batch=micro_batch, names=names)
    p = b["params"]
    p["schedule"] = {
        "budget_tokens": budget,
        "seq_len": seq_len,
        "micro_batch": micro_batch,
        "grad_accum": 1,
        "warmup_share": 0.01,
        "warmup_min_steps": warmup_min,
        "decay": decay,
        "seed": 0,
        "dtype": "bf16",
    }
    if lr is not None:
        p["lr_peak"] = lr
    if floor is not None:
        p["decay_floor"] = floor
    p["limit"] = limit
    return b


def _fails(plan) -> set[tuple[str, str]]:
    return {(f.item, f.error) for f in plan.failures}


C1_ITEMS = {
    "params.schema",
    "params.command_fit",
    "params.values_present",
    "edges.anneal_phase",
    "edges.seq_len",
    "params.no_rewarm",
}


def _c1_fails(plan) -> set[tuple[str, str]]:
    return {x for x in _fails(plan) if x[0] in C1_ITEMS}


# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────


def test_wsd_formula_points():
    s = SC.SchedulePlan(
        "wsd", total=50, warmup=5, lr_peak=1e-3, anneal_start=41, floor_name="tenth"
    )
    lrs = s.lrs(50)
    assert lrs[4] == 1e-3 and lrs[0] == pytest.approx(2e-4)  # s = W 정점, 예열 선형
    assert all(x == 1e-3 for x in lrs[5:40])  # W < s < A 일정 유지
    assert lrs[40] == 1e-3  # s = A 정점
    assert lrs[49] == pytest.approx(1e-4)  # s = T 바닥(tenth)
    assert all(b < a for a, b in zip(lrs[40:], lrs[41:], strict=False))  # 감쇠 구간 줄곧 내려감
    assert [s.phase_at(x) for x in (5, 6, 40, 41, 50)] == [
        "warmup",
        "stable",
        "stable",
        "anneal",
        "anneal",
    ]
    assert s.record(50, 800)["phase_at_end"] == "anneal"
    assert s.record(30, 480)["phase_at_end"] == "stable"


def test_warmup_stable_never_decays_and_uses_own_t():
    # 탐침 95 걸음 → W = max(20, round(0.95)) = 20(이 run 의 T 기준 — 본 학습 T 로 세면 W 가 훨씬 큼)
    w = SC.warmup_steps_of(0.01, 20, 95)
    assert w == 20
    s = SC.SchedulePlan("warmup_stable", total=95, warmup=w, lr_peak=5e-5)
    lrs = s.lrs(95)
    assert all(b >= a for a, b in zip(lrs, lrs[1:], strict=False)) and lrs[-1] == 5e-5
    assert s.record(95, 1)["phase_at_end"] == "stable" and s.measure(95)["floor"] is None
    # 몫 쪽이 이기는 경로·반올림(파이썬 round — 짝수 반올림): 0.1 × 189 = 18.9 → 19, 0.25 × 10 = 2.5 → 2
    assert SC.warmup_steps_of(0.1, 2, 189) == 19 and SC.warmup_steps_of(0.25, 0, 10) == 2
    # 음성 대조: 본 학습 T(예: 9,000 걸음)로 센 예열이면 탐침 대부분이 예열
    assert SC.warmup_steps_of(0.01, 20, 9000) == 90 > 95 * 0.9


def test_linear_to_zero_is_v1_formula():
    from pmodel_cpt.engines.hf import lr_at  # noqa: PLC0415 — 판 1 이름 그대로

    s = SC.SchedulePlan("linear_to_zero", total=40, warmup=5, lr_peak=3e-3)
    assert s.lrs(40) == [lr_at(i, 40, 5, 3e-3) for i in range(1, 41)]
    assert lr_at is SC.lr_at


def test_schedule_conditions():
    assert SC.SchedulePlan(
        "wsd", 10, 8, 1.0, anneal_start=9, floor_name="zero"
    ).problems()  # W < A − 1 불만족
    assert SC.SchedulePlan(
        "wsd", 10, 2, 1.0, anneal_start=9, floor_name="zero"
    ).problems()  # T − A = 1
    assert not SC.SchedulePlan("wsd", 10, 2, 1.0, anneal_start=8, floor_name="zero").problems()
    assert SC.SchedulePlan("warmup_stable", 5, 5, 1.0).problems()  # W < T 불만족
    assert SC.SchedulePlan("wsd", 10, 2, 1.0, anneal_start=None, floor_name="zero").problems()


def test_phased_order_is_per_phase_and_step_aligned(tmp_path):
    out = tmp_path / "o"
    main, ann = _docs(1, 40), _docs(2, 12)
    b = make_phased_binidx(out, main=main, anneal=ann)
    asm = BX.assemble_phased(b, 0, 16, 2)
    ph = {x["name"]: x for x in asm["phases"]}
    assert asm["anneal_start"] == ph["main"]["steps"] + 1 == ph["anneal"]["first_step"]
    assert ph["main"]["tokens"] == sum(map(len, main)) and ph["anneal"]["tokens"] == sum(
        map(len, ann)
    )
    assert len(asm["stream"]) == asm["steps_available"] * 32
    assert asm["keys"][: len(main)] == BX.phase_order_keys(
        "main", [{"dataset": "main", "index": i} for i in range(len(main))], 0
    )
    assert all(k.startswith("main:main:") for k in asm["keys"][: len(main)])
    assert all(k.startswith("anneal:anneal:") for k in asm["keys"][len(main) :])
    # 감쇠 구간 첫 걸음의 토큰 = anneal 구간 열의 첫 조각(걸음이 구간에 걸치지 않음)
    a0 = (asm["anneal_start"] - 1) * 32
    assert BX.chunk_sha256(asm["stream"][a0 : a0 + 16], 0, 16) == ph["anneal"]["first_sha256"]
    assert asm["order_sha256"] == BX.assemble_phased(b, 0, 16, 2)["order_sha256"]
    assert asm["order_sha256"] != BX.assemble_phased(b, 1, 16, 2)["order_sha256"]
    # 경계 검사 통과(구간 있는 꼴 — qa_items·exposure 허용)
    m = json.loads((b / "manifest.json").read_text())
    assert BX.boundary_problems(b, m, out) == []


def _phased_world(out: Path, **kw) -> tuple[Path, Path]:
    b = make_phased_binidx(out, main=_docs(1, 60), anneal=_docs(2, 16), **kw)
    return b, FX.make_fake_checkpoint(out, line=LINE)


def test_precheck_phased_wsd_plan(tmp_path):
    out = tmp_path / "o"
    b, init = _phased_world(out)
    plan = checks.precheck(wsd_bundle(out, b, init)["params"], out)
    assert not _c1_fails(plan), plan.failures
    lay = checks.phase_layout(b, 16, 2)
    assert plan.schedule is not None and plan.schedule.decay == "wsd"
    assert (
        plan.steps_total == lay["steps_available"]
        and plan.schedule.anneal_start == lay["anneal_start"]
    )
    assert plan.schedule.warmup == 2 and not plan.legacy and plan.phased


@pytest.mark.parametrize(
    ("over", "want"),
    [
        (
            {"decay": "warmup_stable", "floor": "zero", "budget": 640},
            ("params.command_fit", "param_invalid"),
        ),
        ({"floor": None}, ("params.schema", "param_invalid")),
        ({"floor": "probe"}, ("params.values_present", "param_value_missing")),
        ({"lr": None}, ("params.schema", "param_invalid")),  # 두 자리 모두 없음
        (
            {"budget": 320},
            ("params.schema", "param_invalid"),
        ),  # T − A < 2(정수 예산이 main 안에서 끝남)
        ({"warmup_min": 500}, ("params.schema", "param_invalid")),  # W < A − 1 불만족
    ],
)
def test_precheck_param_negatives(tmp_path, over, want):
    out = tmp_path / "o"
    b, init = _phased_world(out)
    plan = checks.precheck(wsd_bundle(out, b, init, **over)["params"], out)
    assert want in _fails(plan), plan.failures


def test_lr_peak_two_places_and_null(tmp_path):
    out = tmp_path / "o"
    b, init = _phased_world(out)
    p = wsd_bundle(out, b, init)["params"]
    p["schedule"]["lr_peak"] = 1e-3
    assert ("params.schema", "param_invalid") in _fails(checks.precheck(p, out))
    p = wsd_bundle(out, b, init, lr=None)["params"]
    p["lr_peak"] = None  # config cpt.training.lr_peak = null(탐침 전)
    assert ("params.values_present", "param_value_missing") in _fails(checks.precheck(p, out))


def test_warmup_fields_by_decay():
    base = {
        "budget_tokens": 1,
        "seq_len": 16,
        "micro_batch": 1,
        "grad_accum": 1,
        "seed": 0,
        "dtype": "bf16",
    }
    from pmodel_cpt.params import Schedule  # noqa: PLC0415

    with pytest.raises(ValidationError):
        Schedule.model_validate(
            {**base, "decay": "wsd", "warmup_steps": 5, "warmup_share": 0.01, "warmup_min_steps": 2}
        )
    with pytest.raises(ValidationError):
        Schedule.model_validate({**base, "decay": "wsd", "warmup_share": 0.01})
    with pytest.raises(ValidationError):
        Schedule.model_validate(
            {**base, "decay": "linear_to_zero", "warmup_steps": 5, "warmup_share": 0.01}
        )
    Schedule.model_validate(
        {**base, "decay": "warmup_stable", "warmup_share": 0.01, "warmup_min_steps": 2}
    )


def test_wsd_and_null_budget_need_phases(tmp_path):
    out = tmp_path / "o"
    reg, blk = FX.make_registry(out), FX.make_blocklist(out)
    flat = FX.make_binidx(
        out,
        registry=reg,
        blocklist=blk,
        tokenizer_line=LINE,
        eos=EOS,
        vocab=258,
        datasets={"d": _docs(3, 60)},
    )
    init = FX.make_fake_checkpoint(out, line=LINE)
    plan = checks.precheck(wsd_bundle(out, flat, init)["params"], out)  # budget null + 구간 없음
    assert ("params.schema", "param_invalid") in _fails(plan)
    plan = checks.precheck(
        wsd_bundle(out, flat, init, budget=4000)["params"], out
    )  # wsd + 구간 없음
    assert ("params.schema", "param_invalid") in _fails(plan)


@pytest.mark.parametrize("phase_at_end", ["anneal", "stable", None])
def test_no_rewarm(tmp_path, phase_at_end):
    out = tmp_path / "o"
    b = make_phased_binidx(out, main=_docs(1, 60), anneal=_docs(2, 16))
    extra = (
        {
            "schedule": {
                "decay": "wsd",
                "phase_at_end": phase_at_end,
                "lr_end": 0.0,
                "steps": 9,
                "tokens_seen": 9,
            }
        }
        if phase_at_end
        else None
    )
    init = FX.make_fake_checkpoint(out, line=LINE, meta_extra=extra)
    plan = checks.precheck(wsd_bundle(out, b, init)["params"], out)
    got = ("params.no_rewarm", "rewarm_forbidden") in _fails(plan)
    assert got == (phase_at_end == "anneal"), plan.failures


@pytest.mark.parametrize(
    ("kw", "bad"),
    [
        ({}, False),  # 정상 산출
        ({"realized": 0.5}, True),  # mix 기록값이 .idx 재셈과 다름(감쇠 경계가 blend 와 다름)
        ({"ok": False}, True),  # mix 가 허용 밖이라 적음
        ({"shares": False}, True),  # 기록 없음
        ({"nominal": 0.05, "tolerance": 0.001, "ok": True}, True),  # ok 칸이 값과 어긋남
    ],
)
def test_anneal_phase_against_mix_record(tmp_path, kw, bad):
    out = tmp_path / "o"
    b, init = _phased_world(out, **kw)
    plan = checks.precheck(wsd_bundle(out, b, init)["params"], out)
    assert (("edges.anneal_phase", "input_invalid") in _fails(plan)) == bad, plan.failures


def test_anneal_phase_accepts_mix_tolerance_not_step_rule(tmp_path):
    """mix 허용(max(share_abs, 가장 큰 등장 몫)) 안의 정상 산출은 받는다 — 걸음 단위 차는 대조하지 않음(§15.4 〔PT6〕)."""
    out = tmp_path / "o"
    b, init = _phased_world(out, nominal=0.25, tolerance=0.2)
    plan = checks.precheck(wsd_bundle(out, b, init)["params"], out)
    assert ("edges.anneal_phase", "input_invalid") not in _fails(plan), plan.failures


def _fake_run(
    tmp: Path, sched: SC.SchedulePlan, lrs: list[float], *, record: dict | None
) -> tuple[Path, Path]:
    fin, tr = tmp / "final", tmp / "trace"
    fin.mkdir(parents=True)
    tr.mkdir(parents=True)
    rows = [
        {"step": i, "tokens": i * 32, "loss": 1.0, "lr": x, "grad_norm": 0.5}
        for i, x in enumerate(lrs, 1)
    ]
    (tr / "trace.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    meta: dict[str, Any] = {"step": len(lrs), "tokens_seen": len(lrs) * 32}
    if record is not None:
        meta["schedule"] = record
    (fin / "checkpoint.json").write_text(json.dumps(meta))
    return fin, tr


def test_schedule_recompute_catches_shifted_anneal_and_decaying_probe(tmp_path):
    out = tmp_path / "o"
    b, init = _phased_world(out)
    p = TrainParams.model_validate(wsd_bundle(out, b, init)["params"])
    sched = checks.recompute_schedule(p, b)
    total = sched.total
    good = sched.lrs(total)
    fin, tr = _fake_run(tmp_path / "ok", sched, good, record=sched.record(total, total * 32))
    assert checks.schedule_recompute_problems(fin, tr, p, b) == []
    # 음성 대조 ① 감쇠 시작을 한 걸음 미룬 일정
    shifted = SC.SchedulePlan(
        "wsd",
        total,
        sched.warmup,
        sched.lr_peak,
        anneal_start=sched.anneal_start + 1,
        floor_name="zero",
    )
    fin, tr = _fake_run(
        tmp_path / "shift", shifted, shifted.lrs(total), record=sched.record(total, total * 32)
    )
    assert any(
        "cpt.schedule_recompute" in x for x in checks.schedule_recompute_problems(fin, tr, p, b)
    )
    # 음성 대조 ② warmup_stable 인데 감쇠하는 trace
    q = TrainParams.model_validate(
        wsd_bundle(out, b, init, decay="warmup_stable", floor=None, budget=640)["params"]
    )
    ws = checks.recompute_schedule(q, b)
    decaying = SC.SchedulePlan(
        "wsd", ws.total, ws.warmup, ws.lr_peak, anneal_start=ws.total - 3, floor_name="zero"
    )
    fin, tr = _fake_run(
        tmp_path / "ws", ws, decaying.lrs(ws.total), record=ws.record(ws.total, ws.total * 32)
    )
    probs = checks.schedule_recompute_problems(fin, tr, q, b)
    assert any("warmup_stable 인데 학습률이 내려감" in x for x in probs), probs
    fin, tr = _fake_run(
        tmp_path / "ws-ok", ws, ws.lrs(ws.total), record=ws.record(ws.total, ws.total * 32)
    )
    assert checks.schedule_recompute_problems(fin, tr, q, b) == []
    # 음성 대조 ③ schedule 칸이 없거나 다름
    fin, tr = _fake_run(tmp_path / "norec", sched, good, record=None)
    assert any(
        "checkpoint.json schedule" in x for x in checks.schedule_recompute_problems(fin, tr, p, b)
    )


def test_legacy_identity_unchanged(tmp_path):
    """판 2 tiny 일정(linear_to_zero, schedule 9칸)의 정체 입력은 옛 모양 그대로 — 새 칸·새 파라미터가 끼지 않음(§15.12 첫 줄)."""
    out = tmp_path / "o"
    reg, blk = FX.make_registry(out), FX.make_blocklist(out)
    b = FX.make_binidx(
        out,
        registry=reg,
        blocklist=blk,
        tokenizer_line=LINE,
        eos=EOS,
        vocab=258,
        datasets={"d": _docs(3, 30)},
    )
    init = FX.make_fake_checkpoint(out, line=LINE)
    raw = FX.cpt_bundle(out, b, init)["params"]
    d = checks.params_for_identity(TrainParams.model_validate(raw))
    assert d["schedule"] == raw["schedule"]
    assert "lr_peak" not in d and "decay_floor" not in d
    assert set(d) == {
        "train",
        "init",
        "engine",
        "schedule",
        "training_method",
        "limit",
    }  # gpus·gpu_memory_gb 는 R-M1 부터 cache_ignore(cpt.md §14.7) — 정체 입력에서 빠짐


def test_clip_constant_matches_engine():
    from pmodel_cpt.engines.hf import OPT_V1  # noqa: PLC0415

    assert OPT_V1["clip_grad_norm"] == checks.CLIP_GRAD_NORM


# ───────────────────────────── B. CPU 전 경로(train-hf) ─────────────────────────────

HAS_HF = KF.TRAIN_PY.exists()
needs_hf = pytest.mark.skipif(not HAS_HF, reason="train-hf 인터프리터 없음")


def run_cli(
    bundle: dict[str, Any], out: Path, run_dir: Path, *, src: Path | None = None
) -> subprocess.CompletedProcess:
    pfile = run_dir / "params.json"
    run_dir.mkdir(parents=True, exist_ok=True)
    pfile.write_text(json.dumps(bundle), encoding="utf-8")
    env = {
        **os.environ,
        "PYTHONPATH": str(src or HERE.parent / "src"),
        "OMP_NUM_THREADS": "2",
        "CUDA_VISIBLE_DEVICES": "",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "CUBLAS_WORKSPACE_CONFIG": ":4096:8",
    }
    return subprocess.run(
        [
            str(KF.TRAIN_PY),
            "-P",
            str(DRIVER),
            "train",
            "--params",
            str(pfile),
            "--out",
            str(out),
            "--run-dir",
            str(run_dir),
        ],
        env=env,
        cwd=str(out.parent),
        capture_output=True,
        text=True,
        timeout=900,
        check=False,
    )


def real_init(tmp: Path, out: Path) -> Path:
    cache = KF.make_fake_hf_cache(tmp / "hf")
    r = KF.run_tool(
        "ckpt",
        "import",
        KF.ckpt_bundle(),
        out,
        tmp / "runs" / "ckpt",
        env={"HF_HUB_CACHE": str(cache)},
    )
    assert r.returncode == 0, r.stderr
    return next(out.glob("ckpt/tiny-init/*/"))


def _init_line_sep(init: Path) -> tuple[str, int]:
    return (
        json.loads((init / "manifest.json").read_text())["tokenizer_line"],
        json.loads((init / "tokenizer-audit.json").read_text())["doc_sep_id"],
    )


@pytest.fixture(scope="module")
def hf_world(tmp_path_factory):
    if not HAS_HF:
        pytest.skip("train-hf 인터프리터 없음")
    w = tmp_path_factory.mktemp("c1_cpu")
    out = w / "output"
    out.mkdir()
    init = real_init(w, out)
    line, sep = _init_line_sep(init)
    b = make_phased_binidx(
        out,
        eos=sep,
        line=line,
        main=_docs(11, 120, eos=sep, mean_len=40),
        anneal=_docs(12, 30, eos=sep, mean_len=40),
    )
    return w, out, init, b


def _read(d: Path, name: str) -> Any:
    return json.loads((d / name).read_text())


@pytest.mark.slow
@needs_hf
def test_cpu_wsd_run_then_rewarm_refused(hf_world):
    w, out, init, b = hf_world
    names = {"final": "c1-wsd", "trace": "c1-wsd-trace"}
    r = run_cli(wsd_bundle(out, b, init, floor="hundredth", names=names), out, w / "runs" / "wsd")
    assert r.returncode == 0, r.stderr[-6000:] + r.stdout[-2000:]
    st = _read(w / "runs" / "wsd", "status.json")
    fin, tr = out / st["final"], out / st["trace"]
    meta = _read(fin, "checkpoint.json")
    rows = [json.loads(x) for x in (tr / "trace.jsonl").read_text().splitlines()]
    meas = _read(fin, "measures.json")
    sch = meas["cpt.schedule"]
    assert meta["schedule"]["phase_at_end"] == "anneal" and meta["schedule"]["steps"] == len(rows)
    assert sch["anneal_start_step"] == meas["cpt.phases"]["main"]["steps"] + 1
    assert rows[-1]["lr"] == pytest.approx(3e-3 * 0.01) and max(r["lr"] for r in rows) == 3e-3
    # 걸음 시간은 trace 밖(C2 — D2-0576 ②: trace 바이트 결정성) → trace 산출의 logs/step_seconds.json
    assert all("step_seconds" not in r and type(r["clipped"]) is bool for r in rows)
    assert len(_read(tr / "logs", "step_seconds.json")["step_seconds"]) == len(rows)
    do = _read(tr, "data_order.json")
    assert do["order_rule"] == "sha256-doc-phase-1" and [p["name"] for p in do["phases"]] == [
        "main",
        "anneal",
    ]
    assert isinstance(meas["cpt.tail_tokens_dropped"], dict)
    # 바닥까지 내린 체크포인트에서 다시 예열 → 거부(종료 코드 2, status 에 rewarm_forbidden)
    fin_m = _read(fin, "manifest.json")
    assert fin_m["contract_version"] == 4  # 판 4(§15.33 — C-cb)
    r2 = run_cli(
        wsd_bundle(out, b, fin, names={"final": "c1-rewarm", "trace": "c1-rewarm-trace"}),
        out,
        w / "runs" / "rewarm",
    )
    assert r2.returncode == 2, r2.stderr[-3000:]
    assert _read(w / "runs" / "rewarm", "status.json")["error_type"] == "rewarm_forbidden"


@pytest.mark.slow
@needs_hf
def test_cpu_warmup_stable_probe(hf_world):
    w, out, init, b = hf_world
    names = {"final": "c1-probe", "trace": "c1-probe-trace"}
    r = run_cli(
        wsd_bundle(
            out,
            b,
            init,
            decay="warmup_stable",
            floor=None,
            budget=16 * 2 * 30,
            warmup_min=4,
            names=names,
        ),
        out,
        w / "runs" / "probe",
    )
    assert r.returncode == 0, r.stderr[-6000:] + r.stdout[-2000:]
    st = _read(w / "runs" / "probe", "status.json")
    meta = _read(out / st["final"], "checkpoint.json")
    rows = [json.loads(x) for x in (out / st["trace"] / "trace.jsonl").read_text().splitlines()]
    assert len(rows) == 30 and meta["schedule"]["phase_at_end"] == "stable"
    lrs = [x["lr"] for x in rows]
    assert lrs[3] == 3e-3 and all(b2 >= a for a, b2 in zip(lrs, lrs[1:], strict=False))
    # 감쇠 없이 끝난 체크포인트에서는 예열로 시작해도 재가열이 아님
    from pmodel_cpt._vendor import manifest as M  # noqa: PLC0415

    plan_meta = M.read_manifest(out / st["final"])
    assert plan_meta["type"] == "checkpoint_native"


def legacy_world(w: Path) -> tuple[Path, Path, Path]:
    out = w / "output"
    out.mkdir(parents=True)
    init = real_init(w, out)
    line, sep = _init_line_sep(init)
    reg, blk = FX.make_registry(out), FX.make_blocklist(out)
    b = FX.make_binidx(
        out,
        registry=reg,
        blocklist=blk,
        tokenizer_line=line,
        eos=sep,
        vocab=258,
        datasets={"d": _docs(5, 80, eos=sep, mean_len=50)},
    )
    return out, init, b


LEGACY_FILES = (
    ("final", "checkpoint.json"),
    ("final", "model/model.safetensors"),
    ("final", "model/config.json"),
    ("trace", "trace.jsonl"),
    ("trace", "data_order.json"),
)


def legacy_hashes(w: Path, src: Path | None = None) -> dict[str, Any]:
    """판 2 경로(구간 없는 binidx + linear_to_zero, tiny 일정 꼴) 산출 파일 sha256 과 resolved_config 의 params 해시."""
    out, init, b = legacy_world(w)
    bundle = FX.cpt_bundle(out, b, init, budget_tokens=16 * 4 * 12, seq_len=16, micro_batch=4)
    r = run_cli(bundle, out, w / "runs" / "legacy", src=src)
    assert r.returncode == 0, r.stderr[-6000:] + r.stdout[-2000:]
    st = _read(w / "runs" / "legacy", "status.json")
    got: dict[str, Any] = {}
    for role, rel in LEGACY_FILES:
        got[f"{role}/{rel}"] = hashlib.sha256((out / st[role] / rel).read_bytes()).hexdigest()
    for role in ("final", "trace"):
        got[f"{role}/params_hash"] = _read(out / st[role], "manifest.json")["params_hash"]
    return got


@pytest.mark.slow
@needs_hf
def test_cpu_legacy_path_bytes_equal_v2_code_golden(tmp_path):
    """판 2 호환(§15.15): 판 2 코드(커밋 2a00908 의 tools/cpt/src — 골든을 만든 코드)와 같은 합성 입력에서 학습 산출 파일 바이트·params 해시가 같다.
    골든은 같은 CPU 구동기로 판 2 코드에서 잼(만드는 법: 골든 파일의 how 칸). 계약 판이 든 resolved_config·manifest 는 대조 밖(판 3 으로 올림)."""
    want = json.loads(GOLDEN.read_text())
    got = legacy_hashes(tmp_path)
    assert got == want["hashes"], {
        k: (got.get(k), v) for k, v in want["hashes"].items() if got.get(k) != v
    }


if __name__ == "__main__":  # 골든 만들기: python test_cpt_c1.py <옛 src 경로> <작업 폴더>
    src, work = Path(sys.argv[1]), Path(sys.argv[2])
    shutil.rmtree(work, ignore_errors=True)
    print(json.dumps(legacy_hashes(work, src=src), indent=1, sort_keys=True))  # noqa: T201 — 골든 만들기 출력
