# SPDX-License-Identifier: Apache-2.0
"""C-fp — 점검 ④ 상태 지문 대조 state-fp-1 자기 시험(구현자 최소 — 계약·음성 대조 정본은 시험자 몫, cpt.md §15.54 · §15.55).

빠른 묶음(torch 없음 — 공용 엔진 사본 resumecheck · 합성 지문 요약): 체제 판별(D2-1162 ①) · 이후 걸음 2% — LoRA 여러 장은 실패 · 전체 파라미터
여러 장은 보고만(사유 목록에 없음 ②) · 첫 걸음 끊지 않은 값 없음 → 실패 · 지문 없음 → 실패 · 재판정 필수 칸 · 16진 원값으로 다시 셈 ·
위조된 체제(LoRA 를 보고만으로) → 재판정 실패.
CPU 묶음(train-hf, slow — 순위 둘 gloo · 전체 파라미터): 정상 → 통과·지문 파일 · 음성 대조 fp_break(optim·data·rng·weights·groups)·
skip_optim_resume → state_fp 실패(그 순위·항목 이름) · 끊고 재개 → 저장 쪽 지문은 죽기 전에 남고 ④ 는 첫 걸음 끊지 않은 값 없음으로 실패.
"""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))
sys.path.insert(0, str(HERE.parent / "src"))

from pmodel_cpt import preflight as PF  # noqa: E402, N812
from pmodel_cpt._vendor.pmodel_train import resumecheck as RC  # noqa: E402, N812

K, N = 3, 6
TOK = 524288


def _tr(losses: dict[int, float], *, gn: float = 10.0) -> list[dict]:
    return [
        {"step": s, "loss": v, "grad_norm": gn + s, "lr": 2.5e-6 * s, "tokens": s * TOK}
        for s, v in sorted(losses.items())
    ]


BASE = {1: 1.3191, 2: 1.2412, 3: 1.3280, 4: 1.4745, 5: 1.3500, 6: 1.2865}


def _fp(world: int = 2, **over: str) -> dict:
    cats = {c: f"h-{c}" for c in ("weights", "optim", "optim_groups", "rng", "data", "data_next")}
    doc = lambda r, c: {  # noqa: E731
        "fp": "state-fp-1",
        "rank": r,
        "world": world,
        "step": K,
        "categories": c,
        "n_tensors": {"weights": 4, "optim": 12},
    }
    saved = {f"rank{r}": doc(r, dict(cats)) for r in range(world)}
    rest = {f"rank{r}": doc(r, {**cats, **(over if r == world - 1 else {})}) for r in range(world)}
    from pmodel_cpt._vendor.pmodel_train import state as ST  # noqa: PLC0415

    return {"saved": saved, "restored": rest, "problems": ST.compare_state_fp(saved, rest)}


def _reg(method: str, gpus: int, exact: bool = False) -> dict:
    return RC.regime_of(
        exact=exact, training_method=method, num_gpus=gpus, later_report_allowed=True
    )


def _chk(b: dict[int, float], *, reg: dict, fp: dict | None = None, restarted=None) -> dict:
    return PF._resume_check(
        _tr(BASE),
        _tr(b),
        K,
        N,
        exact=reg["name"] == "bytes",
        regime=reg,
        state_fp=_fp() if fp is None else fp,
        restarted_at_step=restarted,
    )


def _later(x: float) -> dict[int, float]:
    return {s: BASE[s] * (1 + (x if s >= K + 2 else 0.0)) for s in range(K + 1, N + 1)}


def _rc(c: dict, doc: dict | None = None) -> list[str]:
    """재판정 — report.json 의 detail(c) + 같은 산출의 state_fp.json(doc — 없으면 판정 때 꺼낸 문서)."""
    return RC.resume_recheck(
        c, later_report_allowed=True, fp_doc=c["_state_fp_doc"] if doc is None else doc
    )


