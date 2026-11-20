# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(VN)
"""판결 문서 읽기(결정적 — 모델 없음, docs/tools/casegen.md §4.1·§4.2). 판례 정제 문서(`md-v1` — `## 전문` 아래 `### <절 이름>`)에서 절을 찾고,
「법령의 적용」의 해당 법조를 `article-1` 열쇠(검증기 공용 정규화 — 기계 사본 `_vendor/pmodel_verify`)로 읽고, 범죄사실의 날짜·금액 값을 모은다.

판정자는 원천 칸·절 머리다(제목·본문 휴리스틱으로 사건 종류를 고르지 않음): 사건 종류 = `metadata.src.사건종류명`, 절 = `###` 머리.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from ._vendor.pmodel_verify import norms as VN

JUDGMENT_RULE = "cg-judgment-1"
_HEAD = re.compile(r"(?m)^(#{1,6})[ \t]*([^\n]*)$")
#: 판결 절 가운데 문장 번호를 붙여 모델에게 주는 절(범죄사실·법령의 적용·판단 — 계약 §6 인용 좌표)
FACTS_HEAD = re.compile(r"^범죄사실")
APPLICATION_HEAD = re.compile(r"^법령의적용")
JUDGE_HEAD = re.compile(r"판단")
#: 쓰지 않을 사실의 절(무죄·공소기각·면소 — 계약 §2 「판결이 인정하지 않은 사실을 쓰지 않는다」)
NOT_GUILTY_HEAD = re.compile(r"무죄|공소기각|면소")
#: 항소심의 「원심판결 기재와 같으므로 인용」 꼴(계약 §4.1 facts_by_reference — 시범 조사 §4.4 ④)
BY_REFERENCE = re.compile(
    r"(?:원심|제1심|원판결)[^\n]{0,300}?(?:기재|판시|적시)?[^\n]{0,80}?(?:같으므로|같다|동일하므로|같이)[^\n]{0,60}?인용"
    r"|(?:그대로|이를)\s*인용한다"
)
#: 해당 법조 뒤에 오는 양형·처분 머리(여기서 해당 법조 읽기를 멈춤)
_AFTER_APPLICABLE = re.compile(
    r"^\s*(?:\d+\s*[.)]|[가-하]\s*[.)]|[①-⑳])?\s*(?:상상적|경합|형의\s*선택|법률상|작량|정상|집행유예|몰수|추징|미결|노역|가납|선고유예|"
    r"누범|형의\s*감경|형의\s*가중|소년|보호관찰|사회봉사|수강|이수|공개|고지|취업제한|부착|치료|압수|비용|형의\s*면제|병과|벌금형|징역형|"
    r"처단형|양형|감경|가중)"
)
_HAEDANG = re.compile(r"해당\s*법\s*조|적용\s*법\s*조")
_OLD_PAREN = re.compile(r"\(([^()]*개정되기\s*전[^()]*)\)")
_OLD_PREFIX = re.compile(
    r"(?:^|[\s,(·ㆍ])구\s*([가-힣·ㆍ][가-힣·ㆍ\s]{0,40}?(?:법률|법|령|규칙))(?=\s*[\(제])"
)
_PAREN = re.compile(r"\([^()]*\)|\[[^\[\]]*\]|\{[^{}]*\}")
#: 「구 ○○법(… 개정되기 전의 것) 제N조」 — 구법 인용 조(data-engineer 검증 — 법령 전체에 표지를 붙이면 형법 다른 조까지 빠짐 ㉠ 6/10)
_OLD_CITE = re.compile(
    r"(?:^|[\s,(·ㆍ])구\s*([가-힣·ㆍ][가-힣·ㆍ ]{0,40}?(?:법률|법|령|규칙))\s*(?:\(([^()]*?)\))?\s*(제\s*\d+\s*조(?:\s*의\s*\d+)?)"
)
_UNTIL = re.compile(r"이하\s*(?:같다|같음|\S{0,4}\s*같다)")
#: 「구 ○○법(… 개정되기 전의 것) 제N조」 — 구법 인용 조(data-engineer 검증 — 법령 전체에 표지를 붙이면 형법 다른 조까지 빠짐 ㉠ 6/10)
_OLD_CITE = re.compile(
    r"(?:^|[\s,(·ㆍ])구\s*([가-힣·ㆍ][가-힣·ㆍ ]{0,40}?(?:법률|법|령|규칙))\s*(?:\(([^()]*?)\))?\s*(제\s*\d+\s*조(?:\s*의\s*\d+)?)"
)
_UNTIL = re.compile(r"이하\s*(?:같다|같음|\S{0,4}\s*같다)")
#: 범죄사실 안 날짜 — (년, 월, 일|None). 「2014. 3. 5.」·「2014.3.5」·「2014년 3월 5일」·「2014. 3.경」(일 없음)
DATE = re.compile(
    r"(?<!\d)((?:19|20)\d{2})\s*(?:\.|년)\s*(\d{1,2})\s*(?:\.|월)(?:\s*(\d{1,2})\s*(?:\.|일)?)?(?!\d)"
)
#: 금액 — 「3,000,000원」·「300만 원」·「1억 2,000만 원」·「5천만원」(한글 수 단위 조·억·천만·만)
AMOUNT = re.compile(
    r"(?<![\d,])(\d[\d,]*(?:\.\d+)?(?:[ ]?(?:조|천억|백억|억|천만|백만|만|천)(?:[ ]?\d[\d,]*(?:\.\d+)?)?)*)[ ]?원(?![가-힣]*(?:장|칙|래)(?![가-힣]))"
)
_UNIT = {
    "조": 10**12,
    "천억": 10**11,
    "백억": 10**10,
    "억": 10**8,
    "천만": 10**7,
    "백만": 10**6,
    "만": 10**4,
    "천": 10**3,
}


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def nows(s: str) -> str:
    return re.sub(r"\s+", "", s)


@dataclass(frozen=True)
class Section:
    """판결 절 하나 — 머리(공백 뺀 글)와 본문의 문서 좌표 [start, end)."""

    head: str
    start: int
    end: int


def sections(text: str) -> list[Section]:
    """`###` 머리 절(전문 아래 절) 목록 — 본문 = 머리 줄 다음부터 다음 머리 앞까지(끝 빈 줄 제외)."""
    heads = [m for m in _HEAD.finditer(text) if len(m.group(1)) == 3]
    out: list[Section] = []
    for i, m in enumerate(heads):
        a = m.end() + 1 if m.end() < len(text) and text[m.end()] == "\n" else m.end()
        b = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        while b > a and text[b - 1] in "\n ":
            b -= 1
        out.append(Section(nows(m.group(2)), a, max(a, b)))
    return out


def find(text: str, pat: re.Pattern[str]) -> Section | None:
    return next((s for s in sections(text) if pat.search(s.head)), None)


def facts_section(text: str) -> Section | None:
    return next((s for s in sections(text) if FACTS_HEAD.match(s.head)), None)


def application_section(text: str) -> Section | None:
    return next((s for s in sections(text) if APPLICATION_HEAD.match(s.head)), None)


def judge_sections(text: str) -> list[Section]:
    """판단 절 — 머리에 「판단」이 있고 무죄·공소기각·면소 절이 아닌 것(주장에 대한 판단 등)."""
    return [
        s
        for s in sections(text)
        if JUDGE_HEAD.search(s.head) and not NOT_GUILTY_HEAD.search(s.head)
    ]


def not_guilty_sections(text: str) -> list[Section]:
    return [s for s in sections(text) if NOT_GUILTY_HEAD.search(s.head)]


def by_reference(facts: str) -> bool:
    """범죄사실 절이 원심 판결을 인용하는가 — 절 어디든 인용 꼴(「원심 판시와 같으므로 이를 인용한다」 — 수정·추가분만 적은 항소심 절, 인용 문장이 끝에 오는 꼴 포함)."""
    return bool(BY_REFERENCE.search(facts))


def applicable_part(app: str) -> str:
    """「법령의 적용」 가운데 범죄사실에 대한 해당 법조 부분 — 「해당 법조」 머리 다음부터(없으면 처음부터) 양형·처분 머리 앞까지."""
    lines = app.split("\n")
    start = 0
    for i, ln in enumerate(lines):
        m = _HAEDANG.search(ln)
        if m:
            lines[i] = ln[
                m.end() :
            ]  # 머리 줄 안에 이어 적은 조(「1. 범죄사실에 대한 해당법조: 형법 제129조 제1항」)
            start = i
            break
    out: list[str] = []
    for ln in lines[start:]:
        if out and _AFTER_APPLICABLE.match(ln) and not re.search(r"제\s*\d+\s*조", ln[:6]):
            break
        out.append(ln)
    return "\n".join(out)


@dataclass(frozen=True)
class AppliedArticles:
    """해당 법조에서 읽은 조 열쇠(`법령 이름(공백 뺌)|제N조[의M]`, 나온 순서·중복 없음)와 구법 표지가 붙은 법령 이름."""

    keys: tuple[str, ...]
    old_laws: frozenset[str]  #: 법령 전체가 구법(괄호에 「이하 같다」)
    unknown_laws: tuple[str, ...]
    old_keys: frozenset[str] = frozenset()  #: 「구 ○○법(…) 제N조」로 직접 인용된 조

    def is_old(self, key: str) -> bool:
        return key in self.old_keys or key.split("|", 1)[0] in self.old_laws


_DOTS = str.maketrans({"·": "ㆍ", "・": "ㆍ", "‧": "ㆍ", "∙": "ㆍ"})
_SAME = ("같은법률", "같은법", "동법", "본법", "이법")


def law_key(name: str) -> str:
    """법령 이름 열쇠 — NFC·공백 뺌·가운뎃점 하나로(「아동·청소년」·「아동ㆍ청소년」 같게)."""
    return nows(nfc(name)).translate(_DOTS)


@dataclass
class LawNames:
    """아는 법령 이름(열쇠 꼴) — 조 앞 이름 덩이를 이름으로 풀 때 씀. 덩이 꼬리가 이름이거나(「각형법」→「형법」),
    덩이가 이름의 꼬리이고 그런 이름이 하나뿐일 때(검증기 `article-1` 이 「및」에서 이름을 자른 「정보보호등에관한법률」→「정보통신망이용촉진및정보보호등에관한법률」)."""

    names: frozenset[str]
    _tails: dict[str, set[str]] = field(default_factory=dict)

    @classmethod
    def of(cls, names: Iterable[str]) -> LawNames:
        ks = frozenset(law_key(n) for n in names if n)
        tails: dict[str, set[str]] = {}
        for k in ks:
            for i in range(1, len(k) - 5):
                tails.setdefault(k[i:], set()).add(k)
        return cls(ks, tails)

    def resolve(self, chunk: str) -> str | None:
        c = law_key(chunk)
        for n in range(len(c), 1, -1):
            if c[-n:] in self.names:
                return c[-n:]
        if len(c) >= 6:
            got = self._tails.get(c) or set()
            if len(got) == 1:
                return next(iter(got))
        return None


def applied_articles(app: str, laws: LawNames, *, whole: bool = False) -> AppliedArticles:
    """해당 법조 부분 → 조 열쇠. 「구 ○○법」·「(… 개정되기 전의 것)」이 붙은 법령은 구법(그 판결 안에서 그 법령의 모든 조 — 「이하 같다」 관행, 보수 쪽).
    이름 덩이가 「…같은법」·「…동법」으로 끝나면 바로 앞 법령(검증기 규칙이 앞 낱말 때문에 놓친 「경합범이므로 같은 법」)."""
    part = nfc(app if whole else applicable_part(app))
    old: set[str] = set()
    old_keys: set[str] = set()
    for m in _OLD_CITE.finditer(part):
        nm = laws.resolve(m.group(1)) or law_key(m.group(1))
        if m.group(2) and _UNTIL.search(m.group(2)):
            old.add(nm)  # 「(… 개정되기 전의 것, 이하 같다)」 — 그 판결 안 뒤 언급도 구법
        art = re.sub(r"\s+", "", m.group(3))
        old_keys.add(f"{nm}|{art}")
    flat = part
    while True:
        nxt = _PAREN.sub(" ", flat)
        if nxt == flat:
            break
        flat = nxt
    keys: list[str] = []
    unknown: list[str] = []
    prev: str | None = None
    for k in VN.article_keys(flat):
        name, art = k.split("|", 1)
        law = prev if name.endswith(_SAME) and prev else laws.resolve(name)
        if law is None:
            if name and name not in unknown:
                unknown.append(name)
            continue
        prev = law
        kk = f"{law}|{art}"
        if kk not in keys:
            keys.append(kk)
    return AppliedArticles(tuple(keys), frozenset(old), tuple(unknown), frozenset(old_keys))


# ───────────────────────────── 값(날짜·금액) ─────────────────────────────


@dataclass(frozen=True, order=True)
class DateVal:
    y: int
    m: int
    d: int | None = None

    def shifted(self, years: int) -> DateVal:
        return DateVal(self.y + years, self.m, self.d)

    def iso(self) -> str:
        return f"{self.y:04d}-{self.m:02d}" + (f"-{self.d:02d}" if self.d else "")


def dates(text: str) -> list[tuple[DateVal, int, int]]:
    """글 안 날짜 → (값, 시작, 끝) — 월 1~12·일 1~31 만."""
    out = []
    for m in DATE.finditer(nfc(text)):
        y, mo = int(m.group(1)), int(m.group(2))
        d = int(m.group(3)) if m.group(3) else None
        if not 1 <= mo <= 12 or (d is not None and not 1 <= d <= 31):
            continue
        out.append((DateVal(y, mo, d), m.start(), m.end()))
    return out


def amount_value(s: str) -> int | None:
    """금액 글(「원」 앞) → 원 단위 정수. 수가 없으면 None."""
    t = nows(nfc(s)).replace(",", "")
    if not t:
        return None
    total, pos, seen = 0, 0, False
    for m in re.finditer(r"(\d+(?:\.\d+)?)(조|천억|백억|억|천만|백만|만|천)?", t):
        if m.start() != pos:
            return None
        v = float(m.group(1))
        total += int(round(v * _UNIT.get(m.group(2) or "", 1)))
        pos = m.end()
        seen = True
    if not seen or pos != len(t):
        return None
    return total


def amounts(text: str) -> list[tuple[int, int, int]]:
    """글 안 금액 → (원, 시작, 끝). 0 원은 뺌."""
    out = []
    for m in AMOUNT.finditer(nfc(text)):
        v = amount_value(m.group(1))
        if v:
            out.append((v, m.start(), m.end()))
    return out


# ───────────────────────────── 관여자 이름(판사·검사·변호인) ─────────────────────────────

_SIG = re.compile(r"(?:재판장|판사|대법관|부장판사)\s+([가-힣]{3})(?=\s|$|\()")
_NAME3 = re.compile(r"(?<![가-힣])([가-힣]{3})(?=\s*(?:\(|,|$|\s외|\s*\n))")
#: 흔한 성(관여자 이름 거름 — 첫 글자가 성이 아닌 세 글자는 이름으로 보지 않음)
SURNAMES = frozenset(
    [
        "김",
        "이",
        "박",
        "최",
        "정",
        "강",
        "조",
        "윤",
        "장",
        "임",
        "한",
        "오",
        "서",
        "신",
        "권",
        "황",
        "안",
        "송",
        "전",
        "홍",
        "유",
        "류",
        "고",
        "문",
        "양",
        "손",
        "배",
        "백",
        "허",
        "남",
        "심",
        "노",
        "하",
        "곽",
        "성",
        "차",
        "주",
        "우",
        "구",
        "민",
        "진",
        "나",
        "지",
        "엄",
        "채",
        "원",
        "천",
        "방",
        "공",
        "현",
        "함",
        "변",
        "염",
        "여",
        "추",
        "도",
        "소",
        "석",
        "선",
        "설",
        "마",
        "길",
        "연",
        "위",
        "표",
        "명",
        "기",
        "반",
        "라",
        "왕",
        "금",
        "옥",
        "육",
        "인",
        "맹",
        "제",
        "모",
        "탁",
        "국",
        "어",
        "은",
        "편",
        "용",
        "예",
        "경",
        "봉",
        "사",
        "부",
    ]
)
_NOT_NAME = frozenset(
    {
        "변호사",
        "신빙성",
        "법무법인",
        "검사장",
        "지청장",
        "부장검",
        "공판검",
        "기소검",
        "국선변",
        "피고인",
        "공소외",
        "증거의",
        "판사의",
    }
)


def personnel_names(text: str) -> set[str]:
    """판결 관여자 이름(판사 서명 줄 · 검사·변호인 절의 세 글자 이름) — K1 「판사·검사·변호인 이름 0」의 재료. 첫 글자가 흔한 성인 세 글자만."""
    t = nfc(text)
    names = {m.group(1) for m in _SIG.finditer(t)}
    for s in sections(t):
        if s.head.startswith(("검사", "변호인")) and not re.search(r"판단|주장|의견", s.head):
            names |= {m.group(1) for m in _NAME3.finditer(t[s.start : s.end])}
    return {n for n in names if n[0] in SURNAMES and n not in _NOT_NAME}


def is_signature(sentence: str) -> bool:
    """판사 서명 줄(「판사 ○○○」·「재판장 판사 ○○○ 판사 ○○○」) — 모델에게 주는 원천 문장에서 뺌."""
    return bool(
        re.fullmatch(
            r"\s*(?:(?:재판장|부장판사|판사|대법관)\s*)+[가-힣]{2,4}(?:\s+(?:(?:재판장|부장판사|판사|대법관)\s*)+[가-힣]{2,4})*\s*",
            sentence,
        )
    )


def src_of(row: Mapping[str, Any]) -> Mapping[str, Any]:
    return ((row.get("metadata") or {}).get("src")) or {}


@dataclass
class JudgmentView:
    """판결 한 건의 결정적 읽기 결과."""

    doc_id: str
    text: str
    src: Mapping[str, Any]
    facts: Section | None = None
    application: Section | None = None
    judge: list[Section] = field(default_factory=list)
    not_guilty: list[Section] = field(default_factory=list)

    @classmethod
    def of(cls, row: Mapping[str, Any]) -> JudgmentView:
        text = nfc(str(row.get("text") or ""))
        return cls(
            str(row["id"]),
            text,
            src_of(row),
            facts_section(text),
            application_section(text),
            judge_sections(text),
            not_guilty_sections(text),
        )

    def body(self, s: Section | None) -> str:
        return self.text[s.start : s.end] if s is not None else ""

    @property
    def decided(self) -> int | None:
        v = self.src.get("선고일자")
        try:
            return int(str(v)) if v is not None else None
        except ValueError:
            return None
