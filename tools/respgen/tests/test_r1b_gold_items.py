# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, S101, PLR2004, E501 — 모듈 한 글자 별칭, assert, 시험 수치, 지어낸 기록 글이 긴 줄
"""respgen R1b 최소 자기 시험 — 정답 확인 규칙 gold-items-1(D2-0588 ③, docs/tools/respgen.md §6 1b).

계약 시험·골든·넓은 음성 대조는 test-engineer 몫. 여기는 「못 읽는 조각이 든 정답은 빠지고, 다 읽히는 정답은 그대로」와
R1 동작(vf-3 set-f1-1 자기 대조만)이었다면 통과했을 음성 대조만 본다.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import respgen_fx as X
from pmodel_respgen import _frame as F
from pmodel_respgen import checks as C
from pmodel_respgen import consts as K
from pmodel_respgen import rewrite as R
from pmodel_respgen._vendor import pmodel_verify as V
from pmodel_respgen._vendor.pmodel_verify import gold_items as GI

ROOT = Path(__file__).resolve().parents[3]


def _ref(rid: str, asst: str, task: str = "reference_articles") -> dict:
    return X.rec(
        rid,
        task,
        "다음 사건의 기초사실을 읽고 적용될 법령 조문을 모두 적으십시오.\n\n지어낸 기초사실 글",
        asst,
        X._meta(task, "set", "case", doc=f"fx:judg:{rid}", unit=None, mode="embedded", answer=asst),
    )


def _issue(rid: str, refs: str) -> dict:
    return X.rec(
        rid,
        "aihub_115_issue",
        "다음 글을 읽고 질문의 쟁점에 대한 판단(긍정 또는 부정), 그 근거, 참조조문을 쓰십시오.\n\n가상 재결서 글\n\n질문: 가상의 처분이 위법한가?",
        f"판단: 부정\n근거: 가상 처분은 법령에 따른 것이다.\n참조조문: {refs}",
        X._meta(
            "aihub_115_issue",
            "polarity",
            "case",
            doc=f"fx:adj:{rid}",
            unit=None,
            mode="doc",
            answer="부정",
            polarity="부정",
        ),
    )


# (id, 기록, 기대: None = 통과 · 갈래 이름 = gold_unverifiable 의 갈래)
CASES = [
    ("ok-plain", _ref("ok-plain", "가상등록법 제2조, 가상등록법 제3조"), None),
    ("ok-inherit", _ref("ok-inherit", "가상등록법 제2조, 제3조"), None),
    ("ok-clause", _ref("ok-clause", "가상등록법 제2조 제1항, 제2항, 제3호 (가)목"), None),
    (
        "ok-paren",
        _ref(
            "ok-paren",
            "구 가상등록법(2009. 6. 9. 법률 제1호로 개정되기 전의 것, 이하 같다) 제2조, 가상법 제1조",
        ),
        None,
    ),
    ("ok-middot", _ref("ok-middot", "가상,등록에 관한 법률 제2조, 가상법 제1조"), None),
    (
        "ok-enum",
        _ref("ok-enum", "가상등록법 제2조 제1, 3, 6호, (현행 삭제), 제1의2호, 제3호 (3)목, (더)목"),
        None,
    ),
    ("part-bare-jae", _ref("part-bare-jae", "가상등록법 제2조, 제340"), "partial_items"),
    ("part-word", _ref("part-word", "가상등록법 제2조, 민법"), "partial_items"),
    ("part-nojae", _ref("part-nojae", "가상등록법 제2조, 가상등록법 시행령 61조"), "partial_items"),
    ("part-lawonly", _ref("part-lawonly", "가상법, 가상등록법 제3조"), "partial_items"),
    ("part-annex", _ref("part-annex", "가상등록법 제2조, 별표 1"), "partial_items"),
    ("part-lines", _ref("part-lines", "가상등록법 제2조\n가상등록법"), "partial_items"),
    ("unp-nojae", _ref("unp-nojae", "가상등록법 시행령 61조"), "unparsed"),
    ("issue-ok", _issue("issue-ok", "가상등록법 제2조, 제2항"), None),
    (
        "issue-part",
        _issue("issue-part", "가상등록법 제2조, 가상등록법 시행령 별표 1"),
        "partial_items",
    ),
    ("issue-unp", _issue("issue-unp", "가상등록법 시행령 별표 1"), "unparsed"),
    ("issue-none", _issue("issue-none", ""), None),
]


@pytest.mark.parametrize(("rid", "rec", "want"), CASES, ids=[c[0] for c in CASES])
def test_gold_items_rule(rid: str, rec: dict, want: str | None) -> None:
    if want is None:
        g = R.gold(rec)
        assert R.verify(g, g.line).match
        return
    with pytest.raises(R.GoldError) as e:
        R.gold(rec)
    assert e.value.kind == want, (rid, str(e.value))


@pytest.mark.parametrize(
    "rid", ["part-nojae", "part-lawonly", "part-annex", "issue-part", "issue-unp"]
)
def test_r1_behaviour_would_have_passed(rid: str) -> None:
    """음성 대조 — R1 동작(정답 꼴을 vf-3 검증기로 자기 대조만)은 이 기록들을 통과시켰다(못 읽는 조각을 조용히 뺌)."""
    rec = next(c[1] for c in CASES if c[0] == rid)
    asst = rec["messages"][1]["content"]
    if rec["task_name"] == "aihub_115_issue":
        refs = asst.split("참조조문:", 1)[1].strip()
        exp, ver, args = f"판단: 부정 / 참조조문: {refs}", "issue-1", {}
    else:
        exp, ver, args = asst.strip(), "set-f1-1", {"item": "article"}
    assert V.REGISTRY[ver].fn(f"답: {exp}", exp, args).match
    assert GI.read_items(refs if ver == "issue-1" else exp, "article").status != "ok"


def test_labels_never_unread() -> None:
    for item in ("label", "charge"):
        r = GI.read_items("가상죄, 다른가상죄;\n셋째가상죄,", item)
        assert r.status == "ok" and r.n_pieces == 3


def test_list_value_is_one_piece_per_element() -> None:
    r = GI.read_items(["가상등록법 제2조", "제3조", "가상법"], "article")
    assert (
        r.keys[1] == ("가상등록법|제3조",)
        and r.status == "partial_items"
        and r.unread == ("가상법",)
    )


def test_constants_and_vendor_copy() -> None:
    assert GI.RULE_ID == K.GOLD_ITEMS_ID == "gold-items-1"
    assert K.CONST_VERSIONS["gold_items"] == "gold-items-1"
    # 사본 = 정본 바이트(머리 두 줄 뒤)
    origin = (ROOT / "packages/pmodel-verify/src/pmodel_verify/gold_items.py").read_bytes()
    copy = Path(GI.__file__).read_bytes().split(b"\n", 2)[2]
    assert copy == origin
    # 기존 검증기 지문 불변(vf-3 묶음·VERIFIERS_V1)
    for ref, want in K.VERIFIERS_V1.items():
        assert V.REGISTRY[ref].source_sha256 == want


def test_news_mrc_tasks_in_scope() -> None:
    """017 뉴스 독해(D2-0588 ②) 과제 셋 = 대상 표 안 — 승인 산출 359,215 기록 전수 대상(㉠ 2026-11-22 건조 셈)."""
    for t in ("mrc_span", "mrc_boolean", "mrc_unanswerable"):
        assert t in K.RW_SCOPE_V1 and t not in K.GOLD_ITEMS_TASKS


def test_end_to_end_measure(tmp_path: Path) -> None:
    extra = [c[1] for c in CASES]
    recs = sorted(X.base_records() + extra, key=lambda r: r["id"])
    out = tmp_path / "out"
    p = X.world(out, records=recs)
    code, st, log = X.run(
        p, out, tmp_path / "run", env={"PMODEL_RESPGEN_FAKE_FAULT": json.dumps(X.FAULTS)}
    )
    assert code == 0, log
    rec_dir, rep = out / st["rewritten"], out / st["report"]
    drops = {
        json.loads(ln)["id"]: json.loads(ln)["reason"]
        for _, ln in F.read_lines(rep / "dropped.jsonl.zst")
    }
    for rid, _rec, want in CASES:
        if want is None:
            assert rid not in drops, rid
        else:
            assert drops[rid] == "gold_unverifiable", rid
    meas = json.loads((rec_dir / "measures.json").read_text())
    gu = meas["respgen.gold_unverifiable"]
    # 바탕 fixture 의 「가상등록법 시행령 61조」 하나가 unparsed 에 더해짐
    assert gu["by_kind"] == {"unparsed": 3, "partial_items": 7, "other": 0}
    assert gu["total"] == meas["respgen.counts"]["dropped"]["gold_unverifiable"] == 10
    assert gu["by_task"]["aihub_115_issue"] == {"unparsed": 1, "partial_items": 1, "other": 0}
    assert gu["rule"] == "gold-items-1"
    assert C.postcheck(rec_dir, out) == [] and C.postcheck(rep, out) == []
