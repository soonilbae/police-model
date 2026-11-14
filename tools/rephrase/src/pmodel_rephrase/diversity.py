# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(FC)
"""rp.diversity — 「원문과 최소한 이만큼 달라야 다르게 쓴 글로 센다」(판 2.11, D2-0466). 다르게쓰기 전용(qagen 과 공유하지 않음 — factcheck.py 에 넣지 않은 이유).

재는 글 = **자유 글**: 출력에서 글자 그대로 옮겨야 하는 몫(「」 인용·마크다운 표 줄·제목 줄(#)·보존 목록 항목이 든 어절 — 숫자·번호·개정 이력 표지·경계어)을 뺀 나머지.
지표 셋(모두 표준 라이브러리):
  ① 새 2-그램 몫(v1 자) — 공백을 지운 글자 2-그램 **다중집합 차**(출력이 원문보다 더 자주 쓴 것도 새것)를 자유 글 2-그램 수로 나눔. 원문 쪽은 원문 전체.
  ② 어절 5-그램 자카드 — 자유 글의 공백 분리 어절 5-그램 집합과 원문 어절 5-그램 집합의 자카드(중복 제거 문헌의 「같은 문서」 기준과 같은 꼴).
  ③ 완전 복사 — 공백을 지운 출력이 공백을 지운 원문과 같음.
탈락: 완전 복사 · 새 2-그램 몫 < 문체별 하한 · 자카드 > 상한. 자유 글이 80자(공백 제외) 미만이면 재지 못함(`not_applicable` — 표·인용만 있어 바꿀 글이 없는 단위. 탈락 아님, 유효 채택으로 세지 않음)."""

from __future__ import annotations

import difflib
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from typing import Any

from ._vendor.pmodel_gen import factcheck as FC

DIVERSITY_VERSION = "dv-1"
CHECK_ID = "rp.diversity"
#: 문체별 새 2-그램 몫 하한(D2-0466 — 설명형·쉬운 말 0.10 · 구조 요약 0.08 · 인용 풀이는 인용 밖 풀이 글 0.15)
DEFAULT_FLOOR: dict[str, float] = {
    "explanatory": 0.10,
    "plain_language": 0.10,
    "structured_summary": 0.08,
    "quoted_explain": 0.15,
}
DEFAULT_JACCARD_MAX = 0.5
#: 자유 글이 이보다 짧으면(공백 제외) 재지 않음
MIN_FREE_CHARS = 80
#: 복사 구간 되먹임 — 원문과 이만큼 이상 이어서 같은 구간 · 보여 주는 최대 수 · 한 구간을 보여 주는 최대 글자
COPY_SPAN_MIN = 20
COPY_SPAN_SHOW = 3
COPY_SPAN_CHARS = 60

_QUOTE = re.compile("「[^」]*」")
_HEAD_LINE = re.compile(r"^\s{0,3}#{1,6}(?:\s|$)")
_BULLET_LEAD = re.compile(r"^\s*(?:[-*•·]\s+|\d{1,3}[.)]\s+)")
#: 값·번호·이력 표지가 든 어절(보존 목록의 값·조문 번호·항 번호·「<개정 …>」) — 글자 그대로 옮기는 몫
_KEEP_WORD = re.compile(r"[0-9①-⑳㉑-㉟<>\[\]]")
_BREAK = "\x00"


def _nows(s: str) -> str:
    return "".join(unicodedata.normalize("NFC", s).split())


def _boundary_rx(terms: Iterable[str]) -> re.Pattern[str]:
    alt = "|".join(sorted((re.escape(t) for t in terms), key=len, reverse=True))
    return re.compile(
        rf"(?:{alt})(?:의|인|으로|에|은|는|이|가|을|를|로|도|만|이며|이고|이거나)?[,.;:)]*"
    )


def free_runs(text: str, boundary_terms: Sequence[str] = FC.DEFAULT_BOUNDARY_TERMS) -> list[str]:
    """자유 글 — 글자 그대로 옮기는 몫을 뺀 이어진 글(런) 목록. 런은 줄·뺀 자리에서 끊김(끊긴 자리에 가짜 2-그램을 만들지 않음)."""
    t = _QUOTE.sub(_BREAK, unicodedata.normalize("NFC", text))
    bx = _boundary_rx(boundary_terms) if boundary_terms else None
    runs: list[str] = []
    for line in t.split("\n"):
        if line.lstrip().startswith("|") or _HEAD_LINE.match(line):
            continue
        for piece in line.split(_BREAK):
            cur: list[str] = []
            for w in _BULLET_LEAD.sub("", piece).split():
                if _KEEP_WORD.search(w) or (bx is not None and bx.fullmatch(w)):
                    if cur:
                        runs.append(" ".join(cur))
                        cur = []
                else:
                    cur.append(w)
            if cur:
                runs.append(" ".join(cur))
    return runs


