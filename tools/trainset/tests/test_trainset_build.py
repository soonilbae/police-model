# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭, 음성 대조 출력 증거
"""trainset 구현 회차 2 자기 시험(최소) — build 골격·경계 B1~B7·문서 과제 T6~T10·강화학습 문턱·사본 대조.

계약 수용 시험(TS-01~03·06·08·14·15·20 정식 판)·골든·음성 대조 묶음은 test-engineer 몫. 여기는 끝 조건을 스스로 확인하는 최소 묶음.
합성 fixture 는 `trainset_testlib.py`(가상 법령·가상 판례 — 실데이터 없음).
"""

from __future__ import annotations

import json
import shutil
import sys
from collections import Counter
from pathlib import Path

import pytest
import trainset_testlib as L
from pmodel_trainset import articles as A
from pmodel_trainset import checks as C
from pmodel_trainset import doctasks as D
from pmodel_trainset import nearhash as NH
from pmodel_trainset import prepview as PV

TOOL = Path(__file__).resolve().parents[1]
ROOT = TOOL.parents[1]
SRC = TOOL / "src" / "pmodel_trainset"


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    out = tmp_path_factory.mktemp("w") / "output"
    params = L.make_world(out)
    res = {}
    for src, p in params.items():
        rc, st, log = L.run("build", p, out, out.parent / f"run-{src}")
        assert rc == 0, log
        res[src] = st
    return out, params, res


def _rows(world, src, role):
    out, _p, res = world
    return L.records(out, res[src][role])


def _meas(world, src):
    out, _p, res = world
    return json.loads((out / res[src]["sft"] / "measures.json").read_text())


def test_build_runs_and_postcheck_passes(world):
    out, _p, res = world
    for src in ("law", "precedent"):
        for role in ("sft", "rl", "pref"):
            d = out / res[src][role]
            assert C.postcheck(d, out=out) == [], (src, role)
    print({src: {r: len(_rows(world, src, r)) for r in ("sft", "rl", "pref")} for src in res})


def test_boundary_names_in_ledger(world):
    law = _meas(world, "law")["trainset.ledger"]["dropped"]
    prec = _meas(world, "precedent")["trainset.ledger"]["dropped"]
    print("law", {k: v for k, v in law.items() if v}, "prec", {k: v for k, v in prec.items() if v})
    assert law["held_out"] >= 2 and law["distractor_of_held_out"] >= 2 and law["held_out_v01"] >= 2
    assert law["blocklist"] >= 2  # 차단목록 파생 층(T9 sft·rl 채널)
    assert prec["held_out"] == 4  # P2: T6(sft) + T7(sft) + T8(sft·rl)
    assert prec["marked"] >= 3 and prec["blocklist"] >= 3 and prec["eval_similar"] >= 2


def test_ts15_doc_unit_held_precedent_yields_nothing(world):
    """TS-15(문서 단위): 항목 열쇠가 빈 exclude_item 단위 판례(P2)에서 나온 T6·T7·T8 이 0."""
    for role in ("sft", "rl"):
        assert not [
            r for r in _rows(world, "precedent", role) if r["meta"]["source_doc_id"] == "prec:P2"
        ]
    for src in ("prec:P3", "prec:P4"):
        assert not [
            r for r in _rows(world, "precedent", "sft") if r["meta"]["source_doc_id"] == src
        ]


def test_ts01_article_number_matches_derive_and_b1p_seed_independent(world, tmp_path):
    """TS-01: T9 적격·오답 = derive articles.py(바이트 같은 사본) · B1′ 집합이 seed 파라미터와 무관."""
    assert (SRC / "articles.py").read_bytes() == (
        ROOT / "tools/derive/src/pmodel_derive/articles.py"
    ).read_bytes()
    sys.path.insert(0, str(ROOT / "tools/derive/src"))
    try:
        from pmodel_derive import tasks as DT  # noqa: PLC0415 — 시험에서만 derive 를 import
    finally:
        sys.path.remove(str(ROOT / "tools/derive/src"))
    txt = L.law_text(L.LAW1_ARTS)
    elig = A.eligible_keys(txt)
    for k in elig:
        assert D.distractors("law:L1", k, elig, 0) == DT.distractors("law:L1", k, elig, 0)
        assert D.shuffle("x", [k, "a", "b"], 3) == DT.shuffle("x", [k, "a", "b"], 3)
    assert (D.ARTICLE_TMPL, D.POLARITY_TMPL) == (DT.ARTICLE_TMPL, DT.POLARITY_TMPL)
    out, params, res = world
    p7 = dict(params["law"], seed=7)
    rc, st, log = L.run("build", p7, out, tmp_path / "r7")
    assert rc == 0, log
    m0 = _meas(world, "law")["trainset.ledger"]["dropped"]["distractor_of_held_out"]
    m7 = json.loads((out / st["sft"] / "measures.json").read_text())["trainset.ledger"]["dropped"]
    assert m7["distractor_of_held_out"] == m0


