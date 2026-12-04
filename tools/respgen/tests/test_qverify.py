# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: S101, E501, N806, SLF001 — assert, 긴 기대 글, 계약 기호(N·B), 같은 회차 모듈의 내부 함수
"""판 5 `qverify`(respgen.md §35.11~§35.16 — 구현 회차 R-qg2) 구현자 최소 시험(가짜 끝점 — 네트워크 없음). 계약 오라클·음성 대조 확장은 test-engineer 몫.

ⓓ 처분 표 네 칸(코드 cpt 1→2 · sft 하나 어긋남 = pass_split · rl 하나 어긋남 = 버림 · 모델 꼴 하나 어긋남 = 버림) · 결측(length·빈 응답·형식)·라벨 모순 ·
결측 몫 초과 = verify_missing_excess · 유일성(같은 구절 · 인용 없음) · 「보고만」 축 · 중복 제거 · 지문 차단 0(qgv.leak_zero — 심은 적중 · 음성 대조) ·
start_trained.checkpoint null 거부 · 용도 간 겹침 · 형식 사전 점검(모델 ID · 구조 출력 도구 꼴로 고정) · 지문 목록 몫 빠짐 · ndb-1 사본 없음 ·
호출 장부 재생 결정성(같은 입력 → 같은 바이트 · 일부러 죽였다 재개) · 사후 검사 qv.recheck 음성 대조 · 감사 표본 결정성·초기하 상한 · 방식 대조 ·
qgen 보고(qg_report)·cost 꼴 · 선언 대조(types·tool.toml·render-7 사본).
"""

from __future__ import annotations

import json
import shutil
import tomllib
from pathlib import Path
from typing import Any

import pytest
import qgen_fx as Q
import qverify_fx as V
from pmodel_respgen import _frame as F
from pmodel_respgen import qgrun as QG
from pmodel_respgen import qvaudit as A
from pmodel_respgen import qvleak as LK
from pmodel_respgen import qvprompt as QP
from pmodel_respgen import qvrun as QR
from pmodel_respgen._vendor import manifest as M

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(autouse=True)
def _fake_ndb(monkeypatch: pytest.MonkeyPatch) -> None:
    """같은 프로세스에서 부르는 사후 검사(QR.postcheck_dir)도 시험 손잡이 판정 함수를 씀 — 하위 프로세스는 V.env 가 넘김."""
    monkeypatch.setenv(LK.FAKE_NDB_ENV, "1")


def _profile(mode: str, *, mcq: bool = False) -> dict[str, Any]:
    pr = json.loads(json.dumps(Q.PROFILES[mode]))
    pr["overgen"] = 1  # 자리마다 후보 하나 — 처분이 자리 고르기에 가리지 않게
    if not mcq and isinstance(pr["forms"], list):
        pr["forms"] = [f for f in pr["forms"] if not f.startswith("mcq4")]
        if mode == "sft":
            pr["form_shares"] = {"mcq4": 0.0, "ox": 0.5, "short": 0.5}
    return pr


def _setup(tmp: Path, name: str, mode: str, *, mcq: bool = False, qgen_over: dict[str, Any] | None = None, **over: Any):  # noqa: ANN202
    pr = _profile(mode, mcq=mcq)
    out, qp, qg = V.qgen_out(tmp, name, mode=mode, profile=pr, **(qgen_over or {}))
    p = V.world(out, qp, qg, mode=mode, **over)
    p["profile"] = pr
    return out, p, qg


def _unique(qg: dict[str, Any]) -> list[dict[str, Any]]:
    """보이는 글이 한 후보에만 있는 채택 후보(가짜 판정자 정답 표가 겹치지 않게)."""
    vis: dict[str, list[dict[str, Any]]] = {}
    for r in qg["cands"]:
        if r["status"] == "candidate":
            vis.setdefault(QP.visible(r), []).append(r)
    return [xs[0] for xs in vis.values() if len(xs) == 1]


def _go(tmp: Path, name: str, out: Path, p: dict[str, Any], srv: V.FakeVerifier, **env: str) -> dict[str, Any]:
    code, st, log = V.run(p, out, tmp / name / "qv", env=V.env(srv.port, **env))
    assert code == 0, log[-3000:]
    return V.read(out, st)


def _outcome(r: dict[str, Any], cid: str) -> dict[str, Any]:
    return next(x for x in r["outcomes"] if x["id"] == cid)


# ───────────────────────────── ⓓ 처분 표 네 칸 ─────────────────────────────


