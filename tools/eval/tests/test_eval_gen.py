# SPDX-License-Identifier: Apache-2.0
"""생성 채점 render-7 · extract-2 · 분모 전체(docs/tools/eval.md §27.2 · §27.6 — 구현 회차 V1) — 구현자 최소 시험(합성 문항·가짜 생성 엔진, GPU 없음).

음성 대조: 답 줄 없는 출력(분모에 남아 오답) · 표지 둘 이상(multi) · 기권 · 기본 모델에 생성 채점 · 끌 수 없는 생각 모드 · 선언 빠짐 ·
결과 줄 조작(종료 검사가 잡음) · 중간에 죽인 실행의 재개(같은 content_id).
"""

from __future__ import annotations

import importlib
import json
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_support as GS  # noqa: E402

ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "src"))
from pmodel_eval import checks  # noqa: E402
from pmodel_eval import genscore as G  # noqa: E402, N812

OPTS = ["사과", "배", "3", "감", "귤"]
OPTS_NUM = ["가상 보기 0", "가상 보기 1", "가상 보기 2", "가상 보기 3"]


@pytest.mark.parametrize(
    ("text", "want"),
    [
        (
            "답: 가상 보기 1",
            1,
        ),  # 보기 글만 — 끝 숫자 1 을 표지로 읽지 않음(data-engineer 음성 대조)
        ("답 : 2. 가상 보기 1", 1),  # 숫자 표지 + 그 보기 글
        ("답: ③ 가상 보기 2", 2),
        ("답: B. 가상 보기 1", 1),
    ],
)
def test_option_text_echo(text, want):
    j, ex = G.extract(text, OPTS_NUM)
    assert (j, ex["reason"]) == (want, "ok")


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("근거.\n답: B", (1, "answer_line", "ok")),
        ("답: B. 배", (1, "answer_line", "ok")),  # 보기 글 되풀이
        ("답: A. 3", (0, "answer_line", "ok")),  # 글자 표지가 있으면 글자만(3 은 보기 글)
        ("답: ③", (2, "answer_line", "ok")),
        ("답: 3번", (2, "answer_line", "ok")),
        ("답: (다)", (2, "answer_line", "ok")),
        ("답: ㉣", (3, "answer_line", "ok")),
        ("**답:** C", (2, "answer_line", "ok")),
        ("<think>답: A</think>\n답: D", (3, "answer_line", "ok")),  # 생각 구간 지움
        ("답: A 또는 C", (None, "answer_line", "multi")),
        ("답: 모름", (None, "answer_line", "abstain")),
        ("답: 제5조", (None, "answer_line", "none")),  # 조문 번호의 숫자는 표지가 아님
        ("정답은 C입니다.", (2, "fallback", "ok")),  # 답 줄 없음 → extract-1
        ("생각해 보면…\nB", (1, "fallback", "ok")),
        ("그냥 설명만 한다", (None, "fallback", "none")),
        ("<think>답: A", (None, "fallback", "none")),  # 닫히지 않은 생각 구간 — 답 줄까지 지워짐
    ],
)
def test_extract2_rules(text, want):
    j, ex = G.extract(text, OPTS)
    assert (j, ex["path"], ex["reason"]) == want


def test_ans_inst_matches_trainset_and_respgen():
    """ans-inst-1 사본 대조(계약 시험 연결 — 정본 = trainset 강화학습 사용자 턴 꼬리, respgen ANS_TAIL_V1['general'] 도 같은 글)."""
    sys.path.insert(0, str(ROOT / "tools/trainset/src"))
    sys.path.insert(0, str(ROOT / "tools/respgen/src"))
    d = importlib.import_module("pmodel_trainset.doctasks")
    k = importlib.import_module("pmodel_respgen.consts")
    assert G.ANS_INST_V1 == d.RL_TAIL == k.ANS_TAIL_V1["general"]
    assert G.ans_inst_sha256() == G.ANS_INST_SHA256_V1
    assert G.user_turn("질문 글", ["가", "나"]).endswith(G.ANS_INST_V1)


def test_gen_engine_pins_match_lock():
    from pmodel_eval import genflow  # noqa: PLC0415

    lock = genflow.lock_versions(ROOT)
    assert lock is not None and set(lock) == set(genflow.GEN_DISTS)


