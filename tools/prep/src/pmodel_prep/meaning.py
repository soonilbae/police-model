# SPDX-License-Identifier: Apache-2.0
"""`logs/measures_meaning.json` 의 내용 — tool.toml `[measures]` 줄 주석의 **기계적 사본**(공통 §A1).

정본은 tool.toml 이다(도구는 실행 때 tool.toml 을 읽지 않음). 사본이 같은지는 `toolspec --check` 와 단위 시험이 본다 —
다르면 `python -m pmodel_prep toolspec --sync-copies`.
"""

from __future__ import annotations

import re
import tomllib
from typing import Any

_NAME_LINE = re.compile(r'^\s*"([^"]+)"\s*,?\s*(?:#\s?(.*))?$')
_COMMENT = re.compile(r"^\s*#\s?(.*)$")


def from_tool_toml(text: str) -> dict[str, Any]:
    """tool.toml 본문 → {값의_뜻: [[measures]] 바로 위 주석 줄들, names: {이름: 줄 주석}}."""
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.strip() == "[measures]")
    pre: list[str] = []
    i = start - 1
    while i >= 0 and (m := _COMMENT.match(lines[i])):
        pre.insert(0, m.group(1).rstrip())
        i -= 1
    names: dict[str, str] = {}
    j = next(k for k in range(start, len(lines)) if lines[k].strip().startswith("names")) + 1
    while j < len(lines) and lines[j].strip() != "]":
        m = _NAME_LINE.match(lines[j])
        if m:
            names[m.group(1)] = (m.group(2) or "").rstrip()
        j += 1
    if set(names) != set(tomllib.loads(text)["measures"]["names"]):
        raise ValueError("[measures].names 와 줄 주석 이름이 다르다")
    return {"값의_뜻": pre, "names": names}


# ── 생성된 사본(손으로 고치지 않는다 — toolspec --sync-copies) ─────────────────
MEASURES_MEANING: dict[str, Any] = {
    "값의_뜻": [
        "결과 수치의 뜻(logs/measures_meaning.json 에 기계적으로 옮김). null = 표본 실행이 아님(sample·extrapolated_full) — 0 과 다름."
    ],
    "names": {
        "prep.docs": "{in, out, excluded{<사유>: n}} — 문서 수(입력 = 출력, 제외는 지우지 않고 labels.exclude_reason 으로 남김)",
        "prep.box_tables": "{candidates, normalized, kept{<사유>: n}} — ```text 괘선 블록 수, GFM 으로 바꾼 수, 바꾸지 않은 사유별 수(닫힌 목록 — 0 인 사유도 적음)",
        "prep.pii": "{<범주>: n, protected{<보호 꼴>: n}} — 범주별 가린 수(가릴 범주 전부, 0 포함), 보호 구간으로 잡아 가리지 않은 수",
        "prep.labels": "{relevance_tier{…}, quality_bucket{…}} — 라벨 값별 문서 수(판 1 은 U·unjudged 뿐 — 판정 규칙이 없음)",
        "prep.split_aware": "{registry_units, docs_in_registry, stats_used, dedup_used} — 보존 단위 수, 그 단위의 문서 수, 통계·dedup 을 쓰지 않음(판 1)",
        "prep.chars": "{in, out} — 본문 글자 수(코드포인트) 입력·출력(표 정규화·마스킹으로 바뀐 만큼 다름)",
        "prep.ledger": "단위 = 문서 — {in, out, dropped{}, by_input{text: …}} 손실 장부(in = out + Σ dropped — 판 1 은 지우는 사유 없음, 제외는 labels.exclude_reason 으로 남김)",
        "prep.sample": "{limit, units_in, units_taken, select_units_in, select_units_taken, registry_units_added, no_extrapolation?} — 표본 실행의 문서 수(units_*, 장부 단위)·고르는 단위 수(select_units_* — 법령키·판례·행정규칙 일련번호)·registry 표본 단위로 더한 단위 수. null = 전체 실행",
        "prep.extrapolated_full": "{basis{by: 문서, ratio: 전체 ÷ 표본 단위 수, inherited: 상류 비율을 이어받았나}, wall_seconds(표본 시간 × ratio), peak_rss_mb(memory_rule streaming = 표본 peak 그대로 — 선형으로 키우지 않음), memory_rule, base_rss_mb(입력을 읽기 전 메모리)} — 전체 실행 예상(공통 §A3). null = 전체 실행, 또는 표본인데 외삽할 수 없음(사유 sample.no_extrapolation)",
        "prep.wall_seconds": "실행 시간(초) — 산출물 정체성 밖",
        "prep.peak_rss_mb": "최대 메모리(MB, 이 프로세스) — 산출물 정체성 밖",
        "prep.test_knobs": "{PMODEL_PREP_BREAK: <값>} — 시험 손잡이 env 가 켜진 실행(재개 시험의 일부러 죽기 등). null = 꺼짐(제품 실행) — 켜진 산출물은 spine 이 승격·하류 해석을 거부",
    },
}  # GENERATED
