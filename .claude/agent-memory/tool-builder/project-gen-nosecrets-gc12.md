---
name: project-gen-nosecrets-gc12
description: 엔진 gc-12 gen.no_secrets 오탐 회차 — 판정 모델 영어 reasoning 이 calls 에 통째로 남아 정규식 대상·_partial 폴더 이름 엇갈림 확인법·코드 고치면 이어 받기 캐시 무효·re.I 보다 글자 묶음이 3배 빠름
metadata:
  type: project
---

2026-11-18 qagen 논문 대량 시범이 마지막 사후 검사 `gen.no_secrets` 에서 실패한 회차.

- **원인은 생성 모델이 아니라 판정 모델(gpt-oss)의 영어 reasoning** — 판정·왕복 호출 100% 가 영어 추론을 응답 `reasoning` 칸에 남기고 calls 샤드에 그대로 기록된다. 조율자 브리프는 「생성 모델이 영어 번역을 덧붙임」이라 했으나 틀림 → **브리프 전제를 실제 호출 한 건을 열어 확인**하라. 채택 레코드의 영어는 원문 고유명사 복사뿐.
- **_partial 폴더 이름은 브리프와 바뀌어 있었다** — 파일 수를 measures `qagen.calls.sent` 와 맞대고, 호출 하나의 unit_id 접두(prec:…/kci 경로)를 보면 확정.
- **코드를 고치면 이어 받기(_partial) 열쇠가 바뀐다**(key_u 에 source_digest·gencore). 실패 run 은 manifest 가 없어 reuse 도 못 씀 → 재실행은 호출 전부 재전송. 실행 중 run 을 멈출지 판단할 때 핵심.
- **calls 를 훑는 정규식 속도**: `re.I`/`(?i:)`+`\b` 는 수 GB 에서 느림 — `[Aa][Uu]…` 글자 묶음이 3.7배 빠름(2,600만 글자 2.46→0.67초).
- 완료된 대량 단계(manual 11.7시간 등)의 사후 검사 통과가 「규모에서만 드러나는 실패」 반증으로 쓸 만하다(_runs/*/status.json).
- 오프라인 사후 검사 재현: `CK.post_units/post_items(d, out, p, {"items": rec_tmp, "units": units_tmp})`, p 는 _tmp 의 resolved_config body params. KCI 33만 조각은 Inputs 짓기만 수 분·4GB.
