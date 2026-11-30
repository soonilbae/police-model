# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, E501 — 모듈 한 글자 별칭(F·IP); 원본 줄 그대로
"""trainset `review.py` 의 규칙표 관문 함수 `calc_gate` 와 그 부품 **기계 사본**(docs/tools/eval.md §21.3.2 ⑥ — 규칙 채택은 trainset 과 같은 판정 파일·같은 관문 함수).

아래 이름의 소스는 `tools/trainset/src/pmodel_trainset/review.py` 의 같은 이름 정의와 글자 하나 다르지 않다(시험
`tests/test_eval_heldsuite.py::test_trainset_copies_identical` 이 대조). 원본이 쓰는 trainset 공용 틀 `_frame`(F)·해석례 모듈(IP)의
네 이름(Finding·Input·read_json·iter_shards)과 두 상수(YES·NO)만 아래 받침으로 둔다 — 같은 뜻(Finding 은 eval 의 같은 꼴 세 칸).
사본 이름: FRAME · CALC_FRAME · JUDGMENT_COLUMNS · UNSURE · VERDICTS · CALC_OK · CALC_VERDICTS · SAFETY_FRAME · VERDICTS_OF · AGENT_KEYS · ITEM · _HEX64 · Gate · parse_judgments · parse_agent · parse_any · judges_info · _read_form · _coverage · read_sheet · calc_gate.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from .runtime import Finding, iter_jsonl_zst


@dataclass(frozen=True)
class Input:
    """관문이 읽는 입력 시트 — content_id·폴더(trainset `_frame.Input` 의 두 칸)."""

    content_id: str
    dir: Path


def _read_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _iter_shards(dir_: Path) -> Iterator[dict[str, Any]]:
    for p in sorted(Path(dir_).glob("shard_*.jsonl.zst")):
        yield from iter_jsonl_zst(p)


F = SimpleNamespace(Finding=Finding, Input=Input, read_json=_read_json, iter_shards=_iter_shards)
IP = SimpleNamespace(YES="된다", NO="안 된다")

FRAME = "interp_polarity"


CALC_FRAME = "rule_table"


JUDGMENT_COLUMNS = ("row_id", "verdict", "error_kind", "reviewer")


UNSURE = "불명"


VERDICTS = (IP.YES, IP.NO, UNSURE)


CALC_OK = "맞음"


CALC_VERDICTS = (CALC_OK, "틀림", "모름")


SAFETY_FRAME = "safety_label"


VERDICTS_OF = {FRAME: VERDICTS, CALC_FRAME: CALC_VERDICTS, SAFETY_FRAME: CALC_VERDICTS}


AGENT_KEYS = ("row_id", "verdict", "basis", "judge", "model", "judged_at", "prompt_sha256")


ITEM = "inputs.review_passed"


_HEX64 = re.compile(r"^[0-9a-f]{64}$")


@dataclass
class Gate:
    """관문 결과 — status ∈ {passed, pending, failed}. findings 가 있으면 시작 전 거부(review_mismatch)."""

    status: str
    findings: list[F.Finding] = field(default_factory=list)
    info: dict[str, Any] = field(default_factory=dict)
    #: 단위(T14 규칙 id) → 상태(passed·failed) — 단위별로 가르는 관문만. 비면 과제 전체가 status 하나
    units: dict[str, str] = field(default_factory=dict)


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


def parse_agent(text: str, frame: str) -> tuple[list[dict[str, str]], list[str]]:
    """에이전트 판정 JSONL → (줄 목록 — reviewer 칸 = judge, 꼴 문제). 빈 줄은 건너뜀."""
    rows: list[dict[str, str]] = []
    probs: list[str] = []
    allowed = VERDICTS_OF[frame]
    for i, ln in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        if not ln.strip():
            continue
        try:
            o = json.loads(ln)
        except ValueError as e:
            probs.append(f"{i}행: JSON 이 아님 — {e}")
            continue
        if not isinstance(o, dict) or sorted(o) != sorted(AGENT_KEYS):
            probs.append(f"{i}행: 키가 {list(AGENT_KEYS)} 와 다름")
            continue
        if not all(isinstance(o[k], str) for k in AGENT_KEYS):
            probs.append(f"{i}행: 값이 모두 글이어야 함")
            continue
        if o["verdict"] not in allowed:
            probs.append(f"{i}행: verdict {o['verdict']!r} — {list(allowed)} 가운데 하나")
        for k in ("basis", "judge", "model"):
            if not o[k].strip():
                probs.append(f"{i}행: {k} 가 비었음")
        try:
            t = _dt.datetime.fromisoformat(o["judged_at"])
            if t.tzinfo is None:
                probs.append(f"{i}행: judged_at 에 시간대가 없음")
        except ValueError:
            probs.append(f"{i}행: judged_at {o['judged_at']!r} 이 ISO 8601 시각이 아님")
        if not _HEX64.match(o["prompt_sha256"]):
            probs.append(f"{i}행: prompt_sha256 이 64자 소문자 16진이 아님")
        rows.append({**o, "reviewer": o["judge"].strip()})
    if not rows and not probs:
        probs.append("판정 줄이 없음")
    return rows, probs


def parse_any(text: str, frame: str) -> tuple[list[dict[str, str]], list[str], str]:
    """판정 파일 → (줄, 꼴 문제, 꼴 이름 agent_jsonl|human_tsv). 첫 글자가 「{」 면 에이전트 판정 JSONL, 아니면 사람 양식 TSV(해석례 극성만)."""
    first = next((ln.strip() for ln in text.split("\n") if ln.strip()), "")
    if first.startswith("{"):
        rows, probs = parse_agent(text, frame)
        return rows, probs, "agent_jsonl"
    if frame != FRAME:
        return (
            [],
            [f"{frame} 틀의 판정 파일은 에이전트 판정 JSONL(줄마다 {list(AGENT_KEYS)})만 받습니다"],
            "human_tsv",
        )
    rows, probs = parse_judgments(text)
    return rows, probs, "human_tsv"


def judges_info(rows: list[dict[str, str]], frame: str) -> dict[str, Any]:
    """판정자마다 {lines, verdicts{판정: 수}, model[], prompt_sha256[], judged_at{min, max}} — 에이전트 판정 기록(measure)."""
    out: dict[str, Any] = {}
    for name in sorted({r["reviewer"] for r in rows}):
        rs = [r for r in rows if r["reviewer"] == name]
        v = Counter(r["verdict"] for r in rs)
        x: dict[str, Any] = {
            "lines": len(rs),
            "verdicts": {k: int(v.get(k, 0)) for k in VERDICTS_OF[frame]},
        }
        if "model" in rs[0]:
            ts = sorted(r["judged_at"] for r in rs)
            x |= {
                "model": sorted({r["model"] for r in rs}),
                "prompt_sha256": sorted({r["prompt_sha256"] for r in rs}),
                "judged_at": {"min": ts[0], "max": ts[-1]},
            }
        out[name] = x
    return out


def _read_form(gate: Any, cwd: Path | None) -> tuple[bytes | None, str | None]:
    path = Path(gate.filled_path)
    path = path if path.is_absolute() else (cwd or Path.cwd()) / path
    try:
        return path.read_bytes(), None
    except OSError as e:
        return None, f"검수 양식·판정 파일({gate.filled_path})을 읽지 못합니다 — {e}"


def _coverage(rows: list[dict[str, str]], want: list[str]) -> str | None:
    by_rev: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        by_rev[r["reviewer"]].append(r["row_id"])
    for name, ids in sorted(by_rev.items()):
        dup = sorted(k for k, n in Counter(ids).items() if n > 1)
        if dup or set(ids) != set(want):
            miss = sorted(set(want) - set(ids))
            extra = sorted(set(ids) - set(want))
            return f"검수자(판정자) {name} 의 행 집합이 시트와 다릅니다(빠진 행 {len(miss)} · 시트에 없는 행 {len(extra)} · 겹친 행 {len(dup)}) — {(miss + extra + dup)[:3]}"
    return None


def read_sheet(d: Path) -> tuple[Any, list[dict[str, Any]], list[dict[str, Any]]]:
    return (
        F.read_json(d / "sheet.json"),
        list(F.iter_shards(d / "rows")),
        list(F.iter_shards(d / "key")),
    )


def calc_gate(rc: Any, sheet: F.Input | None, *, cwd: Path | None = None) -> Gate:
    """config `trainset.rule_calc`(RuleCalc) + 입력 시트(calc_sheet — rule_table 틀) → 관문 결과(D2-0520 ①②).
    채택 규칙 = 공휴일 표 행이 모두 「맞음」이고, 그 규칙의 규칙 행·풀이 예시 행이 판정자 **모두에게** 「맞음」인 규칙(계약 「틀림 0」을 규칙 단위로 — 한 행이라도
    틀림·모름이면 그 규칙 과제 전부 보류 review_failed). 채택이 하나라도 있으면 passed(채택 규칙만 냄), 없으면 failed."""
    from . import calctasks as CT  # noqa: PLC0415 — calctasks 가 무거운 표를 읽음
    from . import datecalc as DC  # noqa: PLC0415
    from . import holidays as HD  # noqa: PLC0415
    from . import rules_calc as RC  # noqa: PLC0415

    info: dict[str, Any] = {
        "status": "pending",
        "sheet": sheet.content_id.split(":")[-1][:12] if sheet is not None else None,
        "rule": RC.RULE_VERSION,
        "datecalc": DC.DATECALC_VERSION,
        "holidays": HD.HOLIDAYS_VERSION,
        "reviewers_required": rc.reviewers,
        "reviewers": None,
        "rows": None,
        "rules_adopted": None,
        "rules_rejected": None,
    }

    def bad(msg: str) -> Gate:
        return Gate("mismatch", [F.Finding(ITEM, "review_mismatch", msg)], info)

    if rc.filled_path is None and rc.filled_sha256 is None:
        info["why"] = "판정 파일이 아직 없음(config rule_calc.filled_path·filled_sha256 이 null)"
        return Gate("pending", [], info)
    if rc.filled_path is None or rc.filled_sha256 is None:
        return bad(
            "config 의 판정 파일 경로(rule_calc.filled_path)와 sha256(filled_sha256)은 함께 적어야 합니다"
        )
    if rc.reviewers is None:
        return bad(
            "판정 파일을 적었는데 config rule_calc.reviewers(판정자 수 — 추천 2)가 비었습니다"
        )
    if sheet is None:
        return bad(
            f"판정 파일({rc.filled_path})을 적었는데 입력 검수 시트(calc_sheet)가 없습니다 — 판정한 시트를 레시피 run 의 consumes.calc_sheet 에 둡니다"
        )
    raw, err = _read_form(rc, cwd)
    if raw is None:
        return bad(str(err))
    got = hashlib.sha256(raw).hexdigest()
    if got != rc.filled_sha256:
        return bad(
            f"판정 파일({rc.filled_path})의 sha256 {got[:12]} ≠ config filled_sha256 {rc.filled_sha256[:12]} — 파일이 맞다면 config 의 sha 를 고칩니다"
        )
    try:
        head, srows, keys = read_sheet(sheet.dir)
    except (OSError, ValueError) as e:
        return bad(f"입력 시트({info['sheet']})를 읽지 못합니다 — {e}")
    if not isinstance(head, Mapping) or head.get("frame") != CALC_FRAME:
        return bad(f"입력 시트({info['sheet']})의 틀이 {CALC_FRAME} 가 아닙니다")
    vers = sorted(
        {
            (
                str(k.get("rule")),
                str(k.get("datecalc")),
                str(k.get("holidays")),
                str(k.get("templates")),
            )
            for k in keys
        }
    )
    now = (RC.RULE_VERSION, DC.DATECALC_VERSION, HD.HOLIDAYS_VERSION, RC.TEMPLATE_VERSION)
    if vers != [now]:
        return bad(
            f"입력 시트({info['sheet']})를 지은 판 {vers} ≠ 이 도구의 {list(now)} — 지금 판으로 시트를 다시 뽑아 판정을 다시 받습니다"
        )
    stale = [
        str(k["row_id"])
        for k in keys
        if CT.expected_of(str(k.get("kind")), str(k.get("rule_id")), k.get("start"))
        != k.get("expected")
    ]
    if stale:
        return bad(
            f"입력 시트({info['sheet']})의 행 {len(stale)} 개가 지금 규칙표·계산기·공휴일 표로 다시 계산한 값과 다릅니다(판을 올리지 않고 표를 고침) — {stale[:3]}"
        )
    want = [str(r["row_id"]) for r in srows]
    if not want:
        return bad(f"입력 시트({info['sheet']})에 행이 없습니다")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        return bad(f"판정 파일이 UTF-8 이 아닙니다 — {e}")
    rows, probs, form = parse_any(text, CALC_FRAME)
    info["form"] = form
    if probs:
        return bad(f"판정 파일 꼴: {'; '.join(probs[:3])}")
    why = _coverage(rows, want)
    if why:
        return bad(why)
    judges = sorted({r["reviewer"] for r in rows})
    info["reviewers"] = len(judges)
    info["rows"] = len(want)
    info["judges"] = judges_info(rows, CALC_FRAME)
    if len(judges) < rc.reviewers:
        return bad(f"판정자 {len(judges)}명 < config rule_calc.reviewers {rc.reviewers}명")
    kind_of = {str(k["row_id"]): (str(k["kind"]), str(k["rule_id"])) for k in keys}
    not_ok: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        if r["verdict"] != CALC_OK:
            kind, rid = kind_of[r["row_id"]]
            not_ok["holidays" if kind == "holidays" else rid].append(r["row_id"])
    rules = sorted({rid for kind, rid in kind_of.values() if kind == "rule"})
    hol_ok = "holidays" not in not_ok
    adopted = [rid for rid in rules if hol_ok and rid not in not_ok]
    units = {rid: ("passed" if rid in adopted else "failed") for rid in rules}
    info["rules_adopted"] = adopted
    info["rules_rejected"] = {
        rid: sorted(set(not_ok.get(rid, []))) or ["holidays"] for rid in rules if rid not in adopted
    }
    info["holidays_ok"] = hol_ok
    info["status"] = "passed" if adopted else "failed"
    info["passed"] = bool(adopted)
    if not hol_ok:
        info["why"] = f"공휴일 표 행이 「맞음」이 아님 — {sorted(set(not_ok['holidays']))[:4]}"
    return Gate(info["status"], [], info, units)
