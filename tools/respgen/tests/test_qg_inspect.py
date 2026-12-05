# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: E501, PLR2004 — 지어낸 글이 긴 줄 · 손으로 센 기대값
"""판 5 `inspect-sheet`·`inspect-import`(respgen.md §35.26 — 구현 회차 R-qg-insp) 구현자 최소 시험. 계약 오라클·음성 대조 확장은 test-engineer 몫.

표본 수 규칙(층 최소·전수 문턱·사유 최소 1·부동소수 올림) · 층 셋 + SFT 풀이 층 · 시트에 싣지 않는 탈락(차단·대조 불가·지문 적중·질문 글 없음) ·
결정성 · 세션 배정(≤ 6 · 반복 ≠ 첫 세션 · 풀이 세션 분리) · 맹검(지시서에 원 id·검증 처분·꼬리표·생성·검증 모델 이름 없음 — 음성 대조) ·
반입 결측(인용 없음·입력에 없는 인용·라벨 밖·200자 초과·undecided)·거부(세션 7 문항·배정 밖 번호·닫힌 목록 밖 축·같은 세션 둘) ·
지표 오라클(가중 정밀도·재현율·κ — 손 셈 · 반복 판독은 자기 일치에만 · 품질 판정이 아닌 탈락·생성 단계 탈락은 혼동행렬 밖 · SFT 풀이 축은 qanswer 품질로) ·
종단(가짜 엔진 qgen → 가짜 끝점 qverify → 시트 → 가짜 판정 파일 → 반입 · 사후 검사 · 음성 대조) · 운영 소비 역할 없음.
"""

from __future__ import annotations

import json
import shutil
import tomllib
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest
import qg_compat_golden as QCG
import qverify_fx as V
import self_fx as SX
from pmodel_respgen import _frame as F
from pmodel_respgen import insp as I
from pmodel_respgen import insprun as R
from pmodel_respgen import qvleak as LK
from pmodel_respgen import qvprompt as QP
from pmodel_respgen._vendor import manifest as M

ROOT = Path(__file__).resolve().parents[3]
SRC = Path(__file__).resolve().parents[1] / "src"
#: R-qg-insp 직전 respgen 소스(git archive 4c5a698 — HEAD d5de2cd 의 tools/respgen/src 와 같음)의 qgen·qverify·qanswer content_id — 재현:
#: python tools/respgen/tests/qg_compat_golden.py <archive>/tools/respgen/src <작업 폴더> <결과 json>(2026-12-05 직전 소스·새 소스 두 번 재어 같음)
QG_GOLDEN = {
    "cpt": {"qg_report": "merkle:sha256:36cde7f84ca5ecb5571b687aaa1b9a3242e372881d6f2f73c24e8bafdf3b06e9",
            "qgen": "merkle:sha256:d56c149877137f8b4da1151eabf87adbbec87366cbf4fe88b002f02474829c5f",
            "qv_report": "merkle:sha256:0f69f89da7c32e203130d78c5c2d928ae5bf957e078ffd7ea8250bf8c381531f",
            "qverify": "merkle:sha256:3dccb4a8a24fa41dbb51ed48b80c02e3c707d5b550ab48a87a14756721302770"},
    "sft": {"qa_report": "merkle:sha256:af02c3dfeadb54071bcedee6a92c1a9094d7c7750f929e229b20698899bb5b8b",
            "qanswer": "merkle:sha256:9f411dc8a7b5cdaa44596120e50f857e208ab7deada03c1f135ef33c85afdbb3",
            "qg_report": "merkle:sha256:9e8968289592dc4b74c1f6797f81e70926231df7a0b2ed5992160d2cd021e51e",
            "qgen": "merkle:sha256:c0b1632fd8922798c95be8c12d7f5bca6adab04f34c4dca5f1cf5478aa225887",
            "qv_report": "merkle:sha256:cf6f58e3ef20e6d16f29e5a4e32c8b3a3574e6767c1c7818afc600ee69c1d8b3",
            "qverify": "merkle:sha256:00d508dd87b6ae230130fad89943e2f8ea94e689255ae050c43e5af761e2a0c6"},
}  # fmt: skip
CHUNK = "가상 근무 규정 본문이다. 제3조 신고 기한은 7일로 한다. 제4조 담당관은 기록을 보존하여야 한다. 제5조 보존 기간은 3년으로 한다."