def test_ts02_polarity_split_matches_derive():
    sys.path.insert(0, str(ROOT / "tools/derive/src"))
    try:
        from pmodel_derive import tasks as DT  # noqa: PLC0415
    finally:
        sys.path.remove(str(ROOT / "tools/derive/src"))
    for _k, t in L.precedents():
        for sec in D.HOLDING_SECTION.findall(t):
            assert D.segments(sec) == DT.segments(sec)
            for s in D.segments(sec):
                assert D.judge_polarity(s) == DT.judge_polarity(s)
    assert D.SEGMENT.pattern == DT.SEGMENT.pattern and D.MARKS == DT.MARKS


def test_ts06_rl_chance_below_threshold(world):
    for src in ("law", "precedent"):
        rows = _rows(world, src, "rl")
        assert rows, src
        assert all(r["meta"]["task"]["chance"] < 0.25 for r in rows)
    ch = _meas(world, "precedent")["trainset.chance"]
    print("우연 정답률", ch)
    assert 0 < ch["reference_articles"] < 0.25


def test_ts08_deterministic_and_workers_independent(world, tmp_path):
    out, params, res = world
    out2 = tmp_path / "output"
    p2 = L.make_world(out2)
    rc, st, log = L.run("build", dict(p2["precedent"], num_workers=4), out2, tmp_path / "r")
    assert rc == 0, log
    for role in ("sft", "rl", "pref"):
        m1 = json.loads((out / res["precedent"][role] / "manifest.json").read_text())["content_id"]
        m2 = json.loads((out2 / st[role] / "manifest.json").read_text())["content_id"]
        assert m1 == m2, role


def test_ts20_prepview_bytes_same():
    for t in ("chunk", "derive", "mix"):
        assert (SRC / "prepview.py").read_bytes() == next(
            (ROOT / "tools" / t / "src").glob("*/prepview.py")
        ).read_bytes()
    assert (SRC / "typechecks.py").read_bytes() == (
        ROOT / "tools/derive/src/pmodel_derive/typechecks.py"
    ).read_bytes()
    assert PV.FLAGS


def test_ts14_nearhash_matches_pbench():
    sys.path.insert(0, str(ROOT / "tools/pbench/src"))
    try:
        from pmodel_pbench import final as PF  # noqa: PLC0415
        from pmodel_pbench import gen as PG  # noqa: PLC0415
        from pmodel_pbench import near as PN  # noqa: PLC0415
        from pmodel_pbench import norm as PNORM  # noqa: PLC0415
        from pmodel_pbench import qaunits as PQ  # noqa: PLC0415
    finally:
        sys.path.remove(str(ROOT / "tools/pbench/src"))
    assert (NH.SHINGLE_N, NH.BANDS, NH.ROWS, NH.GEN_MIN_BAND_HITS, NH.GEN_LEN_RATIO) == (
        PN.SHINGLE_N, PN.BANDS, PN.ROWS, PN.GEN_MIN_BAND_HITS, PN.GEN_LEN_RATIO
    )  # fmt: skip
    assert (NH.Q_SEP, NH.OPT_SEP, NH.SEP) == (PQ.Q_SEP, PQ.OPT_SEP, PNORM.SEP)
    texts = [
        L.ISSUE_P5,
        L.HOLDING_P7,
        D.ARTICLE_TMPL.format(law="가상법", title="보관의 기간"),
        "짧은 글",
        "O X",
    ]
    nd = type(
        "ND",
        (),
        {"short_min_words": 3, "answer_token_vocab": ["O", "X"], "missing": lambda self: []},
    )()
    for t in texts:
        for opts in ([], ["제2조", "제3조"]):
            assert NH.compare_key(t, opts, exam=True) == PF.compare_key(t, opts, exam=True)
            assert NH.compare_key(t, opts, exam=False) == PF.compare_key(t, opts, exam=False)
            assert NH.skip_reason(t, opts, 3, ["O", "X"]) == PN.skip_reason(t, opts, nd)
            assert NH.compose(NH.norm(t), [NH.norm(o) for o in opts]) == PN.compose(
                PNORM.norm(t), [PNORM.norm(o) for o in opts]
            )
        assert NH.bands_of(NH.norm(t)) == PN.bands_of(PNORM.norm(t))
        assert NH.derived_keys(t, "답", "제목") == [
            PNORM.key_question(t),
            PNORM.key_question_answer(t, "답"),
            PNORM.key_title_answer("제목", "답"),
        ]
    rows = L.near_entries()
    idx = NH.NearIndex.from_rows(rows, {"tmpl": {"affixes": {}}})
    pidx = PG.NearIdx(rows, {"tmpl": {"affixes": {}}})
    for q, opts in [
        (
            D.POLARITY_TMPL.format(issue=L.ISSUE_P5.removesuffix("(적극)").strip()),
            list(D.POLARITY_OPTIONS),
        ),
        (D.SUMMARY_TMPL.format(holding=L.HOLDING_P7), []),
        (
            D.SUMMARY_TMPL.format(
                holding="전혀 다른 가상 사건의 판시사항에 관한 긴 글입니다 여러 낱말"
            ),
            [],
        ),
        ("짧은 글", []),
    ]:
        it = {
            "prompt": {"question": q, "options": [{"text": o} for o in opts]},
            "answer": {"text": "x"},
        }
        mine = NH.near_check(q, opts, idx, short_min_words=3, answer_token_vocab=["O", "X"]).near
        theirs = PG.near_human(it, pidx, set(), nd)
        assert mine == theirs, q
    bad = dict(NH.RULES, bands=8)
    assert NH.rules_problems(bad), "밴드 수가 다른 색인 규칙은 거부"