def test_regimes():
    assert _reg("full", 8)["name"] == "later_report"
    # 〔D2-1166 ①〕 2·4장 전체 파라미터는 실측 없음 → 판정 유지
    assert _reg("full", 2)["name"] == "later_judged" and _reg("full", 4)["name"] == "later_judged"
    assert _reg("lora", 8)["name"] == "later_judged"
    assert _reg("full", 1)["name"] == "later_judged"  # 한 장 + nondeterministic 손잡이
    assert _reg("full", 1, exact=True)["name"] == "bytes"
    sft = RC.regime_of(exact=False, training_method="full", num_gpus=8, later_report_allowed=False)
    assert sft["name"] == "later_judged" and sft["later_steps_judged"] is True


def test_later_2pct_lora_fails_full_reports():
    c = _chk(_later(0.02), reg=_reg("lora", 8))
    assert c["judged_by"] == ["later_steps"] and c["problems"]
    c = _chk(_later(0.02), reg=_reg("full", 4))
    assert c["judged_by"] == ["later_steps"]  # 4장 전체 파라미터 — 판정 유지
    c = _chk(_later(0.02), reg=_reg("full", 8))
    assert c["judged_by"] is None and c["problems"] == [] and c["later_steps_judged"] is False
    assert "판정 아님" in c["later_steps_note"]
    assert _rc(c) == []


def test_first_step_needs_uninterrupted_run():
    c = _chk(_later(0.0), reg=_reg("full", 8), restarted=K)
    assert c["judged_by"] == ["first_step"] and c["first_step_uninterrupted"] is False
    assert "중단 없는 대조값 없음" in c["problems"][0] and "새 대조 실행" in c["problems"][0]
    ref = c["_state_fp_doc"]["reference_first_step"]
    assert ref["saved_by"] == "resumed" and ref["step"] == K + 1 and ref["restarted_at_step"] == K
    assert _chk(_later(0.0), reg=_reg("full", 8), restarted=K + 1)["judged_by"] is None


def test_state_fp_layer():
    c = _chk(_later(0.0), reg=_reg("full", 8), fp=_fp(optim="x"))
    assert c["judged_by"] == ["state_fp"] and "순위 1 항목 optim 다름" in c["problems"][0]
    assert "값은 모두 두 run 사이 상대 차" in c["problems"][0]
    assert "학습률 차" in c["problems"][0] and "기울기 노름 차" in c["problems"][0]
    none = PF._resume_check(_tr(BASE), _tr(_later(0.0)), K, N, exact=False)
    assert none["judged_by"] == ["state_fp"]  # 지문 없음 ≠ 통과
    miss = {"saved": {}, "restored": _fp()["restored"], "problems": None}
    from pmodel_cpt._vendor.pmodel_train import state as ST  # noqa: PLC0415

    miss["problems"] = ST.compare_state_fp(miss["saved"], miss["restored"])
    c = _chk(_later(0.0), reg=_reg("full", 8), fp=miss)
    assert c["judged_by"] == ["state_fp"] and "저장 쪽 지문 없음" in c["problems"][0]


def test_bytes_regime_keeps_later_byte_check():
    c = _chk(_later(1e-12), reg=_reg("full", 1, exact=True))
    assert c["judged_by"] == ["bytes"]
    assert _chk(_later(0.0), reg=_reg("full", 1, exact=True))["judged_by"] is None


