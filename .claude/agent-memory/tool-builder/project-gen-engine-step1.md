---
name: project-gen-engine-step1
description: 생성 엔진 이행 단계 1(gc-3) — own 반복이 기준 장부 사슬 100% 재현, replay 샌드박스 사고(_versions.jsonl), 기준선은 8건, 워크트리 시험 실행법·하네스 제약
metadata:
  type: project
---

생성 엔진 이행 단계 1(deepagents 제거·`packages/pmodel-gen` gc-3·`replay` 엔진, 2026-11-14) 회차에서 배운 것.

- **own 반복은 처음부터 맞았다**: 조사 P §2.5 의 36줄 + 옛 경로 동작 목록(마지막 호출 강제·글 답 뒤 한 번 강제·`call_limit` 상태 = turn≥상한 또는 hit_last·인수 깨진 호출은 호출로 안 셈·도구 오류 글 2종)으로 rephrase 1,531 사슬·3,197 차례, qagen 1,218 사슬·1,683 차례 요청이 100% 같았다. 최종 답 도구 정의는 `tools=[도구들…, 최종]`·최종 파라미터에서 title/description 제거·설명 「최종 답 — 이 도구를 불러 답을 냅니다」.
- **replay 샌드박스 사고**: 샌드박스 출력 루트에 기준 출력의 `<도구>/<이름>/` 항목을 심볼릭 링크로 걸었더니 새 산출이 `_versions.jsonl`(덧붙이는 파일)을 링크를 통해 **진짜 output/ 에 덧붙임**. 두 파일 마지막 줄을 지워 복구(내용 같음, mtime 만 바뀜). **Why:** 덧붙이는 파일은 링크하면 안 된다. **How to apply:** 샌드박스는 디렉터리 항목만 링크·파일은 복사, 실행 뒤 `find output -newermt <시작시각>` 로 손댄 곳 0 확인.
- `upstream.revoked` 는 조상 manifest 를 출력 루트에서 찾으므로 샌드박스는 출력 루트를 통째로 비춰야 한다(입력 몇 개만 링크하면 「확인하지 못함」으로 거절).
- 기준선 계약 시험 실패는 6건이 아니라 **8건**(fx2 소스 범위 단언 `== [src]`·sc00 frozen 골든 6줄 누락). 재감사·장부의 「6건」을 옮기지 말고 `packages/pmodel-testing` 전체를 먼저 돌려 셀 것.
- 워크트리에서 계약 시험을 돌리면 메인 .venv 의 editable 설치가 **메인 체크아웃의** `pmodel_testing`·`pmodel_core` 를 가리킨다 → `PYTHONPATH=packages/pmodel-testing/src:packages/pmodel-core/src` 필수(없으면 내 수정이 안 보임).
- 엔진을 상대 import 모듈로 쪼개면 도구 시험의 `monkeypatch.setattr(G, "이름", …)` 은 엔진 내부 호출에 안 먹는다 — 엔진 모듈(`flow.clean_generated`·`quotes.verify_quote`·`cells.judge.verify_quote`)을 직접 패치하도록 시험을 고쳐야 한다.
- `tool.toml [errors]`·`[measures]` 가 정본이고 errors.py·meaning.py 는 `toolspec --sync-copies` 로 생기는 사본(방향 주의). 생성 뒤 메인 ruff 로 format.
- 하네스: `git` 이 든 명령은 다른 명령과 `&&`·`;` 로 못 묶는다. 긴 heredoc python 도 종종 「too complex」 — 스크립트는 Write 도구로 work/scratch 에 쓰고 `python3 -I 파일` 로 실행. 워크트리 밖(/DATA/police-model/work 등)에는 Write 불가(Bash 로만).
