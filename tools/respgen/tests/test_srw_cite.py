# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, S101, PLR2004 — 모듈 한 글자 별칭, assert, 시험 수치
"""selfrw 판 4 최소 자기 시험(docs/tools/respgen.md §24) — 지시문 srw-prompt-2 세 갈래 · 숨은 근거 인용 거름 srw-cite-1 · measure·report 꼴.

계약 시험·넓은 골든은 test-engineer 몫. 여기는 「도는지」와 「잡히는지」만(가짜 엔진, CPU).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import self_fx as S
from pmodel_respgen import _frame as F
from pmodel_respgen import consts as K
from pmodel_respgen import rewrite as R
from pmodel_respgen import selfchecks as SC
from pmodel_respgen import selfrules as SR

ART = "article_number:law:FX1:제2조"  # 근거 lookup(지문 없는 조문 과제)
BOOL = "mrc_boolean:qa:fx:1"  # 근거 turn(지문이 사용자 턴 안)
FREE = "open_qa:qa:1"  # 자유 글
BELOW = "mrc_boolean:qa:fx:below"  # 근거 none · 사용자 턴에 「아래 자료」


def _records() -> list[dict]:
    keep = {ART, BOOL, FREE}
    rows = [r for r in S.mixed_records() if r["id"] in keep]
    rows.append(
        S._rec(
            BELOW, "exam_fx",
            "아래 자료를 보고 옳은 것을 고르십시오.\n자료: 가상 마을은 봄에 도서관을 열었다.\n① 열었다\n② 닫았다",
            "자료에 열었다고 적혀 있다.\n답: 1",
            S._mmeta("exam_fx", "mcq", "norm", doc="fx:below", rw=False),
        )
    )  # fmt: skip
    return sorted(rows, key=lambda x: x["id"])


def _rec(rid: str) -> dict:
    return next(r for r in _records() if r["id"] == rid)


# ── 순수 규칙 ────────────────────────────────────────────────────────────────


def test_prompt_three_branches() -> None:
    """ⓓ 근거 종류별 문장 — lookup·none 은 숨은 근거 문장, turn 은 참고 풀이 문장, 자유 글은 자유 글 문장."""
    kinds = {rid: R.evidence_kind(_rec(rid)) for rid in (ART, BOOL, BELOW)}
    assert kinds == {ART: "lookup", BOOL: "turn", BELOW: "none"}
    for rid, kind in kinds.items():
        user, asst = SR.turns(_rec(rid))  # type: ignore[misc]
        p = SR.prompt_answer(user, SR.answer_ref(asst), "근거 글", kind)
        head = p.split("\n\n[문제]\n", 1)[0]
        if kind == "turn":
            assert head == f"{K.SRW_PROMPT_ANSWER_HEAD} {K.SRW_PROMPT_ANSWER_TURN}"
            assert K.SRW_PROMPT_ANSWER_HIDDEN not in p
        else:
            assert head == f"{K.SRW_PROMPT_ANSWER_HEAD} {K.SRW_PROMPT_ANSWER_HIDDEN}"
            assert K.SRW_PROMPT_ANSWER_TURN not in p
    user, asst = SR.turns(_rec(FREE))  # type: ignore[misc]
    p = SR.prompt_free(user, asst)
    assert p.split("\n\n[질문]\n", 1)[0] == f"{K.SRW_PROMPT_FREE_HEAD} {K.SRW_PROMPT_FREE_HIDDEN}"
    # 결정 문구가 글자 그대로 들어감(§24.2)
    assert (
        "제공된 근거 자료·지문을 언급하거나 인용 출처처럼 쓰지 말고" in K.SRW_PROMPT_ANSWER_HIDDEN
    )


def test_hidden_cites_rule() -> None:
    user = "다음 글을 읽고 답하십시오."
    assert SR.hidden_cites("제공된 근거 자료를 살펴보면 맞다.", user, passage=False) == ("label",)
    assert SR.hidden_cites("참고  풀이에 따르면 맞다.", user, passage=False) == ("label",)
    # 꼴 passage 는 passage=True 일 때만
    assert SR.hidden_cites("위 지문에 따르면 맞다.", user, passage=False) == ()
    assert SR.hidden_cites("위 지문에 따르면 맞다.", user, passage=True) == ("passage",)
    assert SR.hidden_cites("제시된 근거와 위의 조문을 보면", user, passage=True) == (
        "label",
        "passage",
    )
    # 사용자 턴에 같은 조각(공백 지움)이 있으면 걸지 않음
    assert SR.hidden_cites("아래 자료를 보면 맞다.", "아래  자료를 보고 답하라", passage=True) == ()
    # 음성: 숨은 글을 가리키지 않는 풀이
    assert SR.hidden_cites("문제의 조건을 차례로 살핀다.", user, passage=True) == ()
    # V2(srw-3): 「위·아래·앞」 앞에 한글 글자가 있으면 걸지 않음 — 「행위의 근거」·「범위의 자료」·「이전 판례의 앞의 조문」
    assert SR.hidden_cites("처분 행위의 근거가 되는 법률이다.", user, passage=True) == ()
    assert SR.hidden_cites("적용 범위의 자료를 본다.", user, passage=True) == ()
    assert SR.hidden_cites("행위의 조문을 본다.", user, passage=True) == ()
    # 경계 앞이 공백·줄 머리·문장부호면 그대로 걸림
    assert SR.hidden_cites("위의 근거를 보면", user, passage=False) == ("label",)
    assert SR.hidden_cites("따라서 아래 자료와 같다.", user, passage=False) == ("label",)
    assert SR.hidden_cites("(앞의 조문)", user, passage=True) == ("passage",)
    # 맨 「지문에 따르면」은 걸지 않음(설계 결정 §25.8 ②)
    assert SR.hidden_cites("지문에 따르면 맞다.", user, passage=True) == ()


def test_wijaryo_not_hit() -> None:
    """낱말 「위자료」(慰藉料)는 예외 — 뒤에 조사·공백·구두점이 와도(조율자 결정 §25.8 ①). 「위 자료」·「위의 자료」는 그대로 걸림."""
    for s in (
        "정신적 고통에 대한 위자료를 청구할 수 있다.",
        "위자료 300만 원",
        "손해배상(위자료).",
        "위자료, 치료비를 합한다.",
        "위자료가 인정된다.",
    ):
        assert SR.hidden_cites(s, "질문", passage=True) == (), s
    for s in ("위 자료를 보면 그렇다.", "위의 자료에 따르면", "위의자료를 보면"):
        assert SR.hidden_cites(s, "질문", passage=True) == ("label",), s


def _accept(rid: str, raw: str) -> SR.SrwVerdict:
    r = _rec(rid)
    return SR.accept(r, SR.split_kind(r), raw, None, truncated=False, facts_keep_min=1.0)  # type: ignore[arg-type]


def test_accept_order_and_turn_exemption() -> None:
    """ⓑ 독해(turn) 기록의 「위 지문에 따르면」은 통과 · 같은 말을 lookup 기록이 쓰면 걸림 · 순서는 answer_mismatch 다음."""
    ok = _accept(BOOL, "위 지문에 따르면 열었다.\n답: 예")
    assert ok.ok and ok.cite_checked
    bad = _accept(ART, "위 지문에 따르면 제2조다.\n답: B")
    assert (bad.reason, bad.cite_groups) == ("cites_hidden_context", ("passage",))
    # 답이 틀리면 answer_mismatch 가 먼저(검사까지 오지 않음)
    wrong = _accept(ART, "제공된 근거 자료를 보면 제1조다.\n답: A")
    assert wrong.reason == "answer_mismatch" and not wrong.cite_checked
    # 자유 글: 사실 보존 다음, lang 앞
    user, asst = SR.turns(_rec(FREE))  # type: ignore[misc]
    v = _accept(FREE, f"{asst}\n제공된 자료를 보면 그렇다.")
    assert (v.reason, v.cite_groups) == ("cites_hidden_context", ("label",))
    v2 = _accept(FREE, "Provided material says so. 제공된 자료.")
    assert v2.reason == "facts_lost"


# ── 가짜 엔진 종단 ────────────────────────────────────────────────────────────


def _go(tmp: Path, faults: dict[str, str], name: str = "a") -> tuple[Path, Path, Path]:
    out = tmp / name / "out"
    p = S.srw_world(out, records=_records())
    code, st, log = S.run("selfrw", p, out, tmp / name / "run", env=S.faults_env(extra=faults))
    assert code == 0, log
    return out, out / st["selfrw"], out / st["srw_report"]


def test_end_to_end_hidden_cite(tmp_path: Path) -> None:
    """ⓐ 「제공된 근거 자료를 살펴보면」 → cites_hidden_context · 원 응답 바이트 그대로 / ⓑ turn 통과·lookup 걸림 / ⓒ 사용자 턴의 「아래 자료」 통과."""
    faults = {
        ART: "hidden_cite",
        BOOL: "passage_cite",
        BELOW: "below_material",
        FREE: "hidden_cite",
    }
    out, rec, rep = _go(tmp_path, faults)
    src = {r["id"]: r for r in _records()}
    rows = {r["id"]: r for r in F.iter_shards(rec / "records")}
    for rid in (ART, FREE):
        assert rows[rid]["meta"]["selfrw"] == {"applied": False, "reason": "cites_hidden_context"}
        assert [(m["role"], m["content"].encode()) for m in rows[rid]["messages"]] == [
            (m["role"], m["content"].encode()) for m in src[rid]["messages"]
        ]
    for rid in (BOOL, BELOW):
        sr = rows[rid]["meta"]["selfrw"]
        assert sr["applied"] is True, (rid, sr)
        assert (sr["rule_ref"], sr["prompt_ref"]) == ("srw-3", "srw-prompt-2")
    assert "위 지문에 따르면" in rows[BOOL]["messages"][1]["content"]
    meas = json.loads((rec / "measures.json").read_text(encoding="utf-8"))
    hc = meas["respgen.selfrw.hidden_cite"]
    assert hc == {
        "checked": 4,
        "hits": 2,
        "by_group": {"label": 2, "passage": 0},
        "by_kind": {"answer_line": 1, "free": 1},
        "by_evidence": {"span": 0, "turn": 0, "lookup": 1, "none": 0},
    }
    assert meas["respgen.selfrw.answer_check"] == {"verifier": 2, "fallback": 0, "normalized": 1}
    assert meas["respgen.selfrw.facts"]["no_keys"] == 0
    assert meas["respgen.selfrw.counts"]["kept_original"]["cites_hidden_context"] == 2
    doc = json.loads((rep / "report.json").read_text(encoding="utf-8"))
    assert doc["facts"] == meas["respgen.selfrw.facts"]
    assert sorted(doc["facts"]) == ["checked", "kept_share", "no_keys"]
    assert sorted(doc["counts"]["kept_original"]) == sorted(
        K.SRW_DROP_REASONS
    )  # 0 건도 칸(파일은 키 정렬)
    assert SC.srw_report_postcheck(rep, out) == []


def test_lookup_passage_hit_and_report_shape_negative(tmp_path: Path) -> None:
    """lookup 기록의 「위 지문」은 passage 로 걸림 · report.json facts 를 판 3 꼴로 되돌리면 report.shape 가 잡음(음성 대조)."""
    out, rec, rep = _go(tmp_path, {ART: "passage_cite"})
    meas = json.loads((rec / "measures.json").read_text(encoding="utf-8"))
    assert meas["respgen.selfrw.hidden_cite"]["by_group"] == {"label": 0, "passage": 1}
    assert meas["respgen.selfrw.hidden_cite"]["by_evidence"]["lookup"] == 1
    bad = tmp_path / "_tmp-report"
    shutil.copytree(rep, bad)
    (bad / "manifest.json").unlink()
    doc = json.loads((bad / "report.json").read_text(encoding="utf-8"))
    doc["facts"] = {"checked": doc["facts"]["checked"], "kept_share_p10": None}
    (bad / "report.json").write_text(json.dumps(doc), encoding="utf-8")
    items = {f.item for f in SC.srw_report_postcheck(bad, out)}
    assert "report.shape" in items, items
