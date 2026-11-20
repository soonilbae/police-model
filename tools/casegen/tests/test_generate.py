# SPDX-License-Identifier: Apache-2.0
"""가짜 끝점 종단 시험(원격 0): 자리 고르기 사유·장부·레코드 꼴·postcheck 단독 통과 · 서류·문항 결함 손잡이마다 그 검사가 탈락시킴 ·
시작 전 거부(차단 목록 없음·몫 이름 없음·판정 파일 어긋남) · 판정 파일 없으면 전부 미채택(멈추지 않음) · 죽였다가 이어 하기."""

from __future__ import annotations

import json
import time
from pathlib import Path

import casegen_testlib as L
import pytest
from pmodel_casegen import checks as CK

UNITS = ("prec:900001", "prec:900002", "prec:900003", "prec:900004")
SKIPS = {
    "prec:900005": "held_out",
    "prec:900006": "not_criminal",
    "prec:900007": "facts_short",
    "prec:900008": "facts_by_reference",
    "prec:900009": "offense_unknown",
    "prec:900010": "old_law_only",
}


def _run(tmp: Path, *, knobs=None, files_over=None, **over):
    out = tmp / "out"
    out.mkdir(parents=True, exist_ok=True)
    files = L.make_files(tmp, **(files_over or {}))
    ins = L.standard_inputs(out)
    p = L.params(*ins, files, min_facts_chars=120, **over)
    rc, st, log = L.run("generate", p, out, tmp / "run", cwd=tmp, knobs=knobs)
    return out, p, rc, st, log


def _arts(out: Path):
    d = L.art_dir(out, "casegen", "casegen-pilot")
    u = L.art_dir(out, "casegen", "casegen-pilot-units")
    return (
        d,
        u,
        L.rows(d, "records"),
        {ln["unit_id"]: ln for ln in L.rows(u, "units")},
        json.loads((d / "measures.json").read_text(encoding="utf-8")),
    )


def test_smoke_fake_end_to_end(tmp_path, monkeypatch):
    t0 = time.monotonic()
    out, p, rc, st, log = _run(tmp_path)
    assert rc == 0, log[-3000:]
    assert time.monotonic() - t0 < 30, "smoke 상한 30초"
    d, u, recs, lines, ms = _arts(out)
    assert {k: ln["reasons"][0] for k, ln in lines.items() if ln["status"] == "skipped"} == SKIPS
    assert all(lines[k]["status"] == "generated" for k in UNITS), {
        k: (lines[k]["status"], lines[k]["reasons"]) for k in UNITS
    }
    assert recs and {r["meta"]["source_doc_id"] for r in recs} == set(UNITS)
    for r in recs:
        m = r["meta"]
        assert [x["role"] for x in r["messages"]] == ["user", "assistant"]
        assert m["qa"] == {
            "question": r["messages"][0]["content"],
            "answer": r["messages"][1]["content"],
        }
        assert m["task"] == {"family": "case", "form": m["case"]["form"], "share_tags": ["casegen"]}
        assert (
            m["context"] == {"doc_id": None, "chunk_id": None, "mode": "none", "chars": 0}
            and m["gen"]["evidence"] == []
        )
        assert m["exposure_key"] == f"case:{m['source_doc_id']}" and m["case"]["evidence"]
        assert r["messages"][1]["content"].rstrip().split("\n")[-1].startswith("답:")
        assert (
            "[J" not in r["messages"][1]["content"] and "[R" not in r["messages"][1]["content"]
        ), "근거 번호는 도구가 자른 글로 풀림"
    by_case: dict[str, list[str]] = {}
    for r in recs:
        by_case.setdefault(r["meta"]["source_doc_id"], []).append(r["meta"]["case"]["form"])
    assert all(by_case[k] == lines[k]["forms"] for k in UNITS), (
        "채택 문항 꼴 = 배정 꼴(run 끝에 내린 것 없음)"
    )
    assert ms["casegen.skipped"] == {v: 1 for v in SKIPS.values()}
    assert ms["casegen.held_out_overlap_total"] == 0
    assert ms["casegen.judge_probe"]["caught"] >= 1, "망친 정답이 판정에 걸려야 함"
    calls = L.rows(u, "calls")
    assert {c["cell"] for c in calls} >= {"gen.render", "gen.questions", "judge", "probe"}
    monkeypatch.chdir(tmp_path)  # 설정 파일(가상 표·차단 목록·판정 파일)은 실행 위치 기준
    assert CK.postcheck(d, out=out) == [] and CK.postcheck(u, out=out) == []


