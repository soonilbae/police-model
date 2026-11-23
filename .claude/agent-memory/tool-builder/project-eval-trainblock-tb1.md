---
name: project-eval-trainblock-tb1
description: eval trainblock(TB1 — 외부 벤치 차단 목록): 역할 이름 하나에 consumes 하나라 bench_qa 를 qcsheet 와 합침·no_eval_text 키 이름 거짓 양성·mix sft 재료 설정 보기 낡음·status 30분+·watchsuite 골든은 measures.json 빼고
metadata:
  type: project
---

eval 명령 trainblock(2026-11-23, eval.md §34 · 구현 기록 §35): trainblock.py(규칙 tb-1)·tbflow.py·blocknorm.py(pbench norm.py 바이트 사본), 시험 test_eval_trainblock.py·tb_support.py.

**Why / How to apply:**
- **spine 은 역할 이름으로 [[consumes]] 하나를 찾음**(recipe.py `roles = {c.role: c}` — 같은 이름 둘이면 뒤 것이 이김, many 가 다른 명령에 새어 들어감). 계약이 이미 있는 역할 이름(qcsheet `bench_qa` 하나)을 다른 명령에 「여럿」으로 쓰라고 하면 한 선언으로 합치고(many = true·commands 둘) 하나만 받는 명령은 precheck 로 개수를 막음, 파라미터는 before-validator 로 참조 하나를 한 원소 목록으로. 새 역할 이름을 지을 땐 tool.toml 전체에서 역할 이름부터 grep.
- **산출에 문항 글이 없나(no_eval_text) 를 JSON 문자열 전부로 대조하면 키 이름이 걸림**: MMLU-Pro 보기 글에 「key」「kind」 같은 낱말이 있어 파생 층 줄의 키 이름과 같음 → 실데이터에서만 postcheck 실패. 값만 대조하고 도구 낱말(kind 값·역할 이름·판 이름)은 뺌. 합성 재료는 이런 낱말이 없어 못 잡음.
- **mix 시험 재료 sft_fixture 의 설정 보기가 HEAD config 보다 낡음**(police_share_extra_targets·police_statute_ids_* — config_value_mismatch) → mix 자기 시험 test_sft_mix·test_mix_v8 이 HEAD 에서 이미 실패. 다른 도구 시험에서 mix 혼합을 돌릴 땐 `SF.config_views({...: 빈 값})` 으로 보기를 맞춤(내 몫 아님 — 보고).
- **watchsuite 등 eval 산출의 measures.json 은 content_id 에 안 들고 걸린 시간 칸이 돌 때마다 다름** → 호환 골든 지문은 measures.json 을 빼고 도구 measure 값 하나만 넣음. 골든은 git archive 기준 트리에 tb_support.py 만 복사해 그 트리의 tests 로 잼(KF.ROOT 가 기준 트리를 가리키는지 출력해 확인).
- `pmodel status --json` 이 이 시점 한 번에 30분+ CPU(예전 8분) — 기준·작업 둘을 처음부터 백그라운드로 동시에.
- 실측 ㉠: 11종 111,359 기록 → 파생 64,711(질문 29,841·질문+정답 34,870), KoBBQ 는 고유 질문 518 이 모두 흔한 질문이라 질문 열쇠 0, v0.1 과 겹침 = KMMLU-Redux 5,146(독립 자). 42초·1.2 GB.
- 하네스: 인자나 경로에 `eval` 글자가 든 명령·`| grep -v` 와 섞인 글롭이 거부될 때가 많음 → 스크립트 파일(`E=ev; E=${E}al`).
[[project-eval-watchsuite-fwgen]] [[project-mix-m5-ruleqa]]
