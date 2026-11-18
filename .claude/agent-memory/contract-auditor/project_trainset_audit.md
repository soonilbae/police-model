---
name: project-trainset-audit
description: trainset 감사 — 판 1 문안 GE144~171 · 회차 6 배선 GE172~185 · 판 2 CPT 규칙 문답 문안(+mix §22·§23) GE186~205(2026-11-18), 다음 GE206
metadata:
  type: project
---

## 판 1 문안 감사 (2026-11-15) GE144~GE171
- 막음: GE144 금지 어휘 · GE145 역할 verifiers 겹침 · GE146 probes 사본 밖 · GE147 D2-0489 미반영 · GE148 smoke 630>600. (대부분 회차 1~5 에서 처리 — 계약 §16)

## 구현 회차 6 배선 감사 (2026-11-17) GE172~GE185 — 막음 없음
- 고침: GE172 해석례 시트 낡음 · GE173 일치분만 채택 · GE174 흐름 holdout_v01 · GE175 §9 사실 오류 · GE176 장부 행·Q2 미등록. 권고 GE177~185.

## 판 2 문안 감사 (2026-11-18, 커밋 전 트리 — trainset §19 · mix §18.1·§21.4·§22·§23 · open Q2-180~183) GE186~GE205
- 막음: GE186 §19.3 types 제안에 금지 어휘(article·법령·case_name 등 5줄 — static.domain_terms 로 ㉠ 재현).
- 고침: GE187 postcheck ⊇ checks∪requires(toolspec.py:282) 안 맞음·「넷」 · GE188 contract_version 1→2 인데 FROZEN 장치 없음(content_id·판정 파일 이름 깨짐) · GE189 enum 이름 form 이 sft_jsonl.enums.form 과 충돌(spec.enum KeyError) · GE190 cptqa.answer_from_source 가 소비자 precheck 이라 mix 가 꼴 규칙 사본 필요 · GE191 id 자리 열쇠 = 근거 문장 → 한 문장 수치 둘이면 id 충돌 · GE192 행정규칙 상한 합 15꼴 이중 셈(꼴 id 9 → 2.55) · GE193 cptqa parents 에 statute·marks 없음, blend binidx parents 에 rule_qa 없음 · GE194 blend derived 뺌이 mix 네 곳에 반쪽 · GE195 「다시 채움」 닫음이 장부 D2-0528 「남은 일」과 어긋남·「기관 9종」 장부 문구 없음·회차 장부 행 없음 · GE196 trainset §11·§5.9·§10·§14 가 Q2-180·181 을 열린 것처럼 · GE197 회차 1 vs 7 · GE198 D2-0213 시작 세트 밖 꼴(case_name·gloss 등)과 셈 단위(양방향 짝 = 두 상한).
- 권고: GE199 decision.g1_tasks→stop_rule.g1_tasks · GE200 근거 줄 조건 · GE201 fact_key 과잉 · GE202 §19.8 위쪽 값·240 vs 235 · GE203 상한 값 복제 · GE204 장르 판정 값이 코드 상수 · GE205 §23 ⑥.
- 감사 중 trainset.md 가 한 번 바뀜(02:17 UTC §19.1 clean 행) — 편집 중인 트리를 감사할 때는 diff 를 다시 떠서 대조.
**How to apply:** 재감사는 GE186~GE198 먼저. 다음 번호 GE206.