@pytest.fixture(autouse=True)
def _fake_ndb(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(LK.FAKE_NDB_ENV, "1")


# ───────────────────────────── 합성 재료(순수 함수용) ─────────────────────────────


def _cand(i: int, *, src: str = "law", form: str = "value_q", status: str = "candidate", reason: str | None = None,
          q: str | None = None, mode: str = "cpt") -> dict[str, Any]:  # fmt: skip
    cid = f"qg:{mode}:{form}:ch1@{i}-{i + 1}~0"
    r: dict[str, Any] = {
        "id": cid, "mode": mode, "slot_id": cid[:-2], "form": form, "key_kind": "code", "fact_id": f"ch1#f{i:02d}",
        "unit": {"chunk_id": "ch1", "chunk_sha256": "0" * 64, "source": src, "source_doc_id": "d1", "unit_key": "제3조"},
        "question": f"가상 근무 규정에서 항목 {i} 의 신고 기한은 며칠입니까?" if q is None else q,
        "answer": {"text": "7일", "start": 20, "end": 22, "sentence": {"text": "제3조 신고 기한은 7일로 한다.", "start": 14, "end": 32}},
        "evidence_attached": [], "tags": [], "checks": {}, "status": status,
    }  # fmt: skip
    if reason:
        r["reason"] = reason
    return r


def _rec(c: dict[str, Any], *, blind: bool = True, outcome: str = "pass") -> dict[str, Any]:
    mode = c["mode"]
    user, asst = (
        (QP.cpt_visible(c), QP.cpt_answer(c))
        if mode == "cpt"
        else (QP.user_turn(c), QP.answer_line(c))
    )
    return {"id": c["id"], "messages": [{"role": "user", "content": user}, {"role": "assistant", "content": asst}],
            "meta": {"qgen": {"verify": {"blind": [{"seed": 11, "answer": "7일", "match": blind}], "axes": {"scope_narrow": False, "modality_same": True},
                                         "outcome": outcome}}}}  # fmt: skip


def _inputs(
    *, mode: str = "cpt", n_acc: int = 12, seed: int = 7, answers: bool = False
) -> I.SheetInputs:
    acc = [_cand(i, src="law" if i % 2 else "admrul", mode=mode) for i in range(n_acc)]
    vd = [_cand(100 + i, mode=mode) for i in range(14)]
    reasons = (
        ["dedup"] * 8
        + ["blind_mismatch"] * 2
        + ["blocklist", "unscannable", "uniqueness_failed", "dedup"]
    )
    gen = [
        _cand(200 + i, status="dropped", reason="qg.no_new_entities", mode=mode) for i in range(23)
    ]
    gen += [_cand(300, status="dropped", reason="qg.form_parse", q="", mode=mode)]
    gen += [
        _cand(
            301, status="dropped", reason="qg.self_contained", q="누출 시험 문항 질문 글", mode=mode
        )
    ]
    gen += [
        _cand(302 + i, status="dropped", reason="qg.modality_kept", mode=mode) for i in range(3)
    ]
    cands = acc + vd + gen
    outcomes = [{"id": c["id"], "status": "pass", "tags": []} for c in acc] + [
        {"id": c["id"], "status": "dropped", "reason": rs, "tags": []}
        for c, rs in zip(vd, reasons, strict=True)
    ]
    ans = None
    if answers:
        ans = []
        for k, c in enumerate(acc):
            rec = _rec(c)
            rec["messages"][-1]["content"] = "제3조에 따르면 신고 기한은 7일이다.\n답: 7일"
            rec["meta"]["qgen"]["answer"] = {
                "route": "teacher_correct" if k % 2 else "rewritten_with_answer"
            }
            ans.append(rec)
    return I.SheetInputs(
        mode=mode, seed=seed, accepted_share=0.2, dropped_share=0.1, min_per_stratum=5, repeat_share=0.3, strata_by="source",
        records=[_rec(c) for c in acc], outcomes=outcomes, cands=cands, chunks={"ch1": CHUNK}, evidence={}, answers=ans,
        leak_hit=lambda q, _o: ("exact", "sealed_418") if "누출" in q else None, compare_text=lambda q, o: (q, tuple(o)) if q.strip() else None,
    )  # fmt: skip


# ───────────────────────────── 표본 수 규칙 ─────────────────────────────


def test_counts_floor_census_and_float_ceil() -> None:
    """층 ⓐ: ≤ 5 전수 · 최소 5 · ⌈0.2 × n⌉ · 사유층: ≤ 5 전수(〔005443Z ④〕) · 최소 1 · 부동소수 올림 함정(0.2 × 15 = 3.0000000000000004)."""
    assert [I.n_kept_layer(n, 0.2, 5) for n in (3, 5, 6, 21, 30, 42)] == [3, 5, 5, 5, 6, 9]
    assert I.n_kept_layer(15, 0.2, 1) == 3  # 부동소수 곱이면 4
    assert [I.n_dropped_layer(n, 0.1, 5) for n in (1, 4, 5, 6, 15, 32, 46)] == [1, 4, 5, 1, 2, 4, 5]
    assert [I.n_repeat(n, 0.3) for n in (0, 4, 10, 20, 42)] == [0, 4, 6, 6, 13]
    assert [len(x) for x in I.split_sessions([str(i) for i in range(13)])] == [5, 4, 4]
    assert [len(x) for x in I.split_sessions([str(i) for i in range(42)])] == [6] * 7


def test_sheet_layers_exclusions_and_determinism() -> None:
    """층 셋(ⓐ 통과 · ⓑ 검증 탈락 · ⓒ 생성 단계 탈락)·모집단/추출 수 보존 · 차단·대조 불가·지문 적중·질문 글 없음은 시트 밖(수만) · 결정성."""
    a = I.build_sheet(_inputs())
    assert I.canon(a) == I.canon(I.build_sheet(_inputs()))
    assert I.canon(a) != I.canon(I.build_sheet(_inputs(seed=8)))  # 씨앗이 다르면 다른 표본·번호
    sh = a["sheet"]
    st = sh["strata"]
    assert st["a|admrul"] == {"layer": "a", "population": 6, "drawn": 5, "confusion": True}
    assert st["a|law"]["population"] == 6 and st["a|law"]["drawn"] == 5
    assert st["b|dedup"] == {
        "layer": "b",
        "population": 9,
        "drawn": 1,
        "confusion": False,
        "reason": "dedup",
    }  # 품질 판정이 아닌 탈락 — 뽑되 혼동행렬 밖
    assert (
        st["b|blind_mismatch"]["drawn"] == 2 and st["b|blind_mismatch"]["confusion"] is True
    )  # 사유 크기 ≤ 5 → 전수
    assert st["b|uniqueness_failed"]["drawn"] == 1
    assert "b|blocklist" not in st and "b|unscannable" not in st
    assert sh["not_sampled"]["verify_dropped"] == {"blocklist": 1, "unscannable": 1}
    assert st["c|qg.no_new_entities"] == {
        "layer": "c",
        "population": 23,
        "drawn": 3,
        "confusion": False,
        "reason": "qg.no_new_entities",
    }
    assert (
        st["c|qg.modality_kept"]["drawn"] == 3
        and "c|qg.self_contained" not in st
        and "c|qg.form_parse" not in st
    )
    assert sh["not_sampled"]["gen_dropped"] == {"leak_exact": 1, "qg.form_parse": 1}
    for sk, v in st.items():
        assert v["drawn"] == sum(1 for x in sh["items"] if x["stratum"] == sk)
    assert (
        sh["counts"]["sampled"] == len(a["key"]["items"]) == 20
        and sh["counts"]["repeat_reads"] == 6
    )


def test_sessions_cap_repeat_other_session_and_sft_split() -> None:
    """세션당 ≤ 6 · 반복 판독은 첫 판독과 다른 세션 · SFT 는 풀이 없는 세션(qverify 통과)과 qanswer 풀이 세션을 가름(〔005443Z ③〕)."""
    b = I.build_sheet(_inputs(mode="sft", answers=True))
    sh = b["sheet"]
    first = {i: s["session"] for s in sh["sessions"] if s["read"] == "first" for i in s["items"]}
    for s in sh["sessions"]:
        assert len(s["items"]) <= I.SESSION_MAX_V1
        if s["read"] == "repeat":
            assert all(first[i] != s["session"] for i in s["items"])
    kinds = {x["insp_id"]: x["kind"] for x in sh["items"]}
    assert {kinds[i] for s in sh["sessions"] for i in s["items"] if s["kind"] == "verify"} == {
        "verify"
    }
    assert {kinds[i] for s in sh["sessions"] for i in s["items"] if s["kind"] == "rationale"} == {
        "rationale"
    }
    assert sh["axes"]["verify"]["judged"] == list(
        I.QG_INSPECT_AXES_V1["common"] + I.QG_INSPECT_AXES_V1["sft_rl"]
    )
    assert "rationale_grounded" in sh["axes"]["rationale"]["judged"]
    for name, text in b["sessions"].items():
        s = next(x for x in sh["sessions"] if x["session"] == name)
        assert ("rationale_grounded" in text) == (s["kind"] == "rationale")
    rat = [x for x in b["inputs"] if x["kind"] == "rationale"]
    assert rat and all("제3조에 따르면" in x["rendered"] for x in rat)
    assert all("제3조에 따르면" not in x["rendered"] for x in b["inputs"] if x["kind"] == "verify")


def test_brief_blind_no_hidden_fields() -> None:
    """지시서·보이는 칸에 원 id·자리·사실 id·검증 처분·꼬리표가 없음(음성 대조: 원 id 를 하나 심으면 잡힘)."""
    b = I.build_sheet(_inputs())
    texts = list(b["sessions"].values()) + [I.canon(x) for x in b["inputs"]]
    for k in b["key"]["items"]:
        assert not any(k["id"] in t for t in texts)
    for tok in (
        "pass_split",
        "blind_mismatch",
        "dedup",
        "uniqueness_failed",
        "qg.no_new_entities",
        "outcome",
        "verifier",
    ):
        assert not any(tok in t for t in texts), tok
    assert all(
        x.keys() == {"insp_id", "kind", "mode", "form", "rendered", "answer", "evidence"}
        for x in b["inputs"]
    )
    assert all(
        set(x) == {"insp_id", "kind", "stratum"} for x in b["sheet"]["items"]
    )  # sheet.json 항목에 원 id 없음
    # 음성 대조 — 같은 검사를 심은 글에 돌림
    hit = b["key"]["items"][0]["id"]
    bad = dict(b["sessions"])
    first = sorted(bad)[0]
    bad[first] += f"\n{hit}\n"
    assert any(hit in t for t in bad.values())


# ───────────────────────────── 반입 대조 ─────────────────────────────

SHOWN = {"rendered": "물음: 신고 기한은?\n답: 7일", "answer": "7일", "evidence": CHUNK}


def _ax(
    axis: str,
    label: str = "pass",
    quote: str = "신고 기한은 7일로 한다",
    reason: str = "원문과 같다",
) -> dict[str, Any]:
    return {"axis": axis, "label": label, "quote": quote, "reason": reason}


def test_judge_item_missing_kinds() -> None:
    judged, ro = I.axes_for("cpt", "verify")
    rows = [_ax(a) for a in (*judged, *ro)]
    ok = I.judge_item({"axes": rows}, judged, ro, SHOWN)
    assert ok["result"] == "pass" and ok["axes"]["grounded"]["quote_at"] == {
        "field": "evidence",
        "start": CHUNK.index("신고 기한은"),
        "end": CHUNK.index("7일로") + 6,
    }
    cases = {
        "no_quote": (_ax("grounded", quote=""), "quote_missing"),
        "not_in_input": (_ax("grounded", quote="신고 기한은 10일로 한다"), "quote_missing"),
        "one_char": (_ax("grounded", quote="7"), "quote_missing"),
        "label_out": (_ax("grounded", label="maybe"), "format"),
        "long_reason": (_ax("grounded", reason="가" * 201), "format"),
        "undecided": (_ax("grounded", label="undecided", quote=""), "undecided"),
    }
    for name, (row, want) in cases.items():
        got = I.judge_item({"axes": [row, *rows[1:]]}, judged, ro, SHOWN)
        assert got["axes"]["grounded"]["missing"] == want, name
        assert got["axes"]["grounded"]["label"] is None and got["result"] == "undecided", name
    gone = I.judge_item({"axes": rows[1:]}, judged, ro, SHOWN)  # 축 빠짐 = 형식
    assert gone["axes"]["grounded"]["missing"] == "format"
    twice = I.judge_item({"axes": [rows[0], *rows]}, judged, ro, SHOWN)  # 축 두 번 = 형식
    assert twice["axes"]["grounded"]["missing"] == "format"
    na = I.judge_item(
        {"axes": [_ax("grounded", label="n_a", quote=""), *rows[1:]]}, judged, ro, SHOWN
    )
    assert na["result"] == "pass"  # n_a 는 결측도 불합격도 아님
    fail = I.judge_item(
        {
            "axes": [
                _ax("scope_kept", label="fail"),
                *[r for r in rows if r["axis"] != "scope_kept"],
            ]
        },
        judged,
        ro,
        SHOWN,
    )
    assert fail["result"] == "fail"
    ro_fail = I.judge_item(
        {"axes": [_ax("easy_risk", label="fail"), *[r for r in rows if r["axis"] != "easy_risk"]]},
        judged,
        ro,
        SHOWN,
    )
    assert ro_fail["result"] == "pass"  # 보고만 축은 합격 판정에 넣지 않음


def _sheet_for_admit() -> dict[str, Any]:
    return {"axes": {"verify": {"judged": list(I.axes_for("cpt", "verify")[0]), "report_only": list(I.QG_INSPECT_AXES_V1["report_only"])}},
            "sessions": [{"session": "s001", "kind": "verify", "read": "first", "items": [f"i{n:03d}" for n in range(1, 7)]},
                         {"session": "s002", "kind": "verify", "read": "repeat", "items": ["i001"]}]}  # fmt: skip


def _doc(
    sid: str, read: str, ids: list[str], axes: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    return {
        "items": [
            {"insp_id": i, "session": sid, "read": read, "axes": axes or [_ax("grounded")]}
            for i in ids
        ]
    }


def test_admit_rejects() -> None:
    """거부: 세션 7 문항 · 배정 밖 번호(남음) · 닫힌 목록 밖 축 · 같은 세션 둘 · 시트에 없는 판독 — 빠짐은 거부 아님(미검토)."""
    sh = _sheet_for_admit()
    ids6 = [f"i{n:03d}" for n in range(1, 7)]
    assert (
        I.admit([("a.json", _doc("s001", "first", ids6[:3]))], sh) == []
    )  # 빠짐 = 받음(미검토로 셈)
    seven = I.admit([("a.json", _doc("s001", "first", [*ids6, "i007"]))], sh)
    assert any(x.startswith("[insp.session_size]") for x in seven) and any(
        "남음" in x for x in seven
    )
    assert any(
        x.startswith("[insp.ids_match]")
        for x in I.admit([("a.json", _doc("s001", "first", ["i009"]))], sh)
    )
    assert any(
        x.startswith("[insp.axes_closed]")
        for x in I.admit([("a.json", _doc("s001", "first", ["i001"], [_ax("exam_form")]))], sh)
    )
    two = I.admit(
        [("a.json", _doc("s001", "first", ["i001"])), ("b.json", _doc("s001", "first", ["i002"]))],
        sh,
    )
    assert any("둘" in x for x in two)
    assert any(
        x.startswith("[insp.ids_match]")
        for x in I.admit([("a.json", _doc("s002", "first", ["i001"]))], sh)
    )
    with pytest.raises(I.JudgementError):
        I.parse_file("판정을 마쳤습니다 — 표는 아래")
    assert (
        I.parse_file("```json\n" + json.dumps(_doc("s001", "first", ["i001"])) + "\n```")["items"][
            0
        ]["insp_id"]
        == "i001"
    )


# ───────────────────────────── 지표 오라클 ─────────────────────────────


def _rd(result: str, label: str | None = None) -> dict[str, Any]:
    lab = label or ("pass" if result == "pass" else "fail")
    axes = {a: {"label": "pass", "missing": None, "quote_at": None} for a in I.ALL_AXES}
    for a in ("grounded", "scope_kept"):
        axes[a] = {"label": lab, "missing": None, "quote_at": None}
    return {"axes": axes, "result": result, "reason": {}}


def _oracle_sheet(mode: str = "cpt") -> tuple[dict[str, Any], dict[str, Any]]:
    strata = {"a|law": {"layer": "a", "population": 10, "drawn": 2, "confusion": True},
              "b|blind_mismatch": {"layer": "b", "population": 3, "drawn": 1, "confusion": True, "reason": "blind_mismatch"},
              "b|dedup": {"layer": "b", "population": 8, "drawn": 1, "confusion": False, "reason": "dedup"},
              "c|qg.x": {"layer": "c", "population": 20, "drawn": 2, "confusion": False, "reason": "qg.x"},
              "r|law": {"layer": "r", "population": 4, "drawn": 1, "confusion": False}}  # fmt: skip
    acc = I.verifier_of_record(
        {
            "meta": {
                "qgen": {
                    "verify": {
                        "blind": [{"match": True}],
                        "axes": {"scope_narrow": False, "modality_same": True},
                        "outcome": "pass",
                    }
                }
            }
        }
    )
    key = {"items": [
        {"insp_id": "i001", "id": "x1", "kind": "verify", "layer": "a", "stratum": "a|law", "confusion": True, "verifier": acc, "route": None},
        {"insp_id": "i002", "id": "x2", "kind": "verify", "layer": "a", "stratum": "a|law", "confusion": True, "verifier": acc, "route": None},
        {"insp_id": "i003", "id": "x3", "kind": "verify", "layer": "b", "stratum": "b|blind_mismatch", "confusion": True,
         "verifier": I.verifier_of_drop("blind_mismatch", "value_q", mode), "route": None},
        {"insp_id": "i004", "id": "x4", "kind": "verify", "layer": "b", "stratum": "b|dedup", "confusion": False,
         "verifier": I.verifier_of_drop("dedup", "value_q", mode), "route": None},
        {"insp_id": "i005", "id": "x5", "kind": "verify", "layer": "c", "stratum": "c|qg.x", "confusion": False, "verifier": None, "route": None},
        {"insp_id": "i006", "id": "x6", "kind": "verify", "layer": "c", "stratum": "c|qg.x", "confusion": False, "verifier": None, "route": None},
        {"insp_id": "i007", "id": "x1", "kind": "rationale", "layer": "r", "stratum": "r|law", "confusion": False, "verifier": None, "route": "teacher_correct"},
    ]}  # fmt: skip
    sessions = [{"session": "s001", "kind": "verify", "read": "first", "items": ["i001", "i002", "i003", "i004", "i005", "i006"]},
                {"session": "s002", "kind": "verify", "read": "repeat", "items": ["i001", "i002"]},
                {"session": "s003", "kind": "rationale", "read": "first", "items": ["i007"]}]  # fmt: skip
    return {"strata": strata, "sessions": sessions, "mode": mode}, key


def test_metrics_oracle_weighted_first_read_only() -> None:
    """손 셈: 가중 = 층 모집단 ÷ 추출 수(a 5 · b 3) · 첫 판독만 · 반복은 자기 일치에만 · dedup·생성 단계 탈락·풀이 층은 혼동행렬 밖."""
    sh, key = _oracle_sheet()
    reads = {("i001", "first"): _rd("pass"), ("i002", "first"): _rd("fail"), ("i003", "first"): _rd("fail"), ("i004", "first"): _rd("pass"),
             ("i005", "first"): _rd("pass"), ("i006", "first"): _rd("fail"),
             ("i001", "repeat"): _rd("pass"), ("i002", "repeat"): _rd("pass")}  # fmt: skip
    m = I.metrics(sh, key, reads)
    w, s = m["vs_verifier"]["weighted"], m["vs_verifier"]["sample"]
    # 가중: 결함 잡음 3(i003) · 결함 통과 5(i002 — 과잉 통과) · 정상 통과 5(i001) · 정상 잡음 0
    assert w["cells"] == {
        "defect_flagged": 3.0,
        "ok_flagged": 0.0,
        "defect_passed": 5.0,
        "ok_passed": 5.0,
    }
    assert (
        w["precision"] == 1.0
        and w["recall"] == 0.375
        and w["over_pass"] == 5.0
        and w["over_hold"] == 0.0
    )
    assert w["kappa"] == round(float(Fraction(30, 95)), 6)
    assert s["cells"] == {
        "defect_flagged": 1.0,
        "ok_flagged": 0.0,
        "defect_passed": 1.0,
        "ok_passed": 1.0,
    }
    assert s["recall"] == 0.5 and s["kappa"] == 0.4 and s["n"] == 3
    assert m["vs_verifier"]["population"] == {
        "items": 3,
        "decided": 3,
        "undecided": 0,
        "unreviewed": 0,
    }  # i004(dedup)·i005·i006·i007 밖
    gb = m["vs_verifier"]["by_axis"]["grounded"]  # inspector grounded ↔ gpt-oss 맹검 일치
    assert gb["verifier_check"] == "blind" and gb["weighted"]["cells"] == w["cells"]
    assert m["self_agreement"]["overall"] == {"n": 2, "agree": 1, "share": 0.5}
    assert (
        m["interpretation"]["overall"]["use"] == "report_only"
        and m["interpretation"]["overall"]["cause_analysis"] is True
    )
    assert m["gen_filter"]["wrong_drop"] == {"weighted": 0.5, "sample": 0.5, "scope_population": 20}
    assert m["non_quality"]["by_reason"]["b|dedup"]["pass"] == 1
    assert m["counts"]["unreviewed"] == {"first": 1, "repeat": 0}  # i007 판정 없음
    # 반복 판독을 바꿔도 혼동행렬은 그대로(첫 판독만)
    reads[("i002", "repeat")] = _rd("fail")
    m2 = I.metrics(sh, key, reads)
    assert m2["vs_verifier"] == m["vs_verifier"] and m2["self_agreement"]["overall"]["share"] == 1.0


def test_sft_rationale_axis_not_verifier_overpass() -> None:
    """SFT rationale_grounded 불합격은 qverify 과잉 통과로 세지 않고 qanswer 품질(경로별)로(〔005219Z ②〕)."""
    sh, key = _oracle_sheet("sft")
    bad = _rd("pass")
    bad["axes"]["rationale_grounded"] = {"label": "fail", "missing": None, "quote_at": None}
    bad["result"] = "fail"
    reads = {
        ("i001", "first"): _rd("pass"),
        ("i002", "first"): _rd("pass"),
        ("i003", "first"): _rd("fail"),
        ("i007", "first"): bad,
    }
    m = I.metrics(sh, key, reads)
    assert (
        m["vs_verifier"]["sample"]["over_pass"] == 0.0
        and m["vs_verifier"]["population"]["items"] == 3
    )
    assert m["qanswer_quality"] == {
        "teacher_correct": {
            "judged": 1,
            "fail": 1,
            "missing": 0,
            "fail_share": 1.0,
            "fail_share_weighted": 1.0,
        }
    }


# ───────────────────────────── 종단(하위 프로세스) ─────────────────────────────


def _world(tmp: Path) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    """가짜 엔진 qgen(CPT) → 가짜 끝점 qverify(맹검 어긋남 하나 심음) → 시트 파라미터."""
    out, qp, qg = V.qgen_out(tmp, "w", mode="cpt")
    p = V.world(out, qp, qg, mode="cpt")
    info = V.info_of(qg)
    with V.FakeVerifier(info) as srv:
        vis = sorted(info)[0]
        srv.plan[("blind", vis, None)] = V.wrong_of(info[vis])
        code, st, log = V.run(p, out, tmp / "w" / "qv", env=V.env(srv.port))
    assert code == 0, log[-3000:]
    rp = {
        "ref": "art://respgen/rep",
        "content_id": M.read_manifest(out / st["qv_report"])["content_id"],
        "path": "<output>/" + st["qv_report"],
    }
    tg = {
        "ref": "art://respgen/qv",
        "content_id": M.read_manifest(out / st["qverify"])["content_id"],
        "path": "<output>/" + st["qverify"],
    }
    sp = {"target": tg, "verify_report": rp, "cands": p["cands"], "chunks": p["chunks"], "leak_list": p["leak_list"], "insp_seed": 3,
          "accepted_share": 0.2, "dropped_share": 0.1, "min_per_stratum": 5, "repeat_share": 0.3, "strata_by": "source"}  # fmt: skip
    return out, sp, p


def _answer_all(sdir: Path, jdir: Path, *, flip: str | None = None) -> list[dict[str, str]]:
    """세션마다 가짜 판정 파일 — 축마다 판정용 근거 원문 앞 12자를 인용해 pass(보고만 축 포함). flip = 그 숨긴 번호의 scope_kept 를 fail."""
    sh = json.loads((sdir / "sheet.json").read_text())
    inputs = {r["insp_id"]: r for r in F.iter_shards(sdir / "inputs")}
    jdir.mkdir(parents=True, exist_ok=True)
    files = []
    for s in sh["sessions"]:
        ax = sh["axes"][s["kind"]]
        items = []
        for i in s["items"]:
            q = inputs[i]["evidence"][:12]
            rows = [{"axis": a, "label": "fail" if (i == flip and a == "scope_kept") else "pass", "quote": q, "reason": "원문 문언과 같다"}
                    for a in ax["judged"] + ax["report_only"]]  # fmt: skip
            items.append({"insp_id": i, "session": s["session"], "read": s["read"], "axes": rows})
        fp = jdir / f"{s['session']}.json"
        fp.write_text(json.dumps({"items": items}, ensure_ascii=False), encoding="utf-8")
        files.append(
            {
                "path": fp.relative_to(jdir.parents[1]).as_posix(),
                "sha256": I.sha(fp.read_text(encoding="utf-8")),
            }
        )
    return files


def test_end_to_end_sheet_import_postcheck_and_negative_controls(tmp_path: Path) -> None:
    out, sp, _p = _world(tmp_path)
    code, st, log = SX.run("inspect-sheet", sp, out, tmp_path / "sh", env={LK.FAKE_NDB_ENV: "1"})
    assert code == 0, log[-3000:]
    sdir = out / st["insp_sheet"]
    sh = json.loads((sdir / "sheet.json").read_text())
    assert (
        sh["mode"] == "cpt"
        and sh["counts"]["by_layer"]["b"] >= 1
        and sh["strata"]["b|blind_mismatch"]["confusion"] is True
    )
    assert R.sheet_postcheck_dir(sdir, out) == []
    m = M.read_manifest(sdir)
    assert m["type"] == "qgen_inspect_sheet" and {x["role"] for x in m["parents"]} == {
        "target",
        "verify_report",
        "cands",
        "chunks",
    }
    # 같은 입력 → 캐시(같은 derivation_key) · 사후 검사의 다시 짓기가 바이트 대조
    code2, st2, _ = SX.run("inspect-sheet", sp, out, tmp_path / "sh2", env={LK.FAKE_NDB_ENV: "1"})
    assert (
        code2 == 0
        and st2["insp_sheet"] == st["insp_sheet"]
        and st2["cached"] == {"insp_sheet": True}
    )
    # 음성 대조 — 지시서에 원 id 를 심은 사본은 insp.blind·insp.sheet_rebuild 가 잡음
    key = json.loads((sdir / "key.json").read_text())
    bad = sdir.parent / (sdir.name + "x")
    shutil.copytree(sdir, bad)
    (bad / M.MANIFEST_NAME).unlink()
    f0 = sorted((bad / "sessions").glob("*.md"))[0]
    f0.write_text(f0.read_text() + f"\n{key['items'][0]['id']}\n")
    items = {x.item for x in R.sheet_postcheck_dir(bad, out)}
    assert {"insp.blind", "insp.sheet_rebuild", "insp.sheet_shape"} <= items
    # 반입
    run_dir = tmp_path / "imp"
    flip = next(k["insp_id"] for k in key["items"] if k["layer"] == "a")
    files = _answer_all(sdir, run_dir / "work" / "inspect", flip=flip)
    ip = {
        "sheet": {
            "ref": "art://respgen/sheet",
            "content_id": m["content_id"],
            "path": "<output>/" + st["insp_sheet"],
        },
        "judgements": files,
    }
    code, st3, log = SX.run("inspect-import", ip, out, run_dir)
    assert code == 0, log[-3000:]
    idir = out / st3["inspection"]
    doc = json.loads((idir / "inspection.json").read_text())
    assert doc["grade"] == "UNDECIDED" and doc["counts"]["unreviewed"] == {"first": 0, "repeat": 0}
    assert doc["counts"]["missing"] == {"undecided": 0, "format": 0, "quote_missing": 0}
    assert doc["overall"] == {"pass": sh["counts"]["sampled"] - 1, "fail": 1, "undecided": 0}
    assert (
        doc["vs_verifier"]["sample"]["over_pass"] == 1.0
    )  # 심은 불합격(검증 통과 문항) = 과잉 통과 하나
    rr = sh["counts"]["repeat_reads"]
    assert doc["self_agreement"]["overall"] == {"n": rr, "agree": rr, "share": 1.0}
    assert sorted(x.name for x in (idir / "judgements").iterdir()) == sorted(
        f"{s['session']}.json" for s in sh["sessions"]
    )
    rows = list(F.iter_shards(idir / "items"))
    assert all(
        set(c) == {"label", "missing", "quote_at"} for r in rows for c in r["axes"].values()
    )  # 인용 글 없음(위치만)
    assert R.inspection_postcheck_dir(idir, out) == []
    # 음성 대조 — 셈을 바꾼 사본은 insp.metrics_recheck 가 잡음
    bad2 = idir.parent / (idir.name + "x")
    shutil.copytree(idir, bad2)
    (bad2 / M.MANIFEST_NAME).unlink()
    d2 = json.loads((bad2 / "inspection.json").read_text())
    d2["overall"]["fail"] = 0
    F.write_json(bad2 / "inspection.json", d2)
    assert "insp.metrics_recheck" in {x.item for x in R.inspection_postcheck_dir(bad2, out)}


def test_import_precheck_rejects_extra_id_and_bad_sha(tmp_path: Path) -> None:
    out, sp, _p = _world(tmp_path)
    code, st, log = SX.run("inspect-sheet", sp, out, tmp_path / "sh", env={LK.FAKE_NDB_ENV: "1"})
    assert code == 0, log[-3000:]
    sdir = out / st["insp_sheet"]
    m = M.read_manifest(sdir)
    run_dir = tmp_path / "imp"
    files = _answer_all(sdir, run_dir / "work" / "inspect")
    fp = run_dir / files[0]["path"]
    d = json.loads(fp.read_text())
    d["items"].append({**d["items"][0], "insp_id": "i999"})  # 배정 밖 번호 = 남음 → 거부
    fp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    files[0]["sha256"] = I.sha(fp.read_text(encoding="utf-8"))
    files[1]["sha256"] = "0" * 64  # sha 어긋남 → 거부
    ip = {
        "sheet": {
            "ref": "art://respgen/sheet",
            "content_id": m["content_id"],
            "path": "<output>/" + st["insp_sheet"],
        },
        "judgements": files,
    }
    code, _st, log = SX.run("inspect-import", ip, out, run_dir, extra=("--precheck-only",))
    assert code != 0
    pre = json.loads((run_dir / "precheck.json").read_text())
    assert {"insp.ids_match", "insp.files_found"} <= {x["item"] for x in pre["failures"]}


# ───────────────────────────── 선언 ─────────────────────────────


def test_no_operational_consumer_and_axes_constant() -> None:
    """§35.26 ① — qgen_inspection 은 운영 [[consumes]] 에 없음(〔R-qv3 — §35.36 ⑧ 3 · R-qg-mass-b §35.37 ④〕 개발 진단 묶음 respgen insp-tally · qg-tally 만 예외) · qgen_inspect_sheet 는 respgen inspect-import 만 · 축 상수 = 계약 ⑤."""
    for tt in sorted((ROOT / "tools").glob("*/tool.toml")):
        doc = tomllib.loads(tt.read_text(encoding="utf-8"))
        for c in doc.get("consumes") or []:
            if c.get("type") == "qgen_inspection":  # 〔R-qv3 · R-qg-mass-b(§35.37 ④ qg-tally 반입 선택) — test-engineer 검토 요청〕
                assert tt.parent.name == "respgen" and c["commands"] == ["insp-tally", "qg-tally"], tt
            if c.get("type") == "qgen_inspect_sheet":
                assert tt.parent.name == "respgen" and c["commands"] == ["inspect-import"]
    contract = (ROOT / "docs/tools/respgen.md").read_text(encoding="utf-8")
    sec = contract[contract.index("### 35.26") : contract.index("## 36.")]
    for a in I.ALL_AXES:
        assert f"`{a}`" in sec, a
    assert I.LABELS_V1 == ("pass", "fail", "n_a", "undecided")
    schema = json.loads(I.schema_text())
    assert schema["properties"]["items"]["items"]["properties"]["axes"]["items"]["properties"][
        "axis"
    ]["enum"] == list(I.ALL_AXES)


def test_qg_compat_golden_same_as_head(tmp_path: Path) -> None:
    """[compat] 증거 ⑩ — 새 두 명령은 qgen·qverify·qanswer 의 출력 규칙을 바꾸지 않음(직전 소스와 content_id 같음)."""
    assert QCG.golden_qg(SRC, tmp_path / "g") == QG_GOLDEN


def test_qg_compat_golden_catches_record_change(tmp_path: Path) -> None:
    """음성 대조 — 사본에서 qverify 기록 칸 하나(group_id)를 바꾸면 qverify·qv_report·qanswer·qa_report content_id 가 갈림(qgen 은 그대로)."""
    src = tmp_path / "src"
    shutil.copytree(SRC, src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_respgen" / "qvrun.py"
    text = f.read_text(encoding="utf-8")
    old = '"group_id": f"doc:{u.get(\'source_doc_id\')}"'
    assert text.count(old) == 1
    f.write_text(text.replace(old, old.replace("doc:", "doc2:")), encoding="utf-8")
    got = QCG.golden_qg(src, tmp_path / "g")
    diff = {m: sorted(k for k in QG_GOLDEN[m] if QG_GOLDEN[m][k] != got[m][k]) for m in QG_GOLDEN}
    assert diff == {
        "cpt": ["qv_report", "qverify"],
        "sft": ["qa_report", "qanswer", "qv_report", "qverify"],
    }
