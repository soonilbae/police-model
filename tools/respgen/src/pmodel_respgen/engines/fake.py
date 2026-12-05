# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 계약 상수 모듈 별칭 K
"""가짜 엔진 — 시험·배선 점검용, 결정적, 표준 라이브러리만(docs/tools/respgen.md §13 R1 — pdf2md 가짜 엔진 선례).

프롬프트(rw-1)의 [정답] 줄을 읽어 「근거 한 문장 + 정답 줄」을 낸다(정답을 프롬프트 밖에서 받지 않음 — 실모델과 같은 재료).
산출의 engine.name = "fake" 라 실엔진 산출과 언제나 갈린다.

고장 손잡이(파라미터 밖 — 그래서 판 문자열에 붙여 derivation_key 가 갈림):
  PMODEL_RESPGEN_FAKE_FAULT = JSON {"<기록 id>": "<꼴>", …, "*kill_after": <n>}
    꼴: no_line(답 줄 없음) · wrong(틀린 답) · long(근거 넷 문장) · english(영어 근거) · think(닫힌 생각 구간 남김 — 지운 뒤 통과)
        · think_open(닫히지 않은 생각 구간 — 지우면 답 줄도 사라짐) · truncated(출력 상한에서 잘림) · trailing(답 줄 뒤에 글)
        · blank_left(근거에 빈칸 표지 「＿＿」를 남김) · no_answer_in_evidence(근거에 답 글이 없음) · empty_evidence(근거 없이 답 줄만)
    *max_model_len = n 이면 가짜 문맥 상한(기본 FAKE_MAX_MODEL_LEN — 가짜 토큰 = 글자). 렌더한 프롬프트 글자 수 + 출력 상한이 n 을 넘는
        기록은 엔진에 가기 전에 prompt_too_long(규칙 rw-ctx-1). 이 손잡이는 출력 글을 바꾸지 않지만 빠지는 기록이 달라지므로 판 문자열에 붙인다.
    *kill_after = n 번째 generate 호출이 끝난 뒤 프로세스를 SIGKILL 로 죽임(샤드 단위 재개 시험 — v1 16.6 GPU-h 사고)
    *seed_echo = true 이면 판 5 qgen 재풀이(generate_ids_seeded)의 생각 칸 끝에 「seed=<받은 씨앗>」 한 칸을 더함(엔진이 실제로 받은 표집
        씨앗이 산출 바이트에 드러나게 — 엔진 수 1 대 4 시험 §35.21). 출력을 바꾸므로 판 문자열에 붙인다.

판 3(selfrw·selfgen — generate_ids): 가짜 토큰 = 글자(렌더 글의 코드포인트 목록), BOS 접두 없음. 출력 상한 = 띄울 때 준 max_new(글자 — 넘으면
잘라서 truncated). 프롬프트 꼴로 갈림 — srw-prompt-1 답 줄 꼴([정답] 줄을 읽어 「풀이 두 줄 + 답: <정답>」) · 자유 글 꼴([참고 답] 을 그대로
옮긴 「다시 쓴 답이다.」 + 참고 답) · 그 밖(자기 생성 — 사용자 글 길이를 적은 한 문장). 고장 손잡이(같은 환경 변수, 기록 id 로):
    no_line · wrong · think(내용 있는 생각 칸) · think_empty(빈 생각 칸 — 지운 뒤 통과) · think_tag(글 안 <think>내용</think>) · truncated · empty
    · drop_number(자유 글의 숫자를 지움) · english · trailing(답 줄 뒤 글) · new_article(근거에 없는 제99조) · long(아주 긴 글 — seq_over)
    · 판 4: hidden_cite(「제공된 근거 자료를 살펴보면」) · passage_cite(「위 지문에 따르면」) · below_material(「아래 자료를 보면」) — srw-cite-1
판 4 보강(selfrw 모드 rejection — §26): 프롬프트가 사용자 턴 그대로라 가짜 엔진은 정답을 모른다(실모델과 같은 재료 — 정답을 프롬프트 밖에서 받지 않음).
    손잡이가 없으면 자기 생성 꼴 한 문장(답 줄 없음 → no_answer_line). 손잡이 `answer=<답 글>[|<꼴>]` 이면 「풀이 두 줄 + 답: <답 글>」(맞는지 틀리는지는
    시험이 준 답 글로 정함) — 꼴: trailing · english · hidden_cite · passage_cite · below_material(풀이 끝 한 줄) · think · think_empty · think_tag · empty · long · truncated
판 4 보강 2(§28 — 교사 모드): `generate_ids_n(items, n, temperature)`(srj-2) — 손잡이 값이 JSON 목록이면 표본 j 가 그 j 번째(목록보다 길면 마지막) 값,
    글자 하나면 모든 표본이 같은 값. 학생 토크나이저 가짜 `FakeStudent` = 토큰 = UTF-8 바이트(가짜 교사의 글자 셈과 일부러 다름 — seq_over·len_tokens 가
    학생 규칙으로 세는지 시험이 가름). 손잡이 PMODEL_RESPGEN_FAKE_STUDENT=1 이면 실엔진(vllm·openai_http) 교사 run 도 학생 토크나이저를 이 가짜로(시험 전용 —
    엔진 판 사전에 student 칸이 붙어 derivation_key 가 갈림).
판 4 보강 3(§32 — 모드 rejection_rewrite): 한 기록이 1차(사용자 턴 그대로)·2차(srw-prompt-2 — [정답]·[참고 답] 칸)를 모두 지나므로 손잡이 앞에
    `first:` 를 붙이면 그 손잡이는 1차 프롬프트에만 걸리고 2차(재작성 프롬프트)에서는 손잡이 없음과 같다(예: `first:answer=아니오` — 1차 오답 → 2차 정답).
    `first:` 가 없는 손잡이는 지금처럼 두 차 모두에 걸림(그래서 기존 손잡이의 출력은 그대로). 잘림 꼴(truncated)은 `first:` 와 함께 걸리지 않음(잘림 표지는 손잡이 글 전체로 셈).
판 5 qanswer(R-qg3 — srt-1 생각 켬 시험): 생각 칸 꼴 손잡이 think2(칸 둘) · think_special(특수 토큰 글자 남음) · think_given(「the answer is given」) ·
    think_en(영어 생각) · think_long(긴 생각 — 새 응답 길이 상한) · think_blank(빈 줄 넷 — 다듬기). `answer=<답>|<꼴>` · `first:` 와 함께 씀. 새 이름뿐이라 기존 손잡이 출력 불변.
판 4 보강 4(R-srt — selfrw 교사 생각 켬 srt-1): 손잡이 think_unclosed(닫히지 않은 생각 칸 — Gen.think_unclosed 참, generate_ids 만). 새 이름뿐이라 기존 손잡이 출력 불변.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import signal
from collections.abc import Mapping, Sequence
from typing import Any

from .. import consts as K
from . import Gen

FAKE_VERSION = "fake-1"
FAULT_ENV = "PMODEL_RESPGEN_FAKE_FAULT"
#: 판 4 보강 2 — 학생 토크나이저 가짜(교사 모드 시험)
FAKE_STUDENT_VERSION = "fake-student-1"
FAKE_STUDENT_ENV = "PMODEL_RESPGEN_FAKE_STUDENT"
_GOLD = re.compile(r"\[정답\]\n(답:[^\n]*)")
OK_RATIONALE = "주어진 근거와 문제의 사실을 바탕으로 정답을 골랐다."
#: 가짜 문맥 상한(글자) — 실모델(Qwen3-4B 40,960 토큰)과 같은 수를 기본으로(시험 fixture 는 넘지 않음)
FAKE_MAX_MODEL_LEN = 40960


def _faults() -> dict[str, Any]:
    raw = os.environ.get(FAULT_ENV, "").strip()
    if not raw:
        return {}
    v = json.loads(raw)
    if not isinstance(v, dict):
        raise ValueError(f"{FAULT_ENV} 는 JSON 객체여야 합니다")
    return v


def _wrong(line: str) -> str:
    """정답 줄을 틀린 답으로 — 한 글자 보기 문자면 다음 글자, 그 밖은 앞에 「아님」을 붙임."""
    ans = line.split(":", 1)[1].strip()
    if len(ans) == 1 and "A" <= ans <= "Y":
        return f"답: {chr(ord(ans) + 1)}"
    return f"답: 아님 {ans}"


_SRW_ANSWER = re.compile(r"\[정답\]\n([^\n]*)")
_SRW_REF = re.compile(r"\[참고 답\]\n(.*)\Z", re.S)
_USER_BODY = re.compile(r"<\|user\|>\n(.*?)\n<\|assistant\|>", re.S)
#: 판 4 숨은 근거 인용 고장(srw-cite-1 시험) — 답 줄 기록은 풀이 끝에, 자유 글은 글 끝에 한 줄 더함
_CITE_FAULTS = {
    "hidden_cite": "제공된 근거 자료를 살펴보면 조건이 맞다.",  # 꼴 label — 언제나 숨은 글
    "passage_cite": "위 지문에 따르면 그렇다.",  # 꼴 passage — 근거 종류 turn 이면 통과
    "below_material": "아래 자료를 보면 그렇다.",  # 꼴 label — 사용자 턴에 「아래 자료」가 있으면 통과
}


_QG_MARK = re.compile(r"\[QG:(plan|gen|solve)\]")
#: 판 2 qg-think-2 — 생각 끔 렌더의 가짜 표지(실엔진은 선언의 끄는 틀 인자로 렌더)
THINK_OFF_MARK = "<|think_off|>"
_QG_INFO = re.compile(r"^([^:\n]+): (.*)$", re.M)
#: 계획 프롬프트 [코드 후보] 한 항목 — 값·문장이 여러 줄일 수 있음(호 목록 후보 · 줄바꿈 낀 문장): 항목 경계는 다음 「<번호>. 종류=」 줄 머리
_QG_CAND = re.compile(r"\A(\d+)\. 종류=(\S+) 구간=(\d+)-(\d+) 값=「(.*?)」 문장=「(.*)」\Z", re.S)
_QG_CAND_BLOCK = re.compile(r"\[코드 후보\]\n(.*?)\n\[/코드 후보\]", re.S)
_QG_CAND_SPLIT = re.compile(r"\n(?=\d+\. 종류=\S+ 구간=\d+-\d+ 값=「)")


def _qg_cands(prompt: str) -> list[re.Match[str]]:
    """계획 프롬프트의 [코드 후보] 블록 → 항목별 일치(여러 줄 값 포함 — 블록 밖 원문 글은 보지 않음)."""
    blk = _QG_CAND_BLOCK.search(prompt)
    if not blk:
        return []
    out = []
    for part in _QG_CAND_SPLIT.split(blk.group(1)):
        m = _QG_CAND.match(part)
        if m:
            out.append(m)
    return out


_QG_KIND = {"number": "number", "boundary_pair": "number", "value_set": "number", "subject": "subject",
            "definition": "definition", "list": "list", "conclusion": "holding"}  # fmt: skip


def _qg_fault(faults: Mapping[str, Any], rid: str) -> Any:
    import fnmatch  # noqa: PLC0415

    if rid in faults:
        return faults[rid]
    for k in sorted(faults):
        if "*" in k and not k.startswith("*") and fnmatch.fnmatchcase(rid, k):
            return faults[k]
    return None


def _qg_text(prompt: str, fm: Any) -> str:
    """판 5 qgen 가짜 보이는 글(결정적) — 계획: 후보마다 사실 하나(scope = 후보 앞(없으면 뒤) 두 어절 · modality = 문장의 양태어) ·
    생성: [작성 정보] 의 이름·조문·범위·앵커로 질문(진술) 한 문장 · 재풀이: 답 꼴의 첫 값 + 원문 첫 문장 인용."""
    kind = _QG_MARK.search(prompt).group(1)  # type: ignore[union-attr]
    if fm == "bad_json":
        return "출력을 만들지 못했다"
    if kind == "plan":
        if fm == "no_facts":
            return json.dumps({"facts": []}, ensure_ascii=False)
        facts = []
        for m in _qg_cands(prompt):
            n, ck, span, sent = int(m.group(1)), m.group(2), m.group(5), m.group(6)
            i = sent.find(span)
            before = sent[:i].split() if i >= 0 else []
            rest = sent[i + len(span) :] if i >= 0 else ""
            after = (
                rest[len(rest) - len(rest.lstrip()) :].split()
                if rest[:1].isspace()
                else rest.split()[1:]
            )
            scope = " ".join(before[-2:]) if len(before) >= 2 else " ".join(after[:2])
            modality = next((w for w in ("하여야", "할 수 있다", "아니 된다") if w in sent), "")
            facts.append({"cand": n, "kind": _QG_KIND.get(ck, "number"), "scope": scope, "modality": modality,
                          "k_point": "기준 값을 구별한다", "a_point": scope})  # fmt: skip
        return json.dumps({"facts": facts}, ensure_ascii=False)
    info = {k.strip(): v.strip() for k, v in _QG_INFO.findall(prompt)}
    if kind == "solve":
        hint = info.get("답 꼴", "")
        ans = (
            "A"
            if "보기 글자" in hint
            else "O,X"
            if "두 진술" in hint
            else "O"
            if "O 또는 X" in hint
            else "참"
            if "참 또는" in hint
            else "모름"
        )
        body = prompt.split("[원문]\n", 1)[-1]
        first = next(
            (ln.strip() for ln in body.split("\n") if ln.strip() and not ln.startswith(("#", "["))),
            "",
        )
        return json.dumps({"answer": ans, "quote": first}, ensure_ascii=False)

    def val(k: str) -> str:
        v = next((x for kk, x in info.items() if kk.startswith(k)), "")
        return "" if v == "(없음)" else v

    title, article, scope, modality = val("법령·문서 이름"), val("조문"), val("범위"), val("양태어")
    answer, anchor, keyword, a_point = (
        val("정답"),
        val("앵커 구절"),
        val("핵심어"),
        val("판단을 가르는 사실"),
    )
    form = val("꼴")
    head = (
        f"「{title}」 {article}에서 " if title and article else f"「{title}」에서 " if title else ""
    )
    sc = "" if fm == "omit_scope" else scope
    # 판 3(§35.32 ③) — 지시문의 「출처 표지(그대로 넣을 것)」 칸을 질문 머리에 넣음(손잡이 no_mark 면 넣지 않음 · 판 1·판 2 지시문에는 칸이 없어 그대로)
    mark = val("출처 표지(그대로 넣을 것)")
    if mark and fm != "no_mark":
        head = f"{mark}에 따르면 {head}"
    if fm == "deixis":
        head = "동법에 따르면 "
    if form in ("tf_fix", "ox_k", "ox_pair"):
        tail = f" 기준에 따라 {modality} 한다." if modality else "에 해당한다."
        if fm == "modality":
            tail = " 기준에 따라 할 수 있다."
        return json.dumps(
            {"statement": f"{head}{sc} {anchor}{tail}".replace("  ", " ")}, ensure_ascii=False
        )
    mid = f"{keyword}에 대해 " if keyword else ""
    if fm == "modality":
        mid += "할 수 있는 "
    if fm == "answer_leak":
        mid += f"{answer}과 관련하여 "
    q = f"{head}{sc} {mid}정한 것은 무엇입니까?".replace("  ", " ")
    if fm == "empty":
        q = ""
    if form in ("mcq4_p", "mcq4_a"):
        correct = f"{scope}에 관하여 원문이 정한 기준을 따른다."
        wrong = [
            f"{scope}에 관하여 다른 기관이 정한다.",
            f"{scope}에 관하여 기준을 두지 않는다.",
            f"{scope}에 관하여 기한을 두지 않는다.",
        ]
        if fm == "order_dep":
            wrong[2] = "모두 옳다."
        d: dict[str, Any] = {
            "question": f"{head}{sc}에 관한 설명으로 옳은 것은?",
            "correct": correct,
            "wrong": wrong,
        }
        if form == "mcq4_a":
            d = {"scene": f"경찰관 A 는 {a_point} 상황을 확인하였다.", **d}
        return json.dumps(d, ensure_ascii=False)
    if form == "ox_a":
        return json.dumps({"scene": f"경찰관 A 는 {a_point} 상황을 확인하였다.",
                           "statement_true": f"{head}{sc}에 관하여 원문이 정한 기준을 따른다.",
                           "statement_false": f"{head}{sc}에 관하여 기준을 따르지 않아도 된다."}, ensure_ascii=False)  # fmt: skip
    if fm == "think_leak":
        return "<think>먼저 살핀다.</think>" + json.dumps({"question": q}, ensure_ascii=False)
    return json.dumps({"question": q}, ensure_ascii=False)


#: 판 5 qanswer(R-qg3 — srt-1 생각 칸 꼴 시험): 손잡이 이름 → 엔진이 떼어 낸 생각 칸 목록(보이는 글은 다른 손잡이와 같은 규칙)
_SRT_THINK: dict[str, tuple[str, ...]] = {
    "think2": ("thought\n먼저 문제를 살핀다.", "thought\n다시 살핀다."),  # 생각 칸 둘 → think_leak
    "think_special": (
        "thought\n먼저 <|channel> 문제를 살핀다.",
    ),  # 특수 토큰 글자 남음 → think_leak
    "think_given": (
        "thought\n문제의 조건을 살핀다. the answer is given as C.",
    ),  # 숨은 정답 단서(V3 영어 꼴) → cites_hidden_context
    "think_en": (
        "thought\nFirst I check every condition of the problem and then I follow the stated facts carefully.",
    ),  # 영어 생각 → lang
    "think_long": (
        "thought\n" + "생각을 길게 이어 쓴다. " * 120,
    ),  # 새 응답 학생 토큰 > SRT_RESPONSE_MAX_V1 → too_long
    "think_blank": ("thought\n먼저 살핀다.\n\n\n\n\n다음을 본다.",),  # 빈 줄 넷 → 다듬기 ⓒ 로 둘
    # 판 4 보강 4(R-srt — srt-1 §34.3 ③): 닫히지 않은 생각 칸(Gen.think_unclosed 참 · 잘림 표지는 따로 — 칸만 안 닫힘) → too_long
    "think_unclosed": ("thought\n먼저 문제를 살피다가 끝나지 않은 생각",),
}


def _self_text(prompt: str, mode: Any) -> tuple[str, tuple[str, ...] | None]:
    """판 3 가짜 출력(결정적) → (글, 생각 칸 목록 | None)."""
    think: tuple[str, ...] | None = None
    solve: str | None = None
    users = _USER_BODY.findall(prompt)
    body_in = (
        users[-1] if users else prompt
    )  # 렌더한 프롬프트에서 마지막 사용자 글만(틀 머리·꼬리를 읽지 않음)
    a = _SRW_ANSWER.search(body_in)
    r = _SRW_REF.search(body_in)
    if isinstance(mode, str) and mode.startswith(
        "first:"
    ):  # 판 4 보강 3 — 1차 프롬프트에만(위 머리말)
        mode = mode[len("first:") :] if a is None and r is None else None
    if isinstance(mode, str) and mode.startswith(
        "answer="
    ):  # 판 4 보강 — rejection 시험 손잡이(위 머리말)
        solve, _bar, rest = mode[len("answer=") :].partition("|")
        mode = rest or None
    if mode == "think":
        think = ("thought\n먼저 문제를 살핀다.",)
    elif mode == "think_empty":
        think = ("thought\n",)
    elif (
        isinstance(mode, str) and mode in _SRT_THINK
    ):  # 판 5 qanswer(R-qg3 — srt-1 시험 꼴, 머리말)
        think = _SRT_THINK[mode]
    if solve is not None:  # 거부 표집 — 정답 없이 푼 꼴(답 글은 손잡이가 줌)
        body = "1단계: 문제의 조건을 차례로 살핀다.\n2단계: 문제에 주어진 사실을 그대로 따른다."
        if mode == "english":
            body = "Step one checks the conditions.\nStep two follows the given facts."
        if mode in _CITE_FAULTS:
            body += "\n" + _CITE_FAULTS[mode]
        text = f"{body}\n답: {solve}"
        if mode == "trailing":
            text += "\n덧붙여 설명한다."
    elif a is not None:  # 자기 재작성 — 답 줄 기록
        ans = a.group(1).strip()
        # 판 4: 「참고 풀이」를 글에 쓰면 srw-cite-1 에 걸리므로 정상 출력은 숨은 글을 가리키지 않음(실모델에 바라는 꼴)
        body = "1단계: 문제의 조건을 차례로 살핀다.\n2단계: 문제에 주어진 사실을 그대로 따른다."
        if mode == "wrong":
            ans = _wrong(f"답: {ans}").split(":", 1)[1].strip()
        if mode == "english":
            body = "Step one checks the conditions.\nStep two follows the given facts."
        if mode == "new_article":
            body += "\n가상법 제99조도 함께 본다."
        if mode in _CITE_FAULTS:
            body += "\n" + _CITE_FAULTS[mode]
        text = body if mode == "no_line" else f"{body}\n답: {ans}"
        if mode == "trailing":
            text += "\n덧붙여 설명한다."
    elif r is not None:  # 자기 재작성 — 자유 글 기록(참고 답을 옮김)
        ref = r.group(1).rstrip()
        if mode == "drop_number":
            ref = re.sub(r"\d", "", ref)
        text = f"다시 쓴 답이다.\n{ref}"
        if mode == "english":
            text = "This is a rewritten answer without the original facts."
        if mode == "new_article":
            text += "\n가상법 제99조도 함께 본다."
        if mode in _CITE_FAULTS:
            text += "\n" + _CITE_FAULTS[mode]
    else:  # 자기 생성
        text = f"자기 생성 응답이다. 질문 글은 {len(body_in)} 글자이다."
    if mode == "think_tag":
        text = f"<think>먼저 살핀다.</think>\n{text}"
    if mode == "empty":
        text = "  \n"
    if mode == "long":
        text = text + "\n" + "긴 풀이를 이어 쓴다. " * 200
    return text, think


class FakeEngine:
    name = "fake"

    def __init__(
        self,
        *,
        batch: int,
        seed: int,
        max_new: int | None = None,
        max_model_len: int | None = None,
        serve: Mapping[str, Any] | None = None,
    ) -> None:
        self.batch, self.seed = batch, seed
        #: §35.33 ② qgen 서빙 손잡이(받기만 — 가짜는 결정적이라 출력이 바뀌지 않음) · 덩이 시작 캐시 비움 횟수(measure respgen.qgen.timing.prefix_resets)
        self.serve = dict(serve) if serve else None
        self.prefix_resets = 0
        self.max_new = K.RW_MAX_NEW_V1 if max_new is None else int(max_new)
        #: RG-ctx(D2-0960) — 파라미터 engine_max_model_len(실엔진의 vllm.LLM max_model_len 자리). 주면 손잡이 *max_model_len(가짜 「모델 config」 값)보다 앞섬
        self._ctx = None if max_model_len is None else int(max_model_len)
        self._faults = _faults()
        self._calls = 0

    def versions(self) -> dict[str, str]:
        v = FAKE_VERSION
        shaping = {
            k: x
            for k, x in self._faults.items()
            if not k.startswith("*") or k in ("*max_model_len", "*seed_echo")
        }  # *kill_after 는 출력을 바꾸지 않음(재개 시험이 같은 키로 이어 받게)
        if shaping:
            blob = json.dumps(shaping, sort_keys=True, ensure_ascii=False)
            v += "+fault:" + hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]
        return {"fake": v}

    def info(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "version": self.versions()["fake"],
            "batch": self.batch,
            "max_new_tokens": self.max_new,
            "batch_invariant": True,  # 결정적 — 배치 구성과 무관
        }

    def render(self, messages: Sequence[Mapping[str, str]]) -> str:
        body = "".join(f"<|{m['role']}|>\n{m['content']}\n" for m in messages)
        return body + "<|assistant|>\n<think>\n\n</think>\n\n"

    def count_tokens(self, text: str) -> int:
        return len(text)  # 가짜 토큰 = 글자

    def count_many(self, texts: Sequence[str]) -> list[int]:
        return [self.count_tokens(t) for t in texts]

    def count_prompts(self, prompts: Sequence[str]) -> list[int]:
        return [self.count_tokens(t) for t in prompts]

    def max_model_len(self) -> int:
        if self._ctx is not None:
            return self._ctx
        return int(self._faults.get("*max_model_len", FAKE_MAX_MODEL_LEN))

    def generate(self, items: Sequence[tuple[str, str]]) -> list[Gen]:
        out = []
        lim = self.max_model_len()
        for rid, prompt in items:
            # 실엔진(vLLM)과 같이 문맥 상한을 넘는 프롬프트는 배치 전체를 거부(019 사고 재현 — 도구가 미리 걸러야 함)
            if self.count_tokens(prompt) > lim:
                raise ValueError(
                    f"VLLMValidationError(가짜): maximum context length is {lim} tokens — prompt {rid} has {self.count_tokens(prompt)}"
                )
            m = _GOLD.search(prompt)
            line = m.group(1).strip() if m else "답: ?"
            mode = self._faults.get(rid)
            trunc = False
            if mode == "no_line":
                text = OK_RATIONALE
            elif mode == "wrong":
                text = f"{OK_RATIONALE}\n{_wrong(line)}"
            elif mode == "long":
                text = "첫째 문장이다. 둘째 문장이다. 셋째 문장이다. 넷째 문장이다.\n" + line
            elif mode == "english":
                text = f"The answer follows directly from the given evidence and facts.\n{line}"
            elif mode == "think":
                text = f"<think>먼저 근거를 살핀다.</think>\n{OK_RATIONALE}\n{line}"
            elif mode == "think_open":
                text = f"<think>먼저 근거를 살핀다. {OK_RATIONALE}\n{line}"
            elif mode == "truncated":
                text, trunc = f"{OK_RATIONALE}\n{line}", True
            elif mode == "trailing":
                text = f"{OK_RATIONALE}\n{line}\n덧붙여 설명한다."
            elif mode == "blank_left":
                text = f"조문은 ＿＿ 이내에 하도록 정한다.\n{line}"
            elif mode == "no_answer_in_evidence":
                text = f"조문은 일정한 기간 안에 하도록 정한다.\n{line}"
            elif mode == "empty_evidence":
                text = line
            else:
                # 근거에 답 글을 담음(빈칸 과제 근거 규칙 rw-evidence-1 을 통과하는 정상 꼴 — D2-0654 ①)
                ans = line.split(":", 1)[1].strip()
                text = f"{OK_RATIONALE} 근거의 값은 「{ans}」이다.\n{line}"
            out.append(Gen(text, self.count_tokens(text), trunc))
        self._calls += 1
        kill = self._faults.get("*kill_after")
        if isinstance(kill, int) and self._calls >= kill:
            os.kill(os.getpid(), signal.SIGKILL)
        return out

    # ── 판 3(selfrw·selfgen) ──────────────────────────────────────────────

    def render_ids(
        self, conversations: Sequence[Sequence[Mapping[str, str]]], think: bool = True
    ) -> list[list[int]]:
        if not think:  # 판 2 qg-think-2 생각 끔 재시도 — 가짜 렌더 표지(생성 쪽 _qg 가 보고 생각 칸 없이 냄). 켬은 판 1 렌더 그대로
            return [[ord(c) for c in self._render_off(m)] for m in conversations]
        return [[ord(c) for c in self.render(m)] for m in conversations]

    @staticmethod
    def _render_off(messages: Sequence[Mapping[str, str]]) -> str:
        body = "".join(f"<|{m['role']}|>\n{m['content']}\n" for m in messages)
        return body + "<|assistant|>\n" + THINK_OFF_MARK + "\n"

    def chat_lens(self, conversations: Sequence[Sequence[Mapping[str, str]]]) -> list[int]:
        return [
            len("".join(f"<|{m['role']}|>\n{m['content']}\n" for m in c)) for c in conversations
        ]

    def reset_prefix_cache(self) -> None:
        """§35.33 ③ ④ — 덩이 시작 접두 캐시 비움(가짜는 셈만). 손잡이 *prefix_reset_fail 이 참이면 실엔진의 「비우지 못함」처럼 RuntimeError."""
        if self._faults.get("*prefix_reset_fail") is True:
            raise RuntimeError(
                "vLLM 작업 프로세스 오류(op reset_prefix_cache): RuntimeError: 가짜 — 접두 캐시를 비우지 못함"
            )
        self.prefix_resets += 1

    def preemptions(self) -> int | None:
        """선점 수 — 가짜 엔진은 내지 않음(None)."""
        return None

    def generate_ids(self, items: Sequence[tuple[str, Sequence[int]]]) -> list[Gen]:
        out = []
        lim = self.max_model_len()
        for rid, ids in items:
            if (
                len(ids) > lim
            ):  # 실엔진과 같이 문맥 상한을 넘는 프롬프트는 거부(도구가 미리 걸러야 함)
                raise ValueError(
                    f"VLLMValidationError(가짜): maximum context length is {lim} tokens — prompt {rid}"
                )
            prompt = "".join(chr(i) for i in ids)
            if _QG_MARK.search(prompt):  # 판 5 qgen — 아래 _qg 머리말
                out.append(self._qg(rid, prompt))
                continue
            fm = self._faults.get(rid)
            text, think = _self_text(prompt, fm)
            trunc = fm == "truncated" or (
                isinstance(fm, str) and fm.startswith("answer=") and fm.endswith("|truncated")
            )
            if len(text) > self.max_new:
                text, trunc = text[: self.max_new], True
            # 판 4 보강 4(R-srt) — 손잡이 think_unclosed 일 때만 칸이 닫히지 않음(다른 손잡이 출력 불변)
            out.append(Gen(text, len(text), trunc, think, think is _SRT_THINK["think_unclosed"]))
        self._calls += 1
        kill = self._faults.get("*kill_after")
        if isinstance(kill, int) and self._calls >= kill:
            os.kill(os.getpid(), signal.SIGKILL)
        return out

    def generate_ids_seeded(
        self, items: Sequence[tuple[str, Sequence[int], int]], temperature: float
    ) -> list[Gen]:
        """판 5 qgen 재풀이(self_solve — 온도 temperature · 씨앗 = 문항마다) — 가짜는 씨앗·온도를 쓰지 않음(결정적 — 손잡이로 표본마다 다른 답)."""
        out = []
        lim = self.max_model_len()
        echo = self._faults.get("*seed_echo") is True
        for rid, ids, seed in items:
            if len(ids) > lim:
                raise ValueError(
                    f"VLLMValidationError(가짜): maximum context length is {lim} tokens — prompt {rid}"
                )
            g = self._qg(rid, "".join(chr(i) for i in ids))
            if echo:
                g = Gen(g.text, g.n_tokens, g.truncated, (*(g.think or ()), f"seed={seed}"))
            out.append(g)
        self._calls += 1
        kill = self._faults.get("*kill_after")
        if isinstance(kill, int) and self._calls >= kill:
            os.kill(os.getpid(), signal.SIGKILL)
        return out

    def _qg(self, rid: str, prompt: str) -> Gen:
        """판 5 qgen 가짜 출력 — 프롬프트의 기계 읽기 칸([코드 후보] 줄·[작성 정보] 줄·답 꼴 줄)에서 결정적으로 짓는다.
        손잡이(같은 환경 변수 — 열쇠 = 호출 id, 없으면 `*` 가 든 열쇠를 fnmatch 로 이름 순 첫 일치): 값이 객체면
        {"text": 보이는 글, "think": [생각 칸] | null, "truncated": bool} 그대로 · 글자면 꼴 — bad_json · empty · think_leak · omit_scope ·
        modality(질문에 「할 수 있는」) · answer_leak(질문에 정답) · deixis(「동법에 따르면」) · order_dep(4지 오답에 「모두 옳다.」) · no_facts(빈 계획)."""
        fm = _qg_fault(self._faults, rid)
        think: tuple[str, ...] | None = ("thought\n판단점을 살핀다.",)
        if THINK_OFF_MARK in prompt:  # 판 2 생각 끔 재시도 — 생각 칸 없음
            think = None
        trunc = False
        if isinstance(fm, dict):
            text = str(fm.get("text", ""))
            th = fm.get("think", list(think))
            think = None if th is None else tuple(str(x) for x in th)
            trunc = bool(fm.get("truncated"))
        else:
            text = _qg_text(prompt, fm)
        if len(text) > self.max_new:
            text, trunc = text[: self.max_new], True
        return Gen(text, len(text), trunc, think)

    def generate_ids_n(
        self, items: Sequence[tuple[str, Sequence[int]]], n: int, temperature: float
    ) -> list[list[Gen]]:
        """판 4 보강 2 srj-2 — 문항마다 n 개. 손잡이 값이 목록이면 표본 j = 그 j 번째(넘으면 마지막) — 온도는 가짜 출력에 쓰지 않음(결정적)."""
        out: list[list[Gen]] = []
        lim = self.max_model_len()
        for rid, ids in items:
            if len(ids) > lim:
                raise ValueError(
                    f"VLLMValidationError(가짜): maximum context length is {lim} tokens — prompt {rid}"
                )
            prompt = "".join(chr(i) for i in ids)
            fv = self._faults.get(rid)
            got = []
            for j in range(int(n)):
                fm = (fv[min(j, len(fv) - 1)] if fv else None) if isinstance(fv, list) else fv
                text, think = _self_text(prompt, fm)
                trunc = fm == "truncated" or (
                    isinstance(fm, str) and fm.startswith("answer=") and fm.endswith("|truncated")
                )
                if len(text) > self.max_new:
                    text, trunc = text[: self.max_new], True
                got.append(Gen(text, len(text), trunc, think))
            out.append(got)
        self._calls += 1
        kill = self._faults.get("*kill_after")
        if isinstance(kill, int) and self._calls >= kill:
            os.kill(os.getpid(), signal.SIGKILL)
        return out

    def nll(self, pairs: Sequence[tuple[str, str]]) -> list[float]:
        """가짜 음의 로그 우도 — completion 글의 sha 에서 나온 0.5~2.5 의 결정적 값(뜻 없음 — engine.name = fake 로 표시)."""
        return [
            round(0.5 + int(hashlib.sha256(c.encode("utf-8")).hexdigest()[:8], 16) % 2000 / 1000, 6)
            for _p, c in pairs
        ]

    def close(self) -> None:
        return None


class FakeStudent:
    """판 4 보강 2(§28.2) — 학생 토크나이저 가짜: 토큰 = UTF-8 바이트(가짜 교사 FakeEngine 의 글자 셈과 다름). 렌더 꼴은 FakeEngine 과 같음(생성 머리 없음)."""

    name = "fake-student"

    def version(self) -> str:
        return FAKE_STUDENT_VERSION

    def count_many(self, texts: Sequence[str]) -> list[int]:
        return [len(t.encode("utf-8")) for t in texts]

    def chat_lens(self, conversations: Sequence[Sequence[Mapping[str, str]]]) -> list[int]:
        return [
            len("".join(f"<|{m['role']}|>\n{m['content']}\n" for m in c).encode("utf-8"))
            for c in conversations
        ]

    def close(self) -> None:
        return None
