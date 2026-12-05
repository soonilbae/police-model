# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N806, N812, S101, PLR2004, E501, SLF001 — 별칭, assert, 시험 수치, 긴 줄, 같은 도구 내부 함수
"""판정 판 2 `srt-2`(R-thsplit — docs/tools/respgen.md §34.13) 구현자 최소 자기 시험.

계약 오라클·골든 대조·넓은 음성 대조는 test-engineer 몫 — 여기는 §34.13 ⑩ 의 음성 대조 넷이 「도는지·잡히는지」만:
ⓐ 생각 글 P 에 「the answer is given」·영어만 있고 보이는 답 A 가 깨끗하면 srt-1 은 떨어지고 srt-2 는 적용(새 응답 = A′ 만)
ⓑ A 에 영어 풀이 → lang ⓒ A 에 <|channel> → think_leak ⓓ srt-2 기록에 P 를 덧붙인 사본 → 사후 검사(생성 장부 재판정)가 잡음
+ 판정 차례(SRT2_ORDER_V1) · think_rule 받는 조건 · 본문 null 빼기 · qanswer answer_rule qa-ans-2.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
import qanswer_fx as W
import test_srjr as TJ
import test_srt as TS
from pmodel_respgen import _frame as F
from pmodel_respgen import qarun as QAR
from pmodel_respgen import qathink as QT
from pmodel_respgen import qvleak as LK
from pmodel_respgen import selfchecks as SC
from pmodel_respgen import selfrun as RUN
from pmodel_respgen._vendor import manifest as M
from pmodel_respgen.params import QanswerParams, SelfrwParams

ART, BOOL, EX1, FREE = TJ.ART, TJ.BOOL, TJ.EX1, TJ.FREE
EX2 = TJ.EX2
OK = "1단계: 조문을 본다.\n답: B"
GIVEN = ["thought\nThe given answer is B, so I only check it."]  # 영어 + 정답 제시 흔적(V3 label)


def _j(
    rule: str, rid: str, raw: str, think: list[str] | None, stage: int = 1, **row: Any
) -> QT.Composed:
    p = TS._p(Path("/nonexistent"), **({"think_rule": rule} if rule == "srt-2" else {}))
    return TS._judge(p, rid, raw, think, stage, **row)[0]


# ───────────────────────────── 판정 단위(§34.13 ④) ─────────────────────────────


def test_given_answer_in_thought_srt1_drops_srt2_applies() -> None:
    """ⓐ P 에 정답 제시 흔적·영어만 — srt-1 은 V3(P 포함)로 떨어지고 srt-2 는 적용 · 새 응답 = A′ 만(P 없음)."""
    c1 = _j("srt-1", ART, OK, GIVEN)
    assert c1.reason == "cites_hidden_context"
    c2 = _j("srt-2", ART, OK, GIVEN)
    assert c2.reason is None and c2.new == OK and "given" not in (c2.new or "")
    # 영어만인 생각(답 줄 기록) — srt-1 lang · srt-2 적용
    en = [
        "thought\nFirst I check every condition of the problem and then I follow the stated facts carefully and slowly."
    ]
    assert _j("srt-1", ART, OK, en).reason == "lang"
    assert _j("srt-2", ART, OK, en).reason is None


def test_visible_english_is_lang_and_channel_is_leak() -> None:
    """ⓑ A 에 영어 풀이 → lang(차례 8) ⓒ A 에 <|channel> → think_leak(차례 3 · 걸린 표지 hit)."""
    c = _j(
        "srt-2",
        ART,
        "Step one checks the conditions.\nStep two follows the facts.\n답: B",
        ["thought\n먼저 살핀다."],
    )
    assert c.reason == "lang" and c.stage == 5  # 지금 채택(srj-1)이 A 의 한글 몫을 먼저 봄(차례 5)
    c = _j("srt-2", ART, "<|channel>" + OK, ["thought\n먼저 살핀다."])
    assert c.reason == "think_leak" and c.stage == 3 and (3, "special", "<|channel>") in c.hits
    # P 의 특수 글자는 srt-2 에서 판정하지 않음(진단 셈) — srt-1 은 think_leak
    sp = ["thought\n먼저 <|channel> 살핀다."]
    assert _j("srt-1", ART, OK, sp).reason == "think_leak"
    assert _j("srt-2", ART, OK, sp).reason is None


def test_srt2_stage_order() -> None:
    """SRT2_ORDER_V1 차례가 compose·judge 와 같음 — 잘림 1 · 칸 둘 2 · A 상한 4 · 채택 5 · V3(A′ 풀이) 7."""
    assert QT.SRT2_ORDER_V1[0] == "prompt_too_long" and len(QT.SRT2_ORDER_V1) == 10
    assert _j("srt-2", ART, OK, ["thought\nx"], truncated=True).stage == 1
    assert _j("srt-2", ART, OK, ["thought\na", "thought\nb"]).stage == 2
    assert _j("srt-2", ART, "답: A", ["thought\nx"]).stage == 5  # answer_mismatch
    c = _j("srt-2", BOOL, "1단계: [참고 풀이]를 따른다.\n답: 예", ["thought\nx"], stage=2)
    assert c.reason == "cites_hidden_context" and c.stage in (5, 7) and c.hits


def test_thought_diag_counts_only() -> None:
    d = QT.thought_diag(TS._it(ART)["rec"], {"raw": OK, "think": GIVEN, "truncated": False})
    assert d is not None and d["v3"] and d["lang_low"] is True and d["special"] is False
    assert (
        QT.thought_diag(TS._it(ART)["rec"], {"raw": OK, "think": GIVEN, "truncated": True}) is None
    )


def test_param_conditions_and_body(tmp_path: Path) -> None:
    base = TJ.fill_params(tmp_path / "o")
    p = SelfrwParams.model_validate({**base, "teacher_thinking": "visible", "think_max_new": 4096})
    assert (
        "think_rule" not in RUN.body_for("selfrw", "selfrw", p)["params"]
    )  # null 빼기(srt-1 바이트 불변)
    q = SelfrwParams.model_validate(
        {**base, "teacher_thinking": "visible", "think_max_new": 4096, "think_rule": "srt-2"}
    )
    assert (
        RUN.body_for("selfrw", "selfrw", q)["params"]["think_rule"] == "srt-2"
        and q.srt_rule == "srt-2"
    )
    _p, f = SC.validate(
        "selfrw", {**base, "think_rule": "srt-2"}
    )  # 생각 끔 + think_rule → param_invalid
    assert ("params.schema", "param_invalid") in {(x.item, x.error) for x in f}
    with pytest.raises(ValueError):
        SelfrwParams.model_validate(
            {**base, "teacher_thinking": "visible", "think_max_new": 4096, "think_rule": "srt-3"}
        )


# ───────────────────────────── 종단(가짜 교사·학생) ─────────────────────────────


KNOBS = {
    ART: "answer=B|think_given",  # P 에 「the answer is given」 — srt-1 두 차 모두 V3 · srt-2 1차 채택(A′ 만)
    EX2: "answer=2|think_en",  # 영어 생각 — srt-1 lang · srt-2 채택
    BOOL: "answer=예|english",  # A 가 영어 풀이 → lang(두 차 — 지금 채택이 먼저 봄: 차례 5) → 원 응답 유지 · cand 텍스트 없음(A′ 가 서지 않음)
    EX1: "answer=3|think_unclosed",  # 안 닫힌 칸 → too_long(차례 1)
    "open_qa:fault-drop_number": "think_tag",  # A 에 <think> → think_leak(차례 3)
}


def test_end_to_end_srt2_and_negative(tmp_path: Path) -> None:
    out = tmp_path / "a" / "out"
    _o, rec, rep = TS.go(tmp_path, "a", TS.think_params(out, think_rule="srt-2"), KNOBS)
    rows, oc = TJ.rows_of(rec), TJ.outcomes_of(rep)
    a = rows[ART]
    assert (
        a["meta"]["selfrw"]["route"] == "teacher_correct"
        and a["meta"]["selfrw"]["think"]["rule_ref"] == "srt-2"
    )
    assert (
        a["messages"][1]["content"]
        == "1단계: 문제의 조건을 차례로 살핀다.\n2단계: 문제에 주어진 사실을 그대로 따른다.\n답: B"
    )
    assert rows[EX2]["meta"]["selfrw"]["route"] == "teacher_correct"
    assert oc[BOOL]["reason"] == "lang" and oc[BOOL]["first_reason"] == "lang"
    assert [(c["stage"], c["reason"], c["text"]) for c in oc[BOOL]["cand"]] == [
        (5, "lang", None),
        (5, "lang", None),
    ]
    assert oc[EX1]["reason"] == "too_long" and [c["text"] for c in oc[EX1]["cand"]] == [None, None]
    m = TJ.meas_of(rec)["respgen.selfrw.think"]
    assert m["rule"] == "srt-2" and sorted(m["diag"]) == sorted(SC.SRT2_DIAG_KEYS)
    assert m["diag"]["thought_v3_hits"]["n"] >= 1 and m["diag"]["by_reason_stage"]["5"] >= 2
    consts = json.loads((rec / M.LOGS_DIR / "contract_constants.json").read_text(encoding="utf-8"))
    assert consts["srt"]["rule"] == "srt-2" and consts["srt"]["order"] == list(QT.SRT2_ORDER_V1)
    assert (rec / M.LOGS_DIR / RUN.THINK_LEDGER).is_file()
    assert SC.srw_records_postcheck(rec, out) == [] and SC.srw_report_postcheck(rep, out) == []
    # 같은 손잡이 srt-1 — ART·EX2 는 떨어짐(생각 글을 학습 글로 본 판정)
    out1 = tmp_path / "b" / "out"
    _o, rec1, _r = TS.go(tmp_path, "b", TS.think_params(out1), KNOBS)
    rows1 = TJ.rows_of(rec1)
    assert (
        rows1[ART]["meta"]["selfrw"]["applied"] is False
        and rows1[EX2]["meta"]["selfrw"]["applied"] is False
    )
    assert not (rec1 / M.LOGS_DIR / RUN.THINK_LEDGER).exists()
    # ⓓ 음성 대조 — srt-2 기록에 P 를 덧붙인 사본 → 생성 장부 재판정이 잡음
    bad = tmp_path / "bad"
    shutil.copytree(rec, bad)
    rr = list(F.iter_shards(bad / "records"))
    for r in rr:
        if r["id"] == ART:
            r["messages"][1]["content"] = (
                "문제의 조건을 살핀다. the answer is given as C.\n\n" + r["messages"][1]["content"]
            )
    F.write_jsonl_zst(next((bad / "records").glob("*.zst")), rr)
    assert "selfrw.ledger_balanced" in {x.item for x in SC.srw_records_postcheck(bad, out)}
    # 보고 cand 칸을 지운 사본 → report.shape
    bad2 = tmp_path / "bad2"
    shutil.copytree(rep, bad2)
    ol = [json.loads(ln) for _n, ln in F.read_lines(bad2 / "outcomes.jsonl.zst")]
    for x in ol:
        x.pop("cand", None)
    F.write_jsonl_zst(bad2 / "outcomes.jsonl.zst", ol)
    assert "report.shape" in {x.item for x in SC.srw_report_postcheck(bad2, out)}


def test_srt2_twice_same_bytes(tmp_path: Path) -> None:
    ids = []
    for name in ("a", "b"):
        out = tmp_path / name / "out"
        _o, rec, rep = TS.go(
            tmp_path, name, TS.think_params(out, think_rule="srt-2", limit=8), KNOBS
        )
        ids.append([M.read_manifest(d)["content_id"] for d in (rec, rep)])
    assert ids[0] == ids[1]


# ───────────────────────────── qanswer answer_rule qa-ans-2 ─────────────────────────────


def test_qanswer_qa_ans_2(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(LK.FAKE_NDB_ENV, "1")
    monkeypatch.setenv("PMODEL_RESPGEN_FAKE_STUDENT", "1")
    w = W.verified(tmp_path, "base")
    items = W.items_of(w)
    t0 = items[0]
    faults = {t0["id"]: "first:answer=" + W.gold_answer(t0) + "|think_given"}
    res = {}
    for rule in (None, "qa-ans-2"):
        over = {"answer_rule": rule} if rule else {}
        with W.FakeClaims() as srv:
            code, st, log = W.run(
                W.world(w, **over),
                w["out"],
                tmp_path / str(rule) / "qa",
                env=W.env(srv.port, faults),
            )
        assert code == 0, log[-3000:]
        res[rule] = W.read(w["out"], st)
    on = res["qa-ans-2"]
    recs = {x["id"]: x for x in on["records"]}
    assert all(r["meta"]["rule_version"] == "qa-ans-2" for r in recs.values())
    assert recs[t0["id"]]["meta"]["qgen"]["answer"]["route"] == "teacher_correct"
    assert not recs[t0["id"]]["messages"][1]["content"].startswith("문제의 조건")  # P 없음
    assert (
        on["header"]["rule_versions"]["qa-ans-2"] == "qa-ans-2"
        and "qa-ans-1" not in on["header"]["rule_versions"]
    )
    assert on["measures"]["respgen.qanswer.counts"]["think"]["rule"] == "srt-2"
    assert "diag" in on["measures"]["respgen.qanswer.counts"]["think"]
    assert QAR.postcheck_dir(on["dir"], w["out"]) == []
    off = res[None]
    assert all(r["meta"]["rule_version"] == "qa-ans-1" for r in off["records"])
    assert "diag" not in off["measures"]["respgen.qanswer.counts"]["think"]
    p = QanswerParams.model_validate(W.world(w))
    assert "answer_rule" not in QAR.body_for(p, "qanswer")["params"]