def _setup(tmp_path, *, decl=None, init=None, n=16, model_name="instruct", max_pos=4096):
    out = tmp_path / "out"
    items = GS.gen_items(n)
    suite = GS.FX.make_suite(out, items=items, name="suite")
    model = GS.make_model(out, name=model_name, decl=decl, init=init, max_pos=max_pos)
    return out, items, suite, model


def _rows(art: Path) -> list[dict]:
    return [json.loads(x) for x in (art / "results.jsonl").read_text(encoding="utf-8").splitlines()]


def test_generation_end_to_end(tmp_path):
    out, items, suite, model = _setup(tmp_path)
    r, art = GS.run_eval(tmp_path, out, GS.gen_params(out, suite, model), "ok")
    assert r.returncode == 0, r.stderr
    b = json.loads((art / "bundle.json").read_text())
    assert b["harness_version"] == "eval-3" and b["extract_ref"] == "extract-2"
    assert b["render"]["id"] == "render-7" and b["render"]["thinking"]["mode"] == "off"
    assert b["gen_config"] == {"temperature": 0, "max_tokens": 2048, "seed": 0}
    rows = _rows(art)
    assert len(rows) == len(items) and {x["repeat"] for x in rows} == {0}
    assert '<|kwargs|>{"enable_thinking": false}' in rows[0]["prompt"]  # 생각 끄기 = 틀 인자 거짓
    m = json.loads((art / "measures.json").read_text())
    assert m["eval.accuracy"] == 1.0 and m["eval.generation"]["overall"]["extract_fail_rate"] == 0.0
    assert checks.postcheck(art) == []
    # 우도 묶음에는 생성 measure 가 없음(바이트 불변은 기존 골든 시험)


def test_no_answer_line_counts_in_denominator(tmp_path):
    """음성 대조: 답 줄 없는 출력 — 추출 실패도 분모(정확도 0, 줄 수 = 문항 수), extract_fail_rate 1."""
    out, items, suite, model = _setup(tmp_path)
    r, art = GS.run_eval(
        tmp_path,
        out,
        GS.gen_params(out, suite, model),
        "nl",
        env={"PMODEL_EVAL_FAKE_GEN": "no_line=1"},
    )
    assert r.returncode == 0, r.stderr
    m = json.loads((art / "measures.json").read_text())
    ov = m["eval.generation"]["overall"]
    assert m["eval.accuracy"] == 0.0 and m["eval.n"] == len(items)
    assert ov["extract_fail_rate"] == 1.0 and ov["fallback_rate"] == 1.0
    r2, art2 = GS.run_eval(tmp_path, out, GS.gen_params(out, suite, model), "mx",
                           env={"PMODEL_EVAL_FAKE_GEN": "multi=0.5,abstain=0.5,think=0.5"})  # fmt: skip
    ov2 = json.loads((art2 / "measures.json").read_text())["eval.generation"]["overall"]
    assert ov2["multi_rate"] > 0 and ov2["abstain_rate"] > 0 and ov2["extract_fail_rate"] == 0.0


def test_system_prompt_thinking_and_on_mode(tmp_path):
    out, _items, suite, model = _setup(tmp_path, decl=GS.DECL_SYSTEM)
    r, art = GS.run_eval(tmp_path, out, GS.gen_params(out, suite, model), "sys")
    assert r.returncode == 0, r.stderr
    assert _rows(art)[0]["prompt"].startswith("<|system|>\n/no_think\n")
    out2, _i, suite2, model2 = _setup(tmp_path / "on", max_pos=8192)  # 켬 상한 4096 + 프롬프트
    r2, art2 = GS.run_eval(
        tmp_path / "on", out2, GS.gen_params(out2, suite2, model2, thinking="on"), "on"
    )
    assert r2.returncode == 0, r2.stderr
    b = json.loads((art2 / "bundle.json").read_text())
    assert b["gen_config"]["max_tokens"] == 4096 and b["render"]["thinking"]["mode"] == "on"
    assert '"enable_thinking": true' in _rows(art2)[0]["prompt"]


@pytest.mark.parametrize(
    ("decl", "error"),
    [
        (GS.DECL_BASE, "input_invalid"),  # 기본 모델 — 답 줄을 낼 수 없음(render-1 표로만)
        (
            {
                **GS.DECL_NONE,
                "thinking": {"default": "on", "off_method": "none", "off_value": None},
            },
            "thinking_cannot_be_disabled",
        ),
        (
            {k: v for k, v in GS.DECL_OFF_KWARG.items() if k != "thinking"},
            "model_declaration_missing",
        ),
    ],
)
def test_generation_refusals(tmp_path, decl, error):
    out, _items, suite, model = _setup(tmp_path, decl=decl)
    r, art = GS.run_eval(tmp_path, out, GS.gen_params(out, suite, model), "x")
    assert r.returncode == 2 and art is None
    st = GS.KF.status(tmp_path / "runs" / "x")
    assert st["error_type"] == error, st


