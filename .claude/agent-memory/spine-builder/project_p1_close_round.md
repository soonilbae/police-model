---
name: project-p1-close-round
description: P1 마무리 회차(설정 나누기·--jobs·승인 줄·끝남 run) — CF1 을 같은 순간 old/new 로 대조하는 법, 줄 상한 6000 압박, 설정 직접 읽는 외부 시험·스크립트가 깨짐
metadata:
  type: project
---

recipes/police/config.yaml 을 config/*.yaml 로 나눌 때(ingest.md §22.1): 정체에 드는 것은 값뿐이라 plan.origin 은 `config` 로 그대로 두고 파일 이름(`config:<파일>`)은 `bundle.config_origin` 에만.

**Why:** origin 이 resolved_config 바이트에 들면 모든 산출물 정체가 바뀜. 시험 CF1 이 params·run_key·origin 바이트 같음을 봄.

**How to apply:**
- CF1 기준값은 「나누기 전 파일」을 scratch 레시피 폴더(`recipe=<경로>` 로 load_bundle)로 복사해 **같은 순간** 새것과 비교 — 전·후 시각이 다르면 동시에 고치는 도구(ingest src)의 source_digest 가 달라 가짜 차이가 난다.
- `plan_stage` 는 run 단위(run_ids=[id])로 불러야 한 run 의 막힘(ref_unresolved·sample_not_supported)이 나머지를 가리지 않음.
- spine 코드 줄 상한 6000 이 거의 찼다(회차 끝 5999) — 새 기능은 docstring 합치기로도 모자람. 다음 기능은 줄 상한 결정이 먼저.
- config.yaml 을 직접 읽는 외부 시험·스크립트(pdf2md/hwp2md te_lib, ingest 시험, scripts/pilot·research)는 나눈 뒤 깨짐 → `recipe.read_base_config(rdir)` 로 바꾸라고 보고.
- 「done 인데 run_key 가 다른 둘(단독·호환)」만 다시 안 띄움 — 같은 run_key 완료 원천 run 은 도구 캐시가 다루게 그대로(해석 판단, 보고함).
