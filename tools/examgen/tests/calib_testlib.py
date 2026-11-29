# SPDX-License-Identifier: Apache-2.0
"""examgen calibrate(판 3 EJ1 — docs/tools/examgen.md §20.3) 시험 공용 — 지어낸 검수 시트(audit_sheet 틀 exam_item·exam_gen_item)·판정 파일·풀 산출물.

**시트 보기는 모두 eg_testlib.SENTS 의 지어낸 법령꼴 문장과 그 한 곳 바꿈이다**(검수 시트·기출 글을 옮기지 않음 — 봉인 규칙 D2-0691).
test-engineer 의 음성 대조·대역 시험이 이 함수들을 그대로 쓸 수 있다(시그니처는 보고에 적음).
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
from pathlib import Path
from typing import Any

import eg_testlib as T
from pmodel_examgen import _frame as F

#: 거짓 보기 바꿈 — (원문 조각, 새 조각). 원문에 있는 첫 짝을 씀
SWAPS = (
    ("지체 없이", "7일 이내에"),
    ("48시간", "24시간"),
    ("30일", "60일"),
    ("제한할 수 있다", "제한하여야 한다"),
    ("판매하거나", "보관하거나"),
)


def anchors() -> list[dict[str, Any]]:
    """보존 문서 밖 풀 레코드(닻) — 시트 보기 재료."""
    return [r for r in T.pool_rows() if r["anchor"]["doc_id"] != T.HELD_DOC]


def swap(text: str, k: int = 0) -> tuple[str, int, str, str]:
    """닻 글 → (진술, 바꾼 자리 시작(닻 글 안), from, to) — k 번째로 맞는 바꿈."""
    hits = [(f, t) for f, t in SWAPS if f in text]
    f, t = hits[k % len(hits)]
    i = text.index(f)
    return text[:i] + t + text[i + len(f) :], i, f, t


def _origin(r: dict[str, Any]) -> dict[str, Any]:
    a = r["anchor"]
    return {
        "doc_id": a["doc_id"],
        "start": a["start"],
        "end": a["end"],
        "text": a["text"],
        "unit_key": r["meta"]["unit_key"],
    }


def sheet_keys(
    frame: str, n_rows: int, *, prefix: str = "row:", vet: bool = False
) -> list[dict[str, Any]]:
    """지어낸 시트 key 줄 n 개 — 행마다 보기 넷(참 셋 + 거짓 하나, 거짓 자리는 행마다 돎). 닻은 풀 문장을 돌려 씀."""
    anc = anchors()
    keys = []
    for i in range(n_rows):
        rid = f"{prefix}{hashlib.sha256(f'{frame}:{i}'.encode()).hexdigest()[:20]}"
        picks = [anc[(i + j) % len(anc)] for j in range(4)]
        fpos = i % 4
        origins = [_origin(r) for r in picks]
        truths = [j != fpos for j in range(4)]
        key: dict[str, Any] = {
            "row_id": rid,
            "item_id": f"it{i}",
            "kind": "gen" if frame == "exam_gen_item" else "value",
            "source": "law",
            "stem_kind": "neg",
            "key": "ABCD"[fpos],
            "truths": truths,
            "response": "",
            "origins": origins,
        }
        st, at, f, t = swap(picks[fpos]["anchor"]["text"], i)
        if frame == "exam_item":
            s0 = picks[fpos]["anchor"]["start"]
            key["edits"] = [
                None
                if j != fpos
                else {"at": [s0 + at, s0 + at + len(f)], "from": f, "to": t, "kind": "value"}
                for j in range(4)
            ]
            key["rules"] = {
                "edit": "ex-edit-5",
                "item": "ex-item-4",
                "resp": "ex-resp-2",
                "true": "ex-true-5",
            }
        else:
            key["edits"] = [None] * 4
            key["gens"] = [
                None
                if j != fpos
                else {
                    "anchor": picks[fpos]["anchor"]["text"],
                    "statement": st,
                    "from": f,
                    "to": t,
                    "gen_kind": "term",
                    "false_id": f"egf:{picks[fpos]['id']}:x",
                    "judges": {"vet": {"assess": {}, "judge": {}} if vet else None},
                }
                for j in range(4)
            ]
            key["packs"] = ["sft-exam@3"]
            key["rules"] = {
                "item": "ex-item-4",
                "pool": "ex-pool-1",
                "resp": "ex-resp-2",
                "true": "ex-true-5",
            }
        keys.append(key)
    return sorted(keys, key=lambda k: k["row_id"])


def make_sheet(out: Path, keys: list[dict[str, Any]], *, frame: str, name: str) -> dict[str, str]:
    """audit_sheet 산출물(sheet.json·rows·key) — trainset sheet 의 꼴(행 칸은 보기 글 없이 row_id 만 — 보정은 key 만 읽음)."""

    def write(d: Path) -> None:
        F.write_json(
            d / "sheet.json",
            {
                "stage": "x",
                "seed": 0,
                "frame": frame,
                "model": None,
                "counts": {
                    "accepted": len(keys),
                    "corrupted": 0,
                    "rejected_c1": 0,
                    "rejected_c2": 0,
                },
            },
        )
        F.write_sharded(
            d / "rows", [{"row_id": k["row_id"], "question": "", "options": []} for k in keys]
        )
        F.write_sharded(d / "key", keys)

    return T._write(out, "trainset", name, "audit_sheet", write, {"fixture": name, "n": len(keys)})


def answer_text(
    verdicts: dict[str, tuple[str, str]], *, judge: str, model: str, defect_class: bool = False
) -> str:
    """판정 파일 글 — {row_id: (verdict, defects)}. 근거 칸은 지어낸 짧은 글."""
    at = _dt.datetime(2026, 11, 28, tzinfo=_dt.UTC).isoformat()
    lines = []
    for rid in sorted(verdicts):
        v, ds = verdicts[rid]
        o = {
            "row_id": rid,
            "solved": "A",
            "verdict": v,
            "defects": ds,
            "basis": "지어낸 근거",
            "judge": judge,
            "model": model,
            "judged_at": at,
            "prompt_sha256": "0" * 64,
        }
        if defect_class:
            from pmodel_examgen import calib  # noqa: PLC0415

            o["defect_class"] = calib.defect_class_of(calib.codes_of(ds))
        lines.append(json.dumps(o, ensure_ascii=False))
    return "\n".join(lines) + "\n"


def write_answer(path: Path, text: str) -> dict[str, str]:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return {"path": str(path), "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}


def verdict_plan(
    keys: list[dict[str, Any]], pattern: str
) -> tuple[dict[str, tuple[str, str]], dict[str, tuple[str, str]]]:
    """행마다 두 판정자의 (verdict, defects) — pattern 글자 하나가 행 하나(차례 반복): P 양성(둘 다 결함 (바)) · N 음성(둘 다 통과) ·
    D 엇갈림(A 결함 (마) · B 통과) · X 코드 밖(둘 다 결함 (다))."""
    a, b = {}, {}
    for i, k in enumerate(keys):
        c = pattern[i % len(pattern)]
        rid = k["row_id"]
        if c == "P":
            a[rid], b[rid] = ("결함", "바"), ("결함", "가,바")
        elif c == "N":
            a[rid], b[rid] = ("통과", ""), ("통과", "")
        elif c == "D":
            a[rid], b[rid] = ("결함", "마"), ("통과", "")
        else:
            a[rid], b[rid] = ("결함", "다"), ("결함", "다")
    return a, b


def calib_inputs(
    out: Path,
    tmp: Path,
    *,
    frame: str = "exam_gen_item",
    n_rows: int = 12,
    pattern: str = "PNDX",
    vet: bool = False,
    name: str = "exam-gen-sheet-law",
) -> dict[str, Any]:
    """시트 하나 + 풀 하나 + 판정 파일 둘 → calibrate 파라미터 조각 {sheets, pools, answer_sets} + keys."""
    reg = T.make_registry(out)
    pool = T.make_pool(out, reg)
    keys = sheet_keys(frame, n_rows, vet=vet)
    sheet = make_sheet(out, keys, frame=frame, name=name)
    va, vb = verdict_plan(keys, pattern)
    fa = write_answer(
        tmp / "answers" / f"{name}-A.jsonl", answer_text(va, judge="A-x", model="model-a")
    )
    fb = write_answer(
        tmp / "answers" / f"{name}-B.jsonl", answer_text(vb, judge="B-y", model="model-b")
    )
    return {"sheets": [sheet], "pools": [pool], "answer_sets": {name: [fa, fb]}, "keys": keys}


def calib_params(inp: dict[str, Any], **over: Any) -> dict[str, Any]:
    p = T.params(None, None, None)
    for k in ("pool", "registry", "blocklist", "judge_probes"):
        p.pop(k, None)
    p.update(
        {
            "sheets": inp["sheets"],
            "pools": inp["pools"],
            "answer_sets": inp["answer_sets"],
            "targets": {"recall_min": 0.85, "specificity_min": 0.70, "positives_min": 1},
            "repeats": 2,  # 판 4(계약 §20.11 ⑥) — 채택 규칙 판 2 는 반복 1 의 눈 가린 판정을 판단 재료로 씀(config 값 그대로)
        }
    )
    p.update(over)
    return p
