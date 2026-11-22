---
name: project-casegen-firstlook-sibling
description: casegen 첫 보기 시트 입력 형제 판정 고침 — each_model 이름은 「-units」가 모델 접미 앞·manifest params_hash/producer 로 판정·그림자 루트 _index 링크가 진짜 색인에 써 지운 사고
metadata:
  type: project
---

casegen 첫 보기 시트 입력 검사 결함 고침 회차(2026-11-22)에서 알게 된 것.

- 레시피 each_model 은 산출 이름 끝에 `.<모델>` 을 붙인다 → records `X.<모델>`, 장부 `X-units.<모델>`. 엔진 사본 `gencheck.units_dir`(단독 postcheck 형제 찾기)도 `name + "-units"` 라 같은 결함이 남아 있다(공용 사본이라 못 고침 — 보고).
- 같은 run 의 두 산출 manifest 는 `params_hash`·`producer`·`created` 가 같다(derivation_key 는 역할마다 다름). run 마다 다른 증거는 장부 piece_ids = 레코드 id(build 에서).
- **사고**: 그림자 출력 루트에 `_index` 를 심볼릭 링크로 두고 도구를 직접 돌리자 진짜 `output/_index/by-key/<키>` 에 새 줄이 생김 — 즉시 지움. `_index`·`_registry` 는 복사(status_setup.sh 처럼), 나머지만 링크. [[project-judge-compare-round2]]
- 실제 쌍을 기준 소스(git archive HEAD)와 작업 소스로 sheet 를 직접 돌려 「옛 소스 거부 · 새 소스 통과」를 같이 보이면 증거가 깔끔하다.
