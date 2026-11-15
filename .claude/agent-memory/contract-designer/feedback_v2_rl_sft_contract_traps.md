---
name: feedback-v2-rl-sft-contract-traps
description: 학습 과제 도구(trainset 류) 계약 함정 — 산출·소비 역할 이름 겹침, 사본 밖 데이터 파일, 보존 목록 기록·문서 단위 대조, 우연 정답률과 기권, smoke 상한 식 재계산
metadata:
  type: feedback
---

2026-11-15 trainset 판 1 감사(GE144~171)에서 막힌 것과 판 1.1 의 처리.

- **산출 역할 이름 = 소비 역할 이름 금지**: spine 은 parents 의 `from` 을 산출 역할부터 찾음(spec.py:503~508) → 다른 명령의 산출로 해석돼 로드 실패, 계약 시험은 같은 절 안 겹침만 봐서 못 잡음. 산출 역할은 따로(`bundle`).
- **검증기·엔진 사본은 `src` 아래 `*.py` 만**(gen_vendor.source_files) — 사전 검증 셋·표 같은 데이터는 .py 데이터 모듈로 둬야 사본·판 지문에 듦. 검증기 sha 는 정의 파일 본문만 → 공용 모듈을 쓰면 DEPS 로 지문을 넓힘(의존 없으면 옛 식 유지해 옛 산출 sha 보존).
- **보존 목록 대조 셋**: 문서 단위인데 `exclude_item`·항목 열쇠 null 인 단위(판례 3,238)는 상속 검사(doc,item 짝)로 안 잡힘 → 정책 무관 문서째 + 새 requires. 기록 단위는 doc_id 자리에 **기록 id** → QA 레코드의 source_doc_id(지문)로 대조하면 샘, qa_ref.qa_id 로.
- 우연 정답률 문턱(0.25)과 「답 없음」 RL 은 과제 단위로는 충돌 → 실행 단위(u/(u+a) < 0.25)로 정의.
- **결정이 시험에 반영됐다는 말도 식을 다시 셈**: D2-0491 「30초 × 도구 수」를 시험이 `30 × max(n, 20)` 로 옮겨 16개에서도 600 — 합 630 이 여전히 넘음. 결정 반영 보고를 받으면 그 상수로 ㉠ 재계산.
- 근접 대조는 sftgen 처럼 pbench `gen.py near_human` 사본(prep 은 20-그램이라 출처 아님). 진행 중 구현자의 작업트리 문서(`.claude/worktrees/<id>/docs/tools/…`)에 최신 처리가 먼저 있을 수 있음 — master 만 보지 말 것.

**How to apply:** SFT·RL·선호 쌍을 내는 도구 계약을 짓거나 판 올릴 때 위 다섯을 먼저 점검. 관련: [[feedback-verify-relayed-numbers]] [[feedback-concurrent-implementer-reads-draft]] [[feedback-new-tool-toml-before-impl]]
