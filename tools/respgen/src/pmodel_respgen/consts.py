# SPDX-License-Identifier: Apache-2.0
"""계약 상수(docs/tools/respgen.md §5·§6·§7·§10 — 설정에 두지 않음, D2-0049). 값을 바꾸면 그 상수의 판 이름을 올린다.

판 이름은 모두 derivation_key 재료(§7 「계약 상수 판」)라 `CONST_VERSIONS` 에 모아 resolved_config 본문에 싣는다.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

# ── 대상 표 RW_SCOPE_V1(§5) ─────────────────────────────────────────────────────
SCOPE_ID = "RW_SCOPE_V1"
#: 대상 꼴(trainset meta.task.form) — 이 일곱 밖 꼴(open·summary)은 대상 밖(그대로 통과)
FORMS = ("mcq", "polarity", "span", "unanswerable", "cloze", "set", "date")

#: 과제 → {form, verifier(이름-판), args(검증기 인수 — 정답 꼴 구성은 rewrite.gold), tail(ANS_TAIL_V1 열쇠),
#: gold(정답 읽는 법), evidence(근거 ②를 정제 문서에서 찾는 과제면 "lookup")}.
#: 과제 이름 목록 = trainset 승인 산출 10개의 (task_name, form) 전수 ㉠ 2026-11-21(대상 꼴만) — docs/tools/respgen.md 「구현」 절.
#: reference_articles(판례 참조조문 — doctasks)는 승인 산출에 019 몫만 있으나 같은 이름·같은 검증기라 한 줄.
RW_SCOPE_V1: Mapping[str, Mapping[str, Any]] = {
    "article_number": {"form": "mcq", "verifier": "mcq-1", "args": {}, "tail": "general", "gold": "mcq_letter", "evidence": "lookup"},
    "mrc_choice": {"form": "mcq", "verifier": "mcq-1", "args": {}, "tail": "general", "gold": "mcq_letter", "evidence": "record"},
    "criminal_statute_qa": {"form": "mcq", "verifier": "mcq-1", "args": {}, "tail": "general", "gold": "mcq_letter", "evidence": "lookup"},
    "admin_statute_qa": {"form": "mcq", "verifier": "mcq-1", "args": {}, "tail": "general", "gold": "mcq_letter", "evidence": "lookup"},
    "mrc_boolean": {"form": "polarity", "verifier": "exact-1", "args": {"norm": "text"}, "tail": "general", "gold": "polarity", "evidence": "record"},
    "holding_polarity": {"form": "polarity", "verifier": "exact-1", "args": {"norm": "text"}, "tail": "general", "gold": "polarity", "evidence": "record"},
    "interp_polarity": {"form": "polarity", "verifier": "exact-1", "args": {"norm": "text"}, "tail": "general", "gold": "polarity", "evidence": "record"},
    "aihub_115_issue": {"form": "polarity", "verifier": "issue-1", "args": {}, "tail": "issue", "gold": "issue", "evidence": "record"},
    "aihub_115_criminal_issue": {"form": "polarity", "verifier": "issue-1", "args": {}, "tail": "issue", "gold": "issue", "evidence": "record"},
    "mrc_span": {"form": "span", "verifier": "mrc-1", "args": {}, "tail": "general", "gold": "assistant", "evidence": "record"},
    "mrc_unanswerable": {"form": "unanswerable", "verifier": "mrc-1", "args": {"unanswerable": True}, "tail": "general", "gold": "abstain", "evidence": "record"},
    "article_cloze": {"form": "cloze", "verifier": "exact-1", "args": {"norm": "number"}, "tail": "general", "gold": "assistant", "evidence": "lookup"},
    "reference_articles": {"form": "set", "verifier": "set-f1-1", "args": {"item": "article"}, "tail": "set", "gold": "assistant", "evidence": "record"},
    "disposition_labels": {"form": "set", "verifier": "set-f1-1", "args": {"item": "label"}, "tail": "set", "gold": "assistant", "evidence": "record"},
    "charge_names": {"form": "set", "verifier": "set-f1-1", "args": {"item": "charge"}, "tail": "set", "gold": "assistant", "evidence": "record"},
    "deadline_calc": {"form": "date", "verifier": "exact-1", "args": {"norm": "date"}, "tail": "date", "gold": "qa_answer", "evidence": "record"},
}  # fmt: skip

#: 검증기 판 — 승인된 trainset 검증기 묶음(trainset-verifiers d69f9a41842a, verify_version vf-3)의 sha ㉡ 2026-11-21 직접 읽음.
#: 시작 전 검사 verifier.covers_scope 가 묶음의 (이름, sha) 와 이 표, 그리고 도구 안 사본(_vendor/pmodel_verify)의 지문을 셋 다 대조한다.
VERIFY_VERSION_V1 = "vf-3"
VERIFIERS_V1: Mapping[str, str] = {
    "exact-1": "461f05f45fc7e09969e74d9b145e7c1957f7f1df94316b7bdc433c32218ff9e0",
    "issue-1": "e36347625b2a14ffb44f7b1d0b3754d8edf812094d3774edc57940edf926cbd9",
    "mcq-1": "ab05a95d602e7408bfd788b4370368d050cf811303b2ade1670aa49661c4f492",
    "mrc-1": "f947f84ec5fb5779a23e351f18c8b4265c38dfc8639b9c59b1f29a04a40491a6",
    "set-f1-1": "095c13697e3ad73367309abb02aac0caaf33e9496925cb69bdd3298cafd7fe82",
}

# ── 답 꼴 지시 꼬리 ANS_TAIL_V1(§5 — trainset 상수의 사본; 같은 글인지는 계약 시험이 대조) ─────────
ANS_TAIL_ID = "ANS_TAIL_V1"
ANS_TAIL_V1: Mapping[str, str] = {
    # 정본 trainset doctasks.RL_TAIL — eval render-7 의 ans-inst-1 도 이 글(eval V1 회차가 사본을 둠)
    "general": "\n\n마지막 줄에 「답: …」 꼴로 답을 적으십시오.",
    # 정본 trainset qatasks.SET_RL_TAIL
    "set": "\n\n마지막 줄에 「답: <항목>, <항목>, …」 꼴로 적으십시오.",
    # 정본 trainset qatasks.ISSUE_RL_TAIL
    "issue": "\n\n마지막 줄에 「답: 판단: 긍정|부정 / 참조조문: <법령 이름 제N조>, …」 꼴로 적으십시오.",
    # 정본 trainset calctasks.RL_TAIL
    "date": "\n\n마지막 줄에 「답: YYYY-MM-DD」 꼴로 날짜를 적으십시오.",
}

# ── 사용자 턴 규칙 rw-user-1 · 재작성 프롬프트 rw-1(§6 ①②) ─────────────────────────────
USER_RULE_ID = "rw-user-1"
PROMPT_ID = "rw-1"
PROMPT_RW1_HEAD = (
    "주어진 정답과 근거만으로 1~3문장의 짧은 근거를 쓰고 마지막 줄에 「답: <정답>」을 그대로 적으세요. "
    "근거에 없는 조문·판례를 새로 들지 마세요."
)
PROMPT_RW1_TMPL = "{head}\n\n[문제]\n{user}\n\n[정답]\n{answer}\n\n[근거]\n{evidence}"
#: 근거 ① 가운데 「사용자 턴 안 지문」을 가리키는 글(지문을 두 번 싣지 않음)
EVIDENCE_IN_TURN = "위 문제에 주어진 글."
#: 근거 ③ — 근거가 없을 때
EVIDENCE_NONE = "근거 없음 — 문제 안의 사실로만 쓰세요."
#: 근거 ② 조 글의 머리 꼴
EVIDENCE_ARTICLE_TMPL = "「{law}」 {heading}\n{body}"

# ── 생성·채택 상한(§6 ③④) ────────────────────────────────────────────────────
RW_MAX_NEW_V1 = 384  # 출력 상한(토큰)
RW_MAX_SENTENCES_V1 = 3  # 답 줄 앞 근거 문장 수 상한
RW_MIN_HANGUL_V1 = 0.5  # 답 줄 밖 글의 한글 글자 몫 하한(글자 = 유니코드 문자 범주 L)
LOW_PASS_FLAG_V1 = 0.5  # 과제 통과율이 이 값 미만이면 보고 표에 표시만(§7)
GPU_MEM_MARGIN_V1 = 1.3  # env.gpu — 장당 메모리 ≥ bf16 크기 × 이 값(§8)
GAP_SAMPLE_V1 = 2000  # 분포 격차 고정 표본 크기(§10)

#: 채택 사유(처음 걸린 하나 — §6 ④ 순서). option_markers 는 사용자 턴 규칙 단계(§6 ①)의 실패.
#: gold_unverifiable(R1 이 더함 — 계약 질문으로 보고): 대상 기록인데 원 정답이 그 과제의 검증기에서 자기 자신과도 맞지 않아
#: (예: 019 참조조문 「산업재해보상보험법 시행령 61조」처럼 「제」 없는 조 표기 — set-f1-1 이 읽지 못함) 「정답 일치」를 잴 수 없는 기록.
#: 생성 전에 빠지고(모델을 부르지 않음) 장부에 사유를 남긴다 — 데이터 실패를 격리하고 세는 쪽(시작 전 거부로 원천 run 전체를 세우지 않음).
#: prompt_too_long(D2-0654 회차 — 규칙 rw-ctx-1): 렌더한 재작성 프롬프트의 토큰 수 + 출력 상한이 모델 문맥 상한(max_model_len)을 넘음 —
#: 엔진에 보내기 전에 빼고 셈(019 판결문 지문이 4만 토큰을 넘어 run 전체가 죽은 사고 — 데이터 실패를 격리).
#: evidence_unsupported(D2-0654 ① — 규칙 rw-evidence-1): 빈칸 과제(article_cloze)의 근거에 빈칸 표지가 남았거나 근거에 답 글이 없음.
#: 맨 끝에 둠 — 앞 사유들의 셈을 바꾸지 않고, 정답 일치·길이·언어를 통과한 기록만 이 사유로 간다.
DROP_REASONS = (
    "option_markers",
    "gold_unverifiable",
    "prompt_too_long",
    "no_answer_line",
    "answer_mismatch",
    "too_long",
    "lang",
    "evidence_unsupported",
)

# ── D2-0654 ③ 원 응답 유지 과제 rw-keep-1 ─────────────────────────────────────
#: 이 과제들은 모델로 다시 쓰지 않는다 — 원 응답(단계별 계산)을 그대로 두고 마지막 줄만 정답의 정규 꼴 「답: …」로 맞춘다
#: (마지막 줄이 답 줄이면 바꾸고, 아니면 덧붙임). 사용자 턴 규칙(rw-user-1)·정답 확인(1b)·검증기 대조는 그대로.
#: 길이(문장 수)·언어 규칙은 쓰지 않음(원 응답은 생산자가 결정적으로 지은 글 — 모델 출력이 아님). meta.rewrite.applied = true
#: (꼴 충족 — mix 의 response_form 검사가 받음), prompt_ref = KEEP_ID, model·engine = null(모델이 쓰지 않았음).
KEEP_ID = "rw-keep-1"
KEEP_TASKS_V1 = ("deadline_calc",)

# ── D2-0654 ① 근거 뒷받침 규칙 rw-evidence-1 ───────────────────────────────────
#: 이 과제들의 새 응답은 근거(마지막 「답:」 줄 앞 글)에 ㉮ 빈칸 표지가 없고 ㉯ 답 글(정규화 — NFKC·공백 없앰·숫자 사이 쉼표 없앰)이
#: 들어 있어야 함. 어기면 evidence_unsupported(원 응답으로 되채우지 않음). 생성 직후 채택과 종료 검사가 같은 함수(rewrite.evidence_supported).
EVIDENCE_RULE_ID = "rw-evidence-1"
EVIDENCE_RULE_TASKS = ("article_cloze",)
#: 빈칸 표지 — 원 문항의 빈칸 꼴(trainset doctasks.BLANK 「＿＿」)과 모델이 흔히 바꿔 쓰는 꼴(밑줄 둘 이상·「＿」 하나)
BLANK_MARK_RE = r"＿|_{2,}"

# ── 문맥 상한 규칙 rw-ctx-1 ──────────────────────────────────────────────────
#: 렌더한 프롬프트(재작성 모델의 채팅 틀 — 엔진 render 와 같은 글)의 토큰 수 + RW_MAX_NEW_V1 > 엔진의 max_model_len 이면
#: prompt_too_long. 토큰 셈은 엔진 토크나이저(특수 토큰 붙이는 기본값 — vLLM 이 글 프롬프트를 토큰으로 바꾸는 방식과 같음).
CTX_RULE_ID = "rw-ctx-1"

#: 정답 확인 규칙(§6 1b 〔D2-0588 ③〕 — R1b): 항목 목록 정답(꼴 set 세 과제 · issue-1 의 참조조문 부분)에 열쇠를 못 내는 조각이
#: 하나라도 있으면 gold_unverifiable(빼고 셈). 조각 읽기 함수 = pmodel-verify gold_items(vf-4 사본 — 규칙 이름은 그 모듈의 RULE_ID).
GOLD_ITEMS_ID = "gold-items-1"
GOLD_ITEMS_TASKS = (
    "reference_articles",
    "disposition_labels",
    "charge_names",
    "aihub_115_issue",
    "aihub_115_criminal_issue",
)

#: derivation_key 재료 — 계약 상수 판(§7 「정체」)
CONST_VERSIONS: Mapping[str, Any] = {
    "scope": SCOPE_ID,
    "prompt": PROMPT_ID,
    "user_rule": USER_RULE_ID,
    "ans_tail": ANS_TAIL_ID,
    "max_new_tokens": RW_MAX_NEW_V1,
    "max_sentences": RW_MAX_SENTENCES_V1,
    "min_hangul": RW_MIN_HANGUL_V1,
    "verify_version": VERIFY_VERSION_V1,
    "gold_items": GOLD_ITEMS_ID,
    "keep": KEEP_ID,
    "keep_tasks": list(KEEP_TASKS_V1),
    "evidence_rule": EVIDENCE_RULE_ID,
    "ctx_rule": CTX_RULE_ID,
}

# 표 자기 일관성 — gold-items-1 대상 과제 = 집합·쟁점 검증기를 쓰는 대상 표 과제
assert set(GOLD_ITEMS_TASKS) == {
    t for t, v in RW_SCOPE_V1.items() if v["verifier"] in ("set-f1-1", "issue-1")
}

# 표 자기 일관성 — 원 응답 유지·근거 규칙 과제는 대상 표 안
assert set(KEEP_TASKS_V1) <= set(RW_SCOPE_V1) and set(EVIDENCE_RULE_TASKS) <= set(RW_SCOPE_V1)
assert not set(KEEP_TASKS_V1) & set(EVIDENCE_RULE_TASKS)


# ════════════════════ 판 3 — 명령 selfrw(§22) · selfgen(§21·§22.8) ════════════════════
# 아래 상수는 rewrite 의 규칙·CONST_VERSIONS 를 건드리지 않는다(rewrite 는 판 2 그대로 — [compat]).

# ── selfrw 규칙 판(§22.4 · 판 4 §24) ─────────────────────────────────────────
#: 채택 규칙 판 — srw-3 = srw-1 + 숨은 근거 인용 거름 srw-cite-1(§24.3, 조율자 결정 D2-0937) — 표현 묶음 V2(§25.8: 위·아래·앞 앞 한글 경계)
SRW_RULE_ID = "srw-3"
SRW_SPLIT_ID = "srw-split-1"
#: 지시문 판 — srw-prompt-2 = srw-prompt-1 머리 끝에 근거 종류별 한두 문장(§24.2)
SRW_PROMPT_ID = "srw-prompt-2"
SRW_FACTS_ID = "srw-facts-1"
#: 덩이 크기(기록) — 입력을 id 순 고정 크기 덩이로 잘라 엔진에 맡김. 덩이 안 배치 구성은 엔진 수와 무관(§22.4 ④).
#: selfgen 도 같은 덩이 규칙(§22.11 「덩이 여러 엔진(두 명령 공용)」)
SRW_CHUNK_V1 = 256
#: 지시문(사람 결정 D2-0933 — Q2-247 [1] (가) SDFT 꼴, 계약 §22.4 ② 문구 그대로)
SRW_PROMPT_ANSWER_HEAD = (
    "아래 문제를 처음 푸는 사람에게 설명하듯, 정답에 이르는 풀이 과정을 근거를 들어 단계별로 쓰고 "
    "마지막 줄에 「답: <정답>」을 그대로 적으세요. 참고 풀이와 근거에 있는 사실·조문·수치는 바꾸지 말고, "
    "근거에 없는 조문·판례를 새로 들지 마세요. 참고 풀이를 그대로 옮기지 말고 당신의 말로 쓰세요."
)
#: srw-prompt-2 머리 끝 문장(§24.2 — 계약 상수, 조율자 결정 D2-0937 문구).
#: ① 답 줄 기록·근거 종류 ≠ turn(span·lookup·none — 근거가 학습자에게 보이지 않음)
SRW_PROMPT_ANSWER_HIDDEN = (
    "[근거]와 [참고 풀이]는 문제를 푸는 사람에게 보이지 않습니다. 제공된 근거 자료·지문을 언급하거나 인용 출처처럼 쓰지 말고, "
    "답을 설명하는 데 필요한 조문 내용은 자기 지식처럼 서술하세요."
)
#: ② 답 줄 기록·근거 종류 = turn(지문이 사용자 턴 안 — 학습자가 보는 지문을 가리키는 풀이는 정당)
SRW_PROMPT_ANSWER_TURN = "[참고 풀이]는 문제를 푸는 사람에게 보이지 않으니 참고 풀이를 언급하거나 인용 출처처럼 쓰지 마세요."
SRW_PROMPT_ANSWER_TMPL = (
    "{head}\n\n[문제]\n{user}\n\n[정답]\n{answer}\n\n[참고 풀이]\n{reference}\n\n[근거]\n{evidence}"
)
#: [참고 풀이] 가 빌 때(지금 응답이 답 줄 하나뿐) — 설계 범위 안의 결정(계약이 빈 경우를 적지 않음 — 구현 절 §23)
SRW_REFERENCE_NONE = "참고 풀이 없음 — 문제와 근거의 사실로만 쓰세요."
SRW_PROMPT_FREE_HEAD = (
    "아래 질문에 대한 참고 답을 당신의 말로 다시 쓰세요. 참고 답에 있는 사실·수치·날짜·조문은 하나도 바꾸거나 "
    "빼지 말고, 참고 답에 없는 사실을 더하지 마세요. 설명의 순서와 표현은 읽는 사람이 이해하기 쉽게 자유롭게 정하세요."
)
#: ③ 자유 글 기록
SRW_PROMPT_FREE_HIDDEN = (
    "[참고 답]은 질문한 사람에게 보이지 않습니다. 참고 답이나 제공된 자료를 언급하거나 인용 출처처럼 쓰지 말고, "
    "필요한 내용은 자기 지식처럼 서술하세요."
)
SRW_PROMPT_FREE_TMPL = "{head}\n\n[질문]\n{user}\n\n[참고 답]\n{reference}"
#: 사실 보존 규칙 srw-facts-1 — 수치 조각(쉼표·점 지우고 비교) · 조문 표기(공백 지우고 비교)
SRW_NUMBER_RE = r"\d[\d,.]*"
SRW_ARTICLE_RE = r"제\s*\d+\s*조(?:의\s*\d+)?"
#: 숨은 근거 인용 거름 srw-cite-1(§24.3) — 표현 묶음 SRW_HIDDEN_CITE_V2(판 2 — V1 + 「위·아래·앞」 앞에 한글 글자가 없을 때만 + 낱말 「위자료」 예외, 조율자 결정 §25.8). 정규식은 NFC 글(공백 그대로)에 걸고, 맞은 조각은
#: 공백을 지워 사용자 턴(NFC·공백 지움)에 있는지 본다(비교만 — 글은 바꾸지 않음).
#: 꼴 label = 프롬프트 칸 이름(언제나 숨은 글) · 꼴 passage = 지문 가리킴(근거 종류 ≠ turn 인 답 줄 기록과 자유 글 기록에서만).
#: 놓친 꼴이 보이면 V3 으로 판 올림(채택 규칙 판 srw-4)
SRW_CITE_ID = "srw-cite-1"
SRW_HIDDEN_CITE_ID = "SRW_HIDDEN_CITE_V2"
SRW_HIDDEN_CITE_V2: Mapping[str, tuple[str, ...]] = {
    "label": (
        r"참고\s*(풀이|답|자료)",
        r"(제공|제시)된\s*(근거|자료|참고|내용)",
        r"주어진\s*(근거|자료|참고)",
        r"근거\s*(자료|내용)",
        r"(?<![가-힣])(?!위자료)(위|아래|앞)\s*의?\s*(근거|자료|참고)",  # 「위자료」(慰藉料) 낱말은 예외(조율자 결정 §25.8 ①)
    ),
    "passage": (
        r"(제공|제시)된\s*(지문|글|조문)",
        r"주어진\s*(지문|글|조문)",
        r"(?<![가-힣])(위|아래|앞)\s*의?\s*(지문|조문)",
    ),
}
SRW_CITE_GROUPS = tuple(SRW_HIDDEN_CITE_V2)
#: 채택 사유 닫힌 목록(처음 걸린 하나 — 이 순서, §22.4 ⑤ · 판 4 §24.3). 정본 = types.toml selfrw_drop_reason
SRW_DROP_REASONS = (
    "multi_turn",
    "prompt_too_long",
    "think_leak",
    "too_long",
    "empty",
    "no_answer_line",
    "answer_mismatch",
    "facts_lost",
    "cites_hidden_context",
    "lang",
    "seq_over",
)
SRW_KINDS = ("answer_line", "free")
SRW_ON_FAIL = ("keep_original", "drop")
#: 근거 종류(rewrite §6 ② — rewrite.evidence_kind 의 값) — measure respgen.selfrw.hidden_cite.by_evidence 칸
SRW_EVIDENCE_KINDS = ("span", "turn", "lookup", "none")

SRW_CONST_VERSIONS: Mapping[str, Any] = {
    "rule": SRW_RULE_ID,
    "split": SRW_SPLIT_ID,
    "prompt": SRW_PROMPT_ID,
    "facts": SRW_FACTS_ID,
    "cite": SRW_CITE_ID,
    "hidden_cite": SRW_HIDDEN_CITE_ID,
    "chunk": SRW_CHUNK_V1,
    "scope": SCOPE_ID,
    "verify_version": VERIFY_VERSION_V1,
    "min_hangul": RW_MIN_HANGUL_V1,
}

# ── selfrw 모드 rejection(판 4 보강 §26 — 거부 표집, 구현 회차 R-srj) ───────────────
# 모드를 주지 않은(또는 rewrite) selfrw 는 위 SRW_* 그대로 — 아래 상수는 rejection 일 때만 읽음(rewrite 의 상수 판 사전·resolved_config 에 섞지 않음 §26.6).
#: 채택 규칙 판 — 정답·참고·근거 없이 사용자 턴 그대로 풀게 해 답 일치만 채택(§26.3)
SRJ_RULE_ID = "srj-1"
#: 지시문 판 — 사용자 턴 바이트 그대로(머리 글·[정답]·[참고 풀이]·[근거] 없음 §26.3 ③)
SRJ_PROMPT_ID = "srj-prompt-1"
#: 판 4 보강 2(§28.3 ⑤) — 문항당 k > 1 표집(온도 sample_temperature · top_p 1) → 표본 번호 순 처음 통과한 하나 채택 · 모두 실패면 표본 0 의 사유.
#: k = 1(·null)이면 srj-1 그대로(규칙 상수 판 사전에 srj-2 를 넣지 않음 — §28.6)
SRJ2_RULE_ID = "srj-2"
#: 닫힌 목록 selfrw_drop_reason 전부(열둘 — 순서 = §26.3 ⑤). 정본 = types.toml selfrw_drop_reason(이 사본과 대조)
SRW_DROP_REASONS_ALL = (
    "multi_turn",
    "not_answer_record",
    "prompt_too_long",
    "think_leak",
    "too_long",
    "empty",
    "no_answer_line",
    "answer_mismatch",
    "facts_lost",
    "cites_hidden_context",
    "lang",
    "seq_over",
)
#: rejection 이 낼 수 있는 사유(열하나 — 열둘에서 facts_lost 를 뺌 §26.5). 보고·measure 의 사유 칸 = 이 집합(0 건도 칸)
SRJ_DROP_REASONS = tuple(r for r in SRW_DROP_REASONS_ALL if r != "facts_lost")
#: 생성 대상(답 줄 기록)이 받을 수 있는 사유 — measure respgen.selfrw.rejection.kept_original 의 칸(multi_turn·not_answer_record 는 대상 밖)
SRJ_TARGET_REASONS = tuple(
    r for r in SRJ_DROP_REASONS if r not in ("multi_turn", "not_answer_record")
)
#: 언제나 원 응답 유지(on_fail 과 무관 — §26.3 ②)인 사유
SRJ_ALWAYS_KEPT = ("not_answer_record",)
SRW_MODES = ("rewrite", "rejection", "rejection_rewrite")

SRJ_CONST_VERSIONS: Mapping[str, Any] = {
    "rule": SRJ_RULE_ID,
    "split": SRW_SPLIT_ID,
    "prompt": SRJ_PROMPT_ID,
    "cite": SRW_CITE_ID,
    "hidden_cite": SRW_HIDDEN_CITE_ID,
    "chunk": SRW_CHUNK_V1,
    "scope": SCOPE_ID,
    "verify_version": VERIFY_VERSION_V1,
    "min_hangul": RW_MIN_HANGUL_V1,
}


def srw_reasons(mode: str | None) -> tuple[str, ...]:
    """모드별 사유 칸 집합(§26.5) — rewrite(None 포함) = 판 4 열하나 그대로 · rejection = SRJ_DROP_REASONS."""
    return SRJ_DROP_REASONS if mode == "rejection" else SRW_DROP_REASONS


# ── selfrw 모드 rejection_rewrite(판 4 보강 3 §32 — 교사 응답 전량 덮기, 구현 회차 R-srjr) ─────────────
# 다른 모드는 위 SRW_*·SRJ_* 그대로 — 아래 상수는 rejection_rewrite 일 때만 읽음(다른 모드의 상수 판 사전·보고 바이트에 섞지 않음 §32.6).
#: 절차 규칙 판 — 1차 = srj-1(거부 표집 — 바이트까지 같은 일) → 1차에서 떨어진 답 줄 기록(사유 무관)·자유 글 전부 → 2차 = srw-3(srw-prompt-2 로 다시 쓰기)
#: → 마지막 처분 on_fail(사유 = 2차에서 처음 걸린 사유)
SRJR_RULE_ID = "srjr-1"
#: 경로 이름(meta.selfrw.route · measure respgen.selfrw.fill.routes 칸 이름과 같음 — §32.3 ⑤)
SRJR_ROUTES = ("teacher_correct", "rewritten_with_answer", "facts_rewrite")
#: 경로 → (prompt_ref, facts_ref, kind)(§32.3 ⑤ 표 — 종료 검사가 적용 기록의 짝을 대조)
SRJR_ROUTE_REFS: Mapping[str, tuple[str, str | None, str]] = {
    "teacher_correct": (SRJ_PROMPT_ID, None, "answer_line"),
    "rewritten_with_answer": (SRW_PROMPT_ID, None, "answer_line"),
    "facts_rewrite": (SRW_PROMPT_ID, SRW_FACTS_ID, "free"),
}
#: 2차 가지별로 날 수 있는 사유(measure respgen.selfrw.fill.pass2.<가지>.failed 의 칸 — rewrite 열하나에서 그 가지가 낼 수 있는 것만, 0 건도 칸 — §32.5)
SRJR_PASS2_ANSWER_REASONS = tuple(
    r for r in SRW_DROP_REASONS if r not in ("multi_turn", "facts_lost")
)
SRJR_PASS2_FREE_REASONS = tuple(
    r for r in SRW_DROP_REASONS if r not in ("multi_turn", "no_answer_line", "answer_mismatch")
)
#: 보이는 풀이 셈 rsn-1(§32.5 — 보고만): 답 줄 기록의 풀이 글 = 마지막 assistant 글에서 마지막 답 줄을 뺀 글(NFC · 앞뒤 공백 지움)의 학생 토큰 수 ·
#: 자유 글 = 마지막 assistant 글 전부(NFC · 앞뒤 공백 지움)의 학생 토큰 수. 자르는 눈금 RSN_CUTS_V1(보고 눈금 — 판정 아님, Q2-249 [3] 재료)
RSN_RULE_ID = "rsn-1"
RSN_CUTS_V1 = (1, 32, 64, 128)

SRJR_CONST_VERSIONS: Mapping[str, Any] = {
    "rule": SRJR_RULE_ID,
    "split": SRW_SPLIT_ID,
    "pass1_rule": SRJ_RULE_ID,
    "pass1_prompt": SRJ_PROMPT_ID,
    "pass2_rule": SRW_RULE_ID,
    "prompt": SRW_PROMPT_ID,
    "facts": SRW_FACTS_ID,
    "cite": SRW_CITE_ID,
    "hidden_cite": SRW_HIDDEN_CITE_ID,
    "chunk": SRW_CHUNK_V1,
    "scope": SCOPE_ID,
    "verify_version": VERIFY_VERSION_V1,
    "min_hangul": RW_MIN_HANGUL_V1,
    "rationale": RSN_RULE_ID,
    "rationale_cuts": list(RSN_CUTS_V1),
}


# ── selfgen 규칙 판(§21.5 · §22.8) ───────────────────────────────────────────
SG_RULE_ID = "sg-1"
SG_TURNS_ID = "sg-turns-1"
SG_TAKE_ID = "sg-take-1"
#: 출력 상한(토큰 — 계약 상수 SG_MAX_NEW_V1, 사람 결정 D2-0662 ①·D2-0665)
SG_MAX_NEW_V1 = 1024
#: 채택 사유 닫힌 목록(이 순서 — §21.5 ⑤). 정본 = types.toml selfgen_drop_reason
SG_DROP_REASONS = ("prompt_too_long", "think_leak", "too_long", "empty")
#: 꼴 셈 gp-1(mix §36.5 의 같은 함수의 사본 — 문장 = (?<=[.?!。])\s+ 와 줄바꿈으로 가른 빈 아닌 조각, 마지막 「답:」 줄 제외 · 넷 이상이 multi_sentence)
GP_RULE_ID = "gp-1"
GP_MULTI_SENTENCE_MIN = 4
GP_LATIN_MAJOR = 0.5

SG_CONST_VERSIONS: Mapping[str, Any] = {
    "rule": SG_RULE_ID,
    "turns": SG_TURNS_ID,
    "take": SG_TAKE_ID,
    "max_new_tokens": SG_MAX_NEW_V1,
    "chunk": SRW_CHUNK_V1,
    "forms": GP_RULE_ID,
}

assert len(set(SRW_DROP_REASONS)) == len(SRW_DROP_REASONS)
assert len(set(SG_DROP_REASONS)) == len(SG_DROP_REASONS)
# 두 모드의 사유 집합은 닫힌 목록 열둘에서 하나씩 뺀 것(rewrite = not_answer_record 없음 · rejection = facts_lost 없음) — 순서도 같음
assert tuple(r for r in SRW_DROP_REASONS_ALL if r != "not_answer_record") == SRW_DROP_REASONS
assert len(set(SRW_DROP_REASONS_ALL)) == len(SRW_DROP_REASONS_ALL) == 12
# rejection_rewrite 2차 가지별 사유 — 답 줄 가지 = 1차 사유 아홉(SRJ_TARGET_REASONS)과 같은 집합 · 자유 글 가지 = 여덟
assert SRJR_PASS2_ANSWER_REASONS == SRJ_TARGET_REASONS and len(SRJR_PASS2_FREE_REASONS) == 8
