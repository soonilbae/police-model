---
name: project-mix-v7-audit
description: 2026-11-17 mix 판 7 문안(§19 blend·sft·rl, 설정 읽기 장치) + Q2-175~178 감사 지적 MV1~MV30, 다음 MV31
metadata:
  type: project
---

2026-11-17 커밋 전 작업 트리 감사(docs/tools/mix.md §19, config 주석 제안 4파일, open.md Q2-175~178). 사람 결정 D2-0519 (가)·(다) 반영분.

**고쳐야 함**
- MV1 소유 접두(`replay`·`synth.rephrase_*`)에 다른 도구 키 — replay.ccl_train_allowed(prep, clean.yaml)·replay.augmentation_types_allowed(ingest)·synth.rephrase_k_candidates·rephrase_compare_share 처분 없음 → 장치가 첫 실행부터 거부. 처분 `other` 는 mix 명령만
- MV2 대리·탐침 run(A13·B2·total_tokens_fixed·repeat_override)이 config_value_mismatch·정적 시험 ③ 에 걸림
- MV3 보기 파라미터가 cache_ignore 라 새 미처리 키가 생겨도 완료 run 은 지름길 재사용 — precheck 안 돎
- MV4 재거름 판정 「사후 검사 목록」 없음 — 실측 refilter measures 의 qagen.checks 에 qg.answer_shape 없음, measure qagen.answer_shape 만
- MV5 derive 규칙 문답에 gen.unit_id·chunk_sha256·답 구간 없음 → 조각 대조에서 전부 버려짐
- MV6 mixed_training_jsonl is_a training_jsonl → blend·동결 cpt 의 derived 로 샘; trainset §15 ③④ 미반영; gen.single_model 소비자 확인 없음
- MV7 mixed_rl_tasks 가 reward.gold_passes 상속 → mix 가 검증기 실행해야 함(M3 계획 밖)
- MV8 꼴 몫 상한 범위 「붙인 문답 전체」 ↔ Q2-158·§G1 ④·qagen.md:107 「원천 갈래별 풀」
- MV9 A14 꼴 이름 공간(synth/sftgen 이름) ↔ qagen 꼴(application·reverse_question), D2-0464·0465 미인용
- MV10 D2-0487 ⑦ 「모자라면 비율 낮춤」 재해석 · MV11 D2-0212 ④(예산 안에서 맞춤) 재해석
- MV12 Q2-178 (가) 가 §19.4.1 ⑦(뒤에서부터 덜기)·D2-0212 ③(1,000 토큰당) 과 구현 불가
- MV13 Q2-175 ① 전제 오류(derive law-train·precedent-train 있음) + Q2-121 ⑤ 겹침
- MV14 Q2-077 미인용 · MV15 qa_answer_render config 키 없음 · MV16 장부 D2 행 없음

**권고** MV17 셈 범주(C7 읽음·A13/B2 레시피) · MV18 되새김 반복 금지는 새 기준(0.50 본 크기에서 ko 부족) · MV19 Q2-085 닫기 이름 · MV20 토큰 0 원천 source_unassigned · MV21 A3 서술 · MV22 키 경로 decision. 접두 · MV23 config_unknown_key 중복 서술 · MV24 toolspec EXTRA_TABLES · MV25 consumes commands·산출 역할 이름 · MV26 input_invalid 이름 · MV27 그 밖=도메인 기본값 · MV28 Q2 근거 수치 · MV29 장부 연결 결측 · MV30 기타

**Why:** 재감사는 「MV3 다시 봐」처럼 번호로 온다. **How to apply:** 재호출 시 바뀐 축만 이 번호로 대조, 다음 번호 MV31.
