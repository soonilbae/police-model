---
name: ingest-v10-tests
description: ingest 계약 판 10(언어 허용 목록·graded 묶음·장부·외삽·끝 화면) 시험 — test_v10_*·v10_lib, 판 9 틀 재사용, 작은 fixture 에서 외삽 Δ=0 함정과 상수 대조
metadata:
  type: project
---
2026-10-29 판 10 시험(구현자와 동시 — 돌려 보니 구현이 이미 서 있었음). 파일: `tools/ingest/tests/test_v10_{language,ledger_group,checks_screen}.py`, 공통 `v10_lib.py`(v9_lib 위에 합성 corpus: Aya 8행·oasst2 15행·SQuARe/Nemotron 같은 질문 다른 응답), 제품 변이는 `fixtures/v9_te/mutation_check.py` 번호 10~23(판 10).

- **장부 오라클 접기**: 공유 오라클 `pmodel_testing.origin_rules.RECORD_EXCLUDE_REASONS` 는 판 9 까지라 `register_only_language` 를 모름 → v9_lib.ledger_problems 가 register_only 로 접어 넘김(판 9 시험 19개가 이것 때문에 빨개졌음). packages/pmodel-testing 목록 갱신은 그쪽 몫(이번엔 손대지 말라 해서 보고만).
- **외삽 식 함정**: 작은 fixture 는 기저 = 표본 peak(Δ=0)라 `기저 + Δ×배율` 이 배율을 구분 못 함 → `ledger.extrapolate` 를 손으로 푼 상수로 직접 대조(시그니처 `extrapolate(sample, wall, rss, *, stage, rss_base_mb, id_rss_mb, docs, per_shard)` 에 결합). 큰 fixture(3파일×12000행, 6000행 표본)는 ㉠ qa 기저 257.6·표본 peak 302.3 → 외삽 525.8 vs 전체 실측 596.1(−12%)로 Δ>0 이지만 환경마다 흔들려 시험으로 못 박지 않음.
- **square 열 확인 「가운데」**: 확인이 묶음(question_/response_)별 첫·끝 이라 파일 둘씩인 기본 fixture 로는 변이가 안 잡힘 → 묶음마다 셋이 되게 파일을 더해야 가운데가 생김.
- 끝 화면 시험은 shim(`--sample files:1,rows:2` 를 extra 로)만. spine `pmodel run` 끝 화면은 spine 회차 몫. cli.py 에 문안 사본이 있고 시험은 cli_ko.toml 에서 서식을 만들어 stdout 에 포함되는지 봄.
- **Why:** 구현자 선언 일치만이 아니라 목록 밖 언어가 새거나 응답이 키에서 빠지는 결함이 이름으로 잡혀야 함. **How to apply:** 다음 판도 입력 깨뜨림 + 산출물 변조 + src 변이 세 겹.
