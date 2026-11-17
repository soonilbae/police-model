# SPDX-License-Identifier: Apache-2.0
"""공휴일 표 `holidays-1` — 규칙 계산 과제(T14)의 말일 처리용 관공서 공휴일(docs/tools/trainset.md §5.8).

- **표 범위 = 2021 ~ 2024 년**(계약 상수). 범위 밖의 기산일·만료일은 만들지 않는다(계약 §5.8 「표 범위 연도 밖의 기산일·만료일은 만들지 않음」 — 계산기가 거부).
  2025 년 이후를 넣지 않은 까닭: 해마다의 임시공휴일·선거일·대체공휴일 규칙이 바뀌어(2026 년 판 「관공서의 공휴일에 관한 규정」은 노동절·국경일 전부를 더함 ㉠ 법령 정제
  문서 `law:0024042026043036290` 제2조) 지난해 날짜를 지금 규정으로 다시 계산할 수 없고, 이 판을 짓는 회차가 원문(관보·월력요항)을 직접 확인하지 못한 해를 넣지 않는다.
- 일요일은 표에 적지 않는다 — 「관공서의 공휴일에 관한 규정」 제2조 제1호(일요일)로 계산기가 요일에서 판정. 토요일은 공휴일이 아니지만 민법 제161조·형사소송법
  제66조 제3항이 토요일도 같게 다루므로 계산기가 따로 본다.
- 날짜마다 출처 갈래(아래 SRC_*)를 적는다. 음력 공휴일(설날·부처님 오신 날·추석)의 양력 날짜는 한국천문연구원의 그해 월력요항, 임시공휴일은 국무회의 의결·관보 공고,
  대체공휴일은 그해에 시행 중이던 규정 판(2021-08 부터 국경일, 2023-05 부터 부처님 오신 날·기독탄신일이 토·일요일 대체 대상이 됨)을 따른다.
  **출처 원문 대조는 researcher 조사 요청(계약 §5.8 — 비차단)** 이고, 검수 시트(`rule_table` 틀)의 공휴일 행을 두 에이전트가 판정한다(D2-0520 ①②).

표를 한 날이라도 바꾸면 새 판(`holidays-2`)이고 검수 시트를 다시 뽑는다(시트 열쇠가 판을 적음).
"""

from __future__ import annotations

import datetime as _dt
from collections.abc import Mapping

HOLIDAYS_VERSION = "holidays-1"
#: 표 범위(양 끝 포함) — 계약 상수
YEAR_MIN = 2021
YEAR_MAX = 2024

SRC_FIXED = "관공서의 공휴일에 관한 규정 제2조(양력 고정 공휴일)"
SRC_LUNAR = (
    "관공서의 공휴일에 관한 규정 제2조(음력 공휴일) — 양력 날짜는 한국천문연구원 그해 월력요항"
)
SRC_SUB = "관공서의 공휴일에 관한 규정 제3조(대체공휴일 — 그해 시행 중이던 판)"
SRC_ELECTION = "관공서의 공휴일에 관한 규정 제2조(「공직선거법」 제34조 임기만료 선거의 선거일)"
SRC_TEMP = "관공서의 공휴일에 관한 규정 제2조(정부 수시 지정)·제4조 — 국무회의 의결·관보 공고"

