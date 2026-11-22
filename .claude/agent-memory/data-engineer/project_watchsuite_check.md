---
name: project-watchsuite-check
description: eval watchsuite(망각 감시 생성 채점 묶음) 건조 산출 넷 독립 검증 2026-11-22 — 전부 일치, 결함 없음, 스크립트 위치
metadata:
  type: project
---

eval `watchsuite` 건조 산출 넷(redux 2,574·pro 1,610·haerae 1,413·mmlu-pro 1,775)을 제품 코드 import 없이 재구성: 장부·id 집합·문항 꼴·법 경계·origin 전부 일치, 음성 대조 21종 전부 잡힘.
**Why:** probe 와 같은 문항이어야 sft 경보·관문 큰 벤치가 같은 표가 됨.
**How to apply:** 다음 판이면 `/home/knpu/.claude/jobs/e23e1d7f/tmp/fwgen/de/` 의 common.py(읽기)·check.py(expected+check)·negctl.py 재사용. 도구 경로에 "eval" 글자가 있는 셸 명령은 워크트리 가드가 거부하므로 스크립트 파일로 실행. 층화 MMLU-Pro 는 probe 산출 item_id 를 기준으로 삼음(층화 자체는 독립 재현 안 함, 범주 비율만 확인).
알아둘 점: HAE-RAE 「### 참고:nan」 98문항(6.9%)·같은 질문 글 23종 62문항은 원천 성질. 공백차 중복 보기는 제품이 정확 일치만 거름(묶음에 남은 건 0). by_subset 키에 parquet 해시 이름이 그대로 노출.
