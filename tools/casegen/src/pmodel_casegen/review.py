# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(OT)
"""죄명 표 채택 관문(docs/tools/casegen.md §4.3 — trainset 규칙표 선례 D2-0520 ①·D2-0524) · 저장소 파일(가상 표·차단 목록) 읽기.

판정 파일 = 에이전트 판정 JSONL(trainset 판정 파일 꼴 — 닫힌 키 일곱 `row_id·verdict·basis·judge·model·judged_at·prompt_sha256`).
row_id = 죄명 표 행 id(`<죄명>@<행 내용 sha256 앞 12>` — 행을 고치면 id 가 바뀌어 옛 판정이 그 행을 덮지 못함).
채택 = 판정자 `judges` 명 이상이 모두 「맞음」인 행(틀림 허용 0). 판정 파일이 없으면(경로·sha 둘 다 null) 모든 행 미채택 — 멈추지 않음.
어긋남(경로·sha 한쪽만 · sha 다름 · 꼴 틀림 · 지금 표에 없는 행 id)은 시작 전 거부 `review_mismatch`.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import offense_table as OT

AGENT_KEYS = ("row_id", "verdict", "basis", "judge", "model", "judged_at", "prompt_sha256")
OK = "맞음"
VERDICTS = (OK, "틀림", "모름")
ITEM = "inputs.offense_review"
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_SHA = re.compile(r"^sha256:[0-9a-f]{64}$")


@dataclass
class Gate:
    """status ∈ {passed, pending, mismatch}. adopted = 채택 행 id(pending 이면 None)."""

    status: str
    adopted: frozenset[str] | None = None
    problems: list[str] = field(default_factory=list)
    info: dict[str, Any] = field(default_factory=dict)


def files_root() -> Path:
    """설정이 가리키는 저장소 파일(가상 표·차단 목록·판정 파일)의 기준 — 실행 위치(`pmodel` 이 도는 저장소 뿌리 — trainset 판정 파일·eval formcheck 양식과 같은 규칙)."""
    return Path.cwd()


def _path(root: Path, rel: str) -> Path | None:
    if not rel or rel.startswith("/") or ".." in Path(rel).parts:
        return None
    return Path(root) / rel


def gate(review: Any, root: Path) -> Gate:
    """config casegen.offense_table_review → 관문 결과."""
    fp, fs = review.filled_path, review.filled_sha256
    info: dict[str, Any] = {
        "table": OT.OFFENSE_TABLE_VERSION,
        "table_sha256": OT.table_digest(),
        "rows": len(OT.ROWS),
        "judges_required": review.judges,
    }
    if fp is None and fs is None:
        return Gate("pending", None, [], {**info, "why": "판정 파일 없음 — 모든 행 미채택"})
    if fp is None or fs is None:
        return Gate(
            "mismatch",
            None,
            ["판정 파일 경로(filled_path)와 sha256(filled_sha256)은 함께 적어야 합니다"],
            info,
        )
    p = _path(root, fp)
    if p is None or not p.is_file():
        return Gate(
            "mismatch", None, [f"판정 파일 {fp!r} 이 없습니다(저장소 뿌리 기준 상대 경로)"], info
        )
    raw = p.read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    want = fs.split(":", 1)[-1]
    if got != want:
        return Gate("mismatch", None, [f"판정 파일 sha256 {got[:12]} ≠ 설정 {want[:12]}"], info)
    rows, probs = parse(raw.decode("utf-8", errors="replace"))
    if probs:
        return Gate("mismatch", None, probs[:5], info)
    ids = {OT.row_id(dict(r)) for r in OT.ROWS}
    stale = sorted({r["row_id"] for r in rows} - ids)
    if stale:
        return Gate(
            "mismatch",
            None,
            [f"지금 죄명 표에 없는 행 {len(stale)}개(표를 고친 뒤 옛 판정) — {stale[:3]}"],
            info,
        )
    by: dict[str, dict[str, str]] = defaultdict(dict)
    for r in rows:
        by[r["row_id"]][r["judge"]] = r["verdict"]
    adopted = frozenset(
        rid
        for rid, vs in by.items()
        if len(vs) >= review.judges and all(v == OK for v in vs.values())
    )
    info.update(
        {
            "judged_rows": len(by),
            "adopted": len(adopted),
            "judges": sorted({r["judge"] for r in rows}),
        }
    )
    return Gate("passed", adopted, [], info)


def parse(text: str) -> tuple[list[dict[str, str]], list[str]]:
    rows: list[dict[str, str]] = []
    probs: list[str] = []
    for i, ln in enumerate(text.splitlines(), 1):
        if not ln.strip():
            continue
        try:
            d = json.loads(ln)
        except ValueError as e:
            probs.append(f"{i}행: JSON 아님 — {e}")
            continue
        if not isinstance(d, dict) or tuple(sorted(d)) != tuple(sorted(AGENT_KEYS)):
            probs.append(f"{i}행: 키가 {list(AGENT_KEYS)} 가 아님")
            continue
        if d["verdict"] not in VERDICTS:
            probs.append(f"{i}행: verdict {d['verdict']!r} — {list(VERDICTS)} 가운데 하나")
        if (
            not str(d["basis"]).strip()
            or not str(d["judge"]).strip()
            or not str(d["model"]).strip()
        ):
            probs.append(f"{i}행: basis·judge·model 이 비었음")
        if not _HEX64.match(str(d["prompt_sha256"])):
            probs.append(f"{i}행: prompt_sha256 이 16진 64자가 아님")
        try:
            t = _dt.datetime.fromisoformat(str(d["judged_at"]))
            if t.tzinfo is None:
                probs.append(f"{i}행: judged_at 에 시간대가 없음")
        except ValueError:
            probs.append(f"{i}행: judged_at 이 ISO 8601 이 아님")
        rows.append({k: str(d[k]) for k in AGENT_KEYS})
    return rows, probs


def template(row_ids: list[str]) -> str:
    """빈 판정 파일 — 행마다 판정 줄의 꼴(값은 빈 글). 판정자마다 이 줄들을 채워 한 파일에 모음."""
    return "".join(
        json.dumps({k: (r if k == "row_id" else "") for k in AGENT_KEYS}, ensure_ascii=False) + "\n"
        for r in row_ids
    )


def parse_template(text: str) -> tuple[list[str], list[str]]:
    """빈 판정 파일 → (row_id 목록, 꼴 문제) — 키가 일곱이고 row_id 밖 칸이 모두 빈 글이어야 함."""
    ids: list[str] = []
    probs: list[str] = []
    for i, ln in enumerate(text.splitlines(), 1):
        if not ln.strip():
            continue
        try:
            d = json.loads(ln)
        except ValueError:
            probs.append(f"{i}행: JSON 아님")
            continue
        if (
            not isinstance(d, dict)
            or tuple(sorted(d)) != tuple(sorted(AGENT_KEYS))
            or any(d[k] != "" for k in AGENT_KEYS if k != "row_id")
        ):
            probs.append(f"{i}행: 빈 판정 줄 꼴이 아님")
            continue
        ids.append(str(d["row_id"]))
    return ids, probs


# ───────────────────────────── 저장소 파일 ─────────────────────────────


class RefFileError(Exception):
    def __init__(self, what: str, msg: str) -> None:
        super().__init__(f"{what}: {msg}")
        self.what, self.msg = what, msg


def read_ref(what: str, ref: Any, root: Path) -> str:
    """저장소 뿌리 기준 파일을 sha256 대조 뒤 글로(정제 대응표 규칙 — `sha256:<16진 64자>`)."""
    if ref is None:
        raise RefFileError(what, "설정이 비었음")
    if ref.sha256 is None or not _SHA.match(str(ref.sha256)):
        raise RefFileError(
            what, f"sha256 이 비었거나 `sha256:<16진 64자>` 꼴이 아님({ref.sha256!r})"
        )
    p = _path(root, ref.path)
    if p is None:
        raise RefFileError(what, f"경로는 저장소 뿌리 기준 상대 경로여야 함: {ref.path!r}")
    if not p.is_file():
        raise RefFileError(what, f"파일이 없음: {ref.path}")
    raw = p.read_bytes()
    got = "sha256:" + hashlib.sha256(raw).hexdigest()
    if got != ref.sha256:
        raise RefFileError(
            what, f"sha256 이 설정과 다름(파일 {got[:19]}… ≠ 설정 {str(ref.sha256)[:19]}…)"
        )
    return raw.decode("utf-8")


__all__ = [
    "AGENT_KEYS",
    "RefFileError",
    "Gate",
    "ITEM",
    "OK",
    "VERDICTS",
    "gate",
    "parse",
    "read_ref",
    "template",
]
