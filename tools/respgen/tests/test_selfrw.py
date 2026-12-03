# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, S101, PLR2004 — 모듈 한 글자 별칭, assert, 시험 수치
"""selfrw 최소 자기 시험(판 3 — docs/tools/respgen.md §22). 가짜 엔진 종단·음성 대조·엔진 수 무관·덩이 재개.

계약 시험·넓은 골든은 test-engineer 몫. 여기는 「도는지」와 「잡히는지」만.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import self_fx as S
from pmodel_respgen import _frame as F
from pmodel_respgen import selfchecks as SC
from pmodel_respgen import selfrules as SR
from pmodel_respgen._vendor import manifest as M

ENV = S.faults_env(S.SRW_FAULTS_ANSWER, S.SRW_FAULTS_FREE)


def _rows(d: Path) -> dict[str, dict]:
    return {r["id"]: r for r in F.iter_shards(d / "records")}


def _go(
    tmp: Path, name: str = "a", *, env: dict | None = None, records: list | None = None, **over
) -> tuple[Path, dict, Path, Path]:
    out = tmp / name / "out"
    p = S.srw_world(out, records=records)
    p.update(over)
    code, st, log = S.run("selfrw", p, out, tmp / name / "run", env=ENV if env is None else env)
    assert code == 0, log
    return out, st, out / st["selfrw"], out / st["srw_report"]


def test_end_to_end_keep_original(tmp_path: Path) -> None:
    out, _st, rec, rep = _go(tmp_path)
    src = {r["id"]: r for r in S.mixed_records()}
    rows = _rows(rec)
    assert set(rows) == set(src), "keep_original 이면 입력 id 전부"
    # 사용자 턴은 모든 기록에서 바이트 그대로
    for rid, r in rows.items():
        assert r["messages"][0] == src[rid]["messages"][0], rid
    # 고장 꼴마다 정해진 처분(None = 적용)
    for rid, (_mode, want) in {**S.SRW_FAULTS_ANSWER, **S.SRW_FAULTS_FREE}.items():
        sr = rows[rid]["meta"]["selfrw"]
        if want is None:
            assert sr["applied"] is True, (rid, sr)
        else:
            assert sr == {"applied": False, "reason": want}, (rid, sr)
            assert rows[rid]["messages"] == src[rid]["messages"], "실패 기록은 원 응답 유지"
    assert rows["dialog:qa:1"]["meta"]["selfrw"] == {"applied": False, "reason": "multi_turn"}
    # 답 줄 기록: 마지막 줄 = 입력 답 줄 바이트 · 풀이가 앞에 붙음
    a = rows["article_number:law:FX1:제2조"]
    assert a["meta"]["selfrw"]["applied"] and a["meta"]["selfrw"]["kind"] == "answer_line"
    assert (
        a["messages"][1]["content"].split("\n")[-1] == "답: B"
        and "1단계" in a["messages"][1]["content"]
    )
    assert rows["exam_fx:qa:1"]["messages"][1]["content"].endswith(
        "\n답: (3)"
    )  # 대상 표 밖 — 정규화 대조(보기 괄호)
    # 자유 글: 수치·조문 보존, evidence_span 은 null
    o = rows["open_qa:qa:1"]
    assert o["meta"]["selfrw"]["kind"] == "free" and "1,000원" in o["messages"][1]["content"]
    assert rows["open_qa:qa:2"]["meta"]["task"]["evidence_span"] is None
    assert src["open_qa:qa:2"]["meta"]["task"]["evidence_span"] == [0, 10]
    # 모델 기록(D2-0068 ①) · meta.mix 그대로
    assert a["meta"]["selfrw"]["model"]["name"] == "fx-it"
    assert a["meta"]["mix"] == src[a["id"]]["meta"]["mix"]
    doc = json.loads((rep / "report.json").read_text())
    c = doc["counts"]
    assert (
        c["in"]
        == len(src)
        == c["applied"] + sum(c["kept_original"].values()) + sum(c["dropped"].values())
    )
    assert sum(c["dropped"].values()) == 0
    assert (
        doc["citation_new_rate"] is not None and doc["citation_new_rate"] > 0
    )  # new_article — 보고만
    assert SC.srw_records_postcheck(rec, out) == [] and SC.srw_report_postcheck(rep, out) == []
    assert not list((out / "_partial").glob("*")), "commit 뒤 부분 산출이 남음"


def test_on_fail_drop(tmp_path: Path) -> None:
    out, _st, rec, rep = _go(tmp_path, on_fail="drop")
    rows = _rows(rec)
    assert "mrc_boolean:fault-wrong" not in rows and "dialog:qa:1" not in rows
    assert all(r["meta"]["selfrw"]["applied"] for r in rows.values())
    c = json.loads((rep / "report.json").read_text())["counts"]
    assert c["dropped"]["answer_mismatch"] == 1 and sum(c["kept_original"].values()) == 0
    assert SC.srw_records_postcheck(rec, out) == []


def test_facts_negative_control(tmp_path: Path) -> None:
    """수치를 지운 자유 글 — 문턱 1.0 이면 facts_lost, 문턱 0 이면 적용(빠짐의 원인이 보존 규칙임을 보임)."""
    _o, _s, rec, _r = _go(tmp_path, "hi")
    assert _rows(rec)["open_qa:fault-drop_number"]["meta"]["selfrw"] == {
        "applied": False,
        "reason": "facts_lost",
    }
    _o, _s, rec0, _r = _go(tmp_path, "lo", facts_keep_min=0.0)
    assert _rows(rec0)["open_qa:fault-drop_number"]["meta"]["selfrw"]["applied"] is True


def test_max_new_and_seq_len(tmp_path: Path) -> None:
    """출력 상한(글자 = 가짜 토큰)을 줄이면 too_long · 학습 렌더 상한을 줄이면 seq_over."""
    _o, _s, _rec, rep = _go(tmp_path, "mn", env={}, max_new=20)
    doc = json.loads((rep / "report.json").read_text())
    assert doc["counts"]["kept_original"]["too_long"] > 0 and doc["hit_max_share"] > 0
    _o, _s, _rec, rep = _go(tmp_path, "sl", env={}, seq_len=50)
    assert json.loads((rep / "report.json").read_text())["counts"]["kept_original"]["seq_over"] > 0


def test_engine_count_does_not_change_output(tmp_path: Path) -> None:
    """엔진 수 1 대 3(덩이 셋) — 산출 content_id 같음(num_engines 는 실행 열쇠 밖)."""
    recs = S.many_mixed(600)
    _o1, _s1, r1, p1 = _go(tmp_path, "e1", env={}, records=recs, num_engines=1)
    _o3, _s3, r3, p3 = _go(tmp_path, "e3", env={}, records=recs, num_engines=3)
    assert M.read_manifest(r1)["content_id"] == M.read_manifest(r3)["content_id"]
    assert M.read_manifest(p1)["content_id"] == M.read_manifest(p3)["content_id"]
    assert json.loads((r3 / "measures.json").read_text())["respgen.engine"]["num_engines"] == 3
    assert json.loads((r1 / "measures.json").read_text())["respgen.engine"]["num_engines"] == 1


def test_kill_and_resume(tmp_path: Path) -> None:
    """덩이 둘째 생성 뒤 SIGKILL → 다시 돌리면 다 쓴 덩이를 이어 받고 한 번에 돈 것과 같은 산출."""
    recs = S.many_mixed(600)
    out = tmp_path / "k" / "out"
    p = {
        **S.srw_world(out, records=recs),
        "batch": 256,
    }  # 덩이당 생성 호출 하나 — 셋째 호출(덩이 셋째) 뒤 죽음
    code, _st, _log = S.run(
        "selfrw", p, out, tmp_path / "k" / "run", env={S.FAULT_ENV: json.dumps({"*kill_after": 3})}
    )
    assert code != 0
    parts = list((out / "_partial").glob("*/selfrw/chunk_*.jsonl.zst"))
    assert len(parts) == 2, parts
    code, st, log = S.run("selfrw", p, out, tmp_path / "k" / "run2")
    assert code == 0, log
    m = M.read_manifest(out / st["selfrw"])
    assert m["resumed_from"] is not None
    _o, _s, ref, _r = _go(tmp_path, "ref", env={}, records=recs, batch=256)
    assert m["content_id"] == M.read_manifest(ref)["content_id"]


def test_precheck_negative(tmp_path: Path) -> None:
    out = tmp_path / "out"
    p = S.srw_world(out)
    # 다른 명령 전용 파라미터 → params.command_fit
    code, _st, log = S.run(
        "selfrw",
        {**p, "form": "rationale_then_answer_line"},
        out,
        tmp_path / "r1",
        extra=("--precheck-only",),
    )
    assert code == 2 and "params.command_fit" in log, log
    # 사람 값 비어 있음 → param_value_missing
    code, _st, log = S.run(
        "selfrw", {**p, "max_new": None}, out, tmp_path / "r2", extra=("--precheck-only",)
    )
    assert code == 2 and "param_value_missing" in log and "sft.selfrw.max_new" in log, log
    # 짝 아닌 모델 → rewriter_not_pair
    code, _st, log = S.run(
        "selfrw",
        {**p, "rewriter_entry": {**p["rewriter_entry"], "revision": "b" * 40}},
        out,
        tmp_path / "r3",
        extra=("--precheck-only",),
    )
    assert code == 2 and "rewriter_not_pair" in log, log


def test_precheck_rejects_selfrw_input(tmp_path: Path) -> None:
    """이미 자기 재작성된 혼합을 다시 넣음 → input_invalid(inputs.mixed_not_selfrw)."""
    recs = S.mixed_records()
    for r in recs:
        r["meta"]["selfrw"] = {"applied": False, "reason": "multi_turn"}
    out = tmp_path / "out"
    p = S.srw_world(out, records=recs)
    code, _st, log = S.run("selfrw", p, out, tmp_path / "r", extra=("--precheck-only",))
    assert code == 2 and "inputs.mixed_not_selfrw" in log, log


def test_postcheck_catches_user_turn_change(tmp_path: Path) -> None:
    """음성 대조: 산출 사본의 사용자 턴 한 글자를 바꾸면 selfrw.user_turn_unchanged 가 잡음."""
    out, _st, rec, _rep = _go(tmp_path)
    bad = tmp_path / "bad" / "_tmp-x"
    shutil.copytree(rec, bad)
    (bad / M.MANIFEST_NAME).unlink()
    rows = list(F.iter_shards(bad / "records"))
    rows[0]["messages"][0]["content"] += " "
    F.write_jsonl_zst(bad / "records" / "shard_000000.jsonl.zst", rows)
    items = {x.item for x in SC.srw_records_postcheck(bad, out)}
    assert "selfrw.user_turn_unchanged" in items, items


def test_rules_units() -> None:
    assert (
        SR.split_kind(
            {
                "messages": [
                    {"role": "user", "content": "q"},
                    {"role": "assistant", "content": "풀이\n답: B\n"},
                ]
            }
        )
        == "answer_line"
    )
    assert (
        SR.split_kind(
            {
                "messages": [
                    {"role": "user", "content": "q"},
                    {"role": "assistant", "content": "답: B 이다\n설명"},
                ]
            }
        )
        == "free"
    )
    assert (
        SR.split_kind(
            {
                "messages": [
                    {"role": "system", "content": "s"},
                    {"role": "user", "content": "q"},
                    {"role": "assistant", "content": "a"},
                ]
            }
        )
        is None
    )
    assert SR.facts("제 2 조에 따라 1,000원 · 2021. 7. 12.") == {
        "a:제2조",
        "n:2",
        "n:1000",
        "n:2021",
        "n:7",
        "n:12",
    }
    assert SR.facts_share("30일 이내 제3조의2", "제3조의 2 에 따라 30 일") == (
        4,
        1.0,
    )  # n:30·n:3·n:2·a:제3조의2
    assert SR.facts_share("30일", "삼십 일")[1] == 0.0
    assert SR.facts_share("숫자 없음", "아무 글") == (0, None)
    t = SR.strip_thought("본문", ["thought\n"])
    assert t.marker and not t.leak and t.text == "본문"
    assert SR.strip_thought("본문", ["thought\n생각"]).leak
    assert SR.strip_thought("<think></think>본문", None).leak is False
    assert SR.strip_thought("<think>생각</think>본문", None).leak is True
    assert SR.norm_answer(" (B) ") == "B" and SR.norm_answer("③") == "③"
