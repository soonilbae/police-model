---
name: project-gen-v25-cross-judge
description: 생성 도구 판 2.5(rephrase·qagen) — 교차 판정(paired_models)·gpt-oss 요청 칸·점검 목록 판정·새 C1 리플레이 방법과 함정(수치·하네스 제약·ruff 사고)
metadata:
  type: project
---

판 2.5: 같은 모델 판정이 감사 결함 33~87% 를 통과시켜 ① 교차 판정(env PMODEL_PAIRED_ENDPOINT, 판정 칸 전부가 판정 모델·자기 호출 장부) ② 판정을 고정 점검 목록(`checklist` 가 verdict 앞, check_judge 가 빠짐→parse·ok=false+pass→fail 강제) ③ C1 새 검사(rp.conditions/table_rows/format_artifacts, qg 지시어·형식·후보 거르기 qk-3) ④ 인용 맞춤 공용화.

**Why:** 라벨 대조 수치(판정 통과분 기준) — rephrase 5/12 TP·0/18 FP(conditions 4 + artifacts 1), qagen 12/20·0/11(C1 8 + 후보 거르기 4). 감사 결함의 큰 몫(빠진 문장 등)은 구절 개수 검사로 안 잡힘 — 새 판정이 맡아야 하고 오프라인으로는 못 잼.
**How to apply:** 리플레이 재료 = `work/p3-baseline/audit2/{key,sheet,labels*}.jsonl`(sheet 의 prompt_seen_by_judge 에서 원문·후보 정규식으로 추출) + `output/<도구>/*-units.*/<해시>/{units,calls}`(zst, gen-agent 파이썬 `-I`, 마지막 턴 tool_call args 에서 text). 새 검사는 먼저 프로토타입(/tmp)에서 라벨 대조 → 채택 산출 전수로 걸림 비율·눈으로 사례 확인 → 코드 이식. 숫자만 붙은 한글(`112타격대`) 거르기는 「110점」·「128비트」 오탐으로 폐기. 「위 ~」·「동법」 지시어는 글 안 앞부분에 가리키는 말이 있으면 풀린 것으로 봄. 판례 날짜 거르기는 후보를 38% 줄임(조율자 결정 사항).

**도구 환경 함정:** 이 하네스는 heredoc(`python3 - <<EOF`)·`git -C`·여러 `&&` 에 git 이 낀 명령을 자주 거부 → 패치는 Write 로 /tmp 스크립트를 쓰고 `python3 -I 스크립트`, 시험은 `/tmp/rt_one.sh <도구> <pytest 인자>`. 시험 실행기는 PYTHONPATH=tools/<도구>/src:work/p3-baseline/pyt, pyt 에 py.py 링크 필요(pytest 가 `import py`). **ruff format 을 src 디렉터리 통째로 돌리면 _vendor 가 바뀜(또 했음) → `git checkout -- _vendor/*`.** 공용 gencore/factcheck 는 rephrase 에서 고친 뒤 `cp` 로 qagen 사본(바이트 같음 시험 QG-10).
