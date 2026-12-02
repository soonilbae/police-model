# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 점검 번호(①…⑨) 글자
"""sft 구현 회차 S2 자기 시험(docs/tools/sft.md §4.1 어휘 포함 · §11 출발 전 점검 · §13 edges.preflight_same·edges.probe_same) — 구현자의 최소 시험.
계약·골든·음성 대조 확장은 test-engineer 몫.

A 빠른 묶음(workspace 환경 — torch 없음): 어휘 포함 검사(HF 캐시의 Qwen3 4B·8B·14B 기반·지시 짝 토크나이저 파일만 읽음 + 어긋난 사본) · 판정 함수 ·
  점검 걸음·재개 걸음·분포 격차 표본 규칙 · 공용 엔진 망각 채점 사본(forget) = cpt 원본.
C CPU 종단(train-hf 하위 프로세스, GPU 없음 — slow): 기반 출발 preflight 산출·단독 재검사 · train 이 승인 점검을 받음(같음 통과 · 다른 칸 거부) ·
  점검 음성 대조(② 손실 배율 · ④ 경계 누수 · ⑤ 옵티마이저 빼고 재개 · ⑥ 끝 토큰 지움 · ⑨ 보기 돌림) · 지시 출발 + 망각 문항 ⑨ 통과 · probe 대조 거부.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import sft_fx as FX  # noqa: E402
from pmodel_sft import checks  # noqa: E402
from pmodel_sft import preflight as PF  # noqa: E402
from pmodel_sft._vendor.pmodel_train import forget as FG  # noqa: E402

needs_assets = pytest.mark.skipif(
    not FX.have_assets(), reason="train-hf 인터프리터 또는 HF 캐시의 Qwen3 토크나이저 없음"
)

#: HF 캐시 판 고정 짝(D2-0597·D2-0598 — 기반, 지시) — 토크나이저 파일만 읽음
PAIRS = {
    "4B": (
        "models--Qwen--Qwen3-4B-Base/snapshots/906bfd4b4dc7f14ee4320094d8b41684abff8539",
        "models--Qwen--Qwen3-4B/snapshots/1cfa9a7208912126459214e8b04321603b3df60c",
    ),
    "8B": (
        "models--Qwen--Qwen3-8B-Base/snapshots/49e3418fbbbca6ecbdf9608b4d22e5a407081db4",
        "models--Qwen--Qwen3-8B/snapshots/b968826d9c46dd6066d109eabc6255188de91218",
    ),
    "14B": (
        "models--Qwen--Qwen3-14B-Base/snapshots/0b0bd3732e2c374d483664439ea334928b65f304",
        "models--Qwen--Qwen3-14B/snapshots/40c069824f4251a91eefaf281ebe4c544efd3e18",
    ),
}
ADDED = ["<tool_response>", "</tool_response>", "<think>", "</think>"]


def _pair(size: str) -> tuple[Path, Path]:
    b, i = PAIRS[size]
    bd, idd = FX.HF_HUB / b, FX.HF_HUB / i
    if not ((bd / "tokenizer.json").is_file() and (idd / "tokenizer.json").is_file()):
        pytest.skip(f"HF 캐시에 Qwen3 {size} 짝 토크나이저 없음")
    return bd, idd


# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────


@pytest.mark.parametrize("size", ["4B", "8B", "14B"])
def test_vocab_inclusion_real_pairs(size):
    """D2-0604 ① (a): 실제 기반·지시 짝(세 크기) — 틀 출처(지시) 어휘 ⊇ 출발(기반) 어휘 · 공통 토큰 같은 id · 더한 넷 id < vocab_size."""
    bd, idd = _pair(size)
    vb, pb = checks.vocab_map(bd)
    vi, pi = checks.vocab_map(idd)
    assert not pb and not pi
    vs = json.loads((bd / "config.json").read_text(encoding="utf-8"))["vocab_size"]
    r = checks.vocab_inclusion(vb, vi, vs)
    assert r["problems"] == [], r["problems"]
    assert r["added"] == ADDED and r["added_ids"] == [151665, 151666, 151667, 151668]
    # 반대 방향(지시 판에서 출발해 기반 판 틀을 쓰는 꼴)은 포함이 아님 — 출발 어휘의 넷이 틀 출처에 없음
    assert checks.vocab_inclusion(vi, vb, vs)["problems"] == [
        "출발 어휘의 토큰 4개가 틀 출처에 없음"
    ]


def test_vocab_inclusion_negative_copies():
    """어긋난 사본(음성 대조): 공통 토큰 id 바꿈 · 더한 토큰 id ≥ vocab_size · 더한 토큰이 출발 어휘의 id 를 씀 · 출발 토큰이 빠짐."""
    bd, idd = _pair("8B")
    vb, _ = checks.vocab_map(bd)
    vi, _ = checks.vocab_map(idd)
    vs = 151936
    moved = dict(vi)
    moved["hello"], moved["world"] = vi["world"], vi["hello"]
    assert checks.vocab_inclusion(vb, moved, vs)["problems"] == ["공통 토큰 2개의 id 가 다름"]
    over = dict(vi)
    over["</think>"] = vs
    assert any(
        "vocab_size 151936 이상" in x for x in checks.vocab_inclusion(vb, over, vs)["problems"]
    )
    clash = dict(vi)
    clash["<think>"] = vi["hello"]
    assert any(
        "출발 어휘의 id 를 씀" in x for x in checks.vocab_inclusion(vb, clash, vs)["problems"]
    )
    gone = {k: v for k, v in vi.items() if k != "hello"}
    assert checks.vocab_inclusion(vb, gone, vs)["problems"] == [
        "출발 어휘의 토큰 1개가 틀 출처에 없음"
    ]
    assert checks.vocab_inclusion(vb, vi, None)[
        "problems"
    ]  # vocab_size 를 모르면 더한 id 를 보증하지 못함


@pytest.mark.parametrize("size", ["4B", "8B", "14B"])
def test_tokenizer_rules_real_pairs(size):
    """㉳(sft.md §4.1 — D2-0620 (a)): 실제 기반·지시 짝 세 크기 — 병합 규칙의 JSON 꼴은 다르지만(기반 「a b」 문자열 · 지시 [a, b] 목록 · 지시 판에만
    ignore_merges: false) 두 칸 목록으로 정규화하면 순서까지 같고, model.type·pre_tokenizer·normalizer 는 그대로 같아 통과."""
    bd, idd = _pair(size)
    jb = json.loads((bd / "tokenizer.json").read_text(encoding="utf-8"))
    ji = json.loads((idd / "tokenizer.json").read_text(encoding="utf-8"))
    assert (
        jb["model"]["merges"] != ji["model"]["merges"]
    )  # 정규화 없이 비교하면 실제 짝이 모두 멈춤(§31.1)
    assert isinstance(jb["model"]["merges"][0], str) and isinstance(ji["model"]["merges"][0], list)
    assert "ignore_merges" not in jb["model"] and ji["model"]["ignore_merges"] is False
    assert checks.tokenizer_rule_problems(bd, idd) == []
    assert checks.tokenizer_rule_problems(idd, bd) == []


def test_tokenizer_rules_negative_copies(tmp_path):
    """어긋난 사본(음성 대조 — 지시 판 tokenizer.json 을 고친 사본): 병합 두 줄 순서 바꿈 · 한 줄을 다른 조각으로 가름 ·
    pre_tokenizer · normalizer · model.type · ignore_merges = true → 각각 그 칸 한 줄로 거부. 지시 판 병합을 문자열 꼴로 다시 쓴 사본은 통과(정규화)."""
    bd, idd = _pair("8B")
    ji = json.loads((idd / "tokenizer.json").read_text(encoding="utf-8"))

    def copy(tag: str, fn) -> Path:
        j = json.loads(json.dumps(ji))
        fn(j)
        d = tmp_path / tag
        d.mkdir()
        (d / "tokenizer.json").write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
        return d

    def swap(j):
        m = j["model"]["merges"]
        m[10], m[11] = m[11], m[10]

    def resplit(j):  # 같은 글(왼+오)을 다른 자리에서 가름 — 어휘·id 는 그대로
        a, b = j["model"]["merges"][500]
        j["model"]["merges"][500] = [(a + b)[:-1], (a + b)[-1:]] if len(a + b) > 1 else [a, b + "x"]

    cases = {
        "swap": (swap, "model.merges"),
        "resplit": (resplit, "model.merges"),
        "pre": (lambda j: j.update(pre_tokenizer={"type": "Whitespace"}), "pre_tokenizer"),
        "norm": (lambda j: j.update(normalizer={"type": "NFKC"}), "normalizer"),
        "type": (lambda j: j["model"].update(type="WordPiece"), "model.type"),
        "ignore": (lambda j: j["model"].update(ignore_merges=True), "model.ignore_merges"),
    }
    for tag, (fn, key) in cases.items():
        probs = checks.tokenizer_rule_problems(bd, copy(tag, fn))
        assert len(probs) == 1 and f"토큰화 규칙 {key} 가 다름" in probs[0], (tag, probs)
    assert "첫 다른 줄 11:" in checks.tokenizer_rule_problems(bd, tmp_path / "swap")[0]
    dropped = copy("drop", lambda j: j["model"]["merges"].pop())
    assert checks.tokenizer_rule_problems(bd, dropped) == []
    # 빠진 마지막 병합의 완성 토큰을 응답으로 쓰면 두 기록의 실제 id 열이 갈린다.
    if not FX.TRAIN_PY.exists():
        pytest.skip(f"train-hf 인터프리터 없음 {FX.TRAIN_PY} — id 열 대조 부분은 학습 env 에서만")
    child = subprocess.run(
        [
            str(FX.TRAIN_PY),
            "-I",
            "-c",
            """
