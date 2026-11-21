# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(S·AL)
"""생성 채점 규칙(docs/tools/eval.md §27.2 · §27.6 · §14.3) — 순수 파이썬. 엔진은 `GenEngine`(채팅 틀 렌더·토큰 수·탐욕 생성)만 주입받는다.

- 렌더 `render-7`: 체크포인트 토크나이저의 채팅 틀로 `사용자 턴(지시 GEN_INST_V1 + 질문 + 보기 「A. …」 + 답 꼴 지시 ans-inst-1) + 도움말 머리`.
  생각 끔(주) — 등록부 선언 thinking.off_method 대로(template_kwarg → 틀 인자 off_value = 거짓 · system_prompt → 시스템 턴에 off_value · none → 아무것도 안 함).
  생각 켬(보조 표 — §27.6)은 출력 상한 GEN_MAX_THINK_V1. 0샷 · 탐욕 1회 · 보기 순환 없음(문항당 한 줄, suite 배치 그대로 — repeat 0).
- 추출 `extract-2`: ① 생각 구간 지움 ② `answer-line-1`(_vendor/pmodel_verify — 마지막 `답:` 줄)로 답 줄을 뽑아 그 안에서만 보기 표지를 읽음
  ③ 답 줄이 없으면 `extract-1`(§14.3 — 맨 끝 「정답」 문장 → 단독 보기 줄)로 되돌아감(path = fallback) ④ 표지 둘 이상 = multi(오답, 실패와 구분)
  · 표지 없음 = none(추출 실패) · 기권 낱말만 = abstain. 분모 = 채점 대상 전체(실패·잘림 = 오답 — eval.validity.denominator = all_items).
- 표지 읽기(두 추출 공통 `marks-1`): 보기 i(0 부터)의 표지 = 글자 LETTERS[i] · 「①」꼴 원 숫자 · 단독 숫자 i+1(뒤에 「번」 허용) · 「(가)」꼴 괄호 가나다 ·
  「㉠」꼴 원 한글. 렌더가 보기를 글자로 보이므로 **글자 표지가 있으면 글자만** 보고(「답: A. 3」의 3 은 보기 글), 없으면 나머지 꼴을 합쳐 봄.
  답 글이 보기 하나의 글 그대로이거나 「표지 + 그 보기의 글」(보기 글을 되풀이)이면 그 보기 하나(보기 글 속 숫자를 표지로 읽지 않음).
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from . import scoring as S
from ._vendor.pmodel_verify import answer_line as AL

RENDER_GEN = "render-7"
EXTRACT_REF = "extract-2"
FALLBACK_REF = "extract-1"
MARKS_REF = "marks-1"
HARNESS_VERSION_GEN = "eval-3"  # 생성 채점 묶음만(우도 묶음은 eval-2 그대로 — 바이트 불변, §27.7)
#: 계약 상수(§27.2 · §27.6) — 출력 상한(토큰)
GEN_MAX_V1 = 2048
GEN_MAX_THINK_V1 = 4096
#: 엔진 배치(생성 결정성은 「같은 기계·같은 배치」에서만 — eval.md §14.2). 소스 digest 로 열쇠에 듦
GEN_BATCH_V1 = 64
#: 사용자 턴 머리 지시(render-7 의 일부 — 글을 바꾸면 렌더 번호를 올림)
GEN_INST_V1 = "다음 문제를 읽고 보기 가운데 정답 하나를 고르십시오."
#: 답 꼴 지시 ans-inst-1 — 정본 = trainset doctasks.RL_TAIL(강화학습 사용자 턴 꼬리). 이 도구는 사본을 두고,
#: 같은 글인지는 계약 시험이 trainset·respgen(ANS_TAIL_V1["general"]) 과 대조한다(실행 중인 도구가 남의 소스를 읽지 않음 — respgen 판 2 와 같은 방식).
ANS_INST_ID = "ans-inst-1"
ANS_INST_V1 = "\n\n마지막 줄에 「답: …」 꼴로 답을 적으십시오."
#: ans-inst-1 의 sha256 고정 기록 — 시작 전 검사 render.ans_inst_same 이 사본과 대조(사본만 고치고 기록을 안 고치면 거부)
ANS_INST_SHA256_V1 = "430f7b7c7d5e855f5a65cad822091429ca443738bf480b2787b5a156aca49bc4"
#: 기권 낱말(답 줄·「정답」 문장에 표지 없이 이것만 있으면 abstain — 오답, 실패와 구분)
ABSTAIN_WORDS = ("모름", "모르겠", "알 수 없", "판단할 수 없", "답할 수 없", "정답 없음", "답 없음")
GANADA = "가나다라마바사아자차"
CIRCLED_NUM = "".join(chr(0x2460 + i) for i in range(10))  # ①…⑩
CIRCLED_HANGUL = "".join(chr(0x3260 + i) for i in range(10))  # ㉠…㉩
REASONS = ("ok", "multi", "none", "abstain")
PATHS = ("answer_line", "fallback")


def ans_inst_sha256(text: str = ANS_INST_V1) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ─────────────────────────────── 렌더 ───────────────────────────────


def user_turn(question: str, options: Sequence[str]) -> str:
    """render-7 의 사용자 턴 — 지시 + `질문: …` + 보기 줄(render-1 의 몸, 끝 「답:」 없음) + ans-inst-1."""
    body = "\n".join(
        [f"질문: {question}"] + [f"{S.LETTERS[i]}. {o}" for i, o in enumerate(options)]
    )
    return f"{GEN_INST_V1}\n\n{body}{ANS_INST_V1}"


@dataclass(frozen=True)
class Thinking:
    """등록부 선언 thinking 으로 정한 렌더 조건 — mode(off|on) · method · value · 틀 인자 · 시스템 턴 글."""

    mode: str
    method: str
    value: Any
    template_kwargs: dict[str, Any]
    system: str | None

    def doc(self) -> dict[str, Any]:
        return {"mode": self.mode, "method": self.method, "value": self.value}

    def chat_kwargs(self) -> dict[str, Any]:
        """chat_line 의 kwargs(types chat_line 의 닫힌 키 — template_kwarg → {off_value: bool} · system_prompt → {system_marker} · none → {})."""
        if self.method == "template_kwarg":
            return dict(self.template_kwargs)
        if self.method == "system_prompt" and self.system is not None:
            return {"system_marker": self.system}
        return {}


def thinking_plan(decl: Mapping[str, Any], mode: str) -> tuple[Thinking | None, str | None]:
    """선언 thinking{default, off_method, off_value} + 원하는 mode(off|on) → (조건, 거부 이유 코드).

    거부: off 인데 default = on·off_method = none → thinking_cannot_be_disabled ·
    on 인데 켤 수 없음(생각 모드 없음, 또는 system_prompt 꼴인데 기본이 끔) → cannot_enable.
    """
    t = decl.get("thinking") or {}
    default, method, value = t.get("default"), t.get("off_method"), t.get("off_value")
    if mode == "off":
        if method == "template_kwarg" and value:
            return Thinking("off", method, value, {str(value): False}, None), None
        if method == "system_prompt" and value:
            return Thinking("off", method, value, {}, str(value)), None
        if default == "on":
            return None, "thinking_cannot_be_disabled"
        return Thinking("off", "none", None, {}, None), None
    if method == "template_kwarg" and value:
        return Thinking("on", method, value, {str(value): True}, None), None
    if default == "on":
        return Thinking("on", str(method or "none"), value, {}, None), None
    return None, "cannot_enable"


def messages(question: str, options: Sequence[str], th: Thinking) -> list[dict[str, str]]:
    out = [{"role": "system", "content": th.system}] if th.system else []
    return [*out, {"role": "user", "content": user_turn(question, options)}]


def chat_line(template: str, th: Thinking) -> str:
    """types chat_line 의 line 계산(render_rules_version 1) — 틀 바이트 ∥ \\n ∥ canonical(kwargs) ∥ \\n ∥ 1."""
    import json  # noqa: PLC0415

    kw = json.dumps(th.chat_kwargs(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    blob = template.encode("utf-8") + b"\n" + kw.encode("utf-8") + b"\n1"
    return "sha256:" + hashlib.sha256(blob).hexdigest()


# ─────────────────────────────── 추출 ───────────────────────────────


def _is_ascii_alnum(c: str) -> bool:
    return c.isascii() and c.isalnum()


def _marks(text: str, k: int) -> tuple[list[int], list[int]]:
    """글 → (글자 표지 보기 번호들, 다른 꼴 표지 보기 번호들) — 나타난 순서, 보기 수 k 밖은 버림."""
    letters: list[int] = []
    other: list[int] = []
    n = len(text)
    for i, c in enumerate(text):
        prev = text[i - 1] if i > 0 else ""
        nxt = text[i + 1] if i + 1 < n else ""
        if "A" <= c <= "J" and not _is_ascii_alnum(prev) and not _is_ascii_alnum(nxt):
            j = ord(c) - ord("A")
            if j < k:
                letters.append(j)
        elif c in CIRCLED_NUM:
            j = CIRCLED_NUM.index(c)
            if j < k:
                other.append(j)
        elif c in CIRCLED_HANGUL:
            j = CIRCLED_HANGUL.index(c)
            if j < k:
                other.append(j)
        elif c in GANADA and prev == "(" and nxt == ")":
            j = GANADA.index(c)
            if j < k:
                other.append(j)
    for m in re.finditer(r"\d+", text):
        s, e = m.span()
        prev = text[s - 1] if s > 0 else ""
        nxt = text[e] if e < n else ""
        if prev and (prev.isalnum() or prev in ".,"):
            continue
        if (
            nxt
            and (nxt.isdigit() or (nxt.isalpha() and nxt != "번") or nxt in ".,")
            and not (nxt == "." and (e + 1 >= n or not text[e + 1].isdigit()))
        ):
            continue
        j = int(m.group()) - 1
        if 0 <= j < k:
            other.append(j)
    return letters, other


def _norm(x: str) -> str:
    return re.sub(r"[\s\W_]+", "", unicodedata.normalize("NFC", x or "")).lower()


def read_marks(text: str, options: Sequence[str]) -> tuple[int | None, str]:
    """답 글 하나에서 보기 고르기 → (보기 번호 | None, 이유 ok|multi|none|abstain)."""
    k = len(options)
    t = text.strip()
    # 답 글 전체 = 보기 하나의 글(표지 없이 보기 글만 — 보기 글 속 숫자를 표지로 읽지 않게)
    nt = _norm(t)
    same = [j for j, o in enumerate(options) if _norm(o) and _norm(o) == nt]
    if len(same) == 1:
        return same[0], "ok"
    # 「표지 + 그 보기의 글」(보기 글 되풀이 — 글자·원 숫자·숫자(번)·괄호 가나다·원 한글 표지)
    m = re.match(
        r"^(\(?(?:[A-J]|\d+|[①-⑩]|[㉠-㉩])\)?|\([가-차]\))\s*번?\s*[.):]?\s*(.+)$", t, re.S
    )
    if m:
        lt, ot = _marks(m.group(1), k)
        js = sorted(set(lt or ot))
        if len(js) == 1 and _norm(m.group(2)) and _norm(m.group(2)) == _norm(options[js[0]]):
            return js[0], "ok"
    letters, other = _marks(t, k)
    pool = letters if letters else other
    distinct = sorted(set(pool))
    if len(distinct) == 1:
        return distinct[0], "ok"
    if len(distinct) > 1:
        return None, "multi"
    if any(w in t for w in ABSTAIN_WORDS):
        return None, "abstain"
    return None, "none"


_FINAL = re.compile(r"(?:정답|답)\s*(?:은|는|이|:|：)?\s*(?:바로\s*)?|(?i:answer)\s*(?:is|:)?\s*")


def extract_fallback(text: str, options: Sequence[str]) -> tuple[int | None, str]:
    """extract-1(§14.3) — 생각 구간을 지운 글에서 맨 끝 「정답」 문장 우선 → 없으면 단독 보기 줄(둘 이상이면 multi)."""
    t = AL.strip_thinking(text)
    sentences = [s for s in re.split(r"(?<=[.!?。])\s+|\n+", t) if s.strip()]
    for s in reversed(sentences):
        found = list(_FINAL.finditer(s))
        m = found[-1] if found else None
        if m is not None and m.group().strip():
            j, why = read_marks(s[m.end() :], options)
            if why != "none":
                return j, why
    alone: list[int] = []
    k = len(options)
    for line in t.splitlines():
        s = line.strip().strip("*").strip()
        mm = re.fullmatch(r"\(?([A-J]|\d+|[①-⑩]|[㉠-㉩])\)?\s*[.)]?", s)
        if mm:
            letters, other = _marks(mm.group(1), k)
            alone += letters or other
    distinct = sorted(set(alone))
    if len(distinct) == 1:
        return distinct[0], "ok"
    if len(distinct) > 1:
        return None, "multi"
    return None, "none"


def extract(text: str, options: Sequence[str]) -> tuple[int | None, dict[str, str]]:
    """extract-2 → (보기 번호 | None, {path, reason})."""
    line = AL.extract(text)
    if line is not None:
        j, why = read_marks(line, options)
        return j, {"path": "answer_line", "reason": why}
    j, why = extract_fallback(text, options)
    return j, {"path": "fallback", "reason": why}


# ─────────────────────────────── 엔진 규약 ───────────────────────────────


@dataclass(frozen=True)
class Gen:
    text: str
    n_tokens: int
    truncated: bool  # 출력 상한에서 잘림(finish_reason = length)


class GenEngine(Protocol):
    def render(self, msgs: Sequence[Mapping[str, str]]) -> str: ...

    def count_many(self, texts: Sequence[str]) -> list[int]: ...

    def generate(self, prompts: Sequence[str]) -> list[Gen]: ...


# ─────────────────────────────── 채점 ───────────────────────────────


def plan_prompts(
    items: Sequence[dict[str, Any]], th: Thinking, render: Callable[[list[dict[str, str]]], str]
) -> list[str]:
    return [
        render(messages(it["prompt"]["question"], [o["text"] for o in it["prompt"]["options"]], th))
        for it in items
    ]


def gen_row(
    item: dict[str, Any],
    idx: int,
    prompt: str,
    g: Gen,
    *,
    ci_seed: int,
    max_tokens: int,
    line: str,
) -> dict[str, Any]:
    opts = [o["text"] for o in item["prompt"]["options"]]
    c = int(item["answer"]["choice_index"])
    j, ex = extract(g.text, opts)
    pick = S.LETTERS[j] if j is not None else None
    expected = S.LETTERS[c]
    return {
        "problem_idx": idx,
        "repeat": 0,
        "reward": 1.0 if pick == expected else 0.0,
        "item_id": item["id"],
        "native_id": item.get("native_id") or item["id"],
        "task": item["task"],
        "prompt": prompt,
        "prompt_hash": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "chat_line": line,
        "gen_config": {"temperature": 0, "top_p": None, "max_tokens": max_tokens, "seed": ci_seed},
        "condition": {"mode": "closed"},
        "model_output": [
            {
                "continuation": g.text,
                "sum_logits": None,
                "num_tokens": g.n_tokens,
                "is_greedy": True,
            }
        ],
        "expected_answer": expected,
        "extracted_answer": pick,
        "scoring_details": {
            "judge": None,
            "rotation": 0,
            "extract": ex,
            "truncated": g.truncated,
        },
        "metadata": {"category": item["task"], "metric": "accuracy"},
    }


def rates(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """measures(과제마다·전체): n · extract_fail_rate(none) · multi_rate · abstain_rate · fallback_rate(답 줄 없음) · truncated_rate."""
    n = len(rows)

    def share(pred: Callable[[dict[str, Any]], bool]) -> float | None:
        return sum(1 for r in rows if pred(r)) / n if n else None

    return {
        "n": n,
        "extract_fail_rate": share(lambda r: r["scoring_details"]["extract"]["reason"] == "none"),
        "multi_rate": share(lambda r: r["scoring_details"]["extract"]["reason"] == "multi"),
        "abstain_rate": share(lambda r: r["scoring_details"]["extract"]["reason"] == "abstain"),
        "fallback_rate": share(lambda r: r["scoring_details"]["extract"]["path"] == "fallback"),
        "truncated_rate": share(lambda r: bool(r["scoring_details"]["truncated"])),
    }


def rates_by_task(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    by: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        by.setdefault(r["task"], []).append(r)
    return {t: rates(rs) for t, rs in sorted(by.items())}


def rescore_rows(
    rows: Sequence[dict[str, Any]], items_by_id: Mapping[str, dict[str, Any]]
) -> list[str]:
    """eval.extract_recompute — 출력 글에서 extract-2 를 다시 돌려 고른 답·extract·reward 가 줄과 같음."""
    probs: list[str] = []
    for r in rows:
        it = items_by_id.get(r["item_id"])
        if it is None:
            probs.append(f"eval.extract_recompute: {r['item_id']} 가 묶음에 없음")
            continue
        opts = [o["text"] for o in it["prompt"]["options"]]
        j, ex = extract(r["model_output"][0]["continuation"], opts)
        pick = S.LETTERS[j] if j is not None else None
        want = 1.0 if pick == S.LETTERS[int(it["answer"]["choice_index"])] else 0.0
        if (
            pick != r["extracted_answer"]
            or ex != r["scoring_details"].get("extract")
            or want != r["reward"]
        ):
            probs.append(
                f"eval.extract_recompute: {r['item_id']} 의 추출({ex}, {pick})·reward 가 줄과 다름"
            )
        if len(probs) >= 3:
            break
    return probs
