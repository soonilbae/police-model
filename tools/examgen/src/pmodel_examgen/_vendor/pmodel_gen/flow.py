# vendored from: packages/pmodel-gen/src/pmodel_gen/flow.py
# sha256: 65c2c4279e4568a1c0536e12f7075a4b8f601b6d65489a11cb12ca3788b2dcd8
# SPDX-License-Identifier: Apache-2.0
"""단위 상태 기계 — 칸 순서·재시도·상태·이유(§E2.2 `flow`)."""

from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from .canon import sha_hex
from .cells.judge import JudgeResult
from .cleanup import clean_generated
from .errors import TransportFailure


@dataclass
class GenAttempt:
    """생성 칸 한 번의 결과(도구가 채움). text 는 구조 출력에서 꺼낸 글(없으면 None)."""

    text: str | None
    form_error: str | None = None  # c1.form_parse | c1.call_limit | None
    truncated: bool = False
    think: str | None = None
    call_keys: list[str] = field(default_factory=list)
    n_calls: int = 0
    self_check_calls: int = 0
    raws: list[dict[str, Any]] = field(default_factory=list)
    #: 구조 출력 객체 전체(단계 여럿 묶음이 앞 단계 결과를 뒤 단계 프롬프트 자리로 넘길 때 씀 — 칸이 채우고 상태 기계는 안 읽음)
    fields: dict[str, Any] | None = None
    #: gc-16 단계 반복 표(`steps[].votes`) — 같은 요청 바이트로 한 번 더 부른 둘째 이후 호출(배정 「r<k>」 씨앗)의 결과. 선언 없는 단계·첫 호출 검사 탈락이면 None
    votes: list[GenAttempt] | None = None


@dataclass
class C1Result:
    checks: dict[str, str]  # 검사 id → pass | fail | skip
    failed: list[dict[str, Any]]  # [{check, detail}]
    notes: list[str] = field(
        default_factory=list
    )  # 꺼 둔 검사가 남긴 「기록만」 지적(재시도 안 일으킴) — 판정 요약에만 쓰임
    #: 묶음 검사(`checks.yaml`)까지 돌았나 — 내장 항목이 걸려 안 돌았으면 거짓(플러그인 쪽 측정값을 믿을지 가름)
    checked: bool = False


@dataclass
class JudgeOutcome:
    result: JudgeResult
    call_keys: list[str]
    n_calls: int
    judge_skills: list[dict[str, Any]]
    run_status: str = "ok"
    #: 판정 칸이 모델 출력에서 기록만 하려고 꺼낸 칸(예 qagen `ambiguous`) — 상태 기계는 읽지 않고 도구 쪽이 단위 줄에 옮김
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class UnitOutcome:
    unit_id: str
    status: str  # generated | check_failed | gen_failed | skipped
    stage: str | None = None
    reasons: list[str] = field(default_factory=list)
    attempts: list[dict[str, Any]] = field(default_factory=list)
    c2: dict[str, Any] | None = None
    text: str | None = None
    piece_ids: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)
    gen_calls: int = 0
    judge_calls: int = 0
    self_check_calls: int = 0
    cleanup_total: Counter = field(default_factory=Counter)
    #: `record` 플러그인이 채운 산출 레코드(단위가 `generated` 일 때만 쓰임 — 도구가 묶음 단계 탈락을 본 뒤 거른다)
    records: list[dict[str, Any]] = field(default_factory=list)


GenFn = Callable[[int, str | None], Awaitable[GenAttempt]]
C1Fn = Callable[[GenAttempt, str], C1Result]
JudgeFn = Callable[[str, C1Result], Awaitable[JudgeOutcome]]
KeyFn = Callable[[int, str | None], str]


def c2_dict(jo: JudgeOutcome) -> dict[str, Any]:
    """판정 결과 → 단위 줄 `c2` 칸의 꼴(최종 판정과 C2 재시도 전 첫 판정이 같은 꼴을 씀)."""
    r = jo.result
    d: dict[str, Any] = {
        "verdict": r.verdict,
        "reasons": r.reasons,
        "quotes": r.quotes,
        "quotes_ok": r.quotes_ok,
        "call_keys": jo.call_keys,
        "judge_skills": jo.judge_skills,
        "outcome": r.outcome,
    }
    if r.checklist is not None:  # 판 2.5 — 점검 목록이 있는 판정만(옛 줄은 이 칸이 없음)
        d["checklist"] = r.checklist
        if r.checklist_override:
            d["checklist_override"] = True
    return d


#: 2차 판정이 「판정 탈락」(verdict = fail)일 때 되돌림 피드백을 만드는 함수 — (판정 결과, 이 판정을 받은 글) → 피드백 글 | None(None 이면 C2 재시도를 안 함).
#: 판정 쪽 문제(해석 실패·인용 없음·호출 상한)는 글의 결함이 아니므로 이 함수가 불리지 않음(상태 기계가 outcome == "fail" 일 때만 부름)
C2FeedbackFn = Callable[[JudgeOutcome, str], str | None]


