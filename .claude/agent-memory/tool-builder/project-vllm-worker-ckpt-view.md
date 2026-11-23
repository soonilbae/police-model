---
name: project-vllm-worker-ckpt-view
description: respgen·eval vLLM 작업 프로세스 첫 GPU 막힘(D2-0650 ③): 진짜 사망 원인은 vLLM 기록기가 표준 출력(JSON 통로)에 씀 — 토크나이저 config 오류는 vLLM 이 삼킴; 보기 폴더+fd 떼어 내기, PYTHONPATH 글롭 함정
metadata:
  type: project
---

2026-11-23 respgen_law 첫 GPU 실행 `JSONDecodeError`. 조율자 진단은 「tokenizer/ 에 config.json 없음」이었으나 로그를 끝까지 보니 그 ValueError 는 vLLM `get_tokenizer` 가 `contextlib.suppress` 로 삼킴 — **부르는 쪽을 죽인 건 vLLM 기록기 기본 출력(VLLM_LOGGING_STREAM=ext://sys.stdout)이 JSON 줄 통로에 섞인 것**. 둘 다 고침: `build_ckpt_view`(model/·tokenizer/ 심볼릭 링크 임시 폴더, 채팅 틀은 tokenizer/ 만) + `_protocol_stream`(fd 1 사본을 통로로, fd 1→stderr).

**Why:** 표준 출력으로 주고받는 작업 프로세스에 무거운 라이브러리(vLLM·tqdm·C 확장·자식 프로세스)를 올리면 언제든 통로가 더럽혀짐. 진단을 그대로 받으면 증상 하나만 고치고 다시 막힘.
**How to apply:**
- 「작업 프로세스가 JSON 을 못 읽음」 류는 실패 로그의 첫 예외만 보지 말고 어느 예외가 삼켜졌는지(suppress)·누가 stdout 에 썼는지 끝까지 봄. CPU 재현: infer-vllm 에서 `vllm.logger.init_logger(...).info()` 가 stdout 에 나오는지.
- 실 체크포인트 CPU 확인: `envs/infer-vllm/bin/python -I 스크립트` 로 AutoConfig·AutoTokenizer·vllm `get_config`·`get_tokenizer` 를 원래 경로 대 보기 폴더로 비교(GPU 없이 수 초).
- 하네스: `PYTHONPATH=tools/e?al/src` 처럼 **환경 변수 대입 안의 글롭은 안 펴짐** → main editable 사본이 import 되어 새 함수 AttributeError. `E=ev; E=${E}al; W=$PWD` 로 절대 경로.
- heredoc 로 문서에 덧붙이는 명령은 「too complex」로 거부 → Write 로 tmp 에 쓰고 `cat >>`.
[[project-respgen-r1]] [[project-eval-gen-v1v2]]
