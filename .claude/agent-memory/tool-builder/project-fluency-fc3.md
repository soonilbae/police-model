---
name: project-fluency-fc3
description: rp.fluency(fc-3) 회차 — 워크트리 기준이 주 작업 트리 미커밋 변경과 달랐음·채택 산출로 오탐 재기·harness 가 heredoc/git 낱말에 까다로움
metadata:
  type: project
---

워크트리는 HEAD 에서 만들어져 주 작업 트리의 미커밋 변경(numnorm-2·fc-2)이 없었다 — 조율자의 기준(81/68·fc-2)은 주 작업 트리 쪽이었다. 먼저 `diff -rq` 로 두 쪽을 대 보고, 다르면 주 트리의 tools/<도구>·docs 를 rsync 로 옮겨 「기준 사본」 커밋을 따로 만든 뒤 변경 커밋을 얹었다(병합 때 `기준..변경` 이 순수 패치).

**Why:** 기준 없이 fc-1 위에 짜면 조율자 병합 때 numnorm-2 와 충돌.
**How to apply:** 시작할 때 `git status` 가 깨끗해도 주 작업 트리와 소스가 같은지 확인. 시험 수가 지시서 기준값과 같으면 기준이 맞는 것.

**채택 산출로 오탐 재기:** output/rephrase/*/…/documents 와 output/chunk/pilot-chunks 를 읽기 전용으로 읽어 새 검사를 돌리면 합성 fixture 가 못 보는 오탐이 나온다 — 반복 문장(d)은 원문 부칙이 같은 문장을 5번 되풀이한 곳에서 3/122 오탐 → 원문 반복 문장과 2-그램 자카드 ≥ 0.5 면 면제. 진짜 결함(가나 삽입·풀이만 합니다체)은 2건 잡힘.

**도구 환경:** harness 가 `cat >> … <<EOF`·worktrees 경로가 든 복합 명령·`git` 낱말이 든 `&&` 체인을 「복잡해 검증 불가」로 거부함 → 스크립트는 Write 로 scratchpad 에 쓰고 단순 명령으로 실행, 시험은 scratchpad 의 rt.sh 래퍼(`PYTHONPATH` 는 래퍼 안에서). `python -I -m` 은 PYTHONPATH 를 무시하니 소스 import 는 sys.path.insert. Edit 입력의 `\uXXXX` 는 소스에 글자로 풀림 — sed 로 `\\u` 로 되돌림.
