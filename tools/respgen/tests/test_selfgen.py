# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, S101, PLR2004 — 모듈 한 글자 별칭(변수 L 포함), assert, 시험 수치
"""selfgen 최소 자기 시험(판 3 — docs/tools/respgen.md §21 · §22.8). 가짜 엔진 종단·take 결정성·음성 대조."""

from __future__ import annotations

import json
from pathlib import Path

import self_fx as S
from pmodel_respgen import _frame as F
from pmodel_respgen import selfchecks as SC
from pmodel_respgen import selfrules as SR
from pmodel_respgen import selfrun as RUN
from pmodel_respgen.params import SelfgenParams

ENV = S.faults_env(S.SG_FAULTS)


def _go(
    tmp: Path, name: str = "a", *, env: dict | None = None, records: list | None = None, **over
) -> tuple[Path, dict, Path, Path]:
    out = tmp / name / "out"
    p = S.sg_world(out, records=records)
    p.update(over)
    code, st, log = S.run("selfgen", p, out, tmp / name / "run", env=ENV if env is None else env)
    assert code == 0, log
    return out, st, out / st["selfgen"], out / st["sg_report"]


def test_end_to_end(tmp_path: Path) -> None:
    out, _st, rec, rep = _go(tmp_path)
    src = {r["id"]: r for r in S.general_records()}
    rows = {r["id"]: r for r in F.iter_shards(rec / "records")}
    drops = {
        json.loads(x)["id"]: json.loads(x)["reason"]
        for _, x in F.read_lines(rep / "dropped.jsonl.zst")
    }
    for rid, (_mode, want) in S.SG_FAULTS.items():
        assert (drops.get(rid) if want else None) == want and ((rid in rows) == (want is None)), (
            rid,
            drops.get(rid),
        )
    # 다턴은 첫 user 까지 + 새 응답 하나(뒤 턴 버림), 045 꼴 system 은 남음
    m = rows["general_dialogue:fx:multi"]
    assert [x["role"] for x in m["messages"]] == ["user", "assistant"] and m["messages"][0] == src[
        m["id"]
    ]["messages"][0]
    assert m["meta"]["selfgen"]["truncated_turns"] == 2
    s = rows["general_dialogue:fx:sys"]
    assert [x["role"] for x in s["messages"]] == ["system", "user", "assistant"] and s["messages"][
        :2
    ] == src[s["id"]]["messages"][:2]
    assert s["meta"]["selfgen"]["truncated_turns"] == 2
    one = rows["general_instruction:fx:000"]
    assert (
        one["messages"][1]["content"].startswith("자기 생성 응답")
        and one["meta"]["selfgen"]["model"]["name"] == "fx-it"
    )
    assert {k: v for k, v in one["meta"].items() if k != "selfgen"} == src[one["id"]]["meta"]
    c = json.loads((rep / "report.json").read_text())["counts"]
    assert c["in"] == len(src) == c["taken"] and c["taken"] == c["generated"] + sum(
        c["dropped"].values()
    )
    meas = json.loads((rec / "measures.json").read_text())
    assert meas["respgen.selfgen.truncated_turns"] == {"records": 2, "turns": 4}
    assert meas["respgen.selfgen.forms"]["new"]["latin_major"] == 0.0
    assert SC.sg_records_postcheck(rec, out) == [] and SC.sg_report_postcheck(rep, out) == []


def test_take_is_deterministic_and_nested(tmp_path: Path) -> None:
    """sg-take-1 — 같은 씨앗이면 작은 K ⊂ 큰 K, 실행 산출도 고른 기록만."""
    out = tmp_path / "out"
    base = S.sg_world(out)
    L5, _ = RUN.load("selfgen", SelfgenParams.model_validate({**base, "take": 5}), out)
    L9, _ = RUN.load("selfgen", SelfgenParams.model_validate({**base, "take": 9}), out)
    assert L5 is not None and L9 is not None
    a, _n = RUN.sg_selected(L5)
    b, _n = RUN.sg_selected(L9)
    assert len(a) == 5 and len(b) == 9 and {r["id"] for r in a} < {r["id"] for r in b}
    assert [r["id"] for r in RUN.sg_selected(L5)[0]] == [r["id"] for r in a]
    want = {r["id"] for r in sorted(S.general_records(), key=lambda r: SR.take_key(0, r["id"]))[:5]}
    assert {r["id"] for r in a} == want
    _o, _s, rec, rep = _go(tmp_path, "k5", env={}, take=5)
    c = json.loads((rep / "report.json").read_text())["counts"]
    assert c["taken"] == 5 and c["in"] == len(S.general_records())
    assert {r["id"] for r in F.iter_shards(rec / "records")} <= want


def test_max_new_hit(tmp_path: Path) -> None:
    """출력 상한 SG_MAX_NEW_V1 에 닿으면 too_long(끝나지 않은 응답을 학습하지 않음)."""
    env = S.faults_env({"general_instruction:fx:000": ("long", "too_long")})
    _o, _s, _rec, rep = _go(tmp_path, env=env)
    drops = {
        json.loads(x)["id"]: json.loads(x)["reason"]
        for _, x in F.read_lines(rep / "dropped.jsonl.zst")
    }
    assert drops == {"general_instruction:fx:000": "too_long"}
    assert json.loads((rep / "report.json").read_text())["hit_max_share"] > 0


def test_precheck_negative(tmp_path: Path) -> None:
    out = tmp_path / "out"
    p = S.sg_world(out)
    code, _st, log = S.run(
        "selfgen",
        {**p, "deploy_start": "other-it"},
        out,
        tmp_path / "r1",
        extra=("--precheck-only",),
    )
    assert code == 2 and "rewriter_not_pair" in log and "model.is_c_start" in log, log
    code, _st, log = S.run(
        "selfgen", {**p, "take": None}, out, tmp_path / "r2", extra=("--precheck-only",)
    )
    assert code == 2 and "param_value_missing" in log, log
    code, _st, log = S.run(
        "selfgen", {**p, "max_new": 10}, out, tmp_path / "r3", extra=("--precheck-only",)
    )
    assert code == 2 and "params.command_fit" in log, log


def test_precheck_rejects_safety_and_wrong_type(tmp_path: Path) -> None:
    recs = S.general_records()
    recs[0]["meta"]["task"].update(family="safety", safety="refuse")
    out = tmp_path / "s" / "out"
    p = S.sg_world(out, records=recs)
    code, _st, log = S.run("selfgen", p, out, tmp_path / "s" / "run", extra=("--precheck-only",))
    assert code == 2 and "inputs.selfgen_source" in log and "Q2-239" in log, log
    out2 = tmp_path / "t" / "out"
    p2 = S.sg_world(out2, type_="sft_jsonl")  # 재작성·일반 지시 아닌 sft_jsonl 은 받지 않음
    code, _st, log = S.run("selfgen", p2, out2, tmp_path / "t" / "run", extra=("--precheck-only",))
    assert code == 2 and "inputs.selfgen_source" in log, log


def test_forms_gp1() -> None:
    assert SR.forms("```py\nx\n```") == {
        "code_fence": True,
        "multi_sentence": False,
        "latin_major": True,
    }
    assert SR.forms("하나. 둘. 셋. 넷.\n답: A")["multi_sentence"] is True
    assert SR.forms("하나. 둘. 셋.\n답: 넷째 문장")["multi_sentence"] is False
    assert SR.prompt_head({"messages": [{"role": "user", "content": "q"}]}) is None
