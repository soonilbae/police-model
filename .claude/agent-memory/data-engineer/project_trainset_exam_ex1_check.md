---
name: trainset-exam-ex1-check
description: trainset exam(기출꼴 4지) 법령 건조 산출 검증 2026-11-25 — 구조 전수 일치, 정답 단서(발문 꼴별 어휘)·near 2195=시도 수·학습 뷰 좌표(지방세법 59 어긋남)·경찰 핵심 법령 과소
metadata:
  type: project
---

법령 fakepass 4,849 기록(9ac86195cde2) 독립 재구성: 정답·응답·원문 구간·변형 적용·장부 전부 일치(스크립트 /home/knpu/.claude/jobs/e23e1d7f/tmp/ex1/de/, common.py 가 기록·정제 문서 로더).

**Why:** 산출 집계 단서 measure 가 발문 꼴(neg 정답=거짓, pos 정답=참)을 섞어 상쇄 — 하여야/할 수 있 key_share 0.228 이 neg 0.29·pos 0.10 을 가림. 어휘 NB(문서 묶음 2겹): neg 44.5%·pos 53.9%(우연 25%), pos 양태 거짓만인 491문항은 「양태 낱말 없는 보기」 규칙으로 79%.

**How to apply:** exam 류 산출은 단서 검사를 발문 꼴별·어휘 단위(거짓 열 낱말 사법경찰리는 94/94·검찰총장은 97%)로 다시 잰다. origin 오프셋은 정제 문서가 아니라 학습 뷰(figure/table 제외) 좌표 — 지방세법 14,236 이후 +59 어긋남, 검증 시 찾기로 보정. near 장부 eval_similar 는 finish() 가 조합마다 세는 시도 수(문항 아님) — 발문만으로 적중하는 법령 18개·37(법령×문구), 사라진 실제 문항 수십 개; 발문 짧은 봉인 항목(len 20~51, scored 38·final_heldout 4)이 원인. 경찰 핵심 법령(경직법 3·경찰공무원법 7·집시법 3)은 근접이 아니라 held_out 경계로 과소.
