---
name: project-mix-v8-m4
description: mix 판 8 M4(bm-1·필요 토큰 점검표·첨부 그룹·표집·하위 타입) — 그림자 루트는 조상 도구 폴더 전부 링크·sft 꼴 검사가 재료 검사보다 먼저·status 전후 법·실규모 어림은 census 로
metadata:
  type: project
---

mix 판 8 구현 회차 M4(2026-11-20): `blockmat.py`(bm-1), blend 예산 대조 → `mix.adequacy`·`adequacy_recount`, 그룹 원소 `{source, field, equals}`, `doc_unit`·`binidx.doc_index`, 문서 표집, MX(is_a 사본 `typechecks.IS_A`·`police_share_extra`). 회차 메모 mix.md §28.

- **그림자 루트 upstream_revoked**: 철회 검사가 입력의 **조상** manifest 를 찾음 → prep·chunk 등만 링크하면 「manifest 를 찾지 못함」. output 의 도구 폴더를 거의 전부 링크(pdf2md·rephrase·cpt·평가 도구 포함), mix·pbench 는 진짜 폴더. 하네스가 명령줄의 `eval` 글자를 거부 → `output/e?al` 글로브로.
- **sft·rl 은 꼴 검사(messages.roles·pair_problems)가 사용자 발화 없는 기록을 먼저 잡음** → `inputs.block_material` 은 e2e 로 안 닿음(셈 단위 시험으로 봄, 계약 물음으로 보고).
- **합성 fixture 에서 표집 0.5 는 감쇠 몫 허용(가장 큰 등장 ≈5%)을 넘어 share_unmet** — 시험은 0.7. 등장 수가 적으면 생김.
- 승인 derive `law-train` 은 registry 1407… vs 정제 8b14… → blend registry_same 거부(건조 실행에서 뺌). 승인 qagen 재거름 풀 합 0.9M 토큰뿐.
- 실규모 필요 토큰은 blend 를 전수로 돌리면 몇 시간(단일 프로세스 토큰화) → 승인 token-census 의 by_input tokens_kept × 그룹 반복으로 계산(work/m4/fullcalc.py) — 약 37.3억(첨부 4회면 55.8억).
- 표본 2000 · 입력 21 개 blend: 42 분 · 31 GB(입력 7 개였던 §25.4 의 8.7 GB 보다 훨씬 큼).
- status 전후: worktree 에 pmodel.toml(출력 = _registry·_index 복사 + 나머지 링크, env_file = 빈 파일 — API 키 금지)·config.local.yaml 사본을 두고 기준 트리(git archive)와 둘 다 → 다른 건 「지금 판 7→8」 문구뿐. 한 번에 8~9 분. 끝나면 지움.
- 대기: foreground 는 180초에 배경으로 넘어감 → `tail --pid=<pid> -f /dev/null` 을 run_in_background 로(pgrep -f 는 자기 자신을 잡음 — ps|grep -v grep).
- **measures.json 은 content_id 밖** → 코드를 고쳐 같은 출력 이름으로 다시 돌리면 산출 파일이 같아 commit 이 옛 판(옛 measures)을 그대로 둠(44 분 허비). 점검표만 바꾼 확인은 **새 출력 이름**으로.
- 시험 실행 중 src 서식만 바꿔도(ruff format) 돌던 건조 실행의 source_digest 와 갈림 — 서식은 실행 전에.
