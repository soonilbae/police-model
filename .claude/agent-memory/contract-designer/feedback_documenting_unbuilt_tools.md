---
name: feedback-documenting-unbuilt-tools
description: 아직 없는 도구(dsm 서브커맨드·설치 스크립트)를 사용자 문서에 적을 때 — selftest 가 줄머리 `dsm <cmd>` 를 실재 명령과 대조한다
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

사용자 문서에 **아직 만들어지지 않은 도구**(tool-builder 가 동시에 짓는 중인 것)를 가리켜야 할 때:

- **줄이 `dsm <서브커맨드>` 로 시작하면 `selftest.sh [8s]` 가 `dsm --help` 의 실재 목록과 대조해 불합격시킨다.** 정규식은 `^\s*(?:\$\s*)?dsm\s+([a-z][a-z-]*)` 이고 검사 대상은 `README.md`·`design_pipeline.md`·`pipeline/README.md` **셋뿐**이다 — `scenario_pipeline.md` 는 «미구현을 표로 밝힌다»는 이유로 일부러 빠져 있다.
- 그래서 미구현 명령은 ㉠ `scenario_pipeline.md` 에 쓰거나 ㉡ 문장 안에 백틱으로 감싸 쓰거나 ㉢ `python3 pipeline/dsm <cmd>` 형태로 쓴다(줄머리가 `python3` 라 안 걸린다). **셋 다 «지금 돈다»고 주장하지 않는 형태여야 한다.**
- 셸 스크립트(`bash pipeline/setup_extract_venv.sh`)는 이 검사에 안 걸리지만 **마크다운 링크로 걸면 링크 검사에 걸릴 수 있다** — 없는 파일은 코드블록의 명령으로만 적고 링크는 걸지 않는다.

**값을 문서에 옮기지 말고 계약을 가리킨다.** 도구 판·가중치 리비전 같은 고정값은 `contracts/sources.yaml#parser_reproducibility.pinned` 이 정본이다. README 에 값을 복사하면 두 자리가 조용히 갈라진다 — 설치 스크립트가 계약을 **읽어서** 설치한다고 쓰고, 문서는 «어디가 정본인가»와 «틀리면 어떻게 되는가(`on_mismatch: HALT`)»만 적는다.

**Why:** 2026-08-29, 재현성 결정(코드 공개·에이전트 실행 = 사람 실행 100%)에 따라 README §시작하기에 추출 스택 절을 넣었다. 그 시점에 `dsm verify`·`setup_extract_venv.sh`·`DSM_MINERU` 는 tool-builder 가 만드는 중이라 실물이 없었다. 문서가 없는 명령을 «치면 된다»고 적으면 [8s] 가 잡고, 안 잡히더라도 처음 온 사람이 첫 걸음에서 막힌다.

**How to apply:** 도구 몫과 문서 몫을 동시에 굴릴 때. 고친 뒤 확인은 [[feedback-verify-baseline]], 문서 표기 함정 일반은 [[feedback-user-doc-edits]].
