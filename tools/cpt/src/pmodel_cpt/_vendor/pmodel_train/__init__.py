# vendored from: packages/pmodel-train/src/pmodel_train/__init__.py
# sha256: 09a7ee7c40164d60a7f0ed901c220318ed1028f671f6be74ab2a2864661fa44d
# SPDX-License-Identifier: Apache-2.0
"""pmodel_train — 공용 학습 엔진 정본(docs/tools/sft.md §17 · cpt.md §15.24 ④·⑪, D2-0597 TC5).

도구(cpt·sft)가 같이 쓰는 학습 조각: 손실 경로(가림 손실·융합 손실·경계 마스킹·기록 경계 패킹) · 재개 상태 · 분할 학습 조각 · 결정 조건.
도구는 이 코드를 직접 import 하지 않고 `tools/<도구>/src/pmodel_<도구>/_vendor/pmodel_train/` 의 기계 사본을 쓴다
(`python -m pmodel_gen.devtools vendor sync --tool <도구> --package train`). 첫 판 tr-1 = cpt 엔진(engines/lossfn·state·fsdp·hf)을 읽어 복사
(cpt 소스 불변 — cpt 가 이 패키지로 옮겨 탈지는 cpt 의 다음 판 올림이 정함). LoRA 모듈은 S3(S-lora) 또는 C-lora 가 여기에 한 번만 짓는다.
tr-2(sft S2) = 망각 문항 채점(forget — cpt forget.py 의 순수 계산 · probescore — cpt engines/watch.Watcher._score)을 읽어 더함(cpt 소스 불변).
tr-3(cpt C-lora) = LoRA 모듈(lora — 감싼 선형·병합·어댑터 저장, cpt.md §15.24 ④⑤)을 더함. cpt 는 이 판부터 사본을 실음(sft 사본은 S3 가 이 판으로 맞춤).
tr-4(sft S3) = 재개 상태·내보내기(state.Checkpointer)에 LoRA 칸(어댑터·그 옵티마이저 상태만 저장·불러오기 · 병합 가중치 + adapter/ 내보내기 — cpt C-lora 의
engines/state.py 의 같은 규칙을 읽어 옮김, cpt 소스 불변). lora 칸이 없으면 tr-3 와 같은 동작. cpt 사본은 tr-3 그대로(cpt 는 자기 engines/state.py 를 씀).
tr-5(sft S4b — sft.md §19 tr-5 · §30) = 학습 상태 산출 결정성: ① state 의 완료 표지 progress.json 에서 걸음 시간을 뺌(부분 산출 logs/step_seconds/ 로)
② determinism.seed_all(torch + 파이썬 random) ③ forget.over(문턱 비교 부동소수 여유 1e-9 %p — forgetting_alarmed 도 씀). cpt 사본은 tr-3 그대로(C6 이 맞춤).
tr-6(D2-0621 ①② — cpt.md §15.29 · sft.md §33) = ① lora.merged_problems 가 대상 층 전부를 다시 셈(tr-5 까지 표본 층 셋) ② 분할 재개 상태의
DCP `.metadata` 에 무작위 save_id·부분 산출 절대 경로를 넣지 않음(state.dcp_writer — 분할 train_state 가 실행마다 같은 바이트). cpt·sft 사본 모두 이 판.
tr-7(감사 TT4 — cpt.md §15.30 · sft.md §34) = lora.merged_problems 가 병합본의 대상 밖 텐서(임베딩 등 동결)도 init 과 바이트 같은지 봄. cpt·sft 사본 모두 이 판.
tr-8(PT5-impl — cpt.md §15.38 · sft.md ⑨ 〔2026-11-28〕) = 점검 ⑤b 두 겹: forget.check_5b_train·eval_form_of·두 겹 문구 · build_batches 의 batch_chunk ·
probescore.score 의 head_fp32(학습 경로 채점의 머리만 fp32) · probescore.score_eval_form(eval 동형 채점 — init 을 따로 올림). cpt·sft 사본 모두 이 판.
tr-9(SFT-impl-A — cpt.md §15.42 · sft.md §42.9) = lossfn.FUSED_LOSS_MODEL_TYPES 에 gemma4_unified_text(cpt 엔진 engines/lossfn.py 에만 있던 이름 — D2-0773 ①)를
정본으로 옮김. cpt 는 손실 경로로 자기 engines/lossfn.py 를 써 학습 바이트 불변(사본 지문만). cpt·sft 사본 모두 이 판.
tr-10(C-delta — cpt.md §15.48 ③ · D2-0948) = lora.delta_weight(전체 가중치 차이 이식 — fp32 차이 → bf16 한 번) 를 더함 + D2-0916 에서 사본 셋에
손으로 고친 forget.TRAIN_BIG_FLIP_SHARE = 0.02 를 판으로 기록(D2-0919 알려진 빚 — 사본 머리 sha256·VENDORED.json 을 정본과 다시 맞춤). cpt·sft 사본 모두 이 판.
tr-11(C-fp — cpt.md §15.54 · sft.md §42.36 · D2-1157·1158·1162) = 출발 전 점검 재개 대조의 상태 지문 state-fp-1: state.state_fingerprint·
compare_state_fp·Checkpointer 의 fingerprint 손잡이(저장 직후·되살린 직후 지문 — 점검에서만, 학습 명령 바이트 불변)·data_selector(엔진 자료 선택기) ·
새 모듈 resumecheck(cpt ④·sft ⑤ 가 같이 쓰는 판정 몸 — 체제별 겹·16진 원값·재판정). cpt·sft 사본 모두 이 판.

이 패키지는 pmodel_core·도구 모듈을 import 하지 않는다. torch·transformers 는 함수 안에서만 import 한다.
"""

TRAIN_VERSION = "tr-11"
