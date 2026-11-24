---
name: project-ckpt-d2-0675-instruct-nll
description: ckpt 봉인 예외 D2-0675(지시 모델 손실 관문 기록만): 같은 관문이 네 곳(import·forward_recomputes·gate 칸·gate_recompute)에 흩어짐·사유 칸은 판정 바꿀 때만·status 1시간·골든 대조 틀
metadata:
  type: project
---
2026-11-24 ckpt 기준 손실 범위(NLL_RATIO_MAX 0.8) 봉인 예외 — 커밋 5000e72(worktree 브랜치).

- **같은 관문이 네 곳**: engines/hf.forward_report(생산) · verify._forward_problems(postcheck 재셈) · gate._carried_cells 왕복 칸 · verify.gate_problems(gate_recompute). 한 곳만 고치면 import 는 통과해도 postcheck·gate 에서 막힘 → 규칙 함수 하나(probes.nll_exempt)로 모음.
  **Why:** 조율자 지시는 「hf.py 한 곳」이었지만 실제로는 넷. **How to apply:** ckpt 관문 상수를 grep 해 모든 판정 지점을 먼저 센다.
- 바이트 불변 요령: 새 칸은 판정을 실제로 바꾼 때만(손실 ≥ 0.8) 적음 → 옛 산출·범위 안 산출 바이트 그대로, `[compat] compatible_from = 2` 로 소스 지문 변경만 덮음. meta_shape 는 keys 정확 일치라 선택 칸을 명시 허용해야 함.
- 골든 대조 틀: git archive 기준 사본과 워크트리에서 ckpt 시험 전체를 `--basetemp` 로 돌려 manifest 있는 폴더끼리 파일 sha·content_id·measures 대조(tmp/ckfix/golden_cmp.py) — 46 산출 같음.
- 음성 대조: 사본 트리(tools/ckpt 만 복사, 나머지 symlink)에서 규칙 함수를 False 로 → 종단 시험이 원래 증상 문구로 실패.
- `pmodel status --json` 이 시험과 겹쳐 돌면 1시간(기준) 걸림 — 끝난 run 은 「끝남(호환 …)」 이유 글로 바뀌는 게 정상, 진짜 실행 중인 다른 단계는 두 실행 사이에 상태가 바뀜(무관 차이).
- 관찰: gemma-4-12b 기반 0.163 대 -it 1.510(균일보다 나쁨) — 사람이 거짓 경보로 판단했지만 큰 격차라 반입 뒤 첫 평가에서 지시 모델 출력 확인 권장.

[[project-ckpt-gemma4-adapter]] [[project-ckpt-verdict-d2-0398-fixes]]
