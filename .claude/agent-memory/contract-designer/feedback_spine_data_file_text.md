---
name: feedback-spine-data-file-text
description: spine 패키지 안에 문구·표 데이터 파일(.toml 등)을 둘 때 — 분야 어휘 오라클이 그 파일도 훑고, 문장 정본은 파일 하나·코드는 키 집합의 정본으로 가른다
metadata:
  type: feedback
---

spine(`packages/pmodel-core/src/pmodel_core/`) 안에 데이터 파일을 두면 `pmodel_testing.static.domain_vocab_hits` 가 .toml·.md·.json 까지 훑는다 — 한국어 문장에 법령·판결·경찰·범죄 같은 낱말이 들면 계약 시험이 깨진다. 문장을 쓴 뒤 그 함수로 0 을 확인한다.

**Why:** 2026-10-22 P0 spine 2회차에 CLI 화면 문구를 `spec/cli_ko.toml` 로 뺐다(코드 줄 상한 6,000 절약 — 데이터 파일은 measure_loc 에 안 셈). 문장 정본은 파일, 키 집합(문제 코드·인자·상태 목록)의 정본은 코드로 두고 둘의 같음을 시험 폐포로 묶었다.

**How to apply:** 문구·이름 표를 데이터로 뺄 때 ① 「표 키 = 코드의 닫힌 목록」 폐포를 시험 항목으로 적고 ② 런타임에 표에 없는 키·빈 자리표시가 명령을 죽이지 않게(대체 문구·`<?이름>`) 규칙을 적고 ③ 사람용 출력 누출 검사의 금지 집합을 표에서 만들게 한다. status 같은 관찰 명령의 끝 코드는 「보고를 끝까지 냈나」로, 단계별 사유는 `show <단계>` 의 끝 코드로 — [[feedback-spine-contract-constraints]] 와 함께 본다.
