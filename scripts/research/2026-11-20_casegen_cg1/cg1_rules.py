"""CG1 검증에서 나온 선별·정제 규칙 후보 — 순수 함수(tool-builder 이식용). 실측: 이 폴더의 test_rules.py."""
import re
import unicodedata

# 1) 항소심 「원심 기재와 같으므로 인용」 — 첫 400자 제한을 풀고 절 전체에서 찾음(인용 문장이 끝에 오는 꼴 11/200)
_BYREF = re.compile(
    r"(?:원심|제1심|원판결)[^\n]{0,300}?(?:기재|판시|적시)?[^\n]{0,80}?(?:같으므로|같다|동일하므로|같이)[^\n]{0,60}?인용"
    r"|(?:그대로|이를)\s*인용한다"
)


def by_reference_any(facts: str) -> bool:
    return bool(_BYREF.search(facts))


# 2) 금액 — 「N원인 것처럼」·「N원인」(이다) 의 「원인」 때문에 금액이 빠짐. 숫자가 앞에 있으면 「원」 뒤 낱말을 보지 않는다.
_UNIT = {"조": 10**12, "천억": 10**11, "백억": 10**10, "억": 10**8, "천만": 10**7, "백만": 10**6, "만": 10**4, "천": 10**3}
AMOUNT2 = re.compile(
    r"(?<![\d,])(\d[\d,]*(?:\.\d+)?(?:[ ]?(?:조|천억|백억|억|천만|백만|만|천)(?:[ ]?\d[\d,]*(?:\.\d+)?)?)*)[ ]?원(?![가-힣]*(?:장|칙|래)(?![가-힣]))"
)


def amounts2(text: str) -> list[int]:
    out = []
    for m in AMOUNT2.finditer(unicodedata.normalize("NFC", text)):
        s = m.group(1).replace(",", "").replace(" ", "")
        tot, pos = 0, 0
        for mm in re.finditer(r"(\d+(?:\.\d+)?)(조|천억|백억|억|천만|백만|만|천)?", s):
            if mm.start() != pos:
                tot = 0
                break
            tot += int(round(float(mm.group(1)) * _UNIT.get(mm.group(2) or "", 1)))
            pos = mm.end()
        if tot:
            out.append(tot)
    return out


# 3) 합계 금액 — 앞 문단 금액 2~6개의 부분합과 맞을 때만 amount_total (별지 범죄일람표·허위 보증금·채무 합계 거름)
def total_is_sum_of_prior(total: int, prior_values: list[int]) -> bool:
    from itertools import combinations

    vs = [v for v in prior_values if v != total][-8:]
    return any(sum(c) == total for k in range(2, min(6, len(vs)) + 1) for c in combinations(vs, k))


# 4) 누범 기준 날짜 — 「같은 해 10. 10.」 처럼 해가 빠진 날짜를 앞 날짜의 해로 읽고, 구속취소·보석 석방(출소)은 형 집행 종료가 아님
_DT = re.compile(r"(?:((?:19|20)\d{2})\s*[.년]\s*)?(?:(같은\s*해|그\s*해)\s*)?(\d{1,2})\s*[.월]\s*(\d{1,2})\s*[.일]?")
_END = re.compile(r"(?:형의\s*집행을\s*(?:종료|마치)|집행을\s*종료|형기를\s*마치|잔형기\s*면제|가석방\s*기간을\s*경과|가석방기간을\s*경과|만기\s*출소)")
_NOT_END = re.compile(r"구속취소|보석|구속\s*집행정지|불구속")


def repeat_prior_end(window_before_end: str, full_year_hint: int | None = None) -> str | None:
    """`_END` 앞 80자 안 마지막 날짜 → ISO. 해가 없으면(같은 해) 그 앞 완전한 날짜의 해."""
    last_y = full_year_hint
    best = None
    for m in _DT.finditer(window_before_end):
        y = int(m.group(1)) if m.group(1) else last_y
        if m.group(1):
            last_y = y
        if y is None:
            continue
        mo, d = int(m.group(3)), int(m.group(4))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            best = f"{y:04d}-{mo:02d}-{d:02d}"
    return best


def repeat_candidates(text: str) -> list[tuple[str, str]]:
    """본문에서 (종료 문구, ISO 날짜) 전부 — 구속취소 석방은 제외. 호출 쪽이 마지막(가장 늦은) 것을 고름."""
    out = []
    for m in _END.finditer(text):
        win = text[max(0, m.start() - 90): m.end()]
        if _NOT_END.search(win):
            continue
        dt = repeat_prior_end(win)
        if dt:
            out.append((m.group(0), dt))
    return out


# 5) 구법 표지 범위 — 「구 형법(… 개정되기 전의 것) 제42조」 는 제42조만 구법. 법령 전체를 구법으로 붙이지 않음.
_CIT = re.compile(
    r"구\s*([가-힣 ·ㆍ]{2,40}?(?:법률|법|령))\s*(?:\(([^()]*개정되기\s*전[^()]*)\))?\s*(제\s*\d+\s*조(?:\s*의\s*\d+)?)"
)


def old_cited_articles(app: str) -> set[tuple[str, str]]:
    return {(re.sub(r"\s+", "", m.group(1)), re.sub(r"\s+", "", m.group(3))) for m in _CIT.finditer(unicodedata.normalize("NFC", app))}


# 6) 원천 토큰 거름 — 일반 낱말·조사 꼴 제외
_GENERIC_SUFFIX = re.compile(r"(?:내역|용역|징역|번역|무역|노역)$")
_PARTICLE_TAIL = re.compile(r"(?:에|으로|로|에서|에게|으로서|로서|여금|간에|이|가|은|는|을|를|와|과|도|의)$")
_GENERIC_WORD = frozenset({"건설", "본사", "산업", "제공", "인수", "공금", "근로자", "해고자", "상임이사", "기업가치", "등기부등본", "감사보고서", "견적서"})
_GENERIC_INSTITUTION = re.compile(r"^(?:요양|대학|한방|동물|전문|노인요양|저축|상호저축|결제|경영|관리|금전|업무|운영|자금|생활안정)(?:병원|은행|지원)$")


def is_generic_token(tok: str, df_other_docs: int = 0, n_other_docs: int = 1) -> bool:
    """df_other_docs = 다른 판결 글에서 이 토큰이 낱말 첫머리로 나오는 판결 수. 10% 넘으면 일반 낱말로 봄(지명 표에 있는 이름은 호출 쪽이 먼저 통과)."""
    if tok in _GENERIC_WORD or _GENERIC_SUFFIX.search(tok) or _GENERIC_INSTITUTION.match(tok):
        return True
    if len(tok) <= 3 and _PARTICLE_TAIL.search(tok):
        return True
    return n_other_docs > 0 and df_other_docs / n_other_docs > 0.10
