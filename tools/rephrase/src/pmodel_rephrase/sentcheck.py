# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(FC)
"""판 2.12 결정적 C1 세 가지 — 끊긴 글·붙여 쓰기 비문·한정어/권장어 탈락(D2-0467). 다르게쓰기 전용(qagen 과 공유하지 않음 — factcheck.py 에 넣지 않은 이유, diversity.py 와 같음).

두 감사자 독립 감사(audit10, 채택 40개)에서 일치 결함 11개(27.5%) — 비문·잘림 4 · 사실 바뀜 4 · 세기 3 · 조건 2 — 중 값싸게 결정적으로 잡을 수 있는 갈래.
  rp.truncation   ① 원문에 없던 줄 끝 「…」(글이 「지속적…」 에서 끊김) ② 글 끝이 종결 부호·종결어미 없이 끝남(원문 끝은 끝맺음) ③ 문장 끝이 연결어미·조사로 끝난 문단이 원문보다 많음.
  rp.joined_words 원문에 없는 붙여 쓰기 비문 — 「대한기대」(에 대한 + 명사가 붙음) · 「하려면도」(어미 + 조사 겹침) · 「실시2한다」(각주 번호에 어미가 붙음) · 「의 대한 ○○」. 원문에 같은 붙임이 있으면(앞낱말까지 같음) 허용.
  rp.qualifiers   한정어·권장어·병렬 항목 탈락 — 「가급적·되도록·원칙적으로」(권장·완곡) · 「급핸들·급제동」(급) · 「대상이 된」 · 「반드시」 · 「오직·단지」 · 「최소한·적어도」 · 「주·정차」→「주차」 (병렬 항목 하나가 빠짐).
                  quoted_explain 은 「인용」 바로 뒤 풀이가 인용 속 한정어를 이어 말하는지를 인용마다 본다. 원문의 편집 표지 「<단서 생략>」·「〈삭제〉」 를 내용으로 풀이한 것(「단서 조항은 생략된다」)도 탈락.
rp.hedges·rp.modality(factcheck.py) 와 겹치지 않는 낱말만 다룸. 켜는 법: config rephrase.fact_checks 에 `truncation`·`joined_words`·`qualifiers` — 끄면 c1 표에 안 나옴(옛 장부 모양 그대로)."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from . import factcheck as FC

SENTCHECK_VERSION = "sc-1"
CHECK_TRUNC = "rp.truncation"
CHECK_JOIN = "rp.joined_words"
CHECK_QUAL = "rp.qualifiers"
CHECK_IDS = (CHECK_TRUNC, CHECK_JOIN, CHECK_QUAL)
#: config `fact_checks` 의 짧은 이름 → 검사 id
SHORT = {"truncation": CHECK_TRUNC, "joined_words": CHECK_JOIN, "qualifiers": CHECK_QUAL}
LABEL = {
    CHECK_TRUNC: "끊긴 문장",
    CHECK_JOIN: "붙여 쓴 비문",
    CHECK_QUAL: "한정어·권장어",
}
CTX = 14


def _nfc(t: str) -> str:
    return unicodedata.normalize("NFC", t)


def _flat(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _cut(s: str, n: int = 40) -> str:
    s = _flat(s)
    return s if len(s) <= n else s[: n - 1] + "…"


_QUOTE = re.compile("「[^」]*」")
_BULLET = re.compile(r"^(?:[-*•·]\s+|\d{1,3}[.)]\s+)")


# ───────────────────────────── rp.truncation ─────────────────────────────

#: 줄 끝의 줄임표 — 「…」 · 「...」 · 「⋯」 (뒤에 줄바꿈·글 끝만 옴)
_ELL_END = re.compile(r"(?:…|\.{3,}|⋯)[ \t]*(?=\n|$)")
_TERM_CHARS = set(".?!。…)”」』]’\"'）:;")
#: 마침표 없이 끝나도 끝맺은 것으로 보는 끝 글자(「…한다」「…입니다」「…함」 형 목록 항목)
_END_OK = ("다", "요", "죠", "음", "함", "임", "됨", "까")
#: 문장 끝이 이 글자로 끝나면 문장이 이어지다 만 것(연결어미·조사) — 문단이 길 때만 셈
_DANGLING = re.compile(
    r"(?:고|며|는|은|를|을|에|와|과|면|듯|데|으로|에서|에는|하여|으나|지만|면서)$"
)
LAST_LINE_MIN = 40
DANGLING_MIN = 30


def _body_lines(text: str) -> list[str]:
    """줄글 줄 — 제목(#)·표(|) 줄을 빼고 글머리표 기호를 떼어 냄."""
    out: list[str] = []
    for ln in _nfc(text).split("\n"):
        s = ln.strip()
        if not s or s.startswith("#") or s.startswith("|"):
            continue
        out.append(_BULLET.sub("", s))
    return out


def _complete(line: str) -> bool:
    return line[-1:] in _TERM_CHARS or line.endswith(_END_OK)


def _dangling(line: str) -> bool:
    """문장이 연결어미·조사로 끝나다 만 줄 — 마지막 어절이 두 글자 이상이어야 함(PDF 에서 떨어져 나온 낱글자 조사는 뺌)."""
    last = line.split()[-1] if line.split() else ""
    return len(last) >= 2 and not _complete(line) and bool(_DANGLING.search(line))


def truncation_findings(src: str, out: str) -> list[str]:
    """끊긴 곳 — 이유 글 목록. 비면 문제 없음."""
    s, o = _nfc(src), _nfc(out)
    why: list[str] = []
    es, eo = list(_ELL_END.finditer(s)), list(_ELL_END.finditer(o))
    if len(eo) > len(es):
        new = [m for m in eo if o[max(0, m.start() - 8) : m.start()] not in s]
        for m in (new or eo)[:2]:
            why.append(f"줄 끝 「…」로 끊김: '{_cut(o[max(0, m.start() - CTX) : m.end()])}'")
    lo, ls = _body_lines(o), _body_lines(s)
    if lo and ls:
        last, slast = lo[-1], ls[-1]
        if (
            len(last) >= LAST_LINE_MIN
            and len(slast) >= LAST_LINE_MIN
            and _dangling(last)
            and _complete(slast)
        ):
            why.append(f"글이 끝맺지 못하고 끝남: '…{_cut(last[-CTX * 2 :])}'")
    dang_o = [p for p in lo if len(p) >= DANGLING_MIN and _dangling(p)]
    dang_s = [p for p in ls if len(p) >= DANGLING_MIN and _dangling(p)]
    if len(dang_o) > len(dang_s):
        for p in dang_o[:2]:
            why.append(f"문장이 이어지다 만 문단: '…{_cut(p[-CTX * 2 :])}'")
    return why


def check_truncation(src: str, out: str) -> FC.CheckResult:
    why = truncation_findings(src, out)
    if why:
        return FC.CheckResult(CHECK_TRUNC, "fail", " · ".join(why))
    return FC.CheckResult(CHECK_TRUNC, "pass")


# ───────────────────────────── rp.joined_words ─────────────────────────────

#: 낱말을 이어 붙이면 안 되는 관형 어구 — 「에 대한 기대」가 「대한기대」로 붙은 꼴(뒤에 한글이 바로 이어짐). 정식 이름의 앞머리는 뺌
#: 뒤가 「다」면 동사 활용(「의한다」「위한다」「통한다」「대한다」)이라 뺌
_GLUE_FUNC = re.compile(r"(?<![가-힣])[에의]?(?:대한|위한|관한|의한|통한|따른)(?=[가-힣])(?!다)")
_LEXICAL_HEAD = re.compile(
    r"대한(?:민|변호사|상공|상사|적십자|체육|항공|제국|독립|통운|의사|한의|약사|간호|법률구조|주택|해협|예수|성공회|결핵|매일|산업|한)|따른다"
)
#: 「~하려면」 뒤에 조사가 또 붙은 꼴(「확인하려면도」)
_ENDING_JOSA = re.compile(
    r"(?<=려면)(?:도|만|은|는|이|가|을|를|에|의|로|과|와|까지|부터)(?![가-힣])"
)
#: 같은 조사가 겹친 꼴(「한다는는」)
_JOSA_TWICE = re.compile(r"(?<=[가-힣])(?:는는|를를|을을|은은|으로로|에서서|에게게)(?![가-힣])")
#: 각주·번호 숫자에 동사 어미가 붙은 꼴(「실시2한다」)
_DIGIT_VERB = re.compile(
    r"[가-힣]\d{1,3}(?:하[고며여는면지]|한다|했|합니|함(?![가-힣])|할(?![가-힣]))"
)
#: 「…의 대한 ○○」 — 「에 대한」이 「의 대한」으로 틀린 꼴(뒤가 공백이어서 정식 이름이 아님)
_OF_DAEHAN = re.compile(r"[가-힣]의\s+대한(?=\s)")
_WORD = re.compile(r"[가-힣A-Za-z0-9]+")


@dataclass(frozen=True)
class Joined:
    kind: str
    token: str
    ctx: str


KIND_LABEL = {
    "func": "「에 대한」류 관형어구가 뒤 낱말에 붙음",
    "ending_josa": "어미 뒤에 조사가 또 붙음",
    "josa_twice": "조사가 겹침",
    "digit_verb": "번호 숫자에 어미가 붙음",
    "of_daehan": "「의 대한」(「에 대한」의 오기)",
}


def _run_bounds(t: str, i: int, j: int) -> tuple[int, int]:
    """[i, j) 를 품은 어절 조각(한글·영숫자가 이어진 구간)의 시작·끝."""
    a, b = i, j
    while a > 0 and _WORD.fullmatch(t[a - 1]):
        a -= 1
    while b < len(t) and _WORD.fullmatch(t[b]):
        b += 1
    return a, b


def _left_word(t: str, a: int) -> str:
    m = re.search(r"(\S+)\s+$", t[:a])
    return m.group(1) if m else ""


def joined_hits(src: str, out: str) -> list[Joined]:
    """출력의 붙여 쓰기 비문 — 원문에 같은 붙임이 있으면 뺌(「에 대한」류는 앞낱말까지 같을 때만)."""
    s, o = _nfc(src), _nfc(out)
    hits: list[Joined] = []
    for m in _GLUE_FUNC.finditer(o):
        a, b = _run_bounds(o, m.start(), m.end())
        tok = o[a:b]
        if _LEXICAL_HEAD.match(o[m.start() :]):
            continue
        if tok in s and f"{_left_word(o, a)} {tok}" in s:
            continue
        hits.append(Joined("func", tok, _cut(o[max(0, a - CTX) : b + 4])))
    for kind, rx in (
        ("ending_josa", _ENDING_JOSA),
        ("josa_twice", _JOSA_TWICE),
        ("digit_verb", _DIGIT_VERB),
    ):
        for m in rx.finditer(o):
            a, b = _run_bounds(o, m.start(), m.end())
            tok = o[a:b]
            if tok in s:
                continue
            hits.append(Joined(kind, tok, _cut(o[max(0, a - CTX) : b + 4])))
    for m in _OF_DAEHAN.finditer(o):
        if m.group(0) in s:
            continue
        hits.append(Joined("of_daehan", m.group(0), _cut(o[max(0, m.start() - CTX) : m.end() + 6])))
    return hits


def check_joined_words(src: str, out: str) -> FC.CheckResult:
    hits = joined_hits(src, out)
    if hits:
        return FC.CheckResult(
            CHECK_JOIN,
            "fail",
            " · ".join(f"{KIND_LABEL[h.kind]}: '{h.token}'" for h in hits[:3])
            + (f" 외 {len(hits) - 3}곳" if len(hits) > 3 else ""),
        )
    return FC.CheckResult(CHECK_JOIN, "pass")


# ───────────────────────────── rp.qualifiers ─────────────────────────────

_HL = r"(?<![가-힣])"


@dataclass(frozen=True)
class QClass:
    id: str
    label: str
    src: re.Pattern[str]  # 원문에서 센 표현
    out: re.Pattern[str]  # 출력에서 인정하는 표현(원문 표현의 비슷한 말까지)
    fix: str  # 되돌림 피드백에 쓸 방향
    per_quote: bool = True  # quoted_explain 에서 인용 뒤 풀이 대조에 씀


def _rx(p: str) -> re.Pattern[str]:
    return re.compile(p)


_ADVISE_SRC = (
    _HL
    + r"(?:가급적|(?<![이가])(?<![이가]\s)되도록(?!\s*하)|될\s*수\s*있는\s*한|가능한\s*(?:한|범위)|웬만하면|원칙(?:적으로|적|으로|이나|이며|상)|권장(?:한다|하는|하며|하고|할|하여|된다|됨|한|합니다)|바람직(?:하|한|함|합))"
)
_URGENT_STEMS = (
    "핸들|제동|정지|정거|정차|출발|가속|감속|발진|회전|커브|선회|차선|브레이크|조향|조작|좌회전|우회전|"
    "하강|상승|반전|방향|변경|곡선"
)
QUALIFIER_CLASSES: tuple[QClass, ...] = (
    QClass(
        "advise",
        "권장·완곡(가급적·되도록·원칙적으로·권장·바람직)",
        _rx(_ADVISE_SRC),
        _rx(
            _ADVISE_SRC
            + r"|일반적으로|기본적으로|통상|보통|우선|먼저|노력|힘써|가능하면|가능한|할\s*수\s*있(?:다|으면)"
        ),
        "원문의 권장·완곡 표현(「가급적」「되도록」「원칙적으로」)을 같은 세기로 남기십시오 — 빼면 의무가 됩니다",
    ),
    QClass(
        "urgent",
        "「급」(급핸들·급제동·급커브 …)",
        _rx(r"급(?:" + _URGENT_STEMS + r")"),
        _rx(r"급(?:" + _URGENT_STEMS + r"|하게|히|격|속|작스|한)|갑작스|갑자기|순간적|재빨리|황급"),
        "「급핸들」「급제동」의 「급」은 발생 조건이라 빼지 마십시오(「핸들 조작」으로 줄이지 말 것)",
    ),
    QClass(
        "subject",
        "「대상이 된·대상이 되는」",
        _rx(r"대상이\s*(?:된|되는|될|되어|되었|됨)"),
        _rx(r"대상(?:이|으로|에)\s*(?:된|되|될|됨|삼|하|한)|대상(?:인|이다|이었)"),
        "「~의 대상이 된 사람」은 아직 처분을 받기 전(대상)일 수도 있어 「~를 받은 사람」으로 바꾸면 뜻이 달라집니다 — 「대상이 된」을 그대로 두십시오",
    ),
    QClass(
        "only",
        "한정 부사(오직·오로지·단지)",
        _rx(_HL + r"(?:오직|오로지|단지|단순히)"),
        _rx(_HL + r"(?:오직|오로지|단지|단순히|단순)|만으로|뿐"),
        "「오직·단지」 같은 한정 표현을 빼면 범위가 넓어집니다 — 남기십시오",
        per_quote=False,
    ),
    QClass(
        "limit",
        "한계 부사(최소한·최대한·적어도)",
        _rx(_HL + r"(?:최소한|최대한|적어도)"),
        _rx(_HL + r"(?:최소한|최대한|적어도|최소|최대|이상)"),
        "「최소한·최대한·적어도」를 빼면 기준이 달라집니다 — 남기십시오",
        per_quote=False,
    ),
)
_QC = {c.id: c for c in QUALIFIER_CLASSES}
_PAIR = re.compile(r"(?<![가-힣])([가-힣]{1,3})[·ㆍ・]([가-힣]{1,4})(?![가-힣·ㆍ・])")
#: 원문의 편집 표지 — 「<단서 생략>」·「〈삭제〉」 (꺾쇠 안에 생략/삭제)
_EDIT_MARK = re.compile(r"[<〈][^<>〈〉\n]{0,20}(?:생략|삭제)[>〉]")
_EDIT_LABELED = re.compile(r"[<〈]\s*([가-힣]{1,8})\s+(?:생략|삭제)[>〉]")
_EDIT_VERB = re.compile(r"(?:생략|삭제)(?:된|되|한|함|하|해)")


def qualifier_counts(text: str, *, side: str = "src") -> dict[str, int]:
    t = _nfc(text)
    return {c.id: len((c.src if side == "src" else c.out).findall(t)) for c in QUALIFIER_CLASSES}


def _pair_missing(src: str, out: str) -> list[str]:
    """「A·B」 병렬 줄임꼴(A 한 글자) 중 출력에 「A+B 끝 글자」(주차)만 남고 B(정차)가 빠진 것."""
    s, o = _nfc(src), _nfc(out)
    miss: list[str] = []
    seen: set[str] = set()
    for line in s.split("\n"):
        if line.lstrip().startswith("|"):
            continue
        for m in _PAIR.finditer(line):
            a, b = m.group(1), m.group(2)
            key = m.group(0)
            if key in seen or key in o:
                continue
            seen.add(key)
            if len(a) != 1 or len(b) < 2:
                continue  # 「주·정차」·「출·퇴근」처럼 앞 항목이 한 글자인 줄임꼴만 — 두 글자 이상 항목은 비슷한 말로 바꿔 쓰는 일이 흔함
            core = b[:2]  # 뒤 항목의 앞 두 글자(조사·어미가 붙은 「정차한」은 「정차」)
            a_full = a + core[-1]  # 「주」+「차」= 주차
            if core not in o and a_full in o:
                miss.append(f"{key}→{a_full}")
    return miss


def _quotes(t: str) -> list[tuple[int, int]]:
    """바깥 「…」 인용의 [시작, 끝) — 안에 법령명 「…」 가 끼어도 깊이를 세어 바깥 인용 하나로 봄."""
    spans: list[tuple[int, int]] = []
    depth, start = 0, 0
    for i, ch in enumerate(t):
        if ch == "「":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "」" and depth:
            depth -= 1
            if depth == 0:
                spans.append((start, i + 1))
    return spans


def _quote_gaps(out: str) -> list[tuple[str, str]]:
    """quoted_explain — 「인용」 안에 한정어가 있는데 바로 뒤 풀이에 같은 갈래가 없는 것 [(갈래 id, 인용 앞머리)]."""
    o = _nfc(out)
    gaps: list[tuple[str, str]] = []
    for a, b in _quotes(o):
        q = o[a + 1 : b - 1]
        hit = [c for c in QUALIFIER_CLASSES if c.per_quote and c.src.search(q)]
        if not hit:
            continue
        w = re.split(r"「|\n", o[b : b + 300], maxsplit=1)[0]
        if len(_flat(w)) < 6:
            continue
        gaps.extend((c.id, q[:30]) for c in hit if not c.out.search(w))
    return gaps


def edit_mark_explained(src: str, out: str) -> int:
    """원문의 이름 붙은 편집 표지(「<단서 생략>」)를 내용으로 풀이한 수 — 표지의 이름(단서) 뒤에 「생략된다·삭제한다」 가 이어진 것(「단서 조항은 생략된다」).
    개정 문언 속 「…을 삭제한다」나 이름 없는 「<생략>」·「〈삭제〉」 는 따지지 않음(원문 자체의 말이라 풀이가 같은 말을 써도 정상)."""
    s, o = _nfc(src), _nfc(out)
    labels = {m.group(1) for m in _EDIT_LABELED.finditer(s)}
    n = 0
    for lab in labels:
        for m in re.finditer(re.escape(lab) + r"[가-힣 ]{0,8}?" + _EDIT_VERB.pattern, o):
            if m.group(0) not in s:
                n += 1
    return n


def qualifier_findings(src: str, out: str, style: str | None = None) -> dict[str, list[str]]:
    """갈래 → 이유 글 목록(키: lost·quote·pair·edit)."""
    res: dict[str, list[str]] = {}
    a = qualifier_counts(src, side="src")
    b = qualifier_counts(out, side="out")
    if (
        style != "quoted_explain"
    ):  # 인용 풀이는 원문 글자가 인용에 그대로 있어 개수 비교가 무력 — 인용마다 따로 봄
        lost = [f"{_QC[k].label} 원문 {a[k]}→출력 {b[k]}" for k in a if b[k] < a[k]]
        if lost:
            res["lost"] = lost
    else:
        qg = _quote_gaps(out)
        if qg:
            res["quote"] = [f"{_QC[k].label}: 「{q}…」 뒤 풀이에 없음" for k, q in qg[:3]]
    pm = _pair_missing(src, out)
    if pm:
        res["pair"] = [f"병렬 항목 하나가 빠짐: {x}" for x in pm[:3]]
    n = edit_mark_explained(src, out)
    if n:
        res["edit"] = [f"원문의 편집 표지(「<…생략>」·「〈삭제〉」)를 내용으로 풀이함 {n}곳"]
    return res


def check_qualifiers(src: str, out: str, style: str | None = None) -> FC.CheckResult:
    f = qualifier_findings(src, out, style)
    if f:
        return FC.CheckResult(CHECK_QUAL, "fail", " · ".join(x for v in f.values() for x in v))
    s = qualifier_counts(src)
    if not any(s.values()) and not _PAIR.search(_nfc(src)) and not _EDIT_MARK.search(_nfc(src)):
        return FC.CheckResult(CHECK_QUAL, "skip", "한정어·권장어·병렬 항목 없음")
    return FC.CheckResult(CHECK_QUAL, "pass")


def qualifier_lines(src: str) -> list[str]:
    """생성 프롬프트 「보존 목록」에 더할 줄 — 원문에서 같은 탐지기로 뽑은 「빼면 탈락」 한정어·권장어."""
    s = _nfc(src)
    toks: list[str] = []
    for c in QUALIFIER_CLASSES:
        for m in c.src.finditer(s):
            w = _flat(s[m.start() : m.end()])
            if w not in toks:
                toks.append(w)
    for m in _PAIR.finditer(s):
        if m.group(0) not in toks:
            toks.append(m.group(0))
    if not toks:
        return []
    shown = " · ".join(f"「{x}」" for x in toks[:8])
    return [
        f"- 한정어·권장어(쉽게 바꿔도 빼거나 다른 말로 줄이지 않음): {shown}"
        + (f" 외 {len(toks) - 8}개" if len(toks) > 8 else "")
    ]


# ───────────────────────────── 실행·되돌림 설명 ─────────────────────────────


def run_checks(src: str, out: str, *, style: str | None = None) -> list[FC.CheckResult]:
    return [
        check_truncation(src, out),
        check_joined_words(src, out),
        check_qualifiers(src, out, style),
    ]


def explain(check: str, src: str, out: str, style: str | None = None) -> list[str]:
    """탈락 이유를 모델이 고칠 수 있는 쉬운 한국어 줄로."""
    if check == CHECK_TRUNC:
        return [
            f"문장이 끝나지 않았습니다 — {w}. 끊긴 문장을 원문의 뜻대로 끝까지 써서 마침표로 맺으십시오(「…」로 줄이지 않습니다)"
            for w in truncation_findings(src, out)[:2]
        ]
    if check == CHECK_JOIN:
        hits = joined_hits(src, out)
        return [
            f"띄어쓰기·어미가 어긋난 곳이 있습니다 — {KIND_LABEL[h.kind]}: '{h.ctx}'. 이 어구를 자연스러운 문장으로 다시 쓰십시오"
            for h in hits[:3]
        ]
    lines: list[str] = []
    f = qualifier_findings(src, out, style)
    for xs in f.values():
        for x in xs[:2]:
            lines.append(f"한정어·권장어가 빠졌습니다 — {x}")
    fixes = {
        _QC[k].fix
        for k in _QC
        if any(_QC[k].label in x for v in (f.get("lost", []), f.get("quote", [])) for x in v)
    }
    lines += sorted(fixes)[:2]
    if "pair" in f:
        lines.append(
            "「A·B」로 묶인 항목은 둘 다 남기십시오(「주·정차」를 「주차」로 줄이지 않습니다)"
        )
    if "edit" in f:
        lines.append(
            "「<단서 생략>」 같은 꺾쇠 표지는 원문을 편집하며 줄였다는 표시일 뿐 내용이 아닙니다 — 풀이하지 말고 표지를 그대로 두거나 그 자리를 비워 두십시오"
        )
    return lines


def checks_digest_part() -> str:
    """검사기 판 지문에 더할 글(단위 장부 머리 checker_version)."""
    return "|".join(
        [
            SENTCHECK_VERSION,
            *CHECK_IDS,
            str([(c.id, c.src.pattern, c.out.pattern) for c in QUALIFIER_CLASSES]),
            str(
                (
                    _ELL_END.pattern,
                    LAST_LINE_MIN,
                    DANGLING_MIN,
                    _DANGLING.pattern,
                    _GLUE_FUNC.pattern,
                    _ENDING_JOSA.pattern,
                    _DIGIT_VERB.pattern,
                    _OF_DAEHAN.pattern,
                    _PAIR.pattern,
                    _EDIT_MARK.pattern,
                )
            ),
        ]
    )


def merged_labels(base: Mapping[str, str]) -> dict[str, str]:
    return {**base, **LABEL}


def enabled(on: Iterable[str]) -> list[str]:
    return [c for c in CHECK_IDS if c in set(on)]