def test_raw_values_hex_and_recheck():
    c = _chk(_later(0.004), reg=_reg("lora", 8))
    assert c["judged_by"] is None
    v = c["per_step"]["5"]
    assert (
        v["run"]["hex"]["loss"] == float(v["run"]["loss"]).hex() and v["run"]["dtype"] == "float64"
    )
    assert set(v["run"]) >= {"loss", "grad_norm", "lr", "tokens", "hex", "dtype"}
    assert _rc(c) == []
    # 손 편집 — 16진 원값을 5% 로 바꿈 → 다시 낸 판정이 기록과 다름
    f = copy.deepcopy(c)
    f["per_step"]["6"]["resumed"]["hex"]["loss"] = (BASE[6] * 1.05).hex()
    assert set(_rc(f)) == {"later_steps", "judged_by", "per_step"}
    # 사람이 보는 10진 칸만 손으로 고침 → 파생 칸 대조가 잡음
    e = copy.deepcopy(c)
    e["per_step"]["4"]["loss_resumed"] = 9.0
    assert _rc(e) == ["per_step"]
    # 위조된 체제 — LoRA 를 보고만으로
    g = copy.deepcopy(_chk(_later(0.02), reg=_reg("lora", 8)))
    g["regime"] = {**g["regime"], "name": "later_report", "later_steps_judged": False}
    g["judged_by"] = None
    assert "regime" in _rc(g)
    # 필수 칸 하나 빠짐 → 재판정 실패
    for f in RC.RECHECK_REQUIRED:
        h = copy.deepcopy(c)
        h.pop(f)
        assert _rc(h), f


def test_recheck_needs_state_fp_file():
    c = _chk(_later(0.0), reg=_reg("full", 8))
    doc = c["_state_fp_doc"]
    assert c["state_fp"]["file"] == "state_fp.json" and c["state_fp"][
        "sha256"
    ] == RC.state_fp_sha256(doc)
    assert (
        doc["rule"] == "state-fp-1" and doc["reference_first_step"]["saved_by"] == "uninterrupted"
    )
    assert _rc(c) == []
    # state_fp.json 없음 → 재판정 실패
    assert RC.resume_recheck(c, later_report_allowed=True, fp_doc=None)[0].startswith("fields:")
    a = copy.deepcopy(doc)
    del a["restored"]["rank1"]  # 되살린 쪽 순위 하나 빠짐 → 실패(없음 ≠ 같음)
    assert "state_fp" in _rc(c, a)
    j = copy.deepcopy(doc)
    j["restored"]["rank0"]["categories"]["rng"] = "forged"  # 한쪽 지문만 손으로 바꿈
    got = _rc(c, j)
    assert (
        "state_fp" in got and "state_fp_ref" in got
    )  # 비교도 · report.json 의 sha256 참조도 어긋남
    b = copy.deepcopy(doc)
    b["reference_first_step"]["saved_by"] = "resumed"
    assert "first_step" in _rc(c, b)
    d = copy.deepcopy(doc)
    d["reference_first_step"]["loss_hex"] = (BASE[K + 1] * 1.001).hex()
    assert "first_step" in _rc(c, d)
    e = copy.deepcopy(doc)
    del e["reference_first_step"]
    assert _rc(c, e)[0].startswith("fields:")


def test_judge_uses_recheck():
    c = _chk(_later(0.0), reg=_reg("full", 8))
    doc = c.pop("_state_fp_doc")
    c["ok"] = True
    assert PF.judge({"④": c}, state_fp_doc=doc)[0]["④"] == "pass"
    assert PF.judge({"④": c})[0]["④"] == "fail"  # state_fp.json 없음
    doc["restored"]["rank1"]["categories"]["data_next"] = "forged"
    v, why = PF.judge({"④": c}, state_fp_doc=doc)
    assert v["④"] == "fail" and "state_fp" in why["④"]


# ───────────────────────────── CPU 묶음(train-hf) ─────────────────────────────


@pytest.fixture(scope="module")
def fp_world(tmp_path_factory):
    import test_cpt_c1 as C1  # noqa: PLC0415
    import test_cpt_c3 as C3  # noqa: PLC0415
    import test_cpt_c4 as C4  # noqa: PLC0415

    if not C3.HAS_HF:
        pytest.skip("train-hf 인터프리터 없음")
    w = tmp_path_factory.mktemp("fp_cpu")
    out = w / "output"
    out.mkdir()
    init = C1.real_init(w, out)
    line, sep = C1._init_line_sep(init)
    b = C4.make_blend_binidx(
        out,
        eos=sep,
        line=line,
        main=C1._docs(11, 120, eos=sep, mean_len=12),
        anneal=C1._docs(12, 30, eos=sep, mean_len=12),
    )
    return w, out, init, b


