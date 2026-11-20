# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 두 글자 별칭(FQ·ST)
"""두 에이전트 판정 파일 공용 함수 — 봉투·맞물림·글 누출·열람 장부(docs/tools/eval.md §24.4~§24.6).

봉투(`row_id·judge·model·session·judged_at·prompt_sha256·verdict·basis`)와 맞물림 검사·글 누출 검사는 판정 꼴과 무관한 공용 부분이다
(§24.4.6 — 생성 갈래 판정 꼴 gv-review-1 이 같은 함수를 쓸 자리). 꼴별 줄 검사(`fq-review-1`)는 fq_line_problems.
판정은 고정 파일로만 들어온다(D2-0520 — 실행 시점 에이전트 없음). 이 모듈은 읽기·판정만 하고 쓰지 않는다.
"""

from __future__ import annotations

import contextlib
import datetime as _dt
import json
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import finalqc as FQ

ENVELOPE = ("row_id", "judge", "model", "session", "judged_at", "prompt_sha256", "verdict", "basis")
FQ_KEYS = (*ENVELOPE, "blind", "gold_ok", "checks", "codes")
VERDICTS = ("pass", "fail")
EVENTS: dict[str, tuple[str, ...]] = {
    "open_rows": ("session", "judge", "model", "at", "rows"),
    "commit_blind": ("session", "at", "blind_sha256"),
    "open_key": ("session", "at", "rows"),
    "close_session": ("session", "at", "judged"),
    "close_round": ("judge", "at"),
}


def parse_jsonl(raw: bytes, label: str) -> tuple[list[dict[str, Any]], list[str]]:
    out: list[dict[str, Any]] = []
    probs: list[str] = []
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        return [], [f"{label}: UTF-8 이 아님 — {e}"]
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            x = json.loads(line)
        except ValueError as e:
            probs.append(f"{label} {n}줄: JSON 이 아님 — {e}")
            continue
        if not isinstance(x, dict):
            probs.append(f"{label} {n}줄: 객체가 아님")
            continue
        out.append(x)
    return out, probs


# ═══════════════════════════ 봉투·맞물림(공용) ═══════════════════════════


def envelope_problems(
    lines: Sequence[Mapping[str, Any]],
    *,
    row_ids: Sequence[str],
    judges: Sequence[str],
    prompt_sha256: str | None,
) -> list[str]:
    """판정자 수·이름 · 판정자마다 행 집합 = 시트 · (판정자, 행) 한 줄 · 판정자마다 모델 하나·두 모델 다름 · 한 세션 한 판정자 ·
    prompt_sha256 = 지시문 사본 sha · verdict 닫힌 값."""
    probs: list[str] = []
    want = set(row_ids)
    by_judge: dict[str, list[str]] = {}
    models: dict[str, set[str]] = {}
    sess_judge: dict[str, set[str]] = {}
    seen: Counter[tuple[str, str]] = Counter()
    for x in lines:
        j, rid = str(x.get("judge")), str(x.get("row_id"))
        by_judge.setdefault(j, []).append(rid)
        models.setdefault(j, set()).add(str(x.get("model")))
        sess_judge.setdefault(str(x.get("session")), set()).add(j)
        seen[(j, rid)] += 1
        if x.get("verdict") not in VERDICTS:
            probs.append(f"{rid}: verdict {x.get('verdict')!r} 가 닫힌 값(pass·fail)이 아님")
        if prompt_sha256 is not None and x.get("prompt_sha256") != prompt_sha256:
            probs.append(f"{rid}({j}): prompt_sha256 이 지시문 사본의 sha256 과 다름")
    if sorted(by_judge) != sorted(judges):
        probs.append(f"판정자 {sorted(by_judge)} ≠ 기대 {sorted(judges)}(판정자 수 {len(judges)})")
    for j, rids in sorted(by_judge.items()):
        got = set(rids)
        if got != want:
            probs.append(
                f"판정자 {j} 의 행 집합이 시트와 다름 — 빠진 {len(want - got)} · 시트 밖 {len(got - want)}"
            )
        if len(models.get(j, ())) != 1:
            probs.append(f"판정자 {j} 의 모델이 하나가 아님 {sorted(models.get(j, ()))}")
    dup = [k for k, v in seen.items() if v > 1]
    if dup:
        probs.append(f"(판정자, 행) 이 두 번 이상인 줄 {len(dup)}(예 {dup[0][1]})")
    ms = [next(iter(v)) for j, v in sorted(models.items()) if len(v) == 1]
    if len(ms) == len(models) and len(set(ms)) != len(ms):
        probs.append(f"두 판정자의 모델이 같음 {ms[0]!r} — 판정자마다 다른 모델이어야 함")
    cross = sorted(s for s, js in sess_judge.items() if len(js) > 1)
    if cross:
        probs.append(f"한 세션이 두 판정자에 걸침 {cross[:3]}")
    return probs


