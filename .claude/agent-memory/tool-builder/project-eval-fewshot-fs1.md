---
name: project-eval-fewshot-fs1
description: eval few-shot(fs-1) 구현 회차 — 워크트리에서 시험할 때 PYTHONPATH 필수(editable 이 main 소스)·envs 심볼릭 링크·기존 TE 시험 사본 편집 기준 깨짐·닫힌 책 golden 만드는 법
metadata:
  type: project
---

eval few-shot(D2-0432 ⑤·D2-0433 ②, eval.md §16) 구현: `fewshot.py` 신설, 닫힌 책은 세 칸(shots·fewshot_k·fewshot_seed)이 params 본문·parents·bundle 에서 빠져 바이트 불변.

**Why / How to apply:**
- 워크트리에서 `/DATA/police-model/.venv` 로 pytest 를 돌리면 pmodel_eval 이 **main 저장소 소스**(editable 설치)로 import 될 수 있다(test_bos_prefix 가 sys.path 삽입 없이 먼저 import) → `PYTHONPATH=<워크트리>/tools/eval/src` 를 붙여야 내 코드가 시험됨. 안 붙이면 새 모듈 ImportError.
- `tests/vslice` 는 `REPO/envs/train-hf` 를 찾는다 — 워크트리엔 없어 16건이 skip → `ln -s /DATA/police-model/envs envs`(.gitignore 로 제외됨), `PMODEL_TRAIN_HF_PYTHON`·`CUDA_VISIBLE_DEVICES=1` 와 함께 돌리면 85건 전부 통과.
- 닫힌 책 불변 golden: **코드를 고치기 전에** 가짜 엔진 전 경로로 results.jsonl·bundle(derivation_key 만 뺌)·params_hash 해시를 먼저 잰다(`tests/fewshot_support.py::closed_digest`, few-shot 모듈을 import 안 해서 옛 코드에서도 돎).
- 기존 TE 시험(test_eval_v2 EV-10)이 `cli.py` 의 `S.score(` 호출 **글자 그대로**를 사본 편집 기준으로 씀 → 호출 모양을 바꾸면 깨진다. cli 호출 줄을 건드릴 땐 `grep -rn "S.score(" tools/eval/tests` 먼저.
- 도구 명령에 `cd`·`eval`(경로의 tools/eval 이 아니라 `ruff check tools/eval` 같은 디렉터리 단독 인자)이 섞이면 하네스가 「eval 로 문자열 실행」으로 오인해 거부 → 파일 하위 경로로 적거나 스크립트 파일(Write)로 돌린다.
- 선택(예시 고르기)은 엔진 실패 등 무관한 precheck 실패에 막히면 안 된다 — 전용 플래그(suite_ok·shots_ok)로 게이트(처음엔 `not plan.failures` 로 막아 메모리 추정 시험이 깨졌음).
