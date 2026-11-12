# SPDX-License-Identifier: Apache-2.0
"""사실 보존 결정적 검사 — 숫자 표기 정규화 `numnorm-1`(docs/design/generation-common.md §G7.2)과 다르게쓰기 C1 검사(docs/tools/rephrase.md §3.4).

이 파일은 rephrase 가 정본이고 qagen 이 **바이트 같은 사본**을 둔다(도구끼리 import 하지 않음 — gencore.py 와 같은 규칙).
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
CHECKER_VERSION = "fc-4"
#: 「수치 + 경계어」 짝의 기본 경계어(config synth.legal_boundary_terms 가 덮음)
DEFAULT_BOUNDARY_TERMS = ("이상", "이하", "초과", "미만", "이내", "내지")
#: 출력 ÷ 원문 글자 수 허용 구간(계약 상수 — 파일럿 분포로 다음 판 조정)
LENGTH_RATIO = (0.5, 2.0)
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
_DATE = re.compile(r"(?<!\d)(\d{4})\s*[.\-년]\s*(\d{1,2})\s*[.\-월]\s*(\d{1,2})\s*일?(?!\d)")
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
_INLINE_ENUM = re.compile(r"(?<![\d,])(?<!\d\.)(\d{1,2})[.)](?=\s?[가-힣\"“‘'(「])")
# 370조각 파일럿(2026-11-12)에서 값으로 잘못 센 구조 번호: 절 번호 「2.3.1.」, 「제3장」·「(1단계」, 각주 표지 「판례38)」
_SECTION_NUM = re.compile(r"(?<!\d)(?<!\d\.)(\d{1,2}(?:\.\d{1,2}){1,3})\.(?!\d)")
# 별표·별지 번호, 괄호 목록 번호 「(5)」, 개정 이력 주석 「<2010. 5. 4. 개정>」(주석 전체가 값 비교 밖)
_ANNEX = re.compile(r"(?:별표|별지|서식)\s?(?:제\s?)?(\d{1,3})")
_PAREN_ENUM = re.compile(r"\((\d{1,2})\)")
_REVISION = re.compile(
    r"<[^<>\n]{0,40}(?:개정|신설|삭제|삭 제|본조신설|전문개정|제목개정)[^<>\n]{0,20}>"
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
    for m in _REVISION.finditer(t):  # 개정 이력 주석 — 안의 날짜도 값이 아님(날짜보다 먼저)
        for i in range(m.start(), m.end()):
            taken[i] = True
    for m in _DATE.finditer(t):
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
                )
            ):  # 「사회」·「일조」·「사항」·「이호」 오인 방지 — 한 글자 수사 + 회·조·항·호 는 수로 보지 않음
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


def _struct_spans(text: str, t: str) -> list[int]:
    """구조 번호가 차지한 글자 위치 — prep 뒤 글(t) 기준. 동그라미 수는 NFKC 가 맨 숫자로 바꾸므로 원문에서 찾음(글자 수가 같을 때만)."""
    idx: list[int] = []
    if len(text) == len(t):
        idx += [m.start() for m in _CIRCLED.finditer(text)]
    for rx in (
        _STRUCT_REF,
        _INLINE_ENUM,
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
    out: set[int] = set()
    if len(text) == len(t):
        out |= {int(nfkc(m.group(0))) for m in _CIRCLED.finditer(text)}
    for rx in (_STRUCT_REF, _INLINE_ENUM, _UNIT_STRUCT, _FOOTNOTE, _ANNEX, _PAREN_ENUM):
        out |= {int(m.group(1)) for m in rx.finditer(t)}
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


def check_numbers(src: str, out: str) -> CheckResult:
    a, b = value_counter(src), value_counter(out)
    missing, added = counter_diff(a, b), counter_diff(b, a)
    _pair_unitless(missing, added)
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
    "prohibition": re.compile(
        r"아니\s*된다|아니\s*되|안\s*된다|안\s*됩|하여서는|해서는|할\s*수\s*없|하지\s*못|금지"
    ),
    "permission": re.compile(
        r"할\s*수\s*있|수\s*있(?:다|으며|는|습니다)|하여도\s*된다|해도\s*된다|허용"
    ),
    "deeming": re.compile(r"것으로\s*본다|간주|추정"),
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
_PERSON = re.compile(
    r"([가-힣]{2,4})\s?(?:씨|경위|경사|경장|순경|경감|경정|총경|변호사|검사|판사)|(?:피고인|원고|피해자|피의자|고소인)\s?([가-힣]{2,4})(?![가-힣])"
)
#: 사람 이름 후보에서 뺄 일반어(「피고인 본인」 류)
_PERSON_STOP = frozenset(
    {"본인", "측은", "에게", "에서", "이다", "이며", "등이", "또는", "및의", "에대", "의대"}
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
    t = unicodedata.normalize("NFC", text)
    out = set()
    for m in _PERSON.finditer(t):
        n = m.group(1) or m.group(2)
        if n and n not in _PERSON_STOP:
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


def check_length_ratio(src: str, out: str) -> CheckResult:
    n = max(1, len(src))
    r = len(out) / n
    lo, hi = LENGTH_RATIO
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


def repeated_sentences(src: str, out: str) -> list[str]:
    """출력에 20자 이상 문장이 2번 이상 나오는데 원문에서는 2번 미만인 것(문장 = 마침표류로 끝나는 조각).
    예외: 원문에 되풀이되는 문장(10자 이상, 2번 이상)과 글자 2-그램 자카드 ≥ 0.5 로 닮은 문장은 원문의 반복을 옮긴 것(부칙
    「이 규칙은 발령한 날부터 시행한다.」 가 여러 번 — 파일럿 채택분에서 표현만 조금 바뀐 같은 문장이 오탐으로 나옴)."""

    def count(t: str, min_chars: int) -> Counter[str]:
        return Counter(
            n
            for x in _sentences(t, strip_quotes=False)
            if _END_PUNCT.search(x.rstrip(_CLOSERS)) and len(n := norm_ws(x)) >= min_chars
        )

    a, b = count(src, REPEAT_MIN_CHARS), count(out, REPEAT_MIN_CHARS)
    src_dups = [k for k, n in count(src, REPEAT_SRC_DUP_MIN_CHARS).items() if n >= REPEAT_MIN_COUNT]
    return sorted(
        k
        for k, n in b.items()
        if n >= REPEAT_MIN_COUNT
        and a.get(k, 0) < REPEAT_MIN_COUNT
        and not any(_bigram_sim(k, d) >= REPEAT_SRC_SIM for d in src_dups)
    )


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
    mixed = int(n > 0 and mino >= MIX_MIN_COUNT and mino / n >= MIX_MIN_SHARE)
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
) -> list[CheckResult]:
    """C1 결정적 사실 보존 검사 전체. 반환 순서 = CHECK_IDS. 법령 문언 고정은 `legal_quoted` 일 때만(아니면 skip)."""
    res = [
        check_numbers(src, out),
        check_boundary_pairs(src, out, tuple(boundary_terms)),
        check_modality(src, out),
        check_polarity(src, out),
        check_proviso(src, out),
        check_no_new_entities(src, out, known_names=known_names),
        check_law_verbatim(src, out)
        if legal_quoted
        else CheckResult("rp.law_verbatim", "skip", "법령 quoted_explain 아님"),
        check_length_ratio(src, out),
        check_fluency(src, out, speech_level=speech_level),
    ]
    if only is not None:
        keep = set(only)
        res = [r for r in res if r.check in keep]
    return res


def checks_digest() -> str:
    """검사기 판 지문 — 단위 장부 헤더에만 적음(열쇠 밖, 생성 공통 §G4.1)."""
    raw = "|".join(
        [
            CHECKER_VERSION,
            NUMNORM,
            str(LENGTH_RATIO),
            str(POLARITY_TOLERANCE),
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