def test_prompt_too_long_dropped_not_truncated(tmp_path):
    """프롬프트 토큰 + 출력 상한 > 모델 최대 길이 → 자르지 않고 빼서 장부 dropped.prompt_too_long 으로 셈."""
    out, items, suite, model = _setup(tmp_path, max_pos=2300)
    r, art = GS.run_eval(tmp_path, out, GS.gen_params(out, suite, model), "long")
    assert r.returncode == 0, r.stderr
    m = json.loads((art / "measures.json").read_text())
    led = m["eval.ledger"]
    assert (
        led["dropped"]["prompt_too_long"] > 0
        and led["in"] == led["out"] + led["dropped"]["prompt_too_long"]
    )
    assert len(_rows(art)) == led["out"]


def test_param_pairing(tmp_path):
    out, _items, suite, model = _setup(tmp_path)
    bad = GS.FSUP.eval_params(out, suite, model, scoring=["generate_parse"])  # engine hf
    r, _a = GS.run_eval(tmp_path, out, bad, "p1")
    assert (
        r.returncode == 2
        and GS.KF.status(tmp_path / "runs" / "p1")["error_type"] == "param_value_not_implemented"
    )
    r, _a = GS.run_eval(tmp_path, out, GS.FSUP.eval_params(out, suite, model, thinking="on"), "p2")
    assert (
        r.returncode == 2
        and GS.KF.status(tmp_path / "runs" / "p2")["error_type"] == "param_invalid"
    )


def test_postcheck_catches_tampered_row(tmp_path):
    """음성 대조: 결과 줄의 reward 를 바꾸면 eval.extract_recompute·eval.rescore 가 잡음."""
    out, _items, suite, model = _setup(tmp_path)
    r, art = GS.run_eval(tmp_path, out, GS.gen_params(out, suite, model), "t")
    assert r.returncode == 0
    rows = _rows(art)
    rows[0]["reward"] = 0.0
    p = art / "results.jsonl"
    p.chmod(0o644)
    p.write_text(
        "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in rows),
        encoding="utf-8",
    )
    probs = checks.postcheck(art)
    assert any("eval.extract_recompute" in x for x in probs), probs


def test_kill_and_resume_same_content(tmp_path):
    """묶음 단위 부분 산출: 둘째 묶음 생성 중 SIGKILL → 다시 돌리면 다 쓴 묶음을 건너뛰고, 한 번에 돈 것과 content_id 가 같음."""
    out, _items, suite, model = _setup(tmp_path)
    knob = "chunk=5"
    r, art = GS.run_eval(
        tmp_path,
        out,
        GS.gen_params(out, suite, model),
        "k1",
        env={"PMODEL_EVAL_FAKE_GEN": knob + ",kill_after=2"},
    )
    assert r.returncode != 0 and art is None
    parts = sorted((out / "_partial").rglob("gen_*.jsonl"))
    assert len(parts) == 1  # 둘째 generate 호출 안에서 죽음 — 첫 묶음만 디스크에
    r, art = GS.run_eval(
        tmp_path, out, GS.gen_params(out, suite, model), "k2", env={"PMODEL_EVAL_FAKE_GEN": knob}
    )
    assert r.returncode == 0, r.stderr
    m = json.loads((art / "measures.json").read_text())
    assert m["eval.generation"]["chunks"] == {"chunks": 4, "reused": 1}
    assert not (out / "_partial").exists() or not any((out / "_partial").rglob("gen_*.jsonl"))
    out2 = tmp_path / "fresh"
    shutil.copytree(out, out2, ignore=shutil.ignore_patterns("eval"))
    params = GS.gen_params(out2, out2 / suite.relative_to(out), out2 / model.relative_to(out))
    r2, art2 = GS.run_eval(tmp_path, out2, params, "k3", env={"PMODEL_EVAL_FAKE_GEN": knob})
    assert r2.returncode == 0, r2.stderr
    cid = GS.M.read_manifest(art)["content_id"]
    assert GS.M.read_manifest(art2)["content_id"] == cid
    assert (art / "results.jsonl").read_bytes() == (art2 / "results.jsonl").read_bytes()
