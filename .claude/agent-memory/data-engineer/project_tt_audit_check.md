---
name: project-tt-audit-check
description: 학습 도구 감사 TT1·TT3·TT4 고침(cpt/sft 골든 기준 대 작업) 독립 검증 2026-11-22 — 전부 통과, 스크립트 위치·함정
metadata:
  type: project
---

2026-11-22 검증: cpt 전체 학습 데이터 430/430 같음(남는 diff = 소스 지문이 든 state/progress.json sig 2 + preflight plan/report), LoRA wd 0 / 전체 0.1 (한 장 optim.pt·분할 DCP), 대상 밖 텐서 26개 병합본 전수 init 일치(대상 층 182/182 다름), 음성 대조 work 잡음 base 놓침, sft 데이터 97/97 같음, 점검 plan 과 measures 일치.
**Why:** 소스 한 글자 고침이 content_id·resolved_config·manifest·progress.json sig 를 전부 바꾸므로 「바이트 같음」은 메타(logs·manifest·measures·resolved_config)와 progress.json 을 빼고 본다.
**How to apply:** 스크립트 `/home/knpu/.claude/jobs/e23e1d7f/tmp/tt/de/` (common.py·r1~r5). 함정: (1) 골든 json 이 아니라 status.json 의 역할→경로로 디스크를 직접 대조(기준·작업 content id 가 달라 상대 경로로 맞춤) (2) 음성 대조는 manifest sha·size 까지 고쳐도 merkle content_id 는 못 맞춰 두 트리 모두 files_listed 2건이 남음 — lora_merged 줄 유무로 판정 (3) resolved_config.yaml 은 # 줄 빼면 JSON (4) 워크트리 격리 에이전트는 heredoc·긴 복합 명령이 거부됨 — 스크립트는 Write 로.
