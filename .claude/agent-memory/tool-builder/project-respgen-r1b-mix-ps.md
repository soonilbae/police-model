---
name: project-respgen-r1b-mix-ps
description: respgen R1b(gold-items-1)·mix MX-ps(경찰 출제 법령 가상 몫·입력 id 겹침 거부) 회차 — 글자 그대로 가름이 거짓 빠짐 2배·verify 판 올림 규칙·14,119 vs 12,719(deadline_calc)·status 용 pmodel.toml 자리
metadata:
  type: project
---
2026-11-22 회차(respgen.md §16.8 · mix.md §33).

- **계약 「쉼표·읽점·쌍반점·줄바꿈으로 가름」을 글자 그대로 쓰면 거짓 빠짐**: 판례·115 참조조문의 「형법 제250조 제1항, 제2항」(항만 조각), 괄호 안 쉼표(「(… 법률 제9765호 …, 이하 같다)」), 019 의 가운뎃점 자리 쉼표(「아동,청소년의…」)가 모두 「못 읽는 조각」 → 14,782 빠짐. 괄호 깊이·한글 사이 무공백 쉼표·항호목 이어짐을 넣으면 7,119 → data-engineer 표본(거짓 빠짐 2.7% — 항·호 나열 「제1, 3, 6호」)으로 이어짐을 넓혀 7,007(115 쟁점 12.0% 는 별표 인용 — 진짜 못 읽음). 정규식 `[가-하]` 는 한글 음절 거의 전부라 「민법」이 목 표지로 읽힘 — 표지 글자 목록으로. **Why:** 사람 결정 문구(「채점기가 못 읽는 항목」)가 계약 문안보다 위 — 채점기 열쇠가 항을 떼므로 항 조각은 읽힌 것. **How to apply:** 규칙 표를 실데이터 전수에 대고 「못 읽힘」 조각 상위 40 을 눈으로 본 뒤 가름을 정하고, 두 해석 수치를 함께 계약 질문으로.
- **pmodel-verify 에 파일 하나만 더해도 판을 올려야 함**(gen_vendor ③: 정본 tree_digest ≠ RELEASES[판]). `devtools vendor release --package verify` 는 소스 확정 뒤 한 번만(먼저 부르면 행이 박혀 「바이트가 다름」으로 거부 → RELEASES 행 지우고 다시). 다른 도구의 옛 판 사본은 그 판 행과 맞으면 통과. 판 고정 시험(`VERIFY_VERSION == "vf-3"`) 한 줄이 깨짐. trainset §20 이 쓰려던 「vf-4」 이름을 선점하게 됨 → 계약 질문.
- **D2-0627 의 14,119 = norm 12,719 + deadline_calc 1,400**(셈 원본 tsv 의 `조문과제수(합)` 열이 기간 계산 포함). 브리프 「family norm」 그대로 구현하고 차이를 계약 질문으로.
- mix 새 파라미터는 null 이면 sft 본문 params 에서 pop → 판 9 본문·골든 바이트 그대로. config 키 없는 상태에서 파라미터는 기본값이어야(CR.check config_value_mismatch) — 시험은 config_views(over) 에 키를 넣고 파라미터도 같이.
- 목록 파일 기준 = cwd(저장소 뿌리). run_sft 는 cwd=REPO 라 통과하나 시험 안 직접 postcheck 는 `monkeypatch.chdir(REPO)` 필요.
- 음성 대조 틀: `sft_fixture.run_sft(src=<기준 사본 tools/mix/src>)` 로 옛 코드를 같은 재료에 — 옛 코드는 시작 전 통과·사후 record.id_unique 실패, 새 코드는 시작 전 inputs.ids_disjoint.
- 하네스: `cd X && sed -i '/…/a\…'`·`&&` 로 이은 명령이 「worktree 밖 git」으로 거부 → 명령 하나씩. 기준 시험은 git archive 사본(70M)에서 돌려 작업 트리 편집과 겹쳐도 됨(mix 247 은 7분 40초, xdist 없음).
