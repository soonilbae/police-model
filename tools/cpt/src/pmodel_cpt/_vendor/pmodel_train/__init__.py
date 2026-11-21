# vendored from: packages/pmodel-train/src/pmodel_train/__init__.py
# sha256: 91d07ef4a200ba0d9229a8ad9c231f3c6379b9d3a640fd5ba91a65649b1f28e5
# SPDX-License-Identifier: Apache-2.0
"""pmodel_train — 공용 학습 엔진 정본(docs/tools/sft.md §17 · cpt.md §15.24 ④·⑪, D2-0597 TC5).

도구(cpt·sft)가 같이 쓰는 학습 조각: 손실 경로(가림 손실·융합 손실·경계 마스킹·기록 경계 패킹) · 재개 상태 · 분할 학습 조각 · 결정 조건.
도구는 이 코드를 직접 import 하지 않고 `tools/<도구>/src/pmodel_<도구>/_vendor/pmodel_train/` 의 기계 사본을 쓴다
(`python -m pmodel_gen.devtools vendor sync --tool <도구> --package train`). 첫 판 tr-1 = cpt 엔진(engines/lossfn·state·fsdp·hf)을 읽어 복사
(cpt 소스 불변 — cpt 가 이 패키지로 옮겨 탈지는 cpt 의 다음 판 올림이 정함). LoRA 모듈은 S3(S-lora) 또는 C-lora 가 여기에 한 번만 짓는다.
tr-2(sft S2) = 망각 문항 채점(forget — cpt forget.py 의 순수 계산 · probescore — cpt engines/watch.Watcher._score)을 읽어 더함(cpt 소스 불변).
tr-3(cpt C-lora) = LoRA 모듈(lora — 감싼 선형·병합·어댑터 저장, cpt.md §15.24 ④⑤)을 더함. cpt 는 이 판부터 사본을 실음(sft 사본은 S3 가 이 판으로 맞춤).

이 패키지는 pmodel_core·도구 모듈을 import 하지 않는다. torch·transformers 는 함수 안에서만 import 한다.
"""

TRAIN_VERSION = "tr-3"
