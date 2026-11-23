# SPDX-License-Identifier: Apache-2.0
"""규칙 `ov-1` — 평가 벤치 문항과 학습 기록의 13 어절 겹침(사람 결정 D2-0654 ④ · docs/tools/mix.md §35).

정확 일치 차단(`bm-1` — 사용자 발화 전체가 벤치 질문과 같을 때만)이 못 막는 꼴(보기를 붙인 객관식 · 지문 + 발문 · 앞뒤에 지시를 덧붙인 발화 —
D2-0650 실측: 보기 붙인 꼴 91% 적중 0)을 막는다. 순수 함수 — 입출력 없음(읽기는 호출자).

1. 어절(sh-1): NFC → casefold → 유니코드 문장부호(범주 P*)를 공백으로 → 유니코드 공백으로 가름 → **렌더 표지 낱말**을 뺌.
   렌더 표지 낱말 = 보기 표지(한 글자 a~j · ①~⑳ · 1~2 자리 수 · 가~차 · ㄱ~ㅎ)와 머리 낱말(`HEAD_WORDS` — 보기·질문·정답 등).
   양쪽(벤치·학습)에 같은 함수를 쓰므로 표지를 넣은 렌더(「A. …」「① …」「보기: …」)와 넣지 않은 원문이 같은 어절 줄이 된다.
2. 벤치 줄(stream) = 지문(doc_ref 가 가리키는 같은 반입의 문서) + 질문(대화 꼴은 모든 발화) + 보기(원래 순서) + 정답 글(보기 글과 다를 때만).
   같은 줄은 한 번만(되풀이 줄). 어절이 NGRAM 보다 적은 줄은 슁글이 없음(그 문항은 정확 일치 `bm-1` 이 맡음 — `short`).
3. 슁글 = 이어진 NGRAM 어절. 색인 열쇠 = 어절 id 의 튜플(정확 비교 — 해시 충돌 없음). 값 = (그 슁글이 든 벤치 줄 수, 벤치 비트, 지문 밖 칸에 닿음).
4. 적중으로 세지 않는 슁글 셋:
   - **원천 지식**(D2-0546 — 원천 문서는 막지 않음): 학습 입력의 원천 말뭉치(text 계열 parent — 정제 문서·조각)에 나오는 슁글.
     법률 시험 보기는 조문·판결 요지를 그대로 옮긴 글이 많아(실측 — mix.md §35.3) 이것이 없으면 법령·판례 학습 기록이 통째로 빠짐.
     v1 의 조문 인용 예외(D-0518 — 조문 본문 슁글은 등재하지 않음)를 판례·매뉴얼 등 학습 원천 전부로 넓힌 것.
   - 벤치 안 흔한 구(선택 — 지금 끔): 서로 다른 벤치 줄 `bench_common_min` 개 이상에 나오는 슁글(출제 정형구)은 색인에서 뺌.
     끈 까닭: 학습 쪽 빠짐에 거의 영향이 없고(실측) KoBBQ 처럼 틀 글을 공유하는 벤치의 지문을 색인에서 지워 막는 몫을 낮춤.
   - 학습 안 흔한 구(선택 — 지금 끔): 학습 기록 `train_common_min` 건 이상에 나오는 슁글은 적중으로 세지 않음. 끈 까닭: 원천 지식
     예외 뒤에 남는 효과가 작고(실측 68 → 63 건) 같은 벤치 문항이 학습 기록 여럿에 되풀이된 유출(가장 막아야 할 꼴)을 오히려 통과시킴.
5. 학습 기록의 줄 = 사용자·도우미 발화를 차례로 이은 어절(system 은 뺌 — `bm-1` 과 같은 자리). 남은 적중이 하나라도 있으면 그 기록을 뺌.
"""

from __future__ import annotations

import re
import sys
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