def test_disposition_cpt_code_one_then_two(tmp_path: Path) -> None:
    out, p, qg = _setup(tmp_path, "c", "cpt")
    info = V.info_of(qg)
    code = [r for r in _unique(qg) if r["key_kind"] == "code"]
    assert len(code) >= 3
    a, b, c = code[0], code[1], code[2]
    va, vb, vc = (QP.visible(x) for x in (a, b, c))
    with V.FakeVerifier(info) as srv:
        srv.plan[("blind", va, 11)] = V.wrong_of(info[va])  # 1회째 어긋남 → 2회째 일치 = 채택 + blind_split
        srv.plan[("blind", vb, None)] = V.wrong_of(info[vb])  # 두 번 다 어긋남 → 버림
        r = _go(tmp_path, "c", out, p, srv)
    calls = {x["id"] for x in r["calls"]}
    assert f"blind:{c['id']}:b1#1" in calls and f"blind:{c['id']}:b2#1" not in calls  # 1회째 일치면 끝
    assert f"blind:{a['id']}:b2#1" in calls
    oa, ob = _outcome(r, a["id"]), _outcome(r, b["id"])
    assert "blind_split" in oa["tags"] and oa.get("reason") != "blind_mismatch"
    assert ob["status"] == "dropped" and ob["reason"] == "blind_mismatch"
    assert QR.postcheck_dir(r["dir"], out) == []


@pytest.mark.parametrize(("mode", "kk", "want"), [("sft", "code", "pass_split"), ("rl", "code", "dropped"), ("sft", "model", "dropped")])
def test_disposition_one_mismatch(tmp_path: Path, mode: str, kk: str, want: str) -> None:
    rl = mode == "rl"
    out, p, qg = _setup(tmp_path, "d", mode)
    if rl:
        p.update(_rl_inputs(out, []))
    info = V.info_of(qg)
    t = next(r for r in _unique(qg) if r["key_kind"] == kk)
    vt = QP.visible(t)
    with V.FakeVerifier(info) as srv:
        srv.plan[("blind", vt, 12)] = V.wrong_of(info[vt])
        r = _go(tmp_path, "d", out, p, srv)
    o = _outcome(r, t["id"])
    if want == "pass_split":
        assert "blind_split" in o["tags"] and o.get("reason") != "blind_mismatch"
        rec = next((x for x in r["records"] if x["id"] == t["id"]), None)
        if rec is not None:
            assert rec["meta"]["qgen"]["verify"]["outcome"] == "pass_split"
            assert [b["match"] for b in rec["meta"]["qgen"]["verify"]["blind"]] == [True, False]
    else:
        assert o["status"] == "dropped" and o["reason"] == "blind_mismatch"


# ───────────────────────────── 결측 · 라벨 모순 · 유일성 · 보고만 ─────────────────────────────


def test_missing_and_contradiction(tmp_path: Path) -> None:
    out, p, qg = _setup(tmp_path, "m", "sft", verify={**V.VERIFY, "missing_max_share": 1.0})
    info = V.info_of(qg)
    u = _unique(qg)
    assert len(u) >= 4
    v0, v1, v2, v3 = (QP.visible(x) for x in u[:4])
    with V.FakeVerifier(info) as srv:
        srv.plan[("blind", v0, 11)] = "__length__"  # 다음 씨앗(11 + 1000)으로 다시 → 답 → 처분 그대로
        srv.plan[("blind", v1, None)] = "__empty__"  # 다시 보내도 빔 → verify_missing(탈락 아님)
        srv.plan[("blind", v2, None)] = "__bad__"  # 형식 실패 → verify_missing
        srv.plan[("axis.scope_narrow", v3, None)] = "contradict"  # 라벨 모순 → 결측 — 보고만 축이라 처분에 안 씀
        r = _go(tmp_path, "m", out, p, srv)
    ids = {x["id"] for x in r["calls"]}
    assert f"blind:{u[0]['id']}:b1#2" in ids and any(x["seed"] == 1011 for x in r["calls"] if x["unit"] == u[0]["id"])
    assert _outcome(r, u[0]["id"])["status"] != "verify_missing"
    for x in (u[1], u[2]):
        o = _outcome(r, x["id"])
        assert o["status"] == "verify_missing" and "reason" not in o
    assert _outcome(r, u[3]["id"])["status"] != "verify_missing"
    m = r["measures"]["respgen.qverify.missing"]
    assert m["final_missing"] == 2 and m["empty"] >= 2 and m["length"] >= 1 and m["form"] >= 2 and m["contradictory"] >= 2
    assert r["measures"]["respgen.qverify.judge"]["contradictory_label_share"] > 0
    assert r["header"]["counts"]["verify_missing"] == 2
    assert QR.postcheck_dir(r["dir"], out) == []


def test_missing_excess_fails(tmp_path: Path) -> None:
    out, p, qg = _setup(tmp_path, "x", "cpt", verify={**V.VERIFY, "missing_max_share": 0.0})
    info = V.info_of(qg)
    v0 = QP.visible(_unique(qg)[0])
    with V.FakeVerifier(info) as srv:
        srv.plan[("blind", v0, None)] = "__empty__"
        code, st, log = V.run(p, out, tmp_path / "x" / "qv", env=V.env(srv.port))
    assert code == 2 and st.get("error_type") == "verify_missing_excess" and "qv.missing_share" in log
    assert not list((out / "respgen").glob("*-verified/*/manifest.json"))  # 산출은 _tmp 에만


