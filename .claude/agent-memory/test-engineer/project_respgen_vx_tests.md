---
name: respgen-vx-contract-tests
description: respgen Vertex 인증(G5.5 ⑥) 시험 test_vx_contract.py — google-auth 위치·변형 사본 하네스·발견 결함·시험 함정
metadata:
  type: project
---

tools/respgen/tests/test_vx_contract.py (구현자 test_vx_auth.py 위에 ⓐ~ⓕ 전수·음성 대조 15개). 스크래치패드 neg.py 로 소스 사본 변형 15개 전부 잡힘 확인.

**google-auth**: 어느 로컬 파이썬에도 없음 → 스크래치패드 `gaside`(pip --target 사본) 를 PYTHONPATH 로. `.venv/bin/python` 이 pmodel_mix 등 전 꾸러미를 갖춤(시스템 python3 는 test_qg_mass_b label_copy 가 모듈 없어 실패 — 환경 탓). google-auth 없으면 gcp 시험 전부 skip.
**Why:** 실행 이미지에만 있다는 지시 — 재현하려면 gaside 필요. **How to apply:** 시험 돌릴 때 `PYTHONPATH=<scratch>/gaside .venv/bin/python -m pytest`.

**하네스**: run_gcp = `python -I -c` 앞머리에서 TOKEN_URIS·URL 정규식을 같은 프로세스에서 바꾸고 socket.connect·getaddrinfo 기록(ⓕ). `src=` 로 변형 사본 지정. BlindFail(FakeVerifier 하위) = 형식 점검은 정상, 맹검 호출만 400/401/403 되비침(요청 몸통에 합성 원문이 실리는 단계 — probe 단계 실패로는 원문이 요청에 안 실려 검사가 공허함).
**발견 결함(보고함)**: 맹검 단계 본 요청 401×2·403 이 endpoint_auth_failed(exit 2) 아니라 internal_error(exit 1) — qvcalls.Sender.one 이 다시 올리고 qvrun 이 F.Fail 로 안 바꿈(bearer 도 같음, 선행 결함). xfail(strict).
**함정**: 프로젝트 id 정규식 최소 6자(5자 아님) · probe 단계에서 400 은 'connect(endpoint_unavailable)' 로만 접혀 메시지에 응답 글이 안 감 — 되비침 변형은 403 `_auth_failed` 자리를 깨야 잡힘 · 매 실행에 PMODEL_RESPGEN_FAKE_STUDENT/NDB 환경 필요.
