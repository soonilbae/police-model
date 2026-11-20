---
name: qcsheet 건조 실행 검증 2026-11-20
description: eval qcsheet 열린 범위(벤치 7·held:case) 독립 재계산 전부 일치, 남은 지적 3건(KoBBQ id 누출·koifeval 매개변수 열쇠 없음·KCL law_current 없음), 스크립트 위치
metadata:
  type: project
---

qcsheet 건조 산출(벤치 7종 640행 + held:case 285행) 수지·표본·행순서·row_id·정답 칸·지문·선거름·measure 를 독립 재계산해 전부 일치. 음성 대조(seed 바꿈)는 행 순서·표본 id 가 달라져 탐지됨.

**Why:** 시트가 정답 모르고 풀기의 재료라 rows 에 정답 힌트가 새면 판정이 무의미.
**How to apply:** 지적 3건 — ① KoBBQ item_id 의 `-amb-`/`-dis-` 가 정답(알 수 없음 여부)을 100% 예측(rows 의 item_id 에 노출, 78,848 전수) ② koifeval key.gold 에 instruction_id_list 만 있고 kwargs(metadata.src.kwargs)가 없어 scorer_params_ok 점검 재료 없음 ③ KCL(민법) 행에 law_current 점검 없음(규칙 파일은 기출·KBL·KMMLU-Pro 법률만). 스크립트: /home/knpu/.claude/jobs/e23e1d7f/tmp/qc1/de/ (common.py·v_bench.py·v_case.py, NEG=seed 로 음성 대조). 셸에서 heredoc·`eval/` 끝 경로가 도구 거부될 수 있어 스크립트 파일로 실행.
