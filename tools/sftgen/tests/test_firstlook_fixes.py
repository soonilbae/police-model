# SPDX-License-Identifier: Apache-2.0
"""첫 보기(20 자리) 결과 고침 시험 — 합성 글만(산출물 없이). 첫 보기에서 오탐으로 걸린 세 규칙을 고친 것과, 고쳐도 진짜 결함은 여전히 걸리는지(음성 대조).

① `sg.key_named` 판 2 — 원문 낱말로 이름 붙인 질문은 통과, 원문 낱말이 하나도 없는 질문은 탈락
② `sg.not_question_echo` 판 2 — 짧은 질문이 긴 응답에 들어 있는 것은 통과, 응답이 질문을 되풀이한 것은 탈락
③ `two_span_compare` 열쇠 — 「(1) 형법…」 같은 번호 머리가 조 괄호 제목으로 오인되지 않음(법령 조 머리의 괄호 제목은 그대로)
④ 점검표·skill 문안이 판정 오독 두 곳(일반 지식 오독·이유 코드 짝)을 막는 말을 담음
"""

from __future__ import annotations

from pathlib import Path

from pmodel_sftgen import core as C
from pmodel_sftgen import sgchk as S

PACK = Path(__file__).resolve().parents[1] / "pack"
SRC = (
    "## 지방인민위원회\n\n지방인민위원회는 해당 지역의 행정을 집행하고 인민회의 결정을 집행한다. "
    "직할시 구역의 인민위원회는 상급 기관의 지시를 따른다.\n"
)


def test_key_named_accepts_source_words_and_rejects_nameless_questions():
    assert S.named_by_source("지방인민위원회가 가진 임무와 권한은 무엇입니까?", SRC)
    assert S.named_by_source("직할시 구역의 인민위원회는 누구의 지시를 따릅니까?", SRC)
    # 음성 대조 — 원문 낱말이 하나도 없는 질문(대상 이름 없음)은 그대로 탈락
    assert not S.named_by_source("그 절차는 어떻게 진행됩니까?", SRC)
    assert not S.named_by_source("이 경우 무엇을 해야 합니까?", SRC)
    assert not S.named_by_source("그 방법을 설명하십시오.", SRC)


def test_echo_measure_is_share_of_answer_in_question():
    q = "「경찰청 무기계약근로자 및 기간제근로자 운영규칙」에서「소속기관」이란 무엇을 말합니까?"
    long_answer = (
        "「경찰청 무기계약근로자 및 기간제근로자 운영규칙」 제2조에 따르면「소속기관」이란"
        "「경찰청과 그 소속기관 직제」제2조에서 규정하고 있는 경찰기관을 말합니다."
    )
    # 짧은 질문이 길고 새 내용을 담은 응답에 다 들어 있는 것은 되풀이가 아님(판 1 은 0.8 을 넘어 오탐)
    assert S._bigram_sim(long_answer, q) < S.ECHO_SIM
    # 음성 대조 — 응답이 질문을 거의 그대로 되풀이하면 여전히 걸림
    echo = "「경찰청 무기계약근로자 및 기간제근로자 운영규칙」에서「소속기관」이란 무엇을 말합니다."
    assert S._bigram_sim(echo, q) >= S.ECHO_SIM
    assert S._bigram_sim(q, q) == 1.0


def test_pair_keys_ignore_enumerator_headings_but_keep_article_titles():
    body = "본문 내용을 충분히 길게 적어 둔 문장입니다. " * 3
    book = (
        f"### (1) 형법:제32장 강간과 추행의 죄에 명시\n\n{body}\n\n"
        f"### (2) 성폭력범죄의 처벌 등에 관한 특례법\n\n{body}\n"
    )
    (core,) = C.find_pairs(book, regulation=False)
    assert core.keys == ("형법 제32장", "성폭력범죄 처벌")  # 머리 전체(「(1) …」)로 떨어지지 않음
    law = f"## 제3조(관련업무의 처리)\n\n{body}\n\n## 제4조(보호조치의 기간)\n\n{body}\n"
    (lcore,) = C.find_pairs(law, regulation=True)
    assert lcore.keys == (C.key_phrase("관련업무의 처리"), C.key_phrase("보호조치의 기간"))


def test_judge_text_blocks_general_knowledge_misread_and_reason_mismatch():
    base = (PACK / "skills" / "sj-base" / "SKILL.md").read_text(encoding="utf-8")
    ck = (PACK / "checklists" / "judge.yaml").read_text(encoding="utf-8")
    for needle in ("내부 운영규칙", "general_knowledge→low_value", "get_c1_results"):
        assert needle in base
    assert "경찰 내부 규정이어도" in ck
    assert "내부 운영규칙" in ck
