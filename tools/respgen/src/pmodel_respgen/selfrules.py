# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(K·R·V·AL)
"""판 3 규칙(순수 함수 — 엔진·파일을 모름): 자기 재작성 `selfrw`(docs/tools/respgen.md §22.4) · 자기 생성 `selfgen`(§21.5 · §22.8).

selfrw — 규칙 판 srw-3(판 4 — srw-1 + srw-cite-1 표현 묶음 V2, §24·§25.8):
- `split_kind(rec)`        srw-split-1: [user, assistant] 가 아니면 None(multi_turn) · 마지막 빈 아닌 줄이 answer-line-1 로 답을 뽑히면 answer_line, 아니면 free
- `prompt_answer(…)`·`prompt_free(…)`  srw-prompt-2(사람 결정 D2-0933 문구 + 조율자 결정 D2-0937 의 숨은 근거 문장 — §24.2)
- `hidden_cites(…)`        srw-cite-1: 학습자에게 보이지 않는 근거·참고 글을 가리키는 표현(SRW_HIDDEN_CITE_V2)이 사용자 턴에 없이 남았나
- `accept(…)`              채택(처음 걸린 사유 하나 — §24.3 순서. multi_turn·prompt_too_long 은 생성 전에 부르는 쪽이 셈)
- `facts(text)`·`facts_share(ref, new)`  srw-facts-1(수치 조각·조문 표기 보존 몫)

selfrw 모드 rejection — 규칙 판 srj-1(판 4 보강 §26 — 거부 표집):
- `prompt_rejection(user)`  srj-prompt-1: 사용자 턴 바이트 그대로(정답·참고 풀이·근거 없음)
- `accept_rejection(…)`     채택(§26.3 ⑤ 순서 — 답 줄 기록만. multi_turn·not_answer_record·prompt_too_long 은 생성 전에 부르는 쪽이 셈)

selfgen — 규칙 판 sg-1:
- `take_key(seed, id)`      sg-take-1: sha256("sg:<seed>:<id>") 오름차순 앞 K
- `prompt_head(rec)`        sg-turns-1: 맨 앞 system(있으면) + 첫 user 턴까지 → (프롬프트 messages, 버린 턴 수)
- `accept_gen(…)`           think_leak → too_long → empty(§21.5 ⑤ — prompt_too_long 은 생성 전)
- `forms(text)`             꼴 셈 gp-1(mix §36.5 와 같은 함수의 사본)
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from . import consts as K
from . import rewrite as R
from ._vendor import pmodel_verify as V
from ._vendor.pmodel_verify import answer_line as AL

# ── 공통: 생각 구간 ─────────────────────────────────────────────────────────

_THINK_PAIR = re.compile(r"<think>(.*?)</think>", re.S)
_THOUGHT_LABEL = re.compile(r"^\s*thought\b", re.I)


@dataclass(frozen=True)
class Thought:
    text: str  # 생각 구간을 지운 글(NFC · 앞뒤 공백 유지 안 함)
    marker: bool  # 생각 구간 표지가 있었나(빈 짝 포함 — measure respgen.think_leak 의 셈)
    leak: bool  # 내용이 있는 생각 구간이 남았나(채택 사유 think_leak)


def strip_thought(text: str, channel: Sequence[str] | None) -> Thought:
    """생각 구간 지우기 — ① 엔진이 떼어 낸 생각 칸(특수 토큰 짝 — Gemma-4 <|channel>…<channel|>, 글은 「thought」 이름표 뒤가 내용)
    ② 글 안 <think>…</think>(짝마다 · 닫는 표지만 있으면 앞 전부 · 여는 표지만 있으면 뒤 전부 — answer-line-1 과 같은 지우기).
    내용(이름표·공백 뺀 글)이 하나라도 있으면 leak. 빈 짝은 지우고 marker 만."""
    t = unicodedata.normalize("NFC", text)
    marker = bool(channel) or "<think>" in t or "</think>" in t
    contents: list[str] = [
        _THOUGHT_LABEL.sub("", unicodedata.normalize("NFC", c)) for c in channel or ()
    ]
    contents += [m.group(1) for m in _THINK_PAIR.finditer(t)]
    rest = _THINK_PAIR.sub("", t)
    if "</think>" in rest:
        head, rest = rest.rsplit("</think>", 1)
        contents.append(head.replace("<think>", ""))
    if "<think>" in rest:
        rest, tail = rest.split("<think>", 1)
        contents.append(tail)
    leak = any(c.strip() for c in contents)
    return Thought(rest, marker, leak)


def hangul_share(text: str) -> float | None:
    return R.hangul_share(text)


# ═════════════════════════════ selfrw ═════════════════════════════


def last_line(text: str) -> tuple[int, str] | None:
    """(줄 번호, 마지막 빈 아닌 줄 — 바이트 그대로). 빈 글이면 None."""
    lines = text.split("\n")
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].strip():
            return i, lines[i]
    return None


def turns(rec: Mapping[str, Any]) -> tuple[str, str] | None:
    """[user, assistant] 두 턴이면 (사용자 글, 응답 글), 아니면 None(multi_turn — 시스템 턴·다턴)."""
    m = rec.get("messages") or []
    if (
        len(m) != 2
        or m[0].get("role") != "user"
        or m[1].get("role") != "assistant"
        or not isinstance(m[0].get("content"), str)
        or not isinstance(m[1].get("content"), str)
    ):
        return None
    return m[0]["content"], m[1]["content"]


def split_kind(rec: Mapping[str, Any]) -> str | None:
    """srw-split-1 — None(multi_turn) | answer_line | free."""
    t = turns(rec)
    if t is None:
        return None
    ll = last_line(t[1])
    return "answer_line" if ll is not None and AL.extract(ll[1]) is not None else "free"


@dataclass(frozen=True)
class AnswerRef:
    """답 줄 기록의 재료 — 지금 응답에서 읽음."""

    line: str  # 지금 답 줄(바이트 그대로 — 통과하면 새 응답의 마지막 줄)
    answer: str  # 답 줄의 답(answer-line-1)
    reference: str  # 지금 응답에서 답 줄을 뺀 글(참고 풀이)


def answer_ref(asst: str) -> AnswerRef:
    ll = last_line(asst)
    assert ll is not None
    i, line = ll
    ans = AL.extract(line)
    assert ans is not None
    ref = "\n".join(asst.split("\n")[:i]).strip()
    return AnswerRef(line, ans, ref)


def prompt_answer(user: str, ref: AnswerRef, evidence: str, evidence_kind: str) -> str:
    """srw-prompt-2 답 줄 꼴 — [문제] 사용자 턴 그대로 · [정답] 지금 답 줄의 답 · [참고 풀이] 답 줄을 뺀 응답 · [근거] rewrite §6 ② 우선순위.
    머리 = srw-prompt-1 머리 + (근거 종류 turn 이면 참고 풀이 문장, 아니면 숨은 근거 문장 — §24.2). 이어 붙임은 공백 하나."""
    tail = K.SRW_PROMPT_ANSWER_TURN if evidence_kind == "turn" else K.SRW_PROMPT_ANSWER_HIDDEN
    return K.SRW_PROMPT_ANSWER_TMPL.format(
        head=f"{K.SRW_PROMPT_ANSWER_HEAD} {tail}",
        user=user,
        answer=ref.answer,
        reference=ref.reference or K.SRW_REFERENCE_NONE,
        evidence=evidence,
    )


def prompt_free(user: str, asst: str) -> str:
    """srw-prompt-2 자유 글 꼴 — [질문] 사용자 턴 그대로 · [참고 답] 지금 응답. 머리 = srw-prompt-1 머리 + 자유 글 문장(§24.2)."""
    return K.SRW_PROMPT_FREE_TMPL.format(
        head=f"{K.SRW_PROMPT_FREE_HEAD} {K.SRW_PROMPT_FREE_HIDDEN}", user=user, reference=asst
    )


def evidence_for(rec: Mapping[str, Any], looked_up: str | None) -> str:
    """rewrite §6 ② 와 같은 근거(span → turn → lookup → none) — rewrite 의 함수를 그대로 부름."""
    return R.evidence_text(rec, R.evidence_kind(rec), looked_up)


_CHOICE_PAREN = re.compile(r"^[(\[（［]\s*([A-Za-z0-9가-하①-⑳])\s*[)\]）］]")


def norm_answer(s: str) -> str:
    """대상 표 밖 답 줄 대조 정규화 — NFC · 앞뒤 공백 · 보기 글자 괄호 제거(「(B)」 → 「B」)."""
    t = unicodedata.normalize("NFC", s).strip()
    return _CHOICE_PAREN.sub(r"\1", t).strip()


def answer_check(
    rec: Mapping[str, Any], orig_asst: str, ref: AnswerRef, new_text: str
) -> tuple[bool, str]:
    """(같은 답인가, 쓴 방법). 과제가 대상 표 RW_SCOPE_V1 에 있으면 그 검증기(기대 값 = 지금 답 줄의 답, 인수 = 표의 인수) —
    단 그 검증기가 지금 응답 자체와도 맞지 않으면(답 줄 꼴이 검증기 꼴과 다름) 정규화 대조로 내림(방법 verifier_fallback — 보고에 셈).
    표 밖이면 정규화한 답 글 같음."""
    s = R.spec_of(rec)
    new_ans = AL.extract(new_text)
    if new_ans is None:
        return False, "none"
    if s is not None and s["verifier"] in V.REGISTRY:
        fn = V.REGISTRY[s["verifier"]].fn
        args = dict(s["args"])
        if fn(orig_asst, ref.answer, args).match:
            return bool(fn(new_text, ref.answer, args).match), "verifier"
        return norm_answer(new_ans) == norm_answer(ref.answer), "verifier_fallback"
    return norm_answer(new_ans) == norm_answer(ref.answer), "norm"


# ── srw-facts-1 ──────────────────────────────────────────────────────────────

_NUM = re.compile(K.SRW_NUMBER_RE)
_ART = re.compile(K.SRW_ARTICLE_RE)


def facts(text: str) -> set[str]:
    """수치 조각(쉼표·점 지움 — 「1,000」 = 「1000」, 「2021.」 = 「2021」)과 조문 표기(공백 지움 — 「제 2 조」 = 「제2조」)의 열쇠 집합."""
    t = unicodedata.normalize("NFC", text)
    out = {
        "n:" + v for m in _NUM.finditer(t) if (v := m.group(0).replace(",", "").replace(".", ""))
    }
    out |= {"a:" + re.sub(r"\s+", "", m.group(0)) for m in _ART.finditer(t)}
    return out


def facts_share(reference: str, new: str) -> tuple[int, float | None]:
    """(참고 답의 사실 열쇠 수, 새 글이 지킨 몫). 분모 0 이면 몫 None(통과 — 잴 것이 없음)."""
    ref = facts(reference)
    if not ref:
        return 0, None
    got = facts(new)
    return len(ref), len(ref & got) / len(ref)


_CITE = re.compile(K.SRW_ARTICLE_RE)


def new_citations(new: str, corpus: Sequence[str]) -> tuple[int, int]:
    """(새 글의 조문 인용 수, 참고 응답·사용자 턴·근거 어디에도 없는 인용 수) — 보고만(채택에 쓰지 않음)."""
    hay = re.sub(r"\s+", "", "\n".join(corpus))
    cites = [re.sub(r"\s+", "", m.group(0)) for m in _CITE.finditer(new)]
    return len(cites), sum(1 for c in cites if c not in hay)


# ── srw-cite-1(판 4 §24.3) ───────────────────────────────────────────────────

_HIDDEN = {g: tuple(re.compile(x) for x in pats) for g, pats in K.SRW_HIDDEN_CITE_V2.items()}
_WS = re.compile(r"\s+")


def _squeeze(s: str) -> str:
    return _WS.sub("", unicodedata.normalize("NFC", s))


def hidden_cites(text: str, user: str, *, passage: bool) -> tuple[str, ...]:
    """srw-cite-1 — 새 응답 글(답 줄 기록은 답 줄을 뺀 글)에서 표현 묶음 SRW_HIDDEN_CITE_V2 이 맞은 조각 가운데 사용자 턴에 없는
    조각이 있는 꼴(label · passage 순). 정규식은 NFC 글(공백 그대로)에 걸고 조각·사용자 턴은 공백을 지워 비교.
    passage = 꼴 P 를 볼지(근거 종류 ≠ turn 인 답 줄 기록과 자유 글 기록). 빈 튜플이면 걸리지 않음."""
    t = unicodedata.normalize("NFC", text)
    u = _squeeze(user)
    hit: list[str] = []
    for g, pats in _HIDDEN.items():
        if g == "passage" and not passage:
            continue
        if any(_squeeze(m.group(0)) not in u for rx in pats for m in rx.finditer(t)):
            hit.append(g)
    return tuple(hit)


# ── 채택 ────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class SrwVerdict:
    ok: bool
    reason: str | None  # SRW_DROP_REASONS 하나(ok 면 None)
    text: str | None  # 새 assistant 글(ok 면 — seq_over 는 부르는 쪽이 이 글로 셈)
    think_marker: bool
    facts_checked: int  # 자유 글 기록의 사실 열쇠 수(0 = 잴 것 없음)
    facts_kept: float | None  # 지킨 몫(잰 때만)
    check: str | None  # 답 줄 대조 방법(verifier | verifier_fallback | norm)
    cite_checked: bool = False  # srw-cite-1 까지 왔나(measure respgen.selfrw.hidden_cite.checked)
    cite_groups: tuple[str, ...] = ()  # 걸린 꼴(label · passage — cites_hidden_context 일 때만)


def accept(
    rec: Mapping[str, Any],
    kind: str,
    raw: str,
    think: Sequence[str] | None,
    *,
    truncated: bool,
    facts_keep_min: float,
    train_tokens: int | None = None,
    seq_len: int | None = None,
) -> SrwVerdict:
    """§22.4 ⑤ · §24.3 — think_leak → too_long → empty → (답 줄: no_answer_line → answer_mismatch → 마지막 줄을 지금 답 줄 바이트로) |
    (자유 글: facts_lost) → cites_hidden_context(srw-cite-1) → lang → seq_over(train_tokens 를 주었을 때만 — 엔진이 새 글을 학습 렌더로 센 수).
    답 줄 기록의 새 답 줄 = 새 글의 마지막 빈 아닌 줄(srw-split-1 과 같은 줄 — 답 줄 뒤에 글이 있으면 no_answer_line).
    srw-cite-1 의 대상 = 답 줄 기록은 답 줄을 뺀 새 글 · 자유 글은 새 글 전부. 꼴 passage 는 답 줄 기록의 근거 종류(rewrite §6 ②)가 turn 이 아닐 때와
    자유 글 기록에서만 봄."""
    t = turns(rec)
    assert t is not None
    user, asst = t
    th = strip_thought(raw, think)
    if th.leak:
        return SrwVerdict(False, "think_leak", None, th.marker, 0, None, None)
    if truncated:
        return SrwVerdict(False, "too_long", None, th.marker, 0, None, None)
    text = th.text.strip()
    if not text:
        return SrwVerdict(False, "empty", None, th.marker, 0, None, None)
    checked, kept, how = 0, None, None
    if kind == "answer_line":
        ref = answer_ref(asst)
        ll = last_line(text)
        if ll is None or AL.extract(ll[1]) is None:
            return SrwVerdict(False, "no_answer_line", None, th.marker, 0, None, None)
        ok, how = answer_check(rec, asst, ref, text)
        if not ok:
            return SrwVerdict(False, "answer_mismatch", None, th.marker, 0, None, how)
        body = "\n".join(text.split("\n")[: ll[0]]).rstrip()
        new = f"{body}\n{ref.line}" if body else ref.line
        lang_new, lang_ref = body, ref.reference
        passage = R.evidence_kind(rec) != "turn"
    else:
        checked, kept = facts_share(asst, text)
        if kept is not None and kept < facts_keep_min:
            return SrwVerdict(False, "facts_lost", None, th.marker, checked, kept, None)
        new = text
        lang_new, lang_ref = text, asst
        passage = True
    cited = hidden_cites(lang_new, user, passage=passage)
    if cited:
        return SrwVerdict(
            False, "cites_hidden_context", None, th.marker, checked, kept, how, True, cited
        )
    ref_share = hangul_share(lang_ref)
    share = hangul_share(lang_new)
    if (
        ref_share is not None
        and ref_share >= K.RW_MIN_HANGUL_V1
        and share is not None
        and share < K.RW_MIN_HANGUL_V1
    ):
        return SrwVerdict(False, "lang", None, th.marker, checked, kept, how, True)
    if train_tokens is not None and seq_len is not None and train_tokens > seq_len:
        return SrwVerdict(False, "seq_over", new, th.marker, checked, kept, how, True)
    return SrwVerdict(True, None, new, th.marker, checked, kept, how, True)


# ── 모드 rejection(srj-1 — 판 4 보강 §26.3) ────────────────────────────────


def prompt_rejection(user: str) -> str:
    """srj-prompt-1 — 사용자 턴 바이트 그대로(학습이 이 기록에서 보는 입력과 같은 글 · 답 꼴 지시는 사용자 턴에 이미 있음 §26.3 ③)."""
    return user


def accept_rejection(
    rec: Mapping[str, Any],
    raw: str,
    think: Sequence[str] | None,
    *,
    truncated: bool,
    train_tokens: int | None = None,
    seq_len: int | None = None,
) -> SrwVerdict:
    """§26.3 ⑤ — 답 줄 기록만: think_leak → too_long → empty → no_answer_line(새 글의 마지막 빈 아닌 줄에서 answer-line-1 로 못 뽑음 —
    답 줄 뒤에 글이 있으면 이것) → answer_mismatch(§22.4 ⑤ 의 대조 그대로 — answer_check) → cites_hidden_context(srw-cite-1 그대로 —
    대상 = 답 줄을 뺀 새 글 · 꼴 passage 는 근거 종류 ≠ turn 기록만) → lang → seq_over(train_tokens 를 주었을 때만).
    통과하면 새 글의 마지막 줄을 지금 답 줄 바이트 그대로로 바꿔 적음(§22.4 ⑤ 와 같음). facts_lost 는 이 모드에서 걸리지 않음."""
    t = turns(rec)
    assert t is not None
    user, asst = t
    th = strip_thought(raw, think)
    if th.leak:
        return SrwVerdict(False, "think_leak", None, th.marker, 0, None, None)
    if truncated:
        return SrwVerdict(False, "too_long", None, th.marker, 0, None, None)
    text = th.text.strip()
    if not text:
        return SrwVerdict(False, "empty", None, th.marker, 0, None, None)
    ref = answer_ref(asst)
    ll = last_line(text)
    if ll is None or AL.extract(ll[1]) is None:
        return SrwVerdict(False, "no_answer_line", None, th.marker, 0, None, None)
    ok, how = answer_check(rec, asst, ref, text)
    if not ok:
        return SrwVerdict(False, "answer_mismatch", None, th.marker, 0, None, how)
    body = "\n".join(text.split("\n")[: ll[0]]).rstrip()
    new = f"{body}\n{ref.line}" if body else ref.line
    cited = hidden_cites(body, user, passage=R.evidence_kind(rec) != "turn")
    if cited:
        return SrwVerdict(False, "cites_hidden_context", None, th.marker, 0, None, how, True, cited)
    ref_share = hangul_share(ref.reference)
    share = hangul_share(body)
    if (
        ref_share is not None
        and ref_share >= K.RW_MIN_HANGUL_V1
        and share is not None
        and share < K.RW_MIN_HANGUL_V1
    ):
        return SrwVerdict(False, "lang", None, th.marker, 0, None, how, True)
    if train_tokens is not None and seq_len is not None and train_tokens > seq_len:
        return SrwVerdict(False, "seq_over", new, th.marker, 0, None, how, True)
    return SrwVerdict(True, None, new, th.marker, 0, None, how, True)


# ── 모드 rejection_rewrite 의 보이는 풀이 셈(rsn-1 — 판 4 보강 3 §32.5, 보고만) ─────────────────


def rationale_text(text: str, kind: str) -> str:
    """rsn-1 — 세는 글: 답 줄 기록 = 마지막 빈 아닌 줄(답 줄)을 뺀 앞 글 · 자유 글 = 글 전부. 둘 다 NFC · 앞뒤 공백 지움(토큰 수는 부르는 쪽이 학생 토크나이저로 셈)."""
    t = unicodedata.normalize("NFC", text)
    if kind == "answer_line":
        ll = last_line(t)
        if ll is not None:
            t = "\n".join(t.split("\n")[: ll[0]])
    return t.strip()


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


# ═════════════════════════════ selfgen ═════════════════════════════


def take_key(seed: int, rid: str) -> str:
    """sg-take-1 — 고르기 순서 열쇠 sha256(sg:<seed>:<id>)."""
    return hashlib.sha256(f"sg:{seed}:{rid}".encode()).hexdigest()


def prompt_head(rec: Mapping[str, Any]) -> tuple[list[dict[str, str]], str, int] | None:
    """sg-turns-1 — (맨 앞 system(있으면) + 첫 user, 원 첫 assistant 글, 버린 턴 수). 첫 user 뒤 assistant 가 없으면 None."""
    m = list(rec.get("messages") or [])
    head: list[dict[str, str]] = []
    i = 0
    if m and m[0].get("role") == "system":
        head.append({"role": "system", "content": str(m[0]["content"])})
        i = 1
    if i >= len(m) or m[i].get("role") != "user":
        return None
    head.append({"role": "user", "content": str(m[i]["content"])})
    if i + 1 >= len(m) or m[i + 1].get("role") != "assistant":
        return None
    orig = str(m[i + 1]["content"])
    dropped = len(m) - (i + 2)
    return head, orig, dropped


@dataclass(frozen=True)
class SgVerdict:
    ok: bool
    reason: str | None  # SG_DROP_REASONS 하나
    text: str | None
    think_marker: bool


def accept_gen(raw: str, think: Sequence[str] | None, *, truncated: bool) -> SgVerdict:
    """§21.5 ⑤ — think_leak(빈 생각 표지 쌍은 지우고 셈만) → too_long → empty. 언어·길이·내용으로 거르지 않음."""
    th = strip_thought(raw, think)
    if th.leak:
        return SgVerdict(False, "think_leak", None, th.marker)
    if truncated:
        return SgVerdict(False, "too_long", None, th.marker)
    text = th.text.strip()
    if not text:
        return SgVerdict(False, "empty", None, th.marker)
    return SgVerdict(True, None, text, th.marker)


# ── gp-1 꼴 셈(mix §36.5 — 같은 함수의 사본) ─────────────────────────────────

_SENT_SPLIT = re.compile(r"(?<=[.?!。])\s+")
_ANS_LINE = re.compile(r"^[ \t>#*\-]*\**\s*답\s*\**\s*[:：]")


def _is_latin(c: str) -> bool:
    return unicodedata.category(c).startswith("L") and "LATIN" in unicodedata.name(c, "")


def forms(text: str) -> dict[str, bool]:
    """{code_fence: ``` 로 시작하는 줄이 있음, multi_sentence: 마지막 「답:」 줄을 뺀 글의 문장 ≥ 4, latin_major: 글자 가운데 라틴 ≥ 0.5}."""
    lines = text.split("\n")
    code = any(ln.lstrip().startswith("```") for ln in lines)
    body = lines
    ll = last_line(text)
    if ll is not None and _ANS_LINE.match(ll[1]):
        body = lines[: ll[0]]
    pieces = [p for ln in body for p in _SENT_SPLIT.split(ln) if p.strip()]
    letters = [c for c in text if unicodedata.category(c).startswith("L")]
    latin = sum(1 for c in letters if _is_latin(c)) / len(letters) if letters else 0.0
    return {
        "code_fence": code,
        "multi_sentence": len(pieces) >= K.GP_MULTI_SENTENCE_MIN,
        "latin_major": bool(letters) and latin >= K.GP_LATIN_MAJOR,
    }
