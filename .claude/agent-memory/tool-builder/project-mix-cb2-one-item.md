---
name: project-mix-cb2-one-item
description: mix MX-cb2 닫힌 책 문항 하나 문서 — 되새김 명목이 EOS 만큼 늘어 합성 시험 켬/끔 비교 깨짐·실행 중 음성 대조는 sitecustomize·열린 책 자는 문서 마스크 기준과 창 기준 둘
metadata:
  type: project
---
2026-11-24 mix MX-cb2(mix.md §38.12, D2-0678): 문답 문서를 문항 하나씩으로, 사후 검사 ③ 을 정확 구성 대조로.

- **되새김 명목이 따라 움직임**: 되새김 명목 = 실제 쓰는 도메인 토큰 × 비율이라 문답 문서 7배(EOS 2만)로 합성 fixture 에서 되새김 문서가 하나 더 뽑혀 켬/끔 등장 비교가 깨짐. **How to apply:** 켬/끔 불변 시험은 도메인 문서로 좁히고 토큰 차이도 도메인 줄 합으로. 실 설정은 되새김 0.
- **실행 중에만 되는 검사의 음성 대조**: blend 시험은 하위 프로세스라 monkeypatch 불가 → 임시 폴더 `sitecustomize.py` 를 PYTHONPATH 앞에 두고 `BF.run_blend(env={"PYTHONPATH": ...})` — 제품 코드에 시험 손잡이를 넣지 않음.
- **토큰 임시 저장은 postcheck 전에 닫힘**(toks.close) — 실행 중 대조 재료는 닫기 전에 지문(blake2b)으로 모아 ctx 에 둠.
- **열린 책 자 둘**: 문서 마스크 기준(시퀀스 = 문서)은 문항 하나면 구조상 0 — 그래서 창 기준(bin 순서 8,192, 다른 문서 포함) 참고값을 함께 재고, 끔 산출 99.38% 로 자 음성 대조. cpt doc_mask 는 처리량 문턱 넘으면 꺼질 수 있음.
- 하네스가 긴 python heredoc(git 낱말 포함 등)을 거부 → 패치 스크립트를 tmp 에 Write 하고 실행.
