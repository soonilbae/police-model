# SPDX-License-Identifier: Apache-2.0
"""EJ3 — 채택 규칙 판 2 `eg-accept-2`(docs/tools/examgen.md §20.11) 구현자 최소 시험. 지어낸 답·지어낸 시트만(검수 시트·기출 글 없음).

계약 시험·음성 대조의 넓힘은 test-engineer 몫 — 여기서는 §20.11 ⑧ 시험 목록의 뼈대: 판 2 진리표 · 생성 run 호출 차례 · 보정 = 생성 같은 판단 ·
고친 point·quote · report_matches 가 예측만으로 다시 셈(음성 대조 포함) · measure examgen.votes·flags."""

from __future__ import annotations

import itertools
import json

import eg_testlib as T
import pytest
import zstandard
from pmodel_examgen import calib as CB
from pmodel_examgen import egaccept as A
from pmodel_examgen import egchk as C
from pmodel_examgen import egrules as R
from pmodel_examgen.checks import postcheck
from test_calibrate import _arts, _run_cal

CODES = A.CODE_KEYS


def _a(label="false", made=(), **on):
    return {
        "label": label,
        "made_true_by": list(made),
        "point": "",
        "quote": "",
        "codes": {k: bool(on.get(k)) for k in CODES},
    }


def _j(reasons=(), label="false", made=(), **on):
    return {
        "verdict": "fail" if reasons else "pass",
        "reasons": list(reasons),
        "label": label,
        "made_true_by": list(made),
        "codes": {k: bool(on.get(k)) for k in CODES},
    }


# ───────────────────────────── ③ 진리표 ─────────────────────────────


@pytest.mark.parametrize(
    ("a1", "a2", "j", "want"),
    [
        # 표 0·1 — 채택
        (_a(), _a(), _j(), "pass"),
        (_a(ba=True), _a(), _j(), "pass"),
        (_a(), _a(ba=True), _j(), "pass"),
        (_a(), _a(), _j(reasons=["implausible"]), "pass"),
        (_a(), _a(), _j(ba=True), "pass"),
        # 표 2 — A 한 표 + J 쉬움 → 판정 칸 c2.eg.easy_vote
        (_a(ba=True), _a(), _j(reasons=["easy_contradiction"]), A.C2_EASY_VOTE),
        (_a(), _a(ba=True), _j(ba=True), A.C2_EASY_VOTE),
        # 표 2 — A 두 표 → 눈 가린 판정 단계 eg.easy_vote(판정을 부르지 않음)
        (_a(ba=True), _a(ba=True), _j(), A.EASY_VOTE),
        # 표 3
        (_a(ba=True), _a(ba=True), _j(ba=True), A.EASY_VOTE),
        # 경성 — A1
        (_a(label="same"), _a(), _j(), "eg.assess_false"),
        (_a(made=[1]), _a(), _j(), "eg.assess_elsewhere"),
        (_a(na=True), _a(), _j(), "eg.assess_codes"),
        (_a(sa=True), _a(), _j(), "eg.assess_codes"),
        # 경성 — J
        (_a(), _a(), _j(reasons=["not_false"]), "fail"),
        (_a(), _a(), _j(reasons=["true_elsewhere", "multi_point"]), "fail"),
        (_a(), _a(), _j(reasons=["stale_anchor"]), "fail"),
        (_a(), _a(), _j(reasons=["not_self_contained"]), "fail"),
        (_a(), _a(), _j(label="undecidable"), "c2.eg_label"),
        (_a(), _a(), _j(made=[2]), "c2.eg_elsewhere"),
        (_a(), _a(), _j(na=True), "c2.eg_codes"),
        # 기록만 — 판정 칸 항목 2·4·8·9 · 가·마 · A 가·마 · A2 의 ba 밖 칸
        (
            _a(ga=True, ma=True),
            _a(label="same", na=True, sa=True),
            _j(
                reasons=["multi_point", "trivial_change", "trivial_or_synonym", "broad_narrow"],
                ga=True,
                ma=True,
            ),
            "pass",
        ),
    ],
)
def test_20_11_truth_table(a1, a2, j, want):
    """생성 run 의 차례(A1 경성 → A1·A2 표 → 판정 칸)로 지은 판단 = 보정의 판단(option_judgment)."""
    got = A.assess_hard(a1) or (A.EASY_VOTE if A.assess_vote_problem([a1, a2]) else None)
    if got is None:
        got = A.decide_judge(j, [a1, a2])
    assert got == want
    calib = CB.option_judgment(
        {
            "fields": a1,
            "reasons": [A.assess_hard(a1)] if A.assess_hard(a1) else [],
            "unjudged": None,
            "hard": A.assess_hard(a1) is not None,
        },
        {"fields": a2, "reasons": [], "unjudged": None, "hard": A.assess_hard(a2) is not None},
        {
            "answer": j["verdict"],
            "label": j["label"],
            "codes": j["codes"],
            "outcome": A.decide_judge(j, [a1, a2]),
            "unjudged": None,
            "structured": j,
        },
    )
    assert calib["rejected"] is (want != "pass")
    assert CB.judgment_from_pred(calib) == {
        "assess": calib["assess"]["rejected"],
        "judge": calib["judge"]["rejected"],
        "rejected": calib["rejected"],
    }


