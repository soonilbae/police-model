---
name: project-mix-rel-v14
description: mix 판 14 MX-rel(2026-12-03, 커밋 4a1f9c6): 같은 명령 run 둘이 다른 설정 덩이를 읽으면 [config_reads] read 처분이 서로를 깸 · 판례 칸이 정수 · 담금질 문답 25% 는 재료상 불가 · spine toolgen 이 중첩 사전 기본값을 못 셈
metadata:
  type: project
---

mix.md §46(문안)·§47(구현 절). blend 선택 파라미터 넷 rel-1·xdup-1·aqa-1·꼴 묶음 상한, relmix.py 새 모듈.

- **[config_reads] 의 read 처분은 「명령 하나 = 설정 값 하나」 전제** — 같은 명령 blend 의 run 이 서로 다른 덩이(cpt.relevance_pilot vs 공통 cpt.epochs_*)를 읽으면, 어느 쪽을 read 로 두든 다른 run 이 config_value_mismatch. 문안대로 넣었더니 test_mix_v8(표집 0.7)·pmodel-testing test_recipe_rw_mix_wiring(10 건)이 바로 잡음 → 그 처분만 빼고 계약 질문 Q-rel-1 로 보고.
  **Why:** contract-designer 가 「소유 접두에 넣어야 잎을 본다」만 보고 다른 run 을 안 봄. **How to apply:** 설정 잎 처분을 더하는 회차는 그 명령의 **모든 레시피 run** 이 그 파라미터를 받는지 먼저 grep, pmodel-testing 배선 시험(test_recipe_*_wiring)을 같이 돌림.
- **실데이터 칸 꼴(㉠ 승인 정제 전수)**: 판례 `판례정보일련번호`·`선고일자` 는 정수(선고일 null 29,075), 115 `판례일련번호` 정수·`선고일자` 「YYYY-MM-DD」 글, 행정법·형사법 `판례일련번호` 숫자 글·사건번호/선고일 칸 없음. 계약 「숫자 글」 글자 그대로면 115 가 하나도 안 이어짐 → 정수는 십진 글로(설계 범위, 보고).
- **잇기 검증은 글 유사도 표본으로**(글은 안 찍고 Jaccard 만): 번호만으로 뺀 행정법·형사법도 최소 0.69 — 같은 판결. 115 사건번호 다름 쌍은 절반이 같은 판결(확인 규칙이 엄격) → 계약 질문.
- **aqa 25% 불가**: 문답은 자기 조각 등장에만 붙어 담금질 구간 풀 밀도가 상한 — 실현 10.85%(묶음 상한 빼도 14.0%). 표집 몫을 올려도 비율 불변(원문·풀 함께 늚). 목표 0.10 이면 통과. 총 토큰 1.66억(0.08 그대로 ±10% 안).
- **spine toolgen(수정 불가)**: 최상위 object 파라미터의 속성 기본값 집합을 set 으로 셈 → 사전·목록 기본값이면 TypeError, 배열 원소가 $ref 면 KeyError. 중첩 모델 칸은 필수로·`WithJsonSchema({"type":"object"})` 로 피함. mix toolspec 도 같은 규칙이라 고치지 말 것(두 생성기 일치).
- 시험 재료(fixture)의 aqa 는 단위가 커서 구간 경계 허용(가장 큰 등장 몫)을 넘음 → 되새김 0·닫힌 책으로 돌림. 큰 실데이터에선 무관.
- 하네스: 파일 고치는 파이썬은 `python3 -I /dev/stdin <파일> <<'EOF'` 꼴이 통과(heredoc 로 파일 쓰기·`$(...)` 줄 번호 sed 는 거부). 건조 실행은 그림자 루트(도구 폴더 심볼릭 링크, _runs·_partial·_tmp 링크 뺌)에서 precheck 만 — 6분·RSS 11.5 GB.

[[report-dont-fix-contracts]] [[contract-literal-over-interpretation]] [[project-mix-cb-closed-book]] [[baseline-from-archive]]
