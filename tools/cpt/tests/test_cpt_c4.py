# SPDX-License-Identifier: Apache-2.0
"""cpt 판 3 구현 회차 C4(docs/tools/cpt.md §15.9·§15.22) — 출발 전 점검 preflight · 점검 대조 · 새 타입 검사 · 계약 정리 후속.

A 빠른 묶음(workspace — torch 없음): 판정 함수(점검별 실패·보고) · 지점 까닭 why · series.listed·state.shape 음성 대조 · preflight 명령 파라미터 ·
  edges.preflight_same·edges.preflight_mfu · ③ 앞 창·blend 다시 셈.
B CPU 묶음(train-hf 하위 프로세스, GPU 없음 — tests/cpu_cli_driver.py): preflight 전 경로(분할·한 장) → report 산출·단독 재검사 ·
  그 점검으로 train 시작 전 검사 통과 · 다른 자료면 preflight_mismatch · 재개 결함(옵티마이저 상태 안 불러옴)이면 점검 ④ 실패로 산출 없음 ·
  일부러 죽였다가 재개.
제품 코드의 최소 자기 시험이다(계약·골든·음성 대조의 정본은 test-engineer 몫).
"""

from __future__ import annotations

import json
import shutil
import struct
import sys
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))
sys.path.insert(0, str(HERE.parent / "src"))

import cpt_fx as FX  # noqa: E402
import test_cpt_c1 as C1  # noqa: E402
import test_cpt_c3 as C3  # noqa: E402
from pmodel_cpt import checks  # noqa: E402
from pmodel_cpt import preflight as PF  # noqa: E402
from pmodel_cpt import series as SR  # noqa: E402
from pmodel_cpt.params import TrainParams  # noqa: E402

CKPTS = C3.CKPTS


# ───────────────────────────── 재료 ─────────────────────────────


