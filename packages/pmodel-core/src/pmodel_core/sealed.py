# SPDX-License-Identifier: Apache-2.0
"""봉인 평가 접근 장부 — spine 쪽(spine.md §5.7; 도구 쪽은 `access.verify`). 토큰은 opens_sealed 선언·open_sealed 결정·판정 기준 고정
(gate_once)·1회(재개는 같은 run_key 이고 소비·완료가 없을 때만)를 모두 채울 때만 내고, env 로만 넘긴다(파일에는 해시만)."""
from __future__ import annotations

import contextlib
import json
import os
import secrets
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from . import access, executor, registry
from . import decisions as dec
from . import gates as gt
from .errors import Problem, ProblemsMixin, UserError
from .spec import kn

TOKEN_EVENTS = ("token_issued", "token_reissued")


class SealedRefused(ProblemsMixin, UserError):  # noqa: N818 — 계약 이름(spine.md §5.1)
    """봉인을 열지 않음 — 결정 없음 1(`sealed_decision_missing`), 단계 불일치·기준 미고정·결정 틀림 2, 이미 엶 8."""


def _tokens(output_dir: Path) -> list[tuple[str, dict, bool]]:
    return [(p.stem, executor.read_record(p) or {}, any(p.parent.glob(f"{p.stem}.*.used")))   # 깨진 토큰 파일 = run_record_invalid(끝 2)
            for p in sorted((Path(output_dir) / access.TOKENS_DIR).glob("*.json"))]


def spent(output_dir: Path, *, tier: str, suite_content_ids: list[str], run_key: str, run_dir: Path) -> str | None:
    """「이미 엶」 판정 하나(§5.7 ③, D2-0146 ②) — 사유 또는 None. ① 다른 run_key 로 낸 토큰 ② 같은 run_key 의 token_used 사건
    ③ 같은 run_key 토큰의 `.used` 파일(사건 없음 포함) ④ 같은 run_key 의 완료 attempt(은퇴한 판 포함). issue·status·next 가 같이 씀."""
    toks, events, suites = _tokens(output_dir), registry.read(output_dir, "access"), set(suite_content_ids)
    mine = lambda g: g.get("tier") == tier and bool(suites & set(g.get("suite_content_ids") or ()))  # noqa: E731
    keys = {g["run_key"] for _, g, _ in toks if mine(g)} | {e["run_key"] for e in events if e["event"] in TOKEN_EVENTS and mine(e)}
    if keys - {run_key}:
        return "이미 다른 실행(모델·설정이 다름)으로 엶"
    if any(u for _, g, u in toks if mine(g) and g.get("run_key") == run_key) or any(
            e["event"] == "token_used" and mine(e) and e.get("run_key") == run_key for e in events):
        return "이 실행으로 이미 토큰을 소비함"
    if any((executor.read_record(a / "plan.json") or {}).get("run_key") == run_key and executor.attempt_complete(output_dir, a, include_retired=True)
           for a in sorted(Path(run_dir).glob("attempt_*"))):
        return "이 실행으로 이미 끝까지 돎(산출물을 은퇴해도 다시 열지 않음)"
    return None


