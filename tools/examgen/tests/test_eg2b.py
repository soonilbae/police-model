# SPDX-License-Identifier: Apache-2.0
"""EG2b(계약 §17) 구현자 최소 자기 시험 — 가짜 끝점(원격 0).

① 계보: gen.chunk_sha256 = 풀 meta.doc_sha256(문서 학습 뷰 글 sha) — 음성 대조: 레코드 sha 를 바꾸면 gen.unit_lineage · 풀에 칸이 없으면 시작 전 input_invalid.
② 속도: 보존 목록 색인을 한 번만 지음(엔진 HeldUnits 속성을 닻마다 다시 훑지 않음).
③ 참 보기 판정(true_vet): 교재·매뉴얼 풀 + 끔 → param_invalid · 켬 → 채택 레코드에 judges.vet · 눈 가린 판정 bad → eg.vet_ok(쓰기 호출 없음) ·
   verdict ok 인데 항목 거짓 → eg.vet_ok · 판정 칸 원문 점검 거짓·빠짐 → c2.eg_source · 끔(법령) → gen.vet 호출 0·judges.vet = null · 음성 대조: judges.vet 바꿈 → eg.vetted."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import eg_testlib as L
import zstandard
from pmodel_examgen import checks as CK
from pmodel_examgen import plan as PL
from pmodel_examgen._vendor.pmodel_gen.gencli import HeldUnits

K1 = L.key_of("law:9001", "제10조")
TB = "police_textbook"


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


def _rewrite_records(d: Path, fn) -> None:
    """산출 레코드를 고쳐 씀(음성 대조 — manifest 는 그대로라 postcheck 가 레코드만 다시 셈)."""
    sh = d / "records" / "shard_000000.jsonl.zst"
    rows = [fn(r) for r in L.rows(d, "records")]
    data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
    sh.chmod(0o644)
    sh.write_bytes(zstandard.ZstdCompressor().compress(data))


def test_chunk_sha_is_pool_doc_sha_and_negative(tmp_path):
    out, _p, rc, _st, log = _run(tmp_path)
    assert rc == 0, log[-2000:]
    d, _u, recs, _lines, _ms = _arts(out)
    r = next(x for x in recs if x["anchor"]["key"] == K1)
    assert r["gen"]["chunk_sha256"] == L.doc_sha("law:9001")
    assert r["judges"]["vet"] is None

    def bad(x):
        x["gen"]["chunk_sha256"] = "0" * 64
        return x

    _rewrite_records(d, bad)
    items = {f.item for f in CK.post_out(d, out, CK.ExamgenParams.model_validate(_p))}
    assert "gen.unit_lineage" in items


def test_pool_without_doc_sha_is_refused(tmp_path):
    rows = L.pool_rows()
    for r in rows:
        r["meta"].pop("doc_sha256")
    _out, _p, rc, st, log = _run(tmp_path, rows=rows)
    assert rc != 0 and st and st["error_type"] == "input_invalid", log[-1500:]
    assert "inputs.pool_doc_sha" in log


def test_held_index_built_once():
    lines = [{"doc_id": f"d{i}", "item_key": None} for i in range(3)] + [
        {"doc_id": "law:9001", "item_key": "law:9001#제10조"}
    ]
    hu = HeldUnits.from_lines(lines)
    hx = PL.held_index(hu)
    assert PL.held_index(hx) is hx, "멱등"
    assert hx.whole_docs == frozenset({"d0", "d1", "d2"})
    rec = {"anchor": {"doc_id": "law:9001"}, "meta": {"unit_key": "law:9001#제10조"}}
    assert PL.is_held(rec, hx) and PL.is_held(rec, hu)
    assert not PL.is_held({"anchor": {"doc_id": "law:9002"}, "meta": {}}, hx)
    assert PL.is_held({"anchor": {"doc_id": "d1"}}, {"d1"})


def test_textbook_without_true_vet_is_param_invalid(tmp_path):
    _out, _p, rc, st, log = _run(tmp_path, rows=L.pool_rows(source=TB))
    assert rc != 0 and st and st["error_type"] == "param_invalid", log[-1500:]
    assert "params.true_vet" in log


def test_true_vet_adopts_with_vet_record(tmp_path):
    out, p, rc, _st, log = _run(tmp_path, rows=L.pool_rows(source=TB), true_vet=True)
    assert rc == 0, log[-2000:]
    d, u, recs, lines, ms = _arts(out)
    assert len(recs) == 6
    assert [a["step"] for a in lines[K1]["attempts"]] == ["vet", "write", "assess"]
    v = recs[0]["judges"]["vet"]
    assert v["assess"]["outcome"] == "ok" and v["assess"]["reasons"] == []
    assert all(
        v["assess"][k] is True and v["judge"][k] is True
        for k in ("standalone", "current_fact", "intact")
    )
    calls = [c for c in L.rows(u, "calls") if c["unit_id"] == K1]
    vet = next(c for c in calls if c["cell"] == "gen.vet")
    body = json.dumps(vet["request"]["messages"], ensure_ascii=False)
    assert "<관련 문장>" not in body and "<앞 문장>" not in body, (
        "참 보기 판정은 앞뒤·관련 문장을 보지 않음"
    )
    assert vet["request"]["sampling"]["temperature"] == 0
    j = next(c for c in calls if c["cell"] == "judge")
    assert (
        "<원문 점검>" in [m["content"] for m in j["request"]["messages"] if m["role"] == "user"][0]
    )
    assert ms["examgen.counts"]["vet"]["assess"] == {"ran": 6, "ok": 6, "bad": 0, "reasons": {}}
    assert CK.postcheck(d, out=out) == [] and CK.postcheck(u, out=out) == []

    def bad(x):
        x["judges"]["vet"]["judge"]["intact"] = False
        return x

    _rewrite_records(d, bad)
    items = {f.item for f in CK.post_out(d, out, CK.ExamgenParams.model_validate(p))}
    assert "eg.vetted" in items


def test_vet_bad_stops_before_write(tmp_path):
    out, _p, rc, _st, log = _run(
        tmp_path,
        rows=L.pool_rows(source=TB),
        true_vet=True,
        knobs={"by_unit": {K1: {"gen": "v:bad"}}},
    )
    assert rc == 0, log[-2000:]
    _d, u, recs, lines, ms = _arts(out)
    ln = lines[K1]
    assert (ln["status"], ln["reasons"], ln.get("step")) == ("check_failed", ["eg.vet_ok"], "vet")
    cells = [c["cell"] for c in L.rows(u, "calls") if c["unit_id"] == K1]
    assert cells == ["gen.vet"], "참 보기 판정 탈락은 고쳐 쓰지 않고 쓰기를 부르지 않음"
    assert K1 not in {r["anchor"]["key"] for r in recs}
    assert ms["examgen.counts"]["vet"]["assess"]["reasons"] == {"context_dependent": 1}


def test_vet_verdict_ok_but_item_false_is_caught(tmp_path):
    """음성 대조 — 모델이 verdict ok 라 해도 세 항목 하나가 거짓이면 코드가 막음."""
    out, _p, rc, _st, log = _run(
        tmp_path,
        rows=L.pool_rows(source=TB),
        true_vet=True,
        knobs={"by_unit": {K1: {"gen": "v:missing"}}},
    )
    assert rc == 0, log[-2000:]
    _d, _u, _recs, lines, _ms = _arts(out)
    assert lines[K1]["reasons"] == ["eg.vet_ok"]


def test_judge_source_check_bad_or_missing(tmp_path):
    """묶음 판 5(§20.11 ③ (다)) — 판정 칸 원문 점검 거짓·빠짐은 기록만: 채택되고 표지 judge_source · judges.vet.judge 는 장부 그대로(닻 거름은 trainset 이 judges.vet 으로)."""
    for knob in ("src_bad", "src_missing"):
        t = tmp_path / knob
        out, _p, rc, _st, log = _run(
            t, rows=L.pool_rows(source=TB), true_vet=True, knobs={"by_unit": {K1: {"judge": knob}}}
        )
        assert rc == 0, log[-2000:]
        _d, _u, recs, lines, ms = _arts(out)
        assert lines[K1]["status"] == "generated", (knob, lines[K1])
        rec = next(r for r in recs if r["anchor"]["key"] == K1)
        assert "judge_source" in rec["gen"]["flags"]
        vj = rec["judges"]["vet"]["judge"]
        assert not all(vj.get(k) is True for k in ("standalone", "current_fact", "intact"))


def test_law_without_true_vet_has_no_vet_calls(tmp_path):
    out, _p, rc, _st, log = _run(tmp_path)
    assert rc == 0, log[-2000:]
    _d, u, recs, _lines, ms = _arts(out)
    assert not [c for c in L.rows(u, "calls") if c["cell"] == "gen.vet"]
    j = next(c for c in L.rows(u, "calls") if c["cell"] == "judge")
    user = [m["content"] for m in j["request"]["messages"] if m["role"] == "user"][0]
    assert "<원문 점검>" not in user
    assert ms["examgen.counts"]["vet"] is None
    assert all(r["judges"]["vet"] is None for r in recs)


def test_true_vet_samples_whole_topics():
    """eg-anchor-2 — true_vet 켬이면 표본이 주제째(참 후보가 채택 닻에 묶여 주제마다 단위 넷이 필요). 끔은 옛 차례 그대로."""
    rows = L.pool_rows()
    for r in rows:
        r["meta"]["topic_key"] = r["anchor"]["doc_id"]
    held = PL.held_index(set())
    for limit in (2, 3):
        p = SimpleNamespace(seed=7, anchor_quota=None, limit=limit, true_vet=True)
        plan = PL.plan_units(SimpleNamespace(params=p), rows, held)
        assert len({u.rec["meta"]["topic_key"] for u in plan.units}) == 1, limit
    off = PL.plan_units(
        SimpleNamespace(params=SimpleNamespace(seed=7, anchor_quota=None, limit=3, true_vet=False)),
        rows,
        held,
    )
    want = sorted(rows, key=lambda r: (PL.anchor_order(7, r["id"]), r["id"]))[:3]
    assert sorted(u.id for u in off.units) == sorted(r["id"] for r in want)


def test_true_vet_kill_and_resume(tmp_path):
    """참 보기 판정 단계가 든 run 도 보낸 호출 7 뒤 죽였다가 같은 명령으로 이어 받음 — 받은 vet 응답을 다시 보내지 않고 judges.vet 이 같음."""
    rows = L.pool_rows(source=TB)
    out, p, rc, _st, _log = _run(tmp_path, rows=rows, true_vet=True, knobs={"die_after_sent": 7})
    assert rc != 0
    rc2, _st2, log2 = L.run("generate", p, out, tmp_path / "run2")
    assert rc2 == 0, log2[-2000:]
    d, u, recs, _lines, ms = _arts(out)
    assert len(recs) == 6 and ms["examgen.calls"]["cached_partial"] > 0
    assert all(r["judges"]["vet"]["assess"]["outcome"] == "ok" for r in recs)
    assert CK.postcheck(d, out=out) == [] and CK.postcheck(u, out=out) == []