def make_blend_binidx(
    out: Path,
    *,
    eos: int = C1.EOS,
    line: str = C1.LINE,
    main: list[list[int]],
    anneal: list[list[int]],
    replay_every: int = 4,
    name: str = "pfblend",
    bad_replay_share: float | None = None,
    blend_extra: dict[str, Any] | None = None,
    row_fn: Any = None,
) -> Path:
    """blend(mix 판 8) 꼴의 작은 구간 있는 binidx — docs 줄에 kind·qa_tokens·group·source, measures 에 mix.shares(replay·anneal_tokens)·
    mix.adequacy(required_tokens·repeats 등)·mix.tokens_total 을 산출에서 센 값으로(정상). bad_replay_share 면 replay 실현 몫을 일부러 틀리게(음성 대조).
    실제 mix 코드·실데이터를 쓰지 않음."""
    reg, blk = FX.make_registry(out, name=f"{name}-ids"), FX.make_blocklist(out, name=f"{name}-blk")
    rows: list[dict[str, Any]] = []
    req = {"total": 0, "domain_text": 0, "domain_qa": 0, "replay": 0, "main": 0, "anneal": 0}
    for ph, docs in (("main", main), ("anneal", anneal)):
        for i, d in enumerate(docs):
            rep = i % replay_every == 0
            q = 0 if rep else min(2, len(d) - 1)
            rows.append(
                {
                    "dataset": ph,
                    "index": i,
                    "doc_id": f"{ph}-doc-{i:04d}",
                    "tokens": len(d),
                    "qa_tokens": q,
                    "doc_role": "corpus",
                    "phase": ph,
                    "occurrence": 0,
                    "kind": "replay" if rep else "domain",
                    "group": None if rep else ("law" if i % 2 else "precedent"),
                    "source": "web" if rep else "law",
                    "channel": "web" if rep else None,
                }
            )
            req["total"] += len(d)
            req[ph] += len(d)
            if rep:
                req["replay"] += len(d)
            else:
                req["domain_text"] += len(d) - q
                req["domain_qa"] += q
    occ_max: dict[Any, int] = {}
    if row_fn is not None:  # docs 줄 칸 바꾸기(닫힌 책 표지 등 — 구현 회차 C-cb 시험). 기본 None = 그대로
        row_fn(rows)
        req = {"total": 0, "domain_text": 0, "domain_qa": 0, "replay": 0, "main": 0, "anneal": 0}
        occ: dict[str, int] = {}
        for r in rows:  # 바꾼 줄에서 blend 보고를 다시 셈(문답 문서는 등장이 아님 — mix.md §38.2 ⑤)
            req["total"] += r["tokens"]
            req[r["phase"]] += r["tokens"]
            if r["kind"] == "replay":
                req["replay"] += r["tokens"]
                continue
            req["domain_text"] += r["tokens"] - r["qa_tokens"]
            req["domain_qa"] += r["qa_tokens"]
            if not r.get("closed_book"):
                occ[r["doc_id"]] = occ.get(r["doc_id"], 0) + 1
                occ_max[r["group"]] = max(occ_max.get(r["group"], 0), occ[r["doc_id"]])
    total = req["total"]
    groups: dict[str, dict[str, Any]] = {}
    for r in rows:
        if r["kind"] == "domain":
            g = groups.setdefault(
                r["group"], {"cap": 1, "docs": 0, "occurrences_max": occ_max.get(r["group"], 1), "docs_at_cap": 0}
            )
            g["docs"] += 1
            g["docs_at_cap"] += 1

    def write(p: Path) -> None:
        (p / "data").mkdir()
        phases = []
        for ph, docs in (("main", main), ("anneal", anneal)):
            flat = [t for d in docs for t in d]
            (p / "data" / f"{ph}.bin").write_bytes(struct.pack(f"<{len(flat)}i", *flat))
            (p / "data" / f"{ph}.idx").write_bytes(C1._idx([len(d) for d in docs]))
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
        blend = {
            "format": "megatron-mmidx-1",
            "dtype": "int32",
            "tokenizer_line": line,
            "doc_sep_id": eos,
            "bos_prefix_ids": [],
            "seq_len_hint": None,
            "render": "test",
            "doc_unit": "occurrence",
            "phases": phases,
            "anneal_share": 0.2,
            **(blend_extra or {}),
        }
        (p / "blend.json").write_text(json.dumps(blend, sort_keys=True, indent=1))
        (p / "docs.jsonl.zst").write_bytes(FX._zst(rows))
        (p / "qa_items.jsonl.zst").write_bytes(FX._zst([]))
        (p / "exposure.jsonl.zst").write_bytes(FX._zst([]))

    real_ann = req["anneal"] / total
    tol = max(0.02, max(len(d) for d in main + anneal) / total)
    meas = {
        "mix.blocklist_residual": 0,
        "mix.blocklist_dropped": 0,
        "mix.tokens_total": total,
        "mix.shares": {
            "anneal_tokens": {"key": "cpt.anneal_share", "kind": "target", "nominal": 0.2, "realized": real_ann,
                              "tolerance": tol, "basis": "tokens", "ok": abs(real_ann - 0.2) <= tol},
            "replay": {"key": "cpt.replay_ratio", "kind": "target", "nominal": 0.25,
                       "realized": bad_replay_share if bad_replay_share is not None else req["replay"] / total,
                       "tolerance": 0.02, "basis": "tokens", "ok": True, "enforced": False},
        },
        "mix.adequacy": {
            "required_tokens": {k: req[k] for k in ("total", "domain_text", "domain_qa", "replay")}
            | {"by_phase": {"main": req["main"], "anneal": req["anneal"]}},
            "budget_reference": None,
            "sources": [],
            "concentration": {},
            "repeats": {"groups": groups, "qa_item_repeat_max": 0, "qa_item_repeat_cap": 1, "replay_repeat": 0},
            "forgetting_risk": {"replay_nominal": 0.25},
        },
    }
    params = {"registry": FX.ref(out, reg), "blocklist": FX.ref(out, blk), "anneal_share": 0.2}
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


def preflight_bundle(out: Path, b: Path, init: Path, *, tag: str = "pf", **over: Any) -> dict[str, Any]:
    bd = C1.wsd_bundle(out, b, init, floor=None, lr=None, names={"report": f"c4-{tag}-report"})
    p = bd["params"]
    p.update(
        {
            "preflight_check": {
                "share": 0.25,
                "lr_peak": 3e-3,
                "mfu_report_below": 0.25,
                "doc_mask_max_throughput_loss": 0.99,
            },
            "early_window_tolerance": 0.02,
            "gpu_peak_tflops": 312.0,
            "doc_mask": True,
            "fused_loss": True,
            "checkpoints": dict(CKPTS),
            "merge": "last_k_average",
            "resume_every_tokens": 320,
        }
    )
    p.update(over)
    return bd


def _blend_world(out: Path, **kw: Any) -> tuple[Path, Path]:
    init = FX.make_fake_checkpoint(out, line=C1.LINE)
    b = make_blend_binidx(
        out, main=C1._docs(11, 120, mean_len=12), anneal=C1._docs(12, 30, mean_len=12), **kw
    )
    return b, init


# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────


def _detail_ok() -> dict[str, Any]:
    return {
        "①": {"loss_first": 5.0, "ref_loss": 5.001, "rel_diff": 2e-4, "tolerance": 2e-3},
        "②": {"max_rel_diff": 0.0, "tolerance": 1e-6},
        "③": {"early_window": {"ok": True}, "recount": {"ok": True, "fields": {}}},
        "④": {"ok": True, "problems": []},
        "⑤a": {"problems": []},
        "⑤b": {"status": "not_run"},
        "⑥": {"mfu": 0.4, "mfu_report_below": 0.25, "mfu_below_report": False,
              "memory": {"measured": True, "rel_diff": 0.1, "tolerance": 0.3}},
        "⑦": {"doc_mask": True, "loss": 0.05, "threshold": 0.1},
        "⑧": {"applicable": False},
    }


def test_judge_pass_and_reports():
    v, why = PF.judge(_detail_ok())
    assert list(v) == list(PF.CHECK_IDS)
    assert v == {**dict.fromkeys(PF.CHECK_IDS, "pass"), "⑤b": "report"}, v
    assert "⑤b" in why


@pytest.mark.parametrize(
    "check,patch,want",
    [
        ("①", {"rel_diff": 3e-3}, "fail"),
        ("②", {"max_rel_diff": 1e-5}, "fail"),
        ("③", {"early_window": {"ok": False, "diff": 0.2, "bound": 0.05}}, "fail"),
        ("③", {"recount": {"ok": False, "fields": {"shares.replay.realized": {"ok": False}}}}, "fail"),
        ("④", {"ok": False, "problems": ["걸음 9: 다름"]}, "fail"),
        ("⑤a", {"problems": ["checkpoint.files_present: 없음"]}, "fail"),
        ("⑥", {"memory": {"measured": True, "rel_diff": 0.31, "tolerance": 0.3}}, "fail"),
        ("⑥", {"memory": {"measured": True, "rel_diff": -0.31, "tolerance": 0.3}}, "fail"),
        ("⑥", {"memory": {"measured": False, "why": "cpu"}}, "report"),
        ("⑥", {"mfu": 0.2, "mfu_below_report": True}, "report"),
        ("⑦", {"loss": 0.11}, "fail"),
        ("⑦", {"doc_mask": False, "loss": 0.9}, "pass"),
        ("⑧", {"applicable": True, "recommend": "none"}, "report"),
    ],
)
def test_judge_each_check(check, patch, want):
    d = _detail_ok()
    d[check] = {**d[check], **patch}
    v, why = PF.judge(d)
    assert v[check] == want, (v, why)
    if want != "pass":
        assert why[check]
    assert all(v[c] in ("pass", "report") for c in PF.CHECK_IDS if c != check)


def test_point_whys_order_and_merge_flag():
    span = SR.plan_span("pretrain", total=56, anneal_start=46, step_tokens=32, resumed=False, limit=None)
    members = SR.merge_members(span, 3)["member_steps"]
    w = SR.point_whys(span, [64, 160, 320], 640, 3, members)
    assert sorted(w) == SR.point_steps(span, [64, 160, 320], 640, 3)
    assert w[2] == ["listed"] and w[45] == ["anneal_start"] and w[56] == ["last", "merge"]
    assert w[20] == ["every"]  # 640 토큰 = 걸음 20
    assert all(("merge" in v) == (s in members) for s, v in w.items())
    assert SR.POINT_WHY == ("listed", "every", "anneal_start", "last", "merge", "sample_last")


def test_point_why_enum_matches_types_toml():
    import tomllib  # noqa: PLC0415

    t = tomllib.loads((checks.REPO_ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml").read_text(encoding="utf-8"))
    en = t["types"]["checkpoint_series"]["enums"]
    assert tuple(en["series_point_why"]) == SR.POINT_WHY
    assert tuple(en["series_phase"]) == checks.SERIES_PHASES


def test_series_listed_negatives(tmp_path):
    art = tmp_path / "a"
    (art / "points" / "64").mkdir(parents=True)
    good = {"step_tokens": 32, "points": [{"tokens_seen": 64, "step": 2, "phase": "warmup", "merged_member": False, "why": ["listed"]}]}
    (art / "series.json").write_text(json.dumps(good))
    probs = checks.series_listed_problems(art, None, None)
    assert not [x for x in probs if x.startswith("series.listed")], probs  # 꼴은 통과(지점 경계 검사·끝 토큰은 따로 실패)
    for bad in (
        {**good["points"][0], "why": []},
        {**good["points"][0], "why": ["listed", "oops"]},
        {**good["points"][0], "merged_member": True},
        {**good["points"][0], "tokens_seen": 65},
        {**good["points"][0], "phase": "decay"},
    ):
        (art / "series.json").write_text(json.dumps({**good, "points": [bad]}))
        assert any(x.startswith("series.listed") for x in checks.series_listed_problems(art, None, None)), bad


def test_state_shape_type_check(tmp_path):
    art = tmp_path / "s"
    (art / "state").mkdir(parents=True)
    meta = {"step": 5, "tokens_seen": 160, "phase_at_end": "stable", "schedule": {}, "num_gpus": 1,
            "binidx": "x", "init": "y", "params_digest": "a" * 64, "format": "torch_save"}
    (art / "state.json").write_text(json.dumps(meta))
    (art / "state" / "progress.json").write_text(json.dumps({"step": 5, "world": 1}))
    (art / "state" / "rng_rank0.pt").write_bytes(b"x")
    assert checks.state_type_problems(art) == []
    for k, v in (("params_digest", "sha256:" + "a" * 64), ("phase_at_end", "done"), ("format", "zip"), ("num_gpus", 0)):
        (art / "state.json").write_text(json.dumps({**meta, k: v}))
        assert checks.state_type_problems(art), k
    (art / "state.json").write_text(json.dumps(meta))
    (art / "state" / "progress.json").write_text(json.dumps({"step": 4, "world": 1}))
    assert checks.state_type_problems(art)


def test_resume_digest_is_plain_hex():
    d = SR.resume_digest({"a": 1})
    assert len(d) == 64 and all(c in "0123456789abcdef" for c in d)


def _pf_fails(plan) -> set[tuple[str, str]]:
    return C3._fails(plan)


def test_preflight_command_params(tmp_path):
    out = tmp_path / "o"
    b, init = _blend_world(out)
    ok = preflight_bundle(out, b, init)["params"]
    plan = checks.precheck(ok, out, command="preflight")
    assert not _pf_fails(plan), plan.failures
    assert plan.span is not None and plan.span.last == PF.math.ceil(0.25 * plan.steps_total)
    cases = {
        "lr_peak": ({"lr_peak": 1e-3}, ("params.command_fit", "param_invalid")),
        "floor": ({"decay_floor": "zero"}, ("params.command_fit", "param_invalid")),
        "no_check": ({"preflight_check": None}, ("params.command_fit", "param_invalid")),
        "no_tol": ({"early_window_tolerance": None}, ("params.command_fit", "param_invalid")),
        "no_peak": ({"gpu_peak_tflops": None}, ("params.command_fit", "param_invalid")),
        "mfu_req": ({"mfu_min_required": 0.3}, ("params.command_fit", "param_invalid")),
        "share_big": ({"preflight_check": {**ok["preflight_check"], "share": 0.95}}, ("params.schema", "param_invalid")),
        # probe 입력은 C5 에서 받음(점검 ⑤b) — 다른 타입 산출을 잇면 입력 타입 검사가 거부
        "probe": ({"probe": ok["train"]}, ("inputs.manifest", "input_missing")),
    }
    for name, (over, want) in cases.items():
        got = _pf_fails(checks.precheck({**ok, **over}, out, command="preflight"))
        assert want in got, (name, got)
    # 점검 설정 셋은 다른 명령이 받지 않음
    tr = C1.wsd_bundle(out, b, init)["params"]
    for k in ("preflight_check", "early_window_tolerance", "gpu_peak_tflops"):
        got = _pf_fails(checks.precheck({**tr, k: ok[k]}, out, command="train"))
        assert ("params.command_fit", "param_invalid") in got, (k, got)
    # 정체: 점검 설정 기본값(없음)이면 train 의 params 해시 입력에 칸이 없음, gpu_peak_tflops 는 정체 안(§15.30 ② — 감사 TT3: MFU 측정값·관문이 기댐)
    ident = checks.params_for_identity(TrainParams.model_validate(ok))
    assert "gpu_peak_tflops" in ident and "preflight_check" in ident
    assert not {"preflight_check", "early_window_tolerance", "mfu_min_required"} & set(
        checks.params_for_identity(TrainParams.model_validate(tr))
    )


def _fake_report(out: Path, b: Path, init: Path, params: dict[str, Any], *, mfu: float | None, **eq_over: Any) -> dict[str, str]:
    eq = {**checks.equipment_of(TrainParams.model_validate(params)), **eq_over}
    rep = {"inputs": {"train": FX.ref(out, b)["content_id"], "init": FX.ref(out, init)["content_id"]}, "equipment": eq}
    art = FX.commit(
        out,
        tool="cpt",
        name=f"c4-fake-pf-{len(list(out.glob('cpt/*')))}",
        type_="cpt_preflight",
        params={"eq": eq, "mfu": mfu},
        write=lambda d: (d / "report.json").write_text(json.dumps(rep)),
        parents=[],
        measures={"cpt.throughput": {"mfu": mfu}},
    )
    return FX.ref(out, art)


def test_preflight_same_and_mfu(tmp_path):
    out = tmp_path / "o"
    b, init = _blend_world(out)
    tr = C1.wsd_bundle(out, b, init)["params"]
    ok_ref = _fake_report(out, b, init, tr, mfu=0.3)
    assert not _pf_fails(checks.precheck({**tr, "preflight": ok_ref}, out, command="train"))
    assert not _pf_fails(checks.precheck({**tr, "preflight": ok_ref, "mfu_min_required": 0.25}, out, command="train"))
    got = _pf_fails(checks.precheck({**tr, "preflight": ok_ref, "mfu_min_required": 0.35}, out, command="train"))
    assert ("edges.preflight_mfu", "mfu_below_required") in got
    for over in ({"seq_len": 32}, {"num_gpus": 2}, {"doc_mask": True}, {"fused_loss": True}, {"dtype": "fp32"}):
        bad = _fake_report(out, b, init, tr, mfu=0.3, **over)
        got = _pf_fails(checks.precheck({**tr, "preflight": bad}, out, command="train"))
        assert ("edges.preflight_same", "preflight_mismatch") in got, over
    # 다른 학습 자료로 만든 점검
    b2 = make_blend_binidx(out, main=C1._docs(21, 120, mean_len=12), anneal=C1._docs(22, 30, mean_len=12), name="other")
    bad = _fake_report(out, b2, init, tr, mfu=0.3)
    got = _pf_fails(checks.precheck({**tr, "preflight": bad}, out, command="train"))
    assert ("edges.preflight_same", "preflight_mismatch") in got
    # 일정 칸은 대조하지 않음(학습률 탐침·바닥 탐침이 본 학습 점검 하나로 — §15.2 〔PT2〕)
    ws = C1.wsd_bundle(out, b, init, decay="warmup_stable", floor=None, lr=7e-4)["params"]
    assert not _pf_fails(checks.precheck({**ws, "preflight": ok_ref}, out, command="train"))
    # mfu_min_required 는 점검 입력이 있어야
    got = _pf_fails(checks.precheck({**tr, "mfu_min_required": 0.25}, out, command="train"))
    assert ("params.command_fit", "param_invalid") in got


def test_early_window_and_recount(tmp_path):
    out = tmp_path / "o"
    b, init = _blend_world(out)
    m = json.loads((b / "measures.json").read_text())
    rc = PF.blend_recount(b, m)
    assert rc["ok"], rc
    ew = PF.early_window(b, seed=0, seq_len=16, per_step=2, prefix=[], steps_total=56, anneal_start=46, tolerance=0.02)
    assert ew["ok"] and ew["window_steps"] == 1 and ew["window_tokens"] == 32, ew
    assert 0 < ew["phase_share"] < 1 and ew["sigma_hat"] > 0 and ew["bound"] >= 3 * ew["sigma_hat"]
    # 음성 대조 — blend 보고의 되새김 몫이 틀림
    b_bad = make_blend_binidx(out, main=C1._docs(11, 120, mean_len=12), anneal=C1._docs(12, 30, mean_len=12), name="bad", bad_replay_share=0.9)
    rc = PF.blend_recount(b_bad, json.loads((b_bad / "measures.json").read_text()))
    assert not rc["ok"] and not rc["fields"]["shares.replay.realized"]["ok"]
    # 되새김 몫 0 인 자료(되새김 0 갈래)는 창도 0 — 통과
    b0 = make_blend_binidx(out, main=C1._docs(11, 120, mean_len=12), anneal=C1._docs(12, 30, mean_len=12), name="r0", replay_every=10**9)
    ew0 = PF.early_window(b0, seed=0, seq_len=16, per_step=2, prefix=[], steps_total=56, anneal_start=46, tolerance=0.02)
    assert ew0["ok"] and ew0["phase_share"] in (0.0, ew0["phase_share"])


# ───────────────────────────── B. CPU 묶음(train-hf) ─────────────────────────────

needs_hf = C3.needs_hf


@pytest.fixture(scope="module")
def c4_world(tmp_path_factory):
    if not C3.HAS_HF:
        pytest.skip("train-hf 인터프리터 없음")
    w = tmp_path_factory.mktemp("c4_cpu")
    out = w / "output"
    out.mkdir()
    init = C1.real_init(w, out)
    line, sep = C1._init_line_sep(init)
    b = make_blend_binidx(
        out, eos=sep, line=line, main=C1._docs(11, 120, eos=sep, mean_len=12), anneal=C1._docs(12, 30, eos=sep, mean_len=12)
    )
    return w, out, init, b


def _status(run_dir: Path, sample: bool = False) -> dict[str, Any]:
    return json.loads((run_dir / ("status.sample.json" if sample else "status.json")).read_text())


@needs_hf
@pytest.mark.slow
@pytest.mark.parametrize("path", ["fsdp", "single"])
def test_cpu_preflight_end_to_end(c4_world, path):
    w, out, init, b = c4_world
    root = w / f"out-{path}"
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(out, root, symlinks=True)
    b, init = C3._in(root, b), C3._in(root, init)
    rd = w / f"runs-{path}"
    r = C3.run_cmd("preflight", preflight_bundle(root, b, init), root, rd, path=path)
    C3._ok(r)
    st = _status(rd)
    art = root / st["report"]
    rep = json.loads((art / "report.json").read_text())
    pl = json.loads((art / "plan.json").read_text())
    meas = json.loads((art / "measures.json").read_text())
    pf = meas["cpt.preflight"]
    assert rep["checks"] == pf["checks"]
    assert {k: rep["checks"][k] for k in ("①", "②", "③", "④", "⑤a", "⑦", "⑧")} == dict.fromkeys(("①", "②", "③", "④", "⑤a", "⑦", "⑧"), "pass"), pf["why"]
    assert rep["checks"]["⑤b"] == "report" and rep["checks"]["⑥"] == "report"  # CPU — 메모리 실측 없음·MFU 매우 낮음(보고)
    d = pf["detail"]
    assert d["①"]["rel_diff"] < 2e-3 and d["④"]["mode"] == "bytes" and d["⑥"]["memory"]["measured"] is False
    assert d["⑦"]["loss"] is not None and d["③"]["early_window"]["ok"]
    assert rep["inputs"] == {"train": FX.ref(root, b)["content_id"], "init": FX.ref(root, init)["content_id"]}
    assert pl["steps_total"] == meas["cpt.phases"]["main"]["steps"] + meas["cpt.phases"]["anneal"]["steps"]
    assert pl["anneal_start_step"] == meas["cpt.phases"]["main"]["steps"] + 1
    lg = json.loads((art / "logs" / "plan_device_time.json").read_text())  # §15.30 ②: 재개 간격에 기대는 칸은 logs
    assert "device_time" not in pl and "resume_every_tokens" not in pl and "disk" not in pf["detail"]["⑥"]
    assert lg["device_time"]["seconds"] > 0 and lg["disk"]["main_run_estimate_bytes"] > 0
    assert pl["blend_adequacy"]["required_tokens"]["total"] > 0
    assert pl["merge_points"] and pl["eval_points"]["steps"][-1] == pl["steps_total"]
    assert meas["cpt.throughput"]["mfu"] is not None and meas["cpt.plan"] == pl
    assert not any((root / "_partial").glob("*")) if (root / "_partial").exists() else True
    # 단독 재검사(report 역할은 torch 없이 — workspace 인터프리터)
    assert checks.postcheck(art) == []
    # 그 점검으로 같은 자료·같은 장비 쪽 칸의 train 은 시작 전 검사 통과, 다른 자료면 preflight_mismatch
    tr = C1.wsd_bundle(root, b, init, decay="warmup_stable", floor=None, lr=7e-4)
    tr["params"].update({"doc_mask": True, "fused_loss": True, "preflight": FX.ref(root, art)})
    rp = C3.run_cmd("train", tr, root, w / f"runs-{path}-tr", path=path, precheck_only=True)
    assert rp.returncode == 0, rp.stderr[-3000:]
    b2 = make_blend_binidx(root, eos=json.loads((b / "blend.json").read_text())["doc_sep_id"],
                           line=json.loads((b / "blend.json").read_text())["tokenizer_line"],
                           main=C1._docs(31, 120, mean_len=12), anneal=C1._docs(32, 30, mean_len=12), name="pfother")
    tr2 = C1.wsd_bundle(root, b2, init, decay="warmup_stable", floor=None, lr=7e-4)
    tr2["params"].update({"doc_mask": True, "fused_loss": True, "preflight": FX.ref(root, art)})
    rp2 = C3.run_cmd("train", tr2, root, w / f"runs-{path}-tr2", path=path, precheck_only=True)
    assert rp2.returncode == 2 and "preflight_mismatch" in rp2.stderr, rp2.stderr[-3000:]


@needs_hf
@pytest.mark.slow
def test_cpu_preflight_resume_defect_refused_and_kill_resume(c4_world):
    """음성 대조 — 재개에서 옵티마이저 상태를 불러오지 않으면 점검 ④ 가 잡아 preflight_check_failed(산출 없음).
    일부러 죽였다가 재개 — 1 회의 재개 상태를 쓴 직후 죽이고 같은 명령 → 〔C-fp ⑦-1〕 1 회는 이어 가지 않고 처음부터 돌아 같은 판정."""
    w, out, init, b = c4_world
    root = w / "out-neg"
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(out, root, symlinks=True)
    b, init = C3._in(root, b), C3._in(root, init)
    bd = preflight_bundle(root, b, init, tag="neg")
    rd = w / "runs-neg"
    r = C3.run_cmd("preflight", bd, root, rd, env={"PMODEL_CPT_BREAK": "skip_optim_resume"})
    assert r.returncode == 2, r.stderr[-3000:]
    st = _status(rd)
    assert st["error_type"] == "preflight_check_failed" and "④" in st["message"], st
    assert not list(root.glob("cpt/c4-neg-report/*")), "실패한 점검은 산출을 내지 않음"
    # 실패 뒤 같은 명령(손잡이 없이) — 부분 산출이 남은 자리에서 다시 돌아도 산출을 냄
    rr = C3.run_cmd("preflight", bd, root, w / "runs-neg-again")
    C3._ok(rr)
    assert json.loads((root / _status(w / "runs-neg-again")["report"] / "report.json").read_text())["checks"]["④"] == "pass"
    # 일부러 죽임 — 1 회 재개 상태 걸음 k 를 쓴 뒤
    plan = checks.precheck(bd["params"], root, command="preflight")
    n = plan.span.last
    k = n - min(checks.PREFLIGHT_RESUME_STEPS, n - 1)
    # 같은 파라미터는 같은 실행 열쇠(부분 산출·캐시를 함께 씀) — 새 출력 루트에서(앞 run 의 부분 상태·캐시 포인터가 섞이지 않게)
    kroot = w / "out-kill"
    if kroot.exists():
        shutil.rmtree(kroot)
    shutil.copytree(out, kroot, symlinks=True)
    kb, ki = C3._in(kroot, b), C3._in(kroot, init)
    bd2 = preflight_bundle(kroot, kb, ki, tag="kill")
    rk = w / "runs-kill"
    r1 = C3.run_cmd("preflight", bd2, kroot, rk / "1", env={"PMODEL_CPT_BREAK": f"kill_after_state:{k}"})
    assert r1.returncode != 0 and not (rk / "1" / "status.json").exists(), r1.stdout[-2000:]
    assert list(kroot.glob(f"_partial/*/state/step-{k:09d}")), "죽기 전 재개 상태가 남음"
    r2 = C3.run_cmd("preflight", bd2, kroot, rk / "2")
    C3._ok(r2)
    st2 = _status(rk / "2")
    assert st2["cached"] == {"report": False}, st2
    # 〔C-fp — cpt.md §15.54 ⑦-1〕 점검 1 회는 부분 산출에서 잇지 않고 언제나 처음부터(첫 걸음 대조값 = 중단 없는 값)
    assert "재개 상태(걸음" not in r2.stdout + r2.stderr, (r2.stdout + r2.stderr)[-2000:]
    rep = json.loads((kroot / st2["report"] / "report.json").read_text())
    assert rep["checks"]["④"] == "pass" and rep["checks"]["①"] == "pass", rep["checks"]
