# SPDX-License-Identifier: Apache-2.0
"""가짜 끝점 종단 시험(원격 0) — 건조 실행: 채택·탈락 사유·장부·레코드 꼴·단독 postcheck · 손잡이마다 그 검사가 탈락시킴(쓰기·눈 가린 판정·판정 코드 대조) ·
고쳐 쓰기 없음(판정 단계·만들지 않음) · 눈 가림(판정 요청에 why_false·kind 없음) · 망침 감도 · 시작 전 거부 · 결정성 · 죽였다가 이어 하기."""

from __future__ import annotations

import json
from pathlib import Path

import eg_testlib as L
import pytest
from pmodel_examgen import checks as CK

K1 = L.key_of("law:9001", "제10조")  # 기본 바꿈 「검사에게 → 법원에」
K2 = L.key_of("law:9002", "제3조")  # 「하여야 한다 → 할 수 있다」
HELD = L.key_of("law:9003", "제7조")


def _run(tmp: Path, *, knobs=None, rows=None, **over):
    out = tmp / "out"
    out.mkdir(parents=True, exist_ok=True)
    pool, reg, blk = L.standard_inputs(out, rows)
    p = L.params(pool, reg, blk, **over)
    rc, st, log = L.run("generate", p, out, tmp / "run", knobs=knobs)
    return out, p, rc, st, log


def _arts(out: Path):
    d = L.art_dir(out, "examgen", "examgen-pilot")
    u = L.art_dir(out, "examgen", "examgen-pilot-units")
    return (
        d,
        u,
        L.rows(d, "records"),
        {ln["unit_id"]: ln for ln in L.rows(u, "units")},
        json.loads((d / "measures.json").read_text(encoding="utf-8")),
    )


def _calls(u: Path, uid: str) -> list[dict]:
    return [c for c in L.rows(u, "calls") if c["unit_id"] == uid]


def test_dry_run_adopts_and_postcheck_passes(tmp_path):
    out, p, rc, st, log = _run(tmp_path)
    assert rc == 0, log[-3000:]
    d, u, recs, lines, ms = _arts(out)
    assert lines[HELD]["status"] == "skipped" and lines[HELD]["reasons"] == ["held_out"]
    ran = [k for k, ln in lines.items() if ln["status"] != "skipped"]
    assert all(lines[k]["status"] == "generated" for k in ran), {
        k: lines[k]["reasons"] for k in ran
    }
    assert len(recs) == len(ran) == 6
    r = next(x for x in recs if x["anchor"]["key"] == K1)
    a = r["anchor"]["text"]
    assert r["statement"] == a[: r["edit"]["at"][0]] + r["edit"]["to"] + a[r["edit"]["at"][1] :]
    assert r["edit"]["from"] == "검사에게" and r["edit"]["gen_kind"] == "agent"
    assert r["judges"]["assess"]["label"] == "false" and r["judges"]["judge"]["outcome"] == "pass"
    assert (
        r["judges"]["judge"]["model"] == "fake-judge" and r["gen"]["generator"]["name"] == "fake-a"
    )
    assert ms["examgen.counts"]["adopted"] == 6 and ms["examgen.judge_probe"]["sensitivity"] == 1.0
    assert ms["examgen.held_out_overlap_total"] == 0
    # 단독 postcheck(같은 산출을 처음부터 다시 셈)
    assert CK.postcheck(d, out=out) == [] and CK.postcheck(u, out=out) == []


def test_blind_requests_have_no_writer_reasons(tmp_path):
    """TS-EG3 꼴 — 눈 가린 판정·판정 요청 바이트에 쓰기 단계의 why_false·kind 글이 없음."""
    out, _p, rc, _st, log = _run(tmp_path)
    assert rc == 0, log[-2000:]
    _d, u, _recs, _lines, _ms = _arts(out)
    calls = _calls(u, K1)
    w = next(c for c in calls if c["cell"] == "gen.write")
    wo = json.loads(w["response"]["raw"]["choices"][0]["message"]["content"])
    for c in calls:
        if c["cell"] in ("gen.assess", "judge", "probe"):
            body = json.dumps(c["request"]["messages"], ensure_ascii=False)
            assert wo["why_false"] not in body and f'"{wo["kind"]}"' not in body
            assert "생성" not in body and "틀린 보기" not in body
    a = next(c for c in calls if c["cell"] == "gen.assess")
    assert a["request"]["sampling"]["temperature"] == 0  # 엔진 gc-14 steps[].sampling: judge


