---
name: p2-clean-source-forms
description: P2 정제 설계 회차 1 실측(2026-11-01) — 위생 셀 전수/표본 스크립트, NFKC 자모, 태그 판정 오탐, 텍스트층 중복 거짓 양성, 각주 분리, 판 1 거부 분류
metadata:
  type: project
---

산출 문서 `docs/research/2026-11-01_cleaning-source-forms.md`, 스크립트·출력 `work/research/2026-11-01_cleaning/` (scan1.py=위생 셀, run_full.sh=전수, scan_gate.py, rules_candidates.py=이식 후보 순수 함수 3종, check_rules.py).

핵심 발견(재사용 가치):
- 국가기록물 깨진 자모 = 제공처 NFKC (NFKC(ㅇ)=U+110B, NFKC(ㆍ)=U+119E). 역표 94쌍 일대일. 전수 15.6% 문서. 복원 함수는 「초성+중성 이어진 열=옛 한글」을 보존해야 함(RAG/121 옛한글 보호).
- 「영문자 꺾쇠 낱말=태그」 판정은 KCI 20% 문서를 오탐(`<Abstract>`·`<Table 1>`); 121·RAG 의 `<NAME>` 은 가림 표지(대문자, `<ADDRESS>` 는 요소 이름이기도 함). 알려진 요소+속성 꼴로 좁히면 KCI 2/2,143.
- digit_recall 거짓 양성: `국가보안법 조문별해설.pdf` 는 이웃 쪽 텍스트층이 같음(105쌍) → 쪽 단위 0.49, 중복 처리하면 0.994(0.85 미만 175쪽→0). 판정 시 page_parts 글을 출력에 포함해야 함.
- pdf2md 는 각주를 page_parts 로 md 밖에 뺌(학술지 8.6%·KCI 9.9% 글자) — 학습 글에 없음.
- 구매도서: numbered(80%)는 책이 아니라 섞인 문단 낱개(재묶음 불가), unscramble(20%)만 id 연속+같은 메타 10문단 묶음.
- 판 1(prep) 거부 이유: 보존 목록 sources 가 admrul/law/precedent 뿐, provenance≠human 10원천, md_docs 형식 8, 문서 0건 12, train=deny 11, list() 전량 적재.
- 샤드 앞 표본은 정렬 편중(국가기록물 PUA 표본 1.0% 대 전수 6.5%) — 결정 수치는 전수로.
- 함정: `pkill -f` 로 자기 셸이 죽음; `pgrep -f 패턴` 대기 루프는 자기 명령줄에 걸려 안 끝남.

**Why:** 사람이 정제 계약 값을 정할 때 쓰는 근거. **How to apply:** 정제 계약·구현 검증 때 위 수치를 기준선으로(`scan1.py` 전수 재실행 ~20분, 14병렬).
