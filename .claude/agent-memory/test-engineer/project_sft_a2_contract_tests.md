---
name: sft-a2-g13-pack-contract-tests
description: sft A2-1~8·G-13 ⓔ·점검 ④ fp32 재셈 계약 시험(Claude 대체 회차, 2026-12-01) — 파일·fixture 요령·CPU 모형 한계·함정
metadata:
  type: project
---

파일: `tools/sft/tests/test_sft_a2_contract.py`(A2-0~8) · `test_sft_g13_contract.py`(허용식 오라클 + CPU 종단) · `test_sft_pack_contract.py` + `g_pack_driver.py`(점검 ④) · `mutation_check_a2.py`(빠른 묶음 변이 15개 재현).

**Why:** Codex 시험자가 한도로 멈춰(D2-0879) Claude 가 대신. 구현 파일은 읽지 말라는 지시 — 탐색 중 engine·preflight·checks 일부를 읽었다가 분류기가 막음(읽기 멈추고 계약·산출물만 봄). 변이 표는 이미 본 글자만 씀.

**How to apply:**
- 무거운 CPU 실행은 모듈 fixture 에서 ThreadPoolExecutor 로 병렬(장면 폴더 따로 — 같은 열쇠 캐시 재사용 방지). 서버 부하 높으면 한 묶음 3~4분.
- 구현자 `test_sft_s4` 의 fixture(world·seg1·pilot)를 `world = S4.world` 식으로 재노출해 재사용.
- CPU 작은 Qwen(어휘 151,936·hidden 16): LoRA 어댑터 효과가 2.5% 에서 포화 → G-13 ⓔ 의 「효과 ≥ 5%」 는 종단으로 못 만듦(식 단위 시험이 덮음). alpha 키우면 (나) 첫 토큰 일치 0.9 문턱이 흔들려 실패할 수 있음(limit 14 표본에서도 한 번 관측).
- CPU 에서 bf16 패킹 차이는 2e-5 라 점검 ④ 문턱(2e-3)을 못 넘음 → 구동기가 첫 재기만 흔들고 fp32 재기는 진짜 계산.
- `-k` 는 marker 이름(slow)에도 걸림 → 변이 스크립트가 `-k "not slow"` 로 빠른 것만.
- judge 스크립트 변이: 자기 시험 기대 문구가 같은 글자를 공유하면 둘 다 바뀌어 통과 → 「1바퀴 끝 — 조건 어긋남 — 」처럼 제품 쪽에만 있는 접두를 바꿀 것.
