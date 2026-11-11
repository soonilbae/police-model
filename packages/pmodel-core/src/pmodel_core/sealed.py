# SPDX-License-Identifier: Apache-2.0
"""봉인 평가 접근 장부 — spine 쪽(spine.md §5.7; 도구 쪽은 `access.verify`). 토큰은 opens_sealed 선언·open_sealed 결정(final_aux 는 함께 여는
final_heldout 열기 결정 번호 포함)·1회(재개는 같은 run_key 이고 소비·완료가 없을 때만)를 모두 채울 때만 내고, env 로만 넘긴다(파일에는 해시만)."""
from __future__ import annotations

import contextlib
import json
import os
import secrets
from datetime import UTC, datetime
from pathlib import Path

from . import access, executor, registry
from . import decisions as dec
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


def aux_prereg_why(ds: list[dec.Decision] | None, pre: str | None) -> str | None:
    """final_aux 열기의 앞선 결정 번호 조건 **하나**(§5.7 ② — decide 가 받을 때·issue 가 열 때 같은 함수): 번호가 장부에 있는 현행(대체되지 않은)
    open_sealed 결정이고 그 refs.tier 가 final_heldout 이어야 한다. 어긋난 이유(문장) 또는 None. 두 열기가 같은 모델인지·열렸는지는 보지 않음."""
    hit = next((d for d in ds or () if d.id == pre), None)
    return ("번호가 없음" if not pre else "장부에 없음" if hit is None else "봉인 열기 결정이 아님" if hit.kind != "open_sealed"
            else f"{kn('tier', 'final_heldout')} 의 열기 결정이 아님" if hit.refs.get("tier") != "final_heldout"
            else "다른 결정으로 대체된 옛 결정" if pre in dec.superseded(ds) else None)


def aux_prereg_text(stage: str, pre: str | None, why: str) -> str:
    """decision_invalid 문구 재료(무엇이·왜·다음에 무엇을 — 화면 한 줄 300자 안) — decide·issue 가 같이 씀."""
    got = f"받은 번호 {pre}: {why}" if pre else "번호를 주지 않음"
    return (f"단계 {stage} — {kn('tier', 'final_aux')} 는 {kn('tier', 'final_heldout')} 를 여는 결정이 먼저 있어야 열 수 있음({got}). "
            "다음: 최종 보고용 단계를 pmodel decide 로 먼저 열기 결정하고, 그 결정 번호를 --preregistration 에 넣어 이 단계를 결정")


def issue(output_dir: Path, recipe_dir: Path, *, tier: str, suite_content_ids: list[str], decision_id: str | None,
          stage: str, run_key: str, opens_sealed: str | None, run_dir: Path, precheck_only: bool = False) -> str:
    """1회용 토큰(비밀 — env 로만). 어기면 SealedRefused(문제 모두). precheck_only = 검사만 하고 토큰을 내지 않음("" — §5.4)."""
    if tier not in access.SEALED:
        raise ValueError(f"봉인 tier 가 아님: {tier!r}")
    suites, where, p = sorted(set(suite_content_ids)), f"recipe 단계 {stage}", []
    if why := spent(output_dir, tier=tier, suite_content_ids=suites, run_key=run_key, run_dir=run_dir):   # 한 길 — 다른 사유보다 먼저(끝 8)
        raise SealedRefused(Problem("sealed_already_opened", f"단계 {stage} · {kn('tier', tier)}: {why}", where, "pmodel show access"))
    if opens_sealed != tier:
        p.append(Problem("sealed_stage_mismatch", f"단계 {stage} — 열 수 없는 봉인 시험: {kn('tier', tier)}(opens_sealed = {opens_sealed or '없음'})",
                         "recipe.yaml 의 opens_sealed·입력", "pmodel decide", "sealed"))   # 갈래 sealed = 「레시피를 고치지 말 것」(§5.7 ⑤)
    ds = None                                    # 장부를 읽지 못하면 결정이 없는 것으로(있다고 하지 않음)
    with contextlib.suppress(dec.DecisionError):
        ds = dec.load(recipe_dir)
    d = next((x for x in ds or () if x.id == decision_id), None)
    r = d.refs if d is not None else {}
    if d is None or d.kind != "open_sealed" or r.get("tier") != tier or r.get("stage") != stage \
            or not set(suites) <= set(r.get("eval_suites") or ()):
        p.append(Problem("sealed_decision_missing", f"단계 {stage} · {kn('tier', tier)} — {kn('decision_kind', 'open_sealed')} 결정 없음"
                         + (f"(받은 결정 번호: {decision_id})" if decision_id else ""), "명령 줄(--open-sealed)" if decision_id else stage, "pmodel decide"))
    pre = r.get("preregistration")
    if d is not None and tier == "final_aux" and (why := aux_prereg_why(ds, pre)):   # 함께 여는 final_heldout 열기 결정 — decide 와 같은 함수
        p.append(Problem("decision_invalid", aux_prereg_text(stage, pre, why), "명령 줄(--open-sealed)", "pmodel decide", "ref"))
    elif d is not None and pre and not any(x.id == pre for x in ds or ()):      # final_heldout 의 선택 번호 — 주었으면 장부에 있어야 함(D2-0146 ④)
        p.append(Problem("decision_invalid", f"{d.id} 의 앞선 결정 번호 {pre} — 장부에 없음", "명령 줄(--open-sealed)", "pmodel decide", "ref"))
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