import sys
from tokenizers import Tokenizer
base, changed = (Tokenizer.from_file(path) for path in sys.argv[1:3])
response = base.decode([base.token_to_id(sys.argv[3])])
assert response and base.encode(response).ids != changed.encode(response).ids
""",
            str(bd / "tokenizer.json"),
            str(dropped / "tokenizer.json"),
            "".join(ji["model"]["merges"][-1]),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert child.returncode == 0, child.stderr
    strform = copy(
        "str", lambda j: j["model"].update(merges=[" ".join(x) for x in j["model"]["merges"]])
    )
    assert checks.tokenizer_rule_problems(bd, strform) == []
    assert checks.merges_pairs(["a b", ["a", "b"], "ab", ["a", "b", "c"]]) == [
        ["a", "b"],
        ["a", "b"],
        ["ab"],
        ["a", "b", "c"],
    ]
    assert checks.merges_pairs(None) is None


def test_vocab_inclusion_small():
    a = {"x": 0, "y": 1}
    assert checks.vocab_inclusion(a, dict(a), 4) == {"problems": [], "added": [], "added_ids": []}
    assert checks.vocab_inclusion(a, {**a, "z": 3}, 4)["added_ids"] == [3]
    assert checks.vocab_inclusion(a, {**a, "z": 4}, 4)["problems"]


def test_preflight_step_rules():
    assert checks.preflight_steps(10, None) == 10  # T 를 넘지 않음
    assert checks.preflight_steps(500, None) == 20
    assert checks.preflight_steps(5000, None) == 100  # ⌈T ÷ 50⌉
    assert checks.preflight_steps(5001, None) == 101
    assert checks.preflight_steps(5000, 7) == 7
    assert [PF.resume_step(n) for n in (2, 3, 4, 5, 6, 20)] == [1, 2, 2, 3, 3, 17]
    ids = [f"r{i}" for i in range(3000)]
    g = PF.gap_sample(ids, 0)
    assert len(g) == PF.GAP_SAMPLE_V1 and g == PF.gap_sample(list(reversed(ids)), 0)
    assert PF.gap_sample(ids, 1) != g


def _detail(**over):
    d = {
        "①": {
            "problem_records": 0,
            "too_long_share": 0.0,
            "too_long_max": 0.005,
            "by_source_balance": {
                "records_sum": 3,
                "records_used": 3,
                "response_sum": 9,
                "cache_loss_tokens": 9,
            },
        },
        "②": {"loss_first": 11.9, "ref_loss": 11.9, "rel_diff": 0.0, "tolerance": 2e-3},
        "③": {"nll": 2.0, "records": 40, "loss_tokens": 500},
        "④": {"pack": {"ok": True, "records": 3}, "mask": {"ok": True}},
        "⑤": {"problems": []},
        "⑥": {"problems": [], "render": {"ok": True}, "merge_roundtrip": {"rows": 32}},
        "⑦": {"memory": {"measured": False, "why": "cpu"}, "mfu": 0.001},
        "⑧": {"applicable": False},
        "⑨": {"status": "not_run", "why": "probe 없음"},
        "⑩": {"problems": [], "sequences": 2},
    }
    d.update(over)
    return d


def test_judge_mapping_and_boundaries():
    v, why = PF.judge(_detail())
    assert v == {
        "①": "pass",
        "②": "pass",
        "③": "report",
        "④": "pass",
        "⑤": "pass",
        "⑥": "pass",
        "⑦": "report",
        "⑧": "pass",
        "⑨": "report",
        "⑩": "pass",
    }
    assert "메모리 실측 없음" in why["⑦"]
    # ② 경계: 상대 2e-3 정확히 = 통과, 넘으면 실패
    assert PF.judge(_detail(**{"②": {"rel_diff": 2e-3, "tolerance": 2e-3}}))[0]["②"] == "pass"
    assert PF.judge(_detail(**{"②": {"rel_diff": 2.01e-3, "tolerance": 2e-3}}))[0]["②"] == "fail"
    assert (
        PF.judge(_detail(**{"②": {"rel_diff": None}}))[0]["②"] == "fail"
    )  # 잴 수 없음은 통과 아님
    # ① 길이 초과 몫 0.5% 정확히 = 통과
    base = _detail()["①"]
    assert PF.judge(_detail(**{"①": {**base, "too_long_share": 0.005}}))[0]["①"] == "pass"
    assert PF.judge(_detail(**{"①": {**base, "problem_records": 1}}))[0]["①"] == "fail"
    # 없음 ≠ 0: 나머지 측정은 그대로 두고 길이 초과 몫만 뺀다.
    no_share = {k: v for k, v in base.items() if k != "too_long_share"}
    assert PF.judge(_detail(**{"①": no_share}))[0]["①"] == "fail"
    assert (
        PF.judge(_detail(**{"④": {"pack": {"ok": False}, "mask": {"ok": True}}}))[0]["④"] == "fail"
    )
    assert (
        PF.judge(_detail(**{"④": {"pack": {"ok": None}, "mask": {"ok": None}}}))[0]["④"] == "report"
    )
    assert PF.judge(_detail(**{"⑤": {"problems": ["x"]}}))[0]["⑤"] == "fail"
    assert PF.judge(_detail(**{"⑥": {"problems": [], "render": {"ok": False}}}))[0]["⑥"] == "fail"
    # ⑦ 메모리 실측이 있으면 ±30% — 정확히 30% 통과, 넘으면 실패
    m = {"measured": True, "rel_diff": 0.30, "tolerance": 0.30}
    assert PF.judge(_detail(**{"⑦": {"memory": m, "mfu": 0.3}}))[0]["⑦"] == "pass"
    assert (
        PF.judge(_detail(**{"⑦": {"memory": {**m, "rel_diff": -0.31}, "mfu": 0.3}}))[0]["⑦"]
        == "fail"
    )
    # ⑧ — S3 에서 「S3 대기」 보고를 풂: LoRA 인데 잰 값이 없으면 실패(없음 ≠ 통과), 상대 2e-3 정확히 통과
    assert PF.judge(_detail(**{"⑧": {"applicable": True, "why": "S3 대기"}}))[0]["⑧"] == "fail"
    l8 = {"applicable": True, "rel_diff": 2e-3, "tolerance": 2e-3}
    assert PF.judge(_detail(**{"⑧": l8}))[0]["⑧"] == "pass"
    assert PF.judge(_detail(**{"⑧": {**l8, "rel_diff": 2.1e-3}}))[0]["⑧"] == "fail"
    ok9 = {
        "status": "run",
        "by_part": {"forgetting_watch": {"agree_share": 0.99}},
        "avg_diff_pp": 0.2,
        "domain_diff_pp": None,
        # 〔PT5-impl — cpt §15.38 · sft.md ⑨ 〔2026-11-28〕〕 (ⅱ) 학습 경로 기록 — 부분별 일치율 0.90 · 간격 큰 줄 뒤집힘 max(1, 2%)(cpt.md §15.43 (가) — 100 줄이면 허용 2)
        "train_path": {
            "by_part": {"forgetting_watch": {"lines": 100, "agree_share": 0.90, "flips_big_gap": 1}}
        },
    }
    assert PF.judge(_detail(**{"⑨": ok9}))[0]["⑨"] == "pass"
    bad9 = {**ok9, "by_part": {"forgetting_watch": {"agree_share": 0.98}}, "problems": ["일치율"]}
    assert PF.judge(_detail(**{"⑨": bad9}))[0]["⑨"] == "fail"
    # (ⅱ) — 간격 큰 줄 뒤집힘 셋(허용 2 — 〔2026-12-02 §15.43 (가)〕 옛 0.1% 때는 둘이 실패) · 일치율 0.89 · 기록 없음은 모두 실패. 둘은 경계라 통과
    tp = ok9["train_path"]["by_part"]["forgetting_watch"]
    edge9 = {**ok9, "train_path": {"by_part": {"forgetting_watch": {**tp, "flips_big_gap": 2}}}}
    assert PF.judge(_detail(**{"⑨": edge9}))[0]["⑨"] == "pass"
    for bad_tp in ({**tp, "flips_big_gap": 3}, {**tp, "agree_share": 0.89}):
        v, why = PF.judge(
            _detail(**{"⑨": {**ok9, "train_path": {"by_part": {"forgetting_watch": bad_tp}}}})
        )
        assert v["⑨"] == "fail" and "(ⅱ)" in why["⑨"], why
    assert PF.judge(_detail(**{"⑨": {**ok9, "train_path": None}}))[0]["⑨"] == "fail"


CPT_FORGET = (
    HERE.parents[1] / "cpt" / "src" / "pmodel_cpt" / "_vendor" / "pmodel_train" / "forget.py"
)


def _cpt_forget():
    spec = importlib.util.spec_from_file_location("_cpt_forget_for_test", CPT_FORGET)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclass 가 모듈을 찾음
    spec.loader.exec_module(mod)  # 모듈 위 import 는 표준 라이브러리뿐
    return mod


def test_forget_copy_matches_cpt():
    """공용 엔진 forget = cpt 가 쓰는 forget — 〔cpt C6〕 cpt 는 자기 forget.py 를 지우고 공용 엔진 사본(tr-5 — over 포함)을 씀: 두 도구 사본 본문 = 정본,
    같은 입력에 묶음 계획·⑤b 판정이 같음(두 도구의 같은 채점)."""
    cf = _cpt_forget()
    lines = FX.probe_lines()
    a = FG.build_batches(lines, rows_per_batch=8, chunk_lines=16)
    b = cf.build_batches(lines, rows_per_batch=8, chunk_lines=16)
    assert a == b
    import random  # noqa: PLC0415 — 이 시험만 씀

    rng = random.Random(3)
    tool = [[rng.uniform(-9, -1) for _ in ln["option_ids"]] for ln in lines]
    ref = [list(v) for v in tool]
    ref[0] = list(reversed(ref[0]))
    meta, benches = (
        FG.line_meta(lines),
        {n: {"part": p, "in_alarm_avg": av, "items": 0} for n, p, av, *_ in FX.PROBE_BENCHES},
    )
    assert FG.check_5b(meta, tool, ref, benches) == cf.check_5b(meta, tool, ref, benches)
    body = lambda q: q.read_text(encoding="utf-8").split("\n", 2)[2]  # noqa: E731 — 머리 두 줄(사본 표지) 뺌
    sft_copy = HERE.parent / "src" / "pmodel_sft" / "_vendor" / "pmodel_train" / "forget.py"
    canon = HERE.parents[2] / "packages" / "pmodel-train" / "src" / "pmodel_train" / "forget.py"
    assert body(CPT_FORGET) == body(sft_copy) == canon.read_text(encoding="utf-8")
    assert not (
        HERE.parents[1] / "cpt" / "src" / "pmodel_cpt" / "forget.py"
    ).exists()  # 두 벌을 지움(cpt.md §15.27 ⑤ ①)
    assert (
        cf.over((0.50 - 0.48) * 100, 2.0) is False
    )  # 경계 정확히 = 넘지 않음(cpt 도 같은 경계 읽기 — C6 ③)


# ───────────────────────────── C. CPU 종단 ─────────────────────────────


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    if not FX.have_assets():
        pytest.skip("train-hf 또는 Qwen3 캐시 없음")
    base = tmp_path_factory.mktemp("sft_s2")
    FX.make_tiny_model(base / "m0", seed=0, gen_config=None)
    return {"base": base}


def _base_inputs(world, out: Path, n: int = 40):
    out.mkdir(parents=True, exist_ok=True)
    recs = FX.make_records(out, FX.default_records(n))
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


def _pf_bundle(out, recs, init, cs, **over):
    b = FX.bundle(out, recs, init, cs, names={"report": "fx-pf"}, gpu_peak_tflops=312.0, **over)
    return b


def _report(out: Path) -> Path:
    return next((out / "sft" / "fx-pf").glob("[0-9a-f]*"))


@pytest.fixture(scope="module")
def pf_base(world):
    out = world["base"] / "pf" / "out"
    recs, init, cs = _base_inputs(world, out)
    run = world["base"] / "pf" / "run"
    r = FX.run_cli(out, run, _pf_bundle(out, recs, init, cs), cmd="preflight")
    assert r.returncode == 0, r.stderr[-4000:]
    return {"out": out, "rep": _report(out), "inputs": (recs, init, cs), "run": run}


@pytest.mark.slow
@needs_assets
def test_preflight_base_start_report(pf_base):
    rep_dir = pf_base["rep"]
    rep = json.loads((rep_dir / "report.json").read_text(encoding="utf-8"))
    pl = json.loads((rep_dir / "plan.json").read_text(encoding="utf-8"))
    ms = json.loads((rep_dir / "measures.json").read_text(encoding="utf-8"))
    assert rep["checks"] == {
        "①": "pass",
        "②": "pass",
        "③": "report",
        "④": "pass",
        "⑤": "pass",
        "⑥": "pass",
        "⑦": "report",
        "⑧": "pass",
        "⑨": "report",
        "⑩": "pass",
    }, ms["sft.preflight"]["why"]
    recs, init, cs = pf_base["inputs"]
    rid = lambda d: json.loads((d / "manifest.json").read_text())["content_id"]  # noqa: E731
    assert rep["inputs"] == {"records": rid(recs), "init": rid(init), "chat_source": rid(cs)}
    assert sorted(rep["equipment"]) == sorted(checks.PREFLIGHT_EQUIPMENT)
    # 모양 칸 = config.json 의 뜻 있는 모양 정규화 sha256(감사 QW1 — sft.md §36, 바이트 아님)
    assert rep["equipment"]["model_config_sha256"] == checks.model_config_sha256(init) is not None
    d = ms["sft.preflight"]["detail"]
    assert d["②"]["rel_diff"] <= 2e-3 and d["⑤"]["mode"] == "bytes" and d["⑤"]["resume_step"] == 17
    assert d["③"]["records"] == 40 and d["③"]["nll"] > 0
    assert d["⑥"]["render"]["ok"] is True and d["⑥"]["problems"] == []
    assert (
        pl == ms["sft.plan"]
        and pl["steps_total"] == 20
        and pl["preflight"] == {"steps": 20, "resume_from_step": 17}
    )
    assert pl["tokens"]["total"] > 0 and 0 < pl["tokens"]["response_share"] < 1
    lg = json.loads(
        (rep_dir / "logs" / "plan_device_time.json").read_text(encoding="utf-8")
    )  # §34 ②: 재개 간격에 기대는 칸은 logs
    assert (
        "device_time" not in pl
        and "resume_saves" not in pl
        and "disk" not in ms["sft.preflight"]["detail"]["⑦"]
    )
    assert lg["device_time"]["seconds"] is not None and pl["alarm_points"] is None
    assert (
        ms["sft.throughput"]["mfu"] is not None
        and ms["sft.loss"]["start_response_nll"] == d["③"]["nll"]
    )
    # 단독 재검사(dev 명령 postcheck)
    e = {
        **os.environ,
        "PYTHONPATH": str(HERE.parent / "src"),
        "HF_HUB_OFFLINE": "1",
        "CUDA_VISIBLE_DEVICES": "",
    }
    r = subprocess.run(
        [str(FX.TRAIN_PY), "-m", "pmodel_sft", "postcheck", str(rep_dir)],
        capture_output=True,
        text=True,
        env=e,
        timeout=600,
        check=False,
    )
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert (
        not any((pf_base["out"] / "_partial").glob("*/state"))
        if (pf_base["out"] / "_partial").exists()
        else True
    )


@pytest.mark.slow
@needs_assets
def test_train_accepts_matching_preflight_rejects_other(world, pf_base):
    out = pf_base["out"]
    recs, init, cs = pf_base["inputs"]
    ref = FX.ref(out, pf_base["rep"])
    ok = FX.run_cli(
        out,
        world["base"] / "pf" / "train-ok",
        FX.bundle(out, recs, init, cs, preflight=ref),
        extra=["--precheck-only"],
    )
    assert ok.returncode == 0, ok.stderr[-2000:]
    # 일정 칸(lr·epochs)은 대조 밖 — 통과
    ok2 = FX.run_cli(
        out,
        world["base"] / "pf" / "train-ok2",
        FX.bundle(out, recs, init, cs, preflight=ref, lr=1e-3, epochs=3),
        extra=["--precheck-only"],
    )
    assert ok2.returncode == 0, ok2.stderr[-2000:]
    run = world["base"] / "pf" / "train-bad"
    bad = FX.run_cli(
        out,
        run,
        FX.bundle(out, recs, init, cs, preflight=ref, seq_len=512),
        extra=["--precheck-only"],
    )
    doc = json.loads((run / "precheck.json").read_text(encoding="utf-8"))
    assert bad.returncode == 2 and doc["error_type"] == "preflight_mismatch", doc
    assert "seq_len(256 ≠ 이 run 512)" in doc["failures"][0]["message"]
    # train 은 gpu_peak_tflops·probe 를 받지 않음
    run = world["base"] / "pf" / "train-fit"
    FX.run_cli(
        out, run, FX.bundle(out, recs, init, cs, gpu_peak_tflops=1.0), extra=["--precheck-only"]
    )
    doc = json.loads((run / "precheck.json").read_text(encoding="utf-8"))
    assert [f["item"] for f in doc["failures"]] == ["params.command_fit"]


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize(
    ("knob", "check"),
    [
        ("loss_scale:1.01", "preflight.②"),
        ("no_record_mask", "preflight.④"),
        ("skip_optim_resume", "preflight.⑤"),
        ("drop_eos", "preflight.⑥"),
    ],
)
def test_preflight_negative_controls(world, knob, check):
    """음성 대조 — 일부러 망가뜨린 경로를 점검 번호가 잡고 산출을 내지 않음(preflight_check_failed · human · 2)."""
    tag = knob.split(":")[0]
    out = world["base"] / f"pfneg-{tag}" / "out"
    recs, init, cs = _base_inputs(world, out, n=24)
    run = world["base"] / f"pfneg-{tag}" / "run"
    r = FX.run_cli(
        out,
        run,
        _pf_bundle(out, recs, init, cs, epochs=1),
        cmd="preflight",
        env={"PMODEL_SFT_BREAK": knob},
    )
    st = FX.status(run)
    assert r.returncode == 2 and st["error_type"] == "preflight_check_failed", st
    assert check in [f["item"] for f in st["failures"]], st["failures"]
    assert not (out / "sft" / "fx-pf").exists() or not list(
        (out / "sft" / "fx-pf").glob("[0-9a-f]*")
    )


@pytest.fixture(scope="module")
def inst_probe(world):
    """지시 출발(C 꼴) — init = 지시 판 선언 체크포인트, 망각 문항 = 그 init 으로 독립 구현이 잰 기준 로그 확률."""
    out = world["base"] / "pfc" / "out"
    out.mkdir(parents=True)
    recs = FX.make_records(out, FX.default_records(24))
    init = FX.make_ckpt(
        out,
        name="inst-init",
        model_src=world["base"] / "m0",
        tok_src=FX.INSTRUCT_SNAP,
        declaration=FX.INSTRUCT_DECL,
        gen_config_src=FX.INSTRUCT_SNAP / "generation_config.json",
        params_n=2_500_000,
    )
    lines = FX.probe_lines()
    refs = FX.model_refs(world["base"] / "m0", lines, world["base"] / "pfc" / "refs")
    return {"out": out, "recs": recs, "init": init, "lines": lines, "refs": refs}


@pytest.mark.slow
@needs_assets
def test_preflight_instruct_probe_9_passes_and_rotate_fails(world, inst_probe):
    out, recs, init = inst_probe["out"], inst_probe["recs"], inst_probe["init"]
    pr = FX.make_probe(out, init, inst_probe["refs"], inst_probe["lines"])
    b = _pf_bundle(out, recs, init, None, epochs=1, probe=FX.ref(out, pr))
    run = world["base"] / "pfc" / "run"
    r = FX.run_cli(out, run, b, cmd="preflight")
    assert r.returncode == 0, r.stderr[-4000:]
    ms = json.loads((_report(out) / "measures.json").read_text(encoding="utf-8"))
    d9 = ms["sft.preflight"]["detail"]["⑨"]
    assert ms["sft.preflight"]["checks"]["⑨"] == "pass" and d9["status"] == "run", d9
    assert d9["agree_share"] >= 0.99 and abs(d9["avg_diff_pp"]) <= 0.2
    # 음성 대조 — 도구가 잰 보기 로그 확률을 한 칸 돌리면 ⑨ 가 잡음
    run2 = world["base"] / "pfc" / "run-rot"
    r2 = FX.run_cli(out, run2, b, cmd="preflight", env={"PMODEL_SFT_BREAK": "probe_rotate"})
    st = FX.status(run2)
    assert r2.returncode == 2 and [f["item"] for f in st["failures"]] == ["preflight.⑨"], st


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize(
    ("tag", "kw", "needle"),
    [
        ("other-init", {"init_cid": "merkle:sha256:" + "c" * 64}, "probe.json.init"),
        ("other-line", {"line": "sha256:" + "d" * 64}, "토크나이저 계보"),
        ("render1", {"render": "render-1"}, "render-3"),
    ],
)
def test_preflight_probe_same_rejections(world, inst_probe, tag, kw, needle):
    out, recs, init = inst_probe["out"], inst_probe["recs"], inst_probe["init"]
    pr = FX.make_probe(
        out, init, inst_probe["refs"], inst_probe["lines"], name=f"probe-{tag}", **kw
    )
    run = world["base"] / "pfc" / f"pc-{tag}"
    r = FX.run_cli(
        out,
        run,
        _pf_bundle(out, recs, init, None, epochs=1, probe=FX.ref(out, pr)),
        cmd="preflight",
        extra=["--precheck-only"],
    )
    doc = json.loads((run / "precheck.json").read_text(encoding="utf-8"))
    assert r.returncode == 2 and doc["failures"][0]["item"] == "edges.probe_same", doc
    assert needle in doc["failures"][0]["message"], doc["failures"][0]["message"]


@pytest.mark.slow
@needs_assets
def test_preflight_two_rank_sharded(world, inst_probe):
    """분할 2 순위(CPU gloo · FSDP2) — 모델 자신의 손실·분포 격차·망각 채점을 순위마다 나눠 모아도 같은 판정, ⑤ 는 손실 허용오차 꼴."""
    out, recs, init = inst_probe["out"], inst_probe["recs"], inst_probe["init"]
    pr = FX.make_probe(out, init, inst_probe["refs"], inst_probe["lines"], name="probe-2r")
    b = _pf_bundle(out, recs, init, None, epochs=1, num_gpus=2, probe=FX.ref(out, pr))
    b["outputs"] = {"report": "fx-pf-2r"}
    run = world["base"] / "pfc" / "run-2r"
    r = FX.run_cli(out, run, b, cmd="preflight", env={"PMODEL_SFT_TEST_GPUS": "2"})
    assert r.returncode == 0, r.stderr[-4000:]
    rep = next((out / "sft" / "fx-pf-2r").glob("[0-9a-f]*"))
    ms = json.loads((rep / "measures.json").read_text(encoding="utf-8"))
    d = ms["sft.preflight"]["detail"]
    assert d["⑤"]["mode"] == "tolerance" and d["⑤"]["problems"] == []
    assert d["②"]["rel_diff"] <= 2e-3 and ms["sft.preflight"]["checks"]["⑨"] == "pass", d["⑨"]