# ═══════════════════════════ 꼴별 줄(fq-review-1) ═══════════════════════════


def fq_line_problems(x: Mapping[str, Any], row: Mapping[str, Any], r: FQ.Rule) -> list[str]:
    """줄 열쇠·닫힌 이름·결정적 일관성(§24.4.2) — 문제 문구(행 id 만, 글 없음). basis 는 basis_problems(글 검사 쪽)."""
    rid = str(x.get("row_id"))
    if set(x) != set(FQ_KEYS):
        return [
            f"{rid}: 줄 열쇠가 fq-review-1 과 다름 — 빠진 {sorted(set(FQ_KEYS) - set(x))} · 밖 {sorted(set(x) - set(FQ_KEYS))}"
        ]
    probs: list[str] = []
    fam = r.families.get(str(row.get("family")))
    if fam is None:
        return [f"{rid}: 행 꼴 {row.get('family')!r} 를 규칙이 모름"]
    blind = x.get("blind")
    if fam["blind"] is None:
        if blind is not None:
            probs.append(f"{rid}: 규칙 행의 blind 는 null")
    elif blind not in fam["blind"]:
        probs.append(
            f"{rid}: blind {blind!r} 가 {row.get('family')} 꼴의 값({', '.join(fam['blind'])})이 아님"
        )
    gold_ok = x.get("gold_ok")
    if not isinstance(gold_ok, bool):
        probs.append(f"{rid}: gold_ok 가 참·거짓이 아님")
    checks = x.get("checks")
    applicable = list(row.get("checks") or [])
    if not isinstance(checks, dict):
        probs.append(f"{rid}: checks 가 객체가 아님")
        checks = {}
    unknown = sorted(set(checks) - set(r.check_names))
    if unknown:
        probs.append(f"{rid}: 모르는 점검 항목 {unknown}")
    for c in applicable:
        if not isinstance(checks.get(c), bool):
            probs.append(f"{rid}: 해당 점검 {c} 가 참·거짓이 아님(해당 항목은 null 금지)")
    for c, v in checks.items():
        if c not in applicable and v is not None:
            probs.append(f"{rid}: 해당 없는 점검 {c} 는 null")
    codes = x.get("codes")
    fail_codes, pass_codes = set(r.codes("fail")), set(r.codes("pass"))
    if not isinstance(codes, list) or not all(isinstance(c, str) for c in codes):
        probs.append(f"{rid}: codes 가 글 목록이 아님")
        codes = []
    bad = sorted(set(codes) - fail_codes - pass_codes)
    if bad:
        probs.append(f"{rid}: 닫힌 목록 밖 사유 코드 {bad}")
    verdict = x.get("verdict")
    all_ok = gold_ok is True and all(checks.get(c) is True for c in applicable)
    if verdict == "pass" and not all_ok:
        probs.append(f"{rid}: verdict = pass 인데 gold_ok·해당 점검이 모두 참이 아님")
    if verdict == "fail" and all_ok:
        probs.append(f"{rid}: verdict = fail 인데 gold_ok·해당 점검이 모두 참")
    if verdict == "fail" and not (set(codes) & fail_codes):
        probs.append(f"{rid}: fail 인데 결함 사유 코드가 없음")
    if verdict == "pass" and set(codes) - pass_codes:
        probs.append(f"{rid}: pass 에는 self_error 만 허용")
    if blind == "match" and gold_ok is False and not (set(codes) - {"gold_wrong"}) & fail_codes:
        probs.append(f"{rid}: 정답 모르고 맞혔는데 gold_ok = false — 점검 결함 코드가 있어야 함")
    for k in ("judge", "model", "session", "judged_at", "prompt_sha256"):
        if not isinstance(x.get(k), str) or not x.get(k):
            probs.append(f"{rid}: {k} 가 비지 않은 글이 아님")
    if x.get("judge") not in r.judges:
        probs.append(f"{rid}: judge {x.get('judge')!r} 가 {r.judges} 밖")
    return probs