RENDER_DEFECTS = {
    "r:field_leak": ("prec:900001", {"cg.k0_shape"}),
    "r:real_name": ("prec:900001", {"cg.k1_names"}),
    "r:copy": ("prec:900001", {"cg.k2_copy"}),
    "r:place": ("prec:900001", {"cg.k2_source_ids"}),
    "r:damage": ("prec:900002", {"cg.k3_consistency"}),
    "r:emergency": ("prec:900002", {"cg.k3_consistency"}),
    "r:undeclared": ("prec:900001", {"cg.k8_changes"}),
    "r:no_changes": ("prec:900001", {"cg.k8_changes", "c1.form_parse"}),
    "r:meta": ("prec:900001", {"cg.no_meta_phrase"}),
    "q:no_record": ("prec:900001", {"cg.record_needed"}),
    "q:bad_basis": ("prec:900001", {"cg.k5_basis"}),
    "q:leak": ("prec:900001", {"cg.k6_leak"}),
}


@pytest.mark.parametrize("mode", sorted(RENDER_DEFECTS))
def test_defect_knob_is_caught(tmp_path, mode):
    """결함을 심은 단위만 그 검사로 1차 탈락(고쳐 쓰기 뒤에도 같은 결함 — 손잡이는 시도마다 같음), 나머지 단위는 통과."""
    unit, want = RENDER_DEFECTS[mode]
    out, _p, rc, _st, log = _run(tmp_path, knobs={"by_unit": {unit: {"gen": mode}}})
    assert rc == 0, log[-2000:]
    _d, _u, recs, lines, _ms = _arts(out)
    ln = lines[unit]
    assert ln["status"] == "check_failed" and ln["stage"] == "c1", (ln["status"], ln["reasons"])
    assert set(ln["reasons"]) & want, f"{mode}: 탈락 이유 {ln['reasons']} 에 {want} 가 있어야 함"
    assert all(lines[k]["status"] == "generated" for k in UNITS if k != unit)
    assert unit not in {r["meta"]["source_doc_id"] for r in recs}


def test_longest_option_run_is_balanced(tmp_path):
    """정답이 늘 가장 긴 보기인 run — run 끝 보기 길이 맞춤이 상한(0.30) 안으로 내리고 장부에 내린 문항을 적음."""
    out, _p, rc, _st, log = _run(tmp_path, knobs={"gen": "q:longest"})
    assert rc == 0, log[-2000:]
    _d, _u, recs, lines, ms = _arts(out)
    lb = ms["casegen.longest_option_share"]
    assert lb["before"] == 1.0 and lb["dropped"] > 0
    assert lb["after"] is None or lb["after"] <= 0.30
    assert any(
        "cg.length_balance" in str(ln.get("dropped")) or ln["reasons"] == ["cg.length_balance"]
        for ln in lines.values()
    )


def test_record_side_judge_fail_is_not_rewritten(tmp_path):
    """판정 탈락이 서류 쪽 이유(record_invalid)면 문항을 고쳐 쓰지 않고 check_failed{c2}(계약 §6)."""
    out, _p, rc, _st, log = _run(
        tmp_path, knobs={"by_unit": {"prec:900002": {"judge": "fail_record"}}}, c2_retry=True
    )
    assert rc == 0, log[-2000:]
    _d, u, _recs, lines, _ms = _arts(out)
    ln = lines["prec:900002"]
    assert ln["status"] == "check_failed" and ln["stage"] == "c2"
    calls = [
        c
        for c in L.rows(u, "calls")
        if c["unit_id"] == "prec:900002" and c["cell"] == "gen.questions"
    ]
    assert len({c["attempt"] for c in calls}) == 1, "문항 단계를 다시 부르지 않음"


