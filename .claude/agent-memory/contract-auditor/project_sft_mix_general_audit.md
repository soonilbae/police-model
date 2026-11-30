---
name: sft-mix-general-audit
description: 2026-11-30 SFT 판 7·mix §41·trainset general·EV-fix·tr-9 감사 지적 SM1~SM13 (다음 SM14) — 보고 work/audit/2026-11-30_sft-mix-general.md
metadata:
  type: project
---

2026-11-30 감사(master 6289820, 장부 D2-0825~0839). 보고 본문: work/audit/2026-11-30_sft-mix-general.md(조율자가 파일로 요청 — 이번엔 씀).

- SM1 중간-높음: 망각 문항 기준 run 낡음이 기록(eval.md §12 EV-fix·D2-0833·QUESTIONS-DRAFT ⓞ)엔 「base 하나」, 실제 base·it 둘. ⓞ 을 사람 질문으로 올렸으나 eval.md §34.5 계약이 「끝난 run 있는 명령(probe 포함) [compat] 추가 + 골든」을 이미 정함(TB1·§39 선례). status 가 pmodel run 을 권해 GPU 7h21m 낭비 위험.
- SM2: mix.md §34.2 ④ input_invalid ↔ tool.toml input_missing(정본). test_mix_g3:168 이 둘 다 받음.
- SM3 trainset §21.8/§21.10 판 3 문안 ↔ 실제 판 6 · SM4 장부 mix 실패 수 5/3/4 갈림 · SM5 decision.yaml 67.8% vs 0.67743 · SM6 낡은 주석 다섯
- SM7 중간: mix G3 구현 기록·contract_version 결정 없음(§34.2 ⑤) · SM8 경계 반폭 √Σ÷4 근사가 sft.md 에 없음 · SM9 ⓞⓟ open.md 없음 · SM10 status.md 11-21 멈춤
- SM11: D2-0826 ③ 「여러 장 Gemma SFT tolerance」인데 배선은 첫 실험 5 run 만(여러 장 sft 18 run bitwise) · SM12: mix.sft_balance 응답 토큰 = 마지막 assistant 만 ↔ sft §42.19 = 손실 토큰 전부 · SM13 police true/false/"mixed" 꼴 섞임

**Why:** 재감사가 SM 번호로 온다. **How to apply:** 바뀐 축만 보고 SM1·SM7·SM2 부터 해소 확인. pmodel-testing 전체 -k recipe 는 900초 넘어 죽음 — test_recipe_*.py 파일을 지정해 돌릴 것.

## 후속 감사 2026-11-30(master 9fdafee, D2-0841~0844) — 보고 work/audit/2026-11-30_evcompat-designer-followup.md
- 해소: SM1(base·Qwen 호환 — 골든을 옛 커밋 f8032d0·912c31a 깨끗한 git archive 트리에서 재현함 ㉠) · SM2 · SM7(tool.toml 줄 없음) · SM8·SM11·SM12·SM13.
- 미처리·처분 기록 없음: SM3·SM4·SM5·SM6·SM9·SM10.
- 새: SM14 중간(it 망각 문항 승인 근거 「재반입 42dc1e」인데 실제 부모 752abff, 처분 주인 없음) · SM15(D2-0843 의 eval 실패 1·forms 낡음이 master 에서 재현 안 됨) · SM16(정적 근거 checks.py 하나 ↔ heldsrc_review 도) · SM17(probe 골든 셋, 시험자 둘은 고친 뒤 코드) · SM18(ⓠ 「cand·C 사슬」 범위 틀림) · SM19(types sft_preflight summary ①~⑨). 다음 SM20.
- 옛 커밋 골든 재현법: git archive <커밋> packages tools/eval tools/ckpt tools/cpt → 임시 폴더, 지금 시험 파일 복사, PYTHONPATH=그 트리 src 들, --rootdir 그 트리 -o addopts="".
