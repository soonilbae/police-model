# pdf2md — PDF 텍스트층 → 쪽 정보를 지킨 Markdown(`md_docs`)

> 설계 [`architecture.md`](../design/architecture.md) §4(pdf2md 행)·§5.5·§6.1·§6.7, 결정 D2-0016·0019·0022·0024·0029·0039·0048·0065·0071 ②·0163·0164·0165 ⑪·0170·0171, 이 회차의 설계 범위 결정 **D2-0174·D2-0176·D2-0178·D2-0180·D2-0183·D2-0185·D2-0186·D2-0190·D2-0196·D2-0223·D2-0234**(판 2 정정 — 사람 결정 D2-0223 ②·D2-0226 ① 을 끝까지 적용, measure 셈 범위·병렬·승인 값 꼴), 사람 몫 Q2-112·Q2-113·Q2-115·Q2-118(**모두 사람 결정 D2-0198 로 닫힘**)·Q2-124(**사람 결정 D2-0226 ① 로 닫힘** — 재추출 쪽에서도 pdfium 생성 공백 = 공백)·**Q2-127**(열림 — §14.1), 사람 결정 D2-0216(4.0.12 재고정·거르지 않음·품질 4건)·D2-0219(학술 C 등급 범위)·D2-0226(① 재추출 쪽 생성 공백 ② docvortex 0.5.16 예외 ③ 문서 단위 병렬)·D2-0233(① 공백 기준에서 깨진 글자 이음매는 셈 밖). **지금 계약 판 2**(tool.toml `contract_version` 2 — 2026-10-24 D2-0223: 사람 결정 D2-0216 ③ 의 품질 4건 — 줄끝 하이픈과 줄 안 공백(§3.4.2·§3.4.4), 띠 안 본문 블록 바로잡기(§3.4.1), `pdf2md.no_parts_in_body` 판정(§2.4.2), 옛 OCR 표지 표시(§3.2.4) — 와 수락 기준 §10.1). 판 1 의 문서 판 이력: 1.1 = D2-0178, 1.2 = D2-0180, 1.3 = D2-0183, 1.4 = D2-0185, 1.5 = D2-0186, 1.6 = D2-0190, 1.7 = D2-0196(레코드 모양을 바꾸지 않은 문안 정리). **판 1 산출물(2026-10-23 사전 파일럿 4.0.11 표본 포함)은 판 2 규칙의 결과가 아닙니다** — 전체 변환 승인에는 판 2·4.0.12 로 다시 돌린 파일럿 표본이 필요합니다(승인은 계약 판·엔진 판에 묶임 — §0 10).
>
> **처음 읽는 분께 — 이 문서의 약칭**
> - **텍스트층** = PDF 안에 글자 부호로 들어 있는 글(복사·검색되는 글). 스캔 그림 속 글은 텍스트층이 아니고, 그것을 읽으려면 OCR(그림 글자 인식)이 필요합니다. 이 도구는 **OCR 결과를 쓰지 않습니다**(D2-0022).
> - **엔진** = 쪽의 구성(블록·읽기 순서·머리말 등의 역할)을 알려 주는 외부 프로그램 MinerU. **등급**(flash·basic·standard·advanced)은 MinerU 4.0 의 처리 수준입니다. **middle JSON** = MinerU 가 내는 쪽별 블록 목록(`docvortex.middle` 2.0 스키마).
> - **쪽 판정(triage)** = 변환 전에 쪽마다 「텍스트층이 쓸 만한가」를 가르는 일. **쪽 부속** = 머리말·꼬리말·쪽 번호·각주처럼 본문 흐름 밖에 있는 글(본문 사이에 끼우지 않고 따로 둠).
> - **기하 재추출** = 띄어쓰기가 사라진 쪽에서 글자 사이 거리로 공백을 다시 넣는 일(D2-0024).
> - **census** = 2026-10-23 PDF 텍스트층 전수 조사(`work/research/2026-10-23_pdf_census/REPORT.md`, 파일별 결과 `census_files.jsonl`) — 쪽 판정 규칙의 출발점이자 수락 시험의 기준. 도구의 입력은 아님. **원천 기준선** = 같은 규칙을 배포 라이브러리(pdfium)로 다시 잰 것(`work/research/2026-10-23_pdf2md_baseline/`).
> - **D2-NNNN** = 결정 장부([`rebuild-plan.md`](../plan/rebuild-plan.md) §10), **Q2-NNN** = 열린 결정([`open.md`](../decisions/open.md)). ㉠ 직접 잰 값, ㉡ 원문에서 읽은 값, ㉢ 남에게 들은 값(옮기지 않음).
>
> 계약의 기계용 정본은 [`tools/pdf2md/tool.toml`](../../tools/pdf2md/tool.toml)(`[parameters]` 는 pydantic 모델에서 다시 생성)과 [`types.toml`](../../packages/pmodel-core/src/pmodel_core/spec/types.toml) `md_docs`(정의의 정본은 hwp2md 계약 §3 — 두 생산자 공용 한 벌, pdf2md 는 그 정의에 맞추고 더 필요한 것은 §7 제안). 두 곳과 이 문서가 어긋나면 tool.toml·types.toml 이 맞고 이 문서를 고칩니다.
> 값은 [`config/convert.yaml`](../../recipes/police/config/convert.yaml) 의 `convert.*`(2026-10-31 설정 분리 — 공통은 `config.yaml`), 원천 위치·권리는 [`sources.toml`](../../recipes/police/sources.toml), 배선은 [`recipe.yaml`](../../recipes/police/recipe.yaml) 의 `convert_pdf` 단계(지금은 주석 블록 — §1.2; 레시피 문법상 단계 하나에 도구 하나라 hwp2md 의 `convert` 와 따로 — 이름을 묶을지는 조율자)입니다. 이 문서는 수치 값을 옮기지 않고 키를 가리킵니다.

## 0. 운영자가 돌리는 법 — 사전 파일럿 → 보고 → 승인 → 전체

