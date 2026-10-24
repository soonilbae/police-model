---
name: v1v2-domain-gap-2026-10-21
description: v1 판례 9.04억 대 v2 정본 3.23억 차 분해 — v1 중복 4.0억·토크나이저 0.69억, 원천 판례 겹침 0건 주장 반증, 법령 계수 0.477 오류
metadata:
  type: project
---
2026-10-21 분해(work/research/2026-10-21_v1v2_domain_gap/REPORT.md, 스크립트 scripts/research/같은 이름/s1~s6).
- v1 판례 = XML 3.65 + 115(법률분석) 3.30 + 형사 원천 1.42 + 019 0.60 + 미러 0.18 (Qwen3-8B). 115 는 98,456 파일 중 고유 53,802·XML 겹침 49,998 — v1 은 소스 간 겹침을 빼지 않았다(s02 −0.17% 뿐).
- 토크나이저: 같은 판례 표본 Qwen3-8B 0.705 대 Qwen3.5 0.580 tok/자(×1.215). Qwen3-8B 토크나이저는 scratchpad 로 hf_hub_download, tokenizers 는 conda vllm 환경, pyarrow·zstandard 는 /DATA/police-model/.venv.
- ★ facts_sources.md 의 「원천 판례 일련번호 정본 0건 일치」는 틀림: 전수 형사 6,264/36,591(글자 32.3%)·행정 11,010/21,925(38.2%), 본문 확인 97%. 93.8%/97.8% 는 QA 부분집합 값.
- 법령 계수 0.477 은 렌더 본문과 안 맞음: 조문 0.567·부칙 0.640·별표 0.291(Qwen3.5).
**Why:** 데이터 계획 2판 하한(5.5억)이 이 두 오류로 낮게 잡혀 있었다.
**How to apply:** 도메인 토큰 수치를 다시 볼 때 이 계수·겹침 몫을 먼저 확인하고, 토큰 표엔 토크나이저 이름을 붙인다. [[project_qa_quality]]
