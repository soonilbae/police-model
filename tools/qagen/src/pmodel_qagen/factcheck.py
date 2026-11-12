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
CHECKER_VERSION = "fc-6"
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


def condition_diffs(src: str, out: str) -> dict[str, tuple[int, int]]:
    """갈래 → (원문 수, 출력 수) — 탈락 판정에 걸린 갈래만."""
    a, b = condition_counts(src), condition_counts(out)
    bad: dict[str, tuple[int, int]] = {}
    for k, _p, mode, tol in CONDITION_FAMILIES:
        allowed = a[k] // tol if tol else 0
        if b[k] < a[k] - allowed or (mode == "both" and b[k] > a[k]):
            bad[k] = (a[k], b[k])
    return bad


def check_conditions(src: str, out: str) -> CheckResult:
    """rp.conditions — 조건·요건 구절(필요한 때·~하기 위하여·~한 경우·~에 한하여·제외·인근·~없는 한)의 갈래별 수가 보존되는지. 원문·출력 어디에도 없으면 skip."""
    a, b = condition_counts(src), condition_counts(out)
    if not any(a.values()) and not any(b.values()):
        return CheckResult("rp.conditions", "skip", "조건 구절 없음")
    bad = condition_diffs(src, out)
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
        check_numbers(src, out),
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
        check_conditions(src, out),
        check_table_rows(src, out),
        check_format_artifacts(src, out),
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


def _value_items(src: str, out: str) -> tuple[list[str], list[str]]:
    """check_numbers 와 같은 차이를 위치가 있는 문장으로 — (빠진 값 문장들, 새로 생긴 값 문장들)."""
    a, b = value_counter(src), value_counter(out)
    missing, added = counter_diff(a, b), counter_diff(b, a)
    _pair_unitless(missing, added)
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
        lost, gain = _value_items(src, out)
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
        for k, (x, y) in condition_diffs(src, out).items():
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


def preservation_checklist(
    src: str,
    terms: Iterable[str] = DEFAULT_BOUNDARY_TERMS,
    *,
    max_items: int = CHECKLIST_MAX_ITEMS,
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
