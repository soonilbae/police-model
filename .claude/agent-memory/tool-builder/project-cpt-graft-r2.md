---
name: project-cpt-graft-r2
description: cpt graft(2026-12-03, D2-0940 ①·§15.44) 어댑터 이식 — 샤드 머리 바이트 그대로 흘려 쓰기 · 명령별 필수 파라미터(sft export-adapter 장치) · 실측 322초·병합까지 4.2GB · vLLM 은 FlashInfer 표본기 끄고
metadata:
  type: project
---

cpt 명령 graft 구현 회차(docs/tools/cpt.md §15.44 계약 · §15.45 구현 기록).

- **장치**: 학습 없는 명령은 sft `export-adapter` 와 같은 꼴 — `TrainParams.model_validate(raw, context={"command": …})` + 학습 필수 다섯을 Optional 로(생성 표 required=false). 문맥 없음 = 학습 명령이라 기존 거부 집합 불변. 정체 골든(params_hash·resolved_config sha)을 HEAD 사본(`work/graft/ident.py`)과 대조해 시험에 박음.
- **measure 를 새로 더할 때**: `artifact.measures_present` 가 선언 밖·빠짐을 둘 다 거부 → 새 이름을 MEASURES 에 넣으면 끝난 산출 단독 재검사가 깨짐. graft 만의 이름은 GRAFT_MEASURES 로 갈라 둠.
- **병합**: safetensors 머리(8+n 바이트)를 그대로 쓰고 data_offsets 순서로 텐서 흘려 씀 → 색인·샤드 이름·대상 밖 바이트 같음. 대상 층 BF16 만.
- **실측 ㉠**: Gemma-12B it 에 r256 어댑터 — 병합 160초 · 전체 322초 · 병합까지 RSS 4.2GB, 종료 검사 포함 49GB(매핑) · delta_kept 중앙 1.011. vLLM 0.28 은 `VLLM_USE_FLASHINFER_SAMPLER=0` + PATH 에 venv bin 없으면 ninja 오류([[project-vllm-flashinfer-jit-ninja]]).
- **v1 선례**: `/home/dsm/repo/tools/eval/chat_vector.py`(cv10 = 같은 식) · 분석 docs/research/2026-11-21_v1-merge-analysis.md(생성 설정 없이 서빙 → 추출 실패).
- **하네스**: `/usr/bin/time -v`·변수 든 명령은 격리 셸이 거부 → work/graft/*.py 하위 프로세스 감싸개로 rusage.

**How to apply:** 다음 graft 류(어댑터·병합) 회차는 이 흘려 쓰기 함수와 GRAFT_MEASURES 갈래를 재사용. 계약 질문 넷(§15.45) 답을 먼저 확인.
[[project-sft-t3s-adapter]] [[feedback-contract-literal-over-interpretation]] [[feedback-dont-cite-coordinator-as-contract]]
