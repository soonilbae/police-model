# SPDX-License-Identifier: Apache-2.0
"""`logs/measures_meaning.json` — tool.toml `[measures]` 줄 주석의 기계적 사본(정본은 tool.toml, 공통 §A1).

도구는 실행 때 tool.toml 을 읽지 않으므로(설치본에 없을 수 있음) 사본을 박아 두고, 같은지는 `toolspec --check` 와
단위 시험이 본다. 손으로 쓴 설명을 더하지 않는다.
"""

from __future__ import annotations

import re
from typing import Any

_NAME_LINE = re.compile(r'^\s*"([^"]+)"\s*,?\s*(?:#\s?(.*))?$')
_COMMENT = re.compile(r"^\s*#\s?(.*)$")


def from_tool_toml(text: str) -> dict[str, Any]:
    """tool.toml 본문 → {names: {이름: 줄 주석}} (이어지는 주석 줄은 줄바꿈으로 붙임)."""
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.strip() == "[measures]")
    j = next(k for k in range(start, len(lines)) if lines[k].strip().startswith("names"))
    names: dict[str, str] = {}
    last: str | None = None
    j += 1
    while j < len(lines) and lines[j].strip() != "]":
        m = _NAME_LINE.match(lines[j])
        if m:
            last = m.group(1)
            names[last] = (m.group(2) or "").rstrip()
        else:
            c = _COMMENT.match(lines[j])
            if c and last is not None:
                names[last] = (names[last] + "\n" + c.group(1).strip()).strip("\n")
        j += 1
    return {"names": names}


# 아래는 생성물(tool.toml [measures] → 사본). 고칠 때는 tool.toml 을 고치고 다시 옮긴다.
MEASURES_MEANING: dict[str, Any] = {
    "names": {
        "verdict.oc_false_worse_analytic": "oc: 「악화」 해석 오경보율 {K: 1 − 0.975^K}(닫힌 식 — K = 2·3·4 와 지금 과제 수)",
        "verdict.oc_false_worse_sim": "oc: 「악화」 오경보율 시뮬레이션 {K: 값}(묶음 상관 0·실행 잡음 0 칸 — 규칙 단독 비율)",
        "verdict.oc_false_go": "oc: 효과 0 가정 칸 가운데 GO 판정이 나온 확률의 최댓값(iut-1 — 2.5% 이하여야 함)",
        "verdict.oc_false_stop": "oc: 효과가 중단 문턱 이상인 시나리오(문턱 근처·기대 효과)·가정 칸 가운데 중단 확률의 최댓값(거짓 중단 — 문턱보다 작은 양의 효과의 중단은 oc.json false_stop.max_all_positive 에 따로)",
        "verdict.oc_reps_min": "oc: 반복 수 {null: 효과 0 칸, other: 그 밖} — 하한 100,000·20,000",
        "verdict.oc_mcse_max": "oc: 몬테카를로 표준오차의 최댓값(모든 확률 칸)",
        "verdict.oc_fastpath_agreement": "oc: 빠른 길(묶음 강건 표준오차 구간)과 실제 cb-1 의 판정 일치율(무작위 200 반복)",
        "verdict.prereg_items": "prereg: 채워진 사전 등록 항목 수(16)",
        "verdict.analysis_code_sha256": "prereg: 분석 코드 지문 — stats.py·table.py·judge.py 의 경로와 바이트에서 셈한 sha256",
        "verdict.dryrun_verdict": "prereg: 효과 0 가짜 점수로 judge 와 같은 코드를 끝까지 돌린 판정(stop|worse|go|indeterminate)",
        "verdict.verdict": "judge: 판정 하나(stop|worse|go|indeterminate)",
        "verdict.g1_delta": "judge: 마지막 지점 합산 B1 − B0(비율, 점 추정)",
        "verdict.g1_ci_low": "judge: 합산 Δ 의 cb-1·ci-1 95% 구간 하한",
        "verdict.g1_ci_high": "judge: 같은 상한",
        "verdict.task_ci_high_min": "judge: 과제별 구간 상한 가운데 최솟값(< 0 이면 「악화」 조건)",
        "verdict.trend_slope": "judge: 학습 곡선 기울기 점 추정(지점 비율 대비 차이 — 개발 평가 점수)",
        "verdict.seed_disagree": "judge: 시드마다 따로 적용한 판정이 서로 다름(true/false)",
        "verdict.midp_disagree": "judge: 주 검정(cb-1)과 민감도(mn-1 mid-p)의 유의성이 갈린 과제 목록(빈 목록 = 안 갈림)",
        "verdict.cross_task_groups": "judge: 과제를 가로지르는 묶음 수(기대 0 — 따로 한 층으로 함께 뽑음)",
        "verdict.groups_by_task": "judge: 과제별 묶음 수 {과제: n}",
        "verdict.items_by_task": "judge: 과제별 문항 수 {과제: n}",
        "verdict.time_split_check": 'judge: 시점 분리 검사 — 돌았으면 "ran", 공개일 뒤 문항이 없는 과제가 있어 못 돌았으면 그 사실을 적은 문장(D2-0407 — 판정은 막지 않음)',
    }
}  # GENERATED
