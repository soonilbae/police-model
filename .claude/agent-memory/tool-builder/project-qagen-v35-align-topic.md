---
name: project-qagen-v35-align-topic
description: qagen 판 3.5(묶음 3.6, D2-0492 A): 사람이 부르는 판 ≠ pack.yaml version·주제 이름 결함 근본 원인(표본의 문서 제목)·첫 시도 생성 메시지 재구성으로 요청 변경 범위 재기·판정 반복+대조 표 선택 근거
metadata:
  type: project
---

qagen 판 3.5 회차(2026-11-15, D2-0492 ② 「A」): 주제 이름 안내 끔(`topic_name_hint` 기본 false) + 판정 대조 표(`qg.align`, 점검표 V5).

- **사람이 부르는 판과 묶음 version 이 다르다**: 장부·조율자는 「문답 판 3.4 → 3.5」라 부르지만 pack.yaml 은 엔진 이행 때 이미 "3.5"(선언만 바뀐 판)였다 → "3.6" 으로 올림. 같은 글자를 다시 쓰면 precheck `pack.version_bumped` 거부. **How to apply:** 판 올림 지시를 받으면 pack.yaml 의 지금 version 과 `git log -L` 이력을 먼저 보고 어긋나면 보고에 적는다.
- **주제 이름 결함(다음 절 제목)의 근본 원인**: `attach_topics` 의 문서 제목 = 입력에서 그 문서 첫 조각의 첫 머리글. 확인 표본은 문서당 조각 하나라 그 「제목」이 조각 중간의 절 제목(근거 문장 뒤)이었다(`lead_head` 는 비어 있음). 처음엔 「겹친 앞 조각」으로 잘못 짐작 — `check_lead.py` 꼴로 실제 `lead_head`·heads 를 찍어 보고 고쳤다. **Why:** 짐작한 원인을 문서에 적기 전에 재료 값을 직접 찍어 보라.
- **요청 변경 범위 재기(원격 0)**: `checks.Inputs(REAL_OUTPUT, QagenParams(**resolved_config.params))` 로 자리를 다시 짓고 `qgreq.user_prompt(su, None)` 를 장부 calls 의 gen·attempt 0·turn 0 사용자 메시지와 대조 → 옛 동작(켬)에서 587/587 바이트 같음(방법 검증), 끔에서 322 바뀜. 관대 재생(`work/qg36/tol_run.py`·`tol_drive.py` — sandbox + ReplayEngine.chat → TransportFailure)도 생성 첫 시도 265 적중/322 없음으로 일치, postcheck 까지 rc 0.
- **판정 방식 선택**: 조율자 추천(한 번 호출 + 짝 표) 대신 「도구 반복 + 짝 표」 — 문답에서 잰 유일한 비교가 반복→한 번 호출 결함 5.1%→10.8%(D2-0486), 다르게쓰기 개선은 짝 표에서 옴, 사람 결정 D2-0486 ②·D2-0488 ① 이 문답 반복 유지를 두 번 정함. 근거와 함께 보고(설계 범위 안의 결정).
- 점검표 항목을 더하면 `QJ_CHECKLIST_V4 = 전부` 로 정의된 상수가 깨진다 → V5 = 전부, V4 = 앞 8 로 고정. 옛 시험 핀 6 파일(묶음 판·skill 판·프롬프트 id·스키마 속성 순서·「여덟 항목」 글자·ALT_REQUEST 새 칸).
- 하네스: `git archive -o <상대 경로>` 거부 → `git -C <절대> archive … -o <절대>`. `cd X; python3 - <<EOF` 도 상대 경로 쓰기면 거부될 때가 있어 스크립트 파일 + 절대 경로로. 계약 시험은 다른 시험과 겹쳐 돌리면 18분(평소보다 김).