def test_uniqueness_and_report_only_axes(tmp_path: Path) -> None:
    out, p, qg = _setup(tmp_path, "u", "sft")
    info = V.info_of(qg)
    ox = [r for r in _unique(qg) if r["form"] in ("ox_k", "ox_a")]
    val = [r for r in _unique(qg) if r["form"] == "value_q"]
    assert len(ox) >= 2 and val
    v0, v1 = QP.visible(ox[0]), QP.visible(ox[1])
    with V.FakeVerifier(info) as srv:
        srv.plan[("uniq", v0, None)] = "no_quote"  # 인용 없음 → 유일성 실패(「원문에 없음」만으로 단정 금지)
        srv.plan[("axis.scope_narrow", v1, None)] = "yes"  # 보고만 — 탈락 아님, 꼬리표·셈만
        r = _go(tmp_path, "u", out, p, srv)
    assert _outcome(r, ox[0]["id"]) | {"tags": []} == {"id": ox[0]["id"], "status": "dropped", "reason": "uniqueness_failed", "tags": []}
    o1 = _outcome(r, ox[1]["id"])
    assert "report_only:qv.axis.scope_narrow" in o1["tags"] and o1.get("reason") != "scope_narrow"
    ro = r["measures"]["respgen.qverify.report_only"]["qv.axis.scope_narrow"]
    assert ro["hits"] >= 1 and ro["checked"] >= ro["hits"]
    assert not [x for x in r["calls"] if x["unit"] == val[0]["id"] and x["kind"] == "uniq"]  # 단답은 유일성 시험 없음
    # 승격 뒤(보고만 목록에서 뺌) — 같은 축 「예」가 탈락
    out2, p2, qg2 = _setup(tmp_path, "u2", "sft", checks_report_only=["qv.axis.modality_same", "qv.axis.general_knowledge"])
    info2 = V.info_of(qg2)
    t = next(r for r in _unique(qg2) if r["form"] in ("ox_k", "ox_a"))
    with V.FakeVerifier(info2) as srv:
        srv.plan[("axis.scope_narrow", QP.visible(t), None)] = "yes"
        r2 = _go(tmp_path, "u2", out2, p2, srv)
    assert _outcome(r2, t["id"])["reason"] == "scope_narrow"


def test_uniqueness_same_quote_on_mcq_and_balance(tmp_path: Path) -> None:
    """4지 유일성(단위 — 같은 구절 하나로 오답 셋 반박 = 무효 · 구절이 원문에 없음 = 실패) + SFT 채택 4지 위치 균형 qv.balance(작은 n 은 성립 불가 — 계약 질문 증거)."""
    out, p, qg = _setup(tmp_path, "q", "sft", mcq=True)
    pp = QR.QverifyParams.model_validate(p)
    t = next(r for r in qg["cands"] if r["status"] == "candidate" and r["form"].startswith("mcq4"))
    ch = {c["id"]: c for c in Q.chunks()}
    B = QR.Builder(pp, [t], [], ch, {}, structured="json_schema")
    it = B.items[0]
    lines = [ln.strip() for ln in it.source.split("\n") if len(ln.strip()) >= 4]

    def row(items: list[dict[str, str]]) -> dict[str, Any]:
        return {"id": "u", "kind": "uniq", "status": "ok", "response": {"content": json.dumps({"items": items}, ensure_ascii=False), "finish_reason": "stop"}}

    ok = [{"option": lt, "verdict": "틀림", "quote": lines[i % len(lines)]} for i, lt in enumerate("ABCD")]
    it.calls["u"], it.verdict = row(ok), "pass"
    B.decide_uniq(it)
    assert it.uniq == {"quotes_ok": True, "distinct": True, "ok": True} and it.verdict == "pass"
    same = [{"option": lt, "verdict": "틀림", "quote": lines[0]} for lt in "ABCD"]
    it.calls["u"], it.verdict = row(same), "pass"
    B.decide_uniq(it)
    assert it.uniq["distinct"] is False and it.verdict == "dropped" and it.vreason == "uniqueness_failed"
    nowhere = [{"option": lt, "verdict": "틀림", "quote": "원문에 없는 지어낸 구절입니다" if lt == "B" else lines[i % len(lines)]} for i, lt in enumerate("ABCD")]
    it.calls["u"], it.verdict = row(nowhere), "pass"
    B.decide_uniq(it)
    assert it.uniq["quotes_ok"] is False and it.vreason == "uniqueness_failed"
    # 전체 run — 합성 청크의 채택 4지 몇 개는 위치 25 ± 5% 를 맞출 수 없어 qv.balance 실패(산출 확정 안 함)
    with V.FakeVerifier(V.info_of(qg)) as srv:
        code, st, log = V.run(p, out, tmp_path / "q" / "qv", env=V.env(srv.port))
    assert code == 1 and st.get("error_type") == "postcheck_failed" and "qv.balance" in log


