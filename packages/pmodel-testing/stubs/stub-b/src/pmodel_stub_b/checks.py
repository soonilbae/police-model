# SPDX-License-Identifier: Apache-2.0
"""stub-b 종료 검사 — types.toml smoke_results(smoke.results_shape)·smoke_bundle(smoke.bundle_shape)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

RESULTS_FILE = "results.jsonl"
BUNDLE_FILE = "bundle.json"


def results_problems(art: Path, item_ids: list[str]) -> list[str]:
    p = Path(art) / RESULTS_FILE
    if not p.is_file():
        return [f"{RESULTS_FILE} 가 없다"]
    rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    probs = [
        f"줄 {i}: {{id, correct(bool)}} 꼴이 아님: {r!r}"
        for i, r in enumerate(rows, 1)
        if not (
            isinstance(r, dict) and set(r) == {"id", "correct"} and isinstance(r["correct"], bool)
        )
    ]
    if [r.get("id") for r in rows] != item_ids:
        probs.append("결과 id 목록 ≠ 입력 문항 id 목록(문항마다 한 줄, 같은 순서)")
    return probs


def bundle_problems(art: Path, inputs: list[str]) -> list[str]:
    p = Path(art) / BUNDLE_FILE
    if not p.is_file():
        return [f"{BUNDLE_FILE} 가 없다"]
    doc: Any = json.loads(p.read_text(encoding="utf-8"))
    return (
        []
        if isinstance(doc, dict) and doc.get("inputs") == inputs
        else [f"{BUNDLE_FILE}.inputs ≠ 입력 content_id {inputs!r}"]
    )