async def run_state_machine(
    unit_id: str,
    *,
    source: str,
    gen: GenFn,
    c1: C1Fn,
    judge: JudgeFn,
    unit_key: KeyFn,
    feedback: Callable[[C1Result, GenAttempt], str | None],
    c2_feedback: C2FeedbackFn | None = None,
) -> UnitOutcome:
    """생성 공통 §G3 — 생성 → 1차 → (탈락이면) 재시도 1회 → 2차 판정. 전송 결함은 gen_failed(단위 상태)로 내림.

    C1 탈락은 정확히 한 번 재시도, 2차 탈락은 재시도 없음, 재시도분도 2차를 거침.
    **판 2.9 `c2_feedback`**(None 이면 위와 같음 — 장부 바이트도 같음): 첫 시도가 C1 을 통과하고 2차 판정이 「판정 탈락」(`fail`)이며 이 단위가 아직 재시도를 쓰지 않았으면
    그 판정의 쉬운 말 피드백으로 **한 번** 다시 생성한다 — 재시도 글은 C1 과 **새 2차 판정**(앞 판정을 못 봄)을 거치고, 단위당 생성은 합쳐 2번을 넘지 않는다.
    장부: 두 번째 시도 줄에 `retry_trigger`(c1|c2), C2 로 재시도한 단위는 첫 시도 줄에 `c2`(그때의 판정)."""
    out = UnitOutcome(unit_id, "check_failed")
    fb_text: str | None = None
    trigger: str | None = None
    for attempt in (0, 1):
        fb_sha = sha_hex(fb_text) if fb_text else None
        try:
            g = await gen(attempt, fb_text)
        except TransportFailure as e:
            out.status, out.stage, out.reasons = "gen_failed", None, [e.kind]
            out.attempts.append(
                {
                    "attempt": attempt,
                    "unit_key": unit_key(attempt, fb_sha),
                    "call_keys": [],
                    "c1": {},
                    "cleanup": [],
                    "transport": e.kind,
                    **({"retry_trigger": trigger} if trigger and c2_feedback else {}),
                }
            )
            return out
        out.gen_calls += g.n_calls
        out.self_check_calls += g.self_check_calls
        text, cleaned = clean_generated(g.text, source) if g.text is not None else ("", [])
        for c in cleaned:
            out.cleanup_total[c["kind"]] += 1
        res = c1(g, text)
        out.attempts.append(
            {
                "attempt": attempt,
                "unit_key": unit_key(attempt, fb_sha),
                "call_keys": list(g.call_keys),
                "c1": dict(res.checks),
                "c1_failed": list(res.failed),
                "cleanup": cleaned,
                "text_sha256": sha_hex(text) if text else None,
                **({"retry_trigger": trigger} if trigger and c2_feedback else {}),
                # gc-16 단계 반복 표 — 둘째 이후 호출의 열쇠(첫 호출 call_keys 와 따로: 「마지막 응답 = 첫 호출」 읽기를 바꾸지 않음). 선언 없는 단계는 칸 없음(옛 줄 그대로)
                **(
                    {
                        "votes": [
                            {"vote": k, "call_keys": list(v.call_keys)}
                            for k, v in enumerate(g.votes, 1)
                        ]
                    }
                    if g.votes
                    else {}
                ),
            }
        )
        if res.failed:
            fb_c1 = None if attempt == 1 else feedback(res, g)
            if fb_c1 is None:
                # 두 번째 시도의 탈락이거나 · gc-14 — 피드백이 None(그 도구가 고쳐 쓰지 않기로 한 탈락)이면 여기서 c1 탈락
                out.status, out.stage = "check_failed", "c1"
                out.reasons = [f["check"] for f in res.failed]
                return out
            fb_text, trigger = fb_c1, "c1"
            continue
        jo = await judge(text, res)
        out.judge_calls += jo.n_calls
        r = jo.result
        if r.outcome == "fail" and attempt == 0 and c2_feedback is not None:
            fb = c2_feedback(jo, text)
            if fb:  # 판정 탈락 + 아직 재시도 안 씀 → 첫 판정을 첫 시도 줄에 남기고 한 번 다시 생성
                out.attempts[-1]["c2"] = c2_dict(jo)
                fb_text, trigger = fb, "c2"
                continue
        out.c2 = c2_dict(jo)
        if r.outcome == "pass":
            out.status, out.text = "generated", text
            return out
        if r.outcome.startswith(
            "f."
        ):  # 거름 칸(엔진 설계 §E3.2 `filter`)의 탈락 — 새 생성기(RL·평가)만
            out.status, out.stage, out.reasons = "check_failed", "filter", [r.outcome]
            return out
        out.status, out.stage = "check_failed", "c2"
        # 판정 탈락 `fail` 은 c2.verdict_fail, 판정 쪽 문제(c2.*)·검증 불일치(v.<검증기> — 새 생성기)는 그 이름 그대로
        out.reasons = [r.outcome if r.outcome.startswith(("c2.", "v.")) else "c2.verdict_fail"]
        return out
    return out  # 도달하지 않음(두 번째 시도는 위에서 모두 return)


async def run_units(
    items: Sequence[Any], worker: Callable[[Any], Awaitable[Any]], *, concurrency: int
) -> list[Any]:
    """단위들을 동시성 상한 안에서 돌림 — 결과 순서 = 입력 순서. 끝점 중단(GenError)·인증 거절은 나머지를 취소하고 올림."""
    sem = asyncio.Semaphore(max(1, concurrency))

    async def one(it: Any) -> Any:
        async with sem:
            return await worker(it)

    tasks = [asyncio.ensure_future(one(it)) for it in items]
    try:
        return list(await asyncio.gather(*tasks))
    except BaseException:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise
