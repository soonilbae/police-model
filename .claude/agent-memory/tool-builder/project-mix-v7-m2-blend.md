---
name: project-mix-v7-m2-blend
description: mix 판 7 M2 blend·M1 후속 — produces 역할 중복이 레시피 전체를 깸·dataset_items 의 exclude_doc 속성 제곱 비용·목록 읽기 15~30GB·실 차단목록 v0.1 parent 가 v0·outdated 규칙이 cf1 옛 사본을 멈춤
metadata:
  type: project
---

mix 판 7 M2(2026-11-18): `blendmix.py`(명령 blend → binidx 구간 둘), 시험 `tests/{blend_fixture,test_blend_mix}.py`, 회차 메모 mix.md §21.

- **[[produces]] 역할 하나에 선언 하나**: 같은 role `binidx` 를 blend 용으로 따로 두면 spine load_tool 이 「역할 중복」으로 **레시피 전체**를 거부(pmodel status 가 ok=false, 단계 0). toolspec --check·계약 시험으로는 안 잡힘 → `spec.load_tool(..., strict=True)` 또는 status 로 먼저 확인. cpt 선언에 commands·optional parents·postcheck 를 합쳐 해결.
- **성능 함정**: `checks.Ctx.exclude_doc` 는 부를 때마다 보존 단위 전체로 집합을 다시 지음 → `dataset_items` 표시 뷰 경로가 문서 수 × 단위 수(판례 12만 문서에서 15분+). blend 는 cached_property 서브클래스(_CCtx)로 피함 — cpt·count 에도 같은 잠재 결함(동결이라 안 고침, 보고).
- **메모리**: dataset_items 는 입력 문서를 전부 목록으로 올린 뒤 표본을 고름 → 표본 2,000 인데 15~30 GB. blend 는 흘려 읽기(id 만 먼저 → 표본 집합 → 표시 뷰 생성기에서 거름). clean-marks 적재만 약 4 GB·27초. 조각 토큰은 array('i').
- **실데이터 계약 어긋남**: pbench `blocklist-v01`·`id-registry-v01` 의 parent registry 가 v0 → §18.1 「차단목록은 v0.1 에 매달림」 검사가 sft·blend 를 실데이터에서 거부. 건조 실행은 같은 파일을 parent v0.1 로 다시 맨 그림자 사본으로.
- **outdated.toml 규칙을 더하면** cf1 시험의 옛 단일 config 사본(기준 커밋)이 그 키를 가져 계획 전에 멈춤 → 옛 사본에서 「지금 설정에 없는 지울 키」를 빼게 시험을 고침.
- 꼴 몫 상한을 「문항 금지(ban)」로 집행하면 연쇄로 전부 금지됨 → 쓰임 단위로 하나씩 빼고 다시 잼. 덜어내는 순서를 순서 위치(끝)로 하면 감쇠 구간만 깎임 → 고르기 열쇠 순.
- 그림자 루트: 도구 디렉터리 통째 링크(조상 계보·철회 검사), 쓰는 자리(mix·pbench)는 진짜 디렉터리 + 이름별 링크, `_registry/promotions.jsonl` 만 링크. run-dir·params 경로는 절대 경로로(상대면 param_invalid).
- 워크트리 status: 본 저장소 config.local.yaml 에 미커밋 설정(trainset)이 있으면 config_unknown_key — 그 블록을 뺀 사본을 기준·작업 둘 다에.
