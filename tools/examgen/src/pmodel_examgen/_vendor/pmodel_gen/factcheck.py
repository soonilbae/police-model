# vendored from: packages/pmodel-gen/src/pmodel_gen/factcheck.py
# sha256: 7e248a366a04d5c89b3fe3528df966f0f973322a3214707c1807f339075bb2ea
# SPDX-License-Identifier: Apache-2.0
"""사실 보존 결정적 검사 — 숫자 표기 정규화 `numnorm-1`(docs/design/generation-common.md §G7.2)과 다르게쓰기 C1 검사(docs/tools/rephrase.md §3.4).

이 파일의 정본은 생성 엔진(`packages/pmodel-gen`, 엔진 설계 Q-E5 (가) — 단계 2 에서 rephrase·qagen 의 바이트 같은 두 사본을 엔진 정본 한 곳으로 옮김)이고 도구는 `_vendor/pmodel_gen/factcheck.py` 기계 사본으로 쓴다. 등록 이름(검사 id `rp.*`)은 그대로.
표준 라이브러리만. 모든 함수는 순수·결정적.

v1 에서 가져온 것(D2-0054 — dsm/pipeline/stages/s03_augment/_s03lib/metrics.py): 슬롯마다 **검증기**를 붙여 유령 슬롯(`, 원`을 금액으로)을 막는 구조,
다중집합 비교(Counter — 셸 sort|uniq 금지), 「원문에 슬롯이 없으면 보존율은 정의되지 않음(1.0 이 아님)」. 버린 것: 사건번호·시각 슬롯(v1 은 다르게쓰기 평가축,
여기는 값 다중집합 하나로 합침), 보존율 점수(통과/탈락 판정만).
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

NUMNORM = "numnorm-2"
CHECKER_VERSION = "fc-10"
#: 「수치 + 경계어」 짝의 기본 경계어(config synth.legal_boundary_terms 가 덮음)
DEFAULT_BOUNDARY_TERMS = ("이상", "이하", "초과", "미만", "이내", "내지")
#: 출력 ÷ 원문 글자 수 허용 구간(계약 상수 — 파일럿 분포로 다음 판 조정)
LENGTH_RATIO = (0.5, 2.0)
#: 문체별 구간 — 적힌 문체만 이 값, 나머지는 LENGTH_RATIO(fc-5: 구조 요약은 항목으로 줄이므로 하한 0.35. 파일럿 구조 요약 탈락 분포)
LENGTH_RATIO_BY_STYLE = {"structured_summary": (0.35, 2.0)}
#: 극성(부정 표지 수) 허용 차이(계약 상수 — 0 = 같아야 함)
POLARITY_TOLERANCE = 0

_UNIT_WORDS = (
    "개월",
    "시간",
    "퍼센트",
    "프로",
    "년",
    "월",
    "일",
    "분",
    "초",
    "명",
    "회",
    "원",
    "세",
    "항",
    "호",
    "개",
    "건",
    "배",
    "%",
)
_UNIT_NORM = {"퍼센트": "%", "프로": "%"}
_MAG = {"천": 1_000, "백": 100, "십": 10, "만": 10_000, "억": 100_000_000}
_HAN_DIGIT = {
    "영": 0,
    "공": 0,
    "일": 1,
    "이": 2,
    "삼": 3,
    "사": 4,
    "오": 5,
    "육": 6,
    "칠": 7,
    "팔": 8,
    "구": 9,
}
_HANJA = str.maketrans(
    "一二三四五六七八九十百千萬億日年月時分", "일이삼사오육칠팔구십백천만억일년월시분"
)

_NUM = r"\d[\d,]*(?:\.\d+)?"
_UNIT_ALT = "|".join(sorted(_UNIT_WORDS, key=len, reverse=True))
# 숫자 + 한글 크기단위 묶음("1억 2천만") 뒤에 단위어
_MAGS = r"[천백십만억]+"
_AMOUNT = re.compile(
    rf"(?P<grp>{_NUM}(?:\s?{_MAGS}(?:\s?{_NUM}\s?(?:{_MAGS})?)*)?)\s?(?P<unit>{_UNIT_ALT})?"
)
# fc-8: 날짜 사이의 「?」(원천 변환에서 공백이 물음표로 온 「2016.?8.?17.」)도 공백으로, 뒤에 % 가 붙으면(「2005년 9.8%」) 날짜가 아니라 소수 비율
_DATE = re.compile(
    r"(?<!\d)(\d{4})[\s?]*[.\-년][\s?]*(\d{1,2})[\s?]*[.\-월][\s?]*(\d{1,2})[\s?]*일?(?![\d%])"
)
_YEARMONTH = re.compile(r"(?<!\d)(\d{4})\s*년\s*(\d{1,2})\s*월(?!\s*\d)")
_FRACTION = re.compile(rf"(?P<n>{_NUM})\s*분의\s*(?P<m>{_NUM})")
_RANGE = re.compile(rf"(?P<a>{_NUM})\s*[~∼-]\s*(?P<b>{_NUM})\s?(?P<u>{_UNIT_ALT})")
_SLASH_FRAC = re.compile(r"(?<![\d/])(\d{1,3})\s*/\s*(\d{1,3})(?![\d/])")
_ARTICLE = re.compile(
    r"제\s?(\d+)\s?조(?:\s?의\s?(\d+))?(?:\s?제\s?(\d+)\s?항)?(?:\s?제\s?(\d+)\s?호)?"
)
_HAN_NUM = re.compile(
    r"(?<![\d가-힣])(?P<n>[영공일이삼사오육칠팔구십백천만]+)(?P<sp>\s?)(?P<u>개월|시간|년|월|일|분|명|회|원|조|항|호|세)(?![가-힣])"
)
_LIST_HEAD = re.compile(r"^[ \t]*(?:\d{1,3}[.)]|[①-⑳㉑-㉟]|[가-하][.)])\s+", re.M)
# numnorm-2: 구조 번호(항·호·목, 동그라미 수, 글 안에 붙은 목록 번호)는 값이 아님 — 출력에 원문에 없는 번호가 새로 생길 때만 실패(check_numbers)
_CIRCLED = re.compile(r"[①-⑳㉑-㉟]")
_STRUCT_REF = re.compile(r"(?<![\d.])(?:제\s?)?(\d{1,3})\s?(?:항|호|목)(?!선|목)")
# fc-8: 뒤에 공백이 여럿이거나 익명 기호(○△)가 오는 「1)○○동」·「4)   초기부터」도 목록 번호
_INLINE_ENUM = re.compile(r"(?<![\d,])(?<!\d\.)(\d{1,2})[.)](?=\s{0,3}[가-힣\"“‘'(「○◎●△▲◇◆□■※])")
# fc-8: 판시사항 번호 「[1] 텔레비전방송」 — 줄머리·공백 둘 이상·문장 끝 뒤에서 한글이 이어질 때만 번호(논문의 인용 번호 「Version 2.7 [8] 또는」 은 값으로 둠)
_BRACKET_ENUM = re.compile(r"(?:^[ \t]*|(?<=\s\s)|(?<=[.다]\s))\[(\d{1,2})\](?=\s*[가-힣])", re.M)
# 370조각 파일럿(2026-11-12)에서 값으로 잘못 센 구조 번호: 절 번호 「2.3.1.」, 「제3장」·「(1단계」, 각주 표지 「판례38)」
_SECTION_NUM = re.compile(r"(?<!\d)(?<!\d\.)(\d{1,2}(?:\.\d{1,2}){1,3})\.(?!\d)")
# 별표·별지 번호, 괄호 목록 번호 「(5)」, 개정 이력 주석 「<2010. 5. 4. 개정>」(주석 전체가 값 비교 밖)
_ANNEX = re.compile(r"(?:별표|별지|서식)\s?(?:제\s?)?(\d{1,3})")
_PAREN_ENUM = re.compile(r"\((\d{1,2})\)")
_REVISION = re.compile(
    r"<[^<>\n]{0,40}(?:개정|신설|삭제|삭 제|본조신설|전문개정|제목개정)[^<>\n]{0,90}>"
)
# fc-8: 개정 날짜가 여럿인 주석(「<개정 2012. 10. 22., 2016. 1. 7., 2017. 1. 17.>」)과 대괄호 꼴(「[전문개정 2010. 6. 8.]」·「[제목개정 …]」)도 이력 주석
_REVISION_BRACKET = re.compile(
    r"\[(?:전문개정|제목개정|본조신설|전문신설|본조삭제)[^\[\]\n]{0,60}\]"
)
_UNIT_STRUCT = re.compile(
    r"(?<![\d.])(?:제\s?)?(\d{1,3})\s?(?:장|절|편|관|단계)(?![가-힣]*[원명년월일])"
)
_FOOTNOTE = re.compile(r"(?<=[가-힣」’”.,])(\d{1,3})\)")
# 줄머리 구조 번호: 제목 「### 5.」, 표 첫 칸 행 번호 「| 1 |」(다른 칸의 수는 값으로 둠)
_HEAD_NUM = re.compile(r"^[ \t]*(?:#+[ \t]*(\d{1,3})[.)]|\|[ \t]*(\d{1,3})[ \t]*(?=\|))", re.M)
_NATIVE = {
    "한": 1,
    "두": 2,
    "세": 3,
    "네": 4,
    "다섯": 5,
    "여섯": 6,
    "일곱": 7,
    "여덟": 8,
    "아홉": 9,
    "열": 10,
}
_NATIVE_NUM = re.compile(
    r"(?<![가-힣])(?P<n>다섯|여섯|일곱|여덟|아홉|한|두|세|네|열)\s?(?P<u>개|명|건|가지|번|곳|군데|차례|사람)(?!째)"
)


def nfkc(s: str) -> str:
    return unicodedata.normalize("NFKC", s)


def prep(s: str) -> str:
    """비교용 글 — NFKC(전각 → 반각) 뒤 한자 수사·단위를 한글로(글자 수·위치 불변)."""
    return nfkc(s).translate(_HANJA)


def norm_ws(s: str) -> str:
    """비교용 — NFC + 모든 공백(줄바꿈 포함)을 한 칸으로."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip()


def fix_fullwidth(text: str) -> str:
    """출력 글 고침(numnorm-1 ①) — 전각 숫자·％·～ 만 반각으로. 표기 차이(1,000 대 1천)는 글을 바꾸지 않음."""
    table = {ord(c): ord(c) - 0xFEE0 for c in "０１２３４５６７８９"}
    table.update({ord("％"): ord("%"), ord("～"): ord("~")})
    return text.translate(table)


def _parse_amount(grp: str) -> float | None:
    """`1억 2천만` → 120000000. 숫자·크기단위(천백십만억)만. 숫자도 단위도 없으면 None."""
    total = section = 0.0
    num: float | None = None
    seen = False
    for tok in re.findall(rf"{_NUM}|[천백십만억]", grp):
        seen = True
        if tok[0].isdigit():
            num = float(tok.replace(",", ""))
            continue
        m = _MAG[tok]
        if tok in "천백십":
            section += (1.0 if num is None else num) * m
        else:
            val = section + (num if num is not None else 0.0)
            total += (val if val else 1.0) * m
            section = 0.0
        num = None
    total += section + (num if num is not None else 0.0)
    return total if seen else None


