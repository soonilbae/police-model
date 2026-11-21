# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(J·S·OT·FM)
"""자리 고르기 `cg.units` · 뼈대 `cg.skeleton` · 가상화 · 꼴 배정 `cg.assign`(결정적 — 모델 없음, docs/tools/casegen.md §4).

판결 문서 하나 = 자리 하나. 생성 전 제외 사유(닫힌 목록 — §4.1, 이 순서로 판정): not_criminal · held_out · facts_missing · facts_short ·
facts_by_reference · application_missing · old_law_only · offense_unknown · offense_not_adopted.

가상화는 도구가 먼저 정한다(모델은 고르지 않음 — §4.2): 인물 = 가상 이름 표의 성·이름 조합을 sha256(`cg:<seed>:<doc_id>:<역할>|<이름>`) 순으로 고르되
실존 인물 차단 목록·원천 판결에 나오는 이름·같은 사건 안 겹침을 건넘. 장소 = 가상 지명 표에서 원천에 나오지 않는 시·군·구. 날짜 = 사건 안 간격을 지키는 해 단위 이동(결과 2023~2025).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from . import forms as FM
from . import judgment as J
from . import offense_table as OT
from .statute import StatuteIndex

SKELETON_RULE = "cg-skeleton-2"  # 2 = 범죄사실이 피해자를 「피해자 공소외 N」 으로 적으면 따로 「피해자」 인물을 두지 않음(시범 실생성 14/20 사건 — 없는 피해자 이름이 기록에 따로 사람으로 섞임)
SKIP_REASONS = (
    "not_criminal",
    "held_out",
    "facts_missing",
    "facts_short",
    "facts_by_reference",
    "application_missing",
    "old_law_only",
    "offense_unknown",
    "offense_not_adopted",
)
#: 사건명 낱말 가운데 죄명이 아닌 것(부수 신청 — 죄명 표 대조에서 뺌)
NOT_OFFENSE_NAMES = (
    "부착명령",
    "배상명령신청",
    "배상명령",
    "보호관찰명령",
    "치료감호",
    "위치추적전자장치부착명령",
    "몰수",
    "추징",
)
TARGET_YEARS = (2023, 2025)
#: 역할 표지 — 「공소외 2에게」처럼 번호 뒤에 조사가 붙어도 번호까지 잡음(번호 뒤 숫자만 아니면 됨)
_ROLE = re.compile(r"(피고인|공소외|피해자)(?:\s*(\d{1,2})(?!\d)|\s*([A-Z])(?![A-Za-z]))?")
_CRIMINAL = "형사"


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def split_case_name(name: str) -> list[str]:
    """사건명 → 판결 죄명 낱말(괄호 밖 「·」·「,」로 나눔, 공백 뺌)."""
    out, depth, cur = [], 0, ""
    for ch in J.nfc(name or ""):
        if ch in "(（[":
            depth += 1
        elif ch in ")）]":
            depth = max(0, depth - 1)
        if depth == 0 and ch in "·ㆍ,，":
            out.append(cur)
            cur = ""
            continue
        cur += ch
    out.append(cur)
    return [OT.name_key(x) for x in out if x.strip()]


# ───────────────────────────── 가상화 표 ─────────────────────────────


@dataclass(frozen=True)
class SurrogateTables:
    """정제 가상 표 두 개(정제와 같은 파일 — 바꾸지 않음) + 실존 인물 차단 목록."""

    surnames: tuple[str, ...]
    givens: tuple[str, ...]
    regions: tuple[tuple[str, str], ...]  #: (시·도, 시·군·구 — 없으면 빈 글)
    blocklist: frozenset[str]

    @classmethod
    def parse(cls, names_tsv: str, regions_tsv: str, blocklist_txt: str) -> SurrogateTables:
        sur, giv, reg = [], [], []
        for ln in _data_lines(names_tsv)[1:]:
            c = ln.split("\t")
            if len(c) >= 2 and c[0] == "surname":
                sur.append(J.nfc(c[1]))
            elif len(c) >= 2 and c[0] == "given":
                giv.append(J.nfc(c[1]))
        for ln in _data_lines(regions_tsv)[1:]:
            c = ln.split("\t")
            if c and c[0]:
                reg.append((J.nfc(c[0]), J.nfc(c[1]) if len(c) > 1 else ""))
        blk = frozenset(J.nfc(x) for x in _data_lines(blocklist_txt) if x)
        return cls(tuple(sur), tuple(giv), tuple(reg), blk)


def _data_lines(text: str) -> list[str]:
    return [
        ln.rstrip("\r") for ln in text.split("\n") if ln.strip() and not ln.lstrip().startswith("#")
    ]


# ───────────────────────────── 뼈대 ─────────────────────────────


@dataclass(frozen=True)
class Skeleton:
    """판결 한 건의 결정적 뼈대(§4.2) — 정답 재료·가상화 표·꼴 재료. 직렬화(`as_record`)가 단위 장부·레코드에 실림."""

    doc_id: str
    sha256: str
    decided: int | None
    case_no: str
    case_name: str
    offenses: tuple[str, ...]  #: 채택된 죄명 표 행의 죄명(판결 죄명 순)
    articles: tuple[str, ...]  #: 해당 법조의 조 열쇠(나온 순)
    offense_keys: tuple[str, ...]  #: 채택 행의 조 열쇠(현행·구법 아님)
    old_law: tuple[str, ...]
    revised_since: tuple[str, ...]
    concurrence: str | None  #: imaginative | real | None
    prosecution: tuple[dict[str, str], ...]  #: [{kind, key, phrase}] — 현행·개정 전 조만
    victim_kind: str
    victim_dead: bool
    property: bool
    max_years: int | None  #: 채택 행의 법정형 장기 최댓값(구법·개정 뒤 조 행은 뺌 — 모르면 None)
    max_phrase: dict[str, str] | None  #: 그 장기의 근거 구절 {key, phrase}
    sensitive: tuple[str, ...]
    fact_dates: tuple[str, ...]  #: 범죄사실 날짜(ISO, 이동 전)
    fact_amounts: tuple[int, ...]
    amount_total: int | None
    repeat: dict[str, str] | None  #: 누범 {prior_end(이동 전), gold(이동 뒤 + 3년)}
    confiscation_keys: tuple[str, ...]
    markers: tuple[
        str, ...
    ]  #: attempt·co_principal·accident·confession·result_offense·judge_section
    roles: tuple[str, ...]  #: 범죄사실의 역할 표지(피고인·피고인 1·공소외 1·피해자 …)
    source_names: tuple[str, ...]  #: 원천에 나오는 사람 이름(관여자 — 기록에 쓰면 안 됨)
    source_tokens: tuple[str, ...]  #: 원천 지명·상호·도로명·사건번호 조각(기록에 쓰면 안 됨)
    not_guilty: tuple[str, ...]  #: 무죄·공소기각 절 머리(쓰지 않을 사실)
    cast: tuple[tuple[str, str], ...] = ()  #: (역할, 가상 이름)
    region: tuple[str, str] = ("", "")
    year_shift: int = 0
    forms: tuple[str, ...] = ()  #: 배정한 꼴(질문 순서)

    def as_record(self) -> dict[str, Any]:
        d = {k: getattr(self, k) for k in self.__dataclass_fields__}
        return json.loads(json.dumps(d, ensure_ascii=False))

    @property
    def shifted_dates(self) -> list[str]:
        return [shift_iso(x, self.year_shift) for x in self.fact_dates]


def shift_iso(iso: str, years: int) -> str:
    parts = iso.split("-")
    y = int(parts[0]) + years
    if len(parts) == 3 and parts[1] == "02" and parts[2] == "29" and not _leap(y):
        parts[2] = "28"
    return "-".join([f"{y:04d}", *parts[1:]])


def _leap(y: int) -> bool:
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


@dataclass
class Selection:
    """자리 고르기 결과 — 뼈대(채택 자리) 또는 건너뜀 사유. `offense_hits` = 표에 있던 판결 죄명(measure offense_coverage)."""

    doc_id: str
    skeleton: Skeleton | None = None
    skip: str | None = None
    names: tuple[str, ...] = ()
    covered: bool = False


@dataclass
class Adoption:
    """죄명 표 행 가운데 두 판정자 모두 「맞음」인 행 id(설정 casegen.offense_table_review) — None 이면 판정 파일 없음(전부 미채택)."""

    adopted: frozenset[str] | None = None

    def ok(self, row: Mapping[str, Any]) -> bool:
        return self.adopted is not None and OT.row_id(dict(row)) in self.adopted


def _year_shift(doc_id: str, seed: int, dates: Sequence[J.DateVal]) -> int:
    """해 단위 이동 — 모든 날짜를 같은 해 수만큼(간격 보존). 결과가 2023~2025 안에 드는 후보 가운데 sha256 순 첫째(2월 29일이 있으면 4의 배수만).
    범위가 2023~2025 를 넘는 사건(날짜 폭 > 2년 — 전과·앞선 경위가 든 범죄사실)은 가장 늦은 날짜가 2025 가 되게(미래 날짜를 만들지 않음 — measure date_span_over)."""
    if not dates:
        return 0
    lo, hi = min(d.y for d in dates), max(d.y for d in dates)
    cands = list(range(TARGET_YEARS[0] - lo, TARGET_YEARS[1] - hi + 1))
    if any(d.m == 2 and d.d == 29 for d in dates):
        cands = [c for c in cands if c % 4 == 0] or cands
    if not cands:
        return (
            TARGET_YEARS[1] - hi
        )  # 날짜 폭이 2년을 넘음 — 가장 늦은 날짜를 2025 로(앞선 전과·경위는 그 전 해로, 미래 날짜 없음)
    return sorted(cands, key=lambda c: sha(f"cg-shift:{seed}:{doc_id}:{c}"))[0]


#: 「피해자 공소외 1」·「피해자 공소외인」 — 범죄사실이 피해자를 익명 표지로 적은 자리(그 사건의 피해자 = 그 공소외 역할)
_VICTIM_ANON = re.compile(r"피해자\s*공소외(?:\s*(\d{1,2})(?!\d)|인)")


def victim_aliases(facts: str) -> list[str]:
    """범죄사실이 「피해자 공소외 N」 으로 적은 피해자 역할(`_roles` 의 역할 이름 꼴 — 「공소외 1」·「공소외」), 나온 순."""
    out: list[str] = []
    for m in _VICTIM_ANON.finditer(facts):
        r = f"공소외 {m.group(1)}" if m.group(1) else "공소외"
        if r not in out:
            out.append(r)
    return out


def _roles(facts: str) -> list[str]:
    """범죄사실의 역할 표지 → 등장인물 역할. 피해자를 「피해자 공소외 N」 으로 적은 판결은 따로 「피해자」 역할을 두지 않음(그 「피해자」 는 공소외 N 을 가리키는 말 — 〔cg-skeleton-2〕)."""
    seen: list[str] = []
    for m in _ROLE.finditer(facts):
        tag = m.group(2) or m.group(3)
        r = m.group(1) + (f" {tag}" if tag else "")
        if r not in seen:
            seen.append(r)
    if victim_aliases(facts) and "피해자" in seen:
        seen.remove("피해자")
    if not any(r.startswith("피고인") for r in seen):
        seen.insert(0, "피고인")
    return seen


#: 기록에 쓰면 안 되는 원천 조각 — 지명·상호·도로명·사건번호. 지명은 가상 지명 표(행정구역 이름 — 시·도·시·군·구)에 있는 이름과,
#: 그 이름 바로 뒤에 이어 적힌 하위 구역(일반구·동·읍·면·리 — 「수원시 권선구 매산로」)만 잡는다(「따르면」·「살펴보면」 같은 낱말을 지명으로 잡지 않게 — 시범 검사기의 멈춤 낱말 목록 대신 표에 기댐).
_SUB = re.compile(r"\s*([가-힣0-9]{1,8}(?:구|동|읍|면|리|로|길))(?![가-힣])")
#: 원천 기관·시설 이름(「수원중부경찰서」·「인천지방법원」·「합정역」) — 기록은 「관할 경찰서」처럼 이름 없이 써야 함(계약 §4.2 「기관은 없는 이름」)
_ORG = re.compile(
    r"(?<![가-힣])([가-힣0-9]{2,12}(?:경찰서|지구대|파출소|지방법원|고등법원|지원|검찰청|구청|시청|군청|도청|역|대학교|병원|은행|초등학교|중학교|고등학교))"
    r"(?=$|[\s,.()·「」\"'“”]|에|의|으로|로|와|과|이|가|은|는|을|를|앞|뒤|부근|근처)"
)
_ORG_STOP = ("지역", "구역", "영역", "전역", "관할", "해당")
_GENERIC_SUFFIX = re.compile(r"(?:내역|용역|징역|번역|무역|노역|지원|역할)$")
_PARTICLE_TAIL = re.compile(
    r"(?:에|으로|로|에서|에게|으로서|로서|여금|간에|이|가|은|는|을|를|와|과|도|의)$"
)
_GENERIC_WORD = frozenset(
    {
        "건설",
        "본사",
        "산업",
        "제공",
        "인수",
        "공금",
        "근로자",
        "해고자",
        "상임이사",
        "기업가치",
        "등기부등본",
        "감사보고서",
        "견적서",
    }
)
_GENERIC_INSTITUTION = re.compile(
    r"^(?:요양|대학|한방|동물|전문|노인요양|저축|상호저축|결제|경영|관리|금전|업무|운영|자금|생활안정|종합|개인|지역)(?:병원|은행|지원)$"
)
#: 광역 약칭(범죄사실의 「서울 마포구」 꼴 — 지명 표는 「서울특별시」라 따로)
_METRO = (
    "서울",
    "부산",
    "대구",
    "인천",
    "광주",
    "대전",
    "울산",
    "세종",
    "경기",
    "강원",
    "충북",
    "충남",
    "전북",
    "전남",
    "경북",
    "경남",
    "제주",
)
_CASE_NO = re.compile(r"(?<![\d가-힣])((?:19|20)?\d{2}[가-힣]{1,4}\d{1,6})(?![\d])")


def metro_abbrev(sido: str) -> str:
    """시·도 → 약칭(「충청북도」→충북, 「서울특별시」→서울) — 원천이 약칭으로 적은 시·도를 가상 지명으로 고르지 않게."""
    if sido[:2] in ("충청", "전라", "경상") and len(sido) >= 3:
        return sido[0] + sido[2]
    return sido[:2]


def is_generic_token(tok: str) -> bool:
    """흔한 낱말 — 원천 조각에서 뺌(data-engineer 검증 ㉠ 783 종 가운데 약 110 종이 일반 낱말)."""
    return bool(
        tok in _GENERIC_WORD
        or _GENERIC_SUFFIX.search(tok)
        or _GENERIC_INSTITUTION.match(tok)
        or (len(tok) <= 3 and _PARTICLE_TAIL.search(tok))
    )


_FIRM = re.compile(r"(?:주식회사|유한회사|\(주\)|㈜)[ \t]*([가-힣A-Za-z0-9]{2,15})")
_FIRM_STOP = re.compile(
    r"^(?:피해자|피고인|공소외|명의|대표|직원|소속|측|운영|소유|관련)|(?:의|에서|에게|로|으로|부터|는|은|이|가|을|를|과|와|도)$"
)


def source_tokens(text: str, case_no: str, regions: Sequence[tuple[str, str]] = ()) -> list[str]:
    """원천 판결의 지명·상호·사건번호 조각(K2 — 기록에 있으면 탈락)."""
    toks: set[str] = set()
    names = {x for r in regions for x in r if x}
    for nm in sorted(names, key=len, reverse=True):
        start = 0
        while True:
            i = text.find(nm, start)
            if i < 0:
                break
            start = i + len(nm)
            if i > 0 and "가" <= text[i - 1] <= "힣":
                continue  # 더 긴 낱말의 꼬리(「수원시」 앞에 한글이 붙음)
            toks.add(nm)
            pos = start
            for _ in range(3):
                m = _SUB.match(text, pos)
                if not m:
                    break
                toks.add(m.group(1))
                pos = m.end()
    for m in _ORG.finditer(text):
        t = m.group(1)
        if not t.endswith(_ORG_STOP[:4]) and not t.startswith(_ORG_STOP[4:]):
            toks.add(t)
    for m in _FIRM.finditer(text):
        t = m.group(1)
        if t and len(t) >= 2 and not re.fullmatch(r"\d+", t) and not _FIRM_STOP.search(t):
            toks.add(t)
    for part in re.split(r"[,\s()]+", case_no or ""):
        if len(part) >= 6:
            toks.add(part)
    for m in _CASE_NO.finditer(text):  # 병합·1심·인용 사건번호(「2016고합11」)
        toks.add(m.group(1))
    for m in re.finditer(
        r"(?<![가-힣])(" + "|".join(_METRO) + r")(?=\s+[가-힣]{1,6}(?:시|군|구)(?![가-힣]))", text
    ):
        toks.add(m.group(1))
    return sorted(t for t in toks if not is_generic_token(t))


#: 기관·시설 이름 꼴 전체 일치(`_ORG` 와 같은 접미 — 앞뒤 문맥 없이 조각 하나를 판정)
_ORG_FULL = re.compile(
    r"[가-힣0-9]{2,12}(?:경찰서|지구대|파출소|지방법원|고등법원|지원|검찰청|구청|시청|군청|도청|역|대학교|병원|은행|초등학교|중학교|고등학교)"
)
_SUB_FULL = re.compile(r"[가-힣0-9]{2,8}(?:구|동|읍|면|리|로|길)")
#: 꼴은 맞지만 일반 낱말인 조각(㉠ 형사 2,000 건 J 문장에서 잰 상위 — 「방면으로」·「선거구」·「남부권역」·「피해은행」 등)
_PLACE_GENERIC = re.compile(
    r"(?:[사삼오육]거리|지역구|선거구|권역|으로|자로|(?:계열|피해|개설|거래|대출|해당|상대|지급|발행|수탁|매입|채권|각|위)은행)$"
)


def place_org_tokens(tokens: Iterable[str], regions: Sequence[tuple[str, str]]) -> list[str]:
    """원천 조각 가운데 **지명·기관명**만(D2-0609 — 판단 절 문장 근거 막기의 범위 「원천 날짜·실재 기관명」).
    가상 지명 표의 시·도·시·군·구 이름 · 시·도 약칭 · 기관·시설 이름 꼴 · 지명 뒤 하위 구역(3 글자 이상). 상호 꼴(`_FIRM` — 「주식」·「자금」 같은
    일반 낱말이 섞임 ㉠ 형사 2,000 건 측정)·사건번호는 뺀다."""
    names = {x for r in regions for x in r if x}
    return sorted(
        {
            t
            for t in tokens
            if t in names
            or t in _METRO
            or ((_ORG_FULL.fullmatch(t) or _SUB_FULL.fullmatch(t)) and not _PLACE_GENERIC.search(t))
        }
    )


def _markers(
    view: J.JudgmentView, keys: Sequence[str], offenses: Sequence[str], case_names: Sequence[str]
) -> list[str]:
    app = view.body(view.application)
    m: list[str] = []
    if "형법|제30조" in keys:
        m.append("co_principal")
    if any("미수" in n for n in case_names) or "형법|제25조" in keys or "미수" in app:
        m.append("attempt")
    if any(
        k in keys
        for k in (
            "도로교통법|제54조",
            "도로교통법|제148조",
            "특정범죄가중처벌등에관한법률|제5조의3",
            "교통사고처리특례법|제3조",
        )
    ):
        m.append("accident")
    if "자백" in app or any(k in keys for k in ("형법|제153조", "형법|제157조")):
        m.append("confession")
    if any(x in o for o in offenses for x in ("치사", "치상", "상해")):
        m.append("result_offense")
    if view.judge:
        m.append("judge_section")
    return m


_REPEAT = re.compile(
    r"(?:형의\s*집행을\s*(?:종료|마치)|집행을\s*종료|형기를\s*마치|잔형기\s*면제|가석방\s*기간을\s*경과|만기\s*출소)"
)
_NOT_END = re.compile(r"구속\s*취소|보석|구속\s*집행정지|불구속")
_DT_LOOSE = re.compile(
    r"(?:((?:19|20)\d{2})\s*[.년]\s*)?(?:(같은\s*해|그\s*해)\s*)?(\d{1,2})\s*[.월]\s*(\d{1,2})\s*[.일]?"
)


def _repeat(view: J.JudgmentView, keys: Sequence[str]) -> J.DateVal | None:
    """누범 재료 — 법령의 적용에 형법 제35조가 있고, 판결 글의 「형의 집행을 종료」류 앞 90 자 안 마지막 날짜(해를 생략한 「같은 해 M. D.」는 앞 날짜의 해).
    구속취소·보석 석방은 종료가 아님, 여러 건이면 가장 늦은 날짜(누범 기준 — data-engineer 검증 ㉠ 17 가운데 3 틀림을 고침)."""
    if "형법|제35조" not in keys:
        return None
    best: J.DateVal | None = None
    for m in _REPEAT.finditer(view.text):
        win = view.text[max(0, m.start() - 90) : m.end()]
        if _NOT_END.search(win):
            continue
        last_y: int | None = None
        got: J.DateVal | None = None
        for d in _DT_LOOSE.finditer(win[: m.start() - max(0, m.start() - 90)]):
            y = int(d.group(1)) if d.group(1) else last_y
            if d.group(1):
                last_y = y
            if y is None:
                continue
            mo, dd = int(d.group(3)), int(d.group(4))
            if 1 <= mo <= 12 and 1 <= dd <= 31:
                got = J.DateVal(y, mo, dd)
        if got is not None and (best is None or got > best):
            best = got
    return best


_TOTAL = re.compile(
    r"(?:합계|총|모두\s*합하여|도합|합\s*계)\s*(?:금\s*)?((?:\d[\d,]*\s*(?:억|천만|백만|만|천)?\s*)+)원"
)


def _sum_of(total: int, prior: Sequence[int]) -> bool:
    """합계가 앞선 금액(뒤쪽 8개) 가운데 2~6개의 부분합과 같은가 — 기록의 금액으로 풀리는 합계만 금액 계산 꼴의 정답."""
    from itertools import combinations  # noqa: PLC0415

    vs = [v for v in prior if v != total][-8:]
    return any(sum(c) == total for k in range(2, min(6, len(vs)) + 1) for c in combinations(vs, k))


def _confiscation(app: str, laws: J.LawNames) -> list[str]:
    out: list[str] = []
    for ln in app.split("\n"):
        if "몰수" in ln or "추징" in ln:
            for k in J.applied_articles(ln, laws).keys:
                if k not in out:
                    out.append(k)
    return out


def select(
    row: Mapping[str, Any],
    *,
    held: frozenset[str] | set[str],
    laws: J.LawNames,
    statute: StatuteIndex,
    adoption: Adoption,
    min_facts_chars: int,
) -> Selection:
    """판결 한 건 → 자리 고르기(§4.1 순서) + 뼈대(§4.2 — 가상화·꼴 배정 전)."""
    doc_id = str(row["id"])
    src = J.src_of(row)
    sel = Selection(doc_id)
    if src.get("사건종류명") != _CRIMINAL:
        sel.skip = "not_criminal"
        return sel
    if doc_id in held:
        sel.skip = "held_out"
        return sel
    view = J.JudgmentView.of(row)
    facts = view.body(view.facts)
    if view.facts is None:
        sel.skip = "facts_missing"
        return sel
    if len(facts) < min_facts_chars:
        sel.skip = "facts_short"
        return sel
    if J.by_reference(facts):
        sel.skip = "facts_by_reference"
        return sel
    if view.application is None:
        sel.skip = "application_missing"
        return sel
    aa = J.applied_articles(view.body(view.application), laws)
    if aa.keys and all(aa.is_old(k) for k in aa.keys):
        sel.skip = "old_law_only"
        return sel
    names = [n for n in split_case_name(str(src.get("사건명") or "")) if n not in NOT_OFFENSE_NAMES]
    sel.names = tuple(names)
    table = OT.by_case_name()
    rows = [table.get(n) for n in names]
    if (
        not names
        or any(r is None for r in rows)
        or any(OT.row_key(r) not in aa.keys for r in rows if r is not None)
    ):
        sel.skip = "offense_unknown"
        return sel
    sel.covered = True
    rows_ok = [r for r in rows if r is not None]
    if not all(adoption.ok(r) for r in rows_ok):
        sel.skip = "offense_not_adopted"
        return sel
    sel.skeleton = build(view, aa, rows_ok, names, statute, laws)
    return sel


def build(
    view: J.JudgmentView,
    aa: J.AppliedArticles,
    rows: Sequence[Mapping[str, Any]],
    names: Sequence[str],
    statute: StatuteIndex,
    laws: J.LawNames,
) -> Skeleton:
    """뼈대 — 판결에서 뽑은 것 + 죄명 표 대조로 붙인 것(가상화·꼴은 `virtualize`·`assign` 이 채움)."""
    facts = view.body(view.facts)
    app = view.body(view.application)
    decided = view.decided
    keys = list(aa.keys)
    old = [k for k in keys if aa.is_old(k)]
    off_keys: list[str] = []
    revised: list[str] = []
    for r in rows:
        k = OT.row_key(dict(r))
        if k in old or statute.article(k) is None:
            continue
        if k not in off_keys:
            off_keys.append(k)
        if statute.revised_after(k, decided) and k not in revised:
            revised.append(k)
    pros: list[dict[str, str]] = []
    for r in rows:
        p = r.get("prosecution")
        if not p:
            continue
        pk = f"{r['law_doc']}|{p['article']}"  # type: ignore[index]
        rk = OT.row_key(dict(r))
        if (
            rk in old
            or pk in old
            or statute.revised_after(pk, decided)
            or statute.revised_after(rk, decided)
        ):
            continue
        if pk not in revised and statute.article(pk) is not None:
            ent = {
                "kind": str(p["kind"]),
                "key": pk,
                "phrase": str(p["phrase"]),
                "offense": str(r["offense"]),
            }  # type: ignore[index]
            if ent not in pros:
                pros.append(ent)
    mx: int | None = None
    mphrase: dict[str, str] | None = None
    if rows and all(r.get("max_years") is not None for r in rows):
        live = [
            r
            for r in rows
            if OT.row_key(dict(r)) in off_keys and OT.row_key(dict(r)) not in revised
        ]
        if len(live) == len(rows):
            top = max(live, key=lambda r: int(r["max_years"]))  # type: ignore[arg-type]
            mx = int(top["max_years"])  # type: ignore[arg-type]
            mphrase = {"key": OT.row_key(dict(top)), "phrase": str(top["phrase"])}
    vk = sorted({v for r in rows for v in r["victims"]})  # type: ignore[union-attr]
    victim = next((v for v in ("individual", "org", "state") if v in vk), "none")
    whole = J.applied_articles(
        app, laws, whole=True
    ).keys  # 경합·누범 조는 해당 법조 뒤 머리(경합범가중·누범가중) 아래에 있음
    conc = None
    if "형법|제40조" in whole and "형법|제37조" not in whole:
        conc = "imaginative"
    elif "형법|제37조" in whole and "형법|제40조" not in whole:
        conc = "real"
    fd = [d for d, _a, _b in J.dates(facts)]
    fa = [v for v, _a, _b in J.amounts(facts)]
    total = None
    mt = _TOTAL.search(facts)
    if mt:
        total = J.amount_value(mt.group(1))
        prior = [v for v, a, _b in J.amounts(facts) if a < mt.start()]
        if total is not None and not _sum_of(total, prior):
            total = None
    rep = _repeat(view, whole)
    offenses = [str(r["offense"]) for r in rows]
    marks = _markers(view, keys, offenses, names)
    personnel = sorted(J.personnel_names(view.text))
    return Skeleton(
        doc_id=view.doc_id,
        sha256=sha(view.text),
        decided=decided,
        case_no=str(view.src.get("사건번호") or ""),
        case_name=str(view.src.get("사건명") or ""),
        offenses=tuple(offenses),
        articles=tuple(keys),
        offense_keys=tuple(off_keys),
        old_law=tuple(old),
        revised_since=tuple(revised),
        concurrence=conc,
        prosecution=tuple(pros),
        victim_kind=victim,
        victim_dead=any(OT.is_death(o) for o in offenses),
        property=any(bool(r["property"]) for r in rows),
        max_years=mx,
        max_phrase=mphrase,
        sensitive=tuple(sorted({s for r in rows for s in r["sensitive_slots"]})),  # type: ignore[union-attr]
        fact_dates=tuple(d.iso() for d in fd),
        fact_amounts=tuple(fa),
        amount_total=total,
        repeat={"prior_end": rep.iso()} if rep is not None else None,
        confiscation_keys=tuple(k for k in _confiscation(app, laws) if k not in old),
        markers=tuple(marks),
        roles=tuple(_roles(facts)),
        source_names=tuple(personnel),
        source_tokens=(),  # 가상화 때 지명 표로 채움(virtualize)
        not_guilty=tuple(s.head for s in view.not_guilty),
    )


# ───────────────────────────── 가상화 ─────────────────────────────

#: 기록에 나올 수 있는 덧 인물(원천 역할 밖 — 도구가 이름을 정해 모델이 지어내지 않게)
EXTRA_ROLES = ("담당 경찰관", "참고인")


def virtualize(sk: Skeleton, view_text: str, tables: SurrogateTables, seed: int) -> Skeleton:
    """역할마다 가상 이름(차단 목록·원천에 나오는 이름·같은 사건 겹침 건넘)·원천과 다른 시·군·구·해 이동."""
    import dataclasses  # noqa: PLC0415

    used: set[str] = set()
    cast: list[tuple[str, str]] = []
    combos = [s + g for s in tables.surnames for g in tables.givens]
    for role in [*sk.roles, *EXTRA_ROLES]:
        ranked = sorted(combos, key=lambda n, r=role: sha(f"cg:{seed}:{sk.doc_id}:{r}|{n}"))
        pick = next(
            (
                n
                for n in ranked
                if n not in used
                and n not in tables.blocklist
                and n not in view_text
                and n[1:] not in view_text
            ),
            None,
        )
        if pick is None:  # pragma: no cover — 표가 비면(시작 전 검사가 막음)
            continue
        used.add(pick)
        cast.append((role, pick))
    toks = tuple(source_tokens(view_text, sk.case_no, tables.regions))
    metro = {t for t in toks if t in _METRO}
    regs = sorted(
        (
            r
            for r in tables.regions
            if r[1]
            and r[1] not in view_text
            and r[0] not in view_text
            and metro_abbrev(r[0]) not in metro
        ),
        key=lambda r: sha(f"cg-region:{seed}:{sk.doc_id}:{r[0]} {r[1]}"),
    )
    region = regs[0] if regs else ("", "")
    dates = [
        J.DateVal(int(x[:4]), int(x[5:7]), int(x[8:10]) if len(x) > 7 else None)
        for x in sk.fact_dates
    ]
    shift = _year_shift(sk.doc_id, seed, dates)
    rep = None
    if sk.repeat is not None:
        pe = shift_iso(sk.repeat["prior_end"], shift)
        rep = {
            "prior_end": sk.repeat["prior_end"],
            "prior_end_shifted": pe,
            "gold": shift_iso(pe, 3),
        }
    return dataclasses.replace(
        sk, cast=tuple(cast), region=region, year_shift=shift, repeat=rep, source_tokens=toks
    )


# ───────────────────────────── 꼴 배정 ─────────────────────────────


def materials(sk: Skeleton) -> set[str]:
    """뼈대에 있는 꼴 재료(forms.FORMS[*].needs 의 이름)."""
    have: set[str] = set()
    if sk.offense_keys:
        have.add("offense")
        have.add("current_article")
    if sk.prosecution:
        have.add("prosecution")
    if sk.max_years is not None and sk.max_phrase is not None:
        have.add("max_years")
    if sk.repeat is not None:
        have.add("repeat")
    if sk.concurrence is not None:
        have.add("concurrence")
    if sk.amount_total is not None:
        have.add("amount_total")
    if len(set(sk.fact_amounts)) >= 2:
        have.add("amount_two")
    if sk.fact_amounts:
        have.add("amount_one")
    if sk.property:
        have.add("property")
    if sk.confiscation_keys:
        have.add("confiscation")
    if sk.victim_kind != "none":
        have.add("victim")
    have.update(sk.markers)
    return have


def assign(
    sk: Skeleton, seed: int, *, enabled: Iterable[str], qmin: int, qmax: int, rmin: int, rof: int
) -> tuple[str, ...]:
    """꼴 배정 `cg.assign` — 재료가 있는 켠 꼴 가운데 서로 다른 꼴 n 개(n = sha256 순 [qmin, qmax], 재료가 모자라면 줄임 — 최소 qmin),
    기록 찾기 꼴 ≤ 1, 기록이 있어야 풀리는 꼴 ≥ 올림(n × rmin / rof). 그 조건을 못 맞추면 빈 묶음(자리는 남되 질문 없음 — 호출자가 셈)."""
    have = materials(sk)
    on = [
        f for f in FM.FORM_IDS if f in set(enabled) and all(x in have for x in FM.FORMS[f]["needs"])
    ]  # type: ignore[union-attr]
    rank = sorted(on, key=lambda f: sha(f"cg-form:{seed}:{sk.doc_id}:{f}"))
    span = qmax - qmin + 1
    n = qmin + int(sha(f"cg-n:{seed}:{sk.doc_id}"), 16) % span
    for k in range(n, qmin - 1, -1):
        need = FM.needed_of(k, rmin, rof)
        rec = [f for f in rank if FM.is_record_needed(f)]
        picked: list[str] = []
        lookups = 0
        for f in rec:
            if len(picked) >= need:
                break
            if FM.FORMS[f]["lookup"] and lookups >= 1:
                continue
            lookups += bool(FM.FORMS[f]["lookup"])
            picked.append(f)
        if len(picked) < need:
            continue
        for f in rank:
            if len(picked) >= k:
                break
            if f in picked or (FM.FORMS[f]["lookup"] and lookups >= 1):
                continue
            lookups += bool(FM.FORMS[f]["lookup"])
            picked.append(f)
        if len(picked) == k:
            return tuple(sorted(picked, key=lambda f: sha(f"cg-order:{seed}:{sk.doc_id}:{f}")))
    return ()


__all__ = [
    "Adoption",
    "EXTRA_ROLES",
    "SKIP_REASONS",
    "Selection",
    "Skeleton",
    "SurrogateTables",
    "assign",
    "build",
    "materials",
    "place_org_tokens",
    "select",
    "shift_iso",
    "source_tokens",
    "split_case_name",
    "victim_aliases",
    "virtualize",
]
