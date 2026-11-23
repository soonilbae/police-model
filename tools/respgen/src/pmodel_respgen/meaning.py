# SPDX-License-Identifier: Apache-2.0
"""`logs/measures_meaning.json` 의 내용 — tool.toml `[measures]` 줄 주석의 **기계적 사본**(정본은 tool.toml).

도구는 실행 때 tool.toml 을 읽지 않는다(설치본에 없을 수 있음). 사본이 같은지는 `toolspec --check` 와 단위 시험이 보고,
다르면 `toolspec --sync-copies` 로 다시 만든다(손으로 고치지 않는다).
"""

from __future__ import annotations

import re
import tomllib
from typing import Any

_NAME_LINE = re.compile(r'^\s*"([^"]+)"\s*,?\s*(?:#\s?(.*))?$')
_COMMENT = re.compile(r"^\s*#\s?(.*)$")


def from_tool_toml(text: str) -> dict[str, Any]:
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.strip() == "[measures]")
    pre: list[str] = []
    i = start - 1
    while i >= 0 and _COMMENT.match(lines[i]):
        pre.insert(0, _COMMENT.match(lines[i]).group(1).rstrip())  # type: ignore[union-attr]
        i -= 1
    names: dict[str, str] = {}
    j = next(k for k in range(start, len(lines)) if lines[k].strip().startswith("names")) + 1
    while j < len(lines) and lines[j].strip() != "]":
        m = _NAME_LINE.match(lines[j])
        if m:
            names[m.group(1)] = (m.group(2) or "").rstrip()
        j += 1
    declared = list(tomllib.loads(text)["measures"]["names"])
    if list(names) != declared:
        raise ValueError(f"[measures] 줄 읽기가 names 와 다름: {list(names)} ≠ {declared}")
    return {"값의_뜻": pre, "names": names}


# ── 생성된 사본(손으로 고치지 않는다 — toolspec --sync-copies) ─────────────────
MEASURES_MEANING: dict[str, Any] = {
    "값의_뜻": [
        "값의 뜻 — 0 은 「재어 보니 0」, null 은 「재지 않음·잴 것이 없음」(옆 칸에 까닭). 단위 = 입력 기록(표본이면 고른 기록). 대상 = 대상 표 RW_SCOPE_V1 의 꼴·과제.",
        "가짜 엔진(engine.name = fake) 산출의 길이(글자를 토큰으로 셈)·분포 격차(sha 에서 나온 뜻 없는 값)는 배선 점검용 — 실엔진 값과 비교하지 않음.",
    ],
    "names": {
        "respgen.counts": "{in = 입력 기록, in_scope = 대상, rewritten = 대상·통과(새 응답), passed_through = 대상 밖(그대로), dropped{option_markers, gold_unverifiable, prompt_too_long = 렌더한 프롬프트 토큰 + 출력 상한 > 모델 문맥 상한(rw-ctx-1 — 엔진에 보내지 않음), no_answer_line, answer_mismatch, too_long, lang, evidence_unsupported = 빈칸 과제 근거에 빈칸 표지가 남거나 답 글이 없음(rw-evidence-1 — D2-0654 ①)} = 대상·실패(내지 않음), by_task{과제: 같은 꼴 — 대상 과제만}}. in = rewritten + passed_through + Σdropped. rewritten 에는 원 응답 유지 과제(rw-keep-1 — deadline_calc, D2-0654 ③: 모델 없이 마지막 줄만 정규 꼴)의 통과도 듦",
        "respgen.gold_unverifiable": "정답 확인(§6 1b) 실패 {total = counts.dropped.gold_unverifiable, by_kind{unparsed = 항목 목록 정답의 조각을 하나도 못 읽음, partial_items = 일부 조각만 못 읽음(규칙 gold-items-1 — D2-0588 ③), other = 그 밖(정답 칸 없음·꼴 어긋남·검증기 자기 대조 실패)}, by_task{과제: by_kind 같은 꼴 — 실패가 있는 과제만}, rule = gold-items-1}. total = Σby_kind",
        "respgen.pass_rate": "{by_task{과제: rewritten / in_scope}} — 대상이 0 인 과제는 키 없음",
        "respgen.low_pass_tasks": "통과율 < LOW_PASS_FLAG_V1(0.5)인 과제 목록 — 보고 표시만(기계가 멈추지 않음, §7)",
        "respgen.len_tokens": "새 응답(정규 꼴 답 줄 포함)의 토큰 수 {p50, p90, max} — 통과가 0 이면 셋 다 null",
        "respgen.citation_unverified_rate": "새 응답 근거 글(답 줄 제외)의 조문 인용 가운데 근거·새 사용자 턴·정답 꼴 어디에도 없는 몫 — 보고만(채택에 쓰지 않음). 인용이 0 이면 null",
        "respgen.gap": "분포 격차 {sample_n, nll_old, nll_new} — 모델이 다시 쓴 통과 기록(원 응답 유지 과제 빼고, 원·새 프롬프트+응답이 문맥 상한 안인 것만) sha256(rw:<seed>:<id>) 순 앞 2,000 에서 재작성 모델이 원 응답·새 응답(각자의 사용자 턴)의 assistant 토큰에 매기는 평균 음의 로그 우도. 통과가 0 이면 sample_n 0 · 둘 다 null",
        "respgen.think_leak": "생성 출력(원 응답 유지 과제는 원 응답) 가운데 생각 구간 표지(<think>·</think>)가 남았던 수(채택 전에 지움 — 사유 아님)",
        "respgen.engine": "{name = vllm | fake, version, batch, max_new_tokens, batch_invariant = 엔진의 배치 불변 계산 모드를 켰는지(모르면 null)}",
        "respgen.sample": "표본 실행 {limit, units_in = 입력 기록 전부, units_taken = 고른 기록, no_extrapolation?} — 표본이 아니면 null",
        "respgen.extrapolated_full": "표본 실행의 전체 외삽(공통 §A3) {basis{by = 기록, ratio, inherited}, wall_seconds, fixed_seconds = 입력을 고르기 전까지, peak_rss_mb(memory_rule = streaming — 표본 peak 그대로), base_rss_mb} — 표본이 아니면 null",
        "respgen.wall_seconds": "이 실행의 벽시계 초",
        "respgen.peak_rss_mb": "이 프로세스의 최대 상주 메모리(MB — 엔진 작업 프로세스는 빠짐)",
    },
}  # GENERATED