@pytest.mark.parametrize(
    ("knob", "reason"),
    [
        ("w:two_spots", "eg.single_span"),
        ("w:particle", "eg.trivial"),
        ("w:neg_add", "eg.neg_not_added"),
        ("w:absolutizer", "eg.absolutizer"),
        ("w:wrong_decl", "eg.declared_match"),
        ("w:head_anaphora", "eg.self_contained"),
        ("w:whole", "eg.single_span"),
    ],
)
def test_write_knobs_fail_their_check(tmp_path, knob, reason):
    out, _p, rc, _st, log = _run(tmp_path, knobs={"by_unit": {K1: {"gen": knob}}})
    assert rc == 0, log[-2000:]
    _d, u, _recs, lines, _ms = _arts(out)
    ln = lines[K1]
    assert (ln["status"], ln["stage"], ln.get("step")) == ("check_failed", "c1", "write")
    assert reason in ln["reasons"], ln["reasons"]
    assert (
        len([a for a in ln["attempts"] if a.get("step") == "write"]) == 2
    )  # 쓰기 단계는 한 번 고쳐 씀


def test_wild_number_and_neg_only(tmp_path):
    rows = L.pool_rows()
    k = L.key_of("law:9001", "제12조")  # 「30일」
    out, _p, rc, _st, log = _run(
        tmp_path, knobs={"by_unit": {k: {"gen": "w:wild_number"}}}, rows=rows
    )
    assert rc == 0, log[-2000:]
    _d, _u, _recs, lines, _ms = _arts(out)
    assert "eg.number_scale" in lines[k]["reasons"]


def test_abstain_is_not_rewritten(tmp_path):
    out, _p, rc, _st, log = _run(tmp_path, knobs={"by_unit": {K1: {"gen": "w:abstain"}}})
    assert rc == 0, log[-2000:]
    _d, u, _recs, lines, ms = _arts(out)
    ln = lines[K1]
    assert ln["reasons"][0] == "eg.abstain" and len(ln["attempts"]) == 1
    assert [c["cell"] for c in _calls(u, K1)] == ["gen.write"]
    assert ms["examgen.counts"]["abstain"] == 1


def test_assess_same_is_not_rewritten_and_never_judged(tmp_path):
    """TS-EG4·TS-EG5 꼴 — 눈 가린 판정이 same → 그 단위 호출 = 쓰기 1 + 판정 단계 1, 판정 칸 0."""
    out, _p, rc, _st, log = _run(
        tmp_path, knobs={"by_unit": {K1: {"gen": "a:same", "judge": "pass"}}}
    )
    assert rc == 0, log[-2000:]
    _d, u, _recs, lines, ms = _arts(out)
    ln = lines[K1]
    assert (ln["status"], ln["stage"], ln.get("step")) == ("check_failed", "c1", "assess")
    assert "eg.assess_false" in ln["reasons"]
    # gen.<단계> 는 정렬 순위가 같아 같은 시도 안 차례는 call_key(묶음 지문이 듦)로 갈림 — 묶음 판마다 바뀌므로 집합으로 봄(EJ2 §20.10)
    assert sorted(c["cell"] for c in _calls(u, K1)) == ["gen.assess", "gen.write"]
    assert ms["examgen.agree"].get("assess_same") == 1


@pytest.mark.parametrize(
    ("knob", "reason"),
    [
        ("a:elsewhere", "eg.assess_elsewhere"),
    ],
)
def test_assess_knobs(tmp_path, knob, reason):
    """경성(§20.11 ③ (가)) — 눈 가린 판정 첫 답이 탈락이면 둘째 호출도 판정 칸도 부르지 않음."""
    out, _p, rc, _st, log = _run(tmp_path, knobs={"by_unit": {K1: {"gen": knob}}})
    assert rc == 0, log[-2000:]
    _d, u, _recs, lines, _ms = _arts(out)
    assert reason in lines[K1]["reasons"] and lines[K1].get("step") == "assess"
    assert all(c["cell"] != "judge" for c in _calls(u, K1))
    assert [c["cell"] for c in _calls(u, K1)].count("gen.assess") == 1


@pytest.mark.parametrize(
    ("knob", "flag"),
    [
        ("a:off_point", "assess_point_miss"),
        ("a:bad_quote", "assess_quote_miss"),
    ],
)
def test_assess_record_only_knobs(tmp_path, knob, flag):
    """판 5(§20.11 ③ (다)) — point·quote 밖은 기록만: 채택되고 gen.flags 에 표지."""
    out, _p, rc, _st, log = _run(tmp_path, knobs={"by_unit": {K1: {"gen": knob}}})
    assert rc == 0, log[-2000:]
    _d, _u, recs, lines, ms = _arts(out)
    assert lines[K1]["status"] == "generated"
    rec = next(r for r in recs if r["anchor"]["key"] == K1)
    assert flag in rec["gen"]["flags"]
    assert ms["examgen.flags"][flag] >= 1


@pytest.mark.parametrize(
    ("knob", "reason"),
    [
        ("fail", "c2.verdict_fail"),
        ("label_same", "c2.eg_label"),
        ("elsewhere", "c2.eg_elsewhere"),
    ],
)
def test_judge_code_checks_and_no_rewrite_after_judge(tmp_path, knob, reason):
    """TS-EG5·TS-EG6 꼴 — 판정 칸 경성(§20.11 ③ (가))이면 탈락 · 판정 뒤 생성 호출 0. 눈 가린 판정은 두 번(gc-16 votes)."""
    out, _p, rc, _st, log = _run(tmp_path, knobs={"by_unit": {K1: {"judge": knob}}})
    assert rc == 0, log[-2000:]
    _d, u, recs, lines, _ms = _arts(out)
    ln = lines[K1]
    assert (ln["status"], ln["stage"], ln["reasons"]) == ("check_failed", "c2", [reason])
    cells = [c["cell"] for c in _calls(u, K1) if c["cell"] != "probe"]
    # 앞 셋의 차례는 call_key 로 갈림(같은 정렬 순위) — 집합으로 봄(EJ2 §20.10)
    assert sorted(cells[:3]) == ["gen.assess", "gen.assess", "gen.write"] and set(cells[3:]) == {
        "judge"
    }
    assert all(r["anchor"]["key"] != K1 for r in recs)


@pytest.mark.parametrize(
    ("knob", "flag"),
    [
        ("off_point", "judge_point_miss"),
        ("bad_quote", "judge_quote_miss"),
        ("multi", "judge_multi_point"),
    ],
)
def test_judge_record_only_is_adopted(tmp_path, knob, flag):
    """판 5(§20.11 ③ (다)) — 판정 칸 point 밖·인용 재대조 실패·항목 2(multi_point)는 기록만: verdict 가 fail 이어도 채택 · judges.judge.outcome = pass · 이유는 남음."""
    out, _p, rc, _st, log = _run(tmp_path, knobs={"by_unit": {K1: {"judge": knob}}})
    assert rc == 0, log[-2000:]
    _d, _u, recs, lines, _ms = _arts(out)
    assert lines[K1]["status"] == "generated"
    rec = next(r for r in recs if r["anchor"]["key"] == K1)
    assert flag in rec["gen"]["flags"] and rec["judges"]["judge"]["outcome"] == "pass"
    if knob == "multi":
        assert rec["judges"]["judge"]["reasons"] == ["multi_point"]


def test_true_elsewhere_neighbor_is_dropped(tmp_path):
    """이웃(관련 문장)에 진술과 같은 문장이 있으면 판정 둘이 막음(D2-0700 ③)."""
    rows = L.pool_rows()
    r1 = next(r for r in rows if r["id"] == K1)
    stmt = r1["anchor"]["text"].replace("검사에게", "법원에")
    r1["neighbors"] = [{"key": "law:9001#x-0", "text": stmt}, *r1["neighbors"]][:8]
    out, _p, rc, _st, log = _run(tmp_path, rows=rows)
    assert rc == 0, log[-2000:]
    _d, _u, _recs, lines, _ms = _arts(out)
    assert "eg.assess_elsewhere" in lines[K1]["reasons"]


def test_probe_sensitivity_drops_with_lenient_judge(tmp_path):
    """TS-EG8 꼴 — 원문 그대로 진술에도 pass 를 내는 판정 → 감도 < 1 로 보고(run 은 멈추지 않음)."""
    out, _p, rc, _st, log = _run(tmp_path, knobs={"judge": "pass"})
    assert rc == 0, log[-2000:]
    _d, _u, _recs, _lines, ms = _arts(out)
    jp = ms["examgen.judge_probe"]
    assert jp["n"] == 4 and jp["sensitivity"] == 0.0


