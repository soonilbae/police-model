---
name: sft S2 검증 2026-11-21
description: sft 구현 회차 S2(preflight·어휘 포함·⑨) 독립 검증 — 수지·계획·⑨ 독립 일치, 어휘 포함 3짝 통과, 열린 문 3건(① 칸 없음 pass·⑨ 평균차 둘 다 None pass·merges 미비교)
metadata:
  type: project
---

스크립트 /home/knpu/.claude/jobs/e23e1d7f/tmp/de/s2de1~9.py (1·2 어휘, 3 인코딩·임베딩 행, 4 vocab_inclusion 음성, 5·5b plan 독립 재계산, 6 ⑨ 독립 채점, 7 judge·preflight_same 음성, 8 ②③ 독립, 9 8B·14B 행 노름).

- 어휘: Qwen3 4B·8B·14B 기반⊂지시, 공통 id 같음, 더한 4개(151665~8 `<tool_response>`·`<think>` 등) < 151936·충돌 0. BPE merges 는 직렬화만 다름(문자열 대 쌍 목록, 값 같음). 인코딩 일반 문장은 id 열 같고 `<think>`·`<tool_response>` 글자가 있을 때만 다름(지시 판은 한 토큰).
- 기반 판 151665~8 행: 4B 임베딩 노름 0.357 동일(채움), 8B·14B lm_head 도 상수(0.401/0.286) — 미학습. 지시 출발은 학습됨.
- 도구 함수 vocab_inclusion 은 어휘·id 만 비교(merges·pre_tokenizer 미비교), 음성 8종 잡음.
- plan·report·measures 수지 전부 독립 일치(tokens 6504·loss 2484·pack_fill·tok/s 530.8·memory 0.507). mfu·메모리는 declared 매개변수 2.5M(실제 2,435,696) 기준.
- 열린 문: judge ① too_long_share 칸 없으면 0 으로 읽어 pass · check_5b 평균 차·개발 차 둘 다 None 이면 pass · equipment.lora 칸 누락 보고서가 lora None 과 같아 통과 · pfc manifest.parents·report.inputs 에 probe 없음(계약상 제어 입력).
- ⑨ 독립 채점: bf16 autocast 와 ref_logprobs 최대 차 0.0, fp32 8e-4, 보기 2토큰 48개 포함. 무작위 모델이라 정확도 ≈ 우연·1·2위 간격 최소 4e-4(변별력 약함).
- forget.py = cpt 원본에서 docstring·import json·read_probe 만 뺌, probescore = Watcher._score 의 self.* 풀이(n_lines=len(n_opts) 동치). 벤더 사본 sha 머리글 일치.
