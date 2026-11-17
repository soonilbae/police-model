# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭
"""trainset 구현 회차 5 자기 시험(최소) — 규칙 계산 T14 · `sheet`(rule_table) · 에이전트 판정 파일 관문(D2-0520 ①②) · 회차 4 후속(D2-0520 ④).

계약 수용 시험(TS-10·TS-13·TS-18·TS-19 정식 판)·골든·음성 대조 묶음은 test-engineer 몫. 여기는 끝 조건을 스스로 확인하는 최소 묶음.
법령 글은 공공 저작물인 법령 원문(trainset_calcfix — 규칙표 조 sha 를 맞추려고), 019·해석례는 지어낸 가상 글.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
import test_trainset_r4 as R4
import trainset_calcfix as FX
import trainset_qafix as Q
import trainset_testlib as L
from pmodel_trainset import build as BL
from pmodel_trainset import calctasks as CT
from pmodel_trainset import checks as C
from pmodel_trainset import datecalc as DC
from pmodel_trainset import holidays as HD
from pmodel_trainset import interp as IP
from pmodel_trainset import review as RV
from pmodel_trainset import rules_calc as RC

S019 = "aihub_019"
HELD_RULE = (
    "minor_offense_fine_10d"  # 경범죄 처벌법 제8조를 보존 조로 둠 → 이 규칙은 과제·시트에 없음
)
#: (형사소송법 조를 보존으로 두면 fixture 문서의 조가 적어 제66조가 보존 문항의 오답 보기(B1′)로 뽑혀 형사 규칙 전부가 빠짐 — 실데이터 건조 실행에서 따로 봄)
FAIL_RULE = "crim_appeal_7d"  # 판정자 하나가 풀이 예시 하나를 「틀림」 → 이 규칙만 보류
PER_RULE = 10


def rule(**kw: Any) -> dict[str, Any]:
    return {"value": 7, "unit": "day", "first_day": "excluded", "end_rule": "extend", **kw}


# ───────────────────────────── 단위 ─────────────────────────────


def test_datecalc_rules():
    # 초일 불산입 + 말일이 설 연휴(2022-01-31~02-02) → 다음 평일로
    r = DC.calc(rule(), dt.date(2022, 1, 24))
    assert r.count_from == dt.date(2022, 1, 25) and r.raw_end == dt.date(2022, 1, 31)
    assert r.end == dt.date(2022, 2, 3) and [d.isoformat() for d, _w in r.skipped] == [
        "2022-01-31",
        "2022-02-01",
        "2022-02-02",
    ]
    # 토·일 → 월요일
    assert DC.calc(rule(), dt.date(2023, 7, 31)).end == dt.date(2023, 8, 7)
    # 월 기간 — 해당일이 없는 달은 그 달 말일(민법 제160조 제3항)
    assert DC.calc(rule(value=1, unit="month"), dt.date(2023, 1, 30)).raw_end == dt.date(
        2023, 2, 28
    )
    assert DC.calc(rule(value=1, unit="month"), dt.date(2023, 2, 28)).raw_end == dt.date(
        2023, 3, 31
    )
    # 연 기간 — 기산일 해당일의 전날(제160조 제2항)
    assert DC.calc(rule(value=1, unit="year"), dt.date(2022, 3, 9)).raw_end == dt.date(2023, 3, 9)
    # 초일 산입·불연장(시효·구속기간 꼴) — 말일이 토요일이어도 그대로
    nx = DC.calc(rule(first_day="included", end_rule="no_extend"), dt.date(2023, 7, 29))
    assert nx.end == nx.raw_end == dt.date(2023, 8, 4) and nx.closed_kept is None
    nx = DC.calc(rule(first_day="included", end_rule="no_extend"), dt.date(2023, 7, 30))
    assert nx.end == dt.date(2023, 8, 5) and nx.closed_kept == "토요일" and not nx.extended
    with pytest.raises(ValueError):
        DC.calc(rule(value=1, unit="year"), dt.date(2024, 6, 1))  # 표 범위 밖 만료일은 만들지 않음


def test_constant_tables_clean():
    assert HD.problems() == []
    assert RC.problems(list(CT.TEMPLATES)) == []
    assert 10 <= len(RC.RULES) <= 20 and len(CT.TEMPLATES) >= 4
    assert HD.closed_why(dt.date(2023, 5, 29)) == "대체공휴일(부처님 오신 날)"
    assert HD.closed_why(dt.date(2021, 6, 6)) == "현충일(일요일)"
    for law, art in RC.ARTICLE_SHA256:
        assert RC.article_key(law, art).endswith("|" + art)


def test_best_constant_set_chance():
    exp = [
        ["항소기각"],
        ["항소기각", "징역"],
        ["징역"],
        ["청구기각"],
        ["청구기각"],
        ["항소기각", "징역"],
    ]
    most = BL.set_chance(exp, "label")
    best = BL.best_set_chance(exp, "label")
    assert best >= most and best > 0  # 최선 상수 ≥ 가장 흔한 집합
    assert BL.best_set_chance([], "label") == 0.0


def _law_docs(text_of: dict[tuple[str, str], str] | None = None) -> list[dict[str, Any]]:
    docs = []
    for i, (law, arts) in enumerate(sorted(FX.LAW_ARTS.items())):
        body = "\n\n".join(f"## {a} ({t})\n{(text_of or {}).get((law, a), b)}" for a, t, b in arts)
        docs.append(
            L._doc(f"law:C{i:02d}", "law", "law_main", f"# {law}\n\n{body}", {"법령명_한글": law, "법령키": f"C{i:02d}"})  # noqa: SLF001
        )  # fmt: skip
    return docs


def test_rule_article_changed_is_caught():
    ld = CT.LawDocs.of_docs(_law_docs())
    assert CT.article_problems(ld) == []
    bad = CT.LawDocs.of_docs(
        _law_docs({("형사소송법", "제358조"): "항소의 제기기간은 14일로 한다."})
    )
    probs = CT.article_problems(bad)
    assert len(probs) == 1 and "rule_article_changed" in probs[0] and "제358조" in probs[0]


# ───────────────────────────── 규칙 계산 세계 ─────────────────────────────


def make_calc_world(out: Path) -> dict[str, Any]:
    docs = _law_docs()
    held = next(d["id"] for d in docs if d["metadata"]["src"]["법령명_한글"] == "경범죄 처벌법")
    units = [*L._units(False), {"unit_id": f"item:{held}#제8조", "kind": "item", "source": "law", "doc_id": held,  # noqa: SLF001
             "item_key": "제8조", "group_id": f"group:{held}#제8조", "reason": "item_sample", "train_policy": "exclude_item"}]  # fmt: skip
    units = sorted(units, key=lambda u: u["unit_id"])
    head = {"version": "v0", "purpose": "study", "rules_version": "fixture", "seed": 0, "regroup_keys": [],
            "sources": ["aihub_115", "law", "precedent"], "inputs": [], "counts": {"units": len(units)}}  # fmt: skip
    reg = L.write_artifact(out, tool="pbench", name="id-registry-study-v0", type_="id_registry",
                           shards={"units": units}, jsons={"registry.json": head})  # fmt: skip
    regf = L.write_artifact(out, tool="pbench", name="id-registry-v01", type_="id_registry",
                            shards={"units": units}, jsons={"registry.json": dict(head, version="v0.1")})  # fmt: skip
    cl = L.clean(out, "law", docs, reg)
    mk = Q.qa_marks(out, [cl["content_id"]], [])
    common = {"marks": mk, "registry": reg, "registry_final": regf,
              "blocklist": L.blocklist(out, "blocklist-v01", ids=[], derived=[]), "near_index": L.near_index(out)}  # fmt: skip
    rc = {"per_rule_max": PER_RULE, "reviewers": 2, "filled_path": None, "filled_sha256": None}
    build = L.build_params(
        {**common, "clean": cl, "verifiers": L.verifier_bundle(out)},
        ["deadline_calc"],
        rule_calc=rc,
    )
    sheet = {**common, "frame": "rule_table", "statute": cl}
    return {"build": build, "sheet": sheet}


@pytest.fixture(scope="module")
def w5(tmp_path_factory):
    out = tmp_path_factory.mktemp("r5") / "output"
    p = make_calc_world(out)
    rc, st, log = L.run("sheet", p["sheet"], out, out.parent / "run-sheet")
    assert rc == 0, log
    return out, p, st


def _measures(out: Path, rel: str) -> dict[str, Any]:
    return json.loads((out / rel / "measures.json").read_text(encoding="utf-8"))


def test_calc_pending_holds_all(w5):
    out, p, _st = w5
    rc, st, log = L.run("build", p["build"], out, out.parent / "run-pending")
    assert rc == 0, log
    assert not [r for r in L.records(out, st["sft"]) if r["task_name"] == "deadline_calc"]
    m = _measures(out, st["sft"])
    led = m["trainset.ledger"]["by_input"]["deadline_calc.sft"]
    n_rules = len(RC.RULES)
    assert led["in"] == n_rules * PER_RULE and led["out"] == 0
    assert led["dropped"]["held_out"] == PER_RULE  # 보존 조(경범죄 처벌법 제8조)에 기대는 규칙
    assert led["dropped"]["review_pending"] == (n_rules - 1) * PER_RULE
    rcm = m["trainset.rule_calc"]
    assert set(rcm["rules"]) == {r["rule_id"] for r in RC.RULES}
    assert all(
        max(x["templates"].values()) <= -(-PER_RULE // len(CT.TEMPLATES))
        for x in rcm["rules"].values()
    )
    assert m["trainset.review"]["deadline_calc"]["status"] == "pending"


def test_rule_table_sheet(w5):
    out, _p, st = w5
    d = out / st["sheet"]
    assert not RV.sheet_fields(d)
    head, rows, keys = RV.read_sheet(d)
    kinds = [r["kind"] for r in rows]
    n = len(RC.RULES) - 1
    assert kinds.count("holidays") == HD.YEAR_MAX - HD.YEAR_MIN + 1
    assert kinds.count("rule") == n and kinds.count("example") == n * CT.SHEET_EXAMPLES
    assert HELD_RULE not in {r["rule_id"] for r in rows}
    assert head["frame"] == "rule_table" and head["model"] is None
    m = _measures(out, st["sheet"])
    assert m["trainset.ledger"]["rules_skipped"] == {HELD_RULE: "held_out"}
    # 연장 규칙마다 풀이 예시에 말일 연장이 하나 이상(계약 §5.9)
    for r in RC.RULES:
        if r["rule_id"] == HELD_RULE:
            continue
        ex = [k for k in keys if k["rule_id"] == r["rule_id"] and k["kind"] == "example"]
        assert any(DC.calc(r, dt.date.fromisoformat(k["start"])).extended for k in ex), r["rule_id"]
    # 규칙 행의 근거 = 조 글 전문 + sha(판정자가 원문과 대조)
    rr = next(r for r in rows if r["kind"] == "rule" and r["rule_id"] == FAIL_RULE)
    assert {e["article"] for e in rr["evidence"]} == {"제358조", "제343조", "제66조"}
    assert all(RC.text_sha(e["text"]) == e["sha256"] for e in rr["evidence"])


def _judgments(keys: list[dict[str, Any]], verdict_of: Any) -> str:
    lines = []
    for judge in ("agent-a", "agent-b"):
        for k in keys:
            lines.append(
                json.dumps(
                    {"row_id": k["row_id"], "verdict": verdict_of(judge, k), "basis": "법령 원문과 대조함",
                     "judge": judge, "model": "fixture-model", "judged_at": "2026-11-17T10:00:00+09:00",
                     "prompt_sha256": hashlib.sha256(b"prompt").hexdigest()},
                    ensure_ascii=False,
                )
            )  # fmt: skip
    return "\n".join(lines) + "\n"


def _gate_params(
    p: dict[str, Any], f: Path, sheet_ref: dict[str, str], **kw: Any
) -> dict[str, Any]:
    rc = dict(
        p["build"]["rule_calc"],
        filled_path=str(f),
        filled_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
        **kw,
    )
    return dict(p["build"], calc_sheet=sheet_ref, rule_calc=rc)


def test_agent_judgments_adopt_rules(w5, tmp_path):
    out, p, st = w5
    d = out / st["sheet"]
    _h, _rows, keys = RV.read_sheet(d)
    ref = {"ref": "art://trainset/calc-sheet", "content_id": json.loads((d / "manifest.json").read_text())["content_id"],
           "path": "<output>/" + st["sheet"]}  # fmt: skip
    bad_row = next(
        k["row_id"] for k in keys if k["rule_id"] == FAIL_RULE and k["kind"] == "example"
    )

    def verdict(judge: str, k: dict[str, Any]) -> str:
        return "틀림" if (judge == "agent-b" and k["row_id"] == bad_row) else "맞음"

    f = tmp_path / "judgments.jsonl"
    f.write_text(_judgments(keys, verdict), encoding="utf-8")
    rc, st2, log = L.run("build", _gate_params(p, f, ref), out, out.parent / "run-adopt")
    assert rc == 0, log
    sft = [r for r in L.records(out, st2["sft"]) if r["task_name"] == "deadline_calc"]
    rl = [r for r in L.records(out, st2["rl"]) if r["task_name"] == "deadline_calc"]
    got = {r["id"].rsplit(":", 3)[1] for r in sft}
    assert got == {r["rule_id"] for r in RC.RULES} - {HELD_RULE, FAIL_RULE}
    assert len(sft) == len(rl) == (len(RC.RULES) - 2) * PER_RULE
    assert all(
        r["messages"][1]["content"].endswith("답: " + r["meta"]["qa"]["answer"]) for r in sft
    )
    assert all(CT.CONTEXT_HEAD in r["messages"][0]["content"] for r in sft)
    # TS-13 — 강화학습 프롬프트에 조 글 없음 · 보상 = exact-1(date)
    assert all(
        CT.CONTEXT_HEAD not in r["messages"][0]["content"]
        and r["meta"]["context"]["mode"] == "none"
        for r in rl
    )
    assert {
        (r["meta"]["reward"]["verifier_ref"], r["meta"]["reward"]["args"]["norm"]) for r in rl
    } == {("exact-1", "date")}
    assert len({r["messages"][0]["content"] for r in sft}) == len(sft)  # 같은 프롬프트 0 쌍
    m = _measures(out, st2["sft"])
    rv = m["trainset.review"]["deadline_calc"]
    assert rv["status"] == "passed" and FAIL_RULE in rv["rules_rejected"]
    assert (
        set(rv["judges"]) == {"agent-a", "agent-b"}
        and rv["judges"]["agent-b"]["verdicts"]["틀림"] == 1
    )
    led = m["trainset.ledger"]["by_input"]["deadline_calc.sft"]["dropped"]
    assert led["review_failed"] == PER_RULE and led["held_out"] == PER_RULE
    # 공휴일 표 행 하나라도 「맞음」이 아니면 전부 보류(failed — 실행은 계속)
    hol = next(k["row_id"] for k in keys if k["kind"] == "holidays")
    f2 = tmp_path / "judgments-hol.jsonl"
    f2.write_text(
        _judgments(keys, lambda j, k: "모름" if k["row_id"] == hol else "맞음"), encoding="utf-8"
    )
    rc, st3, log = L.run("build", _gate_params(p, f2, ref), out, out.parent / "run-hol")
    assert rc == 0, log
    assert not [r for r in L.records(out, st3["sft"]) if r["task_name"] == "deadline_calc"]
    assert _measures(out, st3["sft"])["trainset.review"]["deadline_calc"]["status"] == "failed"
    # review_mismatch — sha · 판정자 수 · 꼴(키 빠짐)
    assert any(
        x.error == "review_mismatch"
        for x in C.precheck(
            "build",
            dict(
                _gate_params(p, f, ref),
                rule_calc=dict(_gate_params(p, f, ref)["rule_calc"], filled_sha256="0" * 64),
            ),
            out,
        )
    )
    assert any(
        x.error == "review_mismatch"
        for x in C.precheck("build", _gate_params(p, f, ref, reviewers=3), out)
    )
    f3 = tmp_path / "judgments-bad.jsonl"
    f3.write_text("\n".join(json.dumps({k: v for k, v in json.loads(ln).items() if k != "prompt_sha256"}, ensure_ascii=False)
                            for ln in f.read_text(encoding="utf-8").splitlines()) + "\n", encoding="utf-8")  # fmt: skip
    assert any(
        x.error == "review_mismatch" for x in C.precheck("build", _gate_params(p, f3, ref), out)
    )


# ───────────────────────────── 해석례 극성 — 에이전트 판정 파일 ─────────────────────────────


def test_interp_gate_accepts_agent_jsonl(tmp_path):
    out = tmp_path / "output"
    p = R4.make_world(out)
    rc, st, log = L.run("sheet", p["sheet"], out, tmp_path / "run-sheet")
    assert rc == 0, log
    d = out / st["sheet"]
    _h, _rows, keys = RV.read_sheet(d)
    ref = {
        "ref": "art://s",
        "content_id": json.loads((d / "manifest.json").read_text())["content_id"],
        "path": "<output>/" + st["sheet"],
    }
    f = tmp_path / "interp.jsonl"
    f.write_text(_judgments(keys, lambda _j, k: k["polarity"]), encoding="utf-8")
    g = dict(
        p["interp"]["interp_polarity_gate"],
        filled_path=str(f),
        filled_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
    )
    rc, st2, log = L.run(
        "build",
        dict(p["interp"], interp_sheet=ref, interp_polarity_gate=g),
        out,
        tmp_path / "run-b",
    )
    assert rc == 0, log
    t12 = [r for r in L.records(out, st2["sft"]) if r["task_name"] == "interp_polarity"]
    assert len(t12) == len(keys)
    info = _measures(out, st2["sft"])["trainset.review"]["interp_polarity"]
    assert info["form"] == "agent_jsonl" and set(info["judges"]) == {"agent-a", "agent-b"}
    # 극성 틀의 verdict 목록 밖(「맞음」)이면 꼴 어긋남
    f.write_text(_judgments(keys, lambda _j, _k: "맞음"), encoding="utf-8")
    g = dict(g, filled_sha256=hashlib.sha256(f.read_bytes()).hexdigest())
    assert any(
        x.error == "review_mismatch"
        for x in C.precheck(
            "build", dict(p["interp"], interp_sheet=ref, interp_polarity_gate=g), out
        )
    )
    assert IP.YES in RV.VERDICTS


# ───────────────────────────── 019 중복 표시 풀기(D2-0520 ④) ─────────────────────────────


def test_019_dup_unmarked_for_t5_t8_only(tmp_path):
    out = tmp_path / "output"
    docs, recs = R4.world019()
    reg = L.registry(out, "id-registry-study-v0", "v0", extra_v01=False)
    regf = L.registry(out, "id-registry-v01", "v0.1", extra_v01=True)
    cl = L.clean(out, "aihub-019", docs, reg)
    qa = Q.qa_artifact(out, S019, recs, cl)

    def mark(did: str, rep: str) -> dict[str, Any]:
        return {"id": did, "unit": "doc", "source": S019, "input": cl["content_id"], "flags": [], "hygiene": None, "eval": None,
                "dup": {"kind": "exact", "cluster": "c", "rep_id": rep, "of_reserved": False, "jaccard": None}}  # fmt: skip

    entries = [
        mark(f"{S019}:judgment:J1", "precedent:P99"),
        mark(f"{S019}:judgment:J4", f"{S019}:judgment:J1"),
    ]
    mk = L.write_artifact(out, tool="prep", name="clean-marks", type_="clean_marks", shards={"marks": entries},
                          jsons={"marks.json": {"rules": {"fixture": True}, "inputs": [{"content_id": c} for c in (cl["content_id"], qa["content_id"])],
                                                "counts": {"marked_docs": 2, "marked_records": 0}}})  # fmt: skip
    p = L.build_params({"marks": mk, "registry": reg, "registry_final": regf, "blocklist": L.blocklist(out, "blocklist-v01", ids=[], derived=[]),
                        "near_index": Q.near_index_qa(out), "verifiers": L.verifier_bundle(out), "clean": cl, "qa": qa},
                       ["disposition_labels", "charge_names", "reference_articles"])  # fmt: skip
    rc, st, log = L.run("build", p, out, tmp_path / "run")
    assert rc == 0, log
    ids = {(r["task_name"], r["meta"]["qa_ref"]["qa_id"]) for r in L.records(out, st["sft"])}
    q1, q4 = f"qa:{S019}:Q1", f"qa:{S019}:Q4"
    assert ("charge_names", q1) in ids and ("reference_articles", q1) in ids  # 대표가 019 밖 → 풂
    assert ("disposition_labels", q1) not in ids  # 주문 라벨은 판결문을 프롬프트에 씀 → 그대로 B5
    assert ("charge_names", q4) not in ids and (
        "reference_articles",
        q4,
    ) not in ids  # 대표가 019 안 → 그대로 B5
    b = _measures(out, st["sft"])["trainset.boundary"]
    assert b["passage_dup_kept"] == {"charge_names": 1, "reference_articles": 1}