RULE = "ov-1"
TOKEN_RULE = "sh-1"
#: 사람 결정 D2-0654 ④ 「13 토큰 이상 이어진 구간」 — v1(`dsm_core/blocklist.py` norm_tokens 13 어절)·GPT-3 13-gram(단어)과 같은 단위
NGRAM = 13
#: 보기 표지 한 낱말(양쪽에서 뺌)
LABEL_RE = re.compile(r"[a-j]|[①-⑳]|[0-9]{1,2}|[가나다라마바사아자차]|[ㄱ-ㅎ]")
#: 렌더 머리 낱말(양쪽에서 뺌) — 학습 렌더가 질문·보기·답 사이에 끼우는 낱말
HEAD_WORDS = frozenset(
    {
        "보기",
        "선택지",
        "질문",
        "지문",
        "문제",
        "정답",
        "답",
        "options",
        "choices",
        "question",
        "answer",
    }
)
ROLES = ("user", "assistant")
#: 색인 값 꼴 — 줄 수 << 33 | 지문 밖 칸에 닿음 << 32 | 벤치 비트(벤치 32 개까지 — 시작 전 검사)
_ONE = 1 << 33
_OUT = 1 << 32
_BITS = (1 << 32) - 1
MAX_BENCHES = 32


_PUNCT: dict[int, str] | None = None


def _punct_table() -> dict[int, str]:
    """유니코드 범주 P* 글자 → 공백(str.translate 표 — 처음 부를 때 한 번 지음)."""
    global _PUNCT
    if _PUNCT is None:
        _PUNCT = {
            cp: " "
            for cp in range(sys.maxunicode + 1)
            if unicodedata.category(chr(cp)).startswith("P")
        }
    return _PUNCT


def raw_tokens(s: str) -> list[str]:
    """정규화 어절(표지 낱말을 빼기 전) — NFC → casefold → 문장부호(P*)를 공백으로 → 유니코드 공백으로 가름.
    이어 붙이면 norm-1(차단 목록 정확 일치 열쇠의 정규화 — norm.py)과 같은 글(시험이 대조)."""
    return unicodedata.normalize("NFC", s).casefold().translate(_punct_table()).split()


def tokens(s: str) -> list[str]:
    """어절 sh-1 — 정규화 어절에서 렌더 표지 낱말을 뺀 목록(보기 표지는 두 글자 이하라 긴 어절은 정규식을 건너뜀 — 결과 같음)."""
    return [
        t
        for t in raw_tokens(s)
        if t not in HEAD_WORDS and not (len(t) <= 2 and LABEL_RE.fullmatch(t))
    ]


def _text(x: Any) -> str | None:
    return x if isinstance(x, str) and x != "" else None


def bench_parts(rec: Mapping[str, Any]) -> tuple[str | None, list[str]]:
    """벤치 qa 기록 → (지문 문서 id | None, [질문·보기·정답 글 — 렌더 순서]). 질문 글 = `kind = dialogue` 면 모든 발화,
    아니면 `prompt.question` → 비면 `prompt.instruction`(eval trainblock 과 같은 읽기). 정답 글은 보기 글과 다를 때만."""
    pr = rec.get("prompt") or {}
    parts: list[str] = []
    if rec.get("kind") == "dialogue":
        dlg = rec.get("dialogue") or {}
        for m in (dlg.get("messages") if isinstance(dlg, Mapping) else None) or []:
            if isinstance(m, Mapping) and (t := _text(m.get("text"))) is not None:
                parts.append(t)
    else:
        q = _text(pr.get("question")) or _text(pr.get("instruction"))
        if q is not None:
            parts.append(q)
    opts = [
        t
        for o in pr.get("options") or []
        if isinstance(o, Mapping) and (t := _text(o.get("text"))) is not None
    ]
    parts += opts
    a = _text((rec.get("answer") or {}).get("text"))
    if a is not None and a not in opts:
        parts.append(a)
    ref = rec.get("doc_ref")
    doc = ref.get("doc_id") if isinstance(ref, Mapping) and ref.get("doc_id") else None
    return (str(doc) if doc is not None else None), parts


