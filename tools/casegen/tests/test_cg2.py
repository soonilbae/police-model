# SPDX-License-Identifier: Apache-2.0
"""구현 회차 CG2 최소 자기 시험(가짜 끝점·원격 0) — 첫 보기 시트(`sheet --frame first_look`)·강화학습 과제(`rl`)·정답 위치 섞기·판정 점검 항목 record_used.
계약·골든·음성 대조 전수는 test-engineer 몫 — 여기는 종단이 돌고 사후 검사가 망친 산출을 잡는지만."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import casegen_testlib as L
import pytest
from pmodel_casegen import _frame as F
from pmodel_casegen import casecheck as CC
from pmodel_casegen import cgchk as SC
from pmodel_casegen import checks as CK
from pmodel_casegen import firstlook as FL
from pmodel_casegen import rltasks as RL
from pmodel_casegen._vendor import pmodel_verify as V
from pmodel_casegen._vendor.pmodel_verify import probes as P

UNITS = ("prec:900001", "prec:900002", "prec:900003", "prec:900004")


def _gen(tmp: Path, *, knobs=None, **over):
    out = tmp / "out"
    out.mkdir(parents=True, exist_ok=True)
    files = L.make_files(tmp)
    ins = L.standard_inputs(out)
    p = L.params(*ins, files, min_facts_chars=120, **over)
    rc, st, log = L.run("generate", p, out, tmp / "run", cwd=tmp, knobs=knobs)
    assert rc == 0, log[-3000:]
    d = L.art_dir(out, "casegen", "casegen-pilot")
    u = L.art_dir(out, "casegen", "casegen-pilot-units")
    return out, p, d, u


def _bundle(out: Path) -> dict[str, str]:
    res = {ref: P.run(ref, V.REGISTRY) for ref in sorted(V.REGISTRY)}
    doc = {
        "verify_version": V.VERIFY_VERSION,
        "tree_digest": "0" * 64,
        "verifiers": [
            {
                "ref": ref,
                "family": i.family,
                "sha256": i.source_sha256,
                "deps": list(i.deps),
                "answer_format": i.answer_format,
            }
            for ref, i in sorted(V.REGISTRY.items())
        ],
        "aliases": {k: list(v) for k, v in sorted(V.ALIASES.items())},
        "probes": {r: {"n": x["n"], "by_kind": x["by_kind"]} for r, x in sorted(res.items())},
    }
    return L._write(  # noqa: SLF001 — 시험 공용 산출물 쓰개
        out,
        "trainset",
        "trainset-verifiers",
        "verifier",
        lambda d: (d / "verifiers.json").write_text(
            json.dumps(doc, ensure_ascii=False), encoding="utf-8"
        ),
        {"fixture": "verifiers"},
    )


def _first_look(tmp: Path, out: Path, p: dict, d: Path, u: Path, run: str = "fl", **over):
    sp = {
        "records": [L.ref_of(out, d)],
        "ledger": L.ref_of(out, u),
        "prec": p["prec"],
        "statute": p["statute"],
        "frame": "first_look",
        "seed": 7,
        **over,
    }
    return L.run("sheet", sp, out, tmp / run, cwd=tmp)


def test_first_look_sheet_covers_accepted_dropped_and_rejected(tmp_path, monkeypatch):
    """채택 문항·run 끝 내림·결정 검사 탈락·판정 탈락이 모두 행이 되고, 탈락 이유가 보이며, 단독 사후 검사가 통과·망친 행을 잡음."""
    knobs = {
        "by_unit": {
            "prec:900002": {"gen": "r:damage"},
            "prec:900003": {"judge": "fail_record"},
        }
    }
    out, p, d, u = _gen(tmp_path, knobs=knobs)
    rc, _st, log = _first_look(tmp_path, out, p, d, u)
    assert rc == 0, log[-3000:]
    s = L.art_dir(out, "casegen", "casegen-first-look-sheet")
    rows, keys = L.rows(s, "rows"), L.rows(s, "key")
    head = json.loads((s / "sheet.json").read_text(encoding="utf-8"))
    kinds = Counter(r["kind"] for r in rows)
    recs = L.rows(d, "records")
    assert kinds["accepted"] == len(recs) > 0
    assert {r["row_id"] for r in rows if r["kind"] == "accepted"} == {r["id"] for r in recs}
    by_case = {r["case_id"]: r for r in rows if r["kind"].startswith("rejected")}
    assert by_case["prec:900002"]["kind"] == "rejected_c1"
    assert any("cg.k3_consistency" in x for x in by_case["prec:900002"]["reasons"])
    assert by_case["prec:900002"]["record"], (
        "탈락 사건도 장부 호출 기록에서 서류 글을 다시 읽어 보임"
    )
    assert by_case["prec:900003"]["kind"] == "rejected_c2"
    assert any("record_invalid" in x for x in by_case["prec:900003"]["reasons"])
    assert by_case["prec:900003"]["question"].startswith("Q1 ")
    assert all(r["facts"] and r["application"] for r in rows), (
        "판결 범죄사실·법령의 적용 원문을 함께 보임"
    )
    assert head["counts"]["accepted"] == kinds["accepted"]
    assert sum(head["counts"].values()) == len(rows)
    assert [k["row_id"] for k in keys] == [r["row_id"] for r in rows]
    monkeypatch.chdir(tmp_path)
    assert CK.postcheck(s, out=out) == []
    # 음성 대조: 행 글 하나를 고치면 다시 지은 행과 달라 sheet.fields 로 잡힘
    tampered = [dict(r) for r in rows]
    tampered[0]["reasons"] = ["손으로 고침"]
    for sh in F.shard_paths(s / "rows"):
        sh.unlink()
    F.write_sharded(s / "rows", tampered)
    got = CK.postcheck(s, out=out)
    assert any(x.item == "sheet.fields" for x in got), got


def test_first_look_dropped_rows_after_length_balance(tmp_path):
    out, p, d, u = _gen(tmp_path, knobs={"gen": "q:longest"})
    rc, _st, log = _first_look(tmp_path, out, p, d, u)
    assert rc == 0, log[-3000:]
    rows = L.rows(L.art_dir(out, "casegen", "casegen-first-look-sheet"), "rows")
    dropped = [r for r in rows if r["kind"] == "dropped"]
    assert dropped and all(r["reasons"] and r["question"] and r["response"] for r in dropped)
    assert any(r["reasons"][0].startswith("cg.length_balance") for r in dropped)


def test_first_look_refuses_mismatched_run(tmp_path):
    """records 와 다른 판례 정제를 주면 한 run 맞물림(inputs.same_run)으로 시작 전에 거부."""
    out, p, d, u = _gen(tmp_path)
    other = L.make_clean(out, "precedent-clean-other", L.judgment_rows())
    rc, _st, log = _first_look(tmp_path, out, p, d, u, run="fl2", prec=other)
    assert rc == 2 and "inputs.same_run" in log, log[-1500:]


def test_first_look_same_run_by_manifest_allows_model_suffix_names():
    """형제 판정은 manifest(params_hash·producer)로 — 레시피 each_model 이름(`<이름>-units.<모델>`)도 형제로 받고, 다른 run·다른 모델 장부는 거부."""

    prod = {"tool": "casegen", "tool_version": "0.1.0", "engine_versions": {"gencore": "gc-13"}}
    rec = {
        "name": "casegen-first-look.qwen3-5-122b-a10b",
        "params_hash": "sha256:a",
        "producer": prod,
    }
    led = {**rec, "name": "casegen-first-look-units.qwen3-5-122b-a10b"}
    assert FL.sibling_mismatch(rec, led) == []
    assert (
        FL.sibling_mismatch(
            {**rec, "name": "casegen-pilot"}, {**led, "name": "casegen-pilot-units"}
        )
        == []
    )
    assert (
        FL.sibling_mismatch(rec, {**led, "name": "casegen-first-look.qwen3-5-122b-a10b-units"})
        == []
    )
    # 음성 대조 — 다른 모델 장부·다른 파라미터 run·다른 도구 판·해시 없음
    assert FL.sibling_mismatch(rec, {**led, "name": "casegen-first-look-units.other-model"})
    assert FL.sibling_mismatch(rec, {**led, "params_hash": "sha256:b"})
    assert FL.sibling_mismatch(rec, {**led, "producer": {**prod, "tool_version": "0.1.1"}})
    assert FL.sibling_mismatch({**rec, "params_hash": None}, {**led, "params_hash": None})


def test_first_look_refuses_ledger_of_another_run(tmp_path):
    """다른 generate run(파라미터가 다름)의 장부를 짝지으면 시작 전에 inputs.same_run 으로 거부 — 두 run 이 같은 이름이라 이름 규칙만으로는 못 가름."""
    out, p, d1, u1 = _gen(tmp_path)
    p2 = {**p, "seed": int(p.get("seed") or 0) + 1}
    rc, _st, log = L.run("generate", p2, out, tmp_path / "run2", cwd=tmp_path)
    assert rc == 0, log[-3000:]
    units = sorted(
        x.parent for x in (out / "casegen" / "casegen-pilot-units").glob("*/manifest.json")
    )
    u2 = next(x for x in units if x != u1)
    rc, _st, log = _first_look(tmp_path, out, p, d1, u2, run="fl3")
    assert rc == 2 and "inputs.same_run" in log and "params_hash" in log, log[-1500:]
    rc, _st, log = _first_look(tmp_path, out, p, d1, u1, run="fl4")
    assert rc == 0, log[-3000:]


def test_rl_tasks_only_skeleton_forms_with_code_gold(tmp_path, monkeypatch):
    out, p, d, _u = _gen(tmp_path)
    ver = _bundle(out)
    rp = {"records": [L.ref_of(out, d)], "verifier": ver, "seed": 7, "limit": 100}
    rc, _st, log = L.run("rl", rp, out, tmp_path / "rl", cwd=tmp_path)
    assert rc == 0, log[-3000:]
    t = L.art_dir(out, "casegen", "casegen-rl-tasks")
    tasks = L.rows(t, "records")
    recs = {r["id"]: r for r in L.rows(d, "records")}
    ms = json.loads((t / "measures.json").read_text(encoding="utf-8"))["casegen.rl"]
    assert ms["records_in"] == len(recs)
    assert tasks, ms
    for x in tasks:
        c = recs[x["id"]]["meta"]["case"]
        assert c["answer_fixed_by"] == "skeleton" and c["answer_kind"] in RL.RL_KINDS
        assert (
            x["meta"]["reward"]["verifier_ref"],
            x["meta"]["reward"]["args"],
            x["meta"]["reward"]["expected"],
        ) == RL.reward_of(c["form"], c["gold"])
        assert (
            x["messages"] == [recs[x["id"]]["messages"][0]] and x["meta"]["task"]["chance"] < 0.25
        )
    n_choice = sum(1 for r in recs.values() if r["meta"]["case"]["answer_kind"] == "choice")
    assert sum(v.get("not_rl_form", 0) for v in ms["dropped"].values()) >= n_choice
    monkeypatch.chdir(tmp_path)
    assert CK.postcheck(t, out=out) == []
    # 음성 대조: expected 를 모델 답처럼 바꾸면 cg.rl_gold_from_skeleton·cg.rl_from_records 가 잡음
    bad = [json.loads(json.dumps(x)) for x in tasks]
    rw = bad[0]["meta"]["reward"]
    rw["expected"] = (
        "1999-01-01"
        if rw["verifier_ref"] == "exact-1" and rw["args"]["norm"] == "date"
        else ("1원" if rw["verifier_ref"] == "exact-1" else ["형법 제1조"])
    )
    for sh in F.shard_paths(t / "records"):
        sh.unlink()
    F.write_sharded(t / "records", bad)
    items = {x.item for x in CK.postcheck(t, out=out)}
    assert {"cg.rl_gold_from_skeleton", "cg.rl_from_records"} <= items, items


def test_rl_refuses_pilot_records_without_limit(tmp_path):
    out, p, d, _u = _gen(tmp_path)
    ver = _bundle(out)
    rc, _st, log = L.run(
        "rl",
        {"records": [L.ref_of(out, d)], "verifier": ver, "seed": 7},
        out,
        tmp_path / "rl",
        cwd=tmp_path,
    )
    assert rc == 2 and "inputs.records_use" in log, log[-1500:]


def test_rl_build_drops_high_chance_form_and_split_law_names():
    """조문 집합 꼴의 우연 정답률이 0.25 이상이면 그 꼴 과제를 모두 뺌 · 「및」 이 든 법령 이름 과제는 뺌(검증기가 이름을 자름)."""

    def rec(i: int, form: str, gold: dict) -> dict:
        return {
            "id": f"casegen:prec:{i}#01-{form}",
            "task_name": f"casegen.{form}",
            "messages": [
                {"role": "user", "content": f"<기록>\n가\n</기록>\n\n질문 {i}"},
                {"role": "assistant", "content": "답: x"},
            ],
            "meta": {
                "source": "precedent",
                "source_doc_id": f"prec:{i}",
                "unit_key": None,
                "group_id": f"prec:{i}",
                "task": {"family": "case", "form": form, "share_tags": ["casegen"]},
                "exposure_key": f"case:prec:{i}",
                "case": {"form": form, "gold": gold, "answer_fixed_by": "skeleton"},
            },
        }

    same = [
        rec(i, "apply_article", {"kind": "articles", "keys": ["형법|제347조"]}) for i in range(5)
    ]
    ict = [
        rec(
            9,
            "confiscation",
            {"kind": "articles", "keys": ["정보통신망이용촉진및정보보호등에관한법률|제70조"]},
        )
    ]
    dates = [
        rec(20 + i, "repeat_date", {"kind": "date", "value": f"202{i}-01-0{i + 1}"})
        for i in range(3)
    ]
    one_amt = rec(30, "amount_lookup", {"kind": "amount", "value": 5000000})
    one_amt["messages"][0]["content"] = "<기록>\n피해금 500만 원을 건넸습니다.\n</기록>\n\n질문"
    many_amt = rec(31, "amount_lookup", {"kind": "amount", "value": 5000000})
    many_amt["messages"][0]["content"] = (
        "<기록>\n1만 원, 2만 원, 3만 원, 4만 원을 쓰고 500만 원을 건넸습니다.\n</기록>\n\n질문"
    )
    tasks, info = RL.build(same + ict + dates + [one_amt, many_amt], seed=7, limit=None)
    assert info["dropped"]["amount_lookup"] == {"chance_too_high": 1}, (
        "기록에 금액이 하나뿐이면 베끼기만으로 맞음"
    )
    assert [
        t["meta"]["task"]["chance"] for t in tasks if t["meta"]["task"]["form"] == "amount_lookup"
    ] == [0.2]
    tasks = [t for t in tasks if t["meta"]["task"]["form"] != "amount_lookup"]
    assert info["dropped"]["apply_article"] == {"chance_too_high": 5}
    assert info["dropped"]["confiscation"] == {"verifier_law_name": 1}
    assert info["chance"]["repeat_date"] == 0.0 and len(tasks) == 3


def test_shuffle_moves_answer_and_circled_refs_but_not_law_quotes():
    q = CC.Question(
        "Q1", "concurrence", "물음", ("가", "나", "다", "라"), "2", (), "", answer_kind="choice"
    )
    idx = {"L1-1": type("S", (), {"text": "① 사람을 기망한 자는 10년 이하의 징역에 처한다."})()}
    positions = set()
    for seed in range(12):
        s = SC.shuffle_choice(
            q, "②가 맞고 ①은 틀립니다. [L1-1]", idx, seed=seed, unit_id="prec:1", qi=1
        )
        k = int(s.answer) - 1
        assert s.options[k] == "나"
        assert s.rationale.startswith(SC.CIRCLED[k] + "가 맞고")
        assert "「① 사람을 기망한 자는" in s.rationale, "법령 인용 속 항 번호는 그대로"
        positions.add(k)
    assert len(positions) >= 3
    kept = SC.shuffle_choice(q, "보기 2 가 맞습니다", idx, seed=1, unit_id="prec:1", qi=1)
    assert kept == q, "숫자로 보기를 가리킨 풀이는 섞지 않음"


@pytest.mark.parametrize("retry", [False, True])
def test_judge_record_not_needed_is_question_side(tmp_path, retry):
    """판 2 점검 항목 record_used 탈락(record_not_needed)은 문항 쪽 이유 — c2_retry 면 문항 단계를 다시 부름(서류 쪽 이유와 다름)."""
    out, _p, _d, u = _gen(
        tmp_path, knobs={"by_unit": {"prec:900001": {"judge": "fail_no_record"}}}, c2_retry=retry
    )
    lines = {ln["unit_id"]: ln for ln in L.rows(u, "units")}
    ln = lines["prec:900001"]
    assert ln["status"] == "check_failed" and ln["stage"] == "c2"
    assert "record_not_needed" in json.dumps(ln.get("c2"), ensure_ascii=False)
    q_calls = {
        c["attempt"]
        for c in L.rows(u, "calls")
        if c["unit_id"] == "prec:900001" and c["cell"] == "gen.questions"
    }
    assert len(q_calls) == (2 if retry else 1)
