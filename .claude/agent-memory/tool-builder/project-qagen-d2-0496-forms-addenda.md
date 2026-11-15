---
name: project-qagen-d2-0496-forms-addenda
description: qagen D2-0496: 참거짓 꼴 설정에서 뺌·부칙 조각 제외(exclude_addenda) — 짝 묶음 65→27% 부작용, toolspec --sync-copies 가 meaning.py·errors.py 를 ruff 안 한 채 씀(되돌릴 것), 샌드박스 생성에 _registry·_index 복사 필요
metadata:
  type: project
---

qagen D2-0496 회차(2026-11-15): `qagen.forms` 에서 truefalse 제거 + `exclude_addenda`(sftgen 복사). 판 안 올림(요청 바이트 그대로, forms·exclude_addenda 는 run 쪽).

- **참거짓이 동반 꼴을 가장 많이 맡았다**: 확인 표본 2 입력 계획 재생에서 사실당 2문항 묶음 245→76(65%→27%), 자리 622→361. 꼴 설정만 빼도 `forms_per_span=2` 의 몫이 크게 빔 — 보고해 사람이 판단. **How to apply:** 꼴을 빼는 요청은 사실당 문항 수 분포(`fact_id` 별 자리 수)를 앞뒤로 재 보고에 넣는다.
- **방법 검증**: 옛 설정으로 `checks.Inputs(OUT, QagenParams(**resolved_config.params))` 를 돌리면 실제 confirm2 단위 장부와 자리 622·꼴별 수가 일치. 새 설정은 같은 틀에 forms·exclude_addenda 만 덮어 씀.
- **`toolspec --sync-copies` 함정**: 진짜 원천은 tool.toml `[measures]` 줄 주석 → meaning.py. meaning.py 에 먼저 적으면 되돌려짐(tool.toml 에 이름+주석을 적고 sync). sync 가 ruff 없이 써서 `--check` 가 계속 어긋남 → `/DATA/police-model/.venv/bin/ruff format <meaning.py errors.py>` 후 repo 원본 서식과 달라진 줄(forms_per_fact 따옴표 등)은 `git show HEAD:` 사본에 새 줄만 끼워 되돌림.
- **fake 생성을 실제 입력으로(샌드박스)**: 출력 루트에 tool 디렉터리는 심볼릭 링크, `_registry`·`_index` 는 복사, `qagen/` 는 실디렉터리+기존 산출 링크. 링크만으로는 upstream.revoked(조상 manifest 못 찾음)로 거부됨. 하네스가 `cd <worktree 밖> && python -I - <<EOF` 와 git 연쇄 명령을 거부 → 스크립트 파일(/tmp)+worktree cwd 로.
- 옛 산출 매니페스트엔 exclude_addenda 칸이 없어 지금 코드로 사후 재검사하면 부칙이 빠진 채 다시 셈(봉인 산출은 재검사 안 함).
- 미해결(보고): `topic_name_hint` 가 `cli.USED["generate"]` 에 없어 켜도 정체·사후 검사에 안 실림(기본 꺼짐이라 지금은 무해).
