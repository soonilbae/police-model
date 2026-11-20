# SPDX-License-Identifier: Apache-2.0
"""eval QC3 자기 시험 — evaluate 의 선택 입력 qc(제외 목록, eval.md §24.9.1) · 시트 rows 에서 원 문항 id 를 뺌(사람 결정 D2-0571 ②) ·
KCL 단위 law_current(D2-0571 ④). 계약·골든 시험은 test-engineer 몫 — 여기는 최소 자기 시험과 음성 대조.

입력이 없을 때 바이트 같음은 EV-20(test_eval_forms — 닫힌 책 골든)이 맡는다. 재료는 전부 합성(qc_support·forms_support).
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import fewshot_support as FSUP
import pytest
import qc_support as Q

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from pmodel_eval import checks  # noqa: E402
from pmodel_eval import finalqc as FQ  # noqa: E402
from pmodel_eval import formsflow as FF  # noqa: E402
from pmodel_eval import heldflow as HF  # noqa: E402
from pmodel_eval.params import EvalParams  # noqa: E402

FX = Q.FX
S = Q.S


def _ok(r, st, role):
    assert r.returncode == 0, (r.stdout[-800:], r.stderr[-2000:])
    assert st["state"] == "completed"
    return st[role]


def _suite_recs():
    # 보기 셋인 기록만(합성 평가 묶음 — 과제 하나의 보기 수가 같아야 results.bundle 의 「Σ n × 순환 수」가 맞음).
    # 선거름 대상 p1 은 넣음(목록의 pre_ 줄로 빠지는지)
    return [
        r
        for r in Q.bench_records()
        if len(r["prompt"]["options"]) == 3 and r["id"].split(":")[-1] != "p2"
    ]


def _qc_list(
    out: Path, name: str, *, scope: str, sources: dict[str, str], lines, units=None, rule=None
):
    """글 없는 제외 목록을 직접 지음(타입 checks 를 지키는 꼴) — qcapply 를 거치지 않는 단위 재료."""
    r = FQ.rule()
    ls = sorted(lines, key=lambda x: x["item_id"])
    src: dict[str, dict] = {}
    for s, pol in sources.items():
        src[s] = {"policy": pol, "checked": 0, "passed": 0, "excluded": 0}
    for ln in ls:
        c = src[ln["source"]]
        c["checked"] += 1
        c["passed" if ln["status"] == "passed" else "excluded"] += 1
    reasons: dict[str, int] = {}
    for ln in ls:
        for c in ln["reasons"]:
            reasons[c] = reasons.get(c, 0) + 1
    qc = {
        "scope": scope,
        "rule": rule or r.name,
        "rule_sha256": r.sha256,
        "sheet_content_id": "merkle:sha256:" + "0" * 64,
        "review": {
            "path": "rv/x.jsonl",
            "sha256": "0" * 64,
            "access_path": "rv/x.access.jsonl",
            "access_sha256": "0" * 64,
            "prompt_sha256": "0" * 64,
            "judges": [{"judge": "agent-A", "model": "a"}, {"judge": "agent-B", "model": "b"}],
        },
        "sources": src,
        "units": units or {},
        "checked_ids_sha256": FQ.sha_ids([x["item_id"] for x in ls]),
        "passed_ids_sha256": FQ.sha_ids([x["item_id"] for x in ls if x["status"] == "passed"]),
        "counts": {"by_reason": dict(sorted(reasons.items()))},
    }

    def write(p: Path) -> None:
        (p / "qc.json").write_text(json.dumps(qc, ensure_ascii=False), encoding="utf-8")
        (p / "rows").mkdir()
        if ls:
            (p / "rows" / "shard_000000.jsonl.zst").write_bytes(FX._zst(ls))  # noqa: SLF001

    return FX.commit(
        out,
        tool="eval",
        name=name,
        type_="qc_exclusions",
        params={"fx": name},
        write=write,
        parents=[],
        rights=Q.EVAL_ONLY,
        command="qcapply",
    )


def _line(iid, status="passed", reasons=(), source="bench_fx", unit="u"):
    return {
        "item_id": iid,
        "source": source,
        "unit": unit,
        "status": status,
        "reasons": list(reasons),
        "judges": {"agent-A": "pass", "agent-B": "pass" if status == "passed" else "fail"},
    }


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("qc3")
    out = tmp / "output"
    out.mkdir()
    suite = S.make_pool(out, _suite_recs(), name="suite")
    ckpt = FSUP.make_ckpt(out, max_pos=8192)
    return tmp, out, suite, ckpt


def _eval(w, tag, qc=None, **extra):
    tmp, out, suite, ckpt = w
    p = FSUP.eval_params(out, suite, ckpt, **extra)
    if qc is not None:
        p["qc"] = [FX.ref(out, a) for a in qc]
    return FSUP.run_eval(tmp, out, p, tag)


def _bundle(art):
    return json.loads((art / "bundle.json").read_text(encoding="utf-8"))


def _meas(art):
    return json.loads((art / "measures.json").read_text(encoding="utf-8"))


def _result_ids(art):
    return {
        json.loads(x)["item_id"]
        for x in (art / "results.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    }


# ═══════════════════════════ evaluate + qc ═══════════════════════════


def test_qc3_end_to_end_from_qcapply_drop_failed(world, tmp_path):
    """qcsheet → qcapply(한 행 두 판정자 모두 fail) → evaluate: 제외 줄·선거름 줄만 빠지고, 목록에 없는 문항(z1 — 단위 밖)은 남음(표본 정책)."""
    tmp, out, _suite, _ck = world
    r, st = Q.run(tmp, out, "qcsheet", Q.bench_params(out), "sheet")
    d = out / _ok(r, st, "qc_sheet")
    _h, rows, _k = Q.read_sheet(d)
    lines = Q.all_pass(rows)
    target = next(x for x in rows if x["family"] == "mcq")
    for j in ("agent-A", "agent-B"):
        i = next(
            k for k, x in enumerate(lines) if x["row_id"] == target["row_id"] and x["judge"] == j
        )
        lines[i] = Q.judge_line(target, j, verdict="fail", codes=["gold_wrong"])
    rv = Q.write_review(tmp / "ap", d, lines, Q.ledger(rows))
    base = out.parent / "rv" / "ap"
    shutil.copytree(tmp / "ap" / "reviews", base)
    rv = {
        **rv,
        "filled_path": "rv/ap/" + Path(rv["filled_path"]).name,
        "access_path": "rv/ap/" + Path(rv["access_path"]).name,
    }
    r, st = Q.run(
        tmp,
        out,
        "qcapply",
        {"judged_sheet": FX.ref(out, d), "review": rv, "bench": Q.BENCH_QC},
        "apply",
    )
    qd = out / _ok(r, st, "qc_exclusions")
    _qc, ql = Q.read_qc(qd)
    excluded = {x["item_id"] for x in ql if x["status"] == "excluded"}
    assert target["item_id"] in excluded and "qa:bench_fx:p1" in excluded  # 판정 제외 + 선거름

    r, art = _eval(world, "e2e", qc=[qd])
    assert r.returncode == 0, (r.stdout[-800:], r.stderr[-2000:])
    b = _bundle(art)
    suite_ids = {x["id"] for x in _suite_recs()}
    qdrop = {x["item_id"]: x["reason"] for x in b["dropped_items"] if x["reason"].startswith("qc_")}
    assert qdrop == {i: "qc_excluded" for i in excluded & suite_ids}
    assert _result_ids(art) == suite_ids - set(qdrop)
    unlisted = suite_ids - {x["item_id"] for x in ql}
    assert unlisted and unlisted <= _result_ids(
        art
    )  # 목록에 없는 문항(표본에 안 뽑힘) — drop_failed 라 남음
    assert b["qc"] == {
        "content_ids": [FX.ref(out, qd)["content_id"]],
        "dropped": {"excluded": len(qdrop), "unchecked": 0},
        "units": {
            "fx_main": _qc["units"]["fx_main"]["meets"],
            "fx_short": _qc["units"]["fx_short"]["meets"],
        },
    }
    m = _meas(art)
    led = m["eval.ledger"]
    assert led["dropped"]["qc_excluded"] == len(qdrop) and led["dropped"]["qc_unchecked"] == 0
    assert led["in"] == len(suite_ids) == led["out"] + sum(led["dropped"].values())
    assert (
        m["eval.qc"]["by_source"]["bench_fx"]["policy"] == "drop_failed"
        and m["eval.qc"]["alerts"] == []
    )
    assert checks.postcheck(art, root=out) == []  # 단독 사후 검사도 목록을 다시 적용해 통과


def test_qc3_checked_only_unchecked_and_polqa_alert(world):
    _tmp, out, _s, _c = world
    qd = _qc_list(
        out,
        "qc-polqa-fx",
        scope="polqa",
        sources={"bench_fx": "checked_only"},
        lines=[_line("qa:bench_fx:a01"), _line("qa:bench_fx:a03", "excluded", ["gold_wrong"])],
    )
    r, art = _eval(world, "chk", qc=[qd])
    assert r.returncode == 0, r.stderr[-2000:]
    assert _result_ids(art) == {"qa:bench_fx:a01"}
    b = _bundle(art)
    n_suite = len(_suite_recs())
    assert b["qc"]["dropped"] == {"excluded": 1, "unchecked": n_suite - 2}
    m = _meas(art)
    assert m["eval.qc"]["alerts"] == ["polqa_unchecked"]  # qc.scope_matches — 경보만, 멈추지 않음
    assert m["eval.sample"] is None and m["eval.n"] == 1
    led = m["eval.ledger"]
    assert led["in"] == n_suite == led["out"] + sum(led["dropped"].values())
    assert led["dropped"]["qc_unchecked"] == n_suite - 2 and led["dropped"]["qc_excluded"] == 1


def test_qc3_sample_run_limits_after_qc(world):
    _tmp, out, _s, _c = world
    qd = _qc_list(
        out,
        "qc-lim-fx",
        scope="bench:bench_fx",
        sources={"bench_fx": "drop_failed"},
        lines=[_line("qa:bench_fx:a00", "excluded", ["ambiguous"])],
    )
    r, art = _eval(world, "lim", qc=[qd], limit=2)
    assert r.returncode == 0, r.stderr[-2000:]
    ids = _result_ids(art)
    assert "qa:bench_fx:a00" not in ids and len(ids) == 2  # 목록으로 뺀 뒤 앞 2
    m = _meas(art)
    assert m["eval.sample"]["units_in"] == len(_suite_recs()) - 1
    assert m["eval.ledger"]["dropped"]["beyond_limit"] == len(_suite_recs()) - 1 - 2


@pytest.mark.parametrize(
    "case,item",
    [
        ("unrelated", "qc.related"),
        ("rule", "qc.policy_known"),
        ("twice", "qc.related"),
        ("srcdiff", "qc.related"),
        ("unit2", "qc.related"),
    ],
)
def test_qc3_precheck_refusals(world, case, item):
    _tmp, out, _s, _c = world
    if case == "unrelated":
        qcs = [
            _qc_list(
                out,
                "qc-other",
                scope="bench:x",
                sources={"bench_other": "drop_failed"},
                lines=[_line("qa:bench_other:1", "excluded", ["ambiguous"], source="bench_other")],
            )
        ]
    elif case == "rule":
        qcs = [
            _qc_list(
                out,
                "qc-oldrule",
                scope="bench:bench_fx",
                sources={"bench_fx": "drop_failed"},
                lines=[_line("qa:bench_fx:a00")],
                rule="fq-1",
            )
        ]
    elif case == "srcdiff":  # 목록 줄의 원천이 묶음 문항 원천과 다름
        qcs = [
            _qc_list(
                out,
                "qc-srcdiff",
                scope="bench:bench_fx",
                sources={"bench_fx": "drop_failed", "bench_other": "drop_failed"},
                lines=[_line("qa:bench_fx:a00", source="bench_other"), _line("qa:bench_fx:a01")],
            )
        ]
    elif case == "unit2":  # 같은 판정 단위가 목록 둘에(원천은 다름)
        u = {"n": 1, "defects": 0, "wilson_upper": 0.5, "threshold": 0.5, "meets": True, "stage": 1}
        qcs = [
            _qc_list(
                out,
                "qc-unit-a",
                scope="bench:bench_fx",
                sources={"bench_fx": "drop_failed"},
                lines=[_line("qa:bench_fx:a00")],
                units={"u1": u},
            ),
            _qc_list(
                out,
                "qc-unit-b",
                scope="bench:x",
                sources={"bench_other": "drop_failed"},
                lines=[_line("qa:bench_other:1", source="bench_other")],
                units={"u1": u},
            ),
        ]
    else:
        a = _qc_list(
            out,
            "qc-twice-a",
            scope="bench:bench_fx",
            sources={"bench_fx": "drop_failed"},
            lines=[_line("qa:bench_fx:a00")],
        )
        b = _qc_list(
            out,
            "qc-twice-b",
            scope="bench:bench_fx",
            sources={"bench_fx": "drop_failed"},
            lines=[_line("qa:bench_fx:a02")],
        )
        qcs = [a, b]
    r, art = _eval(world, f"ref-{case}", qc=qcs)
    assert r.returncode == 2 and art is None
    st = json.loads((world[0] / "runs" / f"ref-{case}" / "status.json").read_text(encoding="utf-8"))
    assert item in [f["item"] for f in st["failures"]] and st["error_type"] == "input_invalid"
    want = {
        "srcdiff": "원천이 제외 목록 줄의 원천과 다릅니다",
        "unit2": "판정 단위 u1",
        "twice": "원천 bench_fx 이 제외 목록 둘",
    }
    if case in want:
        assert any(want[case] in f["message"] for f in st["failures"]), st["failures"]


def test_qc3_postcheck_negative_control(world):
    """bundle 의 qc 사유 문항 하나를 일부러 지우면 eval.qc_recompute·장부가 잡음(되돌리면 통과)."""
    _tmp, out, _s, _c = world
    qd = _qc_list(
        out,
        "qc-neg-fx",
        scope="bench:bench_fx",
        sources={"bench_fx": "drop_failed"},
        lines=[
            _line("qa:bench_fx:a04", "excluded", ["ambiguous"]),
            _line("qa:bench_fx:a05", "excluded", ["gold_wrong"]),
        ],
    )
    r, art = _eval(world, "neg", qc=[qd])
    assert r.returncode == 0, r.stderr[-2000:]
    f = art / "bundle.json"
    orig = f.read_bytes()
    b = json.loads(orig)
    b["dropped_items"] = [x for x in b["dropped_items"] if x["item_id"] != "qa:bench_fx:a04"]
    f.write_text(json.dumps(b, ensure_ascii=False), encoding="utf-8")
    probs = checks.postcheck(art, root=out)
    assert any(p.startswith("eval.qc_recompute") for p in probs), probs
    assert any(p.startswith("eval.ledger_closure") for p in probs), probs
    f.write_bytes(orig)
    assert checks.postcheck(art, root=out) == []


def test_qc3_no_qc_keeps_identity_and_other_commands_refuse_qc():
    p = EvalParams.model_validate({"suite": None})
    assert "qc" not in checks.params_for_identity(p)
    assert "qc" in HF.FOREIGN and all("qc" in v for v in FF.FOREIGN.values())


# ═══════════════════════════ D2-0571 ② — 시트 rows 에 원 문항 id 없음 ═══════════════════════════


def test_sheet_rows_have_no_item_ids_even_with_answer_clue(tmp_path):
    """음성 대조: 원 문항 id 에 정답 단서(-amb-)가 있어도 rows 파일 어디에도 문항 id 가 나오지 않음 — key 에만."""
    out = tmp_path / "output"
    out.mkdir()
    recs = Q.bench_records() + [
        Q.rec(
            "bench_fx",
            "kb-amb-0007",
            "s1",
            "단서가 id 에 든 합성 문항입니다",
            ["첫째", "둘째", "셋째"],
        )
    ]
    q = Q.qa(out, "bench-clue-qa", recs, rights=Q.EVAL_ONLY)
    t = Q.text(out, "bench-clue-text", Q.BENCH_DOCS, rights=Q.EVAL_ONLY)
    units = [{"unit": "fx_main", "mode": "sample", "n": 50, "subsets": ["s1", "s2"]}]
    p = {
        "scope": "bench",
        "qc_seed": Q.SEED,
        "units": units,
        "bench_qa": FX.ref(out, q),
        "bench_text": [FX.ref(out, t)],
    }
    r, st = Q.run(tmp_path, out, "qcsheet", p, "clue")
    d = out / _ok(r, st, "qc_sheet")
    disk = Q.read_disk_rows(d)
    _h, _rows, keys = Q.read_sheet(d)
    assert disk and all("item_id" not in x for x in disk)
    raw_rows = json.dumps(disk, ensure_ascii=False)
    ids = [k["item_id"] for k in keys]
    assert "qa:bench_fx:kb-amb-0007" in ids
    assert not any(i in raw_rows for i in ids) and "-amb-" not in raw_rows
    assert all(i in json.dumps(keys, ensure_ascii=False) for i in ids)


def test_sheet_fields_closes_meta_keys(tmp_path):
    """음성 대조: rows.meta 에 문항 id·묶음 표지를 되돌려 넣으면 입력 없이도 sheet.fields 가 잡음(되돌리면 통과)."""
    from pmodel_eval import qcflow  # noqa: PLC0415

    out = tmp_path / "output"
    out.mkdir()
    r, st = Q.run(tmp_path, out, "qcsheet", Q.bench_params(out), "meta")
    d = out / _ok(r, st, "qc_sheet")
    assert not [x for x in qcflow.sheet_boundary(d)[3] if x.startswith("sheet.fields")]
    f = sorted((d / "rows").glob("*.zst"))[0]
    orig = f.read_bytes()
    rows = Q.read_disk_rows(d)
    rows[0]["meta"]["group_id"] = "law:누출"
    f.write_bytes(FX._zst(rows))  # noqa: SLF001
    probs = qcflow.sheet_boundary(d)[3]
    assert any("meta 열쇠" in x for x in probs), probs
    f.write_bytes(orig)
    assert not [x for x in qcflow.sheet_boundary(d)[3] if x.startswith("sheet.fields")]


def test_held_rows_keep_group_marks_in_key_only(tmp_path):
    out = tmp_path / "output"
    out.mkdir()
    lines = [
        Q.held_line(
            f"law:{i}", "law_basis", f"합성 질문 {i}번 — 가상의 근거 조는?", [f"가상법 제{i}조"]
        )
        for i in range(3)
    ]
    for ln in lines:
        ln["group_id"] = (
            "law:" + ln["expected"][0]
        )  # 법령 근거 찾기 묶음 표지 = 정답 조(실제 heldsuite 꼴)
    art = Q.held_suite(out, "law_basis", lines, name="held-law-basis")
    law = Q.law_art(out)
    r, st = Q.run(tmp_path, out, "qcsheet", Q.held_params(out, art, law=law), "law")
    d = out / _ok(r, st, "qc_sheet")
    disk = Q.read_disk_rows(d)
    _h, _rows, keys = Q.read_sheet(d)
    assert all(set(x["meta"]) == {"line_tasks"} for x in disk)
    assert "가상법 제" not in json.dumps([x["meta"] for x in disk], ensure_ascii=False)
    assert {k["pre"]["group_id"] for k in keys} == {
        "law:가상법 제0조",
        "law:가상법 제1조",
        "law:가상법 제2조",
    }


def test_kcl_unit_checks_law_current():
    r = FQ.rule()
    assert r.name == "fq-2" and "law_current" in r.doc["unit_extra_checks"]["kcl"]
