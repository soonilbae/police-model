# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·IP)
"""사람 검수 관문 — 해석례 극성(T12) 검수 시트의 채운 양식 대조(docs/tools/trainset.md §5.9 · TS-21).

- 양식이 없음(config `filled_path`·`filled_sha256` 둘 다 null) → **pending**: T12 전부 보류(`review_pending`), 실행은 계속.
- 양식의 sha256·행 집합·검수자 수·꼴이 입력 시트(`interp_sheet`)와 맞지 않음 → 시작 전 거부 `review_mismatch`(exit 2 — 계약 §8.3).
- 꼴은 맞고 검수자 가운데 한 사람이라도 규칙 판정(key)과 다른 판정 비율이 `max_error_rate` 를 넘음 → **failed**: T12 전부 보류(`review_failed`), 실행은 계속.
- 그 밖 → **passed**: T12 를 냄.

채운 양식 `form/judgments.tsv` 꼴(이 도구가 낸 빈 양식과 같은 열): `row_id \\t verdict \\t error_kind \\t reviewer`. 검수자마다 시트의 모든 행을 한 줄씩
(검수자 둘이면 행 수 × 2 줄). verdict ∈ {된다, 안 된다, 불명} — 검수자가 질의요지·회답 첫 문장만 보고 스스로 적은 극성(시트 화면에는 규칙 판정이 없음).
「불명」은 규칙 판정과 다른 판정으로 셈(규칙이 극성을 정했다고 한 행이므로). error_kind 는 자유 글(셈하지 않음).
양식 경로가 상대 경로면 실행 위치(저장소 뿌리 — `pmodel` 이 도는 곳) 기준(eval formcheck 의 양식 경로와 같은 규칙).
"""

from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import _frame as F
from . import interp as IP

FRAME = "interp_polarity"
JUDGMENT_COLUMNS = ("row_id", "verdict", "error_kind", "reviewer")
UNSURE = "불명"
VERDICTS = (IP.YES, IP.NO, UNSURE)
SHEET_HEADER_KEYS = ("stage", "seed", "frame", "model", "counts")
SHEET_COUNT_KEYS = ("accepted", "rejected_c1", "rejected_c2", "corrupted")
SHEET_ROW_KEYS = ("row_id", "question", "answer_first")
SHEET_KEY_KEYS = ("row_id", "qa_id", "source", "doc_id", "polarity", "cue", "rule")
ITEM = "inputs.review_passed"


@dataclass
class Gate:
    """관문 결과 — status ∈ {passed, pending, failed}. findings 가 있으면 시작 전 거부(review_mismatch)."""

    status: str
    findings: list[F.Finding] = field(default_factory=list)
    info: dict[str, Any] = field(default_factory=dict)


def judgments_template(row_ids: Sequence[str]) -> str:
    """빈 양식 — 머리 줄 + 행마다 row_id 와 빈 칸 셋."""
    lines = ["\t".join(JUDGMENT_COLUMNS)] + [f"{r}\t\t\t" for r in row_ids]
    return "\n".join(lines) + "\n"


def parse_judgments(text: str) -> tuple[list[dict[str, str]], list[str]]:
    """채운 양식 → (줄 목록, 꼴 문제). 빈 줄은 건너뜀."""
    lines = [ln for ln in text.replace("\r\n", "\n").split("\n") if ln.strip()]
    if not lines or tuple(c.strip() for c in lines[0].split("\t")) != JUDGMENT_COLUMNS:
        return [], [f"머리 줄이 {list(JUDGMENT_COLUMNS)} 가 아님"]
    rows: list[dict[str, str]] = []
    probs: list[str] = []
    for i, ln in enumerate(lines[1:], 2):
        cells = [c.strip() for c in ln.split("\t")]
        if len(cells) != len(JUDGMENT_COLUMNS):
            probs.append(f"{i}행: 칸이 {len(cells)}개(4개여야 함)")
            continue
        row = dict(zip(JUDGMENT_COLUMNS, cells, strict=True))
        if row["verdict"] not in VERDICTS:
            probs.append(f"{i}행: verdict {row['verdict']!r} — {list(VERDICTS)} 가운데 하나")
        if not row["reviewer"]:
            probs.append(f"{i}행: reviewer 가 비었음")
        rows.append(row)
    return rows, probs


def read_sheet(d: Path) -> tuple[Any, list[dict[str, Any]], list[dict[str, Any]]]:
    return (
        F.read_json(d / "sheet.json"),
        list(F.iter_shards(d / "rows")),
        list(F.iter_shards(d / "key")),
    )