def test_no_review_file_means_nothing_adopted_and_no_stop(tmp_path):
    out, _p, rc, _st, log = _run(tmp_path, files_over={"adopt": False})
    assert rc == 0, log[-2000:]
    _d, _u, recs, lines, ms = _arts(out)
    assert recs == []
    assert all(lines[k]["reasons"] == ["offense_not_adopted"] for k in UNITS)
    assert ms["casegen.offense_coverage"]["review"]["adopted_rows"] is None


def test_one_judge_wrong_row_is_not_adopted(tmp_path):
    out, _p, rc, _st, log = _run(tmp_path, files_over={"wrong": ("폭행",)})
    assert rc == 0, log[-2000:]
    _d, _u, _recs, lines, _ms = _arts(out)
    assert lines["prec:900002"]["reasons"] == ["offense_not_adopted"]
    assert lines["prec:900001"]["status"] == "generated"


@pytest.mark.parametrize(
    ("over", "item", "error"),
    [
        ({"name_blocklist": None}, "params.name_blocklist_set", "param_value_missing"),
        (
            {"police_share_extra": [], "scope": "all"},
            "params.share_tags_known",
            "share_tag_unknown",
        ),  # 대량만(D2-0561 — 시범은 막지 않음)
        (
            {
                "offense_table_review": {
                    "filled_path": "review.jsonl",
                    "filled_sha256": None,
                    "judges": 2,
                }
            },
            "inputs.offense_review",
            "review_mismatch",
        ),
        ({"harness": "agent"}, "params.implemented", "param_invalid"),
        ({"strata": {"precedent": ["precedent"]}}, "params.not_accepted", "param_invalid"),
    ],
)
def test_precheck_refusals(tmp_path, over, item, error):
    out = tmp_path / "out"
    out.mkdir()
    files = L.make_files(tmp_path)
    p = L.params(*L.standard_inputs(out), files, min_facts_chars=120)
    p.update(over)
    rc, _st, log = L.run(
        "generate", p, out, tmp_path / "run", cwd=tmp_path, extra=["--precheck-only"]
    )
    assert rc == 2, log[-2000:]
    pc = json.loads((tmp_path / "run" / "precheck.json").read_text(encoding="utf-8"))
    assert any(f["item"] == item and f["error"] == error for f in pc["failures"]), pc["failures"]


def test_stale_review_row_is_review_mismatch(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    files = L.make_files(tmp_path)
    rv = tmp_path / "review.jsonl"
    rv.write_text(
        rv.read_text(encoding="utf-8").replace("@", "@0", 1), encoding="utf-8"
    )  # 표를 고친 뒤의 옛 판정처럼 행 id 하나가 지금 표에 없음
    files["offense_table_review"] = {
        **files["offense_table_review"],
        **L.sha_ref(tmp_path, "review.jsonl"),
    }
    files["offense_table_review"]["filled_sha256"] = (
        files["offense_table_review"].pop("sha256").split(":", 1)[1]
    )
    files["offense_table_review"].pop("path")
    p = L.params(*L.standard_inputs(out), files, min_facts_chars=120)
    rc, _st, log = L.run(
        "generate", p, out, tmp_path / "run", cwd=tmp_path, extra=["--precheck-only"]
    )
    assert rc == 2 and "review_mismatch" in log, log[-2000:]


def test_kill_and_resume(tmp_path):
    """일부러 죽였다가 이어 하기(v1 16.6 GPU-h 사고) — 끝난 호출은 다시 보내지 않음(부분 산출 캐시)."""
    out = tmp_path / "out"
    out.mkdir()
    files = L.make_files(tmp_path)
    p = L.params(*L.standard_inputs(out), files, min_facts_chars=120)
    rc, _st, _log = L.run(
        "generate", p, out, tmp_path / "run1", cwd=tmp_path, knobs={"die_after_sent": 6}
    )
    assert rc != 0, "죽어야 함"
    rc2, _st2, log2 = L.run("generate", p, out, tmp_path / "run2", cwd=tmp_path)
    assert rc2 == 0, log2[-2000:]
    _d, _u, recs, _lines, ms = _arts(out)
    assert recs and ms["casegen.calls"]["cached_partial"] > 0, ms["casegen.calls"]
