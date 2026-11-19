---
name: feedback-block-material-and-near-keys
description: 학습 차단 「전부 집행」을 선언할 때 — mix 는 meta.qa 있는 기록만 대조(rl 외부 쌍만 대체), 근접 대조는 학습 쪽 질문 열쇠를 차단 목록에 얹으면 kind 판 올림 없음, 묶음 공통 검사는 보존 목록 없는 과제를 뺄 것
metadata:
  type: feedback
---
2026-11-19 eval.md §21 보완 회차(감사 S1~S18 · D2-0545~0549)에서 확인한 것.

1. **차단 재료는 소비자 코드에서 확인**: mix sft·blend 의 대조 재료는 `meta.qa.{question, answer, title}` 뿐(`rules.block_hit_kind`·`sftmix.block_source`), rl 만 `blk_rec` 로 「meta.qa 없으면 마지막 user 턴 + chosen」 대체. 일반 지시·선호 변환기 계약이 없어 「외부 벤치 전부 차단」이 조용히 빈다 → mix 판 8 문안 `bm-1`(사용자 발화마다 열쇠, 못 지으면 거부). 본 학습 mix run 이 레시피에 없을 때만 낡음 없이 가능 — 먼저 `grep "tool: *mix" -A2 recipe.yaml` 로 명령 확인. 동결 `cpt` 는 옛 함수를 그대로 써야 `[compat]` 유지.
2. **생산자 쪽 질문 칸도 같은 자리**: qa_jsonl 은 `prompt.question` 이 null 이고 글이 `prompt.instruction` 에만 있는 꼴(prompt_only — koifeval)이 있다. 「원천마다 열쇠 > 0」 사후 검사가 없으면 독립 재셈(covers)은 양쪽 0 으로 통과.
3. **근접 대조를 정확 일치 차단에 얹는 법**: 근접한 *학습 기록의* 질문 해시를 파생 층 `question` kind 로 넣으면 닫힌 목록 `derived_kind` 판 올림이 없고 mix 대조 방식도 그대로. 단 학습 기록 질문 글 읽기는 mix 와 같은 함수 사본이어야 함. 문턱은 기존 사람 값(`holdout.near_dup`) 재사용 → 새 Q2 없음.
4. **한 역할 한 타입 · 공통 검사의 예외 과제**: 여러 과제를 한 명령에 담으면 역할 타입이 섞이기 쉽고(sft_jsonl·rl_tasks), 「모든 묶음의 보존 목록 같음」 같은 공통 검사는 보존 목록을 안 받는 과제(기한 계산)를 빼야 한다.
5. 장부·조율자가 「결정 문구 그대로」라고 범위를 좁히면(Q2-188 은 115 만), 다른 과제의 같은 설정은 결정 근거가 아니라 「계약 처음 설계」로 다시 적는다.

**How to apply:** 차단·대조를 넓히는 선언 전에 소비자 함수를 grep 해 재료 칸을 확인하고, 생산자 칸 null 꼴을 반입 산출 표본으로 본다. 관련 [[feedback-extra-blocklist-and-open-suites]] [[feedback-consumer-text-form]] [[feedback-v2-declaration-pitfalls]]
