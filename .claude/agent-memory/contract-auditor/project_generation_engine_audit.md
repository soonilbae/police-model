---
name: project-generation-engine-audit
description: 생성 엔진 설계 감사 — 판 1 GE1~GE27(2026-11-14 df7a2fc) · 판 2 재감사 GE28~GE49(4a3a233, D2-0472; GE28 단계 1 계획에 계약 시험 6건 없음·기준선이 시험 함수 단위라 replay.sent_zero 가려짐), 다음 GE50
metadata:
  type: project
---
## 판 1 (2026-11-14, df7a2fc, D2-0470·0471) — GE1~GE27
막음 GE1 검사 이름 바꿈 · GE2 replay 없음 · GE3 결함률 잴 자리. 고쳐야 함 GE4~GE15. 권고 GE16~GE27.

## 판 2 재감사 (2026-11-14, 4a3a233, D2-0472) — GE28~GE49
판정: GE1·4·5·6·8·10·12·13·14·15 해결, GE2·7·9·11 대부분, GE3 부분. 다르게 판단 둘(GE4 다양성 검사 쪽, GE11 (나) SFT 범위 유지) 타당.
- 막음 GE28: 설계 §E9.2 단계 1 에 계약 시험 6건(D2-0472 「첫 일」) 없음, 통과 기준 ④ 「기준선 대비 새 실패 0」이 시험 함수 단위라 이미 실패 중인 postcheck 범위 시험에 replay.sent_zero 가 더해져도 안 보임.
- 단계 1 고쳐야 함: GE29 postcheck 이름 범위(toolspec COMMON_POSTCHECK_SCOPE="artifact" 하나) · GE30 replay 의 EndpointInfo 출처·건너뛸 끝점 precheck·spine 이 키 env 를 넘김(network 는 명령 단위) · GE31 단계 1 _vendor/pmodel_gen 사본 시험 공백 · GE36 §E7.5 판 올림 규칙 vs 단계 1 계약 판 1 유지 · GE37 env PMODEL_<도구>_ENGINE 덮어쓰기(rephrase cli.py:117) · GE39 짝 산출 미지정(조각 e73261bd7a58·문항 a8d7992581b5), replay 산출 승인 대기 오염.
- 단계 2·3: GE32 select float 하나 vs 순위 칸 넷(units.py:1041) · GE33 개발 묶음 이질(audit8 감사자 하나·C1 탈락, audit6 key 없음, audit10·12 통과분만) · GE34 ROLE_LIMITS judge=1 vs D2-0468 ④ 두 모델 동시, 판정만 다시 하는 실행 길 없음 · GE35 생성 칸 비교에 결함률 기준 적용 불가 · GE38 c2_retry(요청) vs diversity_mode(검사) 기준 불일치 · GE40 끝점 0번 probe 줄(unit_id null)이 생성 끝점에도 감 · GE41 Q-E13 「기존 gen_audit 타입」 types.toml 에 없음.
- 권고 GE42~GE49(GN-10 대체 표시, ㉠ 오기 둘, Q2 미등록·status, 조사 실험 휘발, smoke 630>600, 닫힘 지문 모듈 단위, RELEASES 개발 중 판 올림, 두 단계 묶음 시험).
확인한 사실 ㉠: 지금 checker_version = 기준(rephrase c7ccb544c615+4b5598b7, qagen b1794ae73439 — envs/gen-agent 로 계산), skill 14/14·26/26·프롬프트 5/5 지문 같음, 기준 뒤 두 도구 src 커밋 없음, 끝점 0번 줄 장부마다 6, gen_failed 0, call_key 중복 0, rephrase n_candidates 3.
**How to apply:** 재감사는 GE 번호로 오면 바뀐 축만. 계약 시험은 `.venv/bin/python -m pytest packages/pmodel-testing/tests/test_contract_tools.py -q -p no:cacheprovider`.