> 표본으로 먼저 돌리는 규칙(어떤 표본이 다음 단계 입력이 되나 — 표본 잇기)은 [사용자 시나리오의 그 절](../guides/사용자시나리오.md#표본으로-먼저--표본-잇기-규칙이-절이-정본-2026-10-31-d2-0290) 한 곳이 정본입니다.

**전제(먼저 확인)**: ① 변환 엔진 환경을 **처음 설치할 때만** 네트워크가 필요합니다(그 뒤 변환은 네트워크 없이) ② 엔진은 외부 망과 끊긴 상태로만 돕니다 — 저장소 루트에서 `unshare -rn true` 가 오류 없이 끝나야 하고, 「Operation not permitted」 이면 관리자에게 「사용자 네트워크 이름공간(unprivileged user namespace)을 허용해 달라」고 요청합니다(컨테이너로 돌리는 길은 아직 없음) ③ 표준 등급(standard)은 GPU 가 있어야 하고 카드마다 남은 메모리가 도구 상수(§3 표 `GPU_MIN_FREE_GB`) 이상이어야 합니다 — 가벼운 등급(flash)은 GPU 없이 CPU 로 돕니다(다만 엔진 환경 설치 스크립트는 지금 GPU 가 있는 기계에서만 끝까지 통과) ④ 아래 7·8 의 보고·그림 스크립트는 **전수 조사 결과(census — `work/research/2026-10-23_pdf_census/`)가 있는 기계에서만** 층 가중·그림 대상 고르기가 됩니다(없으면 그 칸을 비우고 알림). ⑤ 저장소 루트의 `pmodel.toml`(경로 설정)은 **기계마다 하나**이고 git 에 올라가지 않습니다 — 여러 사람·세션이 같은 저장소 폴더를 쓰면 **지우거나 바꾸지 않습니다**(2026-10-23 사전 파일럿 도중 다른 세션이 지워 실행이 멈춘 일이 있음). 시험·임시 확인은 임시 저장소나 환경 변수(`PMODEL_CORPUS`·`PMODEL_OUTPUT`·`PMODEL_WORK`)로 합니다. ⑥ 도구는 쪽 판정·병합·렌더·문서 단위 검사를 **문서마다 별도 프로세스로 나눠** 돌립니다(사람 결정 D2-0226 ③ — §3.3.3). 동시에 도는 문서 수는 코어 수만큼(상한 64, 변환 중에는 한 번에 32파일씩 묶어 돌려 32 이하, 끝의 산출물 사후 검사는 최대 64)이고, 줄이려면 환경 변수 `PMODEL_PDF2MD_WORKERS=<수>` 를 줍니다(결과는 같고 시간만 다름). ⑦ **재현성**: 표준 등급(standard)은 GPU 추론이라 같은 표본을 다른 기계에서 돌리면 블록 경계·종류가 달라질 수 있습니다(§6.1) — 저장소를 받은 사람이 같게 얻는 것은 **텍스트층 글자까지**이고, 산출물 id·쪽 수·수락 셈(§10.1)은 이 기록의 수치와 다를 수 있어 그 기계의 결과로 다시 봅니다. 또 엔진 결과 캐시(§3.3.6)는 저장소에 없으므로 받은 사람의 첫 파일럿은 **모든 파일을 GPU 로** 돌립니다(이 기록의 2026-10-26 파일럿은 캐시를 다시 써서 GPU 시간이 0 에 가까웠음 — 그 속도·외삽을 일정으로 쓰지 않음, §5.5 「속도」). ⑧ **메모리 상한**: 주소 공간 제한(`ulimit -v`)은 GPU 엔진과 함께 쓸 수 없습니다(엔진 서버가 GPU 메모리 할당에 실패해 기동하지 못함) — 상한은 cgroup 으로 겁니다: `systemd-run --user --scope -p MemoryMax=<상한> <명령>`(근거 ㉢ 조율자 — 2026-11-01 깨끗한 사본 재현: `ulimit -v 32G` 로는 엔진이 기동하지 못했고, `MemoryMax=48G` 로는 같은 id `2ad802c4c562`·본문 바이트 같음).

값은 `recipes/police/config/convert.yaml` 의 `convert.*`(2026-10-31 설정 분리)를 읽고, 바꿀 때는 `recipes/police/config.local.yaml`(git 제외 — 처음이면 `config.local.yaml.example` 을 복사)에 적습니다. 운영 명령 `pmodel run` 은 명령 줄 값 덮기를 받지 않습니다.

| 차례 | 하는 일 | 명령·자리 | 지금 되나 |
|---|---|---|---|
| 1 | 엔진 환경 준비(한 번, 네트워크) | `scripts/research/2026-10-23_mineru_setup/setup_env.sh` — 날짜가 붙은 **연구 폴더의 설치 스크립트**(설치를 한 번에 하는 `pmodel setup` 은 아직 없음). 다른 자리에 설치했으면 env `PMODEL_PDF2MD_ENGINE_PYTHON` | 됨(GPU 있는 기계) |
| 2 | 파일럿 덮기 블록 적기 | `config.local.yaml` 에 아래 블록(등급 한 줄 — 처음은 `pdf_tier: flash`). 옛 사전 파일럿의 `pdf_engine_version: 4.0.11` 줄이 남아 있으면 **지움**(설치 판이 4.0.12 라 그 줄이 있으면 판이 달라 멈춤). **등급이 이미 정해졌으면**(config `convert.pdf_tier` 가 `decide_after_pilot` 이 아님 — 지금 `standard`, 사람 결정 D2-0198 ②) 이 블록과 4(flash)를 건너뛰고 5 만 돌려도 됩니다(flash 를 안 돌린 것은 결함이 아님 — 등급 비교는 등급을 정하기 전의 일) | 됨 |
| 3 | 사전 점검 | `pmodel run pilot_pdf --run kci --sample files:50 --precheck-only` — 엔진 판·라이선스·망 끊김·선정 목록(등급이 standard 이면 가중치·GPU 도)을 실행 없이 봄(하드웨어 점검 `pmodel check` 는 아직 없음). 가벼운 등급은 모델 가중치를 보지 않음 | 됨 |
| 4 | **파일럿(4.0.12) — 가벼운 등급** | run 마다 한 줄씩 냄(아래 명령 — 수 = config `convert.pdf_pilot`; run 이름 대응 `kci` ↔ `kci`, `police_manual` ↔ `manual`, `police_textbook`·`police_investigation_textbook` ↔ `textbook` 의 1 + 1). **끝날 때마다 화면의 산출물 자리(`pdf2md/<이름>/<id 12자>`)를 적어 둠**(7 에서 씀). ※ **함정**: 도구 코드를 고친 뒤 같은 명령을 다시 냈는데 **같은 id** 가 나오면 레코드가 같아 옛 산출물을 그대로 쓴 것이고, 그 폴더의 `measures.json` 은 **옛 코드의 셈**입니다(measure 정의만 바꾼 경우 — 2026-10-26 파일럿에서 실제로 겪음). 정석은 measure 를 바꾸는 쪽이 도구 판(`[tool] version`)을 올려 새 산출물이 생기게 하는 것이고(§2.6 머리), 판을 올리지 않은 개발 중에는 옛 폴더(`output/pdf2md/<이름>/<id 12자>/`)를 `work/` 아래로 옮긴 뒤 다시 돌립니다 | 됨 |
| 5 | **파일럿(4.0.12) — 표준 등급** | 먼저 가중치 확인 `envs/extract-gpu/bin/python -I scripts/research/2026-10-23_mineru_setup/download_weights.py --verify`(없으면 `--verify` 없이 받음 — 네트워크). 블록의 `pdf_tier` 를 `standard` 로 바꿔 3 의 점검 뒤 같은 네 줄, 산출물 자리를 적어 둠 | 됨(GPU — 카드마다 남은 메모리 조건) |
| 5b | 보조 표본 — 옛 OCR 표지 10편(kci, 표준 등급) | §5.4.1 의 개발 명령(`PMODEL_OUTPUT=<빈 자리>` + 보조 목록) — 되살린 논문 수가 세어지는지 보는 확인용(본 표본에는 그런 논문이 0편). 산출물 자리를 적어 둠(7 에서 함께 넘김) | 됨(개발 명령 — 보조 목록 `recipes/police/pilots/pdf2md_pilot_legacy_2026-10.tsv`, 2026-10-26 에 돎) |
| 6 | 결정성 두 번째 실행 | 운영 명령(`pmodel run`)으로는 **아직 없음**(같은 명령을 다시 내면 spine 이 「이미 끝남」으로 재사용). 개발 명령으로는 됨 — §6.1 「같은지 재는 법」의 명령(`PMODEL_OUTPUT=<빈 자리>` + 엔진 캐시 끔 + `+sample_cap=<n>`, 결과는 `<빈 자리>/pdf2md/md/` 아래) | 개발 명령으로 됨 |
| 7 | 보고 | `uv run --offline --frozen python -m pmodel_pdf2md report --artifacts <8개>`(옛 `scripts/pilot/pdf2md_report.py` 를 옮김 — §14.3) — 4·5 에서 적어 둔 산출물 자리 8개(등급 하나만 돌렸으면 4개)(+ 5b 의 보조 산출물 1개 — 보고 명령은 resolved_config 의 `pilot_selection.path` 로 보조 산출물을 가름)(이름 넷 `kci-md`·`police-manual-md`·`police-textbook-md`·`police-investigation-textbook-md` × 등급 둘). 적어 두지 못했으면 `output/pdf2md/<이름>/` 아래 판 디렉터리들(`_versions.jsonl` 에 판 순서)과 각 디렉터리의 `resolved_config.yaml` 의 `tier` 로 가름 — `output/_runs/pilot_pdf/<run>/status.sample.json` 은 같은 run 의 마지막 실행 하나만 가리킴 → `work/pdf2md-pilot/<날짜>/REPORT.md` | 됨 |
| 8 | 쪽 그림 보기 | `uv run --offline --frozen python -m pmodel_pdf2md show --artifact <산출물> [--doc <문서 id>] [--png-dir <자리>] [--corpus-dir <원천 뿌리>]`(`--corpus-dir` 이 없으면 pmodel.toml 의 corpus_dir) — 문서 하나의 변환 본문(쪽 표식 포함)과 원본 쪽 그림(옛 `scripts/pilot/pdf2md_render_pages.py` 를 대체 — §14.3, 쪽을 고르던 일은 `--doc` 으로 문서를 골라 봄) | 됨 |
| 9 | **사람에게 보고하고 멈춤** | 조율자가 결과를 사람에게 올림 — 품질 4건의 수락 셈(§10.1 — 7 의 보고서에는 없고 독립 판정 보고서에 있음, 2026-10-26 판은 `work/research/2026-10-26_pdf2md_v5_judge/REPORT.md`; 두 보고서를 함께 올림)과 보조 표본(5b)의 옛 표지 수를 함께. 4.0.11·계약 판 1 산출물은 비교용으로만(승인에 쓸 수 없음) | — |
| 10 | 사람 승인 → 승인 표시 | 사람이 등급과 「전체 진행」을 정하면 **조율자가 장부(`docs/plan/rebuild-plan.md` §10)에 결정 행을 올려 번호(`D2-NNNN`)를 줍니다** — 운영자는 보고서·화면에서 받은 그 번호를 적습니다(도구는 꼴 `D2-` + 숫자 네 자리만 보고(tool.toml `full_run_approval` 의 pattern) 장부에 있는지는 보지 않음 — 다른 기관은 자기 결정 기록의 번호를 같은 꼴로 써도 됨). `config.yaml`(커밋)에 `convert.pdf_tier: <등급>` 을, **이 기계의 `config.local.yaml`(git 제외)에** `convert.pdf_full_run_approval` 을 적음(배포 config 의 승인값은 null — 승인한 표본이 이 기계의 산출물이라; hwp2md 와 같은 자리, 사람 결정 D2-0209 ③ 의 한글 문서 승인 선례). 값은 **원천마다 한 항목**을 쉼표로 이은 것 `D2-NNNN@<kci 표본 id 12자>,D2-NNNN@<매뉴얼 표본 id 12자>,…` — 실행마다 그 실행과 맞는 항목이 **하나라도** 있으면 통과(파일럿 산출물이 원천마다 따로라 항목 하나로는 그 원천만 열림, D2-0234 ⑥). 각 표본은 **같은 엔진 판·같은 등급·같은 계약 판·같은 도구 소스**여야 함(4.0.11 사전 파일럿으로는 4.0.12 전체가 열리지 않음). ⚠ **승인 뒤 pdf2md 코드·계약을 한 글자라도 고치면 승인이 무효**입니다(도구 소스 digest 가 달라져 `full_run_not_approved` — §2.4.1 ⑦): 승인을 받기 전에 코드를 동결·커밋하고, 고쳤으면 파일럿을 다시 돌려 다시 승인받습니다. 승인 값이 맞는지는 11 의 사전 점검(`pmodel run convert_pdf --run <원천> --precheck-only` — 실행 없이 봄)으로 확인합니다(옛 「11 이 없음」은 2026-10-27 풀림 뒤 낡은 문구라 2026-11-01 고침). `config.local.yaml` 의 사전 파일럿 블록은 **지움**(남아 있으면 전체 실행이 판 덮기로 거부됨 — D2-0190 ①) | 됨(값 적기) |
| 11 | 전체 변환 | `pmodel run convert_pdf` | **됨**(ingest 계약 판 8 의 경로 배정 뒤 recipe.yaml 에 `convert_pdf` 가 풀림) — 원천마다 사람 승인(config `convert.pdf_full_run_approval`) 뒤. 옛 칸 「아직 없음」은 2026-10-31 고침 |

파일럿 동안 `config.local.yaml` 에 적을 블록(끝나면 지움). 엔진 판은 적지 않습니다 — 설치된 판이 2026-10-24 에 4.0.12 로 다시 고정되어(사람 결정 D2-0216 ①) config.yaml 의 값과 같습니다:

```yaml
convert:
  pdf_tier: flash              # 5 단계에서 standard 로 바꿈
```

run 마다 낼 명령(수는 config `convert.pdf_pilot` 의 값 — 바꾸면 함께):

```
pmodel run pilot_pdf --run kci --sample files:50
pmodel run pilot_pdf --run police_manual --sample files:20
pmodel run pilot_pdf --run police_textbook --sample files:1
pmodel run pilot_pdf --run police_investigation_textbook --sample files:1
```

## 목차

0. [운영자가 돌리는 법](#0-운영자가-돌리는-법--사전-파일럿--보고--승인--전체)
1. [이 판의 범위와 입력 의존](#1-이-판의-범위와-입력-의존)
2. [계약](#2-계약) — 입력 · 출력 · 파라미터 · 경계 검사 · 오류 · measures
3. [처리 단계](#3-처리-단계) — 바이트 확인 · 쪽 판정 · 엔진 호출 · 병합 · 렌더 · 문서 단위 검사
4. [손실 장부](#4-손실-장부)
5. [표본 실행과 파일럿 표집](#5-표본-실행과-파일럿-표집)
6. [이식성 · 공급망 · 라이선스 · 의존](#6-이식성--공급망--라이선스--의존)
7. [md_docs 변경 제안](#7-md_docs-변경-제안)
8. [ingest 쪽에 필요한 것 — 안건 문안](#8-ingest-쪽에-필요한-것--안건-문안)
9. [구현 단위 표](#9-구현-단위-표)
10. [시험이 볼 것](#10-시험이-볼-것)
11. [설계 범위 안의 결정](#11-설계-범위-안의-결정)
12. [선행 연구 비교](#12-선행-연구-비교)
13. [v1 에서 가져온 것 / 버린 것](#13-v1-에서-가져온-것--버린-것)
14. [사람 몫](#14-사람-몫)

---

## 1. 이 판의 범위와 입력 의존

**한 번 실행 = 원천 하나의 `raw_files` 산출물 하나 → `md_docs` 산출물 하나.** 권리가 산출물 단위로 붙으므로(D2-0039) 원천을 섞지 않습니다. 명령은 `convert` 하나(+ 점검용 `postcheck`·`toolspec`·`triage`).

이 판이 하는 일:

1. 입력 `raw_files` 에서 **`triage.convert = true` 이고 `triage.route = "pdf2md"` 인 행만** 고릅니다(D2-0065 — 변환기는 스스로 형식을 판정하지 않음).
2. 고른 행의 PDF 바이트를 열어 **변환 전 쪽 판정**을 합니다(§3.1·§3.2). 파일 전체가 OCR 로만 읽히는 PDF 는 변환하지 않고 표시하며(D2-0022 고정 규칙), 쓸 수 없는 쪽은 쪽 단위로 뺍니다(D2-0163 ①③).
3. 남은 쪽만 MinerU 에 텍스트층 방식(`ocr_mode="txt"`)으로 넘겨 쪽 구성을 받습니다(§3.3).
4. MinerU 의 블록 문자열을 텍스트층과 맞춰 **텍스트층에 없는 글자를 걷어내고**(D2-0163 ②), 띄어쓰기가 사라진 쪽만 기하 재추출로 바꾸고(D2-0024), 줄끝 위치를 기록합니다(§3.4). MinerU 가 준 읽기 순서는 **다시 정렬하지 않습니다**(D2-0029).
5. 쪽 표식·쪽 지도·쪽 부속·블록 좌표를 담은 `md_docs` 를 냅니다(§2.2·§3.5).

**하지 않는 일**: 형식 판정·경로 배정(ingest), OCR, 쪽 역할 분류·머리말 제거·줄끝 이음·띄어쓰기 모델 보정·표 정규화·중복 대표 선택(prep), 관련성 판정(ingest 1차·prep 본문).

### 1.1 PDF 바이트를 여는 판정은 pdf2md 하나가 한다(D2-0174 ①)

설계 §5.5·D2-0022 는 OCR 전용 판정을 「`ingest triage` 가 변환 전에」 한다고 적었습니다. 이 계약은 **실행 자리만** pdf2md 의 변환 전 단계로 옮깁니다 — 규칙·문턱·효과(변환하지 않음·GPU 를 쓰지 않음·지우지 않고 사유 표시)는 그대로입니다. 이유: 쪽 단위 제외(쪽 표식을 빼는 일)는 변환기만 할 수 있으므로 파일 단위 판정(쪽 판정의 합)과 같은 규칙을 두 도구가 따로 갖게 되고(D2-0065 가 막으려던 것), ingest 소스를 고치면 기존 ingest 산출물의 캐시 키가 모두 바뀝니다(게시판 8번 메모). 그래서 **ingest 는 PDF 바이트를 열지 않고**(magic·sha256·이름만), PDF 를 여는 판정은 모두 여기 둡니다 — 2026-10-15 선별의 옛 OCR 표지 규칙(§3.2.4 — kci run 은 사람 결정 D2-0198 ③ 으로 되살림)도 같습니다. 설계 §4·§5.4·§5.5 와 config `convert.pdf_triage` 주석을 같은 말로 고쳤습니다.

### 1.2 지금 입력이 0 이다 — ingest 쪽 의존(㉠ 2026-10-23 조율자 측정)

- ingest 가 낸 원본 파일 목록(`output/ingest/*-raw/*/index`)의 **모든 행에서 `triage.route = null`, `triage.convert = null`** 입니다(admrul-raw 만 해도 pdf 84,578·hwp 62,182·hwpx 65,668 행). 설계의 경로 배정 `route_assignment = by_canonical_format`(D2-0065)이 아직 구현되지 않았습니다.
- KCI·DOAJ·경찰 매뉴얼·교재는 ingest 원본 파일 목록 자체가 없습니다(KCI·DOAJ 는 원천 행도 없었음 — 이 회차에 등록안을 둠, §2.1).

그래서 지금 레시피대로 돌리면 고를 행이 없어 precheck 가 `no_rows_selected` 로 멈춥니다(§2.5). **보통 방식의 설계는 바꾸지 않습니다**(변환기는 형식을 판정하지 않음). 이번 회차의 파일럿만은 사람 지시로 **파일럿 입력 방식**(§5.3 — 커밋한 고정 목록 + 원천 행, 표본 산출물만)으로 돌립니다. 풀 일은 ingest 회차의 안건으로 §8 에 문안을 적었습니다. 그 전까지 이 도구의 시험은 합성 `raw_files` fixture 로 돕니다. 보통 방식의 파일럿·전체 실행은 §8 의 ①②가 끝나야 돌 수 있습니다.

레시피 배선은 recipe.yaml 의 주석 블록 `convert_pdf` 입니다(도구 구현 전에 run 을 켜면 다른 단계 실행이 막히므로 구현 회차가 주석을 풉니다).

**hwp2md 와 다른 점(조율자가 맞출 것)**: hwp2md 계약은 같은 의존을 「과도 모드」(`input_select = ingest_format` — ingest 가 적은 `format` 으로 고름, D2-0173 ①)로 풀었습니다. pdf2md 는 과도 모드를 두지 않습니다 — KCI·DOAJ 는 관련성 1차 등급(`convert`)이 없으면 범위 밖 논문까지 변환하게 되어 `format` 만으로는 고를 행이 정해지지 않고, KCI·DOAJ·매뉴얼·교재는 원본 파일 목록 자체가 없어 어차피 ingest 회차가 필요하기 때문입니다(그 전의 파일럿은 §5.3). 두 변환기가 같은 방식을 쓰게 하려면 조율자가 정합니다(보고 ⑤).

---

## 2. 계약

### 2.1 입력

| 역할 | 타입 | 필수 | 권리 | 뜻 |
|---|---|---|---|---|
| `raw` | `raw_files` | 보통 방식에서 예(파일럿 방식에서는 없음 — §5.3) | carries_rights, action `store` | 원천 하나의 원본 파일 목록. 소비자 precheck = types.toml `raw_files` 의 checks ∪ requires(행마다 파일 존재·크기 일치 포함) |

**입력 방식은 둘이고 run 하나는 하나만 씁니다**: 보통 방식 = `raw` 가 있음(레시피 단계 `convert_pdf`), 파일럿 방식 = `raw` 가 없고 `source_entry` 가 준 원천 행 + `pilot_selection`(레시피 단계 `pilot_pdf`, §5.3 — 표본 산출물만). 아래 「고르는 행」은 보통 방식의 규칙입니다.

- **고르는 행**: `triage.convert = true` ∧ `triage.route = "pdf2md"`. 그 밖의 행은 세기만 합니다(measure `pdf2md.ledger.rows_not_routed`). 고른 행의 `format` 은 `pdf` 또는 `image` 여야 하고(그 밖이면 상류 계약 위반 — `input_route_format`), `triage.exclude_reason` 은 null 이어야 합니다(같은 이유).
- **원천 파일 위치**: 행의 `path_on_disk`(있으면) 또는 `path` — 언제나 `corpus_dir` 기준 상대경로(`entry.path_relative_nfc`). 이 도구는 절대경로를 입력으로 받지 않습니다(§6.1).
- **원천이 적어 둔 언어**: 행의 `origin.lang`(ISO 639-1, §8 ③ 의 제안 필드)이 있으면 그것으로 글자 판정 방식(§3.2.1)을 고르고, 없으면 파라미터 `script_default`.
- 원천 행: `sources.toml` 의 `police_manual`·`police_textbook`·`police_investigation_textbook`(권리 확정 — D2-0154 ①)과 이 회차에 등록안을 둔 `kci`·`doaj`(권리 사람 확정 D2-0198 ⑤ — 과제 안 학습 허용·재배포 금지), 그리고 `admrul` 첨부(경로 배정 뒤). 원천별 어댑터·표본 수는 §5·§8.

### 2.2 출력 — `md_docs` 한 벌(정의는 hwp2md 계약 §3, types.toml 주석)

역할 `md`, 타입 `md_docs`, provenance `human`, parent = 입력 `raw`(carries_rights). 파일은 `documents/shard_{idx:06d}.jsonl.zst` 뿐이고(사이드카 없음), **고른 행(표본이면 고른 표본) 하나 = 레코드 하나**입니다 — 변환하지 않거나 실패한 파일도 레코드를 남기고 표시합니다(지우지 않음, 설계 §5.4). 아래는 그 정의에 pdf2md 가 넣는 값입니다.

| 필드 | pdf2md 의 값 |
|---|---|
| `id` | `"md:" + source_id[4:]`(공용 규칙) |
| `source_id` | 입력 행의 `id`(`raw:<path>`) |
| `md` | §3.5 렌더 결과. 파일 단위 제외·실패면 `""` |
| `page_basis` | `pdf-physical`(물리 쪽, 1부터). `image` 형식 행도 같음 |
| `pages_total` | pdfium 이 센 쪽 수. **파일 실패(exclude_reason ∈ {conversion_error, conversion_timeout, encrypted}) 이면 failure.code 와 무관하게 null**(공용 규칙 — open_failed·zero_pages·extract_failed·engine_error·engine_timeout·doc_check·drm·password 모두; 그때 md ""·page_map []·pages_excluded []). 형식 `image` 행도 null(D2-0185 ④) |
| `page_map[]` | 남은 쪽마다 `{page, label, start_char, end_char, flags}`(공용 꼴 — `flags` ⊆ enums.page_flags, 표시가 없으면 빈 목록, D2-0178). `source_bbox` 는 쓰지 않음(좌표는 `blocks`) |
| `pages_excluded[]` | 뺀 쪽 `{page, reason}` — 사유 닫힌 목록은 §2.2.1 의 쪽 사유 |
| `extractor` | `{tool: "pdf2md", engine: "mineru" \| "fake", engine_version: <설치된 mineru 판> \| <가짜 엔진 판 문자열 전체 — `fake-1` 에 손잡이가 있으면 `+fault:…+deadline:…`, §3.3.5>}`. 등급·나머지 판 고정값은 resolved_config·manifest(`engine_versions`)에 있음 — 레코드마다 복제하지 않음 |
| `quality` | 공용 `body_chars` + pdf2md 키(§2.6 `quality` 표) |
| `triage` | `{flags[], exclude_reason}` — 파일 단위 사유(§2.2.1). flags 는 enums.triage_flags 안 |
| `failure` | `exclude_reason ∈ {conversion_error, conversion_timeout, encrypted}` 일 때만 `{code, detail}` — code 는 §2.2.1 표, detail 은 첫 줄 ≤ 200자·절대경로 없음 |
| `page_parts[]` | 쪽 부속 `{page, role, text}`(§3.4.5). anchor_char 는 쓰지 않음(PDF 에는 각주 참조 자리가 구조로 없음). 계약 판 2: 엔진이 같은 문서 다른 쪽에서 머리말·꼬리말·쪽 번호로 분류한 글과 같은 글이 쪽 위·아래 띠의 본문 블록으로 나오면 그 역할로 옮겨 여기에 둠(§3.4.1 「띠 안 본문 블록 바로잡기」 — 지우지 않음) |
| `tables[]` | 본문 안 HTML 표마다 `{n, page, start_char, end_char, rows, cols, cells, merged_cells, nested}` |
| `figures[]` | 그림 자리 표시 `<!-- figure: n -->` 마다 `{n, page, start_char, end_char}` |
| `blocks[]` | 본문 블록마다 `{page, start_char, end_char, kind, source_bbox, continues_prev}`(kind ∈ enums.block_kind, D2-0178) — `source_bbox` = MinerU bbox(쪽 크기 대비 0~1, 원점 왼쪽 위 `[x0, y0, x1, y1]`). kind 는 §3.4.1 표 |
| `line_ends[]` | §3.4.4 의 줄끝 위치(코드포인트 오프셋, 오름차순). 계약 판 2: 줄끝 하이픈으로 끝난 줄은 하이픈 `-` 바로 뒤(하이픈은 지우지 않음 — 잇기·하이픈 지우기는 prep) |
| `outline` | 쓰지 않음(hwp2md 몫) |

#### 2.2.1 사유 목록

**파일 단위**(레코드의 `triage.exclude_reason`·`failure.code`). `ocr_only` 는 §7 P-1 채택으로 공용 enums 에 있음(D2-0178).

| 경우 | exclude_reason | failure.code | 판정 근거 |
|---|---|---|---|
| magic 이 PDF 가 아님(상류가 표시를 놓친 것) | `conversion_error` | `not_pdf` | 앞 바이트 `%PDF-` 없음 |
| 0 바이트 | `conversion_error` | `empty_file` | 크기 0 |
| 열기 실패 | `conversion_error` | `open_failed` | pdfium 이 열지 못함(열기 오류가 암호(4)·보안 방식(5)이 아닌 모든 경우 — 끝이 잘린 파일은 오류 3, ※) |
| 쪽 0 | `conversion_error` | `zero_pages` | 열린 뒤 쪽 수를 직접 셈(= 0), 또는 트레일러·쪽 트리의 `/Count 0` |
| 열리지 않는 암호(비표준 보안 처리기 = DRM) | `encrypted` | `drm:<처리기 이름 \| unknown>` | 빈 암호로 열기 실패 + 열기 오류 = 보안 방식(5). 처리기 이름은 바이트에서 찾아 적는 참고값일 뿐 판정 근거가 아님(§3.1) |
| 열리지 않는 표준 암호(사용자 암호 필요) | `encrypted` | `password` | 열기 오류 = 암호(4), 또는 오류 5 이고 바이트에서 찾은 처리기가 `/Standard`(D2-0183 ②) |
| 파일 전체가 OCR 로만 읽힘 | `ocr_only` | — | §3.2.3 파일 판정 `scan_only`·`garbled`·`hangul_missing`, 형식 `image`, 옛 OCR 표지(§3.2.4 — `revive_prior_ocr_only = false` 일 때만) |
| 모든 쪽이 빈 쪽 | `near_empty` | — | 쪽 판정이 모두 B(§3.2.2) — md 는 표식만 든 그대로 |
| 엔진 실패(재시도 뒤에도) | `conversion_error` | `engine_error:<종류>` | §3.3.4 |
| 엔진 시간 초과(재시도 뒤에도) | `conversion_timeout` | `engine_timeout` | §3.3.4 |
| 모든 쪽 추출 예외(쪽 판정이 모두 E) | `conversion_error` | `extract_failed` | census 의 broken 과 같음(D2-0183 ⑦). 열리고 쪽 수는 세지만 쪽을 불러오지 못하는 파일도 여기(pages_total null — D2-0185 ④) |
| 문서 단위 검사 실패 | `conversion_error` | `doc_check:<검사 이름>` | §3.6 — 도구 결함 신호(measure 로 드러남) |

**레코드가 되지 않는 것**: 문서 단위 병렬 일꾼(§3.3.3) 안에서 난 **프로그래밍 예외**(위 표의 판정이 아닌 예외 — 버그)는 그 파일의 실패 레코드(`extract_failed`·`doc_check`)로 바꾸지 않고 **실행 실패 `internal_error`**(§2.5, 결함)로 올립니다(D2-0234 ⑤ — 결함이 「실패 파일 몇 편」으로 조용히 묻히지 않게, v1 K5). 위 표의 `extract_failed`(pdfium 이 쪽을 불러오지 못함)·`engine_error`(엔진 실패)·`doc_check:<이름>`(검사가 어김을 찾음)은 데이터의 판정이라 그대로 레코드입니다.

※ **사유를 가르는 순서**(㉠ test-engineer 사전 조사 + ㉢ 원천 기준선 `work/research/2026-10-23_pdf2md_baseline/errcodes.json` — 직접 확인): pdfium 은 합성 0쪽 문서를 「성공」 코드로 실패시키고 오류 코드에 **앞 파일의 값이 남는** 일이 있습니다. 그래서 ① 바이트 확인(0 바이트·magic) ② **파일마다 새 상태에서** 열기 — 오류 코드는 그 열기 직후에만 읽음 ③ 열렸으면 쪽 수를 직접 셈(0 이면 `zero_pages`) ④ 열지 못했으면 오류 = 암호(4)이면 `encrypted`·`password`, 보안 방식(5)이면 `encrypted`(처리기 이름으로 drm·password), 그 밖이면 `open_failed`. 「새 상태」는 파일마다 열기 직전에 없는 경로를 한 번 열어 오류 코드를 「파일 없음(2)」으로 맞추는 것으로 지킵니다(pdfium 은 0쪽·쪽 수 음수 문서에서 열기 오류를 쓰지 않아 앞 값이 남음). 바이트에서 쪽 트리 `/Count` 가 0 이하면 `zero_pages`·pages_total null(D2-0183 ②③). 실데이터에서 DRM 17편은 새 프로세스·순서 바꿈에도 오류 5 로 같았고, 열리는 0쪽 문서는 없었습니다. 오류 코드 값은 `failure.detail` 에도 적습니다.

**census 이름 ↔ pdf2md 사유 대응**(파일럿 보고·사람이 읽는 표에 씀 — D2-0180 ⑥⑧):

| census 판정(조사) | pdf2md(레코드) | 사람에게 보이는 이름 |
|---|---|---|
| `text` | 변환(exclude_reason 없음) | 정상 |
| `mixed` | 변환 + `pages_excluded` | 일부 쪽 뺌 |
| `scan_only` | `ocr_only`(quality.file_class `scan_only`) | 스캔본 |
| `garbled`(한글 빠짐 포함) | `ocr_only`(file_class `garbled` 또는 `hangul_missing` — 같은 파일이 다른 이름일 수 있음) | 글자 깨짐 · 한글 빠짐 |
| `empty` | `near_empty` | 빈 문서 |
| `broken` 의 open_error | `conversion_error`·`open_failed` | 열리지 않음 |
| `broken` 의 zero_pages | `conversion_error`·`open_failed`(실데이터 2편은 끝이 잘린 파일 — 열기 오류 3) | 열리지 않음(파일 잘림) |
| (DRM — census 는 broken) | `encrypted`·`drm:<이름>` | 암호(열람 제한) |
| (옛 OCR 표지) | `revive_prior_ocr_only = false` 면 `ocr_only` + flag `prior_ocr_only`, `true`(되살림 — 지금 값)면 새 규칙의 판정 + flag `prior_ocr_only`(계약 판 2) | 이전 선별에서 뺀 스캔본 / 이전 선별에서 뺐다가 되살린 논문 |

**flags**(공용 — P-1 채택분 포함): 위 exclude_reason 과 같은 이름, 그리고 `engine_warning`(엔진 경고가 있었으나 결과는 냄 — 정규화가 버린 블록 등, 건수는 quality), `parts_dropped`(본문에 옮기지 못한 개체 — 수식 블록 등), `prior_ocr_only`(P-1, 옛 OCR 표지 규칙에 걸림 — 빠졌는지는 `exclude_reason` 이 말함: 되살림(`true`)에서는 표시만 하고 변환함, §3.2.4), `text_stripped`(P-1, 텍스트층에 없는 글자를 걷어냄 — 수는 quality).

**쪽 단위**(`pages_excluded[].reason` — 생산자 계약 목록, 정본 이 표):

| reason | 쪽 판정(§3.2.2) | 뜻 |
|---|---|---|
| `scan_image` | I | 글자가 문턱 미만이고 그림이 덮음(스캔 쪽·그림 쪽·비트맵 글줄 쪽) |
| `ocr_layer` | O | 스캔 그림 위에 남이 만든 투명 OCR 글자층 — config `convert.pdf_triage.invisible_ocr_layer` = `exclude_and_count`(D2-0163 ③) |
| `vector_only` | V | 글자가 윤곽선으로 바뀐 쪽·도표 |
| `garbled` | G | 텍스트층이 깨짐(config `convert.pdf_triage.garbled_page_share` 등) |
| `page_error` | E | 그 쪽 추출 중 예외 |
| `engine_failed` | — | 엔진이 그 쪽 범위를 재시도 뒤에도 처리하지 못함(§3.3.4 쪽 격리) |
| `ocr_only_file` | T·P·B | 파일째 `ocr_only` 로 빠진 파일의, 그 자체로는 사유가 없는 쪽(§3.2.3 ※ — 공용 식 「표식 수 = pages_total − len(pages_excluded)」을 지키려고) |

빈 쪽(B)과 기호 글꼴만 잃은 쪽(P)은 빼지 않습니다(B 는 내용 손실이 아니고 표지 제목·쪽 번호가 있을 수 있음, P 는 본문이 멀쩡함 — census 조사 §2).

### 2.3 파라미터 (계약 판 2 — 판 1 과 이름·꼴은 같고 `revive_prior_ocr_only` 의 뜻만 바뀜. 정본은 pydantic `pmodel_pdf2md.params:ConvertParams`, tool.toml `[parameters]` 는 생성물)

| 이름 | 꼴 | 기본 | 값의 출처 | 뜻 |
|---|---|---|---|---|
| `raw` | 산출물 참조 `{ref, content_id, path}` \| null | null | recipe `consumes.raw` | 보통 방식의 입력 raw_files(파일럿 방식에서는 없음) |
| `source`·`adapter`·`inputs`·`id_fields`·`rights` | spine `source_entry` 꼴 | null | recipe `source_entry`(파일럿 방식에만) | 원천 키·후보 어댑터 이름(기록만)·위치 glob·(빈 목록이어야 함)·권리 — 파일럿 방식에서만 값이 있고 `raw` 와 함께 올 수 없음 |
| `pilot_selection` | `{path, sha256}` \| null | null | config `convert.pdf_pilot.selection`(파일럿 방식에만) | 커밋된 파일럿 선정 목록(§5.4) |
| `engine` | `mineru` \| `fake` | `mineru` | (레시피는 주지 않음) | `fake` = 시험·배선 점검용 결정적 가짜 엔진(§3.3.5). 산출물 `extractor.engine` 에 그대로 남음 |
| `engine_version` | str \| null | null | config `convert.pdf_engine_version` | `engine = mineru` 이면 필수 — 설치된 mineru 판과 같아야 함(§6.2). `fake` 이면 값 없음 |
| `tier` | `flash` \| `basic` \| `standard` \| `advanced` \| `decide_after_pilot` | 필수 | config `convert.pdf_tier` | 구현 = `flash`·`standard`(config `convert.pdf_tier_candidates`). `decide_after_pilot` 이면 `tier_undecided`(파일럿은 명령 줄로 등급을 줌 — §5.2) |
| `non_text_layer_chars` | `strip` | 필수 | config `convert.pdf_non_text_layer_chars` | D2-0163 ② |
| `respace` | `auto` \| `always` \| `off` | 필수 | config `convert.respace` | D2-0024 ① |
| `spacing_detect_word_len` | float > 0 | 필수 | config `convert.spacing_word_len.detect`(★ 새 키) | 쪽 탐지: 한글 어절 평균 길이가 이 값을 넘으면 띄어쓰기 소실 쪽 |
| `spacing_fail_word_len` | float > 0 | 필수 | config `convert.spacing_word_len.fail`(★ 새 키) | 처리 뒤에도 넘으면 그 쪽 `spacing_fail`(학습 제외는 prep, D2-0024 ③) |
| `page_min_chars` | int ≥ 1 | 필수 | config `convert.pdf_triage.page_min_chars` | §3.2.2 |
| `garbled_page_share` | float (0,1) | 필수 | config `convert.pdf_triage.garbled_page_share` | §3.2.2 |
| `garbled_file_share` | float (0,1] | 필수 | config `convert.pdf_triage.garbled_file_share` | §3.2.3 |
| `hangul_missing_char_ratio` | float (0,1) | 필수 | config `convert.pdf_triage.hangul_missing_char_ratio` | §3.2.3 |
| `invisible_ocr_layer` | `exclude_and_count` | 필수 | config `convert.pdf_triage.invisible_ocr_layer` | §3.2.2 O 쪽 |
| `vector_path_segments` | int ≥ 1 | 필수 | config `convert.pdf_triage.vector_path_segments`(사람 결정 D2-0198 ④ — 15,000 유지) | §3.2.2 V 쪽 |
| `revive_prior_ocr_only` | bool \| null | null | config `convert.pdf_triage.revive_prior_ocr_only` — **kci run 에만 배선** | false = 옛 OCR 표지 규칙(§3.2.4)을 계산해 걸리면 표시하고 뺌, **true = 계산해 표시만 하고 빼지 않음**(되살림 — 계약 판 2, 사람 결정 D2-0209 ⑦), null = 계산하지 않음(옛 선별을 거치지 않은 원천). 판 1 은 true·null 을 같게(계산 안 함) 다뤘음 |
| `script_default` | `ko` \| `latin` \| `other` | `ko` | 도구 기본(레시피는 주지 않음) | 행에 `origin.lang` 이 없을 때의 글자 판정 방식 |
| `seed` | int ≥ 0 | 0 | 도구 기본 | 엔진에 넘김(seeded = true, D2-0031 ①) |
| `sample` | `{files: N}` \| `{fraction: p}` \| null | null | 명령 줄 `--sample` | §5.1 |
| `full_run_approval` | str \| null | null | config `convert.pdf_full_run_approval`(이 기계의 값은 `config.local.yaml`) | 전체 변환의 사람 승인 — `D2-NNNN@<파일럿 표본 산출물 id 12자>` 항목 하나 이상을 쉼표로 이은 것(원천마다 하나 — 실행과 맞는 항목이 하나라도 있으면 통과, D2-0234 ⑥). 판정은 §2.4.1 `params.full_run_approved`. cache_ignore(산출물 정체 밖) |
| `sample_cap` | int ≥ 1 \| null | null | config `convert.pdf_pilot` 의 그 원천 몫(run 마다 배선 — `kci`·`manual`·`textbook`) | 승인 없는 표본 실행의 파일 수 상한(새 기준값 아님 — 사람이 정한 파일럿 수). null 이면 그 원천은 승인 없는 표본 실행 불가(파일럿 수를 그 원천을 파일럿할 때 정함). cache_ignore(D2-0190 ②) |
| `limit` | int ≥ 1 \| null | null | 명령 줄 `--limit` | §5.1 |
| `log_level` | `debug`\|`info`\|`warning` | `info` | — | cache_ignore |

- 워커 수·스레드 상한·시간 상한·엔진 캐시 위치는 **파라미터가 아닙니다** — 결과에 영향이 없거나(워커·스레드) 실행 문맥이라(캐시) 도구가 정하고 `logs/run_context.json`·measure 에 남깁니다(§3.3.3). 문서 단위 병렬의 일꾼 수(사람 결정 D2-0226 ③)도 같습니다 — min(코어 수, env `PMODEL_PDF2MD_WORKERS`, 64), 실행 문맥이라 정체성 밖이고 실제 수를 `logs/run_context.json` 에 적습니다(§3.3.3). 결과에 영향이 있는 고정값은 §3 의 「도구 상수」 표(계약 판에 묶임).
- `ocr_mode` 는 파라미터가 아닙니다 — **언제나 `txt`**(auto 금지, D2-0163 ⑥). `image_analysis` 도 언제나 끔.
- 파라미터 이름이 config 잎 하나에 하나씩 대응하는 것은 recipe `params_from_config` 가 잎 경로 하나를 파라미터 하나에 넣는 문법이기 때문입니다(`revive_prior_ocr_only` 를 kci run 에만 주려면 다른 문턱과 갈라 있어야 함).

### 2.4 경계 검사

#### 2.4.1 시작 전(precheck — 전수, D2-0048)

| 항목 | 내용 | 실패 시 |
|---|---|---|
| `params.outdated` | 제거·개명 키 거부(spine 이 도구 호출 전에) | `param_invalid` |
| `params.schema` | ConvertParams 검증(extra=forbid) | `param_invalid` |
| `params.implemented` | `tier` ∈ {flash, standard}, `engine` ∈ {mineru, fake} | `param_value_not_implemented` |
| `params.tier_decided` | `tier ≠ decide_after_pilot` | `tier_undecided` |
| `params.engine_applicability` | `engine = mineru` ⇒ `engine_version` 있음, `fake` ⇒ 없음 | `param_not_applicable` |
| `params.sample_shape` | `sample`·`limit` 꼴(ingest 판 7 과 같음) | `param_invalid` |
| `params.input_mode` | `raw` 와 `source`·`pilot_selection` 가운데 정확히 한 방식(파일럿 방식이면 `source`·`inputs`·`rights`·`pilot_selection` 모두, `id_fields` 는 빈 목록) | `param_not_applicable` |
| `params.full_run_approved` | 표본 실행이고 고른 파일 수(sample·limit 적용 뒤)가 `sample_cap` 이하이면 보지 않음(`sample_cap` 이 null 인 원천의 표본 실행은 승인 필요 — D2-0190 ②). 아니면 `full_run_approval = D2-NNNN@<id 12자>` 가 있고, 출력 루트의 `pdf2md/<이름>/<id 12자>/` 산출물이 ① 타입 `md_docs`·만든 도구 pdf2md ② 표본 실행 산출물(resolved_config params 의 `sample` 또는 `limit` 이 null 아님) ③ **원천** 같음 — 파일럿 방식은 params `source`, 보통 방식은 입력 raw 산출물의 resolved_config params `source`(없으면 그 행들의 `rights_ref`) ④ **등급**(`tier`) 같음 ⑤ **엔진 이름**(manifest producer.engine) 같음 ⑥ **contract_version·tool_version** 같음 ⑦ **소스 digest** 같음 — 표본 manifest 의 derivation_key 를 지금 도구의 소스 digest 로 다시 셈해 같음(표본을 만든 뒤 도구 코드가 바뀌면 다름) ⑧ **엔진 정체** 같음 — manifest producer.engine_versions(mineru·docvortex·mineru-vl-utils·vllm·torch·pypdfium2 판 전부)와 measure `pdf2md.engine.weights_lock_sha256` 이 precheck 가 잰 지금 값과 같음. 결정 장부에 그 번호가 있는지는 보지 않음(번호는 사람 기록). **값은 쉼표로 이은 여러 항목**일 수 있고(원천마다 하나 — D2-0234 ⑥) ①~⑧ 을 모두 만족하는 항목이 하나라도 있으면 통과, 없으면 항목마다 무엇이 다른지 적음 | `full_run_not_approved`(무엇이 다른지 적음) |
| `inputs.pilot_selection` | (파일럿) 목록 파일 바이트 sha256 = `pilot_selection.sha256`, 그 원천 행 ≥ 1, 경로가 `inputs` glob 안·NFC·상대경로, 파일 바이트 sha256·크기 = 목록 값 | `pilot_selection_invalid` |
| `inputs.pilot_requires_sample` | (파일럿) `sample` 이 있고 `files` = 그 원천 목록 행 수 | `pilot_requires_sample` · `pilot_selection_invalid` |
| `inputs.manifest` | (보통) parent manifest 유효·타입 `raw_files`·소비자 경계 검사(types.toml raw_files checks ∪ requires) 통과 | `artifact_check_failed` |
| `inputs.not_sample` | parent 가 표본 산출물이면 이 실행도 표본이어야 함 | `input_is_sample` |
| `upstream.revoked` | parent 가 철회·은퇴되지 않음 | `upstream_revoked`(spine 문제 코드와 같은 이름) |
| `inputs.rows_selected` | 고른 행 ≥ 1 | `no_rows_selected` |
| `inputs.route_format` | 고른 행의 format ∈ {pdf, image}, exclude_reason = null | `input_route_format` |
| `rights.store_allowed` | parent manifest(파일럿 방식이면 파라미터 `rights`)의 `store` ∈ {allow, poc_only}(목적 검사는 spine) | `rights_store_denied` |
| `env.python_deps` | pypdfium2·zstandard·pydantic import, pypdfium2 판 = `containers/extract-gpu/uv.lock` 의 pypdfium2 판(같은 pdfium 으로 텍스트층을 읽게) | `env_missing_dependency` |
| `env.engine_python` | (mineru) 엔진 환경 파이썬이 있고 `-I` 로 돈다(§6.2) | `engine_env_missing` |
| `env.engine_pins` | (mineru) **표본 실행이 아니면 `engine_version` 의 값이 `config.local.yaml` 덮기에서 오면 거부**(spine 이 넘기는 파라미터 출처 origin = config_local — 실행 판은 config.yaml 정본이어야 함, D2-0190 ①). 설치 판: mineru = `engine_version`, docvortex·mineru-vl-utils·vllm·torch·pypdfium2 = `containers/extract-gpu/uv.lock` | `engine_version_mismatch` |
| `env.engine_weights` | (mineru, 가중치를 쓰는 등급 — standard) `containers/extract-gpu/mineru-weights.lock.json` 의 파일마다 sha256·크기 일치, `.mineru_complete` 표식 | `engine_weights_mismatch` |
| `env.engine_license` | (mineru) 설치된 mineru·docvortex·mineru-vl-utils 의 라이선스 원문 sha256 = `tools/pdf2md/LICENSES/INDEX.tsv` 의 그 판 행 | `engine_license_unknown` |
| `env.engine_offline` | (mineru) 엔진 감독 프로세스가 돌 이름공간에 루프백 말고 망 장치가 없음 — 지금 이름공간이 그렇거나 `unshare -rn` 으로 만들 수 있음. 환경 변수는 `containers/extract-gpu/mineru.env` 의 닫힌 목록이 모두 들어감 | `engine_network_open` |
| `env.gpu` | (standard) 보이는 GPU ≥ 1, **엔진이 쓸 각 카드마다**(하나라도가 아님 — D2-0190 ⑥) 남은 메모리가 도구 상수 `GPU_MIN_FREE_GB` 이상, 엔진 환경에서 `torch.cuda.is_available()`(v1 J4 — 조용히 CPU 로 떨어지는 것 막기) | `gpu_unavailable` |
| `env.disk_free` | output_dir 여유 ≥ 고른 행 바이트 합 × `DISK_FACTOR`(도구 상수 1.0), work_dir 여유 ≥ 같은 값(엔진 캐시) | `disk_full` |
| `output.dir_writable` · `work.cache_writable` | `_tmp-<uuid>` 를 만들 수 있음 | `output_not_writable` |
| `output.by_key` | 같은 derivation_key 의 완성본이 있으면 실행하지 않고 돌려줌, partial 이 있으면 재개 | — |

해당 없음: `edges`(토크나이저·대화 틀 무관), 봉인 토큰(평가 문항 아님).

#### 2.4.2 끝날 때(postcheck — 산출물 전수, 통과해야 manifest 를 씀)

`[[produces]] md` 의 postcheck = types.toml `md_docs` checks ∪ requires(공용) + 아래 도구 고유 + 공통(`artifact.*`).

| 검사 | 내용 |
|---|---|
| `pdf2md.records_closed` | 레코드 수 = 고른 행 수(표본이면 고른 표본, `limit` 이면 잘린 수), 레코드의 source_id 집합 = 그 행 id 집합(보통 방식은 parent 의 `convert = true ∧ route = pdf2md` 행, 파일럿 방식은 선정 목록 행). 레코드에 원천 sha256 칸이 없으므로 sha256·크기 대조는 precheck(`inputs.manifest`·`inputs.pilot_selection`)의 몫 |
| `pdf2md.ledger_closure` | §4 보존식 ①~③ |
| `pdf2md.text_layer_only` | **D2-0163 ② 의 수락 기준.** 남은 쪽마다 PDF 를 다시 열어 보이는 텍스트층 글자(§3.4.2 정규화·동치 뒤 — 계약 판 2 부터 줄끝 하이픈 표시 글자는 `-` 로 셈)의 다중집합을 만들고, 그 쪽 본문 범위 + 그 쪽 `page_parts` 의 공백 아닌 글자 다중집합이 그 안에 들어감(⊆). 셀 때 렌더가 넣은 것을 먼저 되돌림 — 쪽 표식·그림 자리 표시·HTML 표 태그를 빼고, 줄머리 이스케이프(`\#`·`` \``` `` 의 역슬래시)·`&lt;!--` → `<!--`·표 안 HTML 엔티티(`&amp;`·`&lt;`·`&gt;`·`&quot;`)를 풀고, 제목 `#` 를 뺌(되돌림 목록의 정본 = §3.5.1, `render.py` 와 이 검사가 같은 표를 씀). 원천에 처음부터 그 꼴(`&lt;!--`·줄머리 `\#` 등)이 있었으면 그 글자가 텍스트층 다중집합에 있으므로 **되돌리지 않고 셈**(되돌림은 텍스트층에 없는 글자에만 — D2-0183 ㉑) |
| `pdf2md.no_control_chars` | md·page_parts 에 C0(줄바꿈 제외)·C1·U+FFFE·U+FFFF·글자열 `(cid:` 가 없음(공용화 P-4 는 이번엔 받지 않음 — D2-0178, hwp2md 계약 판 1 뒤 재검토) |
| `pdf2md.markers_on_kept_pages` | 표식 수 = pages_total − len(pages_excluded), 표식 N 은 1부터 오름차순이고 pages_excluded 의 쪽이 없음(설계 §6.7 `page_marker_check` — 공용 `page.markers_match_map` 과 같은 식을 이 도구의 쪽 판정 기록과 대조) |
| `pdf2md.no_parts_in_body` | **변환이 쪽 부속의 사본을 본문에 만들지 않음**(계약 판 2 — 판 1 문구 「블록 동일성으로 대조」는 구현이 글 일치로 읽어 원문 반복을 막았으므로 의도대로 고침, D2-0223 ④). 남은 쪽마다, 금지 역할(`header`·`footer`·`page_number`·`footnote`·`margin_note`) 쪽 부속의 글 t(공백을 모두 빼고 NFKC)가 그 쪽 어떤 본문 블록의 글(렌더 되돌림 §3.5.1 뒤 공백을 뺀 것)과 같으면: **출력 사본 수** = 그 쪽에서 글이 t 인 본문 블록 수 + 글이 t 인 금지 역할 쪽 부속 수, **텍스트층 사본 수** = 그 쪽 보이는 텍스트층의 공백 아닌 글자열(§3.4.2 정규화·NFKC 뒤)에서 t 가 겹치지 않게 나오는 횟수 — **출력 사본 수 > 텍스트층 사본 수일 때만 실패**. 같은 글이 그 쪽에 실제로 두 번 인쇄된 경우(논문 제목 = 머리말, 표어가 위·아래에 한 번씩 — 판 1 이 격리한 3편)는 막지 않음. 엔진 블록 번호로 대조하는 안은 쓰지 않음 — 레코드에 그 번호가 없어 산출물만으로 다시 볼 수 없고, 병합은 블록 하나를 본문이나 부속 한 곳에만 보내므로 구조상 늘 통과함. 짧은 글(쪽 번호 숫자 등)은 텍스트층에 같은 글자열이 여러 번 있어 이 검사로는 잘 걸리지 않음(쪽 번호는 `pdf2md.label_rule`·measure `labels` 가 봄). 텍스트층 사본 수가 0 이면 실패 상세 끝에 「텍스트층에서 부속 글 자체를 못 찾음」을 덧붙임(판정은 그대로 — 원인이 맞춤 쪽인지 섞임인지 가르는 단서). 텍스트층 글자열에서 공백 글리프(§3.4.2 ② 의 공백이 되는 글자)는 공백으로 보고 뺌 |
| `pdf2md.line_end_spaces` | `line_ends` 의 각 위치 at 에서 — `md[at]` 이 공백 ⇔ 원시 텍스트층에서 그 줄 끝 글자와 다음 공백 아닌 글자 사이에 공백 글자(정규화 뒤 공백이 되는 글리프 포함)가 있었음, 그리고 그 자리 공백은 하나(§3.4.4 「줄 경계의 공백」). **계약 판 2**: 줄은 pdfium 이 만든 줄바꿈 **또는 pdfium 줄끝 하이픈 표시(`FPDFText_IsHyphen`) 뒤**에서 바뀌고(검사도 그 표시를 pdfium 에서 직접 읽음), 하이픈 글자는 공백 글리프가 아니라 그 줄의 마지막 글자 `-` 임(§3.4.2). **검사는 병합 함수에 기대지 않음**(D2-0196 ②): 「공백이 있었나」를 pdfium 원시 글자열(정규화 전 — 짝지은 줄 끝 글자의 다음 글자부터 다음 공백 아닌 글자 앞까지)에서 직접 보고, 병합의 공용 함수(`space_after` 등)를 부르지 않음. 여러 줄 블록이 있는 남은 쪽은 줄끝 ≥ 1 — 이 하한 조건에서만 표 블록을 뺌(표 칸 안 줄끝도 위의 공백 판정은 받음, D2-0196 ③) ※ **구현 v4 반영(2026-10-23, 동결 `work/team/freeze_pdf2md_v4.sha`)** — 구현이 정한 세부 둘: ⓐ 검사의 짝짓기에서 같은 낱말이 여러 곳에 있어 후보가 갈리면, 출력과 같은 후보가 하나라도 있으면 통과(거짓 실패 방지 — 대가로 v3 결함 대조에서 393곳 중 389곳을 잡고 4곳은 새어 나감 ㉢ 구현 보고) ⓑ 짝지은 글자가 3개 미만인 블록은 줄 단서를 쓰지 않음. **v6(D2-0240)**: ⓒ 렌더가 넣은 제목 표시(`#`×깊이 + 공백)는 표 태그처럼 짝짓기에서 뺌 ⓓ 제목·표지 블록 안에서도 텍스트층 줄이 바뀌면 `line_ends` 를 적음(마지막 줄 제외는 그대로) ⓔ 「여러 줄」은 블록 상자에 들어온 원시 줄 가운데 **그 줄 글자의 절반 이상이 블록 글에 있고, 그런 글자가 둘 이상이며, 그 줄의 공백 아닌 글자열이 블록 글(공백 제외)의 연속 부분**인 줄이 둘 이상일 때만 — 제목 한 줄 상자에 세로로 쪼갠 「사/후/관/리」·연도 줄(「2025」)·본문의 겹치는 한 글자가 들어 와도 여러 줄로 치지 않음 ⓕ 글자·숫자가 하나도 없는 블록(엔진이 낸 「.，.」 따위)에는 `line_ends` 를 적지 않음 — 흩어진 구두점 짝의 줄끝 공백 거짓 실패를 막음. **v7(D2-0242)**: 검사는 그대로 세되, **한 문서에서 문제가 드물면 실행을 멈추지 않고** `logs/line_end_reports.json` 과 measure `pdf2md.line_ends.{reports,report_files,report_by_kind,serious}` 에만 적음. 심각(이 검사가 실패) = 한 문서에서 10곳 이상, 또는 그 문서 줄끝 기록이 20 이상이면 `max(10, 기록÷4)`. 글자 빠짐·본문 섞임은 다른 검사(`text_layer_only`·`no_parts_in_body`)가 그대로 막음 |
| `pdf2md.label_rule` | `label` 은 §3.5.3 규칙으로 다시 계산한 값과 같음 |
| `pdf2md.engine_identity` | 레코드의 `extractor` = 파라미터·설치 판, manifest `engine_versions` = precheck 가 잰 판 |
| `pdf2md.no_absolute_paths` | 레코드·measures·logs 에 이 기계의 corpus_dir·output_dir·work_dir·저장소 절대경로가 없음(§6.1) — `logs/run_context.json` 은 뺌(spine 이 실행 문맥의 경로를 적는 자리, 정체성 밖) |
| `artifact.measures_present` · `artifact.resolved_config` · `artifact.files_listed` | 공통 |

### 2.5 오류 (`[errors]` — 회복 문구의 정본은 tool.toml)

이름만 적습니다: `param_invalid`·`param_value_not_implemented`·`param_not_applicable`·`tier_undecided`(config) / `artifact_check_failed`·`postcheck_failed`(contract) / `input_is_sample`·`upstream_revoked`·`no_rows_selected`·`input_route_format`·`input_missing`·`pilot_selection_invalid`·`pilot_requires_sample`(input) / `rights_store_denied`(rights) / `env_missing_dependency`·`engine_env_missing`·`engine_version_mismatch`·`engine_weights_mismatch`·`engine_license_unknown`·`engine_network_open`·`gpu_unavailable`·`paths_unknown`·`output_not_writable`(environment) / `disk_full`(resource) / `internal_error`(bug). 고른 파일이 모두 빠지거나 실패해도 **오류가 아닙니다** — 레코드는 모두 표시된 채 남고(지우지 않고 표시) 산출물이 생깁니다(measure 로 드러남; hwp2md 와 같음).

- `internal_error` 에는 문서 단위 병렬 일꾼 안의 프로그래밍 예외도 듭니다(§2.2.1 「레코드가 되지 않는 것」 — 실패 레코드로 바꾸지 않음, D2-0234 ⑤). 일꾼 프로세스 풀 자체가 깨지면(`BrokenProcessPool` — 일꾼이 신호로 죽음 등) 그 청크를 한 프로세스에서 순서대로 다시 돌리고, 거기서도 예외면 `internal_error` 입니다.
- `no_rows_selected` 는 지금 가장 흔할 오류라 회복 문구가 원인을 그대로 말합니다: 「입력 원본 파일 목록에 PDF 변환으로 배정된 행이 없습니다 — ingest 의 경로 배정이 아직 그 원천에 돌지 않았습니다(§8).」
- 파일 하나의 실패·시간 초과는 오류가 아니라 **그 레코드의 표시**입니다(실행은 계속, §3.3.4).

### 2.6 measures (`[measures].names` — 이름 접두 `pdf2md.`, 판정은 하지 않음 C3)

- **measure 의 판**(D2-0234 ⑦): measure 의 정의·셈법을 바꾸면 tool.toml `[tool] version` 을 올립니다(레코드 모양·규칙·도구 상수가 바뀌면 `contract_version` — §3 머리). 같은 content_id 의 산출물을 measure 를 바꾸려고 **다시 쓰지 않습니다** — 새 셈은 새 도구 판의 산출물로 남깁니다(산출물 불변; 2026-10-26 판 2 정정의 measure 변경은 `version` 0.1.0 → 0.2.0).
- **measure 의 셈 범위**(D2-0234 ④): 모든 measure 는 **레코드에 남은 결과만** 셉니다 — 문서 단위 검사로 격리된 문서(`doc_check:*` — 만든 본문은 버림)와 파일 실패 레코드의 처리 중 셈은 더하지 않고, 격리 수는 `doc_check_failures` 가, 실패 수는 `ledger.files_failed` 가 셉니다(레코드를 합한 값 = measure). 단 **실행 사실과 판정** — `engine_runs`·`gpu_seconds`·`engine_post_ocr_events`·모르는 블록 종류·`page_classes`·`ocr_layer_pages`·`file_classes` — 은 격리·실패 문서도 셉니다(엔진을 부른 것과 쪽·파일을 판정한 것은 그 문서가 버려져도 일어난 사실이라).

| 이름 | 꼴 |
|---|---|
| `pdf2md.ledger` | §4 의 장부 |
| `pdf2md.file_classes` | `{text, mixed, scan_only, garbled, hangul_missing, empty, broken, image_only, prior_ocr_only}` 파일 수 — `prior_ocr_only` 만은 판정이 아니라 flag `prior_ocr_only` 가 붙은 파일 수(옛 규칙에 걸린 수 — 빠졌는지와 무관). 옛 규칙을 계산하지 않은 run 도 0 이므로 「0」과 「셈 안 함」은 `pdf2md.prior_ocr_only` 로 가름 |
| `pdf2md.page_classes` | `{T, P, G, O, I, V, B, E}` 쪽 수(판정한 쪽 전부) |
| `pdf2md.ocr_layer_pages` | O 쪽 수(D2-0163 ③ 「건수를 기록」) |
| `pdf2md.encrypted_standard_files` | 빈 암호로 열린 표준 암호 파일 수 |
| `pdf2md.engine` | `{name, versions{mineru, docvortex, mineru_vl_utils, vllm, torch, pypdfium2}, weights_lock_sha256, tier, ocr_mode}` |
| `pdf2md.engine_runs` | `{calls, cache_hits, first_ok, retry_ok, failed, timeouts, pages_isolated}` |
| `pdf2md.engine_dropped_blocks` | 엔진 정규화가 경고만 남기고 버린 블록 수(로그 `dropped=` 수거) |
| `pdf2md.engine_post_ocr_events` | 엔진 로그의 후처리 OCR 진입 건수(수거 못 하면 null) |
| `pdf2md.chars_stripped` | `{total, by_kind{<블록 kind>: n}, share, share_text_blocks}` — **분모** = 모든 엔진 블록(본문에 넣는 블록과 본문에서 빠지는 수식·그림·HTML 없는 표 블록 모두)의 엔진 출력 공백 아닌 글자, **분자** = 같은 범위에서 텍스트층과 맞지 않아 버린 엔진 글자(수식 LaTeX·그림 서술·후처리 OCR 글자 포함 — 빠지는 블록의 엔진 글 가운데 텍스트층과 맞는 글자는 쪽 부속으로 옮겨지므로 분자에 들지 않음). 분자·분모가 같은 범위(D2-0196 ⑥). `share` = 「모델 글자 비율」(등급 비교의 핵심), `share_text_blocks` = 같은 식을 본문 글 블록(heading·text·list·reference·toc·caption)만으로(D2-0190 ⑤) |
| `pdf2md.chars_unplaced` | 어느 엔진 블록에도 들지 않은 보이는 텍스트층 글자 수 |
| `pdf2md.invisible_chars_removed` | T 쪽에서 뺀 보이지 않는 글자 수(§3.4.2) |
| `pdf2md.control_chars` | `{nul_removed, space_glyph_to_space, fffe_to_space, other_removed}` — 계약 판 2: 줄끝 하이픈 표시 글자(U+0002 로 나옴)는 `space_glyph_to_space` 에 세지 않음(`line_ends.hyphen_breaks` 로) |
| `pdf2md.pua_chars` | 남긴 사용자 정의 영역 글자 수(공백 자리로 쓰인 것 포함 — 공백 글리프 표에 넣지 않음, D2-0196 ④) |
| `pdf2md.respace` | `{pages_detected, pages_respaced, blocks_mismatch_kept, pages_spacing_fail, pages_below_min_tokens}` |
| `pdf2md.column_order` | `{two_column_pages, switches_eq_1, switches_gt_1}` |
| `pdf2md.line_ends` | `{recorded, engine_spaces_removed, hyphen_breaks, hyphens_restored, reports, report_files, report_by_kind, serious}` — 계약 판 2: `hyphen_breaks` = pdfium 줄끝 하이픈 표시 뒤에서 바뀐 줄 수(그 자리도 `recorded` 에 듦), `hyphens_restored` = 엔진이 빼고 앞뒤를 이어 붙인 하이픈을 텍스트층에서 되살린 수(§3.4.4). **v7**: `reports` = 심각 문턱 미만이라 실행을 멈추지 않은 줄끝 검사 항목 수, `report_files` = 그런 문서 수, `report_by_kind` = 종류별 수(`space_mismatch`·`unpaired`·`missing_line_ends`·`multi_space`·`other`), `serious` = 이 검사가 실패로 센 수(목록은 `logs/line_end_reports.json`) |
| `pdf2md.inline_spaces` | `{from_raw, from_generated, restored, engine_removed, engine_judged, letterspaced}` — 계약 판 2, 같은 텍스트층 줄 안 이웃 글자 사이 공백(§3.4.4 「줄 안의 공백」): `from_raw` = 원문 공백 글자로 둔 공백 수, `from_generated` = pdfium 생성 공백으로 둔 수, `restored` = 그 둘 가운데 **엔진 원문에서 그 자리 공백이 0 이었던**(엔진이 붙여 놓은) 경우만 — 엔진이 이미 띄운 자리는 `from_raw`·`from_generated` 에만 들고 여기 들지 않음(그래서 `restored ≤ from_raw + from_generated`), `engine_removed` = 텍스트층에 가름이 없는데 엔진이 넣어 지운 공백 수(재추출 대상이 아닌 쪽 — 대상 쪽 남긴 블록에서는 가름 없는 자리의 엔진 공백을 지우지 않고(§3.4.4 ⓑ) 겹친 공백을 하나로 줄인 수만 셈), `engine_judged` = **텍스트층에서 바로 이웃이 아닌 짝(맞춤 틈)에서 엔진 공백을 둔 자리 수**, `letterspaced` = `from_raw`·`from_generated` 가운데 **양쪽 토막이 각각 한글 음절 한 글자**(앞뒤가 공백·블록 경계로 둘러싸인 낱글자 — 「구 분」, 꼴 `(?<!\S)[가-힣] [가-힣](?!\S)` 의 가운데 공백 하나가 1 — 셈만, 재결합은 prep; 「공범이 있게」처럼 한쪽이 두 글자 이상이거나 엔진 판단 공백인 자리는 세지 않음). **재추출로 바꾼 블록은 여섯 칸 모두 세지 않음**(그 블록의 공백은 재추출 문자열이 정하고 수는 `respace` — 재추출 판단 뒤에 셈). **남긴 블록(재추출 대상 쪽의 표 칸 포함)에서 가름 없는 자리에 엔진 공백을 그대로 둔 자리(§3.4.4 ⓑ)는 어느 칸에도 세지 않음** — 그래서 여섯 칸의 합은 줄 안 공백 전부가 아님. 그 수를 세는 새 칸(`engine_kept`)은 다음 도구 판 후보(§14.2 ②) |
| `pdf2md.parts_reclassified` | `{blocks, docs, by_role{header, footer, page_number}, by_kind{<블록 kind>: n}, kept_first_heading}` — 계약 판 2, §3.4.1 「띠 안 본문 블록 바로잡기」로 본문에서 쪽 부속으로 옮긴 블록 수(옮긴 문서 수·옮겨 간 역할별·원래 kind 별), `kept_first_heading` = 지킴 조건(그 글이 문서에서 처음 나온 쪽의 제목)으로 옮기지 않은 블록 수. 옮긴 항목도 `pdf2md.parts` 에 듦 |
| `pdf2md.parts` | `{header, footer, page_number, footnote, margin_note, figure_text, formula_text, unplaced}` — 레코드 `page_parts` 항목 수(역할별). 글이 빈 항목(§3.4.3 뒤 공백만 남음)은 내지 않으므로 세지 않음(D2-0196 ⑤) |
| `pdf2md.labels` | `{pages_with_label, pages_label_conflict}` |
| `pdf2md.table_cells` | `{tables, cells, empty_cells}` — 걷어냄 뒤 빈 칸(v1 F1 위험) |
| `pdf2md.tables_without_html` | 엔진이 HTML 을 주지 않은 표 블록 수 — 그 영역의 텍스트층 글자는 버리지 않고 쪽 부속 `unplaced` 로(D2-0190 ⑦) |
| `pdf2md.page_size_mismatch` | 엔진 쪽 크기와 자르기 상자 크기가 1pt 넘게 다른 쪽 수(§3.4.2 ④) |
| `pdf2md.low_output_pages` | 쪽당 출력 글자가 그 문서 중앙값의 `LOW_OUTPUT_FRAC` 미만인 쪽 수 |
| `pdf2md.prior_ocr_only` | `{computed, mode, flagged, excluded, revived, also_new_rule}` — 계약 판 2, 옛 OCR 표지(§3.2.4): `computed` = 옛 규칙을 계산했나(파라미터 null 이면 false — 그때 나머지 다섯은 모두 **null**, 0 이 아님), `mode` = `exclude`(false) · `revive`(true) · null, `flagged` = 옛 규칙에 걸린 파일 수(= flag 수), `excluded` = 옛 규칙 때문에만 뺀 수(`exclude` 에서만 > 0 가능), `revived` = 옛 규칙에 걸렸지만 새 규칙 판정이 text·mixed 라 변환으로 보낸 수(`revive` 에서만 > 0 가능 — 「되살린 논문 수」, 사람 결정 D2-0209 ⑦; 글자층이 멀쩡한 것 — D2-0198 ③), `also_new_rule` = 새 규칙만으로도 파일째 빠지는 수(scan_only·garbled·hangul_missing, 그리고 `revive` 에서는 empty → `near_empty`; `exclude` 에서 empty 는 판 1 대로 옛 규칙 사유로 빠지므로 `excluded` 에). computed 이면 `flagged = excluded + revived + also_new_rule`. 쪽 판정이 `broken` 인 파일은 계산하지 않음(판 1 과 같음) |
| `pdf2md.doc_check_failures` | `{<검사 이름>: n}` — 0 이 아니면 도구 결함 신호 |
| `pdf2md.content_dup_groups` | 본문 정규화 해시가 같은 레코드 묶음 수(바이트는 다르고 내용이 같은 파일 — 대표 선택은 prep, v1 H1) |
| `pdf2md.sample` · `pdf2md.extrapolated_full` | ingest 판 7 과 같은 꼴(외삽 기준 `bytes_linear`) — null ⇔ sample = null ∧ limit = null |
| `pdf2md.wall_seconds` · `pdf2md.peak_rss_mb` · `pdf2md.gpu_seconds` | 소요(spine 외삽 알림 공용 이름 — spine.md §4 R7). `peak_rss_mb` = **본 프로세스의 최대 상주 메모리 + 잴 때까지 끝나 거둔 하위 프로세스(문서 풀 일꾼 등) 가운데 가장 큰 하나의 최대 상주 메모리**(`getrusage` SELF·CHILDREN 의 `ru_maxrss` 합). 재는 때는 measures 를 지을 때 — 엔진 프로세스가 아직 살아 있을 때라 **엔진(GPU 추론) 프로세스의 메모리는 들지 않고**, 사후 검사 풀 일꾼(잰 뒤에 돎)도, 동시에 도는 일꾼 모두의 합도 아닙니다. 그래서 실제 메모리와 그 외삽(`extrapolated_full.peak_rss_mb`)은 **낮게 나옴** — 알려진 한계 §14.2 ①, 외삽 메모리 규칙은 별도 안건(게시판 H12) |

레코드 `quality`(pdf2md 키, 공용 `body_chars` 외): `file_class`, `script`(`ko`·`latin`·`other`), `pages_respaced`(쪽 수), (쪽 표시 `respaced`·`spacing_fail`·`column_order_suspect`·`low_output` 는 quality 가 아니라 page_map[].flags — D2-0178), `chars_stripped`, `chars_unplaced`, `invisible_chars_removed`, `pua_chars`, `engine_dropped_blocks`, `encrypted_standard`(bool), `content_sha256`(본문 정규화 해시 — 표식·공백을 걷은 md 의 sha256).

---

## 3. 처리 단계

순서: 바이트 확인(§3.1) → 쪽 판정(§3.2) → 엔진(§3.3, 남은 쪽만) → 병합(§3.4) → 렌더(§3.5) → 문서 단위 검사(§3.6). §3.1·§3.2 는 CPU 만 씁니다(GPU 0 — D2-0022 의 「변환하지 않으므로 GPU 를 쓰지 않음」).

**도구 상수**(결과에 영향 — 바꾸면 contract_version 을 올림. 사람 값이 아니라 구현 기준이라 config 에 두지 않음, D2-0049):

| 상수 | 값 | 근거 |
|---|---|---|
| `SCAN_FILE` | 0.9 | 고정 규칙 `fixed.ocr_only_pdf`(D2-0022 — D2-0165 ⑪: config 에 복제하지 않고 계약 상수) |
| `IMG_COV`·`IMG_AREA`·`IMK_MIN`·`VEC_PATHS`·`OCR_COV`·`OCR_HIDDEN`·`SHIFT_*`·`DROP_*`·`HAN_*`·`PUA_*`·`HD_MIN_CHARS`·`HD_HANGUL` | census 의 `TH` 값 그대로 | `scripts/research/2026-10-23_pdf_census/census_rules.py`(★ 표시가 없는 문턱 — 조사가 구현값으로 둔 것) |
| `VEC_BYTES` 의 대리 | 쪽 경로 조각 수 합 ≥ config `convert.pdf_triage.vector_path_segments` | pypdfium2 는 내용 스트림 바이트를 주지 않음 — 원천 기준선으로 정한 값이라 사람 결정 D2-0198 ④(유지)으로 config 에 둠 |
| `GAP_RATIO` | 0.15 × 글자 크기 | D2-0024 ①(사람 결정 문언) |
| 공백 판정 최소 한글 어절 수 | 30 | `docs/research/2026-10-15_spacing.md` §3 |
| 옛 OCR 표지 규칙 상수 | `s3_quality.py` 62~64행의 값 그대로(쪽당 평균 공백 아닌 글자 < 200, 낮은 쪽(< 200자) 비율 > 0.5, 깨짐 비율 식의 문턱) | 2026-10-15 선별 규칙의 정본 스크립트 — §3.2.4 |
| `DISK_FACTOR` | 1.0 | 출력·엔진 캐시는 원본 PDF 보다 작음 — 구현이 정한 값을 계약으로 |
| 엔진 시간 상한 | 60 초 + 쪽당 2 초, 최대 3,600 초 | 조사 `2026-10-23_mineru-optimization.md` §11 — **파일럿 뒤 99.9 백분위의 2배로 다시 정함**(원칙 10) |
| 재시도 쪽 범위 | 30 쪽 | 조사 setup §7 |
| `LOW_OUTPUT_FRAC` | 0.5 | v1 REPORT §5 |
| `BAND_FRAC` | 0.12 | 띠 바로잡기(§3.4.1, 계약 판 2)의 쪽 위·아래 띠 — 블록 세로 중심이 쪽 높이의 이 비율 안. 근거: 진단 후보 `scripts/research/2026-10-24_pdf2md_quality/hf_rule.py`(㉡ 진단 `q2_band_engine_types.tsv` — 4.0.11 표본에서 대상 46블록: KCI 7·매뉴얼 38·수사 교재 1) |
| `BAND_MIN_PAGES` | 2 | 같은 글을 엔진이 쪽 부속으로 분류한 **다른** 쪽 수 하한 — 같은 근거 |
| `BAND_TEXT_CHARS` | 2 ~ 80 | 띠 바로잡기 후보 블록의 공백 아닌 글자 수 범위 — 같은 근거 |
| 줄끝 하이픈 판정자 | pdfium `FPDFText_IsHyphen = 1` | §3.4.2·§3.4.4(계약 판 2) — 원천 라이브러리가 적어 준 표시로 가름. 글자값(U+0002)으로 가르지 않음(표시 없는 U+0002 는 공백 글리프 — census §5) |
| `GPU_MIN_FREE_GB` | 16 | setup §6.2(VLM 서버 + 워커 1) |
| 쪽 번호 꼴 | §3.5.3 | |

### 3.1 바이트 확인 (열기 전)

`pdfbytes.precheck_bytes`(v1 조사 `pdf2md_postcheck_rules.py` 의 같은 함수 이식): 크기 0 → `empty_file`, 앞머리 `%PDF-` 없음 → `not_pdf`. **암호는 바이트로 판정하지 않습니다**(D2-0180 ⑦ — 바이트 `/Encrypt` 찾기는 거짓 양성: `/Filter /Standard` 를 가진 57편 중 실제 암호는 19편, 나머지는 여러 PDF 를 합친 파일 안의 옛 트레일러 ㉢ 원천 기준선, 직접 확인). 빈 사용자 암호로 열어 **열린 문서의 보안 처리기 판**(`FPDF_GetSecurityHandlerRevision` ≥ 0)이면 `quality.encrypted_standard = true` 로 계속(권한 비트 때문에 텍스트 추출이 거부되는지는 시험 §10 의 S-encrypt), 열리지 않고 열기 오류가 암호(4)면 `encrypted`·`password`, 보안 방식(5)이면 `encrypted` — 그때만 바이트에서 `/Encrypt` 의 `/Filter` 이름을 찾아 `/Standard` 면 `password`, 그 밖이면 `drm:<이름>`(KCI·DOAJ 에서 `HLSW:TYP6`·`Adobe.APS` ㉡ v1 REPORT A3), 못 찾으면 `drm:unknown`. 형식이 `image` 인 행은 열지 않고 `ocr_only`(파일 단위 판정 `image_only`).

### 3.2 쪽 판정 (triage, pypdfium2)

판정 규칙은 **census 의 순수 함수 `census_rules.py`·`common_han.py` 를 이식**합니다(원천 이름 상수 `KOREAN_SOURCES`·KCI 언어 목록은 이식하지 않음 — 글자 판정 방식은 §3.2.1 로). ★ 문턱은 파라미터(config `convert.pdf_triage`)에서만 읽고 코드 상수로 두지 않습니다.

#### 3.2.1 글자 판정 방식(script)

행의 `origin.lang`(§8 ③) → `ko`(ko) · `latin`(en·de·es·fr·pt·it·nl·…, 라틴 문자를 쓰는 말) · `other`(zh·ja·ar·…); 없으면 `script_default`. 대응표의 정본은 도구 `triage.py` 의 `LANG_SCRIPT` 이고 이 문서가 뜻을 적습니다 — 모르는 언어 부호는 `latin`(라틴 확장 글자를 깨짐으로 세지 않는 쪽 — 깨짐을 덜 잡는 쪽으로 기움)이고 measure `pdf2md.file_classes` 옆 로그에 그 부호를 남깁니다.

#### 3.2.2 쪽 분류

census §2 의 T·P·G·O·I·V·B(+E) 그대로. 입력 지표(공백 아닌 글자 수, 글자 부류 22종, 그림 덮음·면적, 이미지 마스크 수, 경로 수, 보이는/보이지 않는/묻힌 글자 상자 수)는 pypdfium2 로 잽니다:

- 쪽 상자 = **자르기 상자(CropBox)**. 글자 수·글자 지표는 **글자 상자 중심이 자르기 상자 안인 글자만** 셉니다(pdfium 기본 추출은 인쇄 표식 등 상자 밖 글자까지 줌 — D2-0180 ①). 그림·경로 객체의 상자와 덮음 비율도 자르기 상자 원점·크기 기준.
- 글자 = 텍스트 쪽(`FPDFText_*`)의 유니코드·글자 상자·글꼴 크기, 보임 여부 = 그 글자가 속한 텍스트 객체의 렌더 모드(3·7 = 보이지 않음). 묻힘 = 그 글자 상자를 나중에 그린 큰 그림이 덮음(그리기 순서 + 상자 중심).
- 그림·경로 = 쪽 객체(`FPDFPage_*Object*`, 형식 XObject 안까지 재귀)의 종류·bbox, 이미지 마스크 = 1비트 이미지 객체.
- **벡터만 쪽(V)**: census 의 「경로 ≥ `VEC_PATHS` 또는 내용 스트림 바이트 ≥ `VEC_BYTES`」 가운데 내용 스트림 바이트는 pdfium 이 주지 않아 **쪽의 경로 조각 수 합 ≥ `vector_path_segments`**(config `convert.pdf_triage.vector_path_segments` — 사람 결정 D2-0198 ④ 유지)로 대신합니다(원천 기준선에서 12,000~20,000 사이는 결과가 거의 같음 ㉢).
- **글자 정규화 뒤에 판정**: U+FFFE(대응 글자 없는 글리프 — pdfium 기본 추출, PyMuPDF 는 같은 글리프를 U+0001 로 냄)는 §3.4.2 정규화로 공백이 되어 깨짐으로 세지 않습니다. 공백을 U+0007 로 내는 PDF 도 있으나 「C0 전부를 공백으로」 보는 안은 쪽 분류가 많이 뒤집혀 기각했습니다(기록만 — D2-0180 ②).
- **남는 경계**(D2-0180 ⑤): 「그림에 묻힌 글자」(O 쪽 판정의 한 조건) 는 글자 객체를 어떤 단위로 잡느냐에 따라 갈립니다 — 원천 기준선에서 투명 워터마크(DRAFT)가 깔린 KCI 1편이 `scan_only` 로 갔습니다. 규칙을 그 1편에 맞춰 고치지 않고 파일럿 보고의 「사람이 볼 문서」에 넣습니다.
- **census 와의 차이**: census 는 PyMuPDF(탐색용)로 쟀습니다(D2-0024 ④ — 배포 구현은 pypdfium2). 위 다섯(자르기 상자·U+FFFE·경로 조각·묻힘 단위·공백 생성)을 넣은 원천 기준선 재측정의 일치율은 `work/research/2026-10-23_pdf2md_baseline/compare_summary.json`(㉢ — 직접 확인). 그래서 수락 시험은 **census 결과와의 일치율**입니다(§10 S-census) — census 결과는 도구 입력이 아니라 도구를 검증하는 기준입니다(R1).

O 쪽(스캔 위 투명 OCR 층)은 `invisible_ocr_layer = exclude_and_count` 이므로 빼고 수를 셉니다. G·I·V·E 쪽도 뺍니다(OCR 로 넘기지 않음, D2-0022). P·B 쪽은 남깁니다.

#### 3.2.3 파일 판정

census 의 `file_verdict` 그대로: `broken`(열기·쪽 0 — §2.2.1 순서) / `empty`(전 쪽 B → `near_empty`) / `scan_only`((I+O+V)/(쪽 − B) ≥ `SCAN_FILE` — 분모는 빈 쪽을 뺀 쪽 수: D2-0022 문구 「전체 쪽의 90%」를 사람이 받아들인 조사(D2-0163 ①)의 식으로 읽음) / `garbled`(G/(T+P+G) ≥ `garbled_file_share`) / `hangul_missing`(script = ko, 글자 ≥ `HD_MIN_CHARS`, 한글 < `HD_HANGUL`, 글자 비율 < `hangul_missing_char_ratio`) / `mixed`(빼는 쪽이 하나라도) / `text`. `scan_only`·`garbled`·`hangul_missing` 은 파일째 `ocr_only`(엔진을 부르지 않음 — 레코드는 남고 `pages_excluded` 에 모든 쪽과 그 쪽 사유, 아래 ※), mixed 는 그 쪽만 뺍니다.

※ `ocr_only` 레코드: md = `""`, page_map = [], pages_total = N, pages_excluded = 쪽 1..N 전부(쪽 사유가 없는 T·P·B 쪽은 사유 `ocr_only_file` — 아니면 공용 식 `표식 수 = pages_total − len(pages_excluded)` 가 깨짐). 사유 `ocr_only_file` 은 §2.2.1 쪽 사유 표의 일곱째 값입니다. 예외: 형식이 `image` 인 행은 열지 않으므로 `pages_total = null`·`pages_excluded = []`(공용 식에서 셋 다 0).

#### 3.2.4 2026-10-15 선별의 옛 OCR 표지 — kci run 은 「되살림」(사람 결정 D2-0198 ③ — 옛 D2-0163 ① 「되살리지 않음」을 대체)

> 사람 결정 D2-0198 ③(2026-10-23): 예전 선별에서 스캔본으로 뺐던 논문 중 글자층이 멀쩡한 것은 **되살립니다** — config `convert.pdf_triage.revive_prior_ocr_only` 값은 `true`(옛 규칙을 적용하지 않고 새 규칙만으로 판정). 아래는 `false` 일 때의 동작으로, 파라미터와 구현은 그대로 남깁니다(그때 목록과의 대사·재현용). **계약 판 2 부터 `true` 도 옛 규칙을 계산합니다**(사람 결정 D2-0209 ⑦ 「되살린 논문 수를 기록」, D2-0223 ⑤): 걸린 파일에 flag `prior_ocr_only` 를 붙이되 **빼지 않고** 새 규칙의 판정대로 둡니다(되살림). 수는 measure `pdf2md.prior_ocr_only`(§2.6)에 남습니다. 판 1 은 `true` 에서 옛 규칙을 건너뛰어(구현 `triage.classify`) 「0」과 「세지 않음」이 갈리지 않았습니다. 파라미터의 세 값: `false` = 계산하고 걸리면 뺌(그때 목록과의 대사·재현용), `true` = 계산하고 표시만, null = 계산하지 않음(kci 밖 원천).

`revive_prior_ocr_only` 가 null 이 아니면(kci run 에만 배선 — false·true 모두), 새 규칙으로는 남을 파일이라도 **2026-10-15 선별 규칙** — 정본 = `scripts/research/2026-10-15_doc_screen/s3_quality.py` **62~64행**(쪽당 평균 공백 아닌 글자 < 200 또는 200자 미만 쪽 비율 > 0.5 → scanned, 그때의 깨짐 비율 식 → garbled; 지표는 `s1_scan.py` 의 셈법). 제목·메타데이터 언어가 필요한 65~68행(한글 빠짐 두 갈래)은 입력에 제목이 없어 옮기지 않습니다(덜 잡는 쪽 — 그 갈래로 걸렸을 파일은 새 규칙의 `hangul_missing` 이 대부분 잡음, 걸린 수는 measure `file_classes.prior_ocr_only`) — 에 걸리면 `false` 는 `ocr_only` + flag `prior_ocr_only` 로 두고(초록만 남는 경로는 ingest 의 KCI 초록 문서), `true` 는 flag `prior_ocr_only` 만 붙이고 새 규칙의 판정대로 둡니다. 그때의 목록(분석 산출물)은 입력으로 쓰지 않고(R1) 규칙을 이식합니다 — PyMuPDF → pypdfium2 차이와 그때의 「앞 400쪽만 봄」(v1 REPORT G4)을 그대로 따라 하고, 일치율을 census 입력 목록의 `prior_fix = ocr` 표지로 잽니다(§10 S-legacy). 다른 원천 run 에는 이 파라미터를 주지 않습니다(그 원천은 2026-10-15 선별을 거치지 않았음).

**표시와 제외를 가름**(D2-0190 ③): 옛 규칙에 걸리면 **언제나** flag `prior_ocr_only` 를 붙입니다 — 새 규칙으로 이미 파일째 빠지는 파일(스캔본·깨짐·한글 빠짐)이어도 붙이고, 그때 `exclude_reason` 은 앞선 사유(`ocr_only`, quality.file_class 는 새 규칙의 판정)를 그대로 둡니다. 그래서 2026-10-15 목록과 파일마다 대사할 수 있습니다. 엔진 차이로 그때 표시됐는데 지금은 걸리지 않는 파일(되살아나는 파일)을 받아들임 — 사람 결정 D2-0198 ③(Q2-118 닫힘); 표시한 수·옛 규칙으로 뺀 수·되살린 수는 measure `pdf2md.prior_ocr_only` 와 보고(§5.5)에 남깁니다. 본 파일럿 표본에는 옛 표지 문서가 0편이라 보조 표본(§5.4.1)으로 확인합니다.

### 3.3 엔진 호출 (MinerU)

#### 3.3.1 무엇을 넘기나

- 남은 쪽만(쪽 범위 목록 — `page_idx` 는 원본 기준으로 남음 ㉠ setup §0-9). 파일 하나 = 작업 하나.
- `ocr_mode="txt"` **명시**(auto 금지 — auto 는 문서 판정에 따라 전체 OCR 로 감, 조사 §0-2), `image_analysis=False`, 등급 = 파라미터 `tier`(advanced 는 구현하지 않음 — 텍스트층 대신 VLM 인식, 조사 §10).
- **파이썬 파서 API(`MinerUParser`)만** 씁니다. `mineru` 명령(사용 통계를 기본으로 원격 전송)·`MinerUApiParser`·`mineru-kit parse`(기본 주소가 원격)는 쓰지 않습니다(조사 §8). standard 의 VLM 은 도구가 띄우는 `mineru-kit vlm-server --engine vllm` 하나를 `127.0.0.1` 에 두고 `VlmConfig(server_url=…)` 로 **주소를 명시**합니다(llama.cpp·개인 계정 GGUF 쓰지 않음).

#### 3.3.2 외부 전송 차단

- 엔진 감독 프로세스 하나(VLM 서버와 워커들의 부모)를 **루프백만 있는 네트워크 이름공간**에서 띄웁니다 — 지금 이름공간이 이미 그렇거나(컨테이너 `--network none`), `unshare -rn`(setup `run_offline.sh` 방식 ㉠). VLM 서버와 워커가 같은 이름공간이어야 127.0.0.1 이 통합니다. 어느 쪽도 안 되면 precheck `engine_network_open` 으로 멈춥니다(경찰 문서가 밖으로 나갈 길을 남기지 않음).
- 워커·서버 환경 변수 = spine 오프라인 주입 + `containers/extract-gpu/mineru.env`(한 곳 — `${REPO}` 는 저장소 뿌리로 채움). precheck 가 그 파일의 키 목록이 모두 들어갔는지 봅니다.

#### 3.3.3 병렬·CPU·GPU (도구가 정하고 run_context 에 기록 — 결과에 영향 없음)

아래 flash·standard 두 줄은 **엔진 안**의 병렬이고, 그 밖의 도구 일(쪽 판정·병합·렌더·문서 단위 검사)은 셋째 줄의 문서 단위 병렬입니다.

- **flash**(GPU 0): 프로세스 풀, 워커 = min(64, ⌊nproc / 2⌋), 워커마다 스레드 1(`OMP/MKL/OPENBLAS/RAYON_NUM_THREADS=1`, `MINERU_INTRA_OP_NUM_THREADS=1`, `torch.set_num_threads(1)`) — setup §6.1·§7(64 워커 ≈ 235~247 쪽/초 ㉠, 그 이상은 늘지 않음). 큰 파일도 나누지 않음.
- **standard**(GPU 두 장 전용 — 사람 결정 D2-0171 `compute.gpu_sharing: dedicated`): **카드마다 VLM 서버 1개**(`--gpu-memory-utilization` 0.15~0.25 범위의 도구 상수 — setup §7 「GPU 를 비운 경우」, 조사 §4.3 의 0.25 는 「과함」으로 정정됨)·`--max-num-seqs 64`, **소형 모델 워커 카드마다 8~12개**(워커당 ≈ 2.5 GB [추정], 시작 값 8 — 파일럿에서 8/12 를 재고 도구 상수를 정함), 워커 스레드 = min(4, ⌊nproc / 전체 워커⌋)(setup §6.4 — 상한이 없으면 코어당 효율이 약 5.7배 나쁨 ㉠). 처리 창 기본 64, 300쪽 넘는 파일은 30~50쪽 범위로 나눠 여러 워커에(쪽 번호는 원본 그대로 ㉠). **9 GB 제약 전제 구성(VLM 1 + 워커 3, 메모리 몫 0.06)은 기본이 아님** — 남는 메모리가 `GPU_MIN_FREE_GB` 이상이지만 전용 구성에 모자라면 도구는 그 메모리에 맞춰 워커 수를 줄이고 run_context·measure 에 실제 구성을 남깁니다.
- **문서 단위 병렬(사람 결정 D2-0226 ③ — 엔진 밖의 도구 일)**: 쪽 판정·병합·렌더·문서 단위 검사(§3.2·§3.4·§3.5·§3.6)는 **문서마다 별도 프로세스**(프로세스 풀, `spawn` — pdfium 상태를 물려받지 않음)에서 돌립니다. 일꾼 수 = min(코어 수, env `PMODEL_PDF2MD_WORKERS`(없으면 코어 수), **64**)(64 = v1 805 스레드 사고 방지 상한, §13). 풀은 청크(§5.1 — 32파일) 안에서만 돌므로 **실제 동시 수는 32 이하**입니다. 일꾼 수가 1 이거나 청크가 1파일이면 풀 없이 한 프로세스에서 돕니다. 일꾼 수는 실행 문맥이라 정체성 밖이고 실제 값을 `logs/run_context.json` 에 적습니다. **결과는 입력 순서(id 순)로 모으므로** 일꾼 수와 무관하게 레코드·산출물 바이트가 같습니다(§10 S-determinism·S-parallel — `tests/test_pdf2md_parallel.py`). 풀이 깨지면(일꾼이 신호로 죽음 등) 그 청크를 한 프로세스에서 순서대로 다시 돌립니다. 일꾼 안의 프로그래밍 예외는 실패 레코드가 아니라 `internal_error`(§2.2.1·§2.5). 메모리 measure `peak_rss_mb` = **본 프로세스의 최대 상주 메모리 + 잴 때까지 끝나 거둔 하위 프로세스(문서 풀 일꾼 등) 가운데 가장 큰 하나의 최대 상주 메모리** — 엔진 프로세스가 아직 살아 있을 때 재므로 엔진(GPU 추론) 메모리는 들지 않고, 동시 일꾼 모두의 합도 아닙니다(§2.6, 알려진 한계 §14.2 ①). 산출물 사후 검사(postcheck, §2.4.2)도 텍스트층을 다시 읽는 검사 셋(`no_parts_in_body`·`text_layer_only`·`line_end_spaces`)을 문서마다 같은 방식의 프로세스 풀로 돌립니다 — 일꾼 수 = min(위 일꾼 수, 문서 수), 청크로 나누지 않으므로 **동시 수는 최대 64**, 문제 목록은 문서 순서 그대로 모아 순차와 같고, 풀이 깨지면 순차로 다시 돌리며, 일꾼의 예외는 숨기지 않고 `internal_error`. 나머지 postcheck(꼴·id·NFC·쪽 표시 등)는 한 프로세스에서 순서대로. `logs/run_context.json` 의 `params_ignored` 칸에 적는 값: `document_pool_workers`(일꾼 수)·`max_concurrent_documents`(= min(일꾼 수, 32))·`postcheck_pool_workers`.
- 실행 중 빌드 금지(`VLLM_USE_FLASHINFER_SAMPLER=0`), 캐시·임시 파일은 work_dir 아래. **예외**: vLLM 의 IPC 소켓은 경로 길이 제한(약 107자) 때문에 `/tmp/pmodel-pdf2md-<실행 해시>/` 에만 두고 끝나면 지움(데이터·결과는 두지 않음 — D2-0183 ⑨).

#### 3.3.4 실패 격리·재시도·시간 상한

1. 시도 1: 파일의 남은 쪽 전부를 워커 하나에. 시간 상한(도구 상수) 초과 = 멈춤 → 그 워커 프로세스 그룹째 종료.
2. 시도 2(1회 재시도, **새 워커**): 남은 쪽을 30쪽 범위로 나눠 범위마다. 실패한 범위의 쪽은 `pages_excluded` reason `engine_failed`(**그 쪽만 격리**, v1 A6) — 나머지 쪽은 남음.
3. 모든 범위가 실패하면 파일 레코드 `conversion_error`(`engine_error:<종류>`) 또는 `conversion_timeout`(`engine_timeout`) — 레코드 모양은 파일 실패 규칙(§2.2 `pages_total` 행: md ""·page_map []·pages_excluded []·pages_total null). 일부 범위만 실패하면 파일 실패가 아니고 그 쪽만 `pages_excluded` `engine_failed`. 실패 기록에는 엔진 출력의 앞 60줄 + 뒤 40줄을 `logs/engine_failures/<id 해시>.log` 에(v1 I3 — 원인이 앞에 있음, 절대경로는 지움).
4. 엔진 로그의 정규화 「`dropped=N`」·후처리 OCR 진입은 쪽별로 수거해 measure(v1 H3).
- 자동 재시도는 이것 하나뿐(D2-0043 — 실행 전체의 자동 재실행 없음). OOM 은 실패가 아니라 측정 결과로 적고(engine_runs·로그) 시도 2 의 30쪽 범위 재시도로 다시 봅니다 — 워커 수를 줄여 다시 하는 것은 이 판에 없음(구현 범위, D2-0183 ⑩).

#### 3.3.5 엔진 자리(시험에서 바꿀 수 있게)

- `pmodel_pdf2md.engine` 의 레지스트리 `ENGINES = {"mineru": …, "fake": …}`(지연 import, D2-0042). 계약 꼴: `run(pdf_path, pages, tier, seed, deadline, workdir) -> EngineResult{pages: [{page_idx, width_pt, height_pt, blocks: [{type, index, bbox, content, level?, continues_prev?, html?}]}], events{dropped_blocks{page: n}, post_ocr, warnings}, versions{…}}` — middle JSON 2.0 에서 쓰는 부분만 옮긴 모양.
- **도구 패키지는 mineru 를 import 하지 않습니다.** `mineru` 엔진은 엔진 환경 파이썬(§6.2)으로 `engine/worker.py`(도구 src 안 — 소스 digest 에 듦)를 하위 프로세스로 띄우고 요청·응답을 JSON 파일로 주고받습니다.
- `fake` 엔진(결정적, pypdfium2 만): 보이는 텍스트층 글자를 줄 → 블록으로 묶고(세로 간격·가로 겹침), 쪽 가로 중앙으로 단을 갈라 왼쪽 단 → 오른쪽 단 순서, 맨 위·아래 5% 줄은 header·footer, 숫자만인 줄은 page_number. **MinerU 를 흉내 내는 두 버릇**: ① 블록 안 줄을 공백 하나로 이음(줄끝 공백 제거 시험) ② 사용자 정의 영역 글자가 연속된 조각을 글자열 `▣OCR▣` 로 바꿈(txt 방식의 후처리 OCR 흉내 — 걷어냄 시험). 시험용 손잡이는 fake 엔진에만 둘 — env `PMODEL_PDF2MD_FAKE_FAULT=<파일 sha256 앞 12자>:<hang|crash|range:<쪽>>` 와 `PMODEL_PDF2MD_FAKE_DEADLINE_S=<초>`(가짜 엔진의 시간 상한 — 시험이 빨리 끝나게)(파라미터 밖이므로 fake 엔진은 손잡이 값을 자기 판 문자열에 붙여 보고함 — `engine_versions.fake = "fake-1+fault:<값>+deadline:<값>"`(있는 것만) — 그래서 엔진 결과 캐시 키·derivation_key 가 손잡이가 없는 실행과 갈림).

#### 3.3.6 엔진 결과 캐시 (middle JSON, v1 I1·I2)

- 자리: `<work_dir>/pdf2md/engine_cache/<키 앞 2자>/<키>.json.zst` + `.meta.json`(키·sha256·크기). 원자적 쓰기(임시 → fsync → `os.replace`), 읽을 때 sha256 대조(다르면 미적중으로 다시 계산하고 measure).
- **키 = 결과를 정하는 입력만**: `sha256(canonical{file_sha256, pages(정렬한 쪽 목록), engine, engine_versions(§2.6 의 판 전부 + weights_lock_sha256), tier, ocr_mode, image_analysis, seed, ENGINE_REQUEST_VERSION(도구 상수 — 요청 꼴이 바뀔 때만 올림)})`. **contract_version·병합 규칙은 키에 넣지 않습니다** — 병합·렌더 규칙을 고쳐도 GPU 를 다시 쓰지 않고 CPU 로 다시 렌더합니다(v1 I2). 빈 값은 키에서 빼지 않고 null 로 둡니다(v1 I1 — 「빈 접미사도 키를 바꿈」 사고).
- 캐시는 산출물이 아니고(지워도 다시 계산), 정체성은 산출물 content_id 가 집니다. 다른 기계에서 다시 돌리면 캐시 없이 처음부터 계산합니다.

### 3.4 병합

#### 3.4.1 블록 종류 대응(MinerU type → `blocks[].kind` / 쪽 부속)

| MinerU type(4.0 middle JSON ㉡ v1 표본·setup) | 갈 곳 |
|---|---|
| `doc_title` · `paragraph_title` | 본문 kind `heading`(§3.5.2) |
| `text` · `abstract` · `list`(있으면) | 본문 kind `text`·`list` |
| `ref_text` | 본문 kind `reference`(쪽 역할 판단은 prep) |
| `index` | 본문 kind `toc` |
| `table` | 본문 kind `table` — 표 HTML(§3.4.3). **HTML 이 없는 표 블록**은 본문에 넣지 않고 그 영역의 텍스트층 글자를 쪽 부속 `unplaced` 로(손실 장부에 드러남 — measure `tables_without_html`) |
| `image` · `chart` | 본문 kind `figure` — 자리 표시 `<!-- figure: n -->` 만, 그 영역의 텍스트층 글자는 쪽 부속 `figure_text` |
| `*_caption`(표·그림 설명) · `image_footnote` · `table_footnote` | 본문 kind `caption`(그림·표에 딸린 주 — 쪽 각주가 아님, D2-0183 ⑱) |
| `equation`(별행 수식) | 본문에 넣지 않음(flag `parts_dropped`), 그 영역의 텍스트층 글자는 쪽 부속 `formula_text` |
| `header` · `footer` · `page_number` · `page_footnote` · `aside_text` | 쪽 부속 `header`·`footer`·`page_number`·`footnote`·`margin_note` |
| 그 밖(모르는 type) | 본문 kind `other` + 로그에 type 이름(실패 아님 — 4.0.12 재고정 뒤 첫 파일럿(§0)의 로그에서 type 이름을 보고 표를 다시 봄) |

판마다 type 목록이 달라질 수 있어(조사 §2) 이 표는 **설치된 판(2026-10-24 부터 4.0.12 — 사람 결정 D2-0216 ①)의 middle JSON 실물로 도는 시험**(§10 S-engine)이 지킵니다(4.0.11 로 고정했던 실물 표본은 재고정 뒤 다시 돌려 같은 표인지 봄).

**띠 안 본문 블록 바로잡기(계약 판 2 — D2-0223 ③)**: 엔진은 같은 문서의 같은 머리말·꼬리말을 어떤 쪽에서는 쪽 부속(`header`·`footer`·`page_number`)으로, 어떤 쪽에서는 본문(제목·글·캡션)으로 분류합니다(㉠ 2026-10-24 진단 `work/research/2026-10-24_pdf2md_quality/` — 4.0.11 표준 등급 표본에서 매뉴얼 1편 38블록, KCI 4편 7블록, 수사 교재 1편 1블록). 이것은 **엔진 분류를 바로잡는 일**이라 이 자리(블록 종류 대응)에 둡니다 — 쪽 역할 판단·머리말 제거는 여전히 prep 몫이고(§1 「하지 않는 일」), 여기서는 **지우지 않고 옮기기만** 합니다. 문서의 모든 쪽을 병합한 뒤 렌더 전에, 본문 블록 b 마다:

1. 후보: kind ∉ {`table`, `figure`}, 렌더 되돌림 뒤 공백 아닌 글자 수가 `BAND_TEXT_CHARS` 안, 블록 세로 중심((y0 + y1) / 2, 쪽 높이 대비 0~1)이 `BAND_FRAC` 미만이거나 1 − `BAND_FRAC` 초과.
2. 견줄 꼴: 공백을 모두 빼고 숫자 연속을 한 글자 `#` 로 접은 글(쪽 번호·연도가 바뀌어도 같은 띠 글). 단 **숫자만으로 된 글**은 접지 않고 그대로 두고 `header`·`footer` 와만 견줌(접으면 모든 쪽 번호와 같아짐).
3. 조건: 같은 문서의 **다른 쪽** 가운데 `BAND_MIN_PAGES` 쪽 이상에서 엔진이 쪽 부속 `header`·`footer`·`page_number`(2 의 숫자만인 글은 `header`·`footer`)로 분류한 글이 같은 꼴.
4. 지킴: b 가 제목(`heading`)이고 그 꼴의 글이 문서에서 **처음 나오는 쪽**(쪽 부속·본문 블록 통틀어 가장 앞 쪽)이 b 의 쪽이면 옮기지 않음 — 장·절 첫 쪽의 제목이 다음 쪽들의 머리말과 같은 경우(이 규칙의 주된 오탐 위험)를 막음. 수는 `parts_reclassified.kept_first_heading`.
5. 옮김: b 를 본문(`blocks[]`·md)에서 빼고 그 글(§3.4.3 을 거친 글 그대로)을 같은 쪽 `page_parts` 의 b 자리(MinerU 순서)에 둠. 역할 = 3 에서 맞은 다른 쪽 부속 가운데 가장 많은 역할, 같으면 위 띠는 `header`·아래 띠는 `footer`(그 역할이 동률 후보에 없으면 `page_number`). b 의 줄끝 위치는 본문과 함께 빠지고(쪽 부속에는 줄끝을 적지 않음), 쪽을 넘는 이음(`continues_prev`)은 옮긴 뒤의 본문 블록으로 다시 정함. 옮긴 `page_number` 는 §3.5.3 인쇄 쪽 번호의 후보가 됨. 수는 measure `parts_reclassified`.

같은 자리에 되풀이되는 글(엔진이 한 번도 부속으로 보지 않은 머리말)을 잡는 규칙은 넣지 않습니다 — 진단 표본에서 더 잡는 것이 0 이었고, 서식 문서의 같은 자리 소제목(「목적」 등)을 잡을 위험이 있음(진단의 R2). **남는 위험**: 지킴 조건 밖에서 진짜 제목이 옮겨질 수 있음(예: 장 첫 쪽이 아닌 쪽의 띠 안에 같은 장 제목이 다시 나옴) — 글은 `page_parts` 에 남아 잃지 않고, 파일럿 보고가 옮긴 제목 블록을 「사람이 볼 것」으로 나열합니다(§5.5). 반대로 지킴 조건 때문에 진짜 머리말이 본문에 남을 수 있음(진단 표본 1블록 — 매뉴얼 1편의 영문 기관명 제목).

#### 3.4.2 텍스트층 정규화와 글자 배정

1. 쪽의 텍스트층 글자 = pdfium 글자열에서 **보이지 않는 글자(렌더 모드 3·7)를 뺀 것**(v1 G3: KCI 표본 11% 가 제목 사본을 보이지 않는 글자로 한 벌 더 가짐 ㉡, 사전 조사 ⑤: 엔진 원문에 그대로 들어감 ㉠) — 뺀 수는 `invisible_chars_removed`.
2. 정규화(닫힌 표 — **쪽 판정(§3.2.2) 전에도 같은 정규화를 거침**, D2-0183 ⑥; 공백 글리프 글자 표의 정본 자리 = `triage.SPACE_GLYPH_CHARS` 한 곳 — 병합·검사는 그것을 가져다 씀, D2-0185 ⑧): U+0000 → 지움, U+0001~U+0003·**U+FFFE·U+FFFF** → 공백(공백 글리프 — census §5; U+FFFE 는 pdfium 이 대응 없는 글리프를 내는 값, D2-0180 ②) — **단 pdfium 이 줄끝 하이픈으로 표시한 글자(`FPDFText_IsHyphen = 1` — pdfium 은 그 하이픈을 U+0002 로 냄)는 공백 글리프가 아니라 하이픈 `-`(U+002D)이고 그 뒤에서 텍스트층 줄이 바뀜**(계약 판 2, D2-0223 ①: 판정자는 pdfium 의 표시이고 글자값이 아님 — 표시 없는 U+0002 는 그대로 공백 글리프. ㉡ 2026-10-24 진단: 4.0.11 표준 등급 표본에서 줄끝 기록이 빠진 자리 가운데 KCI 219곳의 텍스트층 가름이 글자값 U+0002 였고(진단은 글자값으로 셈 — 하이픈 표시는 KCI 10872722 한 편에서 확인, 판 2 수락 셈은 표시로 셈) 「condi-tions」·「empathy-focused」의 하이픈도 잃었음. 쪽 판정에도 같은 정규화 — 하이픈은 문장부호로 셈), 그 밖의 C0(줄바꿈·탭 제외)·C1 → 지우고 셈, NFC. U+FFFD·사용자 정의 영역 글자는 **그대로 두고 셈**(정리는 prep — 공백 아닌 글자를 바꾸지 않음, D2-0024 ①).
   - 사용자 정의 영역 글자(예: U+F613)가 낱말 사이 공백 자리로 쓰인 PDF 가 있으나 **공백 글리프 표에 넣지 않습니다**(같은 글자가 다른 PDF 에서는 기호) — 그대로 두고 `pua_chars` 로 세며, 그런 문서는 파일럿 보고의 「사람이 볼 문서」에 넣고 정리는 prep(D2-0196 ④).
3. 글자 배정: 글자 상자 중심이 블록 bbox(쪽 크기 0.5% 여유)에 들면 그 블록, 여럿이면 면적이 가장 작은 블록, 없으면 쪽 부속 `unplaced`( 엔진이 버린 블록의 글자도 여기로; v1 은 이것을 되살려 쪽을 다시 정렬하다 단을 섞었음).
4. **좌표 맞춤**: MinerU bbox(0~1, 원점 왼쪽 위, 회전 반영)와 pdfium 글자 상자(pt, 원점 왼쪽 아래 — 자르기 상자 기준, §3.2.2)를 middle JSON 의 `width_pt·height_pt·image_rotations` 로 맞춥니다. 엔진 쪽 크기(`width_pt·height_pt`, 회전 반영)가 자르기 상자 크기와 1pt 넘게 다르면 엔진 쪽 크기 비율로 맞추되 레코드 flag `engine_warning` 과 measure `page_size_mismatch` 로 드러냅니다(D2-0190 ④). 수락 = §10 S-engine 의 「본문 블록 글자의 ≥ 99% 가 어떤 블록에 배정됨」.
5. **가름의 종류**(계약 판 2): 텍스트층에서 이웃한 두 보이는 글자 사이에 무엇이 있었는지를 글자마다 기억합니다 — **원문 공백 글자**(공백·탭·정규화로 공백이 된 공백 글리프·pdfium 이 만들지 않은 원문 줄바꿈 글자) / **pdfium 생성 공백만**(`FPDFText_IsGenerated = 1` 인 공백 — pdfium 이 글자 위치로 낱말 경계를 판단해 넣은 것) / **없음**. §3.4.4 의 줄 안 공백 규칙과 시험이 이 구분을 씁니다(판 1 구현은 pdfium 생성 글자를 모두 버려 둘째 종류가 없었음). 줄 경계의 공백 규칙(§3.4.4, D2-0196 ①)은 판 1 그대로 원문 공백 글자만 봅니다.

#### 3.4.3 텍스트층에 없는 글자 걷어냄(D2-0163 ② — `non_text_layer_chars = strip`)

블록마다 MinerU 문자열의 공백 아닌 글자열을 그 블록에 배정된 텍스트층 글자열(텍스트층 순서)과 **최장 공통 부분열로 맞춥니다**. 맞는 글자는 MinerU 의 순서·공백과 함께 남기고, **맞지 않는 MinerU 글자는 버립니다**(후처리 OCR·수식 LaTeX·VLM 표 글자 — 조사 §3.1, setup §6.3 의 6.3% ㉠). 비교의 동치는 NFKC 하나(합자 `ﬁ` ↔ `fi`, 말줄임표 ↔ `...`, 전각 ↔ 반각 — 걸린 수는 로그). 표(`table`)는 칸 문자열을 행 우선으로 이어 같은 방식으로 맞추고 칸 구조(HTML)는 그대로 둡니다 — 칸 글자가 다 걸러진 칸은 빈 칸으로 남습니다(v1 F1 위험 — 빈 칸 비율은 measure). 버린 수는 kind 별로 `chars_stripped`, 하나라도 있으면 flag `text_stripped`. **결과: 출력의 모든 공백 아닌 글자는 그 쪽 보이는 텍스트층에 있습니다** — `pdf2md.text_layer_only` 가 다중집합으로 다시 확인.

#### 3.4.4 띄어쓰기 기하 재추출·줄끝(D2-0024 ①②, D2-0163 ⑥)

- **재는 글자열**(D2-0180 ③): 탐지는 **pdfium 텍스트 쪽 글자열**(보이는 글자, §3.4.2 정규화 뒤, **pdfium 이 글자 위치로 스스로 만든 공백 포함** — 엔진 출력이 아님)으로, 처리 뒤 실패 판정은 **출력 블록 글자열**(재추출·걷어냄 뒤)로 잽니다. pdfium 이 공백을 만들기 때문에 이 기준에 걸리는 쪽은 조사(PyMuPDF) 때보다 훨씬 적습니다(㉢ 원천 기준선 — 직접 확인) — 기준값은 유지하고 줄 경계 공백 수정 뒤 파일럿으로 재확인(사람 결정 D2-0198 ④).
- **탐지**(`respace = auto`): 쪽의 보이는 텍스트층에서 한글 어절 ≥ 30 개이고 평균 길이 > `spacing_detect_word_len` 이면 그 쪽이 띄어쓰기 소실 쪽. `always` 는 모든 쪽, `off` 는 없음.
- **재추출**: 소실 쪽의 각 본문 블록에서 배정된 텍스트층 글자를 텍스트층 순서로 이어, 같은 줄의 이웃 글자 사이에 **원문 공백 글자 또는 pdfium 생성 공백**(§3.4.2 ⑤)이 있거나 간격 > `GAP_RATIO` × 글자 크기면 공백 하나를 둡니다(사람 결정 D2-0226 ① — 생성 공백을 원래 공백으로 침, 기준값 0.15·4.5·실패 쪽 학습 제외는 그대로; 판 1·판 2 첫 구현은 원문 공백 글자와 간격만 봤음). **간격 = 다음 글자의 전진 폭 상자 왼쪽 − 앞 글자의 전진 폭 상자 오른쪽**(pdfium `FPDFText_GetLooseCharBox` — 잉크 상자 `GetCharBox` 가 아님), 글자 크기 = pdfium 글꼴 크기(`FPDFText_GetFontSize`). 이유: 문턱 0.15 를 잰 D2-0024 조사가 PyMuPDF rawdict 글자 상자(글꼴 전진 폭 기준)로 쟀음(`scripts/research/2026-10-15_spacing/common.py` 의 geom_page ㉠ 확인 — D2-0183 ①). **공백만 다른지 검사**: 재추출 글자열과 §3.4.3 결과의 공백 아닌 글자열이 같으면 재추출 문자열로 바꾸고 flag 쪽 `respaced`, 다르면 §3.4.3 결과를 두고 `blocks_mismatch_kept` 로 셈. 바꾼 뒤 쪽 범위·블록·줄끝 위치를 다시 셉니다(D2-0029).
- **판에 묶임**(사전 조사 ③ ㉠): pdfium 은 낱말 간격이 0.2em 이상이면 공백을 스스로 만들고 0.15em 이하면 만들지 못합니다 — 문턱 0.15 와 맞닿는 동작이라 **pypdfium2 판을 엔진 환경 lock 과 같게 고정**하고(§2.4.1 `env.python_deps`) 판을 올리면 S-spacing 시험을 다시 통과해야 합니다.
- **처리 뒤 검사**: **탐지된 쪽만**, 출력 블록 글자열의 한글 어절 평균이(어절 수 하한 없이) 여전히 > `spacing_fail_word_len` 이면 쪽 표시 `spacing_fail`(학습 제외는 prep, D2-0024 ③). 탐지의 「한글 어절 ≥ 30」 하한은 D2-0024 조사 값 그대로 두되(띄어쓰기가 사라진 쪽은 어절 수 ≈ 줄 수라 짧은 쪽을 놓칠 수 있음), 하한 때문에 판정하지 않은 쪽 수를 `respace.pages_below_min_tokens` 로 셉니다(D2-0183 ⑬ — 파일럿에서 봄).
- **줄끝**: 텍스트층 줄(같은 기준선 묶음 — 구현은 pdfium 이 만든 줄바꿈 글자 **또는 줄끝 하이픈 표시(§3.4.2 ②, 계약 판 2)** 뒤에서 줄이 바뀐 것으로 봄)이 바뀌는 자리마다, 출력에서 그 줄의 마지막 공백 아닌 글자 바로 뒤의 오프셋을 `line_ends` 에 적습니다(블록의 마지막 줄은 적지 않음 — 블록 경계가 이미 문단 경계. **예외**: 다음 남은 쪽 첫 블록이 `continues_prev` 라 표식을 빈 줄 없이 붙이는 경우(§3.5.1)에는 앞 블록 마지막 줄 끝도 적음 — 쪽을 넘는 이음 자리를 prep 이 판단하게). **표 칸 안의 줄 바뀜도 줄끝 위치를 적습니다**(칸 글자는 그대로, 오프셋은 md 안 그 칸 글의 자리 — 칸 하나 안에서 텍스트층 줄이 바뀌는 자리마다; 칸 경계는 HTML 이 이미 가르므로 적지 않음). 아래 「줄 경계의 공백」 규칙도 칸 안에 같은 뜻으로 적용(D2-0196 ③ — 칸 안에서 텍스트층 「확인에⏎필요한」이 「확인에필요한」으로 붙어 prep 이 되살릴 길이 없던 결함을 막음).
- **줄 경계의 공백 — 한 규칙(D2-0196 ①)**: 텍스트층에서 앞 줄의 마지막 공백 아닌 글자와 다음 줄의 첫 공백 아닌 글자 **사이**(앞 줄 끝 또는 다음 줄 머리)에 공백 글자가 하나라도 있었으면(§3.4.2 정규화로 공백이 된 공백 글리프 포함) 출력의 그 자리에 **공백 하나**를 두고, 없었으면 두지 않습니다. MinerU 가 끼운 공백은 이 규칙으로 정해지므로 텍스트층에 없던 줄끝 공백은 남지 않습니다(MinerU 4 는 줄 정보를 지우고 줄끝에 공백을 넣음 — 「공범이 있 게」 ㉡ v1 REPORT C3). 예: 텍스트층 「공범이」+ 다음 줄 「 있게」 → 「공범이 있게」(다음 줄 머리 공백이 남음), 「다.」+ 다음 줄 「 -비오는」 → 「다. -비오는」. D2-0024 ② 「지우지도 메우지도 않음」의 뜻 = **원문 텍스트층에 있던 공백은 그대로, 없던 공백은 만들지 않고, 위치는 `line_ends` 에** — 잇기 판단은 prep.
  - ※ **구현 v4 반영(2026-10-23, 동결 `work/team/freeze_pdf2md_v4.sha`)** — 구현이 정한 세부 둘: ⓐ 검사의 짝짓기에서 같은 낱말이 여러 곳에 있어 후보가 갈리면, 출력과 같은 후보가 하나라도 있으면 통과(거짓 실패 방지 — 대가로 v3 결함 대조에서 393곳 중 389곳을 잡고 4곳은 새어 나감 ㉢ 구현 보고) ⓑ 짝지은 글자가 3개 미만인 블록은 줄 단서를 쓰지 않음.
- **줄끝 하이픈(계약 판 2 — D2-0223 ①)**: 하이픈 표시로 끝난 줄은 하이픈 `-` 을 그 줄의 마지막 글자로 **남기고** 그 바로 뒤를 `line_ends` 에 적습니다. 엔진이 하이픈을 빼고 앞뒤를 이어 붙였으면(MinerU 는 「condi-⏎tions」를 「conditions」로 냄) 병합이 텍스트층의 그 하이픈을 그 자리에 되살립니다 — 텍스트층 글자이므로 `text_layer_only` 를 지키고, 엔진에 없는 텍스트층 글자를 병합이 넣는 **유일한 경우**입니다(수는 `line_ends.hyphens_restored`). 하이픈 뒤 공백은 위 줄 경계 규칙대로(텍스트층에 공백 글자가 있었을 때만). **하이픈을 지우고 이을지(「condi-tions」 → 「conditions」)·남길지(「empathy-focused」)는 prep**(D2-0024 ② 줄끝 이음 판정) — 지우면 되살릴 길이 없으므로 pdf2md 는 남깁니다.
- **줄 안의 공백 — 텍스트층을 따름(계약 판 2 — D2-0223 ②)**: 같은 텍스트층 줄 안에서, 출력에서 이웃한 두 글자가 텍스트층에서도 **바로 이웃한 보이는 글자**(사이에 다른 보이는 글자가 없음)이면 그 사이 공백은 텍스트층의 가름(§3.4.2 ⑤)으로 정합니다 — 원문 공백 글자가 있었으면 공백 하나, pdfium 생성 공백만 있었으면 공백 하나, 아무것도 없었으면 공백 없음(엔진이 넣은 공백은 지움 — 「0 . 1 8」 → 「0.18」). 엔진의 공백 판단은 ⓐ 텍스트층에서 바로 이웃이 아닌 짝(맞춤 틈 — §3.4.3)에 남습니다. ⓑ **재추출 대상 쪽**(respace 가 `auto` 면 탐지된 쪽, `always` 면 모든 쪽, `off` 면 없음)에서 재추출로 바꾸지 못하고 남긴 블록은 **원문 공백 글자와 pdfium 생성 공백 자리를 되살리기만** 합니다(사람 결정 D2-0226 ① — 생성 공백도 원래 공백; 어절이 짧아지는 쪽이라 `spacing_fail` 을 늘리지 않음). 그 블록에서 텍스트층에 **가름이 없는 자리의 엔진 공백은 지우지 않고 엔진 판단으로 둡니다**(D2-0223 ② 그대로 — 띄어쓰기가 사라진 쪽에서는 엔진 공백이 0.15 규칙이 못 본 낱말 경계일 수 있고, 지우면 학습 제외(D2-0024 ③)가 사람 결정 밖에서 늘 수 있음. D2-0226 ① 은 생성 공백만 다룸 — D2-0234 ②). 이 규칙은 **재추출 대상 쪽의 표 칸에도 같이 적용됩니다**(표는 재추출하지 않음 — 원문·생성 공백 자리는 되살리고 가름 없는 자리의 엔진 공백은 둠). 표 칸 글은 학습 제외를 정하는 띄어쓰기 실패 판정(`spacing_fail` — 처리 뒤 어절 평균은 본문 글 블록만으로 잼)에 들지 않으므로 그 판정에는 영향이 없습니다. 재추출로 바꾼 블록은 재추출 문자열이 정합니다(위 「재추출」 — 원문 공백·생성 공백·간격 > 0.15). 수는 measure `inline_spaces`(재추출로 바꾼 블록은 세지 않음 — §2.6).
  - 까닭: 판 1 은 줄 안 공백을 엔진 출력에 맡겨, 텍스트층에 있던 낱말 경계를 엔진이 지운 자리가 남았습니다(㉠ 진단 count4, 4.0.11 표준 등급 표본 — 원문 공백 글자를 잃음 KCI 2·매뉴얼 40, pdfium 생성 공백 자리를 붙임 KCI 687·매뉴얼 64, 반대로 텍스트층에 가름이 없는데 엔진이 띄움 KCI 276·매뉴얼 78). pdfium 생성 공백 자리는 KCI 표본에서 엔진 공백과 99.3% 같은 자리입니다(㉡ 진단 `count4.json` 의 이음매 셈: 같은 자리 101,198, 엔진이 붙인 자리 719) — 낱말 경계로 씁니다. 4.0.12 는 텍스트층 생성 공백 처리를 고쳤다고 밝혔으므로(㉡ `docs/research/2026-10-23_mineru-setup.md` §12.1) 엔진 판마다 이 수가 달라지지만, 이 규칙으로 출력은 엔진의 공백 처리와 무관해집니다.
  - **D2-0024 와의 관계(판단)**: 원문 공백 글자를 지키고 없던 공백을 만들지 않는 것은 D2-0024 ②·D2-0196 ① 의 뜻(「원문 텍스트층 그대로」)을 줄 안에도 같게 적용한 것입니다. pdfium 생성 공백을 공백으로 보는 것은 **재추출 대상이 아닌 쪽에서는** 「텍스트층 공백의 정의」를 바로잡는 일입니다 — 띄어쓰기 탐지가 이미 같은 글자열(pdfium 생성 공백 포함 — D2-0180 ③)로 재므로, 탐지가 「띄어쓰기 정상」으로 본 바로 그 공백을 출력도 갖게 하는 것이고, 기준값(0.15·4.5)·재추출 범위(auto)·실패 표시는 그대로입니다(사실상 pdfium 의 기하 공백 — 약 0.2em 이상 — 을 모든 정상 쪽에 쓰는 셈이지만, 판 1 의 엔진 공백도 99.3% 같은 자리였으므로 정상 쪽의 출력이 크게 바뀌지 않음 — 사람 보고에 이 한 줄을 붙임). **재추출 대상 쪽에서는** D2-0024 ① 의 규칙(간격 > 0.15 × 글자 크기)이 공백을 정하므로, pdfium 생성 공백을 더하는 것은 사실상 D2-0024 를 넓히는 일이라 계약 판 2 첫판은 사람 안건(Q2-124)으로 남겼고, **사람 결정 D2-0226 ① 로 그 쪽에서도 생성 공백을 원래 공백으로 칩니다**(재추출 블록·남긴 블록 모두 — 위 「재추출」·ⓑ; 기준값 0.15·4.5·실패 쪽 학습 제외는 그대로). 남은 붙은 낱말만 없애는 쪽이라 `spacing_fail` 쪽은 줄거나 같습니다 — 파일럿 보고는 재추출 대상 쪽의 `spacing_fail` 쪽 수를 D2-0226 ① 적용 전(판 1·판 2 첫판 산출물)과 견줘 적습니다(§5.5, §14 Q2-124 행의 추천이 약속한 보고). 가름 없는 자리의 엔진 공백을 대상 쪽에서 지우는 일은 이 결정 밖이라 하지 않습니다(ⓑ).
  - **한 글자씩 벌린 조판**(「구 분」「항 목」 — 양쪽 토막이 한글 한 글자): 예외를 두지 않고 텍스트층대로 공백을 남깁니다. 엔진이 붙인 「구분」이 낱말로는 맞지만 원문 공백을 지우는 일이고, 자간 줄 재결합은 prep 몫이기 때문입니다(D2-0024 ②). 수는 `inline_spaces.letterspaced`(㉠ 진단 표본에서 엔진이 붙여 둔 자리 — 매뉴얼 113·KCI 10; 셈의 정의는 §2.6 — 위 정의 그대로, 구현은 2026-10-26 에 이 정의로 맞춤: 그전에는 「공백 양옆이 한글 음절」이라 낱말 사이 공백까지 세어 KCI 표본에서 약 100배 컸음), prep 안건 §8.1.
  - 산출물 전수 검사로 두지 않습니다 — 줄 안 짝짓기는 같은 낱말이 여러 곳에 있으면 갈리고(위 v4 ⓐ), 전수 검사가 틀리면 산출물 전체가 막히므로 시험(§10 S-inline·S-inline-respace·S-letterspaced)과 파일럿 수락 셈(§10.1)으로 지킵니다.

#### 3.4.5 쪽 부속(page_parts)

머리말·꼬리말·쪽 번호·각주·방주(+ `figure_text`·`formula_text`·`unplaced` — P-2 채택, D2-0178)는 **본문 사이에 끼우지 않고** `page_parts[]` 에 `{page, role, text}` 로(텍스트는 §3.4.3 을 거친 것). 쪽 안 순서 = MinerU 순서. 각주를 지울지(config `clean.keep_law_footnotes`)·머리말이 사실은 절 제목인지(v1 D2 — 반복되지 않는 머리말)는 prep 이 정합니다.

#### 3.4.6 읽기 순서

**MinerU 가 준 블록 순서(`index`)를 다시 정렬하지 않습니다**(D2-0029, v1 오류 2위: (y, x) 재정렬이 2단 쪽의 97.8% 에서 단을 섞음 ㉡). 2단 쪽 판정과 단 전환 수는 v1 조사의 `column_switches`(본문 블록 bbox 의 가로 위치) — 전환 > 1 이면 쪽 표시 `column_order_suspect`(고치지 않음, measure `column_order`). 사전 조사 ④(㉠): 내용 스트림을 줄마다 두 단 번갈아 그리면 pdfium 원문은 두 단을 섞습니다 — 그래서 블록 안 글자 순서도 MinerU 문자열을 기준으로 두고(§3.4.3), 텍스트층 순서는 맞춤에만 씁니다.

### 3.5 렌더

#### 3.5.1 본문 꼴(공용 정의)

- 남은 쪽 k 마다 `<!-- page: k -->` 또는 `<!-- page: k label="…" -->`(label 은 JSON 문자열 꼴) + 줄바꿈 하나, 그 뒤 그 쪽 본문 블록을 빈 줄(`\n\n`)로 이음. 쪽과 쪽 사이: 다음 남은 쪽의 첫 블록이 MinerU `continues_prev = true` 이고 두 쪽이 이웃한 남은 쪽이면 **빈 줄 없이** 표식을 바로 붙임(표식을 지우면 문단이 이어짐 — 공용 정의의 「쪽이 문단 한가운데서 바뀌면 표식이 문단 안에 낌」), 아니면 앞 쪽 끝에 `\n\n`. md 끝에는 줄바꿈을 두지 않음.
- 표는 블록 자리에 `<table>…</table>` 한 줄(칸 안 텍스트층 줄 바뀜은 `line_ends` 에 기록 — §3.4.4; 칸 안 줄바꿈 없음), 그림은 `<!-- figure: n -->`(n = 문서 안 1부터). 쪽을 넘는 표는 **쪽마다 따로** 두고 이어짐은 `continues_prev`(prep 이 이음, 조사 #5652 — 원 블록 보존).
- 원천 글자의 `<!--` 는 `&lt;!--` 로(공용 규칙, 수는 로그). 본문 줄 머리의 `#` 은 `\#`, ```` ``` ```` 는 `` \``` ``(구조로 읽히지 않게 — 정규화는 prep). 표 칸 글자의 `&`·`<`·`>`·`"` 는 HTML 엔티티로. **이 넷이 렌더가 넣는 글자의 닫힌 목록**이고 `pdf2md.text_layer_only` 는 이것만 되돌린 뒤 셉니다.

#### 3.5.2 제목 깊이

`doc_title` → `#`, `paragraph_title` 의 `level` L → `#` × min(L + 1, 3)(level 이 없으면 `##`). 깊이 3 상한(방언 v1).

#### 3.5.3 인쇄 쪽 번호(label)

쪽 부속 `page_number` 의 글(앞뒤 `-–—`·공백을 뗀 것)이 아라비아 숫자 1~4자리 또는 로마 숫자(대소문자 i·v·x·l·c·d·m 만, 1~3999 로 풀리는 꼴)일 때만 후보. **두 갈래(아라비아·로마)를 따로** — 갈래마다 문서 안에서 (물리 쪽 − 값) 의 최빈값이 그 갈래 후보 쪽의 절반 이상·3쪽 이상에서 같을 때, 그 값과 맞는 쪽에만 label(로마 숫자는 원문 글자 그대로)을 둡니다. 아니면 null. `labels.pages_label_conflict` = 후보인데 그 갈래의 최빈 차이와 다른 쪽 수(최빈값이 성립하지 않은 갈래의 후보 쪽은 세지 않음) — v1 D4(인쇄 쪽 번호는 대개 「학술지명 권호 257」처럼 섞여 있음). 인쇄 쪽 번호를 단정하지 않는다는 D2-0029 그대로 — 표시만.

### 3.6 문서 단위 검사와 격리

렌더 직후 문서마다 공용 `page.markers_match_map`·`page.map_offsets_in_range`·`text.nfc` 와 `pdf2md.text_layer_only`·`pdf2md.no_control_chars`·`pdf2md.no_parts_in_body` 를 돌리고, 어기면 그 문서를 `conversion_error`(`doc_check:<이름>`)로 격리하고(레코드 모양은 파일 실패 규칙 — 만든 본문은 버림) 실행을 계속합니다(설계 §6.7 「어기면 그 문서를 실패로」). `no_parts_in_body` 는 계약 판 2 부터 그 쪽 텍스트층 사본 수와 견줍니다(§2.4.2 — 원문 반복은 통과). 이 위반은 구조상 도구 결함이므로 `pdf2md.doc_check_failures` 가 0 이 아니면 보고에서 먼저 봅니다. 산출물 postcheck(§2.4.2)는 낸 레코드 전부를 같은 검사로 다시 봅니다.

---

## 4. 손실 장부

설계의 원천×단계 장부(`budget_ledger`, prep·mix 생산)에서 pdf2md 몫은 measure `pdf2md.ledger` 로 냅니다(장부 산출물을 쓰지 않음 — ingest 판 7 §12.5 와 같은 방식). 파일·쪽마다의 사유는 레코드(`triage`·`failure`·`pages_excluded`)가 정본이고 장부는 그 합입니다.

```text
{rows_in, rows_not_routed, files_selected, files_sampled_out, files_limited_out,
 files_converted, files_excluded{<exclude_reason>: n}, files_failed{<failure.code 의 머리>: n}, files_pages_unknown,
 pages_total, pages_kept, pages_excluded{<쪽 사유>: n}, pages_blank}
```

- 보존식(`pdf2md.ledger_closure`): ① `rows_in = rows_not_routed + files_selected` ② `files_selected = files_sampled_out + files_limited_out + 레코드 수`, `레코드 수 = files_converted + Σ files_excluded`(실패는 exclude_reason 이 conversion_error·conversion_timeout·encrypted 인 것이라 files_excluded 안에 있고, files_failed 는 그 failure.code 별 분해) ③ `pages_total = Σ 레코드 pages_total`(null 인 레코드 — 열지 못함·암호·엔진 실패 — 는 빼고 그 수를 `files_pages_unknown` 칸에), `pages_total = pages_kept + Σ pages_excluded`(파일째 빠진 `ocr_only` 쪽은 `ocr_only_file` 칸), `pages_kept = Σ len(page_map)`, `pages_blank` = 남은 쪽 중 B.
- 사유 이름은 §2.2.1 의 닫힌 목록. 「잃은 것」 보고(P1 보고 — v1 REPORT §7 ④)는 이 장부와 `chars_stripped`·`chars_unplaced`·`invisible_chars_removed`·`parts` 를 함께 봅니다.

---

## 5. 표본 실행과 파일럿 표집

### 5.1 `--sample` · `--limit`(설계 원칙 10, spine.md §5.4)

- `sample = {files: N}`: 고른 행을 **NFC 상대경로의 sha256(UTF-8) 오름차순**으로 줄 세워 앞 N 개(`fraction` 이면 ceil(p × 전체), 최소 1) — ingest 판 7 §12.4 와 같은 고르기(등급과 무관하므로 두 등급이 같은 파일을 봄). `limit = N`: 고른(표본이면 표본 안의) 행을 **id 순**으로 앞 N 개(배선 점검용). 둘 다 표본 산출물(승격·전체 실행 입력 불가 — `input_is_sample`), status 는 `status.sample.json`.
- 외삽: `pdf2md.extrapolated_full = {basis: "bytes_linear", wall_seconds, peak_rss_mb, gpu_seconds}`(peak 는 늘리지 않음 — 워커 수가 상한. 그 peak 에는 엔진 메모리가 들지 않음 — §2.6·§14.2 ①).
- **partial·재개**: 고른 행을 id 순 32개씩 청크로, 청크마다 spine `partial.py` 사본으로 receipt(설계 §6.3 S4). 같은 명령을 다시 돌리면 끝난 청크를 건너뛰고(엔진 캐시도 있음) `resumed_from` 을 manifest 에.

### 5.2 파일럿 — 사람 지시(2026-10-23 「변환 도구가 완료되면 파일럿까지 진행」, D2-0176)

이 회차는 구현·시험·감사 뒤 파일럿까지 돌립니다(D2-0163 ⑦ 의 「파일럿 → 사람 보고 → 전체」에서 전체는 여전히 사람 승인 뒤). 그런데 지금 ingest 원본 파일 목록에는 PDF 원천의 행도, 경로 배정도 없습니다(§1.2). 그래서 파일럿은 **파일럿 입력 방식**(§5.3)으로 돌리고, ingest 의 경로 배정(§8 ①②)이 생기면 같은 표본을 보통 방식(`raw_files` 입력 + `--sample`)으로 다시 돌려 둘을 견줍니다.

| 항목 | 정한 것 |
|---|---|
| 판 | **4.0.12**(2026-10-24 재고정 — 사람 결정 D2-0216 ①: 「공개 2주 미만 판은 쓰지 않음」의 사람 예외, D2-0170 의 시점 조건 대체). 설치 판 = config 값이라 판 덮기를 적지 않음. 사람 결정 D2-0216 ③: 품질 4건(계약 판 2)을 고친 뒤 **4.0.12 파일럿으로 확인하고 사람이 전체 변환을 승인**. **전체 실행은 같은 엔진 판·같은 계약 판의 파일럿 표본에 묶인 사람 승인**(config `convert.pdf_full_run_approval`, precheck `params.full_run_approved` — 엔진 정체·계약 판이 다르면 거부)으로만 열림. 옛 기록: 2026-10-23 사람 지시(D2-0185 ①)로 4.0.11 「**사전 파일럿**」(계약 판 1)을 `config.local.yaml` 판 덮기로 돌렸음 — 그 표본은 비교용이고 승인에 쓸 수 없음 |
| 등급 | (**등급이 이미 정해진 뒤의 파일럿**은 그 등급만 — 지금 config `convert.pdf_tier` = standard, 사람 결정 D2-0198 ②; 아래는 등급을 정하기 전의 비교) 같은 표본을 **flash·standard 각각 두 번**(두 번째는 결정성 비교 — §6.1 「같은지 재는 법」: 엔진 캐시 끔 `PMODEL_PDF2MD_NO_ENGINE_CACHE=1` + 빈 출력 자리, D2-0185 ⑦). 첫 실행 — 운영 명령은 값 덮기를 받지 않으므로(spine.md §5.11) **`config.local.yaml` 의 `convert.pdf_tier` 를 `flash` 로 적고 돌린 뒤 `standard` 로 바꿔 다시** 돌림. 끝나면 그 줄을 지움(전체 실행의 등급은 사람이 config 에서 정함). 두 실행은 파라미터가 달라 산출물이 둘로 남음(같은 이름의 판 둘 — 보고 스크립트가 resolved_config 의 tier 로 가름). GPU 는 전용(D2-0171) |
| 표본 | 원천마다 파일럿 선정 목록(§5.4)의 행 전부 — 수의 정본은 config `convert.pdf_pilot`(교재 몫은 경찰대학 교재 1 + 수사 교재 1). 아래 명령 줄의 수는 그 값을 옮긴 예이므로 config 를 바꾸면 함께 바꿈. DOAJ·행정규칙 첨부 PDF 는 이번 파일럿에 넣지 않음(사람 결정 D2-0163 ⑦ 의 표본에 없음 — 전체 실행 전 보통 방식 표본으로) |
| 명령(원천마다, 등급마다) | `pmodel run pilot_pdf --run kci --sample files:50` · `--run police_manual --sample files:20` · `--run police_textbook --sample files:1` · `--run police_investigation_textbook --sample files:1` — 표본 수는 그 원천의 선정 목록 행 수와 같아야 함(다르면 `pilot_selection_invalid`) |
| 보고 | §5.5 의 표, 쪽 그림 렌더(§5.6) — 보고하고 **멈춤**(전체 변환은 사람 승인 뒤) |

### 5.3 파일럿 입력 방식 — `raw_files` 없이 원천 행과 고정 목록으로(D2-0176)

**보통 방식**(설계 정본): 입력 = ingest 의 `raw_files` 산출물, 고르는 행 = `convert = true ∧ route = pdf2md`(D2-0065). **파일럿 방식**은 그 산출물이 아직 없는 동안에만 쓰는 둘째 입력 방식이고, 아래 넷으로 D2-0065 를 넘지 않게 묶습니다.

1. **입력**: 레시피 단계 `pilot_pdf` 의 run 이 `source_entry: <원천 키>` 로 원천 행(위치·권리)을 받고(ingest 와 같은 spine 경로 — 권리는 sources.toml 에서만, 도구는 sources.toml 을 직접 읽지 않음), 파라미터 `pilot_selection = {path, sha256}`(config `convert.pdf_pilot.selection` — 배선 값)이 **커밋된 선정 목록**(§5.4)을 가리킵니다. 도구는 목록 파일의 sha256 을 대조하고, 그 원천 행 가운데 경로가 원천 위치(glob) 안에 있고 바이트 sha256 이 목록 값과 같은 것만 엽니다. 형식 판정·경로 배정은 하지 않습니다(목록이 곧 「변환할 행」 — 사람·조율자가 고정한 시험 표본).
2. **표본으로만**: 파일럿 방식은 `sample` 이 반드시 있어야 하고(없으면 `pilot_requires_sample`), 산출물은 표본 산출물이라 승격·하류 입력이 되지 않습니다(spine.md §4 R7 `input_is_sample`). 그래서 이 방식의 결과가 prep 으로 흘러갈 길이 없습니다.
3. **계보**: manifest parents 는 비고(원천을 직접 읽는 ingest 와 같은 꼴), resolved_config 본문 `source_inventory = {digest, files, bytes, sidecars: [{path: 선정 목록, sha256}]}`(R8 의 꼴 — digest = 목록 행의 정렬 JSON sha256)로 무엇을 읽었는지가 정체성에 듭니다. 레코드 `source_id` = `"raw:" + <NFC 상대경로>` — ingest 가 나중에 만들 raw_files 행 id 규칙과 같은 값이라(ingest.md §3) 보통 방식으로 다시 돌린 결과와 문서마다 짝지어 견줄 수 있습니다. `pdf2md.records_closed` 는 파일럿 방식에서 parent 대신 선정 목록과 대조합니다.
4. **글자 판정 방식**: 행마다 선정 목록의 `script` 열(§5.4). **판정은 같음**: 쪽 판정·엔진·병합·렌더·검사·장부는 보통 방식과 바이트 수준으로 같은 코드(입력 행을 만드는 곳만 다름). 장부의 `rows_in` = 선정 목록의 그 원천 행 수, `rows_not_routed` = 0.

### 5.4 파일럿 선정 목록

- 자리: `recipes/police/pilots/pdf2md_pilot_2026-10.tsv`(커밋 대상, 열 `source path sha256 size stratum script` — `script` = 글자 판정 방식 ko·latin·other, census 의 `script_mode`; 파일럿 방식은 이 열을 `origin.lang` 대신 씀 — KCI 영어 논문이 한국어 방식으로 판정되어 한글 빠짐으로 빠지는 것을 막음, D2-0183 ㉒), sha256 은 config `convert.pdf_pilot.selection.sha256`. 만드는 스크립트 `scripts/pilot/pdf2md_select.py`(결정적 — 같은 입력이면 같은 바이트).
- 재료: 전수 조사 결과 `work/research/2026-10-23_pdf_census/census_files.jsonl`(판정·글자 지표·범위 표지·중복 표지)과 KCI 쪽 구조 탐침 `work/research/2026-10-23_v1_pdf_conversion/s07_kci_layout_probe.jsonl`(2단 쪽). 조사 결과는 **시험 표본을 고르는 데만** 쓰고 변환 입력이나 판정 규칙의 입력으로 쓰지 않습니다(R1 — 도구는 목록의 경로·sha256 만 읽음).
- 층과 몫(층마다 경로 sha256 오름차순 앞에서 — 층은 위에서부터 겹치지 않게 배정, 같은 바이트 중복은 첫 파일만):

| 원천 | 층 | 몫 | 조건(census 필드) |
|---|---|---:|---|
| KCI(범위 안 `in_scope`) | 2단 | 10 | s07 탐침에서 글이 있는 쪽의 절반 이상이 `two_col` |
| | 띄어쓰기 소실 | 10 | `eojeol_mean > 4.5`, `space_sub_u0001_3 = 0` |
| | 공백 글리프 | 3 | `space_sub_u0001_3 > 0` |
| | 깨짐 경계 | 7 | `verdict = mixed` 이고 G 쪽 ≥ 1, 또는 `junk_ratio` 0.05 이상 0.10 미만 |
| | 기호 글꼴 손실 | 3 | `pages_pua_loss` 가 비지 않음(P 쪽) |
| | 보통 | 17 | `verdict = text`, 위 층 아님 |
| 경찰 매뉴얼 | 깨짐 | 4 | `verdict = garbled` |
| | 스캔 절반 이상 | 4 | `verdict = mixed`, **빠진 쪽 > 2 이고 빠진 쪽 비율 ≥ 0.5**(§5.6 과 같은 한 뜻 — census §6 배타 구간, 8편 중 경로 sha256 순 4, D2-0185 ⑥) |
| | 섞임 | 4 | `verdict = mixed`, 나머지 |
| | 보통 | 8 | `verdict = text` |
| 경찰대학 교재 | 그림 쪽 많음 | 1 | 「재난과경찰」(그림 쪽 46% — census §6) |
| 수사 교재 | 보통 | 1 | 경로 sha256 첫 파일 |

  층에 몫만큼 없으면 모자란 수를 「보통」에서 채우고 그 사실을 목록 머리 주석에 적습니다. 깨짐·스캔 층 파일은 엔진까지 가지 않고 쪽 판정에서 빠지는 것을 보는 표본입니다(성공률 분모에서 따로 셈).

### 5.4.1 보조 선정 목록 — 옛 OCR 표지 확인용(계약 판 2, D2-0223 ⑤)

본 선정 목록(§5.4)은 **그대로 둡니다**(사람 지시 — 같은 목록으로 판 1 결과와 견줌). 그런데 본 목록의 KCI 50편에는 2026-10-15 옛 OCR 표지 문서가 0편이라(㉡ 진단 `count4.json` — 정답지 기대 0) 되살린 수(§3.2.4)가 맞게 세어지는지 볼 수 없습니다. 그래서 확인용 보조 목록을 따로 둡니다.

- 자리: `recipes/police/pilots/pdf2md_pilot_legacy_2026-10.tsv`(커밋 대상, 열은 본 목록과 같음 `source path sha256 size stratum script`, stratum = `kci_prior_ocr_revivable`). 만드는 것 = `scripts/pilot/pdf2md_select.py --legacy-aux`(결정적 — 같은 입력이면 같은 바이트, 머리 주석에 재료 sha256).
- 재료: 원천 기준선 정답지 `work/research/2026-10-23_pdf2md_baseline/pilot_truth.jsonl`(시험 표본을 고르는 데만 — R1, 도구 입력이 아님).
- 고르는 규칙: `source = kci` ∧ `legacy.expect_flag_pdf2md = true`(이 도구의 옛 규칙 이식이 표지를 붙일 문서) ∧ `expect.file_class ∈ {text, mixed}`(새 규칙으로는 남음 — 되살아날 문서) ∧ 본 선정 목록에 없는 경로 → NFC 상대경로의 sha256(UTF-8) 오름차순 → 같은 바이트(파일 sha256) 중복은 첫 파일만 → **앞 10편**. 10편이 안 되면 모자란 수를 머리 주석에 적음(㉠ 2026-10-24: 조건에 드는 문서 325편). `script` 열은 정답지의 `script`.
- 돌리는 법 — `pmodel run` 경로가 없습니다(레시피의 파일럿 단계는 config 의 본 목록 하나만 받음). 개발 명령(§6.1 꼴)으로, **계약 판 2·4.0.12·표준 등급**으로 만든 kci 파일럿 산출물 하나의 resolved_config 를 바탕으로:

  ```
  PMODEL_OUTPUT=<빈 출력 자리> uv run --offline --frozen pmodel tool pdf2md convert \
    -c output/pdf2md/kci-md/<id 12자>/resolved_config.yaml \
    pilot_selection.path=recipes/police/pilots/pdf2md_pilot_legacy_2026-10.tsv \
    pilot_selection.sha256=<sha256sum 으로 잰 64자> \
    sample.files=10 revive_prior_ocr_only=true +sample_cap=10
  ```

  `pmodel tool` 의 값 덮기는 resolved_config 에 있는 키는 `키=값`, 없는 키는 `+키=값`입니다(`sample_cap` 은 산출물 정체 밖이라 resolved_config 에 없음 — 보조 목록 수 10 을 주면 승인 없이 돎). 결과는 `<빈 출력 자리>/pdf2md/md/<id 12자>/`. 이 산출물은 표본이라 하류로 가지 않습니다.
- 확인: 그 산출물의 measure `pdf2md.prior_ocr_only` 가 `computed = true`·`mode = revive`·`flagged > 0`·`revived > 0`, 해당 레코드에 flag `prior_ocr_only` 가 있고 `exclude_reason` 은 새 규칙의 판정(되살린 것은 null). 보고 스크립트에 `--artifacts` 로 함께 넘김(§5.5).

### 5.5 파일럿 보고 항목 — `python -m pmodel_pdf2md report`(2026-10-31 옛 `scripts/pilot/pdf2md_report.py` 를 옮김, §14.3) → `work/pdf2md-pilot/<YYYY-MM-DD>/REPORT.md`·`report.json`

전제: census 결과가 있는 기계에서만 층 가중·census 대조 칸이 채워짐(없으면 그 칸을 비우고 알림).

원천 × 등급(flash·standard) 표로, 산출물 measures·레코드에서만 셉니다(손으로 세지 않음).

| 항목 | 셈 |
|---|---|
| 성공률 | 변환된 파일 / 선정 파일, 쪽 판정에서 빠진 파일(`ocr_only`)·실패(`conversion_error`·`timeout`)를 따로 — 사람에게는 §2.2.1 「census 이름 ↔ pdf2md 사유 대응」의 사람 이름으로, census 판정과 다른 파일은 목록으로 |
| 제외 쪽 | `pages_excluded` 사유별 쪽 수와 비율 |
| 띄어쓰기 | `respace`(탐지·재추출·불일치 유지·`spacing_fail` 쪽) — 소실 층 파일만 따로 |
| 읽기 순서 | `column_order`(2단 쪽·전환 1·전환 > 1) — 2단 층 파일만 따로 |
| 쪽 표식 | 문서마다 표식 수 = 남은 쪽 수인 문서 비율(공용 검사가 통과했으면 100% — 0 이 아닌 차이는 도구 결함) |
| 걷어낸 글자 비율 | `chars_stripped.share` 전체·블록 종류별(등급 비교의 핵심 — flash 는 0 근처가 기대) |
| 표 칸 빈 비율 | `table_cells.empty_cells / table_cells.cells`(걷어냄 뒤 빈 칸) |
| 쪽 부속 | `parts` 역할별 블록 수, 참고문헌(`reference`) 블록 수 — 등급 차이(setup §6.1: flash 는 참고문헌을 본문으로) |
| 속도 | 남은 쪽 / 실행 초, GPU 초 — 엔진 결과 캐시 적중(`engine_runs.cache_hits`)이 하나라도 있으면 「엔진 캐시 적중 n/N — 이 속도·외삽은 엔진 시간이 빠진 값」을 함께 적음(전체 일정은 캐시를 끄고 잰 값으로 — §0 전제 ⑦). 보고 스크립트가 적음(§9.1 「판 2 정정」 C 행). 최대 메모리 칸에는 엔진 메모리가 들지 않음(§2.6·§14.2 ①) |
| 전체 외삽 | **분모 = 원천 위치 전체**(sources.toml location glob 이 찾은 모든 파일·바이트 — `sample.files_located·bytes_located`; KCI 처럼 관련성으로 변환 대상이 줄 원천은 census 범위 안 수로 한 줄 더 — 학술 원천의 변환 범위는 §8 ②(값의 정본 config `screening.academic`); census 에 그 범위 수가 없으면 「범위 수 없음」으로 비움). **층 가중 보정**: 층마다 가중 = 층 모집단 수 / 층 표본 수(모집단은 §5.4 층 조건을 census 에 적용해 셈 — 보고 스크립트만 census 를 읽음), 쪽/초·제외 비율·걷어낸 비율을 가중·비가중 둘 다(D2-0185 ⑦) |
| 결정성 | 등급마다 두 실행의 content_id 가 같은지, 다르면 문서별로 다른 레코드 수·블록 수 차 |
| 두 등급 차이 | 같은 문서의 본문 글자 수 차, 블록 종류 분포, 사람이 볼 문서 5편(차이가 큰 순) |
| 줄끝·줄 안 공백(계약 판 2) | `line_ends.hyphen_breaks`·`hyphens_restored`, `inline_spaces` 각 칸 — 재추출 대상 쪽의 `spacing_fail` 쪽 수를 사람 결정 D2-0226 ① 적용 전 산출물(판 1·판 2 첫판, 같은 문서)과 견줘 |
| 띠 바로잡기(계약 판 2) | `parts_reclassified`(역할·원래 종류별, `kept_first_heading`), **옮긴 제목 블록 목록**(문서·쪽·글 앞 40자 — 사람이 볼 것: 진짜 제목이 옮겨졌는지) |
| 옛 OCR 표지(kci, 계약 판 2) | measure `pdf2md.prior_ocr_only` 로: `computed = false` 면 「셈 안 함」, measure 가 없는 산출물(계약 판 1)이면 「이 판은 세지 않음」, `computed = true` 면 표지·되살림·옛 규칙으로 뺌·새 규칙으로도 빠짐 네 수 — **0 은 「0(셈)」으로 적어 「셈 안 함」과 가름**. 보조 표본(§5.4.1) 산출물은 따로 한 줄 |
| 문서 단위 검사 | `doc_check_failures` 이름별 — 계약 판 2 에서 `no_parts_in_body` 격리 0 이 기대(원문 반복은 통과) |
| 남은 위험 | 엔진 판이 config 값과 다르거나(예: 4.0.11 사전 파일럿) 계약 판 1 인 산출물이 섞였으면 그 사실을 한 줄(비교용 — 승인에 쓸 수 없음). 수락 셈(§10.1)에서 기준을 못 넘은 행이 있으면 그 행과 사람 안건 번호(지금 Q2-127)를 한 줄. **도구 판이 다른 산출물이 섞인 것은 경고하지 않음**(보고 스크립트가 manifest 의 도구 판을 읽지 않음 — 0.1.0 과 0.2.0 은 `inline_spaces`·격리 문서 셈 범위 등 셈법이 다름 — D2-0234 ③④⑦, §2.6 「measure 의 판」) — 넘기는 산출물이 모두 같은 도구 판인지 사람이 확인(알려진 한계 §14.2 ③) |

### 5.6 쪽 그림 렌더 — 사람이 볼 경로(`python -m pmodel_pdf2md show` — 2026-10-31 옛 `scripts/pilot/pdf2md_render_pages.py` 를 대체, §14.3; 아래 「쪽 판정 글자」는 옛 스크립트의 꼴 — `show` 는 문서 하나를 골라 그 쪽들을 보임)

- 전제: census 결과가 있는 기계에서만 대상(아래 첫 셋)을 고름. 없으면 파일럿 표본의 빠진 쪽만 그림.
- `index.tsv` 의 `class` 글자: **T** 정상 글자층 · **P** 기호 글꼴만 잃음(쪽 유지) · **G** 글자 깨짐 · **O** 스캔 위 투명 글자층 · **I** 그림만(스캔 쪽 포함) · **V** 선·곡선만(윤곽선 글자·도표) · **B** 빈 쪽 · **E** 추출 오류(§3.2.2).

- 빠진 쪽의 출처: 렌더 스크립트가 **묶음 A 의 쪽 판정(`triage.classify`)을 직접 불러** 정함(표본 밖 파일도 같은 규칙 — census 값을 옮기지 않음, 대상 고르기만 census).
- 대상: 매뉴얼 `verdict = garbled` 전부(census 11편)·`mixed` 이고 **빠진 쪽 > 2 이며 빠진 쪽 비율 ≥ 0.5** 인 것 전부(census §6 표의 배타 구간 「≥ 50%」 — 「제외 쪽 ≤ 2」 구간이 먼저라 그 조건이 붙음; census_files 로 8편 ㉠ 재현, `scan_share ≥ 0.5` 로 세면 16편이라 쓰지 않음)·교재 「재난과경찰」의 그림 쪽, 그리고 파일럿 표본에서 쪽이 빠진 문서. 파일마다 빠진 쪽을 사유 순(G → O → I → V)·쪽 번호 순으로 최대 3쪽 + 대조용 남은 쪽 1쪽(교재는 그림 쪽 6쪽 + 1쪽).
- 자리: `work/pdf2md-pilot/<YYYY-MM-DD>/renders/<원천 키>/<파일 이름 줄기>__p<쪽 4자리>.png`(work/ — git 제외, 산출물 아님), 목록 `renders/index.tsv`(`source path page class reason png`). pypdfium2 로 100 dpi, PNG 는 표준 라이브러리 zlib 로 씀(그림 라이브러리 의존 없음). 렌더는 사람 확인용이고 판정에 쓰지 않습니다.

---

## 6. 이식성 · 공급망 · 라이선스 · 의존

### 6.1 이식성(D2-0154 ④)

- 입력 경로는 corpus_dir 기준 상대경로만(raw_files `path`). 레코드·measures·logs 에 이 기계의 절대경로를 쓰지 않습니다(`pdf2md.no_absolute_paths`) — 엔진 로그·오류의 경로는 `<corpus>/…`·`<work>/…` 로 바꿔 적음.
- 엔진 환경 위치는 저장소 뿌리 기준 `envs/extract-gpu/`(규약, git 무시 — `scripts/research/2026-10-23_mineru_setup/setup_env.sh` 가 lock 그대로 만듦), 기계마다 다르면 env `PMODEL_PDF2MD_ENGINE_PYTHON`(실행 문맥 — 정체성 밖, run_context 에 기록). 가중치는 `models/mineru/`(같은 규약, `mineru.env` 의 `MINERU_MODEL_BASE_DIR`).
- 문서 단위 병렬의 일꾼 수는 기계마다 다르고(코어 수) env `PMODEL_PDF2MD_WORKERS` 로 줄일 수 있습니다 — 실행 문맥이라 정체성 밖이고 run_context 에 기록하며, 결과 바이트는 일꾼 수와 무관합니다(§3.3.3).
- 다른 기계의 사용자가 같은 레시피를 돌리면: **전제**(같은 엔진 lock·가중치 lock·루트 pypdfium2 판·같은 seed·같은 입력 content_id)가 같을 때 flash 는 같은 content_id 를 기대합니다. 다르면 산출물 디렉터리(content_id 앞 12자)가 달라지고, `pmodel show` 의 두 manifest 를 견주면 `engine_versions` 나 입력 중 무엇이 다른지 보입니다. standard 는 GPU 추론이라 아직 같은 결과를 보장하지 않습니다 — 갈릴 수 있는 것은 블록 경계·종류·순서(글자는 언제나 텍스트층이라 같음)이고, 그 결과 쪽 범위·쪽 부속이 달라질 수 있습니다(§11 ⑨).
- **같은지 재는 법**(개발 실행 — 운영자 명령 아님; 2026-10-23 사전 파일럿에서 실제로 돈 꼴): 표본 산출물 하나마다

  ```
  PMODEL_OUTPUT=<빈 출력 자리> PMODEL_PDF2MD_NO_ENGINE_CACHE=1 \
    uv run --offline --frozen pmodel tool pdf2md convert -c output/pdf2md/<이름>/<id 12자>/resolved_config.yaml +sample_cap=<그 원천의 파일럿 수>
  ```

  - `pmodel tool` 에는 출력 자리 옵션(`--out`)이 없어 **환경 변수 `PMODEL_OUTPUT`** 으로 빈 자리를 줍니다(같은 자리면 같은 키의 완성본을 재사용해 비교가 안 됨). 원천·작업 자리는 pmodel.toml 그대로.
  - `sample_cap` 은 산출물 정체(캐시 키) 밖이라 resolved_config 에 실리지 않습니다 — 그대로 다시 만들면 `full_run_not_approved` 로 거부되므로 **개발 명령 값 덮기 `+sample_cap=<n>`** 을 덧붙입니다(`full_run_approval` 도 같은 이유로 전체 실행을 다시 만들 때는 `+full_run_approval=<값>`).
  - 다시 만든 산출물은 원천 이름(`kci-md` 등)이 아니라 **역할 이름 `md`** 아래 생깁니다 — `<빈 출력 자리>/pdf2md/md/<id 12자>/`(개발 명령은 레시피 outputs 이름을 모름). 비교는 두 산출물의 content_id(디렉터리 이름 앞 12자·manifest)로.
  - 같으면 그 등급은 결정적 — 파일럿 보고의 「결정성」 칸(§5.5). 다르면 문서별로 다른 레코드 수·블록 수를 보고.

### 6.2 공급망 고정

| 무엇 | 고정 자리 | precheck |
|---|---|---|
| mineru 판 | config `convert.pdf_engine_version`(파라미터 `engine_version`) = 설치 판 | `env.engine_pins` |
| docvortex·mineru-vl-utils·vllm·torch·pypdfium2 판 | `containers/extract-gpu/uv.lock`(+ `requirements.lock.txt` 해시) | `env.engine_pins` |
| 모델 가중치 revision·파일 sha256 | `containers/extract-gpu/mineru-weights.lock.json` | `env.engine_weights` |
| 원격 통계·내려받기 끔, 주소 | `containers/extract-gpu/mineru.env` + 네트워크 없는 이름공간 | `env.engine_offline` |
| 루트 환경의 pypdfium2 | 루트 `uv.lock`(도구 의존 `pypdfium2==<엔진 lock 과 같은 판>`) | `env.python_deps` |

**판 대조 규칙**: 다르면 실행하지 않습니다(조용히 다른 판으로 돌지 않음 — v1 K5). 판을 올리는 길 = 엔진 환경 lock·가중치 lock·라이선스 원문(§6.3)을 함께 바꾸고 config 판을 사람이 고침. **4.0.12 재고정 끝남**(2026-10-24, 사람 결정 D2-0216 ① — 기록 `docs/research/2026-10-23_mineru-setup.md` §12, 고정 자리 `containers/extract-gpu/`): 설치 판 = config 값이라 레시피 실행·실엔진 smoke(§10 S-engine) 모두 판 덮기 없이 돕니다. 함께 바뀐 판(㉡ setup §12.2 — 직접 확인): docvortex 0.5.12 → **0.5.16**(4.0.12 가 요구하는 하한이라 내릴 수 없음), fastapi-offline 1.7.7 새로 들어옴, filelock 3.32.7 로 내려감, mineru-vl-utils·vllm·torch 그대로, 모델 가중치 같음(setup §12.3). **사실 하나**: docvortex 0.5.16 은 2026-10-24 재고정 때 공개 2주 미만이었고(㉡ setup §12.5 — 업로드 2026-10-10 20:13 UTC), 2주는 2026-10-24 20:13 UTC 에 지납니다 — 전체 변환 때는 예외가 필요 없습니다. 그 사이의 사용은 사람 결정 D2-0226 ② 로 공급망 「공개 2주 미만」 규칙의 사람 예외가 되었습니다(빠진 이미지 코드 라이선스 원문 3개는 0.5.12 사본을 보관 — §6.3). 이 계약은 판을 바꾸지 않습니다. 4.0.12 는 텍스트층 문장부호·생성 공백 처리와 레이아웃 분류 문턱을 고쳤다고 밝혔으므로(setup §12.1) 블록 경계·종류가 4.0.11 과 다를 수 있습니다 — §3.4.1 표와 수락 셈(§10.1)은 4.0.12 파일럿으로 다시 봅니다.

### 6.3 라이선스 원문 동봉(D2-0163 ⑤)

`tools/pdf2md/LICENSES/` 에 mineru(MinerU Open Source License — Apache-2.0 + 추가 조건 셋)·docvortex(MIT — 0.5.12 는 동봉 이미지 코드 Apache-2.0·BSD-3 원문 포함, 0.5.16 배포판에는 그 원문이 없음 ㉡ `INDEX.tsv` — 사람 결정 D2-0226 ② 로 0.5.12 의 원문 사본 3개를 보관)·mineru-vl-utils(Apache-2.0)·pypdfium2(BSD-3/Apache-2.0, PDFium 포함) 원문과 `INDEX.tsv`(`이름 판 라이선스 sha256 원문 파일`). 원문의 출처는 `docs/licenses/extract-gpu/`(setup 이 받아 둔 것)와 설치된 배포판 dist-info. `env.engine_license` 가 설치판의 원문 sha256 이 INDEX 의 그 판 행과 같은지 봐서, **판을 올리면 라이선스 원문을 새로 확인해야 실행되게** 묶습니다. 변환 결과로 외부 온라인 서비스를 열 때만 MinerU 표기 의무를 다시 봅니다(D2-0163 ⑤).

### 6.4 의존(D2-0174 ⑤)

- 도구 패키지 `pmodel-pdf2md`(루트 workspace 회원 `tools/pdf2md` — 루트 `pyproject.toml` 의 members 에 더함): 런타임 의존 `pydantic`·`zstandard`·**`pypdfium2==5.14.0`**(엔진 lock 과 같은 판). 오프라인 해석 확인(㉠ 2026-10-23: uv 캐시로 `uv pip compile --offline --universal` 이 pypdfium2 5.14.0 을 풂) — 구현자가 `uv lock --offline` 로 루트 lock 에 넣음. pmodel-core 를 의존하지 않음(manifest·keyindex·partial 은 `_vendor/` 사본, spine.md §3).
- **pdfminer.six 는 쓰지 않습니다**: D2-0024 ④ 는 「pypdfium2 **또는** pdfminer.six」이고, pdfminer.six 는 uv 캐시에 없어 오프라인으로 받을 수 없습니다(㉠ 같은 날 `uv pip compile --offline` 해석 실패). 그래서 `(cid:N)` 은 우리 추출에서 생기지 않지만 출력 검사(`pdf2md.no_control_chars`)는 그대로 둡니다(엔진·후속 판의 방어).
- mineru·vllm·torch 는 **엔진 환경에만** 있습니다. 도구 패키지는 import 때 그것을 요구하지 않습니다(정적 시험: 도구 src 에서 `mineru`·`docvortex`·`vllm`·`torch` import 는 `engine/worker.py` 하나에만).
- 시험 fixture 생성기는 순수 파이썬(외부 라이브러리 없음, 결정적 — 원형 `work/pdf2md-fixture-scout/`, 한글은 PDF 안 Type3 글꼴 ㉠ 사전 조사 ⑥). reportlab·pypdf 는 쓰지 않습니다.

---

## 7. md_docs 변경 제안 — 채택 결과(조율자 결정 D2-0178, 계약 판 1.1)

md_docs 의 정의는 hwp2md 계약이 먼저 썼고(D2-0173 ②), pdf2md 는 그 정의에 맞추며 아래를 제안했습니다. **P-1·P-2·P-3·P-5·P-7 은 채택되어 types.toml 에 들어갔고, P-4 는 이번엔 받지 않았으며(pdf2md 고유 검사 `pdf2md.no_control_chars` 로 남김 — 새 공용 검사 이름은 두 생산자가 모두 구현해야 하므로 hwp2md 계약 판 1 뒤 공용화 재검토), P-6 은 확인입니다.** 모두 enum 값·선택 필드 추가라 hwp2md 레코드를 깨지 않습니다. 아래 표의 「받지 않으면」 칸은 결정 전 기록입니다.

| # | 제안(types.toml `[types.md_docs]`) | 이유 | 받지 않으면 |
|---|---|---|---|
| P-1 | `enums.exclude_reason` += `"ocr_only"`, `enums.triage_flags` += `"ocr_only"`, `"prior_ocr_only"`, `"text_stripped"`. 주석: `ocr_only` = 파일 전체가 OCR 로만 읽힘(D2-0022 의 사유 이름) — md = "", page_map = [], pages_total = 쪽 수, pages_excluded = 모든 쪽, failure 없음 | D2-0022 의 「사유 `ocr_only` 로 표시하고 지우지는 않음」. 지금 목록(conversion_error·…·near_empty)에는 「변환할 수 있었지만 규칙으로 하지 않음」이 없음 | **대안 없음 — 구현 전에 받아들여야 함**(레코드 = 고른 행이라는 공용 정의·§4 보존식과 맞물려, 이 값이 없으면 스캔 파일·걷어냄이 있는 파일이 필수 필드 검사에 걸려 실행 전체가 실패 — 감사 PD1) |
| P-2 | `enums.part_role` += `"figure_text"`, `"formula_text"`, `"unplaced"` | 그림·수식 영역의 텍스트층 글자와 엔진 블록 밖 글자를 버리지 않고 prep 에 넘김(v1 F3·H3 — 조용한 유실) | 그 글자를 버리고 quality 에 수만 |
| P-3 | `page_map` 항목에 선택 `flags?[]`, `enums.page_flags = ["respaced", "spacing_fail", "column_order_suspect", "low_output"]` | `spacing_fail` 쪽은 prep 이 학습에서 뺌(D2-0024 ③) — 소비자가 쪽마다 읽어야 함 | quality 의 쪽 번호 목록(`pages_spacing_fail` 등 — 생산자 고유 키를 prep 이 읽음) |
| P-4 | checks += `"text.no_control_chars"`(md·page_parts 에 C0(줄바꿈 제외)·C1·U+FFFE·U+FFFF·`(cid:` 없음) | 두 생산자 모두에 맞는 글자 규약 — prep 이 같은 가정을 함 | pdf2md 고유 `pdf2md.no_control_chars` 로 둠(지금 tool.toml) |
| P-5 | `blocks` 항목에 선택 `continues_prev?`(bool), `enums.block_kind = ["heading", "text", "list", "reference", "toc", "table", "figure", "caption", "other"]` | 쪽을 넘는 문단·표 이음(prep), kind 를 닫힌 목록으로 해 오타가 조용히 남지 않게 | continues_prev 는 쪽 표식 배치(§3.5.1)로만 전달, kind 는 이 문서의 표 |
| P-6 | `pages_excluded[].reason` 은 생산자 계약 목록이라는 지금 규칙 유지 — pdf2md 목록은 §2.2.1 쪽 사유 표(+ `ocr_only_file`) | 지금 정의 그대로(제안 아님 — 확인) | — |
| P-7 | `enums.exclude_reason` 의 `near_empty` 주석을 「본문 글자 < 생산자 파라미터 문턱 **또는 생산자 계약이 정한 빈 결과**(pdf2md: 모든 쪽이 빈 쪽)」로 | 뜻 맞춤(감사 PD13) | pdf2md 도 문턱 파라미터를 두어야 함 |

tool.toml 의 검사 목록은 공용 이름만 써서 이 채택으로 바뀌지 않습니다(그때 contract_version 1 그대로 — 구현은 판 1 로 출발, 레코드 모양은 처음부터 채택분 기준; 지금은 판 2).

---

## 8. ingest 쪽에 필요한 것 — 안건 문안

(게시판 8번 — `tools/ingest/src` 는 이 회차에 고치지 않음. hwp2md 계약도 같은 의존을 가짐.)

**상태(2026-10-27, HANDOFF H15 — 설계 닫힘·구현 중)**: 아래 안건은 ingest 계약 판 8 문안 [`docs/tools/ingest.md` §13](ingest.md#13-계약-판-8--pdf-원천-등록h15-설계-2026-10-27--구현됨)(설계 결정 D2-0236, 사람 답 D2-0237 — 선언 적용됨, ingest 코드는 구현 중)으로 옮겨 닫았습니다 — ① 은 PDF 원천 두 어댑터에만(행정규칙 첨부는 다음 회차), ② 는 `police_pdf`(매뉴얼·교재 셋)·`kci_meta`(KCI — 초록 text_jsonl 은 내지 않음, DOAJ 는 다음 회차), ③ 은 `origin.lang?` 그대로(+ `origin.record_id?`), ④ 는 **보류** — corpus.sqlite 에 DOAJ 논문별 라이선스 값이 없음(㉠ 2026-10-27, 4,567 행 모두 빈 값) → doaj 회차가 원천을 정함, ⑤ 그대로. **이 도구(pdf2md)의 코드는 바뀌지 않습니다** — 바뀌면 D2-0235 승인이 무효(§2.4.1 ⑦). 옛 문장 「ingest 소스를 고치면 기존 산출물이 모두 캐시 미적중 → 해당 원천 재생성」은 도구 쪽 캐시 동작만 말한 것이고, 하류는 입력 content_id 로 재사용을 정하므로 옛 원천을 다시 만들 필요는 없습니다(ingest.md §13.7).

| # | 안건 | 문안 |
|---|---|---|
| ① | **경로 배정 구현** | `route_assignment = by_canonical_format`(D2-0065·D2-0071 ②): PDF·이미지 → `pdf2md`, HWP·HWPX·HML·DOCX·XLSX → `hwp2md`, 같은 문서의 HWP·PDF 쌍은 HWP 정본이되 PDF 도 `convert = true`·`route = pdf2md`. **이미지 전용 PDF 판정은 ingest 가 하지 않음**(§1.1 — 바이트를 열지 않음; 그 판정은 pdf2md 의 `ocr_only`). 적용 원천: admrul 첨부(재생성), 아래 ② 의 새 원천 |
| ② | **PDF 원천 등록 어댑터** | 후보 이름 `police_pdf`(경찰 매뉴얼·교재 둘 — raw_files 만, 모든 PDF `convert = true`·`route = pdf2md`, text 없음)와 `kci_meta`(KCI·DOAJ — raw_files 에 PDF + text_jsonl 에 초록 문서, `relevance_meta = rules_v3` 로 `convert` 를 정함. 학술 원천의 변환 범위(어느 등급·분야를 `convert = true` 로 둘지)는 사람 결정 D2-0216 ②·D2-0219 — A·B 등급 전부 + C 등급 중 「사이버범죄·디지털수사」만, 값의 정본 config `screening.academic`(`cpt_tiers`·`c_tier_include_domains`) — 이고 그것을 적용하는 자리는 이 어댑터(pdf2md 는 `convert = true ∧ route = pdf2md` 행만 고름). 메타데이터 = `policecorpus/data/corpus.sqlite` 의 `records` 표 — 원천이 적어 둔 필드가 판정자). 이름은 ingest 회차가 확정([adapters] 에 앞서 넣지 않음) |
| ③ | **raw_files 에 원천 언어** | `origin.lang?`(원천이 적어 둔 언어를 ISO 639-1 로 — KCI `records.language` 「한국어」→ ko 등. 대응표는 ingest 계약) — types.toml raw_files record 변경 = ingest 계약 판 올림. pdf2md 는 있으면 쓰고 없으면 `script_default`(§3.2.1) |
| ④ | **DOAJ 논문별 라이선스** | `origin.license?`(원천 메타의 license 문자열 그대로) — 논문 단위로 거르지 않고 기록만(D2-0198 ⑤). pdf2md 는 읽지 않음(권리는 산출물 단위, D2-0039) |
| ⑤ | 2026-10-15 OCR 표지 | ingest 는 하지 않음(§3.2.4 — pdf2md 의 kci run 파라미터). ingest 의 KCI `convert` 는 관련성으로만 정함 |

---

### 8.1 prep 계약 안건 — hwp2md 와 pdf2md 의 차이(이번에 맞추지 않음, D2-0185 ⑩)

| 차이 | hwp2md | pdf2md | prep 이 정할 것 |
|---|---|---|---|
| 본문 이스케이프 | 없음 | 줄머리 `\#`·`` \``` ``·표 칸 HTML 엔티티(`&amp;`·`&lt;`·`&gt;`·`&quot;`) | 방언 v1 정규화 때 생산자별 되돌림 표를 둘지, 공용 규약 하나로 맞출지 |
| 시간 초과 code | `timeout` | `engine_timeout` | failure.code 를 하나로 |
| 쪽 맞춤 실패 | `layout_mismatch` | `doc_check:<검사>` | 같은 뜻인지·이름 |
| U+FFFE | 지움 | 공백(공백 글리프) | 원천 차이로 둘지 맞출지 |
| 줄끝 하이픈(pdf2md 계약 판 2) | — | 하이픈 `-` 을 남기고 그 바로 뒤가 `line_ends` | 하이픈을 지우고 이을지(「condi-tions」) 남길지(「empathy-focused」) — 줄끝 이음 판정(D2-0024 ②)과 함께 |
| 한 글자씩 벌린 조판(pdf2md 계약 판 2) | — | 텍스트층대로 「구 분」(measure `inline_spaces.letterspaced`) | 자간 줄 재결합(D2-0024 ②) |
| 띠 바로잡기로 옮긴 글(pdf2md 계약 판 2) | — | 엔진이 어떤 쪽에서 본문으로 분류했던 띠 글이 쪽 부속 `header`·`footer`·`page_number` 에 섞임 | 「반복되지 않는 머리말 = 절 제목」 판단(v1 D2) 때 이 글도 봄 |

## 9. 구현 단위 표

둘로 나눠 **파일 겹침 없이** 동시에 지을 수 있게 묶었습니다. 사이의 경계는 `model.py` 의 자료형(묶음 A 소유 — B 는 읽기만, 바꿀 일이 생기면 조율자를 거침).

| 묶음 | 파일(`tools/pdf2md/` 아래) | 하는 일 | 경계 |
|---|---|---|---|
| **A — PDF·판정·엔진** | `src/pmodel_pdf2md/model.py` · `pdfbytes.py` · `textlayer.py` · `triage.py` · `common_han.py` · `engine/__init__.py` · `engine/fake.py` · `engine/mineru.py`(감독: 이름공간·VLM 서버·워커 풀·시간 상한·재시도·쪽 격리) · `engine/worker.py`(엔진 환경에서 도는 유일한 mineru import) · `engine/cache.py` · `envcheck.py`(엔진 환경·판·가중치·라이선스·오프라인·GPU 점검 함수) · `LICENSES/` · `tests/unit/test_{pdfbytes,textlayer,triage,engine_fake,engine_cache,envcheck}.py` | §3.1·§3.2·§3.3·§6.2·§6.3 | 내보내는 함수: `precheck_bytes(path) → ByteVerdict`, `read_pages(path, pages) → list[PageLayer]`(보이는/보이지 않는 글자·상자·크기·줄 id·객체 지표), `classify(layers, params, script) → TriageResult{page_classes, file_class, excluded{page: reason}}`, `get_engine(name).run(...) → EngineResult`, `check_engine_env(params) → list[Problem]`. 자료형은 `model.py`(JSON 직렬화 가능, 쪽 번호 1부터) |
| **B — 병합·렌더·검사·산출** | `pyproject.toml` · `README.md` · `src/pmodel_pdf2md/__init__.py` · `__main__.py` · `cli.py` · `params.py` · `toolspec.py` · `errors.py` · `meaning.py` · `merge.py` · `render.py` · `quality.py`(어절 길이·단 전환·낮은 출력 — v1 `pdf2md_postcheck_rules.py` 이식) · `labels.py` · `ledger.py` · `run.py`(행 고르기·표본·청크·partial·조립·manifest) · `checks.py`(precheck·postcheck — 엔진 점검은 A 의 `envcheck` 를 부름) · `_vendor/{manifest,keyindex,partial}.py` · 루트 `pyproject.toml` members·루트 `uv.lock` · `tests/unit/test_{merge,render,labels,quality,ledger,params}.py` | §2·§3.4·§3.5·§3.6·§4·§5 | A 의 자료형만 입력으로 받음(PDF 를 직접 열지 않음 — `pdf2md.text_layer_only` 재확인도 A 의 `read_pages` 를 부름) |
| **C — 파일럿 스크립트** | `scripts/pilot/pdf2md_select.py`(§5.4 — 선정 목록 생성) · 보고 = `python -m pmodel_pdf2md report`(§5.5 — 옛 `scripts/pilot/pdf2md_report.py`) · 쪽 그림 = `python -m pmodel_pdf2md show`(§5.6 — 옛 `pdf2md_render_pages.py` 대체, 2026-10-31 §14.3) · `recipes/police/pilots/pdf2md_pilot_2026-10.tsv`(생성물, 커밋) | §5.2~§5.6 | 산출물·measures·census 파일만 읽음(제품 코드 import 는 A 의 `textlayer.read_pages`·렌더 하나). B 가 끝나기 전에 select·render 는 먼저 지을 수 있음 |
| 시험(test-engineer, 분리) | `tools/pdf2md/tests/fixtures/make_pdfs.py`(순수 파이썬 생성기 — `work/pdf2md-fixture-scout/` 원형을 옮김) · `tests/fixtures/make_raw.py`(합성 raw_files) · `tests/test_*`(§10) · `packages/pmodel-testing` 의 md_docs 오라클 | §10 | 제품 코드를 고치지 않음 |

순서: A 의 `model.py` 를 먼저 확정(반나절) → A·B 동시 → B 의 `run.py` 가 A 를 붙임 → test-engineer 의 종단 시험. 줄 예산(도구 — spine 상한과 별개, 참고): A ≈ 1,600, B ≈ 1,800.

### 9.1 계약 판 2 변경 단위(D2-0223 — 판 1 의 묶음 경계 그대로)

| 묶음 | 파일 · 함수 | 바꿀 것(계약 절) |
|---|---|---|
| A | `model.py` `PageLayer` | 글자마다 pdfium 줄끝 하이픈 표시 칸(예 `hyphen: list[bool]`) — B 가 읽는 자료형이라 바꿀 때 조율자 경유(§9 경계) |
| A | `textlayer.py` `_chars` | `FPDFText_IsHyphen` 을 읽어 그 칸에 적고, 하이픈 글자 **뒤에서** 줄 번호를 올림(이미 생성 줄바꿈이 뒤따르면 한 번만). pdfium 생성 공백 글자는 지금처럼 `generated` 표시와 함께 내보냄 |
| A | `triage.py` `SPACE_GLYPH_CHARS` 곁 · `normalize_for_triage` · `_page_stats` | 정규화 표 한 곳(D2-0185 ⑧)에 줄끝 하이픈 예외 — 하이픈 표시 글자는 공백 글리프가 아니라 `-`(§3.4.2 ②). 공백 글리프 셈에서 뺌 |
| A | `triage.py` `classify` | 옛 규칙 분기를 `revive_prior_ocr_only is not None` 으로 넓힘 — `false` 는 지금 그대로(뺌), `true` 는 계산해 flag 만(판정을 `prior_ocr_only` 로 바꾸지 않음), `legacy` 를 true 에서도 채움(§3.2.4) |
| B | `merge.py` `normalize_layer` | 하이픈 표시 글자 → `-`(줄은 A 가 준 대로), pdfium 생성 공백을 버리지 않고 글자마다 가름 종류(원문 공백 / 생성 공백 / 없음 — §3.4.2 ⑤)를 기록 |
| B | `merge.py` `align` · `_compose` | 줄 안 공백 규칙(§3.4.4) — 텍스트층 바로 이웃 짝은 가름 종류로, 재추출 대상 쪽(`merge_page` 의 재추출 대상 판단)의 생성 공백 자리와 이웃 아닌 짝은 엔진 공백; 엔진이 뺀 줄끝 하이픈 되살림; `inline_spaces`·`line_ends.hyphen_breaks`·`hyphens_restored` 셈. 재추출 블록(`respaced_text`)은 그대로 — **아래 판 2 정정 행으로 바뀜**(D2-0226 ①) |
| B | `merge.py` 새 함수(예 `reclassify_band_blocks(pages) → Counter`) | 문서 단위·렌더 전 띠 바로잡기(§3.4.1) — 진단 후보 `scripts/research/2026-10-24_pdf2md_quality/hf_rule.py` 의 `band_blocks` R1 + 지킴 조건 + 옮김. 도구 상수 `BAND_FRAC`·`BAND_MIN_PAGES`·`BAND_TEXT_CHARS`(§3 표) |
| B | `run.py` `finish` · `build_measures` | 쪽 병합 뒤 띠 바로잡기 호출. measure 셋(`inline_spaces`·`parts_reclassified`·`prior_ocr_only`)과 `line_ends` 새 칸(§2.6). `file_classes.prior_ocr_only` 는 flag 수 그대로 |
| B | `checks.py` `parts_in_body_problems` · `doc_check` · `postcheck` | 사본 수 대조(§2.4.2) — 진단 후보 `rules_candidates.py` 의 `parts_in_body_problems_v2` 이식, 텍스트층(`layers`)을 넘김 |
| B | `checks.py` `_raw_chars` · `line_end_problems` · `layer_units` | 하이픈 표시 뒤 줄 바뀜·하이픈은 공백 글리프 아님(검사는 병합 함수를 부르지 않음 — D2-0196 ②), 텍스트층 다중집합에서 하이픈 표시 글자 = `-` |
| B | `params.py` · `toolspec` · `errors.py` · `meaning.py` | `CONTRACT_VERSION = 2`, `revive_prior_ocr_only` 의 doc(§2.3) → `toolspec` 으로 tool.toml `[parameters]` 다시 생성, `tier_undecided` 회복 문구 사본을 tool.toml 과 같게, 새 measure 셋의 뜻 |
| C | `scripts/pilot/pdf2md_report.py` | 보조 산출물(역할 이름 `md` 아래 — resolved_config 의 `pilot_selection.path` 가 보조 목록)을 따로 가름, §5.5 의 새 줄(줄끝·줄 안 공백, 띠 바로잡기·옮긴 제목 목록, 옛 OCR 표지의 「셈 안 함」·「이 판은 세지 않음」·「0(셈)」, 문서 단위 검사), 계약 판·엔진 판이 섞이면 알림 |
| C | `scripts/pilot/pdf2md_select.py`(`--legacy-aux`) → `recipes/police/pilots/pdf2md_pilot_legacy_2026-10.tsv` | §5.4.1 보조 목록. 본 목록 `pdf2md_pilot_2026-10.tsv` 는 바꾸지 않음 |
| 판정 셈(data-engineer) | `scripts/research/2026-10-24_pdf2md_quality/count4.py` 판 2 | 하이픈 표시를 `-` 로 읽고, 재추출 블록·재추출 대상 쪽을 갈라 셈(§10.1) — 제품 코드 import 없음 |
| 시험(test-engineer) | §10 의 판 2 행 | 음성 대조 포함. 판 1 의 S-parts·S-legacy 기대값을 판 2 로 |

**판 2 정정(2026-10-26 — 사람 결정 D2-0226 ①③ 의 실행과 D2-0234; 레코드 모양 그대로라 `contract_version` 2 유지, measure 정의가 바뀌어 `[tool] version` 0.1.0 → 0.2.0)**:

| 묶음 | 파일 · 함수 | 바꿀 것(계약 절) |
|---|---|---|
| B | `merge.py` `respaced_text` | 재추출 문자열에도 pdfium 생성 공백 자리에 공백(D2-0226 ① — §3.4.4 「재추출」) |
| B | `merge.py` `_compose` | 재추출 대상 쪽의 남긴 블록: 원문·생성 공백은 되살리고 가름 없는 자리의 엔진 공백은 지우지 않음(§3.4.4 ⓑ — D2-0234 ②); `letterspaced` = 양쪽 토막 한글 한 글자(§2.6) |
| B | `merge.py` `merge_page` · `run.py` `build_measures` | `inline_spaces`: `restored` = 엔진 원문 공백 0 이었던 자리만, 재추출로 바꾼 블록은 재추출 판단 뒤에 빼고 셈(§2.6 — D2-0234 ③) |
| B | `run.py` `finish` | 문서 단위 검사로 격리한 문서의 처리 중 셈(`stats`·`parts_reclassified`·`labels`·`column_order`·`pages_blank` 등)을 measure 에서 뺌(§2.6 머리 — D2-0234 ④) |
| B | `run.py` `_n_workers` · `_prepare_one` · `_finish_one` · 실행 문맥 기록 | 문서 단위 프로세스 풀(D2-0226 ③ — §3.3.3), 일꾼 수를 `logs/run_context.json` 에, 일꾼 안 프로그래밍 예외는 `internal_error`(§2.2.1 — D2-0234 ⑤) |
| B | `checks.py` `_layer_nonspace_str` · `parts_in_body_problems` | 텍스트층 사본 셈에서 공백 글리프를 공백으로, 사본 0 이면 상세 덧붙임(§2.4.2) |
| B | `checks.py` `approval_problems` · `params.py`(`full_run_approval` doc) | 승인 값 = 쉼표로 이은 항목, 하나라도 맞으면 통과(§2.4.1 — D2-0234 ⑥) |
| B | `tool.toml` `[tool] version` · `[measures]` 주석 · `meaning.py` | 0.2.0, `inline_spaces`·`peak_rss_mb` 뜻 사본(§2.6 — D2-0234 ⑦) |
| C | `scripts/pilot/pdf2md_report.py` | 속도 칸에 엔진 캐시 적중 표시(§5.5 「속도」) · 보조 표본 구역 제목을 본 표본과 구분하고 보조 목록 행 수와 실제 변환 수를 함께(UX M3) · 「결정성」 구역은 같은 원천·등급·입력끼리만 견줌(다른 표본끼리 견주지 않음 — UX M4) |
| 판정 셈(data-engineer) | `scripts/research/2026-10-26_pdf2md_v5_judge/count4_v2.py` | 칸 이름 「남는 것 — Q2-124」 → 재추출 대상 쪽(D2-0226 ① 적용 뒤) |
| 시험(test-engineer) | §10 S-inline·S-inline-respace·S-parallel·S-measure-scope | 아래 §10 의 정정 기대값과 음성 대조 |

src 바이트가 바뀌므로 판 1 산출물은 모두 캐시 미적중입니다(어차피 4.0.12 로 다시 돎). 엔진 결과 캐시 키는 계약 판을 넣지 않으므로(§3.3.6·S-cache) 같은 엔진 판·등급이면 GPU 를 다시 쓰지 않습니다.

---

## 10. 시험이 볼 것

모든 fixture 는 순수 파이썬 생성기로 매번 같은 바이트로 만들고(커밋하는 것은 생성기), 엔진은 `fake`(실엔진 줄만 `gpu`·`slow`). **음성 대조** = 제품 사본의 해당 부분을 일부러 깨뜨려 하위 pytest 를 띄우면 그 시험이 실패해야 함(`slow`).

| 시험 | fixture·조건 | 기대값 | 음성 대조 |
|---|---|---|---|
| S-2col | 2단 쪽 2개(단마다 문단 셋, y 를 엇갈리게) | 본문 = 왼쪽 단 셋 → 오른쪽 단 셋, 쪽마다 단 전환 1, `column_order_suspect` 없음 | 블록을 (y, x) 로 다시 정렬하는 사본 → 순서·전환 수 어긋나 실패 |
| S-2col-interleaved | 내용 스트림을 줄마다 두 단 번갈아 그린 쪽(사전 조사 ④) | fake 엔진 순서가 단별이면 본문도 단별(텍스트층 순서로 바꾸지 않음) | 블록 글자를 텍스트층 순서로 다시 쓰는 사본 → 실패 |
| S-spacing | 공백 글자 없이 위치 이동으로 띄운 한글 쪽(간격 0.1em·0.3em 두 변형) + 띄어쓰기 정상 쪽 | 소실 쪽만 `respaced`, 재추출 뒤 공백 위치 F1 ≥ 0.99(생성기 정답), 공백 아닌 글자열 = 텍스트층, 정상 쪽은 그대로 | 재추출이 공백 아닌 글자를 바꾸는 사본 → 「공백만 다름」 검사가 잡음 · respace 를 정상 쪽에도 거는 사본 → 실패 |
| S-spacing-fail | 간격이 문턱 아래라 재추출로도 못 띄우는 쪽 | page_map 의 flags `spacing_fail` | 표시를 빼는 사본 → 실패 |
| S-cid | ToUnicode 없는 Type0 글꼴 쪽 · Type3 글꼴 ToUnicode 없음 | 쪽 G → `garbled` 로 빠짐, 모든 쪽이면 파일 `ocr_only`·엔진 호출 0 | 깨짐 판정을 끈 사본 → 출력에 제어문자·쓰레기가 들어가 `no_control_chars`·기대값 실패 |
| S-spaceglyph | 낱말 사이가 U+0001 인 쪽 | 깨짐 아님(T), 출력에서 공백 | 정규화를 끈 사본 → `no_control_chars` 실패 |
| S-invisible | 보이는 본문 + 렌더 모드 3 제목 사본 | 출력에 사본 없음, `invisible_chars_removed` = 사본 글자 수 | 보이지 않는 글자를 남기는 사본 → `text_layer_only`(보이는 층만) 실패 |
| S-scan | 10쪽 중 3쪽이 그림만 | 표식 7, page_map 7, pages_excluded 3(`scan_image`), 장부 수지 | 빠진 쪽에도 표식을 넣는 사본 → `markers_match_map` 실패 |
| S-scanonly | 모든 쪽 그림만 | 레코드 `ocr_only`, md "", pages_excluded = 전 쪽, **엔진 호출 0** | 엔진을 부르는 사본 → 호출 수 단언 실패 |
| S-ocrlayer | 전면 그림 + 그 위 보이지 않는 글자(2쪽) + 보통 쪽 | O 쪽 2 빠짐(`ocr_layer`), `ocr_layer_pages = 2` | O 를 T 로 보는 사본 → 실패 |
| S-encrypt | 표준 RC4, 빈 사용자 암호 / 빈 아닌 사용자 암호 | 앞은 변환·`encrypted_standard = true`, 뒤는 `encrypted`·`password` | 암호 검사를 뺀 사본 → 뒤 사례 사유 어긋남 |
| S-drm | `/Encrypt` `/Filter /HLSW:TYP6` | `encrypted`·`drm:HLSW:TYP6`, 엔진 호출 0 | — |
| S-zeropages | `/Count 0` 문서를 다른 fixture 와 **여러 순서로** 처리 · 0 바이트 · HTML 을 `.pdf` 로 | 사유가 순서와 무관하게 `zero_pages` · `empty_file` · `not_pdf`(사전 조사 ②) | pdfium 오류 코드로 사유를 적는 사본 → 순서 바꾼 실행에서 사유가 갈려 실패 |
| S-parts | 머리말(학술지명)·꼬리말·`- 217 -` 쪽 번호·각주, 문장이 쪽 경계에서 끊김(판 2 에서도 그대로 통과해야 함) | 쪽 부속에 역할별로, 본문에 그 글 없음, label `217`(3쪽 이상 같은 차이), 이어지는 문단은 표식이 빈 줄 없이 붙음 | 부속을 본문에 끼우는 사본 → `no_parts_in_body` 실패 |
| S-lineends | 양쪽 정렬 여러 줄 문단(fake 엔진이 줄끝에 공백을 끼움) + 다음 줄 머리에 텍스트층 공백이 있는 줄(「공범이」/「 있게」·「다.」/「 -비오는」) + 칸 안에서 줄이 바뀌는 표(「확인에⏎필요한」) | 텍스트층에 공백이 없던 줄 경계는 공백 없음, 있던 경계(앞 줄 끝 또는 다음 줄 머리)는 공백 하나(「공범이 있게」·「다. -비오는」), `line_ends` = 생성기의 줄 경계 위치 — **표 칸 안 줄 바뀜도 기록**(칸 글 「확인에필요한」의 「에」 뒤 자리)(D2-0196 ①③) | 엔진 공백을 남기는 사본·다음 줄 머리 공백을 버리는 사본 → `line_end_spaces` 실패(검사는 원시 텍스트층으로 독립 판정 — 병합 함수를 깨도 검사가 같이 깨지지 않음) |
| S-strip | 사용자 정의 영역 조각이 있는 쪽(fake 가 `▣OCR▣` 로 채움) | 출력에 `▣OCR▣` 없음, `chars_stripped.total = 5`, flag `text_stripped` | 걷어냄을 끈 사본 → `text_layer_only` 실패 |
| S-engine-fault | fake 고장 손잡이 hang·crash·range | hang: 시간 상한 → 재시도 → `conversion_timeout`; range: 그 30쪽만 `engine_failed`, 나머지 남음; crash 한 번 뒤 성공: `retry_ok` | 재시도를 뺀 사본 → `retry_ok` 기대 실패 |
| S-cache | 같은 입력 두 번 | 두 번째 엔진 호출 0·같은 content_id; 등급을 바꾸면 미적중; 병합 규칙 판(도구 상수)만 바꾸면 적중 | 키에 contract_version 을 넣은 사본 → 「규칙만 바꾸면 적중」 실패 |
| S-sample | `--sample files:2`·`--limit 1` | sha256(경로) 앞 2개 / id 앞 1개, `status.sample.json`, 이 산출물을 입력으로 받는 전체 실행은 `input_is_sample` | — |
| S-norows | route 가 모두 null 인 raw_files | precheck 끝 코드 2·`no_rows_selected`·문구에 「경로 배정」 | — |
| S-version | 엔진 파이썬 자리에 설치 판과 다른 판을 답하는 가짜 스크립트(합성 조건 — 예: 4.0.11 로 답함 + `engine_version=4.0.12`, 또는 docvortex 를 0.5.12 로 답함 — lock 은 0.5.16) | `engine_version_mismatch`·실행 안 함 | 대조를 끈 사본 → 실패 |
| S-offline | 망 장치가 보이는 이름공간 흉내(점검 함수에 가짜 `/sys/class/net`) | `engine_network_open` | — |
| S-legacy | 쪽마다 30~199자인 10쪽 문서(옛 규칙엔 스캔, 새 규칙엔 text) | `false` → `ocr_only` + `prior_ocr_only`, measure `prior_ocr_only` = {computed true, mode exclude, flagged 1, excluded 1, revived 0, also_new_rule 0}; **`true` → 변환·exclude_reason null + flag `prior_ocr_only`, {computed true, mode revive, flagged 1, excluded 0, revived 1, also_new_rule 0}**; null → 변환·flag 없음, {computed false, 나머지 null}(계약 판 2) | `true` 에서 옛 규칙을 건너뛰는 사본(판 1) → flagged 기대 실패 · `true` 에서 빼는 사본 → exclude_reason 기대 실패 · null 을 0 으로 적는 사본 → 실패 |
| S-legacy-flag | 옛 규칙에도 새 규칙(스캔본)에도 걸리는 문서 | `false`·`true` 모두 exclude_reason `ocr_only`(file_class scan_only) + flag `prior_ocr_only` 둘 다(D2-0190 ③), `also_new_rule = 1` | 이미 빠진 파일에 표시를 건너뛰는 사본 → 실패 |
| S-approval-cap | 승인 없이 `--sample files:<파일럿 수 + 1>`·`fraction:1`·큰 `--limit` / `sample_cap` null 원천의 표본 실행 / 표본이 아닌 실행에 config_local 판 덮기 | 셋 다 거부(`full_run_not_approved` · `full_run_not_approved` · `engine_version_mismatch`), 파일럿 수 이하는 통과 | 상한을 끈 사본 → 실패 |
| S-hangul | 한국어 방식인데 문장부호·숫자만 남은 문서 | 파일 `hangul_missing` → `ocr_only` | — |
| S-nfd | 텍스트층이 NFD 한글 | 출력 NFC | — |
| S-portable | 서로 다른 절대경로 두 임시 저장소 | 같은 content_id, 산출물에 절대경로 없음 | 경로를 적는 사본 → `no_absolute_paths` 실패 |
| S-determinism | fake 엔진으로 두 번 | 같은 content_id(렌더 결정성) | 시각을 쓰는 사본 → 실패 |
| S-parallel(판 2 정정 — D2-0226 ③) | 같은 입력을 `PMODEL_PDF2MD_WORKERS=1`·`4` 로(`tests/test_pdf2md_parallel.py`) | 같은 content_id·같은 레코드 순서, 일꾼 수 상한 64, 실제 일꾼 수가 `logs/run_context.json` 에 있음, 풀이 깨지면 그 청크를 순서대로 다시 돌아 같은 결과, 일꾼 안의 프로그래밍 예외는 실행 실패 `internal_error`(실패 레코드가 아님) | 결과를 끝난 순서로 모으는 사본 → 실패 · 일꾼 예외를 `extract_failed` 레코드로 바꾸는 사본 → 실패 |
| S-measure-scope(판 2 정정 — D2-0234 ④) | 문서 둘 중 하나가 문서 단위 검사로 격리되는 꼴(S-parts-repeat ⓑ 의 섞임 사본 등) | measure `parts`·`inline_spaces`·`line_ends`·`parts_reclassified`·`ledger.pages_blank` = 남은 레코드에서 다시 센 값, 격리 수는 `doc_check_failures` 에만 | 격리 문서의 처리 중 셈을 남기는 사본 → `parts` 가 레코드 합과 달라 실패 |
| S-pilot-mode | 합성 원천 행(source_entry 꼴) + 선정 목록 3행(하나는 sha256 을 틀리게) | 목록 sha256·행 sha256 대조로 `pilot_selection_invalid`; 바르게 고치면 변환되고 산출물이 표본 표시·parents 비고·`source_inventory.sidecars` 에 목록 sha256·`source_id` = `raw:<경로>` | sample 없이 돌리는 사본 → `pilot_requires_sample` 기대 실패 · `raw` 와 함께 주면 `param_not_applicable` |
| S-pilot-select | census·s07 의 작은 합성 꼴 | 층 몫·경로 sha256 순·중복 첫 파일만, 두 번 생성 바이트 같음 | — |
| S-hyphen(판 2) | 줄끝 하이픈으로 낱말을 나눈 2줄 문단 둘(「condi-」/「tions」, 「empathy-」/「focused」 — pdfium 이 하이픈 표시·U+0002 로 내는 꼴, fake 엔진은 하이픈을 빼고 이어 붙임) + 낱말 사이에 U+0002 공백 글리프를 쓴 쪽(하이픈 표시 없음 — census §5). 생성기가 pdfium 의 하이픈 표시를 만들지 못하면 실데이터 1편(KCI 10872722 쪽 2)으로 `slow`·corpus 필요 시험 | 하이픈 쪽: 출력 「condi-tions」·「empathy-focused」, `line_ends` 에 각 `-` 바로 뒤, 하이픈 뒤 공백 없음, `hyphens_restored = 2`·`hyphen_breaks = 2`, `line_end_spaces`·`text_layer_only` 통과. 공백 글리프 쪽: 공백 그대로, `hyphen_breaks = 0` | 하이픈 표시를 공백 글리프로 다루는 사본(판 1) → `line_ends`·하이픈 기대 실패 · 표시 대신 글자값 U+0002 로 가르는 사본 → 공백 글리프 쪽이 하이픈이 되어 실패 |
| S-inline(판 2) | 띄어쓰기 정상 쪽(재추출 대상 아님)의 한 줄 안에 ⓐ 원문 공백 글자 ⓑ 공백 글자 없이 0.3em 띄운 자리(pdfium 생성 공백) ⓒ 붙은 숫자 「0.18」 — fake 엔진이 ⓐ 는 이미 띄우고 ⓑ 는 붙이고 ⓒ 를 「0 . 1 8」로 띄움 | 출력 ⓐⓑ 공백 하나, ⓒ 「0.18」, `inline_spaces` = {from_raw 1, from_generated 1, restored 1, engine_removed 3} — `restored` 는 엔진이 붙인 ⓑ 만(엔진이 이미 띄운 ⓐ 는 들지 않음, D2-0234 ③) | 줄 안에서 엔진 공백을 그대로 두는 사본(판 1) → 실패 · 생성 공백을 버리는 사본 → ⓑ 실패 · `restored` 를 `from_raw + from_generated` 로 세는 사본 → 실패 |
| S-inline-respace(판 2 — 2026-10-26 정정) | 재추출 대상 쪽(S-spacing 의 소실 쪽 꼴)에서 pdfium 생성 공백은 있으나 재추출 문턱(0.15em)에 걸리지 않는 자리 + 「공백만 다름」 검사로 재추출하지 못하고 남긴 블록(그 블록에 텍스트층 가름이 없는데 엔진이 띄운 자리 하나) | **재추출 블록도 생성 공백 자리에 공백**(D2-0226 ① — 재추출 문자열 = 원문 공백·생성 공백·간격 > 0.15), 남긴 블록은 원문 공백 및 생성 공백 자리를 되살리고 **가름 없는 자리의 엔진 공백은 그대로 둠**(D2-0223 ② — D2-0234 ②), `inline_spaces.from_generated ≥ 1`(남긴 블록 몫만 — 재추출 블록은 세지 않음) | 재추출 블록에서 생성 공백을 버리는 사본(판 2 첫 구현) → 실패 — 종단 시험의 합성 PDF 생성기로는 0.15em 미만의 생성 공백을 만들 수 없어, 이 자리는 단위 시험 `tests/unit/test_merge.py::test_respaced_text_treats_generated_space_as_space`(합성 글자 목록)가 지킴 · 남긴 블록에서 생성 공백을 버리는 사본 → 실패 · 남긴 블록에서 가름 없는 자리의 엔진 공백을 지우는 사본 → 실패 |
| S-letterspaced(판 2) | 원문 공백으로 한 글자씩 벌린 「구 분」「항 목」 — fake 엔진은 「구분」「항목」으로 붙임 | 출력 「구 분」「항 목」, `inline_spaces.letterspaced = 2` | 한 글자 토막에 엔진 판단을 두는 사본 → 실패 |
| S-band(판 2) | 5쪽 문서: 쪽 1·2·4·5 위 띠의 머리말 「학술지명 제3권 제1호」(fake 엔진 `header`)·아래 띠의 쪽 번호 「- 11 -」「- 12 -」「- 14 -」「- 15 -」(fake `page_number` — 물리 쪽 − 값 = −10 으로 같음), 쪽 3 은 같은 자리의 「학술지명 제3권 제2호」(숫자만 다름)를 `text` 로, 「- 13 -」를 `text` 로 줌 + 쪽 3 띠 밖(본문 가운데)에 머리말과 같은 글 블록 | 쪽 3 의 띠 안 두 블록이 `page_parts`(`header`·`page_number`)로 옮겨지고 본문·`blocks[]` 에 없음, 띠 밖 같은 글은 본문에 남음, `parts_reclassified.blocks = 2`, `text_layer_only`·`no_parts_in_body` 통과, 쪽 3 에 label 이 생김 | 옮기지 않는 사본 → 기대값 실패 · 지우는 사본 → page_parts 글 기대 실패 |
| S-band-guard(판 2) | 장 첫 쪽 위 띠의 제목 「제2장 수사」(fake `paragraph_title`)와 다음 3쪽의 머리말 「제2장 수사」(`header`) · 숫자만인 본문 블록 「02」(아래 띠)와 다른 쪽 쪽 번호 「03」「04」(`page_number`) | 첫 쪽 제목은 본문에 남음(`kept_first_heading = 1`), 「02」는 쪽 번호와 견주지 않아 남음 | 지킴 조건을 뺀 사본 → 제목이 옮겨져 실패 · 숫자만인 글도 접어 견주는 사본 → 실패 |
| S-parts-repeat(판 2) | ⓐ 머리말과 같은 글이 그 쪽에 실제로 두 번 인쇄된 쪽(위 띠 머리말 + 본문 제목 — 판 1 이 격리한 KCI 10828343 쪽 39 꼴) ⓑ 텍스트층에 한 번뿐인 머리말 | ⓐ 격리 없음(텍스트층 사본 2 = 출력 사본 2) · ⓑ 정상 병합은 통과 | ⓑ 에서 병합이 머리말 블록을 쪽 부속과 본문 **둘 다**에 넣는 사본 → `doc_check:pdf2md.no_parts_in_body` 로 격리(진짜 섞임은 여전히 잡힘) · ⓐ 에 판 1 의 글 일치 판정 사본 → 격리되어 실패 |
| S-report-legacy(판 2) | 보고 스크립트에 합성 산출물 셋 — measure `prior_ocr_only` 가 computed false / measure 없음(판 1) / computed true·flagged 0 | 「셈 안 함」·「이 판은 세지 않음」·「0(셈)」 세 문구가 갈림 | 셋을 같은 「0」으로 적는 사본 → 실패 |
| S-aux-select(판 2) | 정답지 꼴 합성 13행(조건에 드는 11, 본 목록에 있는 1, 조건 밖 1) | 조건에 드는 것 가운데 본 목록 경로를 뺀 sha 순 앞 10행, 두 번 생성 바이트 같음, 본 목록 파일은 바뀌지 않음 | — |
| S-imports | 정적 | mineru·docvortex·vllm·torch import 는 `engine/worker.py` 에만 | — |
| S-census(slow, corpus 필요 — 없으면 이유를 적고 건너뜀) | census 교차 표본 목록 `xeng_sample_paths.txt` 의 파일 | 파일 판정이 `census_files.jsonl` 과 ≥ 98% 일치, 어긋남 전부 목록(쪽 판정 차이 포함) — census 는 기준이지 입력이 아님. 계약 판 2: 줄끝 하이픈 표시 글자를 census 는 공백으로, 이 도구는 `-` 로 셈 — 어긋남 목록에 이 까닭이 따로 보이게 | — |
| S-legacy-census(slow, corpus 필요) | KCI 표본(`prior_fix = ocr` 층과 아닌 층) | 옛 규칙 재현 일치율 ≥ 98%(이 문서가 일치 기준의 한 곳 — 다른 문서는 여기를 가리킴; 원천 기준선의 실측은 `work/research/2026-10-23_pdf2md_baseline/` 직접 확인), 어긋남 목록 | — |
| S-engine(gpu·slow) | 실엔진 = 설치 판(2026-10-24 부터 4.0.12 — config 값과 같아 판을 따로 주지 않음), flash 1회·standard 1회, 합성 text 2단 PDF 1개 + 표·수식 든 쪽 | `page_idx` = 원본 쪽, `text_layer_only` 통과, 본문 블록 글자 ≥ 99% 배정, 블록 type 이 §3.4.1 표 안, `engine_versions` 기록, 네트워크 없는 이름공간에서 돎 | — |

---

### 10.1 품질 4건의 수락 기준(구현 완료 판정 — 사람 결정 D2-0216 ③, D2-0223 ⑧)

판정 셈 = data-engineer 의 독립 셈 `scripts/research/2026-10-24_pdf2md_quality/count4.py`(제품 코드 import 없음)를 판 2 규칙에 맞춘 판(줄끝 하이픈 표시를 `-` 로 읽고, 재추출 블록·재추출 대상 쪽을 따로 셈 — 2026-10-26 판 `scripts/research/2026-10-26_pdf2md_v5_judge/count4_v2.py`, 결과 `work/research/2026-10-26_pdf2md_v5_judge/REPORT.md`·`count4_v2.json`; 재료는 `work/`(git 제외)라 저장소를 받은 사람은 그 기계의 산출물로 다시 셈)으로, **계약 판 2·4.0.12·표준 등급의 본 파일럿 산출물(§5.4)** 에서 잽니다. 아래 기준선 수(㉠ 2026-10-24 count4 판 1 — 4.0.11 표준 등급 v4 산출물, `work/research/2026-10-24_pdf2md_quality/count4.json`·`count4_cases.tsv`)는 비교용입니다. 4.0.12 는 엔진의 공백 처리가 바뀌어 기준선 자체가 달라질 수 있으므로 기준은 「0」과 「남는 몫의 정의」로 적습니다. 사람 결정 D2-0216 ③ 의 「붙은 낱말 75곳」「매뉴얼 머리말·꼬리말 16곳」은 이전 보고 표의 **표시 줄 수**(문서당 3건으로 자른 사례 줄)였고 셈이 아닙니다 — 그 낱말 셈은 거짓 양성이 많아(㉡ `s08_reconcile.json`: KCI 123건 중 113건) 이 표의 셈(count4)으로 바꿨습니다. 사람에게는 「이전 75곳·16곳 → 새 기준 셈 아래 수」로 함께 보고합니다.

「남는 몫」 칸의 2차 판정 값(㉡ `work/research/2026-10-26_pdf2md_v5_judge/count4_v2.json` — 4.0.12·표준 등급·계약 판 2, 산출물 KCI `735a97a19b91`·매뉴얼 `96263a797f99`·경찰학 교재 `6ce2e82f681a`·수사 교재 `5b5073df1a66`, 보조 표본은 같은 폴더 `REPORT.md` §4)은 판 2 정정(D2-0234 — 재추출 블록의 생성 공백) **전** 코드의 값입니다. 「재판정 뒤 확정」으로 적은 칸은 정정 뒤 재렌더·재판정 값으로 바꿉니다.

| 건 | 기준 | 기준선(4.0.11) | 남는 몫(기준 셈 밖) — 2차 판정 값(2026-10-26, 4.0.12 판 2) |
|---|---|---|---|
| ① 붙은 낱말 — 줄끝 계열 | 0 | KCI 229(가름이 U+0002 인 자리 219 + 줄 안 가름이 있는 눈의 줄 바뀜 10)·매뉴얼 19·교재 0 | 대상 밖 0·0·0·0(통과). 재추출 대상 쪽의 pdfium 생성 공백 자리 KCI 7(원인 모두 「줄바꿈 글자 없이 눈으로만 바뀐 줄 + 생성 공백」 — 재추출 블록) — **재판정 뒤 확정**(2차 판정 값 7; D2-0226 ① 을 재추출 블록에 적용하면 0 이 기대) |
| ① — 공백 계열 | 재추출 대상이 아닌 쪽에서 0 — 단 글꼴이 깨진 글자(CJK 확장 A·사용자 영역 글리프만으로 된 이음매)는 셈 밖(D2-0233); 「깨진 글꼴 문서의 부수·기호 칸」과 「엔진 판단 경우」도 셈 밖(D2-0235 ① — Q2-127 닫음) | KCI 689·매뉴얼 104·경찰대학 교재 2(표 칸) | **대상 밖 KCI 1·매뉴얼 1·교재 0·0 — 미달 2곳, 사람 안건 Q2-127**: KCI ARTI_7615584 쪽 5 표 칸(엔진이 낸 표 HTML 이 이미 붙였고 글자 상자 간격 −0.98em — 텍스트층 짝이 비인접이라 §3.4.4 ⓐ 엔진 판단 경우, 제품은 고치지 않음)·매뉴얼 manual1262 쪽 243(U+2B75·U+2EE0 사이 — 같은 깨진 글꼴 문서인데 D2-0233 글자 범위 밖). 재추출 대상 쪽: KCI 617(기준선 621; 611 = 생성 공백 자리를 붙임, 6 = 그 밖)·매뉴얼 11(기준선 2; +9 는 격리가 풀린 manual1132)·교재 0·0 — **재판정 뒤 확정**(2차 판정 값 617; D2-0226 ① 적용으로 줄 것) |
| ① — 반대 방향(텍스트층에 가름이 없는데 공백) | 재추출 대상 쪽 밖에서 0 | KCI 276·매뉴얼 78 | 대상 밖 0·0·0·0(통과). 재추출 대상 쪽 KCI 152(전부 재추출 블록의 0.15em 규칙과 일치)·그 밖 0 — 대상 쪽은 셈에서 뺌(재추출 블록은 D2-0024 ① 의 몫, 남긴 블록의 가름 없는 자리는 엔진 판단 — §3.4.4 ⓑ). 텍스트층에서 바로 이웃이 아닌 짝(엔진 판단)은 `inline_spaces.engine_judged` 로 봄 |
| ① — 한 글자씩 벌린 조판 | 기준 셈 밖 — 수만 보고 | KCI 10·매뉴얼 113(엔진이 붙인 자리) | md 가 붙인 수(기준선과 같은 뜻) KCI 5·매뉴얼 0·교재 0·0 — 판 2 는 텍스트층대로 띄움, 재결합은 prep(§8.1). 보고는 이 수와 measure `letterspaced`(**띄운** 수 — 다른 양)를 따로 적음; 매뉴얼·교재 measure 는 2차 판정 때 옛 정의 값이었으므로 보고 전에 새 도구 판의 값을 다시 읽음(§2.6 머리) |
| ② 본문에 남은 머리말·꼬리말 | 진단 규칙 R1 대상 0 | KCI 7(4편)·매뉴얼 38(1편)·수사 교재 1(1편) | 대상 0·0·0·0(통과). 지킴 조건(문서에서 처음 나온 쪽의 제목)에 걸린 블록 1(매뉴얼 — `parts_reclassified.kept_first_heading` 1 과 같음, 기준선 1). 옮긴 블록 KCI 9(4편)·매뉴얼 53(2편) — 보고의 옮긴 제목 목록을 사람이 봄 |
| ③ 정상인데 격리 | 3편(KCI 10828343·527460, 매뉴얼 manual1132) 격리 해제, `doc_check_failures` 의 `no_parts_in_body` 0 | 3편 | 3/3 해제, `doc_check_failures` 비어 있음(통과) — 진짜 섞임은 S-parts-repeat 음성 대조가 여전히 잡아야 함 |
| ④ 되살린 수 | measure `pdf2md.prior_ocr_only` 가 모든 산출물에 있음(kci 밖 run 은 `computed = false`), 보조 표본(§5.4.1) 산출물에서 `flagged > 0` ∧ `revived > 0` | 본 표본 기대 0(정답지), 판 1 은 measure 없음 | 본 표본 넷 모두 measure 있음. 보조 표본(목록 sha256 `43d40e72…`) flagged 10·revived 10·excluded 0·also_new_rule 0, 정답지와 10/10 일치(통과) |

넷이 맞고 §10 의 판 2 시험(음성 대조 포함)이 통과하면 조율자가 사람에게 보고하고, 사람이 전체 변환을 승인합니다(§0 9·10).

---

## 11. 설계 범위 안의 결정 (장부 D2-0174·D2-0176 — 번호는 장부 행과 같음)

**D2-0174**: ① PDF 바이트를 여는 판정의 자리 = pdf2md(§1.1) ② 보통 방식의 입력 의존은 설계대로 — 과도 모드 없음(§1.2) ③ MinerU 호출 규약(§3.3.1·§3.3.2) ④ 판 대조와 지금 판(4.0.11)의 실엔진 smoke(§6.2) ⑤ 배포 PDF 라이브러리 = pypdfium2 하나, 엔진 의존 경계(§3.3.5·§6.4) ⑥ md_docs 는 hwp2md 정의에 맞추고 §7 제안 ⑦ 병합 세부(§3.4·§3.5) ⑧ 실패 격리·재시도·시간 상한·엔진 캐시 키(§3.3.4·§3.3.6) ⑨ `determinism = "nondeterministic"`·`seeded = true` — standard 결정성 근거가 아직 없음(렌더는 결정적 — S-determinism; 재는 법 §6.1), flash 로 정해지고 같으면 다음 계약 판에서 deterministic 으로 ⑩ GPU 전용(D2-0171) 기본 구성(§3.3.3) ⑪ KCI·DOAJ 원천 행 등록안(권리 확정 D2-0198 ⑤) ⑫ 표집 = 경로 sha256 순, 교재 = 두 원천 하나씩(§5.2) — [이번 회차 파일럿은 층별 고정 선정 목록으로 대체 → D2-0176 ③·D2-0185 ⑥, 경로 sha256 순은 보통 방식 `--sample` 과 층 안의 순서로 남음] ⑬ config 새 키 `convert.spacing_word_len`(D2-0198 ④ 유지) ⑭ 구현 단위·시험표(§9·§10).

**D2-0178**: md_docs 제안 채택(§7). **D2-0183**: 구현 모호점 정리 ①~㉓(판 1.3). **D2-0185**: 감사 PD21~PD40 정리·사람 지시 기록(판 1.4 — ① 사전 파일럿 4.0.11 ② 전체 실행 승인 ③ 파일럿 방식 입력 선택화 ④ 실패 레코드 한 규칙 ⑤ 오류 4 ⑥ 스캔 절반 이상 한 뜻 ⑦ 두 번 실행·층 가중 외삽 ⑧ 공백 글리프 표 자리 ⑨ 일치 기준 한 곳 ⑩ prep 안건 ⑪ 낡은 사본). **D2-0180**: 원천 기준선 보정 ①~⑧(§2.2.1·§3.1·§3.2.2·§3.4.2·§3.4.4·§5.5).

**D2-0223**(계약 판 2 — 사람 결정 D2-0216 ③ 의 품질 4건): ① 줄끝 하이픈 = pdfium 하이픈 표시로 가름, 하이픈 `-` 을 남기고 그 뒤를 줄끝으로·엔진이 뺀 하이픈은 되살림(§3.4.2 ②·§3.4.4) ② 줄 안 공백은 텍스트층(원문 공백 + pdfium 생성 공백)을 따름 — 재추출 대상 쪽의 생성 공백만 Q2-124 으로 남김(→ 사람 결정 D2-0226 ① 로 닫힘, 아래), 한 글자씩 벌린 조판은 예외 없이 텍스트층대로(§3.4.4) ③ 띠 안 본문 블록 바로잡기 + 지킴 조건(§3.4.1, 도구 상수 §3) ④ `no_parts_in_body` = 텍스트층 사본 수 대조(§2.4.2) ⑤ 옛 OCR 표지를 되살림에서도 계산·표시, measure `prior_ocr_only`, 보조 선정 목록(§3.2.4·§5.4.1) ⑥ 줄 안 공백은 산출물 전수 검사로 두지 않고 시험·수락 셈으로 ⑦ 4.0.12 재고정 문구(§0·§5.2·§5.5·§6.2·§10) ⑧ 수락 기준(§10.1). 넣지 않은 것: 입출력 꼴 통일 제안(md_docs 를 공용 문서 꼴로 — 설계 `architecture.md` 의 「바꿀 도구」, Q2-123 ④)은 이 판에 넣지 않음 — 그 뒤 사람 결정 D2-0225 로 정해졌고 다음 계약 판에서 반영.

**D2-0226**(사람): ① 재추출 대상 쪽에서도 pdfium 생성 공백을 원래 공백으로 침 — Q2-124 닫음(§3.4.4) ② docvortex 0.5.16 공급망 예외·0.5.12 라이선스 원문 사본 보관(§6.2·§6.3) ③ 문서 단위 병렬(§3.3.3). **D2-0233**(사람): ① 공백 기준에서 깨진 글자 이음매는 셈 밖(§10.1) — 같은 결정의 「표 칸 1곳은 제품 결함으로 고침」은 2차 판정(엔진 판단 경우)으로 고치지 않음, 남은 2곳은 Q2-127.

**D2-0234**(판 2 정정 — 사람 결정 D2-0223 ②·D2-0226 ①③ 을 끝까지 적용하는 설계 범위 결정): ① 재추출 문자열에도 생성 공백(§3.4.4 「재추출」) ② 재추출 대상 쪽 남긴 블록의 가름 없는 자리 엔진 공백은 지우지 않음(§3.4.4 ⓑ) ③ `inline_spaces` 정의 — `restored`·`engine_judged`·재추출 블록 셈 밖(§2.6) ④ measure 셈 범위 = 레코드에 남은 결과만(§2.6 머리) ⑤ 문서 단위 병렬 기재·일꾼 수 기록·일꾼 예외는 `internal_error`·`peak_rss_mb` 의 뜻(§2.2.1·§2.3·§2.5·§2.6·§3.3.3·§6.1) ⑥ 승인 값 = 원천마다 한 항목을 쉼표로(§0 10·§2.3·§2.4.1) ⑦ measure 정의를 바꾸면 `[tool] version` 을 올리고 같은 content_id 산출물을 다시 쓰지 않음(§2.6 머리) ⑧ (사람 결정 2026-10-27) v6 없이 v5 유지 — 코드 동작은 그대로(도구 판 0.2.0), 설명 문구만 하나로(`peak_rss_mb` — §2.6·§3.3.3), 코드를 바꿔야 풀리는 것은 §14.2. 레코드 모양은 그대로라 `contract_version` 2 유지.

**D2-0176**: 이번 회차 파일럿의 입력 길 — 파일럿 입력 방식(§5.3)·선정 목록(§5.4)·보고(§5.5)·쪽 그림 렌더(§5.6)·판과 등급을 `config.local.yaml` 로 주는 법(§5.2).

---

## 12. 선행 연구 비교

(출처는 이 저장소의 조사 문서만 — 수치는 그 문서를 직접 확인.)

- **문서 변환 도구 비교**(Docling·Marker·PyMuPDF4LLM·pdfplumber/pdfminer·MinerU): `docs/research/2026-10-23_mineru-optimization.md` §9 — 공개 비교(olmOCR-Bench·OmniDocBench)는 영어·중국어 중심이고 OCR 을 포함합니다. **텍스트층 한국어 PDF 에서 같은 조건으로 비교한 공개 자료는 찾지 못했고**(같은 문서), 이 도구의 파일럿이 첫 측정입니다.
- **변환 전 텍스트층 판정**: FinePDFs(사람 라벨로 학습한 분류기, 문서 단위 경로 선택 — OCR 을 하는 설계)·MinerU 자체 판정(최대 10쪽 표본, 문서 단위) — 같은 문서 §7. 이 도구는 **쪽 단위**로 판정하고 OCR 로 넘기지 않습니다(D2-0022). 우리 기준에 없던 두 신호(ToUnicode 없는 글꼴, 투명 글자층)를 쪽 지표에 넣었습니다(census §2).
- **우리와 다른 점(논문에서 밝힐 것)**: ① 엔진은 쪽 구성만 쓰고 글자는 텍스트층에서만 — 「텍스트층에 없는 글자 0」을 산출물마다 검사로 보장(§3.4.3), ② 쪽 경계·쪽 부속·줄끝 위치를 지워지지 않게 남김(v1 은 쪽 표식 0 — `work/research/2026-10-23_v1_pdf_conversion/REPORT.md` §0), ③ 쪽 판정 규칙을 전수 실측(`work/research/2026-10-23_pdf_census/REPORT.md`)으로 정하고 그 결과를 도구 수락 시험의 기준으로 씀.

---

## 13. v1 에서 가져온 것 / 버린 것 (D2-0054 — v1 조사 REPORT 를 통해 읽음)

| 가져온 것 | 버린 것 |
|---|---|
| 판정 순수 함수(`precheck_bytes`·`char_defects`·`shifted_ascii`·`spacing_loss`·`column_switches`·`marker_inside_sentence`·`not_in_text_layer`·`page_marker_check`·`output_ratio_outlier` — `scripts/research/2026-10-23_v1_pdf_conversion/pdf2md_postcheck_rules.py`) | (y, x) 블록 재정렬(오류 2위) |
| middle JSON 을 정본으로 두고 쪽별로 다시 렌더(policecorpus `--rerender` 방식) | MinerU Markdown 을 그대로 쓰기(쪽 경계 지움) |
| 프로세스당 스레드 상한(v1 805 스레드 사고) | `auto` OCR 방식(txt 강제 안 함) |
| 파일 단위 격리 + 쪽 비례 시간 상한 + 실패 원문 앞뒤 보존 | 도구 내부 고정 상한 3,600 초(정상 큰 파일을 죽임 — 쪽 비례로) |
| 판·가중치 고정 기록 | 가중치 자동 내려받기·리비전 미기록 |
| — | 버린 블록 되살리기(머리말이 문장 사이에 끼임 3만 곳), 각주 기본 삭제(인용 근거 소실), 줄끝 일괄 무공백 이음 |

---

## 14. 사람 몫 — 판 1 몫은 모두 정해짐(사람 결정 D2-0198, 2026-10-23), 판 2 몫 Q2-124 는 사람 결정 D2-0226 ① 로 닫힘, 남은 것은 §14.1, 이 판에서 고치지 않기로 한 것은 §14.2

| 번호 | 무엇 | 결정 |
|---|---|---|
| Q2-112 | 학술 논문 원문(KCI·DOAJ)의 권리 | 과제 안 학습 허용·재배포 금지(D2-0198 ⑤ — sources.toml kci·doaj `pending_human_decision = false`) |
| Q2-113 | 띄어쓰기 소실 쪽 기준(어절 평균 4.5) | 유지 — 줄 경계 공백 수정 뒤 파일럿으로 재확인(D2-0198 ④) |
| Q2-115 | 벡터만 쪽 기준(선·곡선 조각 15,000) | 유지 — 수정 뒤 파일럿으로 재확인(D2-0198 ④) |
| Q2-118 | 옛 선별의 스캔 판정 논문 중 글자층이 멀쩡한 것 | 되살림(D2-0198 ③) |
| Q2-124 | 띄어쓰기를 다시 넣는 쪽(띄어쓰기가 사라졌다고 판정한 쪽)에서도 PDF 를 읽는 라이브러리가 넣은 공백을 원래 공백으로 칠지(4.0.11 표본 9쪽 630곳, 거의 참고문헌) | **원래 공백으로 침**(사람 결정 D2-0226 ①, 2026-10-24 — 추천대로; 기준값 0.15배·어절 평균 4.5·실패 쪽 학습 제외는 그대로, 학습에서 빠지는 쪽 수의 변화를 확인 파일럿에서 보고 — §5.5). 계약 반영 §3.4.4(D2-0234 ①②) |

함께 정해진 것: 변환 등급 = standard(D2-0198 ②, config `convert.pdf_tier`), 줄 경계 공백 결함 수정 회차 한 번 더(①), 전체 변환은 ① 수정과 4.0.12 재확인 파일럿을 본 뒤에만 승인(⑥). 판 2 뒤: docvortex 0.5.16 예외·문서 단위 병렬(D2-0226 ②③), ① 공백 기준에서 깨진 글자 이음매는 셈 밖(D2-0233).

### 14.1 열린 사람 몫 — 판 2 2차 판정 뒤

| 번호 | 무엇 | 추천 |
|---|---|---|
| Q2-127 | 품질 ① 공백 기준(「재추출 대상이 아닌 쪽에서 붙은 낱말 0」)에 남은 2곳을 어떻게 셀지 — KCI 논문 한 편의 표 칸(변환 엔진이 표를 낼 때 이미 붙였고, 원문 글자 상자도 겹쳐 있어 엔진 판단으로 둔 자리)과 경찰 매뉴얼 한 편의 깨진 글꼴 기호 두 글자 사이(D2-0233 이 셈 밖으로 둔 글자 범위에서 조금 빗나감). 정본 `docs/decisions/open.md` | **셈 밖 범위를 넓힘** — 「깨진 글꼴 문서의 부수·기호 칸」(CJK 부수·기호·화살표·기술 기호 글자)과 「엔진 판단 경우」(텍스트층에서 바로 이웃이 아닌 짝)까지. 둘 다 원문 글자 상태 때문이고 제품 판단과 맞아 제품은 고치지 않음. 대안: 「0」 유지(미달 2곳을 그대로 보고) · 「3곳 이하 + 사람 검토」 |

### 14.2 알려진 한계 — 도구 판 0.4.0(동결 v7, D2-0242) · 0.3.0(v6) 이전 0.2.0(동결 v5) 한계 중 표지·제목 줄끝 거짓 실패는 v6 에서 고침. v7 은 줄끝 검사 실패가 드물면 실행을 멈추지 않음

2차 감사 재확인(`docs/reviews/2026-10-27_h2_contract-audit2.md` — 저장소 밖, 이 기계만)에서 나온 것 가운데 **코드를 바꿔야 풀리는 것은 이 판에서 고치지 않고** 사실만 적습니다(고치면 동결 v5 가 깨지고 표본을 다시 돌려야 함). 사람에게 전체 변환 승인을 요청할 때 이 표를 함께 올립니다. 「다음 판」 칸은 다음 도구 판을 열 때의 후보일 뿐 정해진 일이 아닙니다.

| # | 한계(사실) | 영향 | 다음 판 후보 |
|---|---|---|---|
| ① | **`peak_rss_mb` 에 엔진 메모리가 들지 않음**(감사 A3). 값 = 본 프로세스 + 잴 때까지 끝나 거둔 하위 프로세스 가운데 가장 큰 하나(§2.6). 재는 때(`run.py` `_convert` 안, measures 를 지을 때)는 엔진 감독·VLM 서버 프로세스를 닫기 전(`convert` 끝의 `lazy.close()`)이라 엔진(GPU 추론) 프로세스는 아직 살아 있어 셈에 들지 않음. 실측 ㉠: standard 약 980 MB(`police-textbook-md` `67382b0e6181` 982.4 · `aa5354815829` 977.4 — 엔진 캐시 적중 0), flash 약 650 MB(`dc36616e311d` 647.6). **엔진 몫이 빠졌다는 판단은 이 값(엔진을 실제로 돌린 standard 와 flash 의 차이가 작음)에서 나온 추정이고, 엔진 메모리를 따로 재지는 않았음** | 전체 외삽 `extrapolated_full.peak_rss_mb`(§5.1)가 이 값을 그대로 써서 전체 변환의 메모리 계획이 낮게 잡힘 — 엔진 메모리는 따로(GPU 메모리는 §2.4.1 `env.gpu`·카드별 남은 메모리 조건) 봄. **전체 외삽 메모리 규칙은 별도 안건 H12**(게시판) | 엔진을 닫은 뒤 재기, 또는 엔진 메모리를 따로 적는 칸 |
| ② | **`inline_spaces` 의 셈 빈자리**(감사 A2). 남긴 블록(재추출 대상 쪽의 표 칸 포함)에서 가름 없는 자리에 엔진 공백을 그대로 둔 자리(§3.4.4 ⓑ)는 여섯 칸 어디에도 세지 않음 — 칸의 합은 줄 안 공백 전부가 아님 | D2-0223 ② 의 예외(학습 제외가 사람 결정 밖에서 늘지 않게 둔 것)가 몇 자리인지 파일럿 보고에 보이지 않음 | 새 칸 `engine_kept`(measure 정의 변경이라 도구 판을 올림 — §2.6 「measure 의 판」) |
| ③ | **보고 스크립트가 도구 판이 섞인 산출물을 경고하지 않음**(감사 A5) — `scripts/pilot/pdf2md_report.py` 는 엔진 판·계약 판 섞임만 봄(§5.5 「남은 위험」) | 0.1.0 산출물(예 `kci-md/ed81d63ca877`)과 0.2.0 산출물을 함께 넘기면 셈법이 다른 값이 한 표에 섞임 — 넘기는 산출물이 모두 0.2.0 인지 사람이 확인 | manifest 의 도구 판을 읽어 섞이면 한 줄 경고(보고 스크립트) |
| ④ | **텍스트층 사본 셈의 제어 글자**(감사 L5) — `no_parts_in_body` 의 텍스트층 사본 셈(`checks.py` `_layer_nonspace_str`)은 공백 글리프·줄끝 하이픈만 따로 다루고, §3.4.2 정규화가 지우는 NUL·그 밖의 제어 글자(C0·C1)는 남김. 계약 §2.4.2 문언(「§3.4.2 정규화·NFKC 뒤」)과 다름 | 부속 글 안에 제어 글자가 낀 쪽에서는 텍스트층 사본 수가 적게 셀 수 있음(격리 쪽으로 기울 여지). 이번 표본의 `no_parts_in_body` 격리 0(3차 독립 판정) | 같은 정규화를 그대로 씀 |
| ⑤ | **옛 OCR 표지 셈이 파일 실패를 가르지 못함**(감사 L6 「`also_new_rule` 에 변환 실패가 섞임」 — 2026-10-27 코드 확인 결과 실제 동작은 아래와 같음). 파일 실패 레코드(`run.py` `_fail_record` — 엔진 실패·문서 단위 검사 격리 포함)는 쪽 판정 표시를 실패 사유 하나로 바꾸므로, 옛 규칙에 걸린 논문이 변환·문서 검사에서 실패하면 `prior_ocr_only` 표시가 사라져 `prior_ocr_only` 의 `flagged`·`revived`·`also_new_rule` 과 `file_classes.prior_ocr_only` **어디에도 들지 않음**(합 식 `flagged = excluded + revived + also_new_rule` 은 맞지만 `flagged` 가 「옛 규칙에 걸린 수」보다 작아짐) | 이번 보조 표본은 실패 0 이라 영향 없음(flagged 10 / revived 10 / excluded 0 / also_new_rule 0 — 3차 독립 판정) | 실패 레코드에도 옛 표지를 남기고 실패 수를 따로 셈 |
| ⑥ | **판정 스크립트의 칸 이름**(감사 L8) — `scripts/research/2026-10-26_pdf2md_v5_judge/count4_v2.py` 의 칸 이름에 「Q2-124」(닫힌 안건)가 남음 | 판정 보고서의 칸 이름만(셈·판정은 그대로). 제품 코드가 아님 | §9.1 「판 2 정정」 판정 셈 행 그대로 |


### 14.3 구현 메모(tool-builder, 2026-10-31, spine.md §5.21 ⑦·⑨)

- **엔진 모델 잠금 파일 자리**: MinerU 가 가중치 폴더에 `.locks/<묶음>.lock` 을 씁니다 — 자리가 `MINERU_MODEL_BASE_DIR/.locks` 로 엔진 코드에 박혀(㉡ `mineru/model/download.py` `ModelRepo.lock_path`) **`mineru.env` 의 환경 변수만으로는 옮길 수 없습니다**(가중치 폴더 자체를 옮기게 됨).
  그래서 `engine/mineru.py base_env` 가 `PMODEL_PDF2MD_LOCK_DIR=<work_dir>/pdf2md/locks/mineru`(엔진 작업 영역 아래 — `engine/mineru.py` 의 workdir = `<work_dir>/pdf2md`) 를 주고 `engine/worker.py relocate_locks()` 가 그 한 메서드만 바꿉니다. 가중치·출력 바이트는 그대로. 시험 PD1(읽기 전용 가중치 폴더 흉내 — 고치기 전 `PermissionError`, 고친 뒤 통과·잠금은 작업 영역, 가중치 폴더에 `.locks` 없음).
- **`[compat] compatible_from = 2`**: 위 변경·개발 명령은 출력 규칙을 안 바꿉니다. 실제 기록(`pmodel status --stage convert_pdf`)에서 넷 모두 「끝남(호환 — 계약 판 2 산출물, 지금 판 2 와 같은 출력 규칙)」, `[compat]` 을 빼면 넷 모두 「낡음: 코드 판 변경」(㉠ 2026-10-31 둘 다 확인).
- **개발 명령 `show`·`report`**(산출물을 만들지 않음 — 시험 PD2): `python -m pmodel_pdf2md show --artifact <산출물> [--doc <id>] [--png-dir <자리>]` 는 문서 하나의 변환 본문(쪽 표식 포함)과 원본 쪽 그림(빠진 쪽 + 남은 쪽 1쪽, 또는 `--pages`)을 맞대어 보입니다 — 그림 자리가 output 안이면 거부.
  `python -m pmodel_pdf2md report --artifacts <산출물 …> [--date …]` 는 옛 `scripts/pilot/pdf2md_report.py`(§5.5)를 그대로 옮긴 것(`work/pdf2md-pilot/<날짜>/` 에 REPORT.md·report.json). 옛 `scripts/pilot/pdf2md_render_pages.py`(§5.6)는 `show` 로 대체하고 지웠습니다 —
  census 로 고르던 대상(매뉴얼 글자 깨짐·「재난과경찰」 그림 쪽)은 `show --doc` 으로 문서를 직접 골라 봅니다. 이 문서의 §5.5·§5.6 과 위 명령 줄은 옛 스크립트 경로를 가리키므로 contract-designer 가 고칠 곳입니다.

---

### 14.4 계약 판 3 — 명령 `digits`(구현 tool-builder 2026-11-02, 계약 문안 = `docs/tools/prep.md` §17.16 (c)·§17.18 3·§17.21)

판 3 은 **명령 하나를 더한 것**이다. `convert` 의 출력 규칙·파라미터·산출 바이트는 판 2 와 같아 `[compat].compatible_from = 2` 를 그대로 둔다(기존 변환 산출은 「끝남(호환)」 — 다시 변환하지 않음). 쪽 크기 불일치 고침(D2-0302 ①)은 출력이 바뀌므로 이 판에 넣지 않았다(다른 판).

| | 내용 |
|---|---|
| 하는 일 | 변환 산출 `md_docs` 와 그 원본 파일 목록(`raw_files`)을 받아 md 문서마다 `page_map` 의 쪽을 원 PDF(pdfium)로 다시 열어 **쪽 숫자 재현율**만 잰다 — `재현율 = Σ_숫자 min(글자층 개수, 출력 개수) ÷ 글자층 숫자 수`. CPU 만 쓴다(엔진·GPU 없음 — 전체 실행 승인(`full_run_approval`) 대상이 아님). **판정은 하지 않는다**(기준값은 정제 prep) |
| 입력 | 역할 `md_in`(md_docs — 레시피 consumes) · `raw`(raw_files — 그 md 의 raw 부모). ★ 역할 이름이 `md` 가 아니라 `md_in` 인 까닭: `convert` 의 산출 역할이 `md` 라 같은 이름이면 spec 의 parent 검사(`from = "md"`)가 산출 쪽을 가리켜 「다른 명령의 역할」로 거부됨(㉠ 2026-11-02 `load_tool`). 이 이름으로 계약 확정(prep.md §17.21 — 2026-11-02, 처음 문안의 `md` 를 고침) |
| 산출 | `page_digits_jsonl`(types.toml) — `{id, md_content_id, pages[{page, group, layer_digits, out_digits, recall}]}`, 문서 id 순. 쪽 지도가 없는 문서·원 PDF 를 못 연 문서는 `pages = []`(「모름」 — 0 이 아님), 어느 쪽인지는 measure `pdf2md.digits.docs` 와 `logs/digits_isolated.json` 에 갈라 적음 |
| 파라미터 | `min_digits`(글자층 숫자가 이보다 적은 쪽은 `recall = null` — 값은 설정 `convert.pdf_digits.min_digits` 한 곳(설계 값, 2026-11-02 계약 — 레시피 `convert_digits` 여섯 run 이 `params_from_config` 로 받음; 도구 기본값 15 는 같은 값의 안전망)) · `sample`·`limit`(표본: md 문서를 raw 경로 sha256 순/id 순) · `log_level`. 실행 키에는 `md_in`·`raw`·`min_digits`·`sample`·`limit` 이 든다 |
| 글자층 정의 | **변환이 쓰는 「보이는 글자·쪽 상자 안」 텍스트층**(`PageLayer.visible_text()`, NFC) — **계약 확정**(prep.md §17.21 「글자층 정의」, 2026-11-02: 재현율은 변환이 잃은 숫자를 세는 값이라 변환이 일부러 걷어 낸 쪽 상자 밖·보이지 않는 글자는 분모에서 뺌). 조사 회차 스크립트는 pdfium `get_text_range()` 원문을 썼다. 출력 쪽 글 = md 쪽 범위에서 렌더가 넣은 구조(쪽 표식·그림 자리·표 태그·표 칸 엔티티·제목 `#`)를 되돌린 글(`render.strip_structure`) + 그 쪽 `page_parts` 글 |
| 이웃 쪽 묶음 | 쪽 번호가 이어지는 이웃 쪽의 글자층이 글자까지 같고 비어 있지 않으면 한 묶음(`group` 번호 공유) — 출력 글을 이어 한 번만 재고 묶음의 모든 쪽에 같은 값을 적는다(`layer_digits` = 묶음이 같이 쓰는 글자층의 숫자 수 한 번, `out_digits` = 묶음 쪽들의 출력 숫자 수 합). 이식 함수 `digit_recall_pages`(조사 `rules_candidates.py`)와 값이 같음(시험이 같은 입력으로 대조) |
| 격리 | 원 PDF sha256 이 원본 파일 목록의 값과 다르거나 열리지 않으면 그 문서만 `pages = []` 로 격리하고 센다(파이프라인을 세우지 않음). 쪽 지도가 있는 문서가 있는데 쪽을 하나도 못 쟀으면 실패(`input_missing` — 산출 0 은 조용히 끝나지 않음) |
| 재개 | md 문서 id 순 32개 청크마다 `_partial` 에 원자적으로 기록(convert 와 같은 규칙, 죽이기 손잡이 `PMODEL_PDF2MD_CRASH_AFTER`) — 죽었다 다시 돌리면 끝난 청크를 건너뛰고 같은 산출 |
| 검사 | precheck: `inputs.md_manifest`·`inputs.md_raw_parent`(md 의 raw 부모 = 받은 raw)·`inputs.docs_in_raw`·`inputs.docs_selected` + raw 소비자 전수·표본 입력·철회·python 의존·디스크. postcheck: types.toml `page_digits_jsonl` 의 checks ∪ requires 전수 + `pdf2md.digits_docs_closed`·`pdf2md.digits_ledger_closure`(쪽 일치 숫자 = recall × layer_digits 가 정수·묶음 일관) |
| measure | `pdf2md.digits` 하나(+ 공용 `pdf2md.sample`·`extrapolated_full`·`wall_seconds`·`peak_rss_mb`). `convert` 산출의 measure 이름 집합은 판 2 와 같음(`DIGITS_ONLY_MEASURES` 를 뺀 집합) |
| 레시피 | 새 단계 `convert_digits`(원천 여섯 run — 경찰백서는 받는 곳이 없어 뺌(D2-0330 ②), 산출 `<원천 키>-digits`, 파라미터 `min_digits` ← `convert.pdf_digits.min_digits`) — 변환 단계를 낡게 하지 않음. 그 산출의 소비자(정제 `police_docs` 묶음)는 이 산출이 승인된 뒤 연다(prep.md §17.20 「묶음별로 열고 닫기」) |
| 실행 키·승인 | 소스 지문·`contract_version`(2→3)이 바뀌어 `convert` 의 run_key 가 바뀌지만, 판·소스 지문 밖 성분이 같아 완료한 변환 일곱 run 은 「끝남(호환)」. 단 **새 코드로는 기존 전체 실행 승인(D2-0243·D2-0300)이 통과하지 않는다**(승인 표본의 캐시 키를 지금 판·소스로 다시 셈 — 「도구 소스가 다름」, ㉠ 2026-11-02 읽기 전용 대조) — 이후 변환을 다시 돌릴 일이 생기면(다른 판 포함) 새 표본 → 새 승인이 필요 |

**v1 에서 가져온 것 / 버린 것(D2-0054)**: v1(`dsm/`)에는 쪽 숫자 재현율에 해당하는 모듈이 없다(`digit` 가 나오는 곳은 `dsm/agent_plan/proposals/과제1.md` 제안 문서뿐 ㉠ grep). 이 명령의 뿌리는 v2 경찰 변환 점검 스크립트 `work/police-conv/de2/table_checks.py` 의 `digit_recall` 과 조사 회차 `rules_candidates.py` 의 `digit_recall_pages` 이다. 가져온 것 = 숫자 다중집합 재현율 정의·이웃 쪽 묶음. v1 사고에서 옮긴 검사 = 산출 0 은 실패(판례 채널 소실)·manifest 수지·원천 바이트 대조(`source_changed`)·결측과 0 의 구분(`pages = []` ≠ 0)·중간 산출의 디스크 기록과 재개. 버린 것 = 판정(기준값 적용)·쪽 표시를 변환 산출에 넣는 안(꼴 C3 의 옛 채택안 — 변환 산출이 바뀌어 승인된 변환 전부가 새 판이 됨).

**실데이터 읽기 전용 대조(㉠ 2026-11-02, 승인 md + corpus PDF 를 in-process 로 읽음 — output/ 에 쓰지 않음)**: 예규 죄명표 7쪽이 정확히 기준 0.85 미만(양성), 조사 값과 쪽별 차이 0 · 백서 차이 1쪽(발간사 및 목차 5쪽 0.727 vs 0.696 — 보이는 글자 44개 vs 원문 46개) · 교재 `국가보안법 조문별해설` 기준 미만 쪽 175 → 0(이 PDF 의 이웃 쪽 원문이 같은 까닭은 쪽 상자 밖 글자라, 변환 정의의 글자층으로 읽으면 묶음 없이도 거짓 양성이 없음) · `지능범죄수사론` 8 → 1.

## 입력·출력 양식(D2-0282 ③ — ingest.md §22.8 틀, 2026-10-31)

> 처음 보는 사람이 산출물을 열어 보고 검사하는 길. 예시 줄은 이 도구의 **합성 fixture**(지어낸 글 — 실제 원천·평가 글 아님)를 돌린 산출물의 한 줄이고, 긴 값은 `…` 로 줄였습니다.

### 산출물 디렉터리 그림

```
output/pdf2md/<이름>/<id 12자>/
├── manifest.json        (마지막에 씀)
├── measures.json
├── resolved_config.yaml (정체에 드는 값만)
├── documents/shard_000000.jsonl.zst   (md_docs — 한 줄 = PDF 하나)
└── logs/ (content_id 밖)
    ├── run_context.json · engine_run_context.json · measures_meaning.json
    ├── line_end_reports.json · triage_notes.json
<run_dir>/status.json (표본이면 status.sample.json) — 산출물 경로는 출력 루트 기준 상대경로 pdf2md/<이름>/<id 12자>
```

### 산출물 종류마다 예시 한 줄

**`md_docs`(`documents/shard_*.jsonl.zst`) — 변환한 PDF 하나(본문 Markdown·쪽 지도·블록 위치)**

```json
{"blocks": [{"continues_prev": false, "end_char": 20, "kind": "text", "page": 1, "source_bbox": [0.4202, 0.0404], "start_char": 17}, {"continues_prev": false, "end_char": 70, "kind": "text", "page": 1, "source_bbox": [0.0941, 0.076], "start_char": 22}], "extractor": {"engine": "fake", "engine_version": "fake-1", "tool": "pdf2md"}, "figures": [], "id": "md:synth/pdf/line_spaces.pdf", "line_ends": [38, 54], "md": "<!-- page: 1 -->\n서 론\n\n제1장 총칙 ………………… 3 제1절 목적 …………… 12 제2절 정…", "page_basis": "pdf-physical", "page_map": [{"end_char": 224, "flags": [], "label": null, "page": 1, "start_char": 17}], "page_parts": [], "pages_excluded": [], "pages_total": 1, "quality": {"body_chars": 152, "chars_stripped": 0, "chars_unplaced": 0, "content_sha256": "sha256:1b8582a67cb225d1c5f89c4238b4211f87ef70628bf49e6b7e104…", "encrypted_standard": false, "engine_dropped_blocks": 0, "file_class": "text", "invisible_chars_removed": 0, "pages_respaced": 0, "pua_chars": 0, "script": "ko"}, "source_id": "raw:synth/pdf/line_spaces.pdf", "tables": [], "triage": {"exclude_reason": null, "flags": []}}
```

### 검사 명령

```
uv run --offline python -m pmodel_pdf2md postcheck --artifact output/pdf2md/<이름>/<id 12자> --out output [--corpus-dir <corpus_dir>] [--work-dir <work_dir>]   # 산출물 단독 재검사
pmodel show <산출물>                                                                                                                       # 산출물 요약(spine)
```

### 표본 꼴 표

표본 꼴과 파일럿 순서는 이 문서 0절 「운영자가 돌리는 법」(사전 파일럿 → 보고 → 승인 → 전체)이 정본입니다(`--sample files:<N>` 꼴).

### H20 인계 정정·쪽 숫자 승인

- pilot_pdf의 네 산출 이름은 일반 원천 이름 규칙의 예외로 `kci-pilot-md`·`police-manual-pilot-md`·`police-textbook-pilot-md`·`police-investigation-textbook-pilot-md`입니다. convert_pdf의 생산자 이름과 분리하기 위한 예외이며 기존 전체 변환 산출은 바꾸지 않습니다.
- `output/pdf2md/digits/094ff1c8391f`·`5e6750162b3c`는 입력을 명시한 개발 산출입니다. 운영 단계 완료·승인으로 취급하지 않으며 삭제하지 않습니다.
- digits 전체 실행도 표본 승인 후에만 가능합니다. 매개변수 `full_run_approval`, 원천별 설정 자리 `convert.digits_full_run_approval_by_source.<원천>`, 토큰은 `D2-NNNN@<표본 id12>`입니다. 같은 입력·min_digits·현행 도구 코드의 완성 표본인지 확인합니다. 표본은 승인 없이 실행하며 승인 값은 기존 cache_ignore에 있어 실행 정체에 포함하지 않습니다. 승인 값을 바꾼 키 동일성 시험과 승인 누락·다른 입력·다른 문턱 거부 시험을 둡니다. convert의 기존 출력 규칙은 바꾸지 않습니다.
