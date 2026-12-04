# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: S101, E501, N806, SLF001 — assert, 긴 기대 글, 계약 기호, 같은 회차 모듈의 내부 함수
"""판 5 `qanswer`(respgen.md §35.12 · §35.14~§35.16 — 구현 회차 R-qg3) 구현자 최소 시험(가짜 31B · 가짜 gpt-oss — 네트워크 없음).
계약 오라클·음성 대조 확장은 test-engineer 몫.

ⓐ 답 줄 마지막 보장(경로 둘 — 1차 정답 · 1차 실패 → 2차 정답 제시 재작성) + 음성 대조(마지막 줄 변조 → qga.answer_line_last)
ⓑ qa-claim-1 탈락(모순 · 근거 없음 · 인용 불일치) · 1차·2차 모두 실패 → answer_failed(꼬리표 qa:p1·qa:p2) · 결측 다시 보내기·verify_missing
ⓒ 지문 목록 전달 기록 = qverify 머리 값(변조 → qga.leak_passthrough)
ⓓ 결정성(같은 입력 → 같은 content_id·바이트) · 끝점 중단 뒤 재개(31B 생성 덩이 이어 받음 — 같은 산출)
ⓔ 비용 누적(qgen own + qverify own + 자기 own) ⓕ 감사 표본 결정성(qa-audit-1 — 씨앗 순서 · 경로 나눔)
+ srt-1 판정 단위 시험 · 시작 전 검사 거부 · 선언 대조(types·tool.toml·렌더 사본).
"""

from __future__ import annotations

import json
import re
import shutil
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
import qanswer_fx as W
import qverify_fx as V
from pmodel_respgen import _frame as F
from pmodel_respgen import qaprompt as QA
from pmodel_respgen import qarun as QAR
from pmodel_respgen import qathink as QT
from pmodel_respgen import qvaudit as A
from pmodel_respgen import qvleak as LK
from pmodel_respgen import qvprompt as QP
from pmodel_respgen import selfrules as SR

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(autouse=True)
def _fake_ndb(monkeypatch: pytest.MonkeyPatch) -> None:
    """같은 프로세스 사후 검사(qverify 산출을 다시 읽는 일은 없지만 가짜 학생·판정 함수 손잡이를 맞춤)."""
    monkeypatch.setenv(LK.FAKE_NDB_ENV, "1")
    monkeypatch.setenv("PMODEL_RESPGEN_FAKE_STUDENT", "1")


