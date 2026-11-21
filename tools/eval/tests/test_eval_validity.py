# SPDX-License-Identifier: Apache-2.0
"""명령 validity — 하네스 타당성 관문(docs/tools/eval.md §27.3 · §27.4 — 구현 회차 V2) — 구현자 최소 시험(합성·가짜 생성 엔진).

음성 대조: 위치 쏠림 큰 가짜 모델(b) · 우연 미만(a) · 렌더 차 큰 경우(c) · 줄 빠짐·옛 판 생성 결과(d) · 다른 모델의 결과(same_model) ·
렌더가 모델과 안 맞음(render_fit) · 산출 조작(종료 검사가 잡음). 학습한 행은 빼지 않고 flag_trained.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_support as GS  # noqa: E402

sys.path.insert(0, str(HERE.parent / "src"))
from pmodel_eval import checks  # noqa: E402

TRAINED = {"mode": "continued", "from_content_id": "merkle:sha256:" + "0" * 64}


def _gen(tmp_path, out, suite, model, tag, knob=""):
    r, art = GS.run_eval(tmp_path, out, GS.gen_params(out, suite, model), tag,
                         env={"PMODEL_EVAL_FAKE_GEN": knob} if knob else None)  # fmt: skip
    assert r.returncode == 0, r.stderr
    return art


def _doc(art: Path) -> dict:
    return json.loads((art / "validity.json").read_text(encoding="utf-8"))


@pytest.fixture
def world(tmp_path):
    out = tmp_path / "out"
    items = GS.gen_items(16)
    suite = GS.FX.make_suite(out, items=items, name="suite")
    return tmp_path, out, items, suite


def test_pass_and_c_not_measured(world):
    tmp, out, _items, suite = world
    model = GS.make_model(out)
    g = _gen(tmp, out, suite, model, "g")
    r, art = GS.run_validity(tmp, out, GS.validity_params(out, model, generation=[g]), "v")
    assert r.returncode == 0, r.stderr
    d = _doc(art)
    assert d["verdict"] == "pass" and d["failed"] == [] and d["baseline"] is True
    assert d["checks"]["c"] is None and any("(c) 재지 않음" in x for x in d["reasons"])
    assert d["checks"]["d"]["bench_x"]["generate_parse"]["pass"] is True
    assert d["public_reference"]["status"] == "비교 자료 없음"
    m = json.loads((art / "measures.json").read_text())
    assert m["eval.validity"] == {"verdict": "pass", "failed": [], "baseline": True}
    assert checks.postcheck(art) == []


def test_position_bias_excludes_baseline_row(world):
    """음성 대조: 늘 A 를 고르는 가짜 모델 — (b) 실패 → 기준점 행 exclude_row."""
    tmp, out, _items, suite = world
    model = GS.make_model(out)
    g = _gen(tmp, out, suite, model, "pa", "mode=pos_a")
    r, art = GS.run_validity(tmp, out, GS.validity_params(out, model, generation=[g]), "v")
    d = _doc(art)
    b = d["checks"]["b"]["bench_x"]["generate_parse"]
    assert b["chosen_max"] == 1.0 and b["gold_max"] == 0.25 and b["pass"] is False
    assert d["verdict"] == "exclude_row" and "b:bench_x:generate_parse" in d["failed"]


def test_below_chance_and_trained_row_flagged(world):
    """음성 대조: 우연 미만(늘 틀림) — (a) 실패. 학습한 행(init.mode continued)은 빼지 않고 flag_trained."""
    tmp, out, _items, suite = world
    base = GS.make_model(out, name="base-instruct")
    trained = GS.make_model(out, name="trained", init=TRAINED)
    for name, model, want in (("b", base, "exclude_row"), ("t", trained, "flag_trained")):
        g = _gen(tmp, out, suite, model, f"w{name}", "mode=wrong")
        r, art = GS.run_validity(
            tmp, out, GS.validity_params(out, model, generation=[g]), f"v{name}"
        )
        d = _doc(art)
        assert d["checks"]["a"]["bench_x"]["generate_parse"]["pass"] is False
        assert d["verdict"] == want, d


def test_render_gap_excludes_likelihood_only(world):
    """음성 대조: 채팅 틀 우도(render-3) 0.75 대 생성 1.0 — (c) 만 실패 → exclude_likelihood."""
    tmp, out, items, suite = world
    model = GS.make_model(out)
    g = _gen(tmp, out, suite, model, "g")
    picks = [GS.LETTERS[it["answer"]["choice_index"]] if i % 5 else GS.LETTERS[(it["answer"]["choice_index"] + 1) % 4]
             for i, it in enumerate(items)]  # fmt: skip
    lk = GS.make_results(
        out, suite=suite, model=model, items=items, picks=picks, render="render-3", name="lk3"
    )
    r, art = GS.run_validity(
        tmp, out, GS.validity_params(out, model, generation=[g], likelihood=[lk]), "v"
    )
    assert r.returncode == 0, r.stderr
    d = _doc(art)
    assert d["checks"]["c"]["gap"] == 0.25 and d["checks"]["c"]["pass"] is False
    assert d["failed"] == ["c"] and d["verdict"] == "exclude_likelihood"


def test_denominator_check_d(world):
    """음성 대조: 추출 성공분만 센 꼴(줄 빠짐)·옛 판 생성 결과 — (d) 실패."""
    tmp, out, items, suite = world
    model = GS.make_model(out)
    picks = [GS.LETTERS[it["answer"]["choice_index"]] for it in items]
    short = GS.make_results(
        out,
        suite=suite,
        model=model,
        items=items,
        picks=picks,
        render="render-7",
        name="short",
        drop_rows=4,
    )
    old = GS.make_results(
        out,
        suite=suite,
        model=model,
        items=items,
        picks=picks,
        render="render-7",
        name="old",
        harness="eval-2",
    )
    for tag, a in (("s", short), ("o", old)):
        r, art = GS.run_validity(tmp, out, GS.validity_params(out, model, generation=[a]), tag)
        assert r.returncode == 0, r.stderr
        d = _doc(art)
        assert (
            d["checks"]["d"]["bench_x"]["generate_parse"]["pass"] is False
            and d["verdict"] == "exclude_row"
        ), d


def test_inputs_from_other_model_rejected(world):
    tmp, out, _items, suite = world
    model = GS.make_model(out)
    other = GS.make_model(
        out, name="other", init={"mode": "pretrained", "repo": "fx/other", "revision": "1" * 40}
    )
    g = _gen(tmp, out, suite, other, "go")
    r, art = GS.run_validity(tmp, out, GS.validity_params(out, model, generation=[g]), "v")
    assert r.returncode == 2 and art is None
    assert GS.KF.status(tmp / "runs" / "v")["error_type"] == "validity_inputs_mismatch"


def test_render_fit(world):
    """기본 모델에 render-7 결과 · 지시 모델에 채팅 틀 없는 우도(render-1) 결과 → 거부."""
    tmp, out, items, suite = world
    base = GS.make_model(out, name="base", decl=GS.DECL_BASE)
    picks = [GS.LETTERS[it["answer"]["choice_index"]] for it in items]
    g = GS.make_results(
        out, suite=suite, model=base, items=items, picks=picks, render="render-7", name="g7"
    )
    r, _a = GS.run_validity(tmp, out, GS.validity_params(out, base, generation=[g]), "rb")
    assert (
        r.returncode == 2
        and GS.KF.status(tmp / "runs" / "rb")["failures"][0]["item"] == "inputs.render_fit"
    )
    inst = GS.make_model(out)
    l1 = GS.make_results(
        out, suite=suite, model=inst, items=items, picks=picks, render="render-1", name="l1"
    )
    r, _a = GS.run_validity(tmp, out, GS.validity_params(out, inst, likelihood=[l1]), "ri")
    assert (
        r.returncode == 2
        and GS.KF.status(tmp / "runs" / "ri")["failures"][0]["item"] == "inputs.render_fit"
    )
    # 기본 모델의 render-1 우도는 받음(높은 정확도·고른 자리 → pass)
    lb = GS.make_results(
        out, suite=suite, model=base, items=items, picks=picks, render="render-1", name="lb"
    )
    r, art = GS.run_validity(tmp, out, GS.validity_params(out, base, likelihood=[lb]), "ok")
    assert r.returncode == 0, r.stderr
    assert _doc(art)["verdict"] == "pass" and _doc(art)["checks"]["c"] is None


def test_public_reference_report_only(world):
    tmp, out, _items, suite = world
    model = GS.make_model(out, name="row-x")
    g = _gen(tmp, out, suite, model, "g")
    refs = [
        {"model": "row-x", "bench": "bench_x", "value": 0.9, "source": "fx 카드",
         "condition": {"render": "render-7", "thinking": "off", "shots": 0, "max_tokens": 2048}},
        {"model": "row-x", "bench": "bench_x", "value": 0.97, "source": "fx 보고서", "condition": {"shots": 5}},
        {"model": "row-x", "bench": "bench_y", "value": 0.5, "source": "fx", "condition": {"shots": 0}},
        {"model": "다른 모델", "bench": "bench_x", "value": 0.1, "source": "fx", "condition": {"shots": 0}},
    ]  # fmt: skip
    r, art = GS.run_validity(
        tmp,
        out,
        GS.validity_params(out, model, generation=[g], values={"public_reference": refs}),
        "v",
    )
    assert r.returncode == 0, r.stderr
    pr = _doc(art)["public_reference"]
    st = [(x["status"], x["diff_pp"], x["flag"] is not None) for x in pr["items"]]
    assert st == [("비교함", 10.0, True), ("조건 다름", None, False), ("벤치 없음", None, False)]
    assert _doc(art)["verdict"] == "pass"  # 보고만 — 관문 아님


def test_postcheck_catches_tampered_verdict(world):
    tmp, out, _items, suite = world
    model = GS.make_model(out)
    g = _gen(tmp, out, suite, model, "pa", "mode=pos_a")
    r, art = GS.run_validity(tmp, out, GS.validity_params(out, model, generation=[g]), "v")
    d = _doc(art)
    d["verdict"] = "pass"
    p = art / "validity.json"
    p.chmod(0o644)
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    probs = checks.postcheck(art)
    assert any("eval.validity_recompute" in x for x in probs), probs