def _bigram_counts(parts: Iterable[str]) -> tuple[Counter[str], int]:
    c: Counter[str] = Counter()
    n = 0
    for p in parts:
        s = _nows(p)
        for i in range(len(s) - 1):
            c[s[i : i + 2]] += 1
        n += max(0, len(s) - 1)
    return c, n


def novel_bigram_share(src: str, runs: Sequence[str]) -> float | None:
    """새 2-그램 몫(자 B) — 자유 글에 2-그램이 없으면 None(재지 못함 — 0 이 아님)."""
    ob, total = _bigram_counts(runs)
    if total == 0:
        return None
    sb, _ = _bigram_counts([src])
    return sum((ob - sb).values()) / total


def _grams(words: Sequence[str], n: int = 5) -> set[tuple[str, ...]]:
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def word5_jaccard(src: str, runs: Sequence[str]) -> float | None:
    """어절 5-그램 자카드 — 자유 글에 5-그램이 없으면 None."""
    a: set[tuple[str, ...]] = set()
    for r in runs:
        a |= _grams(unicodedata.normalize("NFC", r).split())
    if not a:
        return None
    b = _grams(unicodedata.normalize("NFC", src).split())
    return len(a & b) / len(a | b)


def is_exact_copy(src: str, out: str) -> bool:
    return bool(_nows(out)) and _nows(src) == _nows(out)


def copy_spans(src: str, runs: Sequence[str], *, min_len: int = COPY_SPAN_MIN) -> list[str]:
    """자유 글에서 원문과 min_len 자 이상 이어서 똑같은 구간(긴 것부터). 되먹임이 모델에게 「이 구간을 새로 쓰라」고 가리키는 데 씀."""
    s = FC.norm_ws(src)
    found: list[str] = []
    for r in runs:
        rr = FC.norm_ws(r)
        if len(rr) < min_len:
            continue
        sm = difflib.SequenceMatcher(None, s, rr, autojunk=False)
        found += [rr[m.b : m.b + m.size] for m in sm.get_matching_blocks() if m.size >= min_len]
    return sorted(dict.fromkeys(found), key=lambda x: (-len(x), x))


@dataclass
class Diversity:
    """한 글의 다양성 측정 — status: ok | below_floor | exact_copy | not_applicable."""

    status: str
    free_chars: int
    novel: float | None
    jaccard: float | None
    exact: bool
    floor: float
    jaccard_max: float
    reasons: list[str] = field(default_factory=list)

    @property
    def failed(self) -> bool:
        return self.status in ("below_floor", "exact_copy")

    @property
    def met(self) -> bool:
        """하한을 넘음 — 유효 채택으로 세는 조건(재지 못함도 넘지 못한 것)."""
        return self.status == "ok"

    @property
    def score(self) -> float:
        return -1.0 if self.novel is None else self.novel

    def as_dict(self) -> dict[str, Any]:
        d = asdict(self)
        for k in ("novel", "jaccard"):
            if d[k] is not None:
                d[k] = round(d[k], 4)
        return d

    def detail(self) -> str:
        """C1 탈락·기록에 적는 한 줄."""
        parts: list[str] = []
        if self.exact:
            parts.append("원문과 글자가 같음(공백 차이만)")
        if "low_novelty" in self.reasons:
            parts.append(f"자유 글 새 2-그램 몫 {self.novel:.3f} < 하한 {self.floor:.2f}")
        if "high_jaccard" in self.reasons:
            parts.append(f"어절 5-그램 자카드 {self.jaccard:.2f} > 상한 {self.jaccard_max:.2f}")
        if self.status == "not_applicable":
            parts.append(f"자유 글 {self.free_chars}자 < {MIN_FREE_CHARS}자 — 재지 못함")
        return " · ".join(parts) or "하한 통과"


def floor_for(style: str, floors: Mapping[str, float] | None) -> float:
    f = dict(DEFAULT_FLOOR)
    f.update(floors or {})
    return float(f.get(style, DEFAULT_FLOOR["explanatory"]))


