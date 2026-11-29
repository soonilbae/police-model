# SPDX-License-Identifier: Apache-2.0
"""examgen 결정 검사의 순수 함수(docs/tools/examgen.md §5 — 계약 상수 표). 시각·난수·파일·네트워크 없음.

- 한 자리 차이(`eg.single_span`): NFC 뒤 공백으로 어절을 나눠 `difflib.SequenceMatcher(autojunk=False)` 의 같지 않은 덩이가 정확히 하나 ·
  원문 쪽 바뀐 어절 ≤ 4 · 새 쪽 ≤ 6 · 바뀐 글자(원문·새 쪽 최소 구간의 긴 쪽) ≤ 원문 글자의 40% · 덩이 밖 글은 바이트 같음(공백 하나 차이도 다른 곳).
  기록하는 `at` = 원문 코드포인트 구간에서 앞뒤 공통 글자를 걷어 낸 최소 구간.
- 부정 셈·단정어·자족성 목록은 trainset `examrules.py`(규칙판 — 같은 계약 §22.4·§22.5·§22.7) 와 **같은 규칙의 사본**이다. 도구끼리 import 하지 않으므로
  여기 다시 적고 시험으로 고정한다(trainset 쪽을 고치면 이 사본도 — 회차 보고에 적음).
"""

from __future__ import annotations

import difflib
import hashlib
import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass

#: 바꿀 요점의 종류(닫힌 목록 — 계약 §4.1 ②)
EG_KINDS_V1: tuple[str, ...] = (
    "agent", "requirement", "effect", "term", "scope", "procedure", "concept", "modality",
)  # fmt: skip
#: 한 자리 차이 한도(계약 §5 `EG_SPAN_V1`)
EG_SPAN_V1: Mapping[str, float] = {"from_max": 4, "to_max": 6, "char_ratio": 0.40}
#: 진술 길이 창(trainset `EX_LEN_V1` 과 같은 값) · 원문 대비 글자 수 차 상한
EX_LEN_V1 = (40, 200)
EG_LEN_GAP_V1 = 0.20
#: 수치 바꿈 한도 — 새 값이 원 값의 1/10 ~ 10 배 안
EG_NUMBER_SCALE_V1 = 10.0
#: 조사만 바꿈(계약 §5 `EG_PARTICLES_V1` — 긴 것부터 떼어 봄)
EG_PARTICLES_V1: tuple[str, ...] = (
    "에서",
    "으로",
    "은",
    "는",
    "이",
    "가",
    "을",
    "를",
    "의",
    "에",
    "와",
    "과",
    "로",
)
#: 단정어(trainset `EX_CUE_TOKENS` 의 반드시·항상·언제나·모든·만 + 오직·전혀·절대 — 계약 §5)
EG_ABSOLUTIZERS_V1: tuple[str, ...] = (
    "반드시",
    "항상",
    "언제나",
    "모든",
    "만",
    "오직",
    "전혀",
    "절대",
)
#: 결정 검사 판(장부·measure 에 남음 — 규칙을 바꾸면 올림). eg-check-2 = 판 3(EJ1 — 계약 §20.1): eg.repeat_word·eg.ref_only·eg.number_order 더함 ·
#: eg-check-3 = 묶음 판 6(EG-fix — 계약 §20.12 ④ 차례 1): eg.no_delete 더함
EG_CHECK_RULE = "eg-check-3"
#: `eg.repeat_word` 의 끝 조사(trainset §22.32.2 C1·C2 와 같은 목록 — 은·는·이·가·을·를) · 남은 글 최소 글자
EG_REPEAT_PARTICLES_V1: tuple[str, ...] = ("은", "는", "이", "가", "을", "를")
EG_REPEAT_MIN_CHARS_V1 = 2
#: `eg.ref_only` 의 조·항·호 번호 꼴(「제N조(의M)」·「제N항」·「제N호」·「N의M」)
EG_REF_RE_V1 = re.compile(r"제\s*\d+\s*(?:조|항|호)(?:\s*의\s*\d+)?|\d+\s*의\s*\d+")
#: `eg.number_order` 의 차원 표(trainset §22.32.2 V1 — 기간은 일로 환산 · 사람 수 · 원 · 회 · 세 · 퍼센트). 단위 → (차원, 배수)
EG_DIMENSIONS_V1: Mapping[str, tuple[str, float]] = {
    "년": ("period", 365.0), "개월": ("period", 30.0), "주": ("period", 7.0), "일": ("period", 1.0),
    "명": ("people", 1.0), "인": ("people", 1.0),
    "원": ("won", 1.0), "만원": ("won", 1e4), "억원": ("won", 1e8),
    "회": ("times", 1.0), "세": ("age", 1.0), "퍼센트": ("percent", 1.0), "%": ("percent", 1.0),
}  # fmt: skip