def interp_gate(gate: Any, sheet: F.Input | None, *, cwd: Path | None = None) -> Gate:
    """config `trainset.interp_polarity_gate`(InterpPolarityGate) + 입력 시트 → 관문 결과."""
    info: dict[str, Any] = {
        "status": "pending",
        "sheet": sheet.content_id.split(":")[-1][:12] if sheet is not None else None,
        "rule": IP.POL_VERSION,
        "sample_n": gate.sample_n,
        "reviewers_required": gate.reviewers,
        "max_error_rate": gate.max_error_rate,
        "reviewers": None,
        "error_rate": None,
        "rows": None,
    }

    def bad(msg: str) -> Gate:
        return Gate("mismatch", [F.Finding(ITEM, "review_mismatch", msg)], info)

    if gate.filled_path is None and gate.filled_sha256 is None:
        info["why"] = "채운 양식이 아직 없음(config filled_path·filled_sha256 이 null)"
        return Gate("pending", [], info)
    if gate.filled_path is None or gate.filled_sha256 is None:
        return bad(
            "config 의 검수 양식 경로(filled_path)와 sha256(filled_sha256)은 함께 적어야 합니다"
        )
    if sheet is None:
        return bad(
            f"검수 양식({gate.filled_path})을 적었는데 입력 검수 시트(interp_sheet)가 없습니다 — 양식을 지은 시트를 레시피 run 의 consumes.interp_sheet 에 둡니다"
        )
    path = Path(gate.filled_path)
    path = path if path.is_absolute() else (cwd or Path.cwd()) / path
    try:
        raw = path.read_bytes()
    except OSError as e:
        return bad(f"검수 양식({gate.filled_path})을 읽지 못합니다 — {e}")
    got = hashlib.sha256(raw).hexdigest()
    if got != gate.filled_sha256:
        return bad(
            f"검수 양식({gate.filled_path})의 sha256 {got[:12]} ≠ config filled_sha256 {gate.filled_sha256[:12]} — 양식이 맞다면 config 의 sha 를 고칩니다"
        )
    try:
        head, srows, keys = read_sheet(sheet.dir)
    except (OSError, ValueError) as e:
        return bad(f"입력 시트({info['sheet']})를 읽지 못합니다 — {e}")
    if not isinstance(head, Mapping) or head.get("frame") != FRAME:
        return bad(f"입력 시트({info['sheet']})의 틀이 {FRAME} 가 아닙니다")
    rules = sorted({str(k.get("rule")) for k in keys})
    if rules != [IP.POL_VERSION]:
        return bad(
            f"입력 시트({info['sheet']})를 지은 극성 판정 판 {rules} ≠ 이 도구의 {IP.POL_VERSION} — 지금 판으로 시트를 다시 뽑아 검수를 다시 받습니다"
        )
    key_of = {str(k["row_id"]): str(k["polarity"]) for k in keys}
    want = [str(r["row_id"]) for r in srows]
    if not want:
        return bad(f"입력 시트({info['sheet']})에 행이 없습니다")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        return bad(f"검수 양식이 UTF-8 이 아닙니다 — {e}")
    rows, probs = parse_judgments(text)
    if probs:
        return bad(f"검수 양식 꼴: {'; '.join(probs[:3])}")
    by_rev: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in rows:
        by_rev[r["reviewer"]].append(r)
    for name, rs in sorted(by_rev.items()):
        ids = [r["row_id"] for r in rs]
        dup = sorted(k for k, n in Counter(ids).items() if n > 1)
        if dup or set(ids) != set(want):
            miss = sorted(set(want) - set(ids))
            extra = sorted(set(ids) - set(want))
            return bad(
                f"검수자 {name} 의 행 집합이 시트와 다릅니다(빠진 행 {len(miss)} · 시트에 없는 행 {len(extra)} · 겹친 행 {len(dup)}) — {(miss + extra + dup)[:3]}"
            )
    info["reviewers"] = len(by_rev)
    info["rows"] = len(want)
    if len(by_rev) < gate.reviewers:
        return bad(f"검수자 {len(by_rev)}명 < config reviewers {gate.reviewers}명")
    rate = {
        name: round(sum(1 for r in rs if r["verdict"] != key_of[r["row_id"]]) / len(want), 6)
        for name, rs in sorted(by_rev.items())
    }
    info["error_rate"] = rate
    ok = all(v <= gate.max_error_rate for v in rate.values())
    info["status"] = "passed" if ok else "failed"
    info["passed"] = ok
    return Gate(info["status"], [], info)


