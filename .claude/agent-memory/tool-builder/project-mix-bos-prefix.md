---
name: project-mix-bos-prefix
description: mix 판 5·cpt 판 2 문서 머리 BOS 접두(D2-0419) — 접두는 tokenizer.json 에서 직접(audit 에 bos 없음), cpt 산출이 init 의 bos·declaration 을 버리던 결함, compat 판단, 하네스 실행 요령
metadata:
  type: project
---

mix cpt/count 가 문서마다 `접두 + 본문 + EOS`(접두 = `Tokenizer.encode("", add_special_tokens=True).ids`, ckpt 규칙과 같음). 한 함수: mix `binidx.doc_tokens`·`extra_per_doc`, 접두 얻기 `checks.bos_prefix_ids`.

- tokline.py 는 ckpt·cpt·eval·mix 에 바이트 동일 사본이라 접두 함수를 거기 넣지 않고 checks.py 에 둠.
- cpt 가 산출 checkpoint.json 을 9개 키만 새로 써서 init 의 bos·declaration 이 탈락하던 결함(감사 F1) — `checks.inherited_of`/`inherited_problems`(검사 `checkpoint.declaration_inherited`). source·text_body·roundtrip 은 반입 때의 측정이라 일부러 안 잇는다.
- compat 판단: mix 는 선언 안 함(blend·census 에 새 칸이라 파일이 달라짐 + D2-0418 사고), cpt 는 compatible_from=1 유지(전제: bos 기록 있는 init 으로 만든 옛 cpt 산출물이 output/ 에 없음 — 조율자 확인 요청). spine 호환 판정은 도구 precheck 를 돌리지 않고 키만 비교하므로 사실 확인이 근거.
- 골든: 판 4 코드를 `git archive -o x.tar <커밋> tools/mix/src` → 압축 풀어 `run_tool(src=...)` 로 같은 합성 입력에 돌려 해시(tests/fixtures/bos_prefix_golden.json, 두 번 돌려 결정적 확인).
- 하네스: `git`·변수·heredoc 이 섞인 복합 명령 거부 — 스크립트는 Write 로, 실행은 단순 명령 하나씩. master venv + PYTHONPATH 래퍼(scratchpad/py.sh, chmod +x 후 `cd 워크트리 && py.sh -m pytest ...`).
- 미결(결정하지 말 것): cpt 가 seq_len 으로 문서 중간을 자르므로 시퀀스 첫 토큰이 BOS 가 아님 — 파일럿 뒤 결정(mix.md §15.6).