# ── trainset examrules.py 사본(같은 규칙) ─────────────────────────────────────────
#: 부정 표지(EX_NEG_RE_V1) — 「않·아니·없·못」, 셈 밖 = 「뿐(만) 아니라」·「아니라」 대조 구문 · 「면할 수 없」
EX_NEG_RE_V1 = re.compile(r"않|아니|없|못")
EX_NEG_OK_V1 = re.compile(r"뿐\s*(?:만)?\s*(?:이)?\s*아니라|아니라|면할\s*수\s*없")
#: 첫 낱말이 이것이면 앞 문장 없이는 뜻이 비는 문장(trainset EX_ANAPHORA_V1 + 교재 덧붙임 EX_ANAPHORA_TB_V1 — trainset §22.22.1 ② 3)
EX_ANAPHORA_V1: tuple[str, ...] = (
    "이", "그", "위", "이러한", "그러한", "위와 같은", "이와 같은", "그와 같은", "따라서", "그러므로", "한편", "또한",
    "다만", "그런데", "나아가", "이 경우", "이때", "전항", "같은 항", "동조", "동항",
    "그리고", "단", "그러나", "이와 같이", "위와 같이", "그와 같이", "이처럼", "그처럼", "물론", "같은 조", "같은 법",
    "요컨대", "결국", "그렇다면", "여기서", "여기에서", "이와 달리", "그와 달리", "만약 그", "만약 이", "그럼에도",
    "첫째", "둘째", "셋째", "넷째", "다섯째", "이에 따라", "이에",
)  # fmt: skip
EX_ANAPHORA_TB_V1: tuple[str, ...] = (
    "예컨대", "예를 들어", "즉", "그러나", "하지만", "반면", "특히", "이를", "이것", "그것", "첫째", "둘째", "셋째",
)  # fmt: skip
THIS_LAW_HEAD = re.compile(r"이\s*(?:법률|법|영|규칙)(?=[은는이가을를의에과와도로만]|\s)")
#: 단정어 셈 — 「만」은 낱말 끝 조사(「경우에만」)만, 「모든」은 낱말 경계(trainset _TOKEN_RE 와 같은 꼴)
_ABS_RE: Mapping[str, re.Pattern[str]] = {
    t: (
        re.compile(r"(?<=[가-힣])(?<![\d천백십억])만(?=[\s,.)]|$)")
        if t == "만"
        else re.compile(r"(?<![가-힣])" + re.escape(t) + r"(?![가-힣])")
        if t == "모든"
        else re.compile(re.escape(t))
    )
    for t in EG_ABSOLUTIZERS_V1
}
#: 수치 + 바로 뒤 단위(공백을 건너뛰면 「10 초과」의 「초」를 단위로 읽음 — data-engineer EG2 독립 자 B2). 닫힌 목록 밖 단위(mm·km 등)는 영문 1~4 자로(B)
_NUM = re.compile(
    r"(\d[\d,]*(?:\.\d+)?)(만원|억원|개월|시간|퍼센트|킬로미터|센티미터|미터|학점|자리|세대|년|월|일|주|분|초|회|명|원|세|배|건|개|평|톤|점|인|부|대|곳"
    r"|%|㎡|㎏|㎝|㎜|㎞|[A-Za-z]{1,4})?"
)
#: 동사·형용사 어간 끝 — 이 뒤의 은·는·을·이 는 조사가 아니라 관형사형·명사형 어미(「지급받은 → 지급받을」은 뜻이 다름 — data-engineer EG2 독립 자 A)
_VERB_STEM_END = re.compile(
    r"(?:받|하|되|시키|드리|당하|보이|넓|깊|높|길|많|적|있|없|같|다르|크|작)$"
)
#: 부정 걷기 대조(NFD 자모 위에서 — 「적용되지 아니한다 → 적용된다」의 받침 합침을 풀어 셈)
_NEG_STRIP = re.compile(unicodedata.normalize("NFD", r"(?:지\s*)?(?:아니하|아니|않|못\s*)"))
_NEG_EXIST = (unicodedata.normalize("NFD", "없"), unicodedata.normalize("NFD", "있"))
#: 부정을 걷은 뒤 두 덩이의 자모 거리 상한(어미 받침·「는다/ㄴ다」 차이)
EG_NEG_ONLY_JAMO_V1 = 3


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def sha256_norm_key(s: str) -> str:
    """차단목록 파생 층 열쇠 `sha256(norm-1(글))`(pbench norm.key_question 과 같은 식 — casegen nearhash.key_question 사본) — 진술이 봉인 문항 글과 같은지 셈."""
    t = unicodedata.normalize("NFC", s).casefold()
    n = "".join(ch for ch in t if not ch.isspace() and not unicodedata.category(ch).startswith("P"))
    return "sha256:" + hashlib.sha256(n.encode("utf-8")).hexdigest()


