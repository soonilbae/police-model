# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N806, N812, S101, PLR2004, E501 — L 별칭, 모듈 한 글자 별칭, assert, 시험 수치, 긴 줄
"""selfrw 교사 생각 켬 srt-1(판 4 보강 4 R-srt — docs/tools/respgen.md §34) 최소 자기 시험 + 지역 교사 rejection_rewrite 골든(§34.8 ⓐⓑ).

판정 단위 시험은 덩이 줄을 손으로 지어 selfrun.think_judge(qathink 재사용)를 부르고, 종단 시험은 가짜 교사(글자)·가짜 학생(UTF-8 바이트) 둘로 돌린다.
계약 시험·mix sft-overlay 받기·넓은 음성 대조는 test-engineer 몫 — 여기는 「도는지」와 「잡히는지」만.
"""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path
from typing import Any

import compat_golden as G
import pytest
import self_fx as S
import test_srjr as TJ
import test_tch as TT
from pmodel_respgen import _frame as F
from pmodel_respgen import qathink as QT
from pmodel_respgen import selfchecks as SC
from pmodel_respgen import selfrun as RUN
from pmodel_respgen._vendor import manifest as M
from pmodel_respgen.params import SelfrwParams

SRC = Path(__file__).resolve().parents[1] / "src"
#: R-srt 직전 HEAD(4dc1931)의 지역 교사 rejection_rewrite 값(pick5_full31b 꼴 — 생각 끔) — 재현:
#: python tools/respgen/tests/compat_golden.py <archive>/tools/respgen/src <작업 폴더> <결과 json> --selffill (2026-12-04 두 번 재어 같음)
FILL_GOLDEN = {
    "full": {
        "selfrw": "merkle:sha256:8c658a02443e9f04941cbc91913870e18c24fe8d6bd834bfa1f8f6cfd429333e",
        "srw_report": "merkle:sha256:c532b6bae6d9150210d6b8f0ec0559cd5531f358221c7a24371ac8b0dad28379",
    },
    "sample": {
        "selfrw": "merkle:sha256:4a97142b7df3af2e614029534a0f715406080c1258df4f21dcdea88979928704",
        "srw_report": "merkle:sha256:a0206a0c2c9c8188ac757d5aa754b4820a61d04bc5e4e43aee69a96fbeaf9ca7",
    },
}
ART, BOOL, EX1, FREE = TJ.ART, TJ.BOOL, TJ.EX1, TJ.FREE
THOUGHT = "먼저 문제를 살핀다."  # 가짜 엔진 손잡이 think 의 생각 글(이름표 thought 뒤)


# ───────────────────────────── 생각 끔 바이트 불변(§34.8 ⓐⓑ) ─────────────────────────────


def test_fill_local_teacher_bytes_same_as_head(tmp_path: Path) -> None:
    assert G.golden_selffill(SRC, tmp_path / "g") == FILL_GOLDEN


