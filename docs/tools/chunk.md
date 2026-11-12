# chunk — 조각 도구(구현 메모)

> 계약 정본은 [`docs/design/generation-common.md`](../design/generation-common.md) §G2(조각)·§G2.3(파일럿 표본 `chunk-sample-1`)·§G2.4(measures·tool.toml 초안). 이 문서는 **구현 회차(2026-11-12)** 가 적는 구현 절이다.

## 구현한 것

`tools/chunk/` — 명령 `split`·`sample`, 이미지 `pmodel/data-cpu`(메인 .venv), 결정적(`determinism = deterministic`, sample 만 시드). 공용 사본: `_frame.py`·`prepview.py`·`_vendor/*` 는 derive 와 바이트 같음, `mdsyntax.py` 는 derive `typechecks.py` 의 방언 함수 사본.

## 설계 범위 안의 결정(구현자)

1. 수준 표: 법령·행정규칙(`doc_kind`·`source` 가 law·admrul 로 시작) = article(`## `) → item(원문자 ①…) → paragraph → line → sentence. 그 밖 = paragraph → line → sentence. 상한 이하가 될 때까지 가장 굵은 수준부터 내려가고, 조각은 인접 덩어리를 상한까지 탐욕으로 묶음. `boundary` = 그 조각의 끝을 자른 수준(마지막 = `doc`).
2. 표·코드 울타리는 쪼개지 않고 상한을 넘으면 `oversize_block` 으로 셈(실데이터 매뉴얼 40 문서 표본: 조각 최대 5,500자 — 큰 표 하나. `chunk.max_chars` 를 지키지 못하는 조각이 있음을 알림).
3. `qa_context` 문서는 조각이 없음(장부 `qa_context`) — CPT 원천 문서가 아니므로. 제외 라벨은 `excluded_<이유>`.
4. **방언 위반 처리**: 학습 쪽 보기 글(prep 가 span 을 자른 뒤)이 이미 md-v1 위반(표 열 수 어긋남)인 문서는 실데이터에서 나옴. 조각이 새로 만든 위반만 postcheck 실패, 물려받은 몫은 `chunk.counts.dialect_flagged` 로 셈(데이터 결함이 파이프라인을 세우지 않게). **prep 쪽 확인 필요**: `police-manual-md-clean` 의 marks 로 자른 보기에서 표 구분 줄이 깨진 문서(예: manual1031.pdf).
5. sample 의 `limit` = 입력 조각을 id 로 정렬한 앞 N.

## v1 에서 가져온 것 / 버린 것(D2-0054)

v1 에 조각 모듈은 없음(v1 은 문서 통째로 재서술). 가져온 것: 「짧은 글은 거의 복사가 됨」 하한(500자)·판례 단위 분포 감시 아이디어. 버린 것: 문서 통째 입력, 상태 전이 계약.

## 시험

`python -m pytest tools/chunk/tests`(메인 .venv) — 덮음 성질(무작위 200 문서)·표·코드 보존·split 종단·재현(다른 루트에서 content_id 같음)·sample CK-06(시드 음성 대조: 시드 무시 대역을 진짜 postcheck 가 잡음)·CK-07(소관부처 필드 vs 제목 「경찰」)·공용 사본 일치.