def test_negative_control_near_rules_rejected(tmp_path):
    out = tmp_path / "output"
    p = L.make_world(out)
    ni = L.near_index(out, rules={**NH.RULES, "bands": 8, "tmpl": {"affixes": {}}})
    f = C.precheck("build", dict(p["law"], near_index=ni), out)
    print("근접 규칙 판 다름 →", [(x.item, x.error) for x in f])
    assert any(x.item == "inputs.near_rules_known" and x.error == "input_invalid" for x in f)


def test_negative_control_blocklist_check_off_is_caught(world, tmp_path):
    """TS-03 음성 대조: 차단목록 대조를 끈 판(사본 몸에서 by_text 의 파생 층 대조를 지움)이 지은 산출을 사후 검사가 잡음."""
    out, params, _res = world
    src = tmp_path / "src"
    shutil.copytree(TOOL / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_trainset/boundary.py"
    body = f.read_text(encoding="utf-8")
    f.write_text(
        body.replace("if any(k in self.block_keys for k in keys):", "if False:", 1),
        encoding="utf-8",
    )
    rc, st, log = L.run("build", params["law"], out, tmp_path / "neg", src=src)
    items = sorted({x["item"] for x in st.get("failures", [])})
    print("차단목록 대조 끔 →", rc, st.get("error_type"), items)
    assert rc != 0 and st["error_type"] == "postcheck_failed" and "split.no_blocklist_hit" in items


def test_negative_control_held_doc_check_off_is_caught(world, tmp_path):
    """TS-15 음성 대조: 문서째 보존 판정을 끄면(항목 열쇠 있는 단위만 보게) split.no_registered_docs 가 잡음."""
    out, params, _res = world
    src = tmp_path / "src"
    shutil.copytree(TOOL / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_trainset/boundary.py"
    body = f.read_text(encoding="utf-8")
    f.write_text(
        body.replace(
            '            elif not ik or pol == "exclude_doc":\n                v.whole_docs.add(did)\n            else:',
            '            elif not ik or pol == "exclude_doc":\n                pass\n            else:',
            1,
        ),
        encoding="utf-8",
    )
    rc, st, log = L.run("build", params["precedent"], out, tmp_path / "neg", src=src)
    items = sorted({x["item"] for x in st.get("failures", [])})
    print("문서째 보존 끔 →", rc, items)
    assert rc != 0 and "split.no_registered_docs" in items


def test_negative_control_four_choice_to_rl_is_caught(world, tmp_path):
    """TS-06 음성 대조: 4지 과제(우연 0.25)를 강화학습에 내게 하면 trainset.chance_below 가 잡음."""
    out, params, _res = world
    src = tmp_path / "src"
    shutil.copytree(TOOL / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_trainset/build.py"
    body = f.read_text(encoding="utf-8")
    f.write_text(
        body.replace("CHANCE_OPEN = 0.0", "CHANCE_OPEN = 0.25", 1).replace(
            "        if chance >= CHANCE_MAX:\n", "        if chance > 1:\n", 1
        ),
        encoding="utf-8",
    )
    rc, st, log = L.run("build", params["law"], out, tmp_path / "neg", src=src)
    items = sorted({x["item"] for x in st.get("failures", [])})
    print("4지 강화학습 →", rc, items)
    assert rc != 0 and "trainset.chance_below" in items


def test_killed_after_first_output_then_resumed(world, tmp_path):
    """일부러 죽였다가 재개: 첫 산출(sft)을 확정한 직후 프로세스를 죽인 판 → 그대로 다시 돌리면 셋이 다 서고 sft 는 같은 산출물."""
    out, params, res = world
    src = tmp_path / "src"
    shutil.copytree(TOOL / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_trainset/cli.py"
    body = f.read_text(encoding="utf-8")
    f.write_text(
        body.replace(
            '        res["cached"][role] = False\n',
            '        res["cached"][role] = False\n        if role == "sft":\n            import os; os._exit(9)\n',
            1,
        ),
        encoding="utf-8",
    )
    out2 = tmp_path / "output"
    p2 = L.make_world(out2)
    rc, st, _log = L.run("build", p2["law"], out2, tmp_path / "k1", src=src)
    assert rc == 9 and not st
    rc, st, log = L.run("build", p2["law"], out2, tmp_path / "k2")
    assert rc == 0, log
    for role in ("sft", "rl", "pref"):
        a = json.loads((out / res["law"][role] / "manifest.json").read_text())["content_id"]
        b = json.loads((out2 / st[role] / "manifest.json").read_text())["content_id"]
        assert a == b, role
    rc, st3, _log = L.run("build", p2["law"], out2, tmp_path / "k3")
    assert rc == 0 and st3["cached"] == {"sft": True, "rl": True, "pref": True}


def test_sample_limit_runs(world, tmp_path):
    out, params, _res = world
    rc, st, log = L.run("build", dict(params["precedent"], limit=3), out, tmp_path / "s")
    assert rc == 0, log
    m = json.loads((out / st["sft"] / "measures.json").read_text())
    assert m["trainset.sample"]["units_taken"] == 3 and m["trainset.extrapolated_full"] is not None


def test_task_source_misfit_rejected(world):
    out, params, _res = world
    f = C.precheck("build", dict(params["law"], tasks=["holding_polarity"]), out)
    assert any(x.item == "params.schema" and "원천" in x.message for x in f)
    f = C.precheck(
        "build", dict(params["law"], tasks=["deadline_calc"]), out
    )  # 회차 5: 구현됨 — 규칙당 상한이 없으면 param_invalid
    assert not any(x.error == "param_value_not_implemented" for x in f)
    assert any(x.item == "params.schema" and "per_rule_max" in x.message for x in f)


def test_eyeball_samples(world):
    """산출을 눈으로 — 과제마다 한 줄씩 출력(-s 로 봄)."""
    seen = Counter()
    for src in ("law", "precedent"):
        for role in ("sft", "rl"):
            for r in _rows(world, src, role):
                if seen[(role, r["task_name"])]:
                    continue
                seen[(role, r["task_name"])] += 1
                print(f"[{role}] {r['id']}\n  U: {r['messages'][0]['content']!r}")
                if role == "sft":
                    print(f"  A: {r['messages'][1]['content']!r}")
                else:
                    print(
                        f"  기대: {r['meta']['reward']['expected']!r} ({r['meta']['reward']['verifier_ref']})"
                    )
    assert len(seen) == 5 + 3


def test_data_engineer_findings_rules():
    """data-engineer 건조 실행 검증(2026-11-16)이 찾은 꼴 — T10 낱말 자름 · T8 가짜 이름·「및」 끊김 · T6 자리표 판결요지."""
    for body in (
        "100세대 이상",
        "700세제곱미터",
        "4ㆍ16세월호 참사",
        "2회계연도",
        "50초과",
        "1분기마다",
        "1배출권",
    ):
        _why, slot = D.cloze_slot("d", "제1조", body, 0)
        assert slot is None, (body, slot)
    assert D.cloze_slot("d", "제1조", "19세 이상인 사람", 0)[1][2] == "19세"
    fake = "구 소득세법(1994. 12. 22. 법률 제4803호 부칙 제2조로 폐지) 제160조"
    assert D.reference_keys(fake)[1] == "reference_unparsed"
    assert D.reference_keys("채무자 회생 및 파산에 관한 법률 제382조")[1] == "reference_unparsed"
    assert D.reference_keys("형법 제250조, 제251조 / 같은 법 제30조")[1] is None
    assert D.reference_keys("도로교통법 시행령 제5조")[0] == ["도로교통법시행령|제5조"]
    t = L.prec_text("가상 쟁점에 관한 사례", "판결요지는 작성하지 않았습니다.", "가상법 제2조")
    c = next(
        D.precedent_cands(
            {"id": "prec:Z", "source": "precedent", "text": t}, {"holding_to_summary"}
        )
    )
    assert c.reason == "section_missing"
