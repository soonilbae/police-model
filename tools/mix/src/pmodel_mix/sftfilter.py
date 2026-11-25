# SPDX-License-Identifier: Apache-2.0
"""지시학습 섞기 거름 규칙 넷 `sq-1`(sft·sft-instruct-start — 지시학습 원재료 감사 docs/reviews/2026-11-25_sft-material-audit.md §7 이식).

모두 모델 호출 없는 결정적 순수 함수다. 판정자는 원천 칸을 먼저 쓴다(원천 이름 meta.source · 과제 이름 task_name · 꼴 meta.task.form ·
재작성 표시 meta.rewrite.applied) — 글자 규칙은 원천 칸으로 대상을 좁힌 뒤에만 쓴다.

규칙(사유 이름 = 섞기 장부 mix.sft_ledger.dropped 의 열쇠, 이 순서로 하나만 — 앞 거름(원천·보존·차단) 다음, 13 어절 겹침·긴 응답 앞):
- excluded_task: 설정이 원천마다 적은 제외 과제(task_name) — 예: 증거 없이 조문 이름을 지어낸 참조조문 과제(감사 §2.2·§6).
- foreign_script: 다시 쓴 응답(meta.rewrite.applied 가 참)에 가나(가운뎃점 「・」 밖)가 있거나, 사용자 턴·원 정답 글에 없는 한자가 있음
  (괄호 속 한자 병기·판결문 당사자 표지 甲乙丙丁… 는 원문 꼴이라 뺌 — 감사 함수 rules_sftaudit.foreign_script 를 글자 단위로 좁히고 넓힌 판,
  차이는 docs/tools/mix.md 구현 절). 다시 쓰지 않은 기록(원 응답 그대로 — 판결요지 원문 등)은 대상 밖: 원문 한자를 오탐하지 않게
  (감사 §2.1-1 의 4,519 건도 이 모집단).
- span_answer_not_in_rationale: 다시 쓴 구간 답(meta.task.form = span)의 마지막 줄 「답: X」 의 X 가 그 앞 근거 글에 없음
  (공백·문장부호·괄호·따옴표를 지운 뒤 부분 문자열 — 감사 함수 rules_sftaudit.span_answer_in_rationale 와 같은 기준).
- addenda_question: 설정이 적은 원천(예: 경찰 매뉴얼)의 기록 가운데 사용자 질문이 부칙·시행일을 묻는 것(법령 층 생성의 부칙 조각 제외
  sftgen exclude_addenda 를 매뉴얼에도 — 매뉴얼 조각에는 부칙 표지 칸이 없어 질문 글로 판정).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

RULE = "sq-1"
REASONS = ("excluded_task", "foreign_script", "span_answer_not_in_rationale", "addenda_question")
PARAMS = (
    "excluded_tasks",
    "drop_foreign_script",
    "drop_span_answer_not_in_rationale",
    "addenda_question_sources",
)
SPAN_FORMS = ("span",)
#: 글자 범위는 코드 점으로 짓는다(소스 파일에 보이지 않는 글자를 두지 않음)
_HAN = re.compile("[" + chr(0x4E00) + "-" + chr(0x9FFF) + "]")
_KANA = re.compile("[" + chr(0x3040) + "-" + chr(0x30FF) + "]")
#: 가타카나 가운뎃점(U+30FB) — 한국어 문서가 「·」 대신 흔히 씀(지문을 옮긴 근거에서 오탐 — ㉠ mrc016 재작성 111 건)
KANA_MIDDOT = chr(0x30FB)
#: 답 줄·근거 비교 때 지우는 글자 — 공백·마침표·쉼표·따옴표·낫표·가운뎃점·괄호(감사 함수와 같은 목록)
#: 괄호 속 한자만의 병기 — 「(零)」 「（尾扇）」
_PAREN_HAN = re.compile("[(" + chr(0xFF08) + "]" + _HAN.pattern + "+[)" + chr(0xFF09) + "]")
#: 판결문 당사자 표지(천간 열 글자) — 원문 꼴이라 혼입으로 보지 않음
_STEMS = frozenset(
    chr(c) for c in (0x7532, 0x4E59, 0x4E19, 0x4E01, 0x620A, 0x5DF1, 0x5E9A, 0x8F9B, 0x58EC, 0x7678)
)
_NORM = re.compile(r"[\s\.,'\"‘’“”「」·ㆍ\(\)]")
_ADDENDA = re.compile(r"부\s?칙|시행\s?일|언제부터\s*시행")


def enabled(p: Any) -> bool:
    """규칙 하나라도 켜졌나(끄면 옛 판과 같은 거동 — 장부 사유 칸은 0)."""
    return bool(
        getattr(p, "excluded_tasks", None)
        or getattr(p, "drop_foreign_script", False)
        or getattr(p, "drop_span_answer_not_in_rationale", False)
        or getattr(p, "addenda_question_sources", None)
    )


def foreign_script(user: str, assistant: str, allowed: str = "") -> bool:
    """응답에 외국 문자가 섞였나 — 참이면 뺌. 차례:
    ① 괄호 속 한자만의 병기(「영(零)」·「미선(尾扇)」 — 법령·판결문 꼴)를 지운 뒤 본다.
    ② 가나(가운뎃점 「・」 밖)가 하나라도 있으면 참.
    ③ 한자 가운데 당사자 표지(천간 甲乙丙丁… — 판결문 꼴)를 빼고, 사용자 턴·allowed(원 정답 글)에 없는 글자가 하나라도 있으면 참.
    감사 함수(사용자 턴에 한자가 하나라도 있으면 통과)보다 ③ 이 글자 단위라 지문에 한자가 있는 기록의 「记载」 꼴 혼입도 잡는다(㉠ 2026-11-25 전수)."""
    a = _PAREN_HAN.sub("", assistant)
    if set(_KANA.findall(a)) - {KANA_MIDDOT}:
        return True
    han = set(_HAN.findall(a)) - _STEMS
    if not han:
        return False
    ok = set(user) | set(allowed)
    return any(ch not in ok for ch in han)


def span_answer_in_rationale(assistant: str) -> bool:
    """마지막 줄 「답: X」 의 X 가 그 앞 근거 글에 들어 있나(정규화 뒤 부분 문자열). 답 줄이 없거나 근거가 없으면 거짓."""
    lines = assistant.rstrip("\n").split("\n")
    if len(lines) < 2 or not lines[-1].startswith("답:"):
        return False
    ans = _NORM.sub("", lines[-1][2:])
    rat = _NORM.sub("", "\n".join(lines[:-1]))
    return bool(ans) and ans in rat


def addenda_question(question: str) -> bool:
    return _ADDENDA.search(question) is not None


def _user(rec: Mapping[str, Any]) -> str:
    return "\n".join(
        str(m.get("content", "")) for m in rec["messages"] if m.get("role") != "assistant"
    )


def _first_user(rec: Mapping[str, Any]) -> str:
    return next((str(m.get("content", "")) for m in rec["messages"] if m.get("role") == "user"), "")


def _assistant(rec: Mapping[str, Any]) -> str:
    return next(
        (
            str(m.get("content", ""))
            for m in reversed(rec["messages"])
            if m.get("role") == "assistant"
        ),
        "",
    )


def subjects(rec: Mapping[str, Any], p: Any) -> list[str]:
    """이 기록이 대상인 규칙(켜진 규칙만) — measure 의 대상 수(분모)."""
    meta = rec["meta"]
    src = str(meta.get("source"))
    rw = meta.get("rewrite")
    applied = isinstance(rw, Mapping) and rw.get("applied") is True
    form = (meta.get("task") or {}).get("form")
    out = []
    if src in (p.excluded_tasks or {}):
        out.append("excluded_task")
    if p.drop_foreign_script and applied:
        out.append("foreign_script")
    if p.drop_span_answer_not_in_rationale and applied and form in SPAN_FORMS:
        out.append("span_answer_not_in_rationale")
    if src in (p.addenda_question_sources or []):
        out.append("addenda_question")
    return out


def hits(rec: Mapping[str, Any], p: Any) -> list[str]:
    """이 기록이 걸리는 규칙 전부(순서 = REASONS) — 거름 사유는 첫째 하나, measure hits 는 전부를 셈."""
    out = []
    for k in subjects(rec, p):
        if k == "excluded_task":
            hit = rec.get("task_name") in (
                p.excluded_tasks.get(str(rec["meta"].get("source"))) or []
            )
        elif k == "foreign_script":
            qa = rec["meta"].get("qa")
            gold = qa.get("answer") if isinstance(qa, Mapping) else None
            hit = foreign_script(_user(rec), _assistant(rec), gold if isinstance(gold, str) else "")
        elif k == "span_answer_not_in_rationale":
            hit = not span_answer_in_rationale(_assistant(rec))
        else:
            hit = addenda_question(_first_user(rec))
        if hit:
            out.append(k)
    return out


def reason(rec: Mapping[str, Any], p: Any) -> str | None:
    h = hits(rec, p)
    return h[0] if h else None


def params_view(p: Any) -> dict[str, Any]:
    return {
        "excluded_tasks": {k: sorted(v) for k, v in sorted((p.excluded_tasks or {}).items())},
        "drop_foreign_script": bool(p.drop_foreign_script),
        "drop_span_answer_not_in_rationale": bool(p.drop_span_answer_not_in_rationale),
        "addenda_question_sources": sorted(p.addenda_question_sources or []),
    }


class Tally:
    """measure mix.sft_filters 의 셈 — 대상(분모)·적중(앞 사유와 겹침 포함)·빠짐(사유 하나)."""

    def __init__(self) -> None:
        self.subject: dict[str, int] = dict.fromkeys(REASONS, 0)
        self.hit: dict[str, int] = dict.fromkeys(REASONS, 0)
        #: 설정에 적은 (원천, 과제)·원천이 입력에서 본 기록 수 — 0 이면 오타(시작 전 거부, 표본 실행은 measure 로만)
        self.seen_task: dict[tuple[str, str], int] = {}
        self.seen_source: dict[str, int] = {}

    def note(self, rec: Mapping[str, Any], p: Any) -> None:
        src = str(rec["meta"].get("source"))
        for k in subjects(rec, p):
            self.subject[k] += 1
        for k in hits(rec, p):
            self.hit[k] += 1
        tn = rec.get("task_name")
        if src in (p.excluded_tasks or {}) and tn in p.excluded_tasks[src]:
            self.seen_task[(src, str(tn))] = self.seen_task.get((src, str(tn)), 0) + 1
        if src in (p.addenda_question_sources or []):
            self.seen_source[src] = self.seen_source.get(src, 0) + 1

    def unmatched(self, p: Any) -> dict[str, list[str]]:
        """설정에 적었는데 입력에 한 건도 없는 과제(원천/과제)·원천."""
        return {
            "excluded_tasks": sorted(
                f"{s}/{t}"
                for s, ts in (p.excluded_tasks or {}).items()
                for t in ts
                if not self.seen_task.get((s, t))
            ),
            "addenda_question_sources": sorted(
                s for s in (p.addenda_question_sources or []) if not self.seen_source.get(s)
            ),
        }


def measure(
    p: Any,
    tally: Tally,
    dropped: Mapping[str, int],
    by_source_task: Mapping[str, Mapping[str, Mapping[str, int]]],
) -> dict[str, Any]:
    """measure mix.sft_filters. 꺼진 규칙의 대상·적중은 null(재지 않음 — 0 이 아님), 빠짐은 장부와 같은 0."""
    on = {
        "excluded_task": bool(p.excluded_tasks),
        "foreign_script": bool(p.drop_foreign_script),
        "span_answer_not_in_rationale": bool(p.drop_span_answer_not_in_rationale),
        "addenda_question": bool(p.addenda_question_sources),
    }
    return {
        "rule": RULE,
        "applied": enabled(p),
        "params": params_view(p),
        "subject": {k: (tally.subject[k] if on[k] else None) for k in REASONS},
        "hits": {k: (tally.hit[k] if on[k] else None) for k in REASONS},
        "dropped": {k: int(dropped.get(k, 0)) for k in REASONS},
        "dropped_by_source_task": {
            k: {
                s: dict(sorted(t.items())) for s, t in sorted((by_source_task.get(k) or {}).items())
            }
            for k in REASONS
        },
        "unmatched": tally.unmatched(p),
    }


def by_source_task(
    rows: Iterable[tuple[str | None, str, str]],
) -> dict[str, dict[str, dict[str, int]]]:
    """(사유, 원천, 과제) 줄 → {사유: {원천: {과제: n}}} — 이 규칙 넷의 사유만."""
    out: dict[str, dict[str, dict[str, int]]] = {}
    for why, src, task in rows:
        if why not in REASONS:
            continue
        t = out.setdefault(why, {}).setdefault(src, {})
        t[task] = t.get(task, 0) + 1
    return out
