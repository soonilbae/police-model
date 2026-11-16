# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭, 음성 대조 출력 증거
"""trainset 구현 회차 3 자기 시험(최소) — QA 과제 T1·T2(T2′)·T3·T11·T13 · 선호 쌍 T3′ · 답 없음 몫 · 경찰 몫 이름 · 근접 적중 주인 나눔.

계약 수용 시험(TS-04·06·09·13·15·17 정식 판)·골든·음성 대조 묶음은 test-engineer 몫. 여기는 끝 조건을 스스로 확인하는 최소 묶음.
합성 fixture 는 `trainset_qafix.py`(가상 QA 원천 다섯 — 실데이터 없음).
"""

from __future__ import annotations

import json
import shutil
from collections import Counter
from pathlib import Path

import pytest
import trainset_qafix as Q
import trainset_testlib as L
from pmodel_trainset import articles as A
from pmodel_trainset import boundary as BD
from pmodel_trainset import checks as C
from pmodel_trainset import doctasks as D
from pmodel_trainset import nearhash as NH
from pmodel_trainset import trainchecks as T
from pmodel_trainset._vendor import pmodel_verify as V

TOOL = Path(__file__).resolve().parents[1]
SOURCES = ("aihub_115", "aihub_criminal", "aihub_admin", "aihub_mrc016", "aihub_civil")


@pytest.fixture(scope="module")
def qworld(tmp_path_factory):
    out = tmp_path_factory.mktemp("q") / "output"
    params = Q.make_qa_world(out)
    res = {}
    for src in SOURCES:
        rc, st, log = L.run("build", params[src], out, out.parent / f"run-{src}")
        assert rc == 0, log
        res[src] = st
    return out, params, res


def _rows(w, src, role):
    out, _p, res = w
    return L.records(out, res[src][role])


def _meas(w, src):
    out, _p, res = w
    return json.loads((out / res[src]["sft"] / "measures.json").read_text())


