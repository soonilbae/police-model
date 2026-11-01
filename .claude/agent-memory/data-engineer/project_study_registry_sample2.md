---
name: project-study-registry-sample2
description: 연구용 보존 목록 새 코드 표본(id-registry-study-v0/246afa34f06b) 점검 2026-11-01 — 독립 재구현이 단위·group_id·measure 전부 일치, 전체 실행 예측(끌려올 기록 40), 스크립트 de4
metadata:
  type: project
---

새 표본 246afa34f06b(§17.12 구현)은 de4/s1.py(독립 재구현)가 1차 몫·보존 기록 2,072·group_id 전수·measure 칸을 정확히 재현, 재실행(rerun4.sh) 바이트 같음. 옛 표본 8c70cffb3318 과의 차이 = 신뢰성 벤치 eval_use 300 + 형사법 group_closure 3(019 판결과 같은 사건번호인 요약 문항) + group_id 174개 이름 바뀜(묶음 합침, 단위·사유 불변).

**Why:** group_id 가 바뀐 174 중 163 은 016 — 같은 원문서(src doc_id)의 다른 context_id 문서가 같은 지문 해시라 새 지문 간선이 묶음으로 이음(단위는 이미 같아서 passage_record_edges 0 이 맞음, 문서 §17.12 ③ 「결과가 바뀌지 않는다」는 라벨 기준으론 바뀜). 나머지 11 은 사건 간선(원천 사이 14 간선·묶음 11 합침).
**How to apply:** 전체 실행 점검 때 ① 끌려올 기록 예측 40(115 15·형사법 13·019 12; 문서 ② 어림 39 + 사슬 1) ② 전체 measure 예측 cross_source_case 2,693·same_source 4·passage 543 (de4/s6.py) ③ 옛 전체 판 기준 사건 열쇠 갈라짐 36(019↔115 24·019↔형사법 12)·지문 해시 갈라짐 0 (s8.py) ④ 도구 link 열쇠 = 독립 열쇠 636,804 기록 전수 일치(s9.py — .venv python -I + sys.path 로 도구 함수 호출) ⑤ 기출 대조: corpus/polqa JSON 은 엄격 JSON 아님 → 정규식으로 문자열 추출(s5.py), 보존 기록 본문과 기출 15자 창 겹침은 법조문·법리 인용(연속 최대 62자)이라 도구 문제 아님 ⑥ 승인: config.local 의 옛 승인(8c70…)은 spine status 에서 null 이 아니라 「승인됨」으로 보여 `pmodel run holdout_ids` 를 권하지만 도구 precheck 가 거부(도구 소스·qa_domain·eval_use_sources 다름) — status 가 낡은 승인을 못 거름(ux 지적). 새 표본 id 를 적은 값은 precheck 통과(pre5.sh, --precheck-only 2분+).