def measure(
    src: str,
    out: str,
    style: str,
    *,
    floors: Mapping[str, float] | None = None,
    jaccard_max: float = DEFAULT_JACCARD_MAX,
    boundary_terms: Sequence[str] = FC.DEFAULT_BOUNDARY_TERMS,
    min_free_chars: int = MIN_FREE_CHARS,
) -> Diversity:
    """글 하나의 다양성. 완전 복사는 자유 글 길이와 무관하게 탈락."""
    runs = free_runs(out, boundary_terms)
    free_chars = sum(len(_nows(r)) for r in runs)
    floor = floor_for(style, floors)
    novel, jac = novel_bigram_share(src, runs), word5_jaccard(src, runs)
    exact = is_exact_copy(src, out)
    reasons: list[str] = []
    if exact:
        status = "exact_copy"
        reasons.append("exact_copy")
    elif free_chars < min_free_chars:
        status = "not_applicable"
    else:
        if novel is not None and novel < floor:
            reasons.append("low_novelty")
        if jac is not None and jac > jaccard_max:
            reasons.append("high_jaccard")
        status = "below_floor" if reasons else "ok"
    return Diversity(status, free_chars, novel, jac, exact, floor, jaccard_max, reasons)


def check(res: Diversity, mode: str = "enforce") -> FC.CheckResult:
    """C1 검사 결과. enforce(기본) = 완전 복사·하한 미달·자카드 초과 탈락. record(판 2.13, D2-0469 ①) = **완전 복사만 탈락**하고 하한 미달·자카드 초과는
    탈락시키지 않고 기록만(status skip + 「하한 미달(기록만)」 — 판정 요약에는 올리지 않음). 재지 못함은 skip(탈락 아님)."""
    if res.exact:
        return FC.CheckResult(CHECK_ID, "fail", res.detail())
    if res.failed:
        if mode == "record":
            return FC.CheckResult(CHECK_ID, "skip", f"하한 미달(기록만): {res.detail()}")
        return FC.CheckResult(CHECK_ID, "fail", res.detail())
    if res.status == "not_applicable":
        return FC.CheckResult(CHECK_ID, "skip", res.detail())
    return FC.CheckResult(CHECK_ID, "pass")


# ───────────────────────────── 되먹임(쉬운 말) ─────────────────────────────

_STYLE_HINT = {
    "quoted_explain": "「」 인용은 그대로 두고, 인용 뒤 풀이를 원문과 다른 말로 쓰십시오",
    "structured_summary": "항목의 사실·용어·숫자는 그대로 두되 문장은 말을 바꾸고, 요건·효과·예외·절차 순으로 다시 묶으십시오",
    "plain_language": "더 쉬운 낱말과 짧은 문장으로 풀어 쓰십시오",
    "explanatory": "접속어를 넣고 문장을 나누거나 합치고 순서를 바꿔 풀어 쓰십시오",
}


def explain(
    src: str,
    out: str,
    res: Diversity,
    style: str,
    boundary_terms: Sequence[str] = FC.DEFAULT_BOUNDARY_TERMS,
) -> list[str]:
    """탈락 이유를 모델이 고칠 수 있는 쉬운 한국어 줄로 — 원문과 20자 이상 똑같은 구간(상위 3개)을 보여 줌."""
    lines: list[str] = []
    if res.exact:
        lines.append(
            "원문과 글자가 똑같습니다(공백만 다름) — 원문을 그대로 옮기지 말고 문장마다 구조(주어 자리·문장 나눔과 합침·절의 순서)를 바꿔 처음부터 다시 쓰십시오"
        )
        return lines
    if "low_novelty" in res.reasons:
        lines.append(
            f"원문과 너무 비슷합니다 — 새로 쓴 글자의 비율이 {res.novel:.0%}로, {res.floor:.0%} 이상이어야 다르게 쓴 글로 인정됩니다"
        )
    if "high_jaccard" in res.reasons:
        lines.append(
            f"원문과 같은 어절 구절이 많습니다({res.jaccard:.0%}, {res.jaccard_max:.0%} 이하여야 함) — 같은 구절을 이어 쓰지 말고 낱말과 어순을 바꾸십시오"
        )
    spans = copy_spans(src, free_runs(out, boundary_terms))
    if spans:
        lines.append(
            "원문과 20자 이상 똑같은 구간이 있습니다 — 아래 구간을 문장 구조부터 바꿔 새로 쓰십시오(숫자·경계어·법률 용어·「」 인용·표는 그대로 둡니다):"
        )
        for sp in spans[:COPY_SPAN_SHOW]:
            cut = sp if len(sp) <= COPY_SPAN_CHARS else sp[: COPY_SPAN_CHARS - 1] + "…"
            lines.append(f"  · '{cut}' ({len(sp)}자가 원문과 똑같음)")
        if len(spans) > COPY_SPAN_SHOW:
            lines.append(f"  · (이런 구간이 {len(spans) - COPY_SPAN_SHOW}곳 더 있습니다)")
    lines.append(_STYLE_HINT.get(style, _STYLE_HINT["explanatory"]))
    return lines
