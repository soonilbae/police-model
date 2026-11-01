---
name: project-ingest-n-full-run-check
description: AI Hub 17종·경찰 3 전체 수집 점검 2026-10-31 — 장부·독립 셈 전부 일치, 구매도서가 2026 기출 적중(질문 틀 거짓 양성, 최장 공통 39자), 스크립트 work/ingest-n/de3
metadata:
  type: project
---

work/ingest-n/de3/ : a_manifest.py(manifest 대 디스크·sha 10·장부 식·권리), b_count.py <원천>(원천 독립 셈, ujson 파일 단위), d_outputs.py·d_mrc.py(샤드 줄 수·글 통계·오프셋 전수), e_rawidx.py(raw 색인 전 파일 대조), o_full.py(전체 말뭉치 겹침 — 일꾼 8·37분·프로세스당 1.07GB), v_verify2.py(적중 쌍 최장 공통 길이 재계산), s13_overlap_rule.py(MIN_RUN 45 규칙 후보). 결과 work/ingest-n/overlap/REPORT_full_corpus.md.
- 20원천 rc 0, 보존식(레코드·파일) 전부 0, raw 색인=실제 파일 전수(크기), sha 표본 0 불일치, 권리=sources.toml. 출력 16.2GB(예상 38.8), 소요 합 7.0h(예상 79.4h), 실제 벽시계 3h51m.
- 독립 셈 일치: 121 3,025,095(원본 388,718·typeA 1,352,403·typeB 1,283,974), 책 57,425,505·재배열 중복 11,227,252(blake2b 문단 해시, 버킷 파일), mrc151 split_conflict 115,930/906문서, 기록물 1,853·107, RAG 청크 819,058×4.
- ㉡ 어긋남: 위키문헌 판결 제목 정규식 실제 6,234(기준선 5,521 오기 — WL09-00-05 713 이 같은 꼴), 공공 민원 상담 9,133(키 기준 9,132 + 한 키에 두 글), tech 5세션 빈 발화로 통째 parse_error, mrc151 중복 1(records_without_output 로 셈).
- 겹침: 시험 원천 보존분(heldout) 적중은 구매도서뿐 138문항 — 최장 공통 ≤39자, 질문 틀 표현. polqa_v1 528문항 최장 47자. 벤치 KBL 최장 217자(법령 인용). 짧은 줄기는 앞 12자 해시 후보로 바꿔야 전체 말뭉치에서 돈다(줄기마다 find 는 불가).
**Why:** 다음 전체 실행·재대조의 기준선. **How to apply:** 겹침은 o_full.py 한 번(8 일꾼 37분), 길이 하한 규칙이 도구에 들어가면 verify 단계 생략 가능.
