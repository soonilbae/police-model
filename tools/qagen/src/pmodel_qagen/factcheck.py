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

NUMNORM = "numnorm-1"
CHECKER_VERSION = "fc-1"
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
    r"(?<![\d가-힣])(?P<n>[영공일이삼사오육칠팔구십백천만]+)(?P<u>개월|시간|년|월|일|분|명|회|원|조|항|호|세)(?![가-힣])"
)
_LIST_HEAD = re.compile(r"^[ \t]*(?:\d{1,3}[.)]|[①-⑳㉑-㉟]|[가-하][.)])\s+", re.M)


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
    for m in _DATE.finditer(t):
        claim(m, f"D:{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}")
    for m in _YEARMONTH.finditer(t):
        claim(m, f"D:{int(m.group(1)):04d}-{int(m.group(2)):02d}")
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
        if len(n) == 1 and n in _HAN_DIGIT:
            if u in (
                "회",
                "조",
            ):  # 「사회」·「일조」 오인 방지 — 한 글자 수사 + 회·조 는 수로 보지 않음
                continue
        elif not any(c in n for c in "십백천만") and len(n) > 1:
            continue
        v = _han_value(n)
        if v is None:
            continue
        claim(m, f"{v}{_UNIT_NORM.get(u, u)}")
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
    if not a and not b:
        return CheckResult("rp.numbers", "skip", "원문에 값 없음(1.0 이 아님)")
    if missing or added:
        return CheckResult("rp.numbers", "fail", f"원문에만 {missing} · 출력에만 {added}")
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


CHECK_IDS = (
    "rp.numbers",
    "rp.boundary_pairs",
    "rp.modality",
    "rp.polarity",
    "rp.proviso",
    "rp.no_new_entities",
    "rp.law_verbatim",
    "rp.length_ratio",
)


def run_checks(
    src: str,
    out: str,
    *,
    legal_quoted: bool,
    boundary_terms: Iterable[str] = DEFAULT_BOUNDARY_TERMS,
    known_names: Iterable[str] = (),
    only: Iterable[str] | None = None,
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
    ]
    if only is not None:
        keep = set(only)
        res = [r for r in res if r.check in keep]
    return res


def checks_digest() -> str:
    """검사기 판 지문 — 단위 장부 헤더에만 적음(열쇠 밖, 생성 공통 §G4.1)."""
    raw = "|".join(
        [CHECKER_VERSION, NUMNORM, str(LENGTH_RATIO), str(POLARITY_TOLERANCE), *CHECK_IDS]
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
