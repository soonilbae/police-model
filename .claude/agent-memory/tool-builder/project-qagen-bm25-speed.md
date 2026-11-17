---
name: project-qagen-bm25-speed
description: qagen 큰 원천 느림(2026-11-17) 원인은 BM25 rank_of 전수 점수(논문 487만 문장 질의당 13.5초·색인 30.7GB) — 순위 같게 MaxScore 가지치기로 고친 법·재는 법·재개 캐시 함정
metadata:
  type: project
---

2026-11-17 논문·판례 대량이 한 코어 100%·33GB 로 7배 느렸던 회차(커밋 5fdc05b).

- **원인**: `qakit.Bm25.rank_of` 가 질의마다 모든 문장 점수(글자 2-그램 흔한 낱말 = 문장 백만 개). `bm25_k: null` 이어도 순위가 레코드 `meta.gen.bm25.rank` 에 기록돼 생략 불가 → 순위가 같게 빠르게 해야 함. 질의당 시간은 색인 문장 수에 비례(매뉴얼 28만 243ms, 논문 487만 13.5초).
- **고친 법**: 낱말별 array 역색인 + MaxScore(위 한계 = 최대 낱말 수·가장 짧은 문장, 여유 1e-9) + 남은 후보만 옛 식·같은 set 순회 더하기 순서로 다시 셈 → 동점(색인 번호 순)까지 비트 같음. 후보마다 뗀 낱말을 위 한계 큰 순으로 bisect 하며 한계를 좁히는 단계가 없으면 오히려 느려짐(매뉴얼 341ms). 자기 점검 도구는 BM25 를 안 돌려줘 `retrieval=False`.
- **재는 법**: 원격 없이 `work/bm25perf/`(gitignore) — bench.py(옛/새 src 를 인자로, 같은 시드 질의 pickle 대조), prof_slots.py(실제 params.json + `_plan_slots` 로 실 자리 만들고 text_checks cProfile), rec_ranks.py(대량 산출 레코드 기록 순위 재계산 — 가장 강한 동등성 증거), diag2.py(색인 pickle 2.7GB 로 재빌드 없이 반복). 옛 코드는 `git archive HEAD tools/qagen`(pack 포함 필수).
- **질의 길이 주의**: 문장 전체를 질의로 쓰면 실제보다 2배 느림 — 실제 질문 중앙값 58자(매뉴얼 채택), QLEN=60 으로 재야 현실적(논문 평균 296ms).
- **재개 캐시**: `_partial/<단위 장부 열쇠>/calls/<호출 열쇠>.json` — 폴더 열쇠에 소스 지문, 파일 이름은 요청 바이트 열쇠. 코드를 바꾸면 폴더가 달라져 지난 호출 재사용 안 됨(파일을 새 폴더로 옮기면 맞을 구조).
- 준비 단계의 나머지 큰 몫은 `build_doc_pool`(입력 전체 extract_candidates, 논문 10% 229초) — 범위 밖으로 남김.
