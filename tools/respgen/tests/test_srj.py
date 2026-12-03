# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, S101, PLR2004 — 모듈 한 글자 별칭, assert, 시험 수치
"""selfrw 모드 rejection(판 4 보강 R-srj — docs/tools/respgen.md §26) 최소 자기 시험 + 모드 없는 selfrw 골든(§26.6 ⓐⓑ).

가짜 엔진은 정답을 모른다(프롬프트 = 사용자 턴 그대로) — 시험이 손잡이 `answer=<답 글>` 로 풀이의 답을 정한다.
계약 시험·넓은 골든·mix sft-overlay 받기·생성 머리 대조는 test-engineer 몫. 여기는 「도는지」와 「잡히는지」만.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import compat_golden as G
import self_fx as S
from pmodel_respgen import _frame as F
from pmodel_respgen import consts as K
from pmodel_respgen import selfchecks as SC
from pmodel_respgen import selfrun as RUN
from pmodel_respgen._vendor import manifest as M
from pmodel_respgen.params import SelfrwParams

SRC = Path(__file__).resolve().parents[1] / "src"
#: R-srj 직전 HEAD(5513432 — 판 4)의 모드 없는 selfrw 값 — 재현: python tools/respgen/tests/compat_golden.py <archive>/tools/respgen/src <작업 폴더> <결과 json> --selfrw
#: (2026-12-03 두 번 재어 같음)
SRW_GOLDEN = {
    "faults": {
        "selfrw": "merkle:sha256:185924fa832ecc18611b9c3d22bb2152253f2b635f24579bd085bf0fb80c9b17",
        "srw_report": "merkle:sha256:157fc1bd53b063b8264bc00c66e0d12e515ff9caa8b0c796ac3dc7dfedaa0a24",
    },
    "sample": {
        "selfrw": "merkle:sha256:3fe705a5a02e753a81ad83e5a1d85d810d3778b43403d51210840c4cb891e457",
        "srw_report": "merkle:sha256:bea1e5ff9d44c075e63fe271cda3942644620f4d2c5c1398a0492d3e20363f4b",
    },
}

ART = "article_number:law:FX1:제2조"  # 답 줄 「답: B」 · form mcq
BOOL = "mrc_boolean:qa:fx:1"  # 답 줄 「답: 예」 · form polarity
EX1 = "exam_fx:qa:1"  # 답 줄 「답: (3)」(대상 표 밖 — 정규화 대조)
EX2 = "exam_fx:qa:2"  # 답 줄 「답: 2」 — 손잡이 없음(가짜 엔진은 답 줄 없이 한 문장)
FREE = "open_qa:qa:1"
DIALOG = "dialog:qa:1"
#: 손잡이 — 맞는 답(ART·EX1) · 틀린 답(BOOL) · 숨은 근거 인용(fault-new_article 기록 — 답은 맞음)
KNOBS = {
    ART: "answer=B",
    BOOL: "answer=아니오",
    EX1: "answer=3",
    "mrc_boolean:fault-new_article": "answer=예|hidden_cite",
    "mrc_boolean:fault-trailing": "answer=예|trailing",
    "mrc_boolean:fault-think": "answer=예|think",
    "mrc_boolean:fault-english": "answer=예|english",
}
WANT = {  # 기대 처분(None = 적용)
    ART: None,
    BOOL: "answer_mismatch",
    EX1: None,
    EX2: "no_answer_line",
    FREE: "not_answer_record",
    DIALOG: "multi_turn",
    "mrc_boolean:fault-new_article": "cites_hidden_context",
    "mrc_boolean:fault-trailing": "no_answer_line",
    "mrc_boolean:fault-think": "think_leak",
    "mrc_boolean:fault-english": "lang",
}


def _env(extra: dict | None = None) -> dict[str, str]:
    return {S.FAULT_ENV: json.dumps({**KNOBS, **(extra or {})}, ensure_ascii=False)}


def _params(out: Path, **over) -> dict:
    p = S.srw_world(out)
    p.pop("facts_keep_min")
    p.pop("evidence")
    p["mode"] = "rejection"
    p.update(over)
    return p


def _go(tmp: Path, name: str = "a", **over) -> tuple[Path, Path, Path]:
    out = tmp / name / "out"
    code, st, log = S.run("selfrw", _params(out, **over), out, tmp / name / "run", env=_env())
    assert code == 0, log
    return out, out / st["selfrw"], out / st["srw_report"]


def _rows(d: Path) -> dict[str, dict]:
    return {r["id"]: r for r in F.iter_shards(d / "records")}


# ───────────────────────────── 모드 없는 selfrw — 바이트 불변(§26.6 ⓐⓑ) ─────────────────────────────


def test_selfrw_no_mode_bytes_same_as_head(tmp_path: Path) -> None:
    assert G.golden_selfrw(SRC, tmp_path / "g") == SRW_GOLDEN


def test_selfrw_explicit_rewrite_same_as_no_mode(tmp_path: Path) -> None:
    """mode = rewrite(기본값)는 본문에서 빠짐 — 모드 없는 run 과 같은 content_id(표본 꼴)."""
    out = tmp_path / "out"
    p = S.srw_world(out)
    p.update(limit=6, mode="rewrite")
    code, st, log = S.run("selfrw", p, out, tmp_path / "run")
    assert code == 0, log
    got = {r: M.read_manifest(out / st[r])["content_id"] for r in ("selfrw", "srw_report")}
    assert got == SRW_GOLDEN["sample"]


def test_golden_catches_reason_cell_in_rewrite_report(tmp_path: Path) -> None:
    """음성 대조(§26.6 ⓑ) — 사본에서 rewrite 모드 보고에 not_answer_record: 0 칸을 넣으면 보고 content_id 가 갈림."""
    src = tmp_path / "src"
    shutil.copytree(SRC, src, ignore=shutil.ignore_patterns("__pycache__"))
    cp = src / "pmodel_respgen" / "consts.py"
    text = cp.read_text(encoding="utf-8")
    old = 'return SRJ_DROP_REASONS if mode == "rejection" else SRW_DROP_REASONS\n'
    assert old in text
    cp.write_text(
        text.replace(
            old,
            'return SRJ_DROP_REASONS if mode == "rejection" else tuple(r for r in SRW_DROP_REASONS_ALL)\n',
        ),
        encoding="utf-8",
    )
    got = G.golden_selfrw(src, tmp_path / "g", cases=("sample",))
    assert got["sample"]["srw_report"] != SRW_GOLDEN["sample"]["srw_report"]


# ───────────────────────────── rejection ─────────────────────────────


def test_rejection_prompt_is_user_turn_bytes() -> None:
    """srj-prompt-1 — 답 줄 기록의 프롬프트 = 사용자 턴 바이트 그대로(머리·정답·참고·근거 없음) · 자유 글·다턴은 생성하지 않음."""
    out = Path("/nonexistent")
    raw = _params(out)
    for k in ("mixed", "model", "verifier"):
        raw[k] = {"ref": "x", "content_id": "merkle:sha256:" + "0" * 64, "path": "<output>/x"}
    loaded = SimpleNamespace(p=SelfrwParams.model_validate(raw))
    recs = S.mixed_records()
    items = {it["id"]: it for it in RUN.srw_items(loaded, recs)}  # type: ignore[arg-type]
    for r in recs:
        it = items[r["id"]]
        if it["kind"] == "answer_line":
            assert it["prompt"] == r["messages"][0]["content"], r["id"]
            assert it["prompt"].encode("utf-8") == r["messages"][0]["content"].encode("utf-8")
            for mark in ("[정답]", "[참고 풀이]", "[근거]", K.SRW_PROMPT_ANSWER_HEAD[:20]):
                assert mark not in it["prompt"], (r["id"], mark)
        else:
            assert it["prompt"] is None, r["id"]


def test_rejection_end_to_end_keep_original(tmp_path: Path) -> None:
    out, rec, rep = _go(tmp_path)
    src = {r["id"]: r for r in S.mixed_records()}
    rows = _rows(rec)
    assert set(rows) == set(src)
    for rid, want in WANT.items():
        sr = rows[rid]["meta"]["selfrw"]
        if want is None:
            assert sr["applied"] is True, (rid, sr)
            assert (sr["rule_ref"], sr["prompt_ref"], sr["facts_ref"], sr["kind"]) == (
                K.SRJ_RULE_ID,
                K.SRJ_PROMPT_ID,
                None,
                "answer_line",
            )
            new = rows[rid]["messages"][1]["content"]
            line0 = src[rid]["messages"][1]["content"].split("\n")[-1]
            assert new.split("\n")[-1] == line0, "마지막 줄 = 원 답 줄 바이트"
            assert "1단계" in new
        else:
            assert sr == {"applied": False, "reason": want}, (rid, sr)
            assert rows[rid]["messages"] == src[rid]["messages"], "원 응답 그대로"
    # 정답과 같은 글이지만 꼴이 다른 답(「3」 대 「(3)」)도 정규화 대조로 채택 → 마지막 줄은 원 꼴 「답: (3)」
    assert rows[EX1]["messages"][1]["content"].endswith("\n답: (3)")
    meas = json.loads((rec / M.MEASURES_NAME).read_text(encoding="utf-8"))
    n_targets = sum(1 for r in src.values() if RUN.SR.split_kind(r) == "answer_line")
    rj = meas["respgen.selfrw.rejection"]
    assert rj["targets"] == n_targets and rj["accepted"] == 2
    assert rj["accept_share"] == round(2 / n_targets, 6)
    assert sorted(rj["kept_original"]) == sorted(K.SRJ_TARGET_REASONS)
    assert (
        rj["kept_original"]["answer_mismatch"] == 1 and rj["kept_original"]["no_answer_line"] >= 2
    )
    assert sum(rj["kept_original"].values()) == n_targets - 2
    assert rj["by_form"]["mcq"]["accepted"] == 2 and rj["by_form"]["polarity"]["accepted"] == 0
    assert rj["by_source"] == {"fx_src": {"targets": n_targets, "accepted": 2}}
    assert meas["respgen.selfrw.facts"] == {"checked": 0, "kept_share": None, "no_keys": 0}
    c = meas["respgen.selfrw.counts"]
    assert sorted(c["kept_original"]) == sorted(K.SRJ_DROP_REASONS)
    n_free = sum(1 for r in src.values() if RUN.SR.split_kind(r) == "free")
    assert (
        "facts_lost" not in c["kept_original"] and c["kept_original"]["not_answer_record"] == n_free
    )
    doc = json.loads((rep / "report.json").read_text(encoding="utf-8"))
    assert doc["mode"] == "rejection" and doc["rejection"] == rj
    assert SC.srw_records_postcheck(rec, out) == []
    assert SC.srw_report_postcheck(rep, out) == []


def test_rejection_drop_keeps_free_text(tmp_path: Path) -> None:
    """on_fail = drop — 답 줄 실패·다턴은 빠지고 자유 글(not_answer_record)은 언제나 남음(§26.3 ②)."""
    out, rec, rep = _go(tmp_path, on_fail="drop")
    rows = _rows(rec)
    free = [r["id"] for r in S.mixed_records() if RUN.SR.split_kind(r) == "free"]
    for rid in free:
        assert rows[rid]["meta"]["selfrw"] == {"applied": False, "reason": "not_answer_record"}
    assert BOOL not in rows and DIALOG not in rows and ART in rows
    c = json.loads((rec / M.MEASURES_NAME).read_text(encoding="utf-8"))["respgen.selfrw.counts"]
    assert c["kept_original"]["not_answer_record"] == len(free)
    assert c["dropped"]["answer_mismatch"] == 1 and c["dropped"]["not_answer_record"] == 0
    assert SC.srw_records_postcheck(rec, out) == []
    assert SC.srw_report_postcheck(rep, out) == []


def test_rejection_postcheck_negative(tmp_path: Path) -> None:
    """음성 대조 — 보고 사본에 facts_lost 칸을 넣으면 report.shape, 적용 기록 rule_ref 를 srw-3 으로 바꾸면 record.required_fields."""
    out, rec, rep = _go(tmp_path)
    bad = tmp_path / "bad" / "_tmp-rep"
    shutil.copytree(rep, bad)
    (bad / M.MANIFEST_NAME).unlink()
    doc = json.loads((bad / "report.json").read_text(encoding="utf-8"))
    doc["counts"]["kept_original"]["facts_lost"] = 0
    (bad / "report.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    assert any(f.item == "report.shape" for f in SC.srw_report_postcheck(bad, out))
    bad2 = tmp_path / "bad" / "_tmp-rec"
    shutil.copytree(rec, bad2)
    (bad2 / M.MANIFEST_NAME).unlink()
    rows = list(F.iter_shards(bad2 / "records"))
    for r in rows:
        if r["meta"]["selfrw"].get("applied"):
            r["meta"]["selfrw"]["rule_ref"] = K.SRW_RULE_ID
    shard = F.shard_paths(bad2 / "records")[0]
    F.write_jsonl_zst(shard, rows)
    assert any(f.item == "record.required_fields" for f in SC.srw_records_postcheck(bad2, out))


def test_rejection_precheck_rejects_facts_and_evidence(tmp_path: Path) -> None:
    out = tmp_path / "out"
    p = _params(out)
    world = S.srw_world(out)
    code, _st, log = S.run(
        "selfrw", {**p, "facts_keep_min": 1.0}, out, tmp_path / "r1", extra=("--precheck-only",)
    )
    assert code == 2 and "params.schema" in log and "facts_keep_min 을 받지 않습니다" in log, log
    code, _st, log = S.run("selfrw", {**p, "evidence": world["evidence"]}, out, tmp_path / "r2", extra=("--precheck-only",))  # fmt: skip
    assert code == 2 and "inputs.types" in log and "evidence 를 빼세요" in log, log
    # facts_keep_min 없음은 rejection 에서 param_value_missing 이 아님 · 다른 명령은 mode 를 받지 않음
    code, _st, log = S.run("selfrw", p, out, tmp_path / "r3", extra=("--precheck-only",))
    assert code == 0, log
    code, _st, log = S.run("selfrw", {**p, "mode": "sample"}, out, tmp_path / "r4", extra=("--precheck-only",))  # fmt: skip
    assert code == 2 and "params.schema" in log, log


def test_rejection_twice_same_bytes(tmp_path: Path) -> None:
    """결정적 가짜 엔진 — 두 번 돌린 산출 content_id 같음 · 모드 없는 run 과 다름(본문에 mode)."""
    _o1, r1, p1 = _go(tmp_path, "a", limit=6)
    _o2, r2, p2 = _go(tmp_path, "b", limit=6)
    ids = [M.read_manifest(d)["content_id"] for d in (r1, p1)]
    assert ids == [M.read_manifest(d)["content_id"] for d in (r2, p2)]
    assert ids[0] != SRW_GOLDEN["sample"]["selfrw"]