def sheet_fields(d: Path) -> list[str]:
    """sheet.fields(타입 audit_sheet 의 checks) — sheet.json 키·counts 합 = 행 수 · rows 와 key 가 같은 row_id(같은 순서) · 양식의 row_id 가 rows 와 같고
    판정 칸이 빔 · rows·key 의 키가 닫힌 목록(시트 화면에 규칙 판정이 새지 않음) · 선언 밖 파일 없음."""
    d = Path(d)
    out: list[str] = []
    allowed = {
        "sheet.json",
        "rows",
        "key",
        "form",
        "manifest.json",
        "measures.json",
        "resolved_config.yaml",
        "logs",
    }
    stray = sorted(
        p.name for p in d.iterdir() if p.name not in allowed and not p.name.startswith(".")
    )
    if stray:
        out.append(f"선언 밖 파일 {stray[:3]}")
    try:
        head, rows, keys = read_sheet(d)
        form = (d / "form" / "judgments.tsv").read_text(encoding="utf-8")
    except (OSError, ValueError, UnicodeDecodeError) as e:
        return [*out, f"시트 파일을 읽지 못함 — {e}"]
    if not isinstance(head, Mapping) or sorted(head) != sorted(SHEET_HEADER_KEYS):
        return [*out, f"sheet.json 키가 {list(SHEET_HEADER_KEYS)} 와 다름"]
    counts = head.get("counts")
    if (
        not isinstance(counts, Mapping)
        or sorted(counts) != sorted(SHEET_COUNT_KEYS)
        or not all(type(counts[k]) is int and counts[k] >= 0 for k in SHEET_COUNT_KEYS)
    ):
        out.append(f"sheet.json counts 키가 {list(SHEET_COUNT_KEYS)}(0 이상 정수)와 다름")
    elif sum(counts.values()) != len(rows):
        out.append(f"counts 합 {sum(counts.values())} ≠ 행 수 {len(rows)}")
    if head.get("frame") not in ("interp_polarity", "rule_table"):
        out.append(f"frame {head.get('frame')!r} 이 틀 목록 밖")
    if head.get("model") is not None and not isinstance(head.get("model"), str):
        out.append("model 이 null 도 글도 아님")
    if any(not isinstance(r, Mapping) or sorted(r) != sorted(SHEET_ROW_KEYS) for r in rows):
        out.append(
            f"rows 의 키가 {list(SHEET_ROW_KEYS)} 와 다른 줄(규칙 판정이 시트 화면에 새면 안 됨)"
        )
    if any(not isinstance(k, Mapping) or sorted(k) != sorted(SHEET_KEY_KEYS) for k in keys):
        out.append(f"key 의 키가 {list(SHEET_KEY_KEYS)} 와 다른 줄")
    rid = [str(r.get("row_id")) for r in rows]
    if len(set(rid)) != len(rid):
        out.append("rows 의 row_id 가 겹침")
    if [str(k.get("row_id")) for k in keys] != rid:
        out.append("rows 와 key 의 row_id 가 같은 순서·같은 집합이 아님")
    trows, probs = _parse_template(form)
    out += [f"양식 {x}" for x in probs]
    if [t["row_id"] for t in trows] != rid:
        out.append("양식(form/judgments.tsv)의 row_id 가 rows 와 같은 순서·같은 집합이 아님")
    if any(t["verdict"] or t["error_kind"] or t["reviewer"] for t in trows):
        out.append("낸 양식에 이미 채워진 칸이 있음(빈 양식이어야 함)")
    return out


def _parse_template(text: str) -> tuple[list[dict[str, str]], list[str]]:
    lines = [ln for ln in text.split("\n") if ln != ""]
    if not lines or tuple(lines[0].split("\t")) != JUDGMENT_COLUMNS:
        return [], [f"머리 줄이 {list(JUDGMENT_COLUMNS)} 가 아님"]
    rows: list[dict[str, str]] = []
    probs: list[str] = []
    for i, ln in enumerate(lines[1:], 2):
        cells = ln.split("\t")
        if len(cells) != len(JUDGMENT_COLUMNS):
            probs.append(f"{i}행: 칸이 {len(cells)}개")
            continue
        rows.append(dict(zip(JUDGMENT_COLUMNS, cells, strict=True)))
    return rows, probs