#: {연도: ((ISO 날짜, 이름, 출처), …)} — 날짜 순
TABLE: Mapping[int, tuple[tuple[str, str, str], ...]] = {
    2021: (
        ("2021-01-01", "1월 1일", SRC_FIXED),
        ("2021-02-11", "설날 전날", SRC_LUNAR),
        ("2021-02-12", "설날", SRC_LUNAR),
        ("2021-02-13", "설날 다음 날", SRC_LUNAR),
        ("2021-03-01", "삼일절", SRC_FIXED),
        ("2021-05-05", "어린이날", SRC_FIXED),
        ("2021-05-19", "부처님 오신 날", SRC_LUNAR),
        ("2021-06-06", "현충일", SRC_FIXED),
        ("2021-08-15", "광복절", SRC_FIXED),
        ("2021-08-16", "대체공휴일(광복절)", SRC_SUB),
        ("2021-09-20", "추석 전날", SRC_LUNAR),
        ("2021-09-21", "추석", SRC_LUNAR),
        ("2021-09-22", "추석 다음 날", SRC_LUNAR),
        ("2021-10-03", "개천절", SRC_FIXED),
        ("2021-10-04", "대체공휴일(개천절)", SRC_SUB),
        ("2021-10-09", "한글날", SRC_FIXED),
        ("2021-10-11", "대체공휴일(한글날)", SRC_SUB),
        ("2021-12-25", "기독탄신일", SRC_FIXED),
    ),
    2022: (
        ("2022-01-01", "1월 1일", SRC_FIXED),
        ("2022-01-31", "설날 전날", SRC_LUNAR),
        ("2022-02-01", "설날", SRC_LUNAR),
        ("2022-02-02", "설날 다음 날", SRC_LUNAR),
        ("2022-03-01", "삼일절", SRC_FIXED),
        ("2022-03-09", "제20대 대통령선거 선거일", SRC_ELECTION),
        ("2022-05-05", "어린이날", SRC_FIXED),
        ("2022-05-08", "부처님 오신 날", SRC_LUNAR),
        ("2022-06-01", "제8회 전국동시지방선거 선거일", SRC_ELECTION),
        ("2022-06-06", "현충일", SRC_FIXED),
        ("2022-08-15", "광복절", SRC_FIXED),
        ("2022-09-09", "추석 전날", SRC_LUNAR),
        ("2022-09-10", "추석", SRC_LUNAR),
        ("2022-09-11", "추석 다음 날", SRC_LUNAR),
        ("2022-09-12", "대체공휴일(추석)", SRC_SUB),
        ("2022-10-03", "개천절", SRC_FIXED),
        ("2022-10-09", "한글날", SRC_FIXED),
        ("2022-10-10", "대체공휴일(한글날)", SRC_SUB),
        ("2022-12-25", "기독탄신일", SRC_FIXED),
    ),
    2023: (
        ("2023-01-01", "1월 1일", SRC_FIXED),
        ("2023-01-21", "설날 전날", SRC_LUNAR),
        ("2023-01-22", "설날", SRC_LUNAR),
        ("2023-01-23", "설날 다음 날", SRC_LUNAR),
        ("2023-01-24", "대체공휴일(설날)", SRC_SUB),
        ("2023-03-01", "삼일절", SRC_FIXED),
        ("2023-05-05", "어린이날", SRC_FIXED),
        ("2023-05-27", "부처님 오신 날", SRC_LUNAR),
        ("2023-05-29", "대체공휴일(부처님 오신 날)", SRC_SUB),
        ("2023-06-06", "현충일", SRC_FIXED),
        ("2023-08-15", "광복절", SRC_FIXED),
        ("2023-09-28", "추석 전날", SRC_LUNAR),
        ("2023-09-29", "추석", SRC_LUNAR),
        ("2023-09-30", "추석 다음 날", SRC_LUNAR),
        ("2023-10-02", "임시공휴일", SRC_TEMP),
        ("2023-10-03", "개천절", SRC_FIXED),
        ("2023-10-09", "한글날", SRC_FIXED),
        ("2023-12-25", "기독탄신일", SRC_FIXED),
    ),
    2024: (
        ("2024-01-01", "1월 1일", SRC_FIXED),
        ("2024-02-09", "설날 전날", SRC_LUNAR),
        ("2024-02-10", "설날", SRC_LUNAR),
        ("2024-02-11", "설날 다음 날", SRC_LUNAR),
        ("2024-02-12", "대체공휴일(설날)", SRC_SUB),
        ("2024-03-01", "삼일절", SRC_FIXED),
        ("2024-04-10", "제22대 국회의원선거 선거일", SRC_ELECTION),
        ("2024-05-05", "어린이날", SRC_FIXED),
        ("2024-05-06", "대체공휴일(어린이날)", SRC_SUB),
        ("2024-05-15", "부처님 오신 날", SRC_LUNAR),
        ("2024-06-06", "현충일", SRC_FIXED),
        ("2024-08-15", "광복절", SRC_FIXED),
        ("2024-09-16", "추석 전날", SRC_LUNAR),
        ("2024-09-17", "추석", SRC_LUNAR),
        ("2024-09-18", "추석 다음 날", SRC_LUNAR),
        ("2024-10-01", "임시공휴일(국군의 날)", SRC_TEMP),
        ("2024-10-03", "개천절", SRC_FIXED),
        ("2024-10-09", "한글날", SRC_FIXED),
        ("2024-12-25", "기독탄신일", SRC_FIXED),
    ),
}

