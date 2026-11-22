# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(OT)
"""결정적 검사 모듈 — 시범 검사기 K0~K7 이식 + D2-0554 ① 규칙 넷 + 현행 법령 시점(docs/tools/casegen.md §5). **순수 함수**(표준 라이브러리 + 죄명 표 데이터 모듈만).

정본 = 이 파일. eval `gensheet` ④ 가 `offense_table.py` 와 함께 **기계 사본**으로 받는다(바이트 같음 — 계약 §5 〔GA18〕). 그래서 이 모듈은 이 도구의 다른 모듈을 import 하지 않는다.
입력은 **좌표 꼴**(`CaseView`) 뿐 — 서류 `{name, text}` 목록 · 문항(근거 `{source, doc_id, start, end, quote}`) · 뼈대 표지(`marks` 사전) · 바꾼 사실 목록.
모델이 낸 문장 번호를 좌표로 바꾸는 일은 사본 밖(이 도구 `cgreq`·eval 의 저작 어댑터)이 한다.

검사 id(계약 §5.1·§5.2): cg.k0_shape · cg.k1_names · cg.k2_source_ids · cg.k2_copy · cg.k3_consistency · cg.k8_changes · cg.no_meta_phrase ·
cg.k5_basis · cg.k5_old_law · cg.k5_held_article · cg.k6_leak · cg.options · cg.record_needed · cg.forms_distinct · cg.k9_law_time · cg.answer_from_skeleton ·
cg.a_no_new_values · cg.a_no_new_names(응답 쪽) · cg.length_balance(run 끝 — `length_balance_drop`).
반환 = `Hit(check, detail, qid)` 목록(빈 목록 = 통과).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import offense_table as OT

CHECK_RULE = "cg-check-5"  # 5 = 문항 단계 집중 고침(D2-0625 ④): 보기 포함은 어절 단위(앞뒤가 한글로 붙은 포함은 뺌 — D2-0617 조율자 선택의 재실행 뒤 갈래) · 뼈대 계산 꼴(날짜·금액)의 뼈대 정답 값은 풀이에 써도 됨 · 법 적용 꼴 정답의 죄명 핵심·조문 번호가 기록에 있으면 서류 단계에서 잡음(문항 재시도로 못 고침) · 옮긴 구절을 지적에 보임 · 「…로 112 신고」 를 도로명 주소로 읽지 않음 · 4 = 피해자 특정 꼴은 보기 넷이 모두 기록에 그대로 나올 때만 「정답 글이 기록에 그대로 없음」 면제(계약 질문 §24.4 (a), D2-0617) · 3 = 시범 실생성 오탐 고침(도구 몫 되풀이 항목·「…로 16,000,000원」 도로명 오탐·법령 근거 조 열쇠·옮긴 범죄사실 대비 옮김) · 2 = 차단 목록 이름을 어절 경계로만 찾음(계약 질문 P (b), D2-0610)
SOURCES = ("judgment", "law", "record")
TOOL_KINDS = ("name", "place", "org", "date_shift")
MODEL_KINDS = (
    "narrative",
    "amount",
    "age",
    "time_of_day",
    "relation",
    "count",
    "injury",
    "weapon",
    "status",
)
CHANGE_KINDS = (*TOOL_KINDS, *MODEL_KINDS)
CIRCLED = "①②③④"


@dataclass(frozen=True)
class Hit:
    check: str
    detail: str
    qid: str | None = None


@dataclass(frozen=True)
class Evidence:
    source: str  #: judgment | law | record
    doc_id: str
    start: int
    end: int
    quote: str
    key: str | None = (
        None  #: 법령 근거면 조 열쇠(`법령|제N조`) — 구법·개정·보존 조 대조용(좌표 짓는 쪽이 채움)
    )


@dataclass(frozen=True)
class Question:
    qid: str
    form: str
    question: str
    options: tuple[str, ...]  #: 객관식 4지(그 밖 빈 묶음)
    answer: str  #: 객관식 = 보기 번호 「1」~「4」, 그 밖 = 답 글
    evidence: tuple[Evidence, ...]
    rationale: str = ""
    record_needed: bool = False
    answer_kind: str = "choice"
    fixed_by: str = "judgment"
    lookup: bool = False


@dataclass(frozen=True)
class CaseView:
    documents: tuple[tuple[str, str], ...]  #: (서류 이름, 본문)
    facts_changed: tuple[Mapping[str, Any], ...] | None  #: None = 칸 없음(필수 — 탈락)
    additions: tuple[str, ...] | None
    questions: tuple[Question, ...] = ()
    marks: Mapping[str, Any] = field(default_factory=dict)

    @property
    def record(self) -> str:
        return "\n".join(t for _n, t in self.documents)


# ───────────────────────────── 정규화·값 ─────────────────────────────


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s or "")


def ws(s: str) -> str:
    """공백 정규화 — NFC · 공백 하나로 · 앞뒤 공백 뗌."""
    return re.sub(r"\s+", " ", nfc(s)).strip()


def tight(s: str) -> str:
    return re.sub(r"[\s,·ㆍ「」『』\"'“”‘’()\-—.]", "", nfc(s))


_DATE = re.compile(
    r"(?<!\d)((?:19|20)\d{2})\s*(?:\.|년)\s*(\d{1,2})\s*(?:\.|월)(?:\s*(\d{1,2})\s*(?:\.|일)?)?(?!\d)"
)
#: 금액(judgment.AMOUNT 와 같은 규칙 — 판결 값 집합과 기록 값 집합을 같은 자로 잼)
_AMOUNT = re.compile(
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
_ART = re.compile(r"제\s*(\d+)\s*조(?:\s*의\s*(\d+))?")


def dates(text: str) -> list[tuple[int, int, int | None]]:
    out = []
    for m in _DATE.finditer(nfc(text)):
        y, mo = int(m.group(1)), int(m.group(2))
        d = int(m.group(3)) if m.group(3) else None
        if 1 <= mo <= 12 and (d is None or 1 <= d <= 31):
            out.append((y, mo, d))
    return out


def amount_value(s: str) -> int | None:
    t = re.sub(r"\s+", "", nfc(s)).replace(",", "")
    if not t:
        return None
    total, pos, seen = 0, 0, False
    for m in re.finditer(r"(\d+(?:\.\d+)?)(조|천억|백억|억|천만|백만|만|천)?", t):
        if m.start() != pos:
            return None
        total += int(round(float(m.group(1)) * _UNIT.get(m.group(2) or "", 1)))
        pos, seen = m.end(), True
    return total if seen and pos == len(t) else None


def amounts(text: str) -> list[int]:
    out = []
    for m in _AMOUNT.finditer(nfc(text)):
        v = amount_value(m.group(1))
        if v:
            out.append(v)
    return out


def articles(text: str) -> set[str]:
    return {f"제{int(a)}조" + (f"의{int(b)}" if b else "") for a, b in _ART.findall(nfc(text))}


def iso_tuple(iso: str) -> tuple[int, int, int | None]:
    p = iso.split("-")
    return int(p[0]), int(p[1]), (int(p[2]) if len(p) > 2 else None)


def _date_in(
    d: tuple[int, int, int | None], allowed: Iterable[tuple[int, int, int | None]]
) -> bool:
    for a in allowed:
        if (a[0], a[1]) == (d[0], d[1]) and (a[2] is None or d[2] is None or a[2] == d[2]):
            return True
    return False


def longest_common(a: str, b: str) -> int:
    """공백 정규화한 두 글의 가장 긴 공통 부분 문자열 길이 — n-글자 집합 이분 탐색(O((|a|+|b|) log L))."""
    a, b = ws(a), ws(b)
    if not a or not b:
        return 0
    lo, hi = 0, min(len(a), len(b))
    while lo < hi:
        mid = (lo + hi + 1) // 2
        grams = {b[i : i + mid] for i in range(len(b) - mid + 1)}
        if any(a[i : i + mid] in grams for i in range(len(a) - mid + 1)):
            lo = mid
        else:
            hi = mid - 1
    return lo


def common_piece(a: str, b: str, n: int) -> str:
    """공백 정규화한 a 에서 b 와 같은 길이 n 의 첫 공통 조각(`longest_common` 이 잰 길이로 — 재시도 안내에 옮긴 구절을 보임, cg-check-5). 없으면 빈 글."""
    a, b = ws(a), ws(b)
    if n <= 0:
        return ""
    grams = {b[i : i + n] for i in range(len(b) - n + 1)}
    return next((a[i : i + n] for i in range(len(a) - n + 1) if a[i : i + n] in grams), "")


# ───────────────────────────── 사건 층(서류를 본 뒤 — §5.1) ─────────────────────────────

_FIELD_LEAK = re.compile(r"적용\s*법\s*조|죄\s*명\s*[:：]")
_BLANK = re.compile(r"미기재")
_META = re.compile(r"가상의|가상 인물|\(가명\)|가명으로|예시로|예시 사건|허구의|지어낸")
_NAME_SLOT = re.compile(r"(?:성\s*명|이\s*름)\s*[:：]\s*([가-힣]{2,4})(?=[\s,.()（）]|$)")
#: 도로명 주소 「○○로 12」·「○○길 3-4」 — 번호 뒤 쉼표는 금액 자릿수가 아닐 때만(「명목으로 16,000,000원」 을 주소로 읽지 않음 — cg-check-3)
#: 번호 뒤가 「신고」면 주소가 아님(「관할 경찰서로 112 신고」 — cg-check-5 시범 재실행 오탐)
_ROAD_NO = re.compile(
    r"[가-힣0-9]{2,12}(?:로|길)\s*\d{1,4}(?:-\d{1,4})?(?!\s*신고)(?:\s|,(?!\d)|번|$)"
)
_LOT_NO = re.compile(r"\d{1,5}(?:-\d{1,5})?\s*번지")


def k0_shape(v: CaseView) -> list[Hit]:
    """서류 3~5 · 서류마다 이름·본문 · 「적용법조」·「죄명:」 칸 없음 · 「미기재」 3번 이상인 빈 서식 없음(v1 사고 D-0650)."""
    h: list[Hit] = []
    n = len(v.documents)
    if not 3 <= n <= 5:
        h.append(Hit("cg.k0_shape", f"서류 {n}개(3~5 여야 함)"))
    for i, (name, text) in enumerate(v.documents, 1):
        if not name.strip() or not text.strip():
            h.append(Hit("cg.k0_shape", f"서류 {i}: 이름·본문이 비었음"))
        if _FIELD_LEAK.search(text) or _FIELD_LEAK.search(name):
            h.append(Hit("cg.k0_shape", f"서류 {i}({name}): 「적용법조」·「죄명:」 칸"))
        if len(_BLANK.findall(text)) >= 3:
            h.append(
                Hit(
                    "cg.k0_shape",
                    f"서류 {i}({name}): 「미기재」 {len(_BLANK.findall(text))}곳 — 빈 서식",
                )
            )
    return h


def record_names(text: str, surnames: Iterable[str] = (), givens: Iterable[str] = ()) -> list[str]:
    """기록 속 사람 이름 — ① 「성명:」·「이름:」 칸 뒤 2~4 글자 ② 가상 이름 표의 성 + 이름 꼴(성 한 글자 + 표의 이름 두 글자)이 붙어 나온 곳.
    흔한 말을 이름으로 잘못 잡지 않게 역할 낱말 뒤 아무 낱말은 보지 않는다(정해 준 이름 밖 이름을 잡는 것이 목적)."""
    t = nfc(text)
    out = [m.group(1) for m in _NAME_SLOT.finditer(t)]
    gs = set(givens)
    sur = "".join(sorted({x for x in surnames if len(x) == 1}))
    if sur and gs:
        for m in re.finditer(f"(?<![가-힣])([{re.escape(sur)}])([가-힣]{{2}})(?![가-힣]{{2}})", t):
            if m.group(2) in gs:
                out.append(m.group(1) + m.group(2))
    return out


#: 이름 바로 뒤에 붙어도 「이름」으로 읽는 꼬리 조각(어절 경계 일치 — 계약 질문 P (b), D2-0610). 꼬리는 이 조각 1~3 개를 이은 것이어야 한다
#: (「홍길동이」·「홍길동은」·「홍길동씨에게」·「홍길동에게서는」). 조사·호칭·이름 뒤 서술격(이-) 꼴만 — 용언 어미(「-고」·「-며」·「-다」·「-였다」·「-여」)는 넣지 않는다:
#: 차단 목록에는 「이용하」·「유지하」 같은 용언 어간 꼴 이름이 있어 어미를 받으면 「이용하여」·「유지하였다」가 이름으로 잡힌다.
NAME_TAILS = frozenset(
    {
        # 호칭·의존 명사
        "씨", "님", "군", "양", "측", "등",
        # 격조사
        "이", "가", "께서", "을", "를", "의", "에", "에게", "에게서", "한테", "한테서", "께", "더러",
        "에서", "로", "으로", "로서", "으로서", "로써", "으로써", "로부터", "으로부터",
        "와", "과", "하고", "랑", "이랑", "보다", "처럼", "만큼", "같이",
        # 보조사
        "은", "는", "도", "만", "까지", "부터", "조차", "마저", "나", "이나", "든지", "이든지",
        "라도", "이라도", "야", "이야", "요", "마다", "밖에", "뿐",
        # 이름 뒤 서술격·인용(이- 붙은 꼴 + 모음 끝 이름의 「라는·라고·란」)
        "이다", "이고", "이며", "인", "이라는", "라는", "이라고", "라고", "이란", "란", "이라", "입니다", "이지만",
        # 서술격 과거·연결(이- 붙은 꼴만 — 모음 끝 이름의 「-였다」는 어간 꼴 이름 「…하였다」와 겹쳐 넣지 않음)
        "이었다", "이었고", "이었으며", "이었던", "이었는데", "이어서", "이면", "이므로", "이든", "일", "인지", "이지", "이기",
    }
)  # fmt: skip
_HANGUL_RUN = re.compile(r"[가-힣]+")


def _name_tail(s: str, k: int = 3) -> bool:
    """`s` 가 비었거나 `NAME_TAILS` 조각 k 개 이하를 이은 것인가."""
    if not s:
        return True
    return k > 0 and any(s.startswith(t) and _name_tail(s[len(t) :], k - 1) for t in NAME_TAILS)


def blocklist_names_in(text: str, blocklist: Iterable[str]) -> list[str]:
    """글 속 차단 목록 이름 — **어절 경계로만**(계약 질문 P (b), D2-0610): 한글 덩이(`[가-힣]+` — 앞이 한글이 아님)가 이름으로 시작하고,
    이름 뒤가 덩이 끝이거나 `NAME_TAILS` 조각(조사·호칭)만이면 이름으로 센다. 「홍길동」·「홍길동이」·「홍길동씨는」 → 잡음,
    「김홍길동」(앞이 한글)·「홍길동장」(조사 아닌 꼬리) → 안 잡음. 2 글자 미만 목록 항목은 보지 않는다."""
    blk = blocklist if isinstance(blocklist, (set, frozenset)) else set(blocklist)
    lens = sorted({len(b) for b in blk if len(b) >= 2})
    out: set[str] = set()
    for m in _HANGUL_RUN.finditer(nfc(text)):
        w = m.group(0)
        for n in lens:
            if len(w) >= n and w[:n] in blk and _name_tail(w[n:]):
                out.add(w[:n])
    return sorted(out)


def k1_names(v: CaseView, blocklist: Iterable[str]) -> list[Hit]:
    """기록 속 사람 이름 ⊆ 뼈대가 정한 가상 이름 · 실존 인물 차단 목록 이름 0(어절 경계 — `blocklist_names_in`) · 원천 판결 관여자 이름 0."""
    m = v.marks
    rec = v.record
    cast = set(m.get("cast_names") or [])
    parts = m.get("name_parts") or {}
    h: list[Hit] = []
    for n in sorted(set(record_names(rec, parts.get("surnames") or (), parts.get("givens") or ()))):
        if (
            n in cast
            or any(n.startswith(c) and len(n) - len(c) <= 1 for c in cast)
            or any(c[1:] == n for c in cast)
        ):
            continue
        h.append(Hit("cg.k1_names", f"정해 준 가상 이름 밖 이름 「{n}」"))
    blk = blocklist_names_in(rec, blocklist)
    if blk:
        h.append(Hit("cg.k1_names", f"실존 인물 차단 목록 이름 {blk[:5]}"))
    src = sorted({n for n in (m.get("source_names") or []) if n and n in rec})
    if src:
        h.append(Hit("cg.k1_names", f"원천 판결 관여자 이름 {src[:5]}"))
    return h


def k2_source_ids(v: CaseView) -> list[Hit]:
    """사건번호·원천 지명·원천 상호·도로명·번지 0."""
    rec = v.record
    h: list[Hit] = []
    toks = sorted(
        {
            t
            for t in (v.marks.get("source_tokens") or [])
            if t and re.search(r"(?<![가-힣])" + re.escape(t), rec)
        }
    )
    if toks:
        h.append(Hit("cg.k2_source_ids", f"원천 지명·상호·사건번호 {toks[:5]}"))
    road = _ROAD_NO.search(rec)
    if road:
        h.append(Hit("cg.k2_source_ids", f"도로명 주소 「{road.group(0).strip()}」"))
    lot = _LOT_NO.search(rec)
    if lot:
        h.append(Hit("cg.k2_source_ids", f"번지 「{lot.group(0)}」"))
    return h


def k2_copy(
    v: CaseView, facts_text: str, max_chars: int, also: Sequence[str] = ()
) -> tuple[list[Hit], int]:
    """판결 범죄사실 절과 기록의 가장 긴 공통 부분 문자열(공백 정규화) ≤ max_chars(설정 synth.case_application.copy_max_chars — 〔GA14〕 기준 글 = 범죄사실 절).
    `also` = 같은 범죄사실을 도구가 고쳐 보인 글(날짜를 옮긴 범죄사실 — cg-check-3) — 모델이 본 글 그대로 옮긴 것도 같은 상한으로 잼(가장 긴 쪽)."""
    refs = [facts_text, *also]
    lens = [longest_common(v.record, t) for t in refs]
    n = max(lens)
    if n <= max_chars:
        return [], n
    # 옮긴 구절을 지적에 붙임(재시도 안내가 어디를 고칠지 보임 — cg-check-5: 같은 64자 옮김을 재시도에서 되풀이한 사례)
    piece = common_piece(v.record, refs[lens.index(n)], n)
    return [
        Hit("cg.k2_copy", f"판결 범죄사실과 {n}자 연속 일치(> {max_chars}) — 옮긴 구절 「{piece}」")
    ], n


_DAMAGE = re.compile(r"피해\s*금액|피해액|편취액|편취\s*금액|피해\s*액수")
_COMPLAINT_DOC = re.compile(r"고소장")
_VICTIM_STMT = re.compile(r"피해자.*진술|진술.*피해자")
_EMERGENCY = re.compile(r"긴급\s*체포")


def k3_consistency(v: CaseView) -> list[Hit]:
    """죄명–피해 일관성(K3): 피해금액은 재산범죄만 · 고소장은 살아 있는 개인·법인 피해자만 · 피해자 없는 죄에 피해자 인물·고소장 없음 ·
    사망 피해자 진술·고소 없음 · 긴급체포는 법정형 장기 3년 이상만(현행 조문 구절 — 장기를 모르면 확인 못 함 = 탈락)."""
    m = v.marks
    rec = v.record
    h: list[Hit] = []
    vk = str(m.get("victim_kind") or "none")
    dead = bool(m.get("victim_dead"))
    complaint_docs = [n for n, _t in v.documents if _COMPLAINT_DOC.search(n) and "증거" not in n]
    if _DAMAGE.search(rec) and not m.get("property"):
        h.append(Hit("cg.k3_consistency", "재산범죄가 아닌데 피해금액 칸"))
    if complaint_docs and (vk not in ("individual", "org") or dead):
        h.append(
            Hit("cg.k3_consistency", f"고소장({complaint_docs[0]}) — 피해자 종류 {vk}·사망 {dead}")
        )
    if vk == "none" and "피해자" in rec:
        h.append(Hit("cg.k3_consistency", "피해자 없는 죄에 피해자 인물"))
    if dead and any(_VICTIM_STMT.search(n) for n, _t in v.documents):
        h.append(Hit("cg.k3_consistency", "사망 피해자의 진술 서류"))
    if _EMERGENCY.search(rec):
        mx = m.get("max_years")
        if mx is None:
            h.append(
                Hit("cg.k3_consistency", "긴급체포 — 법정형 장기를 현행 조문으로 확인하지 못함")
            )
        elif int(mx) < 3:
            h.append(Hit("cg.k3_consistency", f"긴급체포 요건(장기 3년 이상) 불충족 — 장기 {mx}년"))
    return h


#: 바꾼 사실 항목의 from·to 를 대 볼 때 지우는 꼴 — 익명 표지(공소외 N)·번호 붙은 역할(피고인 1)
_ANON = re.compile(r"공소외\s*\d+(?:\s*[,，~]\s*\d+)*|공소외인|공소외")
_ROLE_NO = re.compile(r"(피고인|피해자|피의자)\s*\d+")
#: 역할 낱말(사람이 아니라 자리) — to 의 역할은 from 에 있거나(이름만 바꿈) 도구가 정한 등장인물 역할이어야 함
ROLE_WORDS = (
    "배상신청인",
    "피고인",
    "피해자",
    "피의자",
    "참고인",
    "신고인",
    "고소인",
    "목격자",
    "경찰관",
)
#: 설명 낱말(사실이 아님 — 「판결상 미상」·「등장인물 지정」·「관할 경찰서」 같은 바꾼 사실 칸의 군말)
CHANGE_META = frozenset(
    [
        "없음",
        "익명",
        "익명의",
        "판결",
        "판결의",
        "판결상",
        "원판결",
        "원래",
        "원본",
        "원천",
        "기준",
        "미상",
        "불상",
        "불상의",
        "미기재",
        "생략",
        "등장인물",
        "지정",
        "지정된",
        "적용",
        "이동",
        "명칭",
        "이름",
        "성명",
        "등",
        "및",
        "외",
        "다수",
        "관할",
        "소재",
        "일반",
        "업종",
        "일반명",
        "내",
        "약",
        "담당",
        "년",
    ]
)
_YEAR_TOK = re.compile(
    r"(?<![\d,.])((?:19|20)\d{2})(?![\d,])(?!\s*(?:원|만|천|억|명|개|회|건|여|km|%|세|번|호|조|항))"
)
_DATE_TOK = re.compile(
    r"(?<!\d)(\d{4})\s*(?:[.\-/]|년)\s*(\d{1,2})(?:\s*(?:[.\-/]|월)\s*(\d{1,2}))?\s*(?:\.|일)?"
)


def _change_tokens(s: str, m: Mapping[str, Any], shift: int) -> tuple[set[str], set[str]]:
    """바꾼 사실 칸 글 → (역할 낱말 집합, 내용 낱말 집합). 도구가 정한 것(가상 이름·원천 이름·익명 표지·지명·날짜 이동)을 지우고
    날짜는 (from 이면 해 이동을 더해) 「D년-월-일」, 금액은 「A값」 낱말로. 설명 낱말(CHANGE_META)·해 이동 수는 뺌."""
    t = nfc(s)
    if shift:
        t = _YEAR_TOK.sub(lambda x: str(int(x.group(1)) + shift), t)
    t = _AMOUNT.sub(lambda x: f" A{amount_value(x.group(1))} ", t)
    t = _DATE_TOK.sub(
        lambda x: f" D{int(x.group(1))}-{int(x.group(2))}-{int(x.group(3)) if x.group(3) else ''} ",
        t,
    )
    for n in sorted({*(m.get("cast_names") or []), *(m.get("source_names") or [])}, key=len)[::-1]:
        if len(n) >= 2:
            t = t.replace(n, " ")
    t = _ROLE_NO.sub(lambda x: f" {x.group(1)} ", _ANON.sub(" ", t))
    for n in sorted({*(m.get("source_places") or []), *(m.get("region_tokens") or [])}, key=len)[
        ::-1
    ]:
        if len(n) >= 2:
            t = t.replace(n, " ")
    shift_toks = {
        str(abs(int(m.get("year_shift") or 0))),
        f"{abs(int(m.get('year_shift') or 0))}년",
    }
    roles: set[str] = set()
    content: set[str] = set()
    for tok in re.findall(r"A\d+|D[\d\-]+|\d+[가-힣]{0,2}|[가-힣A-Za-z]+", t):
        r = next((x for x in ROLE_WORDS if tok.startswith(x)), None)
        if r is not None:
            roles.add(r)
        elif tok not in CHANGE_META and tok not in shift_toks:
            content.add(tok)
    return roles, content


def restates_tool_change(c: Mapping[str, Any], m: Mapping[str, Any]) -> bool:
    """모델이 바꾼 사실 목록에 **도구 몫**(가상 이름·지명·날짜 이동)을 모델 kind 로 되풀이한 항목인가(cg-check-3 — 계약 §5.3 「이름·지명·기관·날짜 이동은 도구가 목록에 넣는다」).
    참 = 도구가 정한 것과 설명 낱말을 지운 뒤 from·to 의 내용 낱말(값·관계·신분 낱말 포함)이 같고, to 의 역할 낱말이 from 에 있음
    (from 이 비어 있으면 — 「없음」·「불상의 참고인」 — 도구가 정한 등장인물 역할만). 값이 하나라도 다르거나 빠지거나 더해지면 거짓(모델 몫 바꿈)."""
    if str(c.get("kind") or "") == "narrative":
        return False
    shift = int(m.get("year_shift") or 0)
    rf, cf = _change_tokens(str(c.get("from") or ""), m, shift)
    rt, ct = _change_tokens(str(c.get("to") or ""), m, 0)
    if cf != ct:
        return False
    if rt <= rf:
        return True
    cast_roles = {r for x in (m.get("cast_roles") or []) for r in ROLE_WORDS if r in str(x)}
    return not cf and not rf and rt <= cast_roles


def k8_changes(v: CaseView) -> list[Hit]:
    """바꾼 사실 목록 필수와 결론 영향(§5.3): ① 칸 필수·kind 닫힌 목록 ② 모델 몫 바꿈(narrative 밖)은 affects_conclusion = false,
    결론 민감 칸에 닿으면 탈락(fact_change_sensitive) ③ 선언하지 않은 바꿈 — 기록의 금액·날짜 ⊆ (범죄사실 값 + 해 이동) ∪ 목록 to ∪ additions 값(undeclared_change)."""
    m = v.marks
    h: list[Hit] = []
    if v.facts_changed is None or v.additions is None:
        return [Hit("cg.k8_changes", "facts_changed·additions 칸이 없음(필수)")]
    sens = set(m.get("sensitive") or [])
    to_texts: list[str] = []
    for i, c in enumerate(v.facts_changed, 1):
        kind = str(c.get("kind") or "")
        if kind not in CHANGE_KINDS:
            h.append(Hit("cg.k8_changes", f"바꾼 사실 {i}: kind {kind!r} 이 닫힌 목록 밖"))
            continue
        to_texts.append(str(c.get("to") or ""))
        if kind in TOOL_KINDS or restates_tool_change(c, m):
            continue
        if kind != "narrative" and c.get("affects_conclusion") is not False:
            h.append(
                Hit(
                    "cg.k8_changes",
                    f"바꾼 사실 {i}({kind}): 결론에 영향(affects_conclusion ≠ false)",
                )
            )
        if kind in sens:
            h.append(
                Hit("cg.k8_changes", f"fact_change_sensitive — 결론 민감 칸 {kind} 을(를) 바꿈")
            )
    shift = int(m.get("year_shift") or 0)
    allowed_dates = [
        (y + shift, mo, d) for y, mo, d in (iso_tuple(x) for x in m.get("fact_dates") or [])
    ]
    extra = "\n".join([*to_texts, *v.additions])
    allowed_dates += dates(extra)
    for x in m.get("allowed_dates") or []:
        allowed_dates.append(iso_tuple(x))
    allowed_amounts = set(m.get("fact_amounts") or []) | set(amounts(extra))
    rec = v.record
    bad_d = [d for d in dates(rec) if not _date_in(d, allowed_dates)]
    bad_a = sorted({a for a in amounts(rec) if a not in allowed_amounts})
    if bad_d:
        h.append(
            Hit(
                "cg.k8_changes",
                f"undeclared_change — 날짜 {[f'{y}.{mo}.{d or ""}' for y, mo, d in bad_d[:3]]}",
            )
        )
    if bad_a:
        h.append(Hit("cg.k8_changes", f"undeclared_change — 금액 {bad_a[:3]}"))
    return h


def no_meta_phrase(v: CaseView) -> list[Hit]:
    """「가상의」·「예시」·「(가명)」 같은 꾸밈 표지 0(시범 C09)."""
    m = _META.search(v.record)
    return [Hit("cg.no_meta_phrase", f"꾸밈 표지 「{m.group(0)}」")] if m else []


def case_checks(
    v: CaseView,
    *,
    blocklist: Iterable[str],
    facts_text: str,
    copy_max: int,
    facts_also: Sequence[str] = (),
) -> tuple[list[Hit], int]:
    """사건 층 검사 전부(§5.1 순서) → (지적, 범죄사실과 가장 긴 연속 일치 길이). `facts_also` = 모델에게 보인 고친 범죄사실(날짜 옮김)."""
    h = k0_shape(v) + k1_names(v, blocklist) + k2_source_ids(v)
    ch, n = k2_copy(v, facts_text, copy_max, facts_also)
    h += ch + k3_consistency(v) + k8_changes(v) + no_meta_phrase(v) + k6_record(v)
    return h, n


def offense_core(o: str) -> str:
    """죄명 핵심 — 괄호를 빼고 끝의 「죄」·「위반」을 뗌(`k6_leak` 의 법 적용 꼴 대조와 같은 규칙)."""
    return re.sub(r"(?:죄|위반)$", "", re.sub(r"\(.*?\)", "", str(o)))


def k6_record(v: CaseView) -> list[Hit]:
    """`cg.k6_leak` 의 기록 쪽 — 법 적용 꼴 정답에 들 죄명 핵심·조문 번호(`marks.answer_cores` — 좌표 짓는 쪽이 뼈대 정답에서 채움)가 기록에 있으면
    서류 단계에서 잡음(cg-check-5). 문항 단계의 같은 지적은 기록이 이미 정해져 문항 재시도로 못 고침 — 서류 재시도가 고치게 앞당김. 판정 규칙은 문항 층 `k6_leak` 와 같음(새 기준 아님).
    표지가 없으면(eval 저작 어댑터 등) 검사하지 않음 — 문항 층 `k6_leak` 가 그대로 봄."""
    rec = v.record
    toks = sorted({str(t) for t in v.marks.get("answer_cores") or [] if len(str(t)) >= 2})
    return [
        Hit("cg.k6_leak", f"서류 단계 — 법 적용 정답 「{t}」이 기록에 있음", None)
        for t in toks
        if t in rec
    ]


# ───────────────────────────── 문항 층(§5.2) ─────────────────────────────

_NEG = re.compile(
    r"옳지\s*않은|틀린\s*것|아닌\s*것은|적절하지\s*않은|해당하지\s*않는\s*것은|잘못된\s*것은"
)
_ALL = re.compile(r"모두\s*(?:옳|맞|틀|정답|해당)|모두\s*고르|위\s*보기\s*모두")
_OLD_QUOTE = re.compile(r"(?:^|[\s(「])구\s+[가-힣]|개정되기\s*전")


def source_fact_leak(text: str, marks: Mapping[str, Any]) -> list[str]:
    """판결 문장(J)이 다시 적은 원천 사실 조각 — 범죄사실 원천 날짜(`marks.fact_dates`, 이동 전 · 연월만 맞아도)와
    원천 지명·기관명(`marks.source_places` — 도구가 원천 조각에서 지명·기관 꼴만 고른 목록, 상호 꼴·사건번호 없음 · `cg.k2_source_ids` 와 같은 앞 경계).
    빈 목록 = 없음."""
    out: list[str] = []
    fd = [iso_tuple(x) for x in marks.get("fact_dates") or []]
    if fd:
        for d in dates(text):
            if _date_in(d, fd):
                out.append(f"{d[0]}.{d[1]}." + (f"{d[2]}." if d[2] else ""))
    t = nfc(text)
    for tok in sorted(set(marks.get("source_places") or [])):
        if tok and re.search(r"(?<![가-힣])" + re.escape(tok), t):
            out.append(tok)
    return sorted(set(out))


def k5_basis(v: CaseView, q: Question, sources: Mapping[str, str] | None = None) -> list[Hit]:
    """근거가 모두 실제 문장(원천 좌표가 맞고 글이 같음) · 정답 근거 ≥ 1 · 판결 근거는 범죄사실 절 밖(D2-0602 — marks.facts_span) · 판결 근거 문장에 원천 날짜·지명·기관명 없음(D2-0609 — `source_fact_leak`). 인용 글은 도구가 잘라 붙임(모델이 옮겨 적지 않음)."""
    h: list[Hit] = []
    if not q.evidence:
        return [Hit("cg.k5_basis", "근거가 없음", q.qid)]
    docs = dict(enumerate((t for _n, t in v.documents), 1))
    fs = v.marks.get("facts_span") or None
    for e in q.evidence:
        if e.source not in SOURCES or e.start < 0 or e.end <= e.start or not e.quote:
            h.append(Hit("cg.k5_basis", f"근거 좌표가 없거나 틀림({e.source} {e.doc_id})", q.qid))
            continue
        if (
            e.source == "judgment"
            and fs is not None
            and str(e.doc_id) == str(fs["doc_id"])
            and e.start < int(fs["end"])
            and e.end > int(fs["start"])
        ):
            # 〔CG4 · 사람 결정 D2-0602〕 판결 범죄사실은 응답에 인용하지 않음 — 사실 근거는 가상화한 기록 [R…] 로만
            h.append(
                Hit(
                    "cg.k5_basis",
                    f"판결 범죄사실 절 문장을 근거로 씀([{e.start}, {e.end}) — 사실 근거는 기록 문장 R… 로만)",
                    q.qid,
                )
            )
            continue
        leak = source_fact_leak(e.quote, v.marks) if e.source == "judgment" else []
        if leak:
            # 〔D2-0609 · 계약 질문 M (b)〕 판단 절 문장이 원천 날짜·지명·기관명을 다시 적으면 그 문장은 근거로 쓰지 않음
            h.append(
                Hit(
                    "cg.k5_basis",
                    f"판결 문장이 원천 사실 조각 {leak[:3]} 을 다시 적음 — 이 문장은 근거로 쓰지 않음(사실 근거는 기록 문장 R… 로만)",
                    q.qid,
                )
            )
            continue
        hay = None
        if e.source == "record":
            k = (
                int(str(e.doc_id).rsplit(":", 1)[-1])
                if str(e.doc_id).rsplit(":", 1)[-1].isdigit()
                else -1
            )
            hay = docs.get(k)
        elif sources is not None:
            hay = sources.get(e.doc_id)
        if hay is not None and hay[e.start : e.end] != e.quote:
            h.append(
                Hit(
                    "cg.k5_basis",
                    f"근거 인용이 원천 [{e.start}, {e.end}) 과 다름({e.source} {e.doc_id})",
                    q.qid,
                )
            )
    return h


def k5_old_law(v: CaseView, q: Question) -> list[Hit]:
    """판결의 「구 ○○법」 문장·구법 조·개정 뒤 바뀐 조를 법정형·소추조건·구성요건의 근거로 쓰지 않음(§5.4)."""
    old = set(v.marks.get("old_law") or [])
    rev = set(v.marks.get("revised_since") or [])
    h: list[Hit] = []
    for e in q.evidence:
        if e.source == "judgment" and _OLD_QUOTE.search(e.quote):
            h.append(
                Hit("cg.k5_old_law", f"판결의 구법 문장을 근거로 씀 — 「{e.quote[:30]}」", q.qid)
            )
        if e.source == "law" and e.key in old:
            h.append(
                Hit("cg.k5_old_law", f"판결이 구법으로 적용한 조 {e.key} 를 현행 근거로 씀", q.qid)
            )
        if e.source == "law" and e.key in rev and q.form in ("arrest", "prosecution"):
            h.append(
                Hit("cg.k5_old_law", f"선고 뒤 개정된 조 {e.key} 로 법정형·소추조건을 답함", q.qid)
            )
    return h


def k5_held_article(v: CaseView, q: Question) -> list[Hit]:
    """근거 조문이 보존 목록의 법령 조 단위가 아님(eval.md §21.3.2 ②)."""
    held = set(v.marks.get("held_articles") or [])
    return [
        Hit("cg.k5_held_article", f"근거 조 {e.key} 가 보존 목록 조 단위", q.qid)
        for e in q.evidence
        if e.source == "law" and e.key in held
    ]


def answer_text(q: Question) -> str:
    if (
        q.answer_kind == "choice"
        and q.answer.strip().isdigit()
        and 1 <= int(q.answer.strip()) <= len(q.options)
    ):
        return q.options[int(q.answer.strip()) - 1]
    return q.answer


#: 「정답 글이 기록에 그대로 없음」 을 조건부로 면제하는 꼴 — 기록에서 피해자가 드러나야 하는 꼴(cg-check-4, 계약 질문 §24.4 (a) · D2-0617)
RECORD_CHOICE_FORMS = frozenset({"victim_identify"})


def options_all_in_record(q: Question, rec: str) -> bool:
    """객관식 보기 넷이 서로 다르고 모두 기록에 그대로(공백 정규화) 나오는가 — 「보기 넷이 모두 기록 속 인물·기관」 의 결정적 판별.
    정답만 기록에 있는 것이 아니어서 기록이 정답을 흘리지 않음. 하나라도 기록에 없거나 넷이 아니면 거짓(면제 없음)."""
    o = [ws(x) for x in q.options]
    r = ws(rec)
    return (
        q.answer_kind == "choice"
        and len(o) == 4
        and len(set(o)) == 4
        and all(x and x in r for x in o)
    )


def k6_leak(v: CaseView, q: Question) -> list[Hit]:
    """법 적용 꼴 정답의 죄명 핵심·조문 번호가 기록에 없음 · 모든 꼴에서 정답 글(6자 이상)이 질문·기록에 그대로 없음.
    기록 허용: 기록 찾기 꼴 · 피해자 특정 꼴 가운데 보기 넷이 모두 기록에 그대로 나오는 문항(`options_all_in_record` — 아니면 그대로 탈락).
    질문 속 노출은 어느 꼴이든 막음."""
    rec = v.record
    h: list[Hit] = []
    ans = answer_text(q)
    if q.form in ("apply_offense", "apply_article"):
        toks = set(articles(ans)) if q.form == "apply_article" else set()
        for o in v.marks.get("offenses") or []:
            core = offense_core(o)
            if len(core) >= 2 and core in ans:
                toks.add(core)
        for t in sorted(toks):
            if t in rec:
                h.append(Hit("cg.k6_leak", f"법 적용 정답 「{t}」이 기록에 있음", q.qid))
    a = ws(ans)
    if len(a) >= 6:
        if a in ws(q.question):
            h.append(Hit("cg.k6_leak", "정답 글이 질문에 그대로 있음", q.qid))
        exempt = q.lookup or (q.form in RECORD_CHOICE_FORMS and options_all_in_record(q, rec))
        if not exempt and a in ws(rec):
            h.append(
                Hit(
                    "cg.k6_leak",
                    "피해자 특정 꼴 — 정답 글이 기록에 그대로 있는데 보기 넷이 모두 기록에 나오지 않음"
                    if q.form in RECORD_CHOICE_FORMS
                    else "정답 글이 기록에 그대로 있음",
                    q.qid,
                )
            )
    return h


def word_in(a: str, b: str) -> bool:
    """보기 a 가 보기 b 안에 **어절 단위로** 들어 있는가 — 앞뒤 글자가 한글이 아닌 자리(글 처음·끝·공백·부호)에서만 포함으로 봄(cg-check-5).
    「과실치상죄」 ⊂ 「업무상과실치상죄」(앞이 한글로 붙음)는 포함이 아님 · 「할 수 있다」 ⊂ 「검사의 승인 없이 할 수 있다」 는 포함
    (D2-0617 조율자 선택 — 글자 포함 유지 뒤 재실행에서도 남으면 어절 단위로)."""
    for m in re.finditer(re.escape(a), b):
        before = b[m.start() - 1] if m.start() > 0 else ""
        after = b[m.end()] if m.end() < len(b) else ""
        if not _HANGUL.match(before) and not _HANGUL.match(after):
            return True
    return False


_HANGUL = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")


def options_check(q: Question) -> list[Hit]:
    """객관식 보기 4·서로 다름·포함 관계 없음(어절 단위 — `word_in`)·정답 번호 하나 · 「모두 옳다」·부정 발문 금지."""
    h: list[Hit] = []
    if _NEG.search(q.question):
        h.append(Hit("cg.options", "부정 발문(옳지 않은 것·틀린 것)", q.qid))
    if q.answer_kind != "choice":
        if q.options:
            h.append(Hit("cg.options", "객관식이 아닌 꼴에 보기가 있음", q.qid))
        return h
    o = [ws(x) for x in q.options]
    if len(o) != 4 or len(set(o)) != 4 or any(not x for x in o):
        h.append(Hit("cg.options", f"보기 {len(o)}개·서로 다름이 아님", q.qid))
    for i, a in enumerate(o):
        for j, b in enumerate(o):
            if i != j and a and b and word_in(a, b):
                h.append(Hit("cg.options", f"보기 {i + 1} 이 보기 {j + 1} 에 포함됨", q.qid))
                break
    if any(_ALL.search(x) for x in o):
        h.append(Hit("cg.options", "「모두 옳다」류 보기", q.qid))
    if not (q.answer.strip().isdigit() and 1 <= int(q.answer.strip()) <= max(1, len(o))):
        h.append(Hit("cg.options", f"정답 번호 {q.answer!r} 가 보기 번호가 아님", q.qid))
    return h


def record_needed(v: CaseView, mn: int = 2, of: int = 3) -> list[Hit]:
    """기록 필요 꼴은 정답 근거에 기록 문장 ≥ 1 · 사건의 (채택) 문항 가운데 기록 근거 문항 ≥ 올림(n × mn / of)(설정 record_evidence_min — 〔GA15〕)."""
    h: list[Hit] = []
    with_rec = 0
    for q in v.questions:
        has = any(e.source == "record" for e in q.evidence)
        with_rec += has
        if q.record_needed and not has:
            h.append(Hit("cg.record_needed", "기록이 있어야 풀리는 꼴인데 기록 근거가 없음", q.qid))
    n = len(v.questions)
    need = -(-n * mn // of)
    if n and with_rec < need:
        h.append(
            Hit("cg.record_needed", f"기록 근거 문항 {with_rec}/{n} < 올림({n}×{mn}/{of}) = {need}")
        )
    return h


def forms_distinct(v: CaseView) -> list[Hit]:
    """사건 안 꼴 겹침 0 · 기록 찾기 꼴 ≤ 1 · 문항 꼴 = 배정한 꼴(순서까지)."""
    fs = [q.form for q in v.questions]
    h: list[Hit] = []
    if len(set(fs)) != len(fs):
        h.append(Hit("cg.forms_distinct", f"사건 안 꼴 겹침 {fs}"))
    if sum(q.lookup for q in v.questions) > 1:
        h.append(Hit("cg.forms_distinct", "기록 찾기 꼴이 둘 이상"))
    plan = list(v.marks.get("forms") or [])
    if plan and fs != plan:
        h.append(Hit("cg.forms_distinct", f"문항 꼴 {fs} ≠ 배정 {plan}"))
    return h


def k9_law_time(v: CaseView, q: Question) -> list[Hit]:
    """현행 법령 시점(§5.4): 법정형·소추조건 꼴의 근거에 현행 조문 문장이 있어야 함(판결 당시 법정형을 정답 근거로 쓰지 않음)."""
    if q.form not in ("arrest", "prosecution"):
        return []
    if not any(e.source == "law" for e in q.evidence):
        return [Hit("cg.k9_law_time", "법정형·소추조건 꼴인데 현행 조문 근거가 없음", q.qid)]
    return []


def answer_from_skeleton(v: CaseView, q: Question) -> list[Hit]:
    """정답 = 뼈대 계산값(skeleton 꼴만 — 〔GA23〕). marks.gold[꼴] = {kind, value(s)} — 객관식은 정답 보기가 표지 글을 담고 다른 보기는 담지 않음,
    날짜·금액은 값 같음, 조문 집합은 열쇠 집합 같음."""
    if q.fixed_by != "skeleton":
        return []
    gold = (v.marks.get("gold") or {}).get(q.form)
    if not gold:
        return [Hit("cg.answer_from_skeleton", "뼈대 정답이 없는 꼴", q.qid)]
    kind = gold.get("kind")
    ans = answer_text(q)
    bad = False
    if kind == "tokens":
        toks = [tight(t) for t in gold.get("any") or []]
        hit_ans = any(t and t in tight(ans) for t in toks)
        others = [o for i, o in enumerate(q.options, 1) if str(i) != q.answer.strip()]
        hit_other = any(t and t in tight(o) for o in others for t in toks)
        bad = not hit_ans or hit_other
    elif kind == "date":
        got = dates(ans)
        bad = not got or (got[0][0], got[0][1], got[0][2]) != iso_tuple(str(gold["value"]))
    elif kind == "amount":
        got = amounts(ans)
        bad = not got or got[0] != int(gold["value"])
    elif kind == "articles":
        want = {str(x).split("|", 1)[1] for x in gold.get("keys") or []}
        bad = articles(ans) != want
    return (
        [Hit("cg.answer_from_skeleton", f"정답이 뼈대 계산값({gold})과 다름", q.qid)] if bad else []
    )


def gold_value_texts(v: CaseView, q: Question) -> list[str]:
    """뼈대 계산 꼴(날짜·금액)의 뼈대 정답 값 글 — 정답이 기록에 없도록 만든 계산값(누범 기간 끝나는 날·합계 금액)이라 풀이가 그 값을 쓰면
    「근거·기록에 없는 값」 이 아님(cg-check-5 — 시범 재실행 누범 날짜 오탐). 그 값이 맞는지는 `answer_from_skeleton` 이 봄. 다른 꼴·표지 없음 = 빈 목록."""
    if q.fixed_by != "skeleton":
        return []
    gold = (v.marks.get("gold") or {}).get(q.form) or {}
    if gold.get("kind") == "date" and gold.get("value"):
        y, mo, d = iso_tuple(str(gold["value"]))
        return [f"{y}. {mo}." + (f" {d}." if d else "")]
    if gold.get("kind") == "amount" and gold.get("value") is not None:
        return [f"{int(gold['value']):,}원"]
    return []


def a_no_new_values(v: CaseView, q: Question) -> list[Hit]:
    """풀이 속 날짜·금액·조문이 근거 ∪ 기록 ∪ 질문(·보기) 안에만(§6.1 — sftgen 같은 규칙을 이 도구 id 로).
    법령 근거의 조 번호는 그 근거 문장의 조 열쇠(`Evidence.key` — 「형법|제268조」)에서도 읽음: 조문 본문 문장에는 자기 조 번호가 없고 모델은 머리(번호 붙은 원천의 조 머리)로 봄(cg-check-3)."""
    base = "\n".join(
        [
            *(e.quote for e in q.evidence),
            *(e.key.split("|", 1)[-1] for e in q.evidence if e.source == "law" and e.key),
            v.record,
            q.question,
            *q.options,
            *gold_value_texts(v, q),
        ]
    )
    bd, ba, bart = dates(base), set(amounts(base)), articles(base)
    h: list[Hit] = []
    nd = [d for d in dates(q.rationale) if not _date_in(d, bd)]
    na = sorted({a for a in amounts(q.rationale) if a not in ba})
    nart = sorted(articles(q.rationale) - bart)
    if nd or na or nart:
        h.append(
            Hit(
                "cg.a_no_new_values",
                f"풀이에 근거·기록에 없는 값 — 날짜 {nd[:2]} 금액 {na[:2]} 조문 {nart[:3]}",
                q.qid,
            )
        )
    return h


_LAW_NAME = re.compile(
    r"「([^」]{2,40}(?:법|법률|령|규칙))」|([가-힣ㆍ·]{2,30}(?:법률|특례법|처벌법|관리법|단속법))"
)


def a_no_new_names(v: CaseView, q: Question) -> list[Hit]:
    """풀이 속 법령 이름·사람 이름이 근거 ∪ 기록 ∪ 질문 안에만."""
    base = tight(
        "\n".join(
            [
                *(e.quote for e in q.evidence),
                v.record,
                q.question,
                *q.options,
                *(v.marks.get("law_names") or []),
            ]
        )
    )
    h: list[Hit] = []
    for m in _LAW_NAME.finditer(nfc(q.rationale)):
        nm = m.group(1) or m.group(2)
        if nm and tight(nm) not in base:
            h.append(Hit("cg.a_no_new_names", f"풀이에 근거에 없는 법령 이름 「{nm}」", q.qid))
            break
    cast = set(v.marks.get("cast_names") or [])
    parts = v.marks.get("name_parts") or {}
    for n in record_names(q.rationale, parts.get("surnames") or (), parts.get("givens") or ()):
        if n not in cast and n not in base:
            h.append(Hit("cg.a_no_new_names", f"풀이에 기록에 없는 사람 이름 「{n}」", q.qid))
            break
    return h


def question_checks(
    v: CaseView, *, sources: Mapping[str, str] | None = None, mn: int = 2, of: int = 3
) -> list[Hit]:
    """문항 층 검사 전부(§5.2 순서 — 문항마다 + 사건 단위)."""
    h: list[Hit] = []
    for q in v.questions:
        h += (
            k5_basis(v, q, sources)
            + k5_old_law(v, q)
            + k5_held_article(v, q)
            + k6_leak(v, q)
            + options_check(q)
        )
        h += (
            k9_law_time(v, q)
            + answer_from_skeleton(v, q)
            + a_no_new_values(v, q)
            + a_no_new_names(v, q)
        )
    h += record_needed(v, mn, of) + forms_distinct(v)
    return h


# ───────────────────────────── run 층(§5.2 끝 — after_run) ─────────────────────────────


def longest_is_answer(options: Sequence[str], answer: str) -> bool:
    """정답 보기가 (유일하게) 가장 긴 보기인가 — 공백 정규화 길이."""
    if not (answer.strip().isdigit() and 1 <= int(answer.strip()) <= len(options)):
        return False
    lens = [len(ws(o)) for o in options]
    i = int(answer.strip()) - 1
    return lens[i] == max(lens) and lens.count(max(lens)) == 1


def length_balance_drop(
    items: Sequence[tuple[str, Sequence[str], str]], max_share: float, order_key: Any
) -> tuple[list[str], dict[str, Any]]:
    """보기 길이 맞춤(cg.length_balance — D2-0554 ①·D2-0555 ① 0.30): 채택된 객관식 가운데 정답이 가장 긴 보기인 몫 ≤ max_share.
    넘으면 정답이 가장 긴 문항을 `order_key(qid)` 의 역순(자리 id sha256 역순)으로 내려 상한 안으로 — 결정적. 반환 = (내릴 qid, {before, after, n})."""
    longest = [qid for qid, opts, ans in items if longest_is_answer(opts, ans)]
    n = len(items)
    before = (len(longest) / n) if n else None
    drop: list[str] = []
    k, tot = len(longest), n
    for qid in sorted(longest, key=order_key, reverse=True):
        if tot == 0 or k / tot <= max_share:
            break
        drop.append(qid)
        k -= 1
        tot -= 1
    after = (k / tot) if tot else None
    return drop, {
        "n": n,
        "longest": len(longest),
        "before": before,
        "after": after,
        "dropped": len(drop),
    }


def norm_question(q: str) -> str:
    """같은 질문 판정 열쇠 — NFC·공백 접기·끝 문장부호 뗌."""
    return re.sub(r"[\s?.!。]+$", "", ws(q))


def masked_template(q: str, names: Iterable[str] = ()) -> str:
    """숫자·이름을 가린 틀(K4)."""
    t = re.sub(r"\d[\d,.]*", "#", norm_question(q))
    for n in sorted(set(names), key=len, reverse=True):
        if n:
            t = t.replace(n, "@")
    return t


def officials(offense: str) -> Mapping[str, Any] | None:
    """죄명 → 죄명 표 행(사건명 열쇠 대조)."""
    return OT.by_case_name().get(OT.name_key(offense))


__all__ = [
    "CHANGE_KINDS",
    "CHECK_RULE",
    "NAME_TAILS",
    "CaseView",
    "Evidence",
    "Hit",
    "RECORD_CHOICE_FORMS",
    "Question",
    "a_no_new_names",
    "a_no_new_values",
    "answer_from_skeleton",
    "blocklist_names_in",
    "case_checks",
    "forms_distinct",
    "k0_shape",
    "k1_names",
    "k2_copy",
    "k2_source_ids",
    "k3_consistency",
    "k5_basis",
    "k5_held_article",
    "k5_old_law",
    "k6_leak",
    "k8_changes",
    "k9_law_time",
    "length_balance_drop",
    "longest_common",
    "longest_is_answer",
    "masked_template",
    "no_meta_phrase",
    "norm_question",
    "options_all_in_record",
    "options_check",
    "question_checks",
    "record_needed",
]