def nz(s: str) -> str:
    """대조 정규화 — NFKC · 공백 제거(trainset nz 와 같음)."""
    return "".join(unicodedata.normalize("NFKC", s).split())


def nz_punct(s: str) -> str:
    """NFKC · 공백 · 문장부호 제거(`eg.trivial` 의 「같은 글」)."""
    return "".join(ch for ch in nz(s) if not unicodedata.category(ch).startswith("P"))


def neg_count(s: str) -> int:
    """부정 표지 셈 — 대조 구문(「아니라」)·「면할 수 없」은 셈 밖(trainset neg_count 와 같음)."""
    return len(EX_NEG_RE_V1.findall(EX_NEG_OK_V1.sub(" ", s)))


def abs_counts(s: str) -> dict[str, int]:
    return {t: len(rx.findall(s)) for t, rx in _ABS_RE.items()}


# ───────────────────────────── 한 자리 차이 ─────────────────────────────


@dataclass(frozen=True)
class Diff:
    """원문(anchor)과 진술(statement)의 차이. `ok` = 한 자리 규칙을 지킴, `why` = 어긴 까닭(쉬운 말)."""

    ok: bool
    why: str
    blocks: int
    from_eojeol: int
    to_eojeol: int
    at: tuple[int, int]  # 원문 코드포인트 최소 구간
    at_new: tuple[int, int]  # 진술 코드포인트 최소 구간(판정 `point` 겹침을 잴 자리)
    frm: str
    to: str
    chars: int  # 바뀐 글자(최소 구간의 긴 쪽)
    frm_block: str = ""  # 바뀐 어절 덩이의 원문 글(수치·조사 대조 — 최소 구간은 「3일 → 30일」에서 「일 → 0일」처럼 낱말을 자름)
    to_block: str = ""


def _tokens(s: str) -> list[tuple[str, int, int]]:
    return [(m.group(0), m.start(), m.end()) for m in re.finditer(r"\S+", s)]