def test_20_11_unjudged_kleene():
    """(라) 미판정 — 모르는 칸이 남으면 None, 경성·표 2 가 정해지면 참."""
    c = A.combine
    assert (
        c(a1_hard=None, a2_unreadable=False, votes=[None, False, False], j_hard=False)["rejected"]
        is None
    )
    assert (
        c(a1_hard=None, a2_unreadable=False, votes=[None, False, False], j_hard=True)["rejected"]
        is True
    )
    assert (
        c(a1_hard=False, a2_unreadable=None, votes=[True, None, None], j_hard=None)["rejected"]
        is None
    )
    assert (
        c(a1_hard=False, a2_unreadable=False, votes=[True, True, None], j_hard=None)["rejected"]
        is True
    )
    # 판정 칸 미판정이면 표가 0 이어도 판정 칸 경성일 수 있어 모름
    assert (
        c(a1_hard=False, a2_unreadable=False, votes=[False, False, None], j_hard=None)["rejected"]
        is None
    )
    assert (
        c(a1_hard=False, a2_unreadable=False, votes=[False, False, False], j_hard=False)["rejected"]
        is False
    )
    # 판정 칸 몫(단독 신호)은 판정 칸 미판정이면 None — 합집합이 판단과 다를 수 있음(A 한 표 + J 쉬움)
    got = c(a1_hard=False, a2_unreadable=False, votes=[True, False, True], j_hard=False)
    assert got == {"assess": False, "judge": True, "rejected": True}


def test_20_11_combine_exhaustive_matches_generate_path():
    """모든 (A1 ba, A2 ba, J 쉬움, A1 경성, J 경성) 조합에서 보정 판단 = 생성 차례 판단."""
    for a1b, a2b, je, a1h, jh in itertools.product((False, True), repeat=5):
        a1 = _a(label="same" if a1h else "false", ba=a1b)
        a2 = _a(ba=a2b)
        j = _j(reasons=(["not_false"] if jh else []) + (["implausible"] if je else []))
        gen = (
            A.assess_hard(a1)
            or (A.EASY_VOTE if A.assess_vote_problem([a1, a2]) else None)
            or (None if A.decide_judge(j, [a1, a2]) == "pass" else "j")
        )
        cal = A.combine(
            a1_hard=A.assess_hard(a1) is not None,
            a2_unreadable=False,
            votes=[A.ba_vote(a1), A.ba_vote(a2), A.judge_easy(j)],
            j_hard=A.judge_hard(j) is not None,
        )
        assert cal["rejected"] is (gen is not None), (a1b, a2b, je, a1h, jh)


# ───────────────────────────── 고친 기계 셈(기록만) ─────────────────────────────


