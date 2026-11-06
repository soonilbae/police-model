---
name: project-d2-0383-0384-audit
description: 2026-11-06 D2-0383(모델 크기 상한 삭제·계열 가정 없음)·D2-0384(P3 설계 방향) 반영 감사 지적 MD1~MD12, 다음 MD13
metadata:
  type: project
---

2026-11-06 05:15~05:25 UTC 감사(감사 중 05:17~05:19 에 config.yaml·ckpt/eval/pbench/open/plan 이 고쳐짐 — D2-0385 문안 추가, sft 의 chat_template 예외 추가로 내 후보 하나 해소).

- MD1 types.toml chat_line `kwargs 닫힌 키 = enable_thinking` — Qwen 고유 인자가 spine 에 남음, ckpt §12.3·eval §14.7 구현 항목에 없음(등록부 thinking.off_value 와 충돌). 설계 368·471, open Q2-004 제목도 enable_thinking
- MD2 D2-0385 가 eval §14.8·pbench §18.10·계획 P3 표에서 인용되나 장부 행 없음
- MD3 장부 D2-0382·0383·0384 행 칸 4개(머리 5칸 — 「영향」 칸 없음)
- MD4 시점 분리: eval §14.6 「모델마다」 vs D2-0040·설계 263 「비교 행의 max(공개일) 이후로 행별 재절단」
- MD5 released 비면: config 머리 「기준점 용도 거부」 vs eval §14.6 「시점 분리 열 null 로 계속」
- MD6 장부 번호 칸 대체 표시 필요: D2-0147 ③·D2-0162 ⑧(관례 있음) + D2-0165 ⑦·D2-0167 ②끝·D2-0172 ③·D2-0040·D2-0128 ③
- MD7 D2-0384 문구 「설계 방향 10(종합 §1) 채택」 모호(1~10 인지 10번인지) — 문서들은 1~10 으로 읽음; 방향 10 안의 「9B 세는 법」은 D2-0383 이 없앰
- MD8 eval.yaml:17 `docs/tools/eval.md §3` → §14.1
- MD9 관문 칸 번호 셋이 다름(config candidates ①왕복②장비③라이선스 / 계획 ①선언②왕복③장비④라이선스 / ckpt §12.2 ①~⑥)
- MD10 판 번호: ckpt §11 이 이미 「판 2(contract_version 2)」 미구현인데 §12 판 번호 안 정함; eval §13 「판 2」(판 올림 없음) vs §14 「contract_version 2」·「EV 판 2」
- MD11 결측: 방향 7 의 Gemma 4 토크나이저 11-13 전 고정 불가 사실 어디에도 없음; 관문 ⑤ 메모리 식이 전체/텍스트 몸통 중 무엇을 세는지 없음; 메모리 식 정본이 쓰이지 않는 키(compute.external_gpu) 주석
- MD12 잔재(낮음): research-plan:72 「모델별 컷오프」, :82 양성 뜻 미반영; philosophy:14 「합성, 심사」; contam_report 뜻 둘(설계 151 canary→report vs pbench §18.4 겹침 대조); pbench §18.1 「줄기+보기」에 조사 A 의 「정렬한 보기」 빠짐

통과: 9B/12B/le9b 잔재는 전부 취소선·대체 표시·실측 예·장부 행뿐; config 키 경로(stop_rule.g1_any_task_negative·holdout.*·compute.gpus 등) 전부 실재; config 키 변화 = cross-family-1 잎 13 추가·other-family-le9b 잎 6 제거·candidates 변경뿐(시험 선언과 일치); 요약 두 파일 재생성 결과 일치; check_plan_consistency 오류 0.

**How to apply:** 재감사는 바뀐 항목만 — MD1·MD2·MD3·MD6 먼저 확인.