def diff(anchor: str, statement: str) -> Diff:
    """계약 §5 `eg.single_span` 의 셈 — 결과는 검사·기록(`edit.at`·`from`·`to`)이 함께 씀."""
    a, b = nfc(anchor), nfc(statement)
    ta, tb = _tokens(a), _tokens(b)
    sm = difflib.SequenceMatcher(None, [t[0] for t in ta], [t[0] for t in tb], autojunk=False)
    ops = [o for o in sm.get_opcodes() if o[0] != "equal"]
    # 최소 구간 — 공통 앞·뒤 글자를 걷음(원문·진술 같은 바이트면 빈 구간)
    p = 0
    while p < len(a) and p < len(b) and a[p] == b[p]:
        p += 1
    s = 0
    while s < len(a) - p and s < len(b) - p and a[len(a) - 1 - s] == b[len(b) - 1 - s]:
        s += 1
    at, at_new = (p, len(a) - s), (p, len(b) - s)
    frm, to = a[at[0] : at[1]], b[at_new[0] : at_new[1]]
    chars = max(len(frm), len(to))
    base = dict(at=at, at_new=at_new, frm=frm, to=to, chars=chars, blocks=len(ops))
    if not ops:
        if a == b:
            return Diff(False, "원문과 같은 글(바꾼 곳 없음)", from_eojeol=0, to_eojeol=0, **base)  # type: ignore[arg-type]
        # 어절은 같은데 공백만 다름 — 다른 곳이 공백뿐
        return Diff(False, "어절은 같고 띄어쓰기만 다름", from_eojeol=0, to_eojeol=0, **base)  # type: ignore[arg-type]
    if len(ops) != 1:
        fe = sum(o[2] - o[1] for o in ops)
        te = sum(o[4] - o[3] for o in ops)
        return Diff(False, f"바꾼 곳이 {len(ops)} 군데", from_eojeol=fe, to_eojeol=te, **base)  # type: ignore[arg-type]
    _tag, i1, i2, j1, j2 = ops[0]
    fe, te = i2 - i1, j2 - j1
    # 덩이 밖 글이 바이트 같은지 — 최소 구간이 덩이(앞뒤 공백 포함)를 넘으면 다른 곳이 더 있음
    la = ta[i1 - 1][2] if i1 > 0 else 0
    ra = ta[i2][1] if i2 < len(ta) else len(a)
    lb = tb[j1 - 1][2] if j1 > 0 else 0
    rb = tb[j2][1] if j2 < len(tb) else len(b)
    base["frm_block"] = " ".join(t[0] for t in ta[i1:i2])
    base["to_block"] = " ".join(t[0] for t in tb[j1:j2])
    if not (la <= at[0] and at[1] <= ra and lb <= at_new[0] and at_new[1] <= rb):
        return Diff(
            False, "덩이 밖 글(띄어쓰기 포함)이 원문과 다름", from_eojeol=fe, to_eojeol=te, **base
        )  # type: ignore[arg-type]
    if fe > EG_SPAN_V1["from_max"] or te > EG_SPAN_V1["to_max"]:
        return Diff(
            False,
            f"바꾼 어절이 원문 {fe}·새 {te} (한도 {int(EG_SPAN_V1['from_max'])}·{int(EG_SPAN_V1['to_max'])})",
            from_eojeol=fe,
            to_eojeol=te,
            **base,  # type: ignore[arg-type]
        )
    if chars > EG_SPAN_V1["char_ratio"] * len(a):
        return Diff(
            False,
            f"바꾼 글자 {chars} 가 원문 {len(a)} 자의 40% 를 넘음",
            from_eojeol=fe,
            to_eojeol=te,
            **base,
        )  # type: ignore[arg-type]
    return Diff(True, "", from_eojeol=fe, to_eojeol=te, **base)  # type: ignore[arg-type]


# ───────────────────────────── 쓰기 단계 검사(계약 §5 표 차례) ─────────────────────────────


def declared_match(d: Diff, frm: str, to: str) -> str | None:
    """`eg.declared_match` — 모델이 적은 from·to 와 기계 차이 구간이 포함 관계(NFKC·공백 제거 뒤). 어긋나면 까닭."""
    for name, mine, model in (("from", d.frm, frm), ("to", d.to, to)):
        x, y = nz(mine), nz(model)
        if not y or not (x in y or y in x):
            return f"모델이 적은 {name} 「{model[:30]}」 가 실제로 바뀐 글 「{mine[:30]}」 과 맞지 않음"
    return None


def neg_added(anchor: str, statement: str) -> bool:
    return neg_count(statement) > neg_count(anchor)


def _jamo_dist(x: str, y: str) -> int:
    prev = list(range(len(y) + 1))
    for i, cx in enumerate(x, 1):
        cur = [i]
        for j, cy in enumerate(y, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (cx != cy)))
        prev = cur
    return prev[-1]


def _unneg(s: str) -> str:
    t = unicodedata.normalize("NFD", "".join(nfc(s).split()))
    return _NEG_STRIP.sub("", t).replace(*_NEG_EXIST)


def neg_only(anchor: str, statement: str, d: Diff | None = None) -> bool:
    """`eg.neg_only` — 부정 표지가 줄었고, 바뀐 덩이에서 부정 표지(와 앞 「지」)를 걷고 「없」을 「있」으로 두면 자모 거리 ≤ 3(어미 받침 차이뿐)
    = 부정만 걷어 냄(그 꼴은 규칙판 neg_drop 몫)."""
    if neg_count(statement) >= neg_count(anchor):
        return False
    d = d or diff(anchor, statement)
    x, y = (d.frm_block, d.to_block) if d.blocks == 1 else (anchor, statement)
    return _jamo_dist(_unneg(x), _unneg(y)) <= EG_NEG_ONLY_JAMO_V1


