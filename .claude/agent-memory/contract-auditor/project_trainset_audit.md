---
name: project-trainset-audit
description: trainset(기존 QA → SFT·RL 결정적 변환) 계약 판 1 문안 감사 2026-11-15 — GE144~GE171 지적 번호와 확인한 사실
metadata:
  type: project
---

trainset 계약 판 1 문안(36ae7b8·aa13e39, D2-0480·0482·0489) 감사 (2026-11-15). 번호는 생성 엔진 감사(GE)에 이어 매김 — [[project-generation-engine-audit]].

- 막음(회차 1 전): GE144 types 문안 금지 어휘 ㉠ 3건(statute·article·police_share_targets 주석) · GE145 역할 `verifiers` 가 consumes·produces 둘 — spec._check_lineage 는 from 을 produces 먼저 찾아(spec.py:503~508) 로드 실패 · GE146 probes 가 사본 밖(gen_vendor.source_files = src 의 *.py 만) · GE147 D2-0489 미반영(규칙 계산 과제·날짜 검증기·답 없음 쌍 preference_jsonl) · GE148 smoke 570+sftgen30+trainset30 = 630 > 600.
- 고쳐야 함: GE149 tool.toml 초안에 parents·measures·smoke·errors 없음, Params 전체 회차 1 · GE150 판례 doc 단위 exclude_item 3,238(item_key null) — derive 는 any_doc, 상속 판정은 못 잡음 · GE151 QA 레코드 보존 대조 열쇠(기록 단위 doc_id = 기록 id) · GE152 B4 = GE130 같은 쟁점(색인은 밴드만) · GE153 chance≥0.25 vs 답 없음 RL · GE154 Q2-171 (가) 근거 조 글이 RL 프롬프트에 → 정답 노출 · GE155 CPT 규칙 QA 경로(derive 대기 안건·D2-0210/0211/0213) 공백, sft_jsonl is_a training_jsonl 이라 mix cpt derived·qagen covered 가 받음 · GE156 115 근거 요약 몫(D2-0284 ②) 칸 없음 · GE157 해석례 검수 시트 명령 없음·100/2 값 자리 없음 · GE158 검증기 sha 가 정의 파일만 · GE159 tasks 표 비대칭 · GE160 verifier.vendored_same stray · GE161 registry 부모 둘.
- 권고 GE162~GE171(경찰청 소관 행정 법령 문답 738 비대칭, 이름 정합 sftgen, 문서 갈라짐 open.md·계획·architecture·flows, Q-E3/E4, 선행 연구 문서 없음, T9 틀 = 평가 틀, 30% 상수, prepview 시험, B1′ seed, T5 사건명).
㉠ 재현: 115 issue 63,998·38,076/24,162/1,760·형사 11,821·참조 63,074, law_qa 39,285/35,833, MRC 370,646/358,606/359,934, 답 없음 016 18,450·017 18,000, 판례 판시 74,077·요지 66,345·둘 63,691·참조 73,127, 법령 조 205,785, 보존 2,233/1,017/1,202/752/5,585/4,542, 019 미해결 240·형사 2,626. 다음 GE172.
**How to apply:** 재감사는 바뀐 축만. 판 1.1 이 오면 GE144~148 먼저.
