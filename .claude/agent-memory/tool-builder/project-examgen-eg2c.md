---
name: examgen-eg2c
description: examgen EG2c 닻 과목·조 상한 — run_key 에 source_digest 가 들어 「기본값이 옛 거동이면 run_key 불변」은 거짓, 생성 도구는 params.py·plan.py 가 unit_key 닫힘 지문 안, trainset src 고침은 재빌드 중 풀을 낡게 함
metadata:
  type: project
---
EG2c(2026-11-26) 회차에서 배운 것:
- **run_key 성분 = 규칙 판·단계·도구 판·계약 판·명령·source_digest·params·inputs**(pmodel_core/recipe.py plan). 도구 src 를 한 줄만 고쳐도 그 도구 모든 단계의 run_key 가 바뀜 — 조율자 지시 「새 파라미터 기본값이 옛 거동이면 run_key 불변」은 params 만 본 전제. 끝난 run 을 지키는 길은 tool.toml `[compat]`(compatible_from·commands — 비교는 source_digest·판을 뺀 params·inputs) 뿐.
- `[compat]` 에 명령을 넣을 때 위험: **아직 다시 짓지 않은 옛 산출**(params·inputs 가 같음)도 「끝남(호환)」으로 보여 재빌드가 건너뛰어짐 — EX1e 직후 trainset exam_pool 이 그 경우라 trainset 고침을 패치로 보류(배선만으로 되는 길 보고).
- 생성 엔진 도구는 요청 쪽 플러그인(`eg.units` = plan.py)의 import 닫힘 지문이 unit_key 에 듦 — params.py 가 닫힘 안이라 **파라미터만 더해도 unit_key·content_id 가 바뀜**(피할 수 없음). 옛 거동 증거는 content_id 가 아니라 「레코드·단위 줄이 unit_key·t_start 말고 같음」(cmp_out.py). `_partial` 이어 받기는 출력 derivation 키마다라 run 사이 캐시 손실은 없음.
- 과목 「형사법」은 trainset 과목 표가 짓지 않음 — 목표 비중을 풀 안 과목으로 다시 나누면 조용히 흩어짐 → measure not_in_pool 로 드러냄.
- 셸 하네스: heredoc 으로 worktree 밖 파일 쓰기 + git 복합 명령은 거부 → Write 로 스크립트, git 은 단독 명령.
**Why:** 다음에 「run_key 불변」 조건이 붙은 도구 고침에서 같은 오해·같은 함정.
**How to apply:** 고치기 전에 그 단계들의 현재 상태(`output/_runs`·ps)와 [compat] 명령 목록을 먼저 보고, 낡음이 불가피하면 패치 보류 + 선택지 보고. [[project-examgen-eg2b]] [[project-trainset-t8-leak-d2-0555]]
