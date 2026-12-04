# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, S101, PLR2004, E501 — 모듈 한 글자 별칭, assert, 시험 수치, 긴 줄
"""selfrw 모드 rejection_rewrite(판 4 보강 3 R-srjr — docs/tools/respgen.md §32) 최소 자기 시험 + 지역 교사 rejection 골든(§32.6 ⓐⓑ).

가짜 엔진: 1차 프롬프트(사용자 턴 그대로)에는 정답이 없어 손잡이 `answer=<답>` 이 답을 정하고, 2차(srw-prompt-2)는 [정답] 칸을 읽는다.
손잡이 앞 `first:` = 1차에만 걸림(engines/fake.py 머리말). 계약 시험·mix sft-overlay 받기·생성 머리 대조는 test-engineer 몫 — 여기는 「도는지」와 「잡히는지」만.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import compat_golden as G
import self_fx as S
import test_tch as TT
from pmodel_respgen import _frame as F
from pmodel_respgen import consts as K
from pmodel_respgen import selfchecks as SC
from pmodel_respgen import selfrules as SR
from pmodel_respgen._vendor import manifest as M

SRC = Path(__file__).resolve().parents[1] / "src"
#: R-srjr 직전 HEAD(939192a)의 지역 교사 rejection 값(pick5_rej31b 꼴 — 가짜 교사 ≠ 가짜 학생) — 재현:
#: python tools/respgen/tests/compat_golden.py <archive>/tools/respgen/src <작업 폴더> <결과 json> --selftch (2026-12-04 두 번 재어 같음)
TCH_GOLDEN = {
    "full": {
        "selfrw": "merkle:sha256:caf5ce929e30a9763be33a98bc5328a0bd339669c2aaa10110c9934984f7b43e",
        "srw_report": "merkle:sha256:5a2c4245b0050bd267c73e595aebc305a59e6a549b58690bf43f6f26e8e7556b",
    },
    "sample": {
        "selfrw": "merkle:sha256:2c02ca41a85b9ceef81a4a909e4f3c0d9ad17035cfbdaadd38ba4183d3f2900c",
        "srw_report": "merkle:sha256:b0d4ac9378ceb858308d09dcb5a45c2c5eee8531ee67240958ecc577c93af3c3",
    },
}
ART = "article_number:law:FX1:제2조"  # 「답: B」 — 1차 정답 → teacher_correct
BOOL = "mrc_boolean:qa:fx:1"  # 「답: 예」 — 두 차 모두 「아니오」 → answer_mismatch · first answer_mismatch
EX1 = "exam_fx:qa:1"  # 「답: (3)」 — 1차만 오답(first:) → 2차 정답 → rewritten_with_answer
EX2 = "exam_fx:qa:2"  # 「답: 2」 — 1차 답 줄 없음 → 2차 정답 → rewritten_with_answer
WRONG = (
    "mrc_boolean:fault-wrong"  # 1차 답 줄 없음 · 2차 오답 → answer_mismatch · first no_answer_line
)
FREE = "open_qa:qa:1"  # 자유 글 → facts_rewrite
LOST = "open_qa:fault-drop_number"  # 자유 글 수치 빠짐 → facts_lost(원 응답)
DIALOG = "dialog:qa:1"  # 다턴 → multi_turn
KNOBS = {
    ART: "answer=B",
    BOOL: "answer=아니오",
    EX1: "first:answer=1",
    WRONG: "wrong",
    LOST: "drop_number",
}


def fill_params(
    out: Path, records: list[dict[str, Any]] | None = None, **over: Any
) -> dict[str, Any]:
    p = S.srw_world(out, records=records)
    p["mode"] = "rejection_rewrite"
    p.update(over)
    return p


def env(extra: dict[str, Any] | None = None) -> dict[str, str]:
    return {S.FAULT_ENV: json.dumps({**KNOBS, **(extra or {})}, ensure_ascii=False)}


def go(
    tmp: Path,
    name: str = "a",
    *,
    params: dict[str, Any] | None = None,
    e: dict[str, str] | None = None,
    **over: Any,
) -> tuple[Path, Path, Path]:
    out = tmp / name / "out"
    p = params if params is not None else fill_params(out, **over)
    code, st, log = S.run("selfrw", p, out, tmp / name / "run", env=e if e is not None else env())
    assert code == 0, log[-3000:]
    return out, out / st["selfrw"], out / st["srw_report"]


def rows_of(d: Path) -> dict[str, dict]:
    return {r["id"]: r for r in F.iter_shards(d / "records")}


def meas_of(d: Path) -> dict[str, Any]:
    return json.loads((d / M.MEASURES_NAME).read_text(encoding="utf-8"))


def outcomes_of(rep: Path) -> dict[str, dict]:
    return {
        json.loads(x)["id"]: json.loads(x) for _n, x in F.read_lines(rep / "outcomes.jsonl.zst")
    }


# ───────────────────────────── 다른 모드 바이트 불변(§32.6 ⓐⓑ) ─────────────────────────────


def test_local_teacher_rejection_bytes_same_as_head(tmp_path: Path) -> None:
    assert G.golden_selftch(SRC, tmp_path / "g") == TCH_GOLDEN


def test_golden_catches_fill_cell_in_rejection_report(tmp_path: Path) -> None:
    """음성 대조 — 사본에서 rejection 보고에 fill 칸을 넣으면 ① 종료 검사 report.shape 가 멈추고 ② 그 검사의 칸 목록도 같이 넓히면
    보고 content_id 가 갈림(골든이 잡음 — 기록 content_id 는 같음)."""
    src = tmp_path / "src"
    shutil.copytree(SRC, src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_respgen" / "selfrun.py"
    text = f.read_text(encoding="utf-8")
    old = 'report["mode"] = "rejection"\n'
    assert text.count(old) == 1
    f.write_text(text.replace(old, old + '        report["fill"] = None\n'), encoding="utf-8")
    try:
        G.golden_selftch(src, tmp_path / "g1", cases=("sample",))
        raise AssertionError("종료 검사가 잡지 못함")
    except SystemExit as e:
        assert "report.shape" in str(e)
    g = src / "pmodel_respgen" / "selfchecks.py"
    text = g.read_text(encoding="utf-8")
    old = 'SRJ_REPORT_KEYS = (*SRW_REPORT_KEYS, "mode", "rejection")'
    assert text.count(old) == 1
    g.write_text(
        text.replace(old, 'SRJ_REPORT_KEYS = (*SRW_REPORT_KEYS, "mode", "rejection", "fill")'),
        encoding="utf-8",
    )
    got = G.golden_selftch(src, tmp_path / "g2", cases=("sample",))
    assert got["sample"]["selfrw"] == TCH_GOLDEN["sample"]["selfrw"]
    assert got["sample"]["srw_report"] != TCH_GOLDEN["sample"]["srw_report"]


# ───────────────────────────── 세 경로 · 처분 · 셈 ─────────────────────────────


def test_three_routes_and_first_reason(tmp_path: Path) -> None:
    out, rec, rep = go(tmp_path)
    src = {r["id"]: r for r in S.mixed_records()}
    rows = rows_of(rec)
    assert set(rows) == set(src)
    want = {
        ART: ("teacher_correct", K.SRJ_PROMPT_ID, None, "answer_line"),
        EX1: ("rewritten_with_answer", K.SRW_PROMPT_ID, None, "answer_line"),
        EX2: ("rewritten_with_answer", K.SRW_PROMPT_ID, None, "answer_line"),
        FREE: ("facts_rewrite", K.SRW_PROMPT_ID, K.SRW_FACTS_ID, "free"),
    }
    for rid, (route, pref, fref, kind) in want.items():
        sr = rows[rid]["meta"]["selfrw"]
        assert sr["applied"] is True and sr["rule_ref"] == K.SRJR_RULE_ID, (rid, sr)
        assert (sr["route"], sr["prompt_ref"], sr["facts_ref"], sr["kind"]) == (
            route,
            pref,
            fref,
            kind,
        )
        if kind == "answer_line":  # 마지막 줄 = 원 답 줄 바이트
            assert (
                rows[rid]["messages"][1]["content"].split("\n")[-1]
                == src[rid]["messages"][1]["content"].split("\n")[-1]
            )
    assert rows[EX1]["messages"][1]["content"].endswith("\n답: (3)")
    kept = {
        BOOL: {"applied": False, "reason": "answer_mismatch", "first_reason": "answer_mismatch"},
        WRONG: {"applied": False, "reason": "answer_mismatch", "first_reason": "no_answer_line"},
        LOST: {"applied": False, "reason": "facts_lost"},
        DIALOG: {"applied": False, "reason": "multi_turn"},
    }
    for rid, sr in kept.items():
        assert rows[rid]["meta"]["selfrw"] == sr, rid
        assert rows[rid]["messages"] == src[rid]["messages"], "원 응답 그대로"
    oc = outcomes_of(rep)
    assert oc[ART] == {
        "id": ART,
        "kind": "answer_line",
        "applied": True,
        "route": "teacher_correct",
    }
    assert oc[WRONG] == {
        "id": WRONG,
        "kind": "answer_line",
        "applied": False,
        "reason": "answer_mismatch",
        "first_reason": "no_answer_line",
    }
    assert oc[LOST] == {"id": LOST, "kind": "free", "applied": False, "reason": "facts_lost"}
    m = meas_of(rec)
    fl = m["respgen.selfrw.fill"]
    n_in = len(src)
    assert sum(fl["routes"].values()) == n_in == m["respgen.selfrw.counts"]["in"]
    n_ans = sum(1 for r in src.values() if SR.split_kind(r) == "answer_line")
    n_free = sum(1 for r in src.values() if SR.split_kind(r) == "free")
    assert (
        fl["pass1"]["targets"] == n_ans
        and fl["pass1"]["accepted"] == fl["routes"]["teacher_correct"] == 1
    )
    assert sorted(fl["pass1"]["failed"]) == sorted(K.SRJ_TARGET_REASONS)
    assert (
        fl["pass2"]["answer_line"]["targets"] == n_ans - 1
        and fl["pass2"]["free"]["targets"] == n_free
    )
    assert (
        sorted(fl["pass2"]["free"]["failed"]) == sorted(K.SRJR_PASS2_FREE_REASONS)
        and fl["pass2"]["free"]["failed"]["facts_lost"] == 1
    )
    assert sorted(fl["len_tokens"]) == sorted(K.SRJR_ROUTES)
    # in = 세 경로 + kept(다턴 포함 — data-engineer 검토 2026-12-04)
    for c in fl["by_source"].values():
        assert c["in"] == sum(c[r] for r in K.SRJR_ROUTES) + c["kept"]
    assert m["respgen.selfrw.rejection"] is None  # 1차 셈은 fill.pass1(§32.5)
    assert sorted(m["respgen.selfrw.counts"]["kept_original"]) == sorted(
        K.SRW_DROP_REASONS
    )  # rewrite 열하나
    doc = json.loads((rep / "report.json").read_text(encoding="utf-8"))
    assert (
        doc["mode"] == "rejection_rewrite"
        and doc["fill"] == fl
        and doc["rationale"] == m["respgen.selfrw.rationale"]
    )
    assert json.loads(
        (rec / "logs" / "contract_constants.json").read_text(encoding="utf-8")
    ) == json.loads(json.dumps(K.SRJR_CONST_VERSIONS))
    assert SC.srw_records_postcheck(rec, out) == [] and SC.srw_report_postcheck(rep, out) == []


def test_rationale_counts_rsn1(tmp_path: Path) -> None:
    """rsn-1 — 가짜 토큰 = 글자. teacher_correct 의 풀이 글 = 가짜 두 줄(답 줄 뺌) · 원 응답 유지 답 줄 기록 = 원 응답에서 답 줄을 뺀 글."""
    _out, rec, _rep = go(tmp_path)
    r = meas_of(rec)["respgen.selfrw.rationale"]
    body = "1단계: 문제의 조건을 차례로 살핀다.\n2단계: 문제에 주어진 사실을 그대로 따른다."
    tc = r["answer_line"]["by_route"]["teacher_correct"]
    assert tc["n"] == 1 and tc["tokens"]["p50"] == len(body)
    assert tc["share_ge"] == {"1": 1.0, "32": 1.0, "64": 0.0, "128": 0.0}
    ko = r["answer_line"]["by_route"]["kept_original"]
    assert ko["n"] == 2 and ko["tokens"]["p50"] == len("글에 도서관을 열었다고 적혀 있다.")
    assert r["answer_line"]["n"] == sum(x["n"] for x in r["answer_line"]["by_route"].values())
    assert r["free"]["n"] == 4  # 자유 글 넷(다시 쓴 셋 + 원 응답 하나) — 다턴은 셈 밖


def test_first_pass_same_as_rejection(tmp_path: Path) -> None:
    """1차 같음(§32.6 ③) — teacher_correct 기록의 messages 바이트 = 같은 fixture 의 mode rejection 적용 기록, id 집합 같음."""
    _o1, rec1, _ = go(tmp_path, "fill")
    out2 = tmp_path / "rej" / "out"
    p2 = fill_params(out2, mode="rejection")
    p2.pop("facts_keep_min")
    p2.pop("evidence")
    _o2, rec2, _ = go(tmp_path, "rej", params=p2)
    a = {
        k: v
        for k, v in rows_of(rec1).items()
        if v["meta"]["selfrw"].get("route") == "teacher_correct"
    }
    b = {k: v for k, v in rows_of(rec2).items() if v["meta"]["selfrw"]["applied"]}
    assert set(a) == set(b) == {ART}
    for k in a:
        assert a[k]["messages"] == b[k]["messages"]
        sa, sb = a[k]["meta"]["selfrw"], b[k]["meta"]["selfrw"]
        assert {x: y for x, y in sa.items() if x not in ("rule_ref", "route")} == {
            x: y for x, y in sb.items() if x != "rule_ref"
        }


def test_local_teacher_and_drop(tmp_path: Path) -> None:
    """지역 교사(가짜 교사 ≠ 가짜 학생) — 두 차 모두 같은 생성 모델 · 길이는 학생 셈. on_fail = drop — 실패는 빠지고 first_reason 없음."""
    out = tmp_path / "t" / "out"
    p = fill_params(out)
    p.update(model=TT.ckpt_art(out, "fx-teacher", "fx/teacher"), student=TT.ckpt_art(out, "fx-student", "fx/it"),
             rewriter="fx-teacher", rewriter_entry=dict(TT.TEACHER_ENTRY), on_fail="drop")  # fmt: skip
    out, rec, rep = go(tmp_path, "t", params=p)
    rows = rows_of(rec)
    models = {
        json.dumps(r["meta"]["selfrw"]["model"], sort_keys=True)
        for r in rows.values()
        if r["meta"]["selfrw"]["applied"]
    }
    assert len(models) == 1 and json.loads(models.pop())["name"] == "fx-teacher"
    assert BOOL not in rows and WRONG not in rows and LOST not in rows and DIALOG not in rows
    m = meas_of(rec)
    assert (
        m["respgen.selfrw.teacher"]["mode"] == "local"
        and m["respgen.selfrw.fill"]["routes"]["dropped"] == 4
    )
    new = rows[ART]["messages"][1]["content"]
    assert m["respgen.selfrw.fill"]["len_tokens"]["teacher_correct"]["max"] == len(
        new.encode("utf-8")
    )  # 학생(바이트) 셈
    oc = outcomes_of(rep)
    assert "first_reason" not in oc[BOOL] and oc[BOOL]["reason"] == "answer_mismatch"
    assert SC.srw_records_postcheck(rec, out) == [] and SC.srw_report_postcheck(rep, out) == []


def test_served_teacher_two_passes(tmp_path: Path) -> None:
    """끝점 교사 — 2차 호출도 같은 끝점(요청 수 = 1차 답 줄 기록 + 2차 대상 + 429 다시 보냄 하나)."""
    out = tmp_path / "out"
    p = TT.served_params(out)
    p.update(
        mode="rejection_rewrite",
        facts_keep_min=1.0,
        evidence=S.srw_world(tmp_path / "x")["evidence"],
    )
    with TT.FakeServer() as srv:
        code, st, log = S.run("selfrw", p, out, tmp_path / "run", env=TT.served_env(srv.port))
        assert code == 0, log[-3000:]
    rec, rep = out / st["selfrw"], out / st["srw_report"]
    posts = [b for m, _p, _a, b in srv.requests if m == "POST"]
    fl = meas_of(rec)["respgen.selfrw.fill"]
    n2 = fl["pass2"]["answer_line"]["targets"] + fl["pass2"]["free"]["targets"]
    assert len(posts) == fl["pass1"]["targets"] + n2 + 1
    assert any("[정답]" in b["messages"][0]["content"] for b in posts)  # 2차 프롬프트(srw-prompt-2)
    t = meas_of(rec)["respgen.selfrw.teacher"]
    assert (
        t["mode"] == "served"
        and t["served"]["calls"] == len(posts) - 1
        and t["served"]["resent"] == 1
    )
    assert SC.srw_records_postcheck(rec, out) == [] and SC.srw_report_postcheck(rep, out) == []


# ───────────────────────────── 시작 전 검사 · 종료 검사 음성 대조 ─────────────────────────────


def test_precheck_samples_and_facts(tmp_path: Path) -> None:
    out = tmp_path / "out"
    p = fill_params(out)
    code, _st, log = S.run("selfrw", p, out, tmp_path / "ok", extra=("--precheck-only",))
    assert code == 0, log
    code, _st, log = S.run(
        "selfrw",
        {**p, "samples": 4, "sample_temperature": 0.7},
        out,
        tmp_path / "k4",
        extra=("--precheck-only",),
    )
    assert code == 2 and "params.schema" in log and "표집 1회만" in log, log
    code, _st, log = S.run(
        "selfrw", {**p, "samples": 1}, out, tmp_path / "k1", extra=("--precheck-only",)
    )
    assert code == 0, log
    q = dict(p)
    q.pop("facts_keep_min")
    code, _st, log = S.run("selfrw", q, out, tmp_path / "nf", extra=("--precheck-only",))
    assert code == 2 and "param_value_missing" in log and "facts_keep_min" in log, log
    q = dict(p)
    q.pop("evidence")
    code, _st, log = S.run("selfrw", q, out, tmp_path / "ne", extra=("--precheck-only",))
    assert code == 2 and "evidence.covers" in log, log


def test_postcheck_negative(tmp_path: Path) -> None:
    out, rec, rep = go(tmp_path)

    def copy(d: Path, name: str) -> Path:
        bad = tmp_path / "bad" / f"_tmp-{name}"
        shutil.copytree(d, bad)
        (bad / M.MANIFEST_NAME).unlink()
        return bad

    def rewrite_rows(d: Path, fn: Any) -> None:
        rows = list(F.iter_shards(d / "records"))
        for r in rows:
            fn(r)
        F.write_jsonl_zst(F.shard_paths(d / "records")[0], rows)

    b1 = copy(rec, "route")  # 경로 짝 어긋남(facts_rewrite 인데 prompt_ref srj-prompt-1)
    rewrite_rows(
        b1,
        lambda r: (
            r["meta"]["selfrw"].update(prompt_ref=K.SRJ_PROMPT_ID)
            if r["meta"]["selfrw"].get("route") == "facts_rewrite"
            else None
        ),
    )
    assert any(f.item == "selfrw.ledger_balanced" for f in SC.srw_records_postcheck(b1, out))
    b2 = copy(rec, "first")  # 답 줄 원 응답 유지 기록의 first_reason 빠짐
    rewrite_rows(b2, lambda r: r["meta"]["selfrw"].pop("first_reason", None))
    assert any(f.item == "record.required_fields" for f in SC.srw_records_postcheck(b2, out))
    b3 = copy(rep, "rep")  # 보고 경로 셈 어긋남
    doc = json.loads((b3 / "report.json").read_text(encoding="utf-8"))
    doc["fill"]["routes"]["teacher_correct"] += 1
    (b3 / "report.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    assert any(f.item == "report.ledger_matches_records" for f in SC.srw_report_postcheck(b3, out))
    b4 = copy(rep, "shape")  # rationale 눈금 칸 빠짐
    doc = json.loads((rep / "report.json").read_text(encoding="utf-8"))
    doc["rationale"]["answer_line"]["share_ge"].pop("128")
    (b4 / "report.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    assert any(f.item == "report.shape" for f in SC.srw_report_postcheck(b4, out))


# ───────────────────────────── 재현 · 재개 ─────────────────────────────


def test_twice_same_bytes(tmp_path: Path) -> None:
    _o1, r1, p1 = go(tmp_path, "a", limit=6)
    _o2, r2, p2 = go(tmp_path, "b", limit=6)
    ids = [M.read_manifest(d)["content_id"] for d in (r1, p1)]
    assert ids == [M.read_manifest(d)["content_id"] for d in (r2, p2)]


def test_kill_and_resume_same_bytes(tmp_path: Path) -> None:
    """덩이 셋(600 기록 · batch 256) — 1차·2차 사이에서 죽였다가 다시 돌리면 다 쓴 덩이를 이어 받고 끊김 없는 run 과 바이트 같음."""
    recs = S.many_mixed(600)
    clean_out = tmp_path / "clean" / "out"
    _o, rec0, rep0 = go(tmp_path, "clean", params=fill_params(clean_out, recs, batch=256), e={})
    out = tmp_path / "k" / "out"
    p = fill_params(out, recs, batch=256)
    code, _st, _log = S.run(
        "selfrw", p, out, tmp_path / "k" / "run1", env={S.FAULT_ENV: json.dumps({"*kill_after": 3})}
    )
    assert code != 0  # 둘째 덩이 1차 뒤에 죽음
    parts = list((out / "_partial").rglob("chunk_*.jsonl.zst"))
    assert len(parts) == 1, parts  # 첫 덩이만 다 씀(두 차 모두 끝난 뒤 씀)
    code, st, log = S.run("selfrw", p, out, tmp_path / "k" / "run2", env={})
    assert code == 0, log[-3000:]
    got = [M.read_manifest(out / st[r])["content_id"] for r in ("selfrw", "srw_report")]
    assert got == [M.read_manifest(d)["content_id"] for d in (rec0, rep0)]
    assert M.read_manifest(out / st["selfrw"])["resumed_from"] is not None