# ───────────────────────────── 중복 · 지문 차단 ─────────────────────────────


def test_dedup_and_leak_zero(tmp_path: Path) -> None:
    out, p, qg = _setup(tmp_path, "k", "cpt")
    u = _unique(qg)
    target = next(r for r in u if r["form"] != "mcq4_v")
    key = LK.FakeNdb.exact_key(QP._q(target))  # noqa: SLF001 — 질문만 꼴 변형
    p["leak_list"] = V.write_leak(out, extra={key: "sealed_418"}, name="fx-leak-hit")
    with V.FakeVerifier(V.info_of(qg)) as srv:
        r = _go(tmp_path, "k", out, p, srv)
    o = _outcome(r, target["id"])
    assert o["status"] == "dropped" and o["reason"] == "blocklist" and "ndb:exact" in o["tags"]
    lk = r["header"]["leak"]
    assert lk["hits"]["exact"] == 1 and lk["hits"]["by_part"] == {"sealed_418": 1} and lk["list_content_id"] == p["leak_list"]["content_id"]
    assert target["id"] not in {x["id"] for x in r["records"]}
    # 근접 중복: 같은 꼴 질문 5-그램 Jaccard ≥ 0.8 — 기록 안 짝이 없음
    by_form: dict[str, list[set[str]]] = {}
    for x in r["records"]:
        g = QR.grams(x["meta"]["qa"]["question"])
        assert all(QR.jaccard(g, h) < QR.DEDUP_JACCARD for h in by_form.get(x["meta"]["gen"]["form"], []))
        by_form.setdefault(x["meta"]["gen"]["form"], []).append(g)
    assert QR.postcheck_dir(r["dir"], out) == []
    # 음성 대조: 걸린 문항을 기록에 몰래 되돌리면 qgv.leak_zero·qv.leak_zero(+ 장부 재조립 qv.recheck)가 잡음
    d = r["dir"].parent / (r["dir"].name + "x")
    shutil.copytree(r["dir"], d)
    (d / M.MANIFEST_NAME).unlink()
    recs = list(F.iter_shards(d / "records"))
    ok = recs[0]
    bad = json.loads(json.dumps(ok))
    bad["id"] = target["id"]
    bad["messages"][0]["content"] = QP.cpt_visible(target)
    bad["messages"][1]["content"] = QP.cpt_answer(target)
    recs = sorted([*recs, bad], key=lambda x: x["id"])
    shutil.rmtree(d / "records")
    F.write_sharded(d / "records", recs)
    items = {x.item for x in QR.postcheck_dir(d, out)}
    assert {"qgv.leak_zero", "qv.leak_zero", "qv.recheck"} <= items


def test_near_duplicate_same_form_dropped() -> None:
    a = QR.grams("「가상등록법」 제2조에서 등록 기간은 얼마입니까?")
    b = QR.grams("「가상등록법」 제2조에서 등록 기간은 얼마입니까?!")
    c = QR.grams("「가상등록법」 제5조에서 보고 기한은 언제입니까?")
    assert QR.jaccard(a, b) >= QR.DEDUP_JACCARD > QR.jaccard(a, c)


# ───────────────────────────── 시작 전 검사 ─────────────────────────────


def _rl_inputs(out: Path, rows: list[dict[str, Any]], *, checkpoint: bool = True) -> dict[str, Any]:
    mix = V.X.write_artifact(out, tool="mix", name="fx-start-mix", type_="mixed_training_jsonl", shards={"records": [rows]})
    ids = {
        "rule": "ids-1", "run": {"trace_content_id": "merkle:sha256:" + "1" * 64, "params_hash": "x", "parents": {}, "producer": {"tool": "sft", "tool_version": "0"},
                                  "command": "train"},
        "checkpoint": {"content_id": "merkle:sha256:" + "2" * 64, "role": "final", "step": 10} if checkpoint else None,
        "steps": {"total": 10, "counted": 10, "records_per_step": 1, "epochs_counted": 1}, "records_content_id": mix["content_id"],
        "init_content_id": "merkle:sha256:" + "3" * 64, "split_content_id": None, "counts": {"trained": len(rows)},
    }  # fmt: skip
    tr = V.write_artifact(out, tool="sft", name="fx-trained-ids" + ("" if checkpoint else "-nock"), type_="sft_trained_ids",
                            jsons={"ids.json": ids, "lists/trained.json": sorted(r["id"] for r in rows)})  # fmt: skip
    return {"start_mix": mix, "start_trained": tr}


