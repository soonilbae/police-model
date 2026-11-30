# police-model

경찰·치안 분야 한국어 언어모델을 원천 수집부터 학습·평가·시연까지 만드는 프로그램입니다. 기관 운영자가 이 저장소를 내려받아 명령으로 돌리는 것을 목표로 합니다([설계 철학](docs/overview/philosophy.md)). 지금 저장소에는 얇은 실행·판정 층(spine, `pmodel` 명령)과 `tools/` 아래 도구 스물(아래 목록)이 있습니다. 도구마다 어디까지 구현됐는지는 [진행 상황](docs/overview/status.md), 계약 판은 각 `tools/<도구>/tool.toml` 의 `contract_version` 이 정본입니다.

**도구 목록**(`tools/<도구>/` — 한 줄씩, 계약 정본은 각 `tool.toml` 과 `docs/tools/<도구>.md`):

- `ingest` — 원천 등록·반입(문서·QA 기록·평가 벤치)
- `pdf2md` — PDF 문서 변환
- `hwp2md` — 한글 문서(HWP) 변환
- `prep` — 정제(중복·위생·가림 표시와 원천을 가로지르는 표시 겹)
- `pbench` — 보존 ID·평가 묶음·차단 목록·근접 색인
- `derive` — 학습·평가 과제 만들기(옛 길 — 지금 학습 과제는 `trainset`)
- `chunk` — 문서 조각 나누기(생성·사전학습 문답의 붙일 자리)
- `trainset` — 사람 저작 QA·정제 문서 → 지시학습·강화학습·선호 쌍·사전학습 문답·기출꼴 문항의 결정적 변환, 일반·안전 원천 변환(`general`)
- `qagen` — 문서에서 문답 생성(생성 모델 — 두 판정 관문)
- `sftgen` — 문서에서 지시학습 자료 생성(생성 모델)
- `rephrase` — 다르게쓰기 생성(조각마다 뜻을 지킨 다른 글 — 사전학습 보강)
- `respgen` — 지시학습 응답 다시 쓰기(근거 + 마지막 줄 답 꼴)·자기 생성 응답
- `examgen` — 기출꼴 문항의 거짓 보기 생성과 판정
- `casegen` — 사례형 서류·문항 생성
- `verdict` — 실험 판정 통계·사전 등록(판정 몫은 사람 결정 D2-0420 으로 빠짐)
- `mix` — 학습 자료 섞기(사전학습 자료·지시학습 혼합)
- `ckpt` — 체크포인트(모델) 가져오기·관문
- `cpt` — 추가 사전학습
- `sft` — 지시학습
- `eval` — 채점(기출·감시 벤치·망각 문항)

> **지금 되는 `pmodel` 명령 일곱** — 저장소 루트에서 `uv run --offline pmodel <명령>`: `next`(다음 단계 보이고 실행) · `run <단계>` · `status` · `decide` · `show <대상>` · `index` · `tool <도구> <명령>`(개발용). 모두 `--json` 을 받습니다. 화면과 `--help` 는 한국어이고, 막히면 끝의 「결과: … (끝 코드 N) — …」 줄과 다음 명령을 따릅니다. `status` 는 단계가 막혀도 끝 코드 0 — 막힌 이유를 숫자로 받으려면 `pmodel show <단계>`([사용자 시나리오](docs/guides/사용자시나리오.md) 머리 상자 「화면 읽는 법」). 처음 `pmodel status` 가 「pmodel.toml 이 없습니다」를 내면 저장소 루트에서 `cp pmodel.toml.example pmodel.toml`. `check`·`setup`·`label` 은 아직 없고, 원천 등록도 `pmodel run register` 로 돌립니다(ingest 계약 판 17 — 도구 단독 명령 `docs/tools/ingest.md` §1 도 남아 있고 같은 결과). 따라 하기: [사용자 시나리오](docs/guides/사용자시나리오.md).

> **환경별 파이썬 판**(사람 결정 D2-0289 ① — 판은 2026-10-31 이 서버에서 직접 확인)
>
> | 환경 | 쓰는 것 | 파이썬 |
> |---|---|---|
> | 기본(저장소 작업 공간 — `uv run --offline`) | `pmodel`·수집(ingest)·한글 변환(hwp2md)·보존 ID(pbench) 등 데이터 처리 도구 | **3.14 고정**(지금 3.14.6) |
> | PDF 변환 엔진 환경 `envs/extract-gpu` | pdf2md 의 변환 엔진(MinerU) | 3.12(지금 3.12.14) — 엔진 호환 |
> | GPU 학습 환경 `envs/train-hf` | 작은 모델 만들기·학습·평가 | 3.12(지금 3.12.14) — 학습 엔진 호환 |
>
> 산출물의 재사용 열쇠(derivation_key)에는 그 환경의 파이썬 판과 라이브러리 판(기본 환경은 zstandard·pyarrow)이 들어갑니다. 그래서 **같은 결과의 재현은 그 환경의 판 안에서만 보장**합니다 — 판이 다르면 같은 내용(content_id 같음)이라도 열쇠가 달라 재사용되지 않고 다시 계산합니다. 다른 기계에서는 위 판과 `uv.lock`·각 환경의 lock 을 그대로 씁니다.

처음이라면 이 순서로 읽으십시오.

1. [사용자 시나리오 0단계 — 준비](docs/guides/사용자시나리오.md#0-준비-한-번): 환경 설치와 경로 파일(「지금 저장소(P0)에서 준비하는 법」 상자).
2. [사용자 시나리오 2단계 — 원천 등록](docs/guides/사용자시나리오.md#2-register--원천-등록과-사전-선별): 「지금 저장소에서 되는 것 / 아직 안 되는 것」 상자와 결과를 보는 곳.
3. [사용자 시나리오 — 표본으로 먼저(표본 잇기 규칙)·승인하기](docs/guides/사용자시나리오.md#표본으로-먼저--표본-잇기-규칙이-절이-정본-2026-10-31-d2-0290): 어떤 표본이 다음 단계 입력이 되나, 전체 실행을 여는 법.
4. [`tools/ingest/README.md`](tools/ingest/README.md): 지금 돌릴 수 있는 명령, 결과 파일, 낡은 산출물 지우기.

개발자용 시험 명령(저장소 루트, 오프라인):

- 기본(빠름, 3분 안 목표 — 음성 대조·임시 저장소 종단 시험은 빠짐, CI 잡 `pytest`): `uv run --offline --frozen pytest -q --disable-socket`
- 전체(빠진 것까지, GPU·네트워크 시험만 뺌, CI 잡 `pytest-full`): `uv run --offline --frozen pytest -q --disable-socket -m "not gpu and not network"`

CI 는 PR 마다 둘 다 돌리고 둘 다 통과해야 합니다(D2-0161). `-m "slow or not slow"` 는 GPU·네트워크 시험까지 넣으므로 쓰지 않습니다. GPU·네트워크 표시 시험은 아직 없습니다 — 생기면 도는 곳은 다음 회차에 정합니다.

설계는 [`docs/design/architecture.md`](docs/design/architecture.md), 진행 상황은 [`docs/overview/status.md`](docs/overview/status.md) 에 있습니다. 라이선스는 Apache-2.0 입니다([`LICENSE`](LICENSE)).
