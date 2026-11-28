# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭
"""망각 문항(forgetting_probe) 읽기·대조 — 출발 전 점검 ⑨(docs/tools/sft.md §11 ⑨·§13 edges.probe_same — 구현 회차 S2).

이 도구는 렌더하지 않는다: eval 이 렌더한 `prompt_ids`·`option_ids` 의 보기 로그 확률만 엔진이 세고(공용 엔진 사본 probescore),
판정은 공용 엔진 사본 forget 이 두 겹으로 낸다(cpt §15.38 · sft.md ⑨ 〔2026-11-28〕): (ⅰ) check_5b — init 을 eval 꼴로 따로 잰 값(문항 판정 일치율 ≥ 0.99 ·
경보 평균 차 ≤ 0.2%p · 개발 기출 차 ≤ 0.2%p) · (ⅱ) check_5b_train — 학습 경로 채점(bf16 몸통 · 머리 fp32 — 부분별 일치율 ≥ 0.90 · 간격 큰 줄 뒤집힘 ≤ max(1, 0.1%)).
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
    # 점검 ⑨ (ⅰ) 의 채점 꼴 = probe 가 적은 자료형 · 장치 꼴(eval 이 기준 점수를 잰 꼴 — cpt.md §15.38 ④-1·9). 모르는 값이면 받지 않음
    _ef, eprobs = FG.eval_form_of(doc)
    if eprobs:
        plan.fail(item, "input_invalid", "망각 문항 채점 꼴: " + "; ".join(eprobs))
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
    p = getattr(plan, "params", None)
    return {
        "rows": str(scratch / "probe_rows.json"),
        "tokens": str(scratch / "probe_tokens.i32"),
        "meta": str(scratch / "probe_meta.json"),
        # 점검 ⑨ · 걸음 0 대조의 (ⅰ) 꼴(probe.json.batch 의 dtype · device)과 probe content_id(학습 run 의 (ⅰ) 건너뜀 대조 — cpt.md §15.38 ④-5)
        "eval_form": FG.eval_form_of(plan.probe_doc)[0],
        "probe_cid": p.probe.content_id if p is not None and p.probe is not None else None,
    }


def preflight_eval_skip(plan: Any) -> dict[str, Any] | None:
    """학습 run 의 걸음 0 대조 (ⅰ) 건너뜀(sft.md ⑨ 〔2026-11-28〕 = cpt §15.38 ④-5): 받은 점검 report.json 의 measures.sft.preflight.detail.⑨ 가
    (ⅰ) 을 이 run 의 probe 로 직접 돌려 통과했으면 {from_preflight, check}. probe 는 init 에 묶여 있음(edges.probe_same — probe.json.init = init content_id).
    아니면 None — 첫 조각 걸음 0 전에 (ⅰ) 을 함."""
    p = getattr(plan, "params", None)
    pdir = getattr(plan, "control_dirs", {}).get("preflight")
    if p is None or p.probe is None or p.preflight is None or pdir is None:
        return None
    try:
        rep = json.loads((Path(pdir) / "report.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    c9 = ((((rep.get("measures") or {}).get("sft.preflight") or {}).get("detail")) or {}).get("⑨")
    if (
        not isinstance(c9, dict)
        or c9.get("status") != "run"
        or c9.get("probe") != p.probe.content_id
        or not FG.check_5b_pass(c9)
    ):
        return None
    return {"from_preflight": p.preflight.content_id, "check": c9}
