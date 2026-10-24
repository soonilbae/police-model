---
name: vslice-implC-check
description: 세로 한 줄 구현 C(ckpt·cpt·eval) GPU 시운전 검증 2026-10-23 — 독립 재계산 스크립트·기대 수치·잡은 결함(캐시 포인터 오염·외삽 24배·권리 전부 allow)
metadata:
  type: project
---
2026-10-23 구현 C 시운전(work/vslice/C/gpu/output{,2,3,4}) 검증. 스크립트 /DATA/police-model/work/vslice/C/de/:
check_cpt.py(순서·장부·lr — .venv 3.14, numpy 없음 → array), check_eval.py(렌더·(c+r)mod k·argmax·부트스트랩 규칙 ④ 재현),
check_tokline.py(line 재계산 — probes 는 .venv 의 tokenizers 필요), check_weights.py(시스템 python3 numpy, bf16 비트 검사).

기대 수치: binidx 2,175,186 토큰(7,000 문서) = out 1,998,848 + beyond 176,128 + tail 210; 488 스텝·3,904 조각;
first_sha256 9327…, order_sha256 abf2…; fixture 토큰 = id 0~4,000 무작위(유니그램 엔트로피 6.053 nats ≈ 최종 손실 6.036).
eval: 모든 산출 정확도 0.25(문항마다 정확히 1/4), 학습 모델은 24줄 전부 「C」.

잡은 것: ① eval BREAK=nondeterministic 이 캐시 조회는 건너뛰고 by-key 기록은 함 → 정상 키가 음성 대조 산출물을 가리킴
② cpt.extrapolated_full 1,191.9초 vs 실제 48.8초(첫 스텝 예열 선형 확대) ③ 권리 전부 allow 라 최솟값 규칙 산출물로 확인 불가
④ output2~4 의 ckpt 는 복사(재생성 아님) — created·mtime 동일로 판별.

**Why:** postcheck PASS 여도 음성 대조가 같은 루트에 남기는 부작용(캐시·@latest)은 아무 검사도 안 봄.
**How to apply:** 다음 구현 검증 때 _index/by-key 가 가리키는 산출물의 determinism.ok·break 파일을 먼저 보고, 「재현」 주장은 runs_* 와 created 로 재생성 여부부터 확인. [[vslice-implA-check]]