def _run(fp_world, tag: str, env: dict | None = None, fresh: bool = True):
    import test_cpt_c3 as C3  # noqa: PLC0415
    import test_cpt_c4 as C4  # noqa: PLC0415

    w, out, init, b = fp_world
    root = w / f"out-{tag}"
    if fresh and root.exists():
        shutil.rmtree(root)
    if not root.exists():
        shutil.copytree(out, root, symlinks=True)
    b, init = C3._in(root, b), C3._in(root, init)
    bd = C4.preflight_bundle(
        root, b, init, tag=tag, num_gpus=2, gpus=2, kernel_determinism="tolerance"
    )
    rd = w / f"runs-{tag}-{len(list(w.glob(f'runs-{tag}-*')))}"
    r = C3.run_cmd("preflight", bd, root, rd, path="fsdp_n", env=env)
    return root, rd, r


def _failed_doc(root: Path) -> dict:
    files = list(root.glob(f"_partial/*/logs/{PF.FAILED_DETAIL_NAME}"))
    assert len(files) == 1, files
    return json.loads(files[0].read_text(encoding="utf-8"))


@pytest.mark.slow
def test_cpu_fp_pass_and_files(fp_world):
    import test_cpt_c3 as C3  # noqa: PLC0415

    root, rd, r = _run(fp_world, "ok")
    C3._ok(r)
    st = json.loads((rd / "status.json").read_text())
    art = root / st["report"]
    rep = json.loads((art / "report.json").read_text())
    d4 = rep["measures"]["cpt.preflight"]["detail"]["④"]
    assert rep["checks"]["④"] == "pass", d4["problems"]
    # 2장 전체 파라미터 — 〔D2-1166 ①〕 이후 걸음 판정 유지(보고만은 8장만)
    assert d4["regime"]["name"] == "later_judged" and d4["later_steps_judged"] is True
    assert d4["state_fp"]["ok"]
    assert d4["first_step_uninterrupted"] is True and d4["judged_by"] is None
    ptr = d4["state_fp"]
    raw = (art / "state_fp.json").read_bytes()
    assert ptr["file"] == "state_fp.json" and ptr["sha256"] == hashlib.sha256(raw).hexdigest()
    fp = json.loads(raw)
    assert fp["rule"] == "state-fp-1" and fp["world"] == 2 and fp["step"] == d4["resume_step"]
    assert set(fp["saved"]) == set(fp["restored"]) == {"rank0", "rank1"}
    assert fp["reference_first_step"]["saved_by"] == "uninterrupted"
    assert fp["reference_first_step"]["attempt"] == rd.name
    k = d4["resume_step"]
    for side in ("saved", "restored"):
        for rk in (0, 1):
            doc = fp[side][f"rank{rk}"]
            assert doc["fp"] == "state-fp-1" and doc["world"] == 2 and doc["items"]["weights"]
            assert doc["n_tensors"]["optim"] > 0 and doc["data_next"]["step"] == k + 1
            assert doc["data_next"]["keys"] and all(
                x.startswith("seq:") for x in doc["data_next"]["keys"]
            )
    assert not (art / "logs" / "state_fp").exists()  # 작업 자리는 부분 산출 logs/ 뿐
    assert RC.resume_recheck(d4, later_report_allowed=True, fp_doc=fp) == []
    # 부분 산출 정리 뒤에도 산출만으로 사후 재판정 통과 · state_fp.json 을 빼면 실패
    from pmodel_cpt import checks  # noqa: PLC0415

    assert not list(root.glob("_partial/*")) and checks.postcheck(art) == []
    bad = root / "bad-copy"
    shutil.copytree(art, bad)
    (bad / "state_fp.json").unlink()
    assert any("state_fp.json 이 없음" in x for x in PF.shape_problems(bad)), PF.shape_problems(bad)
    assert PF.shape_problems(art) == []
    det = json.loads((bad / "measures.json").read_text())["cpt.preflight"]["detail"]
    assert PF.judge(det, state_fp_doc=PF.load_state_fp(art))[0]["④"] == "pass"
    v, why = PF.judge(det, state_fp_doc=PF.load_state_fp(bad))
    assert v["④"] == "fail" and "state_fp.json" in why["④"], why


