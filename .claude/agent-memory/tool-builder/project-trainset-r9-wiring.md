---
name: project-trainset-r9-wiring
description: trainset 회차 9 cpt 배선 — 사람 결정의 전제(「칸이 있다」)를 실데이터로 먼저 재라(AI Hub 형사·행정엔 사건명·법령명 칸 없음 → 레코드 98% 감소), 레시피 새 단계는 흐름 파일에도, status 전후 비교 틀
metadata:
  type: project
---

trainset 회차 9(2026-11-19): config `trainset.cpt.forms.<원천>` · 레시피 `chunk_cpt` + `trainset_cpt_<원천>` 13 · AI Hub 판결류 이름 = 문서 안 사건명 칸(D2-0536 ②).

**Why / 알아낸 것:**
- 조율자 지시 「문서 안 사건명·법령명 칸을 쓰게(정답 영향 없음)」의 전제가 틀렸음: 승인 정제 산출 전수로 보니 115 만 `src.사건명` 이 있고, 019 는 본문 머리 줄, 형사·행정은 결정례 「## 전문」 머리뿐 — 판례·법령·해석례는 칸이 없어 no_title. 형사 22,568→392·행정 55,776→1,057. 코드 넣기 전 probe(덮는 비율)로 먼저 재서 보고 선택지에 넣음. 법령일련번호 = 법제처 법령ID(98% 맞음)라 statute 대조로 살릴 수는 있으나 계약 변경(statute 판례만) — 보고만.
- 115 의 첫 머리줄 이름이 20% 는 「판결요지」「이유」 같은 절 이름이었음(가까운 앞 머리줄 대체가 낳은 것) — 이름 규칙의 대체 단계가 다른 원천에서 무엇을 내는지 원천마다 셀 것.
- 레시피에 단계를 더하면 `recipes/police/flows/research.yaml` uses 에도 더해야 함(흐름 폐포 — 조각 단계가 그 흐름에 있어야 함).
- status 전후 비교: base = `git archive HEAD`, cur = 워크트리 tar 사본(.git·work 뺌), 둘 다에 본 저장소 config.local.yaml·pmodel.toml 복사, 출력은 _registry·_index·_runs·_dev_runs 만 복사한 읽기 전용 공간. 한 번에 7 분. 사본은 편집이 끝난 뒤에 떠야 함(흐름 편집 전 사본으로 돌린 것은 버림).
- 하네스: `cd X && python3 - <<EOF` 는 통과, `cat >> 파일 <<EOF`·`git diff`+`for` 복합은 거부 → 파일 Write 후 실행, git 은 `git -C <워크트리>` 단독.
- 회차 8 마지막 건조 실행 사본(/tmp/cpt8/repo6)이 HEAD 소스와 diff 0 이면 그 산출(/tmp/cpt8/r4)을 main 코드 산출로 재검증에 그대로 씀 — 다시 돌릴 원천만 줄임.

**How to apply:** 사람 결정이 「어떤 칸을 쓰라」면 그 칸의 존재·덮는 비율을 원천마다 먼저 세고, 양이 크게 바뀌면 구현은 결정 글자대로 하되 선택지(추천 포함)를 보고에 올린다([[feedback-report-dont-fix-contracts]]).
