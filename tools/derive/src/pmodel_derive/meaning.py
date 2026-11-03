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
        "값의 뜻 — 명령마다 해당 없는 measure 는 null(재지 않음). 0 은 「재어 보니 0」이다. 단위 = 후보 항목(헤딩·분절로 찾은 조문·판시사항 항목)."
    ],
    "names": {
        "derive.items": "과제 → {candidates = 헤딩·분절로 찾은 항목 수, emitted = 낸 문항·레코드 수}(이 입력에서 돈 과제만 키 — 돌지 않은 과제는 키 없음)",
        "derive.polarity": "낸 판시사항 극성 문항의 정답 표지별 수 {적극, 소극}(클래스 균형은 판 1 에서 하지 않고 셈). 판시사항 극성이 돌지 않으면 null",
        "derive.article": "{laws_used = 조문 문항을 하나 이상 낸 법령 본문 수, laws_too_few = 적격 조가 4 개 미만이라 오답을 못 지은 법령 본문 수, distractor_excluded = 보존 문항의 오답 조라 학습에서 뺀 수(train)}. 조문 번호가 돌지 않으면 null",
        "derive.ledger": "단위 = 후보 항목(헤딩·분절로 찾은 조문·판시사항 항목) — 손실 장부(공통 §A4) in = out + Σdropped{excluded_upstream, no_title, deleted, duplicate_key, duplicate_title, generic_title, too_few_articles, no_marker, multi_marker, too_short, answer_in_prompt, held_out, not_held_out, unit_not_eligible, distractor_of_held_out}",
        "derive.sample": "표본 실행 {limit, units_in, units_taken, no_extrapolation?} — 표본이 아니면 null",
        "derive.extrapolated_full": "표본 실행의 전체 외삽(판 2, 공통 §A3) {basis{by = 입력이 표본이면 상류의 by · 아니면 단위, ratio, inherited = 상류 표본 비율을 이어받음}, wall_seconds = fixed_seconds + (표본 시간 − fixed_seconds) × ratio, fixed_seconds = 입력을 읽기 직전까지(입력이 표본이 아니면 표본을 고른 직후까지), fixed_rss_mb = 그 시점의 최대 메모리, peak_rss_mb = max(표본 peak, fixed_rss_mb + (표본 peak − fixed_rss_mb) × ratio)(memory_rule = holds_units), base_rss_mb = 입력을 읽기 전 메모리(기록)} — 표본이 아니면 null, 비율을 못 내면 null + sample.no_extrapolation",
        "derive.wall_seconds": "이 실행의 벽시계 초",
        "derive.peak_rss_mb": "이 프로세스의 최대 상주 메모리(MB)",
        "derive.titles": "과제 → {policy = 제목 정책(required = 후보 title·학습 meta.qa.title 이 모든 줄에 있음, none = 키 없음), with_title = 제목을 실은 줄 수, without_title = 싣지 않은 줄 수}(이 입력에서 돈 과제만 키 — 돌지 않은 과제는 키 없음). required 인데 without_title > 0 이면 postcheck derive.title_policy 실패",
    },
}  # GENERATED