@pytest.mark.slow
@pytest.mark.parametrize(
    "what,cat",
    [
        ("fp_break:optim", "optim"),
        ("fp_break:data", "data_next"),
        ("fp_break:rng", "rng"),
        ("fp_break:weights", "weights"),
        ("fp_break:groups", "optim_groups"),
        ("skip_optim_resume", "optim"),
    ],
)
def test_cpu_fp_negative(fp_world, what, cat):
    tag = "neg-" + what.replace(":", "-").replace("_", "-")
    root, _rd, r = _run(fp_world, tag, env={"PMODEL_CPT_BREAK": what})
    assert r.returncode == 2, r.stderr[-3000:]
    d4 = _failed_doc(root)["detail"]["④"]
    assert "state_fp" in d4["judged_by"], d4["judged_by"]
    probs = d4["state_fp"]["problems"]
    want = f"순위 1 항목 {cat} 다름"
    assert any(p.startswith(want) for p in probs), probs
    if what.startswith("fp_break"):  # 시험 손잡이는 마지막 순위만 — 순위 0 은 같음
        assert not any(p.startswith("순위 0") for p in probs), probs


@pytest.mark.slow
def test_cpu_fp_kill_then_rerun(fp_world):
    """일부러 죽였다가 다시 — 상태 k 를 쓴 직후 죽임(저장 쪽 지문은 죽기 전에 남음) → 같은 명령: 〔§15.54 ⑦-1〕 1 회는 부분 산출에서 잇지 않고
    처음부터 돌아(옛 상태·지문을 지움) 첫 걸음 대조값이 중단 없는 값 → 통과."""
    import test_cpt_c3 as C3  # noqa: PLC0415
    import test_cpt_c4 as C4  # noqa: PLC0415
    from pmodel_cpt import checks  # noqa: PLC0415

    w, out, init, b = fp_world
    root = w / "out-kill"
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(out, root, symlinks=True)
    bb, ii = C3._in(root, b), C3._in(root, init)
    bd = C4.preflight_bundle(
        root, bb, ii, tag="kill", num_gpus=2, gpus=2, kernel_determinism="tolerance"
    )
    plan = checks.precheck(bd["params"], root, command="preflight")
    n = plan.span.last
    k = n - min(checks.PREFLIGHT_RESUME_STEPS, n - 1)
    r1 = C3.run_cmd(
        "preflight",
        bd,
        root,
        w / "runs-kill-1",
        path="fsdp_n",
        env={"PMODEL_CPT_BREAK": f"kill_after_state:{k}"},
    )
    assert r1.returncode != 0 and not (w / "runs-kill-1" / "status.json").exists()
    saved = list(root.glob(f"_partial/*/logs/state_fp/step_{k}/saved/rank*.json"))
    assert len(saved) == 2, "죽기 전 저장 쪽 지문이 남음"
    r2 = C3.run_cmd("preflight", bd, root, w / "runs-kill-2", path="fsdp_n")
    C3._ok(r2)
    assert "재개 상태(걸음" not in r2.stdout + r2.stderr
    st = json.loads((w / "runs-kill-2" / "status.json").read_text())
    d4 = json.loads((root / st["report"] / "report.json").read_text())["measures"]["cpt.preflight"][
        "detail"
    ]["④"]
    assert d4["restarted_at_step"] is None and d4["first_step_uninterrupted"] is True
    fp = json.loads((root / st["report"] / "state_fp.json").read_text())
    assert fp["reference_first_step"]["attempt"] == "runs-kill-2"
    assert fp["reference_first_step"]["saved_by"] == "uninterrupted"
