---
name: project-d2-0523-audit
description: 2026-11-17 D2-0522·D2-0523(열린 결정 일괄 닫기) 반영 감사 지적 OQ1~OQ18, 다음 OQ19
metadata:
  type: project
---

2026-11-17 커밋 전 작업 트리 감사(open.md 닫힘 표시, config 11 새 실키·1 지움·1 값 바뀜, eval [compat] forms·formcheck).

**고쳐야 함**
- OQ1 `sft.mix.admin_doc_reading_max` 는 소유 접두 `sft.mix` 안인데 mix.md C9 는 「다음 판」 집행 → 판 7 sft 첫 실행 config_key_unread (처분에 「미룸」 없음)
- OQ2 `cpt.precedent_low_relevance_max_share` 는 소유 접두 목록·표 A·M2 어디에도 없음 → 장치가 못 봄, 영영 안 읽힘
- OQ3 eval.md §20.1 ⑧ 「바이트 같음 못 보이면 contract_version 올려 낡음」 은 runner.py:806 규칙상 안 먹힘(compatible_from=1 이면 v1 산출 계속 호환) — commands 에서 빼야 함
- OQ4 D2-0522 「Magpie-Ko 상한·045 최대 사용」 결측(config·mix.md §19.4.2·Q2 없음)
- OQ5 Q2-154 「대체」 재해석 — 표본 틀·최소 오류 수는 D2-0498·0520 이 안 정함, synth.yaml:208·210 열림
- OQ6 Q2-141 닫힌 규칙의 「판정 과제 점수」 는 D2-0420 으로 없어진 대상
- OQ7 config 주석이 open.md 와 모순(synth.yaml Q2-153·157·162·163·121, ingest Q2-010, clean Q2-141, holdout Q2-149, decision Q2-178, rephrase Q2-156·160) — Q2-153·157 값은 config 어디에도 없음

**권고** OQ8 mix.md 표 행 낡음(A3·A19·B8·C4·C11·C14·C15·§19.9·§19.13 754·§19.3 long_doc_ratio) · OQ9 eval.md 745·759·§16.6 · OQ10 Q2-085 sources.use.replay 미해결 · OQ11 Q2-007 은 D2-0383 대체·config.yaml:376 매달림 · OQ12 Q2-004·122 열어 둔 이유 · OQ13 Q2-151 평가 정본(봉인 기출) 규칙 따로 보고 · OQ14 시험 주석 「M1·M2 가 읽음」「키 넷」 · OQ15 값 사본(mix C9 0.15, general_safety 주석 1:1) · OQ16 judged_task_like_max 이름 · OQ17 Q2-162 ② 근거 D2-0451 ④ · OQ18 trainset.md 검수자 서술

**Why:** 재감사는 번호로 온다. **How to apply:** 재호출 시 바뀐 축만 이 번호로 대조, 다음 번호 OQ19.
