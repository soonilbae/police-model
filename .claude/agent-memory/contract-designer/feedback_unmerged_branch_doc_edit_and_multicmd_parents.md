---
name: feedback-unmerged-branch-doc-edit-and-multicmd-parents
description: 미병합 가지가 문서 끝 절을 덧붙이는 중일 때 master 쪽 계약 고치기(맞닿은 3줄 피함) · 명령 여럿이 한 [[produces]] 를 나누면 어느 명령에 없는 parent 는 optional · 구현 기록과 계약 문안 맞대기
metadata:
  type: feedback
---
2026-12-03 T3 감사 D2-0930 계약 몫(eval.md §42 · sft.md §42.28 · types · sft tool.toml)에서 굳힌 것.

1. **미병합 가지가 §N.9 를 덧붙이는 중이면** master 에서 §N.1~N.7 만 고치고 §N.8 마지막 줄(가지 hunk 의 문맥 3줄)은 건드리지 않는다 — 고치면 병합 충돌. `git diff master...<가지> -- <문서>` 로 hunk 문맥을 먼저 본다. 설계 범위 결정 추가는 해당 소절 안에 「(D2-xxxx TAn)」 꼴로.
2. **한 `[[produces]]` 를 명령 둘이 나눌 때**(train-adapter·export-adapter) 한 명령에만 있는 입력의 parent 는 `optional = true` — 필수면 spine `parents_for` 가 다른 명령 산출에서 ValueError. tool.toml 은 run 열쇠 재료가 아님(`source_include` = src 뿐) → 열쇠 불변.
3. **계약을 구현 기록에 맞출 때 근거는 가지 코드에서 직접**: 잠금 파일 상수(`genflow.LOCK`)·의미 대조 함수(`AutoConfig.to_dict` − `_name_or_path`)·캐시 색인 조건(`pass` 일 때만 `keyindex.record`)·환경 변수 범위(LoRA 일 때 작업 프로세스만)를 grep 해 문안에 씀. 구현 기록이 인용한 결정 번호가 장부와 다를 수 있음(D2-0924 ↔ 실제 D2-0925) — 장부 행을 직접 확인.
4. 구현 없는 precheck 항목 이름은 tool.toml 에 넣지 않고 계약 문서에 「구현 대기」 + tool.toml 주석으로만(오류 이름은 같은 뜻의 다른 도구 이름 재사용 — rights_store_denied).
5. recipe.yaml 은 1.2MB 로 CI 큰 파일 상한(1MiB) 이미 넘음(주석 약 31%). config 는 `config/*.yaml` 분할 선례가 있으나 recipe 분할은 spine 일.

관련 [[feedback-unmerged-adapter-contract]] [[feedback-remote-endpoint-gen-contract]]
