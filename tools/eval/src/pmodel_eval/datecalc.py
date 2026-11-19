# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(HD)
"""날짜 계산기 `datecalc-1` — 규칙 행 + 기산일 → 만료일 + 풀이 단계(docs/tools/trainset.md §5.8). 순수 함수, 표준 라이브러리 `datetime` 만.

계산 규칙(근거 조문은 규칙 행이 적음 — 여기서는 계산만):
- **초일**: 규칙 행 `first_day = "excluded"` 면 기산일 다음 날부터 셈(민법 제157조 본문·형사소송법 제66조 제1항 본문 — 일·월·연 기간의 초일 불산입),
  `"included"` 면 기산일부터 셈(형사소송법 제66조 제1항 단서 — 시효·구속기간의 초일은 1일로 산정). 시(時) 단위 규칙은 이 판 밖(규칙표가 받지 않음).
- **일 기간**: 센 첫날을 1일째로 n 일째 되는 날이 말일.
- **월·연 기간**(역에 의한 계산 — 민법 제160조, 형사소송법 제66조 제2항): 센 첫날 s 에서 n 달(연은 12n 달) 뒤 달의 같은 날 「전날」이 말일(제160조 제2항).
  그 달에 같은 날이 없으면 그 달의 말일(제160조 제3항). s 가 달의 첫날이어도 같은 식이 그 달 앞달 말일을 내므로(「처음으로부터 기산」 — 같은 항) 따로 가르지 않음.
- **말일 처리**: 규칙 행 `end_rule = "extend"` 면 말일이 토요일·일요일·공휴일 표(`holidays-1`)의 날이면 그다음 날로, 그날도 그렇면 또 다음 날로(민법 제161조 「그 익일로
  만료」·형사소송법 제66조 제3항 「그날은 기간에 산입하지 아니한다」 — 이어진 휴일은 모두 넘김). `"no_extend"` 면 말일 그대로(형사소송법 제66조 제3항 단서 — 시효·구속기간).
- 기산일·센 첫날·말일·연장된 날이 공휴일 표 범위 밖이면 ValueError(계약 §5.8 「표 범위 밖 날짜는 만들지 않음」).

v1(`dsm/pipeline/stages/s03_augment/_s03lib/procedure.py` `_days`)과의 차이: v1 은 구속기간 「며칠째인가」만 셌고(초일 1일 산정·공휴일 산입) 일반 기간의 초일 불산입·말일
휴일 연장·역에 의한 월·연 계산·공휴일 표가 없었다. 이 판은 그 셋을 넣고, v1 이 다룬 구속기간(영장실질심사·적부심사 서류 접수~반환 불산입 — 형사소송법 제201조의2 제7항·
제214조의2 제13항)은 규칙표에 넣지 않았다(불산입 구간을 상황 문장에 다 적지 않으면 정답이 틀림 — 회차 5 메모).
"""

from __future__ import annotations

import calendar
import datetime as _dt
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from . import holidays as HD

DATECALC_VERSION = "datecalc-1"
UNITS = ("day", "month", "year")
FIRST_DAY = ("excluded", "included")
END_RULE = ("extend", "no_extend")
WEEKDAY = "월화수목금토일"


@dataclass(frozen=True)
class Result:
    start: _dt.date  # 기산일(사건이 있은 날)
    count_from: _dt.date  # 센 첫날(초일 처리 뒤)
    raw_end: _dt.date  # 말일 처리 전 말일
    end: _dt.date  # 만료일(답)
    #: 말일 처리에서 넘긴 날 [(날짜, 이유)] — 연장 규칙일 때만 차고, 불연장 규칙은 raw_end 가 휴일이어도 빔
    skipped: tuple[tuple[_dt.date, str], ...] = field(default_factory=tuple)
    #: 불연장 규칙인데 말일이 토요일·공휴일인 경우 그 이유(풀이에 「연장하지 않음」을 적음). 아니면 None
    closed_kept: str | None = None

    @property
    def extended(self) -> bool:
        return bool(self.skipped)


def _add_months(d: _dt.date, n: int) -> tuple[int, int]:
    m0 = d.month - 1 + n
    return d.year + m0 // 12, m0 % 12 + 1


def calc(rule: Mapping[str, Any], start: _dt.date) -> Result:
    """규칙 행(value·unit·first_day·end_rule) + 기산일 → Result. 표 범위 밖이면 ValueError."""
    n, unit = int(rule["value"]), str(rule["unit"])
    first, end_rule = str(rule["first_day"]), str(rule["end_rule"])
    if unit not in UNITS or first not in FIRST_DAY or end_rule not in END_RULE or n < 1:
        raise ValueError(f"규칙 행 꼴: value={n} unit={unit} first_day={first} end_rule={end_rule}")
    if not HD.in_range(start):
        raise ValueError(f"기산일 {start} 이 공휴일 표 범위 밖")
    s = start + _dt.timedelta(days=1) if first == "excluded" else start
    if unit == "day":
        raw = s + _dt.timedelta(days=n - 1)
    else:
        y, m = _add_months(s, n if unit == "month" else 12 * n)
        last = calendar.monthrange(y, m)[1]
        raw = (
            _dt.date(y, m, s.day) - _dt.timedelta(days=1) if s.day <= last else _dt.date(y, m, last)
        )
    if not HD.in_range(raw):
        raise ValueError(f"말일 {raw} 이 공휴일 표 범위 밖")
    end = raw
    skipped: list[tuple[_dt.date, str]] = []
    kept: str | None = None
    if end_rule == "extend":
        while (why := HD.closed_why(end)) is not None:
            skipped.append((end, why))
            end = end + _dt.timedelta(days=1)
            if not HD.in_range(end):
                raise ValueError(f"연장된 만료일 {end} 이 공휴일 표 범위 밖")
    else:
        kept = HD.closed_why(raw)
    return Result(start, s, raw, end, tuple(skipped), kept)


def kdate(d: _dt.date, weekday: bool = True) -> str:
    """「2023년 5월 3일(수)」 꼴."""
    s = f"{d.year}년 {d.month}월 {d.day}일"
    return f"{s}({WEEKDAY[d.weekday()]})" if weekday else s
