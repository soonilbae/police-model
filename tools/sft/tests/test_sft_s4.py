# SPDX-License-Identifier: Apache-2.0
"""sft 구현 회차 S4 자기 시험(docs/tools/sft.md §8.1 정식 멈춤·조기 신호 · §8.2 파일럿 확인 · §9 조각 이음 · §13·§14) — 구현자의 최소 시험.
계약·골든·음성 대조 확장은 test-engineer 몫.

A 빠른 묶음(workspace 환경 — torch 없음): 경보 지점 걸음 규칙 · 대조 열쇠(제어·이음 입력·판정 설정은 빠지고 경보 지점은 듦) · 하락 판정(2.0 정확히 = 통과) ·
  짝 대조가 칸마다 잡음 · state.sft_shape.
C CPU 종단(train-hf 하위 프로세스, GPU 없음 — slow): 조각 사슬(train-part 셋 + train) = 한 번에 돈 학습(바이트 — 전체·LoRA) · 경보 주입 → 멈춤 → 인정 없이 다시 → 멈춤 →
  인정 → 이어 감 · 판정 설정만 바꾼 run 의 측정값 바이트 같음(음성 시험) · 이음 대조 거부 · 조기 신호 시작 대조 음성 대조 · 조각 안 끊고 재개 = 끊지 않은 조각 ·
  파일럿 관문 통과/거부/인정 · 학습 곡선 출발(init_points).
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import sft_fx as FX  # noqa: E402
from pmodel_sft import checks, cli  # noqa: E402
from pmodel_sft import segment as SG  # noqa: E402
from pmodel_sft.params import SftParams  # noqa: E402

needs_assets = pytest.mark.skipif(
    not FX.have_assets(), reason="train-hf 인터프리터 또는 HF 캐시의 Qwen3 토크나이저 없음"
)
POINTS = [
    0.10,
    0.25,
    0.50,
]  # config sft.alarm.instruct_start.eval_points_share 값 — T 20 이면 걸음 2·5·10
JUDGE = {"drop_pp": 2.0, "ci_excludes_zero": True, "acknowledged_until_share": None}
JNAMES = {
    "point": "jp",
    "train_state": "js",
    "trace": "jt",
}  # 판정 설정 음성 시험 전용 이름(다른 장면의 산출과 섞이지 않게)
LORA = {"r": 4, "alpha": 8.0, "targets": "all_linear", "dropout": 0.0}


# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────


def _params(**over):
    cid = "merkle:sha256:" + "a" * 64
    base = {
        "records": {"ref": "art://mix/x@1", "content_id": cid, "path": "<output>/mix/x/aaaa"},
        "init": {
            "ref": "art://ckpt/y@1",
            "content_id": "merkle:sha256:" + "b" * 64,
            "path": "<output>/ckpt/y/bbbb",
        },
        "lr": 2e-5,
        "epochs": 1,
        "records_per_step": 16,
        "schedule": {"warmup_share": 0.03, "decay": "linear", "floor_share": 0.0},
        "seq_len": 8192,
        "seed": 0,
        "gpu_memory_gb": 80,
    }
    base.update(over)
    return SftParams.model_validate(base)


def _ref(c: str) -> dict[str, str]:
    return {
        "ref": f"art://x/{c}@1",
        "content_id": "merkle:sha256:" + c * 64,
        "path": f"<output>/x/{c}/{c * 4}",
    }


def test_point_steps_and_share_rules():
    assert [SG.point_step(x, 20) for x in POINTS] == [2, 5, 10]
    assert SG.alarm_shares_problems(POINTS, 20) == []
    assert SG.alarm_shares_problems([0.25, 0.1], None)  # 오름차순 아님
    assert SG.alarm_shares_problems([0.0, 0.5], None)  # (0,1) 밖
    assert SG.alarm_shares_problems([0.01, 0.5], 20)  # 걸음 0
    assert SG.alarm_shares_problems([0.1, 0.12], 20)  # 걸음 2·2 겹침


def test_digests_ignore_control_inputs_and_judge_keep_points():
    a = _params(alarm_points=POINTS)
    b = _params(
        alarm_points=POINTS,
        resume=_ref("c"),
        alarm_model=_ref("d"),
        alarm_results=[_ref("e")],
        alarm_reference=[_ref("f")],
        probe=_ref("9"),
        preflight=_ref("8"),
        alarm_judge=JUDGE,
    )
    # 조각 사슬의 앞뒤 조각 — 이음·제어 입력은 대조 열쇠 밖(edges.resume_same 이 성립하려면)
    assert checks.params_digest(a) == checks.params_digest(b)
    # 판정 설정은 실행 열쇠 밖(cache_ignore) · 경보 지점은 실행 열쇠 안(감사 TC3)
    assert "alarm_judge" not in checks.params_for_identity(b)
    assert checks.params_digest(a) != checks.params_digest(_params(alarm_points=[0.1, 0.5]))
    # 이음 입력은 실행 열쇠(derivation)에는 듦 — 조각마다 다른 산출
    assert checks.params_for_identity(b)["resume"] is not None
    # 받지 않은 새 파라미터는 정체에서 빠짐(이전 run 열쇠 그대로)
    ident = checks.params_for_identity(_params())
    assert not {"alarm_points", "resume", "init_points", "pilot_gate"} & set(ident)
    # 파일럿 대조 열쇠 — 시드·몫·파일럿 셋·판정 설정이 달라도 같음(감사 TC4)
    p1 = _params(seed=1, records_share=0.05)
    p2 = _params(
        pilot_model=_ref("c"),
        pilot_results=[_ref("d")],
        reference_results=[_ref("e")],
        pilot_gate={"exam_gap_pp": 5.0, "acknowledged_pilot": None},
    )
    assert checks.pilot_digest(p1) == checks.pilot_digest(p2)


def _res(model: str, suite: str, right: int, n: int = 50, **kw):
    bd = {
        "eval_suite_content_id": "merkle:sha256:" + hashlib.sha256(suite.encode()).hexdigest(),
        "model_content_id": model,
        "render": {
            "id": kw.get("render", "render-7"),
            "thinking": {"mode": kw.get("thinking", "off")},
        },
        "extract_ref": "extract-2",
        "gen_config": kw.get("gen", {"temperature": 0, "max_tokens": 2048, "seed": 0}),
        "dropped_items": [
            {"item_id": x, "reason": "prompt_too_long"} for x in kw.get("dropped", [])
        ],
        "scores": {"syn": {}},
    }
    rows = [{"item_id": k, "reward": v} for k, v in FX.rewards(n, right=right).items()]
    return bd, rows


def test_drop_exactly_threshold_passes_over_alarms():
    ref = [_res("M0", "a", 25), _res("M0", "b", 25)]
    at = [_res("M1", "a", 24), _res("M1", "b", 24)]  # 0.50 → 0.48 = 정확히 2.0%p
    pt = SG.drop_point(at, ref, 5)
    assert pt["drop_pp"] == pytest.approx(2.0)
    assert not SG.alarmed(pt, JUDGE)  # 넘을 때만(부동소수 2.0000000000000018 도 통과)
    big = SG.drop_point([_res("M1", "a", 10), _res("M1", "b", 12)], ref, 5)
    assert big["drop_pp"] > 20 and big["ci"][0] > 0 and SG.alarmed(big, JUDGE)
    # 같은 걸음이면 같은 구간(씨앗 고정) · 짝 없는 문항 수
    assert SG.drop_point(at, ref, 5) == pt and pt["unpaired"] == 0
    assert not SG.over(5.0, 5.0) and SG.over(5.01, 5.0) and not SG.over(None, 0.0)


def test_drop_exactly_threshold_with_ci_excluding_zero_passes():
    """data-engineer 지적: 위 경계 시험은 구간 하한이 0 이라 구간 조건만으로도 통과 — 구간이 0 을 덮지 않는 정확히 2.0%p(문항마다 같은 차)로 over 여유만 따로."""

    def res(model, suite, v):
        bd, rows = _res(model, suite, 0)
        return bd, [{"item_id": r["item_id"], "reward": v} for r in rows]

    ref = [res("M0", "a", 0.5), res("M0", "b", 0.5)]
    pt = SG.drop_point([res("M1", "a", 0.48), res("M1", "b", 0.48)], ref, 5)
    assert pt["ci"][0] > 0 and pt["drop_pp"] > 2.0  # 부동소수 2.0000000000000018 · 구간 [2, 2]
    assert not SG.alarmed(pt, JUDGE)
    assert SG.alarmed(pt, {**JUDGE, "drop_pp": 1.99})


def test_throughput_counts_this_run_only():
    """data-engineer 지적(결함): 이어 받은 조각의 tok_s 가 앞 조각 trace 줄 토큰까지 셈 — 걸음 시간은 이번 run 것만이라 분자·분모 범위를 맞춤."""
    trace = [{"step": s, "tokens": 100 * s} for s in range(1, 6)]  # 앞 조각 1·2 + 이번 3·4·5
    got = cli._throughput([1.0, 2.0, 4.0], trace)
    assert got["tok_s"] == round((400 + 500) / (2.0 + 4.0), 1) and got["step_seconds_p50"] == 4.0
    one = cli._throughput([1.0, 2.0], trace[:2])  # 끊지 않은 run — 이전과 같음
    assert one["tok_s"] == 100.0


def test_pair_problems_catch_each_field():
    ref = [("r1", _res("M0", "a", 25)[0]), ("r2", _res("M0", "b", 25)[0])]
    ok = [("p1", _res("M1", "a", 25)[0]), ("p2", _res("M1", "b", 25)[0])]
    kw = dict(a_model="M1", b_model="M0", a_label="alarm_results", b_label="alarm_reference")
    assert SG.pair_problems(ok, ref, **kw) == []
    cases = {
        "render": [("p1", _res("M1", "a", 25, render="render-3")[0]), ok[1]],
        "thinking": [("p1", _res("M1", "a", 25, thinking="on")[0]), ok[1]],
        "suite": [("p1", _res("M1", "a", 25)[0]), ("p2", _res("M1", "c", 25)[0])],
        "gen": [
            ("p1", _res("M1", "a", 25, gen={"temperature": 0, "max_tokens": 4096, "seed": 0})[0]),
            ok[1],
        ],
        "dropped": [("p1", _res("M1", "a", 25, dropped=["q001"])[0]), ok[1]],
        "model": [("p1", _res("M9", "a", 25)[0]), ok[1]],
        "dup": [ok[0], ("p3", _res("M1", "a", 25)[0])],
    }
    for tag, lst in cases.items():
        assert SG.pair_problems(lst, ref, **kw), tag


def test_dropped_string_reports_mismatch():
    ref, _ = _res("M0", "a", 25, dropped=["q001"])
    candidate, _ = _res("M1", "a", 25, dropped=["q001"])
    candidate["dropped_items"] = ["q001"]
    problems = SG.pair_problems(
        [("p1", candidate)],
        [("r1", ref)],
        a_model="M1",
        b_model="M0",
        a_label="alarm_results",
        b_label="alarm_reference",
    )
    assert any("dropped" in message for message in problems), problems


def test_state_shape(tmp_path):
    d = tmp_path / "st"
    (d / "state").mkdir(parents=True)
    doc = {
        "records": "r",
        "init": "i",
        "chat_source": None,
        "params_digest": "a" * 64,
        "segment_key": "b" * 64,
        "until_share": 0.25,
        "step": 5,
        "steps": 20,
        "num_gpus": 1,
        "format": "torch_save",
        "probe": {"share": 0.25, "avg": 0.5, "drop_pp": 0.0, "by_bench": {}},
    }
    (d / "state.json").write_text(json.dumps(doc), encoding="utf-8")
    (d / "state" / "progress.json").write_text(
        json.dumps({"step": 5, "world": 1}), encoding="utf-8"
    )
    (d / "state" / "rng_rank0.pt").write_bytes(b"x")
    assert SG.state_problems(d) == []
    (d / "state.json").write_text(json.dumps({**doc, "step": 6}), encoding="utf-8")
    assert any("round(until_share" in x for x in SG.state_problems(d))
    (d / "state.json").write_text(json.dumps({**doc, "probe": {"avg": 1}}), encoding="utf-8")
    assert any("probe 칸" in x for x in SG.state_problems(d))


# ───────────────────────────── C. CPU 종단(slow) ─────────────────────────────


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    if not FX.have_assets():
        pytest.skip("train-hf 또는 Qwen3 캐시 없음")
    base = tmp_path_factory.mktemp("sft_s4")
    FX.make_tiny_model(base / "m0", seed=0, gen_config=None)
    lines = FX.probe_lines()
    refs = FX.model_refs(base / "m0", lines, base / "refs")
    # 지시 출발(C) 입력 뿌리 — 장면마다 복사해 씀(같은 열쇠의 캐시 재사용이 장면 사이에 끼지 않게)
    root = base / "c_root"
    root.mkdir()
    recs = FX.make_records(root, FX.default_records(40))
    init = FX.make_ckpt(
        root,
        name="inst-init",
        model_src=base / "m0",
        tok_src=FX.INSTRUCT_SNAP,
        declaration=FX.INSTRUCT_DECL,
        gen_config_src=FX.INSTRUCT_SNAP / "generation_config.json",
        params_n=2_500_000,
    )
    pr = FX.make_probe(root, init, refs, lines)
    return {
        "base": base,
        "root": root,
        "rel": {
            "recs": recs.relative_to(root),
            "init": init.relative_to(root),
            "probe": pr.relative_to(root),
        },
    }


def _scene(world, tag: str) -> tuple[Path, dict[str, Path]]:
    out = world["base"] / tag / "out"
    shutil.copytree(world["root"], out)
    return out, {k: out / v for k, v in world["rel"].items()}


def _b(out, ins, names, *, method="full", **over):
    extra = {"training_method": "lora", "lora": LORA} if method == "lora" else {}
    return FX.bundle(
        out,
        ins["recs"],
        ins["init"],
        None,
        names=names,
        **{"probe": FX.ref(out, ins["probe"]), "alarm_points": POINTS, **extra, **over},
    )


def _art(out: Path, name: str) -> Path:
    ds = sorted((out / "sft" / name).glob("[0-9a-f]*"))
    assert len(ds) == 1, ds
    return ds[0]


def _evals(out: Path, point: Path, init: Path, tag: str, *, right_point=(25, 25)):
    """지점 모델·출발 모델의 생성 채점 대역(벤치 둘 · 문항 50) — 출발 25/50, 지점 right_point."""
    pm = json.loads((point / "manifest.json").read_text())["content_id"]
    im = json.loads((init / "manifest.json").read_text())["content_id"]
    res, ref = [], []
    for i, suite in enumerate(("bench-a", "bench-b")):
        r = FX.make_results(
            out,
            name=f"{tag}-res-{i}",
            model_cid=pm,
            suite=suite,
            rewards=FX.rewards(50, right=right_point[i]),
        )
        f = FX.make_results(
            out, name=f"{tag}-ref-{i}", model_cid=im, suite=suite, rewards=FX.rewards(50, right=25)
        )
        res.append(FX.ref(out, r))
        ref.append(FX.ref(out, f))
    return res, ref


def _quad(out, point, state, res, ref, judge=None):
    return {
        "resume": FX.ref(out, state),
        "alarm_model": FX.ref(out, point),
        "alarm_results": res,
        "alarm_reference": ref,
        "alarm_judge": judge or JUDGE,
    }


def _run(out, tag, b, cmd="train", **kw):
    return FX.run_cli(out, out.parent / f"run-{tag}", b, cmd=cmd, **kw)


def _st(out, tag):
    return json.loads((out.parent / f"run-{tag}" / "status.json").read_text(encoding="utf-8"))


def _seg_names(i: int) -> dict[str, str]:
    return {"point": f"p{i}", "train_state": f"s{i}", "trace": f"t{i}"}


def _sha_tree(d: Path) -> dict[str, str]:
    return {
        p.relative_to(d).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(d.rglob("*"))
        if p.is_file()
    }


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize("method", ["full", "lora"])
def test_chain_equals_one_shot(world, method):
    """조각 사슬(train-part 2·5·10 → train 20) 의 final = 끊지 않은 학습(한 장 바이트 — model/·adapter/·checkpoint.json·trace·data_order)."""
    out, ins = _scene(world, f"chain-{method}")
    r = _run(out, "one", _b(out, ins, {"final": "one", "trace": "one-tr"}, method=method))
    assert r.returncode == 0, r.stderr[-4000:]
    prev = None
    for i in (1, 2, 3):
        over = {}
        if prev is not None:
            res, ref = _evals(out, prev[0], ins["init"], f"e{i}")
            over = _quad(out, prev[0], prev[1], res, ref)
        r = _run(
            out, f"seg{i}", _b(out, ins, _seg_names(i), method=method, **over), cmd="train-part"
        )
        assert r.returncode == 0, r.stderr[-4000:]
        prev = (_art(out, f"p{i}"), _art(out, f"s{i}"))
        st = json.loads((prev[1] / "state.json").read_text())
        assert st["step"] == [2, 5, 10][i - 1] and st["until_share"] == POINTS[i - 1]
        assert st["probe"] is not None and set(st["probe"]) == set(SG.STATE_PROBE_KEYS)
    res, ref = _evals(out, prev[0], ins["init"], "e4")
    r = _run(
        out,
        "last",
        _b(
            out,
            ins,
            {"final": "fin", "trace": "fin-tr"},
            method=method,
            **_quad(out, prev[0], prev[1], res, ref),
        ),
    )
    assert r.returncode == 0, r.stderr[-4000:]
    a, b = _art(out, "one"), _art(out, "fin")
    for sub in ("model", "adapter") if method == "lora" else ("model",):
        assert _sha_tree(a / sub) == _sha_tree(b / sub), sub
    assert (a / "checkpoint.json").read_bytes() == (b / "checkpoint.json").read_bytes()
    ta, tb = _art(out, "one-tr"), _art(out, "fin-tr")
    for f in ("trace.jsonl", "data_order.json"):
        assert (ta / f).read_bytes() == (tb / f).read_bytes(), f
    # 마지막 조각 measure: 앞 지점(0.50) 의 정식 판정 재료와 조기 신호가 나란히 · 조기 신호 지점 = 10·20
    ms = json.loads((tb / "measures.json").read_text())
    ac = ms["sft.alarm_check"]
    assert (
        ac["share"] == 0.5
        and ac["drop_pp"] == pytest.approx(0.0)
        and ac["probe_drop_pp"] is not None
    )
    assert [x["step"] for x in ms["sft.forgetting_probe"]["points"]] == [10, 20]
    one = json.loads((ta / "measures.json").read_text())["sft.forgetting_probe"]
    assert [x["step"] for x in one["points"]] == [0, 2, 5, 10, 20]
    # 끊지 않은 학습의 같은 지점 조기 신호 값 = 사슬의 값(같은 기준·같은 가중치)
    assert one["points"][-2:] == ms["sft.forgetting_probe"]["points"]


@pytest.fixture(scope="module")
def seg1(world):
    out, ins = _scene(world, "seg1")
    r = _run(out, "seg1", _b(out, ins, _seg_names(1)), cmd="train-part")
    assert r.returncode == 0, r.stderr[-4000:]
    return out, ins, _art(out, "p1"), _art(out, "s1")


@pytest.mark.slow
@needs_assets
def test_alarm_stops_until_acknowledged(world, seg1):
    """경보 주입(지점 정확도 50% → 20%) → 멈춤(산출 없음) → 인정 없이 다시 → 멈춤 → 인정(0.10) → 이어 감 · 판정은 logs, measure 는 측정값만."""
    out, ins, p1, s1 = seg1
    res, ref = _evals(out, p1, ins["init"], "drop", right_point=(10, 10))
    b = _b(out, ins, _seg_names(2), **_quad(out, p1, s1, res, ref))
    for k in ("a", "b"):
        r = _run(out, f"alarm-{k}", b, cmd="train-part")
        st = _st(out, f"alarm-{k}")
        assert r.returncode == 2 and st["error_type"] == "sft_forgetting_alarm", st
        assert "acknowledged_until_share: 0.1" in st["message"]
        assert not (out / "sft" / "p2").exists()
    b2 = _b(
        out,
        ins,
        _seg_names(2),
        **_quad(out, p1, s1, res, ref, judge={**JUDGE, "acknowledged_until_share": 0.1}),
    )
    r = _run(out, "alarm-ack", b2, cmd="train-part")
    assert r.returncode == 0, r.stderr[-4000:]
    tr = _art(out, "t2")
    j = json.loads((tr / "logs" / "alarm_judgment.json").read_text())
    assert j["alarm"] and j["acknowledged"] and not j["stopped"]
    ac = json.loads((tr / "measures.json").read_text())["sft.alarm_check"]
    assert ac["drop_pp"] == pytest.approx(30.0) and "drop_pp_threshold" not in ac
    assert _art(out, "s2") and json.loads((_art(out, "s2") / "state.json").read_text())["step"] == 5


@pytest.mark.slow
@needs_assets
def test_measures_unchanged_by_judge_settings(world, seg1):
    """음성 시험(감사 TC3·D2-0595): 같은 실행 열쇠에서 판정 설정(alarm_judge — 문턱·구간 조건·인정)만 바꾼 두 run 의 측정값 바이트가 같고 열쇠도 같음."""
    out0, ins0, p1, s1 = seg1
    outs = []
    for k, judge in (
        ("x", JUDGE),
        ("y", {"drop_pp": 40.0, "ci_excludes_zero": False, "acknowledged_until_share": 0.25}),
    ):
        out = world["base"] / f"judge-{k}" / "out"
        shutil.copytree(out0, out)
        ins = {n: out / v.relative_to(out0) for n, v in ins0.items()}
        q1, t1 = out / p1.relative_to(out0), out / s1.relative_to(out0)
        res, ref = _evals(out, q1, ins["init"], "same")
        r = _run(
            out,
            f"j{k}",
            _b(out, ins, JNAMES, **_quad(out, q1, t1, res, ref, judge=judge)),
            cmd="train-part",
        )
        assert r.returncode == 0, r.stderr[-4000:]
        outs.append(_art(out, "jt"))
    ma, mb = (json.loads((d / "measures.json").read_text()) for d in outs)
    for k in ("sft.alarm_check", "sft.forgetting_probe", "sft.steps", "sft.loss", "sft.tokens"):
        assert json.dumps(ma[k], sort_keys=True) == json.dumps(mb[k], sort_keys=True), k
    ka, kb = (json.loads((d / "manifest.json").read_text())["derivation_key"] for d in outs)
    assert ka == kb
    ja, jb = (json.loads((d / "logs" / "alarm_judgment.json").read_text()) for d in outs)
    assert ja["drop_pp_threshold"] != jb["drop_pp_threshold"]  # 판정 칸은 logs 에서만 다름
    assert "40.0" not in json.dumps(mb) or "40.0" in json.dumps(ma)


def _pre(out, tag, b, cmd="train-part"):
    r = _run(out, tag, b, cmd=cmd, extra=["--precheck-only"])
    p = out.parent / f"run-{tag}" / "precheck.json"
    return r, (json.loads(p.read_text()) if p.is_file() else None)


@pytest.mark.slow
@needs_assets
def test_edge_rejections(world, seg1):
    out, ins, p1, s1 = seg1
    res, ref = _evals(out, p1, ins["init"], "rej")
    good = _quad(out, p1, s1, res, ref)
    r, doc = _pre(out, "rej-ok", _b(out, ins, _seg_names(2), **good))
    assert r.returncode == 0, (r.stdout + r.stderr)[-2000:]
    # 다른 render(우도 채점)의 지점 평가 → alarm_mismatch
    pm = json.loads((p1 / "manifest.json").read_text())["content_id"]
    r1 = FX.make_results(
        out,
        name="rej-render",
        model_cid=pm,
        suite="bench-a",
        rewards=FX.rewards(50, right=25),
        render="render-3",
    )
    cases = {
        "render": (
            {**good, "alarm_results": [FX.ref(out, r1), good["alarm_results"][1]]},
            "train-part",
            "alarm_mismatch",
        ),
        "ref_model": (
            {**good, "alarm_reference": good["alarm_results"]},
            "train-part",
            "alarm_mismatch",
        ),
        "lr": ({**good, "lr": 1e-3}, "train-part", "resume_mismatch"),
        "quad_partial": (
            {k: v for k, v in good.items() if k != "alarm_model"},
            "train-part",
            "input_invalid",
        ),
        "train_not_last": (good, "train", "param_invalid"),
        "no_judge": (
            {k: v for k, v in good.items() if k != "alarm_judge"},
            "train-part",
            "param_value_missing",
        ),
    }
    for tag, (over, cmd, err) in cases.items():
        names = _seg_names(2) if cmd == "train-part" else {"final": "x", "trace": "x-tr"}
        r, doc = _pre(out, f"rej-{tag}", _b(out, ins, names, **over), cmd=cmd)
        assert r.returncode == 2 and doc is not None, (tag, r.stderr[-1500:])
        assert err in [f["error"] for f in doc["failures"]], (tag, doc)
    # 마지막 지점 뒤 train-part → param_invalid(경보 지점 하나 — 이어 받은 0.10 이 마지막)
    r, doc = _pre(out, "rej-last", _b(out, ins, _seg_names(2), **{**good, "alarm_points": [0.1]}))
    assert r.returncode == 2 and "param_invalid" in [f["error"] for f in doc["failures"]], doc
    # 공식 지시 출발 train 에 probe 없음 → probe_required
    b = FX.bundle(out, ins["recs"], ins["init"], None)
    r, doc = _pre(out, "rej-probe", b, cmd="train")
    assert r.returncode == 2 and "probe_required" in [f["error"] for f in doc["failures"]], doc


@pytest.mark.slow
@needs_assets
def test_probe_start_check_negative_control(world):
    """조기 신호 시작 대조(걸음 0 init 채점 = eval 기준 — 점검 ⑨ 와 같은 함수): 보기 로그 확률을 한 칸 돌리면 첫 걸음 전에 preflight_check_failed."""
    out, ins = _scene(world, "rotate")
    r = _run(
        out,
        "rot",
        _b(out, ins, _seg_names(1)),
        cmd="train-part",
        env={"PMODEL_SFT_BREAK": "probe_rotate"},
    )
    st = _st(out, "rot")
    assert r.returncode == 2 and st["error_type"] == "preflight_check_failed", st
    assert st["failures"][0]["item"] == "probe.start_check"


@pytest.mark.slow
@needs_assets
def test_kill_and_resume_inside_segment(world, seg1):
    """조각 안 끊고 재개(걸음 1 상태를 쓴 뒤 죽임 → 같은 명령) = 끊지 않은 조각(point·state 바이트) · 조기 신호 지점 결과도 같음."""
    _o, _i, p1, s1 = seg1
    out, ins = _scene(world, "kill")
    b = _b(out, ins, _seg_names(1), resume_every_steps=1)
    r = _run(out, "k1", b, cmd="train-part", env={"PMODEL_SFT_BREAK": "kill_after_state:1"})
    assert r.returncode != 0
    r = _run(out, "k2", b, cmd="train-part")
    assert r.returncode == 0, r.stderr[-4000:]
    q1, t1 = _art(out, "p1"), _art(out, "s1")
    assert _sha_tree(q1 / "model") == _sha_tree(p1 / "model")
    assert (q1 / "checkpoint.json").read_bytes() == (p1 / "checkpoint.json").read_bytes()
    assert _sha_tree(t1 / "state") == _sha_tree(s1 / "state")
    assert (t1 / "state.json").read_bytes() == (s1 / "state.json").read_bytes()
    rs = json.loads((_art(out, "t1") / "logs" / "resume.json").read_text())
    assert rs["restarted_at_step"] == 1


# ───────────── 파일럿 확인(기반 출발 — sft.md §8.2) ─────────────


@pytest.fixture(scope="module")
def pilot(world):
    out = world["base"] / "pilot" / "out"
    out.mkdir(parents=True)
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
    # 파일럿 = 같은 설정에 몫만 줄이고 시드가 다른 train(시드 1) — 본 run(시드 0)도 확인함(감사 TC4)
    r = FX.run_cli(
        out,
        out.parent / "run-pilot",
        FX.bundle(
            out,
            recs,
            init,
            cs,
            records_share=0.5,
            seed=1,
            names={"final": "pilot", "trace": "pilot-tr"},
        ),
    )
    assert r.returncode == 0, r.stderr[-4000:]
    pm = _art(out, "pilot")
    return {"out": out, "recs": recs, "init": init, "cs": cs, "pm": pm}


def _pilot_bundle(pl, *, right_pilot=(20, 20), ref_model=None, ack=None, names=None):
    out = pl["out"]
    pcid = json.loads((pl["pm"] / "manifest.json").read_text())["content_id"]
    ccid = ref_model or json.loads((pl["cs"] / "manifest.json").read_text())["content_id"]
    tag = f"{right_pilot[0]}-{right_pilot[1]}-{int(ref_model is not None)}"
    pr, rf = [], []
    for i, suite in enumerate(("dev-a", "dev-b")):
        pr.append(
            FX.ref(
                out,
                FX.make_results(
                    out,
                    name=f"pr-{tag}-{i}",
                    model_cid=pcid,
                    suite=suite,
                    rewards=FX.rewards(50, right=right_pilot[i]),
                ),
            )
        )
        rf.append(
            FX.ref(
                out,
                FX.make_results(
                    out,
                    name=f"rf-{tag}-{i}",
                    model_cid=ccid,
                    suite=suite,
                    rewards=FX.rewards(50, right=22),
                ),
            )
        )
    return FX.bundle(
        out,
        pl["recs"],
        pl["init"],
        pl["cs"],
        names=names or {"final": "main", "trace": "main-tr"},
        pilot_model=FX.ref(out, pl["pm"]),
        pilot_results=pr,
        reference_results=rf,
        pilot_gate={"exam_gap_pp": 5.0, "acknowledged_pilot": ack},
    )


@pytest.mark.slow
@needs_assets
def test_pilot_gate(world, pilot):
    out = pilot["out"]
    # 격차 4%p(44 대 40) → 통과 · 정확히 5%p 는 아래 단위 시험(over)
    r, doc = _pre(out, "pg-ok", _pilot_bundle(pilot, right_pilot=(20, 20)), cmd="train")
    assert r.returncode == 0, (r.stdout + r.stderr)[-2000:]
    # 격차 34%p → sft_pilot_gap(파일럿 id 앞 12자 안내) → 그 값으로 인정하면 통과
    r, doc = _pre(out, "pg-gap", _pilot_bundle(pilot, right_pilot=(5, 5)), cmd="train")
    assert r.returncode == 2 and doc["failures"][0]["error"] == "sft_pilot_gap", doc
    tag = json.loads((pilot["pm"] / "manifest.json").read_text())["content_id"].split(":")[-1][:12]
    assert f"acknowledged_pilot: {tag}" in doc["failures"][0]["message"]
    r, doc = _pre(out, "pg-ack", _pilot_bundle(pilot, right_pilot=(5, 5), ack=tag), cmd="train")
    assert r.returncode == 0, (r.stdout + r.stderr)[-2000:]
    # 짝 아닌 비교(기준 결과의 모델 = init) → pilot_mismatch
    icid = json.loads((pilot["init"] / "manifest.json").read_text())["content_id"]
    r, doc = _pre(out, "pg-pair", _pilot_bundle(pilot, ref_model=icid), cmd="train")
    assert r.returncode == 2 and "pilot_mismatch" in [f["error"] for f in doc["failures"]], doc
    # 한 번 실제로 돌림 — measure 는 측정값만, 판정은 logs
    r = _run(out, "pg-run", _pilot_bundle(pilot, right_pilot=(20, 20)))
    assert r.returncode == 0, r.stderr[-4000:]
    tr = _art(out, "main-tr")
    g = json.loads((tr / "measures.json").read_text())["sft.pilot_gap"]
    assert g["gap_pp"] == pytest.approx(4.0) and set(g) == {"pilot", "reference", "gap_pp"}
    assert (
        json.loads((tr / "logs" / "pilot_judgment.json").read_text())["exam_gap_pp_threshold"]
        == 5.0
    )


@pytest.mark.slow
@needs_assets
def test_base_start_rejects_c_only_inputs(world, pilot):
    out = pilot["out"]
    b = FX.bundle(
        out,
        pilot["recs"],
        pilot["init"],
        pilot["cs"],
        alarm_points=POINTS,
        names={"point": "bp", "train_state": "bs", "trace": "bt"},
    )
    r, doc = _pre(out, "base-part", b, cmd="train-part")
    errs = [f["error"] for f in doc["failures"]]
    assert r.returncode == 2 and "input_invalid" in errs and "param_invalid" in errs, doc


@pytest.mark.slow
@needs_assets
def test_two_rank_segments(world, seg1):
    """분할 2 순위(CPU gloo · DCP 상태): 조각 1 → 조각 2(이음)가 돌고, 상태 꼴 dcp · 조기 신호 채점(모든 순위 참여) · 한 장 조각과 손실 허용오차 안."""
    _o, _i, _p1, s1_single = seg1
    out, ins = _scene(world, "fsdp")
    env = {"PMODEL_SFT_TEST_GPUS": "2"}
    r = _run(out, "f1", _b(out, ins, _seg_names(1), num_gpus=2), cmd="train-part", env=env)
    assert r.returncode == 0, r.stderr[-4000:]
    p1, s1 = _art(out, "p1"), _art(out, "s1")
    assert json.loads((s1 / "state.json").read_text())["format"] == "dcp"
    res, ref = _evals(out, p1, ins["init"], "f")
    b = _b(out, ins, _seg_names(2), num_gpus=2, **_quad(out, p1, s1, res, ref))
    r = _run(out, "f2", b, cmd="train-part", env=env)
    assert r.returncode == 0, r.stderr[-4000:]
    rows = [json.loads(x) for x in (_art(out, "t2") / "trace.jsonl").read_text().splitlines()]
    t1_single = _art(s1_single.parents[2], "t1")
    one = [json.loads(x) for x in (t1_single / "trace.jsonl").read_text().splitlines()]
    assert [x["step"] for x in rows] == [1, 2, 3, 4, 5]
    for x, y in zip(rows[:2], one, strict=True):
        assert x["loss"] == pytest.approx(y["loss"], rel=2e-3)
    fp = json.loads((_art(out, "t2") / "measures.json").read_text())["sft.forgetting_probe"]
    assert [x["step"] for x in fp["points"]] == [2, 5]


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize("cmd", ["train-part", "train"])
def test_reconstruction_from_actual_batches(world, cmd):
    from test_sft_sfull import _run as reconstruct

    out, inputs = _scene(world, f"actual-{cmd}")
    names = _seg_names(1) if cmd == "train-part" else {"final": "end", "trace": "t1"}
    bundle = _b(out, inputs, names)
    if cmd == "train":
        bundle["params"].pop("alarm_points")
        bundle["params"]["limit"] = 3
    tap = out.parent / "batches.jsonl"
    run = _run(out, "actual", bundle, cmd=cmd, env={"PMODEL_SFT_TEST_BATCH_IDS": str(tap)})
    assert run.returncode == 0, run.stderr[-2000:]
    trace = _art(out, "t1")
    params = {k: bundle["params"][k] for k in ("records", "init")}
    params["trace"] = FX.ref(out, trace)
    result, doc = reconstruct(out, out.parent, "trained-ids", params, {"ids": "actual"}, "ids")
    assert result.returncode == 0, (doc, result.stderr[-2000:])
    batches = [json.loads(line) for line in tap.read_text().splitlines()]
    assert len(batches) == (2 if cmd == "train-part" else 3)
    actual = sorted({rid for batch in batches for rid in batch})
    assert json.loads((_art(out, "actual") / "lists/trained.json").read_text()) == actual