def train_text_tokens(rec: Mapping[str, Any]) -> list[str]:
    """학습 기록의 어절 줄 — 사용자·도우미 발화를 차례로(sft·rl 과제 `messages`, 선호 쌍은 `prompt` + `chosen`). system 은 뺌."""
    msgs = list(rec.get("messages") or [])
    if not msgs and "prompt" in rec:
        msgs = [*(rec.get("prompt") or []), *(rec.get("chosen") or [])]
    out: list[str] = []
    for m in msgs:
        if isinstance(m, Mapping) and m.get("role") in ROLES and isinstance(m.get("content"), str):
            out += tokens(m["content"])
    return out


@dataclass
class BenchStat:
    records: int = 0
    streams: int = 0  # 슁글을 지은 서로 다른 줄
    duplicate_streams: int = 0
    short: int = 0  # 어절 < NGRAM (정확 일치 bm-1 몫)
    empty: int = 0  # 글이 하나도 없음
    with_passage: int = 0

    def doc(self) -> dict[str, int]:
        return {
            "records": self.records,
            "streams": self.streams,
            "duplicate_streams": self.duplicate_streams,
            "short": self.short,
            "empty": self.empty,
            "with_passage": self.with_passage,
        }


@dataclass
class Index:
    """벤치 슁글 색인 — 짓기(add_record) 뒤 seal(bench_common_min) 로 흔한 슁글을 빼고 굳힘."""

    benches: list[str] = field(default_factory=list)
    vocab: dict[str, int] = field(default_factory=dict)
    grams: dict[tuple[int, ...], int] = field(
        default_factory=dict
    )  # 열쇠 → 줄 수 << 33 | 지문 밖 << 32 | 벤치 비트
    stats: dict[str, BenchStat] = field(default_factory=dict)
    _seen: set[tuple[int, ...]] = field(default_factory=set)
    common_bench: int | None = 0
    sealed: bool = False

    def _ids(self, toks: Sequence[str]) -> list[int]:
        v = self.vocab
        return [v.setdefault(t, len(v)) for t in toks]

    def add_record(self, bench: str, rec: Mapping[str, Any], passages: Mapping[str, str]) -> None:
        """벤치 기록 하나. 지문 id 가 passages 에 없으면 KeyError(호출자가 시작 전 검사로 거부)."""
        assert not self.sealed
        if bench not in self.stats:
            self.benches.append(bench)
            self.stats[bench] = BenchStat()
        st = self.stats[bench]
        bit = 1 << self.benches.index(bench)
        st.records += 1
        doc, parts = bench_parts(rec)
        ptoks = tokens(passages[doc]) if doc is not None else []
        st.with_passage += doc is not None
        body: list[str] = []
        for t in parts:
            body += tokens(t)
        stream = self._ids(ptoks + body)
        if not stream:
            st.empty += 1
            return
        if len(stream) < NGRAM:
            st.short += 1
            return
        key = tuple(stream)
        if key in self._seen:
            st.duplicate_streams += 1
            return
        self._seen.add(key)
        st.streams += 1
        np_ = len(ptoks)
        local: dict[tuple[int, ...], bool] = {}
        for i in range(len(stream) - NGRAM + 1):
            g = key[i : i + NGRAM]
            local[g] = local.get(g, False) or i + NGRAM > np_
        grams = self.grams
        for g, outside in local.items():
            grams[g] = (grams.get(g, 0) + _ONE) | bit | (_OUT if outside else 0)

    def seal(self, bench_common_min: int | None) -> None:
        """벤치 줄 bench_common_min 개 이상에 나오는 슁글을 뺌(벤치 안 흔한 슁글). None = 빼지 않음(common_bench 도 None — 0 과 가름)."""
        if bench_common_min is None:
            self.common_bench = None
        else:
            drop = [g for g, e in self.grams.items() if e >> 33 >= bench_common_min]
            for g in drop:
                del self.grams[g]
            self.common_bench = len(drop)
        self._seen = set()
        self.sealed = True

    def hits(self, toks: Sequence[str]) -> set[tuple[int, ...]]:
        """학습 어절 줄의 적중 슁글 — 색인 어휘에 없는 어절이 끼면 그 창은 볼 것 없음(빠른 거름)."""
        v = self.vocab
        out: set[tuple[int, ...]] = set()
        run: list[int] = []
        grams = self.grams

        def flush() -> None:
            if len(run) >= NGRAM:
                out.update(
                    g for g in zip(*(run[k:] for k in range(NGRAM)), strict=False) if g in grams
                )

        for t in toks:
            i = v.get(t)
            if i is None:
                flush()
                run = []
            else:
                run.append(i)
        flush()
        return out

    def benches_of(self, g: tuple[int, ...]) -> list[str]:
        bits = self.grams[g] & _BITS
        return [b for i, b in enumerate(self.benches) if bits >> i & 1]

    def outside_passage(self, g: tuple[int, ...]) -> bool:
        return bool(self.grams[g] & _OUT)


