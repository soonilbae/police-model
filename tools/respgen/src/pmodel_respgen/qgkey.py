# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(K·G·P)
"""정답 고정 `qg-key-1` · 보기 섞기 `qg-shuffle-1`(respgen.md §35.9) · 근거 닫기(§35.8 ⑤).

- 코드 고정 꼴: 정답 = 청크 글 좌표 [start, end) 의 글(NFC) · 근거 문장 = 그 구간을 담은 원문 문장 좌표(Q2-272 (가)).
  값 바꿈(거짓·X·4지 오답) = **같은 문서·같은 종류의 다른 원문 값**(qakit 문서 풀 — 코드 후보 표에서). 바꾼 값이 근거 문장에 있으면 버림 ·
  경계어 「~이내」가 정답 시점을 포함하면 버림(qagen 규칙 사본 + 이 모듈의 `time_inclusive`).
- 보기 섞기: run 안 4지 후보(코드 검사를 지난 것)를 sha256("pos:<seed>:<후보 id>") 순으로 정렬해 A·B·C·D 를 차례로(위치별 수 차이 ≤ 1).
  오답 순서는 sha256("pos:<seed>:<후보 id>:<보기 글>") 순. 참거짓·O/X(tf_fix·ox_k·ox_a)의 참 몫과 O/X 짝(ox_pair)의 순서도 같은 방식으로 run 안에서 고르게.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import qgforms as G
from . import qgplan as P
from ._qagen import qakit as K

LETTERS = ("A", "B", "C", "D")
_BOUND_END = re.compile(r"(\d[\d,]*)\s*([가-힣%]{0,3})\s*(이내|이하|미만|까지)\s*$")
_ART_REF = re.compile(r"제\s?(\d+)\s?조(?:\s?의\s?(\d+))?")


def time_inclusive(answer: str, alt: str) -> bool:
    """「~이내」(이하·미만·까지) 값을 같은 단위의 더 큰 값으로 바꾸면 정답 시점을 포함함 — 거짓이 되지 않음(§35.9 ① · 교훈 §1.4 「4지」)."""
    a, b = _BOUND_END.search(answer.strip()), _BOUND_END.search(alt.strip())
    if not a or not b or a.group(2) != b.group(2):
        return False
    try:
        return int(b.group(1).replace(",", "")) > int(a.group(1).replace(",", ""))
    except ValueError:
        return False


def swap_allowed(alt: str, sentence: str, answer: str) -> bool:
    """바꾼 값이 근거 문장에 없고(qagen reject_swap_value_in_evidence 사본 뜻 — 문장 기준), 정답 시점을 포함하지 않음."""
    return bool(alt) and K.norm1(alt) not in K.norm1(sentence) and not time_inclusive(answer, alt)


@dataclass
class Slot:
    """문항 자리 하나 — (사실, 꼴). 코드 열쇠 꼴은 정답·앵커·바꿀 값·보기 풀이 여기서 정해짐(모델이 쓰기 전)."""

    mode: str
    form: str
    chunk: P.Chunk
    fact: P.Fact
    slot_key: str
    answer: tuple[int, int] | None  # 코드 꼴의 정답(또는 앵커) 구간
    sentence: tuple[int, int]
    alt: str | None = None  # 참거짓·O/X 의 바꿀 값
    distractors: list[str] = field(default_factory=list)  # mcq4_v 오답 셋(코드)
    evidence: list[dict[str, Any]] = field(
        default_factory=list
    )  # 붙인 근거 {doc_id, start, end, text}
    tags: list[str] = field(default_factory=list)

    @property
    def id(self) -> str:
        return f"qg:{self.mode}:{self.form}:{self.chunk.id}@{self.slot_key}"

    @property
    def spec(self) -> dict[str, Any]:
        return G.QG_FORMS_V1[self.form]

    @property
    def key_kind(self) -> str:
        return str(self.spec["key"])

    def answer_text(self) -> str:
        if self.answer is None:
            return ""
        return self.chunk.text[self.answer[0] : self.answer[1]]

    def sentence_text(self) -> str:
        return self.chunk.text[self.sentence[0] : self.sentence[1]]

    def cand_id(self, i: int) -> str:
        return f"{self.id}~{i}"


def _legal(ch: P.Chunk) -> bool:
    return ch.legal


def code_key(
    form: str, ch: P.Chunk, fact: P.Fact, pool: K.DocPool
) -> tuple[tuple[int, int], str | None, list[str]] | None:
    """코드 열쇠 꼴의 (정답 구간, 바꿀 값, 4지 오답) — 만들 수 없으면 None(그 꼴은 이 사실에 쓸 수 없음)."""
    c = fact.cand
    if c is not None and c.kind == P.PLAN_SPAN_KIND:
        # 판 2 plan-span-1(§35.27 ①): 계획 지정 구절 사실은 CPT span_q 만(값 바꿈 꼴은 원문 값 표가 없어 배정하지 않음 · RL 은 쓰지 않음)
        return ((c.start, c.end), None, []) if form == "span_q" else None
    if c is None or c.kind not in (G.QG_FORMS_V1[form]["cand"] or ()):
        return None
    t = ch.text
    span = (c.start, c.end)
    sent = c.sentence(t)
    ans = c.span(t)
    key = f"{ch.id}@{c.start}-{c.end}"
    if form == "reverse_q":
        r = K.reverse_target(t, c.as_k())
        return ((r[0], r[1]), None, []) if r else None
    if form == "apply_q":
        if not K.rule_sentence_ok(sent):
            return None
        if (
            K.compare_spec(sent, c.start - c.sent_start, c.end - c.sent_start, legal=_legal(ch))
            is None
        ):
            return None
        return span, None, []
    if form in ("tf_fix", "ox_k", "ox_pair"):
        if c.kind in ("number", "boundary_pair") and K.slot_swap_blocked(
            ans, sent, c.start - c.sent_start
        ):
            return None
        if sent.count(ans) != 1:
            return None  # 앵커가 문장에 두 번 이상 — 어느 쪽을 바꿀지 모름
        got = K.distractors(c.as_k(), t, ch.doc_id, pool, key=f"swap:{key}", n=0,
                            within=t if c.kind in ("subject", "definition") else None)  # fmt: skip
        for alt in got or []:
            if not swap_allowed(alt, sent, ans):
                continue
            if c.kind in ("number", "boundary_pair") and (
                K.alt_inconsistent(ans, alt, sent, c.start - c.sent_start)
                or K.alt_plausible(ans, alt, sent)
            ):
                continue
            if c.kind in ("subject", "definition") and K.name_swap_supported(t, c.as_k(), alt):
                continue
            return span, alt, []
        return None
    if form == "mcq4_v":
        ds = K.distractors(c.as_k(), t, ch.doc_id, pool, key=f"mcq:{key}", n=0)
        ok = [d for d in ds or [] if swap_allowed(d, sent, ans)]
        return (span, None, ok[:3]) if len(ok) >= 3 else None
    return span, None, []  # span_q · value_q · list_q


def close_refs(
    ch: P.Chunk, sentence: str, evidence: Mapping[str, str]
) -> tuple[list[dict[str, Any]], bool]:
    """근거 닫기(§35.8 ⑤) — 근거 문장이 같은 문서의 「제N조」를 가리키는데 그 조가 청크 안에 없으면 `evidence`(정제 문서 id → 글)에서
    같은 문서의 그 조 글(`## 제N조` 머리 줄부터 다음 `## ` 줄 앞까지)을 찾아 붙임. → (붙인 근거, 닫히지 않은 참조가 남았나).
    다른 법령을 이름으로 가리킨 조(「…법」 제N조)·항·호(같은 조 안 — 청크에 함께 있음)는 닫을 대상이 아님(설계 범위 안의 결정)."""
    attached: list[dict[str, Any]] = []
    unclosed = False
    t = ch.text
    for m in _ART_REF.finditer(sentence):
        prefix = sentence[: m.start()]
        if K._law_name_before(prefix):  # noqa: SLF001 — qakit 사본의 같은 판정(다른 법령 이름이 앞에 있음)
            continue
        art = f"제{m.group(1)}조" + (f"의{m.group(2)}" if m.group(2) else "")
        if re.search(rf"^##\s*{re.escape(art)}(?![의\d])", t, re.M):
            continue
        doc = evidence.get(ch.source_doc_id)
        hit = None
        if doc is not None:
            h = re.search(rf"^##\s*{re.escape(art)}(?![의\d]).*$", doc, re.M)
            if h:
                nxt = re.search(r"^## ", doc[h.end() :], re.M)
                end = h.end() + nxt.start() if nxt else len(doc)
                hit = {
                    "doc_id": ch.source_doc_id,
                    "start": h.start(),
                    "end": end,
                    "text": doc[h.start() : end].rstrip(),
                }
        if hit is None:
            unclosed = True
        elif all(a["start"] != hit["start"] for a in attached):
            attached.append(hit)
    return attached, unclosed


# ───────────────────────────── 보기 섞기 qg-shuffle-1 ─────────────────────────────


def pos_key(seed: int, cid: str) -> str:
    return G.sha(f"pos:{seed}:{cid}")


def truth_key(seed: int, cid: str) -> str:
    return G.sha(f"truth:{seed}:{cid}")


def balanced(ids: Sequence[str], key: Any, values: Sequence[Any]) -> dict[str, Any]:
    """ids 를 key 순으로 정렬해 values 를 차례로 배정(값마다 수 차이 ≤ 1)."""
    order = sorted(ids, key=lambda i: (key(i), i))
    return {cid: values[n % len(values)] for n, cid in enumerate(order)}


def shuffle_options(
    seed: int, cid: str, correct: str, wrong: Sequence[str], letter: str
) -> list[tuple[str, str]]:
    """정답을 letter 자리에, 오답은 sha256("pos:<seed>:<후보 id>:<글>") 순으로 남은 자리에 → [(글, from)] A~D 순."""
    rest = sorted(wrong, key=lambda w: (G.sha(f"pos:{seed}:{cid}:{w}"), w))
    out: list[tuple[str, str]] = []
    it = iter(rest)
    for lt in LETTERS:
        out.append((correct, "answer") if lt == letter else (next(it), "wrong"))
    return out


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)
