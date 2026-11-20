# SPDX-License-Identifier: Apache-2.0
"""eval qcsheet·qcapply 자기 시험(eval.md §24 — 구현 회차 QC1·QC2). 계약·골든 시험은 test-engineer 몫 — 여기는 최소 자기 시험과 음성 대조.

재료는 전부 합성(qc_support) — 2026·봉인 기출 글은 어디에도 없다. 봉인 범위(polqa)는 합성 fixture 로만 시험한다.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import qc_support as Q

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from pmodel_eval import finalqc as FQ  # noqa: E402
from pmodel_eval import rules_calc as RC  # noqa: E402

FX = Q.FX


def _ok(r, st, role):
    assert r.returncode == 0, (r.stdout[-800:], r.stderr[-2000:])
    assert st["state"] == "completed"
    return st[role]


def _items(st):
    return [f["item"] for f in st.get("failures") or []]


def _precheck(tmp: Path, tag: str) -> dict:
    return json.loads((tmp / "runs" / tag / "precheck.json").read_text(encoding="utf-8"))


# ═══════════════════════════ bench ═══════════════════════════


@pytest.fixture(scope="module")
def bench(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("qcb")
    out = tmp / "output"
    out.mkdir()
    p = Q.bench_params(out)
    r, st = Q.run(tmp, out, "qcsheet", p, "s1")
    d = out / _ok(r, st, "qc_sheet")
    return tmp, out, p, d


def test_bench_sheet_rows_units_prefilter(bench):
    _tmp, _out, _p, d = bench
    h, rows, keys = Q.read_sheet(d)
    assert h["scope"] == "bench:bench_fx" and not h["sealed"] and h["rows"] == len(rows) == 8
    assert {u: (x["requested"], x["drawn"]) for u, x in h["units"].items()} == {
        "fx_main": (5, 5),
        "fx_short": (3, 3),
    }
    assert {x["code"] for x in h["pre_excluded_items"]} == {
        "pre_dup_options",
        "pre_empty_option",
        "pre_answer_outside",
        "pre_no_question",
    }
    # rows 에 정답 칸 없음, key 에 원천 정답 그대로
    assert all(set(x["prompt"]) == {"question", "options", "context", "instruction"} for x in rows)
    assert all("answer" in k["gold"] for k in keys)
    assert not (d / "leak").exists()
    m = Q.measures(d)["eval.qcsheet"]
    assert m["bench_pool"]["unassigned"] == {"s9": 1} and m["by_family"] == {"mcq": 5, "short": 3}


def test_bench_sheet_deterministic(bench, tmp_path):
    tmp, out, p, d = bench
    r, st = Q.run(tmp, out, "qcsheet", p, "s1-again")
    assert _ok(r, st, "qc_sheet") and st["cached"]["qc_sheet"] is True
    out2 = tmp_path / "output"
    shutil.copytree(out, out2, ignore=shutil.ignore_patterns("eval", "_index"))
    r2, st2 = Q.run(tmp_path, out2, "qcsheet", p, "s2")
    d2 = out2 / _ok(r2, st2, "qc_sheet")
    assert (
        json.loads((d2 / "manifest.json").read_text())["content_id"]
        == json.loads((d / "manifest.json").read_text())["content_id"]
    )


def test_bench_context_needs_text(bench, tmp_path):
    _tmp, out, p, _d = bench
    q = {k: v for k, v in p.items() if k != "bench_text"}
    r, st = Q.run(tmp_path, out, "qcsheet", q, "noctx")
    assert (
        r.returncode == 2
        and st["error_type"] == "input_invalid"
        and "inputs.context_present" in _items(st)
    )


def test_bench_unknown_subset_param_invalid(bench, tmp_path):
    _tmp, out, p, _d = bench
    q = {
        **p,
        "units": [{"unit": "fx_main", "mode": "sample", "n": 5, "subsets": ["s1", "없는하위"]}],
    }
    r, _st = Q.run(tmp_path, out, "qcsheet", q, "badsub", extra=["--precheck-only"])
    pc = _precheck(tmp_path, "badsub")
    assert r.returncode == 2 and pc["error_type"] == "param_invalid"
    assert any(f["item"] == "inputs.units_known" for f in pc["failures"])


def test_bench_train_allowed_input_refused(tmp_path):
    out = tmp_path / "output"
    out.mkdir()
    p = {
        "scope": "bench",
        "qc_seed": Q.SEED,
        "units": Q.UNITS,
        **Q.bench_inputs(out, rights=Q.ALLOW),
    }
    r, _st = Q.run(tmp_path, out, "qcsheet", p, "train", extra=["--precheck-only"])
    pc = _precheck(tmp_path, "train")
    assert r.returncode == 2 and any(f["item"] == "inputs.bench_eval_only" for f in pc["failures"])


# ═══════════════════════════ qcapply (bench) ═══════════════════════════


def _apply(tmp, out, d, lines, events, tag, *, bench=Q.BENCH_QC, prompt=None, mutate=None):
    kw = {} if prompt is None else {"prompt": prompt}
    rv = Q.write_review(tmp / tag, d, lines, events, **kw)
    if mutate:
        mutate(tmp / tag, rv)
    p = {"judged_sheet": FX.ref(out, d), "review": rv}
    if bench is not None:
        p["bench"] = bench
    # 판정 파일 경로는 실행 위치(out.parent) 기준 — 시험 폴더를 그 아래로 옮김
    base = out.parent / "rv" / tag
    if base.exists():
        shutil.rmtree(base)
    shutil.copytree(tmp / tag / "reviews", base)
    p["review"] = {
        **rv,
        "filled_path": f"rv/{tag}/" + Path(rv["filled_path"]).name,
        "access_path": f"rv/{tag}/" + Path(rv["access_path"]).name,
    }
    return Q.run(tmp, out, "qcapply", p, tag)


def test_apply_split_excluded_prefilter_listed(bench, tmp_path):
    _tmp, out, _p, d = bench
    _h, rows, _k = Q.read_sheet(d)
    lines = Q.all_pass(rows)
    lines[0] = Q.judge_line(
        rows[0], "agent-A", verdict="fail", codes=["gold_wrong"]
    )  # 한쪽만 fail → 엇갈림
    r, st = _apply(tmp_path, out, d, lines, Q.ledger(rows), "ok")
    qd = out / _ok(r, st, "qc_exclusions")
    qc, ql = Q.read_qc(qd)
    by = {x["item_id"]: x for x in ql}
    assert by[rows[0]["item_id"]]["status"] == "excluded" and by[rows[0]["item_id"]]["reasons"] == [
        "gold_wrong",
        "split",
    ]
    assert all(by[x["item_id"]]["status"] == "passed" for x in rows[1:])
    assert by["qa:bench_fx:p1"]["reasons"] == ["pre_dup_options"] and by["qa:bench_fx:p1"][
        "judges"
    ] == {"agent-A": None, "agent-B": None}
    assert qc["sources"]["bench_fx"]["policy"] == "drop_failed"
    assert qc["passed_ids_sha256"] == Q.sha_ids([x["item_id"] for x in rows[1:]])
    m = Q.measures(qd)["eval.qcapply"]
    assert m["by_reason"]["split"] == 1 and m["agreement"]["verdict_rate"] == pytest.approx(7 / 8)
    # 글 없음: 제외 목록 어디에도 행 질문 글 20자 창이 없음
    blob = "".join(p.read_text(encoding="utf-8", errors="replace") for p in qd.rglob("*.json"))
    assert not any(
        w in FQ.squeeze(blob) for s in FQ.sheet_strings(rows, _k) for w in FQ.windows(s, 20)
    )
    # 단독 사후 검사(실행 위치 = out.parent)
    pc = subprocess.run(
        [sys.executable, "-m", "pmodel_eval", "postcheck", str(qd)],
        cwd=out.parent,
        capture_output=True,
        text=True,
        env={**__import__("os").environ, "PYTHONPATH": str(Path(FQ.__file__).parents[1])},
    )
    assert pc.returncode == 0, pc.stdout[-800:]


def test_apply_both_fail_is_defect(bench, tmp_path):
    _tmp, out, _p, d = bench
    _h, rows, _k = Q.read_sheet(d)
    short = [x for x in rows if x["unit"] == "fx_short"]
    lines = Q.all_pass(rows)
    for j in ("agent-A", "agent-B"):
        i = next(
            k for k, x in enumerate(lines) if x["row_id"] == short[0]["row_id"] and x["judge"] == j
        )
        lines[i] = Q.judge_line(short[0], j, verdict="fail", codes=["broken_text"])
    r, st = _apply(tmp_path, out, d, lines, Q.ledger(rows), "defect")
    qd = out / _ok(r, st, "qc_exclusions")
    qc, _ql = Q.read_qc(qd)
    assert qc["units"]["fx_short"]["defects"] == 1 and qc["units"]["fx_short"]["meets"] is False


def test_apply_order_violation_refused(bench, tmp_path):
    _tmp, out, _p, d = bench
    _h, rows, _k = Q.read_sheet(d)
    ev = Q.ledger(rows)
    for e in ev:
        if e["event"] == "commit_blind" and e["session"] == "agent-B-s1":
            e["at"] = "2026-11-20T00:25:00Z"  # 열쇠를 연 뒤에 정답 모르고 푼 답을 적음 — 순서 위반
    r, st = _apply(tmp_path, out, d, Q.all_pass(rows), ev, "order")
    assert (
        r.returncode == 2
        and st["error_type"] == "review_mismatch"
        and "inputs.access_ledger" in _items(st)
    )


def test_apply_text_leak_refused(bench, tmp_path):
    _tmp, out, _p, d = bench
    _h, rows, _k = Q.read_sheet(d)
    lines = Q.all_pass(rows)
    lines[2] = {
        **lines[2],
        "basis": "근거: " + str(rows[1]["prompt"]["question"]),
    }  # 문항 글을 근거에 옮김
    r, st = _apply(tmp_path, out, d, lines, Q.ledger(rows), "leak")
    assert (
        r.returncode == 2
        and st["error_type"] == "review_text_found"
        and "review.no_item_text" in _items(st)
    )
    # 지시문 사본에 문항 글이 있어도 거부
    r2, st2 = _apply(
        tmp_path,
        out,
        d,
        Q.all_pass(rows),
        Q.ledger(rows),
        "leakp",
        prompt="예시: " + str(rows[0]["prompt"]["question"]) + "\n",
    )
    assert r2.returncode == 2 and st2["error_type"] == "review_text_found"


def test_apply_inconsistent_verdict_and_sha(bench, tmp_path):
    _tmp, out, _p, d = bench
    _h, rows, _k = Q.read_sheet(d)
    lines = Q.all_pass(rows)
    lines[0] = {
        **lines[0],
        "verdict": "fail",
        "codes": ["ambiguous"],
    }  # 점검 모두 참인데 fail — 일관성 위반
    r, st = _apply(tmp_path, out, d, lines, Q.ledger(rows), "incons")
    assert r.returncode == 2 and st["error_type"] == "review_mismatch"

    def tamper(base, rv):
        f = base / rv["filled_path"]
        f.write_bytes(f.read_bytes() + b"\n")

    r2, st2 = _apply(tmp_path, out, d, Q.all_pass(rows), Q.ledger(rows), "sha", mutate=tamper)
    assert r2.returncode == 2 and st2["error_type"] == "review_mismatch"


def test_apply_pending_and_same_model(bench, tmp_path):
    _tmp, out, _p, d = bench
    r, st = Q.run(
        tmp_path,
        out,
        "qcapply",
        {"judged_sheet": FX.ref(out, d), "review": {"judges": 2}, "bench": Q.BENCH_QC},
        "pend",
    )
    assert r.returncode == 2 and st["error_type"] == "review_pending"
    _h, rows, _k = Q.read_sheet(d)
    lines = [{**x, "model": "claude-opus-5-5"} for x in Q.all_pass(rows)]
    ev = [
        {**e, "model": "claude-opus-5-5"} if e["event"] == "open_rows" else e
        for e in Q.ledger(rows)
    ]
    r2, st2 = _apply(tmp_path, out, d, lines, ev, "samemodel")
    assert r2.returncode == 2 and st2["error_type"] == "review_mismatch"


# ═══════════════════════════ held ═══════════════════════════


def test_held_case_sheet(tmp_path):
    out = tmp_path / "output"
    out.mkdir()
    a = Q.held_suite(out, "case", Q.case_lines())
    law = Q.law_art(out)
    r, st = Q.run(tmp_path, out, "qcsheet", Q.held_params(out, a, law=law), "hc")
    d = out / _ok(r, st, "qc_sheet")
    h, rows, keys = Q.read_sheet(d)
    assert h["scope"] == "held:case" and len(rows) == 6
    assert all(
        x["family"] == "set" and x["meta"]["line_tasks"] == ["case_articles", "case_charges"]
        for x in rows
    )
    assert all(set(k["gold"]["expected"]) == {"case_articles", "case_charges"} for k in keys)
    assert h["ref_texts"]["content_ids"] == [
        json.loads((law / "manifest.json").read_text())["content_id"]
    ]
    # 기한 계산이 아닌 묶음에 calc_sample_per_rule → param_invalid
    r2, _st2 = Q.run(
        tmp_path,
        out,
        "qcsheet",
        Q.held_params(out, a, law=law, calc_sample_per_rule=2),
        "hc2",
        extra=["--precheck-only"],
    )
    assert r2.returncode == 2 and _precheck(tmp_path, "hc2")["error_type"] == "param_invalid"


@pytest.fixture(scope="module")
def deadline(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("qcd")
    out = tmp / "output"
    out.mkdir()
    rids = [str(x["rule_id"]) for x in RC.RULES[:3]]
    a = Q.held_suite(
        out,
        "deadline",
        Q.deadline_lines(rids, per=4),
        measures={
            "eval.held_suite": {
                "detail": {"base_window": {"from": "2025-03-01", "to": "2025-03-31"}}
            }
        },
    )
    law = Q.law_art(out)
    r, st = Q.run(tmp, out, "qcsheet", Q.held_params(out, a, law=law, calc_sample_per_rule=2), "hd")
    d = out / _ok(r, st, "qc_sheet")
    return tmp, out, a, d, rids


def test_deadline_sheet_rule_rows_and_sample(deadline):
    _tmp, _out, _a, d, rids = deadline
    h, rows, keys = Q.read_sheet(d)
    assert h["rule_rows"] == 3 and h["calc_rows"] == 6 and len(rows) == 9
    rule_rows = [x for x in rows if x["family"] == "rule"]
    assert sorted(x["item_id"] for x in rule_rows) == sorted(f"calc:{r}" for r in rids)
    assert all("2025-03-01 ~ 2025-03-31" in x["prompt"]["question"] for x in rule_rows)
    assert all(
        k["gold"]["rule"]["rule_id"] in rids
        for k, x in zip(keys, rows, strict=True)
        if x["family"] == "rule"
    )


def _held_apply(tmp, out, a, d, lines, tag):
    _h, rows, _k = Q.read_sheet(d)
    rv = Q.write_review(out.parent / "rv" / tag, d, lines, Q.ledger(rows))
    rv = {
        **rv,
        "filled_path": f"rv/{tag}/" + rv["filled_path"],
        "access_path": f"rv/{tag}/" + rv["access_path"],
    }
    return Q.run(
        tmp,
        out,
        "qcapply",
        {"judged_sheet": FX.ref(out, d), "held": FX.ref(out, a), "review": rv},
        tag,
    )


def test_deadline_rule_fail_and_sample_fail(deadline, tmp_path):
    _tmp, out, a, d, rids = deadline
    _h, rows, _k = Q.read_sheet(d)
    lines = Q.all_pass(rows)
    rr = next(x for x in rows if x["item_id"] == f"calc:{rids[0]}")
    sm = next(x for x in rows if x["family"] == "calc" and f":{rids[1]}:" in x["item_id"])
    for j in ("agent-A", "agent-B"):
        lines = [
            Q.judge_line(rr, j, verdict="fail", codes=["rule_not_in_force"])
            if (x["row_id"] == rr["row_id"] and x["judge"] == j)
            else x
            for x in lines
        ]
    lines = [
        Q.judge_line(sm, "agent-B", verdict="fail", codes=["ambiguous"])
        if (x["row_id"] == sm["row_id"] and x["judge"] == "agent-B")
        else x
        for x in lines
    ]
    r, st = _held_apply(tmp_path, out, a, d, lines, "dl")
    qd = out / _ok(r, st, "qc_exclusions")
    _qc, ql = Q.read_qc(qd)
    assert len(ql) == 12  # 묶음 문항 전부(표본 밖 포함)
    for x in ql:
        rid = x["item_id"].split(":")[1]
        if rid == rids[0]:
            assert x["status"] == "excluded" and "rule_not_in_force" in x["reasons"]
        elif rid == rids[1]:
            assert x["status"] == "excluded" and (
                x["item_id"] == sm["item_id"] or x["reasons"] == ["rule_sample_failed"]
            )
        else:
            assert x["status"] == "passed"
    m = Q.measures(qd)["eval.qcapply"]
    assert m["rules"]["adopted"] == [rids[2]] and sorted(m["rules"]["excluded"]) == sorted(rids[:2])


def test_held_apply_needs_same_suite(deadline, tmp_path):
    _tmp, out, _a, d, rids = deadline
    other = Q.held_suite(out, "deadline", Q.deadline_lines(rids, per=3), name="held-deadline-other")
    _h, rows, _k = Q.read_sheet(d)
    r, st = _held_apply(tmp_path, out, other, d, Q.all_pass(rows), "othersuite")
    assert r.returncode == 2 and "inputs.sheet_suite_match" in _items(st)


# ═══════════════════════════ polqa(봉인 범위 — 합성 fixture 만) ═══════════════════════════


@pytest.fixture(scope="module")
def polqa(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("qcp")
    out = tmp / "output"
    out.mkdir()
    p, ins = Q.polqa_params(out)
    r, st = Q.run(tmp, out, "qcsheet", p, "p1")
    d = out / _ok(r, st, "qc_sheet")
    return tmp, out, p, ins, d


def test_polqa_covers_gate_and_2026(polqa):
    _tmp, _out, _p, ins, d = polqa
    h, rows, keys = Q.read_sheet(d)
    assert h["sealed"] is True and {x["item_id"] for x in rows} == set(ins["_gate"]) | set(
        ins["_new"]
    )
    assert all("law_current" in x["checks"] for x in rows)
    fp = (d / "leak" / "fingerprint.bin").read_bytes()
    assert fp and len(fp) % 8 == 0
    hashes = {fp[i : i + 8] for i in range(0, len(fp), 8)}
    law_win = next(iter(FQ.windows(Q.LAW_TEXT, 20)))
    assert FQ.window_hash(law_win, 8) not in hashes  # 기준 규정 글과 같은 창은 뺌
    q = next(x for x in rows if x["item_id"] == ins["_gate"][0])["prompt"]["question"]
    assert FQ.window_hash(next(iter(FQ.windows(q, 20))), 8) in hashes
    m = Q.measures(d)["eval.qcsheet"]
    assert m["fingerprint_windows"] == len(fp) // 8 and m["sealed"] is True


def test_polqa_gate_sha_mismatch_refused(polqa, tmp_path):
    _tmp, out, p, _ins, _d = polqa
    r, _st = Q.run(
        tmp_path,
        out,
        "qcsheet",
        {**p, "gate_ids_sha256": "0" * 64},
        "gsha",
        extra=["--precheck-only"],
    )
    pc = _precheck(tmp_path, "gsha")
    assert (
        r.returncode == 2
        and pc["error_type"] == "input_invalid"
        and any(f["item"] == "inputs.gate_ids_fixed" for f in pc["failures"])
    )


def test_polqa_sealed_suite_not_accepted(polqa, tmp_path):
    """봉인 묶음(final_heldout tier eval_suite)을 입력으로 주면 거부 — suite 칸은 받지 않고, exam_qa 자리에 줘도 타입이 달라 거부."""
    _tmp, out, p, _ins, _d = polqa
    s = FX.make_suite(out, tier="final_heldout", name="suite-final-heldout-fx")
    r, _st = Q.run(
        tmp_path,
        out,
        "qcsheet",
        {**p, "suite": FX.ref(out, s)},
        "sealed1",
        extra=["--precheck-only"],
    )
    pc = _precheck(tmp_path, "sealed1")
    assert (
        r.returncode == 2
        and pc["error_type"] == "param_invalid"
        and any(f["item"] == "qc.params_consistent" for f in pc["failures"])
    )
    r2, _st2 = Q.run(
        tmp_path,
        out,
        "qcsheet",
        {**p, "exam_qa": [*p["exam_qa"], FX.ref(out, s)]},
        "sealed2",
        extra=["--precheck-only"],
    )
    pc2 = _precheck(tmp_path, "sealed2")
    assert r2.returncode == 2 and any(f["item"] == "inputs.manifest" for f in pc2["failures"])


def test_polqa_limit_counts_only(polqa, tmp_path):
    _tmp, out, p, _ins, _d = polqa
    r, st = Q.run(tmp_path, out, "qcsheet", {**p, "limit": 3}, "plim")
    d = out / _ok(r, st, "qc_sheet")
    h, rows, keys = Q.read_sheet(d)
    assert (
        rows == []
        and keys == []
        and h["rows"] == 0
        and all(u["drawn"] == 0 for u in h["units"].values())
    )
    assert sum(u["requested"] for u in h["units"].values()) > 0


def test_polqa_apply_sealed_rules(polqa, tmp_path):
    _tmp, out, _p, _ins, d = polqa
    _h, rows, _k = Q.read_sheet(d)
    # basis 가 비지 않으면 거부(봉인 범위는 코드만)
    lines = Q.all_pass(rows)
    lines[0] = {**lines[0], "basis": "짧은 메모"}
    r, st = _apply(tmp_path, out, d, lines, Q.ledger(rows, sealed=True), "pbasis", bench=None)
    assert r.returncode == 2 and st["error_type"] == "review_text_found"
    # close_round 뒤 사건 → 거부(1회)
    ev = Q.ledger(rows, sealed=True)
    ev.append(
        {
            "event": "open_key",
            "session": "agent-A-s1",
            "at": "2026-11-20T01:00:00Z",
            "rows": [rows[0]["row_id"], rows[-1]["row_id"]],
        }
    )
    r2, st2 = _apply(tmp_path, out, d, Q.all_pass(rows), ev, "pround", bench=None)
    assert r2.returncode == 2 and "inputs.access_ledger" in _items(st2)
    # close_round 없음 → 거부
    ev3 = [e for e in Q.ledger(rows, sealed=True) if e["event"] != "close_round"]
    r3, st3 = _apply(tmp_path, out, d, Q.all_pass(rows), ev3, "pnoround", bench=None)
    assert r3.returncode == 2 and "inputs.access_ledger" in _items(st3)
    # 정상
    r4, st4 = _apply(
        tmp_path, out, d, Q.all_pass(rows), Q.ledger(rows, sealed=True), "pok", bench=None
    )
    qd = out / _ok(r4, st4, "qc_exclusions")
    qc, ql = Q.read_qc(qd)
    assert qc["sources"]["polqa_v1"]["policy"] == "checked_only" and all(
        x["status"] == "passed" for x in ql
    )


# ═══════════════════════════ 다른 명령 정체성 ═══════════════════════════


def test_qc_keys_not_in_other_identities():
    from pmodel_eval import checks, heldflow  # noqa: PLC0415
    from pmodel_eval.params import QC_ONLY_KEYS, EvalParams  # noqa: PLC0415

    p = EvalParams.model_validate(
        {"suite": {"ref": "x", "content_id": "merkle:sha256:" + "0" * 64, "path": "<output>/a/b/c"}}
    )
    assert not set(QC_ONLY_KEYS) & set(checks.params_for_identity(p))
    assert not set(QC_ONLY_KEYS) & set(heldflow.identity_params(p.model_dump(mode="json")))