def issue(output_dir: Path, recipe_dir: Path, *, tier: str, suite_content_ids: list[str], decision_id: str | None,
          stage: str, run_key: str, opens_sealed: str | None, gates: gt.GateSet, config: Mapping, run_dir: Path,
          precheck_only: bool = False) -> str:
    """1회용 토큰(비밀 — env 로만). 어기면 SealedRefused(문제 모두). precheck_only = 검사만 하고 토큰을 내지 않음("" — §5.4)."""
    if tier not in access.SEALED:
        raise ValueError(f"봉인 tier 가 아님: {tier!r}")
    suites, where, p = sorted(set(suite_content_ids)), f"recipe 단계 {stage}", []
    if why := spent(output_dir, tier=tier, suite_content_ids=suites, run_key=run_key, run_dir=run_dir):   # 한 길 — 다른 사유보다 먼저(끝 8)
        raise SealedRefused(Problem("sealed_already_opened", f"단계 {stage} · {kn('tier', tier)}: {why}", where, "pmodel show access"))
    if opens_sealed != tier:
        p.append(Problem("sealed_stage_mismatch", f"단계 {stage} — 열 수 없는 봉인 시험: {kn('tier', tier)}(opens_sealed = {opens_sealed or '없음'})",
                         "recipe.yaml 의 opens_sealed·입력", "같은 명령"))
    ds = None                                    # 장부를 읽지 못하면 결정이 없는 것으로(있다고 하지 않음)
    with contextlib.suppress(dec.DecisionError):
        ds = dec.load(recipe_dir)
    d = next((x for x in ds or () if x.id == decision_id), None)
    r = d.refs if d is not None else {}
    if d is None or d.kind != "open_sealed" or r.get("tier") != tier or r.get("stage") != stage \
            or not set(suites) <= set(r.get("eval_suites") or ()):
        p.append(Problem("sealed_decision_missing", f"단계 {stage} · {kn('tier', tier)} — {kn('decision_kind', 'open_sealed')} 결정 없음"
                         + (f"(받은 결정 번호: {decision_id})" if decision_id else ""), "명령 줄(--open-sealed)" if decision_id else stage, "pmodel decide"))
    blocking = [g for g in gt.active_for(gates, stage, config=config) if g.blocking and tier == "gate_once"]
    pre = r.get("preregistration")
    hit = [x for x in ds or () if x.id == pre]
    fixed = gt.opening_gates(gates, stage, config) if tier == "gate_once" else []      # 고정 전이면 아래 기준 미고정이 잡음
    if d is not None and (pre or tier == "gate_once") and (not hit or fixed and not gt.opening_ok(pre, fixed, ds, config)):
        p.append(Problem("decision_invalid", f"{d.id} 의 사전 등록 번호 {pre or '없음'} — 단계 {stage} 의 기준을 고정한 결정(고정된 판정 기준의 "
                         f"frozen_decision, {kn('decision_kind', 'gate_change')})이 아님", "명령 줄(--open-sealed)", "pmodel decide", "ref"))
    if tier == "gate_once":
        why = ([] if blocking else [f"단계 {stage} — 막는 판정 기준 없음(판정 없는 1회 시험은 뜻이 없음)"])
        why += [f"판정 기준 {g.id} 가 고정되지 않음(frozen)" for g in blocking if not g.frozen]
        why += [x.message for x in gt.frozen_problems(gt.GateSet(gates.path, {g.id: g for g in blocking if g.frozen}),
                                                     config=config, decisions=ds)]
        p += [Problem("sealed_gates_not_frozen", w, f"{gates.path}", "pmodel show gates") for w in why]
    toks = _tokens(output_dir)
    reissue = any(g.get("tier") == tier and set(suites) & set(g.get("suite_content_ids") or ()) for _, g, _ in toks) or any(
        e["event"] in TOKEN_EVENTS and e.get("tier") == tier and set(suites) & set(e["suite_content_ids"]) for e in registry.read(output_dir, "access"))
    if p:
        raise SealedRefused(p)
    if precheck_only:
        return ""
    tdir = Path(output_dir) / access.TOKENS_DIR
    for h, g, u in toks:                     # 재발급: 같은 실행의 쓰지 않은 앞 토큰을 무효로
        if not u and g.get("run_key") == run_key and g.get("tier") == tier:
            (tdir / f"{h}.json").unlink()
    tdir.mkdir(parents=True, exist_ok=True)
    token = secrets.token_hex(32)
    h = access.token_hash(token)
    grant = {"tier": tier, "suite_content_ids": suites, "decision_id": decision_id, "stage": stage, "run_key": run_key,
             "issued": datetime.now(UTC).isoformat(timespec="seconds")}
    with os.fdopen(os.open(tdir / f"{h}.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as fh:
        json.dump(grant, fh, sort_keys=True)
        fh.flush()
        os.fsync(fh.fileno())
    registry.append(output_dir, "access", {"event": TOKEN_EVENTS[reissue], "tier": tier, "suite_content_ids": suites,
                                           "stage": stage, "run_key": run_key, "decision_id": decision_id, "token_hash": h})
    return token


def consume_report(output_dir: Path, token_hash: str) -> dict | None:
    """실행 뒤: 도구가 `.used` 를 만들었으면 `token_used` 사건을 남기고(토큰마다 한 번) {문항 content_id: 표시} 를 돌려준다. 안 썼으면 None."""
    base = Path(output_dir) / access.TOKENS_DIR / token_hash
    marks = [executor.read_record(u) or {} for u in sorted(base.parent.glob(f"{token_hash}.*.used"))]
    if not marks:
        return None
    used = {m["suite_content_id"]: m for m in marks}
    if not any(e["event"] == "token_used" and e.get("token_hash") == token_hash for e in registry.read(output_dir, "access")):
        g = executor.read_record(base.with_suffix(".json")) or {}
        registry.append(output_dir, "access", {"event": "token_used", "token_hash": token_hash, "used": used,
                                               **{k: g.get(k) for k in ("tier", "suite_content_ids", "stage", "run_key")}})
    return used


def record_query(output_dir: Path, *, tier: str, suite_content_id: str, run_key: str, stage: str,
                 run_id: str | None = None) -> str:
    """easy·main 문항의 조회 1회(실행마다 — 문항 단위 아님). 「이미 끝남(재사용)」에는 부르지 않는다(호출자 몫)."""
    if tier not in ("easy", "main"):
        raise ValueError(f"조회 횟수는 easy·main 만 셈(봉인 tier 는 토큰으로): {tier!r}")
    return registry.append(output_dir, "access", {"event": "query", "tier": tier, "suite_content_id": suite_content_id,
                                                  "stage": stage, "run_id": run_id, "run_key": run_key})


def access_summary(output_dir: Path) -> dict:
    """{tier: {문항 content_id: {token_issued, token_reissued, token_used, query}}} — `pmodel show access`·report 의 재료."""
    out: dict[str, dict[str, dict[str, int]]] = {}
    for e in registry.read(output_dir, "access"):
        for s in e.get("suite_content_ids") or [e.get("suite_content_id")]:
            c = out.setdefault(e.get("tier") or "?", {}).setdefault(s or "?", dict.fromkeys((*TOKEN_EVENTS, "token_used", "query"), 0))
            c[e["event"]] = c.get(e["event"], 0) + 1
    return {t: dict(sorted(v.items())) for t, v in sorted(out.items())}