#: 날짜 → (이름, 출처)
BY_DATE: Mapping[_dt.date, tuple[str, str]] = {
    _dt.date.fromisoformat(d): (name, src) for rows in TABLE.values() for d, name, src in rows
}
FIRST = _dt.date(YEAR_MIN, 1, 1)
LAST = _dt.date(YEAR_MAX, 12, 31)


def in_range(d: _dt.date) -> bool:
    return FIRST <= d <= LAST


def closed_why(d: _dt.date) -> str | None:
    """그날이 기간 말일 처리에서 「토요일 또는 공휴일」인가 — 이유 글(토요일·일요일·공휴일 이름) 또는 None. 표 범위 밖이면 ValueError."""
    if not in_range(d):
        raise ValueError(f"공휴일 표 {HOLIDAYS_VERSION} 범위({YEAR_MIN}~{YEAR_MAX}) 밖의 날짜 {d}")
    hit = BY_DATE.get(d)
    if hit is not None:
        return hit[0] + ("(일요일)" if d.weekday() == 6 else "(토요일)" if d.weekday() == 5 else "")
    if d.weekday() == 6:
        return "일요일"
    if d.weekday() == 5:
        return "토요일"
    return None


def problems() -> list[str]:
    """표 꼴 검사(시작 전 상수 검사·단위 시험) — 날짜 꼴·연도 칸·순서·겹침·범위."""
    out: list[str] = []
    seen: set[str] = set()
    if sorted(TABLE) != list(range(YEAR_MIN, YEAR_MAX + 1)):
        out.append(f"연도 칸 {sorted(TABLE)} ≠ {YEAR_MIN}~{YEAR_MAX}")
    for y, rows in TABLE.items():
        ds = [d for d, _n, _s in rows]
        if ds != sorted(ds):
            out.append(f"{y}: 날짜 순이 아님")
        for d, name, src in rows:
            try:
                dd = _dt.date.fromisoformat(d)
            except ValueError:
                out.append(f"{y}: 날짜 꼴 {d!r}")
                continue
            if dd.year != y:
                out.append(f"{y}: 다른 해 날짜 {d}")
            if d in seen:
                out.append(f"{d}: 겹침")
            seen.add(d)
            if not name or src not in (SRC_FIXED, SRC_LUNAR, SRC_SUB, SRC_ELECTION, SRC_TEMP):
                out.append(f"{d}: 이름·출처 빔 또는 목록 밖")
    return out


def year_rows(y: int) -> list[dict[str, str]]:
    """검수 시트의 공휴일 행 재료 — 그해 표 그대로(요일 붙임)."""
    wd = "월화수목금토일"
    return [
        {
            "date": d,
            "weekday": wd[_dt.date.fromisoformat(d).weekday()],
            "name": name,
            "source": src,
        }
        for d, name, src in TABLE[y]
    ]
