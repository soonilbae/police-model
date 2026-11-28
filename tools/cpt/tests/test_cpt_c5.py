# SPDX-License-Identifier: Apache-2.0
"""cpt 판 3 구현 회차 C5 자기 시험(docs/tools/cpt.md §15.8·§15.8a·§15.9 ⑤b) — 구현자의 최소 시험. 계약·골든·음성 대조 확장은 test-engineer 몫.

A 빠른 묶음(workspace 환경, torch 없음): eval 사본 대조(plan_rows · tokenizer_line_problems) · 점수·구간 · 일반 경보 판정(0.1B 이하 무시 · 법률 하위 밖 ·
  인정) · 개발 기출 경보(한 지점만 낮음 = 안 멈춤 · 연속 둘 = 멈춤 · 인정 뒤 새로 셈) · 점검 ⑤b(어긋남 거부) · 시작 전 검사(다른 init·다른 토크나이저·
  어휘 밖·배치 구성·개발 기출 부분 없음·명령별 경보 파라미터) · 경보 파라미터는 실행 열쇠 밖.
B CPU 묶음(train-hf 하위 프로세스, GPU 없음): 묶음 채점 = 독립 구현(fp32) · stable 전 경로 measures · ⑤b 어긋난 probe 는 첫 걸음 전에 거부(산출 없음) ·
  망각 하락 주입 → 멈춤 → 인정 없이 다시 = 그대로 멈춤 → 인정하고 이어 감 = 경보를 끈 run 과 산출 같음 · 0.1B 이하 하락은 무시 ·
  개발 기출 한 지점만 낮음 = 끝까지 · 연속 둘 = 멈춤 · preflight 의 ⑤b(통과 · 어긋남 거부).
"""

from __future__ import annotations

import hashlib
import json
import random
import sys
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))
sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(HERE.parents[1] / "eval" / "src"))

import cpt_fx as FX  # noqa: E402
import test_cpt_c1 as C1  # noqa: E402
import test_cpt_c3 as C3  # noqa: E402
import test_cpt_c4 as C4  # noqa: E402
from pmodel_cpt import checks  # noqa: E402
from pmodel_cpt._vendor.pmodel_train import forget as FG  # noqa: E402, N812 — C6: cpt forget.py 를 지우고 공용 엔진 사본

needs_hf = C3.needs_hf


# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────


def test_plan_rows_same_as_eval():
    """forget.plan_rows 는 eval engines/hf.plan_rows 의 사본 — 같은 요청에 같은 줄(합침·순서)."""
    from pmodel_eval.engines import hf as EH  # noqa: PLC0415

    rng = random.Random(3)
    for _ in range(30):
        reqs = []
        for _ in range(rng.randrange(1, 40)):
            p = [rng.randrange(5) for _ in range(rng.randrange(1, 6))]
            c = [rng.randrange(9) for _ in range(rng.choice((1, 1, 1, 2, 3)))]
            reqs.append((p, c))
        a = [(r.seq, r.prompt_len, r.index, r.targets) for r in FG.plan_rows(reqs)]
        b = [(r.seq, r.prompt_len, r.index, r.targets) for r in EH.plan_rows(reqs)]
        assert a == b


