---
name: project-mix-cb-closed-book
description: mix 판 11 MX-cb 닫힌 책 문답 — 계약 ③(조각 머리 64 토큰 없음)이 근거 줄 원문 인용과 부딪힘(실데이터 40건)·끔 표지는 칸 없음(골든)·진단 사본 실행법
metadata:
  type: project
---
2026-11-24 mix MX-cb(mix.md §38·§38.11): blend 가 등장마다 원문 문서·문답 문서로 나눔(plan 의 고르기·경계 고리 뒤 split_closed_book).

- **계약 ③ 충돌**: 사후 검사 「문답 문서 안에 자기 조각 원문 머리 64 토큰 줄 없음」이 실데이터 표본에서 40 문답 문서 적중 — 문답 형식의 `근거:` 줄이 원문 문장을 그대로 인용하고, 그 문장이 조각 첫 문장(64 토큰 이상, 경찰 매뉴얼)이면 토큰까지 같음. 합성 fixture 는 조각 머리가 「## 제N조」라 못 잡음.
  **Why:** 계약의 휴리스틱 창이 문답 형식(근거 = 원문 인용)과 겹침. **How to apply:** 「원문이 섞였나」 검사는 근거 인용을 빼고 설계하거나 정확 구성 대조(문답 문서 = 접두 + 문항 렌더 + EOS)로 — 실데이터 표본으로 먼저 돌려 보기.
- **끈 실행 표지**: 계약 §38.4 「꺼지면 null」 vs MX-cb5 「끔 = 판 9 바이트」(blend.json 해시 골든) 충돌 → doc_sample 선례대로 칸 없음.
- fixture blend_fixture.BLEND_VALUES 에 `cpt.closed_book_qa: False` + WIRING 한 줄 없으면 저장소 config(true)와 어긋나 blend 시험 13건이 config_value_mismatch.
- 실데이터 측정을 막힌 검사 없이 얻는 법: tools/mix/src 를 tmp 로 복사해 그 검사만 「보고만」으로 고친 진단 사본을 PYTHONPATH 앞자리에(pydiag.sh) — 제품 코드는 그대로, 키(소스 지문)도 달라 진짜 산출과 안 섞임.
- toolspec: `--write` 와 `--sync-copies` 를 한 프로세스로 돌리면 비교가 옛 import 사본이라 rc=1 — 다시 `--check` 로 확인.
