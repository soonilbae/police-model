---
name: project-training-audit-tt-fixes
description: 학습 도구 감사 TT1·3·4·5·6·7·10·11 고침 회차: 열쇠 밖 값은 「관문 있으면 정체 안(OMIT_IF_DEFAULT), 없으면 파생 칸 logs」·spine [compat] 은 명령 단위라 틀로 못 좁힘·shake_types 한 줄 requires·status 막힘 분기
metadata:
  type: project
---

학습 도구 감사 고침 회차(2026-11-22, cpt.md §15.30 · sft.md §34 · D2-0624).

**알아낸 것:**
- cache_ignore 값을 정체 안으로 옮길 때 끝난 run 을 지키는 법 = 도구의 `ADDED_PARAMS_OMIT_IF_DEFAULT` 에 넣기(기본 null 이면 params 해시에서 빠짐). 그 값을 한 명령만 받으면(preflight 만) 다른 명령 정체 불변. 단 resolved_config 의 `params_hash_excludes` 목록이 바뀌어 모든 산출의 resolved_config·manifest 메타는 다름 — 소스 지문 변경과 함께 [compat] 로 덮음.
- spine `[compat]` 은 명령(commands) 단위 — 같은 명령의 틀(frame 파라미터)로 좁힐 수 없음. casegen first_look: 새 소스가 옛 generate 산출을 `inputs.ledger_plan` 으로 거부 → first_look 은 증거가 아니라 「옛 산출 없음」으로만 성립(주석에 조건 적음).
- 계약 시험 장치 `shake_types` 는 `requires = [` 뒤에 끼워 넣기 하나로 여러 줄·한 줄 꼴 모두(TOML 배열 끝 쉼표 허용).
- status 화면 `cli.py` 막힘 분기는 `s.runs` 가 「run 마다 따로 계획해 모두 막힌」 경우에도 채워짐(D2-0414) → `all(state == blocked)` 로. 같은 할 일 줄은 이어진 것끼리 한 번.
- 기준 트리 사본에서 시험 탐침을 돌리면 음성 대조가 싸다(새 탐침 파일을 tmp 에 복사 + PYTHONPATH=기준 트리 src).
- 하네스: `cd … && git archive … && tar …` 복합·`cat > f <<EOF` + 다른 명령은 거부 → git 명령은 단독, 스크립트는 Write 로. `until … pgrep -f "<패턴>"` 은 또 자기 매칭(세 번째) — 결과 파일 존재로만 기다림.

**How to apply:** 열쇠 밖 값이 측정값을 바꾸는 지적이 오면 먼저 「그 값에 기대는 관문이 있나」를 grep(edges.*) — 있으면 정체 안, 없으면 파생 칸을 logs. [[project-cpt-c4-preflight]] [[project-train-tr6]] [[project-sft-s4-segments]]
