---
name: project-examgen-eg2-check
description: examgen EG2 가짜 엔진 건조 산출 검증 2026-11-26 — 수지·레코드 독립 일치, 독립 자(실데이터 44문장)로 본 egrules 오탐·놓침, measures 거짓 0, tmp/eg2/de 스크립트
metadata:
  type: project
---

수지·레코드 꼴·statement=anchor 에 edit 적용 글·장부(units 7·calls 38)·토큰 합·manifest sha 전부 독립 재계산 일치(결함 없음).

찾은 것(전부 코드 변경 아닌 제안): ① `eg.checks_ran` 이 전부 탈락(전부 abstain·전부 neg_only 등)한 실행을 postcheck 실패로 만듦(declared_match 가 skip 이라) ② `_strip_particle` 이 관형사형 어미 은/는/을 을 조사로 봐 지급받은→지급받을 이 trivial(오탐) ③ number 단위 목록 밖(mm→km) 놓침·15일→150일 10배 경계 통과 ④ measures: `by.gen_kind.anchors` 항상 0(거짓 0)·`counts.c1` 이 abstain 한 단위에 4건(연쇄)·`assess.point_miss` 가 label same 에도 셈·`c1_pass_first` 가 assess 단계 탈락을 안 셈 ⑤ `gen.attempts`=단계 줄 수(재시도 없이도 2).

**Why:** 한 단위의 첫 탈락 이유 하나만 세야 장부 dropped 와 counts 가 맞는다. 건조 산출의 7문장은 모두 통과하게 지어져 이 경계들을 못 봄.
**How to apply:** 후속 examgen 회차(EG3 이후)에서 같은 측정 재확인. 스크립트·제안 순수 함수는 /home/knpu/.claude/jobs/e23e1d7f/tmp/eg2/de/ (adv.py 손수 짝 55·eg_proposals.py·sample.py 실데이터 추출). 실데이터 표본은 승인 law-clean 5d7fc3014a2d·precedent-clean 202ba460530d 에서 reserved 속성 없는 문서만, 속성 파일은 문서마다 줄이 있고 값 {} 가 보존 아님.