def test_precheck_start_trained_checkpoint_null_and_pair(tmp_path: Path) -> None:
    out, p, _qg = _setup(tmp_path, "s", "rl")
    p.update(_rl_inputs(out, [], checkpoint=False))
    code, _st, log = V.run(p, out, tmp_path / "s" / "pc", extra=("--precheck-only",))
    assert code == 2 and "inputs.start_trained_pair" in log and "checkpoint 가 null" in log
    p2 = dict(p)
    p2.pop("start_mix")
    p2.pop("start_trained")
    code2, _st, log2 = V.run(p2, out, tmp_path / "s" / "pc2", extra=("--precheck-only",))
    assert code2 == 2 and "inputs.start_trained_pair" in log2


def test_xmode_drops_used_in_sft(tmp_path: Path) -> None:
    out, p, qg = _setup(tmp_path, "r", "rl")
    t = next(r for r in _unique(qg) if r["form"] in ("value_q", "list_q"))  # ox_pair 는 줄기가 지시 글뿐이라 질문 열쇠가 없음(사실 열쇠로만)
    seen = {"id": "trained:1", "task_name": "t", "messages": [{"role": "user", "content": "질문: " + QP._q(t)}, {"role": "assistant", "content": "답: x"}],  # noqa: SLF001
            "meta": {"source": "law", "source_doc_id": "law:OTHER", "qa": {"question": QP._q(t), "answer": "x"}}}  # noqa: SLF001 — fmt: skip
    p.update(_rl_inputs(out, [seen]))
    with V.FakeVerifier(V.info_of(qg)) as srv:
        r = _go(tmp_path, "r", out, p, srv)
    o = _outcome(r, t["id"])
    assert o["status"] == "dropped" and o["reason"] == "used_in_sft"
    cm = r["measures"]["respgen.qverify.cross_mode"]
    assert cm["hits"]["question"] + cm["hits"]["both"] == 1 and cm["hits_by_origin"] == {"qgen": 0, "existing": 1} and cm["trained_records"] == 1
    xs = r["header"]["xmode"]["start"]
    assert xs["checkpoint"]["content_id"] == "merkle:sha256:" + "2" * 64 and xs["steps_counted"] == 10
    assert xs["trace_content_id"] == "merkle:sha256:" + "1" * 64
    assert QR.postcheck_dir(r["dir"], out) == []


def test_probe_model_mismatch_and_tool_mode(tmp_path: Path) -> None:
    out, p, qg = _setup(tmp_path, "p", "cpt")
    with V.FakeVerifier(V.info_of(qg), model_id="fx/other") as srv:
        code, st, log = V.run(p, out, tmp_path / "p" / "qv", env=V.env(srv.port))
    assert code == 2 and "verify_probe_failed" in log or "endpoint_model_mismatch" in log
    with V.FakeVerifier(V.info_of(qg), no_reasoning=True) as srv:
        code, st, log = V.run(p, out, tmp_path / "p" / "qv2", env=V.env(srv.port))
    assert code == 2 and "verify_probe_failed" in log and "③" in log
    with V.FakeVerifier(V.info_of(qg), no_json_schema=True) as srv:  # json_schema 거부 → 도구 호출 꼴로 고정
        r = _go(tmp_path, "p3", out, p, srv)
    assert r["header"]["verifier"]["structured"] == "tool" and r["records"]
    assert all("tools" in x["request"] for x in r["calls"])


def test_precheck_leak_list_and_rule(tmp_path: Path) -> None:
    out, p, qg = _setup(tmp_path, "l", "cpt")
    p["leak_list"] = V.write_leak(out, drop_part="dev_299", name="fx-leak-drop")
    with V.FakeVerifier(V.info_of(qg)) as srv:
        code, _st, log = V.run(p, out, tmp_path / "l" / "a", env=V.env(srv.port), extra=("--precheck-only",))
        assert code == 2 and "inputs.leak_list_parts" in log
        p["leak_list"] = V.write_leak(out, text_col=True, name="fx-leak-text")
        code, _st, log = V.run(p, out, tmp_path / "l" / "b", env=V.env(srv.port), extra=("--precheck-only",))
        assert code == 2 and "inputs.leak_list_no_text" in log
        p.pop("leak_list")
        code, _st, log = V.run(p, out, tmp_path / "l" / "c", env=V.env(srv.port), extra=("--precheck-only",))
        assert code == 2 and "inputs.leak_list_parts" in log
        p["leak_list"] = V.write_leak(out, name="fx-leak-ok")
        e = V.env(srv.port)
        e.pop("PMODEL_RESPGEN_FAKE_NDB")  # 공용 사본이 없으면 시작하지 않음(조용히 0 적중을 내지 않음)
        code, _st, log = V.run(p, out, tmp_path / "l" / "d", env=e, extra=("--precheck-only",))
        assert code == 2 and "inputs.leak_rule" in log


