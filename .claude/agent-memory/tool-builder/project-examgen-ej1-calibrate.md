---
name: project-examgen-ej1-calibrate
description: examgen EJ1(2026-11-28) — calibrate 명령·codes 판정 칸·금지 셋. 판정 파일 B 빈 근거 97행, egj-2 이미 쓰임, 엔진 사적 함수로 assess·judge 재사용, status 전후 그림자 루트 방법
metadata:
  type: project
---

examgen 판 3 EJ1 회차(D2-0723 ②·D2-0736·D2-0737 ③ 문턱 0.85/0.70) 에서 알게 된 것.

- **정답지 실측 재현됨**: 다섯 시트 → 양성 204·음성 375·제외 143(115+28)·거짓 보기 1,446 — 규칙 = 두 판정자 각자 코드에 (가)(마)(바) 하나 이상. 판정 항목(같은 닻·진술) 1,280, anchor_not_in_pool 13(법령 규칙판).
- **판정자 B 생성판 파일 넷의 통과 행 basis 가 빔(97행)** — trainset parse 사본이 거부. 정답지 유도엔 무관하지만 calibrate precheck 가 막힘 → 조율자 처분 대기.
- **judge 프롬프트 id egj-2 는 EG2b 가 이미 씀** — 계약 문안(egj-2)과 달리 egj-3 로 올림, 고침 횟수 기준 CALIB_BASE_PROMPTS.
- calibrate 는 gencli.run_generate 를 못 씀(쓰기 단계가 없음) → `packflow._make_ctx`·`restore_steps({"write": 진술})`·`_run_step(assess, last=False)`·`judge_step` 로 생성 run 과 같은 판정·열쇠를 재사용(엔진 무변경). true_vet 은 보기마다 데이터로(두 RunEnv).
- eg.repeat_word 계약 ㉡ 45/9 는 재현 못 함 — 글자 그대로 43/10(최소 구간 from·to·조사 6·앞뒤 따로).
- **status 전후**: 그림자 출력 루트(_index·_registry 복사, 나머지 링크) + 뿌리 둘(git archive HEAD / worktree 사본). tools 를 심볼릭 링크로 두면 「소스가 기준 디렉터리 밖」 거부 → 사본으로. 결과 9 단계 전후 같음.

관련: [[feedback-new-type-needs-types-block]] [[feedback-contract-literal-over-interpretation]] [[project-examgen-eg2]]