def test_precheck_rejects_self_judging_and_registry_mismatch(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    pool, reg, blk = L.standard_inputs(out)
    p = L.params(
        pool,
        reg,
        blk,
        paired_models={"fake-a": "fake-a"},
        paired_model_specs={"fake-a": L.judge_spec()},
    )
    rc, _st, log = L.run("generate", p, out, tmp_path / "r1", extra=["--precheck-only"])
    pre = json.loads((tmp_path / "r1" / "precheck.json").read_text(encoding="utf-8"))
    assert rc != 0 and any(x.get("error") == "judge_self_judging" for x in pre["failures"]), pre
    reg2 = L.make_registry(out, [], name="id-registry-other")
    p2 = L.params(pool, reg2, blk)
    rc2, _st2, _log2 = L.run("generate", p2, out, tmp_path / "r2", extra=["--precheck-only"])
    pre2 = json.loads((tmp_path / "r2" / "precheck.json").read_text(encoding="utf-8"))
    assert rc2 != 0 and any(x["item"] == "inputs.pool_registry_same" for x in pre2["failures"]), (
        pre2
    )


def test_precheck_rejects_foreign_source(tmp_path):
    rows = L.pool_rows()
    for r in rows:
        r["meta"]["source"] = "police_investigation_textbook"
    out = tmp_path / "out"
    out.mkdir()
    pool, reg, blk = L.standard_inputs(out, rows)
    rc, _st, _log = L.run(
        "generate", L.params(pool, reg, blk), out, tmp_path / "r", extra=["--precheck-only"]
    )
    pre = json.loads((tmp_path / "r" / "precheck.json").read_text(encoding="utf-8"))
    assert rc != 0 and any(x.get("error") == "source_not_allowed" for x in pre["failures"]), pre


def test_deterministic_twice(tmp_path):
    """TS-EG10 꼴 — 같은 입력·같은 가짜 엔진 두 번 → 레코드 바이트 같음."""
    got = []
    for i in (1, 2):
        out, _p, rc, _st, log = _run(tmp_path / f"t{i}")
        assert rc == 0, log[-2000:]
        d = L.art_dir(out, "examgen", "examgen-pilot")
        got.append([(p.name, p.read_bytes()) for p in sorted((d / "records").iterdir())])
    assert got[0] == got[1]


def test_quota_and_limit_choose_anchors(tmp_path):
    out, _p, rc, _st, log = _run(tmp_path, anchor_quota={"경찰학": 2}, limit=1)
    assert rc == 0, log[-2000:]
    u = L.art_dir(out, "examgen", "examgen-pilot-units")
    lines = L.rows(u, "units")
    chosen = [ln for ln in lines if ln["status"] != "skipped"]
    assert len(chosen) == 1 and chosen[0]["subject"] == "경찰학"


def test_kill_and_resume(tmp_path):
    """끝점 중간에 프로세스가 죽어도(보낸 호출 10 뒤) 같은 명령이 이어 받아 끝냄 — 이미 받은 호출은 다시 보내지 않음."""
    out, p, rc, _st, _log = _run(tmp_path, knobs={"die_after_sent": 10})
    assert rc != 0
    rc2, _st2, log2 = L.run("generate", p, out, tmp_path / "run2")
    assert rc2 == 0, log2[-2000:]
    _d, _u, recs, _lines, ms = _arts(out)
    assert len(recs) == 6 and ms["examgen.calls"]["cached_partial"] > 0


def test_all_abstain_run_is_not_blocked_and_counts_once(tmp_path):
    """data-engineer EG2 J·F — 닻 전부 「만들지 않음」이어도 postcheck 가 막지 않음(eg.checks_ran) · counts.c1 은 첫 이유 하나."""
    out, _p, rc, _st, log = _run(tmp_path, knobs={"gen": "w:abstain"})
    assert rc == 0, log[-2000:]
    _d, _u, recs, _lines, ms = _arts(out)
    assert recs == [] and ms["examgen.counts"]["c1"] == {"eg.abstain": 6}
    assert ms["examgen.anchors"]["not_chosen"] == 0
    assert ms["examgen.counts"]["assess"]["point_miss"] == 0


def test_point_miss_counts_only_false_labels(tmp_path):
    out, _p, rc, _st, log = _run(tmp_path, knobs={"gen": "a:same"})
    assert rc == 0, log[-2000:]
    _d, _u, _recs, _lines, ms = _arts(out)
    assert ms["examgen.counts"]["assess"]["same"] == 6
    assert ms["examgen.counts"]["assess"]["point_miss"] == 0
    assert all("anchors" not in v for v in ms["examgen.by"]["gen_kind"].values())