# ───────────────────────────── 장부 재생 결정성 · 재개 ─────────────────────────────


def test_replay_deterministic_and_resume(tmp_path: Path) -> None:
    out, p, qg = _setup(tmp_path, "z", "sft")
    info = V.info_of(qg)
    with V.FakeVerifier(info) as srv:
        r1 = _go(tmp_path, "z1", out, p, srv)
    # 같은 입력 다른 출력 루트 — 같은 바이트(끝점 응답이 같으면)
    out2, p2, qg2 = _setup(tmp_path, "z2", "sft")
    with V.FakeVerifier(V.info_of(qg2)) as srv:
        r2 = _go(tmp_path, "z2", out2, p2, srv)
    assert r1["manifest"]["content_id"] == r2["manifest"]["content_id"]
    assert r1["rep_manifest"]["content_id"] == r2["rep_manifest"]["content_id"]
    # 일부러 죽임: 유일성 단계 호출을 모두 거부 + 연속 실패 상한 1 → endpoint_unavailable(맹검 단계 덩이는 부분 산출에 남음)
    out3, p3, qg3 = _setup(tmp_path, "z3", "sft")
    p3k = {**p3, "verify": {**p3["verify"], "abort_after_consecutive_failures": 1}}
    with V.FakeVerifier(V.info_of(qg3), fail_kinds={"uniq"}) as srv:
        code, st, log = V.run(p3k, out3, tmp_path / "z3" / "k1", env=V.env(srv.port))
    assert code == 1 and st.get("error_type") == "endpoint_unavailable"
    assert list((out3 / "_partial").rglob("blind/chunk_*.jsonl.zst"))
    with V.FakeVerifier(V.info_of(qg3)) as srv:
        code, st, log = V.run(p3k, out3, tmp_path / "z3" / "k2", env=V.env(srv.port))
        assert code == 0, log[-2000:]
        assert not [x for x in srv.requests if x["kind"] == "blind"]  # 다 쓴 맹검 덩이는 다시 보내지 않음
    r3 = V.read(out3, st)
    assert r3["manifest"]["resumed_from"] is not None
    assert [x["id"] for x in r3["records"]] == [x["id"] for x in r1["records"]]


def test_recheck_catches_ledger_tampering(tmp_path: Path) -> None:
    out, p, qg = _setup(tmp_path, "t", "cpt")
    with V.FakeVerifier(V.info_of(qg)) as srv:
        r = _go(tmp_path, "t", out, p, srv)
    assert QR.postcheck_dir(r["dir"], out) == []
    d = r["dir"].parent / (r["dir"].name + "y")
    shutil.copytree(r["dir"], d)
    (d / M.MANIFEST_NAME).unlink()
    calls = list(F.iter_shards(d / "calls"))
    acc = {x["id"] for x in r["records"]}
    g = next(x for x in calls if x["kind"] == "blind" and x["unit"] in acc)
    g["response"]["content"] = json.dumps({"answer": "전혀 다른 값 999"}, ensure_ascii=False)  # 장부 답을 바꾸면 처분이 달라짐
    shutil.rmtree(d / "calls")
    F.write_sharded(d / "calls", calls)
    assert "qv.recheck" in {x.item for x in QR.postcheck_dir(d, out)}


# ───────────────────────────── 감사 표본 · 방식 대조 ─────────────────────────────


def test_audit_draw_deterministic_and_bounds() -> None:
    acc = [f"id{i:03d}" for i in range(400)]
    d1 = A.draw(accepted=acc, split_tagged=acc[:80], dropped=[(f"x{i}", "blind_mismatch" if i % 2 else "dedup") for i in range(90)],
                verify_reasons=QR.VERIFY_REASONS, seed=7, n=150)  # fmt: skip
    d2 = A.draw(accepted=list(reversed(acc)), split_tagged=acc[:80], dropped=[(f"x{i}", "blind_mismatch" if i % 2 else "dedup") for i in range(90)],
                verify_reasons=QR.VERIFY_REASONS, seed=7, n=150)  # fmt: skip
    assert d1 == d2 and d1["layers"]["A"]["n"] == 150 and len(set(d1["layers"]["A"]["ids"])) == 150
    assert not set(d1["layers"]["B"]["ids"]) & set(d1["layers"]["A"]["ids"]) and d1["layers"]["B"]["n"] <= A.B_MAX
    c = d1["layers"]["C"]
    assert c["n"] == 50 and c["by_reason"] == {"blind_mismatch": 45, "dedup": 5}  # 검증 단계 사유 먼저
    assert A.draw(accepted=acc, split_tagged=[], dropped=[], verify_reasons=(), seed=8, n=150)["layers"]["A"]["ids"] != d1["layers"]["A"]["ids"]
    small = A.draw(accepted=acc[:20], split_tagged=[], dropped=[], verify_reasons=(), seed=7, n=150)
    assert small["layers"]["A"]["n"] == 20  # 채택이 n 보다 적으면 전수
    # 초기하 단측 95% 상한(계약 §35.16 4′ ㉠ 수치)
    for N, want in ((2000, (1.9, 3.0, 4.0, 4.95)), (10000, (1.96, 3.1, 4.11, 5.06)), (500, (1.6, 2.6, 3.6, 4.4))):
        got = tuple(round(A.hypergeom_upper(N, 150, k)["share"] * 100, 2) for k in range(4))
        assert got == want
    assert A.hypergeom_upper(20, 20, 1)["D_upper"] == 1