def test_golden_catches_think_cell_in_thinking_off_report(tmp_path: Path) -> None:
    """음성 대조 — 사본에서 생각 끔 보고에 think 칸을 넣으면 ① 종료 검사 report.shape 가 멈추고 ② 그 검사의 칸 목록도 같이 넓히면 보고 content_id 가 갈림."""
    src = tmp_path / "src"
    shutil.copytree(SRC, src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_respgen" / "selfrun.py"
    text = f.read_text(encoding="utf-8")
    old = '        "rationale": copy.deepcopy(meas["respgen.selfrw.rationale"]),\n    }\n'
    assert text.count(old) == 1
    f.write_text(text.replace(old, old + '    report["think"] = None\n'), encoding="utf-8")
    with pytest.raises(SystemExit, match="report.shape"):
        G.golden_selffill(src, tmp_path / "g1", cases=("sample",))
    g = src / "pmodel_respgen" / "selfchecks.py"
    text = g.read_text(encoding="utf-8")
    old = 'SRJR_REPORT_KEYS = (*SRW_REPORT_KEYS, "mode", "fill", "rationale")'
    assert text.count(old) == 1
    g.write_text(
        text.replace(
            old, 'SRJR_REPORT_KEYS = (*SRW_REPORT_KEYS, "mode", "fill", "rationale", "think")'
        ),
        encoding="utf-8",
    )
    got = G.golden_selffill(src, tmp_path / "g2", cases=("sample",))
    assert got["sample"]["selfrw"] == FILL_GOLDEN["sample"]["selfrw"]
    assert got["sample"]["srw_report"] != FILL_GOLDEN["sample"]["srw_report"]


def test_body_drops_null_think_fields(tmp_path: Path) -> None:
    p = SelfrwParams.model_validate(TJ.fill_params(tmp_path / "o"))
    assert not {"teacher_thinking", "think_max_new"} & set(
        RUN.body_for("selfrw", "selfrw", p)["params"]
    )
    q = SelfrwParams.model_validate(
        {**TJ.fill_params(tmp_path / "o2"), "teacher_thinking": "visible", "think_max_new": 4096}
    )
    got = RUN.body_for("selfrw", "selfrw", q)["params"]
    assert got["teacher_thinking"] == "visible" and got["think_max_new"] == 4096


# ───────────────────────────── 판정 단위(§34.3 ③~⑤ — qathink 재사용) ─────────────────────────────


class _Count:
    """학생 토크나이저 가짜(토큰 = UTF-8 바이트 — engines/fake.FakeStudent 와 같은 셈)."""

    def count_many(self, ts: list[str]) -> list[int]:
        return [len(t.encode("utf-8")) for t in ts]

    def chat_lens(self, cs: list[list[dict[str, str]]]) -> list[int]:
        return [sum(len(m["content"].encode("utf-8")) for m in c) for c in cs]


def _p(tmp: Path, **over: Any) -> SelfrwParams:
    base = {**TJ.fill_params(tmp / "o"), "teacher_thinking": "visible", "think_max_new": 4096}
    return SelfrwParams.model_validate({**base, **over})


def _it(rid: str) -> dict[str, Any]:
    rec = next(r for r in S.mixed_records() if r["id"] == rid)
    return {"id": rid, "rec": rec, "kind": RUN.SR.split_kind(rec)}


def _judge(
    p: SelfrwParams, rid: str, raw: str, think: list[str] | None, stage: int = 1, **row: Any
) -> tuple[QT.Composed, dict[str, Any]]:
    it = _it(rid)
    x: dict[str, Any] = {
        "raw": raw,
        "think": think,
        "n_tokens": len(raw),
        "truncated": False,
        **row,
    }
    RUN.think_score(_Count(), p, [(it, x, stage)])
    return RUN.think_judge(p, it, x, stage), x


def test_accept_moves_thought_and_keeps_answer_line_bytes(tmp_path: Path) -> None:
    p = _p(tmp_path)
    c, x = _judge(p, ART, "1단계: 조문을 본다.\n답: B", ["thought\n" + THOUGHT])
    assert c.reason is None
    assert c.new == f"{THOUGHT}\n\n1단계: 조문을 본다.\n답: B"
    assert c.new.split("\n")[-1].encode() == "답: B".encode()  # 원 답 줄 바이트
    assert x["thought_tokens"] == len(THOUGHT.encode()) and x["resp_tokens"] == len(c.new.encode())
    # 생각이 비면 새 응답 = 보이는 답 글만(thought_empty)
    c2, _ = _judge(p, ART, "1단계: 조문을 본다.\n답: B", ["thought\n"])
    assert (
        c2.reason is None and c2.new == "1단계: 조문을 본다.\n답: B" and "thought_empty" in c2.flags
    )


def test_answer_from_visible_text_only(tmp_path: Path) -> None:
    """ⓑ 생각 안 초안 「답: A」 + 보이는 답 「B」(정답 B) → 채택(초안 무시) / 반대면 answer_mismatch."""
    p = _p(tmp_path)
    c, _ = _judge(p, ART, "1단계: 조문을 본다.\n답: B", ["thought\n초안을 적는다.\n답: A"])
    assert c.reason is None and c.new is not None and c.new.split("\n")[-1] == "답: B"
    c2, _ = _judge(p, ART, "1단계: 조문을 본다.\n답: A", ["thought\n초안을 적는다.\n답: B"])
    assert c2.reason == "answer_mismatch"


def test_front_checks(tmp_path: Path) -> None:
    """ⓒ 안 닫힌 칸 → too_long · 잘림 → too_long · 칸 둘 → think_leak · 특수 글자 남음(생각·보이는 글) → think_leak · ⓓ 새 응답 > 1,536 → too_long."""
    p = _p(tmp_path)
    ok = "1단계: 조문을 본다.\n답: B"
    assert _judge(p, ART, ok, ["thought\n" + THOUGHT], think_unclosed=True)[0].reason == "too_long"
    assert "unclosed" in _judge(p, ART, ok, ["thought\n" + THOUGHT], think_unclosed=True)[0].flags
    assert _judge(p, ART, ok, ["thought\n" + THOUGHT], truncated=True)[0].reason == "too_long"
    c, _ = _judge(p, ART, ok, ["thought\n하나", "thought\n둘"])
    assert c.reason == "think_leak" and "multi_channel" in c.flags
    c, _ = _judge(p, ART, ok, ["thought\n먼저 <|channel> 살핀다."])
    assert c.reason == "think_leak" and "special_left" in c.flags
    c, _ = _judge(p, ART, "<turn|>" + ok, ["thought\n" + THOUGHT])
    assert c.reason == "think_leak" and "special_left" in c.flags
    # 새 응답 학생 토큰(바이트) 1,537 = 상한 + 1 → too_long(too_long_response) · 1,536 은 통과
    tail = "\n\n" + ok
    for n, want in ((QT.SRT_RESPONSE_MAX_V1 + 1, "too_long"), (QT.SRT_RESPONSE_MAX_V1, None)):
        body = "가" * ((n - len(tail.encode())) // 3)
        body += "a" * (n - len(tail.encode()) - len(body.encode()))
        c, x = _judge(p, ART, ok, ["thought\n" + body])
        assert x["resp_tokens"] == n
        assert c.reason == want, (n, c)
        if want:
            assert "too_long_response" in c.flags


def test_given_answer_in_thought_is_hidden_cite(tmp_path: Path) -> None:
    """ⓔ 2차 생각 글 「the answer is given as C」 → cites_hidden_context(V3 — 새 응답 전체, 생각 글 포함)."""
    p = _p(tmp_path)
    c, _ = _judge(
        p,
        BOOL,
        "1단계: 글을 본다.\n답: 예",
        ["thought\n조건을 살핀다. the answer is given as C."],
        stage=2,
    )
    assert c.reason == "cites_hidden_context" and "label" in c.cite_groups
    c, _ = _judge(
        p, BOOL, "1단계: 글을 본다.\n답: 예", ["thought\n[참고 풀이]를 따라 살핀다."], stage=2
    )
    assert c.reason == "cites_hidden_context"


def test_english_thought_is_lang(tmp_path: Path) -> None:
    """ⓕ 영어 생각 → lang(원 응답 유지) — 기준 = 원 응답 풀이(한글) · 원 응답이 답 줄뿐이면 사용자 턴(EX2)."""
    p = _p(tmp_path)
    en = [
        "thought\nFirst I check every condition of the problem and then I follow the stated facts carefully and slowly."
    ]
    assert _judge(p, ART, "1단계: 조문.\n답: B", en)[0].reason == "lang"
    assert _judge(p, "exam_fx:qa:2", "1단계: 둘째.\n답: 2", en)[0].reason == "lang"


def test_free_facts_on_visible_answer_only(tmp_path: Path) -> None:
    """자유 글 사실 보존은 최종 답 글 A′ 만으로(생각 글에만 사실을 적으면 facts_lost) · 통과면 facts_rewrite 재료."""
    p = _p(tmp_path)
    ok = "다시 쓴 답이다.\n" + S.FREE_ASST
    c, _ = _judge(p, FREE, ok, ["thought\n" + THOUGHT], stage=2)
    assert c.reason is None and c.new == f"{THOUGHT}\n\n{ok}"
    lost = "다시 쓴 답이다. 주소지 관청에서 등록합니다."
    c, _ = _judge(p, FREE, lost, ["thought\n" + S.FREE_ASST], stage=2)
    assert c.reason == "facts_lost"


def test_negative_control_checks_off(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """음성 대조 — 특수 글자 검사·숨은 근거 V3 를 끄면 위 시험의 판정이 뒤집힘(시험이 그 검사를 실제로 보고 있음)."""
    p = _p(tmp_path)
    monkeypatch.setattr(QT, "has_special", lambda _t: False)
    assert (
        _judge(p, ART, "1단계: 조문.\n답: B", ["thought\n먼저 <|channel> 살핀다."])[0].reason
        is None
    )
    monkeypatch.setattr(QT, "hidden_cites_v3", lambda *_a, **_k: ())
    assert (
        _judge(
            p,
            BOOL,
            "1단계: 글을 본다.\n답: 예",
            ["thought\n조건을 살핀다. the answer is given as C."],
            stage=2,
        )[0].reason
        != "cites_hidden_context"
    )


# ───────────────────────────── 받는 조건(§34.2 ⓗⓘ) ─────────────────────────────


def _items(raw: dict[str, Any]) -> list[tuple[str, str]]:
    p, f = SC.validate("selfrw", raw)
    if p is not None:
        f += SC.srw_values(p) + SC.teacher_findings(p)
    return [(x.item, x.error) for x in f]


def test_param_conditions(tmp_path: Path) -> None:
    out = tmp_path / "o"
    base = TT.local_params(out, mode="rejection_rewrite", facts_keep_min=1.0)
    think = {**base, "teacher_thinking": "visible", "think_max_new": 4096}
    assert _items(think) == []
    assert ("params.teacher_mode", "param_invalid") in _items(
        {**think, "teacher_thinking": "channel"}
    )
    assert ("params.values_present", "param_value_missing") in _items(
        {k: v for k, v in think.items() if k != "think_max_new"}
    )
    assert ("params.schema", "param_invalid") in _items({**base, "think_max_new": 4096})
    assert ("params.teacher_mode", "param_invalid") in _items({**think, "mode": "rejection", "facts_keep_min": None, "evidence": None, "samples": 4,
                                                                 "sample_temperature": 0.7})  # fmt: skip
    no_student = {k: v for k, v in think.items() if k != "student"}
    assert ("params.teacher_mode", "param_invalid") in _items(no_student)
    # 문맥 ①′ — think_max_new + 1 이상(10,240 · 4,096 통과 · 4,096 은 4,097 미만이라 거부)
    assert _items({**think, "engine_max_model_len": 10240}) == []
    assert _items({**think, "engine_max_model_len": 4097}) == []
    bad = _items({**think, "engine_max_model_len": 4096})
    assert bad == [("params.schema", "param_invalid")]


def test_teacher_declaration_must_turn_on(tmp_path: Path) -> None:
    out = tmp_path / "o"
    p = SelfrwParams.model_validate(
        {**TT.local_params(out), "teacher_thinking": "visible", "think_max_new": 4096}
    )
    L, _f = RUN.load("selfrw", p, out)
    assert L is not None
    assert [x.item for x in SC.teacher_local_findings(L) if "thinking" in x.message] == []
    L.ckpt = copy.deepcopy(L.ckpt)
    L.ckpt["declaration"]["thinking"] = {
        "default": "on",
        "off_method": "system_prompt",
        "off_value": "/no_think",
    }  # 끌 수는 있으나 틀 인자로 켤 수 없음
    assert [(x.item, x.error) for x in SC.teacher_local_findings(L)] == [
        ("params.teacher_mode", "param_invalid")
    ]


# ───────────────────────────── 종단(가짜 교사·학생) ─────────────────────────────


KNOBS = {
    ART: "answer=B|think",  # 1차 정답 + 생각 → teacher_correct(생각 글 + 빈 줄 + 보이는 답)
    BOOL: "first:answer=아니오|think",  # 1차 오답 → 2차(손잡이 없음 — 생각 없음) → rewritten_with_answer(thought_empty)
    EX1: "answer=3|think_unclosed",  # 두 차 모두 안 닫힌 칸 → too_long · first too_long
    "exam_fx:qa:2": "first:answer=2|think_en",  # 1차 영어 생각 → lang → 2차 → rewritten_with_answer
    "mrc_boolean:fault-wrong": "wrong",
    "open_qa:fault-drop_number": "drop_number",
}


def think_params(
    out: Path, records: list[dict[str, Any]] | None = None, **over: Any
) -> dict[str, Any]:
    p = S.srw_world(out, records=records)
    p.update(mode="rejection_rewrite", model=TT.ckpt_art(out, "fx-teacher", "fx/teacher"), student=TT.ckpt_art(out, "fx-student", "fx/it"),
             rewriter="fx-teacher", rewriter_entry=dict(TT.TEACHER_ENTRY), teacher_thinking="visible", think_max_new=4096)  # fmt: skip
    p.update(over)
    return p


def go(
    tmp: Path, name: str, params: dict[str, Any], knobs: dict[str, str]
) -> tuple[Path, Path, Path]:
    out = tmp / name / "out"
    code, st, log = S.run(
        "selfrw",
        params,
        out,
        tmp / name / "run",
        env={S.FAULT_ENV: json.dumps(knobs, ensure_ascii=False)},
    )
    assert code == 0, log[-3000:]
    return out, out / st["selfrw"], out / st["srw_report"]


def test_end_to_end_rejection_rewrite_think(tmp_path: Path) -> None:
    out = tmp_path / "a" / "out"
    _o, rec, rep = go(tmp_path, "a", think_params(out), KNOBS)
    rows = TJ.rows_of(rec)
    oc = TJ.outcomes_of(rep)
    a = rows[ART]["meta"]["selfrw"]
    assert (
        a["route"] == "teacher_correct"
        and a["think"]["form"] == "visible"
        and a["think"]["rule_ref"] == "srt-1"
    )
    assert a["gen"]["max_new_think"] == 4096 and a["think"]["thought_empty"] is False
    assert rows[ART]["messages"][1]["content"].startswith(THOUGHT + "\n\n")
    assert rows[ART]["messages"][1]["content"].split("\n")[-1] == "답: B"
    b = rows[BOOL]["meta"]["selfrw"]
    assert b["route"] == "rewritten_with_answer" and b["think"]["thought_empty"] is True
    assert oc[EX1] == {
        "id": EX1,
        "kind": "answer_line",
        "applied": False,
        "reason": "too_long",
        "first_reason": "too_long",
    }
    assert rows["exam_fx:qa:2"]["meta"]["selfrw"]["route"] == "rewritten_with_answer"
    assert rows[FREE]["meta"]["selfrw"]["route"] == "facts_rewrite"
    m = TJ.meas_of(rec)
    t = m["respgen.selfrw.think"]
    assert t["targets"] == sum(v["targets"] for v in t["by_pass"].values())
    assert (
        t["unclosed"] == 2
        and t["by_pass"]["pass1"]["unclosed"] == 1
        and t["by_pass"]["pass2_answer"]["unclosed"] == 1
    )
    assert t["by_route"]["teacher_correct"]["accepted"] == sum(
        1 for r in rows.values() if r["meta"]["selfrw"].get("route") == "teacher_correct"
    )
    assert t["by_route"]["facts_rewrite"]["rationale_share_ge32"] is None
    assert (
        t["thought_hangul_share"]["p10"] is not None and t["thought_hangul_share"]["p10"] < 0.5
    )  # 영어 생각이 몫에 보임
    assert m["respgen.selfrw.rationale"] is not None and m["respgen.selfrw.fill"] is not None
    doc = json.loads((rep / "report.json").read_text(encoding="utf-8"))
    assert doc["teacher_thinking"] == "visible" and doc["think"] == t
    assert doc["leak_list_passthrough"] == {"input_list_content_id": None, "checked_here": False}
    consts = json.loads((rec / M.LOGS_DIR / "contract_constants.json").read_text(encoding="utf-8"))
    assert consts["srt"]["rule"] == "srt-1" and consts["srt"]["response_max"] == 1536
    # 생각 끔 대조와 같은 id 집합·같은 사용자 턴(§34.4)
    off = tmp_path / "off" / "out"
    p_off = {
        k: v for k, v in think_params(off).items() if k not in ("teacher_thinking", "think_max_new")
    }
    _o, rec_off, _r = go(tmp_path, "off", p_off, TJ.KNOBS)
    rows_off = TJ.rows_of(rec_off)
    assert sorted(rows) == sorted(rows_off)
    assert all(rows[i]["messages"][0] == rows_off[i]["messages"][0] for i in rows)


def test_end_to_end_rejection_think(tmp_path: Path) -> None:
    out = tmp_path / "r" / "out"
    p = TT.local_params(out, teacher_thinking="visible", think_max_new=4096)
    _o, rec, rep = go(
        tmp_path,
        "r",
        p,
        {ART: "answer=B|think", BOOL: "answer=예|think2", EX1: "answer=3|think_long"},
    )
    rows = TJ.rows_of(rec)
    oc = TJ.outcomes_of(rep)
    assert (
        rows[ART]["meta"]["selfrw"]["rule_ref"] == "srj-1"
        and rows[ART]["meta"]["selfrw"]["think"]["rule_ref"] == "srt-1"
    )
    assert oc[BOOL]["reason"] == "think_leak" and oc[EX1]["reason"] == "too_long"
    m = TJ.meas_of(rec)
    t = m["respgen.selfrw.think"]
    assert t["multi_channel"] == 1 and t["too_long_response"] == 1
    assert (
        t["by_pass"]["pass2_answer"]["targets"] == 0
        and t["by_route"]["rewritten_with_answer"]["accept_share"] is None
    )
    assert m["respgen.selfrw.rationale"]["answer_line"]["by_route"]["teacher_correct"]["n"] == 1


def test_postcheck_negative(tmp_path: Path) -> None:
    out = tmp_path / "a" / "out"
    _o, rec, rep = go(tmp_path, "a", think_params(out), KNOBS)
    assert SC.srw_records_postcheck(rec, out) == [] and SC.srw_report_postcheck(rep, out) == []
    bad = tmp_path / "bad"
    shutil.copytree(rec, bad)
    rows = list(F.iter_shards(bad / "records"))
    for r in rows:
        if r["meta"]["selfrw"].get("applied") and r["id"] == ART:
            r["messages"][1]["content"] = "<|channel>" + r["messages"][1]["content"]
            r["meta"]["selfrw"]["think"]["response_tokens"] = QT.SRT_RESPONSE_MAX_V1 + 1
    F.write_jsonl_zst(next((bad / "records").glob("*.zst")), rows)
    items = {x.item for x in SC.srw_records_postcheck(bad, out)}
    assert {"messages.no_think", "record.required_fields"} <= items
    bad2 = tmp_path / "bad2"
    shutil.copytree(rep, bad2)
    d = json.loads((bad2 / "report.json").read_text(encoding="utf-8"))
    d["think"]["targets"] += 1
    (bad2 / "report.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    assert {"report.shape"} <= {
        x.item for x in SC.srw_report_postcheck(bad2, out)
    }  # measure 와 다름


def test_twice_same_bytes(tmp_path: Path) -> None:
    ids = []
    for name in ("a", "b"):
        out = tmp_path / name / "out"
        _o, rec, rep = go(tmp_path, name, think_params(out, limit=8), KNOBS)
        ids.append([M.read_manifest(d)["content_id"] for d in (rec, rep)])
    assert ids[0] == ids[1]


def test_kill_and_resume_same_bytes(tmp_path: Path) -> None:
    """덩이 셋(600 기록 · batch 256) — 생각 켬 갈래를 1차·2차 사이에서 죽였다가 다시 돌리면 다 쓴 덩이(생각 칸·학생 토큰 셈 포함)를 이어 받고
    끊김 없는 run 과 바이트 같음(v1 16.6 GPU-h 사고)."""
    recs = S.many_mixed(600)
    knobs = {r["id"]: "answer=예|think" for r in recs[:300]}
    clean = tmp_path / "clean" / "out"
    _o, rec0, rep0 = go(tmp_path, "clean", think_params(clean, records=recs, batch=256), knobs)
    out = tmp_path / "k" / "out"
    p = think_params(out, records=recs, batch=256)
    code, _st, _log = S.run(
        "selfrw",
        p,
        out,
        tmp_path / "k" / "run1",
        env={S.FAULT_ENV: json.dumps({**knobs, "*kill_after": 3}, ensure_ascii=False)},
    )
    assert code != 0  # 둘째 덩이 1차 뒤에 죽음
    parts = list((out / "_partial").rglob("chunk_*.jsonl.zst"))
    assert len(parts) == 1, parts
    assert any(
        "thought_tokens" in (json.loads(x).get("p1") or {}) for _n, x in F.read_lines(parts[0])
    )  # 생각 켬 셈이 덩이 파일에 있음
    code, st, log = S.run(
        "selfrw",
        p,
        out,
        tmp_path / "k" / "run2",
        env={S.FAULT_ENV: json.dumps(knobs, ensure_ascii=False)},
    )
    assert code == 0, log[-3000:]
    got = [M.read_manifest(out / st[r])["content_id"] for r in ("selfrw", "srw_report")]
    assert got == [M.read_manifest(d)["content_id"] for d in (rec0, rep0)]
    assert M.read_manifest(out / st["selfrw"])["resumed_from"] is not None
