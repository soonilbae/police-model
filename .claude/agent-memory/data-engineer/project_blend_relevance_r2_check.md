---
name: blend-relevance 판 15(df605cbc5f39) 검사 2026-12-03
description: 재생성 blend 수지·등급 15,857 전수·police_law 137·019 분류·경찰 문서 제외 사유 전부 일치, 예규 3건 고유 760토큰·019 폴더 오분류 256·registry 읽기 거부 미실시, r2_*.py
metadata:
  type: project
---

output/mix/blend-pilot-relevance-gemma-4-12b-base/df605cbc5f39 (앞 3373923416d1 과 부모 51개 동일, 설정만 바뀜). 스크립트 work/data-engineer/blend-relevance-2026-12-03/r2_*.py, 보고 REPORT-r2.md. 수지·등급 재판정(독립 규칙 박음, 어긋남 0)·police_law 137(경찰청 59+해경 37+특별법만 41)·019 2,336/4,018/2,405·표집 sha 규칙 위반 0 전부 통과.

**Why:** 경찰 문서가 원천별로 전부 들어간 건 아님 — 매뉴얼 1,170/1,283(중복 60·평가 겹침 18·뷰 비움 34), 교재 23/24·보고서 55/57(평가 문항 1건 겹침으로 문서째 제외), 예규 3/8 이고 남은 3건 고유 760 토큰(표 위주). 019 형사 사건 256건이 행정·민사 폴더라 비형사 등급(산출 안 7문서). 근접 중복 매뉴얼 때문에 같은 토큰열 문답 445묶음.
**How to apply:** 같은 산출 재검 시 r2_common(OUT 경로)·r2_s5(독립 판정기)·r2_s4*(clean-marks 로 제외 사유)를 재사용. 함정: ① `pbench/id-registry-*/units` 읽기는 권한 분류기가 거부(문항 id 포함 가능) — 다시 시도하지 말고 사람에게 허용을 물을 것 ② measures 판례 저관련 몫은 텍스트+2×줄 ③ corpus_meta.jsonl(648MB)에 전 코퍼스 메타 있음, 재생성 불필요 ④ `.venv/bin/python` 사용.