def test_method_compare_cells_and_rates() -> None:
    blind = {f"i{k}": k % 2 == 0 for k in range(10)}
    vote = {f"i{k}": k % 3 == 0 for k in range(10)}
    mc = A.compare_cells(blind, vote, 0)
    n = {c: mc["cells"][c]["N"] for c in A.CELLS}
    assert n == {"both_accept": 2, "blind_only": 3, "vote_only": 2, "both_drop": 3} and sum(n.values()) == 10
    cells = json.loads(json.dumps(mc["cells"]))
    for c, k in (("both_accept", 0), ("blind_only", 1), ("vote_only", 1)):
        cells[c]["k"] = k
    cells["both_drop"]["g"] = 1
    cells["vote_only"]["g"] = 1
    rb = A.method_rates(cells, "blind2")
    assert rb["residual_error"]["value"] == pytest.approx((2 * 0 / 2 + 3 * 1 / 3) / 5)
    assert rb["false_reject"]["value"] == pytest.approx((2 * 1 / 2 + 3 * 1 / 3) / 5)
    cells["blind_only"]["n"] = 0  # n_c = 0 → 미측정 — 합에서 뺀 값과 함께
    rb2 = A.method_rates(cells, "blind2")
    assert rb2["residual_error"]["value"] is None and rb2["residual_error"]["unmeasured"] == ["blind_only"]
    assert rb2["residual_error"]["value_measured_only"] == pytest.approx(0.0)


def test_teacher_vote_and_compare_in_run(tmp_path: Path) -> None:
    qo = {"self_solve_k": 4}
    out, p, qg = _setup(tmp_path, "v", "sft", qgen_over=qo, verify={**V.VERIFY, "method_compare": "teacher_vote"})
    with V.FakeVerifier(V.info_of(qg)) as srv:
        r = _go(tmp_path, "v", out, p, srv)
    mc = r["report"]["method_compare"]
    assert mc is not None and sum(mc["cells"][c]["N"] for c in A.CELLS) == r["header"]["counts"]["in"] - r["header"]["counts"]["verify_missing"]
    # teacher_vote run — 끝점 없음(판정자 model 없이), 처분 = 31B k=4 다수결 + 인용
    pv = {**p, "method": "teacher_vote", "verify": {**V.VERIFY}}
    pv.pop("model")
    code, st, log = V.run(pv, out, tmp_path / "v" / "vote", env={"PMODEL_RESPGEN_FAKE_STUDENT": "1", "PMODEL_RESPGEN_FAKE_NDB": "1"})
    assert code == 0, log[-2000:]
    rv = V.read(out, st)
    assert rv["calls"] == [] and rv["header"]["method"] == "teacher_vote" and rv["header"]["verifier"]["name"] == "teacher_vote"
    live = [c for c in qg["cands"] if c["status"] == "candidate"]
    want_ok = {c["id"] for c in live if c["self_solve"]["agree"] * 2 > c["self_solve"]["k"] and c["self_solve"]["quote_ok"] >= 1}
    got_bad = {o["id"] for o in rv["outcomes"] if o.get("reason") == "blind_mismatch"}
    assert got_bad == {c["id"] for c in live} - want_ok
    # self_solve k < 4 인 후보 산출은 teacher_vote 를 받지 않음
    out2, p2, qg2 = _setup(tmp_path, "v2", "sft")
    pv2 = {**p2, "method": "teacher_vote"}
    pv2.pop("model")
    code2, _st, log2 = V.run(pv2, out2, tmp_path / "v2" / "vote", env={"PMODEL_RESPGEN_FAKE_STUDENT": "1", "PMODEL_RESPGEN_FAKE_NDB": "1"},
                             extra=("--precheck-only",))  # fmt: skip
    assert code2 == 2 and "inputs.self_solve_k" in log2


# ───────────────────────────── 비용 · qgen 보고 ─────────────────────────────


