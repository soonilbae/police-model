---
name: project-mix-ndb
description: mix 판 15 MX-ndb(2026-12-04): ndb-1 근접 지문 차단 — fixture 질문 글끼리 숫자만 달라 서로 근접해 하나 심으면 줄줄이 걸림 · 기대값은 pbench 출처 판정으로 · 근거 해시는 (from,id) 학습 순서
metadata:
  type: project
---

- **fixture 근접 연쇄**: sft·rl·blend·overlay fixture 의 질문 글은 「[src:nnn] … 질문 n …」 꼴이라 글자 5-그램 MinHash 밴드로 서로 근접 → 지문 하나 심으면 수십 건이 걸림(rl 쌍 전부 걸려 산출 0 → share_unmet, 되새김 전부 걸려 replay_insufficient). 심을 기록은 **따로 지은 긴 글**로 넣고(human_extra·task_extra·monkeypatch pair_rows/selfgen_rows), 기대값은 `ndb_support.record_hit`(pbench gen.near_human 출처 직접 호출)로 셈.
- 공용 사본은 생성기 방식(`nearcopy.sync_copies/copies_diff` — ast 조각, ClassDef 포함) + `toolspec --check` 에 연결. 판 상수 시험은 모듈 최상위 `CONTRACT_VERSION =` 이름만 봄 — 다른 값이면 이름을 바꿀 것(NA_CONTRACT_VERSION).
- 조율자 추가 조건(plan-reviewer 141636Z·141912Z): 두 갈래 비교·재사용 근거 = (from, id) 쌍을 학습 입력 순서대로 이은 해시(`*_pairs_ordered_sha256`), 정렬 id 해시는 보조 · 허용 판정은 (from,id) 단위 · 짧은 글은 공용 함수 실제 분기(skip_reason — exact_max_chars 안 씀).
- 기존 실패(이 회차 전부터): mix typechecks.IS_A 사본에 qgen_* 없음(MX-qg 몫). 스냅숏 시험엔 tests/·uv.lock·.git 함께 복사해야 환경 실패가 안 섞임.

[[baseline-from-archive]] [[contract-literal-over-interpretation]] [[negative-control]]
