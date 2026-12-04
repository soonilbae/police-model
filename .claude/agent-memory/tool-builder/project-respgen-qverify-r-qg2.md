---
name: project-respgen-qverify-r-qg2
description: respgen R-qg2(2026-12-04) qverify 구현 — 짜임·가짜 끝점·계약 빈칸(qv.balance 작은 n·used_in_sft 닫힌 목록 밖·files 없음·O/X 렌더)·ndb-1 원본 부재·작업 트리 동시 수정
metadata:
  type: project
---
R-qg2(respgen 판 5 qverify, 계약 14판 D2-1045) 구현 회차에서 알게 된 것.

- 짜임: qgrun 과 같은 `Builder` + `drive(B, fetch)` — fetch = 끝점(qvcalls.run_phase 덩이 부분 산출) | 장부(사후 검사 qv.recheck). 단계 = blind → blind_b(cpt 코드 1→2) → uniq → axes, 각 단계 결측은 `<단계>.r<n>` 으로 씨앗 + 1000×(시도−1). 거름(차단·ndb → xmode → 근접 중복 → 문서 간 → 자리 고르기)은 호출 없음.
- 장부 줄에 끝점 서빙 이름(model)·지연·재요청 수를 넣지 않음 — 요청 sha 는 `model` 뺀 몸통(사후 검사가 끝점 없이 다시 지음). 형식 사전 점검 결과는 모듈 전역 PROBE(시작 전 검사 → 실행 같은 프로세스).
- 가짜 끝점: tests/qverify_fx.FakeVerifier — 구조 출력 이름(qv_blind 등)으로 종류를 가르고 [응시자에게 보이는 글] 로 정답 표를 찾음. 합성 qgen 은 다른 자리에 같은 질문 글을 내므로 `_unique()` 로 보이는 글이 하나인 후보만 손잡이 대상.
- 하위 프로세스 run 은 env 를 V.env 로 넘기지만 같은 프로세스 사후 검사(QR.postcheck_dir)는 monkeypatch 로 PMODEL_RESPGEN_FAKE_NDB=1 필요.
- 계약 빈칸(보고함): qv.balance(±5%)는 작은 n 에서 성립 불가 — SFT 4지 합성 run 이 실패 · 사유 used_in_sft 가 qg_drop_reason 밖 · qgen_verified_jsonl 에 files 없음(구현이 qverify.json·calls 더함) · O/X·단답 렌더 글 미정 · ndb-1·ndb-text-1 공용 사본 원본(mix MX-ndb) 없음 → inputs.leak_rule 이 시작을 막음.
- 회차 중 다른 작업자가 같은 작업 트리에서 engines/fake.py 를 고치고 Codex 시험 병합(D2-1046 — qgen 바이트 골든 tests/fixtures/qgen)이 들어옴. 골든 갱신은 cost 보정분만(차이 확인 뒤).
관련: [[project-respgen-qgen-r-qg1]] [[feedback-contract-literal-over-interpretation]] [[feedback-report-dont-fix-contracts]]

## R-qg2 보강(2026-12-04 · 계약 15~19판)
- qv-bal-2 = 새 모듈 qvbal.py(정수 정확 이항 — 부동소수 경계 흔들림 없음). 머리 qverify.json 에 `balance` 칸(경보 포함)을 둬서 qv.recheck 의 머리 재조립 대조가 자동으로 덮음 · qv.balance 는 B 재조립 뒤(검증 전 후보 수는 B.items 에서).
- 합성 SFT 4지 5개는 정답이 모두 유일 최장(c=m=5) → 최장 경보가 실제로 켜짐 — 경보만 기록·산출은 냄을 보여 주는 자연 사례.
- 감사 표본 사후 검사는 「⊆ 채택」이 아니라 A.draw 를 처분 줄·seed·resolved_config audit_n 으로 통째로 다시 돌려 대조(QR.audit_findings — qanswer 도 같이 씀). 음성 대조: 같은 경로 안 치환 + 경로 해시까지 맞춰도 잡힘, audit_findings 를 monkeypatch 로 끄면 시험이 실패함을 확인.
- meta.gen 필수 칸: generator 는 name 만(family 는 부모에 없음 — plan-reviewer 131115Z). types.toml record 는 `family?` 로, doc 줄과 바이트 대조 시험은 주석 괄호 제거 + family? 치환 두 군데만 허용.
- 같은 회차 뒤이은 조건 7건(리뷰 125910Z~133053Z)이 연달아 옴 — 감사 층 추출식(21판: A audit · B audit-b · C audit-c 사유별 비례, 끝수 큰 사유부터·동률 이름순), C 칸 {population, n, wrong_drop: null, out_of_scope} · false_drop null(미판정), qanswer 사유 answer_failed 하나 + 꼬리표 qa:p1/p2:<원인>(1차 주장 대조 탈락은 qa:p1 만), 지문 목록 판 leakprint-1b + near_dup 을 NdbRule 에 전달. 이렇게 조건이 연달아 올 때는 매 조건 뒤 respgen 두 시험 파일만 돌리고, 끝에 전체를 한 번 돌림(전체 2분 30초).
- 가짜 31B 기본 1차 출력은 답 줄이 없음(no_answer_line → 2차) — teacher_correct 경로가 필요하면 손잡이 `first:answer=<정답>|think`.
