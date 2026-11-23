# SPDX-License-Identifier: Apache-2.0
"""판 9 회차 MX-rw(mix.md §31) 시험 재료 — 가짜 응답 재작성 산출(`sft_rewritten_jsonl` — respgen 꼴)을 손으로 짓는다.

실제 respgen·엔진·모델을 돌리지 않는다(네트워크·GPU 없음). 꼴은 respgen 계약(respgen.md §4·§9)대로:
- 재작성 대상 꼴(RW_FORMS_V1)의 기록 = 새 응답(「짧은 근거 + 마지막 줄 `답: …`」) + `meta.rewrite{applied: true, model{…}, …}`
- 대상 밖 꼴(open·summary) = 그대로 + `meta.rewrite{applied: false}`
- 대상인데 실패한 기록 = 내지 않음(생산자 measure `respgen.counts.dropped` 에만)
- manifest parents = `records`(원 trainset 산출) · `model`(재작성 모델 체크포인트), resolved_config params 에 `form`·`model{content_id}`.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import census_fixture as CF
import mix_fixture as X
from pmodel_core import manifest as mf
from pmodel_mix.shards import iter_shards, write_sharded

FORM = "rationale_then_answer_line"


def make_model(out: Path, name: str = "rw-model") -> Path:
    """재작성 모델 자리(checkpoint_hf) — 내용은 시험에 쓰이지 않음(계보·content_id 만)."""

    def write(p: Path) -> None:
        (p / "checkpoint.json").write_text(json.dumps({"fixture": name}) + "\n", encoding="utf-8")

    return CF.commit_art(
        out, tool="ckpt", name=name, type_="checkpoint_hf", parents=[], write=write
    )


def rewrite_rows(
    rows: list[dict[str, Any]],
    *,
    model_cid: str,
    drop_every: int = 0,
    unapplied: int = 0,
    keep_style: int = 0,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """원 기록 → 재작성 산출 기록. drop_every > 0 이면 대상 꼴 기록 k 번째마다 「실패」로 뺌, unapplied 개는 대상 꼴인데 applied false(음성 대조).
    keep_style 개는 respgen 원 응답 유지(rw-keep-1 — D2-0654 ③ deadline_calc) 꼴: applied true · prompt_ref rw-keep-1 · model·engine null ·
    응답 = 원 응답(마지막 줄만 답 줄)."""
    from pmodel_mix.sftmix import RW_FORMS_V1  # noqa: PLC0415

    out, dropped, k, left, keep_left = [], 0, 0, unapplied, keep_style
    for r in sorted(rows, key=lambda x: x["id"]):
        o = copy.deepcopy(r)
        form = (o["meta"].get("task") or {}).get("form")
        if form in RW_FORMS_V1:
            k += 1
            if drop_every and k % drop_every == 0:
                dropped += 1
                continue
            if left > 0:
                left -= 1
                o["meta"]["rewrite"] = {"applied": False}
                out.append(o)
                continue
            ans = o["messages"][-1]["content"]
            if keep_left > 0:
                keep_left -= 1
                o["messages"] = [
                    o["messages"][0],
                    {"role": "assistant", "content": f"1. 단계별 계산.\n2. 결론.\n답: {ans[:20]}"},
                ]
                o["meta"]["task"]["evidence_span"] = None
                o["meta"]["rewrite"] = {
                    "applied": True,
                    "model": None,
                    "prompt_ref": "rw-keep-1",
                    "user_rule_ref": "rw-user-1",
                    "ans_tail_ref": "ANS_TAIL_V1.date",
                    "verifier": {"name": "exact-1", "version": "vf-3", "sha256": "0" * 64},
                    "original_sha256": "0" * 64,
                    "engine": None,
                }
                out.append(o)
                continue
            o["messages"] = [
                o["messages"][0],
                {"role": "assistant", "content": f"근거: 주어진 글에 따름.\n답: {ans[:20]}"},
            ]
            o["meta"]["task"]["evidence_span"] = None
            o["meta"]["rewrite"] = {
                "applied": True,
                "model": {
                    "name": "fixture-instruct",
                    "repo": None,
                    "revision": None,
                    "content_id": model_cid,
                },
                "prompt_ref": "rw-1",
                "user_rule_ref": "rw-user-1",
                "ans_tail_ref": "ANS_TAIL_V1.general",
                "verifier": {"name": "mcq-1", "version": "vf-3", "sha256": "0" * 64},
                "original_sha256": "0" * 64,
                "engine": {"name": "fake", "version": "0", "batch": 1},
            }
        else:
            o["meta"]["rewrite"] = {"applied": False}
        out.append(o)
    return out, {"answer_mismatch": dropped}


def make_rewritten(
    out: Path,
    name: str,
    records: Path,
    model: Path,
    *,
    form: str = FORM,
    drop_every: int = 0,
    unapplied: int = 0,
    sample: int | None = None,
    keep_style: int = 0,
) -> Path:
    """`records`(trainset sft_jsonl 산출)를 다시 쓴 가짜 respgen 산출."""
    src = list(iter_shards(records / "records"))
    mcid = mf.read_manifest(model)["content_id"]
    rows, dropped = rewrite_rows(
        src, model_cid=mcid, drop_every=drop_every, unapplied=unapplied, keep_style=keep_style
    )
    return CF.commit_art(
        out,
        tool="respgen",
        name=name,
        type_="sft_rewritten_jsonl",
        parents=[
            {"role": "records", "content_id": mf.read_manifest(records)["content_id"]},
            {"role": "model", "content_id": mcid},
        ],
        write=lambda p: write_sharded(p / "records", rows, 40),
        params={
            "records": X.ref(out, records, "a"),
            "model": X.ref(out, model, "m"),
            "form": form,
            "keep": "answer_match_only",
            "limit": sample,
        },
        measures={
            "respgen.counts": {
                "in": len(src),
                "dropped": dropped,
            },
            "respgen.sample": None if sample is None else {"limit": sample},
        },
    )