def _strip_particle(w: str) -> str:
    for p in EG_PARTICLES_V1:
        if len(w) > len(p) and w.endswith(p):
            stem = w[: -len(p)]
            if p in ("은", "는", "을", "이") and _VERB_STEM_END.search(stem):
                continue  # 어미 — 걷지 않음
            return stem
    return w


def trivial(anchor: str, statement: str, d: Diff) -> str | None:
    """`eg.trivial` — 바뀐 글이 NFKC·공백·문장부호 제거 뒤 같음 · 차이가 조사 바꿈뿐."""
    if nz_punct(d.frm) == nz_punct(d.to):
        return "바뀐 글이 띄어쓰기·문장부호만 다름"
    ta, tb = nfc(anchor).split(), nfc(statement).split()
    sm = difflib.SequenceMatcher(None, ta, tb, autojunk=False)
    ops = [o for o in sm.get_opcodes() if o[0] != "equal"]
    if (
        len(ops) == 1
        and ops[0][0] == "replace"
        and (ops[0][2] - ops[0][1]) == (ops[0][4] - ops[0][3])
    ):
        _t, i1, i2, j1, j2 = ops[0]
        if all(
            _strip_particle(x) == _strip_particle(y)
            for x, y in zip(ta[i1:i2], tb[j1:j2], strict=True)
        ):
            return "조사만 바꿈"
    return None


def absolutizer_added(anchor: str, statement: str) -> list[str]:
    ca, cs = abs_counts(nfc(anchor)), abs_counts(nfc(statement))
    return [t for t in EG_ABSOLUTIZERS_V1 if cs[t] > ca[t]]


def length_problem(anchor: str, statement: str) -> str | None:
    n, m = len(nfc(statement)), len(nfc(anchor))
    if not EX_LEN_V1[0] <= n <= EX_LEN_V1[1]:
        return f"진술 {n} 자(창 {EX_LEN_V1[0]}~{EX_LEN_V1[1]})"
    if m and abs(n - m) > EG_LEN_GAP_V1 * m:
        return f"원문 {m} 자와 글자 수 차 {abs(n - m)} 이 20% 를 넘음"
    return None


def _nums(s: str) -> list[tuple[float, str]]:
    out = []
    for m in _NUM.finditer(s):
        try:
            out.append((float(m.group(1).replace(",", "")), m.group(2) or ""))
        except ValueError:
            continue
    return out


def number_problem(d: Diff) -> str | None:
    """`eg.number_scale` — 바뀐 곳의 수치를 차례로 짝지어 새 값이 원 값의 1/10~10 배 안 · 단위 같음. 원 쪽에 수치가 없으면 해당 없음."""
    a, b = _nums(d.frm_block or d.frm), _nums(d.to_block or d.to)
    if not a or not b:
        return None
    for (x, ux), (y, uy) in zip(a, b, strict=False):
        if ux != uy:
            return f"단위가 바뀜({ux or '없음'} → {uy or '없음'})"
        if x > 0 and y > 0 and not (1 / EG_NUMBER_SCALE_V1 <= y / x <= EG_NUMBER_SCALE_V1):
            return f"수치 {x:g} → {y:g} 가 10 배 밖"
        if (x == 0) != (y == 0):
            return f"수치 {x:g} → {y:g}(0 과 0 아님)"
    return None


def _anaphora_head(st: str) -> str | None:
    head = st.lstrip("\"'“‘「『(（[ ")
    if THIS_LAW_HEAD.match(head):
        return None
    for w in (*EX_ANAPHORA_V1, *EX_ANAPHORA_TB_V1):
        if head.startswith(w) and (
            len(w) > 1 or len(head) == len(w) or not ("가" <= head[len(w)] <= "힣")
        ):
            return w
    return None


