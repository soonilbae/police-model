---
name: pilot-gates-and-enum-placement
description: 변환기 회차에서 겪은 셋 — 파일럿이 상류 사람 승인에 막힘, types.toml 열거값이 엉뚱한 목록에 들어감, 호출 하나를 없애자 다른 판정이 조용히 무너짐
metadata:
  type: feedback
---

① `pmodel run <단계> --sample` 은 레시피 입력이 `@approved` 라 상류 산출물(예: ingest admrul raw/text)이 사람 승인 전이면 끝 코드 7 로 막힌다. 개발 경로(`pmodel tool`·손 꾸러미)로 돈 파일럿은 ref 꼴·산출물 이름이 달라 전체 실행의 승인 근거가 못 된다. 저장소 루트 pmodel.toml 은 여러 팀이 함께 쓰는 기계 설정이다 — **절대 지우거나 옮기지 않는다**(2026-10-23 「example 복사 → 끝나면 지움」 습관이 다른 팀 실행을 두 번 멈춤). 없으면 example 을 복사해 두고 그대로 남긴다. 줄을 바꿀 때는 그 줄만 고친다.
② contract-designer 가 types.toml 에 flag 를 넣을 때 정규식이 파일의 **첫** `triage_flags`(raw_files — ingest 계약)에 맞아 엉뚱한 목록에 들어갔다. 조율자가 `grep -n <값>` 으로 줄 번호를 보고 잡았다.
③ 조판 시간 때문에 엔진 `info` 호출을 「어디서도 부르지 않음」으로 없앴더니, 그 결과로 DRM 을 가리던 XLSX 경로가 보안 파일을 「깨진 파일」로 잘못 분류했다(계약 안 두 문장 충돌). 재파일럿 diff 로만 드러남.

**Why:** 2026-10-23 hwp2md 회차(게시판 26번). ①은 파일럿 직전에야 알아 사람 보고가 「승인 → 운영 경로 파일럿 재실행」 두 걸음이 됐고, ②는 ingest 판에 닿을 뻔했다, ③은 시험이 전부 통과한 뒤 실물에서 나왔다.

**How to apply:** 회차 시작 때 `pmodel status` 로 상류 승인 상태를 보고 사람 몫이면 첫 보고에 올린다. types.toml·enum 편집 뒤에는 값마다 `grep -n` 으로 블록 자리를 확인한다. 계약이 호출·단계를 없애면 그 결과를 쓰던 곳(판정·분류)을 목록으로 받아 시험을 붙이고, 재파일럿은 반드시 이전 산출과 문서별 diff 를 낸다(data-engineer `c_diff_artifacts.py` 선례). 관련: [[freeze-before-verify]] · [[verify-child-reports-yourself]]
