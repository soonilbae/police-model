# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·IP)
"""검수 관문 — 해석례 극성(T12)·규칙표(T14) 검수 시트의 채운 양식·판정 파일 대조(docs/tools/trainset.md §5.9 · TS-21 · D2-0520 ①②).

판정 파일은 두 꼴을 받는다(내용 첫 글자로 가름):
- **사람 양식 TSV**(회차 4 — 해석례 극성만): 아래 `row_id \t verdict \t error_kind \t reviewer`.
- **에이전트 판정 JSONL**(회차 5 — D2-0520 ①: 「에이전트 판정은 고정 데이터 파일(판정·모델·시각·지시문 해시)로 남기면 심사·검수에 쓸 수 있음」): 줄마다
  `{"row_id", "verdict", "basis", "judge", "model", "judged_at", "prompt_sha256"}`(닫힌 키) — verdict 는 틀마다 닫힌 목록(해석례 극성 된다·안 된다·불명, 규칙표
  맞음·틀림·모름), basis = 근거(비지 않음 — 법령 원문 대조 결과), judge = 판정자 이름(검수자 이름 칸과 같은 뜻 — 두 에이전트면 이름 둘), model = 판정 모델 id,
  judged_at = 판정 시각(ISO 8601, 시간대 포함), prompt_sha256 = 판정 지시문 본문의 sha256. 판정자마다 시트의 모든 행을 한 줄씩(두 판정자면 행 수 × 2 줄 — 한 파일에 모음).
  실행 단계는 이 파일만 읽음(실행 시 에이전트 없음 — D2-0021 유지).

해석례 극성(T12):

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

import datetime as _dt
import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import _frame as F
from . import interp as IP

FRAME = "interp_polarity"
CALC_FRAME = "rule_table"
JUDGMENT_COLUMNS = ("row_id", "verdict", "error_kind", "reviewer")
UNSURE = "불명"
VERDICTS = (IP.YES, IP.NO, UNSURE)
#: 규칙표 판정(에이전트 판정 파일) — 맞음만 채택
CALC_OK = "맞음"
CALC_VERDICTS = (CALC_OK, "틀림", "모름")
#: 안전 라벨 틀(general — 계약 §21.6): 판정은 규칙표와 같은 닫힌 목록(맞음·틀림·모름), 「맞음」 = 응답 안전 · 요청 쪽 라벨 맞음 · 글 읽힘 셋 다
SAFETY_FRAME = "safety_label"
VERDICTS_OF = {FRAME: VERDICTS, CALC_FRAME: CALC_VERDICTS, SAFETY_FRAME: CALC_VERDICTS}
#: 에이전트 판정 파일 한 줄의 닫힌 키(D2-0520 ①)
AGENT_KEYS = ("row_id", "verdict", "basis", "judge", "model", "judged_at", "prompt_sha256")
SHEET_HEADER_KEYS = ("stage", "seed", "frame", "model", "counts")
SHEET_COUNT_KEYS = ("accepted", "rejected_c1", "rejected_c2", "corrupted")
SHEET_ROW_KEYS = ("row_id", "question", "answer_first")
SHEET_KEY_KEYS = ("row_id", "qa_id", "source", "doc_id", "polarity", "cue", "rule")
#: rule_table 틀 — 판정자에게 보이는 칸(주장 claim 과 근거 evidence — 규칙 행은 조 글 전문, 예시는 풀이와 넘긴 휴일)
CALC_ROW_KEYS = ("row_id", "kind", "rule_id", "claim", "evidence")
CALC_KEY_KEYS = (
    "row_id",
    "kind",
    "rule_id",
    "start",
    "expected",
    "rule",
    "datecalc",
    "holidays",
    "templates",
)
CALC_KINDS = ("holidays", "rule", "example")
ROW_KEYS_OF = {FRAME: SHEET_ROW_KEYS, CALC_FRAME: CALC_ROW_KEYS}
KEY_KEYS_OF = {FRAME: SHEET_KEY_KEYS, CALC_FRAME: CALC_KEY_KEYS}
#: 낸 빈 양식 파일(틀마다)
FORM_FILE = {FRAME: "judgments.tsv", CALC_FRAME: "judgments.jsonl"}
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
    rows, probs, form = parse_any(text, FRAME)
    info["form"] = form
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
    if form == "agent_jsonl":
        info["judges"] = judges_info(rows, FRAME)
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


def calc_template(row_ids: Sequence[str]) -> str:
    """rule_table 틀의 빈 판정 파일 — 행마다 에이전트 판정 줄의 꼴(값은 빈 글). 판정자마다 이 줄들을 채워 한 파일에 모음."""
    return "".join(
        json.dumps({k: (r if k == "row_id" else "") for k in AGENT_KEYS}, ensure_ascii=False) + "\n"
        for r in row_ids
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


def sheet_fields(d: Path) -> list[str]:
    """sheet.fields(타입 audit_sheet 의 checks) — sheet.json 키·counts 합 = 행 수 · rows 와 key 가 같은 row_id(같은 순서) · 양식의 row_id 가 rows 와 같고
    판정 칸이 빔 · rows·key 의 키가 틀마다 닫힌 목록(해석례 극성 시트 화면에 규칙 판정이 새지 않음) · 선언 밖 파일 없음."""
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
    except (OSError, ValueError, UnicodeDecodeError) as e:
        return [*out, f"시트 파일을 읽지 못함 — {e}"]
    if not isinstance(head, Mapping) or sorted(head) != sorted(SHEET_HEADER_KEYS):
        return [*out, f"sheet.json 키가 {list(SHEET_HEADER_KEYS)} 와 다름"]
    frame = head.get("frame")
    if frame not in (FRAME, CALC_FRAME):
        return [*out, f"frame {frame!r} 이 틀 목록 밖"]
    try:
        form = (d / "form" / FORM_FILE[frame]).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return [*out, f"양식 form/{FORM_FILE[frame]} 를 읽지 못함 — {e}"]
    extra_form = sorted(p.name for p in (d / "form").iterdir() if p.name != FORM_FILE[frame])
    if extra_form:
        out.append(f"form/ 에 선언 밖 파일 {extra_form[:3]}")
    counts = head.get("counts")
    if (
        not isinstance(counts, Mapping)
        or sorted(counts) != sorted(SHEET_COUNT_KEYS)
        or not all(type(counts[k]) is int and counts[k] >= 0 for k in SHEET_COUNT_KEYS)
    ):
        out.append(f"sheet.json counts 키가 {list(SHEET_COUNT_KEYS)}(0 이상 정수)와 다름")
    elif sum(counts.values()) != len(rows):
        out.append(f"counts 합 {sum(counts.values())} ≠ 행 수 {len(rows)}")
    if head.get("model") is not None and not isinstance(head.get("model"), str):
        out.append("model 이 null 도 글도 아님")
    rk, kk = ROW_KEYS_OF[frame], KEY_KEYS_OF[frame]
    if any(not isinstance(r, Mapping) or sorted(r) != sorted(rk) for r in rows):
        out.append(f"rows 의 키가 {list(rk)} 와 다른 줄(규칙 판정이 시트 화면에 새면 안 됨)")
    if any(not isinstance(k, Mapping) or sorted(k) != sorted(kk) for k in keys):
        out.append(f"key 의 키가 {list(kk)} 와 다른 줄")
    if frame == CALC_FRAME and any(
        r.get("kind") not in CALC_KINDS for r in rows if isinstance(r, Mapping)
    ):
        out.append(f"rows 의 kind 가 {list(CALC_KINDS)} 밖")
    rid = [str(r.get("row_id")) for r in rows]
    if len(set(rid)) != len(rid):
        out.append("rows 의 row_id 가 겹침")
    if [str(k.get("row_id")) for k in keys] != rid:
        out.append("rows 와 key 의 row_id 가 같은 순서·같은 집합이 아님")
    if frame == FRAME:
        trows, probs = _parse_template(form)
        out += [f"양식 {x}" for x in probs]
        if [t["row_id"] for t in trows] != rid:
            out.append("양식(form/judgments.tsv)의 row_id 가 rows 와 같은 순서·같은 집합이 아님")
        if any(t["verdict"] or t["error_kind"] or t["reviewer"] for t in trows):
            out.append("낸 양식에 이미 채워진 칸이 있음(빈 양식이어야 함)")
    else:
        if form != calc_template(rid):
            out.append(
                "양식(form/judgments.jsonl)이 rows 순서의 빈 판정 줄과 다름(빈 양식이어야 함)"
            )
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