def self_contained_problem(anchor: str, statement: str) -> str | None:
    """`eg.self_contained` — 진술 첫 낱말이 지시어·이음말인데 원문은 아님(바꾼 곳이 문장 머리라 새로 생긴 경우)."""
    w = _anaphora_head(nfc(statement))
    if w is not None and _anaphora_head(nfc(anchor)) is None:
        return f"진술이 「{w}」 로 시작함(앞 문장 없이 뜻이 빔)"
    return None


# ───────────────────────────── 판 3 결정 검사(EJ1 — 계약 §20.1, trainset §22.32.2 C1·C2·V1 의 사본) ─────────────────────────────


def _strip_end_particle(w: str) -> str:
    """끝 조사 하나 떼기(은·는·이·가·을·를 — trainset C1·C2 와 같은 목록). 앞뒤 공백도 걷음."""
    w = w.strip()
    for p in EG_REPEAT_PARTICLES_V1:
        if len(w) > len(p) and w.endswith(p):
            return w[: -len(p)].strip()
    return w


def repeat_word(anchor: str, statement: str, d: Diff | None = None) -> str | None:
    """`eg.repeat_word`(계약 §20.1 — trainset §22.32.2 C1 원형 잔존 · C2 새 낱말 기존재와 같은 판정) — 기계 차이 최소 구간의 `from`·`to`(끝 조사 뗀 글,
    두 글자 이상)가 진술의 바꾼 자리 밖 같은 문장 글(바꾼 구간 앞 글 · 뒤 글 — 둘을 잇지 않음)에 부분 문자열로 있음. 걸리면 까닭 글, 아니면 None."""
    d = d or diff(anchor, statement)
    st = nfc(statement)
    s0, s1 = d.at_new
    outside = (st[:s0], st[s1:])
    for name, w in (("원래 낱말", d.frm), ("새 낱말", d.to)):
        x = _strip_end_particle(w)
        if len(x) >= EG_REPEAT_MIN_CHARS_V1 and any(x in o for o in outside):
            return f"{name} 「{x[:20]}」 이 바꾼 자리 밖 같은 문장에 있음(한 문장 안 모순)"
    return None


def ref_only(anchor: str, statement: str) -> bool:
    """`eg.ref_only`(계약 §20.1) — 원문과의 차이가 조·항·호 번호(「제N조」·「제N항」·「제N호」·「N의M」)뿐."""
    a, b = nfc(anchor), nfc(statement)
    if a == b:
        return False
    return EG_REF_RE_V1.sub("§", a) == EG_REF_RE_V1.sub("§", b)


def _dim_nums(s: str, skip: tuple[int, int] | None = None) -> list[tuple[str, float]]:
    """글 안 (차원, 기본 단위 값) — 차원 표 밖 단위·단위 없는 수는 뺌. `skip` 구간과 겹치는 수도 뺌(바꾼 자리)."""
    out: list[tuple[str, float]] = []
    for m in _NUM.finditer(s):
        if skip is not None and m.start() < skip[1] and skip[0] < m.end():
            continue
        if skip is not None and skip[0] == skip[1] and m.start() <= skip[0] <= m.end():
            continue
        dim = EG_DIMENSIONS_V1.get(m.group(2) or "")
        if dim is None:
            continue
        try:
            out.append((dim[0], float(m.group(1).replace(",", "")) * dim[1]))
        except ValueError:
            continue
    return out


def number_order(anchor: str, statement: str, d: Diff | None = None) -> str | None:
    """`eg.number_order`(계약 §20.1 — trainset §22.32.2 V1 같은 단위 수 순서 보존) — 바꾼 수(바뀐 어절 덩이의 수를 차례로 짝지음, 차원이 같은 짝만)마다
    같은 문장 바꾼 자리 밖 같은 차원의 다른 수 r 에 대해 sign(원 값 − r) = sign(새 값 − r). 깨지면 까닭 글(「3일 이상 10일 이하」의 10 → 2)."""
    d = d or diff(anchor, statement)
    a = nfc(anchor)
    frm = _dim_nums(d.frm_block or d.frm)
    to = _dim_nums(d.to_block or d.to)
    if not frm or not to:
        return None
    others = _dim_nums(a, d.at)

    def sign(v: float) -> int:
        return (v > 0) - (v < 0)

    for (dx, x), (dy, y) in zip(frm, to, strict=False):
        if dx != dy or x == y:
            continue
        for dr, r in others:
            if dr == dx and sign(x - r) != sign(y - r):
                return (
                    f"바꾼 수가 같은 문장의 다른 수와 크기 순서를 바꿈(차원 {dx} — 한 문장 안 모순)"
                )
    return None


