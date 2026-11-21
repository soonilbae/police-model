# SPDX-License-Identifier: Apache-2.0
"""망각 문항 명령 probe(eval.md §30)·render-3(§29 ②) — 구현자 최소 자기 시험(계약·골든·음성 대조의 정식 시험은 test-engineer 몫).

합성 재료만(probe_support — 실제 기출·벤치 글 없음), 가짜 엔진(PMODEL_EVAL_ENGINE=fake — CPU, GPU 없음).
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eval_v2_support as V2  # noqa: E402
import gen_support as GS  # noqa: E402
import probe_support as PS  # noqa: E402
from pmodel_eval import checks  # noqa: E402
from pmodel_eval import probe as P  # noqa: E402
from pmodel_eval import probeflow as PF  # noqa: E402
from pmodel_eval import scoring as S  # noqa: E402
from pmodel_eval.engines import hf  # noqa: E402

FX, KF = PS.FX, PS.KF


def _read(art: Path):
    doc, lines, probs = PF.read_artifact(art)
    assert not probs, probs
    return doc, lines


@pytest.fixture
def world(tmp_path):
    out = tmp_path / "out"
    model = GS.make_model(out, name="base", decl=GS.DECL_BASE)
    benches = PS.make_benches(out)
    dev = PS.make_dev(out)
    return tmp_path, out, model, benches, dev


def test_probe_end_to_end(world):
    tmp, out, model, benches, dev = world
    r, art = PS.run_probe(tmp, out, PS.probe_params(out, model, benches, dev), "a")
    assert r.returncode == 0, r.stderr
    doc, lines = _read(art)
    names = {b["name"]: b for b in doc["benches"]}
    assert set(names) == {
        "kmmlu_redux",
        "kmmlu_pro_nonlaw",
        "kmmlu_pro_law",
        "haerae",
        "mmlu_pro_nonlaw",
        "mmlu_pro_law",
        "polqa_dev",
    }
    assert (
        names["kmmlu_pro_law"]["in_alarm_avg"] is False
        and names["mmlu_pro_law"]["in_alarm_avg"] is False
    )
    assert names["polqa_dev"]["part"] == "domain_watch"
    assert {x["name"] for x in doc["excluded_benches"]} == {"hrm8k"}
    assert doc["render"] == "render-1" and doc["tokenizer_line"] == GS.LINE
    # 문항 수 — 규칙대로(법 과목·4종 밖 2 와 수능 출처 2 는 어느 벤치에도 안 듦, 서술형 1 은 not_choice)
    m = json.loads((art / "measures.json").read_text())["eval.probe"]
    bb = m["baseline"]["by_bench"]
    assert {k: v["questions"] for k, v in bb.items()} == {
        "haerae": 4, "kmmlu_pro_law": 3, "kmmlu_pro_nonlaw": 4, "kmmlu_redux": 6, "mmlu_pro_law": 2, "mmlu_pro_nonlaw": 4, "polqa_dev": 8,
    }  # fmt: skip
    led = m["ledger"]
    assert led["in"] == led["out"] + sum(led["dropped"].values())
    assert led["dropped"]["unassigned"] == 4 and led["dropped"]["not_choice"] == 1
    assert m["baseline"]["forgetting_watch_benches"] == [
        "haerae",
        "kmmlu_pro_nonlaw",
        "kmmlu_redux",
        "mmlu_pro_nonlaw",
    ]
    # 줄 — 순환마다 하나, gold = (정답 + r) mod k, 개발 기출 group_id 는 묶음 문항의 group_id
    assert len(lines) == doc["items"] == 6 * 4 + 7 * 5 + 4 * 5 + 6 * 6 + 8 * 4
    dl = [x for x in lines if x["part"] == "domain_watch"]
    assert {x["group_id"] for x in dl} == {f"grp{i}" for i in range(8)}
    # 표준 종료 검사(산출만 받아 다시 셈)
    assert checks.postcheck(art) == []
    assert not (out / "_partial").exists() or not any((out / "_partial").iterdir())


def test_same_computation_as_evaluate(world):
    """probe 줄의 토큰 = evaluate(scoring.score)가 엔진에 넘기는 요청과 같음(렌더 규칙을 두 곳에 두지 않음)."""
    tmp, out, model, benches, dev = world
    enc = hf.encoder(model / "tokenizer" / "tokenizer.json")
    items = PS.dev_items()
    seen: list = []

    class Rec:
        def logprobs(self, reqs):
            seen.extend(reqs)
            return [(-1.0, len(c), False) for _p, c in reqs]

    S.score(items, "main", Rec(), enc, ci_seed=0, prefix=[7])
    mine = []
    for it in items:
        e = P.Entry("domain_watch", "b", "", it["id"], it["group_id"], "s", it["prompt"]["question"],
                    [o["text"] for o in it["prompt"]["options"]], it["answer"]["choice_index"])  # fmt: skip
        for ln in P.lines_of(e, enc, [7]):
            mine += [(ln["prompt_ids"], o) for o in ln["option_ids"]]
    assert [(list(a), list(b)) for a, b in seen] == mine


def test_law_in_alarm_avg_is_caught(world):
    """음성 대조: 비법률 벤치 조건을 지운 규칙 사본(법 과목이 망각 평균 벤치로 섞임) → 종료 검사 eval.probe_law_outside_avg 가 잡아 산출 없음."""
    tmp, out, model, benches, dev = world
    old = '{"field": "metadata.src.subject", "op": "not_contains", "value": "법"}'
    src = V2.mutant_src(
        tmp,
        {
            "rules/probe.json": [
                (old, '{"field": "metadata.src.subject", "op": "ne", "value": "-"}')
            ]
        },
    )
    r, art = PS.run_probe(
        tmp, out, PS.probe_params(out, model, benches, dev), "law", env={"PYTHONPATH": str(src)}
    )
    assert r.returncode != 0 and art is None
    st = KF.status(tmp / "runs" / "law", sample=False)
    assert "eval.probe_law_outside_avg" in st["message"], st["message"]


def test_other_tokenizer_probe_rejected(world):
    """음성 대조: 다른 토크나이저 계보의 체크포인트로 받으면 probe.tokenizer_line_matches 가 거부."""
    tmp, out, model, benches, dev = world
    r, art = PS.run_probe(tmp, out, PS.probe_params(out, model, benches, dev), "t")
    assert r.returncode == 0, r.stderr
    old_line = GS.LINE
    try:
        GS.LINE = "sha256:" + "cd" * 32
        other = GS.make_model(out, name="other", decl=GS.DECL_BASE)
    finally:
        GS.LINE = old_line
    doc, lines = _read(art)
    m_other = json.loads((other / "manifest.json").read_text())
    got = PF.tokenizer_line_problems(
        doc, lines, json.loads((art / "manifest.json").read_text()), other, m_other
    )
    assert got and all(x.startswith("probe.tokenizer_line_matches") for x in got)
    # 같은 계보·같은 init 이면 통과
    m_self = json.loads((model / "manifest.json").read_text())
    assert (
        PF.tokenizer_line_problems(
            doc, lines, json.loads((art / "manifest.json").read_text()), model, m_self
        )
        == []
    )
    # 어휘 밖 토큰 id 를 넣은 줄 → 거부
    bad = [dict(lines[0], prompt_ids=[*lines[0]["prompt_ids"], 99999])]
    assert P.vocab_problems(bad, 258)


def test_kill_and_resume(world):
    """일부러 죽였다가 재개: 첫 묶음을 쓴 직후 죽임 → 같은 명령 → 남은 묶음만 다시 재고 줄은 끊지 않은 실행과 같음."""
    tmp, out, model, benches, dev = world
    params = PS.probe_params(out, model, benches, dev)
    r, _ = PS.run_probe(
        tmp, out, params, "k1", env={"PMODEL_EVAL_BREAK": "probe_kill:1,probe_chunk:20"}
    )
    assert r.returncode == 137
    part = list((out / "_partial").glob("*/probe/chunk_*.jsonl"))
    assert len(part) == 1
    r, art = PS.run_probe(tmp, out, params, "k2", env={"PMODEL_EVAL_BREAK": "probe_chunk:20"})
    assert r.returncode == 0, r.stderr
    m = json.loads((art / "measures.json").read_text())["eval.probe"]
    assert m["partial"]["reused"] == 1 and m["partial"]["chunks"] > 1
    assert not list((out / "_partial").glob("*/probe/chunk_*.jsonl"))  # commit 뒤 지움
    r, clean = PS.run_probe(tmp, out, params, "k3")  # 끊지 않은 실행(기본 묶음 크기)
    assert r.returncode == 0, r.stderr
    assert _read(art)[1] == _read(clean)[1]


def test_params_and_inputs(world):
    tmp, out, model, benches, dev = world
    # 받지 않는 칸 · 빠진 watch
    r, _ = PS.run_probe(
        tmp, out, PS.probe_params(out, model, benches, bootstrap_n=200), "p1", precheck_only=True
    )
    assert r.returncode == 2 and "probe.params_consistent" in r.stderr
    r, _ = PS.run_probe(tmp, out, {"model": FX.ref(out, model)}, "p2", precheck_only=True)
    assert r.returncode == 2 and "probe.params_consistent" in r.stderr
    # MMLU-Pro 층화에 씨앗이 없으면 거부
    p = PS.probe_params(out, model, benches)
    p.pop("qc_seed")
    r, _ = PS.run_probe(tmp, out, p, "p3", precheck_only=True)
    assert r.returncode == 2 and "qc_seed" in r.stderr
    # 봉인 tier 개발 묶음 거부
    sealed = [FX.make_suite(out, items=PS.dev_items(), name="sealed", tier="final_heldout")]
    r, _ = PS.run_probe(
        tmp, out, PS.probe_params(out, model, benches, sealed), "p4", precheck_only=True
    )
    assert r.returncode == 2 and "inputs.dev_open" in r.stderr
    # evaluate 는 probe 칸을 받지 않음
    suite = FX.make_suite(out, items=GS.gen_items(4), name="s")
    r, _ = GS.FSUP.run_eval(
        tmp,
        out,
        {**GS.FSUP.eval_params(out, suite, model), "watch": [FX.ref(out, benches["redux"])]},
        "p5",
    )
    assert r.returncode == 2 and "probe" in r.stderr


def test_render3_probe_and_evaluate(world):
    """채팅 틀 선언 체크포인트: probe·evaluate 의 우도가 render-3(틀 렌더 + 앞 공백 없는 보기 문자) — 기본 모델은 render-1 그대로."""
    tmp, out, model, benches, dev = world
    inst = GS.make_model(out, name="inst", decl=GS.DECL_OFF_KWARG)
    r, art = PS.run_probe(tmp, out, PS.probe_params(out, inst, benches, dev), "r3")
    assert r.returncode == 0, r.stderr
    doc, lines = _read(art)
    assert doc["render"] == "render-3"
    assert lines[0]["option_ids"][0] == list(b"A")  # 바이트 토크나이저 — 앞 공백 없음
    suite = FX.make_suite(out, items=GS.gen_items(8, hint=False), name="s3")
    r, res = GS.FSUP.run_eval(tmp, out, GS.FSUP.eval_params(out, suite, inst), "e3")
    assert r.returncode == 0, r.stderr
    bundle = json.loads((res / "bundle.json").read_text())
    assert bundle["render"]["id"] == "render-3" and bundle["harness_version"] == "eval-3"
    row = json.loads((res / "results.jsonl").read_text().splitlines()[0])
    assert (
        row["chat_line"]
        and "<|assistant|>" in row["prompt"]
        and row["model_output"][0]["continuation"] == "A"
    )
    assert checks.postcheck(res) == []
    r, base = GS.FSUP.run_eval(tmp, out, GS.FSUP.eval_params(out, suite, model), "e1")
    assert r.returncode == 0, r.stderr
    assert json.loads((base / "bundle.json").read_text())["render"] == {"id": "render-1"}
    # 음성 대조: render-3 묶음의 bundle 렌더 칸을 render-1 로 바꾸면 종료 검사가 잡음
    bad = tmp / "bad"
    shutil.copytree(res, bad)
    b2 = dict(bundle, render={"id": "render-1"})
    (bad / "bundle.json").write_text(json.dumps(b2))
    probs = checks.results_problems(
        bad, None, tier="main", bootstrap_n=200, ci_seed=0,
        chat=checks.chat_expect(checks.EvalParams.model_validate(GS.FSUP.eval_params(out, suite, inst)), out, "main"),
    )  # fmt: skip
    assert any("eval.render_matches_tier" in x for x in probs)


def test_validity_measures_render_gap_with_render3(tmp_path):
    """render-3 이 생겨 관문 (c)(채팅 틀 우도 대 생성)를 실제 evaluate 결과로 잼."""
    out = tmp_path / "out"
    inst = GS.make_model(out, name="inst", decl=GS.DECL_OFF_KWARG)
    suite = FX.make_suite(out, items=GS.gen_items(16), name="sv")
    r, lk = GS.FSUP.run_eval(tmp_path, out, GS.FSUP.eval_params(out, suite, inst), "lk")
    assert r.returncode == 0, r.stderr
    r, gn = GS.run_eval(tmp_path, out, GS.gen_params(out, suite, inst), "gn")
    assert r.returncode == 0, r.stderr
    params = GS.validity_params(out, inst, likelihood=[lk], generation=[gn])
    r, art = GS.run_validity(tmp_path, out, params, "v")
    assert r.returncode == 0, r.stderr
    doc = json.loads((art / "validity.json").read_text())
    assert doc["checks"]["c"] is not None and "gap" in doc["checks"]["c"]
