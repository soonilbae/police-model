# SPDX-License-Identifier: Apache-2.0
"""stub-a 의 시작 전·종료 검사(순수 함수). 경계 검사 이름은 types.toml smoke_items 의 checks 그대로.

`spans_problems` 는 offset 코드포인트 계약 시험(A19)이 같은 함수를 쓴다 — UTF-8 바이트·UTF-16 단위로 적은 span 은 거부.
"""

from __future__ import annotations

import glob
import json
import unicodedata
from pathlib import Path
from typing import Any

SHARD_DIR = "items"
SHARD_GLOB = "items/part-*.jsonl"
ACCESS_FILE = "access.json"


def read_records(art: Path) -> list[dict[str, Any]]:
    out = []
    for p in sorted(Path(art).glob(SHARD_GLOB)):
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                out.append(json.loads(line))
    return out


def _strings(x: Any):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from _strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)


def nfc_problems(records: list[dict[str, Any]]) -> list[str]:
    return [
        f"{r.get('id')!r}: NFC 가 아닌 문자열 {s[:20]!r}"
        for r in records
        for s in _strings(r)
        if unicodedata.normalize("NFC", s) != s
    ]


def order_problems(records: list[dict[str, Any]]) -> list[str]:
    ids = [r.get("id") for r in records]
    probs = [f"id 가 문자열이 아님: {i!r}" for i in ids if not isinstance(i, str)]
    if not probs and ids != sorted(ids):
        probs.append("줄 순서가 id 코드포인트 오름차순이 아님")
    if len(set(map(str, ids))) != len(ids):
        probs.append("id 중복")
    return probs


def _int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def spans_problems(records: list[dict[str, Any]]) -> list[str]:
    """모든 span: 0 ≤ start ≤ end ≤ len(text)(코드포인트) 이고 text[start:end] == span.text."""
    probs = []
    for r in records:
        text, spans = r.get("text"), r.get("spans")
        if not isinstance(text, str) or not isinstance(spans, list):
            probs.append(f"{r.get('id')!r}: text(문자열)·spans(목록)가 없다")
            continue
        for j, s in enumerate(spans):
            at = f"{r.get('id')!r}.spans[{j}]"
            if not (isinstance(s, dict) and set(s) == {"start", "end", "text"}):
                probs.append(f"{at}: {{start, end, text}} 꼴이 아님")
                continue
            a, b = s["start"], s["end"]
            if not (_int(a) and _int(b) and 0 <= a <= b <= len(text)):
                probs.append(
                    f"{at}: 범위가 코드포인트 [0, {len(text)}] 밖이거나 정수가 아님 ({a!r}, {b!r})"
                )
            elif text[a:b] != s["text"]:
                probs.append(f"{at}: text[{a}:{b}] = {text[a:b]!r} ≠ span.text {s['text']!r}")
    return probs


def postcheck(art: Path, *, measure_names: list[str]) -> dict[str, list[str]]:
    art = Path(art)
    recs = read_records(art)
    out: dict[str, list[str]] = {
        "smoke.lines_nfc": nfc_problems(recs),
        "smoke.order_by_id": order_problems(recs),
        "smoke.spans_codepoint": spans_problems(recs),
    }
    if not recs:
        out["smoke.order_by_id"].append("문항이 0 개 — 빈 산출물")
    mp = art / "measures.json"
    got = set(json.loads(mp.read_text(encoding="utf-8"))) if mp.is_file() else None
    out["artifact.measures_present"] = (
        []
        if got == set(measure_names)
        else [f"measures.json 키 ≠ [measures].names: {sorted((got or set()) ^ set(measure_names))}"]
    )
    out["artifact.resolved_config"] = (
        []
        if (art / "resolved_config.yaml").is_file()
        and (art / "logs" / "run_context.json").is_file()
        else ["resolved_config.yaml 또는 logs/run_context.json 이 없다"]
    )
    out["artifact.files_listed"] = []
    return out


def precheck(params: Any, *, corpus_dir: Path | None) -> dict[str, list[str]]:
    """시작 전 전수 조사 — 문제를 모두 모아 돌려준다(첫 문제에서 멈추지 않음)."""
    out: dict[str, list[str]] = {"inputs.globs_resolve": [], "rights.store_allowed": []}
    if corpus_dir is None:
        out["inputs.globs_resolve"].append(
            "corpus_dir 를 모른다(--corpus-dir 또는 env PMODEL_CORPUS)"
        )
    else:
        for g in params.inputs:
            if not glob.glob(str(Path(corpus_dir) / g)):
                out["inputs.globs_resolve"].append(
                    f"glob {g!r} 에 맞는 파일이 없다 (corpus_dir {corpus_dir})"
                )
    if params.rights.store not in ("allow", "poc_only"):
        out["rights.store_allowed"].append(
            f"rights.store = {params.rights.store} — 저장 권리가 없다"
        )
    return out
