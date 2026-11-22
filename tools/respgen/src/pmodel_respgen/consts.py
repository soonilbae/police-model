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
DROP_REASONS = (
    "option_markers",
    "gold_unverifiable",
    "no_answer_line",
    "answer_mismatch",
    "too_long",
    "lang",
)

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
}

# 표 자기 일관성 — gold-items-1 대상 과제 = 집합·쟁점 검증기를 쓰는 대상 표 과제
assert set(GOLD_ITEMS_TASKS) == {
    t for t, v in RW_SCOPE_V1.items() if v["verifier"] in ("set-f1-1", "issue-1")
}
