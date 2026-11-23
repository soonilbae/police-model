---
name: project-mix-ov1-13gram
description: mix §35 13 어절 겹침(ov-1): 법률 벤치 적중 99.8% 가 조문·판결문 인용 → 원천 지식 예외 필수·빈도 문턱은 역효과·blocklist 타입 layout 이 층 추가 막음·pkill -f 자기 죽임 재사고
metadata:
  type: project
---

mix 판 9 보강 §35(2026-11-23, D2-0654 ④⑥): `overlap.py`(ov-1 순수)·`benchov.py`(이음)·입력 bench_qa·bench_text·사유 bench_overlap.

- **법률 벤치(KBL·KMMLU-Pro·KCL)의 13 어절 적중은 거의 전부 원천 인용**: 예외 없이 학습 173만 중 5.5만(법령·판례 기록) 빠짐, 적중 슁글 99.8% 가 학습 원천 말뭉치(text 계열 parent)에 있음 → 원천 지식 예외(D2-0546)로 68 건. 질문 줄기·칸 경계 창으로 가르려 해도 줄기 자체가 판례 명제라 안 갈림(재봄).
- **빈도 문턱은 역효과**: 학습 안 빈도 문턱은 되풀이 유출을 통과시키고, 벤치 안 빈도 문턱은 KoBBQ 틀 지문을 지움(렌더 시험 291→212/300). 둘 다 끔. **Why:** 브리프가 제안한 장치라도 실측으로 판정. **How to apply:** 과다 차단 규칙은 학습 쪽 빠짐 + 실벤치 렌더 재현율 둘 다 재고 고름.
- 재료의 집: blocklist 타입 `layout.blocklist_shards` = 「files 자리만」이라 trainblock 에 슁글 층을 더하면 types.toml 변경 → mix 가 벤치 반입을 직접 읽음(+ `inputs.bench_overlap_matches_ext` 로 trainblock 과 같은 벤치 확인).
- sft 골든(`test_scale_golden::test_sft_bytes_unchanged`)·sft 재료 시험 31 실패·6 오류는 HEAD 에서 이미(재료 config 보기 낡음) → 기준/작업 코드로 같은 World 를 `run_sft(src=…)` 로 돌려 content_id 대조(`tmp/mx13/sftbytes.py`).
- 사고: `pkill -f "st-work"` 가 그 글자가 든 내 셸까지 죽여 뒤의 편집이 안 됨 — PID 로 kill.
- 빈 목록 파라미터는 본문 `params` 에서 빼야 기존 실행 열쇠 그대로(§33 의 null 빼기와 같은 꼴).
[[project-mix-ps-calc]] [[project-eval-trainblock-tb1]]