def test_20_11_fixed_point_two_piece_diff():
    """두 조각 차이(형벌 덩이 — 옛 셈은 diff.ok 거짓이라 point 를 보지도 않고 탈락) — 고친 셈은 최소 구간 겹침으로 참."""
    anchor = "위반한 자는 1년 이하의 징역 또는 1천만원 이하의 벌금에 처한다."
    st = "위반한 자는 3년 이하의 징역 또는 3천만원 이하의 벌금에 처한다."
    assert not R.diff(anchor, st).ok
    assert not A.point_miss(anchor, st, {"label": "false", "point": "3년 이하의 징역"})
    assert A.point_miss(anchor, st, {"label": "false", "point": "처한다"})
    assert C.judge_code_problem(anchor, st, {**_j(), "point": "3년 이하의 징역"}) is None


def test_20_11_fixed_quote_with_spaces():
    src = "위반한 자는 1년 이하의 징역에 처한다."
    assert A.quote_found("1 년 이하의 징역", src)
    assert A.quote_found("1년이하의징역", src)
    assert not A.quote_found("2년 이하의 징역", src) and not A.quote_found("  ", src)


def test_20_11_flags_closed_and_sorted():
    anchor = "위반한 자는 1년 이하의 징역에 처한다."
    st = "위반한 자는 3년 이하의 징역에 처한다."
    got = A.flags_of(
        anchor=anchor,
        statement=st,
        a1={**_a(ga=True), "point": "처한다", "quote": "없는 글"},
        a2=_a(),
        j={**_j(reasons=["multi_point"], ma=True, ba=True), "point": "3년"},
        j_quote_miss=True,
        true_vet=True,
    )
    assert got == sorted(got) and set(got) <= set(A.EG_FLAGS_V1)
    assert {"assess_point_miss", "assess_quote_miss", "assess_ga", "judge_quote_miss", "judge_source",
            "judge_multi_point", "judge_ma", "easy_vote_1"} == set(got)  # fmt: skip


# ───────────────────────────── 생성 run · 보정 끝까지 ─────────────────────────────


def _gen(tmp_path, knobs):
    out = tmp_path / "out"
    pool, reg, blk = T.standard_inputs(out)
    rc, _st, log = T.run("generate", T.params(pool, reg, blk), out, tmp_path / "run", knobs=knobs)
    assert rc == 0, log[-3000:]
    return (
        out,
        T.art_dir(out, "examgen", "examgen-pilot"),
        T.art_dir(out, "examgen", "examgen-pilot-units"),
    )


def test_20_11_generate_order_votes_and_measures(tmp_path):
    """호출 차례 — 시드로 갈리는 눈 가린 판정(A1·A2 표가 닻마다 다름): A 두 표면 판정 칸 0 · 아니면 판정 칸 1 · 경성 아니면 눈 가린 판정 2 회.
    measure examgen.votes 의 a2 = 판정 칸을 부르지 않은 닻 수 · flags 칸 전부."""
    out, d, u = _gen(tmp_path, {"gen": "a:code_ba_seed50", "judge": "easy_ba"})
    calls = T.rows(u, "calls")
    lines = {ln["unit_id"]: ln for ln in T.rows(u, "units")}
    ms = json.loads((u / "measures.json").read_text(encoding="utf-8"))
    n_a2 = 0
    for uid, ln in lines.items():
        cs = [c["cell"] for c in calls if c["unit_id"] == uid and c["cell"] != "probe"]
        if "gen.assess" not in cs:
            continue
        assert cs.count("gen.assess") == 2, (uid, cs)
        if "eg.easy_vote" in ln["reasons"]:
            n_a2 += 1
            assert "judge" not in cs
        else:
            assert "judge" in cs
            # 판정 칸 쉬움(easy_ba) + A 한 표면 c2.eg.easy_vote, A 0 표면 채택(easy_vote_1)
    assert ms["examgen.votes"]["a2"] == n_a2 and n_a2 > 0
    assert set(ms["examgen.flags"]) == set(A.EG_FLAGS_V1)
    recs = T.rows(d, "records")
    assert recs and all(r["gen"]["flags"] == ["easy_vote_1"] for r in recs)
    assert ms["examgen.flags"]["easy_vote_1"] == len(recs)
    assert postcheck(d, out=out) == []


