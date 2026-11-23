# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(A·K·V·AL·N)
"""재작성 규칙(순수 함수 — docs/tools/respgen.md §5·§6). 엔진·파일을 모른다.

- `target(rec)`      : 대상 판정(원천 칸 meta.task.form·task_name 만 — 제목·내용 휴리스틱 없음)
- `user_turn(rec)`   : 사용자 턴 규칙 rw-user-1(빈 답 줄 지우기 + 답 꼴 꼬리 · 보기 줄머리 글자 바꾸기)
- `gold(rec, …)`     : 정답(검증기 기대 값·인수)과 답 줄 정규 꼴
- `prompt(…)`        : 재작성 프롬프트 rw-1 의 사용자 글(채팅 틀 렌더는 엔진 몫)
- `accept(raw, …)`   : 채택(§6 ④ — 처음 걸린 사유 하나) → 새 assistant 글 또는 사유
- `keep(rec, g)`     : 원 응답 유지(rw-keep-1 — D2-0654 ③) → 마지막 줄만 정규 꼴로 맞춘 원 응답 또는 사유
- `evidence_supported(text, expected)` : 근거 뒷받침(rw-evidence-1 — D2-0654 ①, 채택·종료 검사가 같은 함수)
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from . import articles as A
from . import consts as K
from ._vendor import pmodel_verify as V
from ._vendor.pmodel_verify import answer_line as AL
from ._vendor.pmodel_verify import gold_items as GI
from ._vendor.pmodel_verify import norms as N

assert GI.RULE_ID == K.GOLD_ITEMS_ID, (
    GI.RULE_ID,
    K.GOLD_ITEMS_ID,
)  # 사본 모듈 규칙 이름 = 계약 상수

#: gold_unverifiable 의 갈래(measure respgen.gold_unverifiable — 사유 이름은 하나, §6 1b 〔D2-0588 ③〕)
GOLD_KINDS = ("unparsed", "partial_items", "other")


class GoldError(ValueError):
    """대상 기록의 정답을 대상 표의 규칙으로 읽지 못함(대상 실패 gold_unverifiable).

    kind: `unparsed`(항목 목록 정답의 조각을 하나도 못 읽음) · `partial_items`(일부 조각만 못 읽음 — 규칙 gold-items-1) ·
    `other`(그 밖 — 정답 칸 없음·꼴 어긋남·검증기 자기 대조 실패)."""

    def __init__(self, msg: str, kind: str = "other") -> None:
        super().__init__(msg)
        assert kind in GOLD_KINDS, kind
        self.kind = kind


class MarkerError(ValueError):
    """보기 줄머리를 「A.」~ 꼴로 바꿀 수 없음(대상 실패 option_markers)."""


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


# ── 대상 판정 ─────────────────────────────────────────────────────────────────


def form_of(rec: Mapping[str, Any]) -> str:
    return str(((rec.get("meta") or {}).get("task") or {}).get("form") or "")


def in_scope_form(rec: Mapping[str, Any]) -> bool:
    """대상 꼴인가(§5 — 판정자는 원천 칸 meta.task.form)."""
    return form_of(rec) in K.FORMS


def spec_of(rec: Mapping[str, Any]) -> Mapping[str, Any] | None:
    """대상 꼴이고 표에 있는 과제면 그 행, 표에 없으면 None(시작 전 거부 재료). 꼴이 표 행의 꼴과 다르면 None."""
    s = K.RW_SCOPE_V1.get(str(rec.get("task_name")))
    if s is None or s["form"] != form_of(rec):
        return None
    return s


# ── 사용자 턴 규칙 rw-user-1 ─────────────────────────────────────────────────

_EMPTY_ANSWER_LINE = re.compile(r"\n?[ \t]*답[ \t]*[:：][ \t]*\Z")
_OPT_LETTER = re.compile(r"^([A-Z])\. ")
_CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
_OPT_CIRCLED = re.compile(rf"^([{_CIRCLED}])\s*")


def _messages(rec: Mapping[str, Any]) -> tuple[str, str]:
    m = rec.get("messages") or []
    if len(m) != 2 or m[0].get("role") != "user" or m[1].get("role") != "assistant":
        raise GoldError(f"{rec.get('id')}: messages 가 [user, assistant] 두 턴이 아님")
    return str(m[0]["content"]), str(m[1]["content"])


def options(user: str) -> list[dict[str, str]]:
    """사용자 턴 **끝**의 「A. …」 보기 줄 덩이(빈 답 줄·꼬리 앞 — 지문 안의 「I. 」 같은 줄머리는 보기가 아님). 없으면 빈 목록."""
    lines = _EMPTY_ANSWER_LINE.sub("", user).rstrip().split("\n")
    block: list[dict[str, str]] = []
    for ln in reversed(lines):
        m = _OPT_LETTER.match(ln)
        if not m:
            break
        block.append({"key": m.group(1), "text": ln[m.end() :].strip()})
    return block[::-1]


def relabel_markers(user: str, answer_marker: str) -> tuple[str, str]:
    """보기 줄머리 ①~⑳ → A.~ (줄머리와 정답 표지를 함께). 바꿀 수 없으면 MarkerError.

    판 1 입력(trainset)은 이미 「A.」 꼴이라 이 길을 타지 않는다 — 판 2(casegen)를 위한 규칙(§6 ①)."""
    lines = user.split("\n")
    idx = [i for i, ln in enumerate(lines) if _OPT_CIRCLED.match(ln)]
    if not idx:
        raise MarkerError("보기 줄머리가 「A.」 꼴도 ①~⑳ 꼴도 아님")
    marks = [_OPT_CIRCLED.match(lines[i]).group(1) for i in idx]  # type: ignore[union-attr]
    want = list(_CIRCLED[: len(marks)])
    if marks != want or idx != list(range(idx[0], idx[0] + len(idx))):
        raise MarkerError("보기 줄머리 ①~ 가 1부터 빈칸 없이 이어진 줄이 아님")
    if answer_marker not in marks:
        raise MarkerError(f"정답 표지 {answer_marker!r} 가 보기 줄머리에 없음")
    for n, i in enumerate(idx):
        m = _OPT_CIRCLED.match(lines[i])
        lines[i] = f"{chr(ord('A') + n)}. {lines[i][m.end() :]}"  # type: ignore[union-attr]
    return "\n".join(lines), chr(ord("A") + marks.index(answer_marker))


def user_turn(rec: Mapping[str, Any]) -> str:
    """rw-user-1: 원 사용자 턴 끝의 빈 답 줄(「답:」만 있는 마지막 줄)을 지우고 그 과제의 답 꼴 꼬리를 붙인다."""
    s = spec_of(rec)
    if s is None:
        raise GoldError(f"{rec.get('id')}: 대상 표 {K.SCOPE_ID} 에 없는 과제")
    user, _ = _messages(rec)
    return _EMPTY_ANSWER_LINE.sub("", user) + K.ANS_TAIL_V1[s["tail"]]


# ── 정답 ──────────────────────────────────────────────────────────────────────

_MCQ_ANSWER = re.compile(r"^([A-Z])\.(?:\s|$)")
_REF_LINE = re.compile(r"^참조조문[ \t]*[:：][ \t]*(.*)$", re.M)


@dataclass(frozen=True)
class Gold:
    verifier: str  # 이름-판
    expected: Any
    args: Mapping[str, Any]
    line: str  # 답 줄 정규 꼴 「답: …」
    user: str  # 새 사용자 턴(rw-user-1)
    # 과제 이름(task_name — 근거 규칙 rw-evidence-1·원 응답 유지 rw-keep-1 대상 판정)
    task: str = ""


def gold(rec: Mapping[str, Any]) -> Gold:
    """대상 기록 → 정답(GoldError: 표 규칙으로 읽지 못함 · MarkerError: 보기 줄머리를 바꿀 수 없음)."""
    s = spec_of(rec)
    if s is None:
        raise GoldError(f"{rec.get('id')}: 대상 표 {K.SCOPE_ID} 에 없는 과제")
    user0, asst = _messages(rec)
    meta = rec.get("meta") or {}
    task = meta.get("task") or {}
    new_user = user_turn(rec)
    args: dict[str, Any] = dict(s["args"])
    how = s["gold"]
    if how == "mcq_letter":
        m = _MCQ_ANSWER.match(asst.strip())
        opts = options(user0)
        if not opts:
            # 판 2(casegen ①~④) 길 — 정답 표지는 원 응답의 첫 글자
            first = asst.strip()[:1]
            relabeled, letter = relabel_markers(_EMPTY_ANSWER_LINE.sub("", user0), first)
            opts = options(relabeled)
            new_user = relabeled + K.ANS_TAIL_V1[s["tail"]]
        elif m is None:
            raise GoldError(f"{rec.get('id')}: 객관식 원 응답이 「<보기 문자>. …」 꼴이 아님")
        else:
            letter = m.group(1)
        keys = [o["key"] for o in opts]
        if keys != [chr(ord("A") + i) for i in range(len(keys))] or letter not in keys:
            raise GoldError(
                f"{rec.get('id')}: 보기 문자 {keys} 에 정답 {letter!r} 가 없거나 순서가 A~ 가 아님"
            )
        args["options"] = opts
        expected, line = letter, f"답: {letter}"
    elif how == "polarity":
        pol = task.get("polarity")
        if not isinstance(pol, str) or not pol.strip():
            raise GoldError(f"{rec.get('id')}: meta.task.polarity 가 없음")
        expected, line = pol, f"답: {pol}"
    elif how == "issue":
        pol = task.get("polarity")
        if pol not in ("긍정", "부정"):
            raise GoldError(f"{rec.get('id')}: 쟁점 극성 {pol!r} 가 긍정·부정이 아님")
        rm = _REF_LINE.search(asst)
        refs = rm.group(1).strip() if rm else ""
        _items_check(rec, refs, "article")
        expected = f"판단: {pol} / 참조조문: {refs}"
        line = f"답: {expected}".rstrip()
    elif how == "assistant":
        v = asst.strip()
        if not v:
            raise GoldError(f"{rec.get('id')}: 원 응답이 비었음(정답 꼴)")
        expected = v
        if s["form"] == "set":
            _items_check(rec, v, str(args["item"]))
        if "\n" not in v:
            line = f"답: {v}"
        elif (
            s["form"] == "set"
        ):  # 여러 줄 목록 — 줄을 항목으로(set-f1-1 의 항목 가름에 줄바꿈이 듦)
            line = "답: " + ", ".join(x.strip() for x in v.split("\n") if x.strip())
        elif (
            s["form"] == "span"
        ):  # 여러 줄 스팬 — 공백 하나로 접음(mrc-1 의 text 정규화와 같은 접기)
            line = "답: " + " ".join(v.split())
        else:
            raise GoldError(f"{rec.get('id')}: 원 응답이 한 줄이 아님(정답 꼴)")
    elif how == "abstain":
        expected, line = N.ABSTAIN_1, f"답: {N.ABSTAIN_1}"
    elif how == "qa_answer":
        v = str((meta.get("qa") or {}).get("answer") or "").strip()
        if not v or "\n" in v:
            raise GoldError(f"{rec.get('id')}: meta.qa.answer 가 비었거나 한 줄이 아님")
        expected, line = v, f"답: {v}"
    else:  # pragma: no cover — 표 상수의 오타
        raise GoldError(f"대상 표의 정답 읽는 법 {how!r} 를 모름")
    g = Gold(s["verifier"], expected, args, line, new_user, str(rec.get("task_name")))
    r = verify(g, g.line)
    if not r.match:
        raise GoldError(
            f"{rec.get('id')}: 정답 꼴 {line!r} 가 그 과제의 검증기 {g.verifier} 에서 불일치({dict(r.detail)})"
        )
    return g


def _items_check(rec: Mapping[str, Any], value: str, item: str) -> None:
    """gold-items-1(§6 1b 〔D2-0588 ③〕) — 항목 목록 정답에 열쇠를 못 내는 조각이 하나라도 있으면 GoldError(unparsed | partial_items).
    조각 가름·읽기는 pmodel-verify `gold_items`(vf-4 — trainset 새 검증기 판과 같은 함수)."""
    r = GI.read_items(value, item)
    if r.status != "ok":
        raise GoldError(
            f"{rec.get('id')}: 정답 항목 {r.n_pieces} 조각 가운데 {r.n_unread} 조각을 못 읽음"
            f"({K.GOLD_ITEMS_ID} — {list(r.unread)[:3]})",
            r.status,
        )


def verify(g: Gold, text: str) -> V.VerifyResult:
    return V.REGISTRY[g.verifier].fn(text, g.expected, g.args)


# ── 근거 · 프롬프트 ───────────────────────────────────────────────────────────

TURN_MODES = ("embedded", "unit", "doc")


def evidence_kind(rec: Mapping[str, Any]) -> str:
    """근거 우선순위(§6 ②): span(원 응답 발췌) → turn(사용자 턴 안 지문) → lookup(정제 문서의 조 글) → none."""
    meta = rec.get("meta") or {}
    if (meta.get("task") or {}).get("evidence_span"):
        return "span"
    if ((meta.get("context") or {}).get("mode")) in TURN_MODES:
        return "turn"
    s = spec_of(rec)
    if s is not None and s["evidence"] == "lookup":
        return "lookup"
    return "none"


def lookup_key(rec: Mapping[str, Any]) -> tuple[str, str]:
    meta = rec.get("meta") or {}
    return str(meta.get("source_doc_id") or ""), str(meta.get("unit_key") or "")


def article_text(doc_text: str, unit_key: str) -> str | None:
    """정제 법령 문서(Markdown 방언 v1 — `# 법령명`·`## 제N조(제목)`)에서 조 열쇠의 조 글. 없으면 None."""
    law = ""
    for ln in doc_text.split("\n"):
        if ln.startswith("# "):
            law = ln[2:].strip()
            break
    key = re.sub(r"\s+", "", unit_key)
    for k, title, body in A.parse(doc_text):
        if k == key:
            heading = f"{k}({title})" if title else k
            return K.EVIDENCE_ARTICLE_TMPL.format(law=law, heading=heading, body=body).strip()
    return None


def evidence_text(rec: Mapping[str, Any], kind: str, looked_up: str | None) -> str:
    if kind == "span":
        _, asst = _messages(rec)
        a, b = rec["meta"]["task"]["evidence_span"]
        return asst[a:b].strip() or K.EVIDENCE_NONE
    if kind == "turn":
        return K.EVIDENCE_IN_TURN
    if kind == "lookup" and looked_up:
        return looked_up
    return K.EVIDENCE_NONE


def prompt(g: Gold, evidence: str) -> str:
    """rw-1 — 재작성 모델에 줄 사용자 글(새 사용자 턴·정답 꼴·근거)."""
    return K.PROMPT_RW1_TMPL.format(
        head=K.PROMPT_RW1_HEAD, user=g.user, answer=g.line, evidence=evidence
    )


# ── 채택 ──────────────────────────────────────────────────────────────────────

_THINK_TAG = re.compile(r"</?think>")
_LINE = re.compile(r"^[ \t>#*\-]*\**\s*답\s*\**\s*[:：]")
#: 문장 끝: 글자·닫는 괄호·따옴표 뒤의 .?!。 + 공백/끝 (「2021. 7. 12.」 같은 날짜·「1.5」 수는 끝이 아님)
_SENT_END = re.compile(r"(?<=[가-힣A-Za-z)\]」』”’\"'])[.?!。](?=\s|$)")


@dataclass(frozen=True)
class Verdict:
    ok: bool
    reason: str | None  # DROP_REASONS 가운데 하나(ok 면 None)
    text: str | None  # 새 assistant 글(ok 면)
    think_leak: bool
    rationale_sentences: int | None


def split_answer(text: str) -> tuple[str, str, str] | None:
    """(답 줄 앞 글, 답 줄, 답 줄 뒤 글) — 마지막 답 줄 기준(answer-line-1 과 같은 줄 꼴). 답 줄이 없으면 None."""
    lines = text.split("\n")
    last = None
    for i, ln in enumerate(lines):
        if _LINE.match(ln):
            last = i
    if last is None:
        return None
    return "\n".join(lines[:last]), lines[last], "\n".join(lines[last + 1 :])


def sentences(text: str) -> int:
    n = 0
    for ln in text.split("\n"):
        if not ln.strip():
            continue
        parts = [p for p in _SENT_END.split(ln) if re.search(r"[0-9A-Za-z가-힣]", p)]
        n += max(1, len(parts)) if re.search(r"[0-9A-Za-z가-힣]", ln) else 0
    return n


def _is_hangul(c: str) -> bool:
    o = ord(c)
    return 0xAC00 <= o <= 0xD7A3 or 0x1100 <= o <= 0x11FF or 0x3131 <= o <= 0x318E


def hangul_share(text: str) -> float | None:
    """글자(유니코드 범주 L) 가운데 한글 몫. 글자가 없으면 None(없음 ≠ 0)."""
    letters = [c for c in text if unicodedata.category(c).startswith("L")]
    if not letters:
        return None
    ko = sum(1 for c in letters if _is_hangul(c))
    return ko / len(letters)


def accept(raw: str, g: Gold, *, truncated: bool) -> Verdict:
    """§6 ④ — ① 생각 구간 지움 → answer-line-1 ② 검증기 ③ 길이 ④ 언어. 통과하면 답 줄을 정규 꼴로."""
    leak = bool(_THINK_TAG.search(raw))
    text = unicodedata.normalize("NFC", AL.strip_thinking(raw)).strip()
    if AL.extract(text) is None:
        return Verdict(False, "no_answer_line", None, leak, None)
    if not verify(g, text).match:
        return Verdict(False, "answer_mismatch", None, leak, None)
    parts = split_answer(text)
    if parts is None:  # pragma: no cover — extract 가 찾았으면 있음
        return Verdict(False, "no_answer_line", None, leak, None)
    before, _line, after = parts
    rationale = before.strip()
    n = sentences(rationale)
    if truncated or after.strip() or n > K.RW_MAX_SENTENCES_V1:
        return Verdict(False, "too_long", None, leak, n)
    share = hangul_share(rationale)
    if share is not None and share < K.RW_MIN_HANGUL_V1:
        return Verdict(False, "lang", None, leak, n)
    new = f"{rationale}\n{g.line}" if rationale else g.line
    if g.task in K.EVIDENCE_RULE_TASKS and not evidence_supported(new, str(g.expected)):
        return Verdict(False, "evidence_unsupported", None, leak, n)
    return Verdict(True, None, new, leak, n)


# ── 근거 뒷받침 rw-evidence-1(D2-0654 ①) ───────────────────────────────────────

_BLANK = re.compile(K.BLANK_MARK_RE)
_DIGIT_COMMA = re.compile(r"(?<=\d)[,，](?=\d)")
#: 고유어 수 + 세는 말(「한 명」 = 「1명」 — 숫자 표기 정규화, data-engineer 표본 점검 ㉡ 거짓 빠짐 2건)
_NATIVE_NUM = {
    "한": 1,
    "두": 2,
    "세": 3,
    "네": 4,
    "다섯": 5,
    "여섯": 6,
    "일곱": 7,
    "여덟": 8,
    "아홉": 9,
    "열": 10,
}
_NATIVE_COUNTER = re.compile(
    r"(?<![가-힣])(다섯|여섯|일곱|여덟|아홉|한|두|세|네|열)\s*(명|개|회|번|대|건|곳|척|장|인|사람)"
)


def evidence_norm(s: str, *, keep_space: bool = False) -> str:
    """근거·답 대조용 정규화 — NFKC(전각 숫자·문자) · 숫자 사이 쉼표 없앰(「1,000만원」 = 「1000만원」) · 공백 모두 없앰
    (keep_space 면 공백을 지우지 않음 — 근거 쪽은 공백을 남기고 답 글 글자 사이에 공백을 허용해 찾음: 「1. 1년」의 「1년」 앞 경계를 지키려고)."""
    t = _DIGIT_COMMA.sub("", unicodedata.normalize("NFKC", s))
    return t if keep_space else re.sub(r"\s+", "", t)


def evidence_body(text: str) -> str:
    """새 응답에서 근거 글 = 마지막 답 줄 앞 글(답 줄이 없으면 글 전체)."""
    parts = split_answer(text)
    return parts[0] if parts is not None else text


def evidence_supported(text: str, expected: str) -> bool:
    """rw-evidence-1 — 근거에 빈칸 표지가 없고, 근거에 답 글(정규화)이 들어 있음. 근거가 비면 거짓(답 글이 없음).
    답 글이 숫자로 시작하면 바로 앞 글자가 숫자·소수점이 아니어야 함(「30일」이 「130일」 안에서 맞지 않게).
    근거의 고유어 수 + 세는 말은 숫자로 읽음(「한 명」 = 「1명」). 날짜의 일(「6월 30일」)은 그대로 셈 — 빈칸 과제는 날짜의 일을
    가리는 일이 흔함(「다음 해 6월 ＿＿까지」 ㉠ 표본)."""
    body = evidence_body(text)
    if _BLANK.search(body):
        return False
    want = evidence_norm(expected)
    if not want:
        return False
    lead = r"(?<![0-9.])" if want[0].isdigit() else ""
    pat = lead + r"\s*".join(re.escape(c) for c in want)
    hay = _NATIVE_COUNTER.sub(
        lambda m: f"{_NATIVE_NUM[m.group(1)]}{m.group(2)}", evidence_norm(body, keep_space=True)
    )
    return re.search(pat, hay) is not None


# ── 원 응답 유지 rw-keep-1(D2-0654 ③) ─────────────────────────────────────────


def keep_text(original: str, g: Gold) -> str:
    """원 응답의 마지막 줄(뒤 빈 줄 뺀)이 답 줄이면 정규 꼴로 바꾸고, 아니면 정규 꼴 답 줄을 덧붙인다. 그 밖 글자는 그대로."""
    lines = unicodedata.normalize("NFC", original).rstrip().split("\n")
    if lines and _LINE.match(lines[-1]):
        lines = lines[:-1]
    body = "\n".join(lines).rstrip()
    return f"{body}\n{g.line}" if body else g.line


def keep(rec: Mapping[str, Any], g: Gold) -> Verdict:
    """rw-keep-1 — 모델을 부르지 않음. 맞춘 응답을 같은 검증기로 대조(정답 검사 그대로) — 아니면 answer_mismatch.
    생각 구간은 채택(accept)과 같이 지우고 think_leak 으로 셈(종료 검사 messages.no_think 와 맞춤). 종료 검사는 이 함수를 다시 불러 글을 대조한다."""
    _, asst = _messages(rec)
    leak = bool(_THINK_TAG.search(asst))
    text = keep_text(AL.strip_thinking(asst) if leak else asst, g)
    if not verify(g, text).match:
        return Verdict(False, "answer_mismatch", None, leak, None)
    return Verdict(True, None, text, leak, None)


# ── 보고용 ────────────────────────────────────────────────────────────────────

_CITE = re.compile(r"제\s*\d+\s*조(?:\s*의\s*\d+)?")


def citations(rationale_and_answer: str) -> list[str]:
    """새 응답의 근거 글(답 줄 제외)에서 조문 인용 열쇠(공백 없앤 「제N조의M」)."""
    parts = split_answer(rationale_and_answer)
    body = parts[0] if parts else rationale_and_answer
    return [re.sub(r"\s+", "", m.group(0)) for m in _CITE.finditer(body)]


def unverified_citations(new_text: str, corpus: Sequence[str]) -> tuple[int, int]:
    """(인용 수, 근거·질문·정답 꼴 어디에도 없는 인용 수) — 보고만(채택에 쓰지 않음)."""
    hay = re.sub(r"\s+", "", "\n".join(corpus))
    cites = citations(new_text)
    return len(cites), sum(1 for c in cites if c not in hay)
