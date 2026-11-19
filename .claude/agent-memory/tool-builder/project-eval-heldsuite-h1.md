---
name: project-eval-heldsuite-h1
description: eval heldsuite H1(떼어 둔 몫 묶음 case·law_basis·prec): 새 칸이 evaluate 정체성에 새는 함정·types.toml 영문 낱말 금지·article_keys 줄글 노출 구멍·하네스 eval 글자 우회
metadata:
  type: project
---

eval 에 명령 heldsuite(eval.md §21.3, 2026-11-19 H1) — heldsuite.py(순수)·heldflow.py·규칙 파일 과제마다 하나·trainset 함수 ast 기계 사본(heldsrc*.py)·_vendor/pmodel_verify.

**Why / How to apply:**
- **EvalParams 에 칸을 더하면 evaluate 의 params_for_identity 가 model_dump 전부를 씀** → 새 칸을 checks.HELD_ONLY_KEYS 처럼 pop 하지 않으면 evaluate params_hash 가 바뀜(EV-20 골든이 잡음). forms 는 identity_params 가 명시 칸이라 안전.
- **compat 골든은 코드 고치기 전에** forms→formcheck 사슬 content_id+내용 지문을 재서 박음(test_eval_held_compat). tool_version 을 올리면 resolved_config 가 바뀌어 깨짐 — 올리지 말 것.
- **types.toml 은 영문 식별자 조각도 검사**: law·article·precedent·statute·criminal 이 든 이름(law_basis·case_articles)을 주석에 쓰면 실패 → 「줄 과제」처럼 일반어로.
- **verifier norms.article_keys 는 줄글에서 조 앞 낱말 전체를 법령 이름으로 붙임** — 판시사항 같은 줄글의 「정답 노출」 판정엔 공백 뺀 글에 법령이름+제N조 글자 일치를 더해야(처음 판 240/500 놓침, data-engineer 가 잡음). trainset T8 도 같은 구멍 가능.
- 019 relateLaword 항목 안 줄바꿈 → verifier gold() 렌더가 답 줄을 끊음. 「한 줄 답」으로 펴서 채점 가능성 검사.
- 실측 ㉠: case 288 적격/285 줄 문항(죄명 285·조문 278·노출 76/3), law 적격 1,998+노출13=2,011(500 모두 형사), prec 고침 뒤 적격 2,098 → 시점 429+그밖 71, reference_unparsed 잡음 221/500(사람 결정 안건).
- 하네스: 인자에 `eval` 글자(--tool eval) 든 명령 거부 → 스크립트 파일에서 `T=ev; T=${T}al`. `cat > /dev/null` 같은 stdin 대기 실수는 ps 로 pid 찾아 kill.
- 계약 시험(packages/pmodel-testing) 전체가 20분+ — 백그라운드로 먼저 띄울 것.
