# SPDX-License-Identifier: Apache-2.0
"""실행 중 결정 장부 `recipes/<레시피>/ledger/decisions.jsonl`(spine.md §5.9). 쓰기는 `pmodel decide`, 검사는 로드마다 전수(v1 교훈).
id = 내용 파생 `R-<8 hex>`(순번 없음). 줄은 지우지 않고 정정은 supersedes 로. 장부가 틀리면 아무 결정도 쓰지 않는다."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .errors import ConfigError, Problem, ProblemsMixin

LEDGER = "ledger/decisions.jsonl"
KINDS = ("approve", "reject", "revoke", "accept_risk", "open_sealed", "gate_change")
REQUIRED = ("id", "date", "ts", "scope", "kind", "decision", "evidence", "approved_by", "refs")
KNOWN = (*REQUIRED, "supersedes")
#: 결정 종류마다 refs 에 있어야 할 키(설계 범위 — 효과를 내는 쪽이 읽는 키).
#: gate_change 는 게이트 하나(gate_id·gate_version)나 목록(gates: {게이트: 판}) 둘 중 하나 — 같은 단계 고정 게이트가 여럿이어도 결정은 하나.
REFS = {"approve": ("content_id",), "reject": ("content_id",), "revoke": ("content_id",), "accept_risk": ("content_ids", "actions"),
        "open_sealed": ("tier", "stage", "eval_suites", "preregistration"), "gate_change": ("gate_id", "gate_version")}
GATE_LIST_REFS = ("gates",)
#: 철회 차단의 네 경로(spine.md §5.5) — accept_risk 결정의 refs.actions 가 고르는 값.
GUARD_ACTIONS = ("resolve", "promote", "report", "serve")
_ID = re.compile(r"^R-[0-9a-f]{8}$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class DecisionError(ProblemsMixin, ConfigError):
    """결정 장부가 계약을 벗어났다(끝 코드 2, `decision_invalid`)."""


@dataclass(frozen=True)
class Decision:
    id: str
    date: str
    ts: str
    scope: str
    kind: str
    decision: str
    evidence: str
    approved_by: str
    refs: dict[str, Any] = field(default_factory=dict)
    supersedes: str | list[str] | None = None

    def as_dict(self) -> dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if k != "supersedes" or v is not None}


def derive_id(row: dict[str, Any]) -> str:
    body = {k: v for k, v in row.items() if k != "id"}
    canon = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return "R-" + hashlib.sha256(canon).hexdigest()[:8]


def _row_problems(row: Any) -> list[str]:
    if not isinstance(row, dict):
        return ["JSON 객체가 아님"]
    out = [f"필수 필드 없음·빈 값: {k}" for k in REQUIRED if row.get(k) in (None, "", [], {})]
    out += [f"모르는 필드: {k} (오타이거나 같은 뜻의 다른 이름)" for k in row if k not in KNOWN]
    if not _ID.match(str(row.get("id", ""))):
        out.append(f"id 형식이 R-<8 hex> 가 아님: {row.get('id')!r}")
    elif not out and derive_id(row) != row["id"]:
        out.append("id 가 내용에서 파생한 값과 다름 — 줄을 고치지 말고 supersedes 로 새 줄을 씀")
    refs = row.get("refs")
    out += [m for bad, m in [
        (row.get("kind") not in KINDS, f"kind {row.get('kind')!r} ∉ {{{', '.join(KINDS)}}}"),
        (row.get("scope") not in (None, "run"), f"scope 는 run 이어야 함(값 {row.get('scope')!r})"),
        (bool(row.get("date")) and not _DATE.match(str(row.get("date"))), f"date 는 YYYY-MM-DD (값 {row.get('date')!r})"),
        (refs is not None and not isinstance(refs, dict), "refs 는 객체")] if bad]
    if isinstance(refs, dict) and row.get("kind") in REFS:
        need = GATE_LIST_REFS if row["kind"] == "gate_change" and "gates" in refs else REFS[row["kind"]]
        out += [f"refs.{k} 없음(kind {row['kind']})" for k in need if refs.get(k) in (None, "", [])
                and not (k == "preregistration" and refs.get("tier") == "final_heldout")]   # final_heldout 은 번호 선택(D2-0146 ④)
        out += [f"refs 의 모르는 키 {k!r}(kind {row['kind']} 의 닫힌 목록)" for k in refs if k not in (*need, *(("stage",) if row["kind"] == "accept_risk" else ()))]
        g = refs.get("gates")
        if "gates" in refs and not (isinstance(g, dict) and g and all(isinstance(k, str) and isinstance(v, str) and v for k, v in g.items())):
            out.append(f"refs.gates 는 비지 않은 {{게이트 id: 판}} 표 (값 {g!r})")
        if row["kind"] == "accept_risk" and not set(refs.get("actions") or ()) <= set(GUARD_ACTIONS):
            out.append(f"refs.actions 는 {', '.join(GUARD_ACTIONS)} 중에서 (값 {refs.get('actions')!r})")
    return out


def _problems(path: Path, rows: list[tuple[int, Any]]) -> list[Problem]:
    msgs: list[tuple[int, str]] = []
    ids = [r.get("id") for _, r in rows if isinstance(r, dict)]
    for i, row in rows:
        msgs += [(i, m) for m in _row_problems(row)]
        if isinstance(row, dict):
            msgs += [(i, f"id 중복: {row['id']}")] if ids.count(row.get("id")) > 1 else []
            sup = row.get("supersedes")
            msgs += [(i, f"supersedes 가 없는 id 를 가리킴: {r}") for r in ([sup] if isinstance(sup, str) else sup or [])
                     if r not in ids]
    return [Problem("decision_invalid", m, f"{path}:{i}", "같은 명령") for i, m in msgs]


def _read(path: Path) -> list[tuple[int, Any]]:
    rows = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines() if path.is_file() else [], 1):
        try:
            rows += [(i, json.loads(line))] if line.strip() else []
        except json.JSONDecodeError as e:
            raise DecisionError([Problem("decision_invalid", f"JSON 이 깨짐 — {e}", f"{path}:{i}", "같은 명령")]) from e
    return rows


_LOADED: dict[Path, tuple[tuple[int, int, int], list[Decision]]] = {}    # 장부 경로 → (파일 상태, 검사를 통과한 결정) — 프로세스 수명 메모(SP-lineage)


def load(recipe_dir: Path) -> list[Decision]:
    """장부 전부(파일 순서). 하나라도 틀리면 DecisionError — 틀린 장부의 일부만 믿지 않는다.
    파일 상태(inode·크기·mtime)가 같으면 전수 검사를 다시 하지 않는다(status 한 번에 수천 번 불림). 틀린 장부는 메모하지 않아 매번 멈춘다."""
    path = Path(recipe_dir) / LEDGER
    try:
        st = os.stat(path)
        sig = (st.st_ino, st.st_size, st.st_mtime_ns)
    except OSError:
        sig = None
    if sig is not None and (hit := _LOADED.get(path)) is not None and hit[0] == sig:
        return list(hit[1])
    rows = _read(path)
    if probs := _problems(path, rows):
        raise DecisionError(probs)
    out = [Decision(**r) for _, r in rows]
    if sig is not None:
        _LOADED[path] = (sig, out)
    return list(out)


def superseded(ds: list[Decision] | None) -> set[str]:
    """다른 결정의 supersedes 로 대체된 결정 번호 — 현행 결정 = 이 집합에 없는 것(봉인 열기의 「함께 열기」 번호 대조가 씀)."""
    return {s for d in ds or () for s in ([d.supersedes] if isinstance(d.supersedes, str) else d.supersedes or [])}


def get(recipe_dir: Path, decision_id: str) -> Decision:
    if hit := [d for d in load(recipe_dir) if d.id == decision_id]:
        return hit[0]
    raise DecisionError([Problem("decision_invalid", f"결정 장부에 없다 — 결정 번호: {decision_id}", "명령 줄", "pmodel decide", "ref")])


def record(recipe_dir: Path, *, kind: str, decision: str, evidence: str, approved_by: str,
           refs: dict[str, Any], supersedes: str | list[str] | None = None) -> Decision:
    """새 결정 한 줄을 덧붙인다(잠금 아래 전수 검사 → 쓰기 → fsync). 같은 내용이 이미 있으면 멈춘다."""
    path = Path(recipe_dir) / LEDGER
    path.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(UTC)
    row: dict[str, Any] = {"date": now.strftime("%Y-%m-%d"), "ts": now.isoformat(timespec="microseconds"),
                           "scope": "run", "kind": kind, "decision": decision, "evidence": evidence,
                           "approved_by": approved_by, "refs": dict(refs), **({} if supersedes is None else {"supersedes": supersedes})}
    row = {"id": derive_id(row), **row}
    with open(path, "a", encoding="utf-8") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        rows = _read(path)
        if probs := _problems(path, [*rows, (len(rows) + 1, row)]):
            raise DecisionError(probs)
        fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    return Decision(**row)
