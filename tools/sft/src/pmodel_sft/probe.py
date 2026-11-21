# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭
"""망각 문항(forgetting_probe) 읽기·대조 — 출발 전 점검 ⑨(docs/tools/sft.md §11 ⑨·§13 edges.probe_same — 구현 회차 S2).

이 도구는 렌더하지 않는다: eval 이 렌더한 `prompt_ids`·`option_ids` 의 보기 로그 확률만 엔진이 세고(공용 엔진 사본 probescore),
판정은 공용 엔진 사본 forget.check_5b(cpt §15.9 ⑤b 와 같은 조건 — 문항 판정 일치율 ≥ 0.99 · 경보 평균 차 ≤ 0.2%p · 개발 기출 차 ≤ 0.2%p)가 낸다.
torch 를 import 하지 않는다.
"""

from __future__ import annotations

import json
from array import array
from pathlib import Path
from typing import Any

from ._vendor import manifest as M
from ._vendor.pmodel_train import forget as FG
from .runtime import iter_jsonl_zst, shard_files, write_json

#: probe.json render — 출발 선언에 맞는 렌더(eval.md §30 ⑦: 선언 none → render-1 · from_tokenizer → render-3)
RENDER_BY_DECL = {True: "render-3", False: "render-1"}


def read_probe(d: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """probe.json 과 records/ 샤드 줄(id 순 그대로) — cpt forget.read_probe 와 같은 읽기(도구 runtime 의 샤드 읽기)."""
    doc = json.loads((d / "probe.json").read_text(encoding="utf-8"))
    files, probs = shard_files(d, "records")
    if probs:
        raise ValueError("; ".join(probs))
    lines: list[dict[str, Any]] = []
    for f in files:
        lines.extend(iter_jsonl_zst(f))
    return doc, lines


def probe_same_check(plan: Any, d: Path) -> None:
    """edges.probe_same(sft.md §13) — 꼴 · probe.json init = init content_id · tokenizer_line = 산출 줄(틀 출처의 줄) · render = init 선언에 맞는 렌더 ·
    토큰 id < 산출 토크나이저 어휘 · 배치 구성(이 도구가 따를 수 있는 꼴). 통과하면 plan.probe_* 에 읽어 둠(엔진 묶음 계획 재료)."""
    from .runtime import Fail  # noqa: PLC0415

    item = "edges.probe_same"
    try:
        doc, lines = read_probe(d)
    except Fail as e:
        plan.fail(item, e.error_type, f"망각 문항을 읽지 못함 — {e.message}")
        return
    except (OSError, ValueError) as e:
        plan.fail(item, "input_invalid", f"망각 문항을 읽지 못함 — {e}")
        return
    shape = FG.shape_problems(doc, lines)
    if shape:
        plan.fail(item, "input_invalid", "망각 문항 꼴: " + "; ".join(shape[:5]))
        return
    want = {
        "tokenizer_line": plan.src_m.get("tokenizer_line"),
        "content_id": plan.init_m.get("content_id"),
    }
    tok = FG.tokenizer_line_problems(doc, lines, M.read_manifest(d), plan.src_dir, want)
    if tok:
        plan.fail(
            item,
            "input_invalid",
            "; ".join(tok)
            + " — 망각 문항은 이 run 의 init 으로 재고 산출 토크나이저(틀 출처)로 렌더한 것이어야 합니다",
        )
    rend = RENDER_BY_DECL[bool(plan.instruct_start)]
    if doc.get("render") != rend:
        plan.fail(
            item,
            "input_invalid",
            f"망각 문항의 렌더 {doc.get('render')!r} 가 init 선언에 맞는 렌더 {rend!r} 가 아닙니다(eval.md §30 ⑦)",
        )
    batch, bprobs = FG.batch_of(doc)
    if bprobs:
        plan.fail(item, "input_invalid", "망각 문항 배치 구성: " + "; ".join(bprobs))
    # 〔판 4 — S2 질문 7, S4b〕 경보 평균에 드는 벤치(part = forgetting_watch · in_alarm_avg = true)가 하나 이상 — 없으면 점검 ⑨ 가 「일치율만으로 통과」하고
    #   조기 신호의 경보 평균이 비므로 시작 전에 거부(공용 판정 함수 check_5b 는 그대로 — cpt §15.25 (차) 와 같은 짜임). 개발 기출 부분은 없어도 됨(보고만)
    avg = alarm_avg_benches(doc)
    if not avg:
        plan.fail(
            item,
            "input_invalid",
            f"망각 문항에 경보 평균에 드는 일반 능력 벤치(part = {FG.PART_FORGET} · in_alarm_avg = true)가 없습니다 — 출발 전 점검 ⑨ 와 "
            "학습 안 조기 신호가 잴 평균이 없습니다. eval 의 망각 문항을 일반 능력 감시 벤치를 넣어 다시 만듭니다",
        )
    if any(f.item == item for f in plan.failures):
        return
    plan.probe_doc, plan.probe_lines, plan.probe_batch = doc, lines, batch
    per: dict[str, int] = {}
    for ln in lines:
        per[ln["bench"]] = per.get(ln["bench"], 0) + 1
    plan.notes.append(
        "망각 문항 "
        + " · ".join(f"{b} {n}줄" for b, n in sorted(per.items()))
        + f"(렌더 {rend} — 점검 ⑨)"
    )


def alarm_avg_benches(doc: Any) -> list[str]:
    """경보 평균에 드는 벤치 이름(part = forgetting_watch · in_alarm_avg = true — forget.forgetting_point 의 평균 재료와 같은 조건)."""
    return sorted(
        str(b.get("name"))
        for b in (doc.get("benches") or [])
        if isinstance(b, dict) and b.get("part") == FG.PART_FORGET and b.get("in_alarm_avg") is True
    )


def score_spec(plan: Any, scratch: Path) -> dict[str, Any]:
    """엔진에 넘길 채점 계획 — 묶음 계획(forget.build_batches)·이은 토큰 int32 파일·보기 수를 scratch 에 파일로(순위 프로세스가 읽음)."""
    assert plan.probe_batch is not None
    lines = plan.probe_lines
    bp = FG.build_batches(lines, **plan.probe_batch)
    toks = array("i", bp.pop("tokens"))
    scratch.mkdir(parents=True, exist_ok=True)
    with open(scratch / "probe_tokens.i32", "wb") as f:
        toks.tofile(f)
    bp["n_tokens"] = len(toks)
    write_json(scratch / "probe_rows.json", bp)
    write_json(
        scratch / "probe_meta.json",
        {
            "lines": FG.line_meta(lines),
            "benches": FG.bench_meta(plan.probe_doc),
            "ref": [ln["ref_logprobs"] for ln in lines],
        },
    )
    return {
        "rows": str(scratch / "probe_rows.json"),
        "tokens": str(scratch / "probe_tokens.i32"),
        "meta": str(scratch / "probe_meta.json"),
    }
