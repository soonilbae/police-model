---
name: project-training-tools-audit
description: 2026-11-22 학습 도구 묶음(D2-0597~0623 — sft 판 4·cpt §15.24~29·casegen §19~24·mix §31) 감사 TT1~TT12, 다음 TT13
metadata:
  type: project
---
2026-11-22 감사(보고서 docs/reviews/2026-11-22_training-tools-audit.md — git 밖). 결론: GPU 전에 막는 것은 TT1 하나.
- TT1 D2-0611 LoRA 어댑터 감쇠 0 이 cpt 에 없음(hf.py·fsdp.py OPT_V1 0.1 그대로, §15.27 은 질문 ③ 미처분) — 높음
- TT2 경찰 몫 분모: config 전체 기준 ↔ mix sftmix.py ceil(n_domain×) — MX-rw 전
- TT3 cache_ignore(gpu_peak_tflops·resume_every_*)가 preflight measure(mfu·plan)·cpt edges.preflight_mfu 관문을 바꿈
- TT4 「표본 층 셋」 문안(types.toml:1351·두 tool.toml·cpt.md:778·823) ↔ 구현 대상 층 전부 · 대상 밖 텐서 검사 미정
- TT5 fx3[ckpt·mix] 실패 = shake_types 가 한 줄 `requires = []` 에 중복 키를 만듦(814f36a 새 타입) — 시험 장치 결함
- TT6 rights 화면 실패 = 77b492c(11-10 D2-0414 runner.py) 회귀, cli.py:564 `problems and not runs` 분기
- TT7 sft 소스 지문 → content_id(trace·progress sig·resolved_config) 계약 본문에 없음, [compat] 없음
- TT8 D2-0619 casegen 계속 여부·D2-0622 SFT 총량 질문이 open.md 에 없음, status.md 11-21 판 · TT9 decisions.jsonl 승인 11줄 미커밋
- TT10 casegen [compat] sheet 가 first_look 까지 덮음 · TT11 낡은 문구 묶음 · TT12 D2-0603 괄호 0.15 누락
**How to apply:** 재감사가 TT 번호로 오면 바뀐 축만. 기존 실패 이분 탐색은 `git archive <c> packages recipes pyproject.toml` 사본을 저장소 밖에 풀어 그 안에서 pytest(-m "slow or not slow")로 — worktree 는 .git 을 건드리니 쓰지 말 것. /tmp 실행 시 test_tool_version_matches_pyproject 10건은 환경 탓.
