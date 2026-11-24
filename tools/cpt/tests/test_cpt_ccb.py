# SPDX-License-Identifier: Apache-2.0
"""cpt 판 4 구현 회차 C-cb(docs/tools/cpt.md §15.33 · docs/tools/mix.md §38.3) — 닫힌 책 문답의 학습 순서 `sha256-doc-phase-after-1`.

A 빠른 묶음(workspace — torch 없음): 규칙 고르기(표지 없으면 옛 순서 그대로) · 순서 조건(먼저 나온 문답 0, 시드 둘) · 원문 순서 = 옛 순서 ·
  분수로 다시 센 독립 순서와 같음 · 흘려 쓴 열 = 메모리 열 · 구간 조건 거부(precheck) · 옮김을 끈 순서 → 학습 전 검사 멈춤 · 거리 measure 손 계산.
B CPU 묶음(train-hf 하위 프로세스, GPU 없음): 닫힌 책 binidx 로 train·preflight 전 경로 + 단독 재검사 · 옮김 끈 손잡이면 학습 전 멈춤(산출 없음) ·
  구간 조건을 어긴 자료는 precheck input_invalid.
제품 코드의 최소 자기 시험이다(계약·골든·음성 대조의 정본은 test-engineer 몫 — C-cb1~5).
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from fractions import Fraction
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
import test_cpt_c4 as C4  # noqa: E402
from pmodel_cpt import binidx as BX  # noqa: E402
from pmodel_cpt import checks  # noqa: E402
from pmodel_cpt.runtime import Fail  # noqa: E402

CB = {"closed_book": {"rule": "cb-1", "order_rule": "sha256-doc-phase-after-1"}}


# ───────────────────────────── 재료 ─────────────────────────────


def cb_rows(bad: bool = False):
    """make_blend_binidx 의 docs 줄을 닫힌 책 꼴로(mix.md §38.4 — 문답 문서 closed_book: true · doc_id = 원 문서 id).
    main: i % 4 == 1 의 doc_id 를 i + 1 과 같게(원문 두 등장 — 반복 원천), i % 4 == 3 = 문답(원 문서 = i − 1).
    anneal: i % 8 == 3 = 문답(원 문서 = main 의 같은 번호 − 1 — 앞 구간), i % 8 == 7 = 문답(원 문서 = anneal i − 1).
    bad 면 main 문답 하나의 원 문서를 anneal 에만 있는 문서로(구간 조건 위반 — 음성 대조)."""

    def fn(rows: list[dict[str, Any]]) -> None:
        for r in rows:
            i, ph = r["index"], r["phase"]
            if r["kind"] != "domain":
                continue
            if ph == "main" and i % 4 == 1:
                r["doc_id"] = f"main-doc-{i + 1:04d}"
            if ph == "main" and i % 4 == 3:
                r.update(closed_book=True, doc_id=f"main-doc-{i - 1:04d}", text_tokens=0, qa_tokens=r["tokens"])
            if ph == "anneal" and i % 8 == 3:
                r.update(closed_book=True, doc_id=f"main-doc-{i - 1:04d}", text_tokens=0, qa_tokens=r["tokens"])
            if ph == "anneal" and i % 8 == 7:
                r.update(closed_book=True, doc_id=f"anneal-doc-{i - 1:04d}", text_tokens=0, qa_tokens=r["tokens"])
        if bad:
            q = next(r for r in rows if r["phase"] == "main" and r.get("closed_book"))
            q["doc_id"] = "anneal-doc-0006"

    return fn


def cb_binidx(out: Path, *, eos: int = C1.EOS, line: str = C1.LINE, name: str = "cbblend", bad: bool = False) -> Path:
    return C4.make_blend_binidx(
        out,
        eos=eos,
        line=line,
        main=C1._docs(11, 120, eos=eos, mean_len=12),
        anneal=C1._docs(12, 30, eos=eos, mean_len=12),
        name=name,
        blend_extra=CB,
        row_fn=cb_rows(bad),
    )


def _rows(b: Path) -> list[dict[str, Any]]:
    return BX.docs_rows(b)


def oracle_order(rows: list[dict[str, Any]], seed: int) -> dict[str, list[str]]:
    """mix.md §38.3 ②~④ 를 분수로 그대로 — 제품 코드와 따로(열쇠 = (값, 바탕 sha256))."""
    by_ph: dict[str, list[dict[str, Any]]] = {"main": [], "anneal": []}
    for r in rows:
        by_ph[r["phase"]].append(r)

    def base(ph: str, r: dict[str, Any]) -> str:
        return hashlib.sha256(f"order:{seed}:{ph}:{r['dataset']}:{r['index']}".encode()).hexdigest()

    ranked = {ph: sorted(v, key=lambda r, ph=ph: base(ph, r)) for ph, v in by_ph.items()}
    first: dict[str, tuple[int, int]] = {}
    for pn, ph in enumerate(("main", "anneal")):
        for k, r in enumerate(ranked[ph]):
            if not r.get("closed_book") and r["doc_id"] not in first:
                first[r["doc_id"]] = (pn, k)
    out = {}
    for pn, ph in enumerate(("main", "anneal")):
        n = len(ranked[ph])
        keyed = []
        for k, r in enumerate(ranked[ph]):
            val = Fraction(k)
            if r.get("closed_book"):
                f = first[r["doc_id"]]
                if f[0] == pn and k < f[1]:
                    u = Fraction(int(hashlib.sha256(f"after:{seed}:{ph}:{r['dataset']}:{r['index']}".encode()).hexdigest(), 16), 2**256)
                    val = f[1] + Fraction(1, 2) + (n - 1 - f[1]) * u
            keyed.append((val, base(ph, r), f"{ph}:{r['dataset']}:{r['index']}"))
        out[ph] = [x[2] for x in sorted(keyed)]
    return out


# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────


def test_rule_selection_and_legacy_order(tmp_path):
    out = tmp_path / "o"
    b0 = C4.make_blend_binidx(out, main=C1._docs(11, 120, mean_len=12), anneal=C1._docs(12, 30, mean_len=12), name="plain")
    blend0 = json.loads((b0 / "blend.json").read_text())
    assert BX.closed_book_rule(blend0) is None and BX.order_rule_of(blend0) == BX.ORDER_RULE_PHASED
    rows0 = _rows(b0)
    pk = BX.phase_keys(blend0, rows0, 7)
    for ph in BX.PHASE_ORDER:  # 표지 없으면 옛 열쇠 순서 그대로(§15.33 [compat])
        assert pk[ph] == BX.phase_order_keys(ph, [r for r in rows0 if r["phase"] == ph], 7)
    assert BX.assemble_phased_file(b0, 7, 16, 2, path=None)["closed_book"] is None
    for bad in ({"rule": "cb-2"}, {"rule": "cb-1", "order_rule": "x"}, "cb-1"):
        with pytest.raises(ValueError):
            BX.closed_book_rule({**blend0, "closed_book": bad})
    with pytest.raises(ValueError):  # 구간 없는 binidx 에 표지
        BX.closed_book_rule({"datasets": [], "closed_book": CB["closed_book"]})
    b = cb_binidx(out)
    assert BX.order_rule_of(json.loads((b / "blend.json").read_text())) == BX.ORDER_RULE_AFTER


@pytest.mark.parametrize("seed", [0, 1234])
def test_after_order_condition_and_oracle(tmp_path, seed):
    out = tmp_path / "o"
    b = cb_binidx(out)
    rows = _rows(b)
    blend = json.loads((b / "blend.json").read_text())
    got = BX.phase_keys(blend, rows, seed)
    assert got == oracle_order(rows, seed)  # 분수 독립 계산과 같음
    by_key = {f"{r['phase']}:{r['dataset']}:{r['index']}": r for r in rows}
    seen: set[str] = set()
    before = 0
    for ph in BX.PHASE_ORDER:
        for k in got[ph]:
            r = by_key[k]
            if r.get("closed_book"):
                before += r["doc_id"] not in seen
            else:
                seen.add(r["doc_id"])
    assert before == 0  # C-cb1: 먼저 나온 문답 0
    for ph in BX.PHASE_ORDER:  # C-cb2: 원문 문서의 순서 = 옛 규칙 순서
        old = BX.phase_order_keys(ph, [r for r in rows if r["phase"] == ph], seed)
        assert [k for k in got[ph] if not by_key[k].get("closed_book")] == [
            k for k in old if not by_key[k].get("closed_book")
        ]
    asm = BX.assemble_phased_file(b, seed, 16, 2, path=None)
    info = asm["closed_book"]
    assert info["moved"]["main"] > 0 and sum(p["moved"] for p in asm["phases"]) == sum(info["moved"].values())
    assert BX.closed_book_before_source(info["entries"]) == (0, None)
    # 흘려 쓴 열(파일) = 메모리 열 · order_sha256 같음
    mem = BX.assemble_phased(b, seed, 16, 2)
    p = tmp_path / f"s{seed}.i32"
    fa = BX.assemble_phased_file(b, seed, 16, 2, path=p)
    assert p.read_bytes() == mem["stream"].tobytes() and fa["order_sha256"] == mem["order_sha256"]
    assert fa["order_sha256"] == hashlib.sha256("\n".join(got["main"] + got["anneal"]).encode()).hexdigest()


def test_gate_knob_negative(tmp_path, monkeypatch):
    out = tmp_path / "o"
    b = cb_binidx(out)
    ok = BX.assemble_phased_file(b, 0, 16, 2, path=None)
    m = checks.closed_book_gate(ok, 10**6, 2, 16)
    assert m["before_source"] == 0 and m["rule"] == BX.ORDER_RULE_AFTER and m["qa_docs"] > 0
    monkeypatch.setenv("PMODEL_CPT_BREAK", "cb_no_move")  # C-cb4: 옮김 열쇠를 끈 순서 → 학습 전 검사 멈춤
    bad = BX.assemble_phased_file(b, 0, 16, 2, path=None)
    assert sum(bad["closed_book"]["moved"].values()) == 0
    with pytest.raises(Fail) as ei:
        checks.closed_book_gate(bad, 10**6, 2, 16)
    assert ei.value.error_type == "postcheck_failed" and "data.closed_book_after_source" in ei.value.message


def test_structure_precheck_negative(tmp_path):
    out = tmp_path / "o"
    init = FX.make_fake_checkpoint(out, line=C1.LINE)
    good = cb_binidx(out)
    assert BX.closed_book_structure_problems(good) == []
    bad = cb_binidx(out, name="cbbad", bad=True)
    probs = BX.closed_book_structure_problems(bad)
    assert len(probs) == 1 and "문답 문서 1 개" in probs[0], probs
    for b, want in ((good, False), (bad, True)):  # C-cb4: 원문을 다음 구간으로 옮긴 binidx → input_invalid
        plan = checks.precheck(C1.wsd_bundle(out, b, init)["params"], out)
        assert (("inputs.closed_book_source", "input_invalid") in C3._fails(plan)) == want, plan.failures


def test_measure_hand_example():
    """원 열 좌표 거리 손 계산 — 문서 길이 10 씩: main [S(a), Q(a), Q(b)?] 꼴."""
    e = {
        # (digest, ds, idx, 원 문서, 문답, 그룹, 옮겼나)
        "main": [(b"", 0, 0, 0, False, 0, False), (b"", 0, 1, 1, False, 0, False), (b"", 0, 2, 0, True, 0, True)],
        "anneal": [(b"", 1, 0, 1, True, 1, False), (b"", 1, 1, 0, True, 1, False)],
    }
    info = {"entries": e, "groups": ["law", "precedent"], "docs": ["a", "b"], "moved": {"main": 1, "anneal": 0}}
    lens = {"main": [10, 20, 5], "anneal": [7, 3]}
    m = BX.closed_book_measure(info, lens, {"main": 35, "anneal": 10})
    # 문답 셋: main 자리 2(토큰 30) − a 첫 원문(0) = 2 문서·30 토큰 · anneal 자리 3(35) − b(1, 10) = 2·25 · 자리 4(42) − a = 4·42
    assert m["qa_docs"] == 3 and m["moved"] == 1 and m["before_source"] == 0
    assert m["distance_docs"] == {"min": 2, "p10": 2, "p50": 2, "p90": 4, "max": 4}
    assert m["distance_tokens"] == {"min": 25, "p10": 25, "p50": 30, "p90": 42, "max": 42}
    assert m["by_group"] == {"law": {"qa_docs": 1, "distance_tokens_p50": 30}, "precedent": {"qa_docs": 2, "distance_tokens_p50": 25}}
    # 앞부분만 쓰는 명령(train·preflight) — 안 쓴 구간의 문답은 셈 밖
    m2 = BX.closed_book_measure(info, lens, {"main": 35, "anneal": 0})
    assert m2["qa_docs"] == 1 and m2["by_group"] == {"law": {"qa_docs": 1, "distance_tokens_p50": 30}}
    # 문답 없으면 분위 칸은 None(0 이 아님)
    m3 = BX.closed_book_measure(info, lens, {"main": 20, "anneal": 0})
    assert m3["qa_docs"] == 0 and m3["distance_tokens"]["p50"] is None


# ───────────────────────────── B. CPU 묶음(train-hf) ─────────────────────────────

needs_hf = C3.needs_hf


@pytest.fixture(scope="module")
def cb_world(tmp_path_factory):
    if not C3.HAS_HF:
        pytest.skip("train-hf 인터프리터 없음")
    w = tmp_path_factory.mktemp("ccb_cpu")
    out = w / "output"
    out.mkdir()
    init = C1.real_init(w, out)
    line, sep = C1._init_line_sep(init)
    b = cb_binidx(out, eos=sep, line=line)
    bad = cb_binidx(out, eos=sep, line=line, name="cbbad", bad=True)
    return w, out, init, b, bad


def _status(run_dir: Path) -> dict[str, Any]:
    return json.loads((run_dir / "status.json").read_text())


@needs_hf
@pytest.mark.slow
def test_cpu_closed_book_train_preflight_and_negatives(cb_world):
    w, out, init, b, bad = cb_world
    root = w / "out"
    shutil.copytree(out, root, symlinks=True)
    b, bad, init = C3._in(root, b), C3._in(root, bad), C3._in(root, init)
    # ① train(학습률 탐침 꼴 — 앞부분 열) 전 경로
    bd = C1.wsd_bundle(root, b, init, floor="hundredth", names={"final": "ccb-t", "trace": "ccb-t-trace"})
    rd = w / "runs-train"
    C3._ok(C3.run_cmd("train", bd, root, rd, path="single"))
    st = _status(rd)
    tr = root / st["trace"]
    do = json.loads((tr / "data_order.json").read_text())
    assert do["order_rule"] == BX.ORDER_RULE_AFTER and all("moved" in x for x in do["phases"])
    m = json.loads((tr / "measures.json").read_text())["cpt.closed_book_order"]
    assert m["before_source"] == 0 and m["qa_docs"] > 0 and m["distance_tokens"]["min"] > 0, m
    assert checks.postcheck(tr) == []
    # 음성 대조 — data_order 의 moved 를 틀리게 적은 사본은 사후 재셈이 잡음
    neg = w / "neg-trace"
    shutil.copytree(tr, neg)
    do2 = {**do, "phases": [{**x, "moved": x["moved"] + 1} for x in do["phases"]]}
    (neg / "data_order.json").write_text(json.dumps(do2))
    assert any("phases[].moved" in p for p in checks.closed_book_recount_problems(neg, b, 0, 16, 2, []))
    # ② 옮김을 끈 손잡이 → 학습 전 멈춤(postcheck_failed, 산출 없음)
    rn = w / "runs-nomove"
    bd2 = C1.wsd_bundle(root, b, init, floor="hundredth", names={"final": "ccb-n", "trace": "ccb-n-trace"})
    r = C3.run_cmd("train", bd2, root, rn, path="single", env={"PMODEL_CPT_BREAK": "cb_no_move"})
    assert r.returncode == 1, r.stderr[-3000:]
    stn = _status(rn)
    assert stn["error_type"] == "postcheck_failed" and "data.closed_book_after_source" in json.dumps(stn, ensure_ascii=False)
    assert not (root / "cpt" / "ccb-n-trace").exists()
    # ③ 구간 조건을 어긴 자료 → precheck input_invalid(끝 코드 2)
    bd3 = C1.wsd_bundle(root, bad, init, floor="hundredth", names={"final": "ccb-b", "trace": "ccb-b-trace"})
    r3 = C3.run_cmd("train", bd3, root, w / "runs-bad", path="single", precheck_only=True)
    assert r3.returncode == 2 and "inputs.closed_book_source" in r3.stderr and "input_invalid" in r3.stderr, r3.stderr[-3000:]
    # ④ preflight — 점검 ③ 의 창 문답 몫 보고 · measure · 단독 재검사
    rp = w / "runs-pf"
    C3._ok(C3.run_cmd("preflight", C4.preflight_bundle(root, b, init, tag="ccbpf"), root, rp, path="single"))
    art = root / _status(rp)["report"]
    mm = json.loads((art / "measures.json").read_text())
    assert "qa_share" in mm["cpt.preflight"]["early_window"] and mm["cpt.closed_book_order"]["before_source"] == 0
    assert checks.postcheck(art) == []