@pytest.fixture(scope="module")
def base(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """qgen → qverify(SFT) 한 번 — 시험마다 출력 루트를 복사해 씀(캐시·장부가 섞이지 않게)."""
    tmp = tmp_path_factory.mktemp("qa")
    w = W.verified(tmp, "base")
    assert len(W.items_of(w)) >= 5
    return w


def _copy(base: dict[str, Any], tmp: Path, name: str) -> dict[str, Any]:
    w = dict(base)
    w["out"] = W.copy_out(base["out"], tmp / name / "out")
    return w


def _go(
    w: dict[str, Any],
    tmp: Path,
    name: str,
    srv: W.FakeClaims,
    faults: dict[str, Any] | None = None,
    **over: Any,
) -> tuple[int, dict, str]:
    p = W.world(w, **over)
    return W.run(p, w["out"], tmp / name / "qa", env=W.env(srv.port, faults))


def _ok(
    w: dict[str, Any],
    tmp: Path,
    name: str,
    srv: W.FakeClaims,
    faults: dict[str, Any] | None = None,
    **over: Any,
) -> dict[str, Any]:
    code, st, log = _go(w, tmp, name, srv, faults, **over)
    assert code == 0, log[-3000:]
    return W.read(w["out"], st)


def _outcome(r: dict[str, Any], rid: str) -> dict[str, Any]:
    return next(x for x in r["outcomes"] if x["id"] == rid)


def _by_chunk(w: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for r in W.items_of(w):
        out.setdefault(W.chunk_of(r), []).append(r)
    return out


# ───────────────────────────── ⓐ 답 줄 마지막 · 경로 둘 ─────────────────────────────


def test_answer_line_last_two_routes(base: dict[str, Any], tmp_path: Path) -> None:
    w = _copy(base, tmp_path, "a")
    items = W.items_of(w)
    t0, t1 = items[0], items[1]
    faults = {
        t0["id"]: "first:answer="
        + W.gold_answer(t0)
        + "|think",  # 1차 정답(생각 칸 있음) → teacher_correct
        t1["id"]: "first:answer=" + W.gold_answer(t1) + "|trailing",
    }  # 1차 답 줄 뒤 글 → no_answer_line → 2차
    with W.FakeClaims() as srv:
        r = _ok(w, tmp_path, "a", srv, faults)
    recs = {x["id"]: x for x in r["records"]}
    assert set(recs) == {x["id"] for x in items}  # 모두 채택(가짜 판정자 기본 = supported)
    for it in items:
        new = recs[it["id"]]["messages"][1]["content"]
        assert new.split("\n")[-1] == it["messages"][1]["content"]  # 마지막 줄 = 정답 답 줄 바이트
        assert recs[it["id"]]["messages"][0] == it["messages"][0]  # 사용자 턴 바이트 그대로
    a0 = recs[t0["id"]]["meta"]["qgen"]["answer"]
    assert a0["route"] == "teacher_correct" and a0["think"]["thought_tokens"] > 0
    assert recs[t0["id"]]["messages"][1]["content"].startswith(
        "먼저 문제를 살핀다.\n\n"
    )  # 생각 글 P + 빈 줄 + A′
    assert recs[t1["id"]]["meta"]["qgen"]["answer"]["route"] == "rewritten_with_answer"
    assert r["header"]["routes"] == {"teacher_correct": 1, "rewritten_with_answer": len(items) - 1}
    m = r["measures"]["respgen.qanswer.routes"]
    assert (
        m["teacher_correct"]["accepted"] == 1
        and m["rewritten_with_answer"]["targets"] == len(items) - 1
    )
    assert (
        r["measures"]["respgen.qanswer.counts"]["pass1_failed"]["no_answer_line"] == len(items) - 1
    )
    assert QAR.postcheck_dir(r["dir"], w["out"]) == []
    # 음성 대조 — 마지막 줄 뒤에 글을 붙인 사본은 사후 검사가 잡음
    bad = W.copy_out(r["dir"], tmp_path / "a" / "bad")
    rows = list(F.iter_shards(bad / "records"))
    rows[0]["messages"][1]["content"] += "\n덧붙임"
    shutil.rmtree(bad / "records")
    F.write_sharded(bad / "records", rows)
    items_found = {x.item for x in QAR.postcheck_dir(bad, w["out"])}
    assert "qga.answer_line_last" in items_found and "qa.claims_recheck" in items_found


# ───────────────────────────── ⓑ 주장 대조 탈락 · 재작성 실패 ─────────────────────────────


def test_claim_drops_and_answer_failed(base: dict[str, Any], tmp_path: Path) -> None:
    w = _copy(base, tmp_path, "b")
    bc = _by_chunk(w)
    fail_both = bc["ch3"][0]  # 1차·2차 모두 생각 칸 둘 → think_leak
    wrong_first = bc["ch1"][0]  # 1차 오답 → 2차 정답 제시 재작성 → 그 뒤 주장 대조
    p1_right = bc["ch2"][
        0
    ]  # 1차 정답(teacher_correct) → 주장 대조에서 모순 → 즉시 탈락(2차 없음 — 〔132619Z ②〕)
    faults = {fail_both["id"]: "think2", wrong_first["id"]: "first:answer=틀린 답",
              p1_right["id"]: "first:answer=" + W.gold_answer(p1_right) + "|think"}  # fmt: skip
    # 26판(D2-1078 §35.12 ④) — 1차 정답 + 인용 불일치(supported 인데 인용이 원문에 없음) → qa:p1:cite_mismatch 하나(2차 없음)
    assert len(bc["ch1"]) >= 2
    p1_cite = bc["ch1"][1]
    faults[p1_cite["id"]] = "first:answer=" + W.gold_answer(p1_cite) + "|think"
    with W.FakeClaims() as srv:
        srv.claim_plan[(W.CH_MARK["ch2"], None)] = "contradict"
        srv.claim_plan[(W.CH_MARK["ch1"], None)] = "bad_quote"
        r = _ok(w, tmp_path, "b", srv, faults)
    of = _outcome(r, fail_both["id"])
    assert of["status"] == "dropped" and of["reason"] == "answer_failed"
    assert "qa:p1:think_leak" in of["tags"] and "qa:p2:think_leak" in of["tags"]

    # 21판 §35.14 — 주장 대조 실패도 사유는 answer_failed 하나 · 원인은 대조한 시도의 꼬리표(2차 경로면 1차 원인도)
    def cause_ok(o: dict[str, Any], cause: str) -> bool:
        k = "p1" if "route:teacher_correct" in o["tags"] else "p2"  # 대조한 시도 = 채택 경로의 시도
        other = [t for t in o["tags"] if t.startswith("qa:p") and t != f"qa:{k}:{cause}"]
        if f"qa:{k}:{cause}" not in o["tags"] or o["reason"] != "answer_failed":
            return False
        # 1차 풀이가 주장 대조에서 떨어지면 qa:p1 하나만(2차 호출 없음) · 2차 경로면 1차 생성 원인 하나가 함께
        return other == [] if k == "p1" else (len(other) == 1 and other[0].startswith("qa:p1:"))

    for it in bc["ch2"]:
        assert cause_ok(_outcome(r, it["id"]), "claim_contradicted"), _outcome(r, it["id"])
    for it in bc["ch1"]:
        assert cause_ok(_outcome(r, it["id"]), "cite_mismatch"), _outcome(
            r, it["id"]
        )  # 인용이 원문에 없음 → 26판: claim_unsupported 와 갈라 cite_mismatch
    o1 = _outcome(r, p1_cite["id"])
    assert "route:teacher_correct" in o1["tags"] and [
        t for t in o1["tags"] if t.startswith("qa:p")
    ] == ["qa:p1:cite_mismatch"]
    p1_claim = [
        o
        for o in r["outcomes"]
        if "route:teacher_correct" in o["tags"] and o.get("reason") == "answer_failed"
    ]
    assert p1_claim and all(not any(t.startswith("qa:p2:") for t in o["tags"]) for o in p1_claim)
    assert not any(
        x["id"] == f"gen:{o['id']}:p2" for o in p1_claim for x in r["calls"]
    )  # 2차 생성 호출 없음
    ow = _outcome(r, wrong_first["id"])
    assert "route:rewritten_with_answer" in ow["tags"] and ow["reason"] == "answer_failed"
    assert "qa:p1:answer_mismatch" in ow["tags"] and "qa:p2:cite_mismatch" in ow["tags"]
    c = r["measures"]["respgen.qanswer.claims"]
    assert c["quote_mismatch"] == len(bc["ch1"]) and c["contradicted"] == len(bc["ch2"])
    assert c["dropped"] == {
        "claim_contradicted": len(bc["ch2"]),
        "claim_unsupported": 0,
        "cite_mismatch": len(bc["ch1"]),
    }
    assert r["header"]["counts"]["dropped"] == {
        "answer_failed": 1 + len(bc["ch2"]) + len(bc["ch1"])
    }
    assert {o["reason"] for o in r["outcomes"] if o["status"] == "dropped"} == {"answer_failed"}
    assert {x["id"] for x in r["records"]} == {x["id"] for x in bc["ch3"][1:]}
    assert (
        QAR.postcheck_dir(r["dir"], w["out"]) == []
        and QAR.report_postcheck(r["rep_dir"], w["out"]) == []
    )
    # 음성 대조 — 원인 꼬리표가 닫힌 목록 밖 · 옛 사유(claim_contradicted 를 처분 사유로) · 2차 원인 꼬리표 빠짐 → report.shape
    for nm, edit in (("t1", "bogus_cause"), ("t2", "old_reason"), ("t3", "drop_p2")):
        d = r["rep_dir"].parent / (r["rep_dir"].name + nm)
        shutil.copytree(r["rep_dir"], d)
        rows = list(F.iter_shards(d / "outcomes"))
        if edit == "bogus_cause":
            x = next(o for o in rows if o["id"] == fail_both["id"])
            x["tags"] = [t if not t.startswith("qa:p1:") else "qa:p1:bogus" for t in x["tags"]]
        elif edit == "old_reason":
            x = next(o for o in rows if o["id"] == bc["ch2"][0]["id"])
            x["reason"] = "claim_contradicted"
        else:
            x = next(o for o in rows if o["id"] == fail_both["id"])
            x["tags"] = [t for t in x["tags"] if not t.startswith("qa:p2:")]
        shutil.rmtree(d / "outcomes")
        F.write_sharded(d / "outcomes", rows)
        assert "report.shape" in {y.item for y in QAR.report_postcheck(d, w["out"])}, nm


def test_claim_missing_retry_and_verify_missing(base: dict[str, Any], tmp_path: Path) -> None:
    w = _copy(base, tmp_path, "m")
    bc = _by_chunk(w)
    with W.FakeClaims() as srv:
        srv.claim_plan[(W.CH_MARK["ch2"], 11)] = (
            "__empty__"  # 첫 시도 빔 → 다음 씨앗(1011)으로 다시 → 통과
        )
        srv.claim_plan[(W.CH_MARK["ch3"], None)] = (
            "drop_number"  # 번호 빠짐 — 다시 보내도 → verify_missing(탈락 아님)
        )
        r = _ok(w, tmp_path, "m", srv, None, verify={**V.VERIFY, "missing_max_share": 1.0})
    for it in bc["ch2"]:
        assert _outcome(r, it["id"])["status"] in ("pass", "pass_split")
        assert any(x["id"] == f"claim:{it['id']}#2" and x["seed"] == 1011 for x in r["calls"])
    for it in bc["ch3"]:
        o = _outcome(r, it["id"])
        assert o["status"] == "verify_missing" and "claims:missing:form" in o["tags"]
    assert r["measures"]["respgen.qanswer.claims"]["missing"]["final_missing"] == len(bc["ch3"])
    # 결측 몫 상한(기본 0.05)을 넘으면 산출을 내지 않고 verify_missing_excess
    w2 = _copy(base, tmp_path, "m2")
    with W.FakeClaims() as srv:
        srv.claim_plan[(W.CH_MARK["ch3"], None)] = "__bad__"
        code, _st, log = _go(w2, tmp_path, "m2", srv)
    assert code == 2 and "verify_missing_excess" in log


# ───────────────────────────── ⓒ 지문 목록 전달 기록 ─────────────────────────────


def test_leak_passthrough_and_negative_control(base: dict[str, Any], tmp_path: Path) -> None:
    w = _copy(base, tmp_path, "c")
    with W.FakeClaims() as srv:
        r = _ok(w, tmp_path, "c", srv)
    want = w["qv"]["header"]["leak"]["list_content_id"]
    assert want and r["header"]["leak_list_passthrough"] == {
        "input_list_content_id": want,
        "checked_here": False,
    }
    assert all(
        x["meta"]["qgen"]["leak_list_passthrough"]
        == {"input_list_content_id": want, "checked_here": False}
        for x in r["records"]
    )
    bad = W.copy_out(r["dir"], tmp_path / "c" / "bad")
    rows = list(F.iter_shards(bad / "records"))
    rows[-1]["meta"]["qgen"]["leak_list_passthrough"]["input_list_content_id"] = (
        "merkle:sha256:" + "f" * 64
    )
    shutil.rmtree(bad / "records")
    F.write_sharded(bad / "records", rows)
    assert "qga.leak_passthrough" in {x.item for x in QAR.postcheck_dir(bad, w["out"])}
    # meta.gen 필수 기록 칸(§35.14 〔R-qg3 ③〕) — 빠지거나 부모와 다르면 record.required_fields
    assert "record.required_fields" not in {x.item for x in QAR.postcheck_dir(r["dir"], w["out"])}
    # family 없는 부모 기록(지금 qverify 기록 꼴) → 통과 · 칸을 지어내지 않음
    assert all("family" not in x["meta"]["gen"]["generator"] for x in r["records"])
    assert all(x["meta"]["gen"]["generator"].get("name") for x in r["records"])
    for nm, edit in (
        ("g1", "drop_sentence"),
        ("g2", "drop_gen"),
        ("g3", "change"),
        ("g4", "drop_generator_name"),
    ):
        b2 = W.copy_out(r["dir"], tmp_path / "c" / nm)
        rows = list(F.iter_shards(b2 / "records"))
        g = rows[0]["meta"]["gen"]
        if edit == "drop_sentence":
            del g["answer"]["sentence"]
        elif edit == "drop_gen":
            del rows[0]["meta"]["gen"]
        elif edit == "drop_generator_name":
            del g["generator"]["name"]
        else:
            g["fact_id"] = str(g["fact_id"]) + "x"
        shutil.rmtree(b2 / "records")
        F.write_sharded(b2 / "records", rows)
        assert "record.required_fields" in {x.item for x in QAR.postcheck_dir(b2, w["out"])}, nm
    assert QAR.gen_missing({"unit_id": "u"})[:1] == ["chunk_sha256"]
    ok_gen = {"unit_id": "u", "chunk_sha256": "s", "form": "ox_a", "fact_id": "f", "generator": {"name": "g"},
              "answer": {"span": None, "start": None, "end": None, "sentence": "문장", "sentence_start": 0, "sentence_end": 2}}  # fmt: skip
    assert QAR.gen_missing(ok_gen) == []  # family 없음 = 통과
    assert QAR.gen_missing({**ok_gen, "generator": {"family": "x"}}) == ["generator.name"]


# ───────────────────────────── ⓓ 결정성 · 재개 ─────────────────────────────


def test_determinism_and_resume(base: dict[str, Any], tmp_path: Path) -> None:
    faults = {
        W.items_of(base)[0]["id"]: "first:answer=" + W.gold_answer(W.items_of(base)[0]) + "|think"
    }
    got = []
    for nm in ("d1", "d2"):
        w = _copy(base, tmp_path, nm)
        with W.FakeClaims() as srv:
            got.append(_ok(w, tmp_path, nm, srv, faults))
    a, b = got
    assert (
        a["manifest"]["content_id"] == b["manifest"]["content_id"]
        and a["rep_manifest"]["content_id"] == b["rep_manifest"]["content_id"]
    )
    assert [json.dumps(x, sort_keys=True) for x in a["records"]] == [
        json.dumps(x, sort_keys=True) for x in b["records"]
    ]
    # 끝점이 주장 대조 중 멈춤(연속 실패 상한 1) → endpoint_unavailable · 31B 생성 덩이는 부분 산출에 남음 → 같은 명령 재개 = 같은 산출
    w3 = _copy(base, tmp_path, "d3")
    with W.FakeClaims() as srv:
        for mk in W.CH_MARK.values():
            srv.claim_plan[(mk, None)] = "__400__"
        code, _st, log = _go(
            w3,
            tmp_path,
            "d3",
            srv,
            faults,
            verify={**V.VERIFY, "abort_after_consecutive_failures": 1},
        )
    assert code != 0 and "endpoint_unavailable" in log
    part = list((w3["out"] / "_partial").glob("*/qanswer/gen/chunk_*.jsonl.zst"))
    assert part, "31B 생성 덩이가 부분 산출에 남아야 함"
    with W.FakeClaims() as srv:
        r3 = _ok(
            w3,
            tmp_path,
            "d3b",
            srv,
            faults,
            verify={**V.VERIFY, "abort_after_consecutive_failures": 1},
        )
    assert r3["manifest"]["resumed_from"] is not None
    assert [json.dumps(x, sort_keys=True) for x in r3["records"]] == [
        json.dumps(x, sort_keys=True) for x in a["records"]
    ]


# ───────────────────────────── ⓔ 비용 누적 · ⓕ 감사 표본 ─────────────────────────────


def test_cost_cumulative(base: dict[str, Any], tmp_path: Path) -> None:
    w = _copy(base, tmp_path, "e")
    with W.FakeClaims() as srv:
        r = _ok(w, tmp_path, "e", srv)
    c = r["measures"]["respgen.qanswer.cost"]
    gens = [x for x in r["calls"] if x["kind"] == "gen" and not x.get("skipped")]
    claims = [x for x in r["calls"] if x["kind"] == "claim"]
    assert c["own"]["gen_calls"] == len(gens) and c["own"]["verify_calls"] == len(claims)
    qg_own = base["qg"]["header"]["cost"]["own"]
    qv_own = base["qv"]["header"]["cost"]["own"]
    assert c["cumulative"]["gen_calls"] == qg_own["gen_calls"] + qv_own["gen_calls"] + len(gens)
    assert c["cumulative"]["verify_calls"] == qg_own["verify_calls"] + qv_own["verify_calls"] + len(
        claims
    )
    assert c["cumulative"]["gpu_seconds"] >= c["own"]["gpu_seconds"] >= 0.0
    assert r["header"]["cost"]["cumulative"] == {
        "gen_calls": c["cumulative"]["gen_calls"],
        "verify_calls": c["cumulative"]["verify_calls"],
    }
    assert (
        c["accepted"]["records"] == len(r["records"])
        and c["accepted"]["student_tokens"] > 0
        and c["rate_pending"] is False
    )
    assert "gpu_seconds" not in r["header"]["cost"]["own"]  # 기계 값은 내용 밖


def test_audit_sample_deterministic(base: dict[str, Any], tmp_path: Path) -> None:
    rs = []
    for nm, seed in (("f1", 0), ("f2", 0), ("f3", 7)):
        w = _copy(base, tmp_path, nm)
        with W.FakeClaims() as srv:
            rs.append(_ok(w, tmp_path, nm, srv, audit_seed=seed, audit_n=3))
    acc = [x["id"] for x in rs[0]["records"]]
    a0, a1, a2 = (x["report"]["audit"] for x in rs)
    assert (
        a0["population"]["N"] == len(acc)
        and a0["population"]["content_id"] == rs[0]["manifest"]["content_id"]
    )
    assert a0["layers"]["A"]["ids"] == A.ordered(acc, 0)[:3] == a1["layers"]["A"]["ids"]
    assert a2["layers"]["A"]["ids"] == A.ordered(acc, 7)[:3]
    # 경로 나눔 = 실제 meta.qgen.answer.route(§35.14 — by_route{경로: {ids_sha256, n}})
    route = {x["id"]: x["meta"]["qgen"]["answer"]["route"] for x in rs[0]["records"]}
    br = a0["layers"]["A"]["by_route"]
    for rt in QAR.ROUTES:
        part = [i for i in a0["layers"]["A"]["ids"] if route[i] == rt]
        assert br[rt] == {"ids_sha256": A.ids_sha256(part), "n": len(part)}
    assert sum(v["n"] for v in br.values()) == a0["layers"]["A"]["n"]
    # 명령별 머리 칸 — 부모 = 검증 문답 산출
    assert rs[0]["report"]["parent_content_id"] == base["qv"]["manifest"]["content_id"]
    assert QAR.report_postcheck(rs[0]["rep_dir"], rs[0]["rep_dir"].parents[2]) == []
    c0 = a0["layers"]["C"]
    assert c0["false_drop"] is None and all(
        v["wrong_drop"] is None for v in c0["by_reason"].values()
    )
    # 음성 대조(〔125910Z 조건 1〕) — 같은 경로 안에서 뽑힌 한 건을 안 뽑힌 채택 한 건으로 바꾸고 경로 해시·수도 맞춰 줌 → 추출식 재구성이 잡음
    r0 = rs[0]
    ida = list(a0["layers"]["A"]["ids"])
    rt = next(
        rt
        for rt in QAR.ROUTES
        if any(route[i] == rt for i in ida) and any(route[j] == rt and j not in ida for j in acc)
    )
    old = next(i for i in ida if route[i] == rt)
    new = next(j for j in acc if route[j] == rt and j not in ida)
    d = r0["rep_dir"].parent / (r0["rep_dir"].name + "x")
    shutil.copytree(r0["rep_dir"], d)
    doc = json.loads((d / "report.json").read_text())
    ida2 = [new if i == old else i for i in ida]
    doc["audit"]["layers"]["A"]["ids"] = ida2
    part = [i for i in ida2 if route[i] == rt]
    doc["audit"]["layers"]["A"]["by_route"][rt] = {"ids_sha256": A.ids_sha256(part), "n": len(part)}
    (d / "report.json").write_text(json.dumps(doc, ensure_ascii=False))
    got = [
        x
        for x in QAR.report_postcheck(d, r0["rep_dir"].parents[2])
        if x.item == "report.ledger_matches_records"
    ]
    assert got and "층 A" in got[0].message


# ───────────────────────────── srt-1 판정 단위 ─────────────────────────────

USER = "질문: 다음 진술이 옳으면 O, 틀리면 X 를 고르십시오.\n가상 규정은 30일 이내에 신고하도록 정한다.\n\n마지막 줄에 「답: …」 꼴로 답을 적으십시오."
REC = {
    "id": "x",
    "task_name": "qgen.sft.ox_k",
    "messages": [{"role": "user", "content": USER}, {"role": "assistant", "content": "답: O"}],
    "meta": {},
}


def _row(**kw: Any) -> dict[str, Any]:
    r = {"raw": "조문은 신고 기한을 30일로 정한다.\n답: O", "think": ["thought\n규정을 살핀다. 처음엔 답: X 라고 생각했으나 다시 본다."], "truncated": False,
         "a_tokens": 20, "resp_tokens": 100, "thought_tokens": 30, "rsn_tokens": 80, "train_tokens": 200}  # fmt: skip
    r.update(kw)
    return r


def _j(row: dict[str, Any], stage: int = 1) -> QT.Composed:
    return QT.judge(REC, row, stage, max_new=1024, seq_len=8192)


def test_srt1_rules() -> None:
    ok = _j(_row())
    assert (
        ok.reason is None
        and ok.new
        == "규정을 살핀다. 처음엔 답: X 라고 생각했으나 다시 본다.\n\n조문은 신고 기한을 30일로 정한다.\n답: O"
    )  # 생각 안 초안 답 무시
    assert _j(_row(raw="풀이.\n답: X")).reason == "answer_mismatch"
    assert _j(_row(truncated=True)).reason == "too_long"
    assert _j(_row(think=["thought\n가", "thought\n나"])).reason == "think_leak"
    assert _j(_row(think=["thought\n먼저 <|channel> 본다."])).reason == "think_leak"
    assert _j(_row(raw="<think>x</think>풀이.\n답: O")).reason == "think_leak"
    assert _j(_row(a_tokens=1025)).reason == "too_long"
    assert _j(_row(resp_tokens=QT.SRT_RESPONSE_MAX_V1)).reason is None
    assert _j(_row(resp_tokens=QT.SRT_RESPONSE_MAX_V1 + 1)).reason == "too_long"
    assert (
        _j(_row(think=["thought\n규정을 본다. the answer is given as O."])).reason
        == "cites_hidden_context"
    )
    assert _j(_row(think=["thought\n[정답] 칸을 보면 O 이다."]), 2).reason == "cites_hidden_context"
    assert (
        _j(
            _row(
                think=[
                    "thought\nFirst I check every condition of the rule and then follow the stated facts carefully."
                ]
            )
        ).reason
        == "lang"
    )
    assert _j(_row(train_tokens=8193)).reason == "seq_over"
    e = _j(_row(think=["thought\n"]))
    assert (
        e.reason is None
        and e.new == "조문은 신고 기한을 30일로 정한다.\n답: O"
        and "thought_empty" in e.flags
    )
    assert _j(_row(think=None)).new == "조문은 신고 기한을 30일로 정한다.\n답: O"
    assert QT.trim_thought("thought\n가.\n\n\n\n\n나.") == "가.\n\n\n나."
    assert _j(_row(skipped="prompt_too_long")).reason == "prompt_too_long"
    assert QA.sentences("첫째다. 둘째인가?셋째\n\n넷째.") == [
        "첫째다.",
        "둘째인가?",
        "셋째",
        "넷째.",
    ]


# ───────────────────────────── 시작 전 검사 ─────────────────────────────


def test_precheck_rejects(base: dict[str, Any], tmp_path: Path) -> None:
    w = _copy(base, tmp_path, "p")
    d = w["out"] / w["qv_status"]["qverify"]
    h = json.loads((d / "qverify.json").read_text())
    h["mode"], h["verifier"]["reference"] = "rl", True
    (d / "qverify.json").write_text(json.dumps(h, ensure_ascii=False))
    with W.FakeClaims() as srv:
        code, _st, log = W.run(W.world(w, profile={**W.PROFILE_SFT, "mode": "cpt"}), w["out"], tmp_path / "p" / "qa",
                               env=W.env(srv.port), extra=("--precheck-only",))  # fmt: skip
    assert code == 2
    for item in ("inputs.items_mode_sft", "inputs.items_not_reference", "params.profile"):
        assert item in log, item
    # 검증 방식 대조 전용 산출(verifier.name = teacher_vote — 참고 행 아님)도 거부(§35.19)
    w2 = _copy(base, tmp_path, "p2")
    d2 = w2["out"] / w2["qv_status"]["qverify"]
    h2 = json.loads((d2 / "qverify.json").read_text())
    h2["verifier"]["name"], h2["verifier"]["reference"] = "teacher_vote", False
    (d2 / "qverify.json").write_text(json.dumps(h2, ensure_ascii=False))
    with W.FakeClaims() as srv:
        code2, _st2, log2 = W.run(
            W.world(w2),
            w2["out"],
            tmp_path / "p2" / "qa",
            env=W.env(srv.port),
            extra=("--precheck-only",),
        )
    assert code2 == 2 and "inputs.items_not_reference" in log2 and "teacher_vote" in log2
    assert "inputs.items_mode_sft" not in log2  # 다른 거부와 섞이지 않음(음성 대조 — 이 거부만)


# ───────────────────────────── 선언 대조 ─────────────────────────────


def test_declarations_and_render_copy() -> None:
    types = tomllib.loads(
        (ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml").read_text(encoding="utf-8")
    )["types"]
    t = types["qgen_sft_jsonl"]
    doc = (ROOT / "docs/tools/respgen.md").read_text(encoding="utf-8")
    rec = next(
        x
        for x in doc.split("\n")
        if x.startswith('record = "training_jsonl + meta{task{family, form, share_tags[], chance}')
    )
    # record 문자열 = 계약 §35.14 바이트 그대로 — 단 문안 안 주석 괄호(〔R-qg3 ③ · 125253Z〕 …)는 types.toml 에서 주석 줄로 옮김(문자열 파싱 가능하게)
    rec = re.sub(r"\(〔R-qg3 ③[^)]*\)", "", rec)
    # 〔plan-reviewer 131115Z 조건 1〕 generator 는 name 만 필수 — family 는 부모에 있을 때만(family?) · 계약 문안 정렬은 설계자 몫
    rec = rec.replace("generator{name, family}}", "generator{name, family?}}")
    assert f'record = "{t["record"]}"' == rec
    assert (
        "gen{unit_id, chunk_sha256, form, fact_id, answer{span, start, end, sentence, sentence_start, sentence_end}"
        in t["record"]
    )
    assert t["files"] == [
        "qanswer.json",
        "records/shard_{idx:06d}.jsonl.zst",
        "calls/shard_{idx:06d}.jsonl.zst",
    ]
    assert t["is_a"] == "training_jsonl" and not set(t["checks"]) & set(t["requires"])
    assert {"qga.answer_line_last", "qga.leak_passthrough"} <= set(t["requires"])
    en = types["qgen_report"]["enums"]
    assert en["qa_drop_reason"] == list(QAR.QA_DROP_REASONS) == ["answer_failed"]
    assert en["qa_attempt_cause"] == list(QAR.QA_ATTEMPT_CAUSES)
    assert set(en["qa_drop_reason"]) <= set(types["qgen_candidates"]["enums"]["qg_drop_reason"])
    tool = tomllib.loads((ROOT / "tools/respgen/tool.toml").read_text(encoding="utf-8"))
    prod = next(x for x in tool["produces"] if x["role"] == "qanswer")
    assert set(t["checks"]) | set(t["requires"]) <= set(prod["postcheck"]) and set(
        QAR.POSTCHECKS
    ) <= set(prod["postcheck"])
    assert tool["commands"]["qanswer"]["network"] is True and "qanswer" in tool["tool"]["commands"]
    assert set(QAR.QA_MEASURES) <= set(tool["measures"]["names"])
    sys.path.insert(0, str(ROOT / "tools/trainset/src"))
    from pmodel_trainset import doctasks as D  # noqa: PLC0415

    assert D.RL_TAIL == QP.ANS_INST_V1  # 렌더 사본(QV_RENDER_V1) = trainset 정본
    assert QA.render_sha256() == QP.sha(
        QP.canon([QP.GEN_INST_V1, QP.ANS_INST_V1, QP.QV_OX_STEM_V1])
    )
    assert SR.prompt_rejection("가") == "가"
