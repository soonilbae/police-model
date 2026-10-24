# police-model

경찰·치안 분야 한국어 언어모델을 원천 수집부터 학습·평가·시연까지 만드는 프로그램입니다. 기관 운영자가 이 저장소를 내려받아 명령으로 돌리는 것을 목표로 합니다([설계 철학](docs/overview/philosophy.md)). 지금 저장소(P0)에는 원천 등록 도구(`ingest`)와 얇은 실행·판정 층(spine)이 있습니다.

> **지금 되는 `pmodel` 명령 일곱** — 저장소 루트에서 `uv run --offline pmodel <명령>`: `next`(다음 단계 보이고 실행) · `run <단계>` · `status` · `decide` · `show <대상>` · `index` · `tool <도구> <명령>`(개발용). 모두 `--json` 을 받습니다. 화면과 `--help` 는 한국어이고, 막히면 끝의 「결과: … (끝 코드 N) — …」 줄과 다음 명령을 따릅니다. `status` 는 단계가 막혀도 끝 코드 0 — 막힌 이유를 숫자로 받으려면 `pmodel show <단계>`([사용자 시나리오](docs/guides/사용자시나리오.md) 머리 상자 「화면 읽는 법」). 처음 `pmodel status` 가 「pmodel.toml 이 없습니다」를 내면 저장소 루트에서 `cp pmodel.toml.example pmodel.toml`. `check`·`setup`·`label` 은 아직 없고, 원천 등록은 아직 도구 단독 명령(`docs/tools/ingest.md` §1)으로 돌립니다. 따라 하기: [사용자 시나리오](docs/guides/사용자시나리오.md).

처음이라면 이 순서로 읽으십시오.

1. [사용자 시나리오 0단계 — 준비](docs/guides/사용자시나리오.md#0-준비-한-번): 환경 설치와 경로 파일(「지금 저장소(P0)에서 준비하는 법」 상자).
2. [사용자 시나리오 2단계 — 원천 등록](docs/guides/사용자시나리오.md#2-register--원천-등록과-사전-선별): 「지금 저장소에서 되는 것 / 아직 안 되는 것」 상자와 결과를 보는 곳.
3. [`tools/ingest/README.md`](tools/ingest/README.md): 지금 돌릴 수 있는 명령, 결과 파일, 낡은 산출물 지우기.

개발자용 시험 명령(저장소 루트, 오프라인):

- 기본(빠름, 3분 안 목표 — 음성 대조·임시 저장소 종단 시험은 빠짐, CI 잡 `pytest`): `uv run --offline --frozen pytest -q --disable-socket`
- 전체(빠진 것까지, GPU·네트워크 시험만 뺌, CI 잡 `pytest-full`): `uv run --offline --frozen pytest -q --disable-socket -m "not gpu and not network"`

CI 는 PR 마다 둘 다 돌리고 둘 다 통과해야 합니다(D2-0161). `-m "slow or not slow"` 는 GPU·네트워크 시험까지 넣으므로 쓰지 않습니다. GPU·네트워크 표시 시험은 아직 없습니다 — 생기면 도는 곳은 다음 회차에 정합니다.

설계는 [`docs/design/architecture.md`](docs/design/architecture.md), 진행 상황은 [`docs/overview/status.md`](docs/overview/status.md) 에 있습니다. 라이선스는 Apache-2.0 입니다([`LICENSE`](LICENSE)).