def test_20_11_postcheck_catches_flag_tamper(tmp_path):
    """음성 대조 — 레코드 gen.flags 를 바꾸면 eg.rederive(장부 A1·A2·J 로 다시 셈)가 잡음."""
    out, d, _u = _gen(tmp_path, {"judge": "easy_ba"})
    assert postcheck(d, out=out) == []
    shard = sorted((d / "records").glob("shard_*.jsonl.zst"))[0]
    rows = [
        json.loads(x)
        for x in zstandard.ZstdDecompressor()
        .decompress(shard.read_bytes(), max_output_size=1 << 26)
        .decode()
        .splitlines()
    ]
    rows[0]["gen"]["flags"] = []
    shard.chmod(0o644)
    shard.write_bytes(
        zstandard.ZstdCompressor().compress(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode()
        )
    )
    items = {f.item for f in postcheck(d, out=out)}
    assert "eg.rederive" in items


def test_20_11_calibrate_votes_and_report_matches_negative(tmp_path):
    """보정 — 예측의 표 표지로 판 2 를 다시 셈(report_matches). 표지 하나를 지우면(report 그대로) 잡음. examgen.votes 는 예측에서 다시 셈."""
    out, _p, rc, _st, log, _inp = _run_cal(
        tmp_path, knobs={"gen": "a:code_ba_seed50", "judge": "easy_ba"}
    )
    assert rc == 0, log[-3000:]
    d = _arts(out)
    assert postcheck(d, out=out) == []
    preds = [json.loads(x) for x in (d / "predictions.jsonl").read_text().splitlines()]
    ms = json.loads((d / "measures.json").read_text(encoding="utf-8"))
    assert ms["examgen.votes"] == CB.votes_measure(preds) and ms["examgen.flags"] is None
    rep = json.loads((d / "report.json").read_text(encoding="utf-8"))
    assert rep["accept_rule"] == A.ACCEPT_RULE == rep["calibration"]["accept_rule"]
    assert rep["decision"]["fix_round"] == 2
    # 표 2(A 한 표 + 판정 칸 쉬움)로 탈락한 보기에서 A 표지를 몰래 지움 — report·rejected 는 그대로 → 예측 칸으로 다시 센 판단(표 1 = 채택)과 어긋나야
    i = next(
        k
        for k, x in enumerate(preds)
        if x["rejected"] is True
        and x["assess"]["rejected"] is False
        and x["judge"]["outcome"] == A.C2_EASY_VOTE
    )
    preds[i]["assess"]["reasons"] = [
        r for r in preds[i]["assess"]["reasons"] if r not in (A.VOTE_A1, A.VOTE_A2)
    ]
    path = d / "predictions.jsonl"
    path.chmod(0o644)
    path.write_text("".join(CB.canon(x) + "\n" for x in preds), encoding="utf-8")
    items = {f.item for f in postcheck(d, out=out)}
    assert "calib.report_matches" in items


def test_20_11_record_only_miss_alone_still_counts_as_ran(tmp_path):
    """기록만 검사(point 밖)만 모인 run 도 eg.checks_ran(「실행 안 함」)에 걸리지 않음 — 밖이면 통과 + 메모(EJ3 시험자 지적)."""
    out = tmp_path / "out"
    row = T.pool_rows()[0]
    pool, reg, blk = T.standard_inputs(out, [row])
    rc, _st, log = T.run(
        "generate", T.params(pool, reg, blk), out, tmp_path / "run", knobs={"gen": "a:off_point"}
    )
    assert rc == 0, log[-3000:]
    recs = T.rows(T.art_dir(out, "examgen", "examgen-pilot"), "records")
    assert len(recs) == 1 and "assess_point_miss" in recs[0]["gen"]["flags"]
