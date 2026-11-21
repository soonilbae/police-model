---
name: project-cpt-c2-engine
description: cpt C2 엔진(문서 경계 마스킹·융합 손실·시퀀스 첫 BOS): transformers 묶인 시퀀스 마스크는 캐시가 켜지면 조용히 꺼짐·재계산은 forward 훅을 안 거침·Qwen3.5 선형 주의는 위치 번호로 못 끊음·FSDP 뿌리는 감싼 모듈
metadata:
  type: project
---

cpt 구현 회차 C2(2026-11-21, docs/tools/cpt.md §15.20).

**알아낸 것:**
- transformers 5.19 는 위치 번호가 0 으로 돌아가면 블록 대각 마스크를 만든다(`masking_utils.find_packed_sequence_indices`) — 단 attention_mask 없음·**캐시 없음**일 때만. eval 모드 기본 use_cache=True 면 DynamicCache 가 생겨 마스킹이 **조용히 꺼짐**(앞 문서를 바꾸면 뒤 문서 로짓이 바뀜). 학습 모드도 use_cache 기본값이 True 라 같은 위험 → 모든 순전파에 `use_cache=False` + 학습 전 자기 점검(앞 문서 바꿈 → 뒤 문서 은닉 변화 비교).
- 활성값 재계산(HF GradientCheckpointingLayer, use_reentrant=False)의 다시 계산은 **forward 훅을 거치지 않음** — 재계산이 걸렸는지 세려면 `layer.forward` 를 감싸야 함(훅으로 세면 1 회로 보여 「안 걸림」으로 오판).
- Qwen3.5(`qwen3_5_text`, 선형 주의 섞임)는 위치 번호로 문서를 못 끊어 마스킹 자기 점검 실패(켬 0.22 vs 끔 0.33) — doc_mask 켜면 엔진이 거부. 사람 모델 선택에 걸리는 사실이라 보고에 올림.
- 융합 손실을 따로 부르면(lm_head 직접) FSDP2 뿌리 묶음의 순전파 훅을 건너뜀 → 손실 계산을 감싼 nn.Module(LossLM)을 뿌리로 fully_shard. 저장은 안의 모델 state_dict.
- 마스킹 켜면 시퀀스마다 유효 표지 수가 달라 「조각 평균의 평균」이 장 수에 따라 달라짐 → 걸음 표지 합 ÷ 걸음 유효 표지 수(분할은 × world, FSDP 가 평균으로 줄이므로). fp32 에서 한 장·1·2 순위 손실 곡선 1e-6 안.
- C1 판 3 경로 보존 증명: git archive HEAD src 로 같은 입력을 옛/새 코드 두 번씩 → 가중치 sha 같음, trace 는 step_seconds 뺀 줄로 정규화해 골든(c2_v3path_golden.json).
- 하네스: `cd 하위폴더 && python3 - <<EOF` · 파일 끝 `cat >> <<EOF` 거부 → /tmp 에 스크립트 쓰고 절대 경로로. 산출물 이름에 밑줄 불가(`c2-fsdp_n` → ManifestError).

**How to apply:** C3~C5 에서 엔진 순전파를 더 만들면 lossfn 의 `_forward_kw`(use_cache=False)를 거치게 하고, 마스킹 관련 변경은 자기 점검·`docmask` 음성 대조(break_cache)로 확인. 새 모델 구조를 받을 땐 FUSED_LOSS_MODEL_TYPES 에 넣기 전에 c2_driver identity(소프트캡 뺀 사본 음성 대조 포함)를 그 구조로.
