---
name: project-respgen-vx
description: respgen R-vx(2026-12-05 §35.34·§G5.5) Vertex 인증 감싸개 — google-auth 시험 환경 꾸리기·라이브러리 refresh 가 계약 시험과 충돌·끝점 표지에 url 이 들어 재개 시험 포트 문제·qg-tally compat
metadata:
  type: project
---

- **google-auth 는 infer-vllm 잠금에 아직 없음**(2026-12-05). 시험은 `envs/infer-vllm/bin/python` + PYTHONPATH 에 scratch 두 자리: gen-agent site-packages 에서 google/auth·google/oauth2·pyasn1·pyasn1_modules·dist-info 사본(gaside) · .venv(3.14)의 pytest·_pytest·pluggy·iniconfig·packaging 심볼릭 링크(ptside). .venv 에는 cryptography 가 없어 gcp 시험은 건너뜀.
- **라이브러리 `Credentials.refresh(어댑터)` 를 쓰면 계약 시험이 깨진다**: 안쪽 재시도(지수 대기 3회)로 토큰 503 넷의 총 시도가 4 를 넘고, 서명문 aud 가 token_uri 가 아니라 구글 상수. → `google.auth.jwt.encode`(서명만 라이브러리) + 교환은 우리 urllib. 계약 문안 정렬 보고함.
- **끝점 표지 endpoint_fp 에 url 이 든다** → 기존 재개 시험(test_qverify::test_replay_deterministic_and_resume)이 재개 때 FakeVerifier 를 새로 띄워 포트가 바뀌면 이어 받지 않음. 같은 서버로 이으면 통과 ㉠. test-engineer 갱신 요청.
- spine 은 이미 gcp 표 키 `commands`(선택)까지 구현(acc34a36) — 계약 문안엔 없음.
- 소스 바꾸면 끝난 `qg_tally_cpt_qty`(qg-tally — [compat] 밖)가 낡을 뻔 → qg-tally 를 [compat] 에 더함(content_id 같음 · derivation_key 는 다름). 시험 둘(test_srw2_independent_contract·test_hidden_evidence_contract)이 compat 집합을 못박아 둠 → 갱신 요청.
- 돌고 있는 qgen 프로세스는 cli import 때 모든 주 모듈을 올려 두고, 엔진 작업 프로세스는 consts·engines 만 import → 끝난 뒤 한 번에 복사해도 실행 중 프로세스 영향 없음(그래도 새 모듈 먼저 복사). status 전후 낡음 45 → 45, respgen 0.

[[project-respgen-qg-mass-b]] [[feedback-src-change-stales-finished-stages]] [[feedback-contract-literal-over-interpretation]]