def test_build_batches_requests_cover_lines():
    lines = FX.probe_lines()
    bp = FG.build_batches(lines, rows_per_batch=8, chunk_lines=50)
    n_req = sum(len(ln["option_ids"]) for ln in lines)
    got = sorted(q for r in bp["rows"] for q in r[4])
    assert got == list(range(n_req)) and len(bp["req_line"]) == n_req
    assert all(len(b) <= 8 for b in bp["batches"])
    # 묶음(chunk_lines)마다 따로 짬 — 한 묶음 안 행이 다른 묶음 줄의 요청을 섞지 않음
    for r in bp["rows"]:
        assert len({bp["req_line"][q] // 50 for q in r[4]}) == 1


def _eval_line_problems(doc, lines, art_m, model_dir, model_m):
    from pmodel_eval import probeflow as PF  # noqa: PLC0415

    return PF.tokenizer_line_problems(doc, lines, art_m, model_dir, model_m)


def test_tokenizer_line_problems_same_as_eval(tmp_path):
    """소비자 requires probe.tokenizer_line_matches — cpt 사본과 eval 원본이 같은 판정·같은 문구."""
    out = tmp_path / "o"
    init = FX.make_fake_checkpoint(out, line="L1")
    im = json.loads((init / "manifest.json").read_text())
    lines = FX.probe_lines()
    doc = {"tokenizer_line": im["tokenizer_line"], "init": im["content_id"]}
    art_m = {"tokenizer_line": im["tokenizer_line"]}
    bad_tok = [dict(lines[0], prompt_ids=[10**6])] + lines[1:]
    cases = [
        (doc, lines, art_m),
        ({**doc, "tokenizer_line": "sha256:" + "0" * 64}, lines, art_m),
        ({**doc, "init": "merkle:sha256:" + "1" * 64}, lines, art_m),
        (doc, bad_tok, art_m),
        (doc, lines, {"tokenizer_line": "x"}),
    ]
    for d, ls, am in cases:
        mine = FG.tokenizer_line_problems(d, ls, am, init, im)
        theirs = _eval_line_problems(d, ls, am, init, im)
        assert mine == theirs
    assert FG.tokenizer_line_problems(*cases[0][:3], init, im) == []
    assert all(FG.tokenizer_line_problems(d, ls, am, init, im) for d, ls, am in cases[1:])


def _meta(benches: dict[str, tuple[str, bool]], n: int = 30, groups: int = 3):
    """합성 판정 재료 — 벤치마다 n 문항 × 순환 2, 보기 4, 정답 0. 개발 기출은 group = 문항 // groups."""
    meta = []
    for b, (part, _avg) in benches.items():
        for i in range(n):
            for _r in range(2):
                meta.append([b, part, f"{i:03d}", f"g{i // groups}", 0, 4])
    bm = {
        b: {"part": part, "in_alarm_avg": avg, "items": n * 2} for b, (part, avg) in benches.items()
    }
    return meta, bm


BENCH4 = {
    "a": ("forgetting_watch", True),
    "b": ("forgetting_watch", True),
    "law": ("forgetting_watch", False),
    "dev": ("domain_watch", True),
}


def _picks(meta, wrong: dict[str, float]) -> list[int]:
    """벤치마다 앞 몫(wrong[b])의 문항을 틀리게."""
    out = []
    for m in meta:
        n_wrong = int(round(wrong.get(m[0], 0.0) * 30))
        out.append(1 if int(m[2]) < n_wrong else 0)
    return out


FA = {
    "enabled": True,
    "after_tokens": 100,
    "drop_pp": 2.0,
    "ci_excludes_zero": True,
    "acknowledged_until_tokens": None,
}
DA = {
    "enabled": True,
    "after_tokens": 300,
    "consecutive": 2,
    "ci_level": 0.95,
    "acknowledged_until_tokens": None,
}


def test_scores_and_ci_shape():
    meta, bm = _meta(BENCH4)
    base = _picks(meta, {})
    book = FG.Book(meta, bm, base, 0.95)
    book.add(50, _picks(meta, {"a": 0.2}))
    p = book.fpoints()[0]
    # 경보 평균 = a·b 의 단순 평균(법률 하위 밖) — a 가 20%p 떨어지면 평균 10%p
    assert p["benches_in_avg"] == ["a", "b"]
    assert abs(p["drop_pp"] - 10.0) < 1e-9 and abs(p["avg"] - 0.9) < 1e-9
    assert p["ci"][0] > 0 and p["ci"][0] <= p["drop_pp"] <= p["ci"][1]
    assert p["by_bench"]["law"]["in_alarm_avg"] is False
    # 같은 입력 → 같은 구간(씨앗 고정)
    b2 = FG.Book(meta, bm, base, 0.95)
    b2.add(50, _picks(meta, {"a": 0.2}))
    assert b2.fpoints()[0]["ci"] == p["ci"]
    assert FG.argmax_first([0.5, 0.5, 0.1]) == 0 and FG.argmax_first([0.1, 0.7, 0.7]) == 1


def test_forgetting_alarm_rules():
    meta, bm = _meta(BENCH4)
    book = FG.Book(meta, bm, _picks(meta, {}), 0.95)
    big = _picks(meta, {"a": 0.3, "b": 0.3})
    book.add(100, big)  # after_tokens 지점 자체 — 보고만(「이후」)
    assert book.alarm(FA, None, 100) is None
    book.add(200, _picks(meta, {"law": 1.0}))  # 법률 하위만 떨어짐 — 경보 평균 밖
    assert book.fpoints()[1]["drop_pp"] == 0.0 and book.alarm(FA, None, 200) is None
    book.add(250, _picks(meta, {"a": 1 / 30}))  # 한 문항(평균 1.67%p) — 문턱 아래
    assert book.alarm(FA, None, 250) is None
    book.add(300, big)
    al = book.alarm(FA, None, 300)
    assert al is not None and al["kind"] == "forgetting_alarm" and al["tokens"] == 300
    assert "acknowledged_until_tokens: 300" in al["message"]
    # 인정하면 그 지점까지는 울리지 않음, 다음 지점에서 다시 판정
    assert book.alarm({**FA, "acknowledged_until_tokens": 300}, None, 300) is None
    book.add(400, big)
    assert book.alarm({**FA, "acknowledged_until_tokens": 300}, None, 400)["tokens"] == 400
    # 꺼진 경보는 판정하지 않음 · 구간 조건을 끄면 하락만으로
    assert book.alarm({**FA, "enabled": False}, None, 400) is None


def test_domain_alarm_consecutive_and_ack():
    meta, bm = _meta(BENCH4)
    book = FG.Book(meta, bm, _picks(meta, {}), 0.95)
    low = _picks(meta, {"dev": 0.5})
    same = _picks(meta, {})
    seq = [(250, low), (500, low), (1000, same), (1500, low), (2000, low)]
    for t, pk in seq:
        book.add(t, pk)
    # 250 은 판정 밖(≤ 0.3B 꼴의 after_tokens) · 500 한 지점만 낮음 → 안 멈춤 · 1500·2000 연속 둘 → 2000 에서
    assert book.alarm(None, DA, 1000) is None
    assert book.alarm(None, DA, 1500) is None
    al = book.alarm(None, DA, 2000)
    assert al is not None and al["kind"] == "domain_alarm" and al["tokens"] == 2000
    # 인정 지점(1500) 뒤부터 새로 셈 — 2000 하나뿐이라 안 멈춤
    assert book.alarm(None, {**DA, "acknowledged_until_tokens": 1500}, 2000) is None
    m = FG.measures_of(book, None, DA, None)["cpt.domain_watch"]
    assert [p["judged"] for p in m["points"]] == [False, True, True, True, True]
    assert [p["low"] for p in m["points"]] == [False, True, False, True, True]
    assert m["alarm_at"] == 2000  # 인정과 무관한 값
    # 경보 설정이 없으면 판정 칸은 null(기준 없음 — 0 이 아님)
    m0 = FG.measures_of(book, None, None, None)["cpt.domain_watch"]
    assert m0["alarm_at"] is None and m0["points"][0]["judged"] is None


def test_domain_part_absent_measure():
    meta, bm = _meta({k: v for k, v in BENCH4.items() if k != "dev"})
    book = FG.Book(meta, bm, _picks(meta, {}), 0.95)
    book.add(10, _picks(meta, {}))
    m = FG.measures_of(book, FA, DA, None)
    assert m["cpt.domain_watch"] == {
        "part_present": False,
        "points": [],
        "baseline": None,
        "alarm_at": None,
    }
    assert m["cpt.forgetting_watch"]["points"][0]["drop_pp"] == 0.0


def test_check_5b_agree_and_reject():
    meta, bm = _meta(BENCH4)
    rng = random.Random(1)
    ref = [[rng.uniform(-3, -1) for _ in range(4)] for _ in meta]
    ok = FG.check_5b(meta, [[v + 1e-5 for v in r] for r in ref], ref, bm)
    assert (
        ok["pass"]
        and ok["agree_share"] == 1.0
        and ok["avg_diff_pp"] == 0.0
        and FG.check_5b_pass(ok)
    )
    # 줄의 3% 를 다른 보기로 — 일치율 0.97 < 0.99 → 거부
    bad = [list(r) for r in ref]
    for i in range(0, len(bad), 33):
        j = FG.argmax_first(bad[i])
        bad[i][(j + 1) % 4] = bad[i][j] + 1.0
    r = FG.check_5b(meta, bad, ref, bm)
    assert not r["pass"] and not FG.check_5b_pass(r) and "일치율" in r["problems"][0]
    # 동점(우도 차 < 1e-6) 줄을 셈
    tie = [list(x) for x in ref]
    tie[0] = [-1.0, -1.0, -2.0, -3.0]
    assert FG.check_5b(meta, tie, ref, bm)["ties"] >= 1


def _series_ok(out: Path, b: Path, init: Path, cmd: str = "stable", **over):
    ctrl = C3._ctrl(out, b, init)
    return C3.series_bundle(out, b, init, cmd, "x", ctrl, **over)["params"]


def _world(tmp_path: Path):
    out = tmp_path / "o"
    init = FX.make_fake_checkpoint(out, line="L1")
    line, sep = C1._init_line_sep(init)
    b = C1.make_phased_binidx(
        out,
        eos=sep,
        line=line,
        main=C1._docs(11, 120, eos=sep, mean_len=12),
        anneal=C1._docs(12, 30, eos=sep, mean_len=12),
    )
    return out, b, init


def _pf(plan) -> set[tuple[str, str]]:
    return C3._fails(plan)


def test_probe_precheck_accept_and_reject(tmp_path):
    out, b, init = _world(tmp_path)
    ok = _series_ok(out, b, init)
    plan = checks.precheck(ok, out, command="stable")
    assert not _pf(plan), plan.failures
    assert plan.probe_batch == {"rows_per_batch": 8, "chunk_lines": 2048}
    assert any("망각 문항" in n and "syn_law" in n for n in plan.notes)
    cases = {
        "other_init": (
            {"init_cid": "merkle:sha256:" + "2" * 64},
            ("inputs.probe_shape", "input_invalid"),
        ),
        "other_line": (
            {"line": "sha256:" + "3" * 64},
            ("inputs.probe_shape", "edges_tokenizer_mismatch"),
        ),
        "vocab": (
            {
                "lines": [
                    dict(ln, prompt_ids=[10**6]) if i == 0 else ln
                    for i, ln in enumerate(FX.probe_lines())
                ]
            },
            ("inputs.probe_shape", "edges_tokenizer_mismatch"),
        ),
        "batch": (
            {"batch": {**FX.PROBE_BATCH, "engine": "vllm"}},
            ("inputs.probe_shape", "input_invalid"),
        ),
        "merge": (
            {"batch": {**FX.PROBE_BATCH, "single_token_merge": False}},
            ("inputs.probe_shape", "input_invalid"),
        ),
        "gold": (
            {
                "lines": [
                    dict(ln, gold=9) if i == 3 else ln for i, ln in enumerate(FX.probe_lines())
                ]
            },
            ("inputs.probe_shape", "input_invalid"),
        ),
    }
    for name, (kw, want) in cases.items():
        pr = FX.make_probe(out, init, name=f"neg-{name.replace('_', '-')}", **kw)
        got = _pf(checks.precheck({**ok, "probe": FX.ref(out, pr)}, out, command="stable"))
        assert want in got, (name, got)
    # 개발 기출 부분이 없는 probe — 개발 기출 경보를 켜면 거부, 끄면 통과
    nodev = FX.make_probe(
        out, init, name="nodev", lines=FX.probe_lines(parts=("forgetting_watch",))
    )
    p2 = {**ok, "probe": FX.ref(out, nodev)}
    assert ("inputs.probe_shape", "input_invalid") in _pf(
        checks.precheck({**p2, "domain_alarm": DA}, out, command="stable")
    )
    assert not _pf(
        checks.precheck({**p2, "domain_alarm": {**DA, "enabled": False}}, out, command="stable")
    )
    # 일반 능력 평균 벤치가 없는 probe — 망각 경보를 켜면 거부
    onlylaw = FX.make_probe(
        out,
        init,
        name="onlylaw",
        lines=[ln for ln in FX.probe_lines() if ln["bench"] in ("syn_law", "syn_dev")],
    )
    got = _pf(
        checks.precheck(
            {**ok, "probe": FX.ref(out, onlylaw), "forgetting_alarm": FA}, out, command="stable"
        )
    )
    assert ("inputs.probe_shape", "input_invalid") in got


def test_alarm_params_command_fit_and_identity(tmp_path):
    out, b, init = _world(tmp_path)
    ok = _series_ok(out, b, init, forgetting_alarm=FA, domain_alarm=DA)
    p1 = checks.precheck(ok, out, command="stable")
    assert not _pf(p1), p1.failures
    # 인정 값을 적어도·경보를 꺼도 실행 열쇠 그대로(cache_ignore — 부분 산출에서 이어 감)
    p2 = checks.precheck(
        {**ok, "forgetting_alarm": {**FA, "acknowledged_until_tokens": 640}, "domain_alarm": None},
        out,
        command="stable",
    )
    assert p1.keys == p2.keys
    # train·preflight 는 경보 파라미터를 받지 않음
    tr = C1.wsd_bundle(out, b, init)["params"]
    got = _pf(checks.precheck({**tr, "forgetting_alarm": FA}, out, command="train"))
    assert ("params.command_fit", "param_invalid") in got
    # 잘못된 값(음수 문턱)은 스키마가 거부
    got = _pf(
        checks.precheck({**ok, "forgetting_alarm": {**FA, "drop_pp": -1}}, out, command="stable")
    )
    assert ("params.schema", "param_invalid") in got


# ───────────────────────────── B. CPU 묶음 ─────────────────────────────


@pytest.fixture(scope="module")
def c5_world(tmp_path_factory):
    """init(ckpt import 가짜 모델) · 구간 있는 학습 자료 · 점검 대역 · 망각 문항 둘(정상 — 정답 = init 이 고른 보기라 기준 정확도 ≈ 1 · 기준 점수를
    3% 줄에서 다른 보기로 바꾼 것 — ⑤b 음성 대조)."""
    if not C3.HAS_HF:
        pytest.skip("train-hf 인터프리터 없음")
    w = tmp_path_factory.mktemp("c5_cpu")
    out = w / "output"
    out.mkdir()
    init = C1.real_init(w, out)
    line, sep = C1._init_line_sep(init)
    b = C4.make_blend_binidx(  # blend 꼴(점검표 칸 있음) — stable 과 preflight 가 같은 자료
        out,
        eos=sep,
        line=line,
        main=C1._docs(11, 120, eos=sep, mean_len=12),
        anneal=C1._docs(12, 30, eos=sep, mean_len=12),
    )
    lines = FX.probe_lines()
    refs = FX.model_refs(init, lines, dtype="fp32", tmp=w / "ref")  # eval 기준 점수와 같은 fp32(점검 ⑤b (ⅰ) — cpt.md §15.38)
    for ln, r in zip(lines, refs, strict=True):
        ln["gold"] = FG.argmax_first(r)
    pf = C3._ctrl(out, b, init)["preflight"]
    good = FX.make_probe(out, init, name="c5-probe", lines=lines, refs=refs)
    bad_refs = [list(r) for r in refs]
    for i in range(0, len(bad_refs), 20):
        j = FG.argmax_first(bad_refs[i])
        bad_refs[i][(j + 1) % len(bad_refs[i])] = bad_refs[i][j] + 2.0
    bad = FX.make_probe(out, init, name="c5-probe-bad", lines=lines, refs=bad_refs)
    return (
        w,
        out,
        init,
        b,
        {"preflight": pf, "probe": FX.ref(out, good)},
        FX.ref(out, bad),
        lines,
        refs,
    )


def _root(w: Path, tag: str) -> Path:
    return C3._fresh_root(w, tag)


def _ctrl_in(root: Path, ctrl: dict[str, Any], key: str = "probe") -> dict[str, Any]:
    pf = FX.art_dir(root / "cpt" / "c3-preflight")
    pr = root / ctrl[key]["path"].replace("<output>/", "")
    return {"preflight": FX.ref(root, pf), "probe": FX.ref(root, pr)}


def _status(rd: Path) -> dict[str, Any]:
    return json.loads((rd / "status.json").read_text())


def _measures(root: Path, st: dict[str, Any], role: str = "trace") -> dict[str, Any]:
    return json.loads((root / st[role] / "measures.json").read_text())


def _sha_tree(d: Path) -> dict[str, str]:
    return {
        f.relative_to(d).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
        for f in sorted(d.rglob("*"))
        if f.is_file()
        and "logs" not in f.relative_to(d).parts
        and f.name not in ("manifest.json", "measures.json")
    }


@needs_hf
@pytest.mark.slow
def test_engine_scoring_matches_independent(c5_world, tmp_path):
    """묶음 채점(오른쪽 채움·합침·logits_to_keep — fp32, 한 장) = 보기마다 따로 돈 독립 구현(probe_ref.py) — 같은 고른 보기·차 1e-4 안."""
    w, out, init, *_rest, lines, _refs = c5_world
    ref32 = FX.model_refs(init, lines, dtype="fp32", tmp=tmp_path / "r32")
    bp = FG.build_batches(lines, rows_per_batch=8, chunk_lines=2048)
    toks = bp.pop("tokens")
    script = tmp_path / "score.py"
    script.write_text(
        "import json, sys\nfrom array import array\nimport torch, transformers\n"
        "from pmodel_cpt._vendor.pmodel_train import forget as FG\nfrom pmodel_cpt.engines.watch import Watcher\n"
        "d = sys.argv[1]\nlines = json.load(open(d + '/lines.json'))\nbp = json.load(open(d + '/rows.json'))\n"
        "m = transformers.AutoModelForCausalLM.from_pretrained(sys.argv[2], dtype=torch.float32, attn_implementation='sdpa')\n"
        "w = {'dir': d + '/res', 'sig': 's', 'rows': d + '/rows.json', 'tokens': d + '/tok.i32', 'meta': d + '/meta.json', 'step_tokens': 1, 'points': []}\n"
        "wt = Watcher(w, dev=torch.device('cpu'), autocast=False)\n"
        "json.dump(wt._score(m, m), open(d + '/got.json', 'w'))\n",
        encoding="utf-8",
    )
    d = tmp_path / "s"
    d.mkdir()
    with open(d / "tok.i32", "wb") as f:
        from array import array  # noqa: PLC0415

        array("i", toks).tofile(f)
    bp["n_tokens"] = len(toks)
    (d / "rows.json").write_text(json.dumps(bp))
    (d / "lines.json").write_text(json.dumps(lines))
    (d / "meta.json").write_text(
        json.dumps({"lines": FG.line_meta(lines), "benches": {}, "ref": ref32})
    )
    import os  # noqa: PLC0415
    import subprocess  # noqa: PLC0415

    r = subprocess.run(
        [str(C3.KF.TRAIN_PY), "-P", str(script), str(d), str(init / "model")],
        env={
            **os.environ,
            "PYTHONPATH": str(HERE.parent / "src"),
            "CUDA_VISIBLE_DEVICES": "",
            "OMP_NUM_THREADS": "2",
        },
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-3000:]
    got = json.loads((d / "got.json").read_text())
    worst = max(
        abs(a - b) for x, y in zip(got, ref32, strict=True) for a, b in zip(x, y, strict=True)
    )
    assert worst < 1e-4, worst
    assert [FG.argmax_first(x) for x in got] == [FG.argmax_first(y) for y in ref32]


@needs_hf
@pytest.mark.slow
@pytest.mark.parametrize("path", ["fsdp", "single"])
def test_stable_measures_and_5b(c5_world, path):
    w, out, init, b, ctrl, _bad, lines, _refs = c5_world
    root = _root(w, f"m-{path}")
    bb, ii = C3._in(root, b), C3._in(root, init)
    # 판정은 끝 뒤(after_tokens 큼) — 작은 무작위 모델은 lr 3e-3 학습에서 실제로 크게 흔들려 경보가 울림(첫 시도에서 160 토큰 지점 29%p — 경보가 도는 것은
    # 손잡이 시험이 봄), 여기서는 채점·measures 꼴만
    far = 10**9
    bd = C3.series_bundle(
        root,
        bb,
        ii,
        "stable",
        f"m{path[0]}",
        _ctrl_in(root, ctrl),
        forgetting_alarm={**FA, "after_tokens": far},
        domain_alarm={**DA, "after_tokens": far},
    )
    rd = w / f"runs-m-{path}"
    r = C3.run_cmd("stable", bd, root, rd, path=path)
    C3._ok(r)
    st = _status(rd)
    m = _measures(root, st)
    fw, dw = m["cpt.forgetting_watch"], m["cpt.domain_watch"]
    pts = m["cpt.points"]["tokens_seen"]
    assert [p["tokens"] for p in fw["points"]] == pts and [p["tokens"] for p in dw["points"]] == pts
    pv = fw["baseline"]["probe_vs_eval"]
    assert pv["pass"] and pv["by_part"]["forgetting_watch"]["agree_share"] >= 0.99, pv
    assert fw["baseline"]["benches_in_avg"] == ["syn_a", "syn_b"]
    assert dw["part_present"] and dw["baseline"]["questions"] == 24
    log = json.loads((root / st["trace"] / "logs" / "watch.json").read_text())
    assert log["baseline"]["cached"] is False and len(log["points"]) == len(pts)
    print("⑤b", path, json.dumps(pv, ensure_ascii=False), "기준", fw["baseline"]["avg"])  # noqa: T201 — -s 로 볼 때 보고 재료


@needs_hf
@pytest.mark.slow
def test_5b_mismatch_refused_before_first_step(c5_world):
    w, out, init, b, ctrl, bad, *_ = c5_world
    root = _root(w, "bad5b")
    bb, ii = C3._in(root, b), C3._in(root, init)
    c = _ctrl_in(root, ctrl)
    c["probe"] = FX.ref(root, root / bad["path"].replace("<output>/", ""))
    bd = C3.series_bundle(root, bb, ii, "stable", "bad", c)
    rd = w / "runs-bad5b"
    r = C3.run_cmd("stable", bd, root, rd)
    assert r.returncode == 2, r.stderr[-3000:]
    st = _status(rd)
    assert st["error_type"] == "preflight_check_failed" and "⑤b" in st["message"], st["message"]
    assert not (root / "cpt" / "c3-bad-trace").exists()
    # 첫 걸음 전 — 재개 상태도 내보낸 지점도 없음
    part = next((root / "_partial").iterdir())
    assert not (part / "state").exists() and not (part / "points").exists()


def _alarm_run(w, ctrl, b, init, tag, *, alarm, knob, root=None, cmd="stable", rd_tag=None):
    root = root or _root(w, tag)
    bb, ii = C3._in(root, b), C3._in(root, init)
    bd = C3.series_bundle(root, bb, ii, cmd, tag.split("-")[0], _ctrl_in(root, ctrl), **alarm)
    rd = w / f"runs-{rd_tag or tag}"
    r = C3.run_cmd(cmd, bd, root, rd, env={"PMODEL_CPT_BREAK": knob} if knob else None)
    return root, rd, r


@needs_hf
@pytest.mark.slow
def test_forgetting_alarm_stop_ack_resume_equals_unalarmed(c5_world):
    """망각 하락 주입(640 토큰 지점) → 멈춤(exit 2, 그 지점 재개 상태) → 인정 없이 다시 = 그대로 멈춤 → 인정 640 → 이어 감 =
    경보를 끈 run 과 trace·지점·measures(망각 감시) 같음."""
    w, out, init, b, ctrl, *_ = c5_world
    knob = "watch_flip:forgetting_watch:640:640"
    root, rd, r = _alarm_run(w, ctrl, b, init, "fa-stop", alarm={"forgetting_alarm": FA}, knob=knob)
    assert r.returncode == 2, r.stderr[-3000:]
    st = _status(rd)
    assert st["error_type"] == "forgetting_alarm" and "640 토큰 지점" in st["message"], st
    part = next((root / "_partial").iterdir())
    assert (part / "state" / "step-000000020" / "progress.json").is_file()
    assert not list(part.glob("probe/point-*00001280.json"))  # 다음 지점은 가지 않음
    # 인정 없이 같은 명령 → 학습 없이 그대로 멈춤
    _, rd2, r2 = _alarm_run(
        w,
        ctrl,
        b,
        init,
        "fa-stop",
        alarm={"forgetting_alarm": FA},
        knob=knob,
        root=root,
        rd_tag="fa-stop2",
    )
    assert r2.returncode == 2 and _status(rd2)["error_type"] == "forgetting_alarm"
    # 인정하고 이어 감
    ack = {**FA, "acknowledged_until_tokens": 640}
    _, rd3, r3 = _alarm_run(
        w,
        ctrl,
        b,
        init,
        "fa-stop",
        alarm={"forgetting_alarm": ack},
        knob=knob,
        root=root,
        rd_tag="fa-stop3",
    )
    C3._ok(r3)
    s3 = _status(rd3)
    m3 = _measures(root, s3)
    assert json.loads((root / s3["trace"] / "logs" / "alarm_ack.json").read_text())[
        "acknowledged_until_tokens"
    ] == {"forgetting_alarm": 640}
    assert (
        json.loads((root / s3["trace"] / "logs" / "resume.json").read_text())["restarted_at_step"]
        == 20
    )
    # 경보를 끈 run(같은 손잡이 — 같은 주입)
    root4, rd4, r4 = _alarm_run(
        w, ctrl, b, init, "fa-off", alarm={"forgetting_alarm": {**FA, "enabled": False}}, knob=knob
    )
    C3._ok(r4)
    s4 = _status(rd4)
    m4 = _measures(root4, s4)
    for k in ("cpt.forgetting_watch", "cpt.domain_watch", "cpt.ledger", "cpt.tokens_seen"):
        assert m3[k] == m4[k], k
    assert _sha_tree(root / s3["trace"]) == _sha_tree(root4 / s4["trace"])
    assert _sha_tree(root / s3["points"]) == _sha_tree(root4 / s4["points"])
    fp = {p["tokens"]: p for p in m3["cpt.forgetting_watch"]["points"]}
    assert fp[640]["drop_pp"] > 50 and fp[1280]["drop_pp"] == 0.0


@needs_hf
@pytest.mark.slow
def test_forgetting_drop_before_after_tokens_ignored(c5_world):
    """after_tokens(320) 이하 지점(160)의 하락은 보고만 — 끝까지 감."""
    w, out, init, b, ctrl, *_ = c5_world
    root, rd, r = _alarm_run(
        w,
        ctrl,
        b,
        init,
        "fa-early",
        alarm={"forgetting_alarm": {**FA, "after_tokens": 320}},
        knob="watch_flip:forgetting_watch:160:320",
    )
    C3._ok(r)
    fp = {p["tokens"]: p for p in _measures(root, _status(rd))["cpt.forgetting_watch"]["points"]}
    assert fp[160]["drop_pp"] > 50 and fp[320]["drop_pp"] > 50


@needs_hf
@pytest.mark.slow
def test_domain_alarm_single_low_continues_two_consecutive_stop(c5_world):
    w, out, init, b, ctrl, *_ = c5_world
    da = {**DA, "after_tokens": 320}
    root, rd, r = _alarm_run(
        w,
        ctrl,
        b,
        init,
        "da-one",
        alarm={"domain_alarm": da},
        knob="watch_flip:domain_watch:640:640",
    )
    C3._ok(r)
    st1 = _status(rd)
    dw = _measures(root, st1)["cpt.domain_watch"]
    # 〔C-lora — D2-0595〕 판정 칸은 measure 가 아니라 trace logs/domain_judgment.json(measure 는 ci95 만 — 경보 설정과 무관)
    assert all(set(p) == {"tokens", "acc", "diff_pp", "ci95"} for p in dw["points"]), dw
    dj = json.loads((root / st1["trace"] / "logs" / "domain_judgment.json").read_text())
    assert [p["low"] for p in dj["points"] if p["judged"]] == [True, False, False] and dj[
        "alarm_at"
    ] is None
    root2, rd2, r2 = _alarm_run(
        w,
        ctrl,
        b,
        init,
        "da-two",
        alarm={"domain_alarm": da},
        knob="watch_flip:domain_watch:640:1280",
    )
    assert r2.returncode == 2, r2.stderr[-3000:]
    st = _status(rd2)
    assert (
        st["error_type"] == "domain_alarm"
        and "1280 토큰 지점" in st["message"]
        and "연속 2 번" in st["message"]
    ), st


@needs_hf
@pytest.mark.slow
def test_preflight_5b_pass_and_reject(c5_world):
    w, out, init, b, ctrl, bad, *_ = c5_world
    root = _root(w, "pf5b")
    bb, ii = C3._in(root, b), C3._in(root, init)
    bd = C4.preflight_bundle(root, bb, ii)
    bd["params"]["probe"] = _ctrl_in(root, ctrl)["probe"]
    rd = w / "runs-pf5b"
    C3._ok(C3.run_cmd("preflight", bd, root, rd))
    m = _measures(root, _status(rd), "report")
    assert (
        m["cpt.preflight"]["checks"]["⑤b"] == "pass"
        and m["cpt.preflight"]["probe_vs_eval"]["agree_share"] >= 0.99
    )
    lg = json.loads((root / _status(rd)["report"] / "logs" / "plan_device_time.json").read_text())  # §15.30 ②
    assert lg["device_time"]["eval_save_basis"]["probe_seconds"] is not None
    bd2 = C4.preflight_bundle(root, bb, ii)
    bd2["params"]["probe"] = FX.ref(root, root / bad["path"].replace("<output>/", ""))
    rd2 = w / "runs-pf5b-bad"
    r2 = C3.run_cmd("preflight", bd2, root, rd2)
    assert r2.returncode == 2
    st = _status(rd2)
    assert st["error_type"] == "preflight_check_failed" and any(
        f["item"] == "preflight.⑤b" for f in st["failures"]
    ), st
    # ⑤b 가 어긋나면 1 회 첫 걸음 전에 멈춤 — 짧은 학습의 재개 상태·내보낸 지점이 남지 않음(데이터 검증 지적 — 처음 구현은 학습 뒤 거부)
    assert not list(root.glob("_partial/*/state")) and not list(root.glob("_partial/*/points"))
    assert "순위" not in st["message"] and "0.9" in st["message"]