def basis_problems(x: Mapping[str, Any], r: FQ.Rule, *, sealed: bool) -> list[str]:
    """review.no_item_text 의 근거 칸 규칙 — 봉인 범위 = null(코드만), 그 밖 = 200자 이하 글 또는 null."""
    rid, basis = str(x.get("row_id")), x.get("basis")
    if sealed:
        return [] if basis is None else [f"판정 파일 {rid} 줄의 basis(봉인 범위는 null)"]
    if basis is not None and (
        not isinstance(basis, str) or len(basis) > int(r.doc["basis_max_chars"])
    ):
        return [f"판정 파일 {rid} 줄의 basis({r.doc['basis_max_chars']}자 넘음)"]
    return []


# ═══════════════════════════ 글 누출(review.no_item_text — §24.6 ①) ═══════════════════════════


def window_set(strings: Iterable[str], w: int) -> set[int]:
    """시트 글의 정규화 창(프로세스 안 해시 — 판정만, 저장하지 않음)."""
    return {hash(x) for s in strings for x in FQ.windows(s, w)}


def _hit(s: str, wins: set[int], w: int) -> bool:
    return any(hash(x) in wins for x in FQ.windows(s, w))


def text_hits(name: str, raw: bytes, wins: set[int], w: int) -> list[str]:
    """파일 한 개 — 시트 글과 정규화 20자 이상 연속 일치가 있는 줄 번호(「<파일> <n>줄」). JSON 줄은 값(이스케이프 푼 글)까지 봄."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("utf-8", "replace")
    out: list[str] = []
    for n, line in enumerate(text.splitlines(), 1):
        cands = [line]
        with contextlib.suppress(ValueError):
            cands += list(FQ.strings_of(json.loads(line)))
        if any(_hit(c, wins, w) for c in cands):
            out.append(f"{name} {n}줄")
    if not out and _hit(text, wins, w):
        out.append(f"{name} 여러 줄에 걸침")
    return out


# ═══════════════════════════ 열람 장부(inputs.access_ledger — §24.5) ═══════════════════════════


def _when(v: Any) -> _dt.datetime | None:
    if not isinstance(v, str):
        return None
    try:
        t = _dt.datetime.fromisoformat(v)
    except ValueError:
        return None
    return t if t.tzinfo is not None else t.replace(tzinfo=_dt.UTC)


@dataclass
class Ledger:
    problems: list[str] = field(default_factory=list)
    events: int = 0
    sessions: int = 0
    rounds_closed: int = 0


def access_check(
    events: Sequence[Mapping[str, Any]],
    lines: Sequence[Mapping[str, Any]],
    *,
    row_order: Sequence[str],
    sealed: bool,
) -> Ledger:
    """세션마다 open_rows < commit_blind < open_key ≤ close_session(시각 순), 판정 줄 행이 그 세션 두 범위 안, 판정 줄 세션 ⊆ 장부 세션,
    장부 세션의 판정자·모델 = 판정 줄, close_session.judged = 그 세션 판정 줄 수, 봉인 범위는 판정자마다 close_round 하나와 그 뒤 사건 없음."""
    lg = Ledger(events=len(events))
    pos = {rid: i for i, rid in enumerate(row_order)}
    by_sess: dict[str, dict[str, list[Mapping[str, Any]]]] = {}
    rounds: dict[str, list[_dt.datetime]] = {}
    times: list[tuple[str, _dt.datetime]] = []  # (세션, 시각) — close_round 뒤 사건 판정용
    for i, e in enumerate(events, 1):
        ev = e.get("event")
        keys = EVENTS.get(str(ev))
        if keys is None:
            lg.problems.append(f"장부 {i}번 사건: 모르는 event {ev!r}")
            continue
        if set(e) != {"event", *keys}:
            lg.problems.append(f"장부 {i}번 사건({ev}): 칸이 {sorted(keys)} 와 다름")
            continue
        t = _when(e.get("at"))
        if t is None:
            lg.problems.append(f"장부 {i}번 사건({ev}): at 이 ISO 시각이 아님")
            continue
        if ev == "close_round":
            rounds.setdefault(str(e["judge"]), []).append(t)
            continue
        s = str(e["session"])
        by_sess.setdefault(s, {}).setdefault(str(ev), []).append(e)
        times.append((s, t))
    lg.sessions = len(by_sess)
    lg.rounds_closed = sum(len(v) for v in rounds.values())
    sess_lines: dict[str, list[Mapping[str, Any]]] = {}
    for x in lines:
        sess_lines.setdefault(str(x.get("session")), []).append(x)
    missing = sorted(set(sess_lines) - set(by_sess))
    if missing:
        lg.problems.append(f"판정 줄의 세션 {missing[:3]} 이 열람 장부에 없음")
    sess_judge: dict[str, str] = {}
    for s, evs in sorted(by_sess.items()):
        one = {}
        for k in ("open_rows", "commit_blind", "open_key", "close_session"):
            got = evs.get(k) or []
            if len(got) != 1:
                lg.problems.append(f"세션 {s}: {k} 사건이 {len(got)} 개(정확히 하나)")
            else:
                one[k] = got[0]
        if len(one) != 4:
            continue
        ts = [
            _when(one[k]["at"]) for k in ("open_rows", "commit_blind", "open_key", "close_session")
        ]
        if not (ts[0] < ts[1] < ts[2] <= ts[3]):  # type: ignore[operator]
            lg.problems.append(
                f"세션 {s}: 순서가 open_rows < commit_blind < open_key ≤ close_session 이 아님"
            )
        sess_judge[s] = str(one["open_rows"]["judge"])
        spans = []
        for k in ("open_rows", "open_key"):
            rg = one[k]["rows"]
            if (
                not isinstance(rg, list)
                or len(rg) != 2
                or rg[0] not in pos
                or rg[1] not in pos
                or pos[rg[0]] > pos[rg[1]]
            ):
                lg.problems.append(f"세션 {s}: {k}.rows 가 시트의 [첫 row_id, 끝 row_id] 가 아님")
                spans.append(None)
            else:
                spans.append((pos[rg[0]], pos[rg[1]]))
        for x in sess_lines.get(s, []):
            p = pos.get(str(x.get("row_id")))
            for k, sp in zip(("open_rows", "open_key"), spans, strict=True):
                if sp is not None and (p is None or not sp[0] <= p <= sp[1]):
                    lg.problems.append(f"세션 {s}: 판정 행 {x.get('row_id')} 이 {k} 범위 밖")
                    break
            if (
                x.get("judge") != one["open_rows"]["judge"]
                or x.get("model") != one["open_rows"]["model"]
            ):
                lg.problems.append(f"세션 {s}: 판정 줄의 판정자·모델이 장부 open_rows 와 다름")
                break
        if one["close_session"].get("judged") != len(sess_lines.get(s, [])):
            lg.problems.append(
                f"세션 {s}: close_session.judged {one['close_session'].get('judged')!r} ≠ 판정 줄 {len(sess_lines.get(s, []))}"
            )
    judges = sorted(set(sess_judge.values()))
    if not sealed:  # 열린 범위는 회차를 나눠도 됨(시범 → 전체) — 회차 수·뒤 사건은 셈만
        return lg
    for j, ts in sorted(rounds.items()):
        if len(ts) != 1:
            lg.problems.append(f"판정자 {j}: close_round 가 {len(ts)} 개(1회 — 정확히 하나)")
        last = max(ts)
        late = [s for s, t in times if sess_judge.get(s) == j and t > last]
        if late:
            lg.problems.append(
                f"판정자 {j}: close_round 뒤 사건이 있음(세션 {sorted(set(late))[:3]}) — 봉인 범위는 다시 열지 않음"
            )
    for j in judges:
        if j not in rounds:
            lg.problems.append(f"판정자 {j}: 봉인 범위인데 close_round 가 없음")
    return lg