@dataclass
class Decision:
    """학습 기록 적중의 판정 재료 — 기록 열쇠 → 적중 슁글(흔한 슁글 빼기 전). 판정은 decide()."""

    hits: dict[Any, frozenset[tuple[int, ...]]] = field(default_factory=dict)
    records_seen: int = 0

    def note(self, key: Any, h: set[tuple[int, ...]]) -> None:
        self.records_seen += 1
        if h:
            self.hits[key] = frozenset(h)

    def train_freq(self) -> Counter[tuple[int, ...]]:
        c: Counter[tuple[int, ...]] = Counter()
        for h in self.hits.values():
            c.update(h)
        return c

    def hit_grams(self) -> set[tuple[int, ...]]:
        """학습 기록에 한 번이라도 나온 적중 슁글(원천 말뭉치 대조의 대상 — 색인 전체가 아님)."""
        out: set[tuple[int, ...]] = set()
        for h in self.hits.values():
            out |= h
        return out

    def decide(
        self,
        train_common_min: int | None,
        source: set[tuple[int, ...]] | frozenset[tuple[int, ...]] = frozenset(),
    ) -> tuple[dict[Any, frozenset[tuple[int, ...]]], int]:
        """(뺄 기록 열쇠 → 남은 적중 슁글, 학습 안 흔한 슁글 수). 원천 말뭉치에 나오는 슁글(source — 원천 지식, D2-0546)과
        학습 기록 train_common_min 건 이상에 나오는 슁글은 적중이 아님."""
        freq = self.train_freq()
        common = (
            set()
            if train_common_min is None
            else {g for g, n in freq.items() if n >= train_common_min}
        )
        out = {}
        for k, h in self.hits.items():
            left = h - common - source
            if left:
                out[k] = left
        return out, len(common)


def source_hits(
    ix: Index, wanted: Iterable[tuple[int, ...]], docs: Iterable[str]
) -> set[tuple[int, ...]]:
    """원천 말뭉치(학습 입력의 정제 문서·조각 글)에 나오는 wanted 슁글 — 원천 지식 예외의 재료(D2-0546: 원천 문서는 막지 않음)."""
    sub = Index(benches=ix.benches, vocab=ix.vocab, grams=dict.fromkeys(wanted, 0), sealed=True)
    out: set[tuple[int, ...]] = set()
    for text in docs:
        out |= sub.hits(tokens(text))
    return out


def build_index(
    benches: Iterable[tuple[str, Iterable[Mapping[str, Any]], Mapping[str, str]]],
    bench_common_min: int | None,
) -> Index:
    """(벤치 이름, 기록들, 지문 {doc_id: text}) 묶음 → 굳힌 색인."""
    ix = Index()
    for name, rows, passages in benches:
        for r in rows:
            ix.add_record(name, r, passages)
    ix.seal(bench_common_min)
    return ix
