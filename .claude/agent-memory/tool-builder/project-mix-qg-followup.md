---
name: project-mix-qg-followup
description: mix MX-qg 후속(2026-12-04): 입력 역할 swap_plan · 보존 목록 「모든 판 덮음」 · near-allow 바이트 재셈 요령(심볼릭 링크 임시 루트 + 도구 진입점) · pmodel tool -c 가 밑줄 역할 이름에서 멈춤
metadata:
  type: project
---

- 승인 산출 재셈(바이트 대조)은 **임시 출력 루트**에 진짜 출력 루트의 도구 디렉터리를 심볼릭 링크(쓰는 도구는 이름별로 링크하고 **쓸 이름만 빈 진짜 디렉터리**) — 입력만 링크하면 upstream.revoked 가 조상 manifest 를 못 찾아 멈춤. `PMODEL_OUTPUT=<임시>`.
- `pmodel tool <도구> <명령> -c resolved_config.yaml` 은 산출 이름 = 역할 이름이라 `allow_ids` 같은 밑줄 역할은 이름 규칙에서 internal_error → 도구 진입점 `python -m pmodel_mix <명령> --params <dev params.json 의 outputs 이름만 고친 사본> --out <임시> --run-dir <임시>` 로 재셈. 결과 content_id 가 같으면 내용 파일 바이트도 같음(derivation_key 는 소스 지문 탓에 다름 — 정상).
- 보존 목록 덮음 증명 = v0.1 registry.json inputs 에 v0 cid + 단위 ⊇ — 시험 재료가 가짜 cid 였던 것을 실물 산출로 바꿔야 했음.
- `pmodel tool mix --params-table --check` 는 이 회차 전부터 끝 코드 2(doc_sample_share exclusive_minimum — 생성기 둘이 갈림). `toolspec --check` 와 다름.
- 같은 트리에서 다른 사람이 types.toml 의 다른 블록(sft S-full)을 고치는 중이었음 — diff 볼 때 내 블록만 확인.

[[project-mix-qg-swap]] [[feedback-negative-control]]
