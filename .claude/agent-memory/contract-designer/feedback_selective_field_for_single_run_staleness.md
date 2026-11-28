---
name: feedback-selective-field-for-single-run-staleness
description: 봉인 도구 예외로 「한 모델 산출만」 규칙이 갈릴 때 — compat 은 명령 단위라 run 하나만 낡게 못 함; 새 경우에만 생기는 선택 칸으로 옛 바이트를 지키고 그 칸이 하류 입력 content_id 를 바꿔 낡음을 드러내게; 재실행은 --rebuild-compatible
metadata:
  type: feedback
---
2026-11-28 ckpt 봉인 예외 2(지시 모델 BOS 접두 = 채팅 틀 머리, D2-0716 ②) 계약에서 배운 것.

1. **[compat] 은 명령 단위**(`runner._compat_why`: 판 범위 + commands + params·inputs·rights 같음). 코드가 바뀌어도 규칙이 갈리는 run 하나(gemma-4-12b-it 반입)까지 「끝남(호환)」으로 보임 → 그 run 은 `pmodel run <단계> --run <id> --rebuild-compatible`(spine.md §5.20 ②)로 조율자가 다시 실행. 승인 철회는 관문 자동 승격(gate_passed) 산출엔 쓸 승인이 없음.
2. **하류의 낡음은 입력 content_id 로만 드러남**: 반입을 다시 해도 토크나이저 산출 바이트가 같으면 content_id 가 같아 하류 섞기(mix blend — compat 명령)가 「끝남(호환)」으로 남음. 그래서 **새 경우에만 생기는 선택 칸**(tokenizer-audit.json `bos_prefix`, checkpoint.json `bos.source`)을 둠 — ① 옛 경우 산출 바이트 그대로(골든 대조로 compat 증명) ② 새 경우만 content_id 가 바뀌어 하류가 「낡음(상류 판 변경)」 ③ 등록부 kind 를 모르는 소비자(mix 는 토크나이저 산출만 받음)에게 조건의 기록이 됨. 값 `empty_string` 같은 기본값을 칸으로 적지 말 것(모든 새 산출 바이트가 바뀜) — D2-0675 `nll_ratio_not_gated` 와 같은 꼴.
3. **소비자 이미지 확인**: mix 는 `pmodel/data-cpu`(= .venv — pmodel.toml 에 없으면 sys.executable) 라 jinja2·transformers 없음 → 소비자는 칸 꼴·id 대조만, 틀 렌더 대조는 생산자 postcheck(train-hf)에.
4. 영향 산출 전수: `find output -maxdepth 4 -name manifest.json | xargs grep -l <content_id>` 로 부모 대조(1,449 개 몇 초). 단계 status 는 `pmodel status --stage <s> --json` 이 단계당 수 초~2분 — 기준선을 먼저 떠 둠(model_gate 처럼 이미 낡은 run 을 구현자가 자기 탓으로 오해하지 않게 기록).

**How to apply:** 봉인 도구·compat 명령의 규칙을 「일부 입력만」 바꾸는 계약이면 — 갈리는 산출 목록을 실측 → 선택 칸으로 바이트 보존 + 하류 낡음 경로 → 처분은 --rebuild-compatible 하나 추천. 관련 [[feedback-sealed-lineage-tool-extension]] [[feedback-same-name-alias-is-wiring]] [[feedback-gemma-lora-wiring-traps]]