def test_cost_cumulative_and_qgen_report(tmp_path: Path) -> None:
    out, p, qg = _setup(tmp_path, "w", "cpt")
    qc = qg["header"]["cost"]
    assert set(qc) == {"own", "cumulative", "gpu_seconds_at"} and qc["own"]["gen_calls"] == qc["cumulative"]["gen_calls"]
    assert qc["own"]["verify_calls"] == 0 and "gpu_seconds" not in qc["own"]  # 기계 값은 내용 밖
    mq = qg["measures"]["respgen.qgen.cost"]
    assert mq["own"]["gpu_seconds"] == mq["cumulative"]["gpu_seconds"] and mq["own"]["gen_calls"] == qc["own"]["gen_calls"]
    rep_dir = out / qg["status"]["qg_report"]
    rep = json.loads((rep_dir / "report.json").read_text())
    oc = list(F.iter_shards(rep_dir / "outcomes"))
    assert rep["command"] == "qgen" and len(oc) == len(qg["cands"]) and rep["records_content_id"] == qg["manifest"]["content_id"]
    assert all(set(x) <= {"id", "status", "reason", "tags"} for x in oc)  # 글 칸 없음
    with V.FakeVerifier(V.info_of(qg)) as srv:
        r = _go(tmp_path, "w", out, p, srv)
    c = r["measures"]["respgen.qverify.cost"]
    assert c["own"]["gpu_seconds"] == 0.0 and c["own"]["gen_calls"] == 0 and c["own"]["verify_calls"] == len(r["calls"])
    assert c["cumulative"]["gen_calls"] == qc["own"]["gen_calls"] and c["cumulative"]["verify_calls"] == len(r["calls"])
    assert c["cumulative"]["gpu_seconds"] == mq["own"]["gpu_seconds"]
    assert c["accepted"]["records"] == len(r["records"]) and c["accepted"]["student_tokens"] > 0 and c["rate_pending"] is False
    assert r["report"]["records_content_id"] == r["manifest"]["content_id"]
    assert r["report"]["audit"]["population"]["N"] == len(r["records"])


# ───────────────────────────── 선언·사본 대조 ─────────────────────────────


def test_types_and_tool_toml_declarations() -> None:
    types = tomllib.loads((ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml").read_text(encoding="utf-8"))["types"]
    t = types["qgen_verified_jsonl"]
    doc = (ROOT / "docs/tools/respgen.md").read_text(encoding="utf-8")
    rec = next(x for x in doc.split("\n") if x.startswith('record = "synthetic_jsonl + meta.qgen{'))
    assert f'record = "{t["record"]}"' == rec  # record 문자열 = 계약 §35.14 바이트 그대로
    assert t["is_a"] == "synthetic_jsonl" and t["requires"] == ["qgv.verified", "qgv.leak_zero"] and not set(t["checks"]) & set(t["requires"])
    assert types["qgen_report"]["checks"] == ["report.shape", "report.ledger_matches_records"]
    tool = tomllib.loads((ROOT / "tools/respgen/tool.toml").read_text(encoding="utf-8"))
    prod = next(x for x in tool["produces"] if x["role"] == "qverify")
    need = set(t["checks"]) | set(t["requires"]) | {"split.no_registered_units", "record.lineage", "gen.unit_lineage", "gen.no_held_out", "gen.single_model"}
    assert need <= set(prod["postcheck"]) and set(QR.POSTCHECKS) <= set(prod["postcheck"])
    assert tool["commands"]["qverify"]["network"] is True and "qverify" in tool["tool"]["commands"]
    for e in ("verify_probe_failed", "verify_missing_excess"):
        assert e in tool["errors"]
    names = set(tool["measures"]["names"])
    assert set(QR.QV_MEASURES) <= names


def test_render7_copy_matches_eval() -> None:
    import sys  # noqa: PLC0415

    sys.path.insert(0, str(ROOT / "tools/eval/src"))
    from pmodel_eval import genscore as GS  # noqa: PLC0415

    assert QP.GEN_INST_V1 == GS.GEN_INST_V1 and QP.ANS_INST_V1 == GS.ANS_INST_V1
    assert QP.render7_user("질문 글", ["가", "나", "다", "라"]) == GS.user_turn("질문 글", ["가", "나", "다", "라"])


def test_shown_of_matches_builder_record() -> None:
    """qgrun.shown_of(후보 기록) — 재풀이 꼬리표와 qverify 맹검 대조가 같은 정답 열쇠를 씀."""
    rec = {"form": "ox_pair", "question": QG.G.QG_OX_PAIR_STEM_V1, "options": [{"text": "가", "from": "anchor"}, {"text": "나", "from": "swap"}],
           "answer": {"letter": "OX"}}  # fmt: skip
    assert QG.shown_of(rec)[1:] == ("ox_pair", "OX")
    assert QG.agrees(QG.norm_answer("O, X", "ox_pair") or "", "OX", "ox_pair")