# ───────────────────────────── 묶음 판 6 결정 검사(EG-fix — 계약 §20.12 ④ 차례 1) ─────────────────────────────


#: `eg.no_delete` 밖 — 원문 쪽 구간이 수치뿐(숫자 + 자릿수 낱말 천·백·십·만·억·조 + 단위 — 「500」·「1천500만원」·「30일」)이면 값 바꿈이라 지움 꼴이 아님
#: (조율자 판단 D2-0813 ① (b) — 설계자 확인 대상)
EG_NUMERIC_SPAN_V1 = re.compile(
    r"^\s*(?=[^\d]*\d)(?:[\d,.]+\s*[천백십만억조]?\s*)+"
    r"(?:만원|억원|개월|시간|퍼센트|킬로미터|센티미터|미터|학점|자리|세대|년|월|일|주|분|초|회|명|원|세|배|건|개|평|톤|점|인|부|대|곳|%)?\s*$"
)


def deletion_only(d: Diff) -> str | None:
    """`eg.no_delete`(계약 §20.12 ④ 1 — ㉮-1 지움 금지) — 기계 차이의 새 쪽 덩이(최소 구간 `to` — 레코드 `edit.to` 와 같은 글)가 빈 글이거나
    원문 쪽 덩이(`from`)의 더 짧은 부분 문자열이면 지움(나열 한 몫·수식어만 지운 꼴 — 남은 진술이 원문에 함의돼 사실상 참). 걸리면 까닭 글, 아니면 None.
    공백뿐인 새 쪽은 빈 글로 본다(글자를 지우고 띄어쓰기만 남긴 꼴). 끼움(원문 쪽이 빔)은 이 검사 밖(계약 — 이번 결함 0) ·
    원문 쪽이 수치뿐(EG_NUMERIC_SPAN_V1 — 「1천500만원 → 1천만원」의 「500」)이면 값 바꿈이라 밖(D2-0813 ①)."""
    frm, to = d.frm, d.to
    if not frm.strip() or EG_NUMERIC_SPAN_V1.match(frm):
        return None
    if not to.strip():
        return f"원문의 「{_clip(frm.strip(), 30)}」 를 지우기만 함(남은 진술이 원문에 함의돼 사실상 참)"
    if to in frm and len(to) < len(frm):
        return f"원문의 「{_clip(frm.strip(), 30)}」 를 그 일부 「{_clip(to.strip(), 20)}」 로 줄이기만 함(남은 진술이 원문에 함의돼 사실상 참)"
    return None


def _clip(s: str, n: int) -> str:
    return s if len(s) <= n else s[: n - 1] + "…"


# ───────────────────────────── 판정 단계 대조 ─────────────────────────────


def _loose(s: str) -> re.Pattern[str] | None:
    chars = [c for c in nfc(s) if not c.isspace()]
    if not chars:
        return None
    return re.compile(r"\s*".join(re.escape(c) for c in chars))


def point_overlaps(statement: str, point: str, at_new: tuple[int, int]) -> bool:
    """판정 `point`(진술에서 어긋나는 구절)가 진술의 기계 차이 구간과 겹침(코드포인트). 띄어쓰기만 다른 구절도 찾음. 진술에 없으면 거짓."""
    rx = _loose(point)
    if rx is None:
        return False
    s, e = at_new
    for m in rx.finditer(nfc(statement)):
        if (m.start() < e and s < m.end()) or (s == e and m.start() <= s <= m.end()):
            return True
    return False


__all__ = [
    "EG_ABSOLUTIZERS_V1",
    "EG_CHECK_RULE",
    "EG_KINDS_V1",
    "EG_PARTICLES_V1",
    "EG_SPAN_V1",
    "EX_LEN_V1",
    "Diff",
    "absolutizer_added",
    "declared_match",
    "deletion_only",
    "diff",
    "length_problem",
    "neg_added",
    "neg_count",
    "neg_only",
    "number_order",
    "number_problem",
    "ref_only",
    "repeat_word",
    "point_overlaps",
    "self_contained_problem",
    "trivial",
]