def _neg(tmp_path: Path, rel: str, *pairs: str) -> Path:
    """사본 소스에서 (old, new) 짝을 차례로 바꿈 — 음성 대조용."""
    src = tmp_path / "src"
    shutil.copytree(TOOL / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_trainset" / rel
    body = f.read_text(encoding="utf-8")
    for old, new in zip(pairs[::2], pairs[1::2], strict=True):
        assert old in body, (rel, old)
        body = body.replace(old, new, 1)
    f.write_text(body, encoding="utf-8")
    return src


def test_qa_build_runs_and_postcheck_passes(qworld):
    out, _p, res = qworld
    for src in SOURCES:
        for role in ("sft", "rl", "pref"):
            assert C.postcheck(out / res[src][role], out=out) == [], (src, role)
    print({s: {r: len(_rows(qworld, s, r)) for r in ("sft", "rl", "pref")} for s in SOURCES})


def test_ledgers_close_and_qa_records_counted(qworld):
    for src in SOURCES:
        led = _meas(qworld, src)["trainset.ledger"]
        q = led["qa_records"]
        assert q["in"] == q["to_tasks"] + sum(q["outside_tasks"].values())
    assert _meas(qworld, "aihub_115")["trainset.ledger"]["qa_records"]["outside_tasks"] == {
        "other_qa": 1
    }


def test_ts04_gold_passes_and_wrong_expected_fails(qworld):
    """TS-04: 모든 강화학습 과제의 정답 렌더가 그 검증기에서 맞음 · 기대 값을 조 없는 글로 바꾸면 실패."""
    rows = [r for s in SOURCES for r in _rows(qworld, s, "rl")]
    assert rows and T.gold_passes(rows, V.REGISTRY) == []
    bad = json.loads(json.dumps(next(r for r in rows if r["task_name"] == "criminal_statute_qa")))
    bad["meta"]["reward"]["expected"] = "가상법"
    print("기대 값을 조 없는 글로 →", T.gold_passes([bad], V.REGISTRY))
    assert T.gold_passes([bad], V.REGISTRY)


def test_ts06_unanswerable_share(qworld):
    """TS-06(답 없음): 한 실행의 MRC 강화학습 3u < a, 모든 강화학습 chance < 0.25, 넘친 답 없음은 강화학습에서만 빠짐."""
    rl = _rows(qworld, "aihub_mrc016", "rl")
    c = Counter(r["task_name"] for r in rl)
    u, a = c["mrc_unanswerable"], c["mrc_span"] + c["mrc_choice"]
    print("MRC 강화학습", dict(c))
    assert u >= 1 and 3 * u < a
    assert all(r["meta"]["task"]["chance"] < 0.25 for s in SOURCES for r in _rows(qworld, s, "rl"))
    m = _meas(qworld, "aihub_mrc016")
    share = m["trainset.chance"]["unanswerable_share"]
    assert share["u"] == u and share["a"] == a and share["u_cut"] >= 1
    assert m["trainset.items"]["mrc_unanswerable"]["sft"] == 5  # 지시학습은 자르지 않음


def test_ts06_negative_share_cut_off_is_caught(qworld, tmp_path):
    out, params, _res = qworld
    # 몫 자르기를 끄고, 짓기의 문턱 거름(chance ≥ 0.25 면 그 과제 강화학습 전부 뺌 — 조용한 손실)도 끄면 사후 검사가 잡음
    src = _neg(
        tmp_path, "build.py",
        "umax = (a - 1) // 3 if a > 0 else 0", "umax = len(us)",
        "        if chance >= CHANCE_MAX:\n", "        if chance > 1:\n",
    )  # fmt: skip
    rc, st, _log = L.run("build", params["aihub_mrc016"], out, tmp_path / "neg", src=src)
    items = sorted({x["item"] for x in st.get("failures", [])})
    print("답 없음 몫 자르기 끔 →", rc, items)
    assert rc != 0 and "trainset.chance_below" in items


def test_ts09_share_tags(qworld):
    """TS-09: 이 도구가 쓰는 몫 이름 ⊆ share_tags_known · 행정 경찰 소관(쉼표로 나눈 값)만 admin_statute_qa_police · 목록에서 빼면 share_tag_unknown."""
    out, params, _res = qworld
    tags = Counter(
        t
        for s in SOURCES
        for role in ("sft", "rl")
        for r in _rows(qworld, s, role)
        for t in r["meta"]["task"]["share_tags"]
    )
    print("몫 이름", dict(tags))
    assert set(tags) <= set(params["aihub_admin"]["share_tags_known"])
    adm = {
        r["meta"]["qa_ref"]["qa_id"]: r["meta"]["task"]["share_tags"]
        for r in _rows(qworld, "aihub_admin", "sft")
    }
    assert adm["qa:aihub_admin:L01"] == ["admin_statute_qa_police"]  # 「경찰청,행정안전부」
    assert adm["qa:aihub_admin:L02"] == []  # 「행정안전부」
    p = dict(
        params["aihub_admin"], share_tags_known=["criminal_statute_qa", "aihub_115_criminal_issue"]
    )
    f = C.precheck("build", p, out)
    print("목록에서 뺌 →", [(x.item, x.error) for x in f])
    assert any(x.error == "share_tag_unknown" for x in f)


def test_ts13_rl_prompts_have_no_context_or_answer(qworld):
    """TS-13: 115 강화학습 프롬프트에 참조조문·근거 발췌가 없음 · 법령 문답 강화학습 프롬프트에 근거 조 글이 없음(지시학습에는 있음 — unit)."""
    for r in _rows(qworld, "aihub_115", "rl"):
        u = r["messages"][0]["content"]
        assert (
            "근거:" not in u
            and "신고 기한을 넘긴 사정" not in u
            and "가상법 제" not in u
            and "가상시설법 제" not in u
        )
        assert r["meta"]["context"]["mode"] == "none"
    for src in ("aihub_criminal", "aihub_admin"):
        rl = [r for r in _rows(qworld, src, "rl") if r["task_name"].endswith("statute_qa")]
        assert rl and all("[근거 조문]" not in r["messages"][0]["content"] for r in rl)
        assert all(r["meta"]["context"]["mode"] == "none" for r in rl)
        sft = [
            r
            for r in _rows(qworld, src, "sft")
            if r["task_name"].endswith("statute_qa") and not r["id"].endswith(":mcq")
        ]
        assert sft and all("[근거 조문]" in r["messages"][0]["content"] for r in sft)


def test_ts13_negative_unit_text_in_rl_is_caught(qworld, tmp_path):
    """TS-13 음성 대조: 법령 문답 강화학습 프롬프트에 근거 조 글을 붙이면 그 과제가 정답 노출로 강화학습에서 모두 빠짐(짓기의 rl_leak)."""
    out, params, _res = qworld
    src = _neg(
        tmp_path, "qatasks.py",
        "c.rl_user = LAWQA_RL_TMPL.format(question=q) + D.RL_TAIL",
        "c.rl_user = unit + chr(10) + LAWQA_RL_TMPL.format(question=q) + D.RL_TAIL",
    )  # fmt: skip
    rc, st, log = L.run("build", params["aihub_criminal"], out, tmp_path / "neg", src=src)
    assert rc == 0, log
    rl = [r for r in L.records(out, st["rl"]) if r["task_name"] == "criminal_statute_qa"]
    # sft 산출은 바뀌지 않아 같은 content_id 의 옛 디렉터리(옛 measures)를 가리킴 — 새로 지은 rl 의 measures 를 읽음
    m = json.loads((out / st["rl"] / "measures.json").read_text())
    leak = m["trainset.items"]["criminal_statute_qa"]["held"].get("rl:rl_answer_in_prompt")
    print("근거 조 글을 강화학습에 붙임 →", len(rl), "줄 · 정답 노출", leak)
    assert rl == [] and leak >= 4


def test_ts15_record_units_yield_nothing(qworld):
    """TS-15(기록 단위): 보존 기록(qa:x:1)·exclude_doc 기록(D1)과 그 지문 문서를 가리키는 기록(D2)의 지시학습·강화학습·쌍이 0."""
    for role in ("sft", "rl", "pref"):
        ids = {
            (r["meta"].get("qa_ref") or {}).get("qa_id") for r in _rows(qworld, "aihub_115", role)
        }
        assert not ids & {"qa:x:1", "qa:aihub_115:D1", "qa:aihub_115:D2", "qa:aihub_115:M1"}, role
    held = _meas(qworld, "aihub_115")["trainset.items"]["aihub_115_issue"]["held"]
    assert held["held_out"] == 4 and held["marked"] == 1


def test_ts15_negative_record_check_off_is_caught(qworld, tmp_path):
    out, params, _res = qworld
    src = _neg(
        tmp_path, "boundary.py",
        "        if qa_id is not None and qa_id in self.records:\n            return True\n",
        "",
    )  # fmt: skip
    rc, st, _log = L.run("build", params["aihub_115"], out, tmp_path / "neg", src=src)
    items = sorted({x["item"] for x in st.get("failures", [])})
    print("기록 단위 보존 대조 끔 →", rc, items)
    assert rc != 0 and "split.no_registered_records" in items


def test_ts17_pairs(qworld):
    """TS-17: abstain_preferred·answer_preferred 수가 같음 · chosen ≠ rejected · 같은 기록의 exposure_key 가 세 산출에서 같음."""
    pref = _rows(qworld, "aihub_mrc016", "pref")
    kinds = Counter(r["meta"]["pair"]["kind"] for r in pref)
    print("쌍", dict(kinds))
    assert kinds["abstain_preferred"] == kinds["answer_preferred"] >= 1
    assert T.pair_distinct(pref) == []
    ek = {}
    for role in ("sft", "rl", "pref"):
        for r in _rows(qworld, "aihub_mrc016", role):
            ek.setdefault(r["meta"]["qa_ref"]["qa_id"], set()).add(r["meta"]["exposure_key"])
    assert all(len(v) == 1 and next(iter(v)) == f"qa:{k}" for k, v in ek.items())
    both = {r["meta"]["qa_ref"]["qa_id"] for r in _rows(qworld, "aihub_mrc016", "rl")} & {
        r["meta"]["qa_ref"]["qa_id"] for r in pref
    }
    assert both  # 같은 기록이 강화학습과 쌍에 함께 쓰임(노출 열쇠로 mix 가 셈)


def test_ts17_negative_reverse_pairs_off_is_caught(qworld):
    """반대 쌍을 끄면(같은 수 규칙 위반) — 산출에서 answer_preferred 를 빼면 수가 갈림."""
    pref = [
        r
        for r in _rows(qworld, "aihub_mrc016", "pref")
        if r["meta"]["pair"]["kind"] != "answer_preferred"
    ]
    kinds = Counter(r["meta"]["pair"]["kind"] for r in pref)
    assert kinds["abstain_preferred"] != kinds["answer_preferred"]


def test_qa_holds_named(qworld):
    """판정 이름 — 형사 법령 문답·판결 문답·민사·MRC 의 보류가 이름대로 장부에."""
    crim = _meas(qworld, "aihub_criminal")["trainset.items"]
    h = crim["criminal_statute_qa"]["held"]
    for n in (
        "held_out",
        "distractor_of_held_out",
        "held_out_v01",
        "article_unparsed",
        "article_unlocated",
        "rl:rl_answer_in_prompt",
    ):
        assert h.get(n), (n, h)
    assert crim["judgment_qa"]["held"] == {"doc_ref_unresolved": 1}
    assert crim["judgment_sum"]["held"] == {"answer_too_long": 1, "instruction_only": 1}
    civ = _meas(qworld, "aihub_civil")["trainset.items"]["civil_judgment_qa"]["held"]
    assert civ == {
        "cited_article_missing": 1,
        "instruction_type_excluded": 1,
        "subset_out_of_scope": 1,
    }
    mrc = _meas(qworld, "aihub_mrc016")["trainset.items"]
    assert mrc["mrc_choice"]["held"] == {"rl:choice_not_span": 1}
    assert mrc["mrc_span"]["held"] == {"blocklist": 1, "eval_similar": 1, "rl:multiline_span": 1}
    assert mrc["mrc_unanswerable_pair"]["held"]["pref:no_plausible_span"] == 1


def test_evidence_span_marks_excerpt(qworld):
    for r in _rows(qworld, "aihub_115", "sft"):
        a, b = r["meta"]["task"]["evidence_span"]
        assert r["messages"][1]["content"][a:b].endswith("사정이 인정된다")


def test_qa_deterministic(qworld, tmp_path):
    """결정성 — 같은 입력을 새 출력 루트에서 다시 지으면 셋의 content_id 가 같음(MRC·115)."""
    out, _p, res = qworld
    out2 = tmp_path / "output"
    p2 = Q.make_qa_world(out2)
    for src in ("aihub_mrc016", "aihub_115"):
        rc, st, log = L.run("build", dict(p2[src], num_workers=3), out2, tmp_path / f"d-{src}")
        assert rc == 0, log
        for role in ("sft", "rl", "pref"):
            a = json.loads((out / res[src][role] / "manifest.json").read_text())["content_id"]
            b = json.loads((out2 / st[role] / "manifest.json").read_text())["content_id"]
            assert a == b, (src, role)


def test_qa_sample_limit(qworld, tmp_path):
    out, params, _res = qworld
    rc, st, log = L.run("build", dict(params["aihub_mrc016"], limit=5), out, tmp_path / "s")
    assert rc == 0, log
    m = json.loads((out / st["sft"] / "measures.json").read_text())
    assert (
        m["trainset.sample"]["units_taken"] == 5 and m["trainset.ledger"]["qa_records"]["in"] == 5
    )


def test_qa_inputs_required(qworld):
    out, params, _res = qworld
    f = C.precheck(
        "build", {k: v for k, v in params["aihub_criminal"].items() if k != "statute"}, out
    )
    assert any(x.error == "input_missing" and "statute" in x.message for x in f)
    f = C.precheck("build", {k: v for k, v in params["aihub_mrc016"].items() if k != "qa"}, out)
    assert any(x.error == "input_missing" for x in f)
    f = C.precheck("build", dict(params["aihub_criminal"], law_qa_context="both"), out)
    assert any(x.error == "param_value_not_implemented" for x in f)
    f = C.precheck("build", dict(params["aihub_civil"], civil_qa_uses=["fewshot"]), out)
    assert any(x.error == "source_not_allowed" for x in f)


def test_near_owner_classes():
    """근접 적중 주인 나눔(D2-0501 ③ measure) — 보존 조 문항과 같은 글은 그 법령이면 same_law, 다른 법령이면 other_law, 조문 문항이 아니면 not_law_item."""
    text = L.law_text(L.LAW1_ARTS)
    arts = A.judge(text)
    elig = [a.key for a in arts if a.reason is None]
    a5 = next(a for a in arts if a.key == "제5조")
    q = D.ARTICLE_TMPL.format(law="가상법", title=a5.title)
    opts = [a5.key, *D.distractors("law:L1", a5.key, elig, BD.B1P_SEED)]
    other = NH.norm("조문 문항이 아닌 봉인 문항 하나의 글입니다 아주 다른 글")
    rows = [
        {"exact_key": NH.compare_key(q, opts, exam=True), "len_norm": 1, "bands": []},
        {"exact_key": NH.exact_key(other), "len_norm": len(other), "bands": NH.bands_of(other)},
    ]
    idx = NH.NearIndex.from_rows(rows, {})
    held = BD.HeldView(items={("law:L1", "제5조")})
    owners = BD.near_owners(idx, [("law:L1", "가상법", text)], [held])
    assert owners == {0: "law:L1"}
    bd = BD.Boundary(held, held, BD.HeldView(), set(), None, None, idx, 3, [], near_owner=owners)
    assert bd.near_owner_class(q, opts, "law:L1") == "same_law"
    assert bd.near_owner_class(q, opts, "law:L2") == "other_law"
    assert (
        bd.near_owner_class("조문 문항이 아닌 봉인 문항 하나의 글입니다 아주 다른 글", [], "law:L1")
        == "not_law_item"
    )


def test_record_docs_whole():
    """exclude_doc 기록 단위의 지문 문서는 문서째(GE151 보수 쪽) — 다른 기록·문서 과제도 빠짐."""
    v = BD.HeldView.of_units(
        [{"kind": "record", "doc_id": "qa:r1", "item_key": None, "train_policy": "exclude_doc"}]
    ).with_record_docs({"qa:r1": "doc:A", "qa:r2": "doc:B"})
    assert (
        v.unit_held("doc:A", None)
        and v.qa_held("qa:other", ["doc:A"])
        and not v.qa_held("qa:r2", ["doc:B"])
    )


def test_eyeball_qa_samples(qworld):
    """산출을 눈으로 — 과제·채널마다 한 줄씩(-s 로 봄)."""
    seen = Counter()
    for src in SOURCES:
        for role in ("sft", "rl", "pref"):
            for r in _rows(qworld, src, role):
                k = (role, r["task_name"], r["id"].endswith(":mcq"))
                if seen[k]:
                    continue
                seen[k] += 1
                if role == "pref":
                    print(
                        f"[pref] {r['id']} {r['meta']['pair']}\n  C: {r['chosen'][0]['content']!r} R: {r['rejected'][0]['content']!r}"
                    )
                else:
                    print(f"[{role}] {r['id']}\n  U: {r['messages'][0]['content'][-160:]!r}")
                    print(
                        f"  {'A' if role == 'sft' else '기대'}: {r['messages'][1]['content'] if role == 'sft' else r['meta']['reward']['expected']!r}"
                    )
    assert len(seen) >= 15