def _fmt(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else repr(round(v, 6))


def _han_value(s: str) -> int | None:
    """한글 수사(삼십일·이천이십사) → 정수. 자릿값(십백천만) 없이 한 글자면 None(「사회」 오인 방지 — 호출부가 따로 처리)."""
    if not s:
        return None
    total = sec = 0
    cur: int | None = None
    for ch in s:
        if ch in _HAN_DIGIT:
            cur = _HAN_DIGIT[ch]
        else:
            m = _MAG[ch]
            if ch == "만":
                total += (sec + (cur if cur is not None else 0) or 1) * m
                sec, cur = 0, None
            else:
                sec += (1 if cur is None else cur) * m
                cur = None
    return total + sec + (cur if cur is not None else 0)


@dataclass(frozen=True)
class Value:
    token: str  # 정규화한 값 글자: "30일" · "12000원" · "2024-03-01" · "F:1/3" · "5%"
    start: int
    end: int


def values(text: str) -> list[Value]:
    """numnorm-1 비교용 값 목록(원문 위치 포함). 줄머리 목록 번호는 뺌."""
    t = prep(text)
    taken = [False] * len(t)
    out: list[Value] = []

    def claim(m: re.Match[str], token: str) -> bool:
        if any(taken[m.start() : m.end()]):
            return False
        for i in range(m.start(), m.end()):
            taken[i] = True
        out.append(Value(token, m.start(), m.end()))
        return True

    for m in _LIST_HEAD.finditer(t):  # 목록 번호 자리는 값이 아님
        for i in range(m.start(), m.end()):
            taken[i] = True
    for m in _ARTICLE.finditer(t):  # 조문 번호는 값이 아님(no_new_entities 가 따로 봄)
        for i in range(m.start(), m.end()):
            taken[i] = True
    for rx in (
        _REVISION,
        _REVISION_BRACKET,
    ):  # 개정 이력 주석 — 안의 날짜도 값이 아님(날짜보다 먼저)
        for m in rx.finditer(t):
            for i in range(m.start(), m.end()):
                taken[i] = True
    for m in _DATE.finditer(t):
        if not (
            1 <= int(m.group(2)) <= 12 and 1 <= int(m.group(3)) <= 31
        ):  # 「2009년 17.1」 같은 소수는 날짜가 아님
            continue
        claim(m, f"D:{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}")
    for m in _YEARMONTH.finditer(t):
        claim(m, f"D:{int(m.group(1)):04d}-{int(m.group(2)):02d}")
    for i in _struct_spans(
        text, t
    ):  # 구조 번호 자리는 값이 아님(날짜 뒤 — 「2024. 3. 1.」을 먼저 잡음)
        taken[i] = True
    for m in _RANGE.finditer(t):  # 3~5년 → {3년, 5년}
        if any(taken[m.start() : m.end()]):
            continue
        u = _UNIT_NORM.get(m.group("u"), m.group("u"))
        for i in range(m.start(), m.end()):
            taken[i] = True
        out.append(
            Value(
                f"{_fmt(float(m.group('a').replace(',', '')))}{u}",
                m.start(),
                m.start() + len(m.group("a")),
            )
        )
        out.append(
            Value(
                f"{_fmt(float(m.group('b').replace(',', '')))}{u}",
                m.end() - len(m.group("u")) - len(m.group("b")),
                m.end(),
            )
        )
    for m in _FRACTION.finditer(t):
        claim(
            m,
            f"F:{_fmt(float(m.group('m').replace(',', '')))}/{_fmt(float(m.group('n').replace(',', '')))}",
        )
    for m in _SLASH_FRAC.finditer(t):
        claim(m, f"F:{int(m.group(1))}/{int(m.group(2))}")
    for m in _HAN_NUM.finditer(t):
        n, u = m.group("n"), m.group("u")
        if (
            m.group("sp") and len(n) == 1
        ):  # 「이 일」(this work)·「삼 년」 구분 불가 — 띄운 한 글자 수사는 보지 않음
            continue
        if len(n) == 1 and n in _HAN_DIGIT:
            if (
                u
                in (
                    "회",
                    "조",
                    "항",
                    "호",
                    "분",
                )
            ):  # 「사회」·「일조」·「사항」·「이호」·「구분」(= 9분 오인, fc-10) 방지 — 한 글자 수사 + 회·조·항·호·분 은 수로 보지 않음
                continue
        elif not any(c in n for c in "십백천만") and len(n) > 1:
            continue
        v = _han_value(n)
        if v is None:
            continue
        claim(m, f"{v}{_UNIT_NORM.get(u, u)}")
    for m in _NATIVE_NUM.finditer(t):  # 고유어 수사 「두 개」 → 2개
        u = m.group("u")
        claim(m, f"{_NATIVE[m.group('n')]}{u if u in _UNIT_WORDS else ''}")
    for m in _AMOUNT.finditer(t):
        v = _parse_amount(m.group("grp"))
        if v is None or any(taken[m.start() : m.end()]):
            continue
        for i in range(m.start(), m.end()):
            taken[i] = True
        unit = m.group("unit") or ""
        out.append(Value(f"{_fmt(v)}{_UNIT_NORM.get(unit, unit)}", m.start(), m.end()))
    out.sort(key=lambda v: (v.start, v.end))
    return out


def _circled_spans(text: str) -> list[tuple[int, int, int]]:
    """동그라미 수(①~⑳·㉑~㉟)의 (시작, 끝, 값) — prep 뒤 글 기준. NFKC 가 맨 숫자(⑪ → 「11」)로 바꾸므로 원문에서 찾되, 동그라미 사이의 글을 따로
    prep 해 자리를 셈(fc-8 — 전에는 글 전체의 글자 수가 prep 뒤와 같을 때만 찾아 ⑩ 이상이 든 글에서는 동그라미 수를 통째로 못 찾고 값으로 셌다)."""
    spans: list[tuple[int, int, int]] = []
    pos = last = 0
    for m in _CIRCLED.finditer(text):
        pos += len(prep(text[last : m.start()]))
        num = nfkc(m.group(0))
        spans.append((pos, pos + len(num), int(num)))
        pos += len(num)
        last = m.end()
    return spans


def _struct_spans(text: str, t: str) -> list[int]:
    """구조 번호가 차지한 글자 위치 — prep 뒤 글(t) 기준. 동그라미 수는 NFKC 가 맨 숫자로 바꾸므로 원문에서 찾음(`_circled_spans`)."""
    idx: list[int] = []
    for a, b, _n in _circled_spans(text):
        idx += range(a, b)
    for rx in (
        _STRUCT_REF,
        _INLINE_ENUM,
        _BRACKET_ENUM,
        _SECTION_NUM,
        _UNIT_STRUCT,
        _FOOTNOTE,
        _ANNEX,
        _PAREN_ENUM,
    ):
        for m in rx.finditer(t):
            idx += range(m.start(), m.end())
    for m in _HEAD_NUM.finditer(t):
        g = 1 if m.group(1) is not None else 2
        idx += range(m.start(g), m.end(g))
    return idx


def struct_numbers(text: str) -> set[int]:
    """구조 번호(항·호·목·동그라미 수·목록 번호)의 수 집합 — 새 번호 검사용."""
    t = prep(text)
    out: set[int] = {n for _a, _b, n in _circled_spans(text)}
    # 날짜 안의 수(「2016. 8. 17. 원고」 의 「17.」)는 목록 번호가 아님 — 원천이 날짜 사이를 「?」 로 깨뜨려 날짜로 못 읽힌 쪽과 출력의 정상 날짜가 어긋나지 않게(fc-8)
    in_date = [False] * len(t)
    for rx in (_DATE, _YEARMONTH):
        for dm in rx.finditer(t):
            for i in range(dm.start(), dm.end()):
                in_date[i] = True
    for rx in (
        _STRUCT_REF,
        _INLINE_ENUM,
        _BRACKET_ENUM,
        _UNIT_STRUCT,
        _FOOTNOTE,
        _ANNEX,
        _PAREN_ENUM,
    ):
        out |= {int(m.group(1)) for m in rx.finditer(t) if not in_date[m.start(1)]}
    out |= {int(x) for m in _SECTION_NUM.finditer(t) for x in m.group(1).split(".")}
    out |= {int(x) for x in re.findall(r"^[ \t]*(\d{1,3})[.)]", t, re.M)}
    out |= {int(m.group(1) or m.group(2)) for m in _HEAD_NUM.finditer(t)}
    return out


def _split_unit(tok: str) -> tuple[str, str] | None:
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(\D*)", tok)
    return (m.group(1), m.group(2)) if m else None


def _pair_unitless(missing: dict[str, int], added: dict[str, int]) -> None:
    """단위 없는 값과 같은 수의 단위 붙은 값을 짝지어 지움(「2이상」 ↔ 「2개 이상」·「두 개 이상」) — 제자리 수정."""
    for a, b in ((missing, added), (added, missing)):
        for k in list(a):
            su = _split_unit(k)
            if su is None or su[1]:
                continue
            for k2 in sorted(b):
                su2 = _split_unit(k2)
                if su2 is not None and su2[0] == su[0] and su2[1]:
                    n = min(a[k], b[k2])
                    a[k] -= n
                    b[k2] -= n
                    for d, kk in ((a, k), (b, k2)):
                        if d[kk] <= 0:
                            del d[kk]
                    if k not in a:
                        break


def value_counter(text: str) -> Counter[str]:
    return Counter(v.token for v in values(text))


def counter_diff(a: Counter[str], b: Counter[str]) -> dict[str, int]:
    """a 에 있고 b 에 모자란 몫(양수만)."""
    return {k: n - b.get(k, 0) for k, n in sorted(a.items()) if n > b.get(k, 0)}


# ───────────────────────────── 검사 ─────────────────────────────


@dataclass
class CheckResult:
    check: str
    status: str  # pass | fail | skip
    detail: str = ""

    @property
    def failed(self) -> bool:
        return self.status == "fail"


def repeat_tolerant_added(a: Counter[str], added: dict[str, int]) -> dict[str, int]:
    """인용 + 풀이 꼴(법령 quoted_explain)·구조 요약(소제목이 항목의 값을 되풀이)에서 같은 값이 원문보다 더 자주 나오는 것은 새 값이 아님 — 원문에 그 값이 한 번이라도
    있으면 초과분을 지우고, 원문에 없는 값만 남김(fc-8·fc-10)."""
    return {k: n for k, n in added.items() if a.get(k, 0) == 0}


#: fc-10 — 되풀이된 값의 일부 손실 허용: 원문에 같은 값이 이만큼 이상 나오고 출력에 한 번이라도 남아 있으며 잃은 수가 원문 수의 절반 이하일 때
#: (판결문이 같은 금액·기간을 되풀이하는데 풀어 쓰며 한두 번 합침 — 독립 감사 40건: 숫자 오탐 8건 중 5건이 이 꼴). 원문에 두 번만 나오는 값의 한 번 손실은 여전히 탈락.
REPEAT_LOSS_MIN_SRC = 3


def repeat_tolerant_missing(
    a: Counter[str], b: Counter[str], missing: dict[str, int]
) -> dict[str, int]:
    """원문에서 3번 이상 되풀이된 값이 출력에 1번 이상 남았고 잃은 수가 원문 수의 절반 이하면 손실로 세지 않음(완전히 사라진 값·두 번만 나온 값은 그대로 남김)."""
    return {
        k: n
        for k, n in missing.items()
        if not (a.get(k, 0) >= REPEAT_LOSS_MIN_SRC and b.get(k, 0) >= 1 and n <= a[k] // 2)
    }


def _split_digit_runs(missing: dict[str, int], added: dict[str, int]) -> None:
    """이어 붙은 긴 숫자열(PDF 표를 펴며 칸 사이 공백이 사라진 「956843863691644」)을 출력이 칸마다 나눠 쓴 값들(956·843·863·691·644)로 짝지어 지움 — 제자리 수정.
    원문의 숫자열(숫자만 6자 이상)이 출력의 숫자만인 값들의 이어 붙임(순서 무관 분할)과 같을 때만."""
    for tok in [k for k in list(missing) if k.isdigit() and len(k) >= 6]:
        pool = Counter({k: n for k, n in added.items() if k.isdigit() and len(k) <= 6})

        def split(s: str, left: Counter[str]) -> list[str] | None:
            if not s:
                return []
            for k in sorted(left, key=len, reverse=True):
                if left[k] > 0 and s.startswith(k):
                    left[k] -= 1
                    rest = split(s[len(k) :], left)
                    if rest is not None:
                        return [k, *rest]
                    left[k] += 1
            return None

        parts = split(tok, pool)
        if parts is None:
            continue
        missing[tok] -= 1
        if missing[tok] <= 0:
            del missing[tok]
        for k in parts:
            added[k] -= 1
            if added[k] <= 0:
                del added[k]


def value_diff(
    a: Counter[str], b: Counter[str], *, allow_repeat: bool = False
) -> tuple[dict[str, int], dict[str, int]]:
    """check_numbers 의 값 다중집합 차이 (빠진 값, 새로 생긴 값) — 단위 없는 값 짝짓기·이어 붙은 숫자열 풀이·되풀이 허용을 모두 적용한 뒤."""
    missing, added = counter_diff(a, b), counter_diff(b, a)
    _pair_unitless(missing, added)
    _split_digit_runs(missing, added)
    missing = repeat_tolerant_missing(a, b, missing)
    if allow_repeat:
        added = repeat_tolerant_added(a, added)
    return missing, added


def check_numbers(src: str, out: str, *, allow_repeat: bool = False) -> CheckResult:
    """rp.numbers — 값 다중집합(원문 ⊆ 출력, 새 값 없음). `allow_repeat` = 법령 인용 + 풀이 꼴: 원문에 있는 값이 출력에 더 자주 나오는 것은 허용(원문에 없는 값은 그대로 탈락)."""
    a, b = value_counter(src), value_counter(out)
    missing, added = value_diff(a, b, allow_repeat=allow_repeat)
    new_struct = sorted(struct_numbers(out) - struct_numbers(src))
    if not a and not b and not new_struct:
        return CheckResult("rp.numbers", "skip", "원문에 값 없음(1.0 이 아님)")
    if missing or added or new_struct:
        return CheckResult(
            "rp.numbers",
            "fail",
            f"원문에만 {missing} · 출력에만 {added} · 새 구조 번호 {new_struct}",
        )
    return CheckResult("rp.numbers", "pass")


def boundary_pairs(text: str, terms: Iterable[str]) -> Counter[tuple[str, str]]:
    t = prep(text)
    alt = "|".join(sorted({re.escape(x) for x in terms}, key=len, reverse=True))
    rx = re.compile(rf"^\s?(?:{alt})")
    pairs: Counter[tuple[str, str]] = Counter()
    for v in values(text):
        m = rx.match(t[v.end : v.end + 4])
        if m:
            pairs[(v.token, m.group(0).strip())] += 1
    return pairs


def check_boundary_pairs(src: str, out: str, terms: Iterable[str]) -> CheckResult:
    a, b = boundary_pairs(src, terms), boundary_pairs(out, terms)
    if not a:
        return CheckResult("rp.boundary_pairs", "skip", "원문에 수치+경계어 짝 없음")
    lost = {f"{k[0]}+{k[1]}": n - b.get(k, 0) for k, n in a.items() if n > b.get(k, 0)}
    if lost:
        return CheckResult("rp.boundary_pairs", "fail", f"출력에 없는 짝 {lost}")
    return CheckResult("rp.boundary_pairs", "pass")


_MODALITY = {
    "obligation": re.compile(r"(?:하여야|해야)(?!\s*(?:할|하는)\s*지)"),
    # 「하여서는/해서는」 는 뒤에 부정이 이어질 때만 금지(fc-5) — 「~에 대해서는」「~에 한해서는」 은 주제 표지라 아님
    "prohibition": re.compile(
        r"아니\s*된다|아니\s*되|안\s*된다|안\s*됩|(?:하여서는|해서는)\s*(?:아니|안|못|결코|절대)|할\s*수\s*없|하지\s*못|금지"
    ),
    "permission": re.compile(
        r"할\s*수\s*있|수\s*있(?:다|으며|는|습니다)|하여도\s*된다|해도\s*된다|허용"
    ),
    # 간주 — 「~로 본다/봄」 과 「간주한다/간주하여」 는 한 갈래(fc-5: 서로 바꿔 써도 변화가 아님). 「것으로 보아」 는 「~로 미루어 보아」 인 근거 표지가
    # 대부분이라(파일럿 출력에서 확인) 넣지 않음, 「~로 봄이 상당하다」 같은 판단 문형도 뒤에 한글이 이어지면 뺌
    "deeming": re.compile(r"(?:것으로|으로|로)\s*(?:본다|봄(?![가-힣]))|간주|추정"),
}


def modality_classes(text: str) -> set[str]:
    t = norm_ws(text)
    return {k for k, rx in _MODALITY.items() if rx.search(t)}


def check_modality(src: str, out: str) -> CheckResult:
    a, b = modality_classes(src), modality_classes(out)
    if not a and not b:
        return CheckResult("rp.modality", "skip", "양태 표지 없음")
    if a != b:
        return CheckResult("rp.modality", "fail", f"원문 {sorted(a)} ≠ 출력 {sorted(b)}")
    return CheckResult("rp.modality", "pass")


_NEG = re.compile(
    r"아니\s?(?:하|한|함|다|되|된|면|며)|않|못\s?(?:하|한|함)|없|불가|금지|아닌|부정|반대"
)


def negation_count(text: str) -> int:
    return len(_NEG.findall(norm_ws(text)))


def check_polarity(src: str, out: str) -> CheckResult:
    a, b = negation_count(src), negation_count(out)
    if a == 0 and b == 0:
        return CheckResult("rp.polarity", "skip", "부정 표지 없음")
    if abs(a - b) > POLARITY_TOLERANCE:
        return CheckResult("rp.polarity", "fail", f"부정 표지 수 원문 {a} ≠ 출력 {b}")
    return CheckResult("rp.polarity", "pass")


_PROVISO_SRC = re.compile(r"다만|단서|그러하지\s*아니하다|그러하지\s*아니한")
_PROVISO_OUT_STRICT = re.compile(r"다만|단서")
_PROVISO_OUT_OK = re.compile(
    r"다만|단서|단,|예외|제외|그러나|하지만|한해|에 한하여|그러하지\s*아니"
)


def check_proviso(src: str, out: str) -> CheckResult:
    s, o = norm_ws(src), norm_ws(out)
    has = bool(_PROVISO_SRC.search(s))
    if has and not _PROVISO_OUT_OK.search(o):
        return CheckResult("rp.proviso", "fail", "원문의 단서(다만…)가 출력에 없음")
    if not has and _PROVISO_OUT_STRICT.search(o):
        return CheckResult("rp.proviso", "fail", "원문에 없는 단서(다만…)가 출력에 생김")
    return CheckResult("rp.proviso", "pass" if has else "skip", "" if has else "단서 없음")


_LAW_NAME = re.compile(
    r"[가-힣]{1,20}(?:법률|시행령|시행규칙|법|규칙|규정|훈령|예규)(?=[^가-힣]|$|[은는이가을를에의과와도로])"
)
#: 「법」으로 끝나지만 법령 이름이 아닌 일반어(접미 일치로 뺌)
_NOT_LAW = (
    "방법",
    "문법",
    "용법",
    "해법",
    "수법",
    "기법",
    "비법",
    "합법",
    "불법",
    "위법",
    "적법",
    "탈법",
    "편법",
    "사법",
    "입법",
    "원칙법",
)
_QUOTED_NAME = re.compile(r"「([^」]{2,40})」")
# 사람 이름 꼴(fc-5 — 정밀하게): 흔한 성으로 시작하는 한글 2~4 음절 낱말이 ⓐ 직함(씨·경위·…·검사·판사·변호사) 바로 앞이거나
# ⓑ 피고인·원고·피해자·피의자·고소인 + 공백 바로 뒤일 때만. 조사·어미로 끝나는 낱말과 일반어는 뺌(fc-4 는 「퇴직하는」「공무원은」「본인이」 를 이름으로 셈).
_SURNAMES_COMPOUND = ("황보", "남궁", "제갈", "선우", "독고", "사공", "서문", "동방")
_SURNAMES = "김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구민진나지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용예경봉사부"
#: 이름 자리(성 뒤)에 흔히 쓰는 글자 — 이름 뒤 글자가 모두 여기 있어야 이름 꼴로 봄(「제출 검사」「신체 검사」「오간 경위」 같은 일반어를 거름. 지어낸 이름은 흔한 글자를 쓰므로 그대로 잡힘)
_GIVEN = frozenset(
    "가강건경계관광교구국규균근기길나남녀다단담대도동두라래량령로록룡리린림마만미민범병보봉빈산상새서석선설성세소솔수숙순슬승시식아애양언여연영예옥완용우욱운원유윤율은응이익인일임장재정조종주준지진찬창채천철춘충태택하한해혁현형혜호홍화환활황회효훈휘희흥"
)
_TITLES = "변호사|총경|경감|경정|경위|경사|경장|순경|검사|판사|씨"
_SURNAME_ALT = "|".join((*_SURNAMES_COMPOUND, *_SURNAMES))
_PERSON_A = re.compile(
    rf"(?<![가-힣])((?:{_SURNAME_ALT})[가-힣]{{1,3}})\s?({_TITLES})(?![가-힣]{{0,2}}(?:하|한|함|할|되|된|받|앗|름))"
)
_PERSON_B = re.compile(
    r"(?:피고인|원고|피해자|피의자|고소인)\s+"
    rf"((?:{_SURNAME_ALT})[가-힣]{{1,3}}?)(?:은|는|이|가|을|를|의|에게|에|도|와|과|께서|으로|로|에서|만)?(?![가-힣])"
)
#: 조사·용언 어미로 끝나는 낱말은 이름이 아님
_PERSON_BAD_END = (
    "은", "는", "이", "가", "을", "를", "의", "에", "로", "도", "와", "과", "만", "에서", "에게",
    "하는", "한", "할", "한다", "된", "되는", "하여", "해", "하고", "하며", "인", "서", "고", "며", "면", "라", "나",
)  # fmt: skip
#: 직함 앞에 붙어도 이름이 아닌 일반어(성 글자로 시작하는 흔한 낱말)
_PERSON_STOP = frozenset(
    {
        "본인", "측은", "에게", "에서", "이다", "이며", "등이", "또는", "및의", "에대", "의대",
        "공무원", "국가", "경찰", "경찰관", "사법경찰관", "수사", "수사관", "사법", "부장", "차장", "수석", "선임",
        "담당", "주임", "소속", "신고", "사건", "해당", "일부", "기소", "고소", "원심", "소송", "전담", "특별",
        "현직", "퇴직", "주심", "재판", "조사", "감사", "감찰", "지검", "고검", "지청", "공판", "공소", "정당",
        "관할", "당직", "경무", "지방", "고등", "대법", "상급", "하급", "전임", "후임", "임시", "한국", "국선",
        "사선", "공동", "주무", "소관", "기관", "관계", "구속", "인사", "경우", "기간", "주로", "나중", "도중", "장소", "우선", "서면", "신청", "원칙", "방법", "문제", "경위", "성명", "고용", "민사", "형사",
    }
)  # fmt: skip


def _person_ok(n: str) -> bool:
    given = n[2:] if n.startswith(_SURNAMES_COMPOUND) else n[1:]
    return (
        2 <= len(n) <= 4
        and n not in _PERSON_STOP
        and not n.endswith(_PERSON_BAD_END)
        and all(c in _GIVEN for c in given)
    )


def article_tokens(text: str) -> set[str]:
    t = nfkc(text)
    out = set()
    for m in _ARTICLE.finditer(t):
        out.add("제" + m.group(1) + "조" + (f"의{m.group(2)}" if m.group(2) else ""))
    return out


def law_names(text: str) -> set[str]:
    t = unicodedata.normalize("NFC", text)
    found = {m.group(0) for m in _LAW_NAME.finditer(t)}
    found = {n for n in found if not n.endswith(_NOT_LAW)}
    return found | {m.group(1) for m in _QUOTED_NAME.finditer(t)}


def person_names(text: str) -> set[str]:
    """사람 이름 꼴(fc-5) — 직함 바로 앞 낱말 · 피고인/원고/… + 공백 뒤 낱말(3 음절, 복성이면 4)."""
    t = unicodedata.normalize("NFC", text)
    # 외자 이름(2 음절)은 「씨」 앞에서만 — 「경우 검사」 「소유 판사」 류 일반어를 막음
    out = {
        m.group(1)
        for m in _PERSON_A.finditer(t)
        if _person_ok(m.group(1)) and (len(m.group(1)) >= 3 or m.group(2) == "씨")
    }
    for m in _PERSON_B.finditer(t):
        n = m.group(1)
        if _person_ok(n) and (len(n) == 3 or (len(n) == 4 and n.startswith(_SURNAMES_COMPOUND))):
            out.add(n)
    return out


def check_no_new_entities(src: str, out: str, *, known_names: Iterable[str] = ()) -> CheckResult:
    """원문에 없는 조문·법령 이름·사람 이름 꼴이 출력에 없음. `known_names` = 원문 약칭의 정식 이름(law_full_name 표)."""
    s = norm_ws(src)
    new_art = sorted(article_tokens(out) - article_tokens(src))
    ok_names = set(known_names)
    new_law = sorted(
        n for n in law_names(out) - law_names(src) if n not in ok_names and norm_ws(n) not in s
    )
    new_person = sorted(n for n in person_names(out) - person_names(src) if n not in s)
    if new_art or new_law or new_person:
        return CheckResult(
            "rp.no_new_entities",
            "fail",
            f"새 조문 {new_art} · 새 법령 이름 {new_law} · 새 사람 이름 {new_person}",
        )
    return CheckResult("rp.no_new_entities", "pass")


_QUOTE_SEGS = (
    re.compile(r"「([^」]+)」"),
    re.compile(r"“([^”]+)”"),
    re.compile(r"\"([^\"]+)\""),
)
LAW_QUOTE_MIN = 8


def quoted_segments(text: str) -> list[str]:
    segs: list[str] = []
    for rx in _QUOTE_SEGS:
        segs += [m.group(1) for m in rx.finditer(text)]
    return [s for s in segs if len(norm_ws(s)) >= LAW_QUOTE_MIN]


def check_law_verbatim(src: str, out: str) -> CheckResult:
    """법령·행정규칙 quoted_explain — 따옴표로 묶은 조문 인용은 원문에 공백 차이만 있고 글자가 같아야 함(인용이 하나는 있어야 함)."""
    segs = quoted_segments(out)
    if not segs:
        return CheckResult(
            "rp.law_verbatim", "fail", "조문 인용(따옴표 묶음, 8자 이상)이 하나도 없음"
        )
    s = norm_ws(src)
    bad = [x[:30] for x in segs if norm_ws(x) not in s]
    if bad:
        return CheckResult("rp.law_verbatim", "fail", f"원문에 없는 인용 {bad[:3]}")
    return CheckResult("rp.law_verbatim", "pass")


def length_range(style: str | None = None) -> tuple[float, float]:
    """문체별 출력÷원문 글자 수 허용 구간 — 표에 없으면 LENGTH_RATIO."""
    return LENGTH_RATIO_BY_STYLE.get(style or "", LENGTH_RATIO)


def check_length_ratio(src: str, out: str, style: str | None = None) -> CheckResult:
    n = max(1, len(src))
    r = len(out) / n
    lo, hi = length_range(style)
    if not lo <= r <= hi:
        return CheckResult("rp.length_ratio", "fail", f"출력/원문 글자 수 {r:.2f} ∉ [{lo}, {hi}]")
    return CheckResult("rp.length_ratio", "pass")


# ───────────────────────────── 자연스러움(fc-3 — 생성 공통 §G7 판 2.2) ─────────────────────────────

#: 어체 혼용 — 소수 어체의 최소 문장 수·최소 몫(파일럿 분포로 다음 판 조정)
MIX_MIN_COUNT = 2
MIX_MIN_SHARE = 0.2
#: 기대 어체 위반 — 분류된 문장이 이만큼은 있어야 다수결을 믿음
LEVEL_MIN_SENTENCES = 3
#: 반복 문장 — 공백 정규화 뒤 최소 글자 수 · 출력 최소 횟수(원문은 이 횟수 미만이어야 함)
REPEAT_MIN_CHARS = 20
REPEAT_MIN_COUNT = 2
#: 원문의 되풀이 문장과 닮았으면(자카드 ≥ 이 값) 옮긴 반복으로 봄 — 기준이 되는 원문 문장의 최소 글자 수
REPEAT_SRC_SIM = 0.5
REPEAT_SRC_DUP_MIN_CHARS = 10
SPEECH_LEVELS = ("handa", "hamnida")

_CJK = re.compile(r"[\u4e00-\u9fff]")
_KANA = re.compile(r"[\u3040-\u30ff]")
_QUOTE_JP = re.compile("「[^」]*」")
_FENCE = re.compile(r"```.*?```", re.S)
_INLINE_CODE = re.compile(r"`[^`\n]*`")
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
_END_HAMNIDA = re.compile(r"(?:니다|니까|세요|요)[.!?]$")
_END_HANDA = re.compile(r"다[.!?]$")
_END_PUNCT = re.compile(r"[.!?]$")
_CLOSERS = " \t)]}'\"”’』"
_LATIN = re.compile(r"[A-Za-z]{3,}")


def _sentences(text: str, *, strip_quotes: bool) -> list[str]:
    """문장 조각 — 코드 블록·인라인 코드·마크다운 표 줄은 뺌, strip_quotes 면 「…」 인용도 뺌. 마침표류 뒤 공백·줄바꿈에서 자름."""
    t = _INLINE_CODE.sub(" ", _FENCE.sub("\n", unicodedata.normalize("NFC", text)))
    t = "\n".join(ln for ln in t.split("\n") if not ln.lstrip().startswith("|"))
    if strip_quotes:
        t = _QUOTE_JP.sub(" ", t)
    return [x for x in (s.strip() for s in _SENT_SPLIT.split(t)) if x]


def _ending_kind(sent: str) -> str | None:
    """합니다체 = 니다·니까·세요·요 + 문장부호 · 한다체 = 다 + 문장부호(니다 제외). 그 밖은 None."""
    s = sent.rstrip(_CLOSERS)
    if _END_HAMNIDA.search(s):
        return "hamnida"
    if _END_HANDA.search(s):
        return "handa"
    return None


def speech_level_counts(text: str) -> dict[str, int]:
    """어체별 문장 수 {handa, hamnida} — 「…」 인용·표·코드를 뺀 글에서."""
    c = Counter(_ending_kind(x) for x in _sentences(text, strip_quotes=True))
    return {"handa": c["handa"], "hamnida": c["hamnida"]}


def _bigrams(s: str) -> set[str]:
    t = "".join(s.split())
    return {t[i : i + 2] for i in range(len(t) - 1)}


def _bigram_sim(a: str, b: str) -> float:
    x, y = _bigrams(a), _bigrams(b)
    return len(x & y) / max(1, len(x | y))


#: fc-10 — 출력의 되풀이 문장이 원문의 되풀이 문장(「이 규칙은 발령한 날부터 시행한다.」 가 부칙마다)을 풀어 쓴 것이면 허용: 원문 되풀이 문장의 글자 2-그램이 출력 문장에 이만큼
#: 이상 들어 있고(포함 몫) 그 문장이 원문에서 나온 횟수가 출력 횟수 이상일 때
REPEAT_DUP_CONTAIN = 0.4
#: 출력 문장과 거의 같은 원문 문장(2-그램 자카드 ≥ 이 값)이 있으면 「옮긴 문장」 — 원문에서 나온 횟수보다 많이 되풀이하면 탈락
REPEAT_NEAR_SAME = 0.7


def _nows(s: str) -> str:
    return "".join(s.split())


def repeated_sentences(src: str, out: str) -> list[str]:
    """출력에 20자 이상 문장이 2번 이상 나오는데 원문에서는 2번 미만인 것(문장 = 마침표류로 끝나는 조각).
    예외: ① 원문에 되풀이되는 문장(10자 이상, 2번 이상 — 공백 차이는 무시)과 글자 2-그램 자카드 ≥ 0.5 로 닮은 문장은 원문의 반복을 옮긴 것(부칙
    「이 규칙은 발령한 날부터 시행한다.」 가 여러 번). ② (fc-10) 원문에 거의 같은 문장(자카드 ≥ 0.7)이 없는 풀이 문장이 원문 되풀이 문장 하나를 그대로 담거나 절반 가까이
    다시 쓴 것(포함 몫 ≥ 0.4)이고 그 원문 문장이 출력에서의 횟수 이상 되풀이됐으면 — 되풀이된 조항마다 같은 풀이가 붙은 것이라 허용. 원문에 한 번뿐인 문장을
    출력이 되풀이하면 그대로 탈락."""

    def sents(t: str, min_chars: int) -> list[str]:
        return [
            n
            for x in _sentences(t, strip_quotes=False)
            if _END_PUNCT.search(x.rstrip(_CLOSERS)) and len(n := norm_ws(x)) >= min_chars
        ]

    a = Counter(_nows(x) for x in sents(src, REPEAT_MIN_CHARS))
    b = Counter(sents(out, REPEAT_MIN_CHARS))
    all_src = sents(src, REPEAT_SRC_DUP_MIN_CHARS)
    dup_n = Counter(_nows(x) for x in all_src)
    src_dups = {_nows(x): x for x in all_src if dup_n[_nows(x)] >= REPEAT_MIN_COUNT}
    bad: list[str] = []
    for k, n in b.items():
        if n < REPEAT_MIN_COUNT or a.get(_nows(k), 0) >= REPEAT_MIN_COUNT:
            continue
        if any(_bigram_sim(k, d) >= REPEAT_SRC_SIM for d in src_dups.values()):
            continue
        near = sum(1 for x in all_src if _bigram_sim(k, x) >= REPEAT_NEAR_SAME)
        if near:  # 원문에 거의 같은 문장이 있음 — 원문에서 나온 횟수만큼만 허용(위 ①이 이미 되풀이 문장은 처리)
            bad.append(k)
            continue
        bk = _bigrams(k)
        if any(
            dup_n[nk] >= n
            and len(_bigrams(d) & bk) / max(1, len(_bigrams(d))) >= REPEAT_DUP_CONTAIN
            for nk, d in src_dups.items()
        ):
            continue
        bad.append(k)
    return sorted(bad)


def foreign_script(src: str, out: str) -> str | None:
    """원문보다 한자(U+4E00–9FFF)가 많거나 원문에 없는 가나(U+3040–30FF)가 있으면 이유 글, 아니면 None."""
    why = []
    ho, hs = len(_CJK.findall(out)), len(_CJK.findall(src))
    if ho > hs:
        why.append(f"원문에 없는 한자 {ho - hs}자(출력 {ho} > 원문 {hs})")
    ka = len(_KANA.findall(out))
    if ka and not _KANA.search(src):
        why.append(f"원문에 없는 가나 {ka}자")
    return "; ".join(why) or None


def fluency_signals(src: str, out: str, *, speech_level: str | None = None) -> dict[str, Any]:
    """자연스러움 신호 수 — foreign_script·mixed_level·wrong_level 은 0/1, repeated 는 반복 문장 수,
    new_latin_words 는 원문에 없는 영문 낱말(3자 이상) 수로 **기록 전용**(탈락 아님 — 정당한 용어가 많음)."""
    lv = speech_level_counts(out)
    n = lv["handa"] + lv["hamnida"]
    mino = min(lv.values())
    ls = speech_level_counts(src)
    ns = ls["handa"] + ls["hamnida"]
    src_mixed = (
        ns > 0 and min(ls.values()) >= MIX_MIN_COUNT and min(ls.values()) / ns >= MIX_MIN_SHARE
    )
    # fc-10: 원문 자체가 두 어체를 섞어 쓴 글(면담·답변 기록 등)이면 출력이 그대로 따라 섞은 것은 혼용 결함이 아님
    mixed = int(n > 0 and mino >= MIX_MIN_COUNT and mino / n >= MIX_MIN_SHARE and not src_mixed)
    other = {"handa": "hamnida", "hamnida": "handa"}.get(speech_level or "")
    wrong = int(
        other is not None and n >= LEVEL_MIN_SENTENCES and lv[other] > lv[str(speech_level)]
    )
    sw = {w.casefold() for w in _LATIN.findall(src)}
    return {
        "foreign_script": int(foreign_script(src, out) is not None),
        "mixed_level": mixed,
        "wrong_level": wrong,
        "repeated": len(repeated_sentences(src, out)),
        "new_latin_words": len({w.casefold() for w in _LATIN.findall(out)} - sw),
        "classified": n,
        "handa": lv["handa"],
        "hamnida": lv["hamnida"],
    }


def check_fluency(src: str, out: str, *, speech_level: str | None = None) -> CheckResult:
    """rp.fluency — ⓐ 새 외국 문자 ⓑ 어체 혼용(소수 ≥ 2 문장·≥ 20%) ⓒ 기대 어체와 다수가 다름(분류 ≥ 3 문장) ⓓ 원문에 없는 문장 반복.
    분류된 문장이 2 개 미만이고 ⓐ·ⓓ 도 없으면 skip(판단하기엔 짧음)."""
    sig = fluency_signals(src, out, speech_level=speech_level)
    why: list[str] = []
    fs = foreign_script(src, out)
    if fs:
        why.append(f"a 외국 문자: {fs}")
    if sig["mixed_level"]:
        why.append(f"b 어체 혼용: 한다체 {sig['handa']} · 합니다체 {sig['hamnida']}")
    if sig["wrong_level"]:
        want = "한다체" if speech_level == "handa" else "합니다체"
        why.append(
            f"c 기대 어체({want})와 다수가 다름: 한다체 {sig['handa']} · 합니다체 {sig['hamnida']}"
        )
    rep = repeated_sentences(src, out)
    if rep:
        why.append(f"d 반복 문장 {len(rep)}개: {rep[0][:30]!r}")
    if why:
        return CheckResult("rp.fluency", "fail", " · ".join(why))
    if sig["classified"] < 2:
        return CheckResult("rp.fluency", "skip", "분류된 문장이 2 개 미만 — 판단하기엔 짧음")
    return CheckResult("rp.fluency", "pass")


# ───────────────────────────── 조건·표·형식 찌꺼기 (fc-6, 2026-11-12 — 독립 감사가 찾은 결함 갈래) ─────────────────────────────
# 독립 감사(blind, 통과분의 33~47% 가 결함)에서 숫자·경계어·양태·부정·단서 검사가 못 잡은 갈래: 조건·요건 구절이 빠지거나 바뀜 · 표 줄이 줄거나 늘어남 ·
# 글자 그대로의 「\n」·`<rewritten>` 같은 형식 찌꺼기. 조건·표는 config `fact_checks` 의 짧은 이름(`conditions`·`table_rows`)으로 켜고, 형식 찌꺼기는 항상 켬.

#: 조건·요건 구절 갈래 — (id, 패턴, 방향, 허용 감소 나눔수). 원문에 있는 구절이 같은 갈래로 출력에 남아야 한다.
#: 방향 "drop" = 출력이 원문보다 적을 때만 탈락(문장을 풀어 쓰면 늘 수 있음) · "both" = 늘어도 탈락(제한·예외·전제는 새로 생기면 뜻이 바뀜).
#: 허용 감소 = 원문 수 // 나눔수(0 이면 한 개도 못 잃음) — 경우·때 는 문장을 합치며 한두 개 줄 수 있어 긴 글에서만 느슨히.
#: 갈래 안의 표현은 서로 바꿔 써도 같음(「필요한 때」 ↔ 「필요하다고 인정하는 때」, 「경우」 ↔ 「때」 ↔ 「~다면」) — 한 낱말의 개수가 아니라 갈래의 수를 비교.
COND_NEED = r"필요(?:한|할)\s*(?:때|경우)|필요하(?:다고\s*(?:인정|판단)(?:하는|되는|할)\s*(?:때|경우)|면|다면)"
COND_PURPOSE = r"기\s*위(?:하여|해서?)(?![가-힣])"  # 동사 목적(「~하기 위하여」)만 — 「~를 위한/위해」 는 명사구라 풀어 쓰며 흔히 오감
COND_WHEN = (
    r"(?:한|인|는|할|된|될|던|있는|없는)\s*경우(?:에(?:는|도)?)?"
    r"|(?:하는|한|할|될|되는|인|있는)\s*때(?:에는|에|는)?(?![가-힣])"
    r"|(?:다|라)면(?![가-힣])"
)
COND_ONLY = r"에\s*한(?:하여|해)(?:서는|는)?|한정(?:하여|한다|된|하는)"
COND_EXCL = r"제외"
COND_NEAR = r"인근|부근|근처|인접"
COND_UNLESS = r"없는\s*한|(?:이유|사유|사정)\s*없이|(?:아니하|않)는\s*한"
CONDITION_FAMILIES: tuple[tuple[str, str, str, int], ...] = (
    ("need", COND_NEED, "both", 0),
    ("purpose", COND_PURPOSE, "drop", 0),
    ("when", COND_WHEN, "drop", 5),
    ("only", COND_ONLY, "both", 0),
    ("exclusion", COND_EXCL, "both", 0),
    ("near", COND_NEAR, "drop", 0),
    ("unless", COND_UNLESS, "both", 0),
)
_COND_RX = {k: re.compile(p) for k, p, _m, _t in CONDITION_FAMILIES}
CONDITION_LABEL = {
    "need": "「필요한 때·필요하다고 인정하는 때」",
    "purpose": "「~하기 위하여」(목적)",
    "when": "「~한 경우·~할 때·~라면」(조건)",
    "only": "「~에 한하여」(한정)",
    "exclusion": "「제외」(예외)",
    "near": "「인근·부근」(장소 한정)",
    "unless": "「~없는 한·사유 없이」(전제)",
}


def condition_counts(text: str) -> dict[str, int]:
    t = norm_ws(text)
    return {k: len(rx.findall(t)) for k, rx in _COND_RX.items()}


def condition_diffs(src: str, out: str, *, repeat_cap: int = 1) -> dict[str, tuple[int, int]]:
    """갈래 → (원문 수, 출력 수) — 탈락 판정에 걸린 갈래만. `repeat_cap` = 출력이 원문 수의 몇 배까지 허용인지(「both」 갈래의 위쪽 한계 — 법령 인용 + 풀이는 2:
    인용 안 한 번 + 풀이 안 한 번. 원문에 없던 갈래가 생기면 배수와 무관하게 탈락)."""
    a, b = condition_counts(src), condition_counts(out)
    bad: dict[str, tuple[int, int]] = {}
    for k, _p, mode, tol in CONDITION_FAMILIES:
        allowed = a[k] // tol if tol else 0
        if b[k] < a[k] - allowed or (mode == "both" and b[k] > a[k] * repeat_cap):
            bad[k] = (a[k], b[k])
    return bad


def check_conditions(src: str, out: str, *, repeat_cap: int = 1) -> CheckResult:
    """rp.conditions — 조건·요건 구절(필요한 때·~하기 위하여·~한 경우·~에 한하여·제외·인근·~없는 한)의 갈래별 수가 보존되는지. 원문·출력 어디에도 없으면 skip."""
    a, b = condition_counts(src), condition_counts(out)
    if not any(a.values()) and not any(b.values()):
        return CheckResult("rp.conditions", "skip", "조건 구절 없음")
    bad = condition_diffs(src, out, repeat_cap=repeat_cap)
    if bad:
        return CheckResult(
            "rp.conditions",
            "fail",
            " · ".join(f"{CONDITION_LABEL[k]} 원문 {x}→출력 {y}" for k, (x, y) in bad.items()),
        )
    return CheckResult("rp.conditions", "pass")


def table_rows(text: str) -> int:
    """마크다운 표의 내용 줄 수 — `|` 로 시작하고 구분줄(`---`)·빈 칸 줄(`| | |`)이 아닌 줄(PDF 에서 온 빈 표 칸 줄은 지워도 뜻이 같음)."""
    n = 0
    for ln in text.split("\n"):
        s = ln.strip()
        if s.startswith("|") and re.sub(r"[|\-:\s]", "", s):
            n += 1
    return n


def check_table_rows(src: str, out: str) -> CheckResult:
    """rp.table_rows — 표 내용 줄 수가 원문과 같은지(표는 글자 그대로 옮기도록 지시했음). 원문에 표 줄이 없으면 skip(출력의 새 표는 보지 않음)."""
    a, b = table_rows(src), table_rows(out)
    if a == 0:
        return CheckResult("rp.table_rows", "skip", "원문에 표 줄 없음")
    if a != b:
        return CheckResult("rp.table_rows", "fail", f"표 내용 줄 수 원문 {a} ≠ 출력 {b}")
    return CheckResult("rp.table_rows", "pass")


#: 형식 찌꺼기 — 원문에 같은 표지가 없는데 출력에만 생기면 탈락. (이름, 패턴)
_ARTIFACTS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("글자 그대로의 \\n·\\t", re.compile(r"\\[nrt]")),
    (
        "출력 꼬리표 <rewritten> 꼴",
        re.compile(
            r"</?(?:rewritten|rewrite|rewritten_text|text|output|answer|result|response|draft|original|summary|assistant|json)\s*/?>",
            re.I,
        ),
    ),
    ("프롬프트 꼬리표 <원문> 꼴", re.compile(r"</?(?:원문|후보|보존 목록|지난초안|기계 검사)>")),
    ("라벨 [정답] 꼴", re.compile(r"\[(?:정답|질문|답변|원문|출력|후보)\]")),
    ("JSON 껍데기", re.compile(r'^\s*\{\s*"(?:text|question|statement|answer)"\s*:', re.M)),
)


def artifact_hits(text: str) -> dict[str, list[str]]:
    return {name: [m.group(0) for m in rx.finditer(text)] for name, rx in _ARTIFACTS}


def check_format_artifacts(src: str, out: str) -> CheckResult:
    """rp.format_artifacts — 글자 그대로의 「\\n」·`<rewritten>`·`<원문>`·`[정답]`·JSON 껍데기가 출력에만 있음(원문에 같은 표지가 있으면 그 수만큼은 허용)."""
    a, b = artifact_hits(src), artifact_hits(out)
    bad = [
        f"{name} {len(b[name])}개(예 {b[name][0]!r})"
        for name, _rx in _ARTIFACTS
        if len(b[name]) > len(a[name])
    ]
    if bad:
        return CheckResult("rp.format_artifacts", "fail", " · ".join(bad))
    return CheckResult("rp.format_artifacts", "pass")


# ───────────────────────────── 얼버무림·법령 용어·구조 덧붙임·깨진 글자 (fc-7, 2026-11-13 — 독립 감사 2인 일치 53/60 에서 판정이 놓친 결함 갈래) ─────────────────────────────
# 독립 감사(blind 2인)가 교차 판정 통과분에서 찾은 결함: ⓐ 정도어·완곡 표현(다소·아주·전혀·일부·대체로, 「~것으로 알려진다/보인다」「~경우가 많다」「~할 수 있다」)이
# 빠져 조심스러운 주장이 단정으로 바뀜 ⓑ 개정·시행 문언(「…로 한다」→「변경한다」, 「시행한다」→「효력을 발휘한다」, 「폐지한다」→「대체한다」)과 법률 용어(지급제시→제시, 손괴→손상)·
# 정의된 용어(「언어적 통제」→「말로」)가 바뀜 ⓒ 원문에 없는 소제목·목록 기호 ⓓ 깨진 글자·오타(「싞은」). 오프라인 재현으로 감사 일치 통과분의 오탐이 0 인 문턱만 켰다(docs/tools/rephrase.md §3.4).
# hedges·legal_terms 는 config `fact_checks` 의 짧은 이름으로 켜고, structure_added·broken_chars 는 항상 켬.


def _key(t: str) -> str:
    """비교용 — 한글·영숫자만(공백·구두점·따옴표·마크다운 기호 차이를 지움)."""
    return re.sub(r"[^가-힣A-Za-z0-9]", "", nfkc(t))


_HL = r"(?<![가-힣])"  # 낱말 시작(「송달일부터」 속 「일부」 같은 합성어 오탐 방지)
#: 얼버무림 갈래 — (id, 패턴, 쉬운 말 이름, 새로 생기면 탈락). 갈래 안 표현은 서로 바꿔 써도 같음(다소≈약간≈어느 정도, 대체로≈대개≈대부분, 매우≈아주≈극히).
#: 원문 갈래 수보다 출력이 적으면 탈락(문장을 합쳐 줄었어도 얼버무림은 남겨야 함 — 감사 통과분의 낱말 오탐 0).
HEDGE_CLASSES: tuple[tuple[str, str, str, bool], ...] = (
    ("slight", _HL + r"(?:다소간?|약간|조금|어느\s*정도)", "「다소·약간·어느 정도」", False),
    ("intens", _HL + r"(?:매우|아주|극히|몹시|대단히|굉장히|무척|퍽)", "「매우·아주·극히」", False),
    ("great", _HL + r"상당히", "「상당히」", False),
    ("none", _HL + r"(?:전혀|결코|절대로?)", "「전혀·결코·절대」", False),
    # fc-9: 「아무런 거리낌이나 망설임이 없었고」 → 「거리낌이나 망설임이 없었고」 — 부정을 세게 하는 낱말이 빠진 것(감사 일치 결함)
    ("anyneg", _HL + r"아무런", "「아무런」", False),
    ("almost", _HL + r"거의", "「거의」", False),
    ("general", _HL + r"(?:대체로|대개는?|대부분)", "「대체로·대개·대부분」", False),
    ("main", _HL + r"주로", "「주로」", False),
    ("part", _HL + r"일부(?!\s*(?:를\s*)?(?:다음과|개정))", "「일부」", False),
    ("rel", _HL + r"(?:비교적|상대적(?:으로|인))", "「비교적·상대적으로」", False),
    ("some", _HL + r"(?:때로는?|때때로|가끔|간혹|이따금)", "「때로·가끔·간혹」", False),
    ("maybe", _HL + r"(?:아마|어쩌면|다분히)", "「아마·어쩌면」", False),
    ("often", _HL + r"(?:흔히|종종|자주|빈번(?:히|하게))", "「흔히·종종·자주」", False),
    # fc-9: 「많은 경우에」 도 같은 갈래 — 「대체로」(general)와 다른 갈래라 서로 바꿔 쓰면 탈락(감사 일치 결함: 많은 경우에 → 대체로)
    (
        "freq",
        r"경우(?:가|도|는)\s*(?:많|적|드물)|(?:많은|적은|드문)\s*경우|경향",
        "「~경우가 많다·많은 경우에·~경향이 있다」",
        False,
    ),
    # fc-9: 변화의 빠르기·방식 부사 — 수량 변화를 꾸미는 것이라 빠지면 변화의 성격이 바뀜(감사 일치 결함: 급작스럽게 삭제). 갈래 안은 바꿔 써도 같음
    (
        "sudden",
        _HL
        + r"(?:급작스(?:럽게|레)|갑자기|돌연|느닷없이|급격(?:히|하게)|급속(?:히|하게)|급(?:증|감|변)(?:하|한|함|했|해|되|된))",
        "「급작스럽게·급격히·갑자기·급증」",
        False,
    ),
    (
        "gradual",
        _HL + r"(?:점차|점점|서서히|차츰|차차|점진적(?:으로|인)|꾸준히)",
        "「점차·서서히·점점」",
        False,
    ),
    (
        "epi",
        r"(?:으로|로)\s*알려|알려(?:진다|졌다|져\s*있)|(?:것으로|듯|로|으로)\s*보(?:인|이|여)|(?:추정|추측|추론|예상|전망)(?:되|된)|(?:생각|여겨|판단)(?:되|된|진)",
        "「~것으로 알려진다·보인다·추정된다」",
        True,
    ),
    (
        "poss",
        r"가능성(?:이|은|도)\s*(?:있|높|크|낮|인정|없)|여지|우려(?:가|도|는)\s*(?:있|높|크)",
        "「~가능성이 있다·~할 여지」",
        True,
    ),
)
_HEDGE_RX = {k: re.compile(p) for k, p, _l, _a in HEDGE_CLASSES}
_HEDGE_LABEL = {k: lab for k, _p, lab, _a in HEDGE_CLASSES} | {"canmod": "「~할 수 있다」"}
_CANMOD = re.compile(r"([가-힣])\s*수\s*(?:도\s*)?있")


def hedge_counts(text: str) -> dict[str, int]:
    """갈래 → 수. canmod = 「~ㄹ 수 있다」(받침 ㄹ + 수 있) — 허용 양태는 rp.modality 가 갈래 유무만 보므로 여기서 수를 본다."""
    t = norm_ws(text)
    c = {k: len(rx.findall(t)) for k, rx in _HEDGE_RX.items()}
    c["canmod"] = sum(1 for m in _CANMOD.finditer(t) if (ord(m.group(1)) - 0xAC00) % 28 == 8)
    return c


#: fc-10 — 판단·추정 동사의 능동형(「정당행위로 판단하여」). 원문이 능동·명사형(「판단, 불기소 의견」)으로 결론을 말했는데 출력이 피동(「판단되어」)으로 바꾼 것은 새 완곡 표현이 아님
_EPI_ACTIVE = re.compile(
    r"(?:추정|추측|추론|예상|전망|생각|판단|판정|인정|결론)\s*(?:하(?:여|였|고|면|며|니|는|기|지|다|겠)|한다|했|함|[,，])"
)


def hedge_diffs(src: str, out: str) -> dict[str, tuple[int, int, str]]:
    """갈래 → (원문 수, 출력 수, 종류) — 종류 lost(출력이 적음) · half(「할 수 있다」 가 절반 미만) · added(원문에 없던 완곡 표현이 생김)."""
    a, b = hedge_counts(src), hedge_counts(out)
    bad: dict[str, tuple[int, int, str]] = {}
    active = len(_EPI_ACTIVE.findall(norm_ws(src)))
    for k, _p, _l, add in HEDGE_CLASSES:
        if b[k] < a[k]:
            bad[k] = (a[k], b[k], "lost")
        elif add and a[k] == 0 and b[k] > 0:
            if k == "epi" and b[k] <= active:  # 원문의 능동형 결론 수만큼은 피동형으로 바꿔 쓴 것
                continue
            bad[k] = (a[k], b[k], "added")
    if b["canmod"] * 2 < a["canmod"]:
        bad["canmod"] = (a["canmod"], b["canmod"], "half")
    return bad


def check_hedges(src: str, out: str) -> CheckResult:
    """rp.hedges — 정도어·완곡 표현(다소·아주·전혀·일부·대체로·「~것으로 알려진다/보인다」·「~경우가 많다」·「~할 수 있다」)의 갈래별 수가 보존되는지.
    줄면 탈락, 「~것으로 보인다」·「~가능성이 있다」 류가 원문에 없는데 생겨도 탈락(단정↔완곡 바꿈). 원문·출력 어디에도 없으면 skip."""
    a, b = hedge_counts(src), hedge_counts(out)
    if not any(a.values()) and not any(b.values()):
        return CheckResult("rp.hedges", "skip", "얼버무림 표현 없음")
    bad = hedge_diffs(src, out)
    if bad:
        return CheckResult(
            "rp.hedges",
            "fail",
            " · ".join(
                f"{_HEDGE_LABEL[k]} 원문 {x}→출력 {y}" + ("(새로 생김)" if kind == "added" else "")
                for k, (x, y, kind) in bad.items()
            ),
        )
    return CheckResult("rp.hedges", "pass")


#: 개정·시행 문언 어간 — 「시행한다·시행된다·시행하는」 처럼 어간 뒤에 하/한/함/되/된/됨 이 붙은 것을 센다(능동↔피동은 같음, 다른 낱말로 바꾸면 탈락)
AMEND_STEMS = ("개정", "폐지", "신설", "삭제", "시행", "준용")
_AMEND_RX = {s: re.compile(s + r"(?:하|한|함|되|된|됨)") for s in AMEND_STEMS}
#: 「"A"를 "B"로 한다」 · 「제7조를 다음과 같이 한다」 형 개정 문언 — 법령·행정규칙 층에서만
_AMEND_REPLACE = re.compile(
    r"[」”\"'’]\s*(?:으)?로\s*(?:한다|하고|하며|하되)|다음과\s*같이\s*(?:한다|하고|하며|하되)"
)
#: 법령 아닌 층에서는 조문·법령 이름이 든 문장(「법령 문장」)의 개정 어간만 셈
_STATUTE_SENT = re.compile(r"제\s?\d+\s?조|「[^」]{2,40}」|(?:법|령|규칙|규정)\s*\(")
#: 다르게 말하면 안 되는 법률 용어 — (패턴, 이름). 공백을 지운 글에서 원문 수보다 출력이 적으면 탈락. 일반어(고의·처분·피해자·수사 …)는 감사 통과분에서도 바뀌어 넣지 않음
LEGAL_TERMS: tuple[tuple[str, str], ...] = (
    (r"지급제시", "지급제시"),
    (r"손괴", "손괴"),
    (r"대위변제", "대위변제"),
    (r"물상대위", "물상대위"),
    (r"방해배제청구권", "방해배제청구권"),
    (r"수인\(受忍\)|受忍|수인(?:한도|할수)", "수인(受忍)"),
    (r"정당행위|정당방위|긴급피난", "위법성조각 사유(정당행위·정당방위·긴급피난)"),
    (r"종범|방조범|교사범|공동정범|공범", "공범 종류(종범·방조범·교사범·공동정범)"),
    (r"업무상과실치[사상]{1,2}|과실치[사상]{1,2}", "업무상과실치사상"),
    (r"구성요건|위법성조각|책임조각", "범죄성립 요건(구성요건·위법성조각·책임조각)"),
    (r"공소시효|공소제기|기소유예|선고유예|집행유예|약식명령|즉결심판", "공소·재판 용어"),
    (r"현행범|긴급체포|임의동행|불심검문|압수수색|구속적부심|영장실질심사", "강제·임의수사 용어"),
    (r"파기환송|파기자판|즉시항고|준항고|재항고", "불복 절차 용어"),
    (r"몰수|추징|누범|경합범|상습범|미수범", "형벌·죄수 용어"),
    (r"석명", "석명"),
    (r"사회안전상", "사회안전상"),
)
_LEGAL_TERM_RX = tuple((re.compile(p), name) for p, name in LEGAL_TERMS)
_QUO = "「“\"‘'『"
_QUC = "」”\"’'』"
#: 정의 문형 — 「"X"란 …」 · 「"X"라 한다/함/칭한다」 · 「이하 "X"」. X 가 출력에 남아야 함
_DEFINED = (
    re.compile(
        rf"[{_QUO}]([^{_QUC}\n]{{2,20}})[{_QUC}]\s*(?:이?란|(?:이?라|이?라고)\s*(?:한다|함|칭한다|칭함|부른다))"
    ),
    re.compile(rf"이하\s*[{_QUO}]([^{_QUC}\n]{{2,20}})[{_QUC}]"),
)


def _nows(t: str) -> str:
    return re.sub(r"\s+", "", nfkc(t))


def defined_terms(text: str) -> list[str]:
    seen: dict[str, None] = {}
    for rx in _DEFINED:
        for m in rx.finditer(nfkc(text)):
            seen.setdefault(m.group(1).strip(), None)
    return list(seen)


# ── fc-9 (판 2.10) 바꿔 쓰면 안 되는 말의 갈래 · 개정 이력 표지·항 번호 · 표지된 전문 용어 ──
# 독립 감사(blind 2인 일치 결함 11/40)의 법령 인용 + 풀이 3건·그 밖 2건: 풀이에서 위촉→임명 · 발령한 날→공포된 날 · 시ㆍ도경찰청장/경찰청장→청장 · 30일 이내→한 달 안에 ·
# 인용 밖으로 나간 단서 · 억제이론의 핵심어 「가시성」→「모습」. 인용 + 풀이 꼴은 인용에 원문 낱말이 그대로 남아 있어 글 전체의 낱말 수로는 바뀐 것이 안 보이므로
# 「인용 하나 + 그 풀이 한 문장」 짝마다 따로 본다(원문에 이미 있던 「 」 — 법령 이름 — 는 짝이 아님).
#: 서로 바꿔 쓰면 안 되는 낱말 갈래 — (id, 쉬운 말 이름, ((낱말 이름, 패턴, 줄어들면 탈락 여부), ...)). 패턴은 norm_ws(NFKC) 글에서 찾음.
#: 원문에 갈래 낱말이 하나라도 있을 때만 봄 · 원문 수보다 줄면 탈락(줄어도 되는 시행은 「…한다」 류가 따로 봄) · 원문에 없던 낱말이 새로 생겨도 탈락.
SWAP_CLASSES: tuple[tuple[str, str, tuple[tuple[str, str, bool], ...]], ...] = (
    (
        "appoint",
        "위촉·임명·선임",
        (
            ("위촉", r"위촉", True),
            ("임명", r"임명", True),
            ("선임", r"선임", True),
            ("해촉", r"해촉", True),
            ("해임", r"해임", True),
        ),
    ),
    (
        "effect",
        "발령·공포·시행",
        (
            ("발령", r"발령", True),
            ("공포", r"공포(?!심|감|증)", True),
            ("시행", r"시행(?!령|규칙|세칙|착오)", False),
        ),
    ),
    (
        "head",
        "경찰청장·시·도경찰청장·청장",
        (
            ("경찰청장", r"(?<![가-힣ㆍ·])경찰청장", True),
            ("시·도경찰청장", r"도경찰청장", True),
            ("청장(그냥)", r"(?<![가-힣])청장", True),
        ),
    ),
    (
        "promptly",
        "지체 없이·즉시",
        (
            ("지체 없이", r"지체\s*없이", True),
            ("즉시", r"즉시(?!항고)|즉각|곧바로", True),
        ),
    ),
)
_SWAP_RX = tuple(
    (cid, label, tuple((n, re.compile(p), lost) for n, p, lost in mem))
    for cid, label, mem in SWAP_CLASSES
)

#: 기간 말 — 「N + 단위」와 우리말 기간(한 달·한 해·일주일·반년·하루·열흘 …). 단위가 바뀐 풀이(30일 이내 → 한 달 안에)를 잡는다. 날짜(「8월 17일」·「2016년」)는 기간이 아님
_DUR_NUM = re.compile(
    r"(?<![\d.])(?<!월\s)(?<!월)(\d{1,3}(?:\.\d+)?)\s*(개월|주일|일|시간)|(?<![\d.])(\d{1,2})\s*년(?!\s*\d{1,2}\s*월)(?!도)"
)
_DUR_WORD = (
    (
        re.compile(r"(?<![가-힣])(한|두|세|석|네|넉)\s*달"),
        {"한": 1, "두": 2, "세": 3, "석": 3, "네": 4, "넉": 4},
        "개월",
    ),
    (re.compile(r"(?<![가-힣])(한|두|세|네)\s*해"), {"한": 1, "두": 2, "세": 3, "네": 4}, "년"),
)
_DUR_FIXED = (
    (re.compile(r"일주일"), (1.0, "주일")),
    (re.compile(r"반\s*년"), (0.5, "년")),
    (re.compile(r"(?<![가-힣])하루"), (1.0, "일")),
    (re.compile(r"이틀"), (2.0, "일")),
    (re.compile(r"사흘"), (3.0, "일")),
    (re.compile(r"나흘"), (4.0, "일")),
    (re.compile(r"열흘"), (10.0, "일")),
    (re.compile(r"보름"), (15.0, "일")),
)


def durations(text: str) -> set[tuple[float, str]]:
    """글에 든 기간 표현을 (수, 단위) 집합으로 — 「30일」(30, 일) · 「한 달」(1, 개월) · 「6개월」(6, 개월). 단위 변환은 하지 않음(30일 ≠ 한 달)."""
    t = norm_ws(nfkc(text))
    res: set[tuple[float, str]] = set()
    for m in _DUR_NUM.finditer(t):
        if m.group(1) is not None:
            res.add((float(m.group(1)), m.group(2)))
        else:
            res.add((float(m.group(3)), "년"))
    for rx, tbl, unit in _DUR_WORD:
        for m in rx.finditer(t):
            res.add((float(tbl[m.group(1)]), unit))
    for rx, val in _DUR_FIXED:
        if rx.search(t):
            res.add(val)
    return res


def _fmt_dur(d: tuple[float, str]) -> str:
    n, u = d
    return f"{int(n) if n == int(n) else n}{u}"


def _swap_counts(text: str) -> dict[str, dict[str, int]]:
    t = norm_ws(nfkc(text))
    return {cid: {n: len(rx.findall(t)) for n, rx, _l in mem} for cid, _lab, mem in _SWAP_RX}


def swap_problems(src: str, out: str) -> list[str]:
    """바꿔 쓰면 안 되는 낱말 갈래 — 원문에 든 갈래 낱말이 출력에서 줄었거나, 원문에 없던 같은 갈래의 다른 낱말이 출력에 생김(글 전체 수 기준)."""
    a, b = _swap_counts(src), _swap_counts(out)
    res: list[str] = []
    for cid, label, mem in _SWAP_RX:
        if not any(a[cid].values()):
            continue
        present = [n for n, _rx, _l in mem if a[cid][n]]
        for n, _rx, lost in mem:
            x, y = a[cid][n], b[cid][n]
            if lost and y < x:
                res.append(f"「{n}」 원문 {x}→출력 {y}({label}은 서로 바꿔 쓰지 않음)")
            elif x == 0 and y > 0:
                res.append(
                    f"원문에 없는 「{n}」 이(가) 출력에 {y}곳(원문에는 {'·'.join(present)}만 있음 — {label}은 서로 바꿔 쓰지 않음)"
                )
    return res


_QPAIR = re.compile(r"「([^」\n]{8,})」([^「\n]*)")
_EXPL_END = re.compile(r"^.*?다\.")


def quote_pairs(src: str, out: str) -> list[tuple[str, str]]:
    """출력의 「인용 + 풀이 한 문장」 짝 — 모델이 새로 붙인 「 」(원문에 같은 「…」 가 없는 것)만. 풀이 = 닫는 」 뒤에서 첫 「…다.」 문장(없으면 줄 끝, 200자까지)."""
    s = nfkc(src)
    pairs: list[tuple[str, str]] = []
    for m in _QPAIR.finditer(nfkc(out)):
        q = m.group(1)
        if f"「{q}」" in s:
            continue
        rest = m.group(2).strip()
        e = _EXPL_END.match(rest)
        pairs.append((q, (e.group(0) if e else rest)[:200]))
    return pairs


def pair_problems(src: str, out: str) -> list[str]:
    """인용 + 풀이 짝마다: ① 같은 갈래의 다른 낱말로 바꿈(위촉→임명·발령→공포·경찰청장→청장·지체 없이→즉시) ② 풀이에 인용에 없는 기간 표현(30일 이내 → 한 달 안에)."""
    res: list[str] = []
    for q, e in quote_pairs(src, out):
        qc, ec = _swap_counts(q), _swap_counts(e)
        for cid, label, mem in _SWAP_RX:
            inq = {n for n, _rx, _l in mem if qc[cid][n]}
            ine = {n for n, _rx, _l in mem if ec[cid][n]}
            new = sorted(ine - inq)
            if inq and new:
                res.append(
                    f"인용 「{_cut(q, 24)}」 의 {'·'.join(sorted(inq))} 을(를) 풀이에서 {'·'.join(new)} 으로 바꿈({label}은 서로 바꿔 쓰지 않음)"
                )
        dq = durations(q)
        units = {u for _n, u in dq}
        for d in sorted(durations(e) - dq):
            if (
                dq and d[1] not in units
            ):  # 인용에 기간이 있는데 풀이가 다른 단위로 말함(30일 → 한 달)
                res.append(
                    f"인용 「{_cut(q, 24)}」 의 기간({'·'.join(_fmt_dur(x) for x in sorted(dq))})을 풀이에서 「{_fmt_dur(d)}」 로 바꿈(일·주·개월·년 단위를 바꿔 쓰지 않음)"
                )
    return list(dict.fromkeys(res))


def proviso_outside_quote(src: str, out: str) -> int:
    """법령 인용 + 풀이 꼴에서 **인용이 「다만」 단서 바로 앞에서 끝나** 단서가 인용 밖(풀이)으로 나간 곳의 수 — 원문의 단서 문장 머리가 출력의 어느 인용에도 없고,
    어떤 인용이 원문에서 그 단서 바로 앞 문장으로 끝날 때만 셈(원문을 그대로 옮긴 출력·인용을 아예 안 쓴 출력은 해당 없음)."""
    s = norm_ws(nfkc(src))
    quotes = [norm_ws(q) for q, _e in quote_pairs(src, out)]
    n = 0
    for m in re.finditer(r"다만", s):
        head = s[m.start() : m.start() + 10]
        if any(head in q for q in quotes):
            continue
        if any(
            (i := s.find(q)) >= 0 and re.fullmatch(r"\s*[.。]?\s*", s[i + len(q) : m.start()])
            for q in quotes
        ):
            n += 1
    return n


#: 개정 이력 표지(「<개정 2012. 10. 22.>」·「[전문개정 2010. 6. 8.]」)와 항 번호(①~㉟) — 줄글로 풀며 지우는 일이 잦음(수치 검사는 이력 표지를 값 밖에 둠)
def revision_tags(text: str) -> Counter[str]:
    t = nfkc(text)
    c: Counter[str] = Counter()
    for rx in (_REVISION, _REVISION_BRACKET):
        for m in rx.finditer(t):
            c[_nows(m.group(0))] += 1
    return c


def circled_numbers(text: str) -> Counter[int]:
    return Counter(n for _a, _b, n in _circled_spans(text))


def mark_problems(src: str, out: str) -> list[str]:
    """원문의 개정 이력 표지·항 번호(①~)가 출력에서 줄었는지 — 줄면 사람이 읽을 이유 목록."""
    res: list[str] = []
    ta, tb = revision_tags(src), revision_tags(out)
    lost_tags = [k for k, n in ta.items() if tb.get(k, 0) < n]
    if lost_tags:
        n = sum(ta[k] - tb.get(k, 0) for k in lost_tags)
        res.append(f"개정 이력 표지 {n}개가 출력에 없음(예 {lost_tags[0][:30]})")
    ca, cb = circled_numbers(src), circled_numbers(out)
    lost_c = sorted(k for k, n in ca.items() if cb.get(k, 0) < n)
    if lost_c:
        res.append(
            f"항 번호 {'·'.join(chr(0x245F + k) if 1 <= k <= 20 else str(k) for k in lost_c[:8])} 이(가) 출력에 없음"
        )
    return res


#: 원문이 따옴표(‘ ’·「 」·“ ”)로 묶은 짧은 명사구 — 전문 용어·핵심어로 보고 출력에 그대로 남겨야 함(말하는 문장 「…하자」·「…이다」 꼴은 뺌)
_MARKED = (
    re.compile(r"‘([^’\n]{2,14})’"),
    re.compile(r"「([^」\n]{2,14})」"),
    re.compile(r"“([^”\n]{2,14})”"),
)
_MARKED_OK = re.compile(r"[가-힣A-Za-z0-9ㆍ·\- ]+")
_MARKED_VERBISH = re.compile(r"[다자라요까네죠고며서면]$")
#: 경찰학 전문 용어(감사 일치 결함: 「경찰의 가시성」→「경찰의 모습」). 표지 없이 쓰이는 핵심어라 목록으로 둠 — 감사에서 찾는 만큼 늘린다(공백 없이 비교)
TECH_TERMS = (
    "가시성",
    "억제이론",
    "억지이론",
    "일상활동이론",
    "합리적선택이론",
    "범죄패턴이론",
    "깨진유리창",
    "지역사회경찰활동",
    "문제지향경찰활동",
    "비례의원칙",
)


def marked_terms(text: str) -> list[str]:
    """원문이 따옴표로 묶은 짧은 명사구(2~14자·글자·숫자·공백만·세 낱말 이하·어미 「다·자·요 …」 로 끝나지 않음)."""
    t = nfkc(text)
    seen: dict[str, None] = {}
    for rx in _MARKED:
        for m in rx.finditer(t):
            x = m.group(1).strip()
            if (
                len(x) >= 2
                and _MARKED_OK.fullmatch(x)
                and len(x.split()) <= 3
                and not _MARKED_VERBISH.search(x)
                and not x.isdigit()
            ):
                seen.setdefault(x, None)
    return list(seen)


def tech_lost(src: str, out: str) -> list[tuple[str, int, int]]:
    """전문 용어 목록(TECH_TERMS)의 낱말이 원문보다 출력에서 줄어든 것 — (낱말, 원문 수, 출력 수). 수로 셈(한 번 남기고 다른 곳을 「모습」 으로 바꾼 것도 잡음)."""
    ns, no = _nows(src), _nows(out)
    return [(x, ns.count(x), no.count(x)) for x in TECH_TERMS if no.count(x) < ns.count(x)]


def _amend_counts(src: str, out: str, legal: bool) -> list[tuple[str, int, int]]:
    """(이름, 원문 수, 출력 수) 중 출력이 적은 것. 법령 층은 글 전체, 그 밖은 원문의 법령 문장에 든 것만 원문 수로 셈."""
    s, o = nfkc(src), nfkc(out)
    if not legal:
        s = "\n".join(x for x in re.split(r"(?<=[.。])\s+|\n+", s) if _STATUTE_SENT.search(x))
    res = [
        (f"「{k}한다」 류", len(rx.findall(s)), len(rx.findall(o))) for k, rx in _AMEND_RX.items()
    ]
    if legal:
        res.append(
            (
                "「…로 한다」(개정 문언)",
                len(_AMEND_REPLACE.findall(s)),
                len(_AMEND_REPLACE.findall(o)),
            )
        )
    return [(n, x, y) for n, x, y in res if y < x]


def _term_counts(src: str, out: str) -> list[tuple[str, int, int]]:
    s, o = _nows(src), _nows(out)
    res = [(name, len(rx.findall(s)), len(rx.findall(o))) for rx, name in _LEGAL_TERM_RX]
    return [(n, x, y) for n, x, y in res if y < x]


def legal_term_problems(src: str, out: str, *, legal: bool) -> dict[str, list[Any]]:
    """{amend: [(이름, 원문 수, 출력 수)], terms: [...], defined: [사라진 정의어·표지 용어], tech: [(전문 용어, 원문 수, 출력 수)], swap: [갈래 낱말 바뀜], pairs: [인용+풀이 짝 문제],
    keep: [사라진 개정 이력 표지·항 번호], proviso: 인용 밖으로 나간 단서 수} — 모두 비면 통과. pairs·keep·proviso 는 법령 인용 + 풀이(`legal`)에서만."""
    o = _nows(out)
    wanted = list(dict.fromkeys(defined_terms(src) + marked_terms(src)))
    return {
        "amend": _amend_counts(src, out, legal),
        "terms": _term_counts(src, out),
        "defined": [t for t in wanted if _nows(t) not in o],
        "tech": tech_lost(src, out),
        "swap": swap_problems(src, out),
        "pairs": pair_problems(src, out) if legal else [],
        "keep": mark_problems(src, out) if legal else [],
        "proviso": [proviso_outside_quote(src, out)]
        if legal and proviso_outside_quote(src, out)
        else [],
    }


def check_legal_terms(src: str, out: str, *, legal: bool) -> CheckResult:
    """rp.legal_terms — 개정·시행 문언(…로 한다·시행한다·폐지한다·신설한다·삭제한다·준용한다)·바꿔 말하면 안 되는 법률 용어(지급제시·손괴·대위변제 …)·
    원문이 정의한 용어(「…」란 / 「…」라 한다 / 이하 「…」)와 따옴표로 묶은 전문 용어가 출력에 그대로 남는지. fc-9: 같은 갈래의 다른 말로 바꿈(위촉→임명·발령→공포·
    경찰청장→청장·지체 없이→즉시)과, 법령 인용 + 풀이에서는 풀이의 기간 단위 바꿈(30일→한 달)·인용 밖으로 나간 단서·사라진 개정 이력 표지·항 번호.
    `legal` = 법령·행정규칙 층(그 밖은 법령 문장의 어간만 봄)."""
    prob = legal_term_problems(src, out, legal=legal)
    if any(prob.values()):
        parts = [f"{n} 원문 {x}→출력 {y}" for n, x, y in prob["amend"] + prob["terms"]]
        if prob["defined"]:
            parts.append(f"정의·표지된 용어가 출력에 없음 {prob['defined'][:3]}")
        parts += [f"전문 용어 「{n}」 원문 {x}→출력 {y}" for n, x, y in prob["tech"]]
        parts += prob["swap"][:3] + prob["pairs"][:3] + prob["keep"]
        if prob["proviso"]:
            parts.append(f"「다만」 단서 {prob['proviso'][0]}개가 인용 안에 없음")
        return CheckResult("rp.legal_terms", "fail", " · ".join(parts))
    s = nfkc(src)
    has = (
        any(rx.search(s) for rx in _AMEND_RX.values())
        or bool(defined_terms(src))
        or bool(marked_terms(src))
        or any(x in _nows(src) for x in TECH_TERMS)
        or any(rx.search(_nows(src)) for rx, _n in _LEGAL_TERM_RX)
        or any(c for inner in _swap_counts(src).values() for c in inner.values())
        or (legal and (bool(revision_tags(src)) or bool(circled_numbers(src)) or "다만" in s))
    )
    if not has:
        return CheckResult("rp.legal_terms", "skip", "개정 문언·법률 용어·정의어 없음")
    return CheckResult("rp.legal_terms", "pass")


# ── 구조 덧붙임 — 원문에 없는 제목·목록 기호 ──
_HEAD = re.compile(r"^\s{0,3}#{1,6}\s*(.+?)\s*#*\s*$")
_BULLET = re.compile(r"^\s*(?:[-*]\s+\S|[•·‧∙●○▪■□◦ㆍ]\s*\S)")
_LATIN_ENUM = re.compile(r"^\s*\(?[A-Za-z][.)]\s+\S")
_DIGIT_PAREN = re.compile(r"^\s*\d{1,3}\)\s+\S")
_HANGUL_ENUM = re.compile(r"^\s*\(?[가-하][.)]\s*\S")
#: 번호·가나다·로마 숫자로 시작하는 줄은 제목이 아니라 목록 항목(원문의 한 줄 안 열거를 줄바꿈으로 푼 것 포함) — 제목 줄 검사에서 뺌
_ENUM_LEAD = re.compile(r"^\(?(?:\d{1,3}|[가-하]|[A-Za-z]|[ⅰ-ⅹⅠ-Ⅹ]+|[①-⑳])[.)]")
_SENT_END = re.compile(r"[다요음함임.!?。:;,)\]」』”\"'…]$")
#: 이름만 있는(마침표 없는) 짧은 줄을 제목으로 보는 최대 글자 수 · 원문 글자 2-그램에 이만큼 이상 들어 있으면 원문에 있던 줄
TITLE_MAX_CHARS = 30
TITLE_IN_SRC = 0.75
#: 출력 제목이 원문의 어느 줄과 이만큼(글자 2-그램 일치 몫) 닮으면 「고쳐 쓴 같은 제목」
HEAD_SIM = 0.5
#: 이 글자 수 이상인 제목이 원문 글에 통째로 들어 있으면 새 제목이 아님(원문에서 줄이 다른 곳에 끊겨 있던 것)
HEAD_LONG = 12


#: 제목·글머리표를 새로 만드는 것이 문체의 본질인 문체 — structure_added 를 건너뜀
STRUCTURE_EXEMPT_STYLES = ("structured_summary",)


def _line_marker_kinds(ln: str) -> list[str]:
    t = re.sub(r"^\s{0,3}#{1,6}\s*", "", ln)  # 「### 1) 제목」 같은 제목 속 번호도 같은 표지
    kinds = []
    if _BULLET.match(t):
        kinds.append("bullet")
    if _LATIN_ENUM.match(t):
        kinds.append("latin")
    if _DIGIT_PAREN.match(t):
        kinds.append("digparen")
    if _HANGUL_ENUM.match(t):
        kinds.append("hangul")
    return kinds


def _bg(k: str) -> set[str]:
    return {k[i : i + 2] for i in range(len(k) - 1)}


def structure_findings(src: str, out: str) -> list[str]:
    """원문에 없는데 출력에 생긴 제목·목록 기호 — 사람이 읽을 이유 목록(비면 통과). 표 줄(`|`)·구분줄은 보지 않음."""
    s_lines = [ln.strip() for ln in nfkc(src).split("\n") if ln.strip()]
    o_lines = [ln.strip() for ln in nfkc(out).split("\n") if ln.strip()]
    ks = _key(src)
    src_bg = _bg(ks)
    hash_text = re.sub(
        r"[^가-힣A-Za-z0-9#]", "", nfkc(src)
    )  # 「#」 만 남긴 원문 — 줄 중간의 제목 표지 찾기
    src_line_bgs = [(len(k), _bg(k)) for ln in s_lines if (k := _key(ln))]
    why: list[str] = []
    for ln in o_lines:
        if ln.startswith("|") or not (set(ln) - set("-=_*# ")):
            continue
        m = _HEAD.match(ln)
        if m:
            core = _key(m.group(1))
            # 원문에 같은 제목이 있음: ① 앞 줄에 붙어 「…살펴보자.### 1. 입건 전 조사」 처럼 줄 중간에 # 표지가 있던 것 ② 긴 제목이 원문 글에 통째로 있음(줄을 다시 끊은 것)
            if len(core) < 3 or "#" + core in hash_text or (len(core) >= HEAD_LONG and core in ks):
                continue
            cb = _bg(core)
            # 원문의 한 줄과 닮았으면 「고쳐 쓴 같은 제목」 — 제목 길이의 2배+16 자 이내인 줄만 견줌(긴 문단 속 낱말 하나가 새 제목을 가리지 않게)
            if any(
                n <= 2 * len(core) + 16 and len(cb & b) / max(len(cb), len(b)) >= HEAD_SIM
                for n, b in src_line_bgs
            ):
                continue
            why.append(f"새 제목 「{_cut(ln, 30)}」")
            continue
        if (
            len(ln) <= TITLE_MAX_CHARS
            and not _SENT_END.search(ln)
            and not _line_marker_kinds(ln)
            and not _ENUM_LEAD.match(ln)
        ):
            core = _key(ln)
            cb = _bg(core)
            if core and core not in ks and cb and len(cb & src_bg) / len(cb) < TITLE_IN_SRC:
                why.append(f"새 제목 줄 「{_cut(ln, 30)}」")
    n_s = {
        k: sum(k in _line_marker_kinds(ln) for ln in s_lines)
        for k in ("bullet", "latin", "digparen", "hangul")
    }

    def inline_in_src(ln: str) -> bool:
        """fc-10 — 번호 목록 줄의 첫머리 글이 원문에 이미 있음(원문은 앞 문장 뒤에 「### 1) 왜 …」 를 줄바꿈 없이 이어 붙여 둠 — 출력이 줄을 나눈 것)."""
        core = _key(re.sub(r"^\s{0,3}#{1,6}\s*", "", ln))
        return len(core) >= 10 and core[:12] in ks

    n_o = {
        k: sum(
            k in _line_marker_kinds(ln) and not (k in ("digparen", "latin") and inline_in_src(ln))
            for ln in o_lines
        )
        for k in n_s
    }
    if n_s["bullet"] == 0 and n_o["bullet"] > 0:
        why.append(f"원문에 없는 글머리표(-·•) 줄 {n_o['bullet']}개")
    if n_o["latin"] > n_s["latin"]:
        why.append(f"원문에 없는 영문자 목록(a. b.) 줄 {n_o['latin'] - n_s['latin']}개")
    if n_o["digparen"] > n_s["digparen"]:
        why.append(f"원문에 없는 「1)」 목록 줄 {n_o['digparen'] - n_s['digparen']}개")
    if n_s["hangul"] > n_o["hangul"] and n_o["latin"] > n_s["latin"]:
        why.append(f"한글 목록(가. 나.) {n_s['hangul']}→{n_o['hangul']}줄 — 영문자로 바뀜")
    return why


def check_structure_added(src: str, out: str) -> CheckResult:
    """rp.structure_added — 원문에 없는 제목(#·제목형 짧은 줄)·글머리표(-·•)·영문자 목록(a. b.)·「1)」 목록이 출력에 생기거나, 가. 나. 가 a. b. 로 바뀜."""
    why = structure_findings(src, out)
    if why:
        return CheckResult("rp.structure_added", "fail", " · ".join(why[:4]))
    return CheckResult("rp.structure_added", "pass")


# ── 구조 요약 보존(fc-9, 판 2.10) — 문장은 남기고 소제목 아래로 묶기만 ──
# 독립 감사(blind 2인 일치 결함 5/10): 구조 요약이 ⓐ 원문에 없는 해석 소제목(「좌측 공격 대응」) ⓑ 단계 표지가 깨짐(「- ### 04」) ⓒ 개정 이력 표지(<개정>·<신설>·[전문개정]·[제목개정])와
# 항 번호(⑦~⑫)를 지워 「제7항에 따른」 이 풀리지 않음 ⓓ 문장을 다시 씀(「아무런」·「이와 달리 보아」 탈락, 비문). 그래서 허용을 좁혔다: 문장은 그대로 두고(순서를 바꾸거나 소제목 아래로 묶는 것은 허용)
# 소제목은 원문의 제목이나 원문 낱말로만 짓고 이력 표지·항 번호는 지우지 않는다.
#: 원문 글자 4-gram(한글·영숫자만) 가운데 출력에도 있는 몫의 하한 — 문장을 다시 쓰면 이 몫이 떨어짐. 감사 40건에서: 통과 5건 최저 0.969(전부 소제목·글머리표만 붙인 것), 다시 쓴 결함 0.47(P003)·0.84(P006)·0.87(P004)·0.92(P005)
STRUCTURED_KEEP_MIN = 0.94
KEEP_GRAM = 4
#: 소제목에 원문에 없어도 되는 중립 낱말(접속·관계 낱말) — 그 밖의 낱말은 원문(이나 그 낱말 머리 두 글자 이상)에 있어야 함
HEAD_NEUTRAL = frozenset(
    (
        "및",
        "등",
        "관한",
        "관련",
        "대한",
        "대하여",
        "따른",
        "내용",
        "사항",
        "부분",
        "기타",
        "또는",
        "외",
        "중",
        "밖",
    )
)
_HEAD_TOKEN = re.compile(r"[가-힣]{2,}|[A-Za-z]{3,}")
_BULLET_HASH = re.compile(r"^\s*(?:[-*•]\s+)#{1,6}(?:\s|$)")
_STAGE_MARK = re.compile(r"#{1,6}\s*\d{1,3}(?!\d)")


def _key_grams(t: str, n: int = KEEP_GRAM) -> set[str]:
    k = _key(t)
    return {k[i : i + n] for i in range(len(k) - n + 1)}


def keep_ratio(src: str, out: str) -> float | None:
    """원문 글자 n-gram 가운데 출력에도 있는 몫(순서·줄 나눔·소제목에 무관). 원문이 너무 짧으면 None."""
    g = _key_grams(src)
    if len(g) < 20:
        return None
    return len(g & _key_grams(out)) / len(g)


def _head_word_in_src(tok: str, ns: str) -> bool:
    if tok in HEAD_NEUTRAL:
        return True
    if re.fullmatch(r"[A-Za-z]+", tok):
        return tok.lower() in ns.lower()
    # 낱말 머리를 두 글자까지 줄여 가며 찾음(「휘두름」 ← 원문 「휘두르며」) — 끝의 조사·어미 차이를 건너뜀
    return any(tok[:n] in ns for n in range(len(tok), max(2, len(tok) - 2) - 1, -1))


def heading_words_not_in_source(src: str, out: str) -> list[tuple[str, str]]:
    """출력 소제목(`#` 줄)의 낱말 가운데 원문에 없는 것 — (낱말, 소제목 줄). 단계 표지(「### 02」)처럼 낱말이 없는 줄은 건너뜀."""
    ns = _nows(src)
    bad: list[tuple[str, str]] = []
    for ln in nfkc(out).split("\n"):
        m = _HEAD.match(ln)
        if not m:
            continue
        for tok in _HEAD_TOKEN.findall(m.group(1)):
            if not _head_word_in_src(tok, ns):
                bad.append((tok, ln.strip()))
    return bad


def broken_stage_markers(src: str, out: str) -> list[str]:
    """깨진 단계·절 표지 — 글머리표 뒤에 붙은 `# `(「- ### 04」)와 원문의 「### 02」 류 표지 수보다 출력이 적은 것."""
    why: list[str] = []
    bad = [ln.strip() for ln in nfkc(out).split("\n") if _BULLET_HASH.match(ln)]
    if bad:
        why.append(f"글머리표 뒤에 붙은 제목 표지 {len(bad)}곳(예 「{_cut(bad[0], 20)}」)")
    ns, no = len(_STAGE_MARK.findall(nfkc(src))), len(_STAGE_MARK.findall(nfkc(out)))
    if no < ns:
        why.append(f"원문의 단계·절 표지(「### 02」 류) {ns}개가 출력에 {no}개")
    return why


def structured_findings(src: str, out: str) -> list[str]:
    """구조 요약이 어긴 것 — 사람이 읽을 이유 목록(비면 통과)."""
    why: list[str] = []
    r = keep_ratio(src, out)
    if r is not None and r < STRUCTURED_KEEP_MIN:
        why.append(
            f"원문 글자 흐름이 {r:.0%} 만 남음(기준 {STRUCTURED_KEEP_MIN:.0%}) — 문장을 다시 쓴 것으로 봄"
        )
    seen: dict[str, str] = {}
    for tok, ln in heading_words_not_in_source(src, out):
        seen.setdefault(tok, ln)
    if seen:
        tok, ln = next(iter(seen.items()))
        why.append(
            f"소제목 「{_cut(ln, 30)}」 의 낱말 {'·'.join(f'「{t}」' for t in list(seen)[:4])} 이(가) 원문에 없음(소제목은 원문의 제목·낱말로만)"
        )
    why += broken_stage_markers(src, out)
    why += mark_problems(src, out)
    return why


def check_structured_keep(src: str, out: str) -> CheckResult:
    """rp.structured_keep — 구조 요약 문체만: 문장을 그대로 두고(글자 n-gram 보존 ≥ 94%) 소제목은 원문의 낱말로만 짓고 단계 표지를 깨지 않고
    개정 이력 표지·항 번호(①~)를 지우지 않았는지."""
    why = structured_findings(src, out)
    if why:
        return CheckResult("rp.structured_keep", "fail", " · ".join(why[:4]))
    return CheckResult("rp.structured_keep", "pass")


# ── 깨진 글자 — 원문에 없는데 출력에만 생긴 희귀 음절·이상한 문자 ──
#: 승인된 chunk 산출 9종(1,260,967 조각·약 22.4억 자, 2026-11-13)에서 **그 글자가 든 조각 수 ≥ BROKEN_MIN_DOCF** 인 한글 음절 — 이보다 드문 음절(「싞」 은 1조각 4번)은
#: 원문에 없는데 출력에만 있으면 OCR·오타 꼴로 본다. 점검: 감사 통과분 쌍 출력(원문에 없는 음절)에서 문턱 20·100 모두 걸린 것은 「싞」 하나뿐(감사 결함).
#: 다시 만들 때는 chunk 산출의 documents 를 조각마다 글자 집합으로 세어 문턱 이상만 정렬해 적는다(음절 하나가 든 조각 수 = 문서 빈도).
BROKEN_MIN_DOCF = 20
_COMMON_SYLLABLES = (
    "가각간갇갈갉감갑값갓갔강갖갗같갚갛개객갠갤갬갭갯갱갸갹걀걍걔거걱건걷걸검겁것겅겉겊겋게겐겔겜겟겠겡겨격겪견결겸겹겻겼경곁"
    "계곗고곡곤곧골곪곰곱곳공곶과곽관괄괌괏광괘괜괭괴괸굄굉교굣구국군굳굴굵굶굼굽굿궁궂궈권궐궜궤귀귄귈귐귓규균귤그극근글긁금"
    "급긋긍긔기긱긴길김깁깃깅깊까깍깎깐깔깜깝깡깥깨깬깰깸깻깼깽꺄꺼꺽꺾껄껌껍껏껐껑께껭껴꼈꼐꼬꼭꼰꼴꼼꼽꼿꽁꽂꽃꽈꽉꽝꽤꽹꾀"
    "꾸꾹꾼꿀꿇꿈꿉꿋꿍꿔꿨꿩꿰뀌뀐뀔뀜끄끈끊끌끓끔끗끙끝끼끽낀낄낌낍나낙낚난낟날낡남납낫났낭낮낯낱낳내낵낸낼냄냅냇냈냉냐냑냥"
    "너넉넋넌널넒넓넘넙넛넜넝넣네넥넨넬넴넵넷넸녀녁년념녔녕녘녜노녹논놀놈놉놋농높놓놔놨뇌뇨뇽누눅눈눌눔눕눗눙눠눴뉘뉜뉠뉨뉴뉼"
    "늄늉느늑는늘늙늠능늦늪늬니닉닌닐님닙닛닝다닥닦단닫달닭닮닳담답닷당닻닿대댁댄댈댐댑댓댔댕댜더덕던덜덟덤덥덧덩덫덮데덱덴델"
    "뎀뎁뎃뎅뎌뎠도독돈돋돌돔돕돗동돛돤돼됐되된될됨됩됴두둑둔둘둠둡둣둥둬뒀뒈뒤뒷뒹듀듈듐드득든듣들듦듬듭듯등듸디딕딘딛딜딤딥"
    "딧딨딩딪따딱딴딸땀땄땅때땐땔땜땠땡떄떠떡떤떨떫떳떴떻떼뗀뗄뗏뗐또똑똘똥뚜뚝뚤뚫뚱뛰뛴뛸뜀뜨뜩뜬뜯뜰뜸뜻띄띈띌띔띠띤띨띰띵"
    "라락란랄람랍랏랐랑랗래랙랜랠램랩랫랬랭랴략량러럭런럴럼럽럿렀렁렇레렉렌렐렘렙렛렝려력련렬렴렵렷렸령례롄로록론롤롬롭롯롱뢰"
    "뢴료룔룡루룩룬룰룸룹룻룽뤄뤘뤼류륙륜률륨륭르륵른를름릅릇릉릎리릭린릴림립릿링마막만많맏말맑맘맙맛망맞맟맡맣매맥맨맬맴맵맷"
    "맹맺먀머먹먼멀멈멋멍멎메멕멘멜멤멥멧멩며멱면멸몄명몇모목몫몬몰몸몹못몽뫼묘무묵묶문묻물묽묾뭄뭇뭉뭍뭐뭔뭘뭣뮈뮌뮐뮤뮨뮬뮴"
    "므믄믈믐미믹민믿밀밈밉밋밌밍및밑바박밖반받발밝밟밤밥밧방밭배백밴밸뱀뱃뱅뱉뱌뱡버벅번벋벌범법벗벙벚베벡벤벧벨벰벳벵벼벽변"
    "별볍볏병볕보복볶본볼봄봅봇봉봐봤뵈뵙부북분붇불붉붐붓붕붙뷔뷰뷴뷸븀브븐블비빅빈빌빔빕빗빙빚빛빠빡빤빨빰빲빳빴빵빻빼빽뺀뺄"
    "뺌뺏뺐뺑뺨뺷뺸뻐뻑뻔뻗뻘뻣뻤뻥뻬뼈뼛뽀뽄뽐뽑뽕뾰뿌뿍뿐뿔뿜쁘쁜쁠쁨삐삑삔삠삥사삭삯산살삶삼삽삿샀상샅새색샌샐샘샛생샤샨샬"
    "샴샵샷샹샾섀서석섞선섣설섦섬섭섯섰성섶세섹센셀셈셉셋셌셍셑셔션셜셧셨셩셰셴셸소속솎손솔솜솝솟송솥쇄쇠쇳쇼쇽숀숄숍숏수숙순"
    "숟술숨숫숭숯숱숲숴쉐쉑쉘쉥쉬쉰쉴쉼쉽슁슈슌슐슘슛슝스슥슨슬슭슴습슷승시식신싣실싫심십싯싱싶싸싹싼쌀쌈쌌쌍쌓쌔쌕쌤쌩써썩썬"
    "썰썸썹썼썽쎄쎈쏘쏙쏜쏟쏠쏨쏭쏴쐈쐐쐬쑤쑥쓰쓱쓴쓸씀씁씌씨씩씬씰씸씹씻씽아악안앉않알앎앓암압앗았앙앞애액앤앨앰앱앳앴앵야약"
    "얀얄얇얌얏양얕얗얘어억언얹얻얼얽엄업없엇었엉엊엌엎에엑엔엘엠엡엣엥여역엮연열엷염엽엾엿였영옅옆옇예옌옐옛오옥온올옭옮옳옴"
    "옵옷옹옻와왁완왈왑왓왔왕왜왠외왼요욕욘욜욤용우욱운울움웁웃웅워웍원월웜웠웨웩웬웰웹위윅윈윌윔윕윗윙유육윤율윰윳융윷으윽은"
    "을읊음읍응의읜이익인일읽잃임입잇있잉잊잎자작잔잖잘잠잡잣잤장잦재잭잰잴잼잽잿쟁쟈쟝쟤저적전절젊점접젓정젖제젝젠젤젬젯져젹"
    "젼졌졍졔조족존졸좀좁종좆좇좋좌죄죈죔죗죠죤주죽준줄줌줍줏중줘줬쥐쥔쥘쥬쥴즈즉즌즐즘즙증지직진질짊짐집짓징짖짙짚짜짝짠짢짤"
    "짧짬짭짰짱째쨌쨰쩌쩍쩐쩔쩜쩡쩨쪄쪘쪼쪽쫄쫌쫑쫒쫓쫙쬐쭈쭉쭐쭤쯔쯤찌찍찐찔찜찝찡찢찧차착찬찮찰참찹찻찼창찾채책챈챌챔챕챗챘"
    "챙챠챤처척천철첨첩첫청체첵첸첼쳄쳇쳐쳤쳬초촉촌촐촘촛총촤촨촬최쵤쵸춉추축춘출춤춥춧충춰췄췌취츄츈츌츠측츨츰층치칙친칠칡침"
    "칩칫칭카칵칸칼캄캅캇캉캐캔캘캠캡캣캥캬커컥컨컫컬컴컵컷컸컹케켁켄켈켐켑켓켕켜켠켤켰코콕콘콜콤콥콧콩콰콴콸쾃쾅쾌쾨쾰쿄쿠쿡"
    "쿤쿨쿰쿵쿼퀀퀄퀘퀜퀴퀵퀸퀼큅큐큘크큰클큼큽키킥킨킬킴킵킷킹타탁탄탈탉탐탑탓탔탕태택탠탤탬탭탯탰탱탸터턱턴털텀텁텃텅테텍텐"
    "텔템텝텟텨텼톈토톡톤톨톰톱톳통퇘퇴툇투툭툰툴툼퉁퉈튀튄튈튐튕튜튠튤튬트특튼튿틀틈틋틔티틱틴틸팀팁팃팅파팍팎판팔팜팝팟팠팡"
    "팥패팩팬팰팸팹팻팽퍼퍽펀펄펌펐펑페펙펜펠펨펩펫펭펴편펼폄폈평폐포폭폰폴폼폿퐁표푯푸푹푼풀풂품풋풍퓌퓨퓰퓸프픈플픔피픽핀필"
    "핌핍핏핑하학한할핥함합핫항해핵핸핼햄햅햇했행햐향허헌헐험헙헛헝헤헥헨헬헴헵헷헹혀혁현혈혐협혓혔형혜호혹혼홀홈홉홋홍홑화확"
    "환활홧황홰횃회획횐횟횡효횻후훅훈훌훑훔훗훙훠훤훨훼휀휘휜휠휨휩휴휼흄흉흐흑흔흘흙흠흡흥흩희흰히힉힌힐힘힙힝"
)
_COMMON_SET = frozenset(_COMMON_SYLLABLES)
#: 원문에 없는데 출력에 더 많으면 탈락하는 이상 문자 — 대체 문자(U+FFFD)·사용자 정의 영역·제어 문자(줄바꿈·탭 제외)·폭 없는 문자·낱자모(옛 자모·호환 자모 — 가운뎃점으로 쓰는 아래아 U+318D 는 뺌)
_ODD_CHARS = re.compile(
    "[\ufffd\ue000-\uf8ff\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f\u200b-\u200f\u2060\ufeff"
    "\u1100-\u11ff\u3131-\u318c\uffa0-\uffdc]"
)


def broken_chars(src: str, out: str) -> dict[str, Any]:
    """{rare: {음절: 출력 횟수}, odd: {문자: 출력에서 늘어난 횟수}} — 원문에 없는 희귀 음절, 원문보다 늘어난 이상 문자."""
    s, o = unicodedata.normalize("NFC", src), unicodedata.normalize("NFC", out)
    s_set = set(s)
    rare = {
        c: n
        for c, n in sorted(Counter(o).items())
        if 0xAC00 <= ord(c) <= 0xD7A3 and c not in s_set and c not in _COMMON_SET
    }
    a, b = Counter(_ODD_CHARS.findall(s)), Counter(_ODD_CHARS.findall(o))
    odd = {c: n - a.get(c, 0) for c, n in sorted(b.items()) if n > a.get(c, 0)}
    return {"rare": rare, "odd": odd}


def check_broken_chars(src: str, out: str) -> CheckResult:
    """rp.broken_chars — 원문에 없는 희귀 한글 음절(corpus 조각 20개 미만에서만 나오는 「싞」 류 오타·OCR 꼴)이나 대체 문자·제어 문자·낱자모가 출력에 생김."""
    r = broken_chars(src, out)
    if r["rare"] or r["odd"]:
        parts = []
        if r["rare"]:
            parts.append(
                "희귀 음절 " + " ".join(f"「{c}」{n}번" for c, n in list(r["rare"].items())[:5])
            )
        if r["odd"]:
            parts.append(
                "이상 문자 "
                + " ".join(f"U+{ord(c):04X}×{n}" for c, n in list(r["odd"].items())[:5])
            )
        return CheckResult("rp.broken_chars", "fail", " · ".join(parts))
    return CheckResult("rp.broken_chars", "pass")


CHECK_IDS = (
    "rp.numbers",
    "rp.boundary_pairs",
    "rp.modality",
    "rp.polarity",
    "rp.proviso",
    "rp.no_new_entities",
    "rp.law_verbatim",
    "rp.length_ratio",
    "rp.fluency",
    "rp.conditions",
    "rp.table_rows",
    "rp.format_artifacts",
    "rp.hedges",
    "rp.legal_terms",
    "rp.structure_added",
    "rp.broken_chars",
    "rp.structured_keep",
)


def run_checks(
    src: str,
    out: str,
    *,
    legal_quoted: bool,
    boundary_terms: Iterable[str] = DEFAULT_BOUNDARY_TERMS,
    known_names: Iterable[str] = (),
    only: Iterable[str] | None = None,
    speech_level: str | None = None,
    style: str | None = None,
) -> list[CheckResult]:
    """C1 결정적 사실 보존 검사 전체. 반환 순서 = CHECK_IDS. 법령 문언 고정은 `legal_quoted` 일 때만(아니면 skip). `style` = 길이 구간 선택(fc-5)."""
    res = [
        check_numbers(src, out, allow_repeat=legal_quoted or style == "structured_summary"),
        check_boundary_pairs(src, out, tuple(boundary_terms)),
        check_modality(src, out),
        check_polarity(src, out),
        check_proviso(src, out),
        check_no_new_entities(src, out, known_names=known_names),
        check_law_verbatim(src, out)
        if legal_quoted
        else CheckResult("rp.law_verbatim", "skip", "법령 quoted_explain 아님"),
        check_length_ratio(src, out, style),
        check_fluency(src, out, speech_level=speech_level),
        check_conditions(src, out, repeat_cap=2 if legal_quoted else 1),
        check_table_rows(src, out),
        check_format_artifacts(src, out),
        check_hedges(src, out),
        check_legal_terms(src, out, legal=legal_quoted),
        CheckResult("rp.structure_added", "skip", "구조 요약 문체는 제목·글머리표를 새로 만듦")
        if style in STRUCTURE_EXEMPT_STYLES
        else check_structure_added(src, out),
        check_broken_chars(src, out),
        check_structured_keep(src, out)
        if style == "structured_summary"
        else CheckResult("rp.structured_keep", "skip", "구조 요약 문체만"),
    ]
    if only is not None:
        keep = set(only)
        res = [r for r in res if r.check in keep]
    return res


# ───────────────────────────── 쉬운 말 설명(fc-5 — 되돌림 피드백·check_draft·보존 목록) ─────────────────────────────

CHECK_LABEL = {
    "rp.numbers": "숫자",
    "rp.boundary_pairs": "수치+경계어",
    "rp.modality": "의무·허용·금지·간주",
    "rp.polarity": "부정",
    "rp.proviso": "단서",
    "rp.no_new_entities": "새 조문·법령·이름",
    "rp.law_verbatim": "조문 인용",
    "rp.length_ratio": "길이",
    "rp.fluency": "한국어 자연스러움",
    "rp.conditions": "조건·요건 구절",
    "rp.table_rows": "표 줄 수",
    "rp.format_artifacts": "형식 찌꺼기",
    "rp.hedges": "정도어·완곡 표현",
    "rp.legal_terms": "개정 문언·법률 용어·정의어",
    "rp.structure_added": "덧붙은 제목·목록 기호",
    "rp.broken_chars": "깨진 글자",
    "rp.structured_keep": "구조 요약의 문장 보존·소제목·이력 표지",
    "rp.eval_match": "평가 보존 문장",
}
MODALITY_LABEL = {
    "obligation": "의무(하여야 한다·해야 한다)",
    "prohibition": "금지(하여서는 아니 된다·해서는 안 된다)",
    "permission": "허용(할 수 있다)",
    "deeming": "간주(~로 본다·간주한다)",
}
#: 설명 한 줄의 앞뒤 글자 수 · 한 줄 최대 길이 · 인용 조각 최대 길이
CTX = 12
LINE_MAX = 300
QUOTE_MAX = 60


def _flat(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _ctx(t: str, a: int, b: int, n: int = CTX) -> str:
    """t[a:b] 앞뒤 n 글자를 붙인 「…앞 값 뒤…」 꼴(줄바꿈은 공백)."""
    pre = "…" if a - n > 0 else ""
    post = "…" if b + n < len(t) else ""
    mid = _flat(t[max(0, a - n) : b + n])
    return f"{pre}{mid}{post}"


def _batchim(w: str) -> bool:
    c = w.strip()[-1:]
    if "가" <= c <= "힣":
        return (ord(c) - 0xAC00) % 28 != 0
    return c in "0136780lmnLMN"


def _josa(w: str, with_b: str, without_b: str) -> str:
    return w + (with_b if _batchim(w) else without_b)


def _cut(s: str, n: int = QUOTE_MAX) -> str:
    s = _flat(s)
    return s if len(s) <= n else s[: n - 1] + "…"


def _value_items(src: str, out: str, *, allow_repeat: bool = False) -> tuple[list[str], list[str]]:
    """check_numbers 와 같은 차이를 위치가 있는 문장으로 — (빠진 값 문장들, 새로 생긴 값 문장들)."""
    a, b = value_counter(src), value_counter(out)
    missing, added = value_diff(a, b, allow_repeat=allow_repeat)
    ts, to = prep(src), prep(out)
    sv, ov = values(src), values(out)
    lost: list[str] = []
    for tok, n in missing.items():
        v = next((x for x in sv if x.token == tok), None)
        if v is None:
            lost.append(f"원문의 값 {_josa(tok, '이', '가')} 초안에 없습니다")
            continue
        w = ts[v.start : v.end].strip()
        who = f"{w} 등 {n}곳이" if n > 1 else _josa(w, "이", "가")
        lost.append(f"원문의 '{_ctx(ts, v.start, v.end)}'에 있는 값 {who} 초안에 없습니다")
    gain: list[str] = []
    for tok, n in added.items():
        v = next((x for x in ov if x.token == tok), None)
        if v is None:
            continue
        w = to[v.start : v.end].strip()
        who = f"{w} 등 {n}곳이" if n > 1 else _josa(w, "이", "가")
        gain.append(f"초안의 '{_ctx(to, v.start, v.end)}'에 원문에 없는 값 {who} 있습니다")
    return lost, gain


def _new_entities(
    src: str, out: str, known_names: Iterable[str]
) -> tuple[list[str], list[str], list[str]]:
    """(새 조문, 새 법령 이름, 새 사람 이름) — check_no_new_entities 와 같은 계산."""
    s = norm_ws(src)
    ok = set(known_names)
    art = sorted(article_tokens(out) - article_tokens(src))
    law = sorted(n for n in law_names(out) - law_names(src) if n not in ok and norm_ws(n) not in s)
    per = sorted(n for n in person_names(out) - person_names(src) if n not in s)
    return art, law, per


def _closest_sentence(src: str, quote: str) -> str:
    """원문 문장 중 인용과 글자 2-그램이 가장 닮은 것."""
    cands = [x for x in re.split(r"(?<=[.!?다])\s+|\n+", src) if len(norm_ws(x)) >= 8]
    return max(cands, key=lambda c: _bigram_sim(quote, c)) if cands else ""


def _find_in(t: str, needle: str) -> str:
    i = t.find(needle)
    return f"'{_ctx(t, i, i + len(needle))}'에 " if i >= 0 else ""


def explain_failure(
    check: str,
    src: str,
    out: str,
    *,
    style: str | None = None,
    boundary_terms: Iterable[str] = DEFAULT_BOUNDARY_TERMS,
    known_names: Iterable[str] = (),
    speech_level: str | None = None,
) -> list[str]:
    """탈락한 검사 하나를 **어디가 어떻게 다른지** 쉬운 한국어 문장 목록으로(검사 id 만 내보내지 않음). 글 두 개로만 계산 — 결정적."""
    t_s, t_o = prep(src), prep(out)
    if check == "rp.numbers":
        lost, gain = _value_items(
            src, out, allow_repeat=style in ("quoted_explain", "structured_summary")
        )
        new_struct = sorted(struct_numbers(out) - struct_numbers(src))
        res = lost[:4] + gain[:3]
        rest = len(lost) + len(gain) - len(res)
        if new_struct:
            res.append(
                f"초안에 원문에 없는 항·호·목록 번호 {new_struct} 이(가) 있습니다 — 번호를 새로 매기지 마십시오"
            )
        if rest > 0:
            res.append(f"같은 문제가 {rest}곳 더 있습니다")
        if len(lost) + len(gain) >= 6 and "|" in src:
            res.append(
                "표(| 줄)를 문장으로 풀거나 줄이면 값이 빠집니다 — 표는 글자 그대로 옮기십시오"
            )
        return res
    if check == "rp.boundary_pairs":
        terms = tuple(boundary_terms)
        a, b = boundary_pairs(src, terms), boundary_pairs(out, terms)
        alt = "|".join(sorted({re.escape(x) for x in terms}, key=len, reverse=True))
        rx = re.compile(rf"^\s?(?:{alt})")
        res = []
        for (tok, term), n in a.items():
            if n <= b.get((tok, term), 0):
                continue
            for v in values(src):
                m = rx.match(t_s[v.end : v.end + 4])
                if v.token == tok and m and m.group(0).strip() == term:
                    res.append(
                        f"원문의 '{_ctx(t_s, v.start, v.end + len(m.group(0)))}'의 「{t_s[v.start : v.end].strip()} {term}」 짝이 초안에 없습니다 — 수치와 경계어를 붙여 그대로 두십시오"
                    )
                    break
        return res[:4]
    if check == "rp.modality":
        a, b = modality_classes(src), modality_classes(out)
        ns, no = norm_ws(src), norm_ws(out)
        res = []
        for k in sorted(a - b):
            m = _MODALITY[k].search(ns)
            sn = _ctx(ns, m.start(), m.end()) if m else ""
            res.append(
                f"원문의 '{sn}'에 있는 {MODALITY_LABEL[k]} 표현이 초안에서 사라졌습니다 — 같은 뜻의 표현을 두십시오"
            )
        for k in sorted(b - a):
            m = _MODALITY[k].search(no)
            sn = _ctx(no, m.start(), m.end()) if m else ""
            res.append(
                f"초안의 '{sn}'에 원문에 없는 {MODALITY_LABEL[k]} 표현이 생겼습니다 — 원문에 없는 의무·허용·금지·간주 표현을 쓰지 마십시오"
            )
        return res
    if check == "rp.polarity":
        ns, no = negation_count(src), negation_count(out)
        t = norm_ws(src if ns > no else out)
        who = "원문" if ns > no else "초안"
        snips = " · ".join(repr(_ctx(t, m.start(), m.end())) for m in list(_NEG.finditer(t))[:3])
        how = (
            "초안에도 같은 수로 두십시오"
            if ns > no
            else "초안에서 없애 원문과 같은 수로 맞추십시오"
        )
        return [
            f"부정 표현이 원문 {ns}개·초안 {no}개로 다릅니다. {who}의 {snips} 같은 부정을 {how}"
        ]
    if check == "rp.proviso":
        s, o = norm_ws(src), norm_ws(out)
        m = _PROVISO_SRC.search(s)
        if m:
            return [
                f"원문의 '{_ctx(s, m.start(), m.end())}' 단서(예외·조건)가 초안에 없습니다 — 「다만」으로 그대로 옮기십시오"
            ]
        m = _PROVISO_OUT_STRICT.search(o)
        sn = _ctx(o, m.start(), m.end()) if m else ""
        return [f"초안의 '{sn}'에 원문에 없는 단서(다만…)가 생겼습니다 — 지우십시오"]
    if check == "rp.no_new_entities":
        art, law, per = _new_entities(src, out, known_names)
        no = norm_ws(out)
        res = [
            f"초안의 {_find_in(t_o, x)}원문에 없는 조문 번호 {x} 이(가) 있습니다 — 원문의 조문 번호만 쓰십시오"
            for x in art[:3]
        ]
        res += [
            f"초안의 {_find_in(no, x)}원문에 없는 법령 이름 「{_cut(x, 30)}」 이(가) 있습니다 — 원문에 나온 이름만 쓰십시오"
            for x in law[:3]
        ]
        res += [
            f"초안의 {_find_in(no, x)}원문에 없는 사람 이름 {x} 이(가) 있습니다 — 지우십시오"
            for x in per[:2]
        ]
        more = len(art) + len(law) + len(per) - len(res)
        return res + ([f"같은 문제가 {more}건 더 있습니다"] if more > 0 else [])
    if check == "rp.law_verbatim":
        segs = quoted_segments(out)
        if not segs:
            return [
                "초안에 「 」로 묶은 조문 인용(8자 이상)이 하나도 없습니다 — 조문마다 핵심 문장을 「 」 안에 원문 그대로 옮기십시오"
            ]
        s = norm_ws(src)
        res = []
        for x in segs:
            if norm_ws(x) in s:
                continue
            near = _closest_sentence(src, x)
            tail = (
                f" — 가장 가까운 원문 문장 '{_cut(near, 150)}' 을(를) 글자 그대로 옮기십시오"
                if near
                else ""
            )
            res.append(f"초안의 인용 '{_cut(x)}'은(는) 원문과 글자가 다릅니다{tail}")
        return res[:3]
    if check == "rp.length_ratio":
        lo, hi = length_range(style)
        n = max(1, len(src))
        r = len(out) / n
        how = "사실을 빠뜨리지 말고 더 풀어 쓰십시오" if r < lo else "군더더기를 덜어 내십시오"
        return [
            f"초안 {len(out)}자는 원문 {len(src)}자의 {r:.2f}배입니다. 허용 범위는 {lo}~{hi}배(약 {int(lo * n)}~{int(hi * n)}자)입니다 — {how}"
        ]
    if check == "rp.fluency":
        res = []
        fs = foreign_script(src, out)
        if fs:
            res.append(f"{fs} — 원문에 없는 한자·일본어를 쓰지 마십시오")
        lv = speech_level_counts(out)
        kinds = [(x, _ending_kind(x)) for x in _sentences(out, strip_quotes=True)]
        n = lv["handa"] + lv["hamnida"]
        names = {"handa": "한다체(…다.)", "hamnida": "합니다체(…니다.)"}
        mixed = (
            n > 0 and min(lv.values()) >= MIX_MIN_COUNT and min(lv.values()) / n >= MIX_MIN_SHARE
        )
        if mixed:
            minor = "handa" if lv["handa"] < lv["hamnida"] else "hamnida"
            major = "hamnida" if minor == "handa" else "handa"
            ex = " · ".join([repr(_cut(x, 36)) for x, k in kinds if k == minor][:2])
            res.append(
                f"한 글에 한다체 {lv['handa']}문장·합니다체 {lv['hamnida']}문장이 섞였습니다. {names[minor]} 문장(예: {ex})을 {names[major]}로 고쳐 통일하십시오"
            )
        other = {"handa": "hamnida", "hamnida": "handa"}.get(speech_level or "")
        if other and n >= LEVEL_MIN_SENTENCES and lv[other] > lv[str(speech_level)] and not mixed:
            ex = " · ".join([repr(_cut(x, 36)) for x, k in kinds if k == other][:2])
            res.append(
                f"기대 어체는 {names[str(speech_level)]}인데 다수 문장({lv[other]}개)이 {names[other]}입니다(예: {ex}) — 처음부터 끝까지 {names[str(speech_level)]}로 쓰십시오"
            )
        for x in repeated_sentences(src, out)[:2]:
            c = sum(1 for y in _sentences(out, strip_quotes=False) if norm_ws(y) == x)
            res.append(f"같은 문장 '{_cut(x, 40)}'이(가) {c}번 되풀이됩니다 — 한 번만 쓰십시오")
        return res
    if check == "rp.conditions":
        ns, no = norm_ws(src), norm_ws(out)
        res = []
        for k, (x, y) in condition_diffs(
            src, out, repeat_cap=2 if style == "quoted_explain" else 1
        ).items():
            label = CONDITION_LABEL[k]
            if y < x:
                m = _COND_RX[k].search(ns)
                sn = f"'{_ctx(ns, m.start(), m.end())}'의 " if m else ""
                res.append(
                    f"원문의 {sn}{label} 조건 표현이 {x}곳인데 초안에는 {y}곳입니다 — 빠뜨린 조건·요건을 같은 뜻의 표현으로 그대로 두십시오"
                )
            else:
                m = _COND_RX[k].search(no)
                sn = f"'{_ctx(no, m.start(), m.end())}'에 " if m else ""
                res.append(
                    f"초안의 {sn}원문에 없는 {label} 표현이 생겼습니다(원문 {x}곳·초안 {y}곳) — 조건·제한을 새로 만들지 마십시오"
                )
        return res
    if check == "rp.table_rows":
        return [
            f"표(| 줄)의 내용 줄이 원문 {table_rows(src)}줄인데 초안은 {table_rows(out)}줄입니다 — 표는 한 줄도 빼거나 더하지 말고 글자 그대로 옮기십시오"
        ]
    if check == "rp.format_artifacts":
        a, b = artifact_hits(src), artifact_hits(out)
        return [
            f"초안에 {name} {len(b[name])}개(예 {b[name][0]!r})가 있습니다 — 글 안에 그런 표지·꼬리표를 남기지 말고 본문만 내십시오(줄바꿈은 실제 줄바꿈으로)"
            for name, _rx in _ARTIFACTS
            if len(b[name]) > len(a[name])
        ]
    if check == "rp.hedges":
        ns, no = norm_ws(src), norm_ws(out)
        res = []
        for k, (x, y, kind) in hedge_diffs(src, out).items():
            rx = _CANMOD if k == "canmod" else _HEDGE_RX[k]
            label = _HEDGE_LABEL[k]
            if kind == "added":
                m = rx.search(no)
                sn = f"'{_ctx(no, m.start(), m.end())}'에 " if m else ""
                res.append(
                    f"초안의 {sn}원문에 없는 {label} 표현이 생겼습니다 — 단정한 문장을 조심스러운 표현으로 바꾸지 마십시오"
                )
                continue
            m = rx.search(ns)
            sn = f"'{_ctx(ns, m.start(), m.end())}'의 " if m else ""
            res.append(
                f"원문의 {sn}{label} 표현이 {x}곳인데 초안에는 {y}곳입니다 — 정도를 나타내는 낱말·조심스러운 표현을 빼서 단정하지 말고 같은 뜻으로 남기십시오"
            )
        return res
    if check == "rp.legal_terms":
        prob = legal_term_problems(
            src, out, legal=style == "quoted_explain"
        )  # 법령·행정규칙 층 = quoted_explain 문체
        res = [
            f"원문의 {n} 표현이 {x}곳인데 초안에는 {y}곳입니다 — 개정·시행 문언(…로 한다·시행한다·폐지한다·신설한다·삭제한다·준용한다)은 다른 낱말(변경한다·효력을 발휘한다·대체한다)로 바꾸지 말고 그대로 두십시오"
            for n, x, y in prob["amend"]
        ]
        res += [
            f"원문의 법률 용어 {n} 이(가) {x}곳인데 초안에는 {y}곳입니다 — 다른 말로 풀지 말고 용어 그대로 쓰십시오"
            for n, x, y in prob["terms"]
        ]
        res += [
            f"원문이 정의하거나 따옴표로 묶은 용어 「{_cut(x, 30)}」 이(가) 초안에 없습니다 — 풀어 쓰지 말고 그대로 쓰십시오"
            for x in prob["defined"][:3]
        ]
        res += [
            f"원문의 전문 용어 「{n}」 이(가) {x}곳인데 초안에는 {y}곳입니다 — 「모습」·「이 이론」 같은 다른 말로 바꾸지 말고 용어 그대로 쓰십시오"
            for n, x, y in prob["tech"]
        ]
        res += [
            f"{w} — 같은 갈래의 다른 말로 바꾸지 말고 원문의 낱말을 쓰십시오"
            for w in prob["swap"][:3]
        ]
        res += [f"{w} — 풀이도 인용의 낱말·기간 단위를 그대로 쓰십시오" for w in prob["pairs"][:3]]
        res += [f"원문의 {w} — 풀이·인용에 그대로 남기십시오" for w in prob["keep"]]
        if prob["proviso"]:
            res.append(
                f"원문의 「다만 …」 단서 {prob['proviso'][0]}곳이 인용 밖(풀이)으로 나갔습니다 — 단서까지 한 인용 안에 그대로 넣고 풀이에서 그 단서를 함께 설명하십시오"
            )
        return res
    if check == "rp.structure_added":
        return [
            f"초안에 {w} — 원문에 없는 제목·글머리표·목록 기호를 만들지 말고 원문의 구조(제목·목록 표기)를 그대로 쓰십시오"
            for w in structure_findings(src, out)[:4]
        ]
    if check == "rp.structured_keep":
        return [
            f"초안: {w} — 구조 요약은 원문 문장을 그대로 두고 소제목 아래로 묶거나 순서만 바꿉니다(문장을 다시 쓰지 않고, 소제목은 원문의 제목·낱말로만 짓고, 개정 이력 표지·항 번호·단계 표지는 지우지 않습니다)"
            for w in structured_findings(src, out)[:4]
        ]
    if check == "rp.broken_chars":
        r = broken_chars(src, out)
        res = []
        for c in list(r["rare"])[:3]:
            m = re.search(re.escape(c), norm_ws(out))
            sn = f"'{_ctx(norm_ws(out), m.start(), m.end())}'의 " if m else ""
            res.append(
                f"초안의 {sn}「{c}」 은(는) 깨진 글자·오타로 보입니다 — 원문의 낱말을 정확한 한글로 쓰십시오"
            )
        for c, n in list(r["odd"].items())[:2]:
            res.append(
                f"초안에 읽을 수 없는 문자 U+{ord(c):04X} 이(가) {n}개 있습니다 — 지우십시오"
            )
        return res
    if check == "rp.eval_match":
        return [
            "초안에 평가용으로 보존한 문장과 같은 줄이 있습니다 — 그 문장을 다른 표현으로 바꾸십시오"
        ]
    return []


def format_failures(
    failed: Iterable[Mapping[str, Any]],
    src: str,
    out: str,
    *,
    max_items: int = 8,
    max_chars: int = 1500,
    **kw: Any,
) -> list[str]:
    """탈락 검사들(`{check, detail}`)을 줄 목록으로 — 검사마다 번갈아 가며 최대 max_items 줄·합계 max_chars 글자(넘으면 「그 밖 N건」 한 줄).
    설명이 비는 검사(글 두 개로 풀 수 없는 것)는 원래 detail 을 씀."""
    per: list[list[str]] = []
    for f in failed:
        cid = str(f["check"])
        lines = explain_failure(cid, src, out, **kw) or [str(f.get("detail") or "")]
        per.append([f"[{CHECK_LABEL.get(cid, cid)}] {_cut(x, LINE_MAX)}" for x in lines if x])
    total = sum(len(x) for x in per)
    picked: list[str] = []
    i = 0
    while len(picked) < max_items and any(i < len(x) for x in per):
        for lines in per:
            if i < len(lines) and len(picked) < max_items:
                picked.append(lines[i])
        i += 1
    shown: list[str] = []
    used = 0
    for ln in picked:
        if used + len(ln) > max_chars and shown:
            break
        shown.append(ln)
        used += len(ln) + 1
    if total > len(shown):
        shown.append(f"(그 밖에 같은 종류의 문제가 {total - len(shown)}건 더 있습니다)")
    return shown


# ───────────────────────────── 보존 목록(생성 전에 원문에서 결정적으로) ─────────────────────────────

CHECKLIST_MAX_ITEMS = 30


def _table_line_spans(t: str) -> list[tuple[int, int]]:
    spans = []
    pos = 0
    for ln in t.split("\n"):
        if ln.lstrip().startswith("|"):
            spans.append((pos, pos + len(ln)))
        pos += len(ln) + 1
    return spans


def table_share(text: str) -> float:
    """마크다운 표 줄(`|` 로 시작, 줄바꿈 포함)이 차지한 글자 몫 — 글 전체 글자 수 대비."""
    if not text:
        return 0.0
    return sum(min(b + 1, len(text)) - a for a, b in _table_line_spans(text)) / len(
        text
    )  # 줄바꿈 글자도 표 줄 몫


#: 보존 목록 「더하기」(fc-8) 의 한도 — 갈래마다 보이는 예 수·줄 글자 수·전체 항목 수(프롬프트가 부풀지 않게)
EXTRAS_PER_LINE = 8
EXTRAS_LINE_CHARS = 260
EXTRAS_MAX_LINES = 7


def _phrase(t: str, a: int, b: int, lead: int = 0, tail: int = 6) -> str:
    """t[a:b] 둘레의 표면 글 — 앞으로 `lead` 자 가까이(낱말 경계까지 당김)·뒤로 낱말 끝까지(`tail` 자 이내), 공백 정리."""
    a0 = max(0, a - lead)
    while a0 > 0 and not t[a0 - 1].isspace() and a - a0 < lead + 8:
        a0 -= 1
    b0 = b
    while b0 < len(t) and not t[b0].isspace() and t[b0] not in '.,;:)」”"' and b0 - b < tail:
        b0 += 1
    return _flat(t[a0:b0]).strip()


def _uniq_matches(rx: re.Pattern[str], t: str, n: int, *, lead: int = 0) -> list[str]:
    """정규식이 잡은 표면 글(앞 `lead` 자 안팎 낱말까지 포함, 공백 정리) — 첫 등장 순서·중복 없음·n 개까지."""
    seen: dict[str, None] = {}
    for m in rx.finditer(t):
        seen.setdefault(_phrase(t, m.start(), m.end(), lead), None)
        if len(seen) >= n:
            break
    return list(seen)


def preservation_extras(src: str, *, legal: bool = False, marks: bool = False) -> list[str]:
    """보존 목록에 더하는 줄(fc-8) — 원문에서 rp.hedges·rp.legal_terms·rp.conditions 와 **같은 탐지기**로 뽑은 「빼면 탈락하는 표현」.
    정도어·완곡 표현 / 개정·시행 문언·법률 용어 / 정의한 용어 / 조건 구절. 있는 것만, 갈래당 ≤ EXTRAS_PER_LINE 개·줄당 ≤ EXTRAS_LINE_CHARS 자·≤ EXTRAS_MAX_LINES 줄."""
    t = norm_ws(src)
    lines: list[str] = []

    def add(head: str, items: list[str], tail: str) -> None:
        if not items:
            return
        body = " · ".join(f"「{x}」" for x in items)
        line = f"- {head}: {body}{tail}"
        if len(line) > EXTRAS_LINE_CHARS:
            line = line[: EXTRAS_LINE_CHARS - 1] + "…"
        lines.append(line)

    # 정도어·완곡 표현 — 낱말 갈래는 낱말만, 문형 갈래(알려진다·경우가 많다·가능성)는 앞 낱말 몇 자까지
    hedge: list[str] = []
    for k, _p, _lab, _add in HEDGE_CLASSES:
        hedge += _uniq_matches(_HEDGE_RX[k], t, 3, lead=6 if k in ("freq", "epi", "poss") else 0)
    cm = [
        _phrase(t, m.start(), m.end(), 4, 3)
        for m in _CANMOD.finditer(t)
        if (ord(m.group(1)) - 0xAC00) % 28 == 8
    ][:2]
    hedge += cm
    hedge = list(dict.fromkeys(hedge))[:EXTRAS_PER_LINE]
    add(
        "정도어·완곡 표현(빼거나 단정으로 바꾸지 않음. 비슷한 말로 바꾸는 것은 허용)",
        hedge,
        "",
    )
    # 개정·시행 문언 · 법률 용어(공백 없는 글에서 셈)
    nt = _nows(src)
    stems = [f"{k}한다" for k, rx in _AMEND_RX.items() if rx.search(nfkc(src))]
    if legal and _AMEND_REPLACE.search(nfkc(src)):
        stems.append("…로 한다(개정 문언)")
    terms = [name for rx, name in _LEGAL_TERM_RX if rx.search(nt)]
    add(
        "법령 문언·법률 용어(다른 말로 바꾸지 않음)",
        (stems + terms)[:EXTRAS_PER_LINE],
        "",
    )
    defined = list(dict.fromkeys(defined_terms(src) + marked_terms(src)))[:EXTRAS_PER_LINE]
    add("정의하거나 따옴표로 묶은 용어(그 이름 그대로 씀)", defined, "")
    tech = [x for x in TECH_TERMS if x in nt][:EXTRAS_PER_LINE]
    add("전문 용어(풀어 쓰거나 「모습」 같은 말로 바꾸지 않고 그대로 씀)", tech, "")
    if marks:
        tags = list(revision_tags(src))
        circ = sorted(circled_numbers(src))
        items = []
        if circ:
            items.append(
                "항 번호 "
                + "·".join(
                    chr(0x245F + k) if 1 <= k <= 20 else str(k) for k in circ[:EXTRAS_PER_LINE]
                )
            )
        if tags:
            items.append(
                f"개정 이력 표지 {sum(revision_tags(src).values())}개(<개정 …>·<신설 …>·[전문개정 …]·[제목개정 …])"
            )
        add("항 번호·개정 이력 표지(지우거나 옮기지 않고 그 자리에 그대로 둠)", items, "")
    # 조건·요건 구절 — 갈래마다 몇 곳인지와 예(앞 글 포함). 같은 대상에 같은 조건이 걸려야 함
    cond_items: list[str] = []
    for k, _p, _m, _t in CONDITION_FAMILIES:
        ms = list(_COND_RX[k].finditer(t))
        if not ms:
            continue
        ex = _phrase(t, ms[0].start(), ms[0].end(), 8, 4)
        cond_items.append(f"{ex}…({len(ms)}곳)" if len(ms) > 1 else ex)
    add(
        "조건·요건 구절(같은 대상에 같은 조건이 걸리게, 단정으로 바꾸지 않음)",
        list(dict.fromkeys(cond_items)),
        "",
    )
    return lines[:EXTRAS_MAX_LINES]


def preservation_checklist(
    src: str,
    terms: Iterable[str] = DEFAULT_BOUNDARY_TERMS,
    *,
    max_items: int = CHECKLIST_MAX_ITEMS,
    extras: bool = False,
    legal: bool = False,
    marks: bool = False,
) -> list[str]:
    """원문에서 **다르게 써도 남아야 하는 것**을 결정적으로 뽑아 줄 목록으로(생성 프롬프트의 「보존 목록」) — 수치+경계어 짝 · 값 · 조문 번호
    (합쳐 최대 max_items 개, 중복 없음, 표 안의 값은 「표는 글자 그대로」 한 줄로 갈음) · 양태 갈래 · 단서 · 부정. 비면 빈 목록."""
    t = prep(src)
    tbl = _table_line_spans(t)

    def in_table(p: int) -> bool:
        return any(a <= p < b for a, b in tbl)

    alt = "|".join(sorted({re.escape(x) for x in terms}, key=len, reverse=True))
    rx = re.compile(rf"^\s?(?:{alt})") if alt else None
    pairs: dict[tuple[str, str], str] = {}
    plain: dict[str, str] = {}
    for v in values(src):
        if in_table(v.start):
            continue
        m = rx.match(t[v.end : v.end + 4]) if rx else None
        if m:
            term = m.group(0).strip()
            pairs.setdefault((v.token, term), f"{t[v.start : v.end].strip()} {term}")
        else:
            # 단위 없는 맨 수는 바로 앞 낱말을 붙여 어디의 수인지 보이게(「100」 → 「벌점 100」)
            lead = ""
            if re.fullmatch(r"\d+(?:\.\d+)?", v.token):
                before = t[: v.start]
                if before[-1:].isspace() and before.split():
                    lead = before.split()[-1][-8:] + " "
            plain.setdefault(v.token, _flat(lead + t[v.start : v.end]))
    covered = {k[0] for k in pairs}
    items = [("수치와 경계어", x) for x in pairs.values()]
    items += [("값", x) for k, x in plain.items() if k not in covered]
    items += [("조문 번호", x) for x in sorted(article_tokens(src))]
    shown = items[:max_items]
    lines: list[str] = []
    for head in ("수치와 경계어", "값", "조문 번호"):
        xs = [x for h, x in shown if h == head]
        if xs:
            lines.append(f"- {head}: " + " · ".join(xs))
    if len(items) > len(shown):
        lines.append(
            f"- 그 밖의 값 {len(items) - len(shown)}개도 원문 그대로 남겨야 합니다(원문에서 직접 확인)"
        )
    mod = modality_classes(src)
    if mod:
        lines.append(
            "- 양태(바꾸지 않음): "
            + " · ".join(MODALITY_LABEL[k] for k in MODALITY_LABEL if k in mod)
        )
    if _PROVISO_SRC.search(norm_ws(src)):
        lines.append(
            "- 단서: 「다만」 같은 예외·조건 단서가 있습니다 — 빠뜨리지 않고, 새 단서도 만들지 않습니다"
        )
    nneg = negation_count(src)
    if nneg:
        lines.append(
            f"- 부정: 원문에 부정 표현이 {nneg}개 있습니다 — 긍정으로 바꾸지 않고 같은 수로 둡니다"
        )
    if extras:
        lines += preservation_extras(src, legal=legal, marks=marks)
    if tbl:
        lines.append(
            f"- 표: 표 줄(| 로 시작) {len(tbl)}줄은 글자 그대로 옮깁니다(표 안의 값은 위 목록에 넣지 않음)"
        )
    return lines


def checks_digest() -> str:
    """검사기 판 지문 — 단위 장부 헤더에만 적음(열쇠 밖, 생성 공통 §G4.1)."""
    raw = "|".join(
        [
            CHECKER_VERSION,
            NUMNORM,
            str(LENGTH_RATIO),
            str(sorted(LENGTH_RATIO_BY_STYLE.items())),
            str(POLARITY_TOLERANCE),
            str(CONDITION_FAMILIES),
            str([n for n, _rx in _ARTIFACTS]),
            str(HEDGE_CLASSES),
            str((AMEND_STEMS, LEGAL_TERMS, _AMEND_REPLACE.pattern, _STATUTE_SENT.pattern)),
            str((SWAP_CLASSES, TECH_TERMS, STRUCTURED_KEEP_MIN, KEEP_GRAM, sorted(HEAD_NEUTRAL))),
            str(
                (
                    TITLE_MAX_CHARS,
                    TITLE_IN_SRC,
                    HEAD_SIM,
                    HEAD_LONG,
                    STRUCTURE_EXEMPT_STYLES,
                    BROKEN_MIN_DOCF,
                    hashlib.sha256(_COMMON_SYLLABLES.encode()).hexdigest()[:8],
                    _ODD_CHARS.pattern,
                )
            ),
            str(
                (
                    MIX_MIN_COUNT,
                    MIX_MIN_SHARE,
                    LEVEL_MIN_SENTENCES,
                    REPEAT_MIN_CHARS,
                    REPEAT_SRC_SIM,
                )
            ),
            *CHECK_IDS,
        ]
    )
    return hashlib.sha256(raw.encode()).hexdigest()[:12]


def as_dict(res: Iterable[CheckResult]) -> dict[str, str]:
    return {r.check: r.status for r in res}


def failures(res: Iterable[CheckResult]) -> list[Mapping[str, Any]]:
    return [{"check": r.check, "detail": r.detail} for r in res if r.failed]


# ───────────────────────────── 망침 표본(판정 감도 — 같은 함수를 qagen 도 씀) ─────────────────────────────


def break_fact(text: str, terms: Iterable[str] = DEFAULT_BOUNDARY_TERMS) -> tuple[str, str] | None:
    """글에서 사실 하나를 결정적으로 바꿈 — (바꾼 글, 종류 ∈ number|boundary|polarity). 바꿀 자리가 없으면 None.

    숫자: 처음 나오는 값의 숫자 하나 +1 · 경계어: 이상↔미만·이하↔초과 · 극성: 처음 「하여야」→「하여서는 아니」 대신 간단히 「한다」→「하지 아니한다」."""
    m = re.search(r"\d", text)
    if m:
        d = int(text[m.start()])
        return text[: m.start()] + str((d + 1) % 10) + text[m.start() + 1 :], "number"
    for a, b in (
        ("이상", "미만"),
        ("이하", "초과"),
        ("초과", "이하"),
        ("미만", "이상"),
        ("이내", "초과"),
    ):
        if a in terms and a in text:
            return text.replace(a, b, 1), "boundary"
    i = text.find("한다")
    if i >= 0:
        return text[:i] + "하지 아니한다" + text[i + 2 :], "polarity"
    return None


#: 판정 감도 갈래(판 2.4) — 후보에서 사실 하나를 결정적으로 바꾸는 종류. 순서가 같은 횟수일 때의 우선순위
BREAK_KINDS = ("number", "boundary", "modality", "negation", "proviso")
_BREAK_BOUNDARY = {"이상": "초과", "초과": "이상", "이하": "미만", "미만": "이하"}
_BREAK_PAIR = re.compile(r"(\d[\d,.]*(?:\s?[가-힣%℃]{1,4}){0,2}\s?)(이상|이하|초과|미만)")
_BREAK_PROHIB = re.compile(r"(?<=[가-힣])서는\s*(?:아니|안)\s*(된다|됩니다)")
_BREAK_OBLIG = re.compile(r"(하여야|해야)\s*(한다|합니다)")
_BREAK_PERM = re.compile(r"할\s*수\s*있(다|습니다)")
_BREAK_NEG_OFF = re.compile(r"하지\s*(아니한다|않는다|않습니다|아니합니다|아니하였다|않았다)")
_BREAK_NEG_MAP = {
    "아니한다": "한다",
    "않는다": "한다",
    "않습니다": "합니다",
    "아니합니다": "합니다",
    "아니하였다": "하였다",
    "않았다": "했다",
}
_BREAK_PROVISO = re.compile(r"(?:^|(?<=[\s.,;。]))다만[,，\s]")
_BREAK_PROVISO_END = re.compile(r"[.。](?=\s|$)|\n|$")


def break_fact_kind(
    text: str, kind: str, terms: Iterable[str] = DEFAULT_BOUNDARY_TERMS
) -> str | None:
    """후보 글에서 `kind` 의 사실 하나를 결정적으로 바꾼 글 — 바꿀 자리가 없으면 None(그 갈래는 건너뜀).

    number: 처음 숫자 한 자리 +1 · boundary: 수치 뒤 경계어 이상↔초과·이하↔미만(terms 에 있는 것만)
    modality: 금지 제거(~해서는 안 된다→~해도 된다) → 의무→허용(해야 한다→할 수 있다) → 허용→의무
    negation: 부정 제거(하지 아니한다→한다), 없으면 「한다」→「하지 아니한다」 삽입
    proviso: 「다만 …」 한 문장 삭제(남는 글이 짧거나 같으면 None)."""
    if kind == "number":
        m = re.search(r"\d", text)
        if not m:
            return None
        return text[: m.start()] + str((int(text[m.start()]) + 1) % 10) + text[m.start() + 1 :]
    if kind == "boundary":
        allowed = set(terms)
        for m in _BREAK_PAIR.finditer(text):
            if m.group(2) in allowed:
                return text[: m.start(2)] + _BREAK_BOUNDARY[m.group(2)] + text[m.end(2) :]
        return None
    if kind == "modality":
        m = _BREAK_PROHIB.search(text)
        if m:
            return text[: m.start()] + "도 " + m.group(1) + text[m.end() :]
        m = _BREAK_OBLIG.search(text)
        if m:
            new = "할 수 있다" if m.group(2) == "한다" else "할 수 있습니다"
            return text[: m.start()] + new + text[m.end() :]
        m = _BREAK_PERM.search(text)
        if m:
            new = "하여야 한다" if m.group(1) == "다" else "하여야 합니다"
            return text[: m.start()] + new + text[m.end() :]
        return None
    if kind == "negation":
        m = _BREAK_NEG_OFF.search(text)
        if m:
            return text[: m.start()] + _BREAK_NEG_MAP[m.group(1)] + text[m.end() :]
        i = text.find("한다")
        if i >= 0:
            return text[:i] + "하지 아니한다" + text[i + 2 :]
        return None
    if kind == "proviso":
        m = _BREAK_PROVISO.search(text)
        if not m:
            return None
        end = _BREAK_PROVISO_END.search(text, m.end())
        j = end.end() if end else len(text)
        out = (text[: m.start()].rstrip(" \t") + " " + text[j:].lstrip(" \t")).strip()
        return out if len(out) >= 10 and out != text.strip() else None
    raise ValueError(f"알 수 없는 망침 갈래 {kind!r} — {BREAK_KINDS}")


def break_kinds_applicable(text: str, terms: Iterable[str] = DEFAULT_BOUNDARY_TERMS) -> list[str]:
    """이 글에서 바꿀 자리가 있는 망침 갈래(BREAK_KINDS 순서)."""
    ts = tuple(terms)
    return [k for k in BREAK_KINDS if break_fact_kind(text, k, ts) is not None]
