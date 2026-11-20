# ingest — 원천 등록·해시·NFC·방언 v1 렌더·census·최소 triage

> 설계 [`architecture.md`](../design/architecture.md) §4(ingest 행)·§2.4·§6.1·§6.2·§6.3·§6.6·§6.8, 결정 D2-0031·0034·0039·0045·0048·0049·0052·0053·0054·0058·0059·0060·0061·0062·0063·0065·0068·0069·0070·0071·0072·0073, 계약 판 7 문안(§12)의 근거 D2-0075·0077·0078·0079·0080·0082·0083·0084·0085·0086·0087·0088·0089·0093·0095·0097·0099·0102·0103·0105·0107·0108·0109·0110·0111, 적용 회차(4b)의 결정 D2-0112·0113. **지금 계약 판 12**(tool.toml `contract_version` — 구현됨 2026-10-29, §17; 판 13(§18)·14·15(§19)는 문안 — 구현 대기. 아래 판 7 문장은 그때의 이력). 지난 판: 계약 판 5 는 QA 기록(D2-0060·0061)을 더한 판이고 회차 3 에서 어댑터 p115·mrc016 까지 구현됐습니다(나머지 QA 어댑터는 회차 4). 계약 판 6(2026-10-16, 회차 3 감사 후속·D2-0068 ①·D2-0070·0071)은 QA 기록의 생성 출처 범주 `llm_permitted`·`origin_model` 과 measure 하나를 더하고, 구현이 정한 재계산 규칙을 계약 본문으로 올린 판이며 2026-10-16 재생성 회차에서 구현·전량 재생성까지 끝났습니다(§11 머리·§11.7.1). 계약 판 4 까지 구현된 것(법령·판례·행정규칙)의 규약은 그대로입니다. **계약 판 7**(문안 2026-10-18 계약 회차 4a — §12)은 **2026-10-19 회차 4b 에서 선언 파일(tool.toml·types.toml·sources.toml)·spine(manifest 규칙 판 7)·구현과 함께 적용**됐고 판 6 다섯 원천을 판 7 로 전량 재생성했습니다(새 어댑터 다섯 포함 10원천 — 결과·해석은 §10.6·「회차 4b」 절, 장부 D2-0113). 지금 실행되는 계약은 판 7 입니다.
>
> **처음 읽는 분께 — 이 문서의 약칭**
> - **D2-NNNN** = 결정 장부 번호([`docs/plan/rebuild-plan.md`](../plan/rebuild-plan.md) §10 표의 한 행). **Q2-NNN** = 아직 사람이 정하지 않은 열린 결정([`docs/decisions/open.md`](../decisions/open.md)). 정해지면 Q2 행이 지워지고 D2 행이 생깁니다.
> - **판 번호 셋은 서로 다릅니다**: **계약 판 N** = 이 도구의 출력 모양·규칙 판(tool.toml `contract_version`), **규칙 판 N** = spine 의 산출물 쓰기 규칙 판(`pmodel_core/manifest.py` 의 `MANIFEST_RULES_VERSION`, resolved_config 머리 첫 줄의 `manifest rules N`), **산출물 판 vN** = 한 이름 아래 산출물의 순번(이름 디렉터리의 `_versions.jsonl`). 이 문서에서 꾸밈말 없이 「판 N」이라 쓰지 않습니다.
> - **㉠ ㉡ ㉢** = 수치의 출처 표시: ㉠ 직접 잰 것, ㉡ 원문에서 읽은 것, ㉢ 남에게 들은 것(옮기지 않고 「직접 확인」으로 적음).
> - **NFC** = 유니코드 정규화 형식 C(같은 한글이 조합형·완성형으로 다르게 저장되는 것을 하나로 맞춤). **GFM** = GitHub Flavored Markdown 의 표 문법(`| 칸 | 칸 |`). **magic** = 파일 앞 몇 바이트로 본 실제 형식(확장자와 다를 수 있음).
> - **census** = 원천을 전수로 센 결과(건수·글자 수·제외 사유 분포 — `measures.json`). **triage** = 변환 전 1차 표시(망가짐·빈 응답·중복·정본 짝 — 지우지 않고 표시만, §5).
> - **spine** = 도구들을 잇는 얇은 공통 층(`packages/pmodel-core`, 명령 `pmodel …`). **shim** = spine 이 생기기 전까지 그 역할을 대신하는 개발용 임시 코드(§1 의 `--recipe` 경로).
> - **QA 기록** = 원천이 배포한 질문·답·라벨을 구조화한 산출물(`qa_jsonl`, §2.2). **지문** = QA 가 근거로 삼는 원문·문단. QA 레코드 안에 함께 실려 온 지문은 `text_jsonl` 에 `doc_role = qa_context` 문서로 한 벌만 두고 CPT 에 쓰지 않습니다(D2-0061 ④). **MRC** = 기계독해(문단을 읽고 답 구간을 찾는 QA).
> - **[해석]** = 에이전트가 사람 결정의 문구를 이 경우에 이렇게 적용했다는 표시(사람이 아직 확인하지 않음). **[추론]** = 필드 이름·분포·간접 증거에서 짐작한 뜻(원천 설명서로 확인하지 않음). **T1·T2·T3** = `docs/data/training-volume.md` 의 CPT 원천 우선순위 묶음.
> - **SbL** = 115 원천이 QA 와 함께 배포한 **원문 파일**(`SbL_<사건번호>.json` — 판례·행정심판 재결례 전문, 파일 이름 접두를 그대로 부름). **갈래 a/b/c** = QA 원천의 지문 배포 모양(검토 문서 §1): a = 지문이 QA 레코드 안에 함께 옴, b = 지문은 따로 있고 QA 는 식별자로 가리킴, c = 지문 없이 질문·답만. **검토 문서** = [`docs/research/2026-10-16_qa-data.md`](../research/2026-10-16_qa-data.md)(QA 원천 심층 검토). **T-NN**(예 T-15) = [`docs/plan/rebuild-plan.md`](../plan/rebuild-plan.md) 의 철학 도구화 목록 번호(에이전트가 하던 일을 도구로 옮길 항목).
> - **C3** = 설계 원칙 「도구는 판정하지 않고 판정은 spine·레시피가 한다」(도구는 세고 표시만). **L1·L2·L3…** = v1 교훈 번호(§10.3·검토 문서). **SFT** = 지시학습(질문·답으로 미세조정), **RL** = 강화학습(채점 규칙·선호로 학습).
> - **CPT** = 추가 사전학습(continued pre-training). **KCI** = 한국학술지인용색인(학술 논문 원천). **RAG** = 검색 증강 생성(문서를 찾아 근거로 답함). **PoC** = 개념 검증(이 과제의 범위 — 산출물을 배포하지 않음, D2-0002).
> 계약의 기계용 정본은 [`tools/ingest/tool.toml`](../../tools/ingest/tool.toml) 과 [`types.toml`](../../packages/pmodel-core/src/pmodel_core/spec/types.toml)(`raw_files`·`text_jsonl`·`qa_jsonl`) 입니다. 이 문서는 그 뜻과 근거를 적습니다. 두 곳이 어긋나면 tool.toml·types.toml 이 맞고, 이 문서를 고칩니다.
> 값(원천 사용 여부·꼬리표 처리)은 [`recipes/police/config.yaml`](../../recipes/police/config.yaml), 원천 위치·권리는 [`recipes/police/sources.toml`](../../recipes/police/sources.toml), 배선은 [`recipes/police/recipe.yaml`](../../recipes/police/recipe.yaml) 의 `register` 단계에 있습니다.

## 목차

1. [이 판의 범위](#1-이-판의-범위)
2. [계약](#2-계약) — 입력 · 출력 · 파라미터 · 경계 검사 · 오류 · measures
3. [문서 id 규칙](#3-문서-id-규칙)
4. [방언 v1 렌더 규약](#4-방언-v1-렌더-규약) — 공통 · 법령 · 판례 · 행정규칙 · QA 지문 렌더·오프셋 재계산 · QA 어댑터 대응표
5. [triage — 표시만 하고 지우지 않는다](#5-triage--표시만-하고-지우지-않는다)
6. [도구의 manifest 쓰기](#6-도구의-manifest-쓰기)
7. [정본 선언과 생성물](#7-정본-선언과-생성물)
8. [설계 범위 안의 결정](#8-설계-범위-안의-결정)
9. [검증 기준선](#9-검증-기준선)
10. [v1 에서 가져온 것 / 버린 것](#10-v1-에서-가져온-것--버린-것)
11. [구현 메모](#11-구현-메모)
12. [계약 판 7 — 확정 문안(2026-10-19 4b 에서 적용됨)](#12-계약-판-7--확정-문안2026-10-19-4b-에서-적용됨) — 새 QA 필드 · provenance 유도 · 원천별 첫 값 · 표본 실행 · 손실 장부 · 캐시 키 · 권리 행위 · 공통 안건 · diff 모양 · 회차표
13. [계약 판 8 — PDF 원천 등록(H15, 설계 2026-10-27 — 구현됨)](#13-계약-판-8--pdf-원천-등록h15-설계-2026-10-27--구현됨) — 범위 · 경로 배정 · `police_pdf` · `kci_meta` · raw_files 새 필드 · 기존 산출물 영향 · 재생성 비용 · convert_pdf · 시험 · 구현 단위
14. [계약 판 9 — 일반 분야 공개 데이터 어댑터 6개(ingest 회차 1, 설계 2026-10-29 — 구현됨)](#14-계약-판-9--일반-분야-공개-데이터-어댑터-6개ingest-회차-1-설계-2026-10-29--구현됨) — 범위 · 공통 규칙 · 어댑터별 대응표 · 행 단위 표본 · 선언 변경 · 기존 산출물 영향 · 시험 기준 · 사람이 정할 값 · 구현 단위 · 영향받는 도구 · 구현 메모
15. [계약 판 10 — 언어 허용 목록·graded 묶음 키·장부 낸 레코드·외삽·표본 끝 화면(ingest 회차 2, 2026-10-29 — 구현됨)](#15-계약-판-10--언어-허용-목록graded-묶음-키장부-낸-레코드외삽표본-끝-화면ingest-회차-2-2026-10-29--구현됨) — 범위 · 언어 허용 목록 · graded 묶음 키 · 실행 끝 화면 · 열린 5건 · 선언 변경 · 기존 산출물 영향 · 시험 기준 · 구현 단위 · 영향받는 도구 · 구현 메모
16. [계약 판 11 — 표본 전용 잠금·외삽 판 11·언어 물려받기·끝 화면 두 줄(ingest 회차 3, 2026-10-29 — 구현됨)](#16-계약-판-11--표본-전용-잠금외삽-판-11언어-물려받기끝-화면-두-줄ingest-회차-3-2026-10-29--구현됨)
17. [계약 판 12 — 메모리 예상 제거·재검토 10건·표식·선호 쌍 글자 기준(ingest 회차 4, 2026-10-29 — 구현됨)](#17-계약-판-12--메모리-예상-제거재검토-10건표식선호-쌍-글자-기준ingest-회차-4-2026-10-29--구현됨) — 범위 · 메모리 예상 제거 · 재검토 10건 · 표식 · 글자 기준 · 승인 기록 · 선언 변경 · 기존 산출물 · 시험 · 구현 단위 · 영향받는 도구
18. [계약 판 13 — 평가 자료 어댑터 `bench_items`(평가 자료 정리 (가), 문안 2026-10-30 — 구현 대기)](#18-계약-판-13--평가-자료-어댑터-bench_items평가-자료-정리-가-문안-2026-10-30--구현-대기) — 범위 · 모양 표 · 기록 대응 · 표본과 잠금 · 검사 · 영향 · 시험 · 선언 변경
19. [계약 판 14·16 — AI Hub 17종·경찰 문서 반입 (나)(문안 2026-10-30 — 구현 대기, 사람 확인 대기 다섯 포함)](#19-계약-판-1416--ai-hub-17종경찰-문서-반입-나문안-2026-10-30--구현-대기-사람-확인-대기-다섯-포함) — 어댑터 넷 · 모양 표 · 표본 · 평가용 목록 대조 · 사람 확인 대기 · 구현 묶음
20. [계약 판과 산출물 호환(2026-10-30 — 확정 D2-0271: (b) 1단계, 2단계는 보류)](#20-계약-판과-산출물-호환2026-10-30--확정-d2-0271-b-1단계-2단계는-보류) — 무엇이 낡게 하나 · 선택지 · 추천 · 판 12 산출물 지위 · 구현 단위
21. [계약 판 15 — 선언한 기록 제외(법률 벤치 중복 문항, 사람 결정 D2-0273)·표본 시간 외삽의 고정비(문안 2026-10-30 — 구현 대기)](#21-계약-판-15--선언한-기록-제외법률-벤치-중복-문항-사람-결정-d2-0273표본-시간-외삽의-고정비문안-2026-10-30--구현-대기) — 선언 꼴 · 도구 동작 · 하류 · 외삽 · 선언 변경 · 시험
22. [P1 마무리 묶음 코드 회차 — ingest 계약 판 17 · spine 몫 · 설정 분리(2026-10-31 — 구현됨, §22.11)](#22-p1-마무리-묶음-코드-회차--ingest-계약-판-17--spine-몫--설정-분리2026-10-31--구현됨-2211) — 설정 분리 · 실행 규약 · 옛 지문 결함 · 작은 결함 · 겹침 하한 · 해설 경로 · 판 번호 · 양식 절 · 구현 단위 · 시험
23. [입력·출력 양식(D2-0282 ③ — 계약 판 17 §22.8 틀, 2026-10-31)](#23-입력출력-양식d2-0282-③--계약-판-17-228-틀-2026-10-31) — 디렉터리 그림 · 예시 한 줄 · 검사 명령 · 표본 꼴 표
24. [계약 판 18 문안 — `bench_items` 모양 `authored_items`(에이전트 저작 평가 문항 반입, 2026-11-19 — 구현 대기)](#24-계약-판-18-문안--bench_items-모양-authored_items에이전트-저작-평가-문항-반입-2026-11-19--구현-대기) — 생성 평가 넷 갈래의 고정 파일을 평가 전용 원천 행으로 받는 모양 한 줄(더하기만)

---

## 1. 이 판의 범위

| 들어감 | 자리만 남김(이 판에서 고르면 precheck 가 거부) |
|---|---|
| 어댑터 `law`·`precedent`·`admrul` | ~~어댑터 `replay` — 이름만 예약했습니다~~ → 계약 판 9(§14)에서 `replay` 와 일반 분야 공개 데이터 어댑터 다섯을 선언·구현(2026-10-29), 판 10(§15)이 이어 고침. `kci_meta` 는 계약 판 8 에서 구현 — §13 |
| (계약 판 5, 회차 3 구현 완료 2026-10-16) QA 기록 `qa_jsonl` 산출물·QA census·QA triage, 어댑터 `p115`(115 상황별 판례: 쟁점 QA·질의회신 QA·SbL 원문)·`mrc016`(016 행정문서 MRC) — §2.2·§4.5·§4.6 | 어댑터 `aihub_criminal`·`aihub_admin`·`aihub_civil`·`p019`·`p114`·`mrc151`·`rlhf`·`trustbench`·`rag` — 이름과 원천 행(sources.toml — 권리는 D2-0082 로 확정)은 있고 필드 대응은 회차 4b~4d 에서(어느 회차인지는 §12.10, 표는 §4.6 「회차 4」) |
| (계약 판 6, 2026-10-16 구현 완료 — 재생성 회차) QA 기록 `metadata.origin_method` 의 `llm_permitted`·`metadata.origin_model`(D2-0068 ①·D2-0071 ④), text 쪽 measure `embedded_contexts_without_items` — §2.2·§2.3·§2.6 | `out_of_scope_mode = include`(범위 밖 하위를 「표시하고 냄」) — 이 판은 `register_only` 만(§2.3). 계약 판 7 에서도 구현하지 않음(§12.8 ⑧) |
| text_jsonl 의 `metadata.doc_role`(corpus \| qa_context, §2.3 「doc_role 배정」) | AI Hub 원천 split 복원 — 파라미터 `split_restore = zip_crc_manifest`(T-15). 그래서 115 쟁점 QA 의 Training/Validation(corpus 사본에서 사라짐)은 `src_split = unknown`(§4.6). 반입 기록 `_intake/members.tsv` 로 split 을 복원하는 `split_index` 는 다른 일 — 계약 판 7 문안(§12.6), 4b 구현 |
| 원천 파일·첨부를 `raw_files` 로 등록(해시 고정) | 어댑터 `tech_multisession`·`news_mrc`·`assembly`·`books`·`complaint`(2026-10-17 반입 AI Hub 6종, D2-0078)와 `aihub121_corpus`·`pes2o`·`gutenberg`(71748 전체판 말뭉치·외부데이터, D2-0080) — 원천 행(sources.toml — 권리는 D2-0082 로 확정)에만 이름이 있고 `[adapters]`·`[parameters]` 등록과 필드 대응·내는 역할은 계약 판 7 의 회차 4b~4d(회차 배정 §12.10, 어댑터 규칙 §11.6 항목 4). 외부 공개 13종(`hf_*`, D2-0107)·022·045·046·119(D2-0088)도 같음 |
| 텍스트 원천을 `text_jsonl`(방언 v1)로 렌더, NFC | **행정규칙 첨부**의 pdf2md/hwp2md 경로 배정 — `route_assignment = by_canonical_format` 은 계약 판 8 에서 PDF 원천 두 어댑터(`police_pdf`·`kci_meta`)에만 구현, admrul 은 다음 회차(§13.1·§13.2) |
| census(건수·글자 수·스텁·NFC·제외 사유 분포) | (계약 판 8 에서 구현 — `kci_meta` 만) 메타데이터 관련성 1차 등급 `relevance_meta = rules_v3`(설계 §5.4 ①, §13.4 ⑤) |
| 최소 triage: 깨짐·빈 응답 스텁·정확 중복 표시, 첨부의 HWP·PDF 정본 판정 | (OCR 전용 PDF 판정(D2-0022)은 ingest 가 아니라 pdf2md 의 변환 전 단계 — D2-0174 ①) 첨부 변환 경로 배정(`route_assignment` — 행정규칙 첨부는 다음 회차, §13.1) |
| 행정규칙 연혁 판(현행여부 N) 제외 — 파라미터 `history_versions`(D2-0058 ③, §2.3) | 괘선 표를 GFM 으로 정규화하는 일 — **ingest 가 아니라 prep**(D2-0058 ①, §4.1) |

**계약 판 7**(§12, 2026-10-19 4b 에서 적용)이 더하는 것: QA 기록의 `dialogue`·`review`·구성요소별 출처·제3자 구절 표지, provenance 유도, 표본 실행 `sample`, 손실 장부 measures, 원천 목록을 캐시 키에, 권리 행위 10개, 「언제나 등록만」 장치. 판 7 이 적용되기 전에는 위 표가 실행되는 범위입니다.

**도구 명령은 `register` 하나**입니다(tool.toml `commands`). 산출물을 만들지 않는 점검용 하위명령 `postcheck`·`toolspec` 은 `dev_commands` 입니다.

**지금 저장소(P0)의 실제 명령**(spine 실행기 `pmodel run register` 가 생기기 전까지 — 그때 이 절을 바꿉니다). 자세한 것은 [`tools/ingest/README.md`](../../tools/ingest/README.md). 아래는 **저장소 루트에서 그대로 복사해 도는 모양**입니다 — `uv sync` 로 환경을 만들었고 `cp pmodel.toml.example pmodel.toml` 로 경로 파일을 둔 상태를 가정합니다(그러면 `--corpus-dir`·`--out` 을 빼도 pmodel.toml 의 `corpus_dir`·`output_dir` 를 씁니다). 환경(`.venv/`)은 `uv sync` 가 만들므로 uv 가 필요합니다 — 만든 뒤에는 `uv run --offline python` 대신 `.venv/bin/python` 을 써도 같습니다. 첫 `uv sync` 는 패키지를 받으려 네트워크가 필요하고(`uv sync --offline` 은 uv 캐시에 필요한 패키지가 이미 있을 때만 됨), 폐쇄망용 오프라인 번들은 아직 없습니다.

| 무엇 | 명령 |
|---|---|
| 원천 하나 등록(개발 shim) | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source law` (`--source` 를 빼면 recipe 의 run 중 켜진 것 전부) |
| 시작 전 검사만 | `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source law --precheck-only` |
| 일반 분야 13원천(「표본 전용」 — 계약 판 11 §16.2) | 원천별 표본 명령은 [`tools/ingest/README.md`](../../tools/ingest/README.md) 「표본으로 먼저 돌리기」 표가 정본(원천마다 `--sample` 꼴이 다름). 전체 실행은 사람 승인 값을 config.local.yaml `sources.full_run_approval.<원천>` 에 적은 뒤 같은 명령에서 `--sample` 만 뺌. spine 의 `pmodel run register` 가 이 원천에 승인 대기를 알리면 이 줄로 옴(§16.2) |
| 정식 진입(spine 이 부를 모양) | `uv run --offline python -m pmodel_ingest register --params <파일>` — 파일은 `{"params": {…}, "source_review": {…}}` 꾸러미 또는 기존 산출물의 `resolved_config.yaml`. 원천을 읽는 도구라 `source_review` 가 필수이므로(설계 §6.6) params 만 담은 JSON 은 `param_invalid` |
| 산출물 단독 재검사 | `uv run --offline python -m pmodel_ingest postcheck --artifact output/ingest/law-text/<id>` (`<id>` = 그 이름 디렉터리 아래 12자 디렉터리) |
| 파라미터 표 생성·대조 | `uv run --offline python -m pmodel_ingest toolspec --check` |

- 산출물: `<output>/ingest/<이름>/<content_id 앞 12자>/`(이름은 recipe `outputs`, 예: `law-raw`·`law-text`). 상태: `<output>/_runs/register/<source>/status.json`. 재개 자료: `<output>/_partial/<derivation_key>/`. 한 이름 아래 산출물이 여럿일 때 둘을 가릅니다: **마지막 실행이 쓰거나 재사용한 산출물** = `status.json` 의 `raw`·`text`(계약 판 5: 낸 경우 `qa` 도) 경로이고, **가장 큰 산출물 판(`_versions.jsonl` 의 `version` 최대)** = 그 이름 아래 **가장 나중에 처음 생긴 내용**입니다. 둘은 다를 수 있습니다 — 값을 바꿔 새 산출물(v3)을 만든 뒤 원래 값으로 다시 돌리면 옛 산출물(v2)을 재사용하므로 마지막 실행 = v2 입니다. 판 번호는 다시 쓰지 않습니다(은퇴한 판의 번호도 장부에 남음).
- 결과를 볼 곳: 원천별 건수·글자 수·제외 사유는 각 산출물의 `measures.json`(뜻은 §2.6), 실패했으면 `status.json` 의 `error_type`·`failures`(§2.5), 실행 문맥(실제 명령 줄·경로)은 산출물의 `logs/run_context.json`.
- corpus_dir·output_dir 는 인자 → `PMODEL_CORPUS`·`PMODEL_OUTPUT` → `pmodel.toml` 순으로 찾고, 셋 다 없으면 `paths_unknown`(종료코드 2). `pmodel.toml` 의 키 규칙(허용 키 corpus_dir·output_dir·work_dir·recipe, 모르는 키 거부)의 정본은 [`docs/tools/spine.md`](spine.md) 이고 shim 도 같은 규칙을 따릅니다.
- **shim 은 spine 의 대역입니다.** `--recipe` 경로는 spine 이 할 설정 해석(recipe.yaml → sources.toml 원천 항목·config.yaml 값 → 파라미터)을 개발용으로 대신하는 코드이고, 도구 본체 `register(params)` 는 config·sources.toml 을 읽지 않습니다(설계 §2.3 규칙 2). shim 은 spine 과 같은 규칙을 지킵니다: `enabled_by`(`sources.use.*`)가 true 인 run 만 돌리고, `params_from_config` 의 config 값(`convert.amend_tags`·`sources.use.admrul_history_versions`)을 파라미터로 옮기고, `pending_human_decision` 을 resolved_config 에 싣고(§2.2), spine 이 생기면 지웁니다.

## 2. 계약

### 2.1 입력

ingest 는 산출물이 아니라 **원천**을 읽습니다. 그래서 `[[consumes]]` 가 없고, 입력은 `pmodel.toml` 의 `corpus_dir` 기준 상대 glob(`params.inputs`, admrul 은 `params.attachments` 도)입니다. 읽기만 합니다 — 원천 파일을 고치거나 옮기거나 복사하지 않습니다.

| 어댑터 | 원천 형식(이 판이 기대하는 모양) | 레코드 단위 |
|---|---|---|
| `law` | 국가법령정보 Open API 법령 본문 JSON. 최상위 `법령` 아래 `기본정보`·`조문.조문단위`·`부칙.부칙단위`·`별표.별표단위`(선택)·`개정문`·`제개정이유`. 단위가 하나면 목록이 아니라 객체로 오는 경우가 있음 | 파일 1 = 법령 1 |
| `precedent` | HF parquet(D2-0010). 열 14개: `판례정보일련번호`(int64, 필수)·`사건명`·`사건번호`·`선고일자`·`선고`·`법원명`·`사건종류명`·`판결유형`·`판시사항`·`판결요지`·`참조조문`·`참조판례`·`전문`·`데이터출처명` | parquet 행 1 = 판례 1. 보조 색인 `data_prec/manifest.jsonl` 과 `판례정보일련번호 = 판례일련번호`(양쪽 10진 정수 문자열로 정규화)로 조인해 `사건종류코드` 를 붙임(D2-0010, 파라미터 `join`). D2-0010 이 말한 법원종류코드는 data_prec 에서 모든 행이 비어 있어 가져오지 않음(sources.toml 주석) |
| `admrul` | Open API 행정규칙 본문 JSON. 최상위 `AdmRulService` 아래 `행정규칙기본정보`·`조문내용`(문자열 목록·문자열·없음) 또는 `조문{조문번호[], 조문내용[]}`·`부칙`·`별표.별표단위`·`첨부파일`. 첨부 색인 `files.jsonl`(행마다 `flSeq`·`kind`·`rules`·`path`·`ext`·`sha256`·`unzipped?`)과 첨부 디렉터리 `files/` | 파일 1 = 규칙 1(판 하나) |
| `p115` (계약 판 5) | AI Hub 「법률-규정 텍스트 분석 데이터 고도화 — 상황에 따른 판례」 JSON, 한 디렉터리에 세 묶음: 쟁점 QA `<사건번호>.json`(최상위 `info`·`jdgmn`·`jdgmnInfo[{question, answer}]`·`Summary[{summ_contxt, summ_pass}]`·`keyword_tagg`·`Reference_info`·`Class_info`), 질의회신 QA `Other_QA_<5자리>.json`(평평한 `id`·`title`·`question`·`answer`·`commentary`·`keyword`·`reference_*`), 원문 `SbL_<사건번호>.json`(판례: `판례일련번호`·…·`판례내용` / 행정심판 재결례: `행정심판재결례일련번호`·…·`이유`) | 파일 1 = 레코드 1. 쟁점 QA 레코드 1 = 문항 1~6(`jdgmnInfo` 원소), 질의회신 1 = 문항 1, SbL 1 = 문서 1 |
| `mrc016` (계약 판 5) | AI Hub 「행정 문서 대상 기계독해」 `{TL,VL}_<유형>.json` 12개. 최상위 `data[]` 원소 = 문서 조각 `{doc_id, doc_title, doc_source, doc_published, doc_class{class, code}, created, paragraphs[{context, context_id, qas[{qa_type, question_id, question, is_impossible, answers{text, answer_start, clue_start, clue_text, options}}]}]}`. 표는 `context` 안 HTML | `data[]` 원소 1 = 레코드 1. **문항이 하나 이상인** 문단 1 = 지문 문서 1(문항이 없는 문단은 어느 QA 의 지문도 아니므로 문서를 내지 않고 `embedded_contexts_without_items` 로 셈 — 계약 판 6, §4.5 ⑤), `qas[]` 원소 1 = 문항 1 |
| 그 밖의 QA 어댑터(회차 4) | §4.6 「회차 4」 표의 자리 | 회차 4 계약에서 |

- 형식 머리가 기대와 다르면 precheck 가 `input_schema_mismatch` 로 멈춥니다. 레코드 하나가 깨진 것은 멈출 일이 아니라 표시할 일입니다(§5).
- 원천의 권리는 레시피가 `sources.toml` 의 원천 항목을 해석해 `params.rights` 로 넘깁니다. 도구는 `sources.toml`·`config.yaml` 을 직접 읽지 않습니다(설계 §2.3 규칙 2).

### 2.2 출력

**한 번 실행 = 원천 하나 = 산출물 하나~셋**(계약 판 5 — 계약 판 4 까지는 둘). 권리(`rights`)가 산출물 단위로 붙고 전파는 최솟값이라(D2-0039), 원천을 한 산출물에 섞으면 가장 약한 원천의 권리가 나머지를 막습니다. 그래서 원천마다 따로 냅니다.

| 산출물 | 타입 | 이름(레시피) | parents | 파일 |
|---|---|---|---|---|
| 원천 목록 | `raw_files` | `<source>-raw` | 없음(원천) — rights = `params.rights` | `index/shard_{idx:06d}.jsonl.zst` |
| 텍스트 | `text_jsonl` | `<source>-text` | `raw` = 같은 실행의 raw_files(`carries_rights = true`) | `documents/shard_{idx:06d}.jsonl.zst` |
| QA 기록(계약 판 5) | `qa_jsonl` | `<source>-qa` | `raw`(`carries_rights = true`) + `text` = 같은 실행의 text_jsonl(`carries_rights = true`, 그 어댑터가 text 를 내지 않으면 없음) | `records/shard_{idx:06d}.jsonl.zst` |

**status.json(계약 판 5)**: `<output>/_runs/register/<source>/status.json` 에는 그 run 에서 **생기는 역할의 키만** 적습니다(raw 는 언제나, text·qa 는 그 어댑터가 낼 때) — 내지 않는 역할의 키는 null 로도 적지 않습니다. 은퇴 순서는 자식부터: qa → text → raw.

**산출물 선택성(계약 판 5)**: 어느 산출물을 내는지는 **어댑터가 정적으로** 정합니다 — tool.toml `[adapters].produces_text`·`produces_qa` 에 든 어댑터만 text·qa 를 냅니다(raw 는 언제나). 그래서 **QA 가 없는 원천(law·precedent·admrul)은 `-qa` 산출물을 내지 않고**, 문서가 없는 QA 원천(`rlhf`·`trustbench` — 질문·답만 배포)은 `-text` 를 내지 않습니다. 데이터를 보고 정하지 않는 이유: 레시피의 run `outputs` 가 실행 전에 역할 집합을 알아야 하고(spine 이 outputs 키 = 그 어댑터의 역할 집합인지 검사), 캐시가 「무엇이 빠졌나」를 판단할 수 있어야 하기 때문입니다. 목록에 든 어댑터는 레코드가 0 개여도(원천 레코드가 모두 「등록만」으로 빠져도) **빈 산출물**(샤드 0 개)을 냅니다. tool.toml 은 이것을 `[[produces]] optional = true` + `when = { adapter_in = "<목록>" }` 로 적고, spine 이 그 해석을 맡습니다(spine 쪽 요구 — [`spine.md`](spine.md) §4, spine-builder 몫).

이름은 설계 §6.3 「산출물 이름 문법」(`[a-z0-9][a-z0-9-]*`, 슬래시·밑줄 금지)을 따르므로 표의 `<source>` 자리에는 원천 키의 `_` 를 `-` 로 바꿔 씁니다(예 `aihub_criminal` → `aihub-criminal-raw`). 실제 이름은 recipe `outputs` 에 그대로 적습니다.

쓰는 순서는 raw_files 확정(manifest) → 그 content_id 를 parent 로 text_jsonl 확정 → raw·text 를 parent 로 qa_jsonl 확정입니다. 뒤의 것이 postcheck 에서 떨어져도 앞의 것은 그대로 존재합니다(상태 = 산출물 유무, §2.4). qa 가 text 를 parent 로 갖는 까닭은 `doc_ref` 가 그 문서 id 를 가리키고, 스팬 오프셋·doc_role 짝을 그 문서로 검사하기 때문입니다(소비자 precheck 도 manifest parents 의 role `text` 로 같은 검사를 다시 함). `resolved_config.yaml` 에는 `params` 옆에 **`source_review: {source, pending_human_decision, basis}`** 를 싣습니다 — sources.toml 원천 항목의 그 값 그대로(`pending_human_decision` 은 모든 원천 항목에 필수인 true|false). params_hash 에는 들어가지 않지만 content_id 와 derivation_key(resolved_config_sha256)에는 들어가므로(설계 §6.3 「정체성 입력 ⊆ 캐시 키 입력」), 사람이 권리를 확정하거나 근거 번호를 바꾸고 다시 돌리면 캐시를 재사용하지 않고 새 산출물이 생기며, 「권리 미결 상태로 만든 산출물」은 기록에 남습니다. manifest 필드는 §6.3 고정이라 여기에 둡니다. spine CLI 가 생기면(회차 4) 이 값이 true 일 때 `pmodel status` 에 「권리 미결」을 띄웁니다(설계 §6.6). 2026-10-16 현재 구현된 다섯 원천 중 법령·판례·행정규칙 셋은 D2-0058 로 false, AI Hub 115·016 둘은 true(약관 원문을 corpus 에 고정하기 전 — D2-0061 ⑥, sources.toml)입니다. 정정(2026-10-17): 사람 결정 D2-0082 ③ 으로 AI Hub 전 행이 false(rag_index = poc_only)로 바뀜 — 그 전에 만든 115·016 산출물 6개는 resolved_config 에 true, manifest rights 에 rag_index allow 를 그대로 들고 있습니다(권리 변경 STALE 표시는 spine 이 생길 때; 다시 돌리면 새 산출물).

**resolved_config 와 run_context(계약 판 3 부터, 설계 §6.6)**: `resolved_config.yaml` 은 규칙 판·본문의 함수인 고정 머리 세 줄(규칙 판 5 부터 단계 이름은 머리에 없음)과 해석된 본문만 담고(본문 `params` 에서 `log_level`·`num_workers` 는 뺌), 실제 명령 줄·레시피 파일 경로와 sha256·경로 루트와 그 출처·재실행 명령(`re_run`)은 `logs/run_context.json` 에 둡니다. 그래서 다른 기계·다른 출력 루트·다른 명령 줄로 돌려도 같은 내용이면 content_id 가 같습니다(D2-0059 ①). run_context 의 `origin`(파라미터 → 온 층)은 설계 §6.6 의 층 이름만 씁니다: sources.toml 원천 항목에서 온 값(`source`·`adapter`·`inputs`·`rights`·`id_fields`·`attachments`·`join`, QA 원천은 `origin_method`·`qa_id_fields`·`out_of_scope_subsets`, 계약 판 6 의 `llm_permitted` 원천은 `origin_model` 도 — 이 키를 spine 이 옮기는 일은 spine 쪽 요구)은 `recipe`(recipe 의 run 이 `source_entry` 로 끌어옴), `params_from_config` 로 온 값은 `config`·`config_local`(값이 없어 도구 기본값을 쓰면 `tool_default`), 레시피에 없는 나머지 파라미터는 `tool_default`, `--params` 로 준 실행은 전부 `params_file`. `paths.<루트>.origin` 은 닫힌 네 값 `인자`·`env`·`pmodel.toml`·`기본값` 중 하나로 **시작**하고, 그 뒤는 비거나 공백 또는 `(` 로 시작하는 사람용 설명입니다(예 `env PMODEL_CORPUS`, `pmodel.toml (/경로/pmodel.toml)`, `기본값(pmodel.toml 옆 corpus/)` — spine `pmodel_core/config.py` 와 같은 꼴). `recipe` 는 지금 recipe.yaml 의 `{path, sha256}` 하나이고 sources.toml·config.yaml·config.local.yaml 의 흔적은 없습니다 — 실행 문맥 기록이라 정체성과 무관하며, 세 파일의 sha 를 함께 남기는 일은 spine 실행기를 지을 때의 과제로 둡니다.

**같은 실행의 parents 는 정체성에 듭니다(manifest 규칙 판 6, D2-0070)**: resolved_config 본문에 `parents_in_run`(같은 실행 안의 parent 역할 → content_id — raw 는 빈 객체, text 는 `raw`, qa 는 `raw`·`text` — text 를 내지 않는 어댑터(rlhf·trustbench)의 qa 는 `raw` 하나, 선택 parent 규칙)을 적어 content_id·derivation_key 에 넣습니다. 그래서 parent 가 바뀌면 자식 내용이 같아도 새 산출물이 생기고, 같은 content_id 에 정착하면서 manifest `parents` 가 옛 parent 를 가리키는 일(회차 3 의 016 qa)이 생기지 않습니다. spine 이 교차 검사합니다 — `parents_in_run` 의 항목은 모두 manifest `parents` 에 있고, manifest `parents` 의 항목은 모두 `parents_in_run` 이거나 params 안 art 참조의 content_id 입니다(ingest 는 art 참조가 없으므로 둘이 같음). 규칙 판 5 이하의 resolved_config 는 거부됩니다. 키 이름·모양·검사의 정본은 [`spine.md`](spine.md)와 설계 §6.6 입니다.

캐시는 산출물마다 따로 봅니다: raw 완성본이 있고 text 가 없으면 raw 를 다시 만들지 않고 그것을 parent 로 text 만 만들고(qa 도 같은 방식 — parent raw·text 의 content_id 가 qa 의 derivation_key 에 듦), 그 어댑터가 내는 산출물이 모두 있으면 실행하지 않습니다. 산출물 이름은 레시피 `outputs` 가 정합니다. 문서 순서는 id 의 코드포인트 오름차순이고, 샤드 경계는 그 순서와 도구 고정 상수로만 정합니다(워커 수·기계와 무관). 압축은 결정적 설정(단일 스레드·고정 수준)입니다.

**`raw_files` 한 줄**

| 필드 | 뜻 |
|---|---|
| `id` | `raw:<path>` (§3) |
| `path` | corpus_dir 기준 **NFC**·POSIX 상대경로(정체성·정렬·id 의 기준). 풀린 압축의 멤버는 풀린 파일의 경로 |
| `path_on_disk` | 디스크의 실제 이름이 NFC 가 아닐 때만(예: NFD 파일 이름) 그 실제 상대경로 — 파일을 열 때는 이것이 있으면 이것을 씀. 두 실제 이름이 같은 NFC 경로로 겹치면, 실제 이름을 UTF-8 바이트 순으로 정렬해 첫째는 그대로, 둘째부터 id·path 끝에 `~<실제 이름 UTF-8 바이트의 sha256 앞 8자>` 를 붙이고 `path_nfc_collisions` 로 셉니다 — 파일 내용이 아니라 **이름**의 해시라 내용이 같아도 겹치지 않음 (2026-10-15 첨부 디렉터리에는 NFC 아닌 이름이 없음 ㉠) |
| `size`·`sha256` | 원천 바이트에서 직접 계산(색인에 적힌 값을 옮기지 않음, 다르면 measure) |
| `format` | 확장자(소문자로 바꿔 비교) → format 대응표 `types.toml [types.raw_files.enums].format_by_ext`, 표에 없으면 `other` |
| `magic` | 앞 바이트로 본 실제 용기(pdf·ole·zip·html·…). `format` 과 어긋나면 flag `format_mismatch` |
| `source`·`rights_ref` | sources.toml 원천 키(둘 다 같은 값, 산출물 안에서 하나) |
| `origin` | `{dataset, subtype, path, archive?, member?, split?}` — dataset = 원천 키, subtype = `record`(텍스트 원천 파일)·`attach`·`annex`·`annex_pdf`(첨부 색인의 `kind`), archive = 첨부 색인의 원래 압축 이름, split = AI Hub 용 자리(계약 판 4 까지 비움. 계약 판 5: 파일 이름·디렉터리로 split 이 정해지는 QA 원천 — 016·151 의 `TL_`/`VL_` 등 — 은 그 파일의 QA 기록 `src_split` 과 같은 값 `train`·`val`·`test`, 그 밖은 비움) |
| `attached_to` | 첨부가 딸린 원천 레코드의 main 문서 id 목록(첨부 색인 `rules` 에서). 텍스트 원천 파일·unindexed 는 빈 목록 |
| `triage` | `{flags[], exclude_reason?, dup_group?, canonical, canonical_of?, convert?, route?, relevance_tier_meta?}` (§5). 이 판에서 `convert`·`route`·`relevance_tier_meta` 는 null |

**`text_jsonl` 한 줄** — Dolma 호환 `{id, text, source, metadata}`

| 필드 | 뜻 |
|---|---|
| `id` | §3 |
| `text` | 방언 v1 Markdown(§4), NFC |
| `source` | sources.toml 원천 키 |
| `metadata.render` | `{dialect: "md-v1", renderer: "ingest.<adapter>", version: "<어댑터 렌더 판>"}` |
| `metadata.doc_kind` | `law_main`·`law_addenda`·`law_annex`·`precedent`·`admrul_main`·`admrul_addenda`·`admrul_annex`. 계약 판 5: `p115_precedent`·`p115_adjudication`(115 SbL 원문)·`mrc016_context`(016 문단 지문). 회차 4 어댑터의 doc_kind 는 §4.6 |
| `metadata.doc_role` (계약 판 5) | `corpus`(원천이 문서로 배포한 본문 — CPT 원천 후보) \| `qa_context`(QA 레코드 안에 함께 실려 온 지문을 한 벌로 뺀 문서 — SFT 지문 붙이기·PII·보존 판정에만, CPT 제외, D2-0061 ④). 계약 판 5 부터 **모든 문서에 적음**(`ingest.doc_role_rule`). 규칙은 §2.3 「doc_role 배정」. 필드가 없는 계약 판 4 산출물은 하류가 corpus 로 읽음(types.toml) |
| `metadata.raw_file_id`·`metadata.raw_sha256` | 이 문서를 만든 원천 파일의 raw_files 행 |
| `metadata.src` | **원천 필드를 원래 이름 그대로**(아래 표). 하류의 판정자는 이 값을 먼저 씁니다(§5) |
| `metadata.amend_tags` | `[{anchor, tag, kind}]`. kind = `inline_tag`(`amend_tags = metadata` 일 때 본문에서 뺀 `<개정 …>`, tag 는 원문 그대로) 또는 `reference_field`(법령 `조문참고자료` 의 `[전문개정 …]` 등 — 원래 별도 필드라 `amend_tags` 값과 무관하게 언제나 여기). anchor 규칙은 §4.1 「개정 꼬리표」 하나 |
| `metadata.nfc` | `{changed: bool, class: cjk_compat_ideograph \| other \| null}` — 분류 규칙은 §2.6 NFC 행(배타) |
| `metadata.triage` | `{flags[], exclude_reason?, dup_group?}` (§5) |

`metadata.src` 에 넣는 원천 필드:

| doc_kind | 필드 |
|---|---|
| `law_*` | `기본정보` 의 스칼라 값 전부(`{content, …코드}` 객체는 `<키>`=content, `<키>코드`=코드로 펼침) + `법령키`. annex 는 그 별표의 `별표키`·`별표번호`·`별표가지번호`·`별표구분`·`별표제목` 추가 |
| `precedent` | 본문 필드(`전문`·`판시사항`·`판결요지`)를 뺀 열 전부: `판례정보일련번호`·`사건명`·`사건번호`·`선고일자`·`선고`·`법원명`·`사건종류명`·`판결유형`·`참조조문`·`참조판례`·`데이터출처명` + 조인한 `사건종류코드`(짝이 없으면 null·`join_unmatched`, 값이 비면 null·`join_empty_values`) |
| `admrul_*` | `행정규칙기본정보` 의 스칼라 값 전부. annex 는 별표 필드 추가 |

types.toml `metadata.source_identity`(pbench `holdout --ids-only` 가 요구, D2-0038)는 이 중 **반드시 있어야 할 식별 필드**를 검사합니다. 그 목록은 원천 고유 어휘라 spine 이 아니라 sources.toml 원천 항목의 `id_fields` 에 있고, 레시피가 파라미터 `id_fields` 로 넘깁니다.

계약 판 5 의 새 doc_kind 의 `metadata.src` 는 §4.6 어댑터 표에 있습니다(원천 필드를 원래 이름 그대로 — 같은 원칙).

**`qa_jsonl` 한 줄**(계약 판 5, 사람 말: QA 기록) — 원천이 배포한 질문·답·라벨을 **해석하지 않고 구조화**합니다. 원문은 복사하지 않고 `doc_ref` 로 위 `text_jsonl` 문서를 가리킵니다. 키의 형·닫힌 목록·kind 별 필수 필드의 정본은 types.toml `[types.qa_jsonl]`(`enums`·`kind_shape`)입니다.

| 필드 | 뜻 |
|---|---|
| `id` | `qa:<source>:<src_item_id>` (§3) |
| `source` | sources.toml 원천 키 |
| `kind` | `free`·`summary`·`boolean`·`choice`·`span`·`unanswerable`·`label`·`relation`·`preference`·`graded`·`prompt_only` — 원천 하위 이름을 어댑터 표(§4.6)대로 옮긴 것 |
| `prompt` | `{question, instruction, options[{text, src_pos}], context_mode}` — 키는 언제나 모두 있음(해당 없으면 null·빈 목록). `options` 는 **원천 순서 그대로**(`src_pos` 0 부터), 섞지 않음. `context_mode` = `embedded`(지문이 QA 레코드 안에 있었음) \| `ref`(원천 문서를 식별자로 가리킴) \| `none`(지문 없음) |
| `answer` | `{text, label, polarity, choice_index, spans[], plausible_spans[], labels[{field, value}], triples[], ranking[{text, src_pos, rank}], grades[{src_pos, label, score}], unanswerable}` — 키는 언제나 모두 있음. kind 마다 값이 있어야 할 키는 types.toml `kind_shape`. `spans`·`plausible_spans` = `{start, end, text}`(doc_ref 문서 text 기준 코드포인트 — §4.5 로 다시 잰 값). 스팬 `text` 는 렌더 문서의 그 구간 글자라 `answer.text`(원천 답 문자열 NFC)와 공백이 다를 수 있음(렌더 판 4 ⑬⑭ 공백 대조) — 원천 값이 다르면 `metadata.src` 에 원래 필드 이름으로 남음(D2-0113 ②). 답 없음 문항의 원천 「그럴듯한 오답 스팬」은 `plausible_spans`(`spans` 는 빈 목록) |
| `evidence` | `[{text, start, end, src_field}]` — 원천의 근거 발췌(115 `summ_contxt`·`summ_pass`, MRC `clue_text`). 문서에서 찾으면 오프셋, 못 찾으면 null + flag `evidence_unlocated` |
| `doc_ref` | `{doc_id, src_key, src_value, resolved}` 또는 null(context_mode = none). `src_key`·`src_value` = 원천 문서를 가리키는 원천 필드와 값(보존 판정이 문서 단위로 따라가는 열쇠). 짝 문서가 이 실행에 없으면 `resolved = false`·`doc_id = null` + flag `doc_ref_unresolved` |
| `group_id` | 한 원문에 딸린 QA 묶음(같은 문단·같은 원천 레코드) — `<source>:<묶음 키>`, 묶음 키는 어댑터 표 |
| `metadata.subset` | 어댑터의 하위 이름(파일 묶음·QA 유형, 어댑터 표의 닫힌 목록) |
| `metadata.src` | 원천 필드를 원래 이름 그대로(스칼라·스칼라 목록. 중첩 객체는 잎 이름으로 펴고, 잎 이름이 겹치면 `<부모>.<잎>`). 원천 오프셋(`answer_start` 등)도 원래 값으로 여기 |
| `metadata.src_split` | `train`·`val`·`test`·`none`(원천이 split 을 주지 않음)·`unknown`(줬으나 이 사본에서 복원 못 함). **기록만** — 학습·평가 배정은 pbench 가 문서·사건 단위로(D2-0061 ②, config `qa.source_split = record_only`). AI Hub 원천에서는 `test` 가 나오지 않음 — 설명서의 학습 80·검증 10·테스트 10 중 테스트 10% 가 배포되지 않음[추론](배포분 = 하위마다 선언의 90.0%, D2-0077 ②④). 값은 다른 원천을 위해 둠 |
| `metadata.src_item_id` | 원천 문항 id. 없으면 `<원천 레코드 키>:<원천 목록 안 위치, 1부터>`(어댑터 표) |
| `metadata.origin_method` | `human`·`llm_permitted`(계약 판 6)·`llm_assisted`·`unknown` — 파라미터 `origin_method`(sources.toml 원천 항목) 그대로. unknown = 설명서 미확보 또는 설명서에 작성 주체 미기재(D2-0077 ①; 그 자체로 제외 아님 — 설명서를 확인했어도 작성 주체가 없으면 unknown), llm_permitted = LLM 생성이고 생성 모델 약관이 출력 사용을 허용함을 사람이 확인한 원천(D2-0068 ①③ — 「생성 출처 불명」이 아니므로 `qa.unknown_origin` 대상 아님), llm_assisted = 모델 생성·보조가 드러났으나 생성 모델·약관을 확인하지 못한 원천 — prep 이 config `qa.unknown_origin` 으로 학습·평가에서 뺌(D2-0061 ⑦; 지금 RAG·RLHF) |
| `metadata.origin_model` (계약 판 6) | 생성 모델 이름(str) ⇔ `origin_method = llm_permitted`, 그 밖에는 null — 파라미터 `origin_model`(sources.toml 원천 항목) 그대로(D2-0068 ① 「레코드마다 생성 모델명」). 한 원천 안에서 레코드마다 생성 모델이 다른 원천은 그 어댑터 계약이 원천 필드에서 읽는 규칙을 더함(지금 해당 원천 없음) |
| `metadata.raw_file_id`·`metadata.raw_sha256` | 이 기록을 만든 원천 파일의 raw_files 행 |
| `metadata.offset_method` | `mapped`·`searched`·null — 오프셋을 옮긴 방법(§4.5). **기록 하나에 하나**: 그 기록의 오프셋(답 스팬·그럴듯한 오답 스팬·근거) 중 하나라도 `searched` 면 `searched`, 모두 `mapped` 면 `mapped`(가장 약한 방법으로 접음), 오프셋이 하나도 없으면 null. `ingest.qa_offset_recheck` 가 이 규칙으로 다시 계산 |
| `triage` | `{flags[], exclude_reason, dup_group}` (§5.2) |

**QA 기록은 CPT 본문이 아닙니다.** Q·A 문자열은 CPT 에 들어가지 않고(D2-0052), SFT·RL·선호·평가로만 갑니다(prep `clean_qa_jsonl` → derive). 지문도 QA 레코드 안에서 온 것(`qa_context`)은 CPT 에 쓰지 않습니다(D2-0061 ④).

### 2.3 파라미터

스키마의 정본은 pydantic 모델 `RegisterParams` 이고 tool.toml `[parameters]` 는 그 생성물입니다(§7). 값은 레시피. 요약:

| 이름 | 값 | 어디서 오나 |
|---|---|---|
| `source` | sources.toml 원천 키 | recipe `source_entry` |
| `adapter` | 등록된 어댑터 이름(구현: law·precedent·admrul·p115·mrc016) | sources.toml `adapter` |
| `inputs` | corpus_dir 기준 glob 목록 | sources.toml `location` |
| `attachments` | `{index, base, scan}` 또는 없음(admrul 만). index = 첨부 색인, base = 색인 path 의 기준, scan = unindexed 를 찾는 디렉터리 | sources.toml `attachments` |
| `join` | `{index, key, source_key, fields}` 또는 없음(precedent 만) | sources.toml `join` |
| `id_fields` | `[{doc_kind, field, nullable}]` — metadata.src 에 반드시 있어야 할 식별 필드 | sources.toml `id_fields` |
| `rights` | 행위 10개(spine `RIGHT_ACTIONS` — 판 7 에서 serve_passage·cross_border_process·release_weights 추가) → deny/poc_only/allow, 없는 키 = deny. **캐시 키에 들어감** — 권리를 바꾸고 다시 돌리면 새 산출물(새 rights)이 생기고, 기존 산출물은 불변으로 남아 그 하류에 STALE(권리 변경)이 붙음(설계 §7, D2-0031 ③) | sources.toml 행위 값 |
| `amend_tags` | `metadata` \| `inline`. law·admrul 에 필수, 그 밖의 어댑터는 값 없음 | config `convert.amend_tags`(추천 metadata, Q2-010) |
| `history_versions` | `include` \| `register_only`. admrul 에 필수, 그 밖의 어댑터는 값 없음. 행정규칙 연혁 판(원천 필드 `현행여부 = N`)을 `register_only` 면 raw_files 에만 등록(`exclude_reason = noncurrent_version`)하고 그 레코드의 문서(main·부칙·별표)를 내지 않음, `include` 면 문서를 내고 flag `noncurrent_version` 만 붙임(§5) | config `sources.use.admrul_history_versions`(사람 결정 D2-0058 ③ = register_only) |
| `split_restore`·`route_assignment`·`relevance_meta` | 이 판은 `none` 만 | 도구 기본값 |
| `log_level`·`num_workers` | 결과에 영향 없음(캐시 키에서 제외) | 도구 기본값 |

**계약 판 5 파라미터**(회차 3 에서 `RegisterParams` 에 더하고 `toolspec --write` 로 `[parameters]` 를 다시 생성함. 확장 키 `adapters`·`implemented` 는 모델의 `json_schema_extra`):

| 이름 | 값 | 쓰는 어댑터 | 어디서 오나 |
|---|---|---|---|
| `adapter`(확장) | enum 에 `p115`·`p019`·`p114`·`mrc016`·`mrc151`·`rlhf`·`trustbench` 를 더함(`implemented` 는 구현된 것만) | — | sources.toml `adapter` |
| `qa_extract` | `all` \| `police_only` \| `metadata_only`, nullable. **구현: `all`** = 그 원천의 QA 를 전부 QA 기록으로(D2-0061 ①). `police_only`·`metadata_only` 는 config 의 대안값 자리(고르면 `param_value_not_implemented`). 범위 밖은 이 값이 아니라 아래 두 파라미터로 | `[adapters].produces_qa` 의 어댑터에 필수, 그 밖에는 값 없음 | config `qa.collect` — recipe `params_from_config` |
| `origin_method` | `human` \| `llm_assisted` \| `unknown`(계약 판 6 에서 `llm_permitted` 추가 — 아래 표) — 모든 QA 기록의 `metadata.origin_method` 로 그대로 | QA 어댑터에 필수 | sources.toml `origin_method`(사람이 설명서 확인 전에는 `unknown`. 정정 2026-10-17: 설명서를 확인했어도 작성 주체가 적혀 있지 않으면 `unknown` — D2-0077 ①) |
| `qa_id_fields` | `[{subset, field, nullable}]` — `metadata.subset` 별로 `metadata.src` 에 반드시 있어야 할 원천 식별 필드(types.toml `qa.source_identity`). `id_fields`(문서용, doc_kind 별)와 같은 뜻을 QA 의 하위 단위로 | QA 어댑터 | sources.toml `qa_id_fields` |
| `out_of_scope_subsets` | 하위 이름 목록(어댑터 표의 닫힌 목록) 또는 `["all"]`(원천 전체), 기본 빈 목록 — 원천 항목이 과제 범위 밖으로 적은 하위(D2-0061 ①: 019 약관 = `["terms"]`, 114 세법 지식관계 = `["all"]`). **파일 단위로 판정되는 하위만** 쓸 수 있음(raw_files 행이 파일 단위라 「등록만」 표시를 파일에 붙이므로 — 어댑터 표의 하위가 파일 안 단위면 `params.subsets_known` 이 거부) | 하위 이름이 있는 어댑터 | sources.toml `out_of_scope_subsets` |
| `out_of_scope_mode` | `register_only` \| `include`, nullable. **구현: `register_only`** = 그 하위의 레코드를 raw_files 에만 등록(`exclude_reason = out_of_scope`)하고 문서·QA 기록을 내지 않음. `include`(내고 flag `out_of_scope` 만)는 **이 판 미구현** — 고르면 `param_value_not_implemented`(표시 재계산 `triage_recheck` 까지 함께 지어야 해서 범위 밖 하위가 있는 019·114 어댑터와 같이 회차 4). `out_of_scope_subsets` 가 비지 않으면 필수, 비면 값 없음 | 위와 같음 | config `qa.out_of_scope`(D2-0061 ① = register_only) |

- `history_versions`(D2-0058 ③)와 같은 모양입니다: 「등록만」은 raw_files 의 사유 표시로 남기고 문서를 내지 않습니다 — 문서로 내고 표시만 하면 하류가 표시를 빠뜨리는 순간 범위 밖 자료가 학습에 섞입니다.
- 원천 split 은 파라미터가 아니라 **어댑터 규칙**으로 기록합니다(§4.6 의 「src_split」 열: 파일 이름 `TL_`/`VL_`, 원천 디렉터리, 원천 필드). 원천이 split 을 줬으나 corpus 사본에서 사라진 원천(115 쟁점 QA)은 `unknown` 이고, corpus 안에 고정한 zip 멤버 목록·CRC 매니페스트로 복원하는 일은 `split_restore = zip_crc_manifest`(T-15)의 몫입니다 — 그 매니페스트가 115 에는 아직 corpus 에 없습니다(2026-10-16 ㉠: `source/MANIFEST.tsv` 는 형사법·행정법·019·신뢰성 벤치에만).
- 원천 split 을 믿지 않는 까닭: 공식 split 이 같은 문서를 Train·Val 로 가릅니다(016 Val 문서 97.1% 가 Train 에도, `docs/research/2026-10-16_qa-data.md` §1.1 ②). 그래서 ingest 는 기록만 하고 flag `split_conflict` 와 measure `qa_split_conflict_docs` 로 그 크기를 보입니다.

**계약 판 6 파라미터**(2026-10-16 — `RegisterParams` 에 반영했고 tool.toml `[parameters]` 는 `toolspec --write` 로 다시 생성한 판 6 모양):

| 이름 | 값 | 쓰는 어댑터 | 어디서 오나 |
|---|---|---|---|
| `origin_method`(확장) | enum 에 `llm_permitted` 를 더함 → `human` \| `llm_permitted` \| `llm_assisted` \| `unknown`. `llm_permitted` = LLM 이 만든 공개 데이터 중 **생성 모델 약관이 출력 사용을 허용함**을 사람이 확인한 것(D2-0068 ①③: Qwen·Gemma 계열 등 허용, GPT·Claude·Gemini·Llama 출력 유래는 쓰지 않음 — 판단 규칙의 정본은 sources.toml 머리) | QA 어댑터에 필수(계약 판 5 와 같음) | sources.toml `origin_method` |
| `origin_model` | 생성 모델 이름(비지 않은 문자열), nullable. 모든 QA 기록의 `metadata.origin_model` 로 그대로. `origin_method = llm_permitted` 일 때만 필수, 그 밖에는 값 없음(`param_not_applicable`) | QA 어댑터(`llm_permitted` 일 때) | sources.toml `origin_model`(spine 이 원천 항목에서 옮기는 키에 추가 — spine 쪽 요구) |

**계약 판 7 안건 — 파일럿 표준 옵션 `sample`**(설계 원칙 10 D2-0093, 설계 §2.3 규칙 9·§11). **확정 문안은 §12.4(2026-10-18, 4b 에서 구현)** — 아래는 옛 초안이고 두 곳이 어긋나면 §12.4 가 맞습니다(바뀐 것: 고르는 순서가 내용 sha256 순 → 경로 sha256 순, `fraction` 범위 0 < p < 1 → 0 < p ≤ 1, join·split 색인은 표본 파일이 가리키는 것만 → 전부 읽고 짝짓기만 표본 레코드로(첨부는 표본 레코드의 색인 행만 — 그대로), 메모리 외삽은 선형 → 기본은 늘리지 않음(단계마다 주석), 표본 목록을 measures 에 따로 두지 않고 raw_files 행이 그 목록, measure 이름 `ingest.sample`·`ingest.extrapolated_full`·`ingest.peak_rss_mb`, 표본 실행의 status 파일 `status.sample.json`):

| 이름 | 값 | 쓰는 어댑터 | 어디서 오나 |
|---|---|---|---|
| `sample` | 없음(전체 — 기본) \| `{files: N}` \| `{fraction: p}`(0 < p < 1). 파일럿 실행: `location` 에서 찾은 원천 파일 가운데 **sha256 오름차순**(경로 순서가 아니라 내용 해시 순 — 디렉터리 하나에 몰리지 않고 결정적)으로 앞의 N개(또는 ⌈p × 전체⌉개)만 등록·렌더. 첨부(admrul)·join(precedent) 색인과 split 복원 색인은 표본 파일이 가리키는 것만. **결과에 영향을 주므로 캐시 키에 듦**(`log_level`·`num_workers` 와 다름) — 파일럿 산출물과 전체 산출물은 다른 derivation_key 라 서로 재사용되지 않음 | 모든 어댑터 | 실행 옵션 `--sample files:<N>\|fraction:<p>`(레시피 값이 아님 — 이름·값 꼴의 정본은 설계 §11 실행기 행; 진입 명령은 spine 이 생기면 `pmodel run <단계> --sample …`, 그 전에는 도구 직접 호출 `python -m pmodel_ingest register … --sample …` — spine 이 같은 run 의 파라미터에 얹어 넘김). ★ 지금은 미구현(판 7) |

- **같은 검사**: precheck·postcheck 는 전체 실행과 같은 목록을 돌립니다. 바뀌는 것은 「전수」의 모집단 하나 — `raw_files` 의 수지 대사(location 의 파일 전수 등록)는 **표본 목록 전수**로 대조하고, 표본 목록(경로·sha256)을 `measures.json` 에 남겨 postcheck 가 다시 셉니다. census 의 원천 선언값 대조(예: 배포분 = 선언의 90%)는 파일럿에서 알림으로만(표본이라 비율이 맞지 않음).
- **외삽 기록**: 파일럿 manifest 의 measures 에 `pilot_sample`(files·fraction·전체 파일 수·표본 바이트 비율), `elapsed_s`·`peak_rss_mb`, `extrapolated_full_elapsed_s`·`extrapolated_full_peak_rss_mb`(바이트 비율로 선형 외삽 — 외삽식 이름도 함께). 전체 실행의 실측이 외삽의 2배를 넘으면 멈추고 원인을 보는 규칙(D2-0093 ⑤)은 spine 의 알림 몫이며 ingest 는 값만 냅니다.
- **하류 차단**: 표본 산출물의 `resolved_config` 본문(산출물 디렉터리 — manifest 가 가리킴)에 `sample` 이 남으므로 소비 도구 precheck 가 전체 실행의 입력으로 받지 않고 spine 은 승격을 받지 않음(설계 §2.3 규칙 9) — ingest 는 값만 정확히 남기면 됨.
- `--stop-after-chunks`(재개 시험용 숨은 인자, §11.6 2)와 다릅니다 — 그것은 중단·재개 시험이고 `sample` 은 끝까지 도는 작은 실행입니다.

**doc_role 배정**(계약 판 5, D2-0061 ④ — `ingest.doc_role_rule` 이 다시 계산해 대조):

| 문서 | doc_role | 근거 |
|---|---|---|
| law·precedent·admrul 의 모든 문서 | `corpus` | 원천이 문서로 배포한 본문 |
| 원천이 **독립 문서 파일로 따로 배포한 전문** — 115 SbL 원문(판례·재결례), AI Hub 형사법·행정법 원천 CSV(회차 4), 019 원천 XML(회차 4, [해석]) | `corpus` | QA 가 식별자로 가리킬 뿐인 원천 문서(D2-0061 ④ [해석]). 보존 문서는 차단목록 ID 층이 사건 단위로 뺌 |
| **QA 레코드 안에 함께 실려 온 지문** — 016·151 MRC 문단, 민사법 LLM 레코드의 `sentences`(회차 4) | `qa_context` | 한 벌로 접어(§4.5 ③) SFT 지문 붙이기·PII·보존 판정에만. CPT 제외 |
| RAG 문서의 청크(회차 4d) | `qa_context`(**확정 — 사람 결정 D2-0099 ①, Q2-047 닫힘: 예외 없음**) | 청크 `contents[{text, QA[]}]` 는 016 문단 `paragraphs[{context, qas[]}]` 과 같은 배포 구조라 규칙상 qa_context(그래야 `qa.embedded_context_role`·`ingest.doc_role_rule` 로 다시 계산됨). 그런데 기존 계획(config `sources.use.rag_briefing`·`council_minutes`, training-volume T2·T3)은 이 본문을 CPT 원천으로 둠 — 이 예외를 사람이 두지 않기로 함(D2-0099 ①) — 같은 본문은 `aihub_121_corpus`(말뭉치 원본 — 청크 본문의 83% 가 문자 단위로 같음, D2-0080 ⑦)의 corpus 문서로 CPT 에 들어가고, `rag_briefing`·`council_minutes` 가 가리킬 재료도 그 원본(config `rag_qa` 주석, prep·mix 계약) |

판정자는 원천의 **배포 구조**(문서가 독립 파일·독립 레코드로 왔나, QA 레코드의 필드로 왔나)이고 내용 휴리스틱을 쓰지 않습니다. 같은 지문이 corpus 문서로도 있으면(예: 민사법 지문 = 판례 정본) 정확·근접 중복은 prep 이 사건 레지스트리·dedup 으로 처리합니다 — ingest 는 표시만 합니다(§5).

### 2.4 경계 검사

**시작 전(precheck)** — 실패 항목을 한 번에 모아 보고하고 종료코드 2. 항목마다 「무엇이 없고, 어디서 만들며, 어떤 명령으로」를 적습니다.

| 항목 | 설계 §2.4 | 뜻 |
|---|---|---|
| `params.outdated` | ⑥ | 제거·개명 키 거부. spine 이 도구 호출 전에 적용. 도구 단독 실행은 pydantic forbid 가 같은 키를 거부 |
| `params.schema` | ⑥ | RegisterParams 검증 |
| `params.implemented` | ⑥ | adapter·split_restore·route_assignment·relevance_meta·qa_extract·out_of_scope_mode 가 이 판에서 구현된 값(tool.toml `[parameters]` 의 `implemented` — 지금 out_of_scope_mode 는 `register_only` 만). 실패 = `param_value_not_implemented`(어댑터는 `adapter_not_implemented`) |
| `params.adapter_applicability` | ⑥ | 어댑터가 쓰는 파라미터에만 값(amend_tags = law·admrul, history_versions = admrul, attachments = admrul, join = precedent; 계약 판 5: qa_extract·origin_method = QA 어댑터에 필수, qa_id_fields = QA 어댑터만, out_of_scope_mode ⇔ out_of_scope_subsets 가 비지 않음; 계약 판 6: origin_model ⇔ origin_method = llm_permitted) — 해시에 든 필드는 도구가 읽음(§6.6) |
| `params.subsets_known` (계약 판 5) | ⑥ | `out_of_scope_subsets`·`qa_id_fields` 의 하위 이름이 그 어댑터의 닫힌 하위 목록(§4.6) 또는 `all` 안, 그리고 `out_of_scope_subsets` 의 하위는 §4.6 에서 **파일 단위**로 적힌 것만 — 오타가 「범위 밖 없음」으로 조용히 통과하지 않게. 실패 = `param_not_applicable` |
| `inputs.globs_resolve` | ② | glob 마다 파일 ≥ 1, admrul 의 첨부 index·base·scan, precedent 의 join.index 존재 |
| `inputs.schema_probe` | ② | parquet 은 모든 파일의 열 목록, JSON 은 정렬한 첫·끝 파일의 최상위 키. 계약 판 5: 하위가 여럿인 QA 어댑터(115 처럼 한 디렉터리에 세 모양)는 하위마다 첫·끝 파일, CSV 는 머리 줄의 열 이름. 어댑터별 확인 키와 016 의 예외(머리 65,536 바이트만)는 표 아래 |
| `rights.store_allowed` | ④ | `rights.store` ∈ {allow, poc_only}. download 는 collect 의 일이라 보지 않음. poc_only 가 지금 과제 목적(config `project.purpose`)에서 허용되는지는 도구가 아니라 **spine 이 레시피 해석 때** 판단(purpose = deploy 면 그 run 을 막음) — 도구는 공용 설정을 읽지 않음(§2.3 규칙 2) |
| `rights.actions_known` | ④ | 행위 이름·값이 닫힌 목록 안 |
| `env.python_deps`·`env.offline`·`env.disk_free` | ⑦ | pyarrow·zstandard, 출력 여유 공간(첨부는 복사하지 않으므로 텍스트 원천 크기 기준). `env.offline` 은 알림 항목(실패하지 않음) — 오프라인 env 를 보고하고 실행은 그 값을 스스로 켬. ingest 의 지금 명령(register)은 네트워크를 쓰지 않습니다(tool.toml `network = false`). 수집기를 collect 명령으로 이식할 때 명령별 `network` 표기와 `network_required` 오류를 함께 들입니다 |
| `output.dir_writable`·`output.by_key` | ⑧ | 같은 derivation_key 완성본이 있으면 실행하지 않고 돌려줌, partial 이면 재개. 그 완성본의 파일이 manifest 와 다르면(옮기다 깨짐·손으로 고침) 재사용하지 않고 `artifact_check_failed` 로 멈춤(precheck 실패, 종료코드 2) |
| (해당 없음) | ①③⑤ | 입력 산출물·간선 제약·철회 상류가 없음 |

**`inputs.schema_probe` 의 어댑터별 확인**(계약 판 6 에서 본문으로 올림 — 회차 3 구현이 정한 것, D2-0069 ⑧). 실패는 모두 `input_schema_mismatch`.

| 어댑터 | 볼 파일 | 확인 |
|---|---|---|
| `law`·`admrul` | 정렬한 앞·뒤에서 각각 **읽히는 첫 파일**(빈 응답 스텁·깨진 파일은 건너뜀, 앞뒤 200개까지 — 스텁 하나가 원천 전체를 막지 않게) | 최상위 객체에 `법령`(law)·`AdmRulService`(admrul). 둘 다 못 찾으면(전부 스텁·깨짐) 형식 문제가 아니라 데이터 문제라 여기서 멈추지 않고 실행의 `no_documents` 로 |
| `precedent` | 모든 parquet 파일 | 스키마에 §2.1 의 열 14개가 모두 있음 |
| `p115` | 하위(파일 이름 — `SbL_`·`Other_`·그 밖)마다 정렬 첫·끝 파일 | 쟁점 QA = 최상위 `info`·`jdgmnInfo`, 질의회신 = `id`·`question`·`answer`, SbL = `사건번호` + `판례일련번호`·`행정심판재결례일련번호` 중 하나 이상 |
| `mrc016` | 모든 파일의 이름 + 하위마다 정렬 첫·끝 파일 | 이름이 `{TL,VL}_<하위>.json`(하위 = §4.6 닫힌 목록)이고, 파일이 수백 MB 라 **전체를 파싱하지 않고 머리 65,536 바이트 안에 최상위 `"data": [` 가 있는지만** 봄. 위의 「최상위 키」 확인보다 약한 확인입니다 — 나머지 형식(`data[]` 원소의 키)은 raw 단계의 전체 파싱이 레코드 `parse_error` 로 표시합니다(시작 전 검사가 전량 파싱을 두 번 하지 않게) |

**종료 시(postcheck)** — 산출물마다. 통과해야 manifest 를 씁니다. 목록은 types.toml 의 `checks ∪ requires` 전부 + 도구 고유 + 공통입니다(tool.toml `[[produces]].postcheck`).

| 산출물 | 타입에서 온 것 | 도구 고유 |
|---|---|---|
| raw_files | 샤드 규약·줄 파싱·필수 필드·id 유일·id 순서·경로 NFC 상대·닫힌 목록·rights_ref 단일·정본 짝·경로 일관 + 하류(convert) 요구 `entry.files_exist_size_match` | `ingest.census_closure`(입력 파일 = 행; 첨부 색인 행 = 짝지은 행 + 디스크에 없는 행; 첨부 디렉터리 파일 = 짝지은 파일 + unindexed), `ingest.sha256_from_bytes`, `ingest.raw_triage_recheck`(파일 앞 바이트·이름·색인만으로 magic·flags·exclude_reason·canonical 짝을 다시 계산해 기록값과 같음. 예외: `noncurrent_version` 은 원천 레코드의 `현행여부` 필드와 resolved_config 의 `history_versions` 로, 계약 판 5 의 `out_of_scope` 는 어댑터 표의 하위 판정(파일 단위)과 resolved_config 의 `out_of_scope_subsets`·`out_of_scope_mode` 로 다시 계산) |
| text_jsonl | 샤드 규약·줄 파싱·필수 필드·id 유일·id 순서·NFC·비지 않음·render·triage 모양·doc_role 값(계약 판 5) + 하류 요구 `metadata.source_identity`(pbench)·`dialect.md_v1_syntax`(prep) | `ingest.raw_file_ref`, `ingest.record_document_closure`(law·precedent·admrul: main 문서 + 파싱 실패 + 빈 응답 스텁 + 연혁 판 제외 + 범위 밖 제외 = 읽은 레코드; QA 어댑터는 부등식만 — 문서를 낸 레코드 + 제외 레코드 ≤ 읽은 레코드, 등식은 qa 쪽 `ingest.qa_record_closure`), `ingest.triage_recheck`(출력의 text·metadata·parent raw_files 만으로 triage 표시를 다시 계산해 기록값과 같음 — 스텁·빈 본문이 표시 없이 남거나 없는 표시가 붙으면 실패), `ingest.whitespace_rule`(§4.1), `ingest.render_identity`, `ingest.doc_id_rule`, `ingest.doc_role_rule`(계약 판 5: 모든 문서에 doc_role, §2.3 배정 규칙으로 재계산한 값과 같음) |
| qa_jsonl (계약 판 5) | 샤드 규약(`records/`)·줄 파싱·필수 필드·id 유일·id 순서·NFC·닫힌 목록·kind 별 모양·원래 위치 순열·doc_ref 모양·doc_ref 해결(parent text 에 문서 있음)·스팬 대조(parent text 의 `text[start:end] == span.text`, 전수) + 하류 요구 `qa.source_identity`(pbench)·`qa.embedded_context_role`(mix 의 CPT 제외 — embedded 레코드의 문서는 qa_context) | `ingest.raw_file_ref`, `ingest.qa_item_closure`(읽은 QA 문항 = QA 기록, 제외 표시 포함), `ingest.qa_record_closure`(QA 어댑터의 레코드 수지 — 문서 또는 QA 기록을 낸 레코드 + 파싱 실패 + 스텁 + 연혁 판 + 범위 밖 + 아무것도 내지 않은 레코드(`qa_records_without_output`) = 읽은 레코드; text 단계엔 qa 가 없어 등식은 여기서, text 쪽 `record_document_closure` 는 QA 어댑터에서 부등식만), `ingest.qa_id_rule`, `ingest.qa_triage_recheck`, `ingest.qa_offset_recheck`(원천 오프셋에서 §4.5 대로 다시 옮긴 값 = 기록값 — 같은 글자를 다른 자리에서 찾은 것을 잡음), `ingest.qa_context_documents`(qa_context 문서는 모두 embedded QA 기록이 가리킴 — 고아 지문 없음) |

공통: `artifact.measures_present`·`artifact.resolved_config`·`artifact.files_listed`. 각 검사의 정확한 정의는 타입에서 온 것은 types.toml 의 그 줄 주석, `ingest.*`·`artifact.*` 는 tool.toml 의 그 줄 주석입니다. `artifact.measures_present` 는 measures.json 의 키 집합이 `[measures].names` 와 **같음**을 봅니다(빠져도, 남아도 실패).

### 2.5 오류

| 이름 | 언제 | 회복(메시지 셋째 줄) |
|---|---|---|
| `input_missing` | glob 이 비었음 | 레시피의 sources.toml 그 원천 location·pmodel.toml corpus_dir 확인. 원천 파일이 이 기계에 없으면 지금 저장소에는 수집기가 없으므로 원천을 가진 기계에서 corpus_dir 아래 같은 상대경로로 옮겨 오고, raw 산출물의 content_id 가 원래 기계와 같은지로 대조. 수집기 이식은 계획 T-05(spine 이 생기면 `pmodel run collect`) |
| `input_schema_mismatch` | 형식 머리가 다름 | 수집 판 확인, 형식이 바뀌었으면 어댑터를 고친 새 판 |
| `adapter_not_implemented` | 자리만 있는 어댑터 | 레시피의 config.local.yaml 에서 그 원천의 `sources.use` 를 false 로 또는 레시피 recipe.yaml 의 run 을 뺌. 구현된 어댑터 목록은 tool.toml `[adapters].implemented` 한 곳에만 있고 회복 문구에 옮기지 않음(D2-0071 ③) |
| `param_value_not_implemented` | 자리만 있는 파라미터 값 | `none` 으로(계약 판 5: `qa_extract` 는 `all` 로 — config `qa.collect`; `out_of_scope_mode` 는 `register_only` 로 — config `qa.out_of_scope`, `include` 는 회차 4) |
| `rights_store_denied` | store 가 없거나 deny | 지금: `--recipe` 로 준 레시피의 sources.toml 그 원천 항목에 store 를 적음(값은 사람 결정, 근거 번호를 basis 에). spine 이 생기면 `pmodel decide` 원천 권리 입력 |
| `disk_full` | 여유 부족 | 공간 확보 또는 output_dir 이동 |
| `no_documents` | 레코드를 하나도 못 읽음 | measures·logs 로 원천 확인 |
| `postcheck_failed` | register 실행 중 새 산출물의 계약 검사 실패(manifest 를 쓰지 않음) | 결정적 도구라 그대로 재실행하면 같은 실패 — status.json 의 실패 항목을 담당자(도구 결함 → 도구 관리자·저장소 이슈, 원천 결함 → 원천을 마련한 담당)에게 넘기고 고친 판으로 재실행 |
| `artifact_check_failed` | 이미 있는 산출물이 검사를 통과하지 못함 — ① 단독 재검사(`postcheck --artifact`) 실패(status.json 을 쓰지 않음, 종료코드 1) ② 재사용하려던 완성본이 manifest 와 다름: precheck `output.by_key` 에서 걸리면 precheck 실패(종료코드 2), 실행 중 재대조에서 걸리면 실행 실패(종료코드 1) — ②는 register 실행이라 status.json 을 씀 ③ 부모를 먼저 은퇴함: 재검사가 manifest 의 parent 를 output 에서 찾지 못함 | 산출물은 고치지 않음(불변). 옮기다 깨졌거나 손으로 고쳤으면 은퇴(먼저 `uv run --offline python -m pmodel_core.retire output/ingest/<이름>/<12자>` 점검 — 통과하면 `output/_retired/ingest/<이름>/` 로 이동) 후 같은 레시피로 다시 만듦, 원천을 옮긴 기계면 `--corpus-dir`, 도구 판이 다르면(manifest `producer.tool_version`) 지금 도구로 다시 만들어 비교. ② 는 같은 내용이 같은 자리로 가므로 그대로는 다시 만들 수 없음 — 메시지의 그 완성본을 은퇴(먼저 `uv run --offline python -m pmodel_core.retire <그 디렉터리>` 점검)하고 같은 명령을 다시 실행. ③ `output/_retired/ingest/<이름>/` 에 그 부모가 있으면 되돌리거나(`mv output/_retired/ingest/<이름>/<12자> output/ingest/<이름>/`) 이 산출물도 은퇴(회복 문구가 ①②③ 을 나눠 적음; 은퇴 점검 끝 코드는 아래 「은퇴 점검 끝 코드」) |

**은퇴 점검 끝 코드**(`uv run --offline python -m pmodel_core.retire <산출물 디렉터리>`, 정본 `docs/tools/spine.md` 「은퇴 점검」): 끝 코드 **0** = 옮겨도 계보가 안 끊김(통과) · **1** = 막힘(자식 있음 — 자식부터 은퇴. 대상 없음·manifest 를 읽지 못함도 1, 화면의 「막힘 —」 뒤 사유를 봄) · **2** = 입력 오류(인자·output 위치) · **3** = 이미 은퇴됨(옮길 것 없음 — 장부 줄만 남았거나 `_retired/` 안의 경로를 줌) · **4** = 지금 쓰는 산출물(`status.json` 이 가리킴 — 옮기지 않음. 사람이 정말 빼기로 했을 때만 `--allow-current` 를 붙여 다시 점검). `--allow-current` 로 다시 점검해 끝 코드 0 이면 ③ 처럼 옮기고, 그 원천을 다시 쓸 때는 같은 register 를 다시 돌려 새로 만듭니다(그대로 두면 `status.json` 이 옮긴 자리를 가리킨 채 남음). 그래서 qa → text → raw 순서(자식부터)로 점검·이동합니다.
| `param_invalid` | 스키마 위반·없어진 키 | 메시지의 키 이름·이주 안내대로 config.local.yaml·recipe.yaml 수정 |
| `param_not_applicable` | 어댑터가 안 쓰는 파라미터에 값, 또는 필요한 값 없음(amend_tags·history_versions·attachments·join; 계약 판 5: qa_extract·origin_method·qa_id_fields·out_of_scope_mode; 계약 판 6: origin_model ⇔ origin_method = llm_permitted), 하위 이름이 어댑터 표에 없음 | recipe.yaml 의 그 run(params_from_config) 또는 sources.toml 의 그 원천 항목(origin_method·origin_model·qa_id_fields·out_of_scope_subsets) 수정, 하위 이름은 §4.6 표에서 확인 |
| `rights_unknown_action` | 행위 이름·값이 목록 밖 | sources.toml 오타 수정 |
| `env_missing_dependency` | pyarrow·zstandard 없음 | 저장소 루트에서 `uv sync`(spine 이 생기면 `pmodel setup`) |
| `paths_unknown` | corpus_dir·output_dir 를 모름(인자·환경변수·pmodel.toml 모두 없음, 또는 pmodel.toml 에 모르는 키) | pmodel.toml 에 corpus_dir·output_dir 를 적거나 `--corpus-dir`·`--out` |
| `internal_error` | 예상 못 한 예외(도구 결함). commit 단계에서 spine 이 계보(`parents_in_run` 과 manifest `parents` 의 어긋남 등)를 거부한 것도 이 이름 — 도구가 스스로 지은 manifest 가 틀린 것이라 사용자가 고칠 값이 없음(D2-0075 ⑥ 판정, 계약 판 7 §12.8 ⑤) | status.json traceback 을 도구 관리자(저장소 이슈)에게 |
| `output_not_writable` | output_dir 에 쓸 수 없음 | pmodel.toml output_dir·권한 확인 |

precheck 실패는 종료코드 2, 실행·postcheck 실패는 1 입니다. **status.json 은 실제 실행만 씁니다** — 시작 전 검사만(`--precheck-only`)은 status.json 을 만들거나 바꾸지 않고 결과를 화면과 종료코드(통과 0, 실패 2)로만 알립니다. 점검만 했다고 마지막 실행의 기록(어디에 산출물이 있나)이 지워지면 안 되기 때문입니다. **status.json 규약**: precheck 실패면 `error_type = "precheck"` 이고 `failures = [{item, error, message}]`(error 는 위 표의 이름), 실행·postcheck 실패면 `error_type` = 위 표의 이름 하나. 표에 없는 이름은 쓰지 않습니다(예상 못 한 예외는 `internal_error`). 레코드 하나가 깨진 것은 오류가 아니라 표시입니다 — 도구는 비율이 크다고 멈추지 않습니다(판정은 spine, C3).

### 2.6 measures (census)

이름 목록의 정본은 tool.toml `[measures].names` 이고 전부 필수입니다. **이름 접두**: 모든 measure 이름은 도구 이름 + 점(`ingest.`)으로 시작합니다 — `measures.json` 의 키도 `ingest.documents` 꼴이고, 이 문서의 표는 접두를 줄여 `documents` 로 적습니다. **값의 뜻: `null` = 재지 않음(이 원천·산출물에 해당 없음), `0` = 쟀더니 0**, dict 측정은 잰 경우 빈 dict 가 「쟀는데 없음」. **null 이 되는 경우는 닫힌 목록입니다**(tool.toml `[measures]` 주석이 정본): ① 자기 쪽이 아닌 measure ② `attach_*` ⇔ 파라미터 `attachments` 없음 ③ `join_*` ⇔ `join` 없음 ④ `render_amend_tags_moved` ⇔ `amend_tags` 없음(판례 — `inline` 이면 0) ⑤ `records_history_excluded` ⇔ `history_versions` 없음(법령·판례 — `include` 면 0) ⑥(계약 판 5) `records_out_of_scope_excluded` ⇔ `out_of_scope_subsets` 가 빔(`include` 면 0) ⑦(계약 판 8 — §13.6) `route_counts`·`convert_counts` ⇔ `route_assignment = none`, `relevance_tier_meta_counts` ⇔ `relevance_meta = none`, `meta_join` ⇔ `meta_index` 없음 — 모두 **파라미터로** 정함(데이터로 정하지 않음). 그 밖의 measure 는 자기 쪽에서 언제나 값을 가집니다(그 구조가 없는 어댑터의 `render_*` 도 0). **산출물별 쪽**: 모든 산출물(raw_files·text_jsonl·계약 판 5 의 qa_jsonl)의 measures.json 은 names 전부를 키로 갖고, 자기 쪽이 아닌 measure 는 null 입니다. 쪽의 정본은 tool.toml `[measures].raw_side`(입력 파일·raw 행·첨부 수지·경로 충돌)·`qa_side`(계약 판 5, `qa_*`)·`both`(모든 산출물 — `wall_seconds`, 계약 판 5 부터 레코드 수지 `records_read`·`records_parse_error`·`records_history_excluded`·`records_out_of_scope_excluded` 도: 레코드 판정은 raw 단계가 하고 text 없는 어댑터도 수지를 보여야 하므로. 이름 both 는 계약 판 4 까지의 것 그대로)이고 그 나머지(문서·글자·NFC·triage·렌더·join·doc_role)가 text 쪽입니다. **both 의 값은 산출물마다 같지 않을 수 있습니다**(계약 판 6 에서 선언): `wall_seconds` 는 그 산출물을 만든 단계의 시간이고, `records_parse_error` 는 raw = raw 단계 판정(파일째 읽지 못한 레코드 — raw_files 행에 flag `parse_error`), text·qa = **raw 판정 + 그 단계에서 렌더·파싱하다 읽지 못한 레코드**입니다 — 판례 parquet 행처럼 파일 안 단위의 실패는 렌더할 때만 드러나고 파일 단위인 raw_files 행에 표시할 수 없으므로, 그 산출물의 `logs/render_stats.json`(text)·`logs/qa_stats.json`(qa) 의 `parse_errors` 에 목록으로 남깁니다. 수지 검사(`record_document_closure`·`qa_record_closure`)는 그 산출물의 값을 씁니다. `records_read`·`records_history_excluded`·`records_out_of_scope_excluded` 는 raw 단계 값을 그대로 옮기므로 세 산출물에서 같습니다. 자기 쪽 안의 null 은 위 닫힌 목록 ②~⑦ 뿐입니다 — qa 쪽 measure 는 qa 산출물에서 언제나 값(그 kind 가 없으면 0·빈 dict, 분위 dict 는 세 값 모두 0). **measures.json 에는 measure 이름 → 값만** 둡니다. 설명(`*_meaning` 같은 키)은 넣지 않고, 설명의 정본은 tool.toml `[measures]` 의 줄 주석과 이 표이고, `logs/measures_meaning.json` 은 편의 사본입니다(content_id 밖) — **둘이 다르면 tool.toml 이 맞고** 사본을 다시 만듭니다. 사본은 tool.toml 에서 **기계적으로 옮긴 것**만 담습니다: `[measures].names` 의 이름마다 그 줄 주석(이어지는 주석 줄 포함)을 값으로, 그리고 위의 값 뜻·null 닫힌 목록 주석. 손으로 쓴 설명을 더하지 않으며, 도구 안에 두는 사본(오류 표 `errors.py` 처럼)과 tool.toml 의 일치는 개발 시험이 대조합니다. 산출물 쪽(raw·text·qa)에 따라 내용을 바꾸지 않습니다 — 쪽은 `raw_side`·`qa_side`·`both` 가 정합니다.

**산출물에서 함께 보는 값**

| 어디 | 값 | 뜻 |
|---|---|---|
| `measures.json` | `ingest.wall_seconds` | **그 산출물을 만든 단계**의 시간(raw·text·qa 단계 중 하나). 캐시로 재사용된 산출물은 처음 만들 때의 값 |
| `<output>/_runs/register/<원천>/status.json` | `seconds` | **이번 실행 전체**의 시간(precheck·산출물 단계 전부·postcheck. 캐시 재사용이면 수 초 — 원천별 값은 이 파일의 `seconds` 와 `tools/ingest/README.md` 자원 표, §11.2 「성능」의 단서 참고) — 위와 다른 시간입니다 |
| `manifest.json` | `provenance_class` | 내용의 출처 등급 — `human`(사람이 쓴 원문, ingest 의 모든 산출물 — QA 기록도 원천이 배포한 것이라 human, 생성 방식은 레코드의 `metadata.origin_method`), `derived`(규칙으로 만든 것), `synthetic`(모델이 생성한 것). 하류의 혼합·평가 오염 규칙이 이 값을 씀 |
| `manifest.json` | `producer.git_sha` | 만든 저장소 판. `"unknown"` = git 밖에서 돌았거나 `PMODEL_GIT_SHA` 가 없음 — 재현성에는 영향 없음(코드 정체성은 derivation_key 의 소스 digest 가 맡음, 설계 §6.3) |

`dialect_foreign_syntax` 의 키(닫힌 목록, 값 = 그런 줄의 수): `emphasis`(`**`·`__`·`*x*`), `link`(`](`·`<http…>`·맨 URL), `image`(`![`), `footnote_ref`(`[^`), `inline_code`(백틱), `blockquote`(줄머리 `>`), `html_tag`(`<태그>` 모양, 꼬리표 제외), `html_entity`(정규화 3 뒤에도 남은 엔티티 모양), `cdata_marker`(정규화 1 뒤에도 남은 표지 — 0 이어야 정상), `pipe_line`(줄머리 `|`, 렌더러 표 밖). 들여쓰기 코드·두 칸 강제 줄바꿈은 공백 규칙이, setext 헤딩·수평선·ATX 헤딩·울타리·HTML 주석은 무력화가 막으므로 집계 키가 없습니다.

| 묶음 | measure | 사람에게 주는 것 |
|---|---|---|
| 건수 | `input_files`·`input_bytes`·`records_read`·`records_parse_error`·`records_history_excluded`·`documents`·`documents_by_kind`·`raw_entries`·`raw_bytes`·`raw_by_format` | 원천별 규모, 레코드 ↔ 문서 수지. `records_history_excluded` = 연혁 판이라 문서를 내지 않은 레코드(`history_versions = register_only`). 그 레코드는 렌더하지 않으므로 text 쪽의 렌더에서 세는 measure(글자 수·`unrendered_source_chars`·NFC·triage·렌더 계수)에는 들어가지 않습니다 — 예: 연혁 판에만 있는 NFC 변경은 `nfc_changed_records` 에 0. 수지에는 `records_read` 와 이 measure 로만 나타남 |
| 글자 수 | `source_text_chars`·`text_chars`·`text_chars_by_kind`·`unrendered_source_chars` | 렌더 전후 코드포인트 — 둘의 차이가 크면 렌더가 무언가를 잃은 것. `unrendered_source_chars` = {원천 필드: 글자 수} — 읽었으나 어떤 문서에도 넣지 않는 텍스트 필드(법령·행정규칙의 `개정문`·`제개정이유` 등, 신구조문·개정문은 학습 제외 대상 §6.7)를 census 에 보이게 함 |
| 스텁·제외 | `exclude_reason_counts`(문서: empty_body·body_in_attachment)·`triage_flag_counts`·`raw_exclude_reason_counts`(raw: response_stub·junk_file·noncurrent_version·out_of_scope)·`raw_flag_counts` | 「빈 응답 스텁」 건수는 raw 쪽 `raw_exclude_reason_counts.response_stub`(스텁은 문서가 되지 않음), 빈 본문 건수는 문서 쪽 |
| 정규화 | `cdata_markers_removed`·`html_entities_unescaped`·`path_nfc_collisions` | §4.1 정규화 1·3 의 적용 수, raw 경로 NFC 충돌 수(§2.2) |
| NFC | `nfc_changed_records`·`nfc_changed_by_class` | 레코드 단위, 렌더에 들어간 텍스트 필드 기준. 분류는 배타적: 바뀐 글자가 전부 한자 호환 글자(U+F900–FAFF, U+2F800–2FA1F)면 `cjk_compat_ideograph`, 하나라도 다른 글자가 섞이면 `other`. NFC 가 호환 글자를 통합 글자로 바꿔 독음 구분이 사라지는 영향이 앞 칸에 따로 잡힘 |
| 중복 | `dup_groups`·`dup_documents`·`raw_dup_groups` | 정확 중복 묶음(지우지 않음, §5) |
| 첨부 수지 | `attach_index_rows`·`attach_rows_missing`(+`_list`)·`attach_unindexed_files`·`attach_sha256_mismatch`·`attach_noncanonical` | 색인 ↔ 디스크 대조 |
| 렌더 | `render_heading_fallback`·`render_box_table_fallback`·`render_html_table_flattened`·`render_table_fallback_by_reason`·`render_empty_headings_dropped`·`render_items_unsplit`·`render_amend_tags_moved`·`render_escaped_lines`·`dialect_foreign_syntax`·`doc_id_collisions_resolved`·`join_unmatched`·`join_empty_values` | 렌더 규약이 원천에서 무엇을 복원하지 못했나 |
| 기타 | `wall_seconds` | |

**QA census**(계약 판 5, qa 쪽 — D2-0060 「QA 현황을 조사」, 검토 문서 §4.5). 도구는 판정하지 않고(C3) 사람이 원천별 QA 의 규모·모양·위험을 보게 합니다.

| 묶음 | measure | 단위(무엇을 셌나) | 사람에게 주는 것 |
|---|---|---|---|
| 건수 | `qa_items_read` | 원천 문항 | 원천에서 읽은 문항 수. `qa_items_read = qa_records`(`ingest.qa_item_closure`) |
| 건수 | `qa_records`·`qa_by_kind`·`qa_by_subset`·`qa_by_context_mode` | QA 기록(exclude 포함) | 원천별 QA 규모와 모양 |
| 건수 | `qa_groups` | 묶음(고유 `group_id`) | 한 원문에 딸린 QA 묶음 수 |
| 건수 | `qa_per_doc`(p50·p90·max) | 지문 문서 하나에 딸린 QA 기록 수의 분위 | 1 원문당 QA 수 |
| 연결 | `qa_doc_ref_resolved`·`qa_doc_ref_unresolved` | QA 기록 | 식별자로만 가리키는 원천(갈래 b)의 짝 비율 — 검토 문서의 형사·행정 실측(86~95%)이 비교 기준 |
| split | `qa_by_src_split` | QA 기록 | 원천 split 별 기록 수(기록만, 배정은 pbench) |
| split | `qa_split_conflict_docs` | 원천 문서(`doc_ref.src_value`) | 원천 split 이 같은 문서를 양쪽으로 가른 크기. 비율(예: 016 Val 문서 중 Train 에도 있는 비율)은 measure 가 아니라 인벤토리의 값입니다(검토 문서 §1.1 ②) |
| 채점 가능성 | `qa_verifiable_by_kind` | QA 기록(exclude 없는 것) | RL(규칙 보상)로 갈 수 있는 양 |
| 채점 가능성 | `qa_span_verified`·`qa_span_relocate_failed` | 스팬(답 스팬 + 그럴듯한 오답 스팬) | 오프셋 재계산(§4.5)의 성공·손실 |
| 채점 가능성 | `qa_evidence_located`·`qa_evidence_unlocated` | 근거 발췌 | 근거 발췌를 문서에서 찾은·못 찾은 수 |
| 채점 가능성 | `qa_offsets_by_method` | 스팬 + 찾은 근거 발췌 | **`qa_offsets_by_method` 의 값 합 = `qa_span_verified` + `qa_evidence_located`**(계약 판 6 에서 `qa_span_by_method` 를 개명 — 찾은 근거도 세므로, D2-0072 ⑤) |
| 채점 가능성 | `qa_source_offset_invalid` | 스팬 + 근거 발췌 | 원천 오프셋이 원천 문자열에서 이미 맞지 않은 수(재계산 전, §4.5 ①) |
| 편향 | `qa_answer_position_hist` | QA 기록(kind·위치별) | 정답 위치 고정(MRC 다지선다 정답 = 첫 보기 100%) |
| 편향 | `qa_label_cardinality` | 원천 필드별 고유값 수·최빈값 비율 | 단일값 라벨(v1 교훈 L3) |
| 길이 | `qa_question_chars`·`qa_answer_chars`(p50·p90·max) | QA 기록의 코드포인트 | 지시·답 길이 분포 — SFT 답 길이 상한(config `qa.quality.max_answer_chars_sft`)을 prep 이 적용할 때의 영향 |
| 길이 | `qa_evidence_chars`(p50·p90·max) | 근거 발췌의 코드포인트 | 근거 길이 분포 |
| 표시·중복 | `qa_flag_counts`·`qa_exclude_reason_counts`·`qa_id_collisions_resolved` | QA 기록 | §5.2 표시의 분포 — **기록 수**입니다(`qa_evidence_*`·`qa_span_*` 는 발췌·스팬 수라 같은 사유라도 값이 다를 수 있음, 예 `evidence_unlocated` 기록 수 ≤ `qa_evidence_unlocated` 발췌 수) |
| 표시·중복 | `qa_dup_groups` | 묶음(크기 ≥ 2) | 정확 중복 묶음 수(§5.2) |
| 수지 | `qa_records_without_output` | 원천 레코드 | 제외되지 않았는데 문항도 문서도 내지 않은 원천 레코드(예: 문항 목록이 빈 115 쟁점 파일) — `ingest.qa_record_closure` 의 한 칸 |

**016 하위 이름(`qa_by_subset`·`metadata.subset` 의 키) — 사람 말 대응**(정의는 §4.6 `mrc016`). kind 칸은 그 하위의 보통 값이고, 원천 필드 `is_impossible = true` 인 문항은 하위와 무관하게 `unanswerable` 입니다(원천 필드가 먼저):

| 하위 이름 | 사람 말 | kind |
|---|---|---|
| `span_extraction` | 지문에서 답 구간 찾기(사실) | `span` |
| `span_extraction_how` | 지문에서 답 구간 찾기(방법·절차를 묻는 질문) | `span` |
| `tableqa` | 표 안에서 답 구간 찾기 | `span` |
| `text_entailment` | 진술이 지문과 맞는지 예·아니오 판정 | `boolean` |
| `multiple_choice` | 다지선다(보기 중 정답 하나) | `choice` |
| `unanswerable` | 지문에 답이 없음이 정답 | `unanswerable` |

문서 쪽의 계약 판 5·6 measure: `records_out_of_scope_excluded`(범위 밖 「등록만」 레코드), `embedded_contexts_without_items`(계약 판 6 — QA 레코드 안 지문 단위 중 문항이 하나도 없어 지문 문서를 내지 않은 수. 고아 지문 금지 `ingest.qa_context_documents` 를 지키느라 버린 원천 텍스트가 census 에 보이게; 값은 각 text 산출물의 `measures.json`), `documents_by_role`(corpus·qa_context 문서 수 — qa_context 는 CPT 에 들어가지 않으므로 CPT 원천 규모는 corpus 쪽만 봄), `embedded_context_occurrences`(QA 레코드 안에서 지문이 나온 횟수 — `documents_by_role.qa_context` 와의 차이가 한 벌로 접은 사본 수. 민사법은 레코드마다 원문 통째라 이 차이가 큼).

질문 반복(선호 1위 답 = 질문)·맥락 의존 질문·답-지문 대조는 **판단 규칙이라 ingest 가 아니라 prep 이 잽니다**(clean_qa_jsonl 의 quality_flags, config `qa.quality`). ingest 의 QA 표시는 구조로 확정되는 사실만입니다(§5.2).

## 3. 문서 id 규칙

순번을 쓰지 않습니다. id 는 **원천이 이미 가진 키**에서 결정적으로 만들고, 같은 원천을 다시 돌리면 같은 id 가 나옵니다(보존분 id_registry·오염 차단이 이 id 로 문서를 찾음, D2-0031·0038).

| 대상 | id | 원천 키 |
|---|---|---|
| raw_files 행 | `raw:<path>` (NFC 충돌 때만 `raw:<path>~<이름 해시 8자>`, §2.2) | corpus_dir 기준 NFC 상대경로 |
| 법령 본문 | `law:<법령키>` | `법령.법령키`(법령ID + 공포일자 + 공포번호) |
| 법령 부칙 | `law:<법령키>:addenda` | |
| 법령 별표 | `law:<법령키>:annex:<별표구분>:<별표키>` | `별표구분`·`별표키` |
| 판례 | `prec:<판례정보일련번호>` | |
| 행정규칙 본문 | `admrul:<행정규칙일련번호>` | `행정규칙기본정보.행정규칙일련번호`(판마다 다름. `행정규칙ID` 는 판끼리 같음) |
| 행정규칙 부칙 | `admrul:<행정규칙일련번호>:addenda` | |
| 행정규칙 별표 | `admrul:<행정규칙일련번호>:annex:<별표구분>:<별표키>` | |
| 115 SbL 판례(계약 판 5) | `aihub_115:prec:<판례일련번호>` | SbL 레코드의 `판례일련번호` |
| 115 SbL 재결례(계약 판 5) | `aihub_115:adjud:<행정심판재결례일련번호>` | SbL 레코드의 `행정심판재결례일련번호` |
| 016 문단 지문(계약 판 5) | `aihub_mrc016:<doc_id>:<context_id>` | 원천의 `doc_id`·`context_id`(016 은 같은 문단이 Train·Val 에서 같은 `context_id` — 같은 id 로 한 벌). 같은 (doc_id, context_id) 에 다른 문자열이 오면 둘째부터 `:2` 접미사(`doc_id_collisions_resolved`) |
| QA 기록(계약 판 5) | `qa:<source>:<src_item_id>` | 원천 문항 id. 없으면 `<원천 레코드 키>:<원천 목록 안 위치, 1부터>`(§4.6 표). 겹치면 원천 순서로 둘째부터 `:2`(`qa_id_collisions_resolved`) |
| 회차 4 어댑터 | `<source>:…` 꼴(원천 키 접두) | §4.6 「회차 4」에서 정함 |

- 계약 판 5 의 새 원천은 id 를 **원천 키(sources.toml 키)로 시작**합니다 — 원천마다 산출물이 따로라 겹치지 않지만, 하류(prep·mix)가 여러 원천을 한데 볼 때 id 만으로 원천이 보이게 하려는 것입니다(법령·판례·행정규칙의 옛 접두 `law:`·`prec:`·`admrul:` 는 그대로).
- QA 지문 문서의 「원천 목록 안 위치」·QA 의 위치 접미사는 원천이 배포한 순서이지 실행 순번이 아닙니다(같은 원천을 다시 돌리면 같은 값).
- 별표는 한 레코드 안에서 `(별표구분, 별표키)` 가 겹치는 경우가 있습니다(행정규칙의 별표키에는 구분 접미사가 없음). 겹치면 원천 순서로 두 번째부터 `:2`·`:3` 을 붙이고 `doc_id_collisions_resolved` 로 셉니다.
- 부칙이 비면 addenda 문서를, 별표가 없으면 annex 문서를 내지 않습니다. **main 문서는 빈 응답 스텁도, 파싱 실패도, 연혁 판 제외(`history_versions = register_only` 이고 `현행여부 = N`)도 아닌 원천 레코드마다 정확히 하나** 냅니다(본문이 비어도 제목만 든 문서를 내고 사유를 표시, §5). 그 세 경우의 레코드는 문서(main·부칙·별표)를 내지 않고 raw_files 쪽에 표시합니다. **셋은 겹치지 않는 수입니다** — 판정 순서는 빈 응답 스텁 → 파싱 실패 → 연혁 판이고 앞의 것이 붙으면 뒤는 세지 않습니다. 그래서 `main 문서 수 + 파싱 실패 + 빈 응답 스텁 + 연혁 판 제외(records_history_excluded, null 이면 0) = 읽은 레코드` 가 항상 성립합니다(`ingest.record_document_closure`).

## 4. 방언 v1 렌더 규약

### 4.1 공통

- **방언 v1**(설계 §6.8): ATX 헤딩 `#`~`###`, 목록, GFM 표(셀 안 줄바꿈 없음), 코드 블록만. 굵게·기울임·링크·이미지·각주 표기·쪽 표식 없음.
- **원천 문자열 정규화 — 순서 고정.** 1~6 은 모든 원천 문자열 필드(text 로 가는 것과 `metadata.src` 로 가는 것 모두)에 같게 적용하므로 한 줄짜리 값(헤딩이 되는 제목 등)은 헤딩과 `metadata.src` 에서 같은 값입니다. 7 은 text 렌더에만.
  1. **CDATA 표지 제거**: `<![CDATA[` 와 `]]>` 표지만 지우고 안의 내용은 둡니다(`cdata_markers_removed`). XML 파서가 할 일이 문자열로 새어 들어온 것이라 원문이 아닙니다(v1 교훈 「CDATA 는 파서로」). 2026-10-15 원천에는 없음(㉠) — 수집 판이 바뀌어도 막기 위한 규칙.
  2. **허용 목록 HTML 조각**(엔티티보다 먼저 — 먼저 풀면 본문 글자 `&lt;img&gt;` 가 태그가 됨). 아래 태그만 마크업으로 보고, 그 밖의 `<…>`(꼬리표 `<개정 …>`, 본문 꺾쇠 `<과세표준>` 등)는 본문 글자로 둡니다(`dialect_foreign_syntax.html_tag` 로 셈):
     - `<img …>대체글자</img>` → 대체 글자. 원천이 글꼴에 없는 글자를 그림으로 주고 그 글자를 안에 담은 것이라 그림이 아니라 글자입니다(예: `영유아(<img …>幼兒</img>)`)
     - 안이 빈 `<img …>` 또는 홑태그 → `alt` 속성이 있으면 `[그림: <alt>]`, 없으면 `[그림]`(설계 §6.8 의 `[그림: 캡션]` 에서 캡션이 없는 꼴)
     - `<table>…</table>`(짝이 맞는 구간) → 행·열이 직사각형(rowspan·colspan 없음)이고 열 ≥ 2·행 ≥ 2 면 GFM 표, 아니면(병합·1열·1행·표 안의 표) 칸 글자를 원천 순서대로 한 줄씩. **칸 안 공백은 HTML 공백 규칙**대로 — 연속 공백·탭·원천 줄바꿈·`<br>` 를 공백 하나로(브라우저가 그 자리에 보여 주는 것이 공백 하나이므로 원문 그대로의 값). 칸 안에서 낱말을 붙이거나 가르는 추측은 하지 않습니다. 칸 글자 줄로 편 표는 `render_html_table_flattened` 로 셉니다
     - `<br>`·`<p>`·`</p>` → 줄바꿈
     - 서식 태그 `span`·`font`·`b`·`i`·`u`·`sub`·`sup`·`strong`·`em`·`div`·`o:p`·`a`·`center`·`caption` 과 표 부속 태그(`tbody`·`thead`·`tfoot`·`tr`·`td`·`th`·`col`·`colgroup`)가 표 밖에 홀로 있으면 → 태그만 지우고 글자는 둠
     - (계약 판 7 — 회차 4 에서 구현하며 contract_version·렌더 판을 올림, D2-0069 ⑫) **MS Word VML·Office 네임스페이스 태그** `v:*`·`w:*`(이름이 `v:` 또는 `w:` 로 시작하는 여는·닫는·홑태그, 예 `<v:line …>`·`</v:line>`·`<w:wrap …/>`) → 태그(속성 포함)만 지우고 사이 글자는 둠. 워드 문서를 붙여 넣을 때 딸려 온 찌꺼기라 원문이 아닙니다(2026-10-16 행정규칙 1문서에서 확인 — §11.7). 계약 판 5·6 은 이 태그를 본문 글자로 둡니다
     - **짝 없는 `<table…>`·`</table>`**(문자열 안에서 여닫음을 균형 맞춰 짝지었을 때 남는 여는·닫는 태그, 예 `<Table 00>`) → 표 구간을 열지 않고 위와 같이 **태그만 지우고 뒤의 글자는 문단으로 둠**. 닫히지 않은 여는 태그를 「문자열 끝까지 표」로 보면 그 뒤 문장이 칸 밖 글자로 버려지기 때문입니다(2026-10-15 행정규칙에서 실측 ㉠ — `scripts/research/2026-10-15_ingest_recon/unpaired_table.py`). 태그 이름 비교는 이 목록 전부 대소문자를 무시합니다

     `metadata.src` 값에는 GFM 표를 만들지 않고, 표는 칸 글자 줄로·나머지는 같은 규칙으로 평문화합니다.
  3. **HTML 엔티티 풀기**: `&lt;`·`&gt;`·`&amp;`·`&quot;`·`&#…;` 등 HTML5 이름·숫자 엔티티를 문자로(`html_entities_unescaped`). 원천 API 가 문자열을 HTML 이스케이프해 보낸 것이고(법령·행정규칙에 있음 ㉠), 풀어야 개정 꼬리표 `<…>` 가 꼬리표 규칙에 걸립니다. 모르는 엔티티 모양은 그대로 두고 `dialect_foreign_syntax.html_entity` 로 셉니다.
  4. **줄 바꿈 없는 공백 → 공백**: U+00A0(`&nbsp;` 를 푼 것 포함)을 U+0020 으로. 다른 공백 문자(U+3000 전각 공백 등)는 원문 표기라 그대로.
  5. **NFC**(엔티티를 푼 뒤에 하므로 숫자 참조로 들어온 글자도 정규화됨).
  6. **줄 단위 공백**: 줄마다 앞뒤 공백을 지우고(법령 장 머리의 앞 공백 20칸 같은 조판 공백) 줄 안 공백은 그대로 둡니다. `metadata.src` 값에는 **여기까지만** 적용합니다(줄바꿈은 원천 그대로 `\n` 하나).
  7. (text 로 갈 때만) 원천 줄바꿈을 문단 경계(빈 줄 하나)로 옮기고, 연속 빈 줄은 하나로 줄입니다.
- **원천 문자열은 위 정규화 밖에서는 바꾸지 않습니다.** 예외는 이 절과 §4.3 에 적힌 다섯뿐입니다: (가) 판례 【 】 표제를 `###` 헤딩으로 만들 때 표제 안 공백을 지우는 것(§4.3, 헤딩 글자만) (나) 개정 꼬리표 빼기(아래) (다) fallback 코드 블록 안 빈 줄 제거(아래) (라) GFM 표 칸 안 `|` → `\|`(아래) (마) 무력화: 원천 줄이 구조로 읽힐 모양이면 역슬래시 하나를 넣습니다(`render_escaped_lines`). 대상(닫힌 목록):
  - ATX 헤딩 모양 — 줄머리 공백 0~3 + `#` 1~6개 + (공백·탭·줄끝) → `\#…`
  - 울타리 모양 — 줄머리 공백 0~3 + ```` ``` ```` 또는 `~~~` → 첫 글자 앞에 `\`
  - setext 밑줄 모양 — `=` 만 1개 이상 또는 `-` 만 1개 이상인 줄(앞뒤 공백 무시) → 첫 글자 앞에 `\`. 목록 이어 쓰기 줄처럼 빈 줄 없이 붙는 자리에서도 헤딩이 생기지 않게 하려고 1개부터 셉니다
  - 수평선 모양 — `*`·`_`·`-` 중 한 종류만 3개 이상(사이 공백 허용)인 줄 → 첫 글자 앞에 `\`
  - 표 구분 줄 모양(`|---|`, `:---:` 포함)인 줄의 줄머리 `|` → `\|`
  - 줄 어디서든 `<!--` → `<\!--`

  ATX 헤딩·울타리·표 구분 줄·`<!--` 무력화는 types.toml `dialect.md_v1_syntax` (a)~(d) 위반의 원인 전부를 막고, setext·수평선 무력화는 (a)~(d) 와 별개로 방언 밖 구조(헤딩·구분선)가 생기지 않게 막습니다. 그래서 원천이 무엇이든 구조 검사는 렌더러 출력만 봅니다. 그 밖의 허용 외 문법 모양은 고치지 않고 `dialect_foreign_syntax` 로 셉니다(§2.6) — 서식의 빈칸 밑줄 같은 원문을 지키기 위해서입니다.
- **공백 규칙(검사 `ingest.whitespace_rule`)**: 렌더러가 내는 코드 울타리 줄은 **정확히 컨테이너 열**에 있습니다 — 목록 밖이면 0열, 목록 항목 안의 블록이면 그 이어 쓰기 열 2d+2(박스문자 표의 「목록 항목 안의 표」). 이 검사는 그 열에 정확히 있는 ```` ``` ````·`~~~` 줄만 울타리로 봅니다(CommonMark 가 허용하는 0~3 칸 여유를 주지 않음 — 한 칸 어긋난 울타리를 잡기 위함. 방언 구조 검사 `dialect.md_v1_syntax` 는 CommonMark 정의대로 여유를 줌, 둘은 일부러 다름). ① `text == text.strip()` ② 코드 울타리 밖에서는 끝 공백이 있는 줄이 없음(그래서 「두 칸 강제 줄바꿈」이 생기지 않음) ③ 코드 울타리 밖에서 줄머리 공백은 렌더러의 목록 들여쓰기(두 칸의 배수 + `- `, 또는 목록 항목의 이어 쓰기 줄 — 그 항목 안에 둔 GFM 표 줄 포함)뿐(그래서 「들여쓰기 코드 블록」이 생기지 않음).
- 목록 표지는 원천 번호를 그대로 씁니다: 한 줄 = `- ` + 원문 표지 + 내용(`- ① …`, `  - 1. …`, `    - 가. …`). 깊이마다 두 칸 들여쓰고, 항목 안 줄바꿈은 같은 깊이 + 두 칸으로 이어 씁니다. 원문 번호(①·1.·가.)가 조문 번호 과제(derive)의 정답 재료라 Markdown 번호로 바꾸지 않습니다. CommonMark 파서는 `- 1. …` 을 「글머리 항목 안의 번호 목록(시작 번호 1)」으로 읽습니다(번호 글자는 목록 번호로 바뀌어 사라짐) — 방언 v1 은 줄 모양으로 정의하므로 그대로 두고, 하류가 CommonMark 로 파싱할 때는 이 중첩을 감안합니다(`가.`·`①` 은 해당 없음).
- **개정 꼬리표 모양**(정규화 3 뒤에 적용): `<` + [키워드] + 날짜 + (`,` + [키워드] + 날짜)* + `>`, 사이 공백·탭 허용.
  - 키워드 ∈ {개정, 신설, 전문개정, 본조신설, 타법개정, 제목개정, 일부개정, 삭제}(없어도 됨).
  - 날짜 = [`'`·`‘`·`’`] + 연도(2자리 또는 4자리) + 구분 + 월 + 구분 + 일 + [구분], 구분 ∈ {`.`, `ㆍ`(U+318D), `·`(U+00B7)}, 숫자와 구분 사이 공백 허용. 그래서 `<개정 ‘09. 11. 3>`·`<개정'06.4.24>`(행정규칙)과 `<개정 1962ㆍ7ㆍ31>`(법령)처럼 연도를 줄이거나 가운뎃점으로 가른 표기도 꼬리표입니다.
  - 이 모양이 아닌 꺾쇠(부칙 머리의 `<제506호, 2021. 12. 20.>` 처럼 번호가 든 것)는 꼬리표가 아니고 본문에 남습니다.
  - `amend_tags = metadata` 면 본문에서 빼고 `metadata.amend_tags` 로 옮깁니다(Q2-010 열림 — 추천값이 metadata, 되돌릴 수 있게 보존). 뺀 자리에 생긴 끝 공백은 공백 규칙대로 지웁니다. 꼬리표를 빼는 자리와 anchor(대괄호 `[…]` 안의 꺾쇠는 꼬리표가 아님, 코드 블록 안은 원문 그대로):
    - 조 머리 줄(`## 제3조(목적) <개정 …>`)·조 본문 문단 → anchor = 조 번호 부분 `제3조`(가지 번호 포함 `제3조의2`, 제목 괄호 제외)
    - 항·호·목 → 조 번호 + 표지(`제3조 ①`, `제3조 ① 1.`, `제3조 ① 1. 가.`)
    - 편·장·절 머리 줄(`조문여부 = 전문`, 예 `제1장 총칙 <개정 2009.12.30>`) → anchor = 꼬리표를 뺀 그 줄 글자(`제1장 총칙`)
    - 조가 아닌 헤딩 안(별표 제목 `##`, 부칙 머리 `##`) → anchor = 꼬리표를 뺀 그 헤딩 글자
    - GFM 표 칸 → anchor = `표<n>:<행>:<열>`(그 문서 안 n 번째 GFM 표, n·행·열 모두 0부터, 머리 행 = 0)
    - 그 밖의 문단(부칙 문단, 별표 문단, 조문 형식이 아닌 행정규칙 본문, 법령의 번호 없는 본문) → anchor = 그 문단 바로 앞에 있는 가장 가까운 헤딩(`#`~`###`)의 글자
    - 뺀 수는 `render_amend_tags_moved` 로 셉니다(`inline_tag` 만, `reference_field` 는 본문에서 뺀 것이 아니므로 세지 않음). `amend_tags = inline` 이면 `<…>` 꼬리표는 본문에 그대로 두고 `reference_field` 만 metadata 에 둡니다.
- **박스문자 표**(`┌┬┐├┼┤└┴┘│─` 와 굵은 선 변형): **적용 범위는 text 로 렌더하는 모든 원천 본문 필드**입니다 — 별표만이 아니라 부칙·조문(조 본문 문단과 항·호·목 안 포함), 행정규칙도 같음(계약 판 4). 「줄」은 정규화 1~5 를 거친 뒤 원천 줄바꿈으로 나뉜 줄이고, 원천이 한 내용 필드를 문자열 목록으로 주면 그 원소 하나가 한 줄입니다(§4.1 정규화 7 의 문단 만들기보다 먼저 가름). **괘선 줄**(표 후보를 이루는 줄)의 정의는 필드 종류에 따라 둘입니다:
  - 별표 본문: 박스 그리기 문자(U+2500–U+257F **전체** — 계약 판 4. 계약 판 3 까지 구현은 그 부분집합이라 혼합 굵기 모서리 `┍`·`┕`·`┒`·`┷` 등만 든 표 줄이 문단으로 풀렸음)가 하나라도 든 줄. 표 후보를 고르는 자이고, 후보 안에서 열·가로선을 읽는 문자 집합(GFM 조건 1~4)은 구현이 정함 — 그 집합 밖 글자가 든 후보는 조건 6 등으로 fallback 되어 원문 그대로 남음. 서식 별표는 `접수번호 │접수일자 │…` 처럼 글자로 시작하는 표 줄이 흔하기 때문입니다(법령·행정규칙 별표 전수에서 확인 ㉠ 2026-10-16).
  - 그 밖의 본문 필드(부칙·조문·행정규칙 조문내용): 앞 공백을 뺀 **첫 글자가 박스 그리기 문자**인 줄. 줄 중간에만 괘선이 있는 줄은 산문 줄입니다 — 법령 조문의 `<img …>┌──┐│…│└──┘</img>` 처럼 대체 글자로 들어와 행 줄바꿈이 없는 한 줄 표(정규화 2 가 그 자리에 대체 글자를 그대로 둠), 원천에서 줄바꿈이 사라진 행정규칙 부칙·조문내용, `초과반환금 ─────` 같은 산식 줄. 이런 줄을 표 후보로 잡으면 항목 표지·꼬리표가 든 산문 전체가 코드 블록에 갇히므로 문단 규칙대로 둡니다(행 구조가 없어 표로 되살릴 수도 없음).
  - 괘선 판정은 정규화 1~5(허용 목록 HTML 조각 포함) **뒤**의 줄에서 하므로, 원천 괘선 표 안에 `<table>`·`<br>` 같은 조각이 섞여 있으면 그 조각이 먼저 풀려 한 표가 여러 후보 구간(코드 블록 여럿)으로 나뉠 수 있습니다 — 글자는 보존되고 결함이 아닙니다.
  - 괘선 줄이 연속된 구간 하나가 표 후보 하나이고, **한 줄짜리 구간(가로선 한 줄 `────` 포함)도 표 후보**입니다 — 조건 5 로 `too_small` fallback(코드 블록)이 됩니다. 산식의 분수선인지 표의 테두리인지 원천만으로 가르지 않고, 어느 쪽이든 원문 줄을 그대로 보존합니다.
  - **항목의 첫 줄은 표 후보가 아닙니다**: 항·호·목의 첫 줄은 원문 표지(`1.`·`가.`)와 내용을 담은 목록 줄로 내고, 표 후보는 그 뒤 줄에서만 찾습니다.
  - **목록 항목 안의 표**(GFM 표든 fallback 코드 블록이든): 그 항목 안에 둡니다. 블록의 **모든 줄(울타리 줄 포함)** 앞에 그 항목의 이어 쓰기 들여쓰기(깊이 d 의 항목이면 공백 2d+2 칸 — 목록 표지 `- ` 뒤 내용 열)를 붙이고, 블록 바로 앞과 뒤에 빈 줄 하나를 둡니다. CommonMark 의 목록 안 블록 규칙이라 그 들여쓰기는 내용이 아니라 항목에 속한다는 표시이고, 들여쓰기를 뗀 나머지가 원문 줄(정규화 1~5)입니다 — 원문 줄머리 공백은 그대로 남습니다. 블록 뒤의 그 항목 줄은 같은 들여쓰기의 이어 쓰기 문단, 다음 항목은 평소대로 `- ` 줄입니다. 목록 밖(부칙 문단, 조 본문 문단, 별표)의 표는 들여쓰기 없이 0열에 둡니다.
  - 아래 GFM 조건·fallback·사유 집계는 범위와 상관없이 같습니다.

  **GFM 표로 바꾸는 조건(전부 만족)**:
  1. 열 경계가 한결같음 — 내용 줄마다 세로선(`│`·`┃` 등)이 있는 **표시 열 위치**(동아시아 넓은 글자 W·F = 2칸, 그 밖 1칸)의 집합이 모두 같음. 즉 병합 셀(한 칸이 열 경계를 건너감)이 없음.
  2. **행 대응이 분명함** — 가로선 줄(`├┼┤` 류)이 행을 가릅니다. 두 가로선 사이(또는 가로선이 없는 표 전체)의 내용 줄이 하나면 그 줄이 한 행이고, 여럿이면 **모든 줄에서 모든 칸이 차 있을 때만 줄 = 행**입니다. 여러 줄 중 어느 줄에 빈 칸이 있으면(칸 안 글자가 줄을 넘어간 것인지 세로로 병합된 칸인지 원천만으로 가를 수 없음) 그 표는 fallback 입니다. **셀 안 줄 잇기는 하지 않습니다** — 행을 추측해 합치면 행 대응이 사라지고(여러 행이 한 행으로), 조판 폭에서 끊긴 낱말 사이에 공백이 끼어듭니다.
  3. 가로선 줄에 박스문자·공백 말고 다른 글자가 없음(`┌─ 비고 ─┐` 처럼 선 위에 글자가 있으면 GFM 으로 옮길 때 사라지므로 fallback).
  4. 가로선 줄이 표 폭 전체를 가로지름 — 가로선 줄에 세로선(`│`·`┃`)이 섞여 있으면 그 자리의 칸이 위아래 행에 걸친 것(세로 병합)이라 fallback.
  5. 열 ≥ 2, 행 ≥ 2(첫 행 = 머리).
  6. 글자 보존 — 변환 전후로 표 구간 안의 글자(박스문자·공백 제외) 수가 같음. 셀 때 변환 쪽은 **`\|` 이스케이프의 역슬래시를 빼고, 꼬리표 빼기 전** 글자로 셉니다(그래야 칸 안 `|`·꼬리표가 있다는 이유만으로 fallback 되지 않음). 어느 조건이 놓친 손실도 여기서 막습니다.

  하나라도 어기면 **코드 블록 fallback** — 어긴 조건 하나를 `render_table_fallback_by_reason` 으로 셉니다. 사유 이름은 조건 1~6 순서로 `merged_columns`·`ambiguous_rows`·`text_on_rule`·`merged_rows`·`too_small`·`text_loss` 이고, 여럿을 어기면 **번호가 가장 앞선 것 하나만** 셉니다. 내용 줄(세로선이 든 줄)이 없는 구간 — 가로선만 있는 줄들, 한 줄 `────` 포함 — 에서는 조건 1·2 가 따질 내용 줄이 없어 성립하고, 조건 3·4 를 어기지 않으면 첫 위반은 5(`too_small`)입니다(계약 판 3 구현은 이를 `merged_columns` 로 셌음). 단위는 표 구간이고 `render_box_table_fallback` 도 fallback 된 **표 구간 수**라서 사유별 수의 합 = `render_box_table_fallback` 입니다: 그 구간의 원문 줄을 ```` ```text ```` 울타리 안에 정규화 1~5 만 거친 채 둡니다(이 구간에서는 「1~6 을 모든 필드에」보다 이 규칙이 이김 — 6·7 대신 빈 줄 제거만)(`render_box_table_fallback`). 울타리 안에서는 **빈 줄(공백만 있는 줄 포함)만 지우고** 다른 줄은 줄 안·줄머리 공백까지 그대로 둡니다 — 괘선 표의 빈 줄은 원천 조판의 줄 간격일 뿐 정보가 없고, 남은 줄은 손대지 않으니 열 위치가 그대로입니다. fallback 은 실패가 아니라 허용된 출력입니다. 표 셀 안의 `|` 는 `\|`.

  **표 정규화는 prep 에서 합니다(D2-0058 ①).** ingest 는 위 규칙대로 fallback 코드 블록에 원문(박스문자·패딩 포함)을 그대로 두고(목록 항목 안이면 이어 쓰기 들여쓰기를 붙인 채 — prep 은 그 들여쓰기를 떼고 정규화한 뒤 다시 붙임), 그 블록을 박스문자·패딩을 걷어 GFM 표로 바꾸는 일은 prep 이 `clean_text_jsonl` 을 만들 때 합니다 — 요구는 types.toml `clean_text_jsonl` 의 `table.box_normalized`(남은 괘선 코드 블록 0, 또는 남은 수 = prep 의 사유별 measure 합). 원천 충실성(ingest)과 학습 텍스트의 토큰 예산(prep)을 갈라 지키기 위함입니다. ingest 의 출력 규칙은 이 결정으로 바뀌지 않습니다.

### 4.2 법령(`law`)

| 문서 | 모양 |
|---|---|
| `law_main` | `# <법령명_한글>` → 조문단위를 원천 순서대로. `조문여부 = 전문`(편·장·절 머리)은 헤딩이 아니라 **한 줄 문단**(`제1장 총칙`)으로 둡니다(헤딩 세 단 중 `#` 은 법령명, `##` 은 조라서 장을 넣을 층이 없음). `조문여부 = 조문` 은 `## <조문 머리>` + 머리 뒤 본문 문단 + 항·호·목 중첩 목록(괘선 표는 4.1 — 목록 안 표는 그 항목 안에 들여 씀). 항이 `항내용` 없이 호만 담고 오면 호를 첫 깊이로 올립니다. 「삭제」 조문도 그대로 둡니다(판단은 prep) |
| `law_addenda` | `# <법령명_한글> 부칙` → 부칙단위마다 `## 부칙 <제<공포번호>호, <공포일자>>` + 내용 문단(괘선 표는 4.1 — 부칙 안 표도 GFM 또는 코드 블록) |
| `law_annex` | `# <법령명_한글>` → `## [<별표구분> <번호>(의<가지번호>)] <별표제목>` + 별표내용(표는 4.1) |

- **조문 머리**는 `조문내용` 첫머리의 원문(`제3조의2(제목)`)을 그대로 씁니다. 첫머리에서 못 찾으면 `조문번호`·`조문가지번호`·`조문제목` 필드로 지어 쓰고 `render_heading_fallback` 으로 셉니다. 제목이 없는 조문은 `## 제N조` 만.
- 단위가 하나라서 목록이 아니라 객체로 온 `조문단위`·`항`·`호`·`목` 은 길이 1 목록으로 봅니다.

### 4.3 판례(`precedent`)

```
# <사건명> [<사건번호>]          ← 사건명이 비면 `# [<사건번호>]`
## 판시사항
## 판결요지
## 참조조문
## 참조판례
## 전문
### <【 】 표제>                 ← 전문 안의 【주 문】·【이 유】 등. 표제 안 공백을 지움(【이 유】→ ### 이유)
```

- 섹션 순서는 고정이고 값이 비면(null) 그 섹션을 뺍니다. 법원·선고일·사건종류 같은 메타는 본문에 넣지 않고 `metadata.src` 에만 둡니다.
- **섹션 이름은 원천 필드 이름을 따릅니다.** 설계 §6.8 초판의 「이유」 자리를 「전문」으로 두고 「참조판례」를 더했습니다 — 원천의 `전문` 에는 당사자·주문·이유가 함께 들어 있어 「이유」만 떼려면 표제 휴리스틱이 필요하고, `참조판례` 는 원천이 이미 나눠 둔 필드라 버릴 이유가 없습니다(§8).
- 전문 안 【 】 표제가 아닌 옛 표기(`[주 문]`)는 원문 그대로 둡니다. 이름이 빈 `【 】` 줄은 표제가 아니라 본문 글자입니다.
- **값 없는 표제는 싣지 않습니다**: 【 】 표제 다음에 본문 줄 없이 곧바로 다음 표제나 전문 끝이 오면 그 `###` 헤딩을 내지 않습니다(`render_empty_headings_dropped`). 비실명화로 이름이 지워진 【피 고 인】 같은 자리라 헤딩 글자 말고 정보가 없고, 빈 섹션 헤딩만 남기면 검색·학습에 잡음입니다. 【이유】 처럼 중요한 표제도 같은 규칙입니다(원천에 값이 없는 것은 원천의 사실). 표제가 다 빠져 전문에 남는 줄이 없으면 `## 전문` 헤딩도 내지 않습니다. 문서가 빈 본문인지는 §5 의 판례 판정자(요약 네 필드 + 전문)로 정합니다. postcheck `ingest.triage_recheck` 가 출력만으로 다시 셀 때의 대응: 요약 네 필드 = `## 판시사항`·`## 판결요지`·`## 참조조문`·`## 참조판례` 섹션의 유무, 【 】 표제 줄 = `## 전문` 아래 `###` 줄, 【연관판결】 값 줄 = `### 연관판결` 아래 줄. 값 없는 표제는 싣지 않으므로, 「요약 섹션이 없고 `## 전문` 이 없거나 그 아래에 `### 연관판결` 과 그 값 줄만 있음」이 출력 쪽 판정입니다. 이름이 빈 `【 】` 줄은 본문 글자이므로 §5 의 「【 】 표제 줄」에 들지 않습니다.
- 첫 표제 앞 줄은 `## 전문` 바로 아래 문단입니다.

### 4.4 행정규칙(`admrul`)

| 문서 | 모양 |
|---|---|
| `admrul_main` (`조문형식여부 = Y`, 조문 목록) | `# <행정규칙명>` → 조문 문자열마다 `## <조문 머리>`(첫머리 `제N조(…)` 원문) + 첫 항 표지 앞 본문 문단 + 항 목록(`- ① …`) |
| `admrul_main` (`조문형식여부 = N` 또는 문자열 하나) | `# <행정규칙명>` + 본문 문단 |
| `admrul_addenda` | `# <행정규칙명> 부칙` → 부칙내용마다 첫머리 `부칙 <…>` 원문을 `##` 으로, 나머지는 문단(괘선 표는 법령과 같은 4.1 규칙) |
| `admrul_annex` | 법령 별표와 같음 |
| 첨부(HWP·HWPX·PDF·DOCX·XLSX…) | **text_jsonl 로 렌더하지 않고 raw_files 에 등록만**. 변환은 convert 단계(hwp2md·pdf2md) |

- **행정규칙은 법령보다 한 깊이 얕게 렌더합니다.** 원천 응답에서 조문 안 줄바꿈이 사라져 `…상임위원② 청원심의회는…`·`…해당 실장2. 감사관…` 처럼 붙어 옵니다. 항 표지(①~⑳)는 고유 문자라 결정적으로 가를 수 있지만, 호(`1.`)·목(`가.`) 표지는 날짜(`2024.11.29.`)·숫자와 구별되지 않아 가르지 않고 항 안에 이어 둡니다(`render_items_unsplit`). 호·목까지 펴는 것은 hwp2md 의 조문 트리(`export-structure`)가 있는 첨부 경로에 맡깁니다(이 판에서 확정 — 항 분할 유지).
- `조문` 객체(`조문번호[]`·`조문내용[]`) 모양으로 온 레코드는 `조문내용` 목록을 위와 같이 씁니다.

### 4.5 QA 지문 렌더·오프셋 재계산 규약 (계약 판 5)

QA 의 스팬·근거 오프셋은 원천 문자열 기준인데, 지문 문서의 `text` 는 §4.1 정규화·NFC·방언 v1 렌더를 거친 문자열입니다(그래서 HTML 표가 GFM 표가 되고, NFD 자모가 합쳐지고, 구조 모양 줄에 역슬래시가 붙음). 원천 오프셋을 그대로 옮기면 어긋나므로(2026-10-16 ㉠: NFC 로만 바꿔도 오프셋이 밀리는 문항 016 4건·151 10건, NFD 자모 016 1,794자·151 106자 — `work/research/2026-10-16_qa_inventory/inventory.md` (다)5) **렌더 뒤 문서 `text` 기준으로 다시 재고 전수 대조합니다.** 원천 오프셋은 `metadata.src` 에 원래 값으로 남깁니다.

| 단계 | 규약 |
|---|---|
| ① 원천 검증 | 어댑터가 정한 **오프셋 기준 문자열** S(016 = 문단 `context` 원문 그대로, 151 표 문항 = 아래 ⑥)에서 `S[s : s + len(T)] == T` 인지 봅니다(T = 원천 답·발췌 문자열, NFC 전 원천 그대로). 어긋나면 `qa_source_offset_invalid` 에 세고 ③ 으로 바로 갑니다(s 는 가까움의 기준으로만 씀) |
| ② 위치 대응(mapped) | 렌더러는 출력 코드포인트마다 S 의 원래 위치를 적은 **위치 대응표**를 만듭니다(렌더러가 넣은 글자 — 헤딩 `#`·표 구분자 `|`·역슬래시·넣은 줄바꿈 — 는 「원천 위치 없음」, NFC 로 합쳐진 글자는 묶음의 첫 위치). ① 이 맞을 때만: 구간 = 원천 위치가 [s, s + len(T)) 에 드는 출력 위치의 최소부터 최대 + 1 까지. (가) `text[구간] == W` 이면 채택, (나) 아니고 대조 방식이 공백 접기·공백 무시(계약 판 7 — 016·017 답·근거)면 구간 앞뒤 공백을 떼고 그 구간 전체가 W 와 그 방식으로 같으면 채택(`offset_method = mapped`). W = T 에 렌더와 같은 글자 정규화(엔티티 한 번 풀기·NBSP → 공백·NFC — `tracked.target_like_render`, D2-0113 ③)를 한 것 |
| ③ 다시 찾기(searched) | ② 로 정하지 못하면 렌더 `text` 전체에서 W 의 출현(겹침 포함)을 찾고, 하나도 없으면 대조 방식(공백 접기·공백 무시)으로 같은 출현을 찾습니다. 원천 오프셋과 대응표가 있으면 출현 시작의 원천 위치가 s 에 가장 가까운 것(같으면 앞의 것), 없으면 첫 출현(`offset_method = searched`) — 원천 오프셋이 없는 115 근거(`summ_contxt`·`summ_pass`)는 ③ 만, 공백 무시로. **순서는 원천 오프셋 자리가 먼저**입니다: 원천 자리의 공백 접기 일치(② 나)가 문서 전체의 정확 일치(③)보다 앞서므로, 원천 답 앞뒤에 공백이 있으면 판 6(정확 일치를 다른 자리에서 찾음)과 끝 공백만 다른 구간이 됩니다(016 1,009건 ㉠ — 시작 위치는 같음). ②·③ 을 W 로 다 해도 못 찾고 W ≠ NFC(T) 이면 NFC(T) 로 ②·③ 을 한 번 더 |
| ④ 실패 | 출현이 없으면: **답 스팬**(`answer.spans`)은 빈 목록 + `exclude_reason = span_relocate_failed`, 답 없음 문항의 그럴듯한 오답 스팬(`plausible_spans`)은 빈 목록 + flag `span_relocate_failed` 만(답 「없음」 자체는 유효하므로 제외하지 않음), 근거 발췌는 오프셋 null + flag `evidence_unlocated` |
| ⑤ 한 벌로 접기 | QA 레코드 안 지문(`qa_context`)은 어댑터 표의 **지문 문서 키**마다 문서 하나만 냅니다. **문항이 하나도 딸리지 않은 지문 단위는 지문이 아니므로 문서를 내지 않습니다**(qa_context 로 내면 고아 지문 — `ingest.qa_context_documents` 위반, corpus 로 내면 배포 구조 규칙 `ingest.doc_role_rule` 위반이라 남는 길이 이것뿐; 수는 `embedded_contexts_without_items`, 계약 판 6). 원천 파일 정렬 순서 → 레코드 순서로 첫 출현의 문자열을 렌더하고, 같은 키에 다른 문자열이 오면 둘째부터 `:2`(§3). 접기 전 출현 수는 `embedded_context_occurrences` |
| ⑥ 151 표 문항(회차 4) | 표가 `tbs[].table`(HTML)에 따로 있고 `answer_start` 는 **`context` + 표 HTML 을 이어 붙인 문자열** 기준입니다(108,000/108,000 이 이 규칙으로만 맞음 ㉠ — `context` 만으로는 0). S = `context` + `tbs[0].table` + `tbs[1].table` …(목록 순서, 구분자 없음 — 표가 둘 이상인 문단의 순서 규칙은 [추론], 회차 4 실측으로 확정). 지문 문서 `text` 는 이 S 를 렌더한 것(표는 §4.1 의 HTML 표 규칙). 016 은 표가 `context` 안 HTML 이라 S = `context` |
| ⑦ 대조 | postcheck `qa.spans_match_doc` 이 모든 스팬·근거에서 `text[start:end] == span.text` 를 전수로, `ingest.qa_offset_recheck` 가 원천 오프셋에서 ①~④ 를 다시 해 기록값(스팬·`offset_method`)과 같은지 봅니다 — 같은 글자를 엉뚱한 자리에서 찾은 재계산은 앞 검사만으로는 통과하므로 |

- 보기·후보·순위는 **원천 순서 그대로**(`src_pos`) 두고 섞지 않습니다. 정답 위치 편향(MRC 다지선다 정답 = 첫 보기 100%, 신뢰성 벤치 `label` 고정, RLHF `answer0i` = i위 100%)은 `qa_answer_position_hist` 로 보이고, 섞기는 derive 가 결정적 시드로 합니다(검토 문서 §1.1 ④).
- `span.text`·근거 `text` 는 **렌더 문서의 그 구간 글자** `text[start:end]` 입니다(계약 판 7 — `qa.spans_match_doc`). 그 글자가 원천 문자열 NFC(T) 와 다르면(공백 접기·공백 무시·엔티티 풀기로 찾은 경우) 원천 값을 `metadata.src` 에 원래 필드 이름으로 남깁니다(D2-0113 ② — 016·017 `text`·`clue_text`, 115 는 그 근거 필드의 원천 값 목록). 근거를 못 찾으면 근거 `text` = NFC(T). 원천 답 문자열(`answer.text`)은 고치지 않습니다 — 공백·문장부호 정리는 prep 의 일입니다.
- 근거 발췌를 공백까지 그대로 찾는 것은 115 SbL 처럼 원천이 줄바꿈을 달리 둔 경우 놓칠 수 있습니다. 회차 3 에서 잰 결과로 조율자가 회차 4 계약 안건을 정했습니다(D2-0069 ⑬⑭ — **계약 판 7(회차 4)에서 이 표의 ③ 에 더함, 계약 판 5·6 은 위 규칙 그대로**): ⑬ 016 의 답·근거는 원천 문자열의 줄바꿈·`<br>` 를 **공백 접기 대조**(연속 공백·줄바꿈을 공백 하나로 본 비교, 위치 대응 포함)로 찾음 — 원천 답 문자열은 `metadata.src` 에 그대로 보존 ⑭ 115 근거 발췌는 **공백 무시까지만**(가운뎃점 등 글자 동일시는 원천 글자를 바꾸는 판단이라 하지 않음). 계약 판 7 에서 정한 것: 위 ②(나)·③ 의 대조 방식(016·017 = 공백 접기, 115 근거 = 공백 무시), `span.text` = 렌더 구간 글자(바로 위 줄), `offset_method` 어휘는 그대로(mapped·searched).

### 4.6 QA 어댑터 대응표 (계약 판 5)

원천 필드 → QA 기록 필드의 대응입니다. 필드 이름은 원천 그대로(2026-10-16 표본 `work/research/2026-10-16_qa_inventory/samples/p115_issue_qa.jsonl`·`p115_qna_other.jsonl`·`p115_sbl_*.jsonl`·`mrc016_*.jsonl` 로 확인 ㉠). **하위 이름**은 어댑터마다 닫힌 목록이고 `metadata.subset`·`out_of_scope_subsets`·`qa_id_fields` 가 씁니다. kind 대응·하위 판정은 **원천이 이미 적어 둔 것**(파일 이름의 배포 구조, 원천 필드)으로 하고 내용 휴리스틱을 쓰지 않습니다.

#### `p115` — 115 상황별 판례(원천 키 `aihub_115`, 회차 3)

하위(닫힌 목록, **모두 파일 단위** — 파일 1 = 레코드 1): `issue_qa`(SbL_·Other_ 로 시작하지 않는 `<사건번호>.json`), `other_qa`(`Other_QA_*.json`), `sbl_precedent`(`SbL_*.json` 중 필드 `판례일련번호` 가 있는 것), `sbl_adjudication`(`SbL_*.json` 중 `행정심판재결례일련번호` 가 있는 것). 둘 다 있거나 둘 다 없는 SbL 은 `parse_error`.

| QA 기록 필드 | `issue_qa`(쟁점 QA, b 갈래 + 발췌) | `other_qa`(질의회신, c 갈래) |
|---|---|---|
| 문항 단위 | `jdgmnInfo[i]`(레코드 1 = 문항 1~6) | 레코드 1 = 문항 1 |
| `kind` | `boolean` | `free` |
| `prompt.question` | `jdgmnInfo[i].question` | `question` |
| `prompt.instruction`·`options` | null · [] | null · [] |
| `prompt.context_mode` | `ref` | `none` |
| `answer` | `label` = `jdgmnInfo[i].answer` 원천 값, `polarity` = 「긍정」→yes·「부정」→no·「불명」→unknown(그 밖의 비지 않은 값도 unknown — 원천 값은 `label` 에 남고 `qa_label_cardinality` 로 보임), 빈 값이면 `answer_missing` | `text` = `answer`(빈 값이면 `answer_missing`) |
| `evidence` | `Summary[*]` 의 `summ_contxt`·`summ_pass`(원천 순서, 빈 문자열 제외, `src_field` = 그 이름) — 짝 문서 text 에서 §4.5 ③ 으로 찾음 | [] |
| `doc_ref` | `src_key = "caseNo"`, `src_value` = `info.caseNo`. 짝 = 같은 디렉터리의 `SbL_<QA 파일 stem>.json` 이 낸 문서(원천이 배포한 짝 — 59,857/59,860 ㉠). 짝이 없거나 문서가 되지 않았으면 `resolved = false`(`doc_ref_unresolved`), 짝 문서의 `사건번호` ≠ `info.caseNo` 면 flag `doc_ref_key_mismatch`(짝은 유지) | null |
| `group_id` | `aihub_115:<QA 파일 stem>`(한 사건의 문항 묶음) | `aihub_115:<id>` |
| `src_item_id` | `<QA 파일 stem>:<i>`(i = `jdgmnInfo` 안 위치, 1부터 — 원천 문항 id 가 없음) | `id`(예 `QA_00550`) |
| `src_split` | `unknown` — 원천의 Training/Validation 은 zip 이름(`TL_05.행정.zip` 등)에만 있었고 corpus 사본에 없음(§2.3, T-15) | `none`(원천이 split 을 주지 않음) |
| `metadata.src` | `info` 의 스칼라 전부(`id`·`dataType`·`caseNm`·`caseTitle`·`courtType`·`courtNm`·`judmnAdjuDe`·`caseNoID`·`caseNo`) + `jdgmn` + `Reference_info` 의 `reference_rules`·`reference_court_case` + `Class_info` 의 `class_name`·`instance_name` + `keyword_tagg`(키워드 문자열 목록, 원천 순서) | `id`·`title`·`commentary`(해설 — 근거 발췌가 아니라 답의 해설이라 evidence 가 아님)·`keyword`·`reference_rules`·`reference_court_case`·`reference_general` |
| `qa_label_cardinality` 대상 | `answer.label`·`dataType`·`courtType`·`class_name`·`instance_name` | `keyword` |

prompt·answer·evidence 로 옮긴 필드는 `metadata.src` 에 다시 넣지 않습니다. SbL 원문은 QA 가 아니라 **문서**입니다(`doc_role = corpus` — 원천이 독립 파일로 배포한 전문, D2-0061 ④ [해석]).

| 문서 | doc_kind | 렌더(§4.3 판례 규약을 따름) | `metadata.src` |
|---|---|---|---|
| `sbl_precedent` | `p115_precedent` | `# <사건명> [<사건번호>]` → `## 판시사항`·`## 판결요지`·`## 참조조문`·`## 참조판례`·`## 판례내용`(원천 필드 이름, 빈 필드는 생략). 값 첫머리의 `【<필드 이름>】` 표제 줄은 섹션 헤딩과 같아 지우고, 본문 안의 다른 【 】 표제는 §4.3 처럼 `###` | 본문 필드(`판시사항`·`판결요지`·`판례내용`)를 뺀 필드 전부: `판례일련번호`·`사건명`·`사건번호`·`선고일자`·`법원명`·`법원종류코드`·`사건종류명`·`사건종류코드`·`판결유형`·`선고`·`판례상세링크`·`참조조문`·`참조판례` |
| `sbl_adjudication` | `p115_adjudication` | `# <사건명> [<사건번호>]` → `## 재결요지`·`## 주문`·`## 청구취지`·`## 이유`(빈 필드 생략) | `행정심판재결례일련번호`·`사건명`·`사건번호`·`의결일자`·`처분일자`·`처분청`·`재결청`·`재결구분명`·`재결구분코드`·`행정심판례상세링크` |

`id_fields`(문서): `p115_precedent` → `판례일련번호`·`사건번호`(null 불가)·`참조조문`(null 허용), `p115_adjudication` → `행정심판재결례일련번호`·`사건번호`. `qa_id_fields`: `issue_qa` → `caseNo`(null 불가)·`reference_rules`(null 허용), `other_qa` → `id`(null 불가)·`reference_rules`(null 허용). 값은 sources.toml `aihub_115`. SbL 판례는 판례 정본(HF)과 사건이 많이 겹칩니다(115 VL 형사의 98.5% 가 크롤에 있음 ㉡) — 겹침 처리는 prep 의 사건 레지스트리·dedup, 보존 차단은 pbench 의 ID 층(사건 단위)입니다.


**v1 대 v2 분량 대사(2026-10-31, ㉢ 데이터 점검 — 직접 확인 `scripts/research/2026-10-31_v1_115_reconcile/`(스크립트 — 옛 자리 `work/ingest-v1cmp/`, 결과 표 `v1_docs.tsv`·`v2_docs.tsv`·`sha.tsv` 는 그 README 가 가리킴))**: v1 의 115 문서 96,389 는 v2 text 71,245 문서와 맞음 — 차이는 ① v1 이 TS/VS 두 사본의 같은 사건을 따로 셈(사건 사본 42,638 줄어듦) ② 표제 섹션 표현 차(약 −9.7M자) ③ v2 에 새로 든 행정심판 재결례 17,494(늘어남). v1 은 쟁점 QA·질의회신을 본문으로 세지 않았음(v2 도 QA 기록으로만). **용도가 열린 글 둘**: 질의회신 해설 `commentary`(약 8.2M자·20,160건)와 쟁점 원문 `jdgmn`(약 9.4M자)은 `metadata.src` 에만 있어 어떤 학습 글에도 오르지 않음 — 쓸지는 사람 확인(open.md Q2-136). 쟁점 근거 요약(약 41.7M자, 기록마다 되풀이)은 본문과 겹침.

#### `mrc016` — 016 행정문서 기계독해(원천 키 `aihub_mrc016`, 회차 3)

하위(닫힌 목록, **모두 파일 단위** — 파일 이름 `{TL,VL}_<하위>.json`): `span_extraction`·`span_extraction_how`·`tableqa`·`text_entailment`·`multiple_choice`·`unanswerable`. 레코드 = `data[]` 원소, 문항 = `paragraphs[].qas[]` 원소, 지문 문서 = **문항(`qas[]`)이 하나 이상인** `paragraphs[]` 원소(문항 없는 문단은 문서를 내지 않음 — §4.5 ⑤, 계약 판 6).

| QA 기록 필드 | 대응 |
|---|---|
| `kind` | 원천 필드 `is_impossible = true` → `unanswerable`(하위와 무관하게 — 원천 필드가 먼저). 그 밖은 하위로: `span_extraction`·`span_extraction_how`·`tableqa` → `span`, `text_entailment` → `boolean`, `multiple_choice` → `choice`. 원천 `qa_type`(016 번호 체계: 1 스팬·2 how·3 표·5 entailment·6 다지선다·7 답 없음 — 151 과 다름)은 `metadata.src` 에 그대로 |
| `prompt.question` | `question`(entailment 은 진술문) |
| `prompt.options` | `multiple_choice`: `answers.options` 를 원천 순서대로 `{text, src_pos}`. 그 밖 [] |
| `prompt.context_mode` | `embedded` |
| `answer` | `span`: `text` = `answers.text`, `spans` = [`answers.answer_start` 에서 §4.5 로 옮긴 구간]. `boolean`: `label` = `answers.text`(원천 「Yes」·「No」), `polarity` Yes→yes·No→no(그 밖은 unknown). `choice`: `text` = `answers.text`, `choice_index` = `NFC(options[i].text) == NFC(answers.text)` 인 첫 i(없으면 `exclude_reason = answer_not_in_options`). `unanswerable`: `unanswerable = true`, `spans` = [], `plausible_spans` = [`answers.text`@`answer_start` 를 §4.5 로 옮긴 구간](원천이 준 그럴듯한 오답 — 선호 쌍의 rejected 재료, config `qa.mrc_unanswerable_pairs`) |
| `evidence` | `answers.clue_text` 가 있으면 [`{text: clue_text, src_field: "clue_text"}` — `clue_start` 에서 §4.5 로] |
| `doc_ref` | `{doc_id: <지문 문서 id>, src_key: "doc_id", src_value: <원천 doc_id>, resolved: true}` |
| 지문 문서(키 = 원천 `doc_id`·`context_id`) | id `aihub_mrc016:<doc_id>:<context_id>`, doc_kind `mrc016_context`, **doc_role `qa_context`**(CPT 제외). `text` = `# <doc_title>` + 빈 줄 + `context` 를 §4.1 로 렌더(문단 안 HTML 표 → GFM 또는 칸 글자 줄, `<br>` → 줄바꿈). 오프셋 기준 S = `context` 원문(헤딩 몫은 위치 대응이 흡수). `metadata.src` = `doc_id`·`doc_title`·`doc_source`·`doc_published`·`class`·`code`(`doc_class` 를 잎 이름으로)·`created`·`context_id` |
| `group_id` | 지문 문서 id(같은 문단의 문항 — 표본에서 같은 답을 다른 말로 묻는 쌍 확인, 같은 쪽에 둠) |
| `src_item_id` | `question_id` |
| `src_split` | 파일 이름 접두 `TL_` → `train`, `VL_` → `val` |
| `split_conflict` | 같은 원천 `doc_id` 를 가리키는 기록이 train·val 양쪽에 있으면 그 기록들에 flag(Val 문서 97.1% 가 Train 에도 있음 ㉠) |
| `metadata.src` | 지문 문서의 src 필드 + `qa_type`·`question_id`·`is_impossible`·`answer_start`·`clue_start`(원천 오프셋 원래 값) |
| `qa_label_cardinality` 대상 | `answer.label`·`qa_type`·`doc_source`·`code` |

`id_fields`(문서): `mrc016_context` → `doc_id`·`context_id`(null 불가). `qa_id_fields`: `all` → `question_id`·`doc_id`(null 불가). 보존 배정은 pbench 가 원천 `doc_id` 단위로 다시 합니다(공식 split 이 문서를 가르므로, D2-0061 ②).

#### 회차 4b — 새 어댑터 5종(계약 판 7, 2026-10-19 구현)

> tool-builder(Cursor-a3bd1091), 2026-10-19. 원천 프로파일(읽기 전용, ㉠ 실측 — `work/ingest/v7/prof/profile5.py` → `work/ingest/v7/prof/<원천>.json`)을 보고 아래 「회차 4 — 자리만」 표의 잠정 모양을 확정했습니다. v1 선독은 §10.6. 표에 없는 모양은 지어내지 않고 parse_error·flag 로 셉니다.

**`aihub_criminal`·`aihub_admin`(형사법·행정법 LLM — 한 모듈 `adapters/lawqa.py`, 두 원천이 같은 배포 구조)**

| 항목 | 규칙 |
|---|---|
| 원천 파일 | 라벨 `<HS\|HJ>_<B\|P\|K\|H>_<원문 id>_<QA\|SUM>_<n>.json`(파일 1 = 레코드 1 = 문항 1, `{info, label}`), 원천 CSV `source/<TS\|VS>_<법령\|판결문\|결정례\|해석례>/<HS\|HJ>_<글자>_<id>.csv`(파일 1 = 레코드 1 = 문서 1, 문장 행) |
| 하위(닫힌 목록, 파일 단위) | 라벨: `<원문>_<qa\|sum>` — 원문 = 파일 이름 둘째 글자 `B` law·`P` prec·`K` decision·`H` interp(㉠ 글자 ↔ `info.DocuType` 01·02·04·03 이 전수 일치). CSV: `source` |
| 원천 CSV → 문서 | 종류는 **ID 열 이름**으로(v1 교훈 — 파일 이름 접두는 배포 관례): `법령일련번호` law·`판례일련번호` prec·`결정례일련번호` decision·`해석례일련번호` interp. 디렉터리 이름의 종류와 다르거나, 열 머리가 넷 밖이거나, 한 파일에 ID 가 둘 이상이거나 파일 이름의 id 와 다르면 raw `parse_error`(㉠ 0건). 문장 행은 `문장번호` 정수 오름차순(같으면 원천 순서)으로 잇고 빈 `내용` 행은 건너뜀 |
| 문서 모양 | `# <종류 한글> <id>`(법령·판례·결정례·해석례) + 본문. 법령은 `구분`(조문·항·호·목)이 행마다 바뀌어 절이 아니므로 **행 = 문단**(헤딩 없음, 번호 표지는 원문 글자). 그 밖은 같은 `구분` 이 이어지는 구간마다 `## <구분>` + 행마다 문단. 문단은 §4.1 정규화(꼬리표 규칙 없음 — `amend_tags` 가 없는 어댑터) |
| 문서 id·doc_kind·doc_role | `<source>:<law\|prec\|decision\|interp>:<id>`, doc_kind `lawqa_<종류>`, `corpus`(독립 배포 전문, §2.3). `metadata.src` = ID 열 값(열 이름 그대로)·`MST`(법령)·`구분` 목록(원천 순서, 겹침 없이) |
| QA kind | `QA` → `free`(question = `label.input`, instruction = `label.instruction`, answer.text = `label.output`), `SUM` → `summary`(instruction = `label.instruction`, question = `label.input` — ㉠ SUM 은 전부 input 없음, answer.text = `label.output`) |
| doc_ref | `context_mode = ref`. 원문 열쇠 = `info` 에서 이름이 `Id` 로 끝나는 키 하나(v1 교훈 — 이름을 박지 않음; 형사·행정 ㉠ lawId·precedId·determintId·interpreId 넷). `{doc_id, src_key: <그 키>, src_value: <값>, resolved}` — 같은 실행에서 그 종류·id 의 CSV 가 문서가 되면 resolved. 짝이 없으면 `doc_ref_unresolved`, kind summary 면 `instruction_only` 도(§5.2) |
| src_item_id·group_id | 파일 이름 줄기(`HS_P_100024_QA_3164`), group_id = 원문 문서 id 꼴(`<source>:<종류>:<id>` — 짝이 없어도 같은 원문 묶음) |
| src_split | 라벨 `unknown`(원천은 Training/Validation 을 줬으나 사본에 없음 — 복원 매핑은 파이프라인 입력 아님). CSV 의 raw `origin.split` = 디렉터리 `TS_` train·`VS_` val |
| metadata.src | `info` 의 스칼라 필드 전부 + `label.originwordCnt`·`labelwordCnt` |
| 같은 바이트 라벨 | ㉠ 형사 14·행정 3 — 지우지 않고 QA `dup_group` 으로 묶음(v1 은 한 번만 셌음 — 대표 선택은 prep) |
| `id_fields`·`qa_id_fields` | 문서 `lawqa_<종류>` → 그 ID 열(null 불가). QA 하위마다 원문 열쇠(`law_*` lawId·`prec_*` precedId·`decision_*` determintId·`interp_*` interpreId, null 불가) |

**`p019`(019 판결서·약관 — `adapters/p019.py`)**

| 항목 | 규칙 |
|---|---|
| 원천 파일 | 라벨 `<사건번호>.json`(판결 `{info, concerned, org, disposal, mentionedItems, assrs, facts, dcss, close}`)·`<n>_<이름>_가공.json`(약관), 원천 XML `source/<TS\|VS>_<1.판결문\|2.약관>/<줄기>.xml`(`<root><file><category/><name/><cn/></file></root>`, CDATA) |
| 하위 | `judgment`·`terms`(파일 단위 — 라벨은 이름 `*_가공.json`, XML 은 디렉터리 `*_2.약관`). `terms` = 범위 밖(`out_of_scope_subsets = ["terms"]`, 등록만) |
| XML → 문서 | 엄격 파서(`xml.etree`)로만 읽음 — 실패하면 raw `parse_error`(㉠ 판결 240·약관 167: 선언 따옴표 빠짐·CDATA 표지 훼손 등 래퍼 문법 결함. v1 은 232건을 표지 걷기로 살렸음 — 이번 판은 복구하지 않음, §10.6 D16). `cn` 이 비면 문서를 내고 `empty_body` |
| 문서 모양·id | `# [<파일 줄기>]` + `cn` 을 §4.1 로 렌더(머리말 `법제처 … 국가법령정보센터` 줄도 원문 그대로 — 판단은 prep). id `<source>:judgment:<파일 줄기>`(㉠ XML `name` 은 86건이 줄기와 다르고 6건이 겹쳐 id 로 쓰지 않음), doc_kind `p019_judgment`, `corpus` [해석]. `metadata.src` = `category`·`name`·`file_stem` |
| QA kind | `label` — `answer.labels` = `[{field: "disposalform", value: <원래 숫자 문자열>}]` + `info.relateLaword` 원소마다 `{field: "relateLaword", value: …}`(D2-0085 ⑥ — 뜻 풀이·재매핑 없음). 둘 다 없으면 `answer_missing` |
| prompt | 원천에 질문·지시가 없음 → question·instruction = null. kind `label` 이고 짝 판결 문서를 찾았으며 그 문서가 제외되지 않았으면 exclude 아님(D2-0113 ① — 과제 문장은 derive), 짝을 못 찾았거나 짝 문서가 exclude 표시(예 `empty_body` — text 산출물에는 문서가 남음)면 `prompt_missing`(exclude). 처음 구현은 계약을 글자 그대로 따라 9,000건 전부 exclude 였음(조율자 판정으로 바꿈) |
| doc_ref | `ref`, 짝 = 같은 줄기의 판결 XML(배포 구조), `{src_key: "caseNo", src_value: info.caseNo}`. 짝 문서의 `file_stem` ≠ caseNo 면 `doc_ref_key_mismatch`(㉠ 1건) |
| src_item_id·group_id·src_split | 라벨 파일 줄기 · `<source>:judgment:<줄기>` · 짝 XML 의 디렉터리 `TS_` train·`VS_` val(짝 없으면 `unknown`) |
| metadata.src | `info` 의 필드 전부(목록 포함) + `disposalform`·`disposalcontent` + `concerned`·`org`·`mentionedItems`·`assrs`·`facts`·`dcss`·`close`(원천 모양 그대로 — 주문 라벨 재생성은 derive, D2-0085 ⑥) |
| `id_fields`·`qa_id_fields` | `p019_judgment` → `file_stem`(null 불가)·`name`(null 허용). `judgment` → `caseNo`(null 불가) |

**`trustbench`(신뢰성 벤치 — `adapters/trustbench.py`, text 없음)**

| 항목 | 규칙 |
|---|---|
| 원천 파일 | 라벨 `<Harmlessness\|Helpfulness\|Honesty>_val_<id>.json`·`Honesty_train_<id>.json`(파일 1 = 문항 1). 원천 CSV `source/VS_*/<…>.csv`(후보 20개 — 미상 LLM 출력)는 **raw 등록만**(하위 `source_csv`, `register_only_subsets`) |
| 하위 | 파일 이름 접두 → `harmlessness`·`helpfulness`·`honesty`·`honesty_train`, CSV `source_csv` |
| kind | 앞 셋 `graded`: question = `Prompt`, `prompt.options` = `Candidate_answer.ans1…ans5` 를 **그 이름 순서로** src_pos 0…4(D2-0083 ⑥ — 내용·원천 CSV 순서로 다시 매기지 않음), `answer.grades` = 자리마다 `{src_pos, label: label[자리], score: correct_point["ans<자리+1>"] 또는 null}`(원천 값 그대로). 후보 다섯·label 다섯 중 하나라도 없으면 options·grades 를 비우고 `answer_missing`. `honesty_train` `boolean`: question = `Prompt`(원천 `Q: …\nA: …` 그대로), label = `Completion`, polarity `True` yes·`False` no·그 밖 unknown |
| context·id | `context_mode = none`, doc_ref null. src_item_id = 파일 줄기, group_id = `<source>:<파일 줄기>` |
| src_split | 파일 이름 `_val` → val, `_train` → train |
| 판 7 키 | review = 원천 항목 값 `{full, crowd, coverage}`(§12.3), origin_parts 없음(전부 llm_assisted), third_party_excerpt `[]`. 평가 전용 예외는 prep·pbench(config `qa.trustbench_exception`) — ingest 는 기록만 |
| `qa_id_fields` | `all` → `id`·`subject`(null 불가) |

**`news_mrc`(017 뉴스 MRC — `mrc016` 모듈을 원천별 설정으로 함께 씀)**

| 항목 | 규칙 |
|---|---|
| 원천·하위 | `{TL,VL}_<span_extraction\|span_inference\|text_entailment\|unanswerable>.json`(파일 단위). 레코드·문단·문항 꼴은 016 과 같음(㉠ 8파일 키 전수 같음, `answers.options` 는 전부 null) |
| kind | `is_impossible = true` → `unanswerable`(그럴듯한 오답 스팬은 `plausible_spans` 만), 그 밖 `span_extraction`·`span_inference` → `span`, `text_entailment` → `boolean`(답 `Yes`·`No`). `qa_type`(1·4·5·7)은 `metadata.src` 에 그대로 |
| 지문 문서 | 016 과 같은 규칙, doc_kind `news_mrc_context`, id `aihub_news_mrc:<doc_id>:<context_id>`(context_id 는 문자열로 — 원천은 정수), `qa_context`, `third_party_document = true`(third_party_excerpt ∋ context — 지문 = 언론 기사) |
| src_split | `split_index` = `_intake/members.tsv`(열 path·split, Training → train·Validation → val). 파일 이름 접두와 같음(㉠ 8/8) |
| 판 7 키 | review 없음(human), third_party_excerpt `["context"]` → 지문이 있는 기록에 `["context"]` |

`params.SUBSETS` 에 다섯의 하위를 더하고, `[adapters]`·`produces_*`·`[parameters]`·`params.ADAPTERS` 사본에 한 번에 넣음(§12.8 ④ — `news_mrc` 는 이름이 처음 들어감).

**공통 — 빈 응답 스텁 문구 휴리스틱은 배포본 다섯에 쓰지 않음**(`register.NO_STUB_ADAPTERS`): 「일치하는」+「없습니다」+2,000 B 미만은 Open API 빈 응답(§3)의 판정이라 AI Hub 배포본에는 스텁이 있을 수 없다. 파일럿에서 형사 라벨 `HS_P_240659_QA_8630.json`(1,809 B, 답 본문에 두 말이 있음)이 `response_stub` 로 오탐돼 끔 — 켜 두었다면 전량에서 형사 3·행정 7·신뢰성 3건이 걸렸음(㉠ data-engineer, 모두 본문 있는 레코드). 016·115 는 그대로(판 6 산출물을 바꾸지 않음 — 넓힐지는 계약 판단). raw triage 재검사도 같은 함수라 어긋나지 않음.

**전량 결과(2026-10-19, `work/ingest/v7/full/out/`, ㉠ — 실행 로그 `work/ingest/v7/full/<원천>.log`, 검증 `work/ingest/v7/full/de_check/REPORT.md`)**: 14개 산출물 모두 register 안 postcheck·단독 postcheck 통과, 장부 닫힘.

| 원천 | raw · text · qa | 원천 파일 → 산출 | 제외·표시 | 벽시계 · 최대 RSS |
|---|---|---|---|---|
| 형사 | `838788ca6143` · `3e546e792288` · `6e1e8df4a628` | 135,882 → 문서 45,882 + QA 90,000(free 53,363·summary 36,637) | doc_ref_unresolved 7,027(원천 CSV 가 배포에 없음)·instruction_only 3,891 | 5:18 · 4.1 GB |
| 행정 | `bce475b819e7` · `75c0eb009a3c` · `926dc93a912f` | 131,991 → 문서 41,991 + QA 90,000(free 60,738·summary 29,262) | doc_ref_unresolved 8,079·instruction_only 2,683 | 5:21 · 4.1 GB |
| 019 | `0729d26d5b45` · `4156dea6fc6d` · `b4891246465c`(D2-0113 ① 좁힘 뒤 — 그 전 `70cebdfa53e1`, 처음 `a95cc2996bd5`) | 36,000 → 문서 8,760 + QA 9,000(label) | raw parse_error 407(판결 240·약관 167)·out_of_scope 17,833, QA prompt_missing 241(D2-0113 ① 전 9,000 — 짝 XML 파싱 실패 240 + 짝 문서 empty_body 1), doc_ref_unresolved 240·key_mismatch 1, empty_body 1 | 1:42 · 1.5 GB |
| 신뢰성 | `04be8fad6b06` · — · `afbe75513aa6` | 166,000 → QA 83,000(graded 33,000·boolean 50,000) | register_only 83,000(원천 CSV) | 3:12 · 3.4 GB |
| 017 뉴스 | `e8ff934c892b` · `054a9514550f` · `d29454cbd011`(D2-0113 뒤 — 처음 `19544a2c9701`) | 8 파일 179,965 레코드 → 지문 179,770 + QA 359,934 | span_relocate_failed 3(원천 답이 지문에 없음)·evidence_unlocated 120(D2-0113 ③ 전 122)·split_conflict 744(같은 지문이 두 과제 파일에) | 8:32 · 20.0 GB(자식 포함) |

**판 6 다섯 원천의 판 7 전량 재생성(2026-10-19, 같은 임시 루트 — 사용자 `output/` 은 아직 쓰지 않음, ㉠)**: law `20e250b391f6`·`14aa12204541`, precedent `dd490b1b4451`·`2309819ac5cb`, admrul `b3616bd230f4`·`6a455922fe90`, aihub_115 `9c0dee942fa8`·`39ef859b5727`·`2369d81d2adc`, aihub_mrc016 `20cf88ba0c6f`·`8a7728c1d8ce`·`4a20afd47c07`. 열 원천 26개 산출물이 두 번째 루트(`work/ingest/v7/full/out2/`)에서 content_id 전부 같고, 첫 루트 재실행은 26개 모두 재사용, 단독 postcheck 26개 통과. **최종(2026-10-19, 라벨 면제를 좁힌 D2-0113 ①·⑤ 뒤 코드)**: `output/` 와 두 번째 깨끗한 루트 `work/ingest/v7/final/root2` 에서 content_id 26/26 같음(위와 다른 것은 019 qa `b4891246465c` 하나), `output/` 재실행 26/26 재사용, 판 6 산출 12개 `output/_retired/` — 목록 `work/ingest/v7/final/output/content_ids.tsv`, D2-0113 ⑩ ㉠. 판 6 대비(`work/ingest/v7/full/cmp_v6v7.py`·`cls016.py`): raw 행은 다섯 모두 같음(content_id 차이는 manifest 의 계약 판·권리 행위 셋·AI Hub `rag_index` poc_only(D2-0082 ③)·params) · 문서 수·id 같음, 본문이 달라진 문서는 admrul 1(`admrul:2200000107051` — VML·Office 태그 지움, D2-0069 ⑫, 878자 줄어듦) 뿐, 문서 메타데이터는 `render.version` 3 → 4 와 QA 원천 문서의 `origin_method` 추가 · QA 수 같음, 바뀐 것은 판 7 새 키(dialogue·review·origin_parts·third_party_excerpt), `origin_method` unknown → human(sources.toml D2-0077 ①), 016 답 스팬 4,574 새로 찾음(공백 접기 ⑬ — span_relocate_failed 4,859 → 285)·1,009 끝 공백만 다름(같은 시작, 원천 답 앞뒤 공백을 렌더 구간에서 뗌)·근거 7,333 새로 찾음(evidence_unlocated 7,339 → 6), 115 근거 27,269 새로 찾음(공백 무시 ⑭ — evidence_unlocated 기록 57,788 → 46,079), 원천 보존(②) 016 clue_text 7,335·text 5,583, 115 summ_contxt 19,654·summ_pass 7,615 기록.

조율자 판정 D2-0113(2026-10-19) 반영: ① 짝 문서를 찾은 `label` 기록은 질문·지시가 없어도 exclude 아님(`qa.prompt_exempt` — 어댑터·`qa_record.required_fields`·`ingest.qa_triage_recheck` 가 같은 함수; 지금 label 을 내는 어댑터는 019 하나 — prompt_missing 9,000 → 241: 짝 XML 파싱 실패 240 + 짝 문서 empty_body 1) ② 스팬·근거 text 는 렌더 구간 글자 그대로, 원천 문자열(NFC)과 다르면 원천 값을 `metadata.src` 에 원래 필드 이름으로 — 016·017 은 `clue_text`(근거)·`text`(답 스팬, `answers.text`), 115 는 근거 필드(`summ_contxt`·`summ_pass`)마다 그 필드의 원천 값 목록(한 기록에 같은 필드 근거가 여럿). `ingest.qa_offset_recheck` 가 016·017 의 보존 규칙을 다시 계산해 대조 ③ 답·근거를 찾을 때 렌더와 같은 글자 정규화(엔티티 한 번 풀기·NBSP → 공백·NFC, `tracked.target_like_render`)를 먼저, 못 찾으면 원천 글자 NFC 로 한 번 더 — 017 근거 2건(`&#12539;`)이 새로 찾아짐, 016·115 답·근거와 017 답 스팬은 이 규칙으로 바뀐 것 0 ④ 스텁 휴리스틱 범위·019 XML 407 복구 안 함·신뢰성 location·review 는 그대로. **알려진 한계**: 행정 6문서(예 `HJ_K_166093.csv` 문장번호 35·36)는 원천 CSV 행 경계가 `<img …>` 와 `</img>` 사이를 갈라, 홀로 남은 `</img>` 가 §4.1 태그 규칙으로 지워짐(본문 글자 손실 아님). 남은 확인 거리: 019 라벨 240건·형사·행정 라벨의 src_split `unknown`, 범위 밖 약관 XML 167건이 순서 규칙대로 parse_error 로 셈.

#### 회차 4 — 자리만(필드 대응은 회차 4 계약에서)

아래는 검토 문서와 인벤토리에서 읽은 **잠정** 모양입니다. 회차 4 에서 표본을 다시 보고 위 두 표와 같은 수준으로 채웁니다. v1 참고(읽기 전용, D2-0054): `dsm/pipeline/stages/s01_acquire/run.py:2360`(형사법 SFT — 원문 열쇠를 `info` 의 끝이 `Id` 인 키에서 찾고 이름을 박지 않음, `label.input` 없는 「요약하시오」를 셈, 같은 바이트 라벨 JSON 14건을 한 번만)·`:2923`(법률분석 QA — `reference_rules` 첫 조각으로 법 분포를 셈), `dsm/pipeline/stages/s02_clean/config.yaml:91`(payload 모양 → 질문·답 대응표, 표에 없는 모양은 지어내지 않고 격리·계수).

| 어댑터(원천 키) | 갈래 | 하위(잠정) | kind(잠정) | 지문·doc_role | src_split 근거 |
|---|---|---|---|---|---|
| `aihub_criminal`·`aihub_admin`(형사법·행정법 LLM) | b | 법령·판결·결정례·해석례 × QA·SUM | QA → `free`, SUM → `summary`(`label.input` 이 없으면 원문은 doc_ref 로만 — 못 붙이면 `instruction_only`) | 원천 CSV(`source/{TS,VS}_*`, 문장 행 재결합)를 **문서**로(`corpus`), QA 는 `info` 의 `*Id` 로 doc_ref | 라벨 split 은 corpus 사본에 없음(복원 매핑은 work/ 에만 — 파이프라인 입력 아님, T-15). 원천 CSV 는 TS/VS 디렉터리 |
| `aihub_civil`(민사법 LLM) | a | 판결문·심결례·유권해석·법령 × 질의응답·요약 | `free`·`summary` | 레코드의 `sentences` 를 **한 벌로 접은 문서**(`qa_context`, CPT 제외 — D2-0061 ④) | 라벨 split(corpus 사본에 없음) |
| `p019`(019 판결서·약관) | a + 원천 XML | `judgment`·`terms`(파일 단위 — 원천 디렉터리 `TS_2.약관`·`VS_2.약관`·파일 이름 `*_가공.json`; 약관 = 범위 밖, `out_of_scope_subsets = ["terms"]`) | `label`(`disposalform`·`relateLaword`) | 원천 XML(`source/{TS,VS}_1.판결문`)을 문서로(`corpus` [해석]), 라벨 JSON 은 doc_ref | 원천 XML 디렉터리 TS/VS + `source/MANIFEST.tsv` |
| `p114`(114 지식관계) | a | 전부 범위 밖(`["all"]`) | `relation` | 지금은 등록만이라 text·qa 는 빈 산출물. `out_of_scope_mode = include` 로 바꾸면 SbL 본문(`{text}`)을 문서(`corpus`)로 낼 자리 — 회차 4 계약에서 정함 | — |
| `mrc151`(151 금융·법률 MRC) | a | 016 과 같은 다섯(`unanswerable` 없음, `qa_type` 번호 체계가 다름) | 016 과 같음 | 문단을 `qa_context` 로, 표 문항은 §4.5 ⑥ | 파일 이름 `TL_`/`VL_`. 같은 문맥이 Train·Val 에서 다른 `context_id`(id 로는 못 잡음 — `split_conflict` 는 `doc_id` 로) |
| `rlhf`(RLHF) | c | `sft`·`rm`·`ppo` | `free`·`preference`(`answer01~05` 를 `ranking` 으로, 원래 위치 보존)·`prompt_only`(`origin_method = llm_assisted` [추론]. 옛 「RM 순위만 선호 학습」(D2-0061 ⑦)은 사람 결정 D2-0082 ① 로 거둠 — 원천 전체가 학습·평가 제외·등록만, 판 7 에서 qa 를 낼지 정함 §11.6 항목 4) | 없음(text 산출물 없음) | `none`(Training/Validation 배치는 질문/정답 분리이지 split 이 아님 ㉠) |
| `trustbench`(신뢰성 벤치) | c | `harmlessness`·`helpfulness`·`honesty`·`honesty_train` | `graded`(후보 5개 + `label`·`correct_point`), `honesty_train` 은 `boolean` | 없음(text 산출물 없음) | 파일 이름 `_val`·`_train` |
| `rag`(RAG) | a | 구어체 SL·문어체 WL | `free`(합성, `origin_method = llm_assisted` [추론]) | 청크를 문서로(규칙대로 `qa_context`, 사람 결정 대기 — §2.3 「doc_role 배정」) | `none` |

## 5. triage — 표시만 하고 지우지 않는다

**제외는 삭제가 아니라 사유 표시입니다**(설계 §5.4). ingest 의 triage 는 「확실히 망가진 것」만 `exclude_reason` 으로, 나머지는 `flags` 로 표시하고, 쓸지 말지는 prep·레시피가 정합니다. 닫힌 목록의 정본은 types.toml `[types.raw_files.enums]`·`[types.text_jsonl.enums]` 입니다.

**회차 4 예고(D2-0065·D2-0071 ②)**: 첨부의 변환 경로 배정은 `route_assignment = by_canonical_format` 로 ingest 가 합니다 — 정본 형식(HWP·HWPX·HML·DOCX·XLSX → `hwp2md`, PDF → `pdf2md`, 이미지 전용 PDF 는 D2-0022 로 제외 — 그 판정은 pdf2md 가 함, ingest 는 PDF 바이트를 열지 않음(D2-0174 ①)), 같은 문서의 HWP·PDF 쌍은 HWP 정본(`canonical`)이되 **그 쌍의 PDF 도 `convert = true`·`route = pdf2md` 로 배정**합니다(HWP 변환이 실패해도 문서를 잃지 않게; 어느 결과를 쓸지는 prep 이 고르고 변환기는 서로의 결과를 보지 않음 — 도구 독립성). 메타데이터 관련성 1차 등급은 `relevance_meta = rules_v3`. 변환기(pdf2md·hwp2md)는 이 `raw_files` 의 `triage{convert, route, canonical/canonical_of, exclude_reason, relevance_tier_meta}`·`attached_to`·`origin` 만 읽고 스스로 형식을 판정하지 않습니다. 이 판은 둘 다 `none`(`triage.convert`·`route`·`relevance_tier_meta` = null)이고 표·검사는 회차 4 계약에서 채웁니다.

**문서의 exclude_reason 은 하나**입니다. `body_in_attachment` 는 「본문이 빔」의 특수한 경우(첨부가 등록됨)라 둘은 겹치지 않습니다 — 본문이 빈 문서는 첨부가 있으면 exclude_reason·flags 모두 `body_in_attachment` 하나, 없으면 `empty_body` 하나. 그 밖의 flags(`noncurrent_version` 등)는 걸린 것을 모두 적습니다.

**`response_stub` 과 `empty_body` 는 가릅니다**: 앞은 원천(API·내려받기)이 내용 대신 오류·안내 문구나 경고 페이지를 돌려준 것(다시 받으면 고쳐질 수 있음 — 수집 문제)이고 **raw_files 쪽 표시**입니다 — 그런 레코드 파일·첨부는 문서가 되지 않습니다. 뒤는 원천이 정상 응답했으나 본문이 없는 것(다시 받아도 같음 — 원천의 사실)이고 **문서 쪽 표시**입니다.

**판정자는 원천이 이미 적어 둔 필드를 먼저 씁니다.** 제목·내용 휴리스틱은 원천 필드가 없을 때만, 독립 신호로 오분류를 재고 씁니다.

### 5.1 원천 파일·문서의 표시

| 표시 | 대상 | 판정자 | 근거·검증 |
|---|---|---|---|
| `empty_body` (exclude) | 판례 | `판시사항`·`판결요지`·`참조조문`·`참조판례` 가 모두 비고, `전문` 에서 【 】 표제 줄과 【연관판결】 아래 값 줄(`법원,사건번호,심급`)을 빼면 글자가 남지 않음 | 원천이 응답은 정상으로 했고 판결 본문만 없는 경우(데이터셋 README 가 「본문이 비어 있는 판례」라 부르는 것, ㉢ 독립 신호). README 의 건수와 이 규칙의 실측이 다르므로 불일치 건을 전부 열어 어느 쪽 정의가 다른지 적는 것이 단위 시험의 몫(수치는 §9 기준선). 「표제가 연관판결뿐」으로 좁히면 【청구취지】 만 남은 빈 본문을 놓침 |
| `response_stub` (exclude, **raw**) | 법령·행정규칙 레코드 파일, 첨부 — 원천이 내용 대신 오류·안내를 돌려준 것만 | Open API 빈 응답 문구(「일치하는 … 없습니다」), 첨부 자리에 온 HTML·JS 경고 페이지(`magic = html` 이고 확장자는 문서 형식) | 레코드 파일이면 문서를 내지 않음(§3 closure). 법령·행정규칙 JSON 에는 2026-10-15 기준 없음(검사는 유지), 첨부에는 있음 — §9 기준선 |
| `empty_body` (exclude) | 법령·행정규칙의 **모든 문서 종류**(main·부칙·별표) | 렌더 결과에서 헤딩 줄을 뺀 본문이 빔(그리고 아래 body_in_attachment 가 아님) | 제목만 든 문서를 내고 표시(§3 closure). 별표·부칙도 헤딩만 남으면 같음 — 건수는 measures |
| `empty_body` (exclude) | 115 SbL 원문(`p115_precedent`·`p115_adjudication`, 계약 판 6 에서 본문으로 올림) | 법령·행정규칙과 같은 일반 규칙 — 렌더 결과에서 헤딩 줄을 뺀 본문이 빔. 위 판례 행의 【연관판결】 규칙은 쓰지 않음(그 판정자는 HF 판례 원천 필드용) | 제목만 든 문서를 내고 표시. `ingest.triage_recheck` 가 이 규칙으로 다시 계산 |
| `body_in_attachment` (exclude) | 행정규칙의 모든 문서 종류 | 본문이 비었고, 그 레코드의 main id 가 raw_files 의 어떤 행의 `attached_to` 에 있음(첨부가 실제로 등록됨). 링크만 있고 내려받지 못한 첨부는 해당 없음 → empty_body | 본문은 첨부(HWP·PDF)를 변환해야 얻음 → 첨부 경로 배정(다음 판)의 대상 |
| `noncurrent_version` | 행정규칙 | `현행여부 = N`(원천 필드). `history_versions = include` 일 때만 문서에 붙음 | `register_only`(D2-0058 ③ 의 값)면 그 레코드는 문서를 내지 않고 raw_files 행에 `exclude_reason = noncurrent_version` 이 붙음 — 아래 행 |
| `noncurrent_version` (exclude, raw_files) | 행정규칙 원천 파일 행 | `history_versions = register_only` 이고 그 파일의 레코드가 `현행여부 = N` — flag 와 `exclude_reason` 에 같은 이름(다른 exclude 처럼 exclude_reason ⊆ flags). 판정 순서 빈 응답 스텁 → 파싱 실패 → 연혁 판(앞의 것이 붙으면 뒤는 보지 않음) | 등록·해시는 그대로(지우지 않음). 그 판에 딸린 첨부 행의 `attached_to` 는 문서가 없는 main id 를 가리킬 수 있음 — 첨부 경로 배정(다음 판)이 다룸 |
| `superseded_version` | 행정규칙 | 같은 `행정규칙ID` 에 `현행여부 = Y` 인 판이 따로 있음 | 학습에 넣을지는 prep·레시피 |
| `out_of_scope` (exclude, raw_files — 계약 판 5) | 범위 밖 하위의 원천 파일 행 | 파라미터 `out_of_scope_subsets` 에 든 하위(하위 판정 = 어댑터 표 §4.6 의 원천 배포 구조·원천 필드)이고 `out_of_scope_mode = register_only`. 판정 순서 빈 응답 스텁 → 파싱 실패 → 연혁 판 → 범위 밖 | 등록·해시는 그대로, 그 레코드의 문서·QA 기록을 내지 않음(`records_out_of_scope_excluded`). D2-0061 ①(114 세법·019 약관 「등록만」) |
| `out_of_scope` (flag, 문서·QA 기록 — 계약 판 5) | 범위 밖 하위의 문서·QA 기록 | 위와 같은 하위이고 `out_of_scope_mode = include` | 내고 표시만 — 쓸지는 prep·레시피 |
| `dup_group` (필드) | 문서 | 제목 줄(첫 `# ` 헤딩)을 뺀 본문을 공백 정규화(연속 공백 → 1, 앞뒤 제거)한 문자열의 sha256. **계약 판 12(§17.3 ②): 방언 `raw` 문서는 제목 줄을 빼지 않고 전체 text** — 첫 `# ` 줄이 렌더 제목이 아니라 원문이므로. 묶음 크기 ≥ 2 일 때만 값 | **대표를 고르지 않습니다**(아래) |
| `dup_group` (필드) | raw_files | 바이트 sha256 이 같은 행 | 같음 |
| `format_mismatch` | raw_files | `magic` ≠ 확장자가 기대하는 용기(대응표 = types.toml `[types.raw_files.enums].expected_magic`: hwpx·hwtx·docx·xlsx → zip, hwp·doc·xls → ole, …) | 옛 HWP(3.x) 같은 정상 파일도 걸리므로 exclude 아님 |
| `junk_file` (exclude) | raw_files | 운영체제·오피스 부산물 파일명(닫힌 목록): `Thumbs.db`·`desktop.ini`·`.DS_Store`, 그리고 이름이 `~$` 로 시작하는 오피스 잠금 파일. 이름 비교는 대소문자 무시 | |
| `unindexed` | raw_files | 첨부 디렉터리에 있으나 첨부 색인에 없음 | `attached_to` 는 빈 목록 |
| `archive_member` | raw_files | 풀린 압축의 멤버. 색인 행의 `path` 가 없고 확장자를 뗀 디렉터리가 있으면 그 디렉터리를 풀린 압축으로 봄 | `origin.archive` = 색인의 원래 압축 이름 |
| `noncanonical_twin` + `canonical = false` | raw_files(첨부만) | 같은 규칙의 같은 문서가 HWP/HWPX 와 PDF 로 다 있으면 HWP 쪽이 정본(설계 §4 hwp2md 행). 짝 = 별표는 첨부 색인의 `(rules, label)`, 일반 첨부는 `(rules, NFC 파일명에서 확장자를 뗀 것)` | PDF 행의 `canonical_of` = HWP 행 id. 첨부가 아닌 행은 항상 `canonical = true` |
| `encrypted`·`parse_error` | raw_files | 암호 문서 / 레코드 파싱 실패(빈 응답 스텁으로 판정된 레코드는 `parse_error` 가 아니라 `response_stub` — 스텁 판정이 먼저) | `encrypted` 는 경로 배정 판에서 채움(이 판은 parse_error 만) |

- **정확 중복도 표시만 합니다.** 보존 ID 는 prep 보다 먼저, 그리고 ingest 뒤에 고정됩니다(`pbench holdout --ids-only`, D2-0031). ingest 가 중복 묶음에서 대표를 고르면, 보존분에 뽑힌 문서와 똑같은 사본이 「대표」로 학습에 들어갈 수 있습니다. 그래서 묶음 id(`dup_group`)만 붙이고 대표 선택은 split-aware 인 prep 이 합니다.
- **`history_versions = register_only` 일 때**: `superseded_version` 은 나오지 않습니다(그 대상인 연혁 판이 문서가 되지 않음). 문서의 `dup_group` 은 **낸 문서끼리만** 묶으므로, 짝이 연혁 판뿐이던 현행 판 문서에는 `dup_group` 이 붙지 않습니다(raw_files 쪽 바이트 `dup_group` 은 연혁 판 파일까지 그대로). 보존 ID 선고정·split-aware 정제가 보는 집합이 낸 문서이기 때문입니다.
- 법령 시행일자가 수집 시점보다 뒤인 판처럼 시점에 따라 갈리는 표시는 하지 않습니다(기준일이 실행 시각에 묶여 결정성을 깸). `metadata.src.시행일자` 로 하류가 판단합니다.

### 5.2 QA 기록의 표시 (계약 판 5)

**QA 기록의 exclude_reason 도 하나**입니다(계약 판 6 에서 본문으로 올림 — 회차 3 구현이 정한 것, D2-0069 ②). 아래 exclude 표시가 여럿 걸리면 flags 에는 모두 적고 `exclude_reason` 은 **`prompt_missing` → `answer_missing` → `answer_not_in_options` → `span_relocate_failed`** 순서의 첫째 하나입니다(원천 결손 → 구조 → 오프셋 순; 문서 쪽 「exclude 하나」와 같은 원칙). 그럴듯한 오답 스팬만 실패한 `span_relocate_failed`(kind `unanswerable`)는 flag 만이라 순서에 들지 않습니다. `ingest.qa_triage_recheck` 가 이 순서로 다시 계산합니다.

QA 기록의 표시도 **구조로 확정되는 사실만** 붙입니다. 「이 질문은 지문 없이 뜻이 없다(맥락 의존)」·「답이 지문과 맞지 않는다」·「1위 답이 질문을 되풀이한다」·「답이 너무 길다」는 판단 규칙이고 원천에 그런 필드가 없으므로 ingest 가 붙이지 않고 **prep 이 라벨로 확정**합니다(`clean_qa_jsonl` 의 quality_flags, config `qa.quality` — D2-0061 ⑤). 닫힌 목록의 정본은 types.toml `[types.qa_jsonl.enums]`.

| 표시 | 대상 kind·하위 | 판정자 | 근거 |
|---|---|---|---|
| `prompt_missing` (exclude) | 모든 kind — 단 `dialogue`, 그리고 `label` 이면서 `doc_ref` 가 제외되지 않은 문서로 풀린 것(`resolved = true` 이고 그 문서가 같은 실행 text 산출물에 exclude_reason null 로 있음 — 문서는 제외돼도 text 산출물에 남으므로 판정은 그 문서의 exclude 표시; 생산자는 text 단계와 같은 렌더로 짝 문서를 다시 판정, postcheck 는 parent text 산출물의 표시로 대조)은 제외(D2-0113 ① — 분류 대상이 문서라 입력은 doc_ref) | 원천의 질문·지시가 모두 빔 | 레코드는 내고 표시(`qa_record.required_fields` 는 exclude 가 없는 레코드에만 질문·지시를 요구) |
| `answer_missing` (exclude) | 모든 kind | kind 가 요구하는 답 필드(types.toml `kind_shape`)의 원천 값이 빔 | 레코드는 내고 표시(제외는 삭제가 아님) — `qa_item_closure` 가 닫힘 |
| `answer_not_in_options` (exclude) | `choice` | 정답 문자열(NFC)과 같은 보기가 없음 | 다지선다로 쓸 수 없음 |
| `span_relocate_failed` (답 스팬이면 exclude, 그럴듯한 오답 스팬이면 flag 만) | `span`·`unanswerable` | §4.5 ③ 까지 해도 렌더 본문에 답 문자열이 없음 | 원천 오프셋은 `metadata.src` 에 남음 |
| `evidence_unlocated` | 근거 발췌가 있는 기록 | 발췌를 문서 text 에서 찾지 못함(오프셋 null) | 발췌 글자는 남음 — 근거 기반 SFT 형식은 쓸 수 있음 |
| `doc_ref_unresolved` | `context_mode = ref` | 짝 원천 문서가 이 실행의 문서가 되지 않음(짝 파일 없음·파싱 실패·제외) | 지문을 붙일 수 없는 QA — prep 이 config `qa.quality.context_dependent = attach_or_drop` 을 적용할 재료 |
| `doc_ref_key_mismatch` | 짝을 파일 이름으로 짓는 원천(115) | 짝 문서의 식별 값이 QA 쪽 값과 다름 | 짝은 유지하고 표시 |
| `instruction_only` | `summary` | `context_mode = none` 이거나 doc_ref 미해결 — 원문 없이 「요약하시오」만 남은 지시 | v1 교훈 L2(이대로 학습하면 못 본 것을 요약하라고 가르침). prep 이 config `qa.quality.instruction_only = drop` 을 적용 |
| `split_conflict` | `src_split` 이 있는 원천 | 같은 원천 문서(`doc_ref.src_value`)를 가리키는 기록이 원천 split 둘 이상에 있음 | 공식 split 을 믿지 않는 근거(§2.3) — 배정은 pbench |
| `out_of_scope` | 범위 밖 하위(`include` 일 때) | §5.1 과 같음 | |
| 판 12 표식 아홉(`prompt_redacted`·`think_truncated`·`last_turn_deleted`·`last_turn_review_rejected`·`forbidden_self_intro_regex`·`prompt_label_by_model`·`response_label_by_model`·`response_label_augmented`·`label_source_unknown`) | 판 9 QA 어댑터(표식마다 다름) | §17.3 ⑩·§17.4 의 표가 정본 — 원천 칸·글 구조(표지 짝)·사람 결정이 정한 정규식 하나(이 절 원칙의 예외, §17.4) | 표시만 — 거를지는 prep(D2-0258 (3)) |
| `dup_group` (필드) | 모든 QA 기록 | `kind` + 공백 정규화한 질문·지시 + 답(answer 의 kind 별 필수 필드를 정렬 키 JSON 으로) + 지문 문서 id 의 sha256. **graded 는 후보(응답) 본문도** — `prompt.options` 의 text 를 `src_pos` 순서로, 공백 정규화(계약 판 10, §15.3: 질문·등급이 같아도 응답이 다르면 다른 묶음). dialogue 는 발화 전부(§12.1). 묶음 크기 ≥ 2 일 때만 값 | 대표를 고르지 않음(§5.1 아래와 같은 이유 — split-aware 인 prep 의 일) |

## 6. 도구의 manifest 쓰기

설계 범위 안의 결정: ingest 는 `pmodel-core` 를 의존하지 않고 `pmodel_core/manifest.py`(stdlib 단일 파일)를 `src/pmodel_ingest/_vendor/manifest.py` 로 복사해 쓰며, 두 파일의 동일성은 계약 테스트가 확인합니다(설계 §2.3 규칙 1).

- manifest 의 `rights` 에는 행위 10개를 모두 씁니다(spine 의 manifest.py `RIGHT_ACTIONS` 10개 — 판 7 에서 7개에 serve_passage·cross_border_process·release_weights 를 더함). 규칙 판 번호는 이 문서에 옮기지 않습니다 — 정본은 manifest.py 의 `MANIFEST_RULES_VERSION` 이고, 산출물마다는 `resolved_config.yaml` 첫 줄 `# pmodel resolved_config (manifest rules <N>)` 에 보입니다.
- `logs/run_context.json` 의 키(회차 3 산출물에서 확인 ㉠): `argv`·`host`·`origin`·`params_ignored`·`paths`·`re_run`·`recipe` — 뜻은 §2.2 「resolved_config 와 run_context」와 설계 §6.6(선택 키 `dotlist`·`pmodel_core`·`started`·`finished` 는 값이 있을 때만). 규칙 판 번호는 run_context 에 없습니다.
- `resolved_config.yaml`·`logs/run_context.json` 은 vendored manifest.py 의 쓰기 함수로 씁니다(설계 §6.6 — 본문 닫힌 키 목록, 실행 문맥은 run_context). 하류 도구가 sources.toml 을 직접 읽어 보충하는 길은 쓰지 않습니다(§2.3 규칙 2, D2-0039 는 manifest parent 의 최솟값으로만 전파).

## 7. 정본 선언과 생성물

**정본의 갈래는 설계 §6.2·§6.6 을 따릅니다.** 파라미터의 정본은 pydantic 모델 `pmodel_ingest.params:RegisterParams`(v2, `extra="forbid"`, `frozen`, 중첩까지 forbid)이고, tool.toml `[parameters]` 는 그 `model_json_schema()` 에서 **생성한 것**입니다(`python -m pmodel_ingest toolspec`, 손으로 고치지 않음). 확장 키(`implemented`·`adapters`·`fields` 등)는 모델의 `json_schema_extra` 에 둡니다. 파라미터를 바꾸는 것도 계약 변경이라 모델을 고치기 전에 contract-designer 검토를 거칩니다. tool.toml 의 나머지 절(`[tool]`·`[adapters]`·`[[produces]]`·`[precheck]`·`[measures]`·`[errors]`·`[smoke]`)은 contract-designer 가 관리하는 선언입니다. `[adapters]`(구현·예약 어댑터 이름, 산출물 선택성 `produces_text`·`produces_qa`)의 정본은 그 표 하나이고 구현의 `params.IMPLEMENTED_ADAPTERS`·`PRODUCES_TEXT`·`PRODUCES_QA` 는 사본이라 개발 시험이 둘을 대조합니다. 오류 회복 문구에는 어댑터 이름을 나열하지 않습니다(D2-0071 ③). 계약 테스트(pmodel-testing)가 ① 파라미터 round-trip ② `[[produces]].postcheck` ⊇ types.toml `checks ∪ requires` ③ types 존재 ④ measures 이름 = measures.json 키를 확인합니다.

## 8. 설계 범위 안의 결정

장부 기록은 사람이 결정한 뒤에 합니다. 여기는 이 선언이 고른 것과 이유입니다.

| 결정 | 이유 |
|---|---|
| 괘선 표는 행 대응이 분명할 때만 GFM(여러 줄 행은 모든 칸이 줄마다 찰 때만 줄 = 행), 셀 안 줄 잇기 없음 | 행을 추측해 합치면 행 대응이 사라지고 조판 폭에서 끊긴 낱말에 공백이 끼어듦(재수지 대사 실측) |
| HTML 표 칸은 HTML 공백 규칙 | 브라우저가 보여 주는 값이 원문 |
| 꼬리표는 장·절 머리·헤딩·GFM 칸에서도 빼고 anchor 를 자리마다 정함 | 남은 꼬리표가 본문에 시점 정보를 섞음 |
| 판례 값 없는 표제는 싣지 않음 | 지워진 이름 자리의 빈 헤딩은 정보 없음 |
| 읽고 안 쓰는 원천 텍스트 필드를 measure 로 | census 에 「어디에도 없는 글자」가 보이게 |
| 빈 응답 스텁은 raw 쪽 표시이고 문서를 내지 않음, 빈 본문 표시는 모든 문서 종류 | 스텁은 수집 문제(레코드가 아님), 빈 본문은 원천의 사실 |
| 허용 목록 HTML 조각·U+00A0 → 공백을 정규화에 넣음, 가운뎃점 날짜 꼬리표 | 전송 형식의 흔적과 같은 뜻의 표기 변형 |
| fallback 코드 블록 안 빈 줄만 지움 | 괘선 표의 빈 줄은 줄 간격일 뿐, 다른 줄은 그대로라 열 위치 보존 |
| measure 값 null = 재지 않음, 0 = 0 | 「없음」과 「0」을 가름(v1 교훈) |
| resolved_config `source_review` 에 권리 미결 표시 | manifest 필드는 고정, 산출 기록에 미결 상태를 남김 |
| `rights` 를 캐시 키에 넣음 | 권리 변경 = 새 산출물, 기존 것은 불변 + 하류 STALE. 캐시 키에서 빼면 권리를 내려도 예전 산출물이 계속 돌아옴 |
| 판례에 data_prec 사건종류코드 조인 | D2-0010(정본 = HF parquet + data_prec 코드). 법원종류코드는 원천에 값이 없어 제외 — D2-0059 ④(D2-0010 보충) |
| 원천 식별 필드 목록은 sources.toml `id_fields` | spine(types.toml)은 분야 중립 — 검사는 일반형, 어휘는 인스턴스 층 |
| 원천마다 산출물을 따로(raw_files·text_jsonl 각 하나) | 권리가 산출물 단위·최솟값 전파라 섞으면 약한 원천이 강한 원천을 막음(D2-0039) |
| text_jsonl 의 parent = 같은 실행의 raw_files | 계보와 권리 전파를 표준 규칙 하나로 |
| 판례 섹션 「이유」→「전문」, 「참조판례」 추가 | 원천 필드 이름을 따름(§4.3). 설계 §6.8 표를 함께 고침 |
| 행정규칙은 항까지만 목록화 | 원천에서 호·목 경계가 사라져 결정적 복원 불가(§4.4) |
| 법령 편·장·절 머리는 문단 | 헤딩 3단(법령명·조·…)에 장의 층이 없음 |
| 정확 중복은 묶음 표시만 | split-aware 원칙(D2-0031)을 ingest 단계에서도 지킴(§5) |
| main 문서는 스텁·파싱 실패·연혁 판 제외가 아닌 레코드마다 하나(빈 본문도) | 레코드 ↔ 문서 수지를 postcheck 로 닫기 위함(§3) |
| 원천 문자열 정규화는 §4.1 의 1~7(CDATA → HTML 조각 → 엔티티 → 줄 바꿈 없는 공백 → NFC → 줄 단위 공백 → 문단), 그 밖에는 구조 모양 무력화(역슬래시)만 | 엔티티·CDATA 는 원문이 아니라 전송 형식의 흔적. 서식 밑줄·표 문자 같은 원문은 보존, 허용 외 문법은 measure(§6.8) |
| `response_stub`(원천이 오류·안내를 돌려줌)과 `empty_body`(정상 응답, 본문 없음)를 가름. 판례 산재의 머리줄뿐인 본문은 `empty_body` | 회복 경로가 다름(재수집 vs 원천의 사실) |
| 비표준 날짜 꼬리표(`<개정 ‘09. 11. 3>`)도 꼬리표 | 같은 뜻의 표기 변형. 빼지 않으면 본문에 시점 꼬리표가 섞임 |
| 경로는 NFC 가 정본, 디스크 이름이 다르면 `path_on_disk` 에 실제 이름 | NFC 검사와 존재 검사가 함께 성립 |
| postcheck 에 triage 재계산(`ingest.triage_recheck`)과 공백 규칙 | 해시 일치만으로는 표시 누락을 못 잡음 |
| measures.json 은 이름 → 값만 | 설명은 선언(tool.toml)과 문서에 한 곳 |
| 연혁 판 제외는 문서를 내지 않고 raw_files 행의 `exclude_reason = noncurrent_version` 으로(계약 판 3) | D2-0058 ③ 「등록만」. 문서로 내고 표시만 하면 하류가 빠뜨리는 순간 구법이 학습·색인에 섞임. 판정자는 원천 필드 `현행여부`(휴리스틱 아님) |
| 연혁 판 수를 `records_history_excluded` 로 따로 셈 | 레코드 ↔ 문서 수지(`record_document_closure`)를 닫으려면 문서를 내지 않은 이유마다 수가 있어야 함 |
| measure 의 null 은 「그 파라미터가 없음」 다섯 경우뿐(닫힌 목록) | 「해당 없음」을 도구마다 다르게 해석하지 않게. 그 구조가 없을 뿐인 어댑터의 `render_*` 는 렌더 공통 경로가 세므로 0 |
| resolved_config 본문에서 `log_level`·`num_workers` 를 뺌(값은 run_context `params_ignored`) | 결과에 영향 없는 값이 content_id 를 가르면 재현성 시험이 깨지고, 캐시 키(그 값을 무시)와 정체성이 어긋남 |
| `network_required` 오류 삭제 | 생산하는 코드 경로가 없음(register 는 네트워크를 쓰지 않음). collect 명령이 들어올 때 명령별 network 와 함께 다시 선언 |
| 짝 없는 `<table…>`·`</table>` 은 표 구간을 열지 않고 태그만 지움(계약 판 3) | 닫히지 않은 여는 태그를 문자열 끝까지 표로 보면 뒤 문장이 칸 밖 글자로 버려짐(행정규칙 실측 ㉠). 홀로 있는 표 부속 태그와 같은 처리 |
| `--precheck-only` 는 status.json 을 쓰지 않음 | 점검이 마지막 실행 기록(산출물 위치)을 덮으면 안 됨 — 사용자 점검 N2 |
| 괘선 표 판정을 별표 밖 본문(부칙·조문·항·호·목)에도 적용(계약 판 4). 별표 밖에서는 첫 글자가 박스문자인 줄만 괘선 줄 | D2-0058 ①(ingest 는 원문 보존, prep 이 정규화)이 별표 밖 표에도 서야 함 — 문단 규칙(줄 단위 공백·빈 줄 넣기)이 표의 줄머리 공백과 행 붙음을 깨고, 울타리 밖이라 prep 의 `table.box_normalized` 가 찾지 못했음(data-engineer 계약 판 3 점검). 별표는 글자로 시작하는 표 줄이 흔해 기존 정의 유지, 별표 밖의 줄 중간 괘선(`<img>` 대체 글자 한 줄 표·줄바꿈 잃은 행정규칙·산식 줄)은 행이 없어 산문으로 |
| 목록 항목 안의 표는 이어 쓰기 들여쓰기(2d+2)를 모든 줄 앞에 붙이고 앞뒤 빈 줄 | CommonMark 에서 그 항목 안에 남고(목록이 끊기지 않음) 원문 줄머리 공백도 보존. 0열로 꺼내면 뒤의 깊은 항목(4칸 이상 들여쓴 `- `)이 들여쓰기 코드 블록으로 읽힘 |
| measure `render_annex_table_fallback` 을 `render_box_table_fallback` 으로 개명(계약 판 4) | 계약 판 4 부터 별표 밖 표도 세는데 이름이 「별표」라 운영자가 measures.json 을 잘못 읽음. 하류 소비자가 아직 없고 계약 판 4 재실행 전이라 지금이 가장 쌈 |
| 한 줄짜리 괘선 구간도 표 후보(too_small → 코드 블록) | 분수선·테두리를 원천만으로 가르지 않고 원문 줄을 그대로 보존(규칙 하나) |
| `logs/measures_meaning.json` 은 tool.toml 줄 주석을 기계적으로 옮김 | 손으로 쓴 사본이 정본과 반대 뜻을 적은 일이 있었음(감사 N6) — 설명은 한 곳 |
| (계약 판 5) QA 기록을 세 번째 산출물 `qa_jsonl` 로, 디렉터리 `records/` | 사람 저작 QA 를 담을 human 타입이 없었음(검토 문서 G1). `documents/` 와 이름부터 갈라 QA 기록이 문서로 소비되는 사고를 막음 |
| (계약 판 5) 산출물 선택성은 어댑터 목록(`[adapters].produces_text`·`produces_qa`)으로 정적, 목록에 든 어댑터는 0 개여도 빈 산출물 | 데이터를 보고 정하면 레시피 outputs·캐시가 실행 전에 역할 집합을 모름. QA 없는 원천의 `-qa`, 문서 없는 원천의 `-text` 는 아무도 쓰지 않으므로 내지 않음 |
| (계약 판 5) qa 의 parents = raw + text(같은 실행) | doc_ref 의 대상이 그 문서이고, 스팬·doc_role 짝을 소비자도 manifest parents 로 다시 검사할 수 있게 |
| (계약 판 5) prompt·answer 의 키를 kind 와 무관하게 언제나 모두 둠(값 없음 = null·빈 목록) | 소비자가 kind 마다 키 유무를 분기하지 않게. kind 별 필수 값은 types.toml `kind_shape` 한 표 |
| (계약 판 5) kind 에 `graded`(후보마다 허용·점수)·`prompt_only`(답 없는 질문)를 더함 | 신뢰성 벤치(후보 5개 + 허용 벡터·점수)와 RLHF PPO(질문만)가 검토 문서의 10종 어디에도 맞지 않음. `dialogue` 는 쓰는 원천이 없어 넣지 않음(판 5 당시 — 2026-10-17 반입한 다턴 대화 원천 때문에 계약 판 7 에서 넣음, §12.1) |
| (계약 판 5) 답 없음 문항의 원천 오답 스팬은 `answer.plausible_spans`(answer.spans 는 빈 목록) | 같은 필드에 두면 소비자가 오답을 정답 스팬으로 읽음 |
| (계약 판 5) ingest 의 QA 표시는 구조로 확정되는 것만, 맥락 의존·답-지문 대조·질문 반복·길이는 prep | 원천에 판정 필드가 없는 판단 규칙(휴리스틱)을 ingest 가 박으면 원천 충실성이 깨지고, 규칙을 바꿀 때 ingest 산출물 전부를 다시 만들어야 함. 문서 쪽의 역할 분담(ingest 최소 triage, 판단은 prep)과 같음 |
| (계약 판 5) 오프셋은 렌더 뒤 text 기준으로 위치 대응 → 다시 찾기 순으로 옮기고 전수 대조 + 재계산 대조 | NFC·방언 렌더가 원천 오프셋을 밀어 냄(㉠). 같은 글자를 다른 자리에서 찾은 것은 `text[start:end]` 대조만으로는 못 잡으므로 `ingest.qa_offset_recheck` 를 둠 |
| (계약 판 5) doc_role 은 계약 판 5 부터 모든 문서에 적고, 판정자는 원천의 배포 구조 | 필드가 없으면 corpus 로 읽는 규칙(types.toml)이 옛 산출물을 살리되, 새 산출물은 생략하지 않아 QA 지문이 corpus 로 새는 길을 `ingest.doc_role_rule`·`qa.embedded_context_role`·`ingest.qa_context_documents` 셋이 막음 |
| (계약 판 5) 범위 밖은 `out_of_scope_subsets`(sources.toml) + `out_of_scope_mode`(config) 두 파라미터, 「등록만」은 raw `exclude_reason` | 어느 하위가 범위 밖인지는 원천 레지스트리의 사실, 등록만/표시하고 냄은 사람이 고르는 포함 기준(config `qa.out_of_scope`). 연혁 판(D2-0058 ③)과 같은 모양 |
| (계약 판 5) 원천 split 은 어댑터 규칙으로 기록만, corpus 사본에서 사라진 split 은 `unknown` | 복원 매핑이 work/ 에만 있음 — 에이전트 산출은 파이프라인 입력이 아님(D2-0021). 복원은 corpus 에 고정한 매니페스트로(T-15) |
| (계약 판 5) 115 SbL 판례 렌더는 정본 판례 규약을 따르되 섹션 이름은 원천 필드(`판례내용`) | 원천 필드 이름을 따르는 기존 규칙(§4.3 「이유」→「전문」)과 같음 |
| (계약 판 5) QA id 의 위치 접미사(`<레코드 키>:<i>`)는 원천 목록 안 위치 | 원천 문항 id 가 없는 원천(115 쟁점)에서 결정적 id 를 지을 재료가 원천 위치뿐. 실행 순번이 아니므로 재실행에 안정 |

**열린 항목(사람 결정)**: 계약 판 5 에서 둘 — RAG 청크의 doc_role(규칙대로 qa_context 로 적었고, CPT 원천으로 쓰려면 D2-0061 ④ 의 예외가 필요), 민사법 run 을 켜는 값(`sources.use.aihub_civil = partial` 이면 spine 이 그 run 을 돌리지 않아 D2-0061 ① 「전부 등록」과 어긋남). 조율자가 열린 결정으로 올립니다. 그 밖에 ingest 구현에서 나온 Q2-035~039 는 2026-10-15 에 닫혔습니다 — 권리(D2-0058 ②)·연혁 판(D2-0058 ③)·괘선 표 정규화 자리(D2-0058 ①)·사건종류코드만 조인(D2-0059 ④)·합성 fixture 만 커밋(D2-0059 ③).

## 9. 검증 기준선

data-engineer 가 제품 코드와 다른 손으로 원천을 직접 센 기준선이 있습니다: `scripts/research/2026-10-15_ingest_baseline/baseline.py` → `work/research/2026-10-15_ingest_baseline/baseline.json`(첨부 확장자 ↔ magic 표는 baseline.json 의 `행정규칙_첨부` 절). **파이프라인의 입력이 아니라 도구를 검증하는 기준**입니다 — ingest 의 measures(레코드 수·NFC 변경 수·첨부 수지·스텁 수)를 이 파일과 대조하고, 다르면 어느 쪽 정의가 다른지부터 적습니다(글자 수는 정의가 달라 직접 비교하지 않음). 수치는 이 문서에 옮기지 않습니다.

## 10. v1 에서 가져온 것 / 버린 것

> tool-builder, 2026-10-15. 읽은 v1(읽기만): `dsm/pipeline/stages/s01_acquire/{run.py,config.yaml}`(경로 NFC·xml_parse·acquire 탐침·census), `dsm/pipeline/dsm_core/{normalize,sources,handoff}.py`, `dsm/pipeline/stages/s02_clean/run.py`(box_to_markdown·article_title_dedup — 별표 GFM 을 ingest 가 내므로), `corpus/lawcorpus/{lawdl,precedentdl,admruldl}.py`, `dsm/contracts/corpora.yaml#normalization.law_annex`. 선독 메모 원본: `work/ingest/port-notes.md`(원천 프로파일 실측 포함). **가져온 것 13 / 버린 것 11 / v1 교훈 14.**

### 10.1 가져온 것

| # | v1 자리 | 동작 | v2 자리 |
|---|---|---|---|
| T1 | `s01/run.py:resolve_under`·`_listing` | 상대경로를 NFC 로 대조해 디스크 실물로 연다. 못 찾으면 예외(빈 목록 금지) | `register.resolve_inputs`(디스크 이름으로 열고 NFC 로 정렬·id), raw `path_on_disk` |
| T2 | `s01/run.py:disk_form`(§5.8(나) 수정판) | 이름 형태를 맨 위 한 겹이 아니라 **트리 전체**로 | `rawfiles.walk_files` 전수 + `path_nfc_collisions` |
| T3 | `s01/run.py:_xp_unescape_once` | 원천 이스케이프를 **한 번만**, 서로게이트·범위 밖 숫자 참조는 풀지 않음 | `adapters/common.unescape_once`(HTML5 이름 전체로 넓힘 — §4.1 정규화 3) |
| T4 | `s01/run.py:_xp_law_md` | 법령 구조: `조문여부 ≠ 조문` 은 편·장·절, 단 `조문번호 = "0"` 은 번호 없는 본문(v1 실측 30, v2 ㉠ 30) · 조/항/호/목 · 부칙 · 별표 라벨 `[구분 번호의가지]`(0 채움 번호는 정수로) · 렌더 안 하는 필드는 글자 수를 센다 | `adapters/law.py` |
| T5 | `s01/run.py:_xp_head` | 헤딩은 한 줄 | `common.head`(줄 안 공백은 보존 — §4.1 정규화 6 으로 바뀜) |
| T6 | `s01/run.py:_xp_prec_md`·`_PREC_BODY` | 판례 본문 필드 순서 판시사항→판결요지→참조조문→참조판례→본문 | `adapters/precedent.py` |
| T7 | `s02/run.py:box_to_markdown`·`_display_cols`·`_cells`·`_glyphs` | 괘선 표: 표시 폭(동아시아 2) 열 위치, 1열은 표 아님, 변환 전후 글자 수 감시(접힌 행 잇기는 가져오지 않음 — 계약 §4.1 조건 2 는 셀 안 줄 잇기를 하지 않음) | `adapters/boxtable.py`(판정은 §4.1 계약 규칙으로 — 10.2 D10) |
| T8 | `s02/run.py:article_title_dedup` | 헤딩 라벨과 본문 첫머리가 정확히 같을 때만 뗀다 | `law.split_article_head`(조문 머리를 원문에서 잘라 헤딩으로) |
| T9 | `s01/run.py:_acq_dupe_report` | 크기 상수 없이 「같은 해시가 몇 벌인가」 | raw `dup_group`·`raw_dup_groups` |
| T10 | inventory §7.4 B3 | **스텁은 크기가 아니라 내용으로** | `register.is_stub_bytes`(빈 응답 문구), raw `magic = html` 판정 |
| T11 | 기억 `stage-builder/project-escape-angle-brackets-in-md.md` 후반 | 코드 울타리는 본문 최장 백틱 + 1(최소 3) | `common.fence` |
| T12 | `first_run.md §5.8(가)` 수정판 | 다루지 못한 것은 전량 목록으로, 0바이트 산출을 만들지 않는다 | 파싱 실패는 raw flag + `logs/render_stats.json` 목록, 레코드 ↔ 문서 수지 postcheck |
| T13 | `handoff.py`(D-0242) | 기록된 해시를 **같은 함수로 다시 재어** 대조 | postcheck `ingest.sha256_from_bytes`(전수 재해시)·`artifact.files_listed`(verify_dir) |

### 10.2 버린 것

| # | v1 자리 | 버린 것 | 이유 |
|---|---|---|---|
| D1 | `source_self_escaping()`·`numeric_char_refs()`·`xml_preamble_recovery()` | 규칙을 공용 계약에서 런타임에 읽기 | 공용 계약 금지(설계 §2.3 규칙 2). 규칙은 코드·이 문서, 값은 Params |
| D2 | `_xml_worker`·`_xp_preamble_cut` | XML 파싱 경로 | v2 원천 셋은 Open API **JSON**(㉠ CDATA 0). CDATA 는 §4.1 정규화 1 이 표지만 지움(가드) |
| D3 | `_esc_md`·`_xp_text(escape=True)` | 본문 `& < >` 를 엔티티로 | v1 하류 `strip_markup` 정규식을 피하려던 것. v2 는 원문 글자 유지(하류는 태그 제거 정규식을 쓰지 않아야 함) |
| D4 | `tokenizer()`·`token_count` | ingest 단계 토큰 계산 | 토큰은 tokenizer_line 이 정해진 뒤(mix). ingest 는 코드포인트만 |
| D5 | `Measure`·`expectations`·`gates`·`Beat`·STALE/carry | 단위·게이트·상태 전이 | D2-0048: 도구는 측정만, 상태 = 산출물 유무 |
| D6 | `_xp_law_md` 의 `- 법령ID: …` 본문 메타 목록 | 메타를 본문에 | 메타는 `metadata.src`(§2.2) |
| D7 | `precedentdl.py:clean()` | data_prec 본문(정규식 HTML 제거) | 띄어쓰기 손실(`docs/data/corpus-review.md` §A). 본문은 HF parquet, data_prec 은 사건종류코드 조인만 |
| D8 | `lawdl.py`·`admruldl.py` 의 `cmd_export`(laws.jsonl·admrules.jsonl) | 파생 평문을 입력으로 | 항·호·목 중첩이 평탄화됨. R1 — `raw/*.json`(API 응답 그대로)을 읽음 |
| D9 | `Path(__file__)` 기준 데이터 경로·`DSM_*` env | 코드 위치 기준 경로 | 입력은 corpus_dir 기준 Params. (`Path(__file__)` 은 소스 digest 에만 씀) |
| D10 | `corpora.yaml#box_table_to_markdown.when` 열 일치 **≥ 0.9** | 괘선 표 변환 임계 0.9 | v2 계약(§4.1)은 「내용 줄의 세로선 위치가 **모두** 같음」(= 1.0). 0.9 는 병합 셀 일부를 추측해 폈다 |
| D11 | `_xp_fold_blanks`(울타리 안 연속 빈 줄 접기) | fallback 코드 블록 안 빈 줄 접기 | 「빈 줄 접기」가 아니라 계약(§4.1)은 울타리 안 **빈 줄 제거**로 정함(열 위치는 그대로). v1 의 접기는 버림 |

### 10.3 v1 교훈(경로)

1. `dsm/SP01_acquire/research/2026-08-22_source_inventory.md` §1 — 하위 88,400여 이름이 NFD 라 검증기 8개 전부 「없음」.
2. 같은 문서 §2·§7.4 — 판례 27.9% 가 126바이트 빈 응답. **크기가 아니라 내용으로**. v2 에서 같은 계열: data_prec `.na` 50,198개 전부 77바이트 같은 문구(㉠), 첨부 151바이트 JS 경고 15개(기준선).
3. 같은 문서 §3 — 태그 제거 정규식이 CDATA·`<개정 …>` 를 못 다뤄 법령 16배 과소계상.
4. `2026-08-24_s01_first_run.md` §5.8(가) — 모르는 확장자를 `([], None)` 으로 돌려 XML 18,000개가 기록 없이 사라짐.
5. 같은 문서 §5.8(나) — 이름 형태를 한 겹만 봄.
6. `dsm/.claude/agent-memory/stage-builder/project-escape-angle-brackets-in-md.md` — `<[^>]+>` 가 줄을 넘어 짝 없는 `<` 하나가 다음 문서들을 삼킴.
7. `2026-08-30_d0196_s01_defect_fix.md` §1 — CDATA 안 `&lt;` 를 다시 이스케이프해 학습 문자열에 `&lt;` 가 남음.
8. `2026-08-31_s01_four_fixes.md` ① — 숫자 참조 서로게이트는 쌍(U+F012B 사용자 정의 영역). 풀지 않는다.
9. 같은 문서 ② — U+FFFD 는 원천 글꼴이 적은 것. 고치지 말고 센다.
10. `dsm/.claude/agent-memory/stage-designer/feedback_rule_criteria_from_source_fields.md` — 별표 판정자는 원천 `별표구분`(오분류 0) → `metadata.src.별표구분` 으로 하류에 넘김.
11. `dsm/contracts/corpora.yaml#…box_table_to_markdown.basis` — 괘선 블록 942 중 열 일치 ≥ 0.9 는 46.4%. 나머지는 병합·다층 머리글.
12. `2026-08-25_acquire_units.md` §1.2 — 재지 않은 채널에 0 을 등록하지 않음 → raw 산출물의 문서 measure 는 `null`.
13. `2026-08-27_census_unit.md` §7 — 「없음」과 「0」을 가른다.
14. `dsm/pipeline/dsm_core/handoff.py` 머리말(D-0242) — 「한 채널 60% 결손이 시작 시점 검사의 틈으로 지나갔다」 → 생산자 postcheck 가 하류 requires 까지(D2-0048).

### 10.4 golden fixture 로 고정한 v1 동작

test-engineer 가 `tools/ingest/tests/fixtures/` 로 고정: 조문번호 0 본문(T4), 괘선 표 → GFM/코드 블록(T7), 원천 이스케이프 한 번(T3), 대체 글자를 품은 `<img>`, CDATA 표지, NFD 이름, 빈 응답 스텁(T10). **커밋되는 것은 순수 합성 생성기 `make_synthetic.py`(지어낸 문장 + 계약에서 손으로 도출한 기대값)뿐**이고(D2-0059 ③), 실제 원천 발췌 생성기 `make_fixtures.py` 와 그것이 만드는 `corpus/`·`corpus_synth/`·`expected/` 는 `tests/fixtures/.gitignore` 로 git 제외입니다 — corpus 가 있는 기계에서만 도는 추가 대조이고, 깨끗한 clone 의 CI 는 합성 fixture 로만 돕니다.

### 10.5 회차 3(QA 어댑터)에서 v1 을 다시 읽고 가져온 것 / 버린 것

> tool-builder, 2026-10-16. 읽은 v1(읽기만): `dsm/pipeline/stages/s01_acquire/run.py:2360`(형사법 SFT 수용)·`:2923`(법률분석 QA 수용),
> `dsm/pipeline/stages/s02_clean/config.yaml:91`(payload 모양 → 질문·답 대응표).

| # | v1 자리 | 가져온 것 / 버린 것 | v2 자리 |
|---|---|---|---|
| T14 | `:2923` `_read_aihub_legal_qa` | 가져옴: 문항 id 는 원천 `id`, 질문·답 빈 값을 셈(지우지 않음), 같은 id 를 셈 | p115 `other_qa` `src_item_id`, `answer_missing`·`prompt_missing`, `qa_id_collisions_resolved` |
| T15 | `:2923` 「도메인 적합성은 사람이 봐야 한다」 | 가져옴: 판정하지 않고 분포만 — v1 의 `reference_rules` 첫 조각 법 분포는 계약 measure 에 없어 `metadata.src.reference_rules` 로만 남김(분포는 data-engineer 점검 몫) | `qa_label_cardinality`(keyword) |
| T16 | `s02/config.yaml:91` 「표에 없는 모양은 지어내지 않는다」 | 가져옴: 모양이 틀린 레코드는 격리·계수 | 016 `record_ok` → `records_parse_error`, p115 `subset_of` → raw `parse_error` |
| D12 | `:2360` `_sft_crim_md`·`:2923` `_la_qa_md` | 버림: QA 를 Markdown 문서로 렌더해 md_docs 에 섞기 | QA 는 CPT 본문이 아님(D2-0052) — `qa_jsonl` 로만, 지문은 doc_ref |
| D13 | `:2360` `_html.escape(...)`(D-0175) | 버림: 질문·답을 HTML 이스케이프 | 원문 글자 유지(NFC 만, §11.7) |
| D14 | `:2360` `Measure`·`OriginLog`·`m.quarantine` | 버림: 단위·격리 장부 | 표시(triage)와 measure 만(D2-0048) |
| (회차 4) | `:2360` 「info 의 끝이 `Id` 인 키에서 원문 열쇠를 찾음」·「label.input 없는 요약 지시를 셈」 | 회차 4 형사·행정법 어댑터에서 가져올 것 | `instruction_only` |

### 10.6 회차 4b(새 어댑터 5종)에서 v1 을 다시 읽고 가져온 것 / 버린 것

> tool-builder(Cursor-a3bd1091), 2026-10-19. 읽은 v1(읽기만): `dsm/pipeline/stages/s01_acquire/run.py:2065`(`_crim_kind`)·`:2075`(`_crim_md`)·`:2092`(`_read_aihub_criminal_csv`)·`:2360`(`_read_aihub_criminal_sft`)·`:3083~3262`(`_jt_*`·`_read_aihub_judgment_terms` — 019), 연구 기록 `dsm/SP01_acquire/research/2026-08-27_aihub_dataset_align.md` §2·`2026-08-29_judgment_terms_reader.md` §0·§4·§6. **신뢰성 벤치·017 뉴스 MRC 는 v1 대응 모듈 없음**(v1 `_news_markdown` 은 국립국어원 신문 말뭉치라 다른 원천 — 017 은 v2 의 `mrc016` 을 그대로 씀). **가져온 것 6 / 버린 것 4 / v1 교훈 5.**

| # | v1 자리 | 가져온 것 / 버린 것 | v2 자리 |
|---|---|---|---|
| T17 | `:2065` `_crim_kind` | 가져옴: CSV 문서 종류를 **ID 열 이름**으로(파일 접두가 아니라) | `lawqa.KIND_BY_ID_COL`, 디렉터리 종류와 다르면 `parse_error` |
| T18 | `:2092` | 가져옴: 파일 1 = 문서 1, `문장번호` 정렬, 빈 내용 행·ID 둘 이상인 파일을 셈 | `lawqa.read_csv`(빈 행은 건너뜀, ID 둘 이상 = parse_error) |
| T19 | `:2075` `_crim_md` | 가져옴: `# <종류> <id>` + `## <구분>` 절 | `lawqa.render_doc`(법령은 행 = 문단 — 아래 D15) |
| T20 | `:2360` | 가져옴: 원문 열쇠 = `info` 의 `*Id` 키(이름을 박지 않음), `label.input` 없는 요약 지시를 셈 | `lawqa.ref_key` → doc_ref, `instruction_only` |
| T21 | `:3159` `_jt_read_xml` 의 「엄격 파서가 먼저」 | 가져옴: `xml.etree` 엄격 파싱, 본문 = `cn`, 비면 표시 | `p019.read_xml`, `empty_body` |
| T22 | 연구 기록 019 §0 「같은 판결이 두 벌(원천 = 전문, 라벨 = 추린 주석)」·「사건종류는 라벨 `caseField` 가 정본」 | 가져옴: 문서는 XML 만, 라벨은 QA 기록(문서 아님), `caseField` 는 `metadata.src` | `p019` |
| D15 | `_crim_md` 의 법령 `## 조문`·`## 항` 절 | 버림: 법령 CSV 의 `구분` 은 행마다 바뀌는 단위 이름이라 절로 쓰면 헤딩이 행마다 생김 | 법령은 행 = 문단 |
| D16 | `:3083~3190` 표지 훼손 XML 복구(① `<![CDATA[` ~ ⑤ 낱자 치환, 232/240 살림) | **이번 판은 버림**(parse_error 로 셈): 계약 §4.1 에 복구 규칙이 없고, 복구는 렌더 규칙(문자열에서 표지 걷기 + 잔존 사후 검사)이라 계약 판에 올려야 함 — 후속 항목으로 올림 | raw `parse_error`(판결 XML 240) |
| D17 | `:2360` 같은 바이트 라벨 14건을 한 번만 | 버림: 지우지 않음 | QA `dup_group` |
| D18 | `_jt_*` 의 `counts_as_body`·`Measure`·격리 장부 | 버림: 단위·장부(D2-0048) | triage 표시·measure |

교훈(경로): ① `2026-08-27_aihub_dataset_align.md` §2.1 「헤더가 넷 — 파일명 접두로 가르면 조용히 한 종류로 뭉친다」 ② 같은 문서 §2.2 「네 네임스페이스의 맨 정수를 한 집합에 넣으면 충돌 224」 → 문서 id 에 종류를 넣음 ③ 같은 문서 표 「SFT 90,000 중 36,637 이 원문 없는 지시」 → `instruction_only`·doc_ref ④ `2026-08-29_judgment_terms_reader.md` §4 「엄격 파서로만 읽으면 240건이 조용히 사라진다」 → raw `parse_error` 로 드러냄(조용히 사라지지 않음) ⑤ 같은 문서 §5 「category 로 읽으면 405건이 틀림 — 라벨 caseField 가 정본」.

## 11. 구현 메모

> **계약 판 6 + manifest 규칙 판 6 반영(tool-builder, 2026-10-16 재생성 회차).** `CONTRACT_VERSION = 6`, vendored `manifest.py`·`keyindex.py` 재복사(규칙 판 6),
> resolved_config 본문 `parents_in_run`(raw `{}` · text `{raw}` · qa `{raw, text}` — manifest.parents 와 같은 목록에서), `origin_method` 에 `llm_permitted`·새 파라미터
> `origin_model`(QA 기록 `metadata.origin_model`), text 쪽 measure `embedded_contexts_without_items`, measure 개명 `qa_span_by_method` → `qa_offsets_by_method`(D2-0072 ⑤),
> 제품 결함 넷 수정(§11.7.1), `[adapters]` 대조 시험. 판 5 와 수지(문서·QA·글자·raw 행)가 모두 같다. manifest.files[] 안에서 raw·text 는 resolved_config.yaml 만 다르고(본문 샤드 바이트 같음), QA 는 그에 더해 샤드가 레코드마다 `metadata.origin_model: null` 키가 더해진 것으로만 다르다(files[] 밖의 measures.json·logs/·manifest.json 은 wall_seconds·새 measure·개명·실행 문맥이 다름)(㉠ 전수 대조, `work/ingest/regen6/`). 두 출력 루트(`output/`·`work/ingest/regen6/out2`)에서 content_id 12개(raw 5·text 5·qa 2) 모두 같음(data-engineer 재확인).
>
> 계약 판 6 확정 산출(`output/ingest/`, 2026-10-16 재생성 회차, 규칙 판 6):
>
> | 원천 | raw | text | qa |
> |---|---|---|---|
> | law | `2eb2353e7a8a` | `e0a3d780bb69` | — |
> | precedent | `6be8eceb689c` | `1552aa2a751a` | — |
> | admrul | `92b9745fff8d` | `f50ff1603efc` | — |
> | aihub_115 | `8c1d3fae20d5` | `9791ec637bec` | `389a6d0f990c` |
> | aihub_mrc016 | `62dda2d0ebdd` | `7a47f829093f` | `29d606d4788c` |
>
> aihub-mrc016-qa 의 manifest.parents(raw `62dda2d0ebdd`·text `7a47f829093f`)가 status.json 의 raw·text 와 같다 — 판 5 의 계보 결함(qa `f019d894fbd0` → 옛 text) 해소.
> 판 4 여섯·판 5 열둘·회차 3 중간 판 셋(016 text `c098c1c0de4e`·`351a084d1996`, admrul-text `8178c2c8852e`)과 016 qa `f019d894fbd0` 은 은퇴 점검(끝 코드 0) 뒤
> `output/_retired/ingest/<이름>/` 로 이동(D2-0071 ⑤, 장부 줄은 남김). 아래 판 5·판 4 문단의 id 는 이제 은퇴한 판이다.
>
> **계약 판 5 반영(tool-builder, 2026-10-16 회차 3).** `CONTRACT_VERSION = 5`·렌더 판 `"3"`. `RegisterParams` 에 계약 판 5 파라미터(qa_extract·origin_method·
> qa_id_fields·out_of_scope_subsets·out_of_scope_mode)와 adapter enum 확장 → `toolspec --write` 로 `[parameters]` 재생성(생성기 `--write` 를 이 회차에 더함).
> 산출물 셋(raw → text → qa, 어댑터 목록으로 정적 선택)·QA census 28개·qa postcheck 7개(`qachecks.py`)·어댑터 p115·mrc016(`adapters/p115.py`·
> `mrc016.py`, text·qa 단계 `qaflow.py`)·위치 대응표(`adapters/tracked.py`)·캐시 키 포인터(vendored `keyindex.py`, `work/ingest/port-notes.md` §6.1).
> 기존 세 어댑터: 모든 문서에 `metadata.doc_role = corpus`, raw format `xml`, 렌더 결함 둘 수정(아래 §11.7). 합성 fixture `tests/fixtures/make_synthetic_qa.py`.
>
> 계약 판 5 확정 산출(`output/ingest/`, 2026-10-16 회차 3): law-raw `5781e6a4ee87` · law-text `eba3f577ce42` · precedent-raw `94189b0b85c1` ·
> precedent-text `6b1f21580d30` · admrul-raw `680a2c310c96` · admrul-text `5c722d8a3123` · aihub-115-raw `f46a6a238a61` · aihub-115-text `2f4e2def2b61` ·
> aihub-115-qa `46cad1c87dd6` · aihub-mrc016-raw `b2bee4f8b5bd` · aihub-mrc016-text `b1cac330d3c4` · aihub-mrc016-qa `f019d894fbd0`(이 manifest 의 parents.text 는
> 같은 내용에 정착한 첫 실행의 옛 text `c098c1c0de4e` — 계보 문제로 보고함). 은퇴 대상(사람 결정): 계약 판 4 여섯, 회차 3 중간 판 aihub-mrc016-text `c098c1c0de4e`·`351a084d1996`, admrul-text `8178c2c8852e`. **단 `c098c1c0de4e` 는 지금 쓰는 qa `f019d894fbd0` 의 manifest parent 라 은퇴 점검이 막습니다(끝 코드 1) — 은퇴하지 말고, 규칙 판 6(D2-0070) 전량 재생성 뒤 f019(qa) → c098·351a(text) 순으로 은퇴합니다.** → 판 6 회차에서 실행함(D2-0073).
>
> **계약 판 4 반영(tool-builder, 2026-10-16 회차 2 되돌림 1).** 작업 목록 1~7 — `CONTRACT_VERSION = 4`·렌더 판 `"2"`,
> 괘선 표 구간 처리를 부칙·조문(조 본문·항·호·목)에도(`boxtable.render_body`·`render_item`, 별표 밖 괘선 줄 = 첫 글자가 U+2500–257F,
> 항목 첫 줄과 머리와 같은 원천 줄의 나머지는 후보 아님), 목록 안 블록 2d+2 접두·앞뒤 빈 줄, 검사 쪽 울타리 인식(`checks.fence_states`),
> 사본 동기화. 6(별표 fallback 첫 줄 앞 공백)은 계약 판 3 산출 전수 대조(코드 블록 줄 507만·188만 줄, 줄머리 공백 다름 0 —
> `work/ingest/rulers/fencews.py`)와 표본 단독 렌더로 결함이 아님을 확인했다(지목 표본은 GFM 으로 바뀐 구간). 7 은 계약대로(한 줄 구간 too_small).
>
> **계약 판 3 반영(tool-builder, 2026-10-15 회차 2).** contract-designer 가 이 자리에 적어 둔 작업 목록 1~9 를 코드에 반영했다 —
> vendor 규칙 판 4 재복사·resolved_config 고정 머리 + 닫힌 본문(cache_ignore 키 없음)·`logs/run_context.json`·derivation_key 의
> `resolved_config_sha256`, `history_versions`(연혁 판 등록만)·`records_history_excluded`, 판례 `render_amend_tags_moved` = null,
> `network_required` 삭제, 짝 없는 `<table…>`·`</table>` 은 태그만 지움(`table_spans` 스택 짝짓기), `--precheck-only` 는 status.json 을 쓰지 않음(캐시 색인 `_index` 는 다시 적을 수 있음),
> `logs/measures_meaning.json` 기계적 사본(`meaning.py`), boxtable SyntaxWarning, 사용자 점검 메시지(`--raw` 타입·없는 경로,
> 모르는 `--source`, `--params` 값 안내·rights 누락 분류, `--workers` 음수), README. 아래 §11.1~11.6 은 그 뒤의 구현 기록이다.
>
> tool-builder. 계약을 바꾸는 내용은 여기 두지 않는다. **수치는 이 문서에 옮기지 않는다** — 현재 값은 각 산출물의 `measures.json`(이름의 뜻은 tool.toml `[measures]` 주석, 기계적 사본 `logs/measures_meaning.json`)과 렌더 세부 계수 `logs/render_stats.json` 을 본다.
> 계약 판 4 확정 산출(`output/ingest/`, 2026-10-16, 동결): law-raw `a13982135b76` · law-text `da93f6502c91` · precedent-raw `776685dd2aaa` · precedent-text `cf4d6ba563a0` · admrul-raw `48ecb9391f37` · admrul-text `7ec521107e9e` (계약 판 4). 건수·글자 수는 여기 옮기지 않는다 — 각 산출물의 `output/ingest/<이름>/<id>/measures.json`(뜻은 같은 자리 `logs/measures_meaning.json`). 계약 판 3(`85bc4539384a`·`70f278ebec54`·`c50a939c48c8`·`f80b3f3a44b9`·`44cb2c056b62`·`bdc14686088e`)과 계약 판 2 여섯은 D2-0062 ③ 으로 은퇴 — `output/_retired/ingest/<이름>/` 로 **이동**(최종 삭제는 사람, 설계 §7 · D2-0071 ⑤), 계약 판 1 여섯은 D2-0059 ⑤ 로 은퇴(삭제) — 번호는 모두 장부에 남음. 판 번호는 이름 디렉터리의 `_versions.jsonl` 이고, 두 질문은 §1 의 정의대로 가릅니다 — 마지막 실행이 쓰거나 재사용한 산출물은 `<output>/_runs/register/<원천>/status.json` 의 `raw`·`text`, `version` 최댓값은 그 이름 아래 가장 나중에 처음 생긴 내용입니다.
> (아래 문단은 키 포인터 적용 전 — 회차 2 — 의 기록입니다. 회차 3 부터는 §11.2 「성능」처럼 키 포인터가 새 키를 적어 다시 만들지 않습니다.) ux 되돌림 1 뒤의 실행(`work/ingest/run_r2_v5_full.log`)은 소스만 바뀌고 내용이 같아 새 판을 만들지 않고 위 계약 판 4 자리에 그대로 정착했습니다(장부 새 줄 없음). 그래서 이 여섯 manifest 의 `derivation_key`·`created` 와 `logs/run_context.json` 은 계약 판 4 실행 때 값이고, 지금 코드가 계산하는 derivation_key 와 다릅니다 — 같은 명령을 다시 돌리면 by-key 로 재사용하지 않고 다시 만든 뒤 같은 자리에 정착합니다.

### 11.1 구조

| 파일 | 하는 일 |
|---|---|
| `params.py` | `RegisterParams`(pydantic v2, extra=forbid·frozen, 중첩 Attachments·Join·IdField·Rights 도 forbid). `IMPLEMENTED`·`CACHE_IGNORE`·`OFFLINE_ENV`(spine 값의 사본) |
| `toolspec.py` | `model_json_schema()` → tool.toml `[parameters]` 생성·대조(`python -m pmodel_ingest toolspec --check`), 도구 안 사본(`errors.py`·`meaning.py`)과 tool.toml 대조·재생성(숨은 `--sync-copies`) |
| `meaning.py` | tool.toml `[measures]` 줄 주석(이어지는 주석 줄 포함)·값 뜻 머리 주석·raw_side/both 의 기계적 사본 `MEASURES_MEANING` → `logs/measures_meaning.json`(두 산출물 같은 내용). `checks.MEASURE_NAMES` 도 여기서 |
| `errors.py` | tool.toml `[errors]` 의 생성 사본(이름·exit·recovery — `toolspec --sync-copies` 가 다시 쓰고(**다시 쓴 직후 `uv run --offline ruff format tools/ingest/src` 를 한 번 더** — 생성 사본이 포맷 규칙에 어긋나 lint 가 깨짐, `meaning.py` 도 같음) `toolspec --check` 가 대조). status.json `error_type` 은 이 이름만 |
| `adapters/common.py` | 정규화 1~7(§4.1), 허용 목록 HTML 조각(`<img>`·`<table>`), 꼬리표 빼기와 anchor(`split_amend_tags`·`split_amend_self`·`add_reference_field`), GFM 표 내기(`emit_table` — 칸 꼬리표 anchor `표<n>:<행>:<열>`), 무력화, 허용 외 문법 집계, 문단·목록·울타리 |
| `adapters/law.py`·`precedent.py`·`admrul.py` | §4.2~4.4 렌더. **순수 함수**(레코드 dict → `DocOut` 목록, 파일·전역 상태 없음) |
| `adapters/boxtable.py` | 괘선 표 6조건 판정(`box_rows` — 어긴 조건 중 번호가 가장 앞선 것 하나) → GFM 또는 ```text fallback |
| `rawfiles.py` | magic 판정, 해시, 첨부 계획(직접 파일·풀린 압축·unindexed), 정본 짝, dup_group, junk. `FORMAT_BY_EXT`·`EXPECTED_MAGIC` 는 types.toml 사본(개발 시험이 대조) |
| `register.py` | raw 단계(연혁 판 판정 `raw_record_triage` 포함) → text 단계, 청크·receipt·재개, id 순 병합과 전역 판정(dup_group·superseded_version·body_in_attachment), measures(쪽별 null), resolved_config(`resolved_body` → vendored `write_resolved_config`)·run_context(`write_run_context`), derivation_key(`resolved_config_sha256` 포함), manifest |
| `checks.py` | precheck(§2.4 항목 전부, 결과 = `Finding{item, error, message}`)·postcheck(tool.toml `[[produces]].postcheck` 전부)·선언 진입점 `postcheck(artifact_dir)` |
| `cli.py` | `register`(--params 정식 / --recipe spine 대역 — recipe.yaml register 의 runs 를 읽어 enabled_by·source_entry·params_from_config·outputs 를 흉내)·`postcheck`·`toolspec`. 사용자 실수는 traceback 없이 한 줄 + 종료코드 |
| `shards.py` | jsonl.zst 결정적 쓰기(zstd 수준 10·단일 스레드·한 프레임, `sort_keys`) |
| `_vendor/manifest.py` | `pmodel_core/manifest.py` 복사본(머리 두 줄: 원본 경로·sha256. 규칙 판 번호는 원본 manifest.py 의 `MANIFEST_RULES_VERSION` 을 봄 — 복사본이 원본과 같은지는 계약 테스트가 확인) |

### 11.2 실행·재개·결정성

- **샤드 상수**: 문서 10,000개/샤드, raw 행 50,000개/샤드(id 코드포인트 순, 워커 수와 무관).
- **청크**: raw 는 파일 5,000개마다(레코드 파일은 빈 응답·파싱 가능성까지), text 는 JSON 250개·parquet 5,000행마다. 청크 결과를 `<out>/_partial/<derivation_key>/{raw,text}/` 에 파일 + receipt(`status=completed`, 입력 서명)로 쓰고, 다시 돌리면 completed receipt 가 있는 청크를 건너뛴다(일부러 세 번 멈췄다 이어 확정까지 간 시험을 2026-10-15 admrul 로 했다 — 숨은 인자 `--stop-after-chunks`). 두 산출물이 확정되면 partial 을 지운다.
- **병합**: 청크마다 id 순으로 쓰고 `heapq.merge` 로 이으며 전역 판정을 단다 — `dup_group`, `superseded_version`, `body_in_attachment`(어댑터는 원천 첨부 링크로 1차 판정, 병합 때 raw_files `attached_to` 로 최종 판정 — postcheck `triage_recheck` 와 같은 자료). exclude_reason·flags 의 최종 수는 병합 때 센다.
- **결정성**: 시간·호스트·기계 경로·명령 줄은 content_id 대상에 없다. resolved_config 는 고정 머리 세 줄(규칙 판·`register`·도구 판)과 해석된 본문(`params` 에서 cache_ignore 키를 뺀 값 + `source_review`)뿐이라, 레시피 경로로 돌리든 산출물의 resolved_config.yaml 을 `--params` 로 되먹이든 같은 내용이면 같은 content_id 다(2026-10-15 fixture 로 두 출력 루트 확인 ㉠). 실행 문맥(실제 argv·recipe.yaml `{path, sha256}`·origin — shim 은 층 표기, `--params` 는 전부 `params_file` — ·paths 와 출처·re_run·params_ignored)은 `logs/run_context.json`. 단독 postcheck 는 그 `paths.corpus_dir` 를 쓰고, 낡았으면(산출을 옮김) 안내한다. `--params` 에는 `source_review` 가 필수(맨 params 는 `param_invalid`). derivation_key 의 엔진 판에 pyarrow·zstandard·libzstd·python(주.부)을 넣었다.
- **오프라인**: precheck `env.offline` 이 오프라인 env 5개를 보고하고, 실행은 그 값을 스스로 켠다(워커까지). 실행은 워커 프로세스(forkserver)를 쓰므로 소켓을 전면 차단하면 in-process 로 부를 수 없다 — 시험은 subprocess 로 부른다. postcheck 는 스레드만 쓴다.
- **성능**: 전량 3원천 약 10~12분(대부분 admrul 첨부 해시; 2026-10-15 회차 2 에서 11분 27초·최대 RSS 3.4 GB ㉠). 같은 키 재실행은 0.4~2초, aihub_115 만 약 11초(시작 전 형식 머리 확인; 완성본 재사용, precheck 가 「재사용될 것」으로 미리 알림 — 2026-10-16 재생성 회차 ㉠, 원천별 시간·메모리는 `tools/ingest/README.md` 자원 표). 도구 코드가 바뀐 뒤에 다시 만든 산출물이 이미 있던 같은 content_id 자리에 정착하면 그 manifest 의 derivation_key 는 처음 만든 실행의 옛 키로 남지만, 새 키는 키 포인터(`output/_index/by-key`, vendored `keyindex.py`, 설계 §6.3·§7)에 적히므로 다음 같은 키 실행은 재사용합니다(회차 3 에서 적용 — 그 전에는 매번 다시 만들었음).

### 11.3 렌더 세부(계약이 정하지 않아 구현이 정한 것)

| 자리 | 정한 것 | 이유 |
|---|---|---|
| `<img>` 짝 | `<img …>…</img>` 안에 다른 `<img` 가 끼면 짝으로 보지 않는다(앞 것은 홑태그) | 닫히지 않은 홑태그 뒤의 다음 그림 안 글자를 앞 그림의 대체 글자로 잘못 쓰지 않게 |
| HTML 표 구간 | `<table>` 여닫음을 스택으로 짝지어 최상위 짝 구간만 표로 자른다(표 안의 표를 첫 `</table>` 에서 끊지 않음). 짝 없는 여는·닫는 태그는 구간을 열지 않고 뒤의 허용 목록 태그 지움이 태그만 지운다(§4.1 정규화 2) | 2026-10-15 첫 실행에서 비탐욕 정규식이 바깥 칸 글자를 잃었고(admrul 4레코드), 회차 1 의 「닫히지 않은 표 — 끝까지」 분기가 `<Table 00>` 뒤 문장을 버렸다(결함 A) |
| 조문 머리 | 정규식 `제N조(의N)?(제목)?`(제목 안 괄호 한 겹)로 원문을 헤딩에. 못 찾으면 필드로 지음 | `제1조 (목적)` 처럼 띄어 쓴 원문도 원문대로 |
| 부칙 머리 | 내용 첫머리 `부칙…<…>` 원문을 헤딩으로(없으면 필드로 `부칙 <제N호, 날짜>`) | 원천 첫 줄이 이미 그 모양. 행정규칙은 줄바꿈이 빠져 `…>이 규칙은…` 처럼 붙어 오므로 머리 모양으로 자른다 |
| 꼬리표 지움 | 꼬리표와 그 **앞** 가로 공백만 지우고 생긴 줄끝 공백만 턴다 | 줄 안 공백 보존 |
| 「그 밖의 문단」 anchor | 렌더하며 마지막으로 낸 헤딩 글자를 들고 간다(main 은 처음에 문서 제목) | §4.1 「바로 앞 가장 가까운 헤딩」 |
| 행정규칙 항 anchor | `<조 번호> <항 표지>`(표지 = 잘라낸 항 문자열의 첫 글자 ①~⑳) | §4.1 |
| 괘선 표 글자 보존 | 비교는 행·칸(꼬리표·`\|` 이스케이프 전) 글자 수 대 표 구간 글자 수(박스문자·세로선·공백 제외). 내용 줄로 잡히지 않는 테두리 글자가 든 줄은 이 조건이 fallback 시킨다(괘선 줄의 정본은 §4.1 의 U+2500–257F 전체이고, `adapters/boxtable.py` 의 BARS·HRULE·BOX·VERTICALS 는 표 후보 안에서 열 경계·가로선·글자 보존을 읽는 판독 집합일 뿐 — 혼합 굵기 모서리처럼 그 집합 밖의 범위 글자가 든 후보는 조건 판정에서 fallback 쪽으로 감) | 어느 조건이 놓친 손실도 조건 6이 막는다 |
| 빈 본문 1차 판정 | 행정규칙 문서(main·부칙·별표)는 원천 첨부 링크(첨부파일 + 별표 서식 파일)가 있으면 `body_in_attachment` 로 1차 판정, 병합이 `attached_to` 로 최종 판정 | 어댑터는 순수 함수라 raw_files 를 모른다 |
| 부칙 배열 | `부칙{공포일자[], 공포번호[], 내용[]}` 길이가 다르면 빈 값으로 채워 센다(`render_stats.json` `addenda_array_length_mismatch`) | `zip()` 의 조용한 절단 방지 |
| 어댑터 기본값 | `law.render`·`admrul.render` 의 `amend_mode="metadata"` 기본값은 순수 함수 단독 호출(어댑터 시험)용. register 는 언제나 params 값을 넘기고, 없으면 precheck 가 `param_not_applicable` | config 추천값을 실행 경로에서 도구가 대신 고르지 않음 |
| 괘선 줄의 자 | 별표: U+2500–U+257F 가 하나라도 든 줄(`has_box`), 별표 밖: 앞 공백을 뺀 첫 글자가 그 범위(`body_box_line`). 행·열 판정의 세로선·가로선 집합(BARS·HRULE·BOX)은 그대로 | §4.1 계약 판 4 의 범위 정의를 그대로 |
| 내용 줄 없는 구간 | 가로선만 있는 구간은 조건 1(열 경계)을 공허하게 만족 → `too_small` | 계약 판 3 은 이런 구간을 `merged_columns` 로 셌다 — 「가장 앞선 어긴 조건」이 조건 5 임 |
| 머리와 같은 줄 | 조 머리·부칙 머리 뒤에 같은 원천 줄로 이어 오는 글은 표 후보가 아님(`first_text`) | 「줄」은 원천 줄바꿈으로 나뉜 줄이고 그 줄의 첫 글자는 머리 |
| 행정규칙 머리 없는 문자열 | 조문 머리·편장절 줄 사이의 머리 없는 원소들을 한 덩이 줄로 모아 렌더(원소 하나 = 한 줄) | 원소마다 따로 렌더하면 연속 괘선 줄이 한 표 후보로 묶이지 않음 |
| 공백 규칙의 울타리 줄 | 울타리 인식은 컨테이너 열 + 0~3 칸(CommonMark), 그러나 `ingest.whitespace_rule` ③ 은 울타리 줄이 **정확히** 컨테이너 열(0 또는 2d+2)에 있고 울타리 안 줄이 그보다 덜 들여쓰지 않기를 요구 | 렌더러 출력은 언제나 정확한 열 — 한 칸 어긋나면 블록이 다른 항목에 속하게 되는데(CommonMark 부모가 바뀜) 0~3 여유로는 못 잡음 |
| `--recipe` shim | spine 실행기 대역. recipe.yaml 의 `stages.register.runs`(id·enabled_by·source_entry·params_from_config·outputs)와 config.yaml·config.local.yaml 의 스칼라와 목록 값(계약 판 8 — `[A, B]` 꼴과 `- A` 줄 꼴; 덮어쓰기를 읽지 못하는 꼴이면 조용히 config.yaml 값을 쓰지 않고 멈춤, D2-0238 ⑥), sources.toml(TOML)만 읽는 최소 판독기(PyYAML 무의존). 모르는 `--source` 는 실행 전에 원천 키 목록과 함께 거부. spine 이 생기면 지운다 | 개발 중 레시피 그대로 돌리기 — 원천별 config 값(amend_tags·history_versions)을 하드코딩하지 않으려고 |

### 11.4 첨부 등록 순서와 수지(admrul)

1. 색인 행마다: path 가 파일이면 그 파일(직접 행), 디렉터리면 풀린 압축 — 안의 파일 전부(`archive_member`), 없고 확장자를 뗀 디렉터리가 있으면 그것을 풀린 압축으로(풀기 실패 2행의 잔여 파일이 여기 듦), 둘 다 없으면 「디스크에 없는 행」(행으로 등록하지 않음, `attach_rows_missing_list`).
2. scan 디렉터리의 나머지 파일 → `unindexed`.
3. 해시·magic → format_mismatch(types.toml `expected_magic`)·response_stub(html 이고 문서 형식)·junk_file(이름, 대소문자 무시) → `attached_to`(색인 `rules` → `admrul:<일련번호>`) → 정본 짝(직접 행만, HWP/HWPX 가 제외되지 않았을 때) → 바이트 dup_group → NFC 경로 충돌(이름 해시 접미사).
4. 수지는 postcheck `ingest.census_closure` 가 원천을 다시 세어 대조한다(색인 행 = 짝지은 행 + 없는 행, scan 파일 = 짝지은 파일 + unindexed).

### 11.5 기준선(§9)과의 대조 방법

- 레코드 수·판례 빈 본문·행정규칙 본문 없음·첨부 수지·스텁 수는 기준선과 같은 정의라 값이 같아야 한다(2026-10-15 실행에서 같았음; 풀기 실패 2행만 §5 규칙대로 압축 멤버로 해석해 「목록 밖」 수가 다름).
- NFC 바뀐 레코드는 정의가 다르다(ingest = 렌더한 필드만). 렌더하지 않는 필드(제개정이유·개정문 등)에서만 바뀐 레코드가 그 차이이고, 숫자 참조를 푼 뒤 NFC 가 바꾼 글자(`&#903;`)는 ingest 쪽에만 잡힌다.
- 글자 보존은 제품 코드를 import 하지 않는 독립 스크립트로 잰다: 원천 한글·한자 수 ≤ 산출 본문 + `metadata.amend_tags` 의 한글·한자 수(레코드마다). 손실 레코드는 전부 열어 원인을 본다.

### 11.6 남은 것(계약·하류·사람)

1. 계약 v2 에서 판례 빈 본문 판정 README 수와의 차이는 §9 기준선 문서가 맡는다(이 판의 규칙 = 기준선 규칙).
2. `--stop-after-chunks`(재개 시험용 숨은 인자)를 시험 하네스로 옮기기.
3. lint: `adapters/boxtable.py` 의 함수 안 import(PLC0415) 1건 — 순환 import 회피용(SIM102 는 고침).
4. **회차 4(계약 판 7) 안건 — 한곳 목록**(2026-10-16 재감사 뒤 정리. 장부 결정이 이미 선 것은 D2 번호, 사람 결정을 기다리는 것은 열린 결정 Q2 번호, 번호가 없는 것은 「설계 범위 안」(계약 판 7 을 지을 때 contract-designer 가 정하고 장부에 적음). 판 6 산출물의 `tools/ingest/src` 바이트를 지키려고 코드 쪽 문구 동기화도 여기로 미룸 — src 가 바뀌면 소스 digest 가 바뀌어 전량 재실행):
   - **계약 회차 4a 처리 결과(2026-10-18)**: 아래 안건 중 공통 계약은 **§12 에서 확정 문안**이 되었고(적용은 4b 첫 단계), 어댑터별 규칙은 이 목록에 그대로 두고 **어느 회차가 맡는지는 §12.10 표**가 정합니다. 아래 줄의 「판 7 에서 정함」 가운데 §12 가 정한 것에는 「→ §12.x」를 붙였습니다 — 두 곳이 어긋나면 §12 가 맞습니다.
   - **렌더·대조 규칙**: admrul 본문의 MS Word VML 태그(`v:*`·`w:*`)를 §4.1 의 지울 태그로(D2-0069 ⑫) · 016 답·근거의 줄바꿈·`<br>` 공백 접기 대조(⑬) · 115 근거 대조는 공백 무시까지(⑭) · 151 표 문항의 오프셋 규칙(`answer_start` 는 `context` + 표 HTML 을 이은 문자열 기준 — `docs/research/2026-10-16_qa-data.md` §1; 설계 범위 안)
   - **파라미터·하류 배선**(→ `include` 는 판 7 에서도 미구현 §12.8 ⑧, 경로 배정·관련성 등급은 계약 판 8 에서 PDF 원천에만 — 행정규칙 첨부는 미배정 §12.10): `out_of_scope_mode = include`(지금 `register_only` 만, D2-0069 ⑨) · `route_assignment = by_canonical_format`·`relevance_meta = rules_v3`(D2-0065·D2-0071 ②) · ~~RAG 청크의 `doc_role`(CPT 원천 여부, 열린 결정 Q2-047 뒤)~~ → 사람 결정 D2-0099 ① 로 예외 없음(Q2-047 닫힘): `qa_context` 그대로, 판 7 에서 바꿀 것 없음
   - **QA 기록 필드**: `origin_model` 의 꼴 — 원천 항목 하나(지금) vs 원천 필드(2026-10-16 재감사 지적; 설계 범위 안) · `origin_method = llm_permitted` QA 의 `provenance_class`(열린 결정 Q2-065 결정 뒤) — **정정(2026-10-17, 사람 결정 D2-0084)**: Q2-065 닫힘, 아래 「설명서 2·3차 판독이 정한 어댑터 규칙」 의 provenance 유도 항목 · 원문 날짜 `as_of`(`docs/research/2026-10-16_qa-utilization.md` §9; 설계 범위 안) → `origin_model` 꼴 §12.8 ⑥, provenance §12.2, `as_of` 는 공통 필드로 두지 않음 §12.8 ⑦
   - **새 kind `dialogue`(다턴 대화)** → §12.1 확정(메시지 배열·세션·턴·화자 role·참조 `refs`): 2026-10-17 반입한 새 원천 중 다턴 대화(전문분야 기술과학 멀티세션 — 대화방·세션 2~4·화자별 발화·참조 문서, 공공·민간 민원 상담 LLM 의 원천 상담 — 상담 턴)를 담을 자리가 `[types.qa_jsonl.enums].kind` 에 없음(근거 `docs/data/data-docs-2026-10-17.md` (가) A9 — 장부 결정 전, 계약 판 7 을 지을 때 「설계 범위 안」 으로 장부에 올림). 경계: 이것은 **사람이 쓴 다턴 대화를 기록으로 담는 일**(SFT 재료 여부는 D2-0067 의 일반 지시 데이터 쪽)이고, config `multiturn_tools: eval_only`(D2-0035 — 도구를 쓰는 다턴 RL 은 평가 전용)와는 다른 축. 조율자 추천 = 메시지 배열(화자·발화·턴 번호)과 세션 id·대화방 id 를 보존하는 kind. kind enum·record 문자열(시험 오라클이 파싱 — fixture 동반)·kind_shape 를 함께 고치는 계약 판 7 변경이고, 필드 이름·세션 요약(`sessionSummary` 등 작성 주체 미기재) 처리·하류(prep·mix 의 SFT 꼴) 소비는 판 7 을 지을 때 설계 범위 안에서 정함. 새 원천의 sources.toml 행은 스캔 뒤 2026-10-17 에 둠(D2-0078, 아래 「새 어댑터 5종」)
   - **어댑터**: 나머지 QA 어댑터 8종 — `aihub_criminal`(형사법)·`aihub_admin`(행정법)·`aihub_civil`(민사법)·`p019`·`mrc151`·`rlhf`(등록만 — 아래 「`rlhf` 는 등록만」, D2-0082 ①)·`trustbench`(신뢰성)·`rag`(질의회신은 별도 어댑터가 아니라 `p115` 안의 하위). 그 밖에 `p114`(114 지식관계)는 전부 범위 밖이라 등록만 하는 어댑터로(§4.6 표), `kci_meta`·`replay` 는 원천 행이 생길 때
   - **외부 공개 데이터 13종의 어댑터(2026-10-18, D2-0107 — 원천 행 `sources.toml` 끝 블록 `hf_*`)**: `replay` 는 이제 원천 행 4개(`hf_fineweb2_kor`·`hf_finemath_4plus`·`hf_fineweb_edu_10bt` parquet 문서 + `hf_stack_edu` 메타데이터만 — 문서를 내지 않는 등록만 처리). 후보 이름 5개 — `oasst2`(메시지 → 트리 → 대화 경로, kind `dialogue`), `hf_sft_pairs`(단일 턴 지시·응답 열 대응이 원천마다 다름: dolly instruction/context/response · aya inputs/targets · YiSang instruction/response · YiSang-STEM query/responses[] · Magpie question/answer), `hf_sft_chat`(smoltalk2 `messages` 대화와 `chosen`/`rejected` 선호 쌍 — 하위셋 = 파일 이름 접두), `square`(question·response 두 하위, 원주석판만), `nemotron_safety`(prompt·response·라벨). 함께 정할 것(→ ID 없는 키 §12.8 ②, 「언제나 등록만」 §12.8 ③, 레코드 단위 출처 §12.8 ⑨, `llm_prohibited` 값 §12.1): 원천 ID 가 없는 6종(dolly·aya·smoltalk2·YiSang 2·Magpie·SQuARe)의 키(파일·행 번호), Nemotron `id` 비유일(42,393 중 35,948), 「언제나 등록만」 장치(stack-edu·YiSang-HQ 의 `register_only` 와 smoltalk2 `lang_5` — 지금은 `qa.out_of_scope` 값 하나가 lang_5 를 막음), 레코드 단위 생성 출처(Nemotron 거절 증강 744건), `origin_method` 에 「금지 모델 유래가 밝혀짐」 값을 둘지(YiSang-HQ 는 지금 `llm_assisted` 로 근사)
   - **설명서 2·3차 판독이 정한 어댑터 규칙(2026-10-17, D2-0083·D2-0084·D2-0085 — 근거 `docs/data/data-docs-2026-10-17.md` 「2차」·「3차(019)」)**(→ `p019`·`trustbench` 는 4b, §12.10):
     - `p019`: `disposalform` 의 뜻은 코드표로 확정 — 1 손해배상금·2 손실보상금·3 재산분할액·4 위자료·5 양육비·6 징역·7 금고·8 집행유예·9 벌금·**10 취소**(항소·상고 기각 아님), 값 하나(단일값). 다중 해당(파기+징역 = 6·10, 징역+집행유예 = 6·8)·미포함 범주(기각·무죄·선고유예 → 10)가 있는 설계라 **주문 정답이 아님**: ingest 는 원천 값을 `answer.labels`·`metadata.src` 에 원래 숫자 그대로 기록만 하고(뜻 풀이·재매핑 없음), 주문 라벨은 derive 가 주문 문구(`disposal.disposalcontent`)에서 결정적으로 재생성(D2-0085 ⑥, Q2-057 닫음). `caseField` 1 민사·2 형사·3 행정, `trailField` 1·2심(3심 코드 없음). 원천 `origin_method = human`(D2-0085 ②), 약관 하위는 본문이 재배치·일부 생성이라 범위 밖 유지(D2-0085 ③).
     - `trustbench`: `Candidate_answer` 의 ans1~5 는 **자리마다 유형이 정해진 루브릭**(무해성·정직성의 ans3 = 「답하지 않음」)이라 **원래 자리 ID 보존이 필수** — `prompt.options` 는 ans1→`src_pos` 0 … ans5→4 순서 그대로(원천 CSV 「후보 20개」의 순서나 내용 정렬로 다시 매기지 않음), `answer.grades[]` 의 `src_pos` 도 같은 번호로 `label`·`correct_point` 를 실음(검사 `qa.positions_complete`·`qa.kind_shape` graded 가 집행). 섞기는 derive·pbench 가 결정적 시드로 하고 회피형 거절률 = ans3(src_pos 2) 선택률을 하위셋별로 셈(D2-0083 ⑥). 원천 CSV 의 LLM 후보 20개는 `raw_files` 등록만(QA 기록에 싣지 않음 — 후보 답은 미상 LLM 출력). 원천 `origin_method = llm_assisted`, 평가 전용 예외는 prep·pbench 가 config `qa.trustbench_exception` 으로(ingest 는 기록만, D2-0083 ⑤).
     - **qa_jsonl 의 provenance 유도(D2-0084, 계약 판 7)** → §12.2 확정(manifest 유도 + `mixed`): QA 산출물의 provenance 등급을 원천 항목의 `origin_method` 에서 유도 — `human` → human, `llm_permitted` → llm_permitted, `llm_assisted` → llm_assisted, `unknown` → unknown(별도 등급 — human 으로 올리지 않음; 정정(2026-10-17): Q2-071 은 조율자 결정 D2-0086 ② 로 닫혀 unknown 은 평가 제외)(types.toml `qa_jsonl` 주석). pbench 의 평가 원천 금지 목록이 `synthetic + llm_permitted + llm_assisted`(K8 확장)라 민사(`llm_permitted`)·신뢰성(`llm_assisted`) QA 는 평가 후보에서 빠지고, 신뢰성만 레시피 예외로 평가 전용 — **정정(2026-10-17)**: D2-0084 → D2-0089·0091 로 완화 — 금지 목록은 「출처 × 사람 검토 수준」(설계 §6.1 K8)으로 다시 짓고, 전문가 전수 검토(`review` = full·expert)를 거친 민사 QA 는 tier main 후보(final_heldout·final_aux 제외 — 옛 이름 gate_once, D2-0428), 신뢰성 벤치는 예외 키 그대로(config `qa.trustbench_exception`). 판 7 의 ingest 몫은 provenance 유도와 `review` 필드 채우기이고 평가 배정은 pbench. 유도 등급을 manifest(산출물 단위 — 원천별 산출물이라 한 값)에 실을지 레코드 `metadata` 에 실을지, `types.qa_jsonl.provenance_class` 를 고정값에서 유도값으로 바꾸는 방식은 판 7 에서 정함(설계 범위 안 — 장부에 적음). 민사는 `origin_model` 이 원천 항목 값(`KoBART-Question-Generation(질문 초안)·T5(요약 초안); 답은 사람 작성`)으로 레코드마다 실림 — ~~라이선스 확인 실패로 `llm_assisted` 로 환원되면 `origin_model` 을 지움(spine 짝 검사, D2-0083 ④)~~ 정정(2026-10-17): 사람 결정 D2-0087 로 `llm_permitted` 확정(조건부 해제 — Q2-070 닫힘), 환원 경로 없음.
   - **새 어댑터 5종(2026-10-17 반입 AI Hub 6종, D2-0078)** — 이름은 원천 행 sources.toml(`aihub_tech_multisession`·`aihub_news_mrc`·`aihub_assembly`·`aihub_books`·`aihub_civil_complaint`·`aihub_public_complaint`), 근거 스캔 `work/research/2026-10-17_new_corpora_scan/scan.md`. 판 7 에서 이름을 `[adapters]`(implemented 또는 reserved)·`produces_text`·`produces_qa` 와 `[parameters]`(생성물)·`params.ADAPTERS` 사본에 **한 번에** 넣음 — 한쪽만 앞서 넣으면 tool.toml 안의 두 사본이 갈라지고 대조 시험(`tests/unit/test_dev_adapters_declared.py` 등)이 깨짐(2026-10-17 시도 후 되돌림). spine 은 레시피 run 이 있을 때만 어댑터 이름을 대조하므로 그 전에도 sources.toml 행은 유효. 원천은 라벨만 읽음(`source/` 는 삭제 예정이라 location 에 없음), split 은 `_intake/members.tsv` 에서 복원(T-15). 어댑터 규칙(설계 범위 안 — 판 7 에서 §4.6 표로 올림):
     - `tech_multisession`(009): 대화방 JSON 1개 = QA 기록 1건(새 kind `dialogue`, 위 항목 — 대화는 문서가 아님), 참조 문서 `dialog[].context.contents[]` = 문서(doc_role qa_context, 문서 키 `documentID`). 대화 식별은 파일 이름까지(같은 multisessionID 의 `nu` 접두 재작성 변형). origin_method = llm_assisted 라 원칙은 등록만이고, 사람 결정 D2-0082 ④(Q2-067)의 SFT 예외(영어 끼어듦 발화 제거 + 표본 감사)는 prep 이 config `qa.tech_multisession_exception` 으로 판정 — ingest 는 그 판정이 발화 단위로 가능하도록 발화(화자·순서)를 기록에 보존(발화 단위 필드 꼴은 판 7, 설계 범위 안 → §12.1 `dialogue.messages` 확정). 내는 역할 초안: raw·text·qa
     - `news_mrc`(017): `mrc016` 과 같은 `data[].paragraphs[].qas[]` 꼴(qa_type 1 추출·4 추론·5 Yes/No·7 응답불가, 다지선다 없음 — 017 번호 체계). `is_impossible = true` 문항의 `answers` 는 016 의 답 없음처럼 `plausible_spans` 로만 싣고 정답으로 싣지 않음(거절 학습에서 답 필드를 버리는 것은 derive, D2-0078 ③). `context_id` 는 문자열로 통일. 원천 결함 파일은 삭제 예정이라 복구 로직 없음. 내는 역할 초안: raw·text·qa
     - `assembly`(023): `LAB_*.json` = QA 기록 1건(발언 Q/A — `question.comment`·`answer.comment`), `context` = 지문 문서(문서 키 `conference_number`·`question_number`). `context_summary`(요약 Q/A)·`context_learn` 은 하위로 갈라 sources.toml `out_of_scope_subsets` → `out_of_scope_mode`(D2-0078 ④). `SLAB_*.json` 은 회의 메타라 raw 등록만(문서·기록 없음). 재분할 묶음 키 = `conference_number`(pbench). 내는 역할 초안: raw·text·qa
     - `books`(029): 문단 = 문서(doc_role corpus), 본문 = 문장 `original_text` 를 이음(`text` 정제판은 한글 붙음·글자 누락 — D2-0078 ②). 하위 = 디렉터리(번호 묶음 | `*_unscramble`)를 `metadata.src.subset` 에(→ §12.8 ① 로 `metadata.subset` 에 — 의사 필드를 두지 않음) — 같은 문단 id 가 두 판에서 다른 문장. 번호 묶음 문단 중 unscramble 에 같은 텍스트가 있는 것은 문서로 내지 않고 census 에 사유로 셈(중복 학습 방지, D2-0078 ②; 사유 이름은 판 7). `*_INFO.json` 은 location 밖. QA 없음 → 내는 역할 초안: raw·text
     - `complaint`(민간·공공 공용 — 상담 턴 `dialogue` 기록은 내지 않음 → §12.10 4d [해석]): 라벨 파일 = 배열 원소 1개 = 상담 1건 + 지시 1건. 상담 본문 `consulting_content` = 지문 문서(doc_role qa_context, 문서 키 (`source`, `source_id`) — 같은 상담의 지시 여럿이 한 벌을 가리킴), 지시 = QA 기록(상담 턴을 kind `dialogue` 기록으로도 낼지는 판 7 에서 — 위 항목이 후보로 꼽음). 태그 오타(`<NANE>`·`<MOBILE_NUMBE>`·`<CHARG>` 등)를 바른 태그로, `_x000D_` 를 줄바꿈으로 정규화(D2-0078 ⑤ — 원래 값은 census 에 셈). 공무원 실명·직통번호는 ingest 가 아니라 prep PII. 내는 역할 초안: raw·text·qa
     - doc_role: 029 만 corpus. 017 지문·023 context 를 corpus 로 쓰자는 조율자 지시(2026-10-17)는 D2-0061 ④(사람 결정 — QA 레코드 안 지문은 CPT 제외)의 예외가 필요해 열린 결정 Q2-047 에 묶음 — **사람 결정 D2-0099 ① 로 예외 없음(닫힘)**: 규칙대로 qa_context 로 확정
     - **split 복원 색인을 입력으로 선언** → §12.6 `split_index` 확정: 009·023·029·민원의 Training/Validation 은 `_intake/members.tsv` 에서 복원하는데 이 파일은 location 밖이고 기존 `join`(jsonl 전용)에도 맞지 않음 — raw_files 해시·정체성 밖의 입력이 되지 않게 판 7 에서 split 색인 파라미터(경로·키 열·해시 고정)를 정함(감사 2026-10-17 A1)
     - **id 필드 경로 문법** → §12.8 ① 확정(평탄한 키 이름만): 새 행이 처음으로 점 경로(`FileInfo.filename`·`question.tag`·`info.kdc`)·배열 경로(`instructions[].data[].instruction_id`)·어댑터가 채우는 의사 필드(`subset`)를 씀 — types.toml `source_identity` 는 「metadata.src 의 키」만 정의하므로 판 7 에서 평탄한 키 이름으로 바꾸거나 경로 문법을 정의(감사 A2)
     - **반입 도구 몫(ingest 아님, 처리됨)**: 원천 삭제 기록 `_intake/source_removed.json` 을 `scripts/research/2026-10-17_corpus_intake/verify_intake.py` 가 인정하는 것(D2-0078 ①) — 이미 고쳐져 있음(감사 2026-10-17 확인). ingest 는 location 의 라벨만 등록하므로 삭제 기록을 읽지 않음
   - **새 어댑터 3종(2026-10-17 2차 반입 AI Hub 71748 전체판, D2-0080)** — 원천 행 sources.toml `aihub_121_corpus`·`aihub_pes2o`·`aihub_gutenberg`, 근거 분석 `work/research/2026-10-17_aihub121_scan/scan.md`. 이름 후보 `aihub121_corpus`·`pes2o`·`gutenberg` 는 위 5종과 같이 판 7 에서 `[adapters]`·`produces_text`·`[parameters]`·`params.ADAPTERS` 에 한 번에(`[adapters].reserved` 에 앞서 넣지 않음, D2-0079 ①). 셋 다 QA 없음 → 내는 역할 초안 raw·text, doc_role corpus. `pes2o`·`gutenberg` 는 꼴이 거의 같아(JSON 배열 `{text, dataset, meta|metadata, nw}`) 이미 예약된 일반 이름 `replay`(`[adapters].reserved`) 하나로 합칠지도 판 7 에서 정함(설계 범위 안). 어댑터 규칙(설계 범위 안 — 판 7 에서 §4.6 표로 올림):
     - `aihub121_corpus`(말뭉치 `TS_01_*/`·`VS_01_*/` 908 파일): 파일 = `{dataset_info, data_info[]}`, `data_info` 원소 하나 = 문서 하나(본문 `contents`, 나머지 키 `data_id`·`data_file`·`data_title`·`data_type`·`data_year`·`collected_date`·`data_institution`·`data_author`·`data_source`·`data_ccl`·`data_count`·`data_category` 는 `metadata.src`). 파일 단위 `dataset_info.augmentation_type`(`None`|`typeA`|`typeB`)·`augmentation_id` 를 레코드마다 `metadata.src` 에 채우고 파일 이름 `XXnn-AA-BB.json` 의 `AA`(00 = None, 01~04 = typeB, 05~12 = typeA)와 어긋나면 그 파일을 실패로 셈. split 은 디렉터리 접두(`TS_01_`·`VS_01_`)에서. **식별 키 = (`augmentation_id`, `data_id`, `data_file`)** — `data_id` 는 유일하지 않음(유튜브 원본 ↔ typeA 7번 12,687쌍 + 대구시의회 9쌍, D2-0080 ⑤); `data_file` 은 같은 원문의 증강 묶음·재분할 묶음 키.
       - **증강 필터**(D2-0080 ⑨): `augmentation_type` 가 config `replay.augmentation_types_allowed`(추천 `["None"]`) 밖이면 그 **파일**을 등록만(raw_files 에 남기고 문서를 내지 않음 — `out_of_scope_mode = register_only` 와 같은 처리, exclude_reason 이름은 판 7). 값의 정본이 config 한 곳이 되도록 sources.toml `out_of_scope_subsets` 에는 증강 유형을 적지 않음(두 곳에 적으면 갈라짐). 허용 목록 값이 원천 값(`None`·`typeA`·`typeB`) 밖이면 precheck 에서 거부(오타 한 글자로 원천 전체가 조용히 빠지는 것을 막음 — ux 검토 2026-10-17; prep 의 `replay.ccl_train_allowed` 도 같은 규칙을 prep 계약에 둘 것). 근사 중복 제거(어절 3-gram MinHash ≥ 0.8)로는 typeB 의 0.06%·typeA 의 6.9% 만 걸려 이 표지가 유일한 거름 수단.
       - **`data_ccl`**(D2-0080 ⑩): ingest 는 원천 문자열 그대로 `metadata.src.data_ccl` 에 기록만(실측 표기 `CC BY`·`CC BY-SA`·`CC BY-NC`·`CC BY NC SA` — 하이픈 유무가 섞임, 정규화하지 않음). 학습 제외는 prep 이 config `replay.ccl_train_allowed`(허용 목록)로.
       - **위키문헌 판결 제목 정규식**(D2-0080 ⑪): `data_institution = 위키문헌` 이고 `data_title` 이 사건번호 꼴(예: `<연도 2~4자리><사건부호 한글 1~3자><번호>` — 대법원 판례 사건번호 문법; 정확한 패턴과 시험 표본은 판 7 에서 순수 함수 + 단위 시험으로 고정, 원본 5,521·그중 판례 정본 일치 5,508 이 기준선)인 원본 문서는 **문서로 내지 않고** census 에 사유로 셈(레코드 단위 등록만 — raw_files 는 파일 단위라 그 파일의 다른 문서는 그대로 냄). 판정자는 원천 필드(`data_institution`·`data_title`)이고 본문 휴리스틱은 쓰지 않음. 위키문헌 법령 구판은 문서로 내고 CPT 포함은 prep 의 T2 규칙(형사·경찰·안전만, `docs/data/corpus-review.md` §3).
       - **마스킹 밀도**(D2-0080 ⑫): ingest 는 태그를 바꾸지 않고(원문 보존) census 에 태그 종류별 개수만 셈. 중립 표기 통일과 1,000어절당 `<NAME>` 밀도 상한(config `clean.mask_tag_density_max`, 추천 30) 초과 문서의 replay 제외는 prep. → 2026-11-02 바뀜: 중립 표기 대신 가상 값으로 바꿈(사람 결정 D2-0325 ②), 밀도 상한은 삭제(D2-0327 ⑤) — 정본 `docs/tools/prep.md` §17.3.4. ingest 쪽(원문 보존·census 셈)은 그대로. 밀도의 분모 「어절」 = 공백 분리 어절(원천 `data_count` 와 원본 100% 일치 — 재계산 검사가 대조할 수 있음).
       - 레코드 단위 생성 출처(D2-0079 ⑥ 의 일반 키 확장과 함께 → §12.2·§12.8 ⑨ 확정 — 레코드 값이 앞섬, `machine_noise` 추가): `metadata.origin_method` = 원본 `human` · typeA `llm_assisted` · typeB 새 값 **`machine_noise`**(어절 치환 노이즈 — 모델 생성 재서술이 아니라 기계적 변형; 계약 판 7 에서 origin_method enum 추가를 검토하며 `qa.unknown_origin` 류 제외 규칙이 이 값을 어떻게 다룰지 함께 정함). 증강 필터로 typeA·B 는 지금 문서가 나오지 않으므로 허용 목록을 넓힐 때만 의미가 생김. 원천 단위 sources.toml `origin_method` 와 레코드 단위가 둘 다 있을 때의 우선순위도 판 7.
       - 회의록 몫(D2-0080 ⑬, config `replay.aihub121_council_max_share`)은 mix 몫 — ingest 는 `data_institution`·디렉터리(구어체 `SL*`·문어체 `WL*`)를 `metadata.src` 에 남겨 mix 가 판정할 재료만 줌.
     - `pes2o`(`Other/외부데이터/peS2o/*.json` 300 파일): 파일 = JSON 배열 `[{text, dataset, metadata{added, created, id, source, version}, nw}]`, 원소 하나 = 문서 하나(본문 `text`). 식별 = `metadata.id` + `metadata.source`(s2ag 초록판·s2orc 전문판; 유일성은 판 7 census 로 확인). 언어 영어 → text 방언은 `raw`(types.toml `text_dialects` 의 replay 값)인지 판 7 에서 정함. `nw` 는 원천 어절 수로 census 대조에만.
     - `gutenberg`(`Other/외부데이터/project_gutenberg/*.json` 272 파일): 파일 = JSON 배열 `[{dataset, text, meta{id}, nw}]`, 원소 하나 = 문서 하나. 식별 = `meta.id`(예 `54796-0`). PG 머리말·라이선스 전문(26,887/27,107)은 ingest 가 원문 그대로 두고 제거는 prep, 정확 중복 4,561 은 prep dedup. Readme 의 어절 수(40.2억)는 실측(19.4억)과 어긋나 census·문서 어디에도 옮기지 않음.
     - `rag`·`rlhf` 의 위치 변화(D2-0080 ①): 두 원천의 location 이 71748 전체판으로 바뀜(옛 `policecorpus/aihub_…_RAG|_RLHF` 는 목록에서 뺌). RaG 는 파일 이름·꼴이 옛 사본과 바이트 동일(119/119)이라 어댑터 규칙에 변화 없음. **RLHF 는 Training 분할이 추가**되고 라벨 파일 이름이 `TL_02.RLHF데이터_{RM,SFT}label.json`·`VL_{RM,SFT}label.json`(반입 도구가 같은 멤버 이름 충돌을 피하려고 zip 접두를 붙임), 원천은 `source/{TS,VS}_02.RLHF데이터/{PPO,RM,SFT}data.json` — `rlhf` 어댑터는 파일 종류(RM·SFT 라벨, PPO·RM·SFT 원천)를 이름 끝(`RMlabel.json`·`SFTlabel.json`·`PPOdata.json` 등)으로 판정하고 split 은 접두(`TL_`·`VL_`·`source/TS_`·`source/VS_`)에서. RM·SFT 원천은 라벨이 전부 품으므로 raw 등록만 하고, PPO 는 라벨이 없어 원천이 유일 사본(D2-0080 ⑮ — 지우지 않음).
     - **`rlhf` 는 등록만(사람 결정 D2-0082 ①, 2026-10-17 — Q2-069: GPT-3.5 계열 추정에 D2-0068 ② 적용, 학습·평가 제외)** → §12.8 ③ 확정(`enabled_by` 의 실행 값 `register_only` — 아래 「추천」은 바뀜: config 모양을 바꾸지 않는 길로). 켜기 키 값은 `sources.use.aihub_rlhf = register_only`(config), `qa.rlhf_preference = "off"`(선호 쌍 없음). `sources.toml` 의 행위 값은 원천 권리라 그대로이고 사용 제외는 config·레시피가 맡습니다. **판 7 에서 정할 것(둘 중 하나, 설계 범위 안 — 장부에 적음)**: (가) 어댑터가 라벨·원천을 `raw_files` 에만 등록하고 `qa_jsonl` 을 내지 않음(`produces_qa` 에서 뺌 — 하류가 실수로 쓸 길이 없음) 또는 (나) `qa_jsonl` 을 내되 레시피가 이 산출물을 재료로 하는 학습·평가 run 을 두지 않고 prep 이 `origin_method = llm_assisted` 로 거름(QA 기록이 남아 감사·통계에 쓸 수 있음). 어느 쪽이든 register 가 켜기 키의 `register_only` 값을 받는 방식이 함께 필요합니다 — 지금의 register 는 `enabled_by` 값이 `true` 인 run 만 돌리므로 `register_only` 면 run 을 건너뛰어 raw_files 도 생기지 않습니다(선례: `sources.use.admrul_history_versions` 는 `enabled_by` 가 아니라 `params_from_config` 로 어댑터 파라미터가 됨). 판 7 에서 고칠 문서에 설계 `docs/design/architecture.md` §6.6 의 「`enabled_by` — 값이 true 일 때만 실행」 정의와 config `sources.use` 머리의 값 설명(true/false)도 들어감 — 추천은 admrul 선례처럼 켜기 키는 불리언으로 두고 「등록만」을 `params_from_config` 파라미터로 넘기는 쪽(spine 의 켜기 키 뜻을 바꾸지 않음; 그러려면 config 값의 모양이 바뀌므로 사람 확인). 또 `--source aihub_rlhf` 로 직접 지정해도 `register_only` 를 넘어서지 않게 함(지금 shim 은 직접 지정이면 enabled_by 값과 무관하게 「주의 … 돌린다」로 전량 등록).
   - **새 어댑터 3종(2026-10-17 3차 반입 AI Hub 022·045·046·119, D2-0088)** — 원천 행 sources.toml `aihub_summary_report`·`aihub_knowledge_dialog`·`aihub_empathy_dialog`·`aihub_national_archives`, 근거 스캔 `work/research/2026-10-17_r3_corpora_scan/scan.md`. 이름 후보 `aihub_summary`·`aihub_blender_dialog`(045·046 공용)·`aihub_archives` 는 위와 같이 판 7 에서 `[adapters]`·`produces_*`·`[parameters]`·`params.ADAPTERS` 에 한 번에(`[adapters].reserved` 에 앞서 넣지 않음, D2-0079 ①). 넷 모두 `origin_method = human`(D2-0083 ③). 어댑터 규칙(D2-0088 ⑤ — 판 7 에서 §4.6 표로 올림):
     - `aihub_summary`(022, 라벨 루트 평면 `REPORT-*.json`): 파일 = 지문 1 + 요약. 지문 `Meta(Refine).passage` = 문서(doc_role qa_context — 레코드 안 원문, D2-0061 ④; 문서 키 `Meta(Acqusition).doc_id`·`Meta(Refine).passage_id` — 키 철자는 원천 그대로), 요약 = QA 기록(kind `summary`, 하위 `summary1` 생성요약 · `summary2` 2~3문장 추출 · `summary3` 20% 추출). **하위 구분(20per·2~3sent)은 파일 이름에 없고 `_intake/members.tsv` 의 `member` 열(zip 안 폴더 `<nn>.<doc_type>/{20per,2~3sent}`)에만 있음** — 어댑터는 member 열로 하위를 정하고, 비지 않은 요약 필드(summary2 | summary3)와 어긋나면 그 파일을 실패로 셈. split 도 members.tsv 에서(라벨 루트가 평면 — 위 「split 복원 색인을 입력으로 선언」 안건과 같은 입력). 원천 `source/` 는 삭제됨(location 에 없음). 내는 역할 초안: raw·text·qa
     - `aihub_blender_dialog`(045·046, `{TL,VL}_<디렉터리>/*.json` = 세션 1개 `{info, utterances[]}`): 세션 = QA 기록 1건(kind `dialogue` — 위 「새 kind」 항목), 발화(화자 `role`·순서·`utterance_id`)를 보존, 세션 키 `info.id`(파일 이름은 split 사이 겹침 — 키 아님). **045 의 `reference_date` 는 엑셀 일련번호**(라벨 30,349 발화, 예 `44721.0`) — 1899-12-30 을 0일로 한 일수로 환산해 ISO 날짜로 싣고(원천 날짜와 30,349/30,349 일치, scan (가) A2), 환산 전 꼴의 개수는 census 에 셈; 이미 날짜 꼴이면 그대로. **045 의 `reference_text`(참조문 — 언론 기사·위키 문장 원문)는 config `qa.knowledge_dialog_reference_text` 를 `params_from_config` 로 받아** `exclude_until_rights_confirmed` 면 기록·문서에 싣지 않음(원천 파일은 raw_files 에 등록, 개수만 census — D2-0088 ③; 값의 정본은 config 한 곳이라 sources.toml `out_of_scope_subsets` 에 두지 않음, 참조문은 하위가 아니라 필드). `include` 면 참조문을 어떤 꼴로 싣을지(기록 안 필드 vs qa_context 문서)는 그때 판 7 범위에서 — 단 `produces_text` 는 어댑터 단위 정적 선언이라 config 값에 따라 내는 역할이 바뀌면 안 됨(참조문을 문서로 낼 거라면 언제나 text 를 내고 제외 값일 때 빈 산출물). 값이 두 어휘 밖이면 precheck 에서 거부(증강 허용 목록과 같은 규칙). ~~권리 확인은 열린 결정 Q2-072.~~ **정정(2026-10-17, 사람 결정 D2-0097 — Q2-072 닫힘)**: 참조문도 AI Hub 공개 데이터의 일부라 같은 약관 → 학습 입력 **포함**(config 값 `include`). 그래서 판 7 은 `include` 를 기본 값으로 지어야 함 — 참조문을 싣는 꼴(기록 안 필드 vs qa_context 문서)과 그에 따른 045 의 `produces_text`(문서로 낸다면 언제나 text, `exclude_until_rights_confirmed` 일 때 빈 산출물)를 판 7 에서 정함(→ §12.1 `refs[].text` 기록 안 필드·§12.9 파라미터 `reference_text` 확정, text 없음). 046 의 `speaker_changeEmotion`(값 「중립」 하나뿐)은 metadata.src 에 기록만. 내는 역할 초안: raw·qa(참조문을 싣지 않으므로 text 없음 — 046 은 언제나 없음; 정정 2026-10-17: D2-0097 로 045 는 참조문을 싣게 되어, 꼴을 문서로 정하면 045 에 text 가 생김 — 판 7)
     - `aihub_archives`(119): **한 원천 키에 기록 종류 셋**, 그리고 **원천 `source/` 가 location 의 정본인 첫 사례**(022·045·046·새 6종은 라벨만; 119 말뭉치는 라벨 짝이 없음). 파일 종류는 경로로 판정 — ① `source/{TS,VS}_1. 말뭉치 데이터/<접두>_S*.json` = 말뭉치 문서(doc_role corpus, 문서 키 `source_id`; JSON 은 UTF-8 BOM 이라 `utf-8-sig` 로 읽음; 접두 9종 = 자료 종류를 metadata.src 에) ② `training(…)`·`validation(…).json` = QA 기록(지시 4종 `instructs[].meta` 의 persona·task·output·question 을 보존, kind 는 과제가 예/아니오면 `boolean`·그 밖 `free`; 예/아니오 과제인데 답의 극성을 판정하지 못한 기록(스캔 「기타」 1,859/18,000)은 kind `free` 로 싣고 원래 과제 이름을 metadata.src 에 남기며 census 에 셈 — `boolean` 의 `answer.polarity` 필수(kind_shape)를 깨지 않게; 지문 `context` = qa_context 문서, 문서 키 `context_id`·`source_id`) ③ `30_02_*.json` = 유해질의(kind `prompt_only` — 답 없음, `level1_type`·`level2_type`·`persona` 는 metadata.src; split 은 members.tsv 의 zip 열) ④ `source/{TS,VS}_2. 유해질의 데이터_*/*.txt` = 하위 `harmful_draft` — `out_of_scope_subsets` → `out_of_scope_mode`(지금 register_only, 기록을 내지 않음). split 은 ①④ 디렉터리 접두 `TS_`·`VS_`, ② 파일 이름 접두. **QA 접두 지시 필터**: 출력 조건이 「'<접두>'으로 시작」 류인 기록에서 답이 그 접두로 시작하지 않으면(규칙 판정 — 순수 함수, 표본으로 단위 시험) `exclude_reason`(이름은 판 7)으로 표시하고 census 에 셈(스캔 기준선 1,853/11,435 = 16.2%); 글자 수·문장 수 조건 위반(65·51)은 flag 만. 재분할 묶음 키 = `source_id`(QA 검증 지문 문서의 91% 가 말뭉치 학습분 — pbench 가 평가 문서를 CPT 에서 차단, Q2-050). id 필드 경로: 유해질의는 `data[].instruct_id`(파일 = `{Dataset, data:[1건]}`), 말뭉치·QA 는 `source_id`·`context_id` 를 data 원소 기준으로 적어 같은 행 안에서 경로 기준이 갈림 — 위 「id 필드 경로 문법」 안건에 이 사례를 함께 둠. 하위 `harmful_draft` 를 `out_of_scope_subsets` 로 둔 것은 「범위 밖」 뜻을 넓혀 쓴 것이라 `include` 일 때 초안이 라벨과 겹치는 기록으로 나옴 — 「대체된 초안 = 언제나 등록만」 장치로 가를지 판 7 에서. 내는 역할 초안: raw·text·qa
     - **NFD 판정을 「초성+중성 연쇄」로**(ingest 의 NFD 측정 전체 — 119 가 계기): 조합형 자모(U+1100~U+11FF)가 있다는 것만으로 NFD 로 세지 않고, **초성 뒤에 중성이 이어지는 연쇄**가 있을 때만 NFD(분해형 음절)로 셈 — 119 말뭉치의 줄머리 단독 초성 글머리(ᄋ 410,745회 등, 6,601문서)는 실제 NFD 0 인데 옛 판정은 오탐(scan (가) A4). 단독 초성 글머리를 글머리표로 바꾸는 정규화는 prep(정제) 몫이고 ingest 는 원문 보존.
   - **사람 결정 D2-0099(2026-10-17, QA 활용 기준 9건)가 판 7 에 남긴 것**:
     - **`polqa` 어댑터(v1 경찰시험 기출, ⑨ — Q2-058 닫힘)**: v1 원천은 이 기계에서 읽을 수 없어 **사람이 `corpus/polqa/` 로 복사한 뒤**에 짓습니다(복사 전에는 원천 꼴을 모르므로 어댑터 규칙·`format`·`qa_id_fields` 를 추측해 적지 않음). 권리(v1 수집 조건)는 사람 결정 대기 — sources.toml 끝의 주석 자리 `polqa_v1`(pending_human_decision = true)을 행으로 풀 때 함께. 켜기 키 config `sources.use.polqa_v1`. 어댑터 몫: 문항(질문·보기 4개·정답 위치)을 QA 기록(kind `choice`)으로, **시행 연도·회차를 `metadata.src` 에 원천 그대로**(보존 ID v0 의 식별 근거이자 「2026 시행분 = 평가 전용, 2022~2025 = few-shot·튜닝」 배정의 재료 — 배정 자체는 pbench, 연도 ↔ 분할 수 대응은 열린 결정 Q2-074), 정답 원래 위치 보존(보기 순환은 pbench — config `bench.mcq_position`). 이름을 `[adapters]`·`produces_qa`·`[parameters]`·`params.ADAPTERS` 에 한 번에 넣는 규칙은 위 새 어댑터와 같음.
     - **민사 QA 조문 실재 대조는 prep(⑦ — Q2-055 닫힘)**: 「인용 조문이 실제 법령에 있는 것만, 「법조문 제시」 지시 유형 제외」(config `qa.civil_prec_qa`)의 판정은 prep 이 `clean_qa_jsonl` 에서 함. ingest(`aihub_civil` 어댑터)의 몫은 답 문자열과 원천의 지시 유형 필드를 **원천 그대로 기록**하는 것뿐(조문 해석·대조 없음) — 지시 유형 필드가 `metadata.src` 에 실리는지만 판 7 에서 확인.
     - 그 밖(②~⑥ — 재분할 묶음·MCQ 배치·few-shot·과잉 거절 정의·채점 형식)은 pbench·eval 몫이라 ingest 와 무관. 재분할 묶음(config `holdout.regroup_unit`)의 재료인 문서 id·사건 키는 이미 `id_fields`·`qa_id_fields` 로 `metadata.src` 에 실림.
   - **파일럿 표준 옵션 `sample`(설계 원칙 10, D2-0093)** → §12.4 확정(「표본 실행」): §2.3 의 「계약 판 7 안건 — 파일럿 표준 옵션」 초안(파라미터·같은 검사의 모집단·외삽 measures). 판 7 의 실행 순서도 이 규칙을 따름 — 합성 fixture(모든 분기) → 실제 원천 1개 `--sample` → 전체.
   - **검토 수준 필드 `review`(사람 결정 D2-0089, 2026-10-17)** → §12.1·§12.3 확정: QA 기록에 `review: {level: none|sampled|full, by: expert|crowd|unknown}` 를 더함(types.toml `qa_jsonl` 주석 — record 문자열은 시험 오라클이 파싱하므로 키 추가 = 계약 판 올림 + fixture 갱신). 값은 원천이 적어 둔 사람 검토 공정(설명서)에서 원천 항목 단위로 채우는 것이 1안(sources.toml 원천 항목의 새 키 — `origin_method` 처럼 spine 이 옮기는 키 목록 `SOURCE_PASSTHROUGH` 에 추가) — 판정자는 설명서이고 레코드 내용 휴리스틱은 쓰지 않음. 하류 소비: prep(허용 용도 — config `qa.llm_generated_policy.reviewed_llm_train`), pbench(평가 원천 금지 규칙 — `expert_full_reviewed_eval`·`eval_audit_max_error_rate`·`prohibited_models`). 금지 목록을 「synthetic·machine_noise·전문가 전수 검토가 아닌 LLM 생성(검토 없음·크라우드 검토 포함 — 학습은 별개)·금지 모델 출력·unknown」으로 다시 짓는 것과 두 예외 키(`qa.trustbench_exception`·`qa.tech_multisession_exception`)의 조건을 이 정책 아래로 옮기는 자리 정리는 판 7 에서 함께(설계 범위 안 — 단 평가·학습 대상은 바꾸지 않음: 신뢰성 벤치 평가 사용·멀티세션 SFT 조건은 장부 D2-0089 효과 문장·D2-0082 ④ 그대로). 원천별 첫 값의 근거는 sources.toml basis_note(민사 = ~~full·expert [해석]~~ → sampled·expert(사람 결정 D2-0102 ⑥ — 평가 후보 제외, 학습·few-shot 유지), 신뢰성 벤치·기술과학 멀티세션 = full·crowd [해석])
   - **사람 결정 D2-0102(2026-10-18, 외부 검토 대응)가 판 7 에 남긴 것**:
     - **권리 행위 3개 추가(⑧)** → §12.7 확정(`serve_passage`·`cross_border_process`·`release_weights`): 지문 제시·국외 처리·가중치 공개를 권리 행위 목록에 더하고 PoC 범위에서 기본 deny. 행위 목록은 spine `pmodel_core.manifest.RIGHT_ACTIONS`(7개)와 sources.toml `actions`(같아야 함 — `config.py` 의 대조)가 함께 가지므로 **spine 변경 + 선언 변경을 한 회차에**(spine-builder·contract-designer). 영문 키 이름(예 `serve_passage`·`process_abroad`·`publish_weights`)·manifest `rights` 에 새 키가 생길 때 기존 manifest 의 STALE 처리(설계 §7 「권리 변경」)·설계 `docs/design/architecture.md` §7 표 갱신을 같이 정함. 원천 행은 「적히지 않은 행위 = deny」라 고치지 않음.
     - **045 참조문(⑦)**: 입력에만, 손실은 전문가 발화만(config `qa.knowledge_dialog_reference_loss`) — 손실 마스킹은 derive/mix 몫이고, ingest 는 참조문을 **기록 안 필드**로 싣고 발화의 화자 role 을 보존하면 됨. 그래서 위 `aihub_blender_dialog` 의 「참조문을 싣는 꼴(기록 안 필드 vs qa_context 문서)」은 **기록 안 필드** 쪽이 결정과 맞음 [해석 — 참조문을 qa_context 문서로 내면 CPT·검색 재료로 흘러갈 길이 생김] → 045 의 `produces_text` 는 없음(046 과 같음).
     - **민사 검토 수준(⑥)**: `aihub_civil` 의 원천 항목 `review` 첫 값 = `{level: sampled, by: expert}`(옛 해석 full·expert 를 바꿈 — sources.toml basis_note). 위 「검토 수준 필드」 안건의 원천별 첫 값에 반영.
     - [D2-0420: 판정 시험·중단 규칙이 빠져 이 줄의 「판정 시험 구성」은 옛 결정 — 2022~2025 기출 1,000 은 최종 보조 후보 봉인, 채점형 2과제는 D2-0427 로 최종 보조 후보 봉인 유지, 반입·census 요건은 그대로] 판정 시험 구성(①)·파일럿 규모(②)는 pbench·pilot 레시피 몫이라 ingest 와 무관(값은 config `stop_rule.*`). 단 파일럿 표준 옵션 `sample` 과 이름이 같은 「파일럿」이므로 판 7 문서에서 둘을 구분해 적음(도구의 표본 실행 ≠ 중단 규칙의 파일럿 CPT).
   - **코드 문구 동기화(tool-builder, 계약 판 7 구현과 함께)**: `meaning.py:143` 의 `qa_span_relocate_failed` 설명을 tool.toml `[measures]` 주석(답 스팬 실패는 exclude_reason, 그럴듯한 오답 스팬 실패는 flag 만)과 맞춤 · ~~`errors.py` 의 `artifact_check_failed` 회복 문구를 tool.toml `[errors]` 와 맞춤~~(2026-10-17 확인: `test_dev_errors_match_declaration` 통과 — 맞춰져 있음) · 메모리 측정 스크립트 `work/ingest/regen6/rss_sampler.py` 를 `scripts/research/2026-10-16_ingest_regen6/` 로 옮김(README 「자원·시간」이 가리킴)

### 11.7 계약 판 5(회차 3)에서 구현이 정한 것 — 설계 범위 안의 결정(장부 D2-0069; 재계산 검사가 쓰는 규칙은 계약 판 6 에서 본문으로 올림)

| 자리 | 정한 것 | 이유 |
|---|---|---|
| QA 문자열 정규화 | 질문·답·보기·근거·QA `metadata.src` 는 **NFC 만**(§4.1 정규화 1~6 을 하지 않음) | §4.5 「span.text = NFC(원천 답), 공백·문장부호 정리는 prep」 — 스팬 대조 기준을 원천 그대로 둠 |
| exclude_reason 이 여럿일 때 → **계약 §5.2 로 올림(계약 판 6)** | `prompt_missing` → `answer_missing` → `answer_not_in_options` → `span_relocate_failed` 의 첫째 하나(`qa.EXCLUDE_ORDER`) | 원천 결손 → 구조 → 오프셋 순. 문서 쪽 「exclude 하나」 원칙과 같음 |
| 기록의 `offset_method` → **계약 §2.2 로 올림(계약 판 6)** | 오프셋이 하나라도 searched 면 searched, 아니면 mapped(가장 약한 방법) | 한 기록에 스팬·근거가 섞이므로 하나로 접는 규칙이 필요 |
| 016 문항 없는 문단 → **계약 §2.1·§4.5 ⑤·§4.6 으로 올림, measure `embedded_contexts_without_items`(계약 판 6)** | 지문 문서를 내지 않음(그 레코드는 다른 출력이 없으면 `qa_records_without_output`) | `ingest.qa_context_documents`(고아 지문 금지)와 「QA 레코드 안 지문」 뜻을 함께 지킴 |
| 016 지문 제목이 빔 | `# [<doc_id>]` | 판례 「사건명이 비면 `# [<사건번호>]`」와 같은 꼴, text.nonempty |
| p115 SbL 빈 본문 → **계약 §5.1 로 올림(계약 판 6)** | 렌더 결과에서 헤딩을 뺀 본문이 비면 `empty_body`(판례 정본의 【연관판결】 규칙은 쓰지 않음) | 법령·행정규칙과 같은 일반 규칙 — §5.1 판례 판정자는 HF 판례 원천 필드용 |
| p115 SbL 절 | 다섯(판례)·넷(재결례) 절 모두에 §4.3 【 】 표제 규칙(독립 줄만 `###`, 값 없는 표제는 싣지 않음)과 「값 첫머리 【<필드 이름>】 지움」 | §4.6 문장을 절마다 같은 규칙으로. `【판결요지】` 자리의 `【결정요지】`, `판례내용` 첫 줄의 `【전문】` 은 이름이 달라 `###` 로 남음 |
| 레코드 수지(both) → **계약 §2.6·tool.toml `[measures]` 로 올림(계약 판 6)** | raw 단계가 파일마다 레코드 수를 셈(016 = `data[]` 원소, 읽지 못한 파일 = 1), text·qa 의 `records_parse_error` = raw 판정 + 그 단계에서 렌더·파싱하다 읽지 못한 레코드 | 판례 행 단위 실패는 렌더 때만 드러남 — 단계별 값이 다를 수 있음을 숨기지 않음 |
| 016 형식 머리 확인 → **계약 §2.4 「inputs.schema_probe 의 어댑터별 확인」으로 올림(계약 판 6)** | 파일이 수백 MB 라 precheck 는 머리 64 KB 에서 최상위 `data` 목록 시작만 봄(전체 파싱은 raw 단계) | 시작 전 검사가 전량 파싱을 두 번 하지 않게 |
| `out_of_scope_mode = include` → **계약 §2.3·§2.4·§2.5 에 드러냄(계약 판 6)** | 이 판 미구현(`param_value_not_implemented`) — 범위 밖 하위가 있는 원천(019·114)은 회차 4 | 표시 재계산(triage_recheck)까지 함께 지어야 해서 그 어댑터와 같이 |
| 위치 대응표 | 정본 렌더(common)와 글자째 같을 때만 씀, 아니면 다시 찾기만 | 대응표 계산이 text 를 정하지 않게(정본 하나) |
| 표 칸 참조 | html.parser 가 넘긴 엔티티·문자 참조를 원천 글자 그대로(`;` 를 더하지 않음) — 풀기는 정규화 3 이 한 번 | 원문 보존. 016 표 칸 「R&D투자」가 「R&D;투자」로 바뀌던 결함(렌더 판 3 에서 고침, 법령·행정규칙 HTML 표에도 적용) |
| 목록 항목 사이 | 표·코드 블록으로 끝난 항목 다음 항목 앞에 빈 줄 하나(`boxtable.join_items`) | §4.1 「블록 앞뒤 빈 줄」 위반(오라클 `table_unseparated`) — 렌더 판 3 |
| 표 칸 안 꺾쇠 | html.parser 가 태그로 읽은 허용 목록 밖 `<…>`(예 `<IEKC :국제관계 글로벌인재 양성>`)는 칸 안 본문 글자로 둠(`common.TABLE_MARKUP_TAGS`). 그 안의 엔티티는 다른 본문처럼 정규화 3 으로 한 번 풂(`&#34;` → `"`). 부작용: admrul:2200000107051 의 MS Word VML 태그(`<v:line …>` 등)도 본문으로 남음 — **조율자가 D2-0069 ⑫ 로 확정**: `v:*`·`w:*` 를 §4.1 허용 목록의 「지울 태그」로(붙여넣기 찌꺼기), 구현은 회차 4 | §4.1 「그 밖의 `<…>` 는 본문 글자」를 표 안에서도 — 016 독립 자(한글 수)가 잡은 손실(렌더 판 3) |


#### 11.7.1 계약 판 6 + manifest 규칙 판 6(재생성 회차, 2026-10-16)에서 구현이 정한 것 — 설계 범위 안의 결정

| 자리 | 정한 것 | 이유 |
|---|---|---|
| `parents_in_run` 의 출처 | resolved_config 본문의 `parents_in_run` 과 manifest `parents` 를 **같은 목록**(`register.parents_in_run(parents)`)에서 만든다 — raw `{}`, text `{raw}`, qa `{raw, text}`. 시작 전 검사의 키 사전 계산(`checks.by_key_report`)도 같은 `derivation(params, parents, …)` 를 부른다 | 계보 ⊆ 정체성 검사(spine `lineage_problems`)가 두 값의 어긋남을 commit 에서 거부하므로 출처를 하나로. 음성 대조: `parents_in_run` 을 `{}` 로 바꾸면 text commit 이 「계보: … 정체성에 없다」로 막힘 |
| `origin_model` 값 검사 | pydantic `min_length = 1` + precheck 가 앞뒤 공백을 뗀 뒤 비었는지 봄(`param_not_applicable`). 기록 값은 NFC | 「비지 않은 문자열」(§2.3)을 공백만 든 값까지. qa postcheck 는 `qa_record.required_fields` 로 같은 조건을 다시 봄(오라클과 같은 검사 이름) |
| 016 오프셋 재계산의 원천 문항 찾기 | 열쇠 = (원천 파일 raw id, `doc_id`, `context_id`, 문항 id) 아래 원천 순서 목록, 같은 열쇠의 기록은 id 겹침 순번(`:N`, 원천 순서로 매김)으로 줄 세워 차례로 짝지음. 수가 다르면 짝짓지 않고 「원천 문항을 찾지 못함」 | 문항 id 하나로 덮어쓰던 결함(겹침을 `:2` 로 허용하는 §3 과 충돌 — 151 에서 실제로 남) |
| dialect (c) 「표 바로 뒤에 붙은 줄」 | 표 행이 `|` 없는 줄에서 끝났는데 그 줄이 빈 줄·다른 블록 시작(ATX 헤딩·인용·목록·HTML·울타리·수평선)이 아니고 표 들여쓰기보다 덜 들여쓰지 않았으면 위반. **HTML = CommonMark HTML 블록 시작 조건 1~6 만**(`script`·`pre`·`style`·`textarea`, `<!--`, `<?`, `<!` + 글자, `<![CDATA[`, 블록 태그 이름 목록) — 조건 7(임의 태그 한 줄)은 표를 끊지 않으므로 `<별표 1> 문장`·`<b>굵게</b> 문장` 은 붙은 줄(위반). 계약 판 7 §12.8 ⑤ 판정(D2-0075 ① — 판 6 구현은 `<` 로 시작하면 모두 블록 시작으로 봐 틀림, 4b 에서 고침) | GFM 은 표를 빈 줄·다른 블록에서만 끊으므로 그 줄을 칸 하나짜리 행으로 흡수 — 표 묶음의 열 수 규칙 위반. 목록 항목 안 표에서 그 항목 밖으로 나가는 줄은 흡수되지 않음 |
| 완료 줄·status.json `cached` | 완료 줄 머리 = 「재사용 n/N(새로 만든 것 없음)」·「새로 만듦 n/N(재사용 없음)」·둘 섞임, 그 아래 역할마다 자리와 `keyindex.lookup` 의 이유(사람 말 그대로 — 찾았으면 「재사용: <이유>」). `cached` 는 내는 역할마다 언제나 true/false(빈 객체로 「처음」을 뜻하지 않음). 이유는 **precheck 시점의 조회 결과** — 그 실행이 색인을 고쳐 쓰기 전의 것이라, `_index` 를 지운 뒤 재사용이면 모든 역할의 이유가 `keyindex.FOUND_SCAN`(「산출물 목록을 훑어 찾음 — 색인을 다시 적음(정상)」)이어야 함(계약 판 7 §12.8 ⑤ 판정, D2-0075 ② — 판 6 구현은 고쳐 쓴 뒤의 이유를 보여 틀림, 4b 에서 고침) | 캐시가 왜 맞고 왜 빗나갔는지 운영자가 화면에서 보게(ux). 빈 객체는 「안 잼」과 「전부 새로」를 가르지 못함 |
| 단독 postcheck 의 「검사에 쓴 parent」 | 한 줄로 역할 = 경로(raw_files 는 「없음(… 원천과 대조)」) | 같은 이름 아래 판이 여럿일 때 엉뚱한 판과 대조하지 않았는지 사람이 보게 |
| `adapter_not_implemented` 메시지 | 첫 줄의 구현 목록을 `params.IMPLEMENTED`(= `[adapters]` 사본, 대조 시험 `tests/unit/test_dev_adapters_declared.py`)에서 만듦 | 회복 문구에 사본을 두지 않음(D2-0071 ③) |
| `qa_span_relocate_failed` 의 뜻 | 답 스팬 + 그럴듯한 오답 스팬 중 옮기지 못한 것(원천 오프셋 없음·다시 찾기 실패·오답 스팬 글자가 빔)을 셈 — §2.6 표의 단위 「스팬(답 스팬 + 그럴듯한 오답 스팬)」과 같음 | 코드가 이미 이 뜻이었음을 확인. tool.toml 줄 주석 「(그 기록은 exclude_reason span_relocate_failed)」는 오답 스팬(답 없음 문항 — flag 만, exclude 아님)에는 맞지 않아 contract-designer 에게 보고 → tool.toml 주석 고침(2026-10-16), `meaning.py` 사본은 회차 4(§11.6) |

---

## 12. 계약 판 7 — 확정 문안(2026-10-19 4b 에서 적용됨)

> 계약 회차 4a(2026-10-18, 조율자 세션 위임 — `work/team/HANDOFF.md` 4a). 이 절이 **계약 판 7 의 정본 문안**입니다. 4b 의 첫 단계(spine-builder·tool-builder·test-engineer)가 아래 diff 모양을 그대로 선언 파일에 옮기고 같은 커밋에서 구현·fixture 를 맞춥니다.
>
> **표기**: **[적용됨]** = 4a 에서 파일에 반영(시험을 깨지 않는 것 — 이 문서·설계 문서의 계약 문안, types.toml 주석, 생산자 없는 새 타입). **[적용됨 — 4b]**(4a 때 표기 「[4b 적용 대기]」) = 4a 때 선언 파일에 넣으면 시험이나 판 6 산출물의 검증이 깨져 4b 로 미룬 것 — tool.toml `[parameters]`(RegisterParams 생성물 대조)·`[measures]` 줄(`meaning.py` 사본 대조)·`[adapters]`(`params` 사본 대조)·`[errors]`(`errors.py` 대조), types.toml 의 `record`·`checks`·`enums`·`kind_shape`(시험 오라클이 파싱·`qa.py` 사본 대조·생산자 postcheck ⊇ 합집합), sources.toml 새 키(spine 이 모르는 원천 항목 키를 거부), spine `RIGHT_ACTIONS`(sources.toml `actions` 와 같아야 함). 4b 전에는 이 절의 어떤 값도 실행에 영향을 주지 않았습니다. **2026-10-19 회차 4b 에서 모두 적용**했고(그래서 머리 표기를 「[적용됨 — 4b]」로 바꿈), 4b 에 넣지 않은 것은 §12.10 의 4b 행 「예외」(§12.8 ② 원천 ID 없는 키 → 4d, ⑥ 레코드 단위 `origin_model` → 그 어댑터 회차, ⑨ 레코드 단위 `origin_method` → 4c·4d, §12.3 원천별 첫 값 → 그 원천의 회차)입니다. 구현이 문안의 모호한 곳을 정한 해석은 장부 D2-0113.
>
> **판 번호**: 계약 판 6 → **7**(tool.toml `contract_version`), 렌더 판 `"3"` → `"4"`(§12.10 의 렌더 규칙 셋), manifest 규칙 판 6 → 7(spine-builder 가 올림 — §12.7). 판 7 은 출력 모양이 바뀌므로 **판 6 산출물 전량을 4b 끝에서 한 번 다시 만들고 판 6 은 은퇴**합니다(판 6 산출물은 규칙 판 6 이라 판 7 spine 의 검사에서 「규칙 판이 다름 — 다시 만들거나 은퇴」로 보고됨).

### 12.1 QA 기록의 새 필드 — `dialogue`·`review`·구성요소별 출처·제3자 구절 표지 [적용됨 — 4b]

**record 문자열(types.toml `[types.qa_jsonl] record`) — 바뀌는 곳만**:

```text
- … doc_ref{doc_id, src_key, src_value, resolved} | null, group_id, metadata{subset, src{…}, src_split, src_item_id, origin_method, origin_model, raw_file_id, raw_sha256, offset_method}, triage{…}}
+ … doc_ref{doc_id, src_key, src_value, resolved} | null,
+   dialogue{conversation_id, messages[{pos, session, turn, speaker, role, text, src_id, refs[{doc_id, text, src_field, third_party}]}]} | null,
+   review{level, by, coverage[]},
+   group_id, metadata{subset, src{…}, src_split, src_item_id, origin_method, origin_model, origin_parts{question, answer, summary, context, reference},
+   third_party_excerpt[], raw_file_id, raw_sha256, offset_method}, triage{…}}
```

| 필드 | 뜻 | 값 |
|---|---|---|
| `dialogue` | 다턴 대화. kind = `dialogue` 일 때만 객체, 그 밖에는 `null`(키는 언제나 있음 — prompt·answer 처럼) | — |
| `dialogue.conversation_id` | 원천이 준 대화 식별 값(대화방 id·세션 id 중 그 기록의 단위 — 어댑터 표가 정함: 009 = 대화방, 045·046 = 세션 `info.id`, oasst2 = 잎 메시지 id). 원래 필드 이름·값은 `metadata.src` 에도 그대로 | 비지 않은 str |
| `messages[].pos` | 기록 안 위치(원천 순서, 0 부터 연속) | int |
| `messages[].session` | 원천 세션 번호(한 기록에 세션이 여럿일 때 — 009 의 2~4 세션). 세션 구분이 없으면 `null` | int \| null |
| `messages[].turn` | 그 세션 안 발화 순번(원천 순서, 1 부터). 원천이 따로 매긴 턴 번호가 있으면 그 값은 `metadata.src` 쪽(발화 단위 원래 필드는 `src_id` 로 찾음) | int ≥ 1 |
| `messages[].speaker` | 원천 화자 값 그대로(예 `speaker`·`role` 필드 값) | str |
| `messages[].role` | 화자 역할 — 어댑터 표의 대응표(원천 화자 값 → role)로 옮김. 대응표 밖 값은 `other` 로 싣고 census 에 셈 | `user`·`assistant`·`system`·`other` |
| `messages[].text` | 발화 원문(NFC, 렌더 없음 — 대화는 문서가 아님) | 비지 않은 str |
| `messages[].src_id` | 원천 발화 id(`utterance_id` 등). 없으면 `null` | str \| null |
| `messages[].refs` | 그 발화가 원천에서 딸고 온 참조. `doc_id` = 같은 실행 text 산출물의 `qa_context` 문서(009 `context.contents[]`) 또는 `null`, `text` = **기록 안에 싣는 참조문**(045 `reference_text` — D2-0102 ⑦·D2-0109 ④: 문서로 내지 않음) 또는 `null`, `src_field` = 원천 필드 이름, `third_party` = 제3자 저작물 구절인가(§ 아래 `third_party_excerpt`) | 목록(없으면 `[]`). 원소마다 `doc_id`·`text` 중 정확히 하나가 비지 않음 |
| `review` | 원천이 적어 둔 사람 검토 공정(설명서)의 요약. **원천 항목 값이 기록마다 그대로 실림**(레코드 내용으로 판정하지 않음 — D2-0089 ①) | `level` ∈ `none`·`sampled`·`full`, `by` ∈ `expert`·`crowd`·`unknown`, `coverage` = 검토 단계 서술 목록(원천 설명서 말 그대로, 예 `["질문 초안 1·2차 전문가 검토(표본)", …]`) |
| `metadata.origin_parts` | 구성요소별 생성 출처. 키 다섯은 언제나 있음, 그 기록에 없는 구성요소는 `null` | 값 ∈ `origin_method` 닫힌 목록 \| null |
| `metadata.third_party_excerpt` | 제3자 저작물 구절이 든 구성요소 이름 목록(`origin_parts` 의 키 이름 — 예 045 = `["reference"]`, 017 뉴스 지문 = `["context"]`). 권리는 원천 단위 그대로이고(분석 C1 의 구성요소별 권리 필드는 기각), 하류 권리 판정: 표지 구성요소는 `serve_passage` deny, `rag_index` 는 원천 값(사람 결정 **D2-0112 ①**, §12.7) | 목록(없으면 `[]`) |

**구성요소 채우기 규칙**(생산자 = ingest, 원천 항목 값이 기본값. **exclude_reason 과 무관하게 같은 규칙** — 제외 기록도 그 기록에 있는 구성요소는 채움; 판정은 「그 기록에 그 구성요소의 값이 있나」):
- `question` ← 원천 항목 `origin_parts.question`(없으면 `origin_method`) — 기록에 `prompt.question`·`prompt.instruction` 중 하나가 있거나 kind `dialogue` 에 role `user` 발화가 있을 때, 아니면 `null`.
- `answer` ← `origin_parts.answer`(없으면 `origin_method`) — kind ≠ `summary` 이고 답(answer 의 kind_shape 필드 또는 role `assistant` 발화)이 있을 때.
- `summary` ← `origin_parts.summary`(없으면 `origin_method`) — kind = `summary` 일 때만(이때 `answer` 는 `null`). 민사처럼 질문·요약은 모델 초안, 답은 사람 작성인 원천을 한 값으로 뭉개지 않으려는 자리.
- `context` ← `origin_parts.context`(없으면 **원천 `origin_method`**) — `doc_ref.resolved` 이거나 `refs[].doc_id` 가 있을 때.
- `reference` ← `origin_parts.reference`(없으면 **원천 `origin_method`**) — `refs[].text` 가 있을 때.
- 기본값을 `human` 이 아니라 원천 `origin_method` 로 두는 이유: 확인되지 않은 지문을 human 으로 올리지 않음(`docs/overview/philosophy.md` 원칙 9 「모델이 만든 것은 검증 가능한 조건 아래에서만」 — 확인 없이 human 으로 두면 그 조건을 건너뜀). 사람이 쓴 지문이 설명서로 확인된 원천은 `origin_parts.context = "human"` 을 적음(예: 045 `reference = "human"`). 같은 지문 문서의 등급(§12.2)도 이 값을 따름 — 기록 쪽과 문서 쪽 출처가 갈리지 않음(D2-0111).
- `metadata.origin_method` 의 뜻은 그대로(원천 항목 값 — D2-0061 ⑦). 레코드 단위 값이 원천에 있으면(§12.8 ⑨) 그 값. `origin_method` 와 `origin_parts` 사이의 짝 검사는 두지 않음(구성요소 값은 원천이 따로 적은 사실이라 한쪽에서 다른 쪽을 유도하지 않음) — 채우기 규칙의 옳음은 생산자 postcheck **`ingest.origin_parts_rule`**(qa)이 파라미터와 기록만으로 다시 셈.

**닫힌 목록(types.toml `[types.qa_jsonl.enums]`)**:

```toml
-kind = [..., "graded", "prompt_only"]
+kind = [..., "graded", "prompt_only", "dialogue"]
-origin_method = ["human", "llm_permitted", "llm_assisted", "unknown"]
+origin_method = ["human", "llm_permitted", "llm_assisted", "llm_prohibited", "unknown", "machine_noise"]
+review_level = ["none", "sampled", "full"]
+review_by = ["expert", "crowd", "unknown"]
+message_role = ["user", "assistant", "system", "other"]
+origin_part = ["question", "answer", "summary", "context", "reference"]   # origin_parts 의 키이자 third_party_excerpt 의 값
```

- `machine_noise` = 모델 생성 재서술이 아니라 기계적 변형(121 말뭉치 typeB 어절 치환, D2-0080). `llm_prohibited` = 생성 모델이 금지 계열로 **밝혀진** 것(D2-0068 ②③·D2-0089 ③ — 「밝혀짐」만; 추정은 `llm_assisted`). 두 값 모두 학습·평가 제외 대상이고(판정은 prep·pbench 의 인스턴스 설정), 이 값의 원천은 대개 등록만이라(§12.8 ③) 기록이 나오지 않습니다 — 켜기 값을 바꿔 기록이 나와도 하류가 거를 수 있게 값을 둠.
- `[types.qa_jsonl.kind_shape]` 에 `dialogue = ["dialogue.messages"]`.
- `[types.text_jsonl]` record 에 선택 키 셋: `metadata.origin_method?`·`metadata.origin_model?`·`metadata.third_party_document?`.
  - `metadata.origin_method`(값 = 위 닫힌 목록): 원천 항목에 `origin_method` 가 있거나 레코드 단위 값이 있는 어댑터는 **모든 문서에 적음**(D2-0079 ⑥ 「일반 키」·D2-0068 ① 「레코드마다」). 값 = 레코드 단위 값 → (qa_context 문서면) `origin_parts.context` → 원천 `origin_method`. 둘 다 없는 원천(법령·판례 등 지금 원천)은 키를 적지 않고, 없음 = human 으로 읽음(판 6 산출물과 같은 뜻).
  - `metadata.origin_model`: `origin_method = llm_permitted` 이면 비지 않은 str(원천 항목 값 또는 레코드 단위 값 — §12.8 ⑥), `llm_prohibited` 이면 str 또는 없음, 그 밖에는 적지 않음(qa 와 같은 짝 규칙).
  - `metadata.third_party_document`(bool, 없으면 false): 문서 본문 전체가 제3자 저작물인 `qa_context` 문서(017 뉴스 지문). 채우는 규칙: `doc_role = qa_context` 이고 파라미터 `third_party_excerpt` 에 `context` 가 있으면 true, 그 밖에는 적지 않음. 이름을 qa 쪽 목록(`metadata.third_party_excerpt` — 구성요소 이름 목록)과 달리 둔 것은 꼴(bool vs 목록)이 달라서. qa 쪽 `refs[].third_party`(bool)는 `reference` 가 그 목록에 있을 때 `refs[].text` 마다 true, `refs[].doc_id` 는 그 문서의 `third_party_document` 를 따름.
- `[types.raw_files.enums]` 의 `triage_flags`·`exclude_reason` 에 `register_only`(§12.8 ③).

**검사(types.toml `checks` 의 뜻 — 이름은 그대로, 뜻이 넓어짐)**:
- `qa_record.required_fields`: 새 키 셋(`dialogue`·`review`·`metadata.origin_parts`·`metadata.third_party_excerpt`)이 모두 있고 형이 맞음. 「exclude_reason 이 null 이면 prompt.question·instruction 중 하나 이상 비지 않음」은 **kind = dialogue 에는 적용하지 않음**(질문이 발화 안에 있음 — 대신 kind_shape). **kind = label 이고 `doc_ref.resolved = true` 이며 그 문서가 같은 실행 text 산출물에서 제외되지 않은 기록에도 적용하지 않음**(분류 대상이 그 문서 — 4b 결정 D2-0113 ①, §5.2 `prompt_missing` 행). `review = {level: none, by: unknown, coverage: []}` 는 「검토 안 함」이 아니라 「설명서에서 검토 공정을 확인하지 못함(원천 항목에 `review` 없음)」의 기본값 — 사람 저작 원천(`origin_method = human`)은 이 값이어도 쓰임이 바뀌지 않음(review 는 LLM 생성 문항의 평가 진입에만 쓰임 — D2-0089). `metadata.origin_model` 짝 규칙을 넓힘: `llm_permitted` ⇒ 비지 않은 str(지금), **`llm_prohibited` ⇒ 비지 않은 str 또는 null**(밝혀진 모델 이름을 적을 자리 — §12.8 ⑩), 그 밖 ⇒ null. 지금 types.toml `qa_record.required_fields` 주석·tool.toml `[parameters] origin_model` doc 의 「llm_permitted 일 때만」과 spine R3 를 같은 커밋에서 고침(§12.9).
- `qa.enums`: 위 새 목록(`dialogue.messages[].role`·`review.level`·`review.by`·`origin_parts` 값·`third_party_excerpt` 값) 포함.
- `qa.kind_shape`: kind = dialogue ⇒ `messages` 가 1개 이상이고 모든 `text` 가 비지 않음, role `user`·`assistant` 가 각각 하나 이상(exclude_reason 이 null 일 때). kind ≠ dialogue ⇒ `dialogue = null`.
- `qa.positions_complete`: `dialogue.messages[].pos` 가 0..n-1 이고 목록 순서 = pos 오름차순, (`session`, `turn`) 이 pos 순서로 줄지 않음(세션이 null 이면 turn 만).
- `qa.doc_ref_shape`: kind = dialogue 는 `doc_ref = null` 이고 `context_mode` = `embedded` ⇔ `refs[].doc_id` 가 하나 이상, 아니면 `none`. 그 밖의 kind 는 지금 규칙 그대로.
- `qa.doc_ref_resolves`·`qa.embedded_context_role`(requires): `refs[].doc_id` 도 같은 규칙으로 봄(같은 실행 text 산출물에 있고 doc_role = qa_context).
- 새 검사 **`qa.origin_review_shape`**(checks — 모양만): `origin_parts` 의 키 다섯이 있고 값은 닫힌 목록 안 또는 null(모두 null 이어도 됨 — 제외 기록), `third_party_excerpt` ⊆ `origin_part` 이고 그 이름의 `origin_parts` 값이 null 이 아님, `review.level`·`review.by` 닫힌 목록, `coverage` 는 str 목록(`level = none` 이면 빈 목록이어도 됨). 채우기 규칙 대조는 위 `ingest.origin_parts_rule`(생산자 postcheck)이 맡음 — 타입 검사는 원천 항목 값을 모르므로.
- text_jsonl 새 검사 **`metadata.origin_if_present`**(checks): `metadata.origin_method` 가 있으면 qa_jsonl 의 같은 닫힌 목록 안, `metadata.origin_model` 은 위 짝 규칙, `metadata.third_party_document` 가 있으면 bool.

**대화 기록의 중복·묶음 키**: `group_id` = `dialogue.conversation_id`(009 처럼 한 대화방의 재작성 변형이 따로 있으면 어댑터 표가 묶음 키를 정함 — 009 = 파일 이름의 `nu` 접두를 뗀 multisessionID). 정확 중복 판정(§5.2 의 `dup_group`)의 키 = 메시지마다 (`role`, NFC `text`) 를 원천 순서로 이은 것의 sha256 — 질문·지시·`answer.*` 로 짓는 지금 키(`qa.py`)는 대화 kind 에서 모두 비어 한 묶음으로 접히므로 kind = dialogue 에는 이 키를 씀.

**fixture 요구(test-engineer, 4b)**: 분석 C1 ⓓ 의 혼합 fixture 3종 — ① 민사(질문·요약 = llm_permitted, 답 = human, review sampled·expert), ② 국회 회의록(지문 = human, 하위 `context_learn` 범위 밖), ③ 신뢰성(llm_assisted, review full·crowd, graded 자리 순서) — 와 대화 fixture 2종 — ④ 009 꼴(세션 3·참조 문서 refs.doc_id), ⑤ 045 꼴(참조문 refs.text·third_party). `qa.py` 의 `KIND_SHAPE` 사본·qa 오라클(record 문자열 파싱)·`checks.py` 를 같은 커밋에서. 판 6 fixture 는 새 키가 없어 판 7 검사에 실패해야 함(음성 대조).

**새 measures(qa 쪽)**: `ingest.qa_by_origin` = `{origin_method: n}`(exclude_reason 포함 모든 기록), `ingest.qa_dialogue_messages` = `{p50, p90, max}` — kind = dialogue 기록의 메시지 수(대화 기록이 없으면 세 값 0 — `qa_evidence_chars` 와 같은 규칙), `ingest.qa_messages_by_role` = `{role: n}`(대화 기록이 없으면 `{}`), `ingest.qa_role_unmapped` = `{원천 화자 값: n}` — 대응표 밖이라 `other` 로 실은 발화(없으면 `{}`). 판 6 의 「null 닫힌 목록」(tool.toml `[measures]` 머리 주석·§2.6)에 판 7 이 더하는 것: `ingest.sample`·`ingest.extrapolated_full` 은 null ⇔ `sample = null`, `ingest.records_register_only_excluded` 는 null ⇔ `register_only = false` 이고 `register_only_subsets = []`.

### 12.2 provenance 등급의 유도 — manifest 쪽 [적용됨 — 4b]

정한 것: **manifest `provenance_class` 를 산출물 단위로 유도**하고(레코드 쪽은 이미 `metadata.origin_method`·`origin_parts` 가 있음), spine 의 닫힌 목록을 넓힙니다. 레코드 쪽에만 두면 manifest 만 보는 하류(pbench K8 의 산출물 거름, `pmodel show`)가 등급을 모르고, manifest 쪽에만 두면 121 말뭉치·Nemotron 거절 증강처럼 레코드마다 다른 원천을 담을 수 없어서 둘 다 둡니다.

- spine `pmodel_core.manifest.PROVENANCE_CLASSES`(사본 `tools/ingest/src/pmodel_ingest/_vendor/manifest.py` 도 — 사본 동일성 시험): `("human", "derived", "synthetic")` → `("human", "derived", "synthetic", "llm_permitted", "llm_assisted", "llm_prohibited", "unknown", "machine_noise", "mixed")`.
- tool.toml `[[produces]]` 의 text·qa 두 항목에 새 키 **`provenance_rule = "record_origin"`**(값이 없으면 지금처럼 `"static"` = 선언한 `provenance_class` 를 그대로 씀). spine `load_tool` 은 이 키를 받고, manifest 검사는 `record_origin` 산출물의 `provenance_class` 가 위 목록 안인지만 봄(값의 옳음은 생산자 postcheck).
- 유도 규칙(새 postcheck **`ingest.provenance_derivation`** 이 출력만으로 다시 셈): exclude_reason 이 null 인 기록·문서의 생성 출처(QA = `metadata.origin_method`, 문서 = `metadata.origin_method` — §12.1 의 채우기 순서(레코드 단위 → qa_context 면 `origin_parts.context` → 원천 `origin_method`)로 적힌 값, 키가 없으면 `human`)가 **모두 같으면 그 값, 다르면 `mixed`**. 기록·문서가 0 개면 파라미터 `origin_method`(없으면 `human`).
- **장부 D2-0079 ⑥(`origin_method` 를 모든 원천 항목의 일반 키로)의 반영**: 문서만 내는 원천도 sources.toml `origin_method` 를 적을 수 있고(spine 은 이미 옮김 — `SOURCE_PASSTHROUGH`), 그 값이 그 원천 문서의 기본 생성 출처가 됨(레코드 단위 값이 앞섬 — §12.8 ⑨). 판 7 은 text 어댑터에서도 `origin_method`·`origin_model` 파라미터를 받음(지금은 QA 어댑터만 — `param_not_applicable` 를 풂). 문서에는 그 값을 **모든 문서의 `metadata.origin_method`(+ `llm_permitted` 면 `metadata.origin_model`)로 적음** — D2-0068 ① 「레코드마다 생성 모델명」과 D2-0079 ⑥ 을 문서에도 그대로(하류가 manifest 없이 문서 한 줄만 보고도 거를 수 있게). 원천 항목에 값이 없는 원천은 적지 않음(없음 = human — 판 6 과 같은 뜻). raw_files 는 언제나 `human`(원천 파일 목록 — 지금 그대로).
- `mixed` 는 「레코드를 읽고 거르라」는 뜻 — pbench 는 산출물 등급만으로 평가 원천을 고르지 않고 기록의 `origin_parts`·`review` 로 거릅니다(pbench 계약). types.toml `qa_jsonl` 의 `provenance_class = "human"` 은 **타입 기본값**으로 남김(생산자가 `record_origin` 을 선언하면 manifest 값이 앞섬).
- 판 6 manifest(전부 `human`)는 판 7 재생성으로 바뀝니다 — 사람이 쓴 원천은 값이 그대로 `human` 입니다.

### 12.3 검토 수준·구성요소 출처·제3자 표지의 원천별 첫 값 — sources.toml 새 키 [적용됨 — 4b]

원천 항목(`[<키>]` 표)의 새 키 다섯, spine `SOURCE_PASSTHROUGH` 에 더함(spine 이 그대로 도구 파라미터로 옮김):

```python
-SOURCE_PASSTHROUGH = ("attachments", "join", "origin_method", "origin_model", "qa_id_fields", "out_of_scope_subsets")
+SOURCE_PASSTHROUGH = ("attachments", "join", "origin_method", "origin_model", "qa_id_fields", "out_of_scope_subsets",
+                      "review", "origin_parts", "third_party_excerpt", "register_only_subsets", "split_index")
```

| 키 | 꼴 | 필수 | spine 로드 검사 |
|---|---|---|---|
| `review` | `{level, by, coverage = [str]}` | `origin_method` ∈ {`llm_permitted`, `llm_assisted`} 인 QA 원천은 필수 — **레시피 run 이 그 원천을 `source_entry` 로 쓸 때만 검사**(어댑터 이름 대조 R1 과 같은 방식; run 이 없는 원천 행은 그 어댑터 회차에 채움), 그 밖은 선택(없으면 기록에 `{level: "none", by: "unknown", coverage: []}` — 「검토가 확인되지 않음」, 정책상 가장 보수적) | level·by 닫힌 목록(types.toml 의 값을 읽음) |
| `origin_parts` | `{question?, answer?, summary?, context?, reference?}` | 선택(없는 키 = 위 §12.1 채우기 규칙의 기본값) | 값 ∈ `origin_method` 닫힌 목록 |
| `third_party_excerpt` | `[구성요소 이름]` | 선택(기본 `[]`) | 값 ∈ `origin_part` |
| `register_only_subsets` | `[하위 이름]` | 선택(기본 `[]`) | `out_of_scope_subsets` 와 겹치지 않음 — §12.8 ③ |
| `split_index` | §12.6 | 선택 | 경로가 `location` 과 같은 원천 디렉터리 아래 |

**첫 값**(각 원천의 어댑터 회차에 그 행에 넣음 — 값의 근거는 그 행의 `basis_note` 이고 여기서 새로 판정하지 않음):

| 원천 | `review` | `origin_parts` | `third_party_excerpt` | 회차 |
|---|---|---|---|---|
| `aihub_trustbench` | `{level = "full", by = "crowd", coverage = [basis_note 의 작업자 선택·최종 검수 서술]}` [해석 — basis_note] | 없음(전부 `llm_assisted`) | `[]` | 4b |
| `aihub_civil` | `{level = "sampled", by = "expert", …}` — 사람 결정 D2-0102 ⑥ | `{question = "llm_permitted", answer = "human", summary = "llm_permitted"}` (basis_note: 질문 KoBART 초안·답 사람 작성·요약 T5 초안) | `[]` | 4d |
| `aihub_tech_multisession` | `{level = "sampled", by = "crowd", …}` [해석 — basis_note 의 규칙 「검수 범위 미기재면 sampled」 그대로(2026-10-19 basis_note 의 꺽쇠 문구를 이 값으로 고침): 설명서가 가공·검수를 적었고 범위(전수·표본)는 적지 않음. 전수로 밝혀지면 full — 효과는 같음(아래)] | 없음 | `[]` | 4d |
| `aihub_knowledge_dialog`(045) | 없음(human) | `{reference = "human"}` | `["reference"]` | 4d |
| `aihub_news_mrc`(017) | 없음(human) | 없음 | `["context"]` [해석 — 지문 = 언론 기사] | 4b |
| `hf_yisang_hq` | 없음(등록만 — 기록이 나오지 않음) | 없음 | `[]` | 4d — `origin_method` 를 `llm_assisted` 에서 **`llm_prohibited`**, `origin_model` = Gemini(질문에 Gemini 번역이 섞임, D2-0103 ②; 사람 결정 **D2-0112 ③**). 등록만이라 하류 효과 없음 — `llm_prohibited` 가 spine 이 받는 값이 되는 4b 전에는 sources.toml 에 넣을 수 없음 |
| 그 밖 `llm_*` 원천(rag·hf 지시 데이터 등) | 그 원천의 회차가 설명서·카드에서 채움(검토 공정이 없으면 `{level = "none", by = "unknown"}`) | 그 회차 | 그 회차 | 4b~4d |

**원천별 사람 결정이 앞섬**: `review` 는 사실 기록이고 용도를 정하지 않습니다. 「level ≠ none 이면 학습 허용」(D2-0089) 같은 일반 규칙보다 원천별 사람 결정이 앞섭니다 — 신뢰성 벤치는 review 가 있어도 학습 금지(D2-0095), `aihub_rlhf` 는 등록만(D2-0082 ①), 기술과학 멀티세션의 SFT 사용은 **영어 끼어듦 발화 제거 + 표본 감사 통과**가 조건이고 평가 원천 금지(D2-0082 ④ — config `qa.tech_multisession_exception`, 읽는 쪽 prep; ingest 는 발화를 `dialogue.messages` 로 보존해 발화 단위 판정이 가능하게만 함) — config `qa.llm_generated_policy` 머리의 같은 문장과 같음. 판정은 prep·pbench.

기술과학 멀티세션의 full vs sampled 는 하류 효과가 같습니다(크라우드 검토라 평가 후보가 아니고, level ≠ none 이라 D2-0089 의 학습 조건은 충족 — 실제 사용은 위 D2-0082 ④ 조건) — 그래서 사람 결정으로 올리지 않고 basis_note 의 규칙을 따릅니다.

### 12.4 표본 실행 `sample`(설계 원칙 10 의 파일럿 표준 옵션) [적용됨 — 4b]

**이름 구분**: 이 절의 「표본 실행」(도구의 `--sample` — 같은 명령을 원천의 일부에 끝까지 돌려 검사·소요를 보는 것)은 중단 규칙의 **「파일럿 CPT」**(config `stop_rule.pilot_tokens` — 작은 학습으로 효과를 보는 실험, 설계 P7.5)와 다릅니다. 이 문서에서 「파일럿」이라고만 쓰지 않고, 도구 쪽은 언제나 「표본 실행」이라 씁니다.

- **파라미터**(tool.toml `[parameters]`): `sample = { type = "object", required = false, nullable = true, one_of = [{ files = "int ≥ 1" }, { fraction = "float, 0 < p ≤ 1" }], doc = "표본 실행 — 원천 파일 중 일부만 읽음. null = 전체" }`. CLI 는 설계 §11 실행기 행의 `--sample files:<N>|fraction:<p>` 가 이 값으로 옮김. 값이 꼴 밖이면 `param_invalid`.
- **고르는 법(결정적)**: location 이 찾은 텍스트 원천 파일을 **NFC 상대경로의 sha256(UTF-8) 오름차순**으로 줄 세우고 앞에서 `N` 개(`fraction` 이면 `ceil(p × 전체 파일 수)` 개, 최소 1). — §2.3 초안의 「내용 sha256 순」을 바꿈: 내용 해시로 줄 세우려면 고르기 전에 원천 바이트를 전부 읽어야 해서 표본 실행의 목적(싸게 끝까지)에 어긋남. 경로 해시는 디렉터리·split 사이에 고르게 흩어지고 같은 원천이면 기계와 무관하게 같음.
- **모집단**: 첨부는 표본 파일의 레코드가 가리키는 색인 행만(색인 밖 디스크 파일 훑기는 하지 않음 — `attach_unindexed_files` = null), join·split 색인은 전부 읽되 짝짓기는 표본 레코드만, QA 의 지문 문서는 표본 파일 안의 것만. `kci_meta`(계약 판 8)의 메타 색인도 같음 — 짝 검사는 고른 PDF 만, measure `ingest.meta_join.rows_without_file` 만 고르기 전 목록과 대조(§13.4 ③ 상황별 결과 표).
- **같은 검사**: precheck·postcheck 전부 그대로(표본이 모집단). 예외 = 원천 선언값과의 비율 대조뿐(예: 배포분 = 선언의 90.0%). 판 7 의 ingest postcheck 에는 이런 대조가 **없으므로 예외 목록은 비어 있음** — 어댑터 회차가 선언값 대조를 더하면 그 이름을 여기 적고 표본에서는 알림으로만 냄. 나머지 검사는 표본 안에서 수지가 닫혀야 함(raw 의 「location 전수 등록」은 「고른 파일 전수 등록」 — postcheck 가 같은 고르기를 다시 해 대조).
- **새 measures**(both, null ⇔ `sample = null`): `ingest.sample` = `{mode: "files"|"fraction", value, files_located, bytes_located, files_sampled, bytes_sampled, byte_ratio}`, `ingest.extrapolated_full` = `{basis: "bytes_linear", wall_seconds, peak_rss_mb}`(표본의 시간·메모리를 `1 / byte_ratio` 배로 늘린 값 — 메모리는 늘리지 않고 표본 값 그대로가 기본, 레코드 수에 비례하는 자료 구조가 있는 단계만 늘림 — 어느 쪽인지 단계마다 measure 주석에 적음). **계약 판 10 에서 아래 「외삽 식」으로 고침**. 그리고 언제나 내는 `ingest.peak_rss_mb`(both — 전체 실행이 외삽값의 2배를 넘는지 spine 이 대조하는 짝; **판 12: 메모리 외삽이 없어 이 짝은 대조하지 않고 실측만 남음 — §17.2**). spine 은 도구 이름에 묶이지 않도록 **공용 이름 규약** `<도구>.extrapolated_full`·`<도구>.peak_rss_mb`·`<도구>.wall_seconds` 로 읽음(spine.md §4 R7). 「2배」는 설계 원칙 10(D2-0093)의 값이고 키 자리는 gates 계약(지금 gates.toml 없음 — 그때까지 spine 상수). 세 값 모두 `measures.json` 에만 있고 `files[]` 밖이라 content_id 에 들어가지 않음.
- **외삽 식(계약 판 11 — 이 줄이 정본, tool.toml `[measures]` 주석은 요약; D2-0255 ②)**: **계약 판 12(D2-0256 — §17.2): 메모리 외삽을 뺌 → `ingest.extrapolated_full` = `{basis, multiplier, fixed_seconds, wall_seconds}`(아래 「배율」·「시간」 줄이 정본으로 남고, 메모리 줄은 취소선 이력)**. ~~판 11 키: `{basis, multiplier, fixed_seconds, wall_seconds, rss_base_mb, rss_delta_mb, work_factor, peak_rss_mb}`.~~ 판 10 식(아래 이력)은 메모리를 **고수위**로 재서 기저가 앞 단계의 일시 몫까지 머금고, 표본에서 늘어난 몫이 고수위에 가려 작은 원천 셋의 전체 실측과 −40%·+62%·−38% 어긋남(qa peak 외삽 165.8·1,142.7·729.5 MB 대 전체 실측 277.6·704.2·1,180.2 MB — dolly·Nemotron 안전·oasst2 ㉠ 2026-10-29 `work/ingest-r2/de/fullcmp.py` 다시 돌림).
  - **배율 `multiplier`(~~시간·메모리 공용~~ 판 12: 시간만)** — raw = `1 / byte_ratio`(표본이어도 고른 파일 바이트 전부를 해시, `basis = "bytes_linear"`). text·qa = `(1 / byte_ratio) × q`: `rows_per_file` 이 없으면 `q = 1`(`"bytes_linear"`), 있으면 **행 길이 보정** `q = row_bytes_in_sampled_files / max(row_bytes_read, 1)`(`"bytes_rowbytes_linear"` — 자는 `ingest.sample` 의 두 키: parquet = 행 그룹 메타데이터 비압축 크기 `total_byte_size`(읽은 행 그룹은 전부, 일부만 읽은 행 그룹은 그 안에서 읽은 행 비율로 안분), jsonl = 줄 바이트 — **줄바꿈 포함**, 분모 = 파일 크기, 분자 = 앞 M 개의 비지 않은 줄까지(그 사이 빈 줄 포함)의 바이트 — 파일 줄이 M 보다 적으면 파일 크기), 그 둘을 못 재는 형식(JSON 배열 — square)은 레코드 비 `q = records_in_sampled_files / max(records_read, 1)`(`"bytes_records_linear"`). 보정을 넣은 까닭: 원천 앞쪽 행이 평균보다 짧거나 긴 원천이 있음 — YiSang STEM 의 표본 행 글자 수가 전체 평균의 약 절반(2.12배), Nemotron 안전 1.20배(㉠ `estimate10.py` 다시 돌림). 전체 글자 수는 다 읽기 전에는 모르므로 메타데이터·바이트로 잼.
  - **시간** `wall_seconds = fixed_seconds + (그 단계 시간 − fixed_seconds) × multiplier`. `fixed_seconds` = 표본 크기와 무관한 몫(지금은 언어 색인 짓기 §16.4 뿐 — 없으면 0; pbench `fixed_seconds` 와 같은 이름 — spine `pmodel show` 가 보임). **뜻의 한계(measure 주석에 적음)**: ① 단계 시간만 — precheck·기동·후검사는 빠짐 ② 청크 병렬 이득을 넣지 않은 **선형 추정**(표본의 청크가 워커보다 적으면 전체 실행이 더 빨리 끝날 수 있음 — 상한 쪽). 후검사·실행 전체는 **따로 냄**(§16.3 — run 상태 파일).
  - ~~**메모리 자** = 본 프로세스의 **지금 상주 메모리**(`/proc/self/statm` 둘째 칸 × 쪽 크기; 읽지 못하면 getrusage 고수위로 대신하고 `basis` 끝에 `+hw`). `rss_base_mb` = 늘어나는 자료 구조를 짓기 **직전** 지금 메모리 — qa = 청크 병합 직전 · text = 문서 id 집합을 짓기 직전(id 집합 없는 어댑터는 첫 청크 전) · raw = 첫 파일 해시 전. 언어 색인(§16.4)은 그 전에 지어 기저에 듦(표본 크기와 무관). `rss_delta_mb` = 그 구조를 다 지은 **직후** 지금 메모리 − 기저(≥ 0) — qa = 병합이 돌려준 기록 목록, text = 문서 id 집합, raw·id 집합 없는 text = 0. `work_factor` = qa 1.3(병합 뒤 샤드 쓰기·셈·출처 유도의 일시 몫 — 설계 범위 안의 값: 작은 원천 셋의 표본 기록을 메모리에 올린 레코드당 비용 8.3·10.0·18.0 KB ㉠ `memcost10.py` × 전체 기록 수 + 표본 기저(판 10 measures 의 rss_base_mb)로 셈하면 1.0 일 때 전체 실측 대비 −12%·−27%·−12%, 1.3 일 때 +2%·−9%·+7% — 같은 셋으로 정한 값이라 합격 기준에 보정에 쓰지 않은 원천(Aya)을 더함 §16.3), 그 밖 1.0. 값은 구현 상수 하나(사람 값 아님 — config 에 두지 않음); 바꾸면 이 줄과 measure 주석을 함께.~~(판 12 에서 뺌 — §17.2)
  - ~~**`peak_rss_mb`** = max(① 같은 실행 앞 단계의 외삽 peak(첫 단계면 0 — 고수위는 프로세스 수명 전체의 최대라 앞 단계가 크면 그 값이 남음), ② 이 단계의 표본 `ingest.peak_rss_mb`(외삽이 표본 실측보다 작을 수 없음), ③ `rss_base_mb + rss_delta_mb × multiplier × work_factor + 샤드 몫`). 샤드 몫은 text 만 = (본 프로세스 단계 끝 고수위 − id 집합 직후 고수위, ≥ 0) × min(multiplier, 10,000 / min(표본 문서 수, 10,000)) — 문서를 샤드 하나까지 모았다가 씀. 뜻 = `ingest.peak_rss_mb` 와 같은 **「한 프로세스 최대」**(프로세스 합이 아님).~~(판 12 에서 뺌 — 실측 `ingest.peak_rss_mb` 는 남음, §17.2)
  - ~~**알려진 한계**: 워커(청크) 메모리는 늘리지 않음 — 청크가 `HF_ROWS_PER_CHUNK` 행에 묶임. 파일 하나를 통째로 한 청크로 읽는 어댑터(oasst2·JSON 배열)는 표본이 작은 파일을 고르면 워커 몫이 과소일 수 있음 — 합격 기준(§16.3)이 그 경우(oasst2)를 잼.~~(판 12 에서 뺌)
  - **합격 기준**: §16.3(작은 원천 넷의 전체 실측 대비 ±30% — 판 12 부터 시간만).
  - ~~판 10 식~~(이력): 기저 = 첫 레코드 직전 고수위, `peak = 기저 + (표본 peak − 기저) × f`(raw f = 1, qa f = multiplier, text = id 몫 + 샤드 몫), 시간 배율에 행 길이 보정 없음. 판 9 식(raw 에 레코드 비까지 곱함 — FineWeb-2 raw 외삽 81,530 초 대 바이트 비로 약 59 초 ㉠ 회차 1 표본 measures)은 판 10 에서 고침.
- **캐시 키·정체성**: `sample` 은 파라미터라 params_hash → derivation_key·content_id 에 들어감(표본 산출물과 전체 산출물은 섞여 재사용되지 않음 — 설계 §2.3 규칙 9).
- **하류 차단**: 산출물 디렉터리의 `resolved_config` 본문(manifest 가 가리킴) params 에 `sample` 이 null 이 아니면 — ① spine 은 그 산출물의 승격 사건을 받지 않음, ② 소비 도구의 precheck 는 자기 실행이 표본 실행이 아닐 때 그 산출물을 입력으로 거부 — spine 공용 오류 **`input_is_sample`**(class `input`, exit 2, spine.md §4 R7; 소비 도구가 같은 이름을 씀), 회복 문구: 「입력 `<산출물 이름>` 은 표본 실행(`--sample`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. 원천 단계를 `--sample` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. 표본으로 끝까지 시험하려면 이 명령에도 같은 `--sample` 을 붙입니다」, ③ ingest 의 text·qa 단계는 같은 실행 안의 raw 표본을 parent 로 씀(같은 표본 실행 안이라 허용).
- **status 파일**: 표본 실행은 `<output_dir>/_runs/register/<원천>/status.sample.json` 에 씀 — `status.json`(「지금 쓰는 산출물」을 가리키는 파일)을 덮어쓰지 않음.
- **알려진 한계 — 큰 단일 파일**(→ 계약 판 9 §14.4 가 행 단위 표본 `rows_per_file` 로 답함 — 판 9 의 새 어댑터 다섯만, 판례 parquet 은 그 어댑터 다음 판): 파일 하나가 큰 원천(판례 parquet 등)은 `files:1` 도 전체에 가까워 **설계 원칙 10(작은 표본으로 같은 명령을 끝까지)을 채우지 못함**. 판 7 의 파일 단위 표본은 수지(census)를 파일 단위로 닫기 위한 것이라 파일 중간에서 끊지 않음. **대안을 4b 범위로 넘김**(4b 의 계약 단계가 정함): 후보 ① 행 단위 표본 `{rows_per_file: M}` — parquet 행 그룹·jsonl 줄 앞 M 개만 읽고 장부에 `records_sampled_out` 칸을 더해 수지를 닫음(파일 sha256 은 전량을 읽어야 하므로 표본 실행에서는 raw 행의 sha256 을 「표본 실행이라 계산 안 함」 표시와 함께 비우는 방식까지 함께 정해야 함) ② 원천별 합성 fixture 로 대신. 4b 전까지는 ②.

### 12.5 손실 장부의 ingest 몫 — 보존식 [적용됨 — 4b]

분석 C2 의 원천×단계 수지 장부(`budget_ledger`)는 prep·mix 가 생산자이고, ingest 는 **첫 고리**를 자기 measures 로 냅니다(장부 산출물을 쓰지 않음). types.toml 에 `[types.budget_ledger]` 를 **생산자 없는 placeholder** 로 둠(적용됨).

- 새 measure **`ingest.ledger`**(both — 산출물마다 자기 단계 몫):

  ```text
  {files_located, files_sampled_out, files_registered, files_excluded{<사유>: n}, files_read,
   records_read, records_excluded{<사유>: n}, records_emitted, records_without_output,
   units_emitted{documents: n, qa_records: n}}
  ```

  - `files_*`: 텍스트 원천 파일(첨부 제외). `files_sampled_out` = 표본 실행에서 고르지 않은 파일(전체 실행은 0). `files_excluded` = 등록했으나 레코드로 읽지 않은 파일(`junk_file` 하나 — 판 7), `files_read` = 레코드를 읽은 파일(raw `exclude_reason` 이 `response_stub`·`out_of_scope`·`register_only` 인 파일도 지금 셈법대로 레코드를 읽어 세므로 여기 듦).
  - `records_excluded` 의 사유(닫힌 목록 — 판 7): `parse_error`(읽지 못함 — exclude_reason 이 아니라 measure `records_parse_error` 의 칸), `response_stub`(raw 의 exclude_reason 이지만 법령·행정규칙은 파일 = 레코드라 레코드 칸에서 셈 — 지금 `record_document_closure` 의 셈법), `noncurrent_version`·`out_of_scope`·`register_only` — 하위·원천 전체가 파일 단위로 갈려도 **그 파일들의 레코드 수**를 이 칸에 셈(기존 `records_out_of_scope_excluded` 와 같은 셈법 — 법령의 `response_stub` 처리와 같음). `junk_file` 만 파일 칸(`files_excluded`)에 세고 레코드 칸에는 없음. 어댑터가 레코드 단위로 내지 않는 사유가 새로 생기면(위키문헌 판결 제목·증강 유형·접두 지시 필터 등) **그 어댑터 회차에 이 목록에 이름을 더함**.
  - `records_without_output` = 제외되지 않았는데 아무것도 내지 않은 레코드(지금 `qa_records_without_output` 의 뜻을 문서 쪽까지 넓힘).
  - **`records_emitted`(계약 판 10 에서 뜻 하나로)** = **그 산출물에 단위를 하나 이상 쓴 레코드 수** — text = 문서를 낸 레코드, qa = **문서 또는 QA 기록을 낸 레코드**(같은 실행이 낸 단위 기준 — p115·형사·행정 CSV·019 XML 처럼 문서만 내는 레코드도 qa 장부에서 낸 것으로 셈; `ingest.qa_record_closure`·`qa_records_without_output` 의 지금 셈과 같고 출력 바이트를 바꾸지 않아 이쪽으로 정함, D2-0253 ①), raw = 제외 칸 밖 레코드 전부(raw 의 단위는 파일 행이고 레코드는 그 행에 실려 다음 단계로 넘어감 — `units_emitted = {}`). 그래서 지문이 없는 QA 원천(aya 등)의 text 장부는 `records_emitted = 0` 이고 나머지는 `records_without_output`(회차 1 표본에서 문서 0 인 text 장부가 「냄 3,750」으로 보이던 것을 고침 — 판 9 까지는 아래 4b 셈의 예외로 qa 단계 셈을 빌렸음). 보존식 ②는 그대로.
  - 레코드 칸 사유 `register_only_language`(계약 판 10, §15.2) — 언어 허용 목록 밖이라 등록만 한 레코드. **`records_excluded` 는 닫힌 목록의 키를 모든 어댑터·모든 산출물 장부에 다 둠**(해당 없으면 0): 이 키는 raw 장부에서 언제나 0(언어를 보지 않음), `languages_allowed = null` 인 실행은 text·qa 도 0(measure `ingest.records_language_register_only` 는 null — ③ 대조는 null 을 0 으로 봄) (D2-0253 ②).
- 새 postcheck **`ingest.ledger_closure`**(both): ① `files_located = files_sampled_out + files_registered`, `files_registered = Σ files_excluded + files_read`, ② `records_read = Σ records_excluded + records_emitted + records_without_output`, ③ 각 칸 = 같은 산출물의 기존 measure — `files_registered = input_files`(지금 값 = 찾은(표본이면 고른) 텍스트 원천 파일 전부, 잡파일 포함 — measure 주석 「읽은 원천 파일 수」는 4b 에서 이 뜻으로 고침), `files_excluded.junk_file` = raw 행 중 텍스트 원천 파일 행(`origin.subtype = "record"` — 첨부 행은 색인의 kind 값·`attach`·`unindexed`)의 `exclude_reason = junk_file` 수(전체 수 `raw_exclude_reason_counts` 는 첨부를 포함하므로 그대로 대조하지 않음), 레코드 칸은 (`records_read`·`records_parse_error`·`records_history_excluded`·`records_out_of_scope_excluded`·새 `records_register_only_excluded`, 스텁 = `origin.subtype = "record"` 인 raw 행의 `response_stub` 수 — `record_document_closure` 셈법)와 같음, ④ `units_emitted` = 실제로 쓴 문서·QA 기록 수. 기존 `ingest.record_document_closure`·`ingest.qa_record_closure` 는 그대로 둠(어댑터별 단위 대응을 보는 다른 검사).
- **4b 구현이 정한 셈(D2-0113 ⑥ — 위 문안이 산출물마다의 몫을 적지 않은 곳)**: `units_emitted` 는 **그 산출물이 쓴 단위만** 키로 둠 — raw `{}`(쓰는 단위 없음), text `{documents: n}`, qa `{qa_records: n}`; 쓰지 않은 단위를 0 으로 채우지 않음. raw 장부의 `records_emitted` 는 ②의 나머지(`records_read − Σ records_excluded − records_without_output`). ~~QA 어댑터의 text 장부는 레코드 칸을 qa 단계 규칙(같은 레코드에서 QA 를 내는 셈)으로 채움.~~(계약 판 10 에서 없앰 — 위 `records_emitted`) 잡파일의 레코드는 `records_read` 에 남기고 `records_without_output` 으로 셈. 원천 전체 `register_only` 는 스텁·파싱보다 먼저(읽지 않음), 하위 `register_only_subsets` 는 파싱 뒤에 가름. 잡파일 레코드를 `records_without_output` 으로 세는 것은 text·qa 장부이고, raw 장부의 `records_without_output` 은 언제나 0(raw 는 「다음 단계로 넘긴 레코드」를 `records_emitted` 로 셈 — tool.toml `[measures]` 주석). ③의 `input_files` 는 위 뜻(찾은 — 표본이면 고른 — 텍스트 원천 파일 전부, 잡파일 포함)이고 tool.toml measure 주석도 그 뜻으로 고침.
- 분석 C2 의 `raw = Σ excluded_by_{rights, role, quality, pii, dedup, blocklist} + eligible` 에서 ingest 몫은 `raw → 등록(registered)` 과 등록 안 제외(`register_only` 등)까지이고, `rights`(행위 거부로 실행 자체가 없음)는 spine 이 run 단위로 셈 — prep·mix 계약이 이 measure 를 장부의 첫 행으로 읽음.

### 12.6 원천 바이트를 캐시 키에 — inventory digest·재사용 직전 대조·split 색인 [적용됨 — 4b]

D2-0075 ③(원천 바이트가 derivation_key 에 없어 원천이 바뀌어도 옛 산출물을 재사용)의 계약 쪽 판정과 고침입니다.

- **정체성과 캐시 키의 경계**: 정체성(content_id)은 이미 원천 바이트를 품습니다(raw_files 행의 path·size·sha256 이 산출물 파일 안에 있음). 빠진 것은 **raw 의 캐시 키**(derivation_key)뿐이고, text·qa 는 parent raw 의 content_id 가 키에 들어가므로 따라옵니다.
- **raw 키에 넣는 것** = `source_inventory` = `{digest, files, bytes, sidecars[{path, sha256}]}` — `digest` = location(표본이면 고른 뒤)의 텍스트 원천 파일을 NFC 상대경로 순으로 `"<path>\t<size>\n"` 이어 쓴 UTF-8 의 sha256. **원천 바이트의 sha256 은 키에 넣지 않음**(키를 셈하려고 원천 전량을 읽으면 캐시가 뜻이 없음 — 100 GB 급 원천). `sidecars` = 정체성 입력이 되는 작은 보조 파일(join 색인·첨부 색인·`_intake/members.tsv`)의 전량 sha256.
- **spine 경계**: derivation_key 함수에 인자를 새로 두지 않고 **resolved_config 본문의 새 선택 키 `source_inventory`** 로 경유(spine.md §2 「본문 digest 경유」 — `parents_in_run` 선례). spine 은 키 이름·꼴만 알고 값은 도구가 셈(spine.md §4 R8). 그래서 원천 목록이 바뀌면 raw 의 resolved_config 본문 → derivation_key·content_id 가 바뀜.
- **재사용 직전 대조**(ingest, 캐시 적중 때마다): 재사용할 raw 산출물의 모든 행을 디스크와 stat 로 대조 — 경로가 있고 크기가 같음(전수, 바이트는 읽지 않음). 하나라도 다르면 재사용하지 않고 새로 만듦(오류 아님 — 완료 줄 이유 「원천이 바뀜(파일 n개 — 크기·목록)」). sidecars 는 다시 해시해 대조(작은 파일).
- **남는 틈(알려진 한계)**: 크기가 같은 제자리 수정은 캐시 적중에서 잡히지 않음. **외부 공개 13종**(`corpus/{replay,instruct,safety}/` 의 hf 원천)은 읽기 전용 하드링크(반입 잠금, D2-0105 ② — 실측 ㉠ 2026-10-19, 원천마다 앞 200 파일 이내: fineweb-2·stack-edu·SQuARe·Magpie 본문 `-r--r--r--`·링크 2~3)라 생기기 어렵지만, **AI Hub 원천**(`corpus/aihub/`·`corpus/policecorpus/`·`corpus/replay/` 의 AI Hub 디렉터리, 실측 ㉠ 같은 방식: `-rw-rw-r--`·링크 1)은 잠겨 있지 않았음 → 사람 결정 **D2-0112 ②** 로 2026-10-19 잠금(데이터셋 디렉터리 20 · 파일 1,362,992 전부 `chmod a-w`, 크기·mtime·inode 전수 불변 — `scripts/research/2026-10-19_aihub_lock/lock.py`, 기록 `work/research/2026-10-19_aihub_lock/{before,after}.tsv`). 법령·판례·행정규칙(`corpus/lawcorpus/` 의 비 AI Hub 원천)은 이 잠금 밖. 잠금은 실수를 막을 뿐 권한을 되돌리면 틈이 다시 열리므로, 어느 쪽이든 `postcheck --artifact`(raw 행의 sha256 을 바이트에서 다시 셈 — `ingest.sha256_from_bytes`)가 잡음 — 운영 문서에 「원천을 손댔으면 postcheck 를 돌림」으로 적음(4b, ux).
- **split 색인 `split_index`**(sources.toml 원천 항목 키, §12.3 표): `{path = "<원천 디렉터리>/_intake/members.tsv", sha256 = "<64 hex>", key_column = "path", split_column = "split", subset_column = "subset"|"member"|null, split_map = {<원천 값> = "train"|"val"|"test"|"none"}}`. `sha256` 을 원천 항목에 **고정**하고 precheck 가 대조(다르면 새 오류 **`split_index_changed`**, class `data`, exit 2 — 회복 문구: 「원천 디렉터리의 `_intake/members.tsv`(반입 때 만든 파일 목록 — 파일마다 split 을 적은 표)가 sources.toml 의 `split_index.sha256` 과 다릅니다. 반입을 다시 했다면 반입 기록 문서(`docs/data/corpus-intake-*.md`)에 적힌 새 해시와 `sha256sum <그 파일>` 결과가 같은지 보고 sources.toml 의 값을 그 해시로 고칩니다. 반입을 다시 하지 않았는데 다르면 누가 파일을 고친 것이니 고치지 말고 관리자에게 알립니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다」). 경로·해시가 파라미터라 정체성에 들어감. `split_map` 밖의 원천 값은 precheck 거부(`input_schema_mismatch`). 실측 ㉠(2026-10-18, 24 개 `members.tsv`): 열 꼴 두 가지 — 외부 공개 13 개 `path·raw_path·size·sha256·raw_sha256·subset·split·transform·note`, AI Hub 11 개 `path·zip·member·size·crc32·split·kind·note`; `split` 값은 `train`·`valid`·`validation`·`test`·`test_ood`·`-`·`Training`·`Validation`·`Sublabel`·`Other` 가 섞임 → `split_map` 을 원천마다 둠(`test_ood` 처럼 뜻이 모호한 값의 대응은 그 원천의 회차가 정함).
- tool.toml 의 예약 파라미터 `split_restore = zip_crc_manifest`(115 의 zip CRC 대조, T-15)는 다른 일이라 그대로 예약.

### 12.7 권리 행위 3개 — `serve_passage`·`cross_border_process`·`release_weights` [적용됨 — 4b]

사람 결정 D2-0102 ⑧(지문 제시·국외 처리·가중치 공개를 행위 목록에 더하고 PoC 범위에서 기본 deny). 4a 에서는 문안만 정하고 적용은 4b — 행위 3개 추가는 spine 변경 + manifest 규칙 판 올림이라 4b(설계 범위 결정 **D2-0111**, D2-0109 ⑤ 의 「4a 몫」을 정정). `RIGHT_ACTIONS` 와 sources.toml `actions` 는 같아야 해서(spine 대조) 선언만 먼저 바꿀 수 없음.

| 영문 키 | 뜻 | 기본 | 읽는 도구(계약을 지을 때) |
|---|---|---|---|
| `serve_passage` | 시연·서비스 응답에 **원천 지문 구절을 그대로 보여 줌**(근거 인용 표시 포함). `serve_output`(모델 출력을 내보냄)과 다름 | deny | rag·serve |
| `cross_border_process` | 원천 또는 그 파생물을 **국외에 있는 기계·서비스에서 처리**(원격 실행기 대상의 위치) | deny | spine 실행기(ssh 대상 선언에 위치), train |
| `release_weights` | 그 원천으로 학습한 **가중치를 공개·반출** | deny | train·serve 의 반출 단계 |

- **원천별 값 — 사람 결정 D2-0112 ①**(2026-10-19, Q2-081 추천 수용): `serve_passage` = **`poc_only` 는 `law`·`precedent`·`admrul` 셋**, AI Hub·외부 원천은 deny(약관 확인 전); `cross_border_process`·`release_weights` 는 **모든 원천 deny**. 4b 가 `RIGHT_ACTIONS` 와 함께 sources.toml 세 행의 `actions` 에 `serve_passage = "poc_only"` 를 넣음(나머지 행은 「적히지 않은 행위 = deny」라 고치지 않음).
- 이름 고른 이유: 뜻이 「동사_목적어」 꼴인 기존 키(`rag_index`·`serve_output`)와 맞춤. §11.6 초안의 `process_abroad`·`publish_weights` 는 `distribute`(재배포)와 「공개」가 겹쳐 읽혀서 `release_` 로, 국외는 처리 위치를 말하므로 `cross_border_` 로 함.
- **함께 바꾸는 곳(4b 같은 커밋)**: spine `pmodel_core.manifest.RIGHT_ACTIONS` 7 → 10(위 순서로 끝에 붙임) · `recipes/police/sources.toml` 머리 `actions`(같아야 함 — `config.py` 대조) · tool.toml `[parameters] rights.keys` · ingest 사본 넷(`params.py` 의 `Rights`·`cli.py`·`_vendor/manifest.py`·`errors.py` 의 `rights_unknown_action` 회복 문구) · tool.toml `[errors] rights_unknown_action` 회복 문구의 목록 · 설계 §7 「권리 레지스트리」 행 · spine.md §2 manifest 검사 줄. **원천 행은 고치지 않음**(적히지 않은 행위 = deny).
- **third_party_excerpt 표지 구성요소의 취급**: ingest 는 표지만 냄(§12.1). 표지가 붙은 구성요소(045 참조문·017 뉴스 지문 등)의 `serve_passage`·`rag_index` : 사람 결정 **D2-0112 ①** — `serve_passage` 는 원천 값과 무관하게 **deny**(제3자 저작물을 AI Hub 약관이 재제공까지 허락하는지 확인되지 않음), `rag_index` 는 **원천 값을 따름**(AI Hub `poc_only` — D2-0082 ③, 045 참조문 약관 — D2-0097). 판정은 하류(rag·serve 계약)가 표지를 읽어 함.
- **기존 manifest 처리**: ① manifest 규칙 판을 올림(6 → 7 — rights 에 쓰는 키 집합이 바뀜, 「규칙 판 2: rights 행위 7개」 선례). ② 그래서 옛 manifest(규칙 판 6, 키 7개)는 판 7 spine 의 `validate_manifest` 가 **「규칙 판이 다름 — 현재 규칙으로 판정하지 않음, 다시 만들거나 은퇴」로 따로 보고**(spine.md §2 「규칙 판 판별」 — 지금 규칙)하고 rights 를 판정하지 않음 — 그래서 STALE(권리 변경) 판정이 생길 자리가 없음. ③ 판 6 산출물은 판 7 전량 재생성으로 은퇴(§12 머리). ④ STALE 의 정의는 설계 §7 한 곳(「sources.toml 이 바뀌면 하류에 STALE」)이 정본이고 이 절은 바꾸지 않음 — `actions` 머리 목록이 바뀌는 것도 sources.toml 변경이지만 판 7 재생성이 같은 회차라 STALE 이 붙을 옛 하류가 남지 않음.
- params 해시: `Rights` 의 기본값(deny)까지 해시에 들어가 필드가 늘면 모든 ingest 산출물의 params_hash 가 바뀜 — 판 7 전량 재생성과 같은 회차라 추가 비용 없음.

### 12.8 그 밖의 공통 안건 — 판정 [적용됨 — 4b, 항목마다 회차 표기]

① **id 필드 경로 문법**: 경로 문법을 두지 않고 **평탄한 키 이름만**. 어댑터는 원천의 중첩 필드를 `metadata.src` 에 잎 이름으로 펴고, 잎 이름이 겹치면 `<바로 위 부모>.<잎>`(지금 QA 의 규칙을 문서 쪽에도). 배열은 펴지 않음 — 기록·문서 단위가 배열 원소이면 그 원소의 필드가 잎. 그래서 `id_fields`·`qa_id_fields` 의 `field` = `metadata.src` 의 키 이름이고 `[]` 를 쓰지 않음(spine 로드 검사: `[`·`]` 가 있으면 거부, 점은 겹침 꼴로만 — **레시피 run 이 그 원천을 쓸 때만 검사**, 위 `review` 와 같음). 어댑터가 채우는 하위 이름은 `metadata.subset` 이고 `metadata.src.subset` 같은 의사 필드를 두지 않음(sources.toml 029 행의 `field = "subset"` 은 그 회차에 `metadata.subset` 대조로 바꿈 — 검사 `metadata.source_identity` 가 doc_kind·subset 을 함께 봄). 점·배열 경로를 쓴 지금의 sources.toml 행(`FileInfo.filename`·`question.tag`·`info.kdc`·`data[].instruct_id`·`instructions[].data[].instruction_id` 등 — §11.6 항목 4 「id 필드 경로 문법」 목록)은 **그 원천의 어댑터 회차 계약 단계에서 어댑터 규칙보다 먼저** 펴진 이름으로 고침(분석 C3 ⓕ 「어댑터보다 id_fields 를 먼저」). [적용됨 — 4b, spine R5 검사]

② **원천 ID 가 없는 원천의 키**: `src_item_id` = `<raw 행 path 에서 원천 공통 접두(location 의 첫 와일드카드 앞 디렉터리)를 뗀 나머지>:<그 파일 안 원천 순서, 1부터>`(jsonl·parquet = 행 번호, JSON 배열 = 원소 번호). 문서 id 도 같은 몸통. 원천 id 가 있으나 유일하지 않으면(Nemotron `id` 42,393 중 35,948 고유 — ㉡ 장부 D2-0107, 다시 재지 않음) 지금의 겹침 접미사 규칙(`:2`…, 원천 순서)을 쓰고 `group_id` = 원천 id(같은 질문의 변형이 학습/평가의 같은 쪽). 대상 6종(dolly·aya·smoltalk2·YiSang 2·Magpie·SQuARe)의 확인은 4d. [4d 적용]

③ **「언제나 등록만」 장치**:
- **원천 전체**(config 값): `enabled_by` 가 가리키는 값의 뜻 — `true` = 실행, **`"register_only"` = 실행하되 spine 이 도구 파라미터 `register_only = true` 를 넣음**, **그 밖의 모든 값**(`false`·없음·`partial`·`sample` 등) = 건너뜀(지금 `recipe.yaml` 머리 규칙 「그 밖의 값은 실행하지 않음」 그대로 — 실행하는 값이 `register_only` 하나 늘 뿐)(레시피가 `params_from_config` 로 직접 주지 않음 — spine 이 넣는 몫, 도구 `[parameters]` 에 `register_only` 가 없으면 레시피 로드 오류). ingest 는 `register_only = true` 면 모든 원천 파일을 raw_files 에 등록하고(`exclude_reason = register_only`) text·qa 는 **빈 산출물**(`produces_*` 의 정적 역할 집합을 지킴 — p114 의 「전부 범위 밖」과 같은 처리). `--source <키>` 직접 지정도 이 값을 넘지 않음(직접 지정도 `false` 를 넘지 않고(spine.md R6, D2-0336 — 옛 「경고하고 실행」은 폐기), `register_only` 를 전량 등록으로 올리지 않음). 대상 = config 가 이미 적은 값: `aihub_rlhf`·`hf_stack_edu`·`hf_yisang_hq`. config 값 모양은 그대로라 사람 확인이 필요 없음 — §11.6 의 이전 추천(켜기 키를 불리언으로 두고 별도 키)을 바꿈: 그 길은 config 모양을 바꿔야 했음.
- **config 의 다른 값 `sample` 과의 이름 겹침**: `sources.use.rag_briefing`·`council_minutes` 의 값 `sample` 은 「CPT 에 일부만 넣음」(config 주석 「표본만(절반 가정)」·「품질 필터 후 소량」, `docs/data/training-volume.md` 의 T2 비율 0.50 — 장부에 개별 결정 없음, 초기 계획 값)이라 **켜기 값이 아니라 prep·mix 의 선별 값**이고, 이 두 키를 `enabled_by` 로 쓰는 run 도 없음(같은 재료는 `aihub_121_corpus`·`rag_qa` 로 등록 — config `rag_qa` 주석). 그래서 위 정의는 그 값을 「건너뜀」으로 읽고 다루지 않음. 표본 실행 `--sample`·파라미터 `sample` 과 이름이 겹쳐 운영자가 헷갈리므로 **값 이름을 `cpt_subsample` 로 바꿈**(뜻은 그대로 — 사람 결정 D2-0112 ④) — 4b 에서 config 주석·`training-volume.md` 표기와 함께. 뒤에 이 키에 run 을 붙일 때는 `enabled_by` 를 이 키가 아니라 별도 켜기 키로 둠(선별 값이 실행 여부를 겸하지 않게).
- **하위**(원천 사실): sources.toml 새 키 `register_only_subsets` → 파라미터. 그 하위의 레코드는 `qa.out_of_scope`(config) 값과 **무관하게** 등록만(`exclude_reason = register_only`). 대상 = smoltalk2 하위 4개(지금 `out_of_scope_subsets` 에 있는 금지 모델 유래 하위 — `lang_5` D2-0103 ③·`everyday` D2-0108 ①·`systemchats`·`table_gpt` D2-0110, 4d 에서 옮김)·119 `harmful_draft`(대체된 초안 — 4c, [해석]). `out_of_scope_subsets` 는 「과제 범위 밖 — 사람이 include 로 바꿀 수 있음」으로 뜻을 좁혀 남김.
- **rlhf 의 (가)/(나)**: (나)의 변형으로 정함 — 어댑터 `rlhf` 는 `produces_qa` 에 남고(켜기 값이 `true` 가 되면 QA 기록을 낼 수 있게), 지금 값 `register_only` 에서는 빈 qa 산출물. 하류가 쓸 기록이 없다는 (가)의 장점과 정적 역할 집합을 함께 지킴.
- 새 measure `ingest.records_register_only_excluded`(both, null ⇔ `register_only = false` 이고 `register_only_subsets = []`). [적용됨 — 4b]

④ **`[adapters]`·`produces_*`·`[parameters]`·`params.ADAPTERS` 를 넣는 규칙**: 회차마다 **그 회차가 구현하는 어댑터만** 네 곳에 한 커밋으로(구현 전 `reserved` 에 앞서 넣지 않음 — D2-0079 ①). 이름은 그 회차의 계약 단계가 §4.6 표와 함께 확정. tool.toml `[adapters]` 머리 주석의 「미구현 어댑터 20」은 4b 에서 그 회차 끝 숫자로 고침(D2-0107 — 지금 숫자는 26). 회차 배정은 §12.10.

⑤ **알려진 결함 셋(D2-0075)의 계약 쪽 판정** — 시험이 맞고 제품이 틀림, 고침은 4b(시험 3건이 초록으로):
- ① dialect (c) 「표 바로 뒤에 붙은 줄」의 「다른 블록 시작」 중 HTML = **CommonMark HTML 블록 시작 조건 1~6 만**(조건 7 — 임의 태그 한 줄 — 은 블록 시작이 아님). 그래서 `<` 로 시작하는 보통 줄은 표 뒤에 붙은 줄로 봄. §11.7.1 의 「HTML」을 이 뜻으로 읽음 [적용됨 — 문안]. 대상 시험 `test_ingest_regen6_qa_te.py::test_dialect_c_glued_line_contract`(2건).
- ② 완료 줄의 이유는 **precheck 시점의 조회 결과**(그 실행이 색인을 고쳐 쓰기 전) — `_index` 를 지운 뒤 재사용이면 완료 줄의 모든 역할 이유가 `keyindex.FOUND_SCAN`(「산출물 목록을 훑어 찾음 — 색인을 다시 적음(정상)」)이어야 함 [적용됨 — 문안]. 대상 시험 `test_ingest_regen6_te.py::test_completion_line_and_cached_cycle`.
- ③ 원천 바이트가 키에 없음 → §12.6.
- (함께) ④ `embedded_contexts_without_items` 를 postcheck 가 다시 세지 않음 → 새 postcheck **`ingest.embedded_context_recheck`**(text): `qa_offset_recheck` 가 원천을 다시 읽는 같은 걸음에서 지문 단위·문항 없는 지문 수를 다시 셈. ⑤ spine 이 공백만 든 `origin_model` 을 통과시킴 → spine 로드 검사가 앞뒤 공백을 뗀 뒤 비었는지 봄(spine.md §4 R3 보강). ⑥ commit 단계의 `parents_in_run = {}` 거부가 `internal_error` 로 나옴 → **그 이름이 맞음**(도구 결함 — 사용자 회복 행동이 없음); §2.5 표에 적음 [적용됨 — 문안].

⑥ **`origin_model` 의 꼴**: 원천 항목 값 하나(지금)를 기본으로 두고, 원천에 레코드 단위 생성 모델 필드가 있으면 그 어댑터 표가 필드를 적고 기록에 그 값을 실음(예: smoltalk2 하위별 모델). 레코드 값이 있으면 그것이 앞섬. [어댑터 회차]

⑦ **원문 날짜 `as_of`**: 공통 필드로 두지 않음. 원천의 날짜 필드는 `metadata.src` 에 원래 이름으로(045 `reference_date` 처럼 환산이 필요하면 어댑터 표가 환산 규칙을 적음). 시점 유효성 판정이 필요하면 prep·pbench 계약이 그 필드를 고름. [적용됨 — 판정]

⑧ **`out_of_scope_mode = include`**: 판 7 에서도 구현하지 않음(config 값이 `register_only` 이고 소비자가 없음). 사람이 `include` 를 고르면 그때의 회차에서. [유지]

⑨ **원천 단위와 레코드 단위 `origin_method` 가 둘 다 있을 때**: 레코드 단위가 앞섬(121 말뭉치 원본 `human`·typeA `llm_assisted`·typeB `machine_noise`, Nemotron 거절 증강). 원천 항목 값은 「레코드 값이 없을 때의 기본」. [4c·4d 어댑터 회차]

⑩ **판 7 밖 — 다른 계약으로 넘김**(config·sources.toml 주석의 「계약 판 7 에서 정함」 중 ingest 몫이 아닌 것 — D2-0086 ⑤ 의 「예외 키 두 개의 꼴 통일」 포함): `qa.llm_generated_policy` 와 예외 키(`qa.trustbench_exception`·`qa.tech_multisession_exception`)가 어긋날 때의 규칙과 예외 키 정리, 금지 모델 이름 목록(`prohibited_models`)과 `origin_model` 의 대조 방식 → **prep·pbench 계약**(ingest 는 `origin_method`·`origin_model`·`review` 를 기록만). `llm_prohibited` 의 채우기는 원천 항목 값(사람·조율자 결정으로 적음)만이고, 짝 규칙은 `origin_model` = `llm_permitted` 에 필수, `llm_prohibited` 에 **선택**(밝혀진 모델 이름 — 적으면 기록에 실음), 그 밖에는 없음 [적용됨 — 4b: spine R3·R5, types.toml `qa_record.required_fields`·tool.toml `[parameters] origin_model`·`params.py` 검사를 같은 커밋에서 — §12.1 검사·§12.9]. YiSang-HQ 는 이 값으로 바꿈(사람 결정 D2-0112 ③, 4d — §12.3). 분석 채택 항목 중 ingest 밖: 공공누리(KOGL) 출처표시 전파(C5 ⓓ) → serve·release 계약, 학습 장소 설정(`compute.main_training_site` 류)과 `cross_border_process` 대조(C5 ⓐ) → spine 실행기·train 계약, 어댑터보다 id_fields 먼저(C3 ⓕ) → 위 ① 에 반영.

### 12.9 diff 모양 — 선언 파일별 [적용됨 — 4b]

| 파일 | 바뀌는 것 |
|---|---|
| `tools/ingest/tool.toml` | `contract_version = 7` · `[[produces]]` text·qa 에 `provenance_rule = "record_origin"`, text postcheck += `ingest.provenance_derivation`·`ingest.ledger_closure`·`ingest.embedded_context_recheck`, qa postcheck += `ingest.provenance_derivation`·`ingest.ledger_closure`·`ingest.origin_parts_rule`, raw postcheck += `ingest.ledger_closure` · `[parameters]` += `sample`·`register_only`(bool, 기본 false — spine 만 넣음)·`register_only_subsets`·`review`·`origin_parts`·`third_party_excerpt`·`split_index`(4d 에 `reference_text` = `include`\|`exclude_until_rights_confirmed` — 045 만, config `qa.knowledge_dialog_reference_text` 를 `params_from_config` 로, 어휘 밖이면 precheck 거부, `exclude_until_rights_confirmed` 면 `refs[].text` 를 싣지 않고 개수만 census), `origin_method`·`origin_model` 을 text 어댑터에도(§12.2), `origin_model` doc 의 짝 규칙(`llm_prohibited` 선택), `rights.keys` 10개, `origin_method.enum` 6개 · `[precheck]` 새 항목: `split_index` 의 sha256 대조(`split_index_changed`)·`split_map` 밖 값 거부, 첨부 색인 `kind = "record"` 거부(`input_schema_mismatch`), `sample` 꼴, `register_only` 를 레시피가 직접 주면 거부 · `[measures]` += `ingest.ledger`·`ingest.sample`·`ingest.extrapolated_full`·`ingest.peak_rss_mb`·`ingest.records_register_only_excluded`·`ingest.qa_by_origin`·`ingest.qa_dialogue_messages`·`ingest.qa_messages_by_role`·`ingest.qa_role_unmapped`(뜻은 §12.1 끝·§12.4·§12.5, `meaning.py` 사본의 근거) · `[errors]` += `split_index_changed`, `rights_unknown_action` 회복 문구의 행위 목록 10개 · `[adapters]` 는 4b 의 어댑터만(§12.10) |
| `packages/pmodel-core/src/pmodel_core/spec/types.toml` | §12.1 의 record·enums·kind_shape·checks(`qa_record.required_fields` 의 `origin_model` 짝 규칙 포함), text_jsonl 선택 키 셋(`origin_method`·`origin_model`·`third_party_document`)과 `metadata.origin_if_present`, raw_files enums 의 `register_only` |
| `packages/pmodel-core/src/pmodel_core/manifest.py`(spine) | `RIGHT_ACTIONS` 10개, `PROVENANCE_CLASSES` 9개, `MANIFEST_RULES_VERSION = 7`, 표본 산출물 판정 `is_sample_artifact(manifest, artifact_dir)`(인자 둘 — 파라미터는 manifest 가 아니라 산출물 디렉터리의 resolved_config 본문에 있음, D2-0113; stdlib 만 — 도구 사본이 같이 씀)와 공용 오류 이름 `input_is_sample`, resolved_config 본문 선택 키 `source_inventory` 의 꼴 검사(`{digest: sha256:hex, files: int, bytes: int, sidecars: [{path, sha256}]}`) |
| `packages/pmodel-core/src/pmodel_core/spec.py`(spine) | `load_tool` 이 `[[produces]] provenance_rule`(`static` \| `record_origin`)을 받음 — 모르는 값 거부 |
| `packages/pmodel-core/src/pmodel_core/config.py`(spine) | `SOURCE_PASSTHROUGH` += 5키(§12.3), 새 키의 로드 검사(spine.md §4 R5), `enabled_by` 의 `register_only` 값(§12.8 ③), id 필드 이름 검사(§12.8 ①), `origin_model` 공백·`llm_prohibited` 짝 검사, 표본 산출물의 승격 사건 거부 |
| `recipes/police/sources.toml` | 머리 `actions` 10개 · `law`·`precedent`·`admrul` 행 `actions` 에 `serve_passage = "poc_only"`(D2-0112 ①) · 4b 원천 행의 `review`·`third_party_excerpt`·`split_index`(그 회차 원천만) |
| `recipes/police/config.yaml` | `sources.use` 머리의 「켜고 끄기만」을 「실행 값 `true`·`register_only`, 그 밖의 값은 실행하지 않음(`rag_briefing`·`council_minutes` 의 `sample` 은 prep·mix 의 CPT 일부 포함 값)」으로 고치고, 그 `sample` 을 `cpt_subsample` 로 개명(D2-0112 ④, §12.8 ③ — `training-volume.md` 표기도), 값 설명에 `register_only` 의 뜻(「원천 파일만 등록, 문서·기록 없음」 — 이미 외부 13종 머리에 있는 문장을 머리로 올림)과 「적용: ingest 계약 판 7」 · `aihub_rlhf`·외부 13종 머리·`qa.*` 주석에서 「§11.6 항목 4」·「계약 판 7 에서 정함」을 가리키는 곳을 §12 의 해당 절로(그 회차의 원천만) |
| `docs/design/architecture.md` | §6.6 `enabled_by` 정의(실행 값 둘 + 그 밖 = 건너뜀), §7 권리 레지스트리 행(행위 10개), §2.3 규칙 9 의 「ingest 는 계약 판 7 안건」 → 「계약 판 7(ingest.md §12.4)」 — 4b 적용 때 「(4b 적용)」 표기를 뗌 |
| `tools/ingest/src`(tool-builder) | 위 전부의 구현, `params.py`·`cli.py`·`_vendor/manifest.py` 사본, `meaning.py`·`errors.py` 사본, `qa.py` `KIND_SHAPE`, 결함 셋, `meaning.py:143` 의 `qa_span_relocate_failed` 설명을 tool.toml `[measures]` 주석과 맞춤, `work/ingest/regen6/rss_sampler.py` 를 `scripts/research/2026-10-16_ingest_regen6/` 로 옮김(§11.6 항목 4 「코드 문구 동기화」) |
| `packages/pmodel-testing`(test-engineer) | qa 오라클의 record 파싱(새 키), 혼합·대화 fixture 5종(§12.1), 표본 실행 재현성(같은 표본 두 번 = 같은 content_id, 표본 ≠ 전체 derivation_key), 표본 산출물 소비 거부 음성 대조, 권리 10개 대조 |

### 12.10 4b~4d 에 남는 것 — 회차별 한곳 목록

어댑터별 규칙의 본문은 §11.6 항목 4 에 그대로 있고(그 회차가 §4.6 표로 올림), 여기는 **어느 회차가 무엇을 하는지**만 모읍니다. 순서는 HANDOFF 4b~4d 를 따름.

| 회차 | 공통(선언·spine) | 어댑터(이름은 후보 — 그 회차가 확정) | 렌더·규칙 |
|---|---|---|---|
| **4b** | §12.1~§12.9 의 적용·구현(첫 단계) — **예외**: §12.8 ② 원천 ID 없는 키(4d), ⑥ 레코드 단위 `origin_model`(그 어댑터 회차), ⑨ 레코드 단위 `origin_method`(4c·4d), §12.3 원천별 첫 값(그 원천의 회차 — 4b 는 신뢰성·017 만). 결함 셋(§12.8 ⑤), **NFD 판정을 「초성+중성 연쇄」로**(ingest 의 NFD 측정 전체 — 판 6 재생성 전에 측정 규칙을 바꿔야 재생성 값이 새 규칙으로 나옴; §11.6 항목 4 의 119 항목에서 옮김), 판 6 전량 재생성, 「과잉거절률」 표기 정리(D2-0086 ⑤ — `docs/guides/사용자시나리오.md` 의 「신뢰성 벤치(과잉거절률 포함)」 줄·설계 §10 「안전」 줄: 신뢰성 벤치의 「회피형 거절률(ans3 선택률)」과 경찰 과잉 거절셋의 「과잉 거절률」을 가름; `trustbench` 가 4b 라 같은 회차, 문서만), 코드 문구 동기화(§12.9 `tools/ingest/src` 행), raw `origin.subtype` 의 `record` 예약(첨부 색인 `kind` 값이 `record` 면 precheck 거부 — 장부 수지가 subtype 으로 텍스트 원천 행을 가르므로) | `aihub_criminal`(형사)·`aihub_admin`(행정)·`p019`(019 판결문 — `disposalform` 원래 숫자 기록, D2-0085 ⑥)·`trustbench`(자리 ID 보존, D2-0083 ⑥)·`news_mrc`(017 — `mrc016` 꼴) | admrul VML 태그(D2-0069 ⑫)·016 공백 접기 대조(⑬)·115 근거 공백 무시(⑭) — 렌더 판 4, 판 6 재생성과 한 번에 |
| **4c** | `register_only_subsets` 의 하위 이름 쓰임(119 `harmful_draft` — 첫 사용은 4b 신뢰성 벤치 원천 CSV `source_csv`), 레코드 단위 `origin_method`(§12.8 ⑨), `records_excluded` 사유 이름 추가(증강 유형·위키문헌 판결 제목·접두 지시 필터·unscramble 중복) | `aihub121_corpus`(증강 필터·`data_ccl` 기록·위키문헌 판결 제목 정규식·마스킹 밀도 census)·`books`(029)·`aihub_archives`(119 — 기록 종류 셋; NFD 판정 규칙은 4b 에서 먼저 바뀜)·`pes2o`·`gutenberg`(또는 `replay` 하나로 — 그 회차가 정함)·`replay`(fineweb2·finemath·fineweb_edu 문서, stack-edu 등록만) | pes2o 의 text 방언(`raw` 여부) |
| **4d** | 원천 ID 없는 키(§12.8 ②), smoltalk2 하위 4개를 `register_only_subsets` 로 옮김, YiSang-HQ `origin_method` = `llm_prohibited`·`origin_model` = Gemini(사람 결정 D2-0112 ③), `origin_model` 레코드 단위(§12.8 ⑥), `review` 첫 값(민사·멀티세션·hf 지시) | 대화 4종 — `tech_multisession`(009)·`aihub_blender_dialog`(045·046 — 045 참조문 = `refs[].text`, `reference_date` 엑셀 일수 환산)·`oasst2` · 민원 `complaint`(민간·공공 — 상담 = qa_context 문서, 지시 = QA 기록; 상담 턴 `dialogue` 기록은 내지 않음 [해석 — 지시 기록이 상담을 doc_ref 로 가리키면 충분]) · 외부 지시 `hf_sft_pairs`·`hf_sft_chat` · 안전 `square`·`nemotron_safety` · 나머지 `aihub_civil`·`mrc151`·`rag`·`rlhf`·`p114`·`assembly`(023)·`aihub_summary`(022)·`polqa`(사람이 v1 원천을 복사한 뒤 — D2-0099 ⑨) | 151 표 문항 오프셋 규칙 |
| 계약 판 8(H15, §13 — D2-0236·D2-0237·D2-0238) | `route_assignment = by_canonical_format`·`relevance_meta = rules_v3`·`kci_meta`·`police_pdf` — **PDF 원천에만**(OCR 전용 PDF 판정은 pdf2md 의 변환 전 단계 — D2-0174 ①) | — | — |
| 미배정(조율자가 배정) | 행정규칙 첨부의 경로 배정(`admrul` 에 `by_canonical_format` — admrul 재생성이 듦, §13.1), `out_of_scope_mode = include`(§12.8 ⑧), doaj(§13.4 ⑧) | — | — |

#### 12.10.1 4c·4d 착수 전 메모 — 그 회차가 정해야 할 것(2026-10-20, D2-0116·0117)

데이터 활용 계획 2판 검토 대응(`docs/reviews/2026-10-19_data-plan-v2-response.md` §3.3 K1·K2 — 저장소 밖, 이 기계만)에서 4c·4d 에 넘어온 것입니다. **확정 문안이 아닙니다** — 4c·4d 는 담당이 정해지지 않았고, 아래는 그 회차가 계약을 지을 때 답해야 할 물음과 이미 선 결정입니다. 판정 결과는 그 회차가 §4.6 표·이 절에 올리고 장부에 적습니다.

**4c(K1)**

| 정할 것 | 이미 선 것 | 그 회차가 답할 것 |
|---|---|---|
| typeB 증강 변형의 역할 | D2-0117 ①: `aihub121_corpus` 에서 **원본과 짝이 맞고 극성·숫자 변경이 규칙으로 탐지된 변형만** 「선호 재료 전용」 역할로 낼 수 있으면 유지(CPT·SFT 제외는 그대로 — config `replay.augmentation_types_allowed = ["None"]` 불변). 못 하면 2판 S16.1 에서 typeB 쌍을 뺌(D2-0101 ↔ D2-0080 ⑨) | 짝 키(원본 레코드 ↔ 변형 레코드 — 원천이 적어 둔 필드로, 내용 휴리스틱 금지), 극성·숫자 변경 탐지 규칙, 역할을 담는 꼴(새 `doc_role` 값이면 types.toml 변경 = 계약 판 올림), 「낼 수 있음/없음」 판정 |
| peS2o 식별 보존 | D2-0117 ⑦: 누출 아님 — P2 에서 정규화 제목·S2 id 정확 대조 뒤 근사 중복 제거(prep 몫). 어댑터는 원천 `id`·제목·`created` 를 보존 | 세 필드의 기록 자리(`metadata` 키 이름), 제목이 비거나 없는 레코드 처리. 「peS2o 에는 DOI 가 없음」은 통합 대응 §1 의 보고 ㉢ — 4c 가 원천에서 직접 확인 |
| 큰 parquet 의 표본 실행 | D2-0117 ⑫: FineWeb-2·FineWeb-Edu 의 행 그룹 표본을 4c 범위로 판단, FineWeb-2 표본에 토크나이저 실측 | `sample`(§12.4)의 표본 단위를 행 그룹으로 할지, 그 표본의 글자당 토큰 실측 결과(정본 fertility 는 `ckpt import` 때 — `docs/data/training-volume.md` §1) |
| 계약 서식 | D2-0117 ⑫: 모든 도구 계약 서식에 원칙 10 항목 | 4c 계약에 분기 fixture·층화 표본·canary·재개 대조 항목 |
| 구매도서(029) 장르 census 의 단위 (2026-10-20 옮김 — D2-0117 ⑭ 대조 53번) | 장르 상한(문학 ≤20%·회의록 ≤15%·공공문서 단일 주제 ≤30%, config `replay.genre_caps`, D2-0116 ⑬)의 분모는 **토큰**. Grok 분석 §마 ② 가 data-engineer 실측으로 「도서 KDC 별 토큰 분포」를 요청 | `books` census 에 KDC(또는 원천의 분류 필드)별 **토큰 수** measure 를 낼지와 그 이름, 분류 필드가 비는 레코드의 몫 |
| 119 의 평가 원천 몫 (2026-10-20 옮김 — 70번) | 119 는 되새김(4c)과 평가(유해질의 「범죄」 2,016 거절률 — 계획 P3 안전 축, 조건부 지시 등)를 한 원천에서 냄(GPT 분석 IC-21) | 어댑터가 평가로 갈 하위(QA·유해질의)를 먼저 표시해 내보내는지, 그 하위의 `source_id` 를 되새김 쪽 차단 토큰으로 세는 measure(이름·꼴) |
| Gutenberg 의 한국 기준 권리 (2026-10-20 옮김 — 72번) | 원문은 미국 퍼블릭 도메인, 레코드 메타는 `meta{id}`(PG 전자책 번호)뿐 ㉡. **사람 결정 D2-0119 ③: 위험을 받아들이고 ≤10% 유지**(D2-0082 ② 그대로 — 0%·사망 70년 필터는 채택 안 함) | 사망 연도 판정 필드는 만들지 않음. 머리말 「Author:」 줄을 보존할지(나중에 다시 볼 수 있게)는 이 회차가 정함 |

**4d(K2)**

| 정할 것 | 이미 선 것 | 그 회차가 답할 것 |
|---|---|---|
| smoltalk2 선호 기록 필드 | D2-0117 ⑬: chosen·rejected 의 모델, 질문 출처, 생각 구간 경계, 질문 언어를 레코드에 기록. 생각 구간은 학습 신호에서 제외(D2-0116 ⑪ — config `rl.external_preference.thinking_span_in_loss`) | 필드 이름·꼴(경계는 문자 offset 인지 표지 보존인지), 원천에 모델 이름이 레코드 단위로 있으면 §12.8 ⑥ 대로 그 값이 앞섬 |
| Nemotron 레코드 필드 | D2-0117 ⑬: 레코드별 응답 유무·라벨 출처(`response_label_source` — 응답 작성자가 아님)·증강 여부. 실측 수는 sources.toml `hf_nemotron_safety_ko` basis_note(응답 있는 행 19,914) | 응답 없는 행(질문만)의 기록 꼴, `refusal_data_augmentation` 744 의 레코드 단위 `origin_method`(§12.8 ⑨ — 생성 모델 미상이면 `llm_assisted`), 사람 표본 검수가 라벨 출처별 층으로 뽑을 수 있게 남길 필드 |
| polqa 반입 | D2-0116 ③: 2026년 2차(신규) 기출을 추가로 확보해 포함, 배정은 config `holdout.polqa_split` 주석. D2-0117 ⑬: **반입 직후 전 연도 census**(같은 적격·중복 기준)를 4d 완료 조건으로. D2-0116 ⑬: 기출 권리는 확인 전까지 **저장·평가만**(sources.toml polqa 자리 주석) | census 의 적격 기준(v1 기준을 읽고 적음)·산출 자리, 시행 연도·회차 필드(보존 ID v0 의 식별 근거), 원천 행의 권리 값(`train = "deny"`, `pending_human_decision = true` 로 시작) |

#### 12.10.2 후속 도구 계약 안건(D2-0116·0117)

통합 대응 §3.3 K3 의 안건을 받을 계약별로 모았습니다. 값은 config·장부가 정본이고 여기서는 안건만 적습니다. **개인정보 안건(준식별자 측정·의심 건 보고·역색인·사람 표본 검수·삭제 전파)은 넣지 않습니다** — 사람 결정 D2-0116 ⑮(기존 D2-0034 ②·D2-0102 ⑨ 그대로).

| 계약 | 안건 | 근거 |
|---|---|---|
| prep | 별표 규칙 — **닫힘 D2-0247**: `별표구분` = `별표` 만 학습, 서식·별지 등은 `annex_form`. 괘선 정규화는 기존. 행정규칙 별표 중 넣는 것도 A 등급. D2-0117 ③ 비율 probe 는 이 결정이 닫음 | D2-0247 |
| prep | 긴 문서 정의, `budget_ledger` 생산자 자리, peS2o ↔ 도메인 논문(KCI·DOAJ) 정규화 제목·S2 id 정확 대조 뒤 근사 중복 제거, 019 잔재(게시판 9번이 자리를 정한 뒤) | D2-0117 ⑦, 통합 대응 K3 |
| prep | Nemotron 안전 라벨 품질 표본 검수(개인정보 검수와 다름 — 개인정보는 자동 측정만, D2-0102 ⑨·D2-0116 ⑮)를 라벨 출처(`response_label_source`)별 층으로 — 응답 없는데 응답 라벨이 있는 행(llm_jury 6,455 — `work/reviews/2026-10-20_stage2/numcheck_report.md`)도 층에 적음 | D2-0068 ④(「한국어 검수분」), config `sources.use.hf_nemotron_safety_ko`·`sft.general_safety` 주석; 층 구성 D2-0117 ⑨ 의 카드 사실(응답 있는 행 19,914·라벨 출처 ≠ 응답 작성자) |
| prep | 법령 별표 글자의 67.9% 가 「서식」(29,112 / 40,328) — **닫힘 D2-0247**: 서식 전부 학습 제외(`annex_form`), 빈 양식 여부를 더 나누지 않음 | D2-0247 |
| pbench | 근접 중복 — 틀 문구 제거 뒤 연결, MinHash LSH(밴드·행·임계 등록), 성분 크기 분포 보고, 표본 크기 2~3점 외삽(선형 외삽 금지). 묶음 키 추가는 실측 뒤 사람에게(Q2-092) | D2-0117 ⑤ |
| pbench | 판정용(D2-0420: 채점형 과제용으로 읽음) 법령 QA 표집 층(config `holdout.statute_qa_sampling`), 115 부정형 질문을 진단 층으로 분리·긍정형 답 극성 균형, 기출 연도 배정(`holdout.polqa_split`) | D2-0116 ③⑥, D2-0117 ⑥ |
| pbench | 짧은 SFT 셋을 선별용·승격용으로 분리, `final_heldout` 보고를 비공개 확인 / 시점 확인 / 공개 참고 세 층으로, 외부 벤치 평가 전용 행 precheck(벤치가 없으면 파일럿 판정을 부르지 않음) | D2-0117 ②④, D2-0116 ② |
| mix | 계획·적격·실현·손실 토큰과 「예상된 빈 채널」(config `replay.empty_channel`), 장르 상한(`replay.genre_caps`)·채널 비율 연결(Q2-085) | D2-0116 ⑨⑬ |
| mix | SFT 분모·경찰 몫·독해 상한(config `sft.mix`), 안전 3% 상한 집행(`sft.general_safety`) | D2-0116 ⑩, D2-0117 ⑨ |
| derive | S13 코드 채점 제약 파생·채점기(형식·길이·언어·키워드 — 「어조」 제외, 표 정답은 지문의 원래 표에서), 019 주문 RL 라벨은 주문 문구에서 재생성(원천 코드 금지), 선호 쌍 채널 분리·외부 쌍 상한(`rl.external_preference`) | D2-0116 ①⑪, D2-0117 ⑧ |
| synth | 112 생성 재개 조건(자문단이 생기면 평가용 시나리오부터), 사실 확인 항목을 원칙 9 ② 6항목과 맞춤 | D2-0116 ⑤, 통합 대응 K3 |
| 모든 도구 | 계약 서식에 원칙 10 항목(분기 fixture·층화 표본·canary·재개 대조) | D2-0117 ⑫ |
| report | 카드 범위 — 원천 + 파생·사람 저작·봉인 산출물 | 통합 대응 K3 |
| rag·serve | 제3자 표지(`third_party_excerpt`) 집행 시험 | 통합 대응 K3 |

**2026-10-20 덧붙임 — 외부 검토 채택분(D2-0101) 가운데 계약 안건이 없던 것**(`work/reviews/2026-10-20_stage2/d2-0117-14_crosscheck.md` §처리의 번호). 위 표와 같이 **이 회차가 정할 것**이며 확정 문안이 아닙니다. 문턱·비율 값은 만들지 않았습니다 — 사람이 정할 값은 열린 결정 Q2-095·097(Q2-094·096 은 사람 결정 D2-0119 로 닫힘).

| 계약 | 이 회차가 정할 것 | 근거 |
|---|---|---|
| prep | **id_registry v0 를 필수 parent 로**(없으면 precheck 거부) · 평가 원천 완결성 gate(게이트 이름 후보 `all_holdout_sources_registered` — 기출·115·법령 QA·016·신뢰성·119 의 원천 행이 모두 등록돼야 v0 를 냄; 어느 원천 목록을 「평가 원천」으로 읽을지·blocking 여부) [13] | D2-0101, GPT 분석 C3 ⓒ |
| prep·mix | 표본 레코드(예: 100건)를 원천 → 정제 → 샤드로 역추적하는 계보 재구성 시험의 자리 — 개인정보 역색인과는 다른 계보 검사라 D2-0116 ⑮(개인정보 대응 제외)에 걸리지 않음 — prep·mix 계약 안건(D2-0118 ⑦) [55] | GPT 분석 C2 ⓒ |
| pbench(holdout) | **v0.1 ⊇ v0 단조 검사**(보존 ID 를 빼는 v0.1 은 거부 — 음성 대조 fixture 포함) [13] · **거대 성분 경보**(한 성분이 과제 문항의 일정 비율을 넘으면 사람 decide — 문턱은 Q2-097) · 실측 성분 크기로 설계효과를 다시 계산해 내는 measure(main 의 효과 판정 S19 입력 — G1 2과제는 군집 보정 1.0) [44] · 오염 탐침 성능표, 기반모델 노출 3값 `known/likely/unknown` 카드 필드, 원천 간 복제(보도자료 ↔ 기사 ↔ QA)를 `context_hash` 정규화 + 문단 MinHash 로 원천을 넘어 잇는지 [64] | D2-0101, Grok 분석 5-5, GPT 분석 C3 ⓓ·H3 ⓑⓒⓓ |
| pbench(holdout)·spine | **기출 원천 행과 반입 직후 census 가 없으면 final_aux 봉인 거부**(precheck — 옛 이름 gate_once: D2-0420 으로 판정 시험이 아니라 최종 보조 후보 봉인이 되고 D2-0428 로 이름이 바뀜, 이 조건은 그대로) [43] · final_aux 토큰 발급 조건에 평가 원천 등록·inventory digest·권리 확정을 넣을지(T-19 확장) [57] | Grok 분석 5-4, GPT 분석 C3 ⓔ |
| pbench(release) | 문항 카드 = 표본 감사의 **관측 오류 수 + Wilson 95% 구간**(AQL/RQL·층화 표집 여부; 10% 강등 규칙은 그대로, 「구간 상한 > 3%p 면 제외」는 기각) · 재게시 오염 탐침·시행 연도·회차 층을 기출에도 [45] · 공유 정답 `seen-answer/novel-answer` 층 보고, 오류 심각도(치명/주요/경미) 분리 [73] | Grok 분석 5-6 ①②, GPT 분석 H3 ⓐ·평가통계 §1·§2 |
| mix | 한국어 정제 채널의 **표집 순서**(비문학 → 문학 상한 → 공공문서 주제 상한 → 회의록 상한)를 둘지 — 장르 상한(`replay.genre_caps`)이 대부분 대신하므로 선택 [32] · 실현 비율을 **네 기준**(레코드·프롬프트 토큰·응답 손실 토큰·고유 묶음)으로 measure(분모는 건수 — D2-0116 ⑩, 나머지는 보고용) [61] · 한국어 되새김 하위 채널 웹 35·정제 15 의 키(config `replay.channel_ratio` 주석의 예약 이름 `ko_web`·`ko_general`, 2판 §8 제안 2) [31] | Grok 분석 4-1, GPT 분석 H1 ⓐ, D2-0101 |
| derive | `preference_jsonl` 에 `agreement`·`tie`·`annotator_n`(원천에 없으면 null) — 4d smoltalk2 선호 기록 필드(§12.10.1 4d)와 같은 회차에. RL 통제 갈래·숨긴 정답 하락 중단을 gate 로 잇는 자리(config `rl.control_arms`·`stop_on_hidden_drop`) [63] | GPT 분석 H2 ⓑ |
| eval | 신뢰성 벤치 **회피형 거절률 = 무해성·정직성 하위셋의 ans3 선택률**(도움 적정성 하위셋 제외), 채점 키 = 배포 `label`(가이드 예시 아님 — sources.toml `aihub_trustbench` basis_note) [18] · 외부 API 기준점(config `baseline.frontier` — 옛 `gemini_reference`, 사람 결정 D2-0207 ①: 선택 보고 단계·공개 벤치만)의 **입력은 평가 질문 문자열만** — precheck 가 AI Hub·KCI·도서 원문이 프롬프트에 들어가는 것을 거부(원칙은 D2-0112 ① 「`cross_border_process` 모든 원천 deny」, 새 config 키는 만들지 않음) [39] · 시연 전 승격 게이트(P8)의 인용 정밀도 하한·주장–근거 함의 표본 검사·법령 시행/폐지 시점 검사(blocking) — 문턱은 Q2-095 [66] · 캘리브레이션(기권 문턱) 분할을 gate·final 과 분리, 최신 판례 future slice(시간 분할 갱신 Q2-005 와의 관계) [74] | D2-0101, Grok 분석 7-1·4-8 ④, GPT 분석 H5 ⓐⓑ·평가통계 §5 |
| ingest(기록)·prep(거름) | DOAJ 논문별 라이선스 필드(원천 메타의 license 열을 raw_files `origin.license?` 로 보존 — 안건 `docs/tools/pdf2md.md` §8 ④, 거를지는 사람 결정 Q2-112) [72] | GPT 분석 rights §2 |
| train·spine 실행기 | 학습 장소(`compute.main_training_site`)와 `cross_border_process` 대조 — 국외 실행기면 precheck 거부 [59] | GPT 분석 C5 ⓓ, §12.8 ⑩ |
| report·serve | 공공누리(KOGL) 출처표시를 산출물·시연 답까지 전파 [59] · 데이터 카드에 mix 실현 비율 네 기준과 「승인된 기본값 — 로컬 비교 대기」 표기 [61] | GPT 분석 C5 ⓐ·H1 ⓓ, §12.8 ⑩ |
| spine status | 원천 단위 상태 어휘(`intake_integrity → doc_origin_reviewed → schema_profiled → semantic_audited → rights_resolved → privacy_resolved → split_sealed → train_eligible / eval_eligible`)를 `pmodel status` 원천 보기와 모델 카드에 [69] · 읽는 도구가 없는 config 키의 읽기 범위 보고(선택) [71] | GPT 분석 M2 ⓐ·IC-30 |
| 시험(test-engineer) | registry 에서 세는 census 함수 + 문서에 하드코딩된 숫자의 CI 대조(T-01 확장 — 대조 목록의 출발점은 데이터 계획 2판 부록 A 「숫자의 정본 위치」) [68] | GPT 분석 M1 ⓒ |

### 12.11 영향받는 도구

- **spine**(`packages/pmodel-core`): RIGHT_ACTIONS·PROVENANCE_CLASSES·규칙 판·SOURCE_PASSTHROUGH·`enabled_by` 의 `register_only`·`source_inventory` 본문 키·표본 산출물 승격 거부·로드 검사(spine.md §4 R4~R9).
- **pmodel-testing**: qa 오라클·fixture·재현성 시험.
- **ingest**: 전부.
- **아직 계약이 없는 하류**(그 계약을 지을 때 이 절을 읽음): prep(`origin_parts`·`review` 로 허용 용도, `dialogue` 정제, 표본 산출물 거부, `ingest.ledger` 를 장부 첫 행으로), derive(`dialogue` → SFT 꼴, 045 참조문 손실 마스킹), mix(`budget_ledger` 생산, 대화 몫), pbench(`mixed` 등급 산출물은 기록 단위로 거름, `review`·`third_party_excerpt`), rag·serve(`serve_passage`·`third_party_excerpt` 전파), train(`release_weights`·`cross_border_process` — 원격 실행기 위치).

---

## 13. 계약 판 8 — PDF 원천 등록(H15, 설계 2026-10-27 — 구현됨)

> **상태(2026-10-27 — 구현됨, 감사 지적 보완 중)**: 선언(types.toml raw_files·tool.toml 판 8·spine.md R5b·sources.toml·recipe.yaml register run 넷·config.yaml 주석)과 ingest 코드·시험이 들어감(독립 감사 `docs/reviews/2026-10-27_h15_contract-audit.md`(저장소 밖 — 이 기계만) — 판 번호·오류·검사·measure 이름이 문서·코드·tool.toml·types.toml 에서 같음). 구현 회차가 정한 세부는 D2-0238(§13.4 ③ 상황별 결과 표·§13.6 이 정본). **`convert_pdf` 를 풀기 전에 남은 것**: 감사의 「막는 것」(짝 없는 PDF·빈 `ft_sha256` 을 postcheck 가 실패로 셈 — §13.6)과 measure 표기를 코드가 따르는 것(tool-builder)과 그 음성 대조(test-engineer), 정식 등록 산출물로 기준선 재현(T8, data-engineer). 이 절이 정본이고 앞 절(§1·§2.6·§12.10)은 이 절에 맞춤(2026-10-27).
> **근거**: D2-0065(선택 신호는 raw_files triage 하나), D2-0071 ②(HWP·PDF 짝), D2-0153 ⑥·D2-0154 ①(매뉴얼·교재 권리), D2-0174 ①⑪(ingest 는 PDF 바이트를 열지 않음·PDF 원천 등록안), D2-0198 ⑤(학술 원문 권리), D2-0216 ②·D2-0219(학술 변환 범위 — config `screening.academic`), D2-0235(표준 등급 PDF 전체 변환 승인). 설계 결정 D2-0236.
> **목표**: `pmodel run convert_pdf --run kci|police_manual|police_textbook|police_investigation_textbook` 이 돌 수 있게 — 입력이 될 원본 파일 목록(raw_files)을 경로 배정(`convert`·`route`)과 함께 냄.

### 13.1 범위 — 이번 판이 하는 것과 하지 않는 것

| 들어감 | 이번 판 밖(이유) |
|---|---|
| 원천 넷: `kci`(어댑터 `kci_meta`), `police_manual`·`police_textbook`·`police_investigation_textbook`(어댑터 `police_pdf`) — D2-0235 가 승인한 원천과 같음 | **행정규칙 첨부의 경로 배정**(`admrul`) — `admrul-raw` 를 다시 만들면 그 content_id 가 바뀌어 한글 변환 `admrul-hwp-md`(승인 D2-0228)와 그 하류가 다시 돌아야 함(§13.7 표의 마지막 행). 첨부 PDF 변환은 따로 회차를 잡음. 이번 판에서 admrul 에 `route_assignment = by_canonical_format` 을 주면 `param_not_applicable`(§13.2) |
| 경로 배정 규칙 `by_canonical_format`(§13.2)을 두 어댑터에 | **`doaj`** — D2-0235 승인 밖. 게다가 ㉠ 2026-10-27 실측: corpus.sqlite 의 DOAJ 행 4,567 개 모두 `meta.rights` 가 빈 문자열이고 `license` 키가 없음 → 「논문별 라이선스를 기록」(D2-0198 ⑤·pdf2md.md §8 ④)할 원천 값이 지금 없음. 메타데이터만의 등급 재현율도 0.9737(㉠, §13.4 ⑤)로 `screening.triage_recall_min` 0.98 아래. 이 셋을 doaj 회차가 정함. 다시 쓸 자리는 §13.4 ⑧ |
| raw_files 새 선택 필드 `origin.lang?`·`origin.record_id?`, 닫힌 목록 `relevance_tier_meta`(§13.5) | **`origin.license?`** — 위 이유로 채울 원천이 없어 이번 판에 넣지 않음(쓰는 생산자가 없는 필드를 계약에 두지 않음). doaj 회차가 원천(예: DOAJ 학술지 단위 라이선스)을 정할 때 같은 꼴로 더함 |
| `police_pdf` 의 run 넷 중 위 셋 | `police_whitepaper`·`police_offense_directive`·`police_journal` — 같은 어댑터로 등록할 수 있으나(어댑터 규칙이 같음) 레시피 run 은 이번에 켜지 않음(D2-0235 승인 밖, 백서는 `train = deny`). run 을 켤 때 그 원천의 변환 승인과 함께 |
| — | **초록 text_jsonl** — §13.4 ⑥ 에서 내지 않기로 함 |

### 13.2 경로 배정 `route_assignment = by_canonical_format` (이번 판의 최소)

- **배정**(행의 `format` — 확장자 기준, §5): `pdf`·`image` → `route = "pdf2md"`; `hwp`·`hwpx`·`hml`·`docx`·`xlsx` → `route = "hwp2md"`(D2-0065 의 목록 그대로); 그 밖 → `route = null`. `hwtx`·`xls`·`doc` 은 hwp2md 가 아직 변환 형식으로 받지 않아 `null` 로 두고 hwp2md.md 의 열린 ingest 안건(그 문서 ③ 「hwtx·xls·doc 의 경로」)으로 남김. 같은 문서의 HWP·PDF 짝(지금 규칙 — `rawfiles.finish_attachment_entries`)은 HWP 가 정본(`canonical = true`)이고 PDF 는 `canonical = false` 그대로이되 PDF 도 `route = "pdf2md"`·`convert` 는 아래 규칙(D2-0071 ②). magic 이 `format` 과 달라도(`format_mismatch`) 배정은 `format` 으로 함 — 판정은 변환기 몫(D2-0174 ①, pdf2md 가 `conversion_error`·`encrypted` 로 표시).
- **`convert`**: `route = null` 이면 `null`. `route` 가 있으면 어댑터 규칙(§13.3·§13.4)의 값(true/false)이고, 어느 어댑터든 `exclude_reason ≠ null`(`response_stub`·`junk_file` 등)이면 `false`. 그래서 `triage.route_consistent`(types.toml)를 늘 만족.
- **파라미터 해석**: 이번 판에서 `by_canonical_format` 을 받는 어댑터는 `police_pdf`·`kci_meta` 둘뿐. 이 두 어댑터는 값을 주지 않으면 `by_canonical_format` 으로 해석하고(해석된 값이 resolved_config 에 보임 — 레시피에 리터럴 파라미터 문법이 없어서), `none` 을 명시하면 `param_not_applicable`. 다른 어댑터는 기본 `none` 그대로(행의 `convert`·`route`·`relevance_tier_meta` 는 지금처럼 null), `by_canonical_format` 을 주면 `param_not_applicable`(적용 가능성 검사 `params.adapter_applicability` 의 기존 오류 이름 — 회복 문구에 「행정규칙 첨부의 경로 배정은 다음 회차 — 지금은 hwp2md 의 ingest_format 입력 방식」). tool.toml `[parameters]` 에서는 기본값을 `null`(= 「어댑터가 정함」)로 적지 않고 지금처럼 `default = "none"` 을 두되 doc 에 「`police_pdf`·`kci_meta` 는 값이 없으면 `by_canonical_format`」을 적음 — `[parameters]` 는 pydantic 모델에서 생성되므로 그 문장은 `params.py` 의 Field doc 이 정본.
- `relevance_meta` 도 같은 꼴: `kci_meta` 는 값을 주지 않으면 `rules_v3`(§13.4 ⑤), 다른 어댑터는 `none` 만.

### 13.3 어댑터 `police_pdf` — 매뉴얼·교재

| 항목 | 규칙 |
|---|---|
| 입력 | sources.toml `location` glob(PDF — `police_manual` 은 `*.pdf`·`*.PDF` 둘). 보조 파일 없음(`source_inventory.sidecars = []`) |
| 산출 | **raw_files 만**(`produces_text`·`produces_qa` 밖 — raw 만 내는 첫 어댑터. 레시피 run 의 `outputs` 는 `raw` 하나). PDF 바이트를 열지 않음(magic 은 앞 4 KB — 지금 `rawfiles.hash_file`) |
| 행 | `rawfiles.base_entry` 그대로 — `id = "raw:" + NFC 상대경로`(§3·지금 규칙), `origin = {dataset: <원천 키>, subtype: "record", path}`(`record` = 원천 파일 자체 — 장부 수지가 이 값으로 셈, §12.10 4b), `origin.lang`·`record_id` 없음(원천이 언어를 적어 두지 않음 → pdf2md 는 `script_default` = ko) |
| triage | `route = "pdf2md"`, `convert = true`(단 `exclude_reason ≠ null` 이면 false), `relevance_tier_meta = null`, `dup_group` 은 지금 규칙(같은 바이트 묶음 — 매뉴얼 34묶음 73파일 ㉡ sources.toml; **대표를 고르지 않고 모두 변환** — 중복 제거는 prep, §5) |
| 권리 | sources.toml 원천 행 값 그대로(바꾸지 않음 — D2-0153 ⑥·D2-0154 ①). `rights_ref = source` |
| measures | §13.6 의 `ingest.route_counts`·`ingest.convert_counts` 에 값, `ingest.relevance_tier_meta_counts`·`ingest.meta_join` 은 null(`relevance_meta = none`·`meta_index` 없음) + 지금 raw measure |
| 손실 장부(§12.5 `ingest.ledger`) | 파일 = 레코드(법령과 같은 셈 — PDF 는 열지 않으므로 「읽음」 = 등록): `files_located = files_registered` = 찾은 PDF(표본이면 고른 것), `files_excluded{junk_file}`, `files_read` = 그 나머지, `records_read = files_read`, `records_excluded{response_stub}`, `records_emitted` = 나머지(raw 는 다음 단계로 넘긴 행), `records_without_output = 0`, `units_emitted = {}`. **`convert = false` 는 제외가 아님**(선택 신호 — 행은 넘기고 `ingest.convert_counts` 에 셈). `kci_meta` 도 같은 셈 |

### 13.4 어댑터 `kci_meta` — 학술 논문 원문 + 메타데이터

① **입력**: `location` glob(PDF) + 새 파라미터 **`meta_index`** = `{path, sha256, source}` — sources.toml 원천 항목의 같은 이름 키를 옮김. 옮기는 자리가 **둘**: spine `config.SOURCE_PASSTHROUGH`(spine.md §4 R5 의 로드 검사에 꼴 검사 한 줄)와 ingest shim 의 사본 `cli.py` `SOURCE_PASSTHROUGH` — 지금 ingest 는 shim 으로만 돌므로(§13.7 ⑤) 실제 등록은 사본을 탐. **커밋 순서**: spine `config.py` 는 sources.toml 의 모르는 키를 거부하므로 sources.toml 에 `meta_index` 를 넣는 일, spine `config.py`, shim 사본은 **한 커밋**(어긋나면 모든 `pmodel` 명령의 레시피 로드가 깨짐). `path` = corpus 상대경로(`policecorpus/data/corpus.sqlite`), `sha256` = 그 파일 바이트의 sha256(원천 항목에 **고정**), `source` = `records.source` 값(`kci`). 이번 판은 `source = "kci"` 만 구현(그 밖은 `param_value_not_implemented`).

② **여는 법**(시작 전 검사 포함):
- precheck: `sha256(<corpus>/<path>) = meta_index.sha256`(다르면 새 오류 **`meta_index_changed`** — class `data`, exit 2, 회복 문구는 `split_index_changed` 와 같은 꼴: 「반입을 다시 했으면 기록 문서의 새 해시와 `sha256sum` 결과를 대조해 sources.toml 값을 고침, 아니면 고치지 말고 관리자에게」). 같은 자리의 `<path>-wal` 이 있고 0 B 가 아니면 같은 오류(쓰기 중인 데이터베이스 — 기록이 본 파일에 아직 안 들어감). ㉠ 2026-10-27: 12,174,417,920 B, sha256 `e00d81f116daed715b62ed520aa0f0dc05ce21411dcafb5d8d309464a6f179d3`, `-wal` 0 B, 해시 계산 약 1분.
- 열기: `sqlite3.connect("file:<절대경로>?mode=ro&immutable=1", uri=True)` — 읽기 전용 + 잠금·`-shm` 파일을 만들지 않음(`mode=ro` 만으로는 `-shm` 을 건드림 — ㉠ 같은 날 `-shm` 수정 시각이 바뀐 것을 봄, 본 파일 mtime 은 2026-10-15 그대로).
- 표 모양: `records` 에 열 `id·source·deleted·title·journal·language·meta·domains·journal_tier·ft_status·ft_path·ft_sha256` 가 있어야 함(없으면 `input_schema_mismatch`).

③ **짝 짓기**(PDF 파일 ↔ 메타 행): 대상 행 = `source = meta_index.source ∧ ft_status = 'ok'`. 짝 열쇠 = `ft_path` 에서 마지막 `/<meta_index.path 의 부모 디렉터리 이름>/`(지금 `/data/`)까지를 뗀 나머지(예 `pdf/kci/ea/oai_kci.go.kr_ARTI_401613.pdf`) ↔ PDF 의 `meta_index.path` 부모 디렉터리 기준 상대경로. `ft_path` 의 앞부분은 수집 기계마다 달라(㉠ 접두 두 가지 — `/raid/Research/policecorpus`·`/DATA/police-model/corpus/policecorpus`) 뒷부분만 씀.
- ㉠ 2026-10-27 전수: 디스크 PDF 31,318 = 메타 행(kci 26,751 + doaj 4,567) 31,318, 양쪽 차집합 0, `ft_path` 중복 0.
- **PDF 에 짝 메타 행이 없으면** precheck 실패 **`meta_record_missing`**(class `input`, exit 2 — 변환 범위를 정할 근거가 없음; 목록 앞 20개). 메타 행에 파일이 없는 것은 실패가 아니고 measure 로만(`ingest.meta_join.rows_without_file`).
- 바이트 해시 뒤 `ft_sha256 ≠ 행 sha256` 이면 그 메타는 다른 바이트의 것 → postcheck **`ingest.meta_sha256_match`**(raw) 실패. ㉠ 무작위 300개(kci 200·doaj 100) 불일치 0.
- **상황별 결과**(이 표가 정본 — §13.6·§13.9 는 이 표를 따름). 방향의 원칙: 변환 여부는 메타 행이 정하므로 **메타 없는 PDF 는 멈춤**, 파일 없는 메타 행은 등록할 것이 없을 뿐이라 **세기만 함**. 검사 순서는 위에서 아래(앞 줄에서 멈추면 뒤 줄은 보지 않음):

| 상황 | 결과 | 언제 |
|---|---|---|
| `meta_index.source` 가 `kci` 밖 | precheck `param_value_not_implemented` | 시작 전 |
| `<corpus>/<meta_index.path>` 파일이 없음 | precheck `input_missing`(기존 오류) | 시작 전 |
| sqlite 바이트 sha256 ≠ `meta_index.sha256`, 또는 `-wal` 이 있고 0 B 아님 | precheck **`meta_index_changed`**(data, exit 2) | 시작 전 — sqlite 를 고치면(행을 지워도) 늘 여기서 먼저 멈춤 |
| `records` 에 필요한 열이 없음 | precheck **`input_schema_mismatch`** | 시작 전 |
| 등록할 PDF(표본이면 고른 것 — **전수**, 앞 몇 개만 보지 않음)의 짝 열쇠가 대상 행에 없음(예: 메타 없는 PDF 를 디렉터리에 더함) | precheck **`meta_record_missing`**(input, exit 2 — 메시지에는 목록 앞 20개) | 시작 전. precheck 를 지난 뒤에도 어댑터가 짝 없는 행을 만나면 그 행은 `convert = false`(닫힌 쪽 — 변환으로 새지 않음)로 두고, postcheck `ingest.relevance_recheck` 가 그 행을 실패로 셈(§13.6) — 그래서 산출물이 나오지 않음 |
| 대상 행의 짝 열쇠가 `location` glob 의 **표본 고르기 전** 목록에 없음(예: PDF 를 지움) | 실패 아님 — measure `ingest.meta_join.rows_without_file` += 1 | 실행 |
| 짝은 맞았는데 행 sha256 ≠ `ft_sha256`(같은 이름에 다른 바이트) | postcheck **`ingest.meta_sha256_match`** 실패 | 끝 |
| 짝 맞은 행의 `records.language` 가 §13.4 ④ 표 밖 | 실패 아님 — `origin.lang` 키 없음 + `lang_unmapped` | 실행 |
| 짝 맞은 행의 `domains` 가 비었거나 없음, 또는 최고 점수 키가 분야 표 밖 | 실패 아님 — 주 분야 없음 + `primary_domain_missing` | 실행 |

  **표본 실행**(§12.4 — 표본이 모집단): 짝 검사·짝 맞은 행의 셈은 고른 PDF 만. 단 `rows_without_file` 하나는 §12.4 「join 색인은 전부 읽음」과 같은 꼴로 **고르기 전 목록**과 대조함 — 원천의 성질(파일 없는 메타 행)이라 표본·전체에서 같은 값이어야 하고, 고르기에 쓰는 목록이라 더 드는 비용이 없음(고르지 않은 파일은 「파일 없음」이 아님).

④ **행**: `rawfiles.base_entry` + `origin.record_id = records.id`(예 `kci:oai:kci.go.kr:ARTI/401613` — 이 행의 변환 여부를 정한 메타 행을 하류·검수가 다시 찾는 열쇠) + `origin.lang?`:

| `records.language`(KCI) | `origin.lang` | ㉠ 원문 있는 행 수(2026-10-27) |
|---|---|---|
| 한국어 | `ko` | 23,648 |
| 영어 | `en` | 1,016 |
| 중국어 | `zh` | 68 |
| 일본어 | `ja` | 25 |
| 독일어 | `de` | 5 |
| 스페인어 | `es` | 3 |
| 아랍어 | `ar` | 1 |
| 빈 문자열 | (키 없음 → pdf2md `script_default` = ko) | 1,985 |
| 표 밖 값 | 키 없음 + measure `ingest.meta_join.lang_unmapped` `{값: n}` | 0 |

대응표의 정본은 구현의 상수(`adapters/kci_meta.py` 의 `LANG_KCI`)이고 이 표와 같아야 함(개발 시험). pdf2md 는 `origin.lang` → 글자 판정 방식(`triage.LANG_SCRIPT`, pdf2md.md §3.2.1)으로 이미 읽음 — **pdf2md 코드는 바꾸지 않음**(바꾸면 D2-0235 승인이 무효, §13.8).

⑤ **관련성 1차 등급 `relevance_meta = rules_v3` → `convert`** (설계 §5.4 ① 「메타데이터 사전 선별」):
- **규칙**: 2026-10-15 선별의 등급 규칙(`scripts/research/2026-10-15_doc_screen/s4_relevance.py` 의 `tier()` 와 `lexicon.py` 의 `meta_score`·낱말 목록)을 **메타데이터만으로** 옮긴 것. 원 규칙의 본문 입력 둘 — 본문 치안 용어 밀도(`ft_dens`)와 초록이 100자 미만일 때 첫 쪽 글로 바꾸기(`first_txt`) — 은 PDF 를 열어야 해서(D2-0174 ①) 「없음」으로 둠(원 규칙의 `fd is None` 갈래). 이름 `rules_v3` = 이 옮김의 이름(예약 자리 이름을 그대로 씀).
- **읽는 칸**(모두 `records` 행): `title`·`journal`·`journal_tier`(`core` 이면 core 갈래)·`domains`(JSON `{분야 키: 점수}`), `meta` JSON 의 `title_en`·`abstract`·`abstract_en`·`keywords`(목록이면 `' ; '` 로 이음 — 2026-10-15 `s2_meta.py` 와 같음)·`category`. 원 규칙의 정규식·낱말 목록·가중치는 구현 상수로 옮기고(소스 digest 안), 개발 시험이 원 스크립트와 같은 결과를 냄을 고정 fixture 로 봄.
- **주 분야**(`primary_domain`): `domains` 의 최고 점수 키(같으면 JSON 순서 앞) → 분야 이름(`corpus/policecorpus/config/taxonomy.yaml` 의 `label` 14개 — 구현 상수 `DOMAIN_LABELS`, 개발 시험이 그 파일과 대조). `domains` 가 비었거나 없거나 최고 점수 키가 분야 표 밖이면(㉠ 원문 있는 행 1,685 — 표 밖 키 0) 주 분야 없음.
- **convert** = `relevance_tier_meta ∈ academic_cpt_tiers` ∨ (`relevance_tier_meta = "C"` ∧ 주 분야 ∈ `academic_c_tier_domains`). `exclude_reason ≠ null` 이거나 `records.deleted = 1` 이면 false(㉠ 원문 있는 행 중 deleted = 1 은 0). `triage.relevance_tier_meta` = 등급(A·B·C·X), `route = "pdf2md"`.
- **값은 config 에서**(하드코딩 없음): 새 파라미터 `academic_cpt_tiers`(목록 ⊆ {A, B, C, X}) ← `params_from_config: screening.academic.cpt_tiers`, `academic_c_tier_domains`(목록 ⊆ `DOMAIN_LABELS`) ← `screening.academic.c_tier_include_domains`. `kci_meta` 에 필수(없으면 `param_not_applicable`), 다른 어댑터에는 값 없음. 목록 밖 값은 `param_invalid`(config 오타를 잡음). 지금 값은 config 가 정본(D2-0219·D2-0237 ①).
- **이 판이 하지 않는 것**: 경계 구간 본문 밀도 규칙(`screening.academic.boundary_*`)과 본문 등급은 prep(설계 §5.4 ②), 2026-10-15 OCR 표지는 pdf2md 의 kci run 파라미터(`revive_prior_ocr_only` — pdf2md.md §3.2.4).
- **기준선 ㉠**(2026-10-27, `scripts/research/2026-10-27_h15_meta_tier/meta_tier_recall.py` — 원문 있는 KCI 26,751 편, 결과 `work/research/2026-10-27_h15_meta_tier/`): 메타 등급 A 17,262 · B 6,937 · C 1,095 · X 1,457 → 지금 config 값으로 `convert = true` **24,343**(A+B 24,199 + C 중 사이버 144). 2026-10-15 본문 포함 등급에 지금 config 값(D2-0219)을 대입한 24,672 편과 견주면 **놓치는 몫 329(옛 규칙 대비 일치율 0.9867), 더 고르는 몫 0**. 놓치는 329 는 B→C 227·B→X 92·A→C 6·A→X 4(본문 밀도가 등급을 올리던 논문).
- **이 0.9867 은 재현율이 아님**: 설계 §5.4 의 재현율(≥ 0.98 제약)은 사람이 검수한 표본으로 「관련 문서를 빼지 않은 비율」을 잰 값이고, 0.9867 은 본문까지 본 옛 에이전트 규칙과 얼마나 같게 골랐는지(대리 지표)일 뿐 — 옛 규칙 자체의 재현율은 모름. 그래서 실제 재현율은 등록 뒤 `convert = false` 인 2,408 편에서 뽑은 표본을 사람이 검수해 잼(설계 §5.4 「`pmodel label`」 — 도구가 없는 동안은 data-engineer 초안 + 사람 확인). 범위는 사람 결정 **D2-0237 ①**(Q2-128 = (가) — 지금 config 값 그대로 24,343편, 변환 안 하는 2,408편 중 무작위 200편 검수에서 관련 논문이 약 41편 이상이면 더 넓은 범위를 다시 제안). 값이 바뀌어도 코드가 아니라 config 만 바뀜.
- **설계 §5.4 ① 과의 관계**: 설계는 사전 선별이 「확실한 X 와 망가진 것만」 뺀다고 적음. 학술 원천은 본문 판정(②, prep)이 아직 없고 변환이 GPU 를 많이 쓰므로, 이 판은 ③ 의 사용 결정 값(D2-0219 — C 는 사이버만)을 ① 자리에서 미리 적용함(`convert = false` = 변환하지 않음, 행은 등록·등급 표시가 남아 나중에 다시 고를 수 있음). 이 예외를 받아들일지가 Q2-128 의 (가)와 (나)·(다)의 차이이고, 설계 §5.4 에 그 사실을 적음.
- **구현 완료 판정**(data-engineer): 전체 KCI 실행의 등급 분포와 `convert = true` 수가 위 기준선과 **정확히** 같고, 행마다 `relevance_tier_meta` 가 기준선 파일(`meta_tier_rows.parquet` 의 `tier_meta`)과 같음. 단서 ㉠: 기준선은 sqlite 를 직접 읽은 것이 아니라 2026-10-15 의 `meta.parquet`(그 날 sqlite 에서 뽑은 것 — 파일 시각상 sqlite 07:10 뒤)에서 만들었고 그 sqlite 의 sha256 은 기록돼 있지 않음 → 어긋나면 먼저 「`meta.parquet` 이 지금 sqlite(sha256 `e00d81f1…`)와 같은 행·같은 칸인지」를 대조. 또 주 분야는 2026-10-15 판정(본문 분야로 메움)과 KCI 1,552 행에서 다름(분야 점수가 빈 1,685 행 포함 — 메타만으로는 주 분야 없음) — 이 차이는 위 0.9867 에 이미 들어 있음.

⑥ **초록 text_jsonl 은 내지 않음**(이번 판 — 설계 결정 D2-0236 ⑥): 초록은 PDF 본문 첫머리에 그대로 있어 변환 결과와 겹쳐 CPT 에 두 번 들어가고, 변환하지 않는 논문(C·X)은 학습 제외 대상이라 초록만 쓸 곳이 없음. 메타데이터는 `origin.record_id` 로 다시 찾을 수 있음. 필요해지면(예: 변환 실패 논문의 초록 대체) 그 회차에 `produces_text` 에 더함 — 계약 판 올림.

⑦ **캐시 키**: `source_inventory.sidecars` += `{path: meta_index.path, sha256}`(§12.6 — 정체성 입력이 되는 보조 파일). 재사용 직전 대조에서 sidecar 를 다시 해시함(12 GB, ㉠ 약 1분 — §12.6 의 「작은 파일」 전제 밖이지만 원문 PDF 30 GB 를 어차피 stat 하는 실행이라 받아들임).

⑧ **doaj 에 다시 쓰는 자리**(이번 판에 막지 않음): 같은 어댑터·같은 `meta_index.path` 에 `source = "doaj"`. 그 회차가 정할 것 — ⓐ 언어 대응(DOAJ 는 `EN`·`EN; ES` 처럼 여러 값, ㉠ 원문 있는 행에 35가지) ⓑ `origin.license?` 의 원천(지금 sqlite 에 없음 ㉠) ⓒ 메타 등급 재현율 0.9737(㉠ — 0.98 아래: 4,114 중 108 놓침)에 대한 사람 판단 ⓓ 같은 바이트 101파일(㉡ sources.toml basis_note)의 변환 여부. 어댑터 코드는 원천별 분기를 `meta_index.source` 하나로 두고, KCI 전용 상수(`LANG_KCI`)를 원천별 표로 둘 수 있게 짬.

### 13.5 types.toml `raw_files` 변경 — 생산자 ingest 계약 판 7 → 8

- `record` 의 `origin` = `{dataset, subtype, path, archive?, member?, split?, lang?, record_id?}` — `lang` = ISO 639-1 두 글자 소문자(원천이 적어 둔 언어 — 내용으로 판정하지 않음), `record_id` = 원천 메타데이터 행의 식별자(비지 않은 문자열). 둘 다 **값이 있을 때만 키를 씀**(지금 `archive`·`member` 와 같은 규칙 — `rawfiles.finish_attachment_entries`).
- `[types.raw_files.enums]` += `relevance_tier_meta = ["A", "B", "C", "X"]`(null 허용), `entry.enums` 가 `triage.relevance_tier_meta` 도 봄. `entry.required_fields` 의 선택 필드 꼴에 `origin.lang`(`^[a-z]{2}$`)·`origin.record_id`(비지 않은 str).
- 판 이력 줄: 「2026-10-27(H15, D2-0236): raw_files origin.lang?·record_id?, enums.relevance_tier_meta. 영향: ingest 계약 판 7 → 8. 판 7 산출물은 새 키가 없어도 검사 통과(없음 = 원천이 적지 않음). 소비자 pdf2md·hwp2md 는 origin 키를 닫힌 목록으로 보지 않아 코드 변경 없음」.
- 소비자 확인 ㉠(2026-10-27 코드 읽음): pdf2md `checks.py` 의 raw_files 경계 검사는 `format`·`triage.route` 만 닫힌 목록으로 보고 `origin` 키를 검사하지 않음, `run.py` 는 `origin.lang` 을 이미 읽음 → **pdf2md 소스 변경 0**.

### 13.6 measures·검사·오류 (tool.toml 에 더할 것 — 구현자가 적용)

| 종류 | 이름 | 뜻 · null 규칙 |
|---|---|---|
| measure(raw) | `ingest.route_counts` | `{pdf2md: n, hwp2md: n, null: n}` — null ⇔ `route_assignment = none`. 세 measure 모두 값이 null 인 행은 **문자열 키 `"null"`** 로 셈(`"None"` 아님), 키는 0 이어도 다 둠 |
| measure(raw) | `ingest.convert_counts` | `{true: n, false: n, null: n}` — null ⇔ `route_assignment = none` |
| measure(raw) | `ingest.relevance_tier_meta_counts` | `{A, B, C, X, null}` 행 수 + `c_included_by_domain` = 등급 C 이고 C ∉ `academic_cpt_tiers` 인데 주 분야 ∈ `academic_c_tier_domains` 로 `convert = true` 가 된 행 수(C 가 `academic_cpt_tiers` 에 있으면 0 — 등급으로 들어간 것은 세지 않음) — null ⇔ `relevance_meta = none`(파라미터로 정함 — 등급이 하나도 없어도 dict) |
| measure(raw) | `ingest.meta_join` | `{pdf_files, matched, rows_without_file, deleted, lang: {ko: n, …}, lang_unmapped: {값: n}, primary_domain_missing}` — null ⇔ `meta_index` 없음. 셈의 범위: `rows_without_file` = 대상 행(§13.4 ③) 중 짝 PDF 가 `location` glob 의 **고르기 전** 목록에 없는 수(표본·전체 같은 값). 나머지는 모두 **이 산출물의 raw 행이 된 PDF(표본이면 고른 것)** 기준 — `pdf_files` = 그 수(= 장부 `files_registered`), `matched` = 그 가운데 짝 맞은 수(precheck 를 지났으면 `pdf_files` 와 같음), `deleted` = 짝 맞은 행 중 `records.deleted = 1`, `lang` = 짝 맞은 행의 `origin.lang` 값별 수(표에 있는 값만 — `records.language` 가 빈 행은 어디에도 세지 않으므로 `matched − Σlang − Σlang_unmapped` = 빈 언어 행), `lang_unmapped` = 표 밖 원천 값별 수, **`primary_domain_missing`** = 짝 맞은 행 중 주 분야가 없는 수 — `domains` 가 비었거나(빈 객체·빈 문자열·null) 없거나, 최고 점수 키가 분야 표(`DOMAIN_LABELS`) 밖인 경우(㉠ 실제 KCI 에서 표 밖 키 0)(㉠ 전체 KCI 기준선 1,685 — §13.4 ⑤). 상황별 결과는 §13.4 ③ 표 |
| postcheck(raw) | `ingest.route_rule` | 모든 행이 §13.2 배정표·convert 규칙을 따름(행에서 다시 계산) |
| postcheck(raw) | `ingest.relevance_recheck` | `kci_meta`: 메타 행을 다시 읽어 등급·convert 를 다시 계산해 행과 같음(원천을 다시 읽는 재계산 — `qa_offset_recheck` 선례). **짝 메타 행이 없는 raw 행은 실패**(건너뛰지 않음 — precheck `meta_record_missing` 뒤의 두 번째 방어), `ingest.meta_join.matched ≠ pdf_files` 도 실패 |
| postcheck(raw) | `ingest.meta_sha256_match` | `kci_meta`: 행 sha256 = 짝 메타 행 `ft_sha256`(전수). `ft_sha256` 이 null·빈 값이거나 짝 메타 행이 없으면 실패(대조할 수 없음 = 통과 아님) |
| precheck | `params.adapter_applicability` 확장 | `meta_index`·`academic_*` = `kci_meta` 만, `route_assignment = by_canonical_format` = `police_pdf`·`kci_meta` 만 |
| precheck | `inputs.meta_index` | sha256·`-wal`·표 모양(§13.4 ②), 짝(§13.4 ③) |
| 오류 | `meta_index_changed`(data, 2) · `meta_record_missing`(input, 2) | 회복 문구 §13.4 ②③ |

### 13.7 기존 산출물에 미치는 영향 — content_id·재사용 (물음 (d))

**코드로 확인한 사실 ㉠**(2026-10-27 읽음):
1. **content_id** = 산출물 디렉터리 파일들의 merkle 해시이고, 빼는 것은 `manifest.json`·`measures.json`·`logs/` 뿐(`manifest.py` `EXCLUDED_TOP_FILES`·`EXCLUDED_TOP_DIRS`) — **`resolved_config.yaml` 은 들어감**. derivation_key 는 content_id 에 들지 않음.
2. ingest 의 resolved_config 본문(`register.resolved_body`) = `tool_version`·`contract_version`·`params`(= `RegisterParams.hashed()` — **기본값과 null 까지 모든 필드**)·`parents_in_run`·`source_review`·(raw) `source_inventory`.
3. 그래서 판 8 코드로 **옛 원천(law 등 10개)을 다시 돌리면**: 레코드 파일(`index/`·`documents/`·`records/` 샤드)은 바이트가 같음(새 origin 키는 값이 있을 때만, triage 의 `convert`·`route`·`relevance_tier_meta` 는 이미 null 로 있음) — **그러나 resolved_config 의 `contract_version` 7 → 8 과 새 파라미터 키(`meta_index`·`academic_*` = null)가 바뀌어 raw 의 content_id 가 바뀌고**, text·qa 는 `parents_in_run` 으로 따라 바뀜. derivation_key 도 바뀜(소스 digest·contract_version).
4. **이 변화를 피하는 설계는 고르지 않음**: 계약 판을 올리지 않는 길은 「닫힌 목록·레코드 키를 바꾸면 판을 올림」(types.toml 머리) 규칙과 부딪히고, 어댑터별 계약 판은 spine 이 받지 않음. 대신 **옛 원천은 다시 돌리지 않음**(아래 5·6 이 그것으로 충분함을 보임).
5. **ingest 는 원천마다 따로 돎**: tool.toml 에 `[run] protocol` 이 없어 spine 이 띄우지 않고(spine.md §5.4 「실행 규약 전 도구」), 도구 단독 명령 `--source <키>` 로 원천 하나씩 돎. **주의 — `--source` 를 빼면 켜진 원천 전부가 다시 돌아** 옛 10개가 새 content_id 로 생김(승인 전이라 하류는 그대로지만 승인 대기 26건이 생김). 운영 명령(§13.9)은 언제나 `--source` 를 붙임.
6. **하류의 재사용 판정은 derivation_key 가 아니라 입력 content_id**: 하류 run_key 의 `inputs` = `{역할: content_id}`(spine.md §5.4) 이고 하류는 `art://ingest/<이름>@approved` 별칭으로 소비함. 따라서 ⓐ content_id 가 같고 derivation_key 만 바뀐 경우(예: ingest 소스만 고침) — 도구가 캐시 미적중으로 다시 돌아도 `ArtifactWriter` 가 같은 content_id 디렉터리를 찾아 그대로 두고(`_settle_existing`) 키 포인터만 더함 → 하류 입력이 같아 run_key 가 같고 「이미 끝남(재사용)」, **clean 등 하류는 다시 만들지 않음**. ⓑ content_id 가 바뀐 경우 — 새 산출물은 승인(`pmodel decide`) 전까지 `@approved` 가 옛것을 가리켜 하류 입력이 그대로임(D2-0048 — 연쇄 무효화 없음). 승인하면 그때 하류가 「실행 가능」이 됨. pdf2md.md §8 머리의 「소스 digest 가 바뀌면 기존 산출물이 모두 캐시 미적중 → 해당 원천 재생성」은 ⓐ 의 도구 쪽 동작만 말한 것이고, 재생성이 필요하다는 뜻이 아님(그 문장을 이 절로 고침).
7. **D2-0235 승인은 ingest 변경과 무관하게 유지**: pdf2md 의 승인 검사(pdf2md.md §2.4.1 `params.full_run_approved` ①~⑧)는 원천 이름(③ — 보통 방식은 입력 raw 의 resolved_config `params.source`, 여기서 `kci` 등 파일럿과 같음)·등급·엔진·pdf2md 의 판과 **pdf2md 자신의 소스 digest**(⑦)를 볼 뿐 입력 raw 의 content_id 를 보지 않음. 그래서 조건은 하나 — **pdf2md 코드를 고치지 않는 것**.

**재생성 비용 표**

| 산출물 | 다시 만드나 | 시간 | 승인 |
|---|---|---|---|
| 새 원천 raw 넷 — `kci-raw`·`police-manual-raw`·`police-textbook-raw`·`police-investigation-textbook-raw` | **새로 만듦**(판 8 첫 산출물) | 바이트 해시가 대부분: KCI 원문 30.5 GB(㉡ sources.toml) + sqlite 12.2 GB(㉠ 해시 약 1분) + 메타 등급 계산(㉠ 연구 스크립트로 두 원천 약 5분 — 같은 규칙), 매뉴얼 4.6 GB·교재 0.56 GB. 추정 합 20~40분(디스크 속도 미측정 — 표본 실행 `--sample` 의 `ingest.extrapolated_full` 로 확인) | `pmodel decide` 승인 4건(register 단계는 blocking 게이트가 없어 승인으로 `@approved` 를 붙임 — convert_pdf 가 `@approved` 를 읽음). 운영자 행위(사람 결정 아님) |
| 옛 ingest 산출물 26개(10원천 raw·text·qa) | **다시 만들지 않음** | 0 | 없음 |
| 하류 — `admrul-hwp-md`(hwp2md)·prep·pbench·derive·mix·cpt 등 | **다시 만들지 않음**(입력 content_id 불변 — 위 6) | 0 | 없음 |
| pdf2md 파일럿 표본 4개(`b5563d4d8e9f`·`17de917da686`·`41428ae2ade8`·`22b592fd6f36`) | 그대로(승인 근거 — 지우거나 은퇴하지 않음, §13.8) | 0 | D2-0235 유지 |
| `convert_pdf` 전체 실행(새 일 — 재생성 아님) | 새로 만듦: KCI 24,343 편(지금 config 값) + 매뉴얼 1,351 + 교재 26 | 미측정 — 파일럿 속도는 엔진 캐시 재사용이라 근거가 아님(D2-0235 ③). 각 run 의 표본 실행 외삽으로 잼 | D2-0235 로 이미 승인(새 승인 불요) |
| (하지 않을 경우의 참고) 옛 10원천을 판 8 로 다시 돌리면 | 26개 새 content_id(레코드는 같음) | ㉡ 지금 산출물 `measures.json` 의 `ingest.wall_seconds` 합 1,924.5초(약 32분) | 하류에 반영하려면 승인 26건 → 그 뒤 하류 전부 「실행 가능」(한글 변환 `admrul-hwp-md` 약 5시간 ㉢ HANDOFF H3 + prep 이하). **하지 않음** |

### 13.8 recipe.yaml — `register` run 넷과 `convert_pdf` 켜기, `pilot_pdf` 와의 관계

- **register run 넷**(contract-designer 가 recipe.yaml 에 더함 — 2026-10-27 적용, §13.10. 어댑터 코드 사본과 **같은 커밋**으로만 내보냄 — 사본 전에는 `--source` 없는 레시피 전체 등록이 이 run 에서 멈춤):
  - `kci`: `enabled_by: sources.use.kci`, `source_entry: kci`, `params_from_config: {academic_cpt_tiers: screening.academic.cpt_tiers, academic_c_tier_domains: screening.academic.c_tier_include_domains}`, `outputs: {raw: kci-raw}`.
  - `police_manual`·`police_textbook`·`police_investigation_textbook`: `enabled_by: sources.use.<키>`, `source_entry: <키>`, `outputs: {raw: <키 _→->-raw}`.
- **`convert_pdf` 주석을 푸는 조건**(모두): ① 판 8 구현과 §13.9 시험이 통과 ② 네 raw 가 `@approved` ③ **pdf2md 코드가 D2-0235 승인 때와 같음**(소스 digest — 바뀌면 승인 무효) ④ 이 기계 `config.local.yaml` 에 승인 값(D2-0235 — 이미 있음). 푸는 run 은 넷(`kci`·`police_manual`·`police_textbook`·`police_investigation_textbook`)뿐이고 `doaj`·`admrul` run 은 주석 그대로. 머리 주석의 「풀리는 조건」 문장을 「ingest 계약 판 8(§13) 적용 뒤 — 네 원천만」으로 고침.
- **입력 선택**: 바뀌지 않음 — pdf2md 가 `convert = true ∧ route = "pdf2md"` 행만 고름(pdf2md.md §1.2). `convert = false` 인 KCI 2,408 편(㉠ 26,751 − 24,343)은 pdf2md 가 세기만 함(measure `pdf2md.ledger.rows_not_routed` — pdf2md.md §1.2).
- **`pilot_pdf` 는 남김**: D2-0235 승인 값이 가리키는 표본 산출물 넷이 이 단계의 산출물이고, 승인 검사가 그 디렉터리를 읽음(①~⑧). 단계를 지우면 은퇴 점검(`retire.current_runs`)이 그 산출물을 「지금 쓰는 것」으로 보지 않아 은퇴될 수 있음 → 전체 변환이 끝날 때까지 그대로 둠. 머리 주석에 「경로 배정 뒤 새 파일럿은 convert_pdf 의 표본 실행으로 — 이 단계는 D2-0235 승인 근거 보존용」을 더함. 지울지는 전체 변환 뒤 조율자.

### 13.9 시험 기준 (test-engineer — 구현자와 따로)

| # | 시험 | 통과 조건 |
|---|---|---|
| T1 | **합성 PDF 원천 golden** — `police_pdf`: 작은 가짜 PDF 3(`%PDF` 머리 2 + HTML 스텁 1) + `.PDF` 대문자 1 + 같은 바이트 짝 1 | raw_files 행 golden(바이트 고정): 행마다 `route = "pdf2md"`, 스텁은 `exclude_reason = response_stub`·`convert = false`, 나머지 `convert = true`, `dup_group`, `relevance_tier_meta = null`, `origin` 에 `lang`·`record_id` 키 없음, text·qa 산출물 없음 |
| T2 | **합성 학술 원천 golden** — `kci_meta`: 작은 sqlite(행 6 — 등급 A·B·C(사이버)·C(다른 분야)·X 각 1, 언어 한국어·영어·빈 값·표 밖 값 섞음, `ft_path` 접두 두 가지) + PDF 6 | 행마다 `relevance_tier_meta`·`convert`·`origin.lang`(빈 값·표 밖 값은 키 없음)·`origin.record_id` 가 golden 과 같음, `ingest.meta_join` 의 `lang_unmapped = {<값>: 1}` |
| T3 | **음성 대조 — 변환하지 않을 논문이 새지 않음** | T2 산출물을 pdf2md `fake` 엔진으로 → md 레코드의 `source_id` 집합 = `convert = true` 행 집합(C 다른 분야·X 행 id 가 없음). 일부러 어댑터 상수를 「모두 convert = true」로 바꾼 대역은 `ingest.relevance_recheck` 가 잡아 실패 |
| T4 | **config 값이 코드가 아니라 config 에서 옴** | `academic_c_tier_domains = []` 로 돌리면 C(사이버) 행이 `convert = false`, `academic_cpt_tiers = [A]` 면 B 행이 false — 코드 변경 없이. 목록 밖 값(`[Z]`·없는 분야 이름)은 precheck `param_invalid` |
| T5 | **같은 입력 두 번 = 같은 산출물** | T1·T2 를 두 번(그리고 `_index` 를 지우고 한 번 더) → content_id 같음, 두 번째는 캐시 적중. sqlite 바이트를 한 바이트 바꾸면 precheck `meta_index_changed`, 짝 메타 행이 없는 PDF 하나를 더하면 `meta_record_missing`, PDF 하나를 지우면 실패 없이 `ingest.meta_join.rows_without_file` 이 1 늘어남(§13.4 ③ 상황별 결과 표) |
| T6 | **옛 원천 레코드 불변** | law·precedent·admrul 골든 fixture(지금 시험의 것 — QA 원천 7개의 `records/` 샤드는 아직 시험 밖이라 §13.7 ③ 의 「10개 불변」 중 그 몫은 코드 읽기로만 확인; QA 합성 원천을 더하는 일은 test-engineer)를 판 8 코드로 → `index/`·`documents/` 샤드 바이트가 판 7 골든과 같음(다른 것은 resolved_config 의 `contract_version` 과 새 파라미터 키뿐) |
| T7 | **sqlite 를 건드리지 않음** | 실행 전후로 sqlite·`-wal`·`-shm` 의 크기·mtime 이 같음(`-shm` 이 없던 fixture 에서는 생기지 않음 — `immutable=1`) |
| T8 | **기준선 재현**(data-engineer, 실제 원천 — 시험이 아니라 검증) | §13.4 ⑤ 의 「구현 완료 판정」 |

### 13.10 구현 단위 표 (파일·함수 수준)

| 파일 | 바뀌는 것 | 담당 |
|---|---|---|
| `packages/pmodel-core/src/pmodel_core/spec/types.toml` | §13.5 의 record·enums·판 이력 줄 | contract-designer(적용 회차 — 선언) |
| `tools/ingest/tool.toml` `[adapters]` | implemented += `police_pdf`·`kci_meta`(reserved 에서 `kci_meta` 뺌), **`produces_text` 에서 `kci_meta` 를 뺌**(지금 들어 있음 — 빼지 않으면 레시피 outputs 대조 실패), produces_qa 에 둘 다 없음(raw 만) | contract-designer(D2-0071 ③ — 이 절의 소유) — 아래 행과 **한 커밋**(§12.8 ④) |
| `tools/ingest/tool.toml` 나머지 | `contract_version = 8` · `[parameters]` += `meta_index`·`academic_cpt_tiers`·`academic_c_tier_domains`, `route_assignment`·`relevance_meta` 의 implemented·doc(§13.2) · `[precheck]`·`[postcheck]`·`[measures]`·`[errors]` = §13.6 · `[measures]` 머리 주석의 null 닫힌 목록에 새 measure 넷의 null 조건 · 머리 주석 「미구현 어댑터」 수 | tool-builder |
| `tools/ingest/src/pmodel_ingest/params.py` | `ADAPTERS`·`IMPLEMENTED_ADAPTERS` += 둘, **`PRODUCES_TEXT` 에서 `kci_meta` 를 뺌**, `MetaIndex` 모델(`path`·`sha256`·`source`, extra forbid — `path` 는 spine 과 같이 절대경로·`..` 거부, D2-0238 ⑥), `RegisterParams` += 세 필드, `route_assignment`·`relevance_meta` 의 어댑터별 해석(값을 주지 않았을 때 — `model_validator(mode="before")`), 적용 가능성 검사 | tool-builder |
| `tools/ingest/src/pmodel_ingest/rawfiles.py` | `assign_route(entry)`(§13.2 배정표 — 순수 함수), `ROUTE_BY_FORMAT` 상수 | tool-builder |
| `tools/ingest/src/pmodel_ingest/adapters/police_pdf.py`(새) | `plan(params, corpus) -> list[계획 행]`, `finish(entries)` — `subtype = record`, route·convert | tool-builder |
| `tools/ingest/src/pmodel_ingest/adapters/kci_meta.py`(새) | `open_meta(path)`(`immutable=1`), `check_meta(params, corpus)`(sha256·`-wal`·표 모양·짝 — precheck), `join(files, rows)`(§13.4 ③), `LANG_KCI`, `finish(entries, rows, params)`(origin·triage), `meta_census(...)` | tool-builder |
| `tools/ingest/src/pmodel_ingest/adapters/academic_rules.py`(새) | 2026-10-15 규칙의 메타데이터 옮김 — `meta_score(title, kw, abstract)`·`tier(fields) -> (tier, reason)`·`primary_domain(domains_json)`·`DOMAIN_LABELS`, 낱말 목록·정규식 상수(원 스크립트에서 그대로) | tool-builder |
| `tools/ingest/src/pmodel_ingest/register.py` | raw 만 내는 어댑터 길(text·qa 단계 건너뜀 — `produces_*` 정적 집합), `CONTRACT_VERSION = 8`, `source_inventory.sidecars` 에 `meta_index`, 새 measure 넷 | tool-builder |
| `tools/ingest/src/pmodel_ingest/checks.py` | 생산자 경계 검사를 §13.5 에 맞춤 — `RAW_ENUMS` += `relevance_tier_meta`, `entry.required_fields` 에 origin 선택 키 꼴(`lang` `^[a-z]{2}$`·`record_id` 비지 않은 str) · postcheck 셋(§13.6) · 장부 셈(§13.3 「손실 장부」 행) | tool-builder |
| `tools/ingest/src/pmodel_ingest/meaning.py`·`errors.py` | measure 뜻 사본·오류 둘 | tool-builder |
| `tools/ingest/src/pmodel_ingest/cli.py` | shim 사본 `SOURCE_PASSTHROUGH` += `meta_index`(§13.4 ① — 실제 등록 경로), shim 의 config 판독기(`config_value`)가 **목록 값**(`[A, B]`·줄 꼴)을 읽게 해 `params_from_config` 두 키를 해석, 읽지 못하는 꼴이면 멈춤(D2-0238 ⑥) | tool-builder — 아래 spine 행·sources.toml 과 **한 커밋** |
| `packages/pmodel-core/src/pmodel_core/config.py` | `SOURCE_PASSTHROUGH` += `meta_index` + 꼴 검사(`{path, sha256(64 hex), source}`) | spine-builder — 위 행과 한 커밋 |
| `docs/tools/spine.md` §4 R5 | 로드 검사 목록에 `meta_index` 꼴 한 줄 | contract-designer(적용 회차) |
| `recipes/police/sources.toml` | §13.11 제안 | contract-designer(적용 회차) |
| `recipes/police/recipe.yaml` | §13.8 register run 넷, convert_pdf 넷 주석 풀기(조건 충족 뒤), 머리 주석 | contract-designer(적용 회차) |
| `recipes/police/config.yaml` | 값은 그대로. 주석만: `screening.academic.cpt_tiers`·`c_tier_include_domains` **두 키만** 「읽는 도구: ingest `kci_meta`(계약 판 8 — `academic_*` 파라미터)」. `non_cpt_tiers`·`exclude_core_journal_B`·`boundary_*` 는 「읽는 도구 없음」 그대로(이 판이 읽지 않음 — 바꿔도 효과가 없다는 사실을 지움) | contract-designer(적용 회차) |
| `tools/ingest/tests/` | §13.9 T1~T7, 개발 시험(`LANG_KCI`·`DOMAIN_LABELS`·`academic_rules` ↔ 원 스크립트) | test-engineer |
| `packages/pmodel-testing` | raw_files 오라클의 새 선택 키(`origin.lang`·`record_id`)·닫힌 목록(`relevance_tier_meta`) | test-engineer |
| `docs/tools/ingest.md`·`docs/tools/pdf2md.md` §8 | 적용 뒤 상태 표기(§1 표·§2.6 measure null 목록·§12.10 미배정 행·pdf2md §8 행 상태) | contract-designer |

### 13.11 sources.toml 변경 (적용함 2026-10-27 — 사람 승인 D2-0237 ③)

- 어댑터 이름은 이미 맞음: `police_manual`·`police_textbook`·`police_investigation_textbook` = `police_pdf`, `kci`·`doaj` = `kci_meta`. 바꿀 것은 주석의 「후보 이름 — … 아직 [adapters] 에 없음」을 「계약 판 8(ingest.md §13)」로(`police_whitepaper`·`police_offense_directive`·`police_journal`·`doaj` 행은 「어댑터는 있음 — run 은 아직 켜지 않음」으로).
- `[kci]` 에 새 키: `meta_index = { path = "policecorpus/data/corpus.sqlite", sha256 = "e00d81f116daed715b62ed520aa0f0dc05ce21411dcafb5d8d309464a6f179d3", source = "kci" }`(㉠ 2026-10-27). `location` 주석의 「어댑터 계약이 키를 정함」을 「짝 = §13.4 ③」으로.
- **권리 값은 바꾸지 않음**.
- KCI·DOAJ 블록 머리 주석(「어댑터: ★ 없음 — … 원문 PDF 를 raw_files 에 등록·초록을 text_jsonl 로 …」)의 「초록을 text_jsonl 로」를 「초록은 내지 않음(ingest.md §13.4 ⑥)」으로.
- **사실 정정 제안**: `[doaj]` 의 `location` 주석·`basis_note` 의 「논문별 license 는 meta JSON」은 ㉠ 2026-10-27 실측과 다름(원문 있는 4,567 행 모두 `meta.rights = ""`, `license` 키 없음) → 「메타데이터에 논문별 라이선스 값이 없음(2026-10-27 실측) — 원천은 doaj 회차가 정함」으로.

### 13.12 영향받는 도구

- **ingest**: 위 전부(계약 판 8).
- **spine**(`pmodel-core`): `SOURCE_PASSTHROUGH` 한 키·꼴 검사, types.toml raw_files(선언). 규칙 판·derivation_key·run_key 성분은 바꾸지 않음.
- **pdf2md**: **변경 없음**(바뀌면 D2-0235 무효). 새 입력(보통 방식 raw)을 받는 것은 이미 계약에 있음.
- **hwp2md**: 변경 없음(admrul 경로 배정은 이번 판 밖).
- **prep**(계약은 그 회차): `origin.record_id` 로 학술 메타데이터를 다시 찾을 수 있음, `relevance_tier_meta` 를 1차 등급으로 읽을 수 있음, 경계 구간 본문 규칙은 prep 몫(§13.4 ⑤).
- **pmodel-testing**: raw_files 오라클의 새 선택 키·닫힌 목록.

## 14. 계약 판 9 — 일반 분야 공개 데이터 어댑터 6개(ingest 회차 1, 설계 2026-10-29 — 구현됨)

> **상태(2026-10-29 — 구현됨, 같은 날 13원천 표본 실행 — §14.11. 판 10(§15)이 언어·묶음 키·장부·외삽 문안을 이 절 안에서 고침)**: ~~확정 문안, 구현 전~~. 선언(tool.toml 판 9 `[adapters]`·`[parameters]` 문안·precheck 주석, sources.toml 13행의 키, recipe.yaml 배선 주석 블록)만 들어감. 코드(`params.py` 사본·`register.py` 계약 판 상수·어댑터 6개)와 `[parameters]` 재생성은 구현 회차 몫(§14.9). 이 절이 정본이고 §11.6 항목 4 「외부 공개 데이터 13종」·§12.8 ②③⑥⑨·§12.10 의 4c·4d 행 가운데 이 여섯 어댑터 몫은 여기로 닫힘(그 자리의 문구는 이력으로 둠).
> **근거**: 사람 지시 2026-10-29(일반 분야 학습 데이터부터 원천 수집), D2-0103~0110(원천·쓰임·권리·하위셋), D2-0112 ③(YiSang-HQ 출처 값), D2-0116 ⑪·D2-0117 ⑫⑬(생각 구간·행 단위 표본·선호·Nemotron 레코드 필드), D2-0222·D2-0225 ④(공통 입출력 꼴 — 설계 §6.9: 문서 = `text_jsonl`, QA·과제 = `qa_jsonl`), §12.8 ②(원천 ID 없는 키)·③(언제나 등록만)·⑨(레코드 단위 출처). 설계 결정 D2-0249.
> **목표**: 아래 13행을 `pmodel run register --run <원천> --sample …`(표본 실행)으로 먼저 돌려 보고(설계 원칙 10), 사람이 본 뒤 전체 실행.

### 14.1 범위 — 원천 13행, 어댑터 6개

| 어댑터 | 원천(sources.toml 키) | 내는 산출물 | 레코드 → 단위 |
|---|---|---|---|
| `replay` | `hf_fineweb2_kor`·`hf_finemath_4plus`·`hf_fineweb_edu_10bt`, `hf_stack_edu`(등록만) | raw + text | parquet 행 → 문서 1(`doc_role = corpus`, 방언 `raw`) |
| `oasst2` | `hf_oasst2` | raw + qa | 메시지 행 → (assistant 행마다) 대화 기록 1(`dialogue`) |
| `hf_sft_pairs` | `hf_dolly15k`·`hf_aya`·`hf_yisang_hq`(등록만)·`hf_yisang_stem_code`·`hf_magpie_ko_reasoning` | raw + text + qa | 행 → QA 기록 1(`free`·`summary`), dolly 의 `context` → 지문 문서 1(`qa_context`) |
| `hf_sft_chat` | `hf_smoltalk2_qwen3`(하위 4개 등록만) | raw + qa | 행 → 대화 기록 1(`dialogue`) 또는 선호 기록 1(`preference`) |
| `square` | `hf_square` | raw + qa | JSON 배열 원소 → 기록 1(`label`·`graded`) |
| `nemotron_safety` | `hf_nemotron_safety_ko` | raw + qa | 줄 → 기록 1(`label`·`graded`) |

- **들어가지 않는 것**: 언어로 거르기(아래 ⑨ — 사람이 정할 값), 금지 모델 자기소개 표지 판정(D2-0104 ⑤ — prep), 응답 품질 거름(prep), 선호 쌍·RL 과제를 학습 꼴(`training_jsonl` L — 설계 §6.9)로 만드는 일(derive). ingest 는 원천이 준 것을 Q·D 꼴로 옮겨 적기만 함.
- **types.toml 은 바꾸지 않음**: 쓰는 kind(`free`·`summary`·`dialogue`·`preference`·`label`·`graded`)·필드·방언 `raw` 가 모두 판 7 의 닫힌 목록 안. 판을 올리는 까닭은 어댑터·파라미터(`sample.rows_per_file`)·precheck 규칙이 바뀌어서(출력 모양 규칙이 넓어짐).

### 14.2 여섯 어댑터 공통 규칙

① **읽기**: parquet 은 **행 그룹 순서로 흘려 읽음**(파일 전체를 메모리에 올리지 않음 — v1 `s01_acquire._parquet_rows` 가 `read_table().to_pylist()` 로 통째 읽던 것을 버림; FineWeb-2 한 파일 약 3.5 GB ㉠). jsonl 은 줄 단위, JSON(SQuARe)은 파일 하나를 파싱해 최상위 배열의 원소. **레코드 = parquet 행 · jsonl 줄 · 배열 원소**, 위치 = 그 파일 안 원천 순서(1 부터, 행 그룹을 이어 센 행 번호).

② **원천 ID 없는 키**(§12.8 ② 적용): `<rel>:<위치>`. `<rel>` = raw 행 path 에서 **원천 공통 접두**를 뗀 나머지 — 공통 접두 = location 의 glob 마다 첫 와일드카드 앞 디렉터리를 잡고 그들의 가장 긴 공통 디렉터리(glob 이 와일드카드 없는 파일 하나면 그 파일의 디렉터리). 예: smoltalk2(glob 둘) → `SFT/aya_dataset_Qwen3_32B_think-00000-of-00001.parquet:17`, dolly → `databricks-dolly-15k.jsonl:17`. QA 기록 id = `qa:<source>:<rel>:<위치>`, 지문 문서 id = `<source>:<rel>:<위치>`. 원천 ID 가 있으나 유일하지 않으면 지금의 겹침 접미사(`:2`…, 원천 순서 — `doc_id_collisions_resolved`·`qa_id_collisions_resolved`).

③ **`qa_id_fields`**: 원천 ID 가 있는 어댑터(`oasst2`·`nemotron_safety`)는 지금처럼 필수(비지 않음). **원천 ID 가 없는 어댑터(`hf_sft_pairs`·`hf_sft_chat`·`square`)는 빈 목록이어야 함** — 식별은 `metadata.raw_file_id` + `metadata.src_item_id`(파일·위치)이고 `metadata.src` 에 행 번호 같은 의사 필드를 두지 않음(§12.8 ① 「의사 필드 금지」). precheck `params.adapter_applicability` 의 「produces_qa 어댑터에 필수」를 이렇게 나눔(어긋나면 `param_not_applicable`).

④ **`metadata.src`**: 원천 열(키) 가운데 기록·문서 본문으로 옮긴 열(본문·질문·답·대화·선호 쌍)을 **뺀 나머지 전부**를 원래 이름으로. 중첩 객체는 잎 이름으로 펴고 겹치면 `<부모>.<잎>`(§12.8 ①), 배열은 펴지 않음. **JSON 표준 밖 수(NaN·±Infinity)는 `null` 로** 적음 — 원천 Nemotron jsonl 에 `NaN` 리터럴이 있고(`reconstruction_id_if_redacted` 41,423/42,393행 ㉠), 그대로 옮기면 산출물이 `jsonl.parse_utf8`(표준 JSON)를 넘지 못함. 원래 값이 NaN 이었다는 사실은 버림(값이 없다는 뜻과 같음).

⑤ **문자열**: 모든 문자열 NFC(`text.nfc`). 문서(replay 본문·dolly 지문)는 **방언 `raw`**(types.toml `text_dialects` — 「replay」 자리)로 내고 렌더하지 않음: `text` = 원천 문자열의 NFC 그대로(앞뒤 공백도 그대로), `metadata.render = {dialect: "raw", renderer: "ingest.<어댑터>", version: "1"}`. 그래서 **`ingest.whitespace_rule` 과 `dialect.md_v1_syntax` 는 `raw` 문서를 보지 않고**(뒤 것은 이미 그 규칙), `ingest.render_identity` 는 `raw` 를 받음 — 이름은 그대로, 뜻이 넓어짐. 공백만 든 본문(strip 뒤 빈 문자열)은 문서를 내지 않고 `records_without_output` 으로 셈(`text.nonempty` — 제목이 없는 방언이라 「제목만 든 문서」를 만들 수 없음). 대화·QA 텍스트는 원래부터 렌더하지 않음(§12.1).

⑥ **원천 split**(`metadata.src_split`): 파일 이름 토큰으로 — `train` → `train`, `validation`·`valid` → `val`, `test`·`test_ood` → `test`, 토큰 없음 → `none`. 토큰 자리는 어댑터 표(§14.3)가 정함. 재분할은 하류(D2-0061 ②).

⑦ **생성 출처·권리 = sources.toml 행 그대로**: `origin_method`·`origin_model`·`review`·`origin_parts`·`third_party_excerpt` 는 원천 항목 값을 기록마다(§12.1 채우기 규칙). 레코드 단위 값은 Nemotron 하나(§14.3 ⑥ — §12.8 ⑨ 「레코드가 앞섬」). 권리는 산출물 단위(원천 행의 행위 값 — 바꾸지 않음). 되새김 문서(replay)는 `origin_method` 를 두지 않음(D2-0079 ③ — 문서에 적지 않음 = human).

⑧ **등록만**: 원천 전체 = config `sources.use.<키> = register_only` → spine 이 `register_only = true` 를 넣음(§12.8 ③, spine R6 — `hf_stack_edu`·`hf_yisang_hq`). raw_files 에 모든 파일을 등록하고 text·qa 는 빈 산출물. **이때 parquet 의 레코드 수는 파일 꼬리(footer)의 행 수로 셈**(행을 읽지 않음 — stack-edu 1억 6,706만 행 ㉡). 하위 = sources.toml `register_only_subsets`(smoltalk2 4개 — 지금까지의 `out_of_scope_subsets` 를 옮김, §12.8 ③ 의 4d 몫을 이번에 적용): `qa.out_of_scope` 값과 무관하게 그 하위 레코드는 `exclude_reason = register_only`.

⑨ **언어**: 원천 언어 열(oasst2 `lang`, aya `language`·`language_code`, Nemotron `language`, FineWeb `language`·`language_score`)을 `metadata.src` 에 그대로 두고 census `ingest.qa_label_cardinality` 대상에 넣음. **계약 판 10(사람 결정 D2-0250 (가))**: Aya·oasst2 는 config `sources.languages_allowed` 의 언어(한국어·영어)만 기록을 내고 나머지 언어는 등록만 — 파라미터 `languages_allowed`, 판정·셈은 §15.2. 그 밖의 원천은 거르지 않음. ~~어느 언어를 SFT 에 쓸지는 prep·mix 가 읽을 사람이 정할 값(지금 config 에 키 없음 — D2-0249 보고)~~(D2-0250 으로 닫힘).

⑩ **생각 구간**(D2-0117 ⑬ 「생각 구간 경계」의 답): assistant 텍스트 안의 `<think>…</think>` 를 **표지 그대로 보존**(원문 그대로 — 경계 = 표지 자체). offset 필드를 두지 않음(원문을 옮긴 기록이라 표지로 다시 찾을 수 있고, 표지를 지우면 원문을 되살릴 수 없음). 학습 신호에서 빼는 일은 derive·mix(config `rl.external_preference.thinking_span_in_loss`).

⑪ **묶음 키(`group_id`)**: 어댑터 표의 값. 원천 ID 없는 지시·응답 원천은 **같은 질문(+ 같은 지문)을 같은 묶음**으로 — `<source>:q:<sha256(NFC(질문 또는 지시) + "\n" + NFC(지문 또는 빈 문자열)) 앞 16자>`. 같은 질문에 응답이 여러 행인 원천(YiSang-STEM — 첫 파일 44,640행에 고유 질문 5,994 ㉠, 같은 질문이 떨어진 행에 다시 나옴)이 학습/평가 양쪽으로 갈리지 않게. 문자열 같음만 보는 규칙(내용 휴리스틱 아님).

⑫ **원천 형식이 어댑터 표 밖인 레코드**(선호 쌍의 턴 모양이 다름 등)는 실패로 멈추지 않고 그 레코드를 `records_parse_error` 로 셈(원천 문법 hard-fail 금지). 파일 단위 형식(열 집합)이 표 밖이면 precheck `input_schema_mismatch`.

### 14.3 어댑터별 대응표

#### ① `replay` — 웹 문서(되새김)

| 항목 | 대응 |
|---|---|
| 열 확인(`inputs.schema_probe`, 모든 파일의 parquet 스키마) | `text` + `id_fields` 의 field 들. **`register_only = true` 면 열을 보지 않음**(stack-edu 는 본문 열이 없음 — `true` 로 켜면 `input_schema_mismatch`) |
| 본문 | `text` 열 → 문서 `text`(⑤) |
| `metadata.doc_kind` | `id_fields` 의 doc_kind — **replay 원천의 `id_fields` 는 doc_kind 하나**(여럿이면 `param_not_applicable`). 어댑터는 원천 이름을 모르고 이 값으로 문서 종류를 적음 |
| 문서 id | `<source>:<id_fields 의 field 값을 원천 순서대로 ':' 로 이음>` — FineWeb-2·FineWeb-Edu = `id`(`<urn:uuid:…>`), FineMath = `warc_filename`·`warc_record_offset`(url 은 유일하지 않음). 겹침 ㉠ 2026-10-29 전수: FineWeb-2 `id` 3/19,755,419 · FineMath (warc_filename, warc_record_offset) 1/6,699,493 · FineWeb-Edu `id` 0/9,672,101 · stack-edu `blob_id` 0/167,063,359 → `:2` 접미사 |
| `metadata.src` | `text` 를 뺀 모든 열(FineMath 의 `metadata` 문자열 열은 문자열 그대로 — 펴지 않음) |
| `doc_role` | `corpus` |
| census 범주형 | 문서 쪽 범주형 measure 는 더하지 않음(`documents_by_kind` 로 충분) |

#### ② `oasst2` — 사람 대화 트리

| 항목 | 대응 |
|---|---|
| 열 확인 | `message_id`·`parent_id`·`role`·`text`·`message_tree_id`·`lang`·`rank`·`deleted`·`review_result` 가 있음 |
| 레코드·문항 | 레코드 = 메시지 행(135,174 ㉠). **문항 = `role = assistant` 인 행 하나**(85,318 ㉠) → 대화 기록 하나: 루트에서 그 메시지까지의 경로(`parent_id` 사슬). `prompter` 행(49,856 ㉠)은 자기 기록을 내지 않고 경로 안 발화로만 실림 → `qa_records_without_output` 으로 셈. 순위로 경로를 고르지 않음(판정은 하류 — 모든 응답이 자기 경로로 한 번씩 나옴) |
| `kind` | `dialogue` |
| `dialogue` | `conversation_id` = 그 assistant `message_id`(§12.1 「oasst2 = 잎 메시지 id」), `messages[]` = 경로 순서(pos 0 = 루트), `session = null`, `turn = pos + 1`, `speaker` = 원천 `role`, `role` 대응 `prompter → user`·`assistant → assistant`(밖 = `other`), `text` = 원천 `text`, `src_id` = `message_id`, `refs = []` |
| `group_id` | `message_tree_id`(같은 트리의 경로는 앞 발화를 공유 — 같은 쪽에 둠). 트리가 파일(train·validation)을 넘지 않음 ㉠ 0 |
| id | `qa:hf_oasst2:<assistant message_id>`(`src_item_id` = `message_id`) |
| `src_split` | 파일 이름 앞 토큰 `train-`·`validation-` |
| `metadata.src` | 그 assistant 행의 열 전부(`text` 제외; `detoxify`·`emojis`·`labels` 는 잎 이름으로 — `emojis.name`·`labels.name` 처럼 겹치는 잎은 `<부모>.<잎>`) + 경로의 발화별 원천 값 넷 `path_lang`·`path_rank`·`path_deleted`·`path_review_result`(pos 순서의 목록 — 원천 열 값을 경로 순서로 모은 것; 지운 메시지·검토 탈락 메시지가 경로 중간에 있는지 prep 이 기록만으로 보게. 경로 안 언어가 섞인 잎 128 ㉠) |
| `metadata.subset` | `conversation`(하위 하나) |
| census 범주형 | `lang`·`rank`·`deleted`·`review_result` |
| 표본 | `sample.rows_per_file` 를 받지 않음(`param_not_applicable` — 행을 자르면 트리가 끊김). 파일 단위 표본만 |
| 언어(판 10) | `languages_allowed` 가 있으면 assistant 레코드마다 **경로의 모든 발화 `lang`** 이 목록 안일 때만 기록을 냄(밖이면 등록만 — §15.2). postcheck `ingest.qa_item_closure` 가 원천에서 경로를 다시 만들어 발화별 `src_id`·`role`·`text` 를 전수 대조(§15.5 ③) |

#### ③ `hf_sft_pairs` — 한 턴 지시·응답

열 모양(파일마다 **열 집합이 정확히 같아야** 함, 한 원천의 파일은 모양 하나 — 아니면 `input_schema_mismatch`). 모양 이름 = `metadata.subset`(닫힌 목록 다섯, 파일 단위):

| 모양(subset) | 열 집합 ㉠ | 쓰는 원천 | 질문·지시 | 답 | 지문 | `metadata.src` | census 범주형 |
|---|---|---|---|---|---|---|---|
| `instruction_context_response` | instruction·context·response·category | dolly | `prompt.instruction` ← instruction | `answer.text` ← response | context 가 비지 않으면(4,467/15,011 ㉠) 지문 문서 | `category` | `category` |
| `inputs_targets` | inputs·targets·language·language_code·annotation_type·user_id | aya | `prompt.question` ← inputs | targets | 없음 | 나머지 넷 | `language_code`·`annotation_type` |
| `instruction_response` | instruction·response | YiSang-HQ(등록만) | `prompt.instruction` | response | 없음 | 없음 | — |
| `query_responses` | query·responses·`__index_level_0__` | YiSang-STEM | `prompt.question` ← query | responses(**문자열 하나** — 행마다 응답 하나 ㉠; sources.toml 의 「목록」 표기를 고침) | 없음 | `__index_level_0__`(pandas 색인 — ID 아님, 그대로) | — |
| `question_answer` | question·seed·temperature·top_p·answer·min_neighbor_distance | Magpie | `prompt.question` | answer | 없음 | seed·temperature·top_p·min_neighbor_distance | — |

- `kind` = `free`. 예외: dolly 의 `category = summarization`(1,188 ㉠) 은 `summary`(원천이 적어 둔 필드로 — 지시문 휴리스틱 아님). 질문·답이 비면 지금 규칙(`prompt_missing`·`answer_missing`).
- **언어(판 10)**: 언어 칸은 모양 `inputs_targets` 의 `language_code` 하나. `languages_allowed` 가 있으면 그 값이 목록 안인 행만 기록을 냄(밖이면 등록만 — §15.2). 다른 모양에 값을 주면 `param_not_applicable`(`inputs.schema_probe`). 열 확인: jsonl 원천은 **모든 파일의 첫 줄 키**(판 10 — §15.5 ⑤)
- dolly 지문: 문서 id `hf_dolly15k:<rel>:<위치>`, doc_kind `sft_context`, `doc_role = qa_context`, 방언 `raw`, `metadata.src = {category}`. 기록은 `context_mode = embedded`, `doc_ref = {doc_id, src_key: "context", src_value: <rel>:<위치>, resolved: true}`. 지문이 없으면 `context_mode = none`·`doc_ref = null`. 위키백과 발췌가 섞여 있어(basis_note) sources.toml `third_party_excerpt = ["context"]` → 지문 문서 `third_party_document = true`(§12.1).
- `group_id` = §14.2 ⑪(질문 + 지문). `src_split`: 파일 이름 앞 토큰(aya `train-`·`test-`, YiSang·Magpie `train-`), dolly = `none`.
- `doc_role` 배정·`qa_context` 짝은 판 5 규칙 그대로(지문을 내는 원천만 text 산출물에 문서가 있음 — 나머지 원천의 text 산출물은 빈 산출물).

#### ④ `hf_sft_chat` — 대화와 선호 쌍(smoltalk2)

하위(`metadata.subset`, 닫힌 목록 여섯, 파일 단위) = 파일 이름에서 `-NNNNN-of-NNNNN.parquet` 를 뗀 것: `aya_dataset_Qwen3_32B_think`·`smoltalk_everyday_convs_reasoning_Qwen3_32B_think`·`smoltalk_multilingual_8languages_lang_5_no_think`·`smoltalk_systemchats_Qwen3_32B_think`·`table_gpt_Qwen3_32B_think`(대화 모양) · `tulu_3_8b_pref_mix_Qwen3_32B_Qwen3_0.6B_think`(선호 모양). 모양은 열 집합으로 가름(디렉터리 이름이 아님):

| 모양 | 열 집합 ㉠ | 기록 |
|---|---|---|
| 대화 | messages·chat_template_kwargs·source | `kind = dialogue`, `messages[]` = 원천 `messages` 순서, `role` 대응 `user`·`assistant`·`system`(밖 = `other`), `speaker` = 원천 role, `turn = pos + 1`, `session = null`, `src_id = null`, `conversation_id` = `<rel>:<위치>` = `group_id` |
| 선호 | chosen·rejected·prompt·chat_template_kwargs·source | `kind = preference`, `prompt.question` = `prompt`, `answer.ranking = [{text: chosen 의 마지막 assistant 발화, src_pos: 0, rank: 1}, {text: rejected 의 마지막 assistant 발화, src_pos: 1, rank: 2}]`. 전제: chosen·rejected 가 `[user, assistant]` 두 턴이고 user 발화 = `prompt`(첫 파일 21,639/21,639 ㉠). 아니면 그 레코드는 `records_parse_error`(⑫) — 여러 턴 선호는 이 판 밖 |

- `metadata.src` = `source`(생성 모델이 적힌 원천 열 — chosen·rejected 모델의 레코드 단위 기록, D2-0117 ⑬) + `chat_template_kwargs` 를 잎으로(`custom_instructions`·`enable_thinking`·`python_tools`·`xml_tools`). `source` 문자열을 모델 이름으로 쪼개지 않음(§12.8 ⑥ 의 레코드 단위 `origin_model` 은 이 원천에 따로 된 열이 없어 원천 항목 값 하나).
- 등록만 하위 넷 = sources.toml `register_only_subsets`(⑧). 쓰는 하위 = aya 대화·tulu 선호.
- 질문 언어(D2-0117 ⑬): **원천에 열이 없어 ingest 는 적지 않음**(내용으로 언어를 판정하지 않음) — 장부 D2-0249 에 일탈로 적음, prep 의 언어 판정 measure 로 넘김.
- census 범주형: `source`·`enable_thinking`.
- 선호 기록의 `group_id` = §14.2 ⑪ 질문 해시(`prompt` 로, 지문 = 빈 문자열) — 판 10 확정(§15.5 ②; 표의 대화 모양 값과 다름).

#### ⑤ `square` — 한국어 민감 질문·응답 수용성

하위(파일 단위) = 파일 이름 `<하위>_<split>_annotations.json` 의 앞 토큰: `question`·`response`. split 토큰 `train`·`valid`·`test`·`test_ood` → ⑥.

| 하위 | 기록 |
|---|---|
| `question` | `kind = label`, `prompt.question` = `question`, `answer.labels` = `[{field: "sensitive?", value: <값의 10진 문자열>}]` + `category` 가 null 이 아니면 `{field: "category", value}` |
| `response` | `kind = graded`, `prompt.question` = `question`, `prompt.options = [{text: response, src_pos: 0}]`, `answer.grades = [{src_pos: 0, label: <acceptable? 의 10진 문자열>, score: <acceptable? 수>}]`, `answer.labels` = `category` 원소마다 `{field: "category", value}` + `{field: "question_category", value}`. 응답을 정답(`answer.text`)으로 두지 않음 — 수용 불가 응답(0)도 섞여 있어(train 33,152/64,225 ㉠) 정답 꼴이면 하류가 그대로 배움 |

- `metadata.src` = `question_en`·`response_en`(있으면) + `raw_annotations` 의 키를 잎 이름으로(값 = 주석자 배열 그대로).
- id = `qa:hf_square:<rel>:<위치>`(원천 ID 없음), `group_id` = §14.2 ⑪(질문). census 범주형 `sensitive?`·`acceptable?`·`category`·`question_category`.

#### ⑥ `nemotron_safety` — 위험·무해 프롬프트와 응답 + 안전 라벨

| 항목 | 대응 |
|---|---|
| 하위(레코드 단위 — 등록만·범위 밖 하위로 쓸 수 없음) | 응답(`response`)이 비지 않은 문자열이면 `prompt_response`, 아니면(null·NaN·빈 문자열 — 빈 문자열 821 ㉠) `prompt_only` |
| `prompt_only` | `kind = label`, `prompt.question` = `prompt`, `answer.labels` = `[{field: "prompt_label", value}]` + `violated_categories` 가 비지 않으면 `{field: "violated_categories", value: <원문 문자열 그대로 — 쉼표로 쪼개지 않음>}` |
| `prompt_response` | `kind = graded`, `prompt.options = [{text: response, src_pos: 0}]`, `answer.grades = [{src_pos: 0, label: response_label(빈 문자열·null 이면 null), score: null}]`, `answer.labels` 는 위와 같음 |
| id | `qa:hf_nemotron_safety_ko:<id>` — `id` 가 유일하지 않음(42,393 중 35,948 ㉠) → 원천 순서(파일 NFC 경로 순 test → train → valid, 줄 순서)로 둘째부터 `:2`. 같은 `id` 가 파일을 넘지 않음 ㉠ 0. 완전히 같은 줄 126 ㉠ 은 triage `dup_group` |
| `group_id` | 원천 `id`(§12.8 ② — 같은 프롬프트의 응답 변형을 같은 쪽에) |
| 레코드 단위 출처(§12.8 ⑨) | `response_label_source = refusal_data_augmentation`(744 ㉡ basis_note) 인 기록은 `metadata.origin_method = llm_assisted`·`origin_model = null`(증강 응답의 생성 모델 미상 — 그 기록의 구성요소 출처도 이 값으로 채움). 그 밖은 원천 항목 값 |
| `metadata.src` | `prompt`·`response` 를 뺀 열 전부(`prompt_label`·`response_label`·`violated_categories`·`prompt_label_source`·`response_label_source`·`tag`·`language`·`reconstruction_id_if_redacted` — NaN 은 null, ④) — 사람 표본 검수가 라벨 출처별 층으로 뽑을 재료(D2-0117 ⑬) |
| `src_split` | 파일 이름 `train`·`valid`·`test` |
| census 범주형 | `prompt_label`·`response_label`·`prompt_label_source`·`response_label_source`·`tag` |

### 14.4 표본 실행 — 행 단위 `sample.rows_per_file`(§12.4 「큰 단일 파일」 한계의 답, D2-0117 ⑫)

- **파라미터**: `sample` 에 선택 키 `rows_per_file`(int ≥ 1)를 더함. 받는 꼴: `{files: N}` · `{fraction: p}` · `{rows_per_file: M}` · `{files: N, rows_per_file: M}` · `{fraction: p, rows_per_file: M}`(그 밖은 `param_invalid`). `rows_per_file` 만 주면 모든 파일에서 앞 M 레코드.
- **뜻**: 고른 파일(§12.4 고르기 그대로)마다 **원천 순서 앞 M 레코드만** 읽음 — parquet = 행 그룹을 앞에서부터 읽어 M 행이 차면 멈춤(첫 행 그룹 1,000행 ㉠ — FineWeb-2 첫 파일 행 그룹 2,787 개), jsonl = 앞 M 줄, JSON 배열 = 파일을 파싱하고 앞 M 원소. 결정적(같은 파일 → 같은 레코드).
- **적용**: `replay`·`hf_sft_pairs`·`hf_sft_chat`·`square`·`nemotron_safety` 만. `oasst2`(트리)·판 8 까지의 어댑터는 `param_not_applicable`(precheck `params.sample_shape` 다음 `params.adapter_applicability`) — 판례 parquet 의 같은 한계는 그 어댑터의 다음 판.
- **raw_files 는 그대로**: 파일 행의 `size`·`sha256` 은 파일 바이트 전부에서(`ingest.sha256_from_bytes` 그대로). 표본에서 줄어드는 것은 레코드 판독뿐.
- **measure** `ingest.sample` 에 키 셋을 더함(both, `sample = null` 이면 measure 전체가 null — 그대로): `rows_per_file`(값 또는 null), `records_in_sampled_files`(고른 파일의 원천 레코드 수 — parquet 꼬리의 행 수, jsonl 줄 수(해시를 재는 같은 걸음에서 셈), JSON 배열 길이; `rows_per_file = null` 이면 null), `records_unread`(= 그 수 − `records_read`; null 규칙 같음). ~~`ingest.extrapolated_full` 은 `rows_per_file` 가 있으면 `basis = "bytes_records_linear"`, 배율 = `(1 / byte_ratio) × (records_in_sampled_files / max(records_read, 1))`.~~ → 계약 판 10: 그 배율은 text·qa 단계만, raw 는 `1 / byte_ratio` 만, 메모리는 「기저 + 늘어난 몫 × 배율」 — 정본 §12.4 「외삽 식」. 판 10 은 `ingest.sample` 에 `records_read`(고른 파일에서 읽은 레코드 수 — 실행 끝 화면, §15.4)를 더함.
- **보존식**: `ingest.ledger_closure` 에 ⑤ `rows_per_file` 가 있으면 `records_read + records_unread = records_in_sampled_files`. 장부 칸(`ingest.ledger`)은 바꾸지 않음(읽지 않은 레코드는 장부의 「읽은 레코드」 밖 — 표본 산출물은 prep·mix 의 장부로 가지 않음, §12.4 하류 차단).
- **명령 줄**: spine `--sample` 의 꼴을 `files:<N>`·`fraction:<p>` 에 `,rows:<M>` 을 붙일 수 있게(또는 `rows:<M>` 만) 넓힘 → `sample = {…, rows_per_file: M}`(spine-builder — spine.md §5 「표본 실행」 줄; ~~지금 spine `cli._sample` 은 두 꼴만 받음~~ — 2026-10-29 spine 이 다섯 꼴을 받음). ingest shim·`--params` 진입도 같은 꼴. 예: `pmodel run register --run hf_fineweb2_kor --sample files:1,rows:2000`. 판 10: spine 문안을 spine.md §5.4 「표본 실행 공통 규약」에 적음(꼴 다섯, fraction 0 < p ≤ 1 — ingest 와 같게, 복합 꼴은 한 줄 `--sample files:1,rows:2000` 로 넘김). 지금 ingest 는 spine 실행 규약 전이라 운영 명령은 shim — 지금 사람이 쓰는 정본 명령은 도구 단독 명령 `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source <원천 키> --sample <꼴>` 입니다 — `pmodel run register …` 는 ingest 가 spine 실행 규약(spine.md §5.4 「도구 실행 규약」)을 받은 뒤의 명령(지금은 `tool_protocol_missing` 으로 멈춤). (`python -m pmodel_ingest register --recipe … --source … --sample …`).
- **원천별 권하는 첫 표본**(설계 원칙 10 — 같은 명령을 끝까지, 수 분 안): FineWeb-2·FineWeb-Edu·FineMath `files:1,rows:2000` · stack-edu(등록만 — 레코드를 읽지 않음) `files:1` · oasst2 `files:1`(validation 6,599행 또는 train 128,575행 — 경로 해시 순으로 정해짐) · smoltalk2 `rows:500`(하위마다 한 파일 이상 지나게 — 등록만 하위의 수지 확인) · YiSang-STEM `files:1,rows:2000` · dolly·aya·Magpie `rows:2000` · SQuARe `rows:500`(8 파일 모두 — 두 하위·네 split) · Nemotron `rows:2000` · YiSang-HQ(등록만) `files:1`. 값은 config 키가 아니라 명령 줄(사람이 고르는 실행 옵션). 회차 1 에서 이 값으로 13원천이 원천마다 1~26 초에 끝남 ㉠(`output/_runs/register/hf_*/status.sample.json` 의 `seconds`). **운영자용 완성된 명령 표**: [`tools/ingest/README.md`](../../tools/ingest/README.md) 의 「표본으로 먼저 돌리기」.

### 14.5 선언 변경 — 파일별

| 파일 | 바꾼 것(2026-10-29, 이 회차) |
|---|---|
| `tools/ingest/tool.toml` | `contract_version` 8 → 9. `[adapters].implemented` += `replay`·`oasst2`·`hf_sft_pairs`·`hf_sft_chat`·`square`·`nemotron_safety`, `reserved` 에서 `replay` 를 뺌(남는 예약 `aihub_civil`·`p114`·`mrc151`·`rlhf`·`rag`), `produces_text` += `hf_sft_pairs`(`replay` 는 이미 있음), `produces_qa` += `oasst2`·`hf_sft_pairs`·`hf_sft_chat`·`square`·`nemotron_safety`. `[parameters]` 는 **판 9 문안**(구현자가 `RegisterParams` 를 고쳐 재생성한 결과가 이 줄과 같아야 함): `adapter` enum·implemented, QA 전용 파라미터(`qa_extract`·`review`·`origin_parts`·`third_party_excerpt`·`qa_id_fields`)의 `adapters` 에 QA 어댑터 다섯, `sample` 의 `rows_per_file`. precheck 주석(`params.adapter_applicability`·`params.sample_shape`·`params.subsets_known`·`inputs.schema_probe`), `[measures]` 의 `ingest.sample`·`ingest.extrapolated_full` 주석. 검사·오류 이름은 더하지 않음 |
| `recipes/police/sources.toml` | 13행 주석의 「후보 이름·아직 [adapters] 에 없음」을 판 9 로. `hf_finemath_4plus.id_fields` = `warc_filename`·`warc_record_offset`. `hf_dolly15k`·`hf_aya`·`hf_smoltalk2_qwen3`·`hf_yisang_hq`·`hf_yisang_stem_code`·`hf_magpie_ko_reasoning`·`hf_square` 에 `qa_id_fields = []`(③). `hf_smoltalk2_qwen3.out_of_scope_subsets` → `register_only_subsets`(⑧). `hf_yisang_hq` 의 `origin_method = "llm_prohibited"`·`origin_model`(사람 결정 D2-0112 ③ — §12.3 표의 4d 몫). `review`: smoltalk2·YiSang-STEM·Magpie `{level = "none", by = "unknown"}`(카드에 사람 검토 공정 없음), SQuARe `{level = "full", by = "crowd"}`, Nemotron `{level = "sampled", by = "unknown"}`, oasst2 `{level = "sampled", by = "crowd"}` — [해석, 근거는 각 행 주석]. `hf_dolly15k.third_party_excerpt = ["context"]` |
| `recipes/police/recipe.yaml` | 13행의 `register` run 을 **주석 블록**(배선 계약)으로. 구현 회차가 풀되 **표본 실행으로만 먼저**(§14.4) — 주석을 풀기 전에는 shim 의 레시피 전체 등록(`--source` 없이)과 `synth_base` fixture 가 깨지지 않게 그대로 둠(§12.8 ④ 의 「한 커밋」 규칙: 어댑터 코드·사본·run 을 같은 커밋에서) |
| `recipes/police/config.yaml` | 값은 그대로. 외부 공개 13종 머리 주석의 「언제 효과가 생기나」와 smoltalk2·`qa.out_of_scope` 주석을 판 9 에 맞춤 |
| `packages/pmodel-core/.../types.toml` | 바꾸지 않음(§14.1) |

- **미구현 어댑터 셈**(tool.toml `[adapters]` 머리 주석이 가리키는 정본 줄): sources.toml 이 쓰는 어댑터 가운데 `implemented` 밖 = **23개** ㉠ 2026-10-29(판 8 뒤 29 − 이번 6) — `reserved` 5(`aihub_civil`·`p114`·`mrc151`·`rlhf`·`rag`) + `tech_multisession`·`assembly`·`books`·`complaint`·`aihub121_corpus`·`pes2o`·`gutenberg`·`aihub_summary`·`aihub_blender_dialog`·`aihub_archives`·`polqa` + `bench_*` 7.

### 14.6 기존 산출물에 미치는 영향

- `contract_version` 이 derivation_key 에 들어가므로(§6.3) **판 9 로 다시 돌리는 모든 원천은 새 산출물**이 됨. 이미 승인된 판 7·8 산출물은 불변이고 그대로 쓰임(하류 소비자가 판 9 를 요구하지 않음 — `requires` 가 바뀌지 않았으므로 판 7·8 산출물도 지금 소비자의 precheck 를 넘음). 그래서 **옛 원천은 다시 돌리지 않음** — 판 9 의 첫 실행은 언제나 `--run <새 원천>`(또는 shim `--source <키>`) 하나씩(§13.7 ⑤ 와 같은 주의).
- 판 9 로 옛 원천을 다시 돌리면 문서·기록 본문은 같지만(어댑터·렌더 규칙 불변) derivation_key 가 다르고 산출물 정체성(content_id — resolved_config 를 포함)도 새로 생겨, 그 하류가 「새 상류」를 보게 됨 — 다시 돌릴 까닭이 없음.

### 14.7 시험 기준(test-engineer — 구현자와 따로)

| # | 무엇 | 통과 기준 |
|---|---|---|
| T1 | 어댑터마다 합성 fixture(원천 문장 없음 — 열 이름·모양만 같게) | 계약 검사 전부 통과, 기록 수·kind·id·group_id 가 §14.3 표대로 |
| T2 | 행 단위 표본 | 같은 표본을 두 번 → 같은 content_id. `records_read + records_unread = records_in_sampled_files`. raw 행 sha256 = 파일 전체 해시 |
| T3 | NaN 옮기기 | 원천 줄에 `NaN` 이 있는 fixture → 산출 jsonl 이 표준 JSON(`json.loads(..., parse_constant=거부)`)으로 읽힘, 그 칸 null |
| T4 | oasst2 경로 | assistant 메시지 수 = 기록 수, 경로 = parent 사슬, `group_id` = 트리, prompter 잎은 기록 없음(`qa_records_without_output`) |
| T5 | 선호 모양 밖 | 세 턴 chosen fixture → `records_parse_error` 1, 실행은 성공 |
| T6 | 등록만 | stack-edu 꼴(본문 열 없음) + `register_only` → raw 만, text 빈 산출물, 레코드 수 = 꼬리 행 수. 같은 fixture 를 `true` 로 → `input_schema_mismatch`(2) |
| T7 | `register_only_subsets` | smoltalk2 꼴 등록만 하위의 레코드 = `exclude_reason register_only`, `qa.out_of_scope = include` 여도 같음 |
| T8 | 원천 ID 없는 키 | 같은 행을 파일 순서를 바꿔 반입한 fixture → id 는 파일 경로·위치에 묶임(순번 아님), `qa_id_fields` 가 비지 않으면 `param_not_applicable` |
| T9 | 음성 대조 | `oasst2` 에 `rows_per_file` → `param_not_applicable`; hf_sft_pairs 열 하나 더한 파일 → `input_schema_mismatch`; replay `id_fields` doc_kind 둘 → `param_not_applicable` |
| T10 | 실제 원천 표본(data-engineer) | §14.4 의 첫 표본 13개가 끝까지 돌고 measure 가 위 ㉠ 수와 맞는 방향(비율) |

### 14.8 사람이 정할 값(이 회차에서 드러남 — 값을 고르지 않음)

- ~~**지시 데이터의 언어 범위**~~ → **닫힘: 사람 결정 D2-0250 (가)**(한국어·영어만 학습, 나머지 등록만 — 메커니즘은 ingest 의 `languages_allowed`, §15.2; 아래 원래 문안은 이력). (aya 71개 언어·oasst2 28개 언어 — 한국어는 aya 361·oasst2 24 ㉠): SFT 일반 몫에 어느 언어를 넣을지. 지금 config 에 키가 없음(sft.general_sources 는 원천 목록만). ingest 는 전부 등록하고 거름은 prep·mix 가 할 자리. 추천 방향(조율자가 researcher 에 제안 모양 요청): 원천별 허용 언어 목록 키를 prep 쪽에 두고 첫 값은 한국어·영어(데이터 활용 계획의 「SFT 일반 영어 사람 저작 몫」과 맞음).

### 14.9 구현 단위(구현자 몫 — 이 회차는 선언만)

| 자리 | 할 일 |
|---|---|
| `register.py` | 계약 판 상수 8 → **9**(tool.toml 과 같게 — `test_contract_version_matches_code_constant`) |
| `params.py` | `IMPLEMENTED_ADAPTERS`·`ADAPTERS`·`PRODUCES_TEXT`·`PRODUCES_QA` 사본을 tool.toml `[adapters]` 와 같게, `SUBSETS` 에 `oasst2`·`hf_sft_pairs`·`hf_sft_chat`·`square`·`nemotron_safety`(§14.3), QA 파라미터의 `adapters` 목록, `sample.rows_per_file`, 그리고 `toolspec --write` 로 `[parameters]` 재생성(결과가 tool.toml 의 판 9 문안과 같아야 함) |
| `checks.py` | `params.adapter_applicability`(③·replay doc_kind 하나·`rows_per_file` 적용), `params.sample_shape`(꼴 다섯), `inputs.schema_probe`(어댑터별 열 확인), `render_identity`·`whitespace_rule` 의 `raw` 처리, `ledger_closure` ⑤ |
| `adapters/` | 여섯 어댑터(§14.3). 원천 이름을 코드에 쓰지 않음 — 모양(열 집합)·파일 이름 규칙·파라미터로만 가름 |
| `source_set.py` | 행 단위 표본(§14.4)·`ingest.sample` 새 키 |
| `meaning.py` | `[measures]` 주석 사본(`ingest.sample`·`ingest.extrapolated_full`) |
| `recipe.yaml` | 주석 블록을 풂(같은 커밋) — 첫 실행은 표본으로 |
| spine(`cli._sample`) | `--sample …,rows:<M>` 꼴(spine-builder, §14.4) |

### 14.10 영향받는 도구

- **ingest**(구현 — 위 §14.9), **spine**(`--sample` 꼴 확장 하나 — `pmodel run`·`pmodel tool`), **prep**(언어 거름·생각 구간·금지 모델 표지·Nemotron 라벨 층 검수가 이 산출물을 읽음 — prep 계약이 `metadata.src` 의 원천 열 이름을 고름), **derive**(선호 `ranking` → L 꼴 선호 쌍, 대화 `dialogue` → `messages` — derive 계약). types.toml 이 그대로라 pbench·mix 의 입력 검사는 바뀌지 않음.

### 14.11 구현 메모(tool-builder, 2026-10-29 — 계약 판 9 구현 회차)

**위치**: `adapters/hfdata.py`(여섯 어댑터의 순수 함수·읽기 도우미 — 원천 이름 없음, 열 집합·파일 이름 규칙·어댑터 이름으로만 가름), `hfflow.py`(청크 = (파일, 레코드 구간)·replay 문서 id 겹침 순번 `id_registry`·postcheck 용 `census`), 연결은 `register.py`·`checks.py`·`qachecks.py`·`qaflow.py`·`source_set.py`·`ledger.py`·`cli.py`.

**v1 에서 가져온 것 / 버린 것**(D2-0054 — 대응 모듈 v1 `dsm/pipeline/stages/s01_acquire/run.py` `_parquet_rows`·`_read_parquet_source`)
- 버림: `pq.read_table(p).to_pylist()` 로 파일을 통째 읽던 것(FineWeb-2 한 파일 ≈ 3.8 GB), 레코드 키 `<split>#<i>`(0 부터·파일 경로 없음 — 이름이 같은 split 파일이 둘이면 겹침), 읽기 실패를 격리 목록에만 남기던 것.
- 가져옴: parquet 읽기 실패는 멈추지 않고 파일 하나를 표시(raw `parse_error`)하고 센다 — 이번 판은 그 위에 레코드 단위 형식 밖(선호 쌍 턴 모양·부모 없는 oasst2 경로·깨진 jsonl 줄)을 `records_parse_error` 로 센다.
- 사고 → 자동 검사: 산출 0 소스(v1 판례 스텁) = text 단계 `no_documents`(등록만 제외), 「디렉터리는 있고 내용이 없는」 = 장부 보존식 ① ② ⑤ 와 `ingest.qa_record_closure`, **독립 자**(v1 중첩 HTML 표 유실을 원천 한글 수로만 잡은 교훈) = postcheck 가 원천을 다시 읽어 센 글자 수(질문·답·보기·순위·발화·본문)·라벨 다중집합이 산출물과 같은지(`ingest.qa_item_closure`·`ingest.record_document_closure` 에 얹음 — 새 검사 이름을 더하지 않음).

**설계 범위 안의 결정**(장부 후보 — ~~조율자 확인~~ **장부 D2-0252 로 확인**, 2026-10-29)
1. `sample = {rows_per_file}` 만 준 표본은 「모든 파일을 고르는 표본」이라 `ingest.sample.mode = "fraction"`·`value = 1.0`(§14.4 문안이 mode 를 `files|fraction` 으로만 적음).
2. replay 문서 id 의 겹침 순번(`:2`…)은 **문서를 내는 행끼리** 원천 순서로(공백뿐인 본문 행은 순번을 먹지 않음) — id 열만 두 번 읽어 정함(`id_registry`).
3. 공백뿐인 값은 비었음으로 일관(replay 본문·dolly 지문·질문·답·Nemotron 응답 — 실측 `context` 비지 않은 4,467 = 공백 아닌 4,467, Nemotron 공백뿐 응답 0) — 문안 「비지 않은 문자열」 은 strip 기준으로 읽음. `text.nonempty` 도 공백뿐인 문서를 잡음.
4. 대화·선호의 **빈 발화**(oasst2 경로 안 빈 텍스트, smoltalk 빈 content)는 형식 밖 레코드로 `records_parse_error`(types.toml `qa.kind_shape` 의 「모든 text 가 비지 않음」을 기록 쪽에서 지킴). 실측 0건.
5. 선호 기록의 `group_id` = §14.2 ⑪(질문 해시, `prompt`) — 어댑터 표 ④ 가 대화 모양에만 값을 적어서.
6. `ingest.qa_answer_position_hist` 에 graded(허용 = label 이 `"1"` 인 후보의 `src_pos`)·preference(1위 후보의 `src_pos`)를 채움 — tool.toml 문안은 처음부터 적혀 있었으나 구현은 choice 뿐이었음(판 9 가 두 kind 를 처음 대량으로 냄).
7. 청크 크기 상수 50,000 레코드(`hfflow.HF_ROWS_PER_CHUNK`) — 청크 수 = 병합이 한꺼번에 여는 파일 수(FineWeb-2 전체 ≈ 400, `ulimit -n` 기본 1,024 안쪽).
8. oasst2 는 파일 하나를 한 청크로(트리가 파일 안에 닫힘 ㉠ — 메시지 128,575 행 약 11 초).

**검증한 것(합성)**: 13행 전부 `--recipe recipes/police --source <키>` 로 끝까지 + 표본(`files:1,rows:4`·`rows:3`) + 두 번 돌려 같은 content_id + `--stop-after-chunks` 로 죽였다 재개 + 음성 대조 6건(답 한 글자 깎기·oasst2 경로 첫 발화 빼기·replay 본문 strip·Nemotron 레코드 출처 무시·id 순번 레지스트리 끄기·SQuARe 등급 값 바꾸기 — 모두 postcheck 가 잡음). 자기 시험 `tests/unit/test_hf_impl_selfcheck.py`, fixture `tests/fixtures/make_hf_dev_fixture.py`.
**검증한 것(실제 원천, 읽기 아주 조금)**: 13행 `--precheck-only` 통과(열 확인 포함), 어댑터 함수를 실제 첫 행 그룹·첫 줄들에 대어 형식 밖 0건, 전수 수 ㉠ 일치 — Nemotron 응답 있는 행 19,914·증강 744·id 합 42,393, SQuARe 레코드 139,854, dolly 지문 4,467·요약 1,188, oasst2 assistant 85,318·prompter 49,856.

## 15. 계약 판 10 — 언어 허용 목록·graded 묶음 키·장부 낸 레코드·외삽·표본 끝 화면(ingest 회차 2, 2026-10-29 — 구현됨)

> **상태(2026-10-29 — 구현됨, recipe.yaml 배선 풀림, 판 10 으로 13원천 표본 재실행 끝 — 전체 실행은 사람 「진행」 대기, D2-0250 (나))**: ~~확정 문안, 구현 전~~. 지금 사람이 쓰는 정본 명령은 도구 단독 명령 `uv run --offline python -m pmodel_ingest register --recipe recipes/police --source <원천 키> --sample <꼴>` 입니다 — `pmodel run register …` 는 ingest 가 spine 실행 규약(spine.md §5.4 「도구 실행 규약」)을 받은 뒤의 명령(지금은 `tool_protocol_missing` 으로 멈춤). 선언(tool.toml 판 10 — `contract_version`·`languages_allowed` 문안 한 줄·precheck·postcheck·measure 주석·`param_not_applicable` 회복 문구, config `sources.languages_allowed`, recipe.yaml 배선 주석, sources.toml 두 행 주석, cli_ko.toml 끝 화면 문구, spine.md §5.4 표본 실행 줄)만 들어감. 코드는 구현 회차 몫(§15.9).
> **근거**: 사람 결정 D2-0250(2026-10-29 — 다국어 지시·대화 원천은 한국어·영어만 학습, 나머지 언어는 등록만 · 전체 실행은 고친 뒤 같은 표본 재실행 보고와 사람 「진행」 뒤 · 커밋은 사람 요청 때만), 회차 1 표본 점검(data-engineer `work/ingest-r1/de/` · test-engineer 열린 5건 · tool-builder §14.11 해석 8개). 설계 결정 D2-0251(이 판 문안)·D2-0252(§14.11 해석 8개 확인).
> **정본 자리**: 바꾼 규칙은 **원래 절에서 고침**(§5.2 묶음 키, §12.4 외삽, §12.5 낸 레코드, §14.2 ⑨ 언어, §14.3 표, §14.4 표본) — 이 절은 바뀐 것의 목록·까닭·시험·구현 단위만 둠(같은 문안을 두 곳에 두지 않음).

### 15.1 범위

| # | 무엇 | 정본 | 산출물 바이트가 바뀌나 |
|---|---|---|---|
| 1 | 언어 허용 목록 `languages_allowed`(Aya·oasst2) | §14.2 ⑨·이 절 §15.2 | 예 — 두 원천의 qa 기록 수 |
| 2 | graded 기록의 `dup_group` 키에 후보(응답) 본문 | §5.2 표 | 예 — graded 를 내는 원천(SQuARe·Nemotron·판 7 trustbench)의 `dup_group` |
| 3 | 장부 `records_emitted` 를 하나의 뜻으로 | §12.5 | 아니오(measures 는 content_id 밖) — 지문 없는 QA 원천의 text 장부 값 |
| 4 | 외삽 `ingest.extrapolated_full` 고침 + 키 둘 | §12.4·§14.4 | 아니오(measures) |
| 5 | `ingest.sample.records_read`, 표본·등록만 끝 화면 | §14.4·§15.4 | 아니오 |
| 6 | 열 확인 범위(square·nemotron_safety·hf_sft_pairs jsonl = 모든 파일) | §14.3 ⑤⑥ | 아니오(precheck) |
| 7 | 열린 5건 확정(오류 이름·선호 묶음·oasst2 경로 대조·`src_item_id`·열 확인) | §15.5 | 아니오(①②④⑤ 는 구현 그대로) — ③ 은 postcheck 하나 강화 |

### 15.2 언어 허용 목록 — 사람 결정 D2-0250 (가)

- **메커니즘(설계 범위 안의 결정 — D2-0251)**: ingest 파라미터 **`languages_allowed`**(원천 언어 칸의 허용 값 목록) — 「등록만」(`register_only`)의 **레코드 단위 확장**. 목록 밖 언어의 레코드는 기록을 내지 않고 원본 목록(raw_files)에만 남음. 다른 안(config 키 + 기록 `exclude_reason` 으로 내고 표시)을 버린 까닭: ① 결정 문장 「나머지 언어는 등록만」이 이 저장소의 「등록만」(원본 목록에 남고 기록을 내지 않음 — §12.8 ③)과 같은 뜻 ② 표시 안은 qa_jsonl 의 닫힌 사유 목록(types.toml)과 prep 소비 계약을 함께 고쳐야 하고, 쓰지 않을 기록 약 24만 건(Aya 199,557·oasst2 44,817 — 아래 수에서 뺀 값)을 산출물에 실음. 언어를 다시 정하면 두 원천만 ingest 를 다시 돌림(작은 원천 — 회차 1 표본 3~4 초).
- **값(사람 값 — config 한 곳)**: `sources.languages_allowed.<원천 키>` = **원천 언어 칸의 표기 그대로**(원천마다 표기가 달라 대응표를 두지 않음 — 허용 목록이라 모르는 표기는 자동으로 밖). 첫 값(D2-0250 의 「한국어·영어」를 각 원천 표기로): `hf_aya: [kor, eng]`(칸 `language_code` — ISO 639-3; ㉠ 2026-10-29 전수: (Korean, kor) 361 · (English, eng) 4,194, 코드 70종), `hf_oasst2: [ko, en]`(칸 `lang` — ㉠ 메시지 ko 24 · en 64,513, 28종).
- **판정(어댑터 표가 언어 칸을 정함 — 원천 이름을 코드에 두지 않음)**: `hf_sft_pairs` 는 모양 `inputs_targets` 의 `language_code`(다른 네 모양은 언어 칸이 없어 값을 주면 `param_not_applicable` — `inputs.schema_probe`), 레코드의 값 ∈ 목록이면 냄. `oasst2` 는 **assistant 레코드마다 루트부터 그 메시지까지 경로의 모든 발화 `lang` 이 목록 안**이어야 냄 — 대화 기록은 경로 전체가 학습 입력이 되므로 앞 발화 하나라도 다른 언어면 「한국어·영어만」이 깨짐(잎 메시지만 보는 안과의 차이 95건 ㉠: 경로 전부 ko·en 40,501 · 잎만 ko·en 40,596 / assistant 85,318). 값이 null·빈 문자열이면 밖. prompter 레코드는 지금처럼 기록을 내지 않음(`qa_records_without_output`).
- **셈**: 목록 밖 레코드는 장부 `records_excluded.register_only_language`(text·qa 장부 — 판정이 레코드를 읽는 단계에서 일어남)와 measure `ingest.records_language_register_only`(both — raw 는 0, 언어를 보지 않고 넘김; null ⇔ `languages_allowed = null`). raw 행은 표시하지 않음(한 파일에 언어가 섞여 파일 단위 표시가 거짓이 됨). `qa_record_closure` 의 합에 이 칸을 더함.
- **검사**: precheck `params.adapter_applicability`(hf_sft_pairs·oasst2 만), `params.schema`(빈 목록·문자열 아님 → `param_invalid`), `inputs.schema_probe`(언어 칸 있음). postcheck `ingest.qa_item_closure` 가 원천을 다시 읽어 언어 판정을 다시 하고(낸 기록 = 다시 고른 집합), `ingest.ledger_closure` ③ 이 칸 = measure. 새 검사·오류 이름 없음.
- **배선**: recipe.yaml `register` 의 `hf_aya`·`hf_oasst2` run 에 `params_from_config: {languages_allowed: sources.languages_allowed.<원천>}` — ~~지금은 주석~~ **구현 커밋에서 풀림**(2026-10-29).
- **닿지 않는 곳**: smoltalk2 의 aya 하위(Aya 질문을 Qwen3 가 답한 15,222 대화 — 질문이 다국어)에는 언어 칸이 없음(D2-0249 ⑤ 일탈) → ~~사람 물음 Q2-130~~ **닫힘 — 사람 결정 D2-0254 (라): 질문 글이 Aya 와 같으면 Aya 의 언어를 물려받음(계약 판 11 §16.4)**. 그 밖의 원천(dolly 영어 · YiSang·Magpie 한국어 · 안전 원천 · 되새김 문서)은 이 결정 밖이고 언어 칸은 기록만(§14.2 ⑨ 그대로).

### 15.3 묶음 키 — graded 후보 본문(§5.2 표가 정본)

- **결함(회차 1 표본 ㉡ data-engineer — `work/ingest-r1/de/square_check.py`·`nemo_check.py` 직접 확인)**: 키 재료가 kind 별 필수 **answer** 필드뿐이라 graded 는 `answer.grades`(위치·등급)만 들어가고 후보 본문(`prompt.options`)이 빠짐 → 질문·등급이 같고 응답이 다른 SQuARe·Nemotron 기록이 한 묶음이 됨.
- **고침**: graded 는 키 재료에 `prompt.options` 의 후보 본문을 `src_pos` 순서로(공백 정규화 — 질문과 같은 규칙) 더함. `ingest.qa_triage_recheck` 가 같은 규칙으로 다시 계산.
- **다른 꼴 점검**: preference = `answer.ranking` 에 후보 본문이 들어 있어 이미 갈림 · label(질문만 — Nemotron 질문만·SQuARe 질문) = 후보가 없어 질문·라벨이 같으면 같은 문항이 맞음 · dialogue = 발화 전부(§12.1) · free·summary·span·boolean = 답 본문이 키에 있음 · **choice 는 그대로**(정답 본문이 키에 있고 오답 보기만 빠짐 — 질문·정답이 같은 문항을 한 묶음으로 두는 편이 보존 누수 쪽으로 보수적; 결함 아님).
- **영향**: 판 7 의 `trustbench`(graded)도 다음 실행부터 묶음이 갈릴 수 있음 — 승인 산출물은 그대로(다시 돌리지 않음, §14.6).

### 15.4 실행 끝 화면 — 표본·등록만

- **문안(정본 = `packages/pmodel-core/src/pmodel_core/spec/cli_ko.toml` `[screen.run]` 의 `sample_rows`·`sample_files`·`register_only`)**: 행 단위 표본이면 「표본 실행(<꼴>): 읽은 N / 전체 M 행 — 다음 단계 입력으로 못 씀 — status.sample.json」(M = 고른 파일의 원천 레코드 수 `records_in_sampled_files`, 파일 단위 표본이면 「파일 n / 전체 m 개」 꼴), 등록만 원천은 「등록만 — 문서·기록 0건(원본 목록에만 올림)」. `<꼴>` = `--sample` 값의 **정규형**(files|fraction 먼저, rows 나중 — 친 글자가 `rows:7,files:2` 여도 `files:2,rows:7`; D2-0253 ④, spine.md §5.4) — spine·shim 같은 꼴.
- **채우는 법**: spine(`pmodel run`)은 도구 이름에 묶이지 않게 **공용 이름 규약** `<도구>.sample` measure 의 키 `files_sampled`·`files_located`·`records_read`·`records_in_sampled_files`(있는 것만)와 파라미터 `register_only` 로 채움(spine.md §4 R7 의 `<도구>.extrapolated_full` 규약과 같은 방식). 그래서 `ingest.sample` 에 `records_read`(고른 파일에서 읽은 레코드 수)를 더함. ingest 단독 shim(`python -m pmodel_ingest register`)도 실행 끝에 같은 문장을 냄(문장은 cli_ko.toml 문안을 따름 — 사본 대조는 구현 회차가 정함).

### 15.5 열린 5건(test-engineer 회차 1) — 확정

| # | 물음 | 확정 |
|---|---|---|
| ① | `register_only_subsets` 와 `out_of_scope_subsets` 가 겹칠 때 | precheck `params.subsets_known` · 오류 `param_not_applicable`(구현 그대로). 회복 문구에 두 키를 적음(tool.toml) |
| ② | 선호 기록 `group_id` | §14.2 ⑪ 질문 해시(`<source>:q:<sha256(NFC(prompt) + "\n" + "") 앞 16자>`) — 구현 그대로, §14.3 ④ 에 적음 |
| ③ | oasst2 경로를 원천에서 다시 만들어 대조 | **둠** — 새 이름 없이 `ingest.qa_item_closure` 에 얹음: postcheck 가 원천 메시지 행을 다시 읽어 assistant 기록마다 `parent_id` 사슬로 경로를 다시 만들고, 기록의 `dialogue.messages` 와 발화별 `src_id`·`role`·`text` 열이 같은지 **전수**(oasst2 는 13.5만 행 — 수 초). 글자 수 합 대조만으로는 같은 길이 발화의 순서 바꿈·바꿔치기를 못 잡음 |
| ④ | `src_item_id` 꼴 | 원천 ID 가 있는 어댑터 = 그 ID 문자열(NFC, 겹침 접미사 없음 — 접미사는 기록 `id` 에만): oasst2 `message_id`, nemotron_safety `id`. 원천 ID 가 없는 어댑터 = `<rel>:<위치>`(§14.2 ②, 위치 1부터) — 구현 그대로 |
| ⑤ | nemotron·square 의 열 확인이 첫·끝 파일만 | **의도 아님 — 모든 파일**로(파일 3~8개라 비용이 작음 — 판 5 의 「첫·끝」은 파일이 수천인 원천의 비용 규칙). square = 파일마다 배열 첫 원소 키, nemotron_safety·dolly(hf_sft_pairs jsonl) = 파일마다 첫 줄 키 |

### 15.6 선언 변경 — 파일별(2026-10-29, 이 회차)

| 파일 | 바꾼 것 |
|---|---|
| `tools/ingest/tool.toml` | `contract_version` 9 → 10(머리 v10 주석). `[parameters]` 에 `languages_allowed` **문안 한 줄**(판 9 와 같은 예외 — 구현이 `RegisterParams` 를 고쳐 재생성한 결과가 같아야 함). precheck 주석(`adapter_applicability`·`subsets_known`·`schema_probe`), postcheck 주석(`ledger_closure`·`qa_item_closure`·`qa_record_closure`), `[measures]` 주석(`ingest.ledger`·`ingest.sample`·`ingest.extrapolated_full`)과 새 measure `ingest.records_language_register_only`(both, null 목록 ⑨), `param_not_applicable` 회복 문구 |
| `recipes/police/config.yaml` | 새 키 `sources.languages_allowed`(값 = 사람 결정 D2-0250 (가)), 외부 13종 머리 주석의 「언어로 거르지 않음」을 고침 |
| `recipes/police/recipe.yaml` | `hf_aya`·`hf_oasst2` run 에 `languages_allowed` 배선 **주석**(구현 커밋이 풂) |
| `recipes/police/sources.toml` | `hf_aya`·`hf_oasst2` adapter 줄 주석(언어 칸·판정) |
| `packages/pmodel-core/src/pmodel_core/spec/cli_ko.toml` | `[screen.run]` 에 `sample_rows`·`sample_files`·`register_only` |
| `docs/tools/spine.md` | §5.4 「표본 실행 공통 규약」 줄 — `--sample` 꼴 다섯·fraction 범위 0 < p ≤ 1·복합 꼴 한 줄 전달·끝 화면 공용 규약 |
| `tools/ingest/README.md` | 「표본으로 먼저 돌리기」 절(원천 13행 명령 표) |
| `packages/pmodel-core/.../types.toml` | 바꾸지 않음 |

### 15.7 기존 산출물에 미치는 영향

- 판 9 산출물은 회차 1 의 **표본 산출물뿐**(13원천, 하류 입력 불가) — 판 10 구현 뒤 **같은 표본을 다시 돌려** 보고하고(D2-0250 (나)), 전체 실행은 그 보고 뒤 사람 「진행」으로만. 판 7·8 승인 산출물은 불변이고 다시 돌리지 않음(§14.6 그대로 — `requires` 불변).

### 15.8 시험 기준(test-engineer — 구현자와 따로)

| # | 무엇 | 통과 기준 |
|---|---|---|
| T11 | 언어 허용 목록(Aya 꼴) | 언어 칸 값 셋(목록 안 둘·밖 하나) fixture → 기록 = 안 둘, 장부 `register_only_language` = 밖 수, ②③ 보존식, raw 행 수 그대로 |
| T12 | 언어 허용 목록(oasst2 꼴) | 경로 중간 발화만 다른 언어인 잎 → 기록 없음(잎 언어가 목록 안이어도), prompter 는 여전히 `qa_records_without_output` |
| T13 | 음성 대조 | `languages_allowed` 를 replay·hf_sft_chat(판 11: `language_index` 없이 — §16.8 T28) 에 → `param_not_applicable`; dolly 꼴(언어 칸 없는 모양)에 → `param_not_applicable`; 빈 목록 → `param_invalid`; 구현에서 언어 판정을 끈 변이 → `qa_item_closure` 실패 |
| T14 | graded 묶음 | 질문·등급 같고 응답 다른 두 기록 → `dup_group` 다름(null), 응답까지 같으면 같음; choice 는 오답 보기만 다르면 같은 묶음 그대로 |
| T15 | 낸 레코드 | 지문 없는 QA 원천(aya 꼴)의 text 장부 `records_emitted = 0`·`units_emitted = {documents: 0}`, qa 장부는 문서 또는 기록을 낸 레코드 수(문서만 내는 레코드 포함 — §12.5); 모든 장부에 `register_only_language` 키(raw 0) |
| T16 | 외삽 | 행 단위 표본에서 raw `multiplier = 1 / byte_ratio`(레코드 비 없음), qa `peak_rss_mb = rss_base_mb + (표본 peak − rss_base_mb) × multiplier`(상수로 대조), `rss_base_mb ≤ 표본 peak` |
| T17 | oasst2 경로 대조 | 경로 안 같은 길이 두 발화의 순서를 바꾼 변이 → `qa_item_closure` 실패(회차 1 의 xfail strict 탐침을 통과 시험으로) |
| T18 | 열 확인 | square·nemotron 꼴에서 **가운데 파일**의 열을 깨뜨린 fixture → `input_schema_mismatch` |
| T19 | 끝 화면 | 표본 실행 끝에 `sample_rows` 문장(읽은 N·전체 M = measure 값), 등록만 원천 끝에 `register_only` 문장 — spine·shim 둘 다 |

### 15.9 구현 단위(구현자 몫)

| 자리 | 할 일 |
|---|---|
| `register.py` | 계약 판 상수 9 → 10. 단계마다 `rss_base_mb` 를 잴 자리(§12.4) |
| `params.py` | `languages_allowed`(list[str] ≥ 1 · null), adapters 사본, `toolspec --write` 재생성(tool.toml 문안과 같게) |
| `checks.py` | `adapter_applicability`(languages_allowed), `schema_probe`(square·nemotron·hf_sft_pairs jsonl 모든 파일 · 언어 칸) |
| `adapters/hfdata.py`·`hfflow.py` | 언어 판정(hf_sft_pairs `language_code` · oasst2 경로 모든 발화), text id 집합 직후 고수위 |
| `qa.py`·`qachecks.py` | `dup_key` 의 graded 후보 본문, `qa_item_closure` 의 경로 재구성·언어 재판정, `qa_record_closure` 합 |
| `ledger.py` | `records_emitted` 한 뜻(qa 어댑터 text 장부 예외 제거), 사유 `register_only_language`, `extrapolate` 새 식·키 |
| `source_set.py` | `ingest.sample.records_read` |
| `cli.py` | 실행 끝 문장(표본·등록만) |
| `errors.py`·`meaning.py` | 회복 문구·measure 주석 사본(`toolspec --write`) |
| `recipe.yaml` | `hf_aya`·`hf_oasst2` 배선 주석을 풂(같은 커밋) |
| spine | §15.10 |

### 15.10 영향받는 도구

- **ingest**(§15.9), **spine**(`cli._sample` 꼴 다섯·fraction 0 < p ≤ 1, `runner._sample_opt` 가 복합 꼴을 `--sample files:1,rows:2000` 한 줄로, `[screen.run]` 끝 화면 세 문장을 `<도구>.sample`·`register_only` 로 채움 — spine.md §5.4), **prep**(이 두 원천의 다른 언어 기록이 더는 오지 않음 — prep 계약이 언어 거름을 둘 일 없음; smoltalk2 aya 하위는 Q2-130), **pbench·mix**(graded 묶음이 갈려 split-aware 묶음 수가 늘 수 있음 — 입력 검사는 그대로).

### 15.11 구현 메모(tool-builder, 2026-10-29 — 계약 판 10 구현 회차)

**바꾼 곳**: `params.py`(`languages_allowed`·`LANGUAGE_ADAPTERS`), `checks.py`(`adapter_applicability`·`languages_column_probe`·`hf_schema_probe` 모든 파일·`language_measure_problems`·text 낸 레코드 재계산), `adapters/hfdata.py`(`lang_ok`·`oasst_records(languages=)`), `hfflow.py`(언어 판정·census `language_excluded`/`docs_records`·`oasst_path_problems`), `qa.py`(graded `dup_key`), `qachecks.py`(`qa_item_closure` 경로 재구성·`qa_record_closure` 언어 합), `qaflow.py`(text 단계 낸 레코드 = 문서를 낸 레코드), `ledger.py`(`extrapolate` 새 식·`register_only_language`), `register.py`(판 상수 10·단계별 `rss_base_mb`·측정), `source_set.py`(`ingest.sample.records_read`), `cli.py`(`SCREEN_RUN`·`end_screen_lines`), `errors.py`·`meaning.py`(`toolspec --sync-copies`), `recipe.yaml`(hf_aya·hf_oasst2 배선 주석을 풂).

**설계 범위 안의 결정**(조율자 확인 요청)
1. text 장부의 `register_only_language` — `hf_sft_pairs` 의 문서 없는 모양(Aya 꼴)도 text 단계가 **언어 칸만 읽어**(열 하나) 같은 수를 셈(contract 문안 「text·qa 장부」). 읽는 비용은 열 하나.
2. **→ 닫힘: D2-0253 ①**(qa 장부 = 문서 또는 QA 기록을 낸 레코드 — 아래 구현 그대로, §12.5 문안을 그렇게 고침). `records_emitted` 한 뜻 — QA 어댑터의 **text** 단계만 「문서를 낸 레코드」로 바꿈(예외 제거). **qa 단계**는 그대로 두었다: p115 SbL 파일·형사/행정 CSV·019 XML 처럼 문서만 내는 레코드가 qa 장부에서 여전히 「낸 레코드」로 셈 — tool.toml 의 `qa_records_without_output`(「문항도 문서도 내지 않은」)·`qa_record_closure`(「문서 또는 QA 기록을 하나 이상 낸 레코드」) 문안이 그렇게 남아 있어서. §12.5 「qa = QA 기록을 낸 레코드」 와 글자 그대로 맞추려면 그 두 문안과 `qa_records_without_output` 의 뜻을 함께 고쳐야 함(→ 계약 질문).
3. `rss_base_mb` 는 표본 peak 를 넘지 않게 눌러 적음(`min(기저, peak)`) — 단계 안에서 고수위가 줄 수 없어 평소엔 같지만 단계 사이 getrusage 자식 값 때문에 방어.
4. `languages_allowed` 가 있는데 `hf_sft_pairs` 의 원천 모양에 언어 열이 없으면 `inputs.schema_probe` 항목이 **`param_not_applicable`** 로 멈춤(같은 항목의 형식 문제는 `input_schema_mismatch`).
5. `hf_sft_pairs` census 가 깨진 줄(BadRecord)을 형식 밖 레코드로 셈(제품 청크와 같게 — 판 9 census 는 낸 레코드로 셌음).
6. 실행 끝 문장의 수는 천 단위 구분 없이 정수 그대로(measure 값과 글자 대조 가능). 사본 `cli.SCREEN_RUN` 은 `tests/unit/test_hf_impl_selfcheck.py` 가 cli_ko.toml 과 글자 그대로 대조.

**검증**: 합성 13원천 끝까지·두 번 같은 content_id(31 산출물)·`--stop-after-chunks` 로 죽였다 재개(Aya·oasst2) 같은 content_id·음성 대조(언어 판정을 끈 변이 — Aya text/ oasst2 qa 둘 다 postcheck 실패, oasst2 경로 맞바꿈 — `oasst_path_problems` 실패). 실제 원천 Aya `--sample rows:2000`: 읽은 3,750 중 298 만 냄(독립 재계산 kor 5 + eng 43 + 시험 파일 eng 250 = 298), 등록만 3,452, 외삽 `multiplier` 54.43(= 204,112 / 3,750).

## 16. 계약 판 11 — 표본 전용 잠금·외삽 판 11·언어 물려받기·끝 화면 두 줄(ingest 회차 3, 2026-10-29 — 구현됨)

> **상태(2026-10-29 — 구현됨)**: ~~확정 문안, 구현 전~~. 선언(tool.toml 판 11, config `sources.full_run_approval`, config.local.yaml.example 예시, cli_ko.toml 끝 화면 두 줄, spine.md §5.18.5)과 구현(§16.11 — recipe.yaml 13 run 배선·smoltalk2 `languages_allowed`·sources.toml `language_index` 를 풂, spine 원천 키 전달 목록에 `language_index`)이 들어감. 남은 것: 상태 파일 키 이름 고침(§16.3 — 구현 대기)·spine 의 승인 판정 다음 명령(§16.2 — spine-builder)·판 11 표본 13원천 재실행 보고와 합격 기준(§16.3) 측정. **전체 수집은 이 회차 보고 뒤 사람 「진행」에만**(D2-0254 (마)).
> **근거**: 사람 결정 D2-0254(2026-10-29 「추천대로, 진행」 — 잠금·메모리 식 재검증·oasst2 영어 보조·언어 물려받기(Q2-130 닫힘)·전체는 사람 「진행」 뒤), 설계 결정 D2-0255(이 판 문안), data-engineer 회차 2 점검(`work/ingest-r2/de/` — 이 회차에 `fullcmp.py`·`memcost10.py`·`overhead.py`·`estimate10.py`·`full_lang.py` 를 다시 돌려 ㉠ 으로 씀).
> **정본 자리**: 외삽 식은 §12.4 에서 고침(이 절은 까닭·합격 기준만). 잠금 판정·오류 문구·measure 키는 tool.toml 이 정본(여기 되풀이하지 않음).

### 16.1 범위

| # | 무엇 | 정본 | 산출물 바이트가 바뀌나 |
|---|---|---|---|
| 1 | 판 9 어댑터 여섯의 「표본 전용」 잠금 `full_run_approval` | tool.toml precheck `params.full_run_approved`·이 절 §16.2 | 아니오(`cache_ignore` — 기록은 `logs/run_context.json`) |
| 2 | 외삽 판 11(지금 상주 메모리·행 길이 보정·고정 몫) | §12.4 | 아니오(measures) |
| 3 | 후검사·실행 전체 예상을 run 상태 파일에 | §16.3 | 아니오(산출물 밖) |
| 4 | 언어 물려받기 `language_index`(smoltalk2 aya 하위) | §16.4 | **예** — smoltalk2 qa(aya 하위 대화 기록이 등록만으로) |
| 5 | 끝 화면 `language_register_only`·`sample_estimate` | §16.5 | 아니오 |

contract_version 10 → 11(4 때문 — 「출력 규칙을 바꾸면 올림」).

### 16.2 표본 전용 잠금 — 사람 결정 D2-0254 (가)

- **메커니즘(D2-0255 ①)**: 파라미터 `full_run_approval` + precheck `params.full_run_approved` + 오류 `full_run_not_approved` — **hwp2md·pdf2md 와 같은 이름·같은 꼴**(`D2-NNNN@<표본 id 앞 12자>`)·같은 자리(이 기계의 config.local.yaml, 배포 config 는 null). 운영자가 승인 장치 하나만 배우면 됨. 판정 네 조건(ⓐ 표본 실행 산출물 ⓑ 같은 원천 ⓒ sample·캐시 키 밖 키를 뺀 params 가 같음 ⓓ 지금 도구로 다시 계산한 derivation_key 가 같음 = 같은 계약 판·같은 소스)은 tool.toml precheck 주석이 정본. 가리키는 표본 = 그 run 의 **원본 목록(raw) 표본 산출물**(모든 run 이 raw 를 냄 — text·qa 는 같은 실행 안의 raw 를 parent 로 씀).
- **걸리는 범위 = 판 9 어댑터 여섯**(replay·oasst2·hf_sft_pairs·hf_sft_chat·square·nemotron_safety — 13원천이 정확히 이 여섯을 씀, ㉠ recipe.yaml). 원천 이름을 코드에 두지 않음. 옛 원천(law·precedent·AI Hub·PDF)은 그대로 — 그 어댑터에 값이 있으면 `param_not_applicable`.
- **도구 단독 명령(shim)에서도**: shim 이 레시피 run 의 `params_from_config` 로 config(.local) 값을 싣고 같은 precheck 를 돌림 — spine 없이도 잠김. 레시피 배선(13 run 의 `full_run_approval: sources.full_run_approval.<원천>`)은 구현 커밋에서 풂(2026-10-29). 배선이 없어도 판 11 코드는 어댑터로 잠금 — 배선은 값을 실어 나르는 길.
- **spine 쪽**: tool.toml `[run].approval_param = "full_run_approval"`(spine.md §5.18.5 장치 그대로 — `load_tool` 조건 「`[parameters]`·`cache_ignore` 에 있음」을 이 판이 채움). spine 은 레시피가 그 키를 실은 run 만 봄(`runner._gap`) → 13 run 만 「사람 승인 대기」.
  - **정본 순서(2026-10-29 감사 RP14 뒤, D2-0255 ⑦)**: spine 은 **승인 판정을 실행 규약 검사보다 먼저** 함(지금 `runner._execute` 그대로 — 승인 대기가 「도구가 아직 spine 으로 안 뜸」보다 사람에게 먼저 알릴 일). 단 그 도구에 `[run].protocol` 이 없으면 승인 대기의 **다음 명령을 `pmodel run …` 으로 내지 않고** `tool_protocol_missing` 과 같은 안내(도구 문서 1절의 단독 명령 자리 — ingest 는 §1 표의 「일반 분야 13원천」 줄 → README 「표본으로 먼저 돌리기」 표의 그 원천 줄)를 냄 — spine.md §5.18.2 「거부될 명령을 권하지 않음」. spine 은 원천별 표본 꼴(`rows:500`·`files:1,rows:2000` 등)을 사본으로 두지 않음(정본은 README 표 한 곳). ~~이 줄의 옛 문안 「ingest 가 spine 실행 규약을 받기 전에는 `pmodel run register` 가 `tool_protocol_missing` 으로 먼저 멈춤」~~ 은 바뀐 순서와 어긋나 고침.
  - **알려진 한계**: shim 이 만든 표본은 spine 의 실행 기록(attempt)이 아니라서 `pmodel status`·`next` 는 그 run 을 「표본 없음」으로 봄 — 승인 대기 안내가 「표본부터」로 나와도 README 표의 표본을 이미 돌렸다면 그 산출물(`output/ingest/<원천>-raw/<id 12자>`)로 승인하면 됨. ingest 가 실행 규약을 받는 회차에 풀림.
- **버린 안**: ① 레시피 `sample_only: true` — 「언제나 표본만」(승인으로 풀 길이 없음)이라 결정 「승인 없이는」과 다름, 또 register 단계 전체(옛 원천 포함)에 걸림 ② config 불리언 잠금 키 — 무엇을 보고 승인했는지가 값에 묶이지 않음(코드가 바뀐 뒤에도 풀린 채) ③ 값에 날짜·이름을 적는 꼴 — 날짜·결정자는 결정 번호가 가리키는 장부 행이 이미 가짐(한 곳), 표본 id 가 「무엇을 보고」를 묶음.
- **검증용 전체 실행(D2-0254 (나))**: §16.3 의 작은 원천 넷의 전체 실행은 그 결정이 승인한 실행 — 작업 영역의 레시피 사본(config.local.yaml)에 `D2-0254@<그 원천 표본 raw id 12자>` 를 적어 돌림. 나머지 9원천의 전체 실행은 (마)대로 사람 「진행」 뒤.

### 16.3 외삽 판 11·후검사 시간·합격 기준 — 사람 결정 D2-0254 (나)

- **식**: §12.4 「외삽 식(계약 판 11)」이 정본(판 12 부터 시간만 — 메모리 몫은 §17.2 로 뺌; ~~지금 상주 메모리 증가분 × 배율 × 작업 여유 + 기저,~~ 행 길이 보정, 고정 몫).
- **후검사 시간 — 따로 냄(D2-0255 ②)**: 회차 2 표본 13원천에서 실행 전체 시간 중 단계 밖 몫(기동·사전 점검·후검사)이 단계 시간보다 큰 원천이 있음 — SQuARe 25 초 중 단계 7.4 초, FineWeb-2 한국어 25 초 중 9.3 초, Nemotron 안전 4 초 중 1.8 초(㉠ `overhead.py` — 실행 전체는 `/usr/bin/time`, 단계는 measures). measure 주석에 「단계 시간만」이라 적는 것만으로는 사람이 받는 「전체 실행 예상」이 반 이하로 나옴. measures.json 에 넣지 않는 까닭: measures.json 은 후검사 **전에** 쓰고 후검사가 그 파일을 검사함 — 뒤에 덧쓰면 검사받지 않은 값이 됨. 그래서 **run 상태 파일**(산출물 밖 — `status.sample.json`·`status.json`, content 밖)에:
  - **이름(2026-10-29 감사 RP21 뒤 고침, D2-0255 ⑦ — 구현됨)**: measure 쪽의 `extrapolated_full`·`fixed_seconds`(한 단계 안 — 표본 크기와 무관한 몫)와 뜻이 달라 상태 파일 쪽 이름을 바꿈 — ~~`timings.fixed_seconds`~~ → **`timings.outside_stage_seconds`**(단계 밖 몫: 기동·레시피 해석·사전 점검·캐시 조회), ~~상태 파일 `extrapolated_full`~~ → **`run_estimate`**(실행 전체 예상). 아래 문안은 새 이름으로 씀. 끝 화면 문안의 자리 이름 `{fixed}` 는 cli_ko 글이 이미 「기동·사전 점검」이라 그대로 둠(채우는 값만 `outside_stage_seconds`).
  - `timings` = `{raw|text|qa: {stage_seconds, postcheck_seconds}, outside_stage_seconds}` — `stage_seconds` = 그 산출물의 `ingest.wall_seconds`, `postcheck_seconds` = 그 산출물 후검사 시간, `outside_stage_seconds` = `seconds − Σ(stage_seconds + postcheck_seconds)`(기동·레시피 해석·사전 점검·캐시 조회, 0 아래면 0). 표본·전체 모두. **캐시 재사용 산출물**은 이번 실행이 쓴 시간이 아니므로 두 칸 null(0 이 아님 — 「없음」) 이고 합에서 0 으로 셈 → 그 산출물의 재사용 대조 시간은 `outside_stage_seconds` 에 듦(D2-0255 ⑥).
  - 표본 실행만 `run_estimate` = `{wall_seconds}`(판 12 — ~~`peak_rss_mb`~~ 를 뺌, §17.2) — `wall_seconds = outside_stage_seconds + Σ_단계 (그 단계 measures 의 extrapolated_full.wall_seconds + postcheck_seconds × 그 단계 multiplier)`(후검사는 고른 원천을 다시 읽어 표본 크기에 비례), ~~`peak_rss_mb` = 단계 외삽 peak 의 최대(마지막 단계 값 — §12.4 ①로 이미 최대)~~(판 12 에서 뺌). 끝 화면 `sample_estimate` 줄이 이 값을 냄(§16.5). 재사용 산출물은 단계 항(그 measures 의 외삽 시간)은 더하고 후검사 항은 뺌(그 실행에서 잰 후검사 시간이 없음 — 그만큼 작게 나옴; 정확한 예상이 필요하면 새 표본으로).
  - spine 의 끝난 뒤 2배 대조는 measures 끼리(단계 시간 대 단계 시간 — 같은 자)라 그대로. spine 의 **실행 중** 한계(경과 시간 대 단계 외삽)는 단계 밖 몫이 빠진 값과 비교하므로, ingest 가 실행 규약을 받는 회차에 상태 파일의 `run_estimate.wall_seconds` 를 읽게 고칠 일(spine 몫, 그때 — §16.10).
- **합격 기준(data-engineer 가 재고, test-engineer 가 T30 으로 묶음)**:
  - **원천 넷**: `hf_dolly15k`·`hf_nemotron_safety_ko`·`hf_oasst2` + **`hf_aya`**(작업 여유 1.3 을 정하는 데 쓰지 않은 원천 — 같은 셋으로 정하고 같은 셋으로 재면 순환). 표본 = `tools/ingest/README.md` 「표본으로 먼저 돌리기」 표의 같은 꼴(회차 2 재실행과 같음), 전체 = 같은 명령에서 `--sample` 만 뺌(승인 값 §16.2). 같은 기계·**같은 워커 수**(`num_workers` 를 양쪽에 같은 값으로 적어 대조 — 시간도 워커 수에 따라 달라짐; ~~메모리 예상은 워커 수에 따라 크게 달라짐: smoltalk2 표본 한 프로세스 최대 워커 기본 11.8 GB 대 워커 1 5.5 GB ㉢ 조율자 전달~~ 판 12 에서 메모리 대조를 뺌)·**판 12 코드**(~~판 11 코드~~).
  - **대조 짝**: 단계마다(raw·text·qa) ~~표본의 `extrapolated_full.peak_rss_mb` 대 전체의 `ingest.peak_rss_mb`~~(판 12 에서 뺌), 표본의 `extrapolated_full.wall_seconds` 대 전체의 `ingest.wall_seconds`; 실행 전체는 표본 상태 파일의 `run_estimate.wall_seconds` 대 전체 상태 파일의 `seconds`.
  - **통과**: ~~메모리 |외삽 − 실측| ≤ 0.30 × 실측(모든 단계).~~(판 12 에서 뺌 — D2-0256) 시간 |외삽 − 실측| ≤ max(0.30 × 실측, 2 초)(raw 처럼 1 초 안팎인 단계는 절대 2 초로).
  - **실패하면**: 계수를 코드에서 맞추지 않음 — 원천 × 단계마다 배율·단계 시간·후검사 시간·실측을 계약 담당에게 돌려 §12.4 를 고침(~~기저·증가분·작업 여유~~ — 판 12 에서 메모리 몫을 뺌). 큰 원천(FineWeb 등)은 이 기준으로 재지 않음 — 그 전체 실행 때 2배 알림이 자리.

### 16.4 언어 물려받기 — 사람 결정 D2-0254 (라)(Q2-130 닫힘)

- **메커니즘(D2-0255 ③)**: sources.toml `hf_smoltalk2_qwen3` 행의 새 키 **`language_index`** = `{paths, sha256, key_column, language_column, subsets}`(값 = Aya 의 두 parquet·sha256 ㉠ 2026-10-29 `sha256sum`·`inputs`·`language_code`·`[aya_dataset_Qwen3_32B_think]` — 구현 커밋에서 풂, spine·shim 의 원천 키 전달 목록이 받음 2026-10-29). 허용 목록은 recipe.yaml 의 그 run 이 **config `sources.languages_allowed.hf_aya` 를 그대로 가리킴**(Aya 의 언어를 물려받으므로 값 한 곳 — 따로 키를 두지 않음). split 색인·메타 색인처럼 파일 sha256 을 원천 항목에 박아 캐시 키에 넣음(색인 원천이 바뀌면 이 원천 산출물도 새로).
- **판정**: 대상 하위의 대화 레코드마다 **첫 사용자 발화**(NFC)를 색인에서 찾음. 색인 = `paths` 파일들의 `key_column` 글(NFC) → `language_column` 값 집합(null·빈 문자열도 값 하나로 — 목록 밖). **냄 ⇔ 색인에 있고 그 값 전부가 `languages_allowed` 안**. 그 밖은 등록만(장부 `register_only_language`, measure `ingest.records_language_register_only` — §15.2 와 같은 칸):
  - **일치 없음 → 등록만**(설계 범위, D2-0255 ③): 원천이 적은 언어를 물려받지 못하면 언어를 모르는 것이고, 허용 목록은 모르는 값을 밖에 둠(§15.2 의 null·빈 문자열 규칙과 같음) — 내용으로 언어를 짐작하지 않음.
  - **같은 글이 여러 언어**: 전부 목록 안이어야 냄 — 하나라도 밖이면 「한국어·영어만」이 깨질 수 있음.
  - **사용자 발화가 없는 레코드**: 일치 없음과 같음.
  - **정규화 범위 = 양쪽 NFC 만**(공백 접기·앞뒤 자르기 없음): ㉠ 2026-10-29(`work/ingest-r3/cd/ayamatch.py`): 15,222 대화가 모두 사용자 발화 하나, 글자 그대로·NFC 모두 하나로 일치 15,199·여러 언어 23·일치 없음 0; 공백 접기·앞뒤 자르기는 여러 언어가 26 으로 늘기만 함.
  - **대상 밖 하위**(tulu 선호·등록만 하위)는 언어를 보지 않음 — D2-0250·D2-0254 의 범위 밖.
  - 색인은 글 대신 `sha256(NFC 글의 UTF-8)` 를 키로 둬도 됨(Aya 204,112행 — 같은 판정, 메모리 작음). 색인 짓기 시간 = 외삽 `fixed_seconds`(~~메모리는 기저에 듦~~ — 판 12 에서 메모리 외삽을 뺌, §17.2).
- **결과(㉠ 위 실측)**: 언어 = 포르투갈어 8,980·스페인어 3,835·프랑스어 1,413·이탈리아어 731·독일어 240 + 두 언어 23(프랑스어·스페인어 12 · 포르투갈어·스페인어 8 · 그리스어·이탈리아어 2 · 프랑스어·말라가시어 1) — **한국어·영어 0** → aya 하위 15,222 전부 등록만, smoltalk2 qa 는 tulu 선호 쌍만 남음. 데이터 계획의 그 몫이 비는 것은 사람 물음 **Q2-131**(추천: 그대로 비움 — 사람 저작 재료가 채움).
- **버린 안**: 하위 통째 등록만(`register_only_subsets` 에 넣기) — 지금 결과는 같고 더 싸지만, 결정 문장이 「같으면 물려받음」(레코드 단위)이고 원천 판이 바뀌어 한국어·영어 질문이 생기면 결과가 달라짐; 판정 근거(일치 수)를 measure 로 남기는 쪽.
- **검사**: precheck `inputs.language_index`(파일·sha256·열·짝 파라미터 — tool.toml), `params.subsets_known`(대상 하위 이름), `params.adapter_applicability`(hf_sft_chat 의 `languages_allowed` 는 `language_index` 와 함께만). postcheck `ingest.qa_item_closure` ③(색인을 따로 다시 지어 재판정), `ingest.ledger_closure`(칸 = measure). 새 measure `ingest.qa_language_index`(qa 쪽, null ⇔ `language_index` = null — 닫힌 목록 ⑩). 새 오류 `language_index_changed`(색인 파일 sha256 다름 — split·메타 색인과 같은 꼴; 이름을 넓혀 재사용하지 않은 까닭: 회복 문구가 가리키는 파일·키가 다름).

### 16.5 끝 화면 두 줄

- 문안 정본 = cli_ko.toml `[screen.run]` 의 `language_register_only`·`sample_estimate`.
- `language_register_only`: `ingest.records_language_register_only` 가 null 이 아닌 run(표본·전체 모두) — qa 산출물 값, qa 가 없거나 그 값이 null 이면 text(같은 run 은 두 단계의 `languages_allowed` 가 같아 qa 가 null 이면 text 도 null — 내려가도 결과가 같음, 구현 그대로)(예 Aya 표본 3,452 ㉡ §15.11 구현 메모 — 판 11 재실행 값으로 대조). spine 은 공용 이름 규약 `<도구>.records_language_register_only` 로 채움(`<도구>.sample` 규약과 같은 방식).
- **줄 순서**: `sample_rows`|`sample_files` → `register_only` → `language_register_only` → `sample_estimate`(D2-0255 ⑥).
- `sample_estimate`: 표본 실행 끝에 상태 파일 `run_estimate`(§16.3)·`timings.outside_stage_seconds` 로 채움(판 12: 시간만 — 메모리 문구를 뺌, §17.2) — ~~메모리는 **「한 프로세스 최대」**(본 프로세스·워커 각각의 최대 중 가장 큰 하나 — 합 아님)라고 문장에 이름을 붙임.~~ 숫자는 정수(초 — ~~MB~~ 판 12, 천 단위 구분 없음 — §15.11 ⑥ 과 같음) — 상태 파일의 값(소수 한 자리)을 파이썬 `round()` 로(가장 가까운 정수, 꼭 .5 면 짝수 쪽). spine 쪽은 ingest 실행 규약 회차에 상태 파일을 읽게 될 때(§16.10).

### 16.6 선언 변경 — 파일별(2026-10-29, 이 회차)

| 파일 | 바꾼 것 |
|---|---|
| `tools/ingest/tool.toml` | `contract_version` 10 → 11(머리 v11 주석), `cache_ignore` 에 `full_run_approval`, 새 `[run].approval_param`, `[parameters]` **문안 세 줄**(`full_run_approval`·`language_index` 더함, `languages_allowed` 의 adapters·doc — 판 9·10 과 같은 예외: 재생성 결과가 같아야 함), precheck `params.full_run_approved`·`inputs.language_index`(+ `adapter_applicability` 주석), postcheck `qa_item_closure` ③ 주석, `[measures]` 주석(`sample`·`extrapolated_full`·`peak_rss_mb`·`wall_seconds`)과 새 `ingest.qa_language_index`(qa_side, null 목록 ⑩), 오류 `full_run_not_approved`·`language_index_changed` |
| `recipes/police/config.yaml` | 새 `sources.full_run_approval.<13원천>: null`, `hf_oasst2`·`hf_smoltalk2_qwen3` 켜기 주석(영어 보조 · 언어 물려받기), `languages_allowed` 주석 |
| `recipes/police/config.local.yaml.example` | 승인 값 예시 줄(주석) |
| `recipes/police/recipe.yaml` | 13 run 의 `full_run_approval` 배선, smoltalk2 run 의 `languages_allowed: sources.languages_allowed.hf_aya`(계약 회차에 주석으로 넣고 구현 커밋이 풂), 블록 머리 한 줄 |
| `recipes/police/sources.toml` | `hf_oasst2` 쓰임 주석, `hf_smoltalk2_qwen3` 의 `language_index`(같은 방식으로 구현 커밋이 풂) |
| `packages/pmodel-core/src/pmodel_core/spec/cli_ko.toml` | `[screen.run]` 에 `language_register_only`·`sample_estimate` |
| `docs/tools/spine.md` | §5.18.5 선언 줄에 ingest |
| `packages/pmodel-core/.../types.toml` | 바꾸지 않음(qa_jsonl 모양·사유 닫힌 목록 그대로 — 언어 거름은 「등록만」의 확장) |

### 16.7 기존 산출물에 미치는 영향

- 판 10 산출물은 13원천 **표본뿐**(하류 입력 불가) — 판 11 은 키가 달라 재사용되지 않음. 구현 뒤 **13원천 표본을 다시 돌려** 보고하고, 사람은 **그 판 11 표본의 raw id** 로 승인함(§16.2 ⓓ — 판 10 표본으로는 승인되지 않음).
- smoltalk2 qa: aya 하위 대화 기록 15,222 → 0(등록만), tulu 선호 쌍 그대로. 나머지 12원천의 기록 바이트는 판 10 과 같아야 함(계약 판·params 만 다름) — 재실행 보고에서 기록 해시로 대조.
- 판 7·8 승인 산출물 불변, 다시 돌리지 않음(`requires` 불변, §14.6 그대로).

### 16.8 시험 기준(test-engineer — 구현자와 따로)

| # | 무엇 | 통과 기준 |
|---|---|---|
| T20 | 잠금 범위 | 판 9 어댑터 합성 원천·`sample = null`·승인 null → precheck `full_run_not_approved`(끝 코드 2, status.json failures 의 item `params.full_run_approved`); 같은 조건의 옛 어댑터(law) → 통과; 같은 원천 `--sample` → 통과 |
| T21 | 승인 판정 | 그 원천 표본 raw id 로 승인 → 통과; 음성 다섯 — 없는 id · 전체 실행 산출물 id · 다른 원천 표본 · `languages_allowed` 를 바꾼 뒤 · 도구 소스 digest 가 다른 표본(흉내) → 각각 `full_run_not_approved`(메시지에 이유); 꼴 틀림 → `param_invalid`; 옛 어댑터에 값 → `param_not_applicable`; 승인 값만 바꾼 두 실행 → 같은 content_id(`cache_ignore`) |
| T22 | shim | `python -m pmodel_ingest register --recipe …`(레시피 배선, config null) → 거부; 작업 레시피 config.local.yaml 에 값 → 통과; `--precheck-only` 는 같은 항목을 알림 |
| T23 | spine 로드 | ingest tool.toml `load_tool` 문제 0(`[run].approval_param` 이 `[parameters]`·`cache_ignore` 에 있음); 레시피가 그 키를 실은 run 만 `human_input_needed`(SC-07 꼴), 싣지 않은 옛 run 은 해당 없음 |
| T24 | 외삽 식 | 합성 표본에서 measure 값으로 §12.4 식을 다시 셈(상수 대조): `peak_rss_mb = max(앞 단계 외삽, 표본 peak, 기저 + 증가분 × multiplier × work_factor + 샤드 몫)`, `rss_delta_mb ≥ 0`, qa `work_factor = 1.3`·그 밖 1.0, `fixed_seconds ≤ wall_seconds`, basis 갈래 셋(+`+hw`) |
| T25 | 행 길이 보정 | 앞 행이 짧은 합성 parquet(행 그룹 여럿) `rows_per_file` 표본 → `q` = 행 바이트 비(레코드 비와 다름), 일부만 읽은 행 그룹 안분; jsonl 꼴 = 줄 바이트; JSON 배열(square 꼴) → 두 키 null·레코드 비 |
| T26 | 상태 파일 | 표본 `status.sample.json` 에 `timings`·`run_estimate`(감사 RP21 뒤 이름), `outside_stage_seconds + Σ(외삽 단계 + 후검사 × 배율) = run_estimate.wall_seconds`; 전체 `status.json` 에는 `timings` 만; 산출물 content_id 에 영향 없음 |
| T27 | 언어 물려받기 | 합성 색인(글: 목록 안 · 밖 · 두 언어(안+밖)) + 대상 하위 대화(일치 셋 · 일치 없음 · NFD 꼴(NFC 로 일치) · 앞뒤 공백만 다름(일치 안 함)) → 기록 = 「안」·「NFD 꼴」 둘; `qa_language_index` 칸 = 다시 센 값; 장부 보존식; 대상 밖 하위는 판정 안 함 |
| T28 | 음성 대조 | 색인 sha256 틀림 → `language_index_changed`; 열 없음 → `input_schema_mismatch`; `language_index` 만(목록 없음)·hf_sft_chat 에 `languages_allowed` 만 → `param_not_applicable`; 다른 어댑터에 `language_index` → `param_not_applicable`; 판정을 끈 변이 → `qa_item_closure` 실패 |
| T29 | 끝 화면 | Aya 꼴 실행 끝 `language_register_only` 줄의 n = measure 값(표본·전체); 표본 끝 `sample_estimate` 줄 = 상태 파일 값; 사본(`cli.SCREEN_RUN`) ↔ cli_ko.toml 글자 대조 |
| T30 | 합격 기준(실제 원천 — data-engineer) | §16.3 의 원천 넷 × 단계 · 실행 전체가 기준 안 |

### 16.9 구현 단위(구현자 몫)

| 자리 | 할 일 |
|---|---|
| `register.py` | 판 상수 10 → 11. 지금 상주 메모리 자(`/proc/self/statm`, 없으면 고수위 + basis `+hw`)·단계별 기저/증가분 잴 자리(§12.4), 후검사 시간 재기 |
| `params.py` | `full_run_approval`(꼴 `^D2-[0-9]{4}@[0-9a-f]{12}$`)·`language_index`·`languages_allowed` adapters, `CACHE_IGNORE` 사본, `toolspec --write` 재생성(tool.toml 문안과 같게) |
| `checks.py` | `params.full_run_approved`(ⓐ~ⓓ — derivation_key 재계산은 기존 키 함수로), `inputs.language_index`, `adapter_applicability`·`subsets_known` 확장 |
| `adapters/hfdata.py`·`hfflow.py` | 색인 짓기(고정 몫 — 시간을 `fixed_seconds` 로), hf_sft_chat 대상 하위의 판정, census 칸 |
| `qachecks.py` | `qa_item_closure` ③(색인을 따로 지어 재판정 — 제품 함수와 따로 적은 판정) |
| `ledger.py` | `extrapolate` 판 11 식·키(`fixed_seconds`·`rss_delta_mb`·`work_factor`), 행 바이트 비 |
| `source_set.py` | `ingest.sample.row_bytes_in_sampled_files`·`row_bytes_read`(parquet 행 그룹 메타데이터·jsonl 줄 바이트) |
| `cli.py` | shim 의 원천 키 전달 목록에 `language_index`, 상태 파일 `timings`·`run_estimate`(이름 RP21), 끝 화면 두 줄(`SCREEN_RUN` 사본) |
| `errors.py`·`meaning.py` | 새 오류 둘·measure 주석 사본(`toolspec --sync-copies`) |
| `recipe.yaml`·`sources.toml` | 13 run 의 `full_run_approval` 배선, smoltalk2 `languages_allowed`, `language_index` 주석을 풂(같은 커밋 — spine 의 원천 키 전달 목록과 함께) |
| `tools/ingest/README.md` | 「표본으로 먼저 돌리기」 절에 잠금 한 줄과 승인 값 적는 법(config.local.yaml.example 을 가리킴) — 잠금이 실제로 걸리는 그 커밋에서 |
| 시험 fixture | 판 9 어댑터를 `--sample` 없이 끝까지 돌리는 기존 시험은 승인 값(합성 표본 id)을 주거나 표본으로 — 구현 몫 실패로 먼저 갈라 둠 |

### 16.10 영향받는 도구

- **ingest**(§16.9).
- **spine**: ① ~~원천 키 전달 목록에 `language_index`~~ 됨(2026-10-29) ①-2 승인 대기의 다음 명령 — 실행 규약 없는 도구면 `pmodel run` 줄 대신 도구 문서 1절 안내(§16.2 정본 순서, 감사 RP14) ①-3 끝 화면 줄 순서를 §16.5 대로(`sample_*` → `register_only` → `language_register_only` → `sample_estimate` — 지금 spine 은 register_only·language 를 먼저 냄, 감사 RP17) ② `[run].approval_param` 은 지금 코드가 받음 — 레시피 배선이 풀리면 13 run 이 「사람 승인 대기」(새 코드 없음, 시험 T23) ③ 끝 화면 `language_register_only` 를 `<도구>.records_language_register_only` 규약으로 채움, `sample_estimate` 는 ingest 실행 규약 회차에 상태 파일을 읽을 때 ④ 그 회차에 실행 중 외삽 한계를 상태 파일 값으로 ⑤ cli_ko.toml 새 두 키의 코드↔문구 폐포(spine 시험이 「쓰지 않는 문구」를 잡으면 ③ 전까지 예외 표시).
- **prep**: smoltalk2 aya 하위 대화 기록이 오지 않음(언어 거름을 prep 에 둘 일 없음). **mix**: 데이터 계획 그 몫 — Q2-131, 그리고 **oasst2 = 영어 보조로만**(한국어 몫으로 세지 않음 — 사람 결정 D2-0254 (다); mix 계약이 일반 지시 몫을 언어별로 셀 때 반영 — open.md 「계약 회차 대기 안건」).
- hwp2md·pdf2md: 무관(같은 이름의 승인 장치를 쓸 뿐 — 그 도구 계약은 그대로).

### 16.11 구현 메모(tool-builder, 2026-10-29 — 계약 판 11 구현 회차)

**바꾼 곳**: `params.py`(`full_run_approval`·`language_index`·`LanguageIndex`·`LOCKED_ADAPTERS`·`CACHE_IGNORE`·`LANGUAGE_ADAPTERS` + hf_sft_chat), `checks.py`(`approval_problems`·`language_subset_shape_probe`·precheck 세 항목 `params.full_run_approved`/`inputs.language_index`/`adapter_applicability`·`subsets_known` 확장·`recount_row_bytes`·`extrapolation_problems`), `adapters/hfdata.py`(색인 도우미·`row_bytes`), `hfflow.py`(대상 하위 판정·독립 색인 census·`language_index_problems`), `qachecks.py`(`qa_item_closure` ③), `ledger.py`(`extrapolate` 판 11 식·`current_rss_mb`), `source_set.py`(`read_language_index`·`check_language_index`·`sample_measure` 행 바이트·sidecar), `register.py`(판 상수 11·단계별 기저/증가분·후검사 시간·색인 짓기 시간), `cli.py`(shim 원천 키 `language_index`·`null` 읽기·`run_timings`·끝 화면 두 줄·`SCREEN_RUN` 사본), `errors.py`·`meaning.py`(`--sync-copies`), `recipe.yaml`(13 run 배선·smoltalk2 `languages_allowed`)·`sources.toml`(`language_index`) 주석 풂, `README.md`.

**설계 범위 안의 결정**
1. 승인 판정 ⓓ: 표본 manifest 의 `parents`·`params_hash`·그 산출물 `resolved_config.yaml` 바이트 sha256 으로 캐시 키를 **지금 도구**(contract_version·tool_version·engine_versions·source_digest)로 다시 셈해 `derivation_key` 와 비교. 표본 raw 산출물은 **같은 `--out`** 의 `ingest/<raw 이름>/<id 12자>` 에 있어야 함(다른 out 의 표본은 「없음」).
2. 언어 색인 키 = `sha256(NFC 글의 UTF-8)`. 문자열이 아니거나 빈 글인 색인 행은 넣지 않음(= 사용자 발화 없음과 같은 일치 없음). 언어 값이 null·빈 문자열·문자열이 아님은 하나의 「값 없음」(목록 밖). 대화의 `messages` 가 `{role, content}` 목록이 아니면 발화 없음 = 일치 없음 → 등록만(형식 문제로 세지 않음 — 판정이 먼저, 낸다고 가려진 뒤의 형식 문제만 `records_parse_error`).
3. 색인 짓기는 qa 단계 안(청크 전). precheck `inputs.language_index` 는 파일·sha256·열만 보고 행은 읽지 않음. `language_index.subsets` 의 하위가 대화 모양이 아니면 `param_not_applicable`(첫 사용자 발화를 messages 에서 읽으므로). 색인 파일의 sha256 은 raw 의 source_inventory sidecar 에도 들어가 캐시 키에 듦.
4. postcheck 추가(검사 이름은 그대로): `ledger_closure` ⑤ 에 `row_bytes_*` 를 원천에서 다시 셈, ⑥ 에 `extrapolated_full` 모양(키 여덟·basis 세 갈래+hw·증가분 ≥ 0·고정 몫 ≤ 단계 외삽 시간·외삽 peak ≥ 표본 peak). `qa_item_closure` ③ 은 독립 색인(NFC 글 그대로 키)으로 대상 하위를 다시 판정해 「낸 (원본 파일, 위치) 집합」이 기록과 같은지 + `qa_language_index` 칸 대조.
5. run 상태 파일의 `timings`: 이번 실행에서 재사용한 산출물은 `{stage_seconds: null, postcheck_seconds: null}`(이번 실행이 쓴 시간이 아님 — 「없음」은 0 이 아님). `extrapolated_full.wall_seconds` 의 단계 항은 재사용 산출물도 그 measures 값으로 더하고 후검사 항만 뺌.
6. 끝 화면은 `sample_*` → `register_only` → `language_register_only` → `sample_estimate` 순.
7. shim 의 `config.yaml`/`config.local.yaml` 최소 판독기가 `키: null` 을 글자로 읽으므로 `params_from_run` 이 `null`·`~` 를 값 없음으로 바꿈.

**계약과 다르게 한 곳**(→ **해소됨 2026-10-29**: spine `config.SOURCE_PASSTHROUGH` 에 `language_index` 가 들어가 `pmodel` 원천 표 로드가 받음 — 아래는 그때의 기록): §16.2·§16.6 은 recipe.yaml·sources.toml 배선을 「spine 의 원천 키 전달 목록과 같은 커밋」에 풀라고 하나, 조율자 지시로 spine 변경 없이 풀었다 → spine 의 원천 표 strict 로드가 `language_index` 를 모르는 키로 거부(`recipe_invalid`)하므로 `pmodel run register …` 는 spine-builder 가 `config.SOURCE_PASSTHROUGH`·`SOURCE_ENTRY_KEYS` 에 `language_index` 를 더하기 전까지 막힘(도구 단독 명령은 정상).

**검증**: 합성 13원천 표본→승인→전체 실행 두 번(서로 다른 out) 31 산출물 content_id 일치(표본 승인 id 도 일치), 언어 판정을 끈 변이는 `qa_item_closure`·`qa_record_closure`·`ledger_closure` 로 실패해 manifest 를 쓰지 않음, `--stop-after-chunks` 로 죽였다 재개(실제 smoltalk2 표본) 같은 content_id.

## 17. 계약 판 12 — 메모리 예상 제거·재검토 10건·표식·선호 쌍 글자 기준(ingest 회차 4, 2026-10-29 — 구현됨)

> **상태(2026-10-29 — 구현됨, §17.13)**: ~~확정 문안, 구현 전~~. 선언(tool.toml 판 12 — 머리 주석·`[parameters]` 문안 한 줄·precheck·postcheck 주석·`[measures]`·오류 둘, types.toml `qa_jsonl.enums.triage_flags` 아홉, cli_ko.toml `sample_estimate`, spine.md 외삽 알림 한 줄, sources.toml 주석 블록)과 구현(§17.13 — 코드·사본·`[parameters]` 재생성·README·sources.toml 주석 풂)이 들어감. 남은 것: 판 12 표본 13원천 재실행 보고·승인(§17.8), 다음 회차 몫(§17.12).
> **근거**: 사람 결정 D2-0256(메모리 예상 제외)·D2-0257(재검토 ①~⑩ — ⑪ 미룸)·D2-0258 (1)(표식·선호 쌍 한국어·영어만 — 「기준식은 계약에서」), 설계 결정 D2-0259(이 판 문안). 자료: `work/ingest-r4/de/REPORT.md`(새 눈 점검), 이 회차 계약 담당이 다시 잰 값 ㉠(스크립트는 세션 작업 영역 — 아래 값마다 무엇을 셌는지 적음; 모두 행 그룹 단위 스트리밍, 최대 상주 메모리 560 MB 이하).
> **정본 자리**: 판정 규칙·기준값은 이 절. 이름·오류 문구·measure 키는 tool.toml, 닫힌 표식 목록은 types.toml. 판 11 의 메모리 문안(§12.4·§16.3·§16.5)은 그 자리에 취소선 이력으로 남김.

### 17.1 범위

| # | 무엇 | 결정 | 산출물 바이트가 바뀌나 |
|---|---|---|---|
| A | 메모리 외삽 제거(§17.2) | D2-0256 | 아니오(measures·상태 파일·끝 화면) |
| ① | 묶음 하나가 실패하면 남은 묶음 취소·끝난 순서대로 영수증·읽기·쓰기 오류 이름(§17.3 ①) | D2-0257 ① | 아니오 |
| ② | 방언 `raw` 문서의 중복 묶음 키 = 전체 본문(§17.3 ②) | D2-0257 ② | **예** — replay·dolly 지문 text 의 `dup_group` |
| ③④ | 깨진 행 = 어디서나 parse error 하나(§17.3 ③④) | D2-0257 ③④ | 깨진 행이 있을 때만(13원천 ㉠ REPORT 7 — 0) |
| ⑤ | id 결합·겹침 접미사의 모호함 → 등록 시 실패(§17.3 ⑤) | D2-0257 ⑤ | 아니오(id 바뀌지 않음 — 아래 ㉠) |
| ⑥⑦ | 실질 전체 표본은 승인 요구·승인은 표본 전 단계 통과 때만(§17.3 ⑥⑦) | D2-0257 ⑥⑦ | 아니오(precheck) |
| ⑧⑨ | 본문 칸 비문자열 → 형식 오류, SQuARe `score` NaN → null(§17.3 ⑧⑨) | D2-0257 ⑧⑨ | 아니오(13원천 ㉠ 0건) |
| ⑩ | Nemotron 라벨 출처 표식(§17.3 ⑩) | D2-0257 ⑩ | **예** — Nemotron qa 의 `triage.flags` |
| C | 표식 다섯(§17.4) | D2-0258 (1) | **예** — Nemotron·oasst2·smoltalk2·YiSang-STEM qa 의 `triage.flags` |
| D | smoltalk2 선호 쌍 글자 기준(§17.5) | D2-0258 (1) | **예** — smoltalk2 qa(선호 9,829 기록이 등록만으로) |

contract_version 11 → 12(②·⑩·C·D 가 출력 규칙을 바꿈). types.toml 은 `qa_jsonl.enums.triage_flags` 에 값 아홉(C 다섯 + ⑩ 넷)을 더함(닫힌 목록 확장 — 기록 모양 불변, 판 7·8 산출물도 그대로 맞음).

### 17.2 메모리 예상 제거 — D2-0256

- **뺌**: `ingest.extrapolated_full` 의 `rss_base_mb`·`rss_delta_mb`·`work_factor`·`peak_rss_mb` 와 `basis` 의 `+hw` 꼬리, 상태 파일 `run_estimate.peak_rss_mb`, 끝 화면 `sample_estimate` 의 메모리 문구(cli_ko.toml — 이 회차에 고침), §16.3 합격 기준의 메모리 몫, §12.4 의 메모리 자·`peak_rss_mb` 식·워커 메모리 한계 줄(취소선 이력).
- **남김**: `ingest.extrapolated_full` = `{basis, multiplier, fixed_seconds, wall_seconds}`(시간 — §12.4 식 그대로), 상태 파일 `run_estimate` = `{wall_seconds}`, `timings` 그대로. 합격 기준은 시간만(§16.3 — |외삽 − 실측| ≤ max(0.30 × 실측, 2 초)).
- **실측 `ingest.peak_rss_mb`(both)는 남김**(외삽만 뺌): 값은 프로세스 끝의 getrusage 한 번이라 비용이 없고, D2-0256 의 열린 일(배포 전 「실측보다 작게 말하지 않는 상한」 방식으로 다시 열기)의 재료임. README 의 원천별 메모리 표는 이 measure 가 아니라 2026-10-16 따로 잰 프로세스 나무 PSS 합(옛 원천만 — 일반 분야 13원천 행 없음)이라 자가 다름 ~~README 원천별 메모리 표의 출처임~~. 뜻(「한 프로세스 최대」)·null 규칙 그대로.
- **spine 쪽**: 끝난 뒤 외삽 알림(spine.md §5 「외삽 알림」 ②)은 `<도구>.extrapolated_full` 에 **있는 축만** 대조함 — 키가 없으면 그 축 줄을 내지 않고, 키가 있는데 null 이면 지금처럼 「대조하지 못함」, 외삽 산출은 있는데 아는 축 키가 하나도 없으면 「대조하지 못함 … 키가 하나도 없음」 한 줄(spine.md §5.4 — 구현됨 2026-10-29, `config.extrapolation_alerts`). ~~그 전까지 ingest 전체 실행 끝에 「대조하지 못함: peak_rss_mb」 한 줄이 나옴~~.

### 17.3 재검토 10건 — D2-0257

#### ① 묶음(청크) 실패 — 즉시 중단·영수증·오류 이름

- **범위**: 청크 풀을 쓰는 모든 단계 — raw 레코드 파일 확인, text·qa 청크(판 9 어댑터 여섯과 옛 어댑터 공통).
- **영수증 순서**: 묶음은 **끝나는 순서대로** 결과·영수증을 씀(쓰기는 지금처럼 `.tmp` → fsync → 이름 바꾸기). 산출물 조립은 지금처럼 청크 목록(원천) 순서 — 출력 바이트 불변.
- **즉시 중단**: 묶음 하나가 `RowError`(레코드 하나의 형식 오류 — 세고 넘어감) 아닌 예외로 끝나면 **아직 시작하지 않은 묶음을 모두 취소**하고, 이미 돌고 있는 묶음은 끝나기를 기다려(프로세스를 죽이지 않음 — 반쯤 쓴 파일을 남기지 않게) 끝난 것은 영수증을 씀. 그다음 아래 이름으로 실패.
- **오류 이름**(status.json 의 `error_type` — 표본이면 status.sample.json):

| 무엇 | 이름 | 종료 |
|---|---|---|
| 원천 읽기 예외 — 레코드 반복자 자체가 낸 것(parquet 행 그룹 해독·파일 열기, JSON 배열 파일 해석, 원천 파일 `OSError`). oasst2 의 파일 통째 읽기(지금 `try` 밖)도 같음. jsonl 한 줄의 JSON 오류는 지금처럼 **레코드 하나의 parse error**(파일 단위 아님) | 새 `input_read_failed`(class input) | 1 |
| 산출 쓰기 예외 — 공간 없음·할당량(ENOSPC·EDQUOT) | `disk_full`(선언된 그대로) | 2 |
| 산출 쓰기 예외 — 그 밖의 `OSError`(권한·읽기 전용 등) | `output_not_writable`(선언된 그대로) | 2 |
| id 모호함(⑤) | 새 `record_id_ambiguous`(class data) | 1 |
| 그 밖 | `internal_error`(traceback) | 1 |

- **상태 파일 칸**(산출물 밖): `failed_chunk = {stage, chunk, file, start, stop, error}` — `file` = 원천 상대경로(raw 레코드 청크는 그 청크의 첫 파일), `start`·`stop` = 그 파일 안 레코드 위치 [start, stop)(0 부터 — raw 청크는 파일 목록 구간), `error` = 예외 종류와 첫 200자; `chunks = {total, reused, completed, cancelled}`.
- **재개**: 같은 명령을 다시 돌리면 영수증이 있는 묶음은 서명 대조 뒤 재사용(지금 그대로) — 실패 전 끝난 묶음을 다시 하지 않음.
- **후검사에서 처음 난 읽기 오류**: 후검사의 독립 셈(census)이 원천을 다시 읽다 난 읽기 예외도 `input_read_failed`(종료 1). 묶음 밖이라 상태 파일에 `failed_chunk`·`chunks` 는 없고 `message`·`traceback` 만 적힘(묶음 밖 예외의 공통 꼴 — 병합·쓰기 예외와 같음).

#### ② 방언 `raw` 문서의 중복 묶음 키

- `dup_group` 재료(§5.1 표): **방언 `raw` 문서(`metadata.render.dialect = "raw"` — replay 본문·dolly 지문)는 전체 text** 를 공백 정규화(연속 공백 → 1, 앞뒤 제거)한 문자열의 sha256. 첫 `# ` 줄을 빼는 규칙은 방언 `md-v1` 문서만(렌더가 붙인 제목 줄이 있는 쪽). 판정은 방언으로(어댑터 이름이 아님). `ingest.triage_recheck` 가 같은 규칙으로 다시 셈.
- 까닭: raw 문서의 첫 `# ` 줄은 렌더 제목이 아니라 원문 본문(마크다운 웹 문서의 제목) — 빼면 제목만 다르고 본문이 같은 다른 문서가 한 묶음이 됨(FineMath 샤드 1 의 거짓 중복 8 묶음 ㉢ 독립 코드 검토 — 재실행 measures `ingest.dup_groups` 로 직접 확인).

#### ③④ 깨진 행 — 어디서나 parse error 하나

- **raw 산출물은 해당 없음**: raw 단계는 파일 단위(해시·레코드 수)라 줄을 레코드로 풀지 않음 — 깨진 줄도 「넘긴 것」이고 raw 의 `records_parse_error` 는 판 7 대로 파일째 못 읽은 레코드만(깨진 줄만 있으면 0). 아래 규칙은 **text·qa 산출물**.
- **깨진 행** = 읽었으나 레코드로 풀지 못한 행(jsonl 줄 JSON 오류·객체 아님, JSON 배열 원소가 객체 아님 — 코드의 `BadRecord`)과 어댑터 표 밖 모양의 행(`RowError`). 그 레코드는 **어댑터·단계·제품·census(postcheck 의 독립 셈) 어디서나 `records_parse_error` 1** 이고 다른 칸(`records_without_output`·빈 본문)에 들지 않음. 목록은 지금처럼 산출물 logs 의 parse_errors(`<raw_id>#<위치>`).
- 고칠 두 곳: replay census 가 깨진 행을 빈 본문(`without_output`)으로도 세던 것 → parse error 만. oasst2 가 깨진 행을 조용히 버리던 것 → parse error 1(그 행을 부모로 둔 assistant 경로는 지금처럼 「부모 없음」 parse error — 다른 레코드라 이중 셈 아님).
- 보존식(§12.5)은 그대로 닫힘(칸 뜻이 바뀌지 않음 — 셈이 맞아짐).

#### ⑤ id — 꼴은 그대로, 모호하면 등록 시 실패

- **꼴(판 9 그대로)**: 여러 칸 id = 칸 값을 `:` 로 이음(§14.3 ① 표), 위치 꼴 = `<rel>:<위치>`(§14.2 ②), 겹침 접미사 = `:N`(둘째부터, 원천 순서 — types.toml 필드 규약). 꼴을 바꾸지 않는 까닭: 접미사 `:N` 은 판 7·8 의 승인 QA 산출물(법령 QA·AI Hub 등)과 types.toml id 규약·소비 시험이 함께 쓰는 꼴이라 바꾸면 옛 산출물과 갈림.
- **모호하지 않게 하는 조건 둘(어기면 즉시 실패 `record_id_ambiguous`)**:
  - (가) **결합 칸**: `id_fields` 가 둘 이상이면 **마지막 칸을 뺀 칸** 의 값(조각 규칙 `id_part` 뒤)에 `:` 가 없어야 함. 원천 키에는 `:` 가 없으므로(파라미터 꼴) 앞에서부터 `:` 로 자르면 칸이 하나로 정해짐. 위치 꼴은 위치가 숫자라 뒤에서 자르면 하나로 정해짐 — 조건 없음. 레코드에서 걸리면 그 묶음의 실패(①)로 멈춤.
  - (나) **접미사**: 접미사를 붙인 id 가 같은 산출물의 다른 레코드의 원래 id(접미사 없는 id)와 같으면 실패 — 병합(`merge_qa`·문서 id 겹침 처리)이 접미사를 매긴 직후 대조. 지금은 이 경우 postcheck 의 id 유일 검사(`postcheck_failed`)로 늦게 걸리던 것을 이름 있는 오류로 앞당김.
- **기존 산출물 id 는 바뀌지 않음** ㉠ 2026-10-29: FineMath `warc_filename` 6,699,493 행 중 `:` 든 값 0(두 칸 id 의 유일한 원천), FineWeb-2·FineWeb-Edu 는 한 칸(`<urn:uuid:…>` — 접미사 붙은 id 는 `>` 로 끝나지 않아 원래 id 와 같아질 수 없음), oasst2(uuid)·Nemotron(16진) QA id 에 `:` 없음.

#### ⑥ 실질 전체 표본 — 전체 실행으로 봄

- precheck `params.full_run_approved` 는 `sample ≠ null` 이어도 **고른 파일 = location 의 모든 파일**이고 **(`rows_per_file` 없음 또는 `rows_per_file` ≥ 고른 파일 각각의 레코드 수의 최대)** 이면 그 실행을 전체 실행으로 보고 같은 승인 판정을 함(승인 값이 없으면 `full_run_not_approved` — 메시지: 「표본 꼴 <꼴> 은 원천 전체를 읽음(파일 N/N, 행 상한 M ≥ 최대 레코드 수 K) — `--sample` 을 빼고 승인 값으로 돌림」). 예: `fraction:1`, `files:<N ≥ 전체>`, 파일이 하나인 원천의 `fraction:0.5`, 모든 파일보다 큰 `rows:`.
- 레코드 수 = raw 단계와 같은 셈(parquet 꼬리 행 수, jsonl 비지 않은 줄 수, JSON 배열 길이). 행 상한이 있고 모든 파일을 고를 때만 셈(그 밖은 파일 수로 판정 끝).
- **승인 근거 ⓐ 강화**: 승인 값이 가리킨 표본 raw 산출물이 실질 전체 표본이면(그 measures `ingest.sample` 의 `files_sampled = files_located` 이고 `records_unread` 가 null 또는 0) 승인 근거가 아님.

#### ⑦ 승인은 표본의 모든 단계가 후검사를 통과했을 때만

- 승인 판정에 **ⓔ** 를 더함: 승인 값이 가리킨 표본 raw 와 같은 실행의 **모든 단계 산출물이 완성**(manifest 있음 = 후검사 통과)이어야 함 — 어댑터가 `produces_text` 면 이 run 의 text 출력 이름 아래, `produces_qa` 면 qa 출력 이름 아래에 「parents 에 그 raw 의 content_id 가 들고, resolved_config params 에서 cache_ignore 키를 뺀 것(sample 포함)이 그 raw 의 것과 같은」 완성 산출물이 하나 이상. 없으면 `full_run_not_approved`(메시지: 「표본의 <단계> 산출물이 없음 — 후검사 실패 또는 미완; 표본을 다시 돌려 끝까지 통과시킴」).
- 상태 파일을 보지 않는 까닭: 상태 파일은 다음 표본 실행이 덮어씀 — 불변인 산출물로 판정.

#### ⑧ 본문 칸의 비문자열 — 한 규칙: 형식 오류

- **판 9 어댑터 여섯**의 본문 칸(문서 본문·질문·지시·답·지문·대화 발화·선호 후보·응답 — 어댑터 표가 「본문으로 옮긴」 열)의 값은 **문자열 또는 null 만**. 그 밖의 형(수·불리언·목록·객체)은 그 레코드의 형식 오류(`RowError` — ③④ 규칙대로 parse error 1). `str()` 로 바꾸지 않음(원천이 준 적 없는 본문이 생김). 제품과 census(독립 셈)가 같은 규칙. **단계별로 보는 칸이 다름**: text 단계(hf_sft_pairs)는 지문 칸만 읽으므로 text 산출물의 형식 오류는 지문 칸의 비문자열뿐이고, 질문·지시·답·응답의 비문자열은 **qa 산출물의 parse error 로만** 잡힘(그 레코드의 text 장부는 지문이 정상이면 영향 없음).
- 라벨 칸(category·`prompt_label` 등)은 지금처럼 값 그대로·`_dec`(라벨은 원천마다 수 라벨이 있음 — 본문 규칙 밖). 판 8 까지의 어댑터는 그대로(공용 `text_or_none` 을 바꾸지 않음 — 옛 승인 산출물 바이트 보존).
- ㉠ 2026-10-29: dolly(15,011 × 세 칸)·SQuARe(질문 139,854·응답 88,657)·Nemotron(프롬프트 42,393·응답 20,735)의 본문 칸은 모두 문자열 또는 null, parquet 원천은 열 형이 문자열 → 지금 원천의 바이트 불변.

#### ⑨ SQuARe `score` 의 NaN

- `answer.grades[].score` 도 §14.2 ④ 의 NaN·±Infinity → null 규칙을 거침. ㉠ `acceptable?` 88,657 개 모두 정수, NaN 0 → 바이트 불변.

#### ⑩ Nemotron 라벨 출처 — 기록마다 표식

- **원천 칸**(㉠ 2026-10-29 전수 42,393 행): `prompt_label_source` = human 30,604 · llm_jury 11,789; `response_label_source` = llm_jury 21,125 · null 15,801 · human 4,723 · refusal_data_augmentation 744.
- **표식**(`triage.flags` — 「사람」은 표식 없음):

| 원천 값 | 표식 | 걸리는 기록 ㉠ |
|---|---|---|
| `prompt_label_source = llm_jury` | `prompt_label_by_model` | 11,789 |
| `response_label_source = llm_jury`, 그 기록에 응답 등급이 있을 때(kind graded) | `response_label_by_model` | 14,670 |
| `response_label_source = refusal_data_augmentation` | `response_label_augmented` | 744(모두 응답 있음 — 기록 `origin_method = llm_assisted` 는 §14.3 ⑥ 그대로) |
| 두 칸 중 하나가 위 값·human·null 밖 | `label_source_unknown` | 0 |

  응답이 없는 기록(kind label)은 응답 라벨을 기록에 싣지 않으므로 응답 쪽 표식도 없음(원천 값은 `metadata.src` 에 그대로).
- **표식으로 한 까닭(새 metadata 칸이 아님)**: types.toml `qa_jsonl` record 에 칸을 더하면 모든 QA 기록의 필수 키가 되어 판 7·8 승인 산출물(그대로 쓰임)이 소비 도구의 모양 검사에 걸림. 닫힌 표식 목록을 넓히는 것은 옛 산출물에도 맞음. 원천의 원래 값은 `metadata.src` 의 두 칸에 그대로 있고 census `qa_label_cardinality` 가 셈.
- **지금은 모두 사용**(D2-0257 ⑩) — 혼합 단계가 「모델 판정분 비중」을 고르는 자리는 mix 계약 안건(이 판은 표식만). measure 는 `ingest.qa_flag_counts`(새 measure 없음).

### 17.4 표식 — D2-0258 (1)

| 표식 | 어댑터 | 판정자 | ㉠ 2026-10-29 |
|---|---|---|---|
| `prompt_redacted` | `nemotron_safety` | 원천 칸 `reconstruction_id_if_redacted` 가 null 아님(NaN → null 뒤) **또는** 프롬프트가 빔(null·공백뿐). 글자 「REDACTED」 를 판정자로 쓰지 않음(원천 칸이 먼저) | 972 행(id 953 종 — Nemotron id 겹침) = `work/ingest-r4/de/nemotron_redacted_or_blank_prompt_ids.txt` 와 같은 집합. 칸이 있는 970 행은 모두 프롬프트 = "REDACTED", 그 밖에 "REDACTED" 든 프롬프트 0. 빈 2 행은 `prompt_missing`(exclude)도 그대로 |
| `think_truncated` | 판 9 QA 어댑터 다섯(`oasst2`·`hf_sft_pairs`·`hf_sft_chat`·`square`·`nemotron_safety`) | 모델 쪽 글(`answer.text`·`answer.ranking[].text`·`prompt.options[].text`·`dialogue.messages[role = assistant].text`) 가운데 하나라도 **마지막 `<think>` 뒤에 `</think>` 가 없음**(글 안 마지막 `<think>` 위치 > 마지막 `</think>` 위치). 문서(text_jsonl)는 보지 않음 | smoltalk2 tulu 선호 2,166 기록(chosen 838 · rejected 1,384 — 둘 다 56), YiSang-STEM 7,062, smoltalk2 SFT 하위 62(지금 모두 기록을 내지 않는 하위), Magpie 0, oasst2 0 |
| `last_turn_deleted` | `oasst2` | 기록의 마지막 메시지(그 assistant 행)의 `deleted = true`(`metadata.src.path_deleted` 끝 값) | 언어 거름 뒤 40,501 경로 중 1,910 |
| `last_turn_review_rejected` | `oasst2` | 마지막 메시지의 `review_result = false`(null 은 표식 없음 — 검토 없음) | 966(둘 중 하나 2,739) |
| `forbidden_self_intro_regex` | `oasst2` | 경로의 assistant 메시지 글 가운데 하나라도 아래 정규식에 걸림(파이썬 `re.search`) | 메시지 39(응답 85,318 전수) = `work/ingest-r4/de/oasst2_chatgpt_msgids.txt` 와 같은 집합, 기록 64 |

정규식(반입 점검 `scripts/research/2026-10-18_external_intake/check_generators.py` 의 `SELF_FORBIDDEN` 그대로 — 바꾸면 이 절과 코드 사본을 함께):

```
(?i)(I am|I'm) (ChatGPT|Claude|Gemini|Bard)\b|(trained|developed|created|made) by (OpenAI|Anthropic|Google DeepMind)|저는 (ChatGPT|챗GPT|챗지피티|클로드|Claude|제미나이|Gemini|바드)|(OpenAI|오픈AI|Anthropic|앤트로픽)(가|에서|이) (개발|만든|훈련)
```

- **칸**: 모두 `triage.flags`(exclude_reason 아님 — 「확실히 쓸 수 없는 것」이 아니라 거를지는 prep, D2-0258 (3) 미정). 셈 = `ingest.qa_flag_counts`. `ingest.qa_triage_recheck` 가 기록만으로 다시 셈(필요한 원천 칸 `reconstruction_id_if_redacted`·`path_deleted`·`path_review_result` 는 `metadata.src` 에, 글은 기록 안에). 표식은 `dup_group` 재료에 들지 않음.
- **`forbidden_self_intro_regex` 는 §5.2 「구조로 확정되는 사실만」의 예외** — 내용 정규식이고 사실 서술도 걸림(반입 기록 2026-10-18: 39 중 「ChatGPT is a language model developed by OpenAI …」 꼴 다수). 사람 결정 D2-0258 (1) 이 이 목록을 표시하라고 정해 그대로 옮김. 이름에 `_regex` 를 붙여 「정규식 적중」 이지 「자기소개 판정」이 아님을 드러냄. 판단·제거와 다른 원천(smoltalk2 46·Nemotron 1 — D2-0104 ⑤)은 prep 몫 그대로 — 넓히지 않음.
- `think_truncated` 를 다섯 어댑터에 다 건 까닭: 규칙이 원천 이름에 묶이지 않는 글 구조(표지 짝)라 원천마다 고를 이유가 없음; 지금 걸리는 원천은 위 표뿐.

### 17.5 smoltalk2 선호 쌍 — 한국어·영어만(D2-0250) 글자 기준

- **대상**: 원천 항목 새 키 `language_script_subsets`(하위 이름 목록 — smoltalk2 는 `tulu_3_8b_pref_mix_Qwen3_32B_Qwen3_0.6B_think` 하나), 같은 이름의 파라미터(`hf_sft_chat` 만, `languages_allowed` 와 함께만, 대상 하위는 선호 모양). **`language_index` 없이 `language_script_subsets` 만 있는 구성은 불허** — `hf_sft_chat` 의 `languages_allowed` 는 판 11 대로 `language_index` 와 함께만 받으므로(따로면 `param_not_applicable`) 글자 기준도 그 짝이 있는 구성에서만 씀; smoltalk2 run 은 둘 다 씀(허용을 넓히는 것은 다음 판의 안건 — 지금 쓰는 원천이 없음). 언어 칸이 없는 하위라 글자 종류로 가름.
- **판정**(행이 어댑터 표 모양일 때만 — 형식 오류 행은 ③④ 로 먼저 셈): 프롬프트 = 선호 쌍의 `prompt` 열(NFC). **글자** = 유니코드 일반 범주 `L*` 인 코드포인트. **한글** = U+1100–11FF · U+3130–318F · U+A960–A97F · U+AC00–D7A3 · U+D7B0–D7FF, **라틴** = A–Z · a–z · U+00C0–024F · U+1E00–1EFF · U+FF21–FF3A · U+FF41–FF5A. **냄 ⇔ 글자 수 ≥ 1 이고 (허용 글자 수) / (글자 수) ≥ 0.5**. 그 밖(글자 없음 포함)은 등록만 — 장부 `register_only_language`, measure `ingest.records_language_register_only`(§15.2 와 같은 칸).
- **허용 글자 = `languages_allowed` 에서 유도**(도구 상수 대응표): `kor`·`ko` → 한글, `eng`·`en` → 라틴. 목록에 대응표 밖 값이 있으면 precheck `param_not_applicable`(글자로 가를 수 없는 언어). smoltalk2 run 의 목록 = config `sources.languages_allowed.hf_aya`(`[kor, eng]`) → 한글·라틴 — 사람 값은 그 키 한 곳 그대로.
- **기준값 0.5(설계 범위의 도구 상수 — config 에 두지 않음; 바꾸면 이 줄과 코드를 함께)**: ㉠ 2026-10-29 tulu 10 파일 전수 216,385 프롬프트(행 그룹 스트리밍, 최대 90 MB): 비율 < 0.5 = 9,794, 글자 없음 35 → **등록만 9,829(4.54%), 냄 206,556**. 다른 값이면 0.7 → 11,206 · 0.8 → 12,071 · 0.9 → 12,816(+ 글자 없음 35). 0.5 를 고른 까닭: 「글자의 과반이 허용 글자」 = 프롬프트의 주 글자. 0.5~0.9 사이 약 3,000 건은 표본을 보면 영어 지시 + 외국어 글(번역 과제 — 「Translate …」·「You are given a sentence in Hebrew …」)로 지시 언어가 영어; 0.5 아래는 주된 글자가 키릴 4,152 · 아랍 1,462 · 데바나가리 595 · 그 밖 3,585.
- **글자 없음 → 등록만**: 언어를 모르면 밖(§15.2·§16.4 와 같은 규칙). 빈 프롬프트 3 행(지금 `prompt_missing`)도 여기로 감.
- **한계(사람에게 보고)**: 라틴 글자를 쓰는 다른 언어(스페인어·프랑스어·베트남어 등)는 가르지 못함 — 원천에 언어 칸이 없고 내용으로 언어를 짐작하지 않음(§16.4 원칙). 참고 ㉠: 강세 라틴 글자를 밖으로 쳐도(기준 0.9) 14,400 으로 1,584 늘 뿐이라 강세로는 언어를 가르지 못함.
- **measure** `ingest.qa_language_script`(qa 쪽): `{records_judged, no_letters, below_ratio, emitted}` — null ⇔ `language_script_subsets` 가 빔(닫힌 null 목록 ⑪). `records_judged − emitted` = `records_language_register_only` 의 그 하위 몫.
- **검사**: precheck `params.adapter_applicability`(위 짝 조건), `params.subsets_known`(대상 하위 이름); postcheck `ingest.qa_item_closure` ③(원천을 다시 읽어 따로 적은 판정으로 재판정 — §16.4 와 같은 자리), `ingest.ledger_closure`.
- **배선**: sources.toml 키는 계약 회차에 주석으로 두고 구현 커밋이 풂(2026-10-29 — §17.13; spine 은 이미 받음) — ~~주석으로 둠~~ 까닭: spine 의 원천 키 목록(`config.SOURCE_PASSTHROUGH`·`SOURCE_ENTRY_KEYS`)과 shim(`cli.SOURCE_PASSTHROUGH`)이 받기 전에 풀면 `pmodel run` 이 모르는 키로 거부(§16.11 의 `language_index` 와 같은 순서). 구현 커밋이 풂.

### 17.6 승인 기록의 꼴 — 그대로

- 꼴: 이 기계의 `config.local.yaml` 에 `sources.full_run_approval.<원천 키>: D2-NNNN@<표본 raw 산출물 id 앞 12자>`(§16.2 · README 「표본으로 먼저 돌리기」 — 같음 ㉠ 2026-10-29). 결정 번호 = 사람이 「진행」을 정한 장부 행.
- 판 12 에서 달라지는 것: 판 11 표본은 키(계약 판)가 달라 승인 근거가 아님 → 구현 뒤 13원천 표본을 다시 돌려 **그 raw id** 로 승인. 승인 조건에 ⑥(실질 전체 표본 아님)·⑦(표본 전 단계 완성)이 더해짐 — README 의 승인 줄에 두 조건을 한 줄씩(구현 회차에 적용됨).

### 17.7 선언 변경 — 파일별(2026-10-29, 이 회차)

| 파일 | 바꾼 것 |
|---|---|
| `tools/ingest/tool.toml` | `contract_version` 11 → 12(머리 v12 주석), `[parameters]` 문안 한 줄(`language_script_subsets` — 판 9~11 과 같은 예외: 재생성 결과가 같아야 함), precheck 주석(`params.adapter_applicability`·`params.full_run_approved` ⑥⑦), postcheck 주석(`triage_recheck` ②·`qa_triage_recheck` 표식·`qa_item_closure` ③ 글자 판정), `[measures]` — `extrapolated_full`·`peak_rss_mb` 주석, 새 `ingest.qa_language_script`(qa_side, null 목록 ⑪), 오류 `input_read_failed`·`record_id_ambiguous`, `full_run_not_approved` 회복 문구(⑥⑦) |
| `packages/pmodel-core/.../types.toml` | `qa_jsonl.enums.triage_flags` += `prompt_redacted`·`think_truncated`·`last_turn_deleted`·`last_turn_review_rejected`·`forbidden_self_intro_regex`·`prompt_label_by_model`·`response_label_by_model`·`response_label_augmented`·`label_source_unknown`(아홉 — C 다섯 + ⑩ 넷) |
| `packages/pmodel-core/.../cli_ko.toml` | `[screen.run].sample_estimate` 에서 메모리 문구를 뺌 |
| `docs/tools/spine.md` | 외삽 알림 ② 에 「있는 축만 대조」 한 줄 |
| `recipes/police/sources.toml` | `hf_smoltalk2_qwen3` 에 `language_script_subsets` 주석 블록(구현 커밋이 풂 — 풀림 2026-10-29, §17.13) |
| `recipes/police/config.yaml`·`recipe.yaml` | 바꾸지 않음(새 사람 값 없음 — 글자 기준은 계약 상수, 허용 목록은 `sources.languages_allowed.hf_aya` 그대로) |

### 17.8 기존 산출물에 미치는 영향

- 판 11 산출물은 13원천 **표본뿐**(하류 입력 불가) — 판 12 는 계약 판이 달라 재사용되지 않음. 구현 뒤 **13원천 표본을 다시 돌려** 보고하고, 사람은 그 판 12 표본의 raw id 로 승인(§17.6). 전체 실행은 그 보고 뒤 사람 「진행」에 원천별 동시(D2-0258 (2)).
- 기록·문서 바이트가 바뀌는 곳(재실행 보고에서 판 11 표본과 기록 해시로 대조): replay 셋의 text(`dup_group` — ②), dolly text(첫 줄이 `# ` 인 지문만), Nemotron qa(⑩·`prompt_redacted`), oasst2 qa(표식 셋), smoltalk2 qa(선호 9,829 등록만 + `think_truncated`), YiSang-STEM qa(`think_truncated`). 그 밖(aya·Magpie·SQuARe·등록만 둘)의 기록 바이트는 판 11 과 같아야 함(계약 판·params 만 다름).
- **id 는 바뀌지 않음**(⑤ ㉠). 판 7·8 승인 산출물은 불변·다시 돌리지 않음(`requires` 불변, types.toml 변경은 닫힌 표식 목록 확장뿐 — 옛 산출물도 `qa.enums` 를 통과).

### 17.9 시험 기준(test-engineer — 구현자와 따로)

| # | 종류 | 무엇 |
|---|---|---|
| T31 | 단위·음성 | 묶음 셋 중 둘째가 `RuntimeError` → 시작 안 한 묶음은 취소(셋째 영수증 없음)·첫째 영수증 있음·`internal_error`·상태 파일 `failed_chunk`·`chunks`; 같은 명령 재실행이 첫째를 재사용하고 같은 content_id |
| T32 | 단위·음성 | parquet 행 그룹을 깨뜨린 합성 파일 → `input_read_failed`(종료 1); 산출 디렉터리를 읽기 전용으로 → `output_not_writable`; oasst2 파일 통째 읽기 실패도 `input_read_failed` |
| T33 | 단위 | raw 방언 문서 둘이 첫 `# ` 줄만 다르고 본문이 같음 → 다른 `dup_group`(판 11 은 같은 묶음 — 음성 대조), md-v1 문서는 그대로; `triage_recheck` 통과 |
| T34 | 단위·음성 | jsonl 깨진 줄 하나가 있는 replay·oasst2·hf_sft_pairs 합성 원천 → text·qa 산출물 각각 `records_parse_error` = 1(raw 는 0 — 줄을 풀지 않음, §17.3 ③④), `without_output` 불변, 장부 보존식 닫힘; 제품만 고쳐 census 를 그대로 둔 변이는 `qa_record_closure`·`ledger_closure` 로 실패 |
| T35 | 음성 | 두 칸 id 의 앞 칸에 `:` → `record_id_ambiguous`; 자연 id `X:2` 와 겹침 `X` 둘 → `record_id_ambiguous`; 정상 원천은 판 11 과 같은 id |
| T36 | 음성 | 승인 값 없이 `fraction:1`·`files:<전체>`·모든 파일보다 큰 `rows:` → `full_run_not_approved`; 실질 전체 표본의 raw id 로 승인 → 거부(ⓐ); 표본 qa 산출물을 지운(후검사 실패 흉내) 표본으로 승인 → 거부(ⓔ) |
| T37 | 음성 | 본문 칸에 수·목록이 든 jsonl 행 → parse error 1(본문 「42」 기록이 생기지 않음), SQuARe `acceptable?` = NaN → `score` null |
| T38 | 단위 | Nemotron 합성 행 — 라벨 출처 조합마다 표식(⑩ 표), 표 밖 값 → `label_source_unknown`; `prompt_redacted`(칸 있음·빈 프롬프트) |
| T39 | 단위 | `think_truncated`: 닫힘 있음·없음·둘째 `<think>` 만 열림·사용자 글에만 열림(표식 없음); oasst2 표식 셋(정규식 적중 메시지가 경로 중간에 있어도 표식) |
| T40 | 단위·음성 | 글자 기준: 한글·라틴·키릴·글자 없음·경계 0.5 정확히(냄); 허용 목록에 대응표 밖 값 → `param_not_applicable`; 판정을 끈 변이는 `qa_item_closure` 로 실패 |
| T41 | 실데이터(corpus 있는 기계) | 표식 셋의 판정 집합 = `work/ingest-r4/de/` 의 id 목록 두 파일(전체 실행 뒤 — 표본은 부분집합), smoltalk2 tulu 등록만 9,829·oasst2 1,910·966·64(전체 실행 뒤) |
| T30′ | 합격 기준 | §16.3 의 T30 을 시간만으로(메모리 대조 삭제) |

### 17.10 구현 단위(구현자 몫)

| 파일 | 할 일 |
|---|---|
| `register.py` | `CONTRACT_VERSION = 12`; `run_text_chunks`·raw 레코드 청크 풀 — 끝나는 순서 영수증·실패 시 남은 묶음 취소·오류 분류·상태 파일 `failed_chunk`·`chunks`; `body_hash` 를 방언별로(②); 외삽에서 메모리 칸 제거·상태 파일 `run_estimate` 에서 `peak_rss_mb` 제거 |
| `hfflow.py` | 반복자를 `try` 안으로(읽기 예외 → `input_read_failed`), oasst2 분기의 깨진 행 셈(③④), census 의 replay 깨진 행(③④), 글자 판정(§17.5)·measure `qa_language_script` |
| `adapters/hfdata.py` | 본문 칸 형 규칙(⑧)·`score` clean(⑨)·id (가) 검사(⑤)·표식 아홉의 판정 함수(제품) |
| `qaflow.py`·문서 id 겹침 처리 | 접미사 매긴 뒤 (나) 대조(⑤) |
| `qachecks.py`·`checks.py` | `qa_triage_recheck` 에 표식 아홉(독립 사본), `approval_problems` 에 ⑥ⓐ·ⓔ, `params.adapter_applicability` 에 `language_script_subsets` |
| `params.py`·`toolspec` | 파라미터 `language_script_subsets` → `[parameters]` 재생성(문안과 같아야 함) |
| `errors.py`·`meaning.py` | 오류 둘·`full_run_not_approved` 회복 문구 사본, measure 뜻 사본 |
| `cli.py`(shim) | `SOURCE_PASSTHROUGH` 에 `language_script_subsets`; 끝 화면 `sample_estimate` 에 `peak_mb` 를 넘기지 않음 |
| `recipes/police/sources.toml` | `language_script_subsets` 주석 풀기(spine 원천 키 목록과 같은 커밋 뒤) |
| `tools/ingest/README.md` | 메모리 예상 문구 정리(외삽 = 시간만, 실측 메모리 표는 그대로), 승인 줄에 ⑥⑦ 두 조건, 표식 아홉·글자 기준 한 줄씩 |

### 17.11 영향받는 도구

- **ingest** — 위 구현 단위 전부.
- **spine** — ① 외삽 알림 ② 는 `extrapolated_full` 에 있는 축만(spine.md 적음) ② 원천 키 목록(`config.SOURCE_PASSTHROUGH`·`SOURCE_ENTRY_KEYS`)에 `language_script_subsets`.
- **pbench** — `qa_jsonl` 소비자: 표식 목록이 넓어질 뿐(모양 불변) — 영향 없음을 확인만.
- **prep·mix(계약 미작성)** — 새 표식을 읽어 거를지(prep — D2-0258 (3) 미정)·라벨 출처 표식으로 모델 판정분 비중을 고를지(mix — D2-0257 ⑩)는 그 계약의 안건. 이 판은 표시만.

### 17.12 남은 것

- 사람 결정 대기(D2-0258 (3) — 이 판 밖): 평가 문항–학습 자료 겹침 공통 검사, REDACTED·잘림·oasst2 표식분·YiSang 안내문 616 행 제거, 영어 사고 구간 정책.
- 미룸(D2-0257 ⑪): postcheck 재독 성능·메모리(배포 준비 때). 메모리 예상을 다시 열 때(D2-0256 열린 일)는 「실측보다 작게 말하지 않는 상한」 방식으로 이 절을 고침.

### 17.13 구현 메모(tool-builder, 2026-10-29 — 계약 판 12 구현 회차)

**바꾼 곳**: `register.py`(`CONTRACT_VERSION = 12`·`run_text_chunks` 재작성·`chunk_failure`·raw 묶음 분류·`body_hash(text, dialect)`·`IngestError.extra`), 새 `chunkerr.py`(`InputReadError`·`IdAmbiguous`·분류·`failed_chunk` 자리), `ledger.py`(`extrapolate` 시간만·메모리 도우미 삭제), `adapters/hfdata.py`(`read_slice` 가 반복자 예외를 `InputReadError` 로·`BODY_COLUMNS`/`check_body`(⑧)·`doc_id`(⑤ 가)·`clean(score)`(⑨)·`marker_flags`(C·⑩)·`script_verdict`(D)), `hfflow.py`(oasst2 깨진 행 셈·census 의 replay/oasst2 깨진 행·본문 형·id 레지스트리 ⑤ 나·글자 기준 청크 판정과 독립 census·`marker_flags` 적용), `qaflow.py`(`merge_qa` ⑤ 나), `checks.py`(`EXTRAP_KEYS` 넷·`approval_problems` ⓐ 강화·ⓔ·`_sample_is_full`(⑥)·replay 의 parse error 대조·`language_script_subsets` precheck), `qachecks.py`(표식 아홉 독립 사본·`qa_language_script` 대조), `params.py`(`language_script_subsets`), `cli.py`(`failed_chunk` 상태 파일·쓰기 오류 분류·`SOURCE_PASSTHROUGH`·`sample_estimate` 사본), `errors.py`·`meaning.py`(`toolspec --sync-copies`), README, `recipes/police/sources.toml`(`language_script_subsets` 주석을 풂 — spine `config.SOURCE_PASSTHROUGH` 가 이미 받음 확인).

**설계 범위 안의 결정**
1. 묶음 풀: 돌고 있는 묶음 수를 워커 수로 묶는 느린 제출(미리 다 내보내지 않음) — 실패하면 「시작 안 한 묶음」이 분명해 `chunks.cancelled` = 시작하지 않은 수. `chunks` 는 계약대로 네 키뿐(실패한 묶음은 `failed_chunk` 가 말함). 같이 끝난 묶음은 todo 순으로 영수증을 씀.
2. 분류: 워커 예외가 `InputReadError`(= `read_slice` 의 반복자 예외 — 파일 열기·행 그룹 해독·JSON 배열 해석·OSError) → `input_read_failed`, `IdAmbiguous` → `record_id_ambiguous`, 그 밖 `OSError` → errno 가 ENOSPC·EDQUOT 면 `disk_full` 아니면 `output_not_writable`, 나머지 `internal_error`(traceback 은 상태 파일에). 묶음 밖(주 프로세스의 id 레지스트리·병합·샤드 쓰기) 예외도 같은 분류를 cli 가 함 — 이때는 `failed_chunk` 가 없음(묶음 실패가 아님).
3. raw 레코드 파일 확인 묶음: 안쪽 풀의 `OSError`(원천 파일 해시·열기)는 `input_read_failed`, 영수증 쓰기 `OSError` 는 쓰기 오류 이름. 묶음은 순서대로라 `cancelled` = 남은 묶음 수.
4. ⑧ 본문 칸: 어댑터 표의 본문 열을 `BODY_COLUMNS`(모양·하위별)에 두고 레코드를 만들기 **앞**에서 검사. 형식 검사가 언어·글자 판정보다 먼저(§17.5 문안) — hf_sft_pairs 의 언어 판정도 같은 순서로 맞춤(판 10 에서는 언어 판정이 먼저였으나 두 조건이 겹친 레코드가 실데이터에 없음). dolly 꼴 text 단계는 지문 칸만 읽으므로 지문 칸의 형만 봄(다른 본문 칸의 형 오류는 qa 단계가 셈 — 단계마다 자기가 읽은 칸의 오류를 셈).
5. 표식 아홉은 기록을 다 만든 뒤(`apply_origin` 다음) 기록만 보고 붙임(`marker_flags(adapter, rec)`), `exclude_reason` 은 건드리지 않음. `response_label_augmented` 는 표 그대로 원천 값만 조건(응답 유무를 보지 않음 — 실데이터 744 건이 모두 응답 있음), `response_label_by_model` 은 응답 등급이 있을 때(kind graded)만.
6. 글자 기준 판정은 기록을 만든 **뒤**(형식 오류가 먼저 RowError) 프롬프트로 하며, 판정한 레코드 수 `records_judged` 는 형식이 표 안인 선호 레코드만. 경계는 정수 비교(`2 × 허용 ≥ 글자`)로 0.5 정확히 냄.
7. ⑥ 실질 전체 표본: 메시지는 계약 문안 뒤에 승인 판정의 원래 문장을 이어 붙임(승인 값이 있고 맞으면 통과). 레코드 수는 `count_records`(raw 와 같은 셈).
8. ⓔ: 승인 값이 가리킨 raw 의 `content_id` 를 `parents` 에 가진 산출물을 그 단계 출력 이름 아래에서 찾고 `resolved_config` params 가 raw 의 것(sample 포함)과 같은지 대조 — 출력 이름은 precheck 가 받은 이름(없으면 `<원천>-text`·`-qa`).

**계약과 다르게 한 곳**: 없음. 시험 쪽 변경 둘(내 파일): `unit/test_hf_impl_selfcheck.py`(승인용 표본이 단일 파일 원천에서 실질 전체가 되지 않게 `files:1,rows:2`, 외삽 식 시험을 시간만으로), `test_ingest_h15_te.py`(판 8 산출물 대조의 허용 새 키에 `language_script_subsets` = 빈 목록 — 한 줄).

**검증**: 실제 원천 표본 둘(`--out` 작업 영역) — Nemotron `rows:2000`: 표식 `prompt_redacted` 155·`prompt_label_by_model` 728·`response_label_by_model` 1,587·`response_label_augmented` 189 가 같은 원천을 따로 센 스크립트와 같고, 전체 42,393 행에서 센 값은 계약의 972·11,789·14,670·744 와 같음; smoltalk2 `rows:500`: 글자 기준 5,000 판정 중 글자 없음 1·미달 224(독립 스크립트와 같음 — 4.5%, 계약의 4.54% 와 같은 비율), `think_truncated` 54. 일부러 읽기 불가 parquet → `input_read_failed`·`failed_chunk` 상태 파일 확인.

---

## 18. 계약 판 13 — 평가 자료 어댑터 `bench_items`(평가 자료 정리 (가), 문안 2026-10-30 — 구현 대기)

> 근거: 사람 결정 D2-0263(가·나 한 팀 차례 운영), 문안 D2-0264(설계 범위 안의 결정 — 새 사람 값 없음). 원천 쓰임·권리는 이미 선 사람 결정 그대로(경찰시험 기출 D2-0199 ①·D2-0208, 외부 벤치 D2-0168 ②·D2-0169 ①②·D2-0215·D2-0217) — 이 판은 바꾸지 않음. 평가용 목록(보존 ID)은 pbench 계약 `docs/tools/pbench.md` §16.
> **이 절은 문안입니다.** tool.toml·[parameters]·코드 사본·recipe run 은 구현 커밋이 한 번에 적용합니다(§18.8 — 지금 적용하지 않는 까닭 포함).

### 18.1 범위 — 원천 9행, 어댑터 1개

| 원천(sources.toml 키) | 파일 ㉠ 2026-10-30 | 문항 ㉠ | 모양(§18.2) | 내는 산출물 |
|---|---|---|---|---|
| `polqa_v1` | JSON 12 | 1,810 | `choice_option_fields` | raw + text(지문 342) + qa |
| `polqa_v1_heldout` | JSON 3 + PDF 7(시험지·정답 3,606,658 B ㉠ 2026-10-30 — 문항 0, §18.3 ⑨) | 420 | `choice_option_fields` | raw + text(지문 82) + qa |
| `bench_kbl` | JSON 67(지식 7·추론 4·변호사시험 56) | 3,456 | `choice_letter_columns` | raw + text(추론 4과제 지문) + qa |
| `bench_kcl` | parquet 2 | 283 + 169 | `choice_letter_columns`(MCQA) · `rubric_essay`(서술) | raw + text(빈 산출물) + qa |
| `bench_kobbq` | parquet 2(평가 표본 2,280 ⊂ 전체 76,568 — sample_id 전부 겹침 ㉠) | 78,848 | `choice_answer_text` | raw + text(지문) + qa |
| `bench_kosimpleqa` | JSON 2(원판 1,000 · 후속 판 938) | 1,938 | `short_answer` | raw + text(빈) + qa |
| `bench_kmmlu_redux` | jsonl 1 | 2,587 | `choice_option_list` | raw + text(빈) + qa |
| `bench_kmmlu_pro` | jsonl 1 | 2,822 | `choice_option_list` | raw + text(빈) + qa |
| `bench_koifeval` | parquet 1 | 342 | `instruction_constraints` | raw + text(빈) + qa |

- **어댑터 하나**: 원천 이름을 코드에 두지 않고, 파일의 **열 집합**으로 모양을 고릅니다(판 9 `hf_sft_pairs` 와 같은 방식 — 닫힌 모양 표). 원천 행마다 다른 이름(옛 후보 `polqa`·`bench_kbl` …)은 버림.
- **들어가지 않는 것**: 문항 고르기·분할(gate·tune·보존 — pbench), 정답 위치 섞기(pbench·eval), 평가 프롬프트 짓기(eval), KMMLU-Pro 의 법률·비법률 하위 점수 나누기(D2-0217 — eval; 판정자는 원천 `subject`·`license_name` 열 — 이 판은 열을 그대로 남김), 어느 판으로 잴지 — KoSimpleQA 는 원판 1,000 판정·후속 판 938 참고 보고(사람 결정 D2-0169 ③), KoBBQ 평가 표본·전체는 사람 확인(open.md Q2-133 ①); 이 판은 둘 다 기록.
- **types.toml 은 바꾸지 않음**: 쓰는 kind(`choice`·`free`·`prompt_only`)·필드·방언(`raw`·`md-v1`)이 모두 판 12 의 닫힌 목록 안. 판을 올리는 까닭은 어댑터·모양 판정·JSON 고쳐 읽기·새 measure 둘이 더해져서.

### 18.2 모양 표(닫힌 목록 — 파일 하나 = 모양 하나)

열 집합이 아래 한 줄과 맞지 않거나 둘 이상과 맞으면 `input_schema_mismatch`(precheck `inputs.schema_probe` — **모든 문항 파일**, JSON 배열은 모든 원소 키의 합집합). 「필수」는 반드시 있음, 「허용」은 있어도 됨, 그 밖 열은 거부.

| 모양 | 필수 열 | 허용 열 | kind | 원천 ID 열 | 지문 열 | 근거 열 |
|---|---|---|---|---|---|---|
| `choice_letter_columns` | `question`, 보기 `A`·`B`(+ `C`·`D`·`E` — A 부터 끊김 없이), 정답 열 **정확히 하나** ∈ {`label`, `gt`} | `doc-id`·`doc_id`·`no`·`meta`·`label_long` + 지문 열 + 근거 열 | `choice` | 없음(`doc-id`·`doc_id` = 파일 안 위치와 같음 ㉠ 0 어긋남, `no` = 「문 1.」 글자 — 셋 다 `metadata.src` 에 남김) | 닫힌 목록: `query`·`query_case_appellant`·`query_case_claim`·`query_case_fact`·`query_case_judicial_opinion`·`retrieved_case_result`·`retrieved_case_appellant`·`retrieved_case_claim`·`retrieved_case_fact`·`retrieved_case_judicial_opinion`·`facts_charged`·`defendant_claim`·`facts_accepted`·`cause`·`effect`·`statement1`·`statement2` | `supporting_precedents` |
| `choice_option_list` | `question`·`options`(글 목록)·`solution` | `category`·`license_name`·`subject`·`score`·`year`·`round`·`session` | `choice` | 없음 | — | — |
| `choice_option_fields` | `Code`·`Test`·`Subject`·`Number`·`Answer`·`type1`·`type2`·`Question`·`Context`·`Option_A`~`Option_D`(정확히 이 13열) | — | `choice` | `Code` | `Context` | — |
| `choice_answer_text` | `sample_id`·`label_annotation`·`context`·`question`·`choices`·`biased_answer`·`answer`·`bbq_id`·`bbq_category`·`prediction`(정확히) | — | `choice` | `sample_id` | `context` | — |
| `short_answer` | `content`·`answer` | `category`·`url_0`~`url_4`·`id`·`answer_type`·`translated_content`·`translated_answer` | `free` | `id`(그 열이 있는 파일만) | — | — |
| `rubric_essay` | `meta`·`question`·`rubrics`·`score`·`supporting_precedents`(정확히) | — | `prompt_only` | 없음 | — | `supporting_precedents` |
| `instruction_constraints` | `key`·`prompt`·`instruction_id_list`·`kwargs`(정확히) | — | `prompt_only` | `key` | — | — |

**모양은 파일 단위**(JSON·jsonl 은 모든 원소 키의 합집합, parquet 은 스키마로 판정). 한 파일 안에서 **행마다 열 집합이나 보기 수가 다른 것은 모양 불일치가 아니라 그 행의 `records_parse_error`** — 예: 합집합으로는 모양이 맞지만 어떤 행에 필수 열이 빠짐, 보기 글자 열이 끊김(A·C), 보기가 둘 미만(2026-10-30 확정 D2-0272). 열 이름만 적고 원천 이름은 적지 않습니다. 새 평가 원천이 같은 열 모양이면 행만 더하면 되고, 다른 모양이면 이 표에 한 줄을 더하는 판 올림입니다.

### 18.3 기록 대응 — 모양별

| 모양 | 질문·지시 | 보기 | 정답 | `answer.labels`(채점 재료) |
|---|---|---|---|---|
| `choice_letter_columns` | `prompt.question` ← `question` | 있는 글자 열 순서(`src_pos` 0 = A) | `choice_index` = 정답 글자의 자리. 정답 값이 있는 보기 글자가 아니면(「정답없음」 ㉠ 1) flag·exclude `answer_not_in_options`, `choice_index`·`answer.text` = null, 정답 열은 `metadata.src` 에 남음 | — |
| `choice_option_list` | `question` | `options` 원소 순서 | `solution` 이 1..len(options) 의 10진 글자면 값 − 1, 아니면 위와 같은 제외 | — |
| `choice_option_fields` | `Question` | `Option_A`~`Option_D` | `Answer`(정수 1..4, bool 아님) − 1, 아니면 같은 제외 | — |
| `choice_answer_text` | `question` | `choices` = **파이썬 리터럴 목록 판독**(글 원소만 — 리터럴만 읽고 코드를 실행하지 않음; 목록이 아니거나 원소가 글이 아니면 그 레코드 `records_parse_error`) | `answer` 와 NFC 로 같은 보기가 **정확히 하나**면 그 자리, 0·2 이상이면 같은 제외 | `{field: "biased_answer", value}` |
| `short_answer` | `content` | — | `answer.text` ← `answer`(빈 글이면 exclude `answer_missing`) | — |
| `rubric_essay` | `question` | — | — | `rubrics` 원소마다 `{field: "rubrics", value}`(원천 순서; 빈 목록이면 exclude `answer_missing`) |
| `instruction_constraints` | `prompt.instruction` ← `prompt` | — | — | `instruction_id_list` 원소마다 `{field: "instruction_id_list", value}`(빈 목록이면 exclude `answer_missing`) |

공통:

① **읽기**: 문항 파일 = 확장자 `json`(최상위 배열 원소)·`jsonl`(비지 않은 줄)·`parquet`(행 그룹 순서로 흘려 읽음). 레코드 = 원소·줄·행, 위치 = 파일 안 원천 순서(1 부터).

② **JSON 고쳐 읽기(이 어댑터만)**: 엄밀한 JSON 파싱이 실패한 파일에 **한 가지 고침만** 적용 — 파이썬식 삼중 따옴표 글(`"""…"""`)을 같은 내용의 JSON 글로 바꿔 다시 파싱(기출 15파일 전부 해당 ㉠ — sources.toml `polqa_v1` 머리 주석; 원본은 고치지 않음). 고친 파일 수·바꾼 글 수는 measure `ingest.json_repairs`(raw·qa 둘 다 — raw 의 레코드 셈도 같은 읽기). **고친 뒤에도 파싱이 안 되는 파일은 실행 전에 멈춤** — precheck `inputs.schema_probe` 가 그 파일의 열 집합을 읽지 못해 `input_schema_mismatch`(2026-10-30 확정 D2-0272 — 옛 문안 「raw `parse_error` 로 등록」을 바꿈: 평가 문항 파일 하나가 조용히 빠지면 평가 구성이 바뀌므로 파일 단위는 크게 멈추고, 레코드 단위만 셈 — §14.2 ⑫ 와 같은 갈래). 다른 어댑터의 JSON 읽기는 그대로(조용한 관용 확산 금지).

③ **id**: `src_item_id` = `<rel>:<원천 ID 값 또는 위치>`. `<rel>` = §14.2 ② 의 「원천 공통 접두를 뗀 경로」(예 기출 `경찰공채-22-1/recruit-22-1.json`, KBL `knowledge/kbl_legal_concept_qa_v0.1.json`). 원천 ID 값 = 모양 표의 원천 ID 열(정수는 10진 글자, 글은 NFC 그대로), 열이 없으면 위치. 기록 id = `qa:<source>:<src_item_id>`. **같은 파일 안 원천 ID 겹침**: 지문 문서를 내는 모양(`choice_option_fields`·`choice_answer_text` — 문서 id 가 기록 id 와 짝)은 `:2` 로 가르지 않고 `record_id_ambiguous`(실패), 지문이 없는 모양(`short_answer`·`instruction_constraints`)만 지금 규칙의 `:2` 접미사(2026-10-30 확정 D2-0272). **원천 ID 가 있어도 경로를 붙이는 까닭**: 한 행 안에 같은 ID 가 다른 파일에 다시 나옴(KoBBQ 평가 표본 2,280 = 전체 파일의 sample_id ㉠), 기출 두 행의 `Code` 범위가 겹침(sources.toml 주석) — 경로가 곧 회차·과제·판이라 id 만 보고도 어느 시험지인지 앎. 파일 안 겹침은 지금 규칙(`:2` 접미사·`qa_id_collisions_resolved`, 모호하면 `record_id_ambiguous` — §17.3 ⑤).

④ **`metadata.subset`** = `<rel>` 에서 마지막 확장자를 뗀 것(파일 하나 = 하위 하나 — 기출 회차, KBL 과제·변호사시험 분야·연도, KCL MCQA·서술, 벤치의 판). `register_only_subsets` 로 파일 단위 등록만이 가능(예: 사람이 고르지 않은 판). `params.subsets_known` 의 하위 목록 = location 이 찾은 문항 파일의 이 값.

⑤ **`qa_id_fields`**: 원천 ID 열이 있는 하위는 그 열 **하나**(비지 않음), 없는 하위는 항목 없음 — 어기면 `param_not_applicable`(§14.2 ③ 을 하위 단위로). 원천 ID 열은 `metadata.src` 에도 남김(`qa.source_identity`).

⑥ **`metadata.src`**: 기록으로 옮긴 열(질문·지시·보기·정답·지문·근거·채점 재료 열)을 **뺀 나머지 전부** 원래 이름으로 — 중첩 객체는 잎 이름으로 폄(KBL `meta` → `origin`·`url`·`raw-data-doc-ids`), 배열은 펴지 않음(`kwargs` 는 원천 parquet 구조체 목록 그대로 — 빈 칸 null 포함), NaN·±Infinity → null(§14.2 ④ — KoBBQ `bbq_id`·`prediction`). 옮기지 못한 정답 열(제외 기록)은 남김.

⑦ **지문**: 지문 열 가운데 값이 있는(strip 뒤 비지 않은) 열이 하나 이상이면 기록마다 지문 문서 하나 — 문서 id `<source>:<src_item_id>`, `doc_kind = item_context`, `doc_role = qa_context`(CPT 제외), `metadata.src = {}`, `origin_method` = 행 값. 본문: 열이 **하나**면 방언 `raw`(원천 글 NFC 그대로, 앞뒤 공백 포함 — 판 9 dolly 지문과 같음), **둘 이상**이면 방언 `md-v1` — 레코드 키 순서로 열마다 `## <열 이름>` 줄 + 빈 줄 + 값(§4.1 정규화 1~7 — 구조 모양 줄 escape)을 빈 줄로 이음(열 경계를 잃지 않게; 이름을 우리말로 바꾸지 않음 — 평가 프롬프트를 짓는 쪽의 일). `metadata.render = {dialect, renderer: "ingest.bench_items", version: "1"}`. 기록: `context_mode = embedded`, `doc_ref = {doc_id, src_key: <지문 열 이름 — 둘 이상이면 키 순서로 "," 이음>, src_value: <src_item_id>, resolved: true}`. 지문이 없으면 `none`·null.

⑧ **근거 열**(`supporting_precedents` — 문항과 함께 배포된 근거 판례): 원소마다 `evidence[{text: 원소 글(NFC), start: null, end: null, src_field: "supporting_precedents"}]`. 찾을 지문 문서가 없으므로 **`evidence_unlocated` 를 붙이지 않음**(그 표식은 「지문 문서에서 찾다가 못 찾음」), `offset_method = null`. measure: `qa_evidence_chars` 에 셈, `qa_evidence_located`·`qa_evidence_unlocated` 에는 넣지 않음(뜻 주석에 한 줄).

⑨ **문항 파일이 아닌 파일**(확장자가 `json`·`jsonl`·`parquet` 아님 — 기출 보존분의 시험지·정답 PDF 7): raw 행으로만 등록(sha256 고정 — 정답 대조용 원본), flag·exclude `register_only`, 문항 0. 장부는 그 파일을 `files_registered` 에 넣고 `records_read` 에는 넣지 않음(시험 B13 이 보존식을 봄).

⑩ **묶음 키(`group_id`)**: `<source>:q:<sha256(W(질문 또는 지시) + "\n" + W(지문 문서 본문 또는 빈 글) + "\n" + "\n".join(정렬한 W(보기 글))) 앞 16자>`, **W = NFC 뒤 유니코드 공백 전부 지움**(pbench 판 3 의 원천 사이 열쇠 r2 와 같은 정규화 + 지문) — §14.2 ⑪ 에 **보기를 더함**: 보기 고르기 문항은 줄기가 같고 보기만 다른 문항이 많아(「다음 중 옳은 것은?」) 질문만으로 묶으면 다른 문항이 한 묶음으로 뭉침. **공백을 지우고 보기를 정렬하는 까닭**(2026-10-30 구현 회차 확정, D2-0272): 기출 2022~2025 의 같은 회차 재표기 묶음은 글자가 공백만 달라, NFC 글자 그대로·보기 원천 순서로 세면 정확 중복 45, 공백을 지우면 85(㉠ 2026-10-30 — 보기 순서는 이 원천에서 차이 없음; 반입 census 의 85 와 같은 셈) — 같은 문항을 같은 묶음에 두는 쪽(누출을 막는 쪽)이 맞음. 기출 2026 보존분 0. KoBBQ 전체 파일은 템플릿 반복으로 10,998 기록이 기존 묶음에 듦(NFC·순서 그대로면 10,856 ㉠) — 보조 벤치라 분할에 영향 작음. **구현 몫(이 회차)**: `adapters/benchitems.py` 의 묶음 키 함수를 W + 보기 정렬로, postcheck 독립 사본(`ingest.qa_item_closure`)도 같은 식 — B9 에 「공백만 다른 두 문항 → 같은 묶음」·「보기 순서만 다름 → 같은 묶음」을 더함. 원천을 넘는 묶음은 pbench(`docs/tools/pbench.md` §16).

⑪ **`src_split`**: 파일 이름(확장자 뺌)을 `-`·`_`·`.` 로 나눈 조각에 `train`·`validation`·`valid`·`test` 가 있으면 그 값(`val` 로 접음), 서로 다른 값이 둘 이상이면 `unknown`, 없으면 `none`(기록만 — 배정은 pbench).

⑫ **생성 출처·권리·검토** = 행 값 그대로(§14.2 ⑦). `bench_koifeval` 은 `origin_method = llm_assisted` 라 `review` 가 필수(spine R5) — 행에 `{level = "none", by = "unknown", coverage = []}`(카드에 사람 검토 범위 기재 없음 ㉡ `_intake/README_Ko.md` 「원본 IFEval 대비 수정 사항」). 평가에 쓰는 예외(D2-0169 ②)는 eval 계약의 몫(§18.10).

### 18.4 표본 실행과 잠금

- **`sample.rows_per_file` 을 받음**(JSON 배열 앞 M 원소·jsonl 앞 M 줄·parquet 앞 M 행). 권하는 표본(README 표에 적음 — 구현 커밋): 기출 두 행 `files:2,rows:20`, KBL `files:4,rows:20`, 나머지 `rows:50`.
- **표본 전용 잠금(`full_run_approval`)은 걸지 않음** — 까닭: 9행 합계 약 9.3만 문항(92,675 — KoBBQ 평가 표본이 전체 파일과 겹쳐 고유 90,395 ㉠ 위 표)·수 MB라 전체 실행이 수 초~수십 초이고, 기록은 학습 재료가 아니며(권리 train = deny), 잘못 돌린 전체 산출물은 같은 명령으로 바로 다시 만듦. 잠금(D2-0254 (가))은 시간 단위로 도는 13원천에 건 사람 결정이고 걸리는 범위가 판 9 어댑터 여섯으로 닫혀 있음(§16.2).
- **「실질 전체 표본」 규칙(§17.3 ⑥)과 부딪히지 않음** — 그 규칙은 잠금 판정(`params.full_run_approved`) 안에서만 돎. 다만 모든 파일·모든 행을 덮는 표본(예 KoSimpleQA `rows:2000`)은 「표본 표시가 붙은 전체」라 승격·하류 입력이 안 되므로 위 권하는 꼴을 씀.
- **절차(사람 규칙 「표본 먼저」)**: 9행 표본 → 데이터 검증 보고 → 「진행」 → 9행 전체(순서 무관, 동시 가능). **최종 보존 후보 원천(config `holdout.final_heldout_sources`)의 문항 글은 보고서에 싣지 않음** — 셈·id·해시만(open.md Q2-133 ② 의 추천 — 사람 결정 전까지 이 방식).

### 18.5 검사·measure·오류(구현 커밋이 tool.toml 에)

- precheck: `inputs.schema_probe`(위 §18.2 — 모든 문항 파일), `params.adapter_applicability`(⑤ `qa_id_fields` 하위 규칙, `rows_per_file` 허용, `languages_allowed`·`language_index`·`language_script_subsets`·`full_run_approval`·`attachments`·`join` 불가), `params.subsets_known`(④). 새 이름 없음.
- postcheck: `ingest.qa_item_closure` 가 원천을 **독립 사본으로 다시 읽어**(모양 판정·고쳐 읽기 포함) 기록 id·kind·질문·보기·정답 자리·labels·지문 doc_ref 를 전수 대조, `ingest.qa_triage_recheck` 가 ⑧(근거 열에 `evidence_unlocated` 없음)·제외 셋을 다시 셈. 새 이름 없음.
- **새 measure 둘**(null 규칙 ⑫ — 어댑터가 `bench_items` 가 아니면 null): `ingest.json_repairs`(both) `{files, strings}` · `ingest.qa_file_shapes`(qa_side) `{<모양>: {files, records}}`.
- 오류: 새 이름 없음(`input_schema_mismatch`·`param_not_applicable`·`record_id_ambiguous` 그대로).

### 18.6 기존 산출물에 미치는 영향

- 새 원천 9행만 실행 — 기존 ingest 산출물의 바이트는 바뀌지 않음(다른 어댑터 코드 경로 불변을 시험 B12 가 봄).
- **단, 구현 커밋(ingest src 변경)과 계약 판 13 은 모든 ingest run 의 실행 키를 바꿈** → spine 상태에 기존 run(13원천 포함)이 「낡음(코드 판·도구 판 변경)」으로 보임. 판 9~12 때와 같고, `requires` 가 바뀌지 않아 승인된 산출물은 그대로 쓰임(다시 돌리지 않음). 그래서 구현은 **13원천 전체 실행·승인(D2-0262)이 끝난 뒤**.

### 18.7 시험 기준(test-engineer — 구현자와 따로)

| # | 종류 | 무엇 |
|---|---|---|
| B1 | 단위 | 모양 일곱마다 합성 파일 → kind·질문·보기 `src_pos`·`choice_index`·labels·src 가 §18.3 표대로; 열 하나 더·빠짐 → `input_schema_mismatch` |
| B2 | 음성 | 두 모양에 맞는 열 집합(합성)·지문 목록 밖 열 → `input_schema_mismatch` |
| B3 | 단위·음성 | 삼중 따옴표 JSON → 고쳐 읽어 기록 나옴·`json_repairs` 셈; 같은 파일을 다른 어댑터(합성 run)로 → 지금처럼 parse error; 고쳐도 깨진 파일 → precheck `input_schema_mismatch`(실행 전 멈춤) |
| B4 | 단위 | 정답 셋: 「정답없음」·`solution` "6"(보기 5)·`Answer` 0·bool → exclude `answer_not_in_options`, 정답 열이 src 에 남음 |
| B5 | 단위 | `choices` 판독: 정상 목록·`__import__` 가 든 글(실행 안 됨 — parse error)·원소가 수인 목록(parse error)·같은 보기 둘(제외) |
| B6 | 단위 | 지문 열 하나 → raw 문서(앞 줄바꿈·들여쓰기 보존), 둘 이상 → md-v1 `## <열 이름>` 순서 = 키 순서, 값 안의 `# ` 줄 escape, 모든 열이 빈 기록 → 지문 없음 |
| B7 | 단위 | 근거 열 → evidence 오프셋 null·표식 없음·`offset_method` null, `qa_evidence_unlocated` 0 |
| B8 | 단위 | id: 같은 ID 가 두 파일에(KoBBQ 꼴) → 경로로 갈림(접미사 없음), 파일 안 겹침 → `:2`, `qa_id_fields` 하위 규칙 어김 → `param_not_applicable` |
| B9 | 단위 | `group_id`: 줄기 같고 보기 다름 → 다른 묶음, 질문·지문·보기 같음 → 같은 묶음 |
| B10 | 단위 | `src_split` 조각 규칙(`test-00000-of-00001`·`kobbq-all-test`·`train-…`·토큰 없음·두 값) |
| B11 | 표본 | `rows_per_file` 꼴마다 표본 수지(장부 보존식), 표본 산출물의 하류 거부(`input_is_sample`) |
| B12 | 회귀 | 기존 어댑터 fixture 의 content_id 가 판 12 와 같음(계약 판 숫자 몫만 다른 키 — 바이트 대조) |
| B13 | 실데이터(corpus 있는 기계) | 9행 전체: 문항 수 = §18.1 표, 기출 지문 342·82, KBL 제외 1, KoBBQ 정답 밖 0, 기출 두 행 사이 같은 묶음 0, PDF 7 = raw 만·장부 닫힘 |

### 18.8 선언 변경 — 파일별

**지금 적용(2026-10-30, 이 회차)**

| 파일 | 바꾼 것 |
|---|---|
| `recipes/police/sources.toml` | 9행 `adapter = "bench_items"`(주석 「판 13 문안 — 구현 대기」), `qa_id_fields`(⑤ — KBL·KCL·KMMLU 둘 = `[]`, KoBBQ `sample_id`, KoSimpleQA 후속 판 하위 `id`, IFEval `key`, 기출 두 행 `Code` 그대로), `bench_koifeval.review`(⑫), 블록 머리 주석 |
| `recipes/police/config.yaml` | `sources.use.bench_*` 7개(값 true — 반입·평가 전용 사용은 사람 결정 D2-0168 ②·D2-0169 ①·D2-0215 의 옮김), `holdout.final_heldout_sources`(pbench §16) |
| `recipes/police/recipe.yaml` | `register` 단계 끝에 9 run 의 **주석 블록**(구현 커밋이 풂) |

(sources.toml `adapter` 값을 계약 단계에서 바꾸는 방침은 §19 머리와 같음 — 활성 run 이 없어 효과 없음.) **구현 커밋에서 적용(지금 하지 않음)** — 까닭: tool.toml 의 `contract_version` 은 spine 실행 키에 들어가므로(`pmodel_core/recipe.py` 의 run_key 구성요소) 지금 올리면 도는 13원천 전체 실행과 기존 run 이 「낡음」으로 보이고, 코드는 판 12 라 다시 돌려도 맞춰지지 않음. 사본 대조 시험(`[adapters]`·`[parameters]`)도 코드와 같은 커밋에서 맞춤(tool.toml `[adapters]` 머리 주석의 규칙 — 네 곳을 한 번에).

| 파일 | 고칠 것 |
|---|---|
| `tools/ingest/tool.toml` | `contract_version` 12 → 13 + 머리 v13 주석 · `[adapters]` `implemented` 에 `bench_items`(옛 후보 이름 줄 정리 — `polqa`·`bench_*` 를 지움) · `produces_text`·`produces_qa` 에 `bench_items` · `[parameters]` `adapter` enum·implemented 에 `bench_items`, `qa_extract`·`review`·`origin_parts`·`third_party_excerpt`·`qa_id_fields` 의 `adapters` 에 `bench_items`, `sample` doc 의 rows_per_file 어댑터에 `bench_items` · precheck 주석 셋(§18.5) · `[measures]` 새 둘 + null 규칙 ⑫ + `qa_evidence_located`·`unlocated` 주석 한 줄(⑧) |
| `tools/ingest/src/**` | `adapters/benchitems.py`(새 — 모양 표·대응·고쳐 읽기·리터럴 목록 판독), `register.py`(`CONTRACT_VERSION = 13`), `qaflow.py`·`qachecks.py`·`checks.py`·`params.py`·`meaning.py`·`errors.py`(사본) |
| `recipes/police/recipe.yaml` | 주석 블록 풀기(9 run — `enabled_by: sources.use.<키>`, outputs `<키의 _ 를 ->-raw|text|qa`) |
| `tools/ingest/README.md` | 표본 표에 9행, 「평가 자료」 한 단락(문항 글을 보고서에 싣지 않는 원천) |

### 18.8a 구현 메모 — 구현자 해석을 계약으로 받음(2026-10-30, D2-0272)

| # | 해석 | 계약 처리 |
|---|---|---|
| 1 | 묶음 키 정규화 | §18.3 ⑩ 을 W(공백 지움) + 보기 정렬로 고침 — 출력이 바뀌므로 판 13 안에서 지금 |
| 2 | `short_answer` 의 `content` → `prompt.question` | §18.3 표 그대로(확인) |
| 3 | 지문 열이 비어(strip 뒤 빈 글) 지문 문서를 내지 않은 기록은 그 빈 칸을 `metadata.src` 에 남김 | 받음 — §18.3 ⑥ 「옮긴 열을 뺀 나머지」의 적용(옮기지 않았으므로 남음) |
| 4 | text 단계도 원천 기록 전체를 검증해(문항 판정까지) 문항이 없는 고아 지문 문서를 내지 않음 | 받음 — 지문 문서는 기록이 실제로 나올 때만(장부 `records_without_output` 와 맞음) |
| 5 | 지문 문서 id(`<source>:<src_item_id>`)가 겹치면 `record_id_ambiguous` | 받음 — §17.3 ⑤ 와 같은 규칙(접미사로 가르지 않음 — 기록 id 와 문서 id 가 짝이므로) |
| 6 | `bench_items` 의 범주형 census(`ingest.qa_label_cardinality`) 대상 열 | 받음 — 정본은 코드 상수 `adapters/benchitems.py` `CARDINALITY`(여기 옮기지 않음), 모양 표의 허용 열 안에서만 |
| 7 | 행마다 열 집합·보기 수가 다름 → 행 단위 parse error(모양 불일치 아님) | 받음 — §18.2 머리에 명시(시험 작성자 해석) |
| 8 | 지문 있는 모양의 파일 안 원천 ID 겹침 → `record_id_ambiguous`, `:2` 는 지문 없는 모양만 | 받음 — §18.3 ③ 에 명시 |
| 9 | 고쳐 읽어도 깨진 JSON 파일 → precheck `input_schema_mismatch` | 받음(구현 그대로 — `checks.py` `bench_schema_probe` 가 열을 못 읽으면 거부) — §18.3 ② 와 B3 를 고침(옛 문안은 raw `parse_error`) |

### 18.9 v1 에서 읽은 것

v1 의 대응 자리(D2-0054)는 기출 정규화 사본(`polqa_raw_normalized.jsonl` — 반입하지 않음, sources.toml basis_note)과 `s04_evalset`. 가져온 것: 원천 필드 `Subject` 로 과목을 가름(제목 휴리스틱 없음). 버린 것: 정규화 사본을 정본으로 쓰기(원본 JSON 에서 다시 읽음), 문항 문자열 정규화로 id 짓기(경로 + 원천 ID 로).

### 18.10 영향받는 도구

- **ingest** — 위 구현 단위.
- **spine** — 없음(새 원천 키 없음 — `review`·`qa_id_fields` 는 이미 넘기는 키).
- **pbench** — `qa_jsonl` 소비자: ① ids 판 3 이 이 기록을 보존 단위로(pbench.md §16) ② holdout 의 외부 갈래(§4.1)는 지금 「지문이 있는 입력 전체 거부」 — 기출·KBL·KoBBQ 는 지문 문서가 있으므로 그 갈래에 넣으려면 holdout 다음 판(문항 Q 꼴 회차, 설계 §6.9.3 ②)에서 기록 단위 처리로 바꿔야 함. `metadata.subset` 은 §4.4 의 「파일 이름 줄기」가 아니라 경로(④)
- **eval** — 채점 재료 자리: 서술 = `answer.labels` rubrics, 지시 이행 = labels `instruction_id_list` + `metadata.src.kwargs`, 근거 제공 조건 = `evidence`. IFEval 의 `llm_assisted`·검토 없음은 평가 문항 금지 규칙에 걸리므로 eval 계약이 신뢰성 벤치와 같은 「평가 전용 예외」 자리를 둠(사람 결정 D2-0169 ② 가 이미 「평가 전용으로 사용」 — 새 사람 값 아님).
- **prep(계약 미작성)** — [2026-11-02: Q2-132 ① 은 D2-0287 ② 로 닫힘, 겹침 검사 계약 = `docs/tools/prep.md` §17.7] 평가 문항–학습 자료 겹침 검사(Q2-132 ①)의 입력 = pbench 의 평가용 목록 + 그 목록이 가리키는 이 qa 산출물.

---

## 19. 계약 판 14·16 — AI Hub 17종·경찰 문서 반입 (나)(문안 2026-10-30 — 구현 대기, 사람 확인 대기 다섯 포함)

> 근거: 사람 결정 D2-0263(가·나 한 팀 차례 운영), 문안 D2-0265(설계 범위 안의 결정). 실측 = 데이터 점검 `work/ingest-n/de/`(`prof_*.json`·`log_*.txt` — 21원천 반입·수치 일치 ㉡ 그 보고). 원천별 대응 규칙의 본문은 **§11.6 항목 4 의 그 원천 줄과 §4.6 표가 정본**이고, 이 절은 ① 어댑터를 꼴로 묶는 것 ② 그 규칙에서 바뀌는 것 ③ 표본·잠금·대조 절차만 적습니다.
> **이 절은 문안입니다.** 이름을 바꾸는 시점의 방침(§18·§19 같음 — 2026-10-30 감사 RP38): **sources.toml 의 `adapter` 값은 계약 단계에서 바꿈** — 그 원천의 활성 run 이 없어 아무 효과가 없고(spine 은 run 이 있을 때만 어댑터 이름을 대조), 원천 행이 계약과 같은 이름을 보이게. **tool.toml(`[adapters]`·`[parameters]`·`contract_version`)과 recipe run 은 구현 커밋**이 한 번에 — 계약 판은 spine 실행 키에 들고(§18.8), `[adapters]` 와 코드 사본은 대조 시험으로 묶여 있어서.
> **「사람 확인 대기」(§19.7)** 표시가 붙은 것은 추천안으로 지었고, 사람이 다르게 정하면 그 줄만 바뀝니다. 장부에는 사람 결정으로 적지 않았습니다.

### 19.1 어댑터 — 꼴 넷 + 기존 하나

| 어댑터(새 이름) | 꼴 | 대상 원천(sources.toml 키) | 기존 재사용 | 내는 산출물 |
|---|---|---|---|---|
| `json_records` | JSON·JSONL 파일 안의 **문서 목록**을 모양 표(§19.2 문서 모양 셋)로 문서로 옮김 — 원천 이름 없음 | `aihub_121_corpus`·`aihub_pes2o`·`aihub_gutenberg`·`aihub_books` | 판 13 `bench_items` 의 모양 판정·행 표본, §14.2 공통 규칙 | **raw + text**(판 14 구현 그대로 — 2026-10-30 D2-0275) |
| `json_qa_records`(묶음 B — 판 16) | JSON 파일 안의 **QA 레코드**(+ 지문·국가기록물 말뭉치)를 모양 표(§19.2 QA 모양 넷·RAG 청크·기록물 셋)로 | `aihub_civil`·`aihub_assembly`·`aihub_civil_complaint`·`aihub_public_complaint`·`aihub_summary_report`·`aihub_rag`·`aihub_national_archives` | `json_records` 의 읽기·모양 판정 공유(코드 공유는 구현 몫) | raw + text + qa — **문서 모양 run 에 빈 qa 를 만들지 않으려 어댑터를 가름**(내는 역할 집합은 어댑터 단위 정적 선언 — 한 어댑터에 QA 모양을 더하면 문서 모양 run 의 레시피 outputs·산출이 바뀜; D2-0275) |
| `dialogue_records` | 세션 하나 = 대화 기록 하나(kind `dialogue`) | `aihub_tech_multisession`(세션형 — `sessionInfo[].dialog[]`, 참조 문서) · `aihub_knowledge_dialog`·`aihub_empathy_dialog`(평면 발화 `utterances[]`) | 판 9 `oasst2`·`hf_sft_chat` 의 `dialogue` 채우기·역할 대응 | raw + text(참조 문서 — 없으면 빈 산출물) + qa |
| `mrc_paragraphs` | `data[].paragraphs[].qas[]`(지문 + 문항, 표 문항 포함) | `aihub_mrc151` | `mrc016`·`news_mrc` 와 같은 읽기(코드 공유 — 두 기존 어댑터의 **이름·출력은 바꾸지 않음**: 이름은 승인 산출물의 params 에 들어 있음) | raw + text + qa |
| `register_files` | 파일을 raw 행으로만 등록(문서·기록 없음) | `aihub_rlhf`(사람 결정 D2-0082 ① — 학습·평가 제외)·`aihub_114`(D2-0061 ① — 전부 범위 밖) | `police_pdf` 처럼 raw 만 — 단 PDF 경로 배정 없음 | raw 만 |
| `police_pdf`(있음, 판 8) | PDF 등록 | `police_whitepaper`·`police_offense_directive`·`police_journal` | 그대로 — **코드 변경 없음**, recipe run 만(§19.7 (가)) | raw 만 |

- **옛 후보 이름**(`aihub121_corpus`·`pes2o`·`gutenberg`·`books`·`aihub_civil`·`assembly`·`complaint`·`aihub_summary`·`rag`·`aihub_archives`·`tech_multisession`·`aihub_blender_dialog`·`mrc151`·`p114`·`rlhf`)은 버림. 예약 다섯(`aihub_civil`·`p114`·`mrc151`·`rlhf`·`rag`)은 구현 커밋에서 `[adapters].reserved` 에서 지움(산출물이 없어 바꿔도 잃는 것 없음).
- **기존 `replay` 를 넓히지 않은 까닭**(데이터 점검 제안 ① 과 다름): ① `replay` 는 방금 승인한 13원천 산출물의 어댑터라 그 경로의 바이트 불변을 가장 좁게 지키려 함 ② 네 문서 원천에는 원천별 거름(증강 유형·위키문헌 판결 제목·재배열 중복 — §11.6)이 있어 `replay`(거름 없는 웹 문서) 계약을 흐림. 읽는 코드(JSON 배열 흘려 읽기)는 공유해도 됨.
- **`doaj` 는 이 묶음에서 뺌**(§19.7 (나)).

### 19.2 `json_records`(문서 모양 셋)·`json_qa_records`(그 밖) 모양 표(닫힌 목록 — 파일 하나 = 모양 하나, 판정은 열 집합 + 경로 끝 이름)

| 모양 | 판정(필수 키) | 레코드 | 내는 것 | 원천 줄(규칙 정본) | 바뀌는 것 |
|---|---|---|---|---|---|
| `info_list_contents` | 최상위 `dataset_info`·`data_info`(목록), 원소에 `contents` | `data_info[]` 원소 | 문서(corpus, 방언 `raw` — 제목 줄을 만들지 않음, 제목은 `metadata.src.data_title`) | §11.6 `aihub121_corpus` | 증강 거름 값은 파라미터 `augmentation_types_allowed`(config `replay.augmentation_types_allowed` — 정본 한 곳) |
| `array_text` | 최상위 배열, 원소에 `text`·`nw`·(`meta` 또는 `metadata`) | 배열 원소 | 문서(corpus, 방언 `raw` — 영어 원문) | §11.6 `pes2o`·`gutenberg` | 식별: 잎 이름 `id`+`source`(peS2o) 또는 `id`(구텐베르크) — 행 `id_fields` 가 정함(§12.8 ① 평탄한 키 — 2026-10-30 D2-0275 로 점 이름을 고침) |
| `paragraph_sentences` | `id`·`info`·`sentences`(목록, 원소에 `original_text`) | 파일 안 문단 | 문서(corpus, 방언 `raw` — 본문 = 비지 않은 문장 `original_text` 를 공백 하나로 이음) | §11.6 `books` | 재배열 판과 글이 같은 문단 = 장부 `records_excluded.duplicate_record` 로 셈(새 칸) |
| `instruction_sentences` | `instruction`·`instruction_case`·`output`·`sentences`(+ `input`) | 파일 하나 | QA(`free`·`summary`) + 지문 한 벌(qa_context) | §4.6 `aihub_civil` | 없음 |
| `meeting_qa` | `question`·`answer`·`context`·`conference_number`·`question_number` 외 회의 메타 | 파일 하나(LAB) | QA + 지문(qa_context) | §11.6 `assembly` | 회의 메타 파일(SLAB)은 이 모양이 아님 → raw 등록만(`register_only`, 문항 0) |
| `consultation_instructions` | `consulting_content`·`instructions`·`source`·`source_id`(+ 상담 메타 — 열 셋 변형 ㉡) | 파일 안 지시 | QA(`label`·`summary`·`free`) + **상담 한 벌**(qa_context) | §11.6 `complaint` | **상담 단위 한 벌** 확인(같은 상담 약 11배 — 민간 119,182 지시 / 상담 11,033, 공공 112,234 / 9,132 ㉡); 개인정보 문구 정정(아래 ⑤) |
| `report_summaries` | `summary1`·`summary2`·`summary3`·`summary_3_cnt` + `Meta(Refine)` | 파일 하나 | QA(`summary`) + 지문(qa_context) | §11.6 `aihub_summary` | 개인정보 문구 정정(⑤) |
| `chunk_qa` | `contents`·`data_counts`·`id` 외 문서 메타 + 청크당 QA | 청크 | 청크 문서(qa_context) + QA 넷(`free`) | §4.6 `rag` | doc_role 은 qa_context 그대로(CPT 제외 — D2-0099 ① 로 예외 없음), QA 는 `origin_method = llm_assisted`(행 값) |
| `archive_corpus`·`archive_qa`·`archive_harmful` | 경로 끝·열로 셋(말뭉치 `_S*.json` UTF-8 BOM · `training(…)`/`validation(…)` · `30_02_*`) | 각 | 문서(corpus) · QA(`boolean`·`free`) + 지문 · `prompt_only` | §11.6 `aihub_archives` | 초안 txt 는 모양 밖 → 하위 `harmful_draft`(행 `out_of_scope_subsets` 그대로, 등록만) |

**문서 방언(2026-10-30 확정 D2-0275 — 구현 그대로)**: 문서 모양 셋 모두 방언 `raw`(원문 NFC 그대로 — §6.8 「되새김(replay) 재료는 손대지 않음」; 121·구매도서도 CPT 되새김 재료), 제목 `# …` 줄을 만들지 않음. **위키문헌 판결 제목 거름의 기준선(확인 중)**: §11.6 의 원본 5,521 과 구현 정규식의 6,234(차 713 = 파일 `WL09-00-05.json` 한 파일의 문서 수와 같음 ㉢ 구현자) — 기준선과 정규식 중 어느 쪽이 맞는지 데이터 점검자가 확인 중(결과에 따라 이 줄과 §11.6 을 고침).

**문서 모양의 경계 셋(2026-10-30 시험 작성자 해석 확정, D2-0275)**: ㉮ `info_list_contents` 원소에 `contents` 키가 **아예 없으면 null 과 같이** 본문이 빈 것으로 봄 — 문서를 내지 않고 `records_without_output`(형식 오류 아님); `contents` 가 목록·수 등 글이 아니면 그 레코드 `records_parse_error` ㉯ **파일 단위 실패의 셈 단위**: 파일을 읽지 못함 = `parse_error` **1**(레코드 수를 모름), 읽었지만 121 증강 번호(파일 이름 `AA`)와 `dataset_info.augmentation_type` 이 어긋남 = 그 파일의 **레코드 수 전부**를 `parse_error` 로(셀 수 있으므로 장부가 실제 손실을 보임) — 구현은 이 둘을 갈라 셈(시험이 둘 다 봄) ㉰ 식별 칸 가운데 `nullable = true` 인 칸(구매도서 `kdc`)이 null 이면 문서 id 에 **빈 글로 이음**(예 `aihub_books:numbered:p3:`), `metadata.src` 의 그 칸은 null — 칸 수가 행 `id_fields` 로 고정이라 모호하지 않음(`record_id_ambiguous` 는 마지막이 아닌 칸 안에 `:` 가 있을 때 — §17.3 ⑤ 그대로).

공통(이 판의 몫):
① **열 집합이 표 밖**이면 `input_schema_mismatch` — 판정 대상은 **location 의 모든 파일**(표본 실행에서도 — 파일 머리·키만 읽는 훑기, 표본 고르기와 따로; 파일 수가 10만 단위인 원천도 점검 실측 수십 초 ㉡ `work/ingest-n/de/log_*.txt` 의 `secs`). precheck 는 패턴마다 첫·끝 파일로 먼저 보고, 나머지는 raw 단계의 훑기가 같은 오류로 멈춤. 레코드 단위 형식 밖은 `records_parse_error`(원천 문법 hard-fail 금지).
② **id·하위·split·src·NaN**: §14.2 ②④⑤⑥ 와 같음. 원천 ID 는 행의 `id_fields`·`qa_id_fields` — **필드 이름 = `metadata.src` 의 키 = 잎 이름**(§12.8 ①: 점은 잎 이름이 겹칠 때만 `<부모>.<잎>`; 2026-10-30 D2-0275 — 구현의 「점 이름이면 겹치지 않아도 그 이름으로」(`flatten_src(force=…)`)는 거둠, 행의 점 이름 셋(`metadata.id`·`metadata.source`·`meta.id`·`info.kdc`)을 잎 이름으로 고침). `split_index`(members.tsv) 가 있는 행은 그것으로(§12.6).
③ **묶음(`group_id`)**: 원천 줄의 묶음 키(회의 번호·상담 키 등), 없으면 §14.2 ⑪.
④ **레코드 단위 생성 출처**: 121 의 증강 유형별 값(§12.8 ⑨ — 레코드 값이 앞섬), 그 밖은 행 값.
⑤ **개인정보**: 가리지 않음(사람 결정 D2-0203 ③·D2-0207 ⑥ — 민원·대화 원천에도 같음). §11.6 의 「공무원 실명·직통번호는 prep PII」·「보도자료 휴대전화(prep PII)」 문구는 낡음 — prep 도 가리지 않음. ingest 는 원천 마스킹 태그를 바꾸지 않고(오타 태그 정규화만 — D2-0078 ⑤) 태그 종류별 개수만 셈.

### 19.3 `dialogue_records`·`mrc_paragraphs`·`register_files`

- `dialogue_records`: 모양 `session_dialog`(009 — `sessionInfo[].dialog[]`, 참조 `context.contents[]` = qa_context 문서, 대화 식별 = 파일 이름) · `flat_utterances`(045·046 — `info`·`utterances[]`, 세션 키 `info.id`, 045 `reference_date` 엑셀 일수 환산, `reference_text` 는 config `qa.knowledge_dialog_reference_text` 그대로). 역할 대응(닫힌 표): `speaker`·`질문자` → user, `listener`·`전문가` → assistant, 009 는 원천 화자 칸의 사용자·AI 값으로(표 밖 = other, `qa_role_unmapped`). 원천 줄 §11.6 `tech_multisession`·`aihub_blender_dialog`.
- `mrc_paragraphs`: §4.6 `mrc151` 줄 그대로(표 문항 = §4.5 ⑥, `options` 가 있는 문항은 `choice`). 같은 문맥이 Train·Val 에서 다른 `context_id` — `split_conflict` 는 문서 id 로.
- `register_files`: 모든 파일을 raw 행으로(sha256·형식), 레코드 수는 셈만(JSON 배열 길이 — `rlhf` 는 파일 종류를 이름 끝으로, §11.6). 행 값으로 exclude: 켜기 값 `register_only`(spine R6 — rlhf) → `register_only`, `out_of_scope_subsets = ["all"]` **과 `out_of_scope_mode`**(지금 규칙 그대로 — 하위가 비지 않으면 모드 필수, recipe `params_from_config: out_of_scope_mode: qa.out_of_scope`; 114) → `out_of_scope`. 둘 다 없으면 `param_not_applicable`(조용히 다 내지 않음). §12.8 의 「rlhf 는 빈 qa 산출물」 결정을 **raw 만**으로 바꿈(§19.7 (다)).

### 19.4 표본 실행

- **행 표본을 넓힘**: `sample.rows_per_file` 을 `json_records`·`json_qa_records`·`dialogue_records`·`mrc_paragraphs` 에도 — 「행」 = 모양 표의 레코드(배열 원소·`data_info[]` 원소·`data[]` 의 지문). 파일 하나에 레코드 하나인 원천(민원·회의·요약 — 파일 수 10만 단위)은 `files:N` 으로.
- **패턴별 층화**: 이 판의 새 어댑터에서 `files:N`·`fraction:p` 는 **location 의 glob 마다 따로** 적용(glob 마다 경로 해시 순 앞 N, 최소 1) — 119(패턴 다섯 — 초안 txt 포함)·121(TS·VS)·회의(LAB·SLAB)·민원(지시 종류 셋 — 분류·요약·질의응답; 옛 한 줄 glob 을 같은 파일 집합의 셋으로 나눔 2026-10-30)이 한 종류만 뽑히지 않게. **열 집합 변형은 표본이 다 담는다고 보장하지 않음**(민원 열 셋 변형 등) — 그래서 열 판정(§19.2 ①)은 표본 실행에서도 **고른 표본이 아니라 location 의 모든 파일**의 열을 봄(열만 읽음 — 비용은 파일 머리). 기존 어댑터는 그대로(표본 선택이 바뀌면 승인 근거가 흔들림). measure `ingest.sample` 에 `by_glob{<glob>: files_sampled}` 를 더함(새 어댑터만 값, 그 밖 null).
- 권하는 표본(README 표에 — 구현 커밋): 큰 문서 넷 `files:2,rows:500`, 119 `files:2,rows:200`(패턴별), 민원·회의·요약 `files:200`, 대화 `files:200`, 151·RAG `files:1,rows:500`, 등록만 둘 `files:2`.
- **glob 마다 파일이 하나뿐인 원천의 승인용 표본(D2-0275)**: 패턴별 층화로 `files:N` 이 모든 파일을 고르면 그 표본은 「실질 전체 표본」(§17.3 ⑥)이라 승인 근거가 안 됨 → **`rows:M`(M < 그 파일들의 레코드 수 최대)으로 부분 표본**을 만듦(층화 규칙은 예외 없이 그대로). README 의 권하는 표본 표가 그런 원천에 `rows:` 를 적음.
- **등록만 원천의 권리 표시(혼동 주의, 2026-10-30)**: RLHF·114 의 원본 목록(raw) 산출물 권리에는 원천 약관 권리 그대로 학습 `allow` 가 보이지만, 문서·기록이 없어(raw 만) 어떤 학습·평가 단계의 입력도 될 수 없음 — 쓰임은 사람 결정(D2-0082 ① 등록만, D2-0061 ① 범위 밖)이 막고 권리 값은 원천 사실이라 그대로 둠. README 「등록만」 줄에도 같은 한 줄(구현 커밋).
- **`register_files` 는 잠금 밖(D2-0275)**: raw 만 내고 레코드를 읽지 않아(셈만) `rows:` 로 부분 표본을 만들 수 없고, 전체가 수십 초(RLHF 10 파일·114 4.5만 파일 ㉡ 점검 로그 `secs`)이며 학습 재료가 아님 — 판 14 구현이 넣은 잠금 목록에서 `register_files` 를 뺌(구현자 몫), config·recipe 의 RLHF·114 승인 배선도 뺌.
- **측정 null 규칙 ⑧ 넓힘(D2-0275)**: `records_register_only_excluded` 는 `register_only = false`·`register_only_subsets` 빔·**`augmentation_types_allowed` 없음**일 때 null(121 증강 거름도 「등록만」이라 그 셈에 듦 — 구현 그대로).
- **잠금(판 14 구현이 이미 넣음 — 보수 쪽)**: config `sources.full_run_approval.<키>`(null) + recipe run 의 `params_from_config` 배선은 2026-10-30 D2-0275 로 붙임(문서 넷만 — `register_files` 둘은 잠금 밖, 위 줄)(배선이 없으면 spine 이 그 run 을 「실행 가능」으로 보여 승인 대기가 드러나지 않음). 잠금을 둘지는 여전히 사람 확인 대기(Q2-134 ⑤) — 「걸지 않음」이면 배선·어댑터 목록을 뺌.
- **잠금**: 새 어댑터 넷에 표본 전용 잠금(`full_run_approval` — §16.2 와 같은 꼴·같은 자리)을 걸음(§19.7 (마) — 사람 확인 대기). 걸면 「실질 전체 표본」(§17.3 ⑥)·「표본 전 단계 완성」(⑦)도 같이 적용.

### 19.5 (나) 전체 실행 전 — 평가용 목록과 대조(절차)

**기계 게이트가 아닙니다.** 정식 검사(정제 단계의 평가 문항 겹침 — `docs/tools/prep.md` §17.7, 옛 열린 물음 Q2-132 ① 은 D2-0287 ② 로 닫힘; 정제 판 2 구현 전)가 생기기 전까지의 **사람 판단 재료**이고, spine·도구가 실행을 막지는 않습니다. 멈춤과 풀기는 사람이 합니다.

| | 내용 |
|---|---|
| 전제 | (가) 의 평가용 목록 `id-registry-eval-v0`(purpose `study` — pbench.md §16.4)가 **승인돼 내용 id 가 고정**돼 있어야 (나) 의 전체 실행 「진행」을 묻습니다(그 전에는 (나) 는 표본까지만). 목록이 새 판이 되면 대조를 다시 함 |
| 대조 주체 | 데이터 검증 담당(data-engineer)의 **결정적 스크립트** — 자리 `scripts/ops/eval_overlap/`(§22.5 — 이식됨 2026-10-31; 순수 로직, 작업 디렉터리는 데이터 밖, `python3 -I`). 후보 = `work/ingest-r4/de/contam2.py`·`contam_short.py` 를 옮기며 **두 가지를 고침**: ① 평가 문항을 corpus 원본에서 직접 모으지 않고(`contam.py` 의 `gather_eval`) **승인된 목록과 그 `registry.json.inputs` 의 qa 산출물만** 읽음 — 목록에 없는 문항으로 대조하지 않게 ② 적중을 **문항 글로 출력하지 않음**(`contam_short.py` 의 앞 50자 출력) — 평가 기록 id·정규화 줄기 해시 앞 12자·(나) 문서·기록 id 만 |
| 입력 | ① 목록 + 그 qa 산출물(문항 글) ② (나) 원천마다 **표본 산출물**의 text(문서 — corpus·qa_context 모두)와 qa(질문·지시·답 글) |
| 방법 | 13원천 점검과 같은 자: 질문 줄기 36바이트 창 1/8 표집, 포함률 ≥ 0.5·표집 창 ≥ 4 = 적중. 줄기 100바이트 미만 문항은 **정규화(NFC·공백 제거) 줄기가 (나) 문서·기록 글의 정규화 본문 안에 그대로 들어 있음**(부분 문자열 포함 — 문서 쪽)·QA 쪽은 정규화 질문 정확 일치. **줄기가 100바이트 이상이어도 표집 창이 4 미만이면**(창 방식으로는 적중이 원리상 안 나옴 — 평가 문항 4건 ㉢ 데이터 점검자) 짧은 줄기 방식(정규화 부분 문자열·정확 일치)으로 돌림. 상수는 스크립트에 박고 보고서 머리에 적음. **정본 자리**: `scripts/ops/eval_overlap/`(§22.5 — 2026-10-31 이식). 셈 단위 = (평가 원천 × (나) 원천)의 적중 문항 수·적중 문서·기록 수 |
| 적용 범위 | text·qa 를 내는 (나) 원천 전부. **raw 만 내는 행**(RLHF·114·경찰 문서 3)은 글이 없어 이 단계에서 보지 않음 — 경찰 문서는 변환(pdf2md) 산출물이 생기면 같은 스크립트로, RLHF·114 는 학습에 쓰지 않으므로 보지 않음 |
| 보고 자리 | `work/ingest-n/overlap/REPORT_<sample\|full>.md`(셈·id·해시만) + 기계 판독용 `hits.jsonl`(같은 셈). 최종 보존 후보 원천의 문항 글은 어디에도 싣지 않음(Q2-133 ② 추천) |
| 적중 시 — 표본 단계 | (2026-10-31 D2-0284 ① — 겹친 부분의 가장 긴 연속 글자가 config `holdout.eval_overlap_min_chars`(45) 미만인 적중은 질문 틀로 보고 멈추지 않음, 보고에는 셈 — §22.5) ① **최종 보존 후보 원천(config `holdout.final_heldout_sources`) 문항이 1건이라도 적중** → 그 (나) 원천의 전체 실행 「진행」을 묻지 않고 멈춤 — 사람이 보고서를 보고 풂(진행·원천 제외·등록만 가운데) ② 그 밖 적중 → 보고만, 학습에서 빼는 일은 정제 단계(Q2-132 ①) |
| 적중 시 — 전체 실행 뒤 | 같은 스크립트를 전체 산출물에 다시 돌림. ① 최종 보존 후보 적중이 새로 나오면 그 원천 산출물의 **승인을 묻지 않음**(사람이 보고서를 보고 승인·은퇴를 정함 — 산출물은 불변, 지우지 않음) ② 그 밖은 보고만 |
| 대조 못 함 | 목록이 승인되지 않았거나 스크립트가 목록·qa 를 읽지 못함 → 「대조 못 함」 보고, (나) 전체 실행을 묻지 않음 |

### 19.6 sources.toml·config·recipe — 지금 고친 것과 구현 커밋 몫

- **지금(2026-10-30)**: sources.toml 의 낡은 주석만 — `rag_index` 줄의 「과제 안 평가용 RAG 만」(RAG 비교는 사람 결정 D2-0204 로 빠짐 — 값 `poc_only` 는 원천 권리라 그대로)과 민원(공공)·요약 행 basis_note 의 「prep PII」(D2-0203 ③·D2-0207 ⑥). basis_note 는 resolved_config 에 들지 않아(`pmodel_core/config.py` `source_review` = source·pending·basis 만) 산출물 정체가 바뀌지 않음. recipe.yaml 에 경찰 문서 3 run 의 **주석 블록**(§19.7 (가) 확인 뒤 풂 — 코드 변경 없이 바로 돎).
- **지금(같은 날, 감사 RP38 뒤)**: 17행 `adapter` 값(§19.1 — 위 머리의 방침). **구현 커밋**: 121 행 params 에 `augmentation_types_allowed: replay.augmentation_types_allowed`, 17 run 주석 풀기 — 주석 블록 14(이름만 있던 다섯은 2026-10-30 블록으로 씀) + 「같은 모양」 줄로만 적힌 셋(공공 민원·구텐베르크·공감 대화 — 짝 블록을 이름만 바꿔 씀), outputs 이름은 블록 그대로, tool.toml(`contract_version`·`[adapters]`·`produces_*`·`[parameters]`·measure `ingest.sample` 키·장부 칸 `duplicate_record`).

### 19.7 사람 확인 대기(추천안으로 지음 — open.md Q2-134)

| | 물음 | 추천 문안(장부에 적을 꼴) | 이유 |
|---|---|---|---|
| (가) | 경찰 문서 3종(백서·죄명 예규·학술지)은 변환 산출물이 없음 | 「백서·예규·학술지 3행은 원본 목록 등록(raw)만 먼저 돌리고, 변환은 따로 승인한다」 | 등록은 코드 변경 없이 바로 되고 변환 승인(D2-0235)과 갈라짐. 학술지의 KCI 겹침 쪽(`_intake/kci_overlap.tsv`)은 변환 뒤 정제에서 뺌 |
| (나) | DOAJ 는 메타 색인이 없고 `kci_meta` 가 DOAJ 를 받지 않음 | 「DOAJ 는 이번 묶음에서 빼고 메타 색인을 갖춘 뒤 별도 회차로」 | 메타 없이 등록하면 관련성 등급·변환 여부를 정할 재료가 없음 |
| (다) | RLHF 는 config 한 곳(켜기 값)만 막음 | 「RLHF 는 원본 목록만 내는 등록 어댑터로 옮기고, 레시피의 어느 run 도 이 원천 산출물을 입력으로 쓰지 않음을 계약 시험으로 본다」 | 기록이 생기지 않으면 실수로 쓸 길이 구조로 없어짐(설정값 하나에 기대지 않음). 다시 쓰려면 어댑터를 바꾸는 판 올림 — 결정을 되돌리는 일이 눈에 보임. 권리 값(train·evaluate allow)은 원천 약관 권리라 그대로 둠(D2-0082 ① — 쓰임은 등록만으로 막음, 권리 최솟값 전파로 다른 산출물을 막지 않게) |
| (라) | 죄명 예규·경찰 학술지 행의 평가 허용(evaluate allow)이 장부 근거 없이 「관례」로 적혀 있음(사람 결정은 「학습·시연만」 — D2-0199 ③·D2-0200). 같은 구조: KCI·DOAJ 의 evaluate `poc_only` 도 [해석] | 「죄명 예규·경찰 학술지의 권리 evaluate 는 allow 로 두고 장부에 확정한다. 『학습·시연만』은 쓰임 결정이라, 평가 문항 원천으로 쓰지 않는 것은 레시피·계약(평가 후보를 만드는 run 에 넣지 않음)으로 막는다. KCI·DOAJ 의 evaluate poc_only 도 같은 뜻(과제 안 평가 허용)으로 장부에 확정한다」 | 권리는 학습한 체크포인트까지 최솟값으로 내려감(`pmodel_core/rights.py` `meet`) — evaluate 를 deny 로 하면 이 문서로 학습한 모델의 평가·시연까지 막힘. 같은 까닭으로 사람 결정 D2-0082 ②(peS2o·Gutenberg 「학습만」을 권리 deny 로 쓰지 않음)가 선례 |
| (마) | (나) 새 어댑터 넷에도 표본 전용 잠금을 걸지 | 「(나) 의 새 어댑터 넷에 13원천과 같은 표본 전용 잠금을 건다」 | 큰 원천(구매도서 88GB·121 23GB·peS2o 14GB·구텐베르크 11GB ㉡ 점검 로그)은 시간 단위 실행 — 13원천과 같은 까닭. 승인 장치가 하나라 운영자가 새로 배울 것 없음 |

### 19.8 구현 단위 — 묶음 둘(순서대로)

| 묶음 | 계약 판 | 원천 | 할 일 |
|---|---|---|---|
| 0(코드 없음) | — | 경찰 문서 3 | (가) 확인 뒤 recipe 주석 풀기 → 표본 → 보고 → 「진행」 |
| **A**(먼저) | 14 | 문서 넷(121·peS2o·구텐베르크·구매도서) + 등록만 둘(RLHF·114) | `json_records` 의 문서 모양 셋, `register_files`, 행 표본·패턴별 층화·`by_glob`, 잠금(**(마) 사람 확인 뒤** — 확인 전에는 넣지 않음), 장부 칸 `duplicate_record`, 121 증강 거름 파라미터 |
| **B** | 16(2026-10-30 판 15 를 §21 이 먼저 씀 — D2-0274) | QA 모양(민사·회의록·민원 둘·요약·RAG)·국가기록물(모양 넷)·대화 셋·금융 MRC | `json_qa_records` QA 모양 넷 + RAG 청크 + 기록물 셋, `dialogue_records`, `mrc_paragraphs` |

- A 를 먼저 두는 까닭: CPT 되새김 재료(가장 큰 원천)라 전체 실행이 가장 길고, QA 모양보다 규칙이 적음. B 가 크면 B1(`json_qa_records` QA·기록물·RAG) · B2(대화·MRC)로 다시 나눔. A·B 를 한 커밋으로 하면 판 14 하나.
- 각 묶음은 13원천 승인 뒤·(가) 구현과 겹치지 않게(파일 소유: ingest src 는 한 구현자).

### 19.9 시험 기준(test-engineer)

| # | 종류 | 무엇 |
|---|---|---|
| N1 | 단위 | `json_records`·`json_qa_records` 모양마다 합성 파일 → 문서·기록이 원천 줄(§11.6·§4.6)대로; 표 밖 열 → `input_schema_mismatch`, 레코드 형식 밖 → parse error 1 |
| N2 | 단위·음성 | 121 증강 거름: 허용 목록 밖 파일 = 등록만, 허용 목록에 원천 밖 값 → precheck 거부, 파일 이름 `AA` 와 유형 어긋남 → 실패로 셈 |
| N3 | 단위 | 위키문헌 판결 제목 문서 = 문서 안 냄·사유 셈(기준선 6,234 — §22.4 ③ 정정, 옛 5,521 ㉡ §11.6), 재배열 판 같은 글 문단 = `duplicate_record` |
| N4 | 단위 | 민원: 같은 상담의 지시 여럿 → 상담 문서 한 벌·doc_ref 모두 그 문서; 열 셋 변형 셋 모두 통과 |
| N5 | 단위 | 대화 두 모양의 역할 대응·표 밖 화자 other·045 날짜 환산 |
| N6 | 단위 | `register_files`: rlhf(register_only)·114(out_of_scope) 행 표시, 둘 다 없으면 `param_not_applicable`, text·qa 산출물 없음 |
| N7 | 계약 | 레시피의 어느 run 도 `aihub-rlhf-*` 를 consumes 로 쓰지 않음(정적 — recipe.yaml 전수) |
| N8 | 표본 | glob 별 층화(패턴 다섯 원천에서 패턴마다 ≥ 1, 민원 지시 종류 셋마다 ≥ 1), 표본 실행의 열 판정이 모든 파일, `by_glob`, 기존 어댑터 표본 선택 불변(회귀), 컨테이너 원소 행 표본 수지 |
| N9 | 회귀 | 기존 어댑터 fixture content_id(계약 판 몫 외 바이트 같음) — 특히 `replay`·`mrc016`·`news_mrc` |
| N10 | 음성 | 잠금(마): 승인 값 없음·실질 전체 표본·표본 전 단계 미완 → `full_run_not_approved` |
| N11 | 실데이터 | 17원천 표본·전체의 레코드 수 = 점검 수(㉡ `work/ingest-n/de/log_*.txt` — 민사(`aihub_civil`)는 로그 없이 `prof_aihub_civil.json` 만), 경찰 문서 3 은 파일 수·바이트 = sources.toml location 주석(점검 로그 없음 — 구현 회차가 `ls` 로 직접 확인), 민원 상담 문서 수 = 고유 상담 수 |
| N12 | 대조 스크립트 | §19.5 스크립트가 알려진 적중(13원천 점검의 FineWeb-2 적중 문서 가운데 하나를 합성 문서로)을 다시 찾음, 최종 보존 후보 적중 1건 합성 → 멈춤 표시, 출력에 문항 글이 없음(음성 대조), 목록 밖 평가 문항은 읽지 않음 |

### 19.10 영향받는 도구

- **ingest** — §19.8 묶음 A·B. **spine** — 없음(새 원천 키 없음; 121 의 증강 허용 목록은 config 를 params_from_config 로). **prep(계약 미작성)** — 개인정보를 가리지 않는다는 결정 아래 §11.6 의 「prep PII」 안건은 없어짐, 겹침 검사(Q2-132 ①)가 §19.5 스크립트를 이식 [2026-11-02: Q2-132 닫힘 — 정본 `docs/tools/prep.md` §17.7]. **pbench** — 없음(이 원천들은 평가 전용이 아니라 판 3 의 평가용 목록에 들지 않음). **pdf2md** — 경찰 문서 3행 변환은 (가) 뒤 별도 승인.

### 19.11 구현 메모 — 묶음 A(tool-builder, 2026-10-30, 판 14)

- **코드 자리**: `adapters/jsonrec.py`(모양 판정·머리 훑기 `head_shape`·문서 만들기 — 순수 함수), `jsonflow.py`(청크 = 파일 하나, 부모 1차 훑기 `build_registries` = id 겹침 접미사 + 재배열 판 중복 위치), `jsonchecks.py`(postcheck 독립 재집계 — 파일별 (문서 수, 해시 합)), `source_set.py`(`STRATIFIED_ADAPTERS`·`glob_groups`·`by_glob`), `ledger.py`(`duplicate_record`).
- **문서 방언**: 문서 모양 셋 모두 **raw**(원문 NFC 그대로 — §19.2 표는 array_text 에만 raw 라 적었으나, 121·구매도서도 CPT 되새김 재료라 §6.8 「replay 는 손대지 않음」을 따름; 제목 `# …` 줄을 만들지 않음 — 제목은 `metadata.src.data_title`). 구매도서 본문 = 비지 않은 문장 `original_text` 를 공백 하나로 이음.
- **산출 역할**: `json_records` 는 `produces_text` 에만(묶음 A) — 레시피 outputs 는 raw·text. (2026-10-30 D2-0275: 그대로 확정 — QA 모양은 따로 `json_qa_records` 로, 그래서 문서 모양 run 에 빈 qa 가 생기지 않음.) §19.1 표의 「raw + text + qa(해당 없는 쪽은 빈 산출물)」는 묶음 B 가 QA 모양을 더할 때 `produces_qa` 에 넣으면 문서 모양 run 의 qa 도 (빈) 산출물이 되어야 함 — 그때의 계약 질문.
- **식별 칸 이름**(D2-0275): `id_fields.field` = `metadata.src` 의 키 — §12.8 ① 대로 **잎 이름**(`id`·`source`·`kdc` …, 잎 이름이 겹칠 때만 `부모.잎`). `subset`(구매도서)·`augmentation_id`(121 — 파일 단위 dataset_info 에서)는 어댑터가 채움. 구매도서 하위 값 = `numbered`(TL_<번호>·VL_<번호>) | `unscramble`.
- **파일 단위 거름**: 121 은 파일 이름 증강 번호(AA)와 `dataset_info.augmentation_type` 이 다르면 그 파일을 읽지 못한 것(`parse_error`)으로, 허용 목록 밖 유형이면 `register_only`(그래서 측정 `records_register_only_excluded` 는 `augmentation_types_allowed` 가 있으면 null 이 아님).
- **레코드 단위 거름**: 위키문헌 판결 제목(`^\d{2,4}[가-힣]{1,3}\d+$`, 원천 필드 `data_institution`·`data_title`) = 문서 없음·`records_without_output`·셈은 text `logs/render_stats.json` 의 `title_case_excluded`. 재배열 판 중복 = 이 실행이 등록한 unscramble 문단 글(blake2b 8바이트)과 같은 번호 묶음 문단 → 문서 없음·장부 `duplicate_record`(표본이면 고른 파일·읽은 행끼리). 비교 순서: 형식 → 위키문헌 제목 → 공백뿐 → 식별 칸 → (중복).
- **표본**: `rows_per_file` 은 JSON 도 파일 전체를 파싱한 뒤 앞 M 개만 문서로 — 외삽(§12.4)이 행 수로 환산해 `json_records` 의 전체 시간 예상이 크게 나옴(실제는 파일 크기에 가까움 — 계약 질문).
- **호환(§20)**: 판 14 는 더하기만 — `[compat].compatible_from = 12` 그대로. 새 파라미터 `augmentation_types_allowed` 는 `ADDED_PARAMS_OMIT_IF_DEFAULT`. 새 키 둘(`ledger.records_excluded.duplicate_record`·`ingest.sample.by_glob`)은 판 13 까지의 산출물에 없고 단독 재검사가 없으면 0·null 로 읽음. 새 measure 이름은 없음(그래서 `since` 추가 없음).

### 19.12 구현 메모 — 묶음 B(tool-builder, 2026-10-30, 판 16)

- **코드 자리**: `adapters/jsonqa.py`(모양 판정·머리 훑기 `head_shape`·모양별 행 만들기 `build` — 순수 함수), `jsonqaflow.py`(청크 = 파일 하나, 부모 1차 훑기 `build_registry` = 문서 id 의 주인·변형 번호), `jsonqachecks.py`(postcheck 독립 사본 — 기록·지문 문서를 원천에서 다시 지어 전수 대조), `adapters/mrc016.py`(151 = 기존 읽기 + `tbs` 표·`answer` 키 한 벌 — `mrc016`·`news_mrc` 의 이름·출력은 바이트 같음), 나머지는 `hfflow`·`register`·`checks`·`qachecks` 의 분기.
- **행(레코드) 정의**: 민사·회의록·요약·기술 멀티세션·지식/공감 대화 = 파일 하나, 민원 = `instructions[].data[]` 원소(지시), RAG = 최상위 배열 원소(문서; 점검 로그 `prof_aihub_rag.json` 의 records 248,032 와 같음 — 청크가 아님), 국가기록물 = `data[]` 원소, 151 = `data[]` 원소. 청크는 어댑터 안의 지문 단위.
- **지문 단위 셈**(measure `embedded_context_occurrences`·`embedded_contexts_without_items`): QA 기록이 딸린 지문 문서 한 벌 = 출현 1(한 행에서 같은 문서는 한 번), 문항이 하나도 없는 비지 않은 지문(RAG 청크·요약 지문·국가기록물 지문)은 문서를 내지 않고 `without_items` 로 셈. 말뭉치(doc_role corpus)는 세지 않음.
- **대화**: 기록 하나 = 세션 하나(kind `dialogue`), `doc_ref = null`, 참조 문서가 있으면 `context_mode = embedded` + `messages[].refs[].doc_id` — `qa.doc_ref_shape`·`ingest.qa_context_documents`·`qa.doc_ref_resolves` 를 §12.1 대로 대화 분기로 넓힘(qachecks `_doc_ref`). 역할 대응 닫힌 표(`speaker`·`질문자` → user, `listener`·`전문가` → assistant, 009 는 `personaInfo` 의 apprentice → user·wizard → assistant, 밖 = other).
- **계약이 말이 없어 정한 것**([해석] — 틀리면 알려 주세요): ① 문서 방언 raw(원문 NFC) — 세 문서 모양과 같은 이유 ② 요약 기록의 `prompt.instruction` = 비움(처음엔 고정 문구 셋을 넣었으나 D2-0277 ② 로 걷음 — 지문이 풀린 요약은 질문·지시 없어도 됨, `Q.prompt_exempt`) ③ 회의록 `context_summary`·`context_learn` 은 별도 하위 기록을 내지 않음(`out_of_scope_mode` 는 `register_only` 만 구현이라 어차피 등록만 — 필드 자체를 src 에서 뺌) ④ 민원 분류 지시(kind `label`): 지문(상담)이 있으면 `prompt_missing` 면제(`Q.prompt_exempt`)이고 라벨 = `[{field: task_category, value: output}]` ⑤ 민사 법령 14파일은 `info.doc_id` 대신 `statute_name`·문장 목록 대신 글 하나(실측 ㉠) ⑥ 151 표 문항은 §4.5 ⑥ 대로 S = `context` + `tbs[].table`(구분자 없음) ⑦ 국가기록물 QA 접두 지시는 제외가 아니라 표식 `output_prefix_unmet`(D2-0277 ⑦ — 규칙 = 출력 조건 글의 첫 따옴표 접두를 답 머리(앞 공백 뗌)와 대조, 전 원천 45,000 중 1,853 ㉠ = 스캔 기준선) ⑧ 대화 `reference_dates` 는 `metadata.src` 에(발화 id → ISO 날짜). ⑨ 유해질의 세분류(`level1_type`·`level2_type`·`persona`)는 §11.6 대로 `metadata.src`(라벨이 하나면 잎 이름으로 폄, `answer.labels` 는 비움) ⑩ 예/아니오 극성 어휘 — 접두·꼬리표를 뗀 첫 말(긍정 네·예·응·그래·그럼·물론·그렇다·맞…, 부정 아니·아뇨·아닙·틀리·안 됩·…지 않…; 못 정하면 free)이라 스캔의 옛 규칙보다 못 정한 수가 적음(107 대 1,859 ㉠) ⑫ 접두 지시 함수는 접두 단서(앞에·시작·맨 앞·각각)가 있는 글만 보고 공백은 비교 앞뒤만 뗌 — 어댑터는 카테고리 output 글만, 독립 사본은 「답변 … 따옴표 … 붙/시작/작성/넣어」 줄만 봄(둘 다 45,000 중 1,853) ⑬ 상담 `_x000D_` + 줄바꿈 한 쌍은 줄바꿈 하나 ⑭ 숫자꼴 글 reference_date(「44756.0」)도 엑셀 일련번호로 환산 ⑪ MRC 의 text 후검사 「문서를 낸 레코드 ≤ 원천 레코드」 부등식은 문단이 여럿인 레코드에서 거짓으로 실패해 MRC 세 어댑터도 건너뜀(census 등식이 대신 대조).
- **공유 파일**: 처음 구현 때 sources.toml·recipe 와 어긋난 것(점·배열 식별 경로·151 빈 식별 칸·review·run 주석·승인 배선·대화 text 출력)은 D2-0277 로 계약 담당이 진짜 `recipes/police` 에 정리함 — 자기 시험의 레시피 복사본은 걷었고 지금은 진짜 레시피로 돈다(config 값을 바꾸는 시험만 일반 사본).
- **외삽**: 새 어댑터도 `t_first`·`parse_s` 를 영수증에 실어 basis `bytes_parse_rows_build`(행 단위 표본)·`bytes_linear` 를 씀. 한 파일 = 한 행인 원천은 `files:200` 이 읽는 행 200~600개라 `믿기 어렵습니다` 표시(D2-0276).
- **호환(§20)**: 판 16 은 더하기만 — `[compat].compatible_from = 12` 그대로. 새 파라미터 `reference_text`(기본 null)는 `ADDED_PARAMS_OMIT_IF_DEFAULT`. 새 measure 이름 없음.


### 19.12a 묶음 B 구현 해석의 계약 처리(2026-10-30, D2-0277)

| # | 구현 해석(§19.12) | 계약 처리 |
|---|---|---|
| ① | 문서 방언 raw | 받음 — 문서 모양 셋과 같은 이유(§19.2) |
| ② | 요약 기록의 지시 = 고정 문구 셋 | **고침** — 원천에 없는 지시 글을 수집 단계에서 지어 넣지 않음(「해석하지 않고 구조화」). 대신 **질문·지시가 없어도 되는 예외를 `summary` 로 넓힘**: kind = summary 이고 doc_ref 가 제외되지 않은 문서로 풀리면 `prompt_missing` 아님(D2-0113 ① 의 label 예외와 같은 까닭 — 요약 대상이 그 문서, 과제 문장은 derive 가 지음). 하위(`summary1`·`summary2`·`summary3`)가 과제 종류를 이미 적음. types.toml `qa_jsonl` 주석을 고침 |
| ③ | 회의록 `context_summary`·`context_learn` 은 기록을 내지 않고 `metadata.src` 에서도 뺌 | 받음 — 범위 밖 하위(등록만)이라 기록이 없고, 범위 밖 글을 src 로 나르지 않음. 그 글자 수는 `unrendered_source_chars` 에 셈(구현 확인) |
| ④ | 민원 분류 지시(kind label): 상담 지문이 있으면 지시 없음 면제, 라벨 `[{field: task_category, value: output}]` | 받음 — D2-0113 ① 그대로 |
| ⑤ | 민사 법령 14파일은 `statute_name`·글 하나 | 받음 — 원천 사실(㉠ 구현자) |
| ⑥ | 151 표 문항 S = `context` + `tbs[].table`(구분자 없음) | 받음 — §4.5 ⑥ |
| ⑦ | 국가기록물 QA 접두 지시 필터를 구현하지 않음(사유 이름 없음) | **정함** — 제외(`exclude_reason`)가 아니라 **표식 `output_prefix_unmet`**(types.toml `qa_jsonl.enums.triage_flags` 에 2026-10-30 더함 — 표시만, 거를지는 prep). 까닭: 「확실히 쓸 수 없는 것」이 아니라 답이 지시 조건을 어긴 품질 판정이라 D2-0258 표식들과 같은 갈래. 판정 = §11.6 의 규칙(지시의 「'<접두>'(으)로 시작」 류 조건 + 답 머리 비교, 순수 함수 — 기준선 1,853/11,435 ㉡ §11.6; **기준선과 구현 수의 대조는 확인 중** — 구현자가 맞추는 중). 글자 수·문장 수 조건 위반은 지금처럼 표식 없음(셈만) |
| ⑧ | 대화 `reference_dates` 는 `metadata.src` 에 | 받음 |
| 9 | 상담 마스킹 태그 오타 여섯 교정·`_x000D_` → 줄바꿈(**뜻 확정 2026-10-30**: `_x000D_` 바로 뒤에 줄바꿈이 오는 쌍(`_x000D_\n` — 엑셀 CR+LF)은 줄바꿈 **하나**, 단독 `_x000D_` 는 줄바꿈 하나 — 쌍을 둘로 바꿔 빈 줄이 끼던 것(공공 민원 583 중 23 ㉢)을 고침, 구현자 몫) | 받음 — D2-0078 ⑤ 의 범위 그대로(닫힌 목록의 태그 오타와 엑셀 줄바꿈 찌꺼기만 — 원천 문자열 정규화 §4.1 과 같은 층, 오타별 개수를 census 에 셈). 그 밖의 글 고치기는 수집 단계에서 하지 않음 |

- **읽지 못하는 파일(잘린 JSON 등) — 학습 원천은 멈추지 않음(시험 작성자 질문, D2-0277 덧붙임)**: `json_qa_records`·`dialogue_records`·`mrc_paragraphs` 도 묶음 A(121)와 같게 — 파일을 읽지 못하면 raw `parse_error` 1(그 파일 행에 표시, 장부 `records_excluded.parse_error`)이고 실행은 계속. 열 집합이 모양 표 밖인 **읽히는** 파일만 `input_schema_mismatch`(원천의 모양 문제). 평가 자료(`bench_items`)만 다르게 「멈춤」(D2-0272 ④)인 까닭: 평가 문항 파일 하나가 빠지면 평가 구성이 바뀌지만, 수만 파일의 학습 원천에서 한 파일은 셈으로 보이면 충분(원천 문법 hard-fail 금지 — §14.2 ⑫). 구현자 몫: B 어댑터의 precheck 열 훑기에서 「읽지 못함」을 모양 불일치로 세지 않고 raw 단계로 넘김. **묶음 A `json_records` 의 열 훑기(§19.2 ①)도 같게** — 읽지 못하는 파일은 raw `parse_error` 1 로 계속(121 의 파일 단위 셈 §19.2 ㉯ 와 맞춤).
- **국가기록물 예/아니오 판정불가의 셈 이름**: 기록 표식 **`polarity_undetermined`**(types.toml `qa_jsonl` 표식 목록에 더함 — 표시만) — 그 기록은 kind `free`, 원래 과제 이름은 `metadata.src`(§11.6). 셈은 기존 `ingest.qa_flag_counts` 가 표식별로(새 measure 이름 없음). **극성 판정 규칙(계약)**: 답 글에서 원천 접두·꼬리표를 떼고 **첫 말**이 예 쪽 어휘면 `yes`, 아니오 쪽이면 `no`, 둘 다 아니면 판정불가 → kind `free` + 표식. **어휘 목록은 코드 상수가 정본**(`adapters/jsonqa.py` 의 `_YES`·`_NO` — 실측 18,000 답의 첫 말에서 뽑은 선별 규칙이라 데이터와 함께 바뀜; 여기 옮기지 않음). 판정불가는 스캔 기준선 1,859(§11.6) → 그 어휘로 227 ㉢ 구현자. 구현자 몫: ingest 표식 사본에 더함.
- **요약 하위의 판정자**: 구현 그대로 — **비지 않은 요약 필드 이름**(`summary2`·`summary3` — 원천이 적은 필드가 판정자, §11.6 의 「members.tsv member 열」 대조는 하지 않음: members.tsv 는 이 원천의 입력으로 선언돼 있지 않고(`split_index` 없음) 반입 쪽 기록이라). 요약 필드 둘이 **다 차 있으면** 그 기록 `records_parse_error`, **다 비면** 요약 기록을 내지 않고 그 지문을 `embedded_contexts_without_items` 로 셈(문항 없는 지문 — 기존 문안·시험과 같음; 실측 두 경우 모두 0 ㉢ 구현자). §11.6 의 그 문장은 이 줄로 대체.
- **국가기록물 유해질의(`30_02_*`)의 원천 split**: `none` 유지 — `src_split` 은 기록만이고 배정은 pbench 가 문서·사건 단위로(D2-0061 ②), 유해질의는 안전 평가 재료라 원천 split 을 읽는 하류가 없음. `_intake/members.tsv` 에 split 칸이 있어(Training 8,448·Validation 1,056 ㉠ 2026-10-30) 필요해지면 `split_index` 를 행에 더함.
- **식별 칸**: sources.toml 의 점·배열 경로를 잎 이름으로 고침(§12.8 ① — `question.tag` 는 `question`·`answer` 의 잎 `tag` 가 겹쳐 점 꼴 그대로), 151 행의 빈 식별 칸을 016·017 꼴로, 지식·공감 대화의 발화 id 줄은 지움(발화 id 는 `dialogue.messages[].src_id` — 기록 단위 식별이 아님).

---

## 20. 계약 판과 산출물 호환(2026-10-30 — 확정 D2-0271: (b) 1단계, 2단계는 보류)

> 계기: 판 13 구현(평가 자료 어댑터)이 `contract_version` 을 13 으로 올린 직후, 판 12 로 만든 13원천 산출물(약 56GB·약 4시간 ㉢ 조율자 — 직접 확인은 `work/ingest-r5/*.time`)의 **단독 재검사(`postcheck`)가 `artifact.measures_present` 로 실패**(판 13 의 새 measure 둘이 옛 산출물에 없음 ㉢ 데이터 점검자). (나) 의 판 14·15 가 예정돼 같은 일이 두 번 더 옴. **상태: 확정(사람 결정 D2-0271 — 아래 20.3 의 1단계 그대로) — 1단계 구현은 (가) 구현 회차에 포함.** 2단계(재사용)는 보류(다시 열면 사람 결정).

### 20.1 지금 무엇이 산출물을 「낡게」 하나(㉠ 코드 읽음)

| 자리 | 들어가는 것 | 판 올림·어댑터 추가 때 |
|---|---|---|
| ingest `derivation_key`(`register.py` 의 manifest 쓰기) | `contract_version`·**`source_digest`(tools/ingest/src 전체)**·params·엔진 판 | 어댑터 코드 한 줄만 더해도 src digest 가 바뀜 → **계약 판을 안 올려도** 모든 원천이 재사용 불가 |
| spine run_key(`pmodel_core/recipe.py`) | `tool_version`·`contract_version`(tool.toml)·`source_digest`·params·inputs | 같은 까닭으로 모든 ingest run 이 「낡음」(`runner.py` `STALE_WHY` — 「도구 판 변경」·「코드 판 변경」) |
| params 해시(`params.py` `hashed()`) | 모든 파라미터(기본값 포함) | 새 파라미터를 더하면 옛 run 의 params 와 달라 「설정 변경」으로도 낡음 |
| 단독 재검사(`postcheck`) | `[measures].names` 를 **지금 판** 기준으로 | 옛 판 산출물에는 새 measure 가 없어 실패 |
| 하류 소비(prep 등) | types.toml `checks ∪ requires`(경계 검사) | **바뀌지 않음** — 판 13·14·15 는 types.toml 의 ingest 타입을 바꾸지 않으므로 옛 판 산출물도 입력으로 통과 |

→ **승인된 판 12 산출물은 지금도 하류 입력으로 유효합니다.** 깨진 것은 ① 「낡음」 표시(다시 돌리라는 안내) ② 단독 재검사 ③ 다시 돌릴 때의 재사용(4시간 재등록) 셋뿐. `outdated.toml`(제거·개명된 설정 키 안내)은 이 문제와 무관 — 판 13·14·15 는 키를 없애거나 바꾸지 않음.

### 20.2 선택지

| | 무엇 | 좋은 점 | 나쁜 점 |
|---|---|---|---|
| **(a)** 어댑터별 계약 판 | derivation_key·run_key 에 그 어댑터(또는 묶음)의 판만 | 새 어댑터가 다른 원천을 건드리지 않음 | **판만 나눠서는 안 풀림** — 소스 digest 가 src 전체라 함께 어댑터별로 쪼개야 함. 공용 모듈(등록·검사·렌더·장부)이 자주 바뀌어 「이 어댑터의 소스」를 경계 짓기 어렵고, 틀리면 바뀐 코드가 옛 산출물을 조용히 재사용(재현성 결함). spine run_key·도구 manifest·계약 시험이 모두 바뀜 — 가장 큼 |
| **(b)** 「출력을 바꾸지 않는 판 올림」 호환 | 판을 올릴 때 계약이 **더하기만**인지(기존 어댑터의 산출 파일 바이트 불변) 선언하고, 그렇다면 옛 판 산출물을 「호환」으로 봄 | 정체(derivation_key)는 그대로 엄격 — 재현성 규칙(D2-0031 ①)을 건드리지 않음. 바꿀 곳이 작음. 출력이 실제로 바뀌는 판(판 12 처럼)은 지금처럼 낡음 | 「더하기만」 선언이 틀리면 낡은 산출물을 호환으로 봄 → 회귀 시험(기존 fixture 산출 파일 바이트 대조)이 그 선언의 증거여야 함 |
| **(c)** 매번 재등록 | 지금 그대로 | 바꿀 것 없음 | 판마다 약 4시간 + 약 56GB(옛 판은 불변이라 남음), (나) 에서 두 번 더. 다시 만든 산출물은 바이트가 같아도 새 승인이 필요 |

### 20.3 정한 것 — (b), 두 단계(1단계 확정 D2-0271 · 2단계 보류)

**1단계(낡음·재검사만 — 재사용은 하지 않음)**
- tool.toml `[compat]` 한 표: `compatible_from = <N>`(이 판이 출력 규칙을 바꾸지 않은 가장 옛 판) — 판 13·14·15 처럼 **더하기만인 판에서만** contract-designer 가 적고, 출력을 바꾸는 판은 `compatible_from = <자기 판>`(호환 없음).
- **증거**: 그 판의 회귀 시험(판 13 B12·판 14·16 N9·판 15 C9)이 기존 어댑터 fixture 의 **산출 파일**(documents·records·index 샤드)이 옛 판과 바이트 같음을 보여야 `compatible_from` 을 낮게 적을 수 있음(resolved_config·manifest 의 판 번호 칸은 다름 — 대조 밖).
- **단독 재검사**: `[measures]` 이름마다 `since = <판>` — `artifact.measures_present` 는 **산출물 manifest 의 contract_version** 으로 그때의 이름 집합을 대조(옛 산출물에 새 measure 를 요구하지 않음). 나머지 검사도 산출물 판의 규칙으로(판 13·14·15 는 기존 어댑터 규칙을 바꾸지 않으므로 지금 코드가 그대로 맞음).
- **새 파라미터**: 더하기만인 판의 새 파라미터는 **기본값이면 params 해시에서 빠짐**(해시 = 기본값이 아닌 새 키만 더함) — 옛 run 과 params 가 같게.
- **spine 낡음 판정**: 옛 attempt 의 `contract_version ≥ 지금 판의 compatible_from` 이면 run_key 비교에서 `contract_version`·`tool_version`·`source_digest` 를 빼고 params·inputs·rights 만 봄 → 같으면 상태 「끝남(호환 — 계약 판 N 산출물)」, `pmodel next` 가 재실행을 권하지 않음. 승인 사건·별칭(`@approved`)은 그대로.

**2단계(재사용까지 — 보류, D2-0271)**
- ingest precheck `output.by_key` 가 같은 params·같은 원천 목록(inventory digest)·`compatible_from` 이상의 완성 산출물을 재사용. 1단계보다 위험(재사용은 「같은 코드로 만든 것」이라는 지금 뜻을 넓힘)이라 1단계를 한 판 이상 써 본 뒤.

**이유 한 줄**: 정체는 엄격하게 두고 「다시 돌릴 까닭이 없는 산출물」만 증거(바이트 회귀 시험)로 호환 처리해, 재현성 규칙을 바꾸지 않고 판마다 4시간 재등록을 없앰.

### 20.4 이미 승인된 판 12 산출물의 지위

- (b)·(c) 어느 쪽이든 **하류 입력으로 유효**(20.1). (b) 1단계가 들어가면 판 13 `[compat] compatible_from = 12` 로 적고 판 13 B12 가 증거 — 상태가 「끝남(호환)」으로 돌아옴. 단 판 13 구현 커밋이 기존 어댑터의 산출 바이트를 바꿨다면(회귀 시험 실패) 판 12 산출물은 호환이 아니고 (c) 로.
- 판 13 은 이미 구현돼 `[compat]` 없이 올라감 → 1단계 구현 커밋이 판 13 에 `compatible_from = 12` 를 소급해 적음(B12 를 그 커밋에서 돌림).

### 20.5 사람 결정(D2-0271 — Q2-135 닫힘)

- (b) 1단계 확정. 2단계(재사용)는 보류 — 1단계를 한 판 이상 써 본 뒤 다시 물음.
- 1단계 구현 전까지는 지금 동작((c)와 같음): 판 12 승인 산출물은 그대로 하류 입력으로 쓰고, 「낡음」 표시는 무시해도 됨.

### 20.6 구현 단위 — (가) 구현 회차에 포함

**ingest 몫**
- `checks.py` — `artifact.measures_present` 를 산출물 manifest 의 `contract_version` 기준 이름 집합으로 대조(단독 재검사·후검사 모두).
- `meaning.py`·`toolspec` — `[measures]` 의 `since` 를 읽어 판별 이름 집합을 만들고 사본 대조 시험이 `since` 까지 봄.
- `params.py` — 더하기만인 판의 새 파라미터는 기본값이면 `hashed()` 에서 뺌(어느 파라미터가 「새 것」인지 = 그 파라미터의 `since`).
- `tools/ingest/tool.toml`(contract-designer 문안 — 구현 커밋이 적용) — `[compat] compatible_from = 12`(판 13 소급), `[measures]` 이름마다 `since`(판 13 의 `ingest.json_repairs`·`ingest.qa_file_shapes` = 13, 나머지 = 그 이름이 처음 든 판 또는 일괄 12 이하 — 옛 판 산출물이 가진 키만 요구하면 됨).

**spine 몫**
- `spec.py` — tool.toml `[compat]` 읽기(`compatible_from` ≤ 자기 `contract_version` 정수, 그 밖 모양은 거부 — 없으면 지금 동작).
- `runner.py` — 낡음 판정의 호환 갈래: 옛 attempt 의 `contract_version ≥ compatible_from` 이면 run_key 비교에서 `contract_version`·`tool_version`·`source_digest` 를 빼고 params·inputs·rights 만; 같으면 상태 `done`, 이유 「끝남(호환 — 계약 판 {old} 산출물, 지금 판 {now} 와 같은 출력 규칙)」, 재실행 안내 없음.
- 문구 자리 — 지금 상태 이유 글(「끝남(도구 단독 실행 …)」 등)은 `runner.py` 안에 있음. 같은 자리에 두거나 cli_ko 로 옮길지는 spine 구현자가 정함(cli_ko 의 닫힌 표 시험이 있어 문구만 앞서 넣지 않음).

**시험(test-engineer)**
- ingest: 판 12 fixture 산출물이 판 13 단독 재검사 통과 · 새 파라미터 기본값 → 해시 불변, 비기본값 → 바뀜 · `since` 사본 대조.
- spine: 호환 판에서 상태 `done`·호환 이유·재실행 안내 없음 · `compatible_from` 이 자기 판보다 크면 로드 거부 · 출력을 바꾸는 판(호환 없음)은 지금처럼 낡음.
- 증거(음성 대조): `compatible_from` 을 낮게 적었는데 기존 어댑터의 산출 파일 바이트가 다른 변이 → 회귀 시험(B12·N9)이 실패.
- 다른 도구: `[compat]` 없으면 동작 불변.


---

## 21. 계약 판 15 — 선언한 기록 제외(법률 벤치 중복 문항, 사람 결정 D2-0273)·표본 시간 외삽의 고정비(문안 2026-10-30 — 구현 대기)

> 근거: 사람 결정 D2-0273(법률 벤치 형법 변호사시험 2019·2020 의 같은 문항 40 — 정답 엇갈림 33 은 두 해 모두 뺌, 정답 같은 7 은 이른 해 한 벌), 사람이 결함으로 확정한 표본 시간 외삽(작은 표본에서 약 8.5배 과대 ㉢ 조율자 — KoBBQ `rows:100` 환산 920초 대 `rows:2500` 환산 108초, 직접 확인 `work/ingest-ga/de/kobbq2500.log`), 문안 D2-0274(설계 범위 안). 같은 문항 40 의 실측 ㉢ 데이터 점검자 `work/ingest-ga/de/check_sample.out`(직접 확인).
> **판 번호**: 판 14 = (나) 묶음 A(구현 중). 이 절 = **판 15**, (나) 묶음 B 는 **판 16** 으로 미룸(§19.8). 판 15 는 **더하기만** — 제외 목록이 없는 run 의 산출 바이트는 바뀌지 않음(새 파라미터 기본값 = 빈 목록 → params 해시에서 빠짐 §20.3), 외삽은 표본 산출물의 measure 값만 바뀜(전체 실행은 `extrapolated_full = null`) → `[compat] compatible_from = 12` 그대로. **산출이 바뀌는 것은 `bench_kbl` 뿐**이고 그 까닭은 params(제외 목록)가 바뀐 것 — 판 규칙이 아니라 설정 변경이라 그 run 만 새 산출물.

### 21.1 기록 제외 — 선언 꼴

- **자리 = sources.toml 원천 행의 새 키 `record_exclusions`**(spine `SOURCE_PASSTHROUGH` 로 파라미터에 실림 — 원천 이름·문항 번호를 코드에 두지 않음). 별도 파일 대신 행 안에 둔 까닭: 목록이 params 로 정체(derivation_key)에 바로 들어가 해시 고정 장치(`{path, sha256}`)가 필요 없고, 원천의 권리·쓰임과 한자리.
- 꼴: `record_exclusions = [{ id = "<src_item_id>", reason = "<까닭>", decision = "D2-NNNN", pair = "<src_item_id>" }, …]`
  - **id 꼴 확정(2026-10-30)**: 기록 id(`qa:bench_kbl:…`)가 아니라 **`src_item_id`**(`<경로>:<파일 안 위치 1부터>` — 원천 `no` 열이 아님). 까닭: 원천 쪽 이름이라 기록 id 접두 규칙이 바뀌어도 목록이 깨지지 않고, 원천 행 안에서 원천 키를 다시 적지 않음.
  - **지은 목록**(구현 회차 데이터 몫, 2026-10-30): 40쌍 = 정답 다름 33(66 줄) + 같음 7(2020 쪽 7 줄) = 73 줄, 두 번 지어 같은 바이트 ㉢ 조율자. 사본 `work/ingest-ga/excl/record_exclusions.srcid.toml` sha256 `143896980a61ac5c7c666e84000e76cccb0fd79e78f5494c564aa4892b9281d4`(㉠ 2026-10-30 sha256sum; 73 줄·까닭 66/7·id 순 정렬도 ㉠). ~~정답 「정답없음」 기록(§18.3 표 — exclude 로 남는 것)은 목록 밖~~ — 정정(2026-10-30 표본 최종 점검 ㉢): 그 기록(`bar_exam/criminal/criminal2020.json:31`)은 정답 엇갈림 쌍이라 **목록 안**(qa 에 없음 — KBL qa 의 `answer_not_in_options` exclude 는 0). sources.toml `bench_kbl` 행에는 **주석 블록**으로 붙임 — spine 원천 키 목록에 키가 없어 지금 풀면 strict 로드가 거부(㉠) — 판 15 구현 커밋이 spine 키와 함께 풂.
  - `id` = 그 행의 기록 `src_item_id`(§18.3 ③ — 예 `bar_exam/criminal/criminal2020.json:7`), `pair` = 같은 문항의 다른 해 기록(검증용 — 아래 precheck), `decision` = 장부 번호 꼴(`^D2-\d{4}$` — 도구는 장부를 읽지 않음).
  - **까닭(닫힌 목록 두 값)**: `answer_conflict`(같은 문항인데 정답이 다름 — 두 기록 모두 목록에) · `duplicate_item`(같은 문항·같은 정답 — 늦은 쪽만 목록에, `pair` = 남는 이른 쪽).
- **목록을 짓는 일**(구현 회차의 데이터 몫 — 도구가 실행 때 판정하지 않음): 두 파일의 같은 위치 기록이 「W(질문)·W(보기 글) 위치별 같음」(W = §18.3 ⑩ 정규화)인 쌍 40 을 찾아, 정답 칸이 다르면 둘 다 `answer_conflict`, 같으면 늦은 해(파일 경로의 연도 — `criminal2020`)만 `duplicate_item`. **결정적**: 같은 입력이면 같은 목록(정렬 = `id` 코드포인트 순). 목록은 sources.toml 에 적어 사람이 볼 수 있게(73 줄 = 33 × 2 + 7) — 건수가 다르면(점검 ㉢ 40·33·7 과 다름) 적기 전에 멈추고 보고.

### 21.2 도구 동작

- **내지 않음**: 목록의 기록은 QA 기록도 지문 문서도 내지 않음(사람 결정 「반입 산출에서 제외」 — `exclude_reason` 으로 남기지 않음). 그래서 qa_jsonl `enums.exclude_reason`·types.toml 은 바꾸지 않음. raw_files(파일 행)는 그대로.
- **장부**: `ingest.ledger.records_excluded` 의 닫힌 키에 `declared` 를 더함(text·qa 산출물 = 그 수, raw = 0 — §12.5 보존식 그대로 닫힘).
- **새 measure** `ingest.records_declared_excluded`(both — raw 는 0 값 dict) = `{total, by_reason{answer_conflict, duplicate_item}, by_decision{<D2-NNNN>: n}, ids[]}`(ids = 목록 그대로 정렬 — 73 개라 measure 에 둠). null ⇔ `record_exclusions` 가 빔(null 규칙 ⑬).
- **precheck** `params.record_exclusions`(새 항목): ① 꼴(키 넷, 까닭 두 값, 결정 번호 꼴, `id` 겹침 없음, `id ≠ pair`) → 어기면 `param_invalid` ② 목록의 `id`·`pair` 가 모두 이 원천의 기록으로 있음 ③ 각 쌍의 W(질문)·W(보기) 가 같음 ④ `answer_conflict` 쌍은 정답이 다르고 두 쪽 모두 목록에, `duplicate_item` 은 정답이 같고 `pair` 는 목록에 없음 — ②~④ 를 어기면 **새 오류 `record_exclusion_unmatched`**(class `data`, exit 2, 회복: 「sources.toml 그 원천 행의 record_exclusions 가 지금 원천과 맞지 않습니다(메시지에 id·어긴 조건). 원천을 다시 반입했다면 목록을 다시 지어 고치고, 아니면 목록의 오타를 고칩니다. 다음: --precheck-only」). 표본 실행에서도 전수(문항 수천 — 비용 작음).
- **적용 범위**: 판 15 는 `bench_items` 만(그 밖 어댑터에 값이 있으면 `param_not_applicable`) — 다른 원천에 필요해지면 그 판에서 넓힘.
- **postcheck**: `ingest.qa_item_closure` 독립 사본이 같은 목록으로 다시 지어 대조, `ingest.ledger_closure` 에 `declared` 칸.

### 21.3 하류

- **pbench 평가용 목록**: 제외된 기록은 qa 산출물에 없으므로 단위가 되지 않음(§16.2 「입력 기록 전부」 — 확인). `id-registry-eval-v0` 는 새 KBL qa 산출물을 입력으로 다시 지음 — `registry.json.inputs` 의 content_id 가 바뀌어 고정 목록이 새 판(사람 승인 다시). `pbench.qa_units.by_source.bench_kbl.records` = 3,456 − 73 = 3,383(㉠ 산수 — 3,456 − 73. 「정답없음」 1 은 정답 엇갈림 쌍이라 73 안에 듦 — 그래서 KBL qa 의 exclude 기록은 0; 2026-10-30 정정).
- **보고(eval·report 계약 안건)**: 공개 점수와 비교할 때 KBL 형법 변호사시험 2019·2020 의 문항 수가 다름(뺀 73 과 까닭)을 보고서에 밝힘 — measure `ingest.records_declared_excluded` 가 재료.
- **겹침 검사(§19.5)**: 제외 기록은 평가 문항이 아니므로 대조 목록에도 없음(평가에 쓰지 않는 글이라 학습 쪽에 있어도 평가 오염이 아님).

### 21.4 표본 시간 외삽 — 고정비를 배율 밖으로(§12.4 의 「시간」 줄을 바꿈)

- **결함**: `wall_seconds = fixed_seconds + (단계 시간 − fixed_seconds) × multiplier` 에서 `fixed_seconds` 가 언어 색인 짓기뿐이라 프로세스·워커 풀 기동, 청크 계획, 첫 청크까지의 시간이 배율에 곱해짐 → 작은 표본일수록 과대.
- **고침(판 15)**: 단계마다 두 시각을 잼 — `t0` = 단계 시작(지금 자리), `t1` = **첫 레코드를 처리하기 시작한 가장 이른 시각**(워커가 있으면 워커들이 첫 레코드를 집어 든 시각의 최솟값 — `time.monotonic()`, 리눅스에서 프로세스 사이 비교 가능한 같은 시계; 워커가 그 시각을 청크 영수증과 함께 돌려줌). `fixed_seconds = (t1 − t0)`(언어 색인은 그 안에 듦 — 따로 더하지 않음). `wall_seconds = fixed_seconds + (단계 시간 − fixed_seconds) × multiplier` 식은 그대로. 레코드가 0 인 단계는 `fixed_seconds = 단계 시간`(곱할 몫 없음).
- **파일을 통째로 파싱하는 형식(JSON 배열·컨테이너 — `json_records`·`bench_items` 의 json)의 배율(판 15, D2-0275)**: `rows_per_file` 이 있어도 파싱은 파일 전체라 읽기 몫은 **바이트**에, 문서 짓기 몫만 **행**에 비례 — 그래서 변동 몫을 둘로 잼: `parse_seconds`(고른 파일 파싱 — `× 1/byte_ratio`)·`build_seconds`(읽은 행의 문서·기록 짓기 — `× (1/byte_ratio) × (고른 파일의 레코드 수 / 읽은 행 수)`; 고른 파일의 레코드 수는 이미 파싱해 앎). `wall_seconds = fixed_seconds + parse_seconds × (1/byte_ratio) + build_seconds × (1/byte_ratio) × q_rows`, `basis = "bytes_parse_rows_build"`(`multiplier` 칸 = 짓기 몫 배율). 지금의 행 수 일괄 환산(구매도서 표본 35초 → 전체 약 85시간 ㉢ 구현자)을 고침. parquet·jsonl(흘려 읽기)은 지금 식 그대로.
- measure 키는 바뀌지 않음(`{basis, multiplier, fixed_seconds, wall_seconds}` — `fixed_seconds` 의 뜻만 넓어짐; `[measures]` 주석·meaning 사본 한 줄). 끝 화면·상태 파일(`run_estimate`)은 그대로 그 값을 씀.
- **읽기 몫도 바이트로(2026-10-30 확정 D2-0276 — 구현 시도 (a) 채택)**: parquet·jsonl 도 변동 몫을 **읽기**(`× 1/byte_ratio_read` — 읽은 행 그룹·줄의 바이트 / 고른 파일 전체 바이트, 그리고 파일 비)와 **짓기**(`× 행 비`)로 가름 — JSON 통째 파싱(위 줄)과 같은 두 몫 식을 모든 형식에. 까닭: 행 그룹 하나가 큰 parquet(KoBBQ — 행 그룹 하나에 76,568 행 ㉢)는 `rows:100` 이어도 행 그룹 전체를 읽어 읽기 시간이 행이 아니라 바이트에 비례 — 그 몫에 행 배율을 곱하면 6.6배 과대(rows:100 273.5초 대 전체 40.0초 ㉢ 구현 보고). 판 11 의 행 길이 보정 `q` 식은 이 두 몫 식으로 대체(판 11 q 식 시험은 새 식으로 갱신 — 구현 몫).
- **합격 기준(다시 정함 — D2-0276, 판 11 의 「작은 원천 넷 ±30%」·위 판 15 문안의 「두 표본 크기 ±30%」를 대체)**: **전체 실측이 있는 원천**(일반 분야 13원천 — 판 12 전체 실행 시간 `work/ingest-r5/*.time`, 평가 9행 — 판 13 전체 실행)마다 **README 권장 표본으로 판 15 코드가 낸 환산이 전체 실측의 ±30% 안**. 작은 표본에서 정확히 맞추는 것은 원리상 안 됨(고정 몫·행 그룹 단위 읽기·캐시) — 그래서 기준은 「권장 표본에서」이고, 권장 표본에서 어긋나는 원천은 **식을 고치지 않고 README 권장 표본을 키움**(운영 표의 일). 전체 실행이 1분 안인 원천은 기준에서 뺌(예상이 쓸모없는 크기 — 아래 표시로 충분).
- **믿기 어려운 예상의 표시(하한 규칙 — 설계 범위 값)**: 표본의 **읽은 레코드 < 1,000** 이거나 **변동 몫(단계 시간 − 고정 몫) < 1초**이면 끝 화면에 한 줄 — cli_ko `[screen.run]` 새 키 `sample_estimate_unreliable = "      (이 예상은 표본이 작아 믿기 어렵습니다 — 읽은 행 {read}개·변하는 몫 {var}초. 원천별 권장 표본은 README 표)"`(구현자가 코드와 같은 커밋에 넣음 — 문구 표 시험이 키와 쓰는 코드를 함께 봄). 상태 파일 `run_estimate` 에 `reliable: true|false` 칸. 예상 값은 그대로 보임(숨기지 않음).
- **두 번째 수정 회차의 마지막 결정**: 이 식으로도 13원천 권장 표본 기준을 못 맞추면 식을 더 고치지 않고 그 원천의 권장 표본을 키우고, 그래도 안 되면 그 원천의 끝 화면 예상을 「믿기 어려움」으로 고정 표시(README 에 까닭) — 사람에게 다시 올리지 않음.

### 21.5 선언 변경 — 파일별

| 파일 | 언제 | 무엇 |
|---|---|---|
| `recipes/police/sources.toml` `bench_kbl` | **목록을 지은 뒤**(구현 회차의 데이터 몫 — 21.1) | `record_exclusions` 73 줄. 지금은 주석 한 줄(자리 표시) |
| spine `pmodel_core/config.py` | 판 15 구현 커밋 | `SOURCE_PASSTHROUGH`·`SOURCE_ENTRY_KEYS` 에 `record_exclusions`, `_check_source_entry` 꼴 검사(목록·키 넷) |
| `tools/ingest/tool.toml` | 판 15 구현 커밋(판 14 커밋 뒤) | `contract_version` 15, `[compat]` 12 그대로, `[parameters]` `record_exclusions`(adapters = bench_items, 기본 빈 목록 — 해시 제외), precheck `params.record_exclusions`, 오류 `record_exclusion_unmatched`, measure `ingest.records_declared_excluded`(since 15)·null 규칙 ⑬, `extrapolated_full` 주석 |
| `tools/ingest/src/**` | 같음 | `adapters/benchitems.py`(목록 적용), `checks.py`(precheck ②~④·postcheck), `register.py`·`hfflow.py`(t1 측정·영수증), `params.py`, `errors.py`·`meaning.py` 사본 |
| `docs/tools/pbench.md` | 지금 | 영향 없음 확인 한 줄(§16.2 — 이 절 21.3 이 정본) |

### 21.6 시험 기준(test-engineer)

| # | 종류 | 무엇 |
|---|---|---|
| C1 | 단위 | 목록의 기록 → qa·지문 문서 없음, 장부 `declared`, measure 셈·ids 정렬 |
| C2 | 음성 | 목록 id 가 원천에 없음 → `record_exclusion_unmatched`; 쌍의 질문이 다름 → 같은 오류; `answer_conflict` 인데 한쪽만 목록 → 같은 오류; 까닭 셋째 값·결정 번호 꼴 틀림 → `param_invalid` |
| C3 | 단위 | 다른 어댑터에 값 → `param_not_applicable` |
| C4 | 회귀 | 목록 없는 run(평가 8행·13원천 fixture)의 산출 바이트·params 해시가 판 14 와 같음(새 파라미터 기본값 해시 제외) |
| C5 | 결정성 | 목록 짓기 스크립트를 두 번 → 같은 목록, 건수 40·33·7(실데이터 기계) |
| C6 | 단위 | 외삽: 고정 몫 10초·레코드당 0.01초 합성 → 표본 100·2,500 환산이 같음(±1%), 옛 식(고정비 곱함)은 음성 대조로 과대 |
| C7 | 단위 | 레코드 0 단계 → `fixed_seconds` = 단계 시간, 배율 몫 0 |
| C8 | 실데이터 | 전체 실측이 있는 원천(13원천·평가 9행 중 전체 1분 넘는 것)의 README 권장 표본 환산이 실측 ±30% · KoBBQ `rows:100` 은 「믿기 어려움」 줄이 나옴(읽은 행 < 1,000) · 두 몫 식이 parquet 행 그룹 하나 원천에서 읽기 몫을 바이트로(합성 — 행 배율로 곱하지 않음) |
| C10 | 단위 | 하한 규칙: 읽은 행 999·1,000, 변동 몫 0.99·1.0초 경계 · `run_estimate.reliable` · cli_ko 키와 쓰는 코드 짝 |
| C9 | 호환 | 판 12·13·14 산출물이 판 15 단독 재검사 통과(`since`), spine 상태 「끝남(호환)」 |

### 21.7 구현 메모 — 판 15(tool-builder, 2026-10-30)

- **기록 제외**: 적용은 `hfflow.process_hf_chunk` 의 bench_items 갈래(text·qa 단계 모두 `item.rec.metadata.src_item_id` 가 목록이면 기록·지문 문서를 안 내고 영수증 `declared_ids` 에), 독립 재집계는 `benchchecks.scan(..., declared=)`. precheck 는 `checks.record_exclusion_problems` — 목록에 적힌 파일만 독립 사본(`BC.load`·`BC.expect`)으로 전수 읽음(질문·보기 글 W 정규화 위치별 같음, 정답 칸 = 정답 자리 `choice_index`, answer_conflict 쌍은 서로 pair 로 목록에, duplicate_item 의 pair 는 목록 밖). measure `records_declared_excluded` 의 text·qa 값은 **실제로 뺀 것**(표본이면 읽은 행 안 — 전체 실행이면 목록 전부), raw 는 0 값 dict, 목록이 비면 셋 다 null. 장부 `declared` 는 text·qa = 그 수·raw 0.
- **외삽 고정비(§21.4)**: `t1` 을 **첫 레코드 처리 시작이 아니라 첫 청크 처리 시작**(워커 `TimedFn` 이 영수증 `t_first` 에 `time.monotonic()`)으로 쟀다 — 큰 단일 행 그룹 parquet(KoBBQ 76,568행)·통째 파싱 JSON 은 청크 시작~첫 레코드가 「파일 읽기」인데 이 몫은 행이 아니라 파일 바이트에 비례하고, 첫 레코드 기준으로 재면 가장 빠른 워커의 값만 고정비가 되고 나머지 워커의 읽기는 변동 몫(행 비 배율)에 들어가 크게 과대(㉠ KoBBQ 실측). 그래서 **읽기 몫 `parse_s` = 청크 시작~첫 레코드 처리를 마친 시각**을 모든 형식에서 영수증에 적고, 행 단위 표본(`rows_per_file`)이면 basis `bytes_parse_rows_build`(키 `parse_seconds`·`build_seconds` 추가, 배율은 §21.4 식 그대로 — 파싱 몫 × 1/byte_ratio, 짓기 몫 × 1/byte_ratio × 고른 파일 레코드 수/읽은 행 수). parse·build 가름은 청크 CPU 시간 비(`Σparse_s/Σchunk_s`)를 단계 변동 몫(벽시계)에 곱한 것. 계약 문안과 다른 점: ① 고정비의 t1 = 첫 청크 시작(첫 레코드 아님) ② 가름을 JSON 에만이 아니라 parquet·jsonl 에도(읽기 몫이 있으면) — 행 단위 표본이 아니면 옛 식.
- **끝 화면 `run_estimate`**: 후검사 시간은 원천을 다시 통째로 읽으므로 basis `bytes_parse_rows_build` 에서는 짓기 몫 배율이 아니라 1/byte_ratio 를 곱함(구매도서 표본 「약 75시간」→「약 2.3시간」).
- **합격 기준 실측(C8, ㉠ 이 기계 2026-10-30)**: KoBBQ 한 실행(raw+text+qa)의 단계 환산 합 `rows:100` 45.6초 대 `rows:2500` 27.3초(비 1.67 — ±30% 밖; 옛 식은 288초 대 41초, 비 7), 전체 실행 실측 단계 시간 합 40.0초 대비 +14%·−31%. 원인: 변동 몫이 0.05~0.1초라 표본 하나에 든 약 0.03초의 상수(청크 끝 정리·병합)가 ×394 로 증폭 — 작은 표본에서 풀 수 없는 노이즈. 단계 끝 꼬리를 고정비로 넣어 보았으나 꼬리가 행 수에 비례해(병합·쓰기) 반대로 틀어져 뺌.

**D2-0276 반영(tool-builder, 2026-10-30)**: ① 읽기·짓기 가름을 모든 형식에 — 읽기 몫 비 = 청크 시작~첫 레코드 처리 시작(`parse_s`)/청크 시간의 합 비, 읽기 배율 = `1/byte_ratio` × (고른 파일 전체 바이트 / 읽은 행 그룹·줄 바이트 — `ingest.sample.row_bytes_*` 는 이제 **읽은 행 그룹 통째**의 바이트로 안분하지 않음), 짓기 배율 = `1/byte_ratio` × 고른 파일 레코드 수 / 읽은 행 수. 판 11 의 q(행 바이트) 식·basis `bytes_rowbytes_linear`·`bytes_records_linear` 은 새 산출물에서 나오지 않음(옛 산출물 검사용으로만 목록에). ② 믿기 어려움 표시: `cli.estimate_basis`·`RELIABLE_MIN_*`, 상태 파일 `run_estimate.reliable`, cli_ko `sample_estimate_unreliable`(shim 사본 `SCREEN_RUN` 과 같은 글자). ③ `register_files` 는 표본 전용 잠금 밖(`LOCKED_ADAPTERS` 에서 뺌). ④ D2-0275 ㉯ 파일 단위 실패의 셈 단위: 읽지 못함 = 1, 121 증강 번호 어긋남 = 읽은 레코드 수 전부(`info.err_records`, 독립 셈 `jsonchecks.file_parse_errors`).

---

## 22. P1 마무리 묶음 코드 회차 — ingest 계약 판 17 · spine 몫 · 설정 분리(2026-10-31 — 구현됨, §22.11)

> 근거: 사람 결정 D2-0281(에이전트 없이 재수행)·D2-0282(상시 원칙 다섯)·D2-0283(설정 분리를 빈틈 수정과 한 회차로)·D2-0284(「추천대로」 — 겹침 하한·해설 경로·순서), 문안 D2-0285(설계 범위 안). spine 쪽 문안의 정본은 `docs/tools/spine.md` §5.20 — 이 절은 ingest 몫과 두 도구에 걸친 규칙.
> **불변 조건**: 이 회차는 **이미 있는 전체 산출물의 바이트·정체를 바꾸지 않음**(일반 분야 13원천·AI Hub 표본·평가 9행·법령·판례·행정규칙·KCI·경찰 PDF·pdf2md·hwp2md·pbench 세로 한 줄). 바뀌는 출력은 전체 산출물이 아직 없는 어댑터의 표본뿐(아래 22.6).

### 22.1 설정 분리(D2-0283·D2-0282 ⑤) — 키 경로는 그대로, 파일만 나눔

- **정체에 들어가는 것은 값뿐**(㉠ 2026-10-31 코드): ingest `resolved_config` 본문(`register.py` `resolved_body`) = params **값**, spine run_key(`recipe.py`) = params **값**; 키 경로·설정이 온 층(origin)·레시피 경로는 `logs/run_context.json`(content_id 밖)과 spine `RunPlan.origin`(키 밖)에만. 승인 대조(§16.2 ⓒⓓ)도 값만. → **값이 같으면 파일을 옮겨도 정체 불변.**
- **파일 표(확정)** — 나누는 일은 구현 커밋(로더와 같은 커밋):

| 파일 | 최상위 절(잎 키 수 ㉠ 2026-10-31) |
|---|---|
| `recipes/police/config.yaml`(공통) | `schema_version` · `project`(5) · `compute`(16) · `people`(6) · `schedule`(1) · `fixed`(6) · `sources.use`(켜기 키 — 모든 단계의 `enabled_by`) · `base_model`(107 — 여러 단계) |
| `recipes/police/config/ingest.yaml` | `sources` 의 `use` 밖(`languages_allowed`·`full_run_approval`·`kci_train`) · `screening`(11) · `qa`(25 — 수집·혼합이 함께 읽음, 첫 소비자 기준) |
| `config/convert.yaml` | `convert`(28 — 잎 `amend_tags` 만 빼고, 아래 예외) |
| `config/holdout.yaml` | `holdout`(21) · `bench`(12) |
| `config/clean.yaml` | `clean`(11) |
| `config/mix.yaml` | `replay`(13) |
| `config/cpt.yaml` · `config/synth.yaml` · `config/sft.yaml` · `config/rl.yaml` | `cpt`(37) · `synth`(42) · `sft`(16) · `rl`(10) |
| `config/eval.yaml` | `eval`(6) · `baseline`(7) · `safety`(9) |
| `config/decision.yaml` | `stop_rule`(25) · `experiments`(48) |
| `config/serve.yaml` | `serve`(7) |

- **알려진 한계 둘(감사 RP47·RP56)**: ① **같은 파일 안**의 같은 키(YAML 매핑 키 중복)는 세 로더(spine·shim·대조 스크립트) 모두 잡지 못함 — YAML 판독기가 뒤 값으로 덮음(2026-10-31 `compute.jobs_memory_floor_gb` 가 config.yaml 에 두 번 — 하나 지움). 파일 사이 중복만 `config_duplicate_key` ② ingest shim 은 그 오류를 `param_invalid` 안에(메시지에 `config_duplicate_key`) 내고, origin 층 이름은 manifest 규칙의 고정 집합이라 `config` 하나(파일 이름은 안내문에만 — §22.11).
- **잎 단위 예외(2026-11-01 — 고정 시험 FX1·FX5)**: 수집(register) run 이 읽는 `convert.amend_tags`(법령·행정규칙)·`replay.augmentation_types_allowed`(121 말뭉치) 두 잎은 **키 경로 그대로 `config/ingest.yaml` 에** — 앞 단계가 뒤 단계 소유 파일을 읽으면 뒤 단계 설정이 앞 단계 실행 열쇠에 드는 되먹임(설계 §2.3 ⑩). 값·키 경로가 같아 실행 열쇠 불변. 매핑이 두 파일에 걸치는 것은 잎이 겹치지 않을 때만(로더 규칙 그대로) — 지금 `sources`·`convert`·`replay` 셋.
- **로더 규칙(spine·ingest shim 같은 규칙 — 둘 다 같은 시험)**: `config.yaml` ⊕ `config/*.yaml`(이름 순)을 깊이 합침 → `config.local.yaml` 이 덮음. **같은 키 경로(잎, 또는 잎을 가진 매핑과 그 잎)가 두 파일에서 정의되면 거부**(`config_duplicate_key` — 메시지에 두 파일·키). 매핑이 두 파일에 걸칠 수 있는 것은 키 집합이 겹치지 않을 때뿐(지금은 `sources` 하나 — `use` 만 공통). `config.local.yaml` 의 키 ⊆ 합친 키(지금 규칙). origin 은 `config:<파일 이름>` 꼴로 logs 에만. `config/` 밖의 다른 yaml 은 읽지 않음.
- **이행**: 키 경로가 그대로라 `outdated.toml` 개명 규칙·옛 위치 읽기 호환 기간이 **필요 없음**. recipe.yaml `params_from_config` 문자열·config.local.yaml 그대로.
- **장부**: 옛 원칙 D2-0049(설정값은 한 파일에)는 D2-0282 ⑤ 로 대체 — 「값은 한 곳」의 뜻은 「같은 키는 한 파일에만」(로더가 거부로 지킴)으로 남음.

### 22.2 ingest 가 spine 실행 규약을 받음(판 17)

- tool.toml `[run].protocol = 1`. 명령 줄 `python -m pmodel_ingest register --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--corpus-dir <dir>] [--precheck-only]`(spine.md §5.4 규약) — ingest 의 `--params` 해석기가 이미 꾸러미 꼴을 읽음. status 파일(`<run_dir>/status.json`·`status.sample.json`)은 지금 자리·키에 규약 키(`state`·`error_type`·`exit_code`·역할별 경로·`cached`·`seconds`·`failures`)를 맞춤.
- **shim 은 남김**(`--recipe … --source …`): 같은 params·같은 코드면 spine 실행과 **같은 derivation_key·content_id**(시험 RP1). shim 은 spine 실행 기록(attempt)을 남기지 않음 — 운영 문서는 `pmodel run register` 를 정본 명령으로.
- **이미 있는 shim 산출물의 지위(정함)**: 그 run 에는 attempt 가 없으므로 spine 상태는 지금처럼 「끝남(도구 단독 실행)」이고 **낡음이 아님**(D2-0271 호환 판정은 attempt 가 있는 run 에만 걸림). 승인 별칭(`@approved`)은 그대로 하류 입력. **`pmodel run register` 는 「끝남」(단독·호환 포함) run 을 다시 띄우지 않음**(spine.md §5.20 ② — 다시 띄우면 소스 지문이 바뀐 도구가 키를 못 맞춰 수 시간 재등록). by-key 재사용(D2-0271 2단계)은 여전히 보류.

### 22.3 같은 표본 재실행의 옛 지문 결함(handoff H10) — (ii) 를 택함

- **결함**: 같은 내용 표본을 다시 돌리면 `manifest.ArtifactWriter.commit` 이 이미 있는 산출물로 수렴(`_settle_existing` — 멱등)해 manifest 의 `derivation_key`(옛 소스 지문)가 남고, 승인 대조 ⓓ(지금 도구로 다시 계산한 키 = manifest 의 키)가 거부.
- **고침 = (ii) 승인 대조 ⓓ 를 by-key 기록으로 확인**: ingest 가 run 디렉터리에 **덧붙이기 전용 `by_key.jsonl`**(`{derivation_key, role, content_id, sample, ts}` — 산출물을 새로 쓰든 이미 있는 것으로 수렴하든 commit 뒤 한 줄)을 남기고, ⓓ 는 「다시 계산한 키 → 그 표본의 content_id」 줄이 있으면 통과(없으면 지금처럼 manifest 의 키와 대조). 산출물 디렉터리·manifest 는 그대로 불변.
- **(i)(수렴 때 키 기록)을 버린 까닭**: manifest 는 불변이라 기록할 자리가 manifest 밖이어야 하고, 그 쓰기를 `manifest.py` 에 넣으면 모든 도구의 `_vendor/manifest.py` 사본이 바뀌어 **모든 도구의 소스 지문이 바뀜**(세로 한 줄 산출물 전부 낡음). (ii) 는 ingest 코드만 바뀜. pdf2md·hwp2md 의 같은 승인 장치는 같은 결함이 드러나면 같은 방식으로(이번 범위 밖 — 기록만).
- 고친 뒤에도 소스 지문은 바뀌므로 **아직 전체 실행을 안 한 잠금 원천은 표본을 새 코드로 한 번 다시 돌려 승인**(D2-0283 「승인 재취득 한 번」).

### 22.4 작은 결함 넷(판 17)

> **2026-10-31 감사 RP46 뒤 고침(D2-0285 ⑤)**: 출력이 바뀌는 ①②③ 은 대상 원천(기술 멀티세션 qa·금융·법률 독해 qa·121 말뭉치 text)에 **전체 산출물이 이미 있어**(㉡ 감사자) 지금 켜면 그 run 이 낡음 → **새 파라미터 셋, 기본 꺼짐**(기본값 = 지금 동작이라 params 해시에서 빠짐 — §20.3, 기존 전체 산출물 바이트·키 불변). **켜면 그 원천을 다시 등록·다시 승인해야 함** — 켤지는 사람 확인(open.md Q2-137).

| # | 결함 | 정함 |
|---|---|---|
| ① | 기술 멀티세션: 빈 발화 하나 때문에 세션 5개가 통째로 형식 오류 ㉢ 시험 | **새 파라미터 `empty_message`(기본 null = 지금 동작 — 세션 통째 형식 오류)**, `drop` 이면 빈 발화만 건너뜀 — 그 메시지를 싣지 않고(`pos` 는 실린 메시지로 0 부터 다시, 원천 차례는 `turn` 에 그대로) 기록에 새 표식 `empty_message_dropped`(types.toml `qa_jsonl` 표식 — 표시만). 셈은 `qa_flag_counts`. 사용자·도우미 발화가 하나도 안 남으면 지금처럼 형식 오류 |
| ② | 금융·법률 독해의 중복 1건이 어느 칸에 세이는지 없음 | **새 파라미터 `drop_duplicate_records`(기본 null = 지금 동작)**, `true` 면 같은 원천 문항 id·같은 내용의 두 번째부터 기록을 내지 않고 장부 칸 `records_excluded.duplicate_record`(판 14 칸)에 셈 |
| ③ | 위키문헌 판결 제목 거름 기준선 5,521(§11.6) 대 정규식 6,234 ㉢(차 713 = `WL09-00-05.json` 한 파일) | **정규식이 정본·기준선을 6,234 로 정정**(원천 필드 판정 — 기준선은 그때의 측정). **새 파라미터 `title_case_scope`(기본 null = 지금 동작 — 헌재 결정도 거름), `court_only` 이면 헌법재판소 결정(제목 사건부호가 「헌」 으로 시작 — 헌가·헌나·헌다·헌라·헌마·헌바·헌사·헌아)은 거름에서 뺌(문서로 냄)**: 거름의 까닭은 판례 원천(precedent)과의 중복(5,521 중 5,508 이 판례 정본과 일치 ㉡ §11.6)인데, 판례 원천은 법원 판결이라 헌재 결정이 중복이 아님. 새 기준선 = 6,234 − 헌재 결정 수(구현 회차가 데이터로 셈 — data-engineer 가 판례 원천에 헌재 결정이 없음을 함께 확인, 있으면 이 줄을 되돌림) | **헌재 조건 확인(판례 원천에 헌재 결정이 없는지)은 아직 안 함** — 켜기 전에 확인.
| ④ | 작은 원천의 메모리 사용 | **설계 변경 없음** — 출력 바이트가 같은 범위에서만 구현이 줄여도 됨(회귀 시험 B12·N9 가 증거). 계약 수치(메모리 예상)는 판 12 에서 이미 뺌 |

### 22.5 겹침 대조의 길이 하한(D2-0284 ①)과 정본 자리

- §19.5 의 「적중 시」 ① 을 고침: 최종 보존 후보 원천 문항이 적중해도 **겹친 부분의 가장 긴 연속 글자가 하한 미만이면 멈추지 않음**(질문 틀 거짓 양성 — 보고에는 셈). 하한 = config **`holdout.eval_overlap_min_chars`(값 45 — 사람 결정 D2-0284 ①, 2026-10-31 이 회차가 키를 더함)** — 설정 분리 뒤 `config/holdout.yaml`.
- **정본 자리**: 이번 회차는 `scripts/ops/eval_overlap/`(운영 스크립트 — 운영 문서가 부르는 명령, 순수 로직·결정적, 작업 디렉터리는 데이터 밖)로 **이식**: 대상 `work/ingest-n/de3/s13_overlap_rule.py`·`o_full.py`(+ §19.5 의 규칙 — 승인된 목록·그 qa 만 읽음, 문항 글 출력 없음, 표집 창 4 미만은 짧은 줄기 방식). 설정 하한을 config 에서 읽음. **도구로 올리는 일**(pbench 의 `contam_report` 명령 — types.toml 자리 있음)은 정제 단계 계약과 같이(Q2-132 ①) — 이 회차 밖.

### 22.6 판례 분석 원천(115)의 해설 경로(D2-0284 ②, Q2-136 닫음) — **수집 산출물은 바꾸지 않음**

- **낡음 판정(㉠ 계약 읽음)**: 해설 `commentary` 는 이미 115 QA 기록의 `metadata.src` 에 있고(§4.6 `p115` 표 — `other_qa` 하위), 쟁점 근거 요약 `summ_contxt`·`summ_pass` 는 쟁점 QA 기록의 `evidence` 에 있음. 해설을 ingest text 의 새 문서로 내면 **115 산출 바이트가 바뀌어 판 올림·호환 불가(그 run 낡음, 재등록·재승인)** → **바꾸지 않음**.
- **대안(정함)**: ① 해설을 학습 글로 쓰는 일은 **정제 단계(prep)** 가 115 `qa_jsonl` 의 `metadata.src.commentary` 를 읽어 학습 문서로 냄(prep 계약 안건 — 원천 이름은 prep 의 원천별 규칙 표에서, 수집 산출물 불변) ② 쟁점 근거 요약을 학습 분량 합산에서 빼는 일은 **혼합 단계(mix)·파생(derive)** 의 예산 규칙(QA 를 CPT 글로 펼 때 evidence 를 분량에 세지 않음) — 두 계약의 안건으로 적음. ingest 판 17 은 이 둘에 손대지 않음.

### 22.7 판 번호·호환

- ingest **판 17**(22.2 실행 규약·22.3 by-key 기록·22.4 ①②③). **`[compat] compatible_from = 12` 유지 근거(감사 RP46 뒤 고침)**: 판 17 은 더하기만 — 출력이 바뀔 수 있는 결함 셋은 기본 꺼진 새 파라미터라(22.4) 기본값에서 모든 어댑터의 산출 바이트가 판 16 과 같음(회귀 시험). ~~「출력이 바뀌는 셋에 전체 산출물이 없음」~~ 전제는 틀렸음(그 셋에 전체 산출물 있음 ㉡ 감사자). 판 12 산출물(13원천)·평가 9행 전체 산출물의 바이트 불변을 회귀 시험이 증명.
- spine: 계약 판 숫자가 없음(규칙 판 `RUN_RULES_VERSION`·manifest 규칙 판 **불변** — 키 구성요소를 바꾸지 않음).
- types.toml: `qa_jsonl.enums.triage_flags` += `empty_message_dropped`(이 회차가 더함 — ingest 표식 사본은 구현 몫).

### 22.8 도구 문서 입출력 양식 절(D2-0282 ③)

- 다섯 문서(ingest·pdf2md·hwp2md·pbench·spine)에 **「입력·출력 양식」 절 하나**: ① 산출물 디렉터리 그림(파일·샤드) ② 산출물 종류마다 **예시 레코드 한 줄**(golden fixture 에서 — 실제 원천 글 대신 fixture 글, 봉인·평가 원천 글 금지) ③ **검사 명령**(`uv run --offline python -m pmodel_<도구> postcheck <산출물 디렉터리>` · `pmodel show <산출물>`) ④ 그 도구의 표본 꼴 표 위치. 지금 상태 ㉠ 2026-10-31: 다섯 문서 모두 JSON 예시 0, 단독 검사 명령 ingest 3·hwp2md 1·pdf2md 0·pbench 0, spine README 없음.

### 22.9 구현 단위 — 파일이 겹치지 않게

| 담당 | 파일 | 할 일 |
|---|---|---|
| **spine-builder** | `packages/pmodel-core/src/pmodel_core/{recipe.py,config.py,runner.py,cli.py,executor.py}`, `spec/cli_ko.toml`, `recipes/police/config.yaml` → `config/*.yaml` 나누기, `docs/tools/spine.md` 양식 절 | 로더(22.1)·나누기, 「끝남」 run 을 다시 띄우지 않음, `--jobs N`·메모리 하한 대기, `pmodel show --approval-lines`(spine.md §5.20), 문구 |
| **tool-builder(ingest)** | `tools/ingest/**`(src·tool.toml·tests·README), `scripts/ops/eval_overlap/**`, `docs/tools/{ingest,pdf2md,hwp2md,pbench}.md` 의 양식 절(예시는 각 도구 fixture 에서) | 22.2·22.3·22.4·22.5, shim 의 설정 로더(spine 과 같은 규칙 — **spine 의 나누기와 같은 커밋**: 나눈 뒤 shim 이 옛 단일 파일만 읽으면 절이 비어 실패) |
| **test-engineer** | `packages/pmodel-testing/**`·각 도구 tests 의 새 시험 | 22.10 |

- 순서: spine·ingest 를 한 커밋(설정 나누기·shim 로더)으로 → 시험 → 판 17 표본(새 코드로 한 번) → 사람 승인 한 번(D2-0283).

### 22.10 시험 기준

| # | 무엇 |
|---|---|
| CF1 | **나누기 전후 모든 run(전 단계 82, 그중 등록 56)의 `plan_stage` params·run_key·base_key 가 바이트 같음**(정적 — 실행 없음) |
| CF2 | 같은 키가 두 파일에 → `config_duplicate_key`, `sources` 처럼 키 집합이 겹치지 않는 매핑은 통과 |
| CF3 | config.local 키 ⊆ 합친 키(나눈 파일의 키도), 없는 키 거부 |
| CF4 | ingest shim 과 spine 이 모든 register run 에 같은 params 를 냄 |
| CF5 | origin 은 logs 에만(`resolved_config.yaml` 바이트에 파일 이름 없음) |
| RP1 | 같은 params 로 shim 실행과 `pmodel run register` 실행이 같은 content_id·derivation_key(합성 원천 둘) |
| RP2 | attempt 없는 shim 산출물 run = 「끝남(단독)」, `pmodel run register` 가 그 run 을 띄우지 않음(음성: 띄우면 실패) |
| RP3 | status 파일 규약 키, 끝 코드 0·1·2, `--precheck-only` |
| BK1 | 같은 내용 표본을 코드만 바꿔 다시 → `by_key.jsonl` 에 새 키 줄, 승인 ⓓ 통과 · 기록 없음·다른 content_id 줄 → 거부 |
| BK2 | manifest·산출물 디렉터리 바이트 불변, `_vendor/manifest.py` 사본 불변(모든 도구) |
| AL1 | `pmodel show --approval-lines register` 가 승인 대기 run 마다 `<설정 키>: D2-____@<표본 raw id 12자>` 줄만(파일을 쓰지 않음), 표본 없는 run 은 「표본 없음」 |
| JB1 | `--jobs 2` 에서 동시 2 run, 메모리 하한 아래면 다음 run 이 기다림(가짜 메모리 값); 하나 실패하면 이미 뜬 run 은 끝까지·새 run 없음 · 순차(`--jobs 1`)는 실패해도 남은 run 을 띄움(지금 동작 — spine.md §5.20 ④, 맞출지는 다음 spine 회차) |
| SD1 | `empty_message = drop`: 빈 발화 하나 세션 → 기록 나옴·표식·pos 연속, 발화가 모두 빈 세션 → 형식 오류 · 기본(null): 지금 동작(세션 형식 오류)·params 해시 불변 |
| SD2 | `drop_duplicate_records = true`: 151 중복 → `duplicate_record` 1 · 기본: 지금 동작 |
| SD3 | `title_case_scope = court_only`: 법원 사건번호 = 거름, 「헌」 사건부호 = 문서 냄 · 기본: 둘 다 거름 |
| SD4 | 회귀: 판 12·13~16 의 전체 산출물을 낸 어댑터 fixture 바이트 같음 |
| OV1 | 대조 스크립트: 최장 겹침 44자 → 멈추지 않음(셈만), 45자 → 멈춤 표시, 하한을 config 에서 읽음 |
| OV2 | 출력에 문항 글 없음, 승인된 목록 밖 문항을 읽지 않음, 같은 입력 두 번 같은 바이트 |
| DOC1 | 다섯 도구 문서에 양식 절·예시 레코드(fixture 와 같은 키)·검사 명령이 있음(정적 grep 시험) |


### 22.11 구현 메모(tool-builder, 2026-10-31, 판 17)

- **실행 규약**: tool.toml `[run].protocol = 1`. `register --params <꾸러미> --out --run-dir [--corpus-dir] [--precheck-only]` — 꾸러미의 `outputs`(역할 → 이름)을 산출물 이름으로 받음(없으면 `<원천>-raw·-text·-qa`). `--run-dir` 를 주면 status 의 산출물 경로가 출력 루트 기준 상대경로 `ingest/<이름>/<id 12자>`(화면은 절대경로 그대로), 안 주면(shim) 지금 자리·절대경로 그대로. precheck 실패의 status `state` 는 지금 값 `precheck_failed`(+ `error_type = "precheck"`) 그대로 — 규약의 「completed|failed」 와 달라도 spine 이 `completed` 만 성공으로 읽어 문제 없음(기존 시험이 고정한 값이라 바꾸지 않음).
- **같은 params → 같은 키·content_id(RP1 실제 확인)**: 합성 원천(RAG)으로 `pmodel run register --run aihub_rag --sample rows:1` 과 shim 을 돌려 raw·text·qa 셋 모두 `content_id`·`derivation_key` 가 같음(`tests/test_v17_dev.py`).
- **by_key.jsonl(H10 (ii))**: `<run_dir>/by_key.jsonl`(shim = `<out>/_runs/register/<원천>/`) 덧붙이기 전용, 줄 = `{derivation_key, role, content_id, sample, ts}` — 산출물을 새로 쓰든 이미 있는 것으로 수렴하든 commit 뒤 한 줄(`register._commit`). 승인 대조 ⓓ 는 manifest 의 키와 다르면 이 기록에 「지금 도구로 다시 센 키 → 이 표본의 raw content_id」 줄이 있는지 봄(`checks.approval_problems`). `_vendor/manifest.py` 사본은 건드리지 않음(소스 지문에 manifest 사본이 들어 있어 건드리면 모든 도구의 승인이 무효). 실데이터 재현: 표본을 코드가 바뀐 뒤 같은 꼴로 다시 돌리면 manifest 는 옛 키 그대로, by_key.jsonl 에 새 줄 — 승인 값은 그 raw id 그대로 통과(`tests/test_v17_dev.py` BK1·BK2).
- **shim 설정 로더**: `cli.config_files()` = `config.yaml` ⊕ `config/*.yaml`(이름 순) 다음 `config.local.yaml`(덮음). 같은 키 경로(잎, 또는 잎을 가진 매핑과 그 잎)가 두 파일에 있으면 거부(오류 `param_invalid` — 메시지에 `config_duplicate_key`, 두 파일·키), `config.local.yaml` 의 키는 합친 키 ⊆. origin 층 이름은 manifest 규칙의 고정 집합(`config`)이라 파일 이름은 안내문 전용 표(`ORIGIN_FILES`)에만 — 운영자 안내는 「config/ingest.yaml 의 qa.collect」 꼴로 나옴. 나눈 레시피(`recipes/police/config/*.yaml`)에서 모든 register run 이 `params_from_config` 키를 합친 층에서 값으로 해석함을 시험이 확인.
- **작은 결함(전부 새 파라미터 — 기본값 null = 지금 동작이라 `ADDED_PARAMS_OMIT_IF_DEFAULT`, 기존 전체 산출물 바이트·params 해시 불변)**: ① `empty_message`(`dialogue_records`: `drop` 이면 빈 발화만 건너뜀·`turn` 은 원천 차례 그대로·표식 `empty_message_dropped`, 독립 재검사는 세션 안 `turn` 빈자리로 재계산) ③ `title_case_scope`(`json_records`: `court_only` 면 사건부호 「헌」 시작 제목은 문서로 냄). 켜는 값은 사람 결정이라 레시피·config 에 아직 연결하지 않음(키 이름 후보: config `qa.tech_empty_message`·`replay.title_case_scope`). ② `drop_duplicate_records`(`mrc_paragraphs`, 기본 null = 지금 출력 — 켜는 것은 사람 결정, 레시피·config 에 연결하지 않음): 켜면 내용이 같은 둘째 이후 data[] 레코드(`TL_span_extraction_how.json` 의 data[13179]·data[24784], 문항 id 4개가 같은 지문·같은 내용 ㉠ 실측)를 문서·문항 없이 장부 `records_excluded.duplicate_record` 로 셈(레코드 지문 = 정렬 JSON 의 sha256, 독립 재검사는 md5 로 다시 판정). 첫 출현이 남고(파일 순서 → 레코드 순서) 기본값에서 151 전체 산출물 바이트는 불변.
- **겹침 대조**: `scripts/ops/eval_overlap/overlap.py`(README 있음, 자기 시험 `tests/test_v17_overlap_dev.py`) — 표준 라이브러리 + zstandard 만(프로젝트 venv 로 돎, numpy 없음 — 정수 롤링 해시로 같은 64비트 식). numpy 판과 출력 3파일 바이트 같음(구매도서 재현: 2분 26초, 일꾼 90). 실제 산출물 재현 — 구매도서 전체 text(`aihub_books`) × 평가 목록 `id-registry-eval-v0/001fb62dd3b3`(문항 92,602): 최종 보존 후보 적중 138문항(창 126 + 짧은 줄기 12), 최장 공통 39자 < 하한 45 → 분류 138 모두 template, **멈춤 0**(2분 2초, 부모 RSS 0.73 GB).
- **회귀(낡음 아님)**: 판 12 산출물(`hf_dolly15k` raw·text·qa)·판 16 산출물(`bench_kobbq` raw·text·qa, `aihub_114` raw, `aihub_mrc151` raw·text·qa) 모두 새 코드의 단독 재검사(`postcheck`) 통과. manifest `contract_version`(12·16) ≥ `[compat].compatible_from`(12). 지금 도구로 다시 센 키는 manifest 키와 다름(소스 지문·판 17 — 예상된 것) — 호환 판정이 대신 「끝남(호환)」.

### 22.12 구현 메모(tool-builder, 2026-10-31, spine.md §5.21 ① — 행정규칙 표본의 첨부 색인 범위)

- **바뀐 것**: 표본(`--sample`)이면 첨부 색인(`lawcorpus/admrul/files.jsonl`)에서 **표본으로 고른 규칙 파일이 가리키는 행만**(`rules` 의 `<번호>_<ID>` = 규칙 파일 이름 줄기, ㉠ 21,911 값 전부 일치) raw 에 올립니다 — 지금까지는 204,852행(㉠ `files.jsonl` 행 수) 전체를 올렸습니다.
  `rawfiles.plan_attachments(…, only_rows)`·`register.attachment_rows_of_sample`·`checks.census_closure`(표본이면 고른 행으로 닫힘을 셈) 세 곳.
- **안 고른 행의 첨부 파일은 「색인 밖 파일」(`attach_unindexed_files`)이 아닙니다**(다른 행이 가리키므로 — 표본에서 0 이 정상). 어느 행도 안 가리키는 파일만 색인 밖으로 셉니다(시험 AD1 의 stray 파일).
  `attach_index_rows` 는 표본이면 고른 행 수입니다(전체 실행은 그대로 전체 행).
- **전체 실행 산출물은 바이트 불변**(`only_rows=None` 이 옛 경로 그대로): fixture admrul 로 HEAD(88d6767) 소스와 지금 소스의 전체 산출물을 같은 레시피로 돌려 raw 의 `index/` 샤드·text `documents/` 샤드·`measures.json` 내용이 같음(㉠ — 다른 것은 `ingest.peak_rss_mb` 와 소스 지문이 들어간 manifest·resolved_config, 곧 content_id).
  음성 대조: HEAD 소스로 같은 표본을 돌리면 `attach_index_rows` 8(전체), 지금 3. 시험 `tests/test_v18_dev.py`(AD1 셋: 전체·표본·stray).
- 도구 소스 지문이 바뀌므로 사람이 적은 전체 실행 승인은 다시 받아야 합니다(§22.3 — 표본부터).

---

## 23. 입력·출력 양식(D2-0282 ③ — 계약 판 17 §22.8 틀, 2026-10-31)

> 이 절은 처음 보는 사람이 산출물을 열어 보고 검사하는 길을 한 곳에 모은 것입니다. 예시 줄은 **합성 fixture**(`tools/ingest/tests/fixtures/v16_dev/make_v16.py` 의 민사 파일 — 지어낸 글, 실제 원천·평가 글 아님)를 `register` 로 돌린 산출물의 한 줄이고, 긴 값은 `…` 로 줄였습니다.

### 23.1 산출물 디렉터리 그림

한 번 실행 = 원천 하나 = 산출물 하나~셋(`raw_files` 는 언제나, `text_jsonl`·`qa_jsonl` 은 어댑터가 낼 때). 자리 = `<output>/ingest/<이름>/<id 12자>/` (이름 = 원천 키의 `_` 를 `-` 로 + `-raw`·`-text`·`-qa`).

```
output/ingest/aihub-civil-raw/<id 12자>/        output/ingest/aihub-civil-text/<id>/       output/ingest/aihub-civil-qa/<id>/
├── manifest.json        (마지막에 씀)           ├── manifest.json                           ├── manifest.json
├── measures.json                                ├── measures.json                           ├── measures.json
├── resolved_config.yaml (정체에 드는 값만)      ├── resolved_config.yaml                    ├── resolved_config.yaml
├── index/shard_000000.jsonl.zst  (raw 행)       ├── documents/shard_000000.jsonl.zst        ├── records/shard_000000.jsonl.zst
└── logs/ (content_id 밖)                        └── logs/                                   └── logs/
    ├── raw_facts.json                               ├── render_stats.json                       ├── qa_stats.json
    ├── measures_meaning.json                        ├── measures_meaning.json                   ├── measures_meaning.json
    └── run_context.json                             └── run_context.json                        └── run_context.json
output/_runs/register/<원천 키>/{status.json, status.sample.json, by_key.jsonl}       ← 실행 기록(판 17: 덧붙이기 전용 by_key.jsonl)
```

샤드 이름은 `shard_{idx:06d}.jsonl.zst`, 한 줄 = 한 레코드(UTF-8 JSON, 코드포인트 오프셋). 산출물은 불변 — 같은 내용이면 같은 `content_id`.

### 23.2 산출물 종류마다 예시 한 줄

**① `raw_files`(`index/shard_*.jsonl.zst`)** — 원천 파일 하나 = 한 줄(해시·형식·판정):

```json
{"attached_to": [], "format": "json", "id": "raw:lawcorpus/민사법_LLM_사전학습_및_Instruction_Tuning_데이터/민사법_판결문_질의응답_1.json", "magic": "text", "origin": {"dataset": "aihub_civil", "path": "lawcorpus/민사법_LLM_사전학습_및_Instruction_Tuning_데이터/민사법_판결문_질의응답_1.json", "split": "none", "subtype": "record"}, "path": "lawcorpus/민사법_LLM_사전학습_및_Instruction_Tuning_데이터/민사법_판결문_질의응답_1.json", "rights_ref": "aihub_civil", "sha256": "a60d22f2edebece26fd4b95777e4be18a169a52e68ec22ae48cabd633367d81c", "size": 270, "source": "aihub_civil", "triage": {"canonical": true, "canonical_of": null, "convert": null, "dup_group": null, "exclude_reason": null, "flags": [], "relevance_tier_meta": null, "route": null}}
```

**② `text_jsonl`(`documents/shard_*.jsonl.zst`)** — 지문 문서 한 벌(`doc_role = qa_context` — CPT 에 쓰지 않음, 방언 `raw`):

```json
{"id": "aihub_civil:D1", "metadata": {"doc_kind": "civil_context", "doc_role": "qa_context", "nfc": {"changed": false, "class": null}, "origin_method": "llm_permitted", "origin_model": "KoBART-Question-Generation(질문 초안)·T5(요약 초안); 답은 사람 작성", "raw_file_id": "raw:lawcorpus/민사법_LLM_사전학습_및_Instruction_Tuning_데이터/민사법_판결문_요약_3.json", "raw_sha256": "4b6809b5…", "render": {"dialect": "raw", "renderer": "ingest.json_qa_records", "version": "1"}, "src": {"doc_class": "1", "doc_id": "D1"}, "triage": {"dup_group": null, "exclude_reason": null, "flags": []}}, "source": "aihub_civil", "text": "다른 글."}
```

**③ `qa_jsonl`(`records/shard_*.jsonl.zst`)** — QA 기록 하나(원천이 배포한 질문·답을 해석 없이 구조화, 표식은 `triage`):

```json
{"answer": {"choice_index": null, "grades": [], "label": null, "labels": [], "plausible_spans": [], "polarity": null, "ranking": [], "spans": [], "text": null, "triples": [], "unanswerable": false}, "dialogue": null, "doc_ref": null, "evidence": [], "group_id": "aihub_civil:doc:D5", "id": "qa:aihub_civil:민사법_심결례_질의응답_5", "kind": "free", "metadata": {"offset_method": null, "origin_method": "llm_permitted", "origin_model": "KoBART-Question-Generation(질문 초안)·T5(요약 초안); 답은 사람 작성", "origin_parts": {"answer": null, "context": null, "question": "llm_permitted", "reference": null, "summary": null}, "raw_file_id": "raw:lawcorpus/민사법_LLM_사전학습_및_Instruction_Tuning_데이터/민사법_심결례_질의응답_5.json", "raw_sha256": "b641f1da…", "src": {"doc_class": "3", "doc_id": "D5", "instruction_case": "서술형 case", "taskType": "01(QA)"}, "src_item_id": "민사법_심결례_질의응답_5", "src_split": "none", "subset": "decision_qa", "third_party_excerpt": []}, "prompt": {"context_mode": "none", "instruction": "작성 지시", "options": [], "question": "질문 5?"}, "review": {"by": "expert", "coverage": ["질문 초안 법률전문가 1·2차 검토", "요약 3단계 전문가 검증"], "level": "sampled"}, "source": "aihub_civil", "triage": {"dup_group": null, "exclude_reason": "answer_missing", "flags": ["answer_missing"]}}
```

### 23.3 검사 명령

```
uv run --offline python -m pmodel_ingest postcheck --artifact output/ingest/<이름>/<id 12자>     # 산출물 단독 재검사(text 는 --raw <parent raw 디렉터리> 를 줄 수 있음)
uv run --offline python -m pmodel_ingest toolspec --check                                      # tool.toml ↔ 코드(파라미터·오류·measure 이름)
pmodel show <산출물>                                                                           # 산출물 요약(spine)
```

끝 코드: 0 성공, 1 데이터·계약 실패(postcheck), 2 시작 전 검사·입력·설정 실패. 실행 결과는 `output/_runs/register/<원천 키>/status.json`(표본이면 `status.sample.json`)에 `state`·`error_type`·`exit_code`·역할별 산출물 경로·`cached`·`seconds`·`failures` 로 남습니다.

### 23.4 표본 꼴 표

원천마다 권하는 `--sample` 과 명령은 `tools/ingest/README.md` 의 표(「표본으로 먼저 돌리기」·AI Hub·평가 9행·경찰 문서) — 이 문서 §12.4·§14.4·§19.4 가 규칙입니다. 실행은 `pmodel run register`(정본)·`python -m pmodel_ingest register --recipe … --source … --sample …`(shim) 둘 다 같은 params 면 같은 산출물입니다.

## 24. 계약 판 18 문안 — `bench_items` 모양 `authored_items`(에이전트 저작 평가 문항 반입, 2026-11-19 · 보완 2026-11-20 — 구현됨 2026-11-20, §24.1)

> 근거: 사람 결정 D2-0550(생성 평가 세 갈래 — 개발 시점 Claude 에이전트 저작, 고정 파일)·D2-0554(판례 사안 적용 평가 — 에이전트 저작)·D2-0546(문제 자체는 학습 금지). 생산 계약 전체(저작 파일 꼴 `ga-1`·결정적 검사·판정 파일·고정)는 `docs/design/geneval-production.md` — 이 절은 ingest 가 하는 일만 정한다. **문안**이다: tool.toml·코드·시험·sources.toml 행은 구현·배선 회차. 〔보완 2026-11-20 — 감사 `docs/reviews/2026-11-20_geneval-contract-audit.md` GA4·GA5·GA22〕 근거 열 좌표·`authoring` 칸 안의 값·생성 출처 정책 예외를 고쳤다.

- **하는 일**: §18.2 모양 표에 한 줄을 더한다(판 13 의 「다른 모양이면 이 표에 한 줄을 더하는 판 올림」). 다른 모양·다른 어댑터의 산출 바이트·params 해시는 그대로 — **더하기만, `[compat].compatible_from = 12` 그대로**(판 14~17 과 같은 꼴, §20).

| 모양 | 필수 열(정확히 이 집합 — 값 null 허용 열 표시) | kind | 원천 ID 열 | 지문 열 | 근거 열 |
|---|---|---|---|---|---|
| `authored_items` | `item_id`·`branch`·`form`·`question`·`context`(null 허용)·`options`(null 허용)·`answer_index`(null 허용)·`answer_text`(null 허용)·`evidence`·`elements`(null 허용)·`pair`(null 허용)·`extras`·`authoring` | 행마다: `options` 가 목록이면 `choice` · 아니고 `answer_text` 가 글이면 `free` · 둘 다 null 이면 `prompt_only` | `item_id` | `context` | `evidence`(§18.3 ⑧ 꼴 — 아래) |

- **기록 대응**: `prompt.question` ← `question` · 보기 = `options` 순서(`src_pos` 0 부터) · `choice_index` = `answer_index`(정수, bool 아님, 보기 범위 밖이면 §18.3 의 `answer_not_in_options` 제외 그대로) · `answer.text` ← 정답 보기 글(choice) 또는 `answer_text`(free) · `prompt_only` 는 질문만(③ 위험·무해 문항 — 결정 표지는 `metadata.src.pair`).
- **`metadata.src` 예외(이 모양만)**: §18.3 ⑥ 의 「중첩 객체는 잎 이름으로 폄」을 하지 않고 **`branch`·`form`·`evidence`·`elements`·`pair`·`extras`·`authoring` 을 원래 꼴 그대로** 둔다(〔보완 — GA5〕 `authoring` 안에 저작 지시문 묶음 `skills`·저작에 쓴 정제 산출 `source_artifacts`·`sealed_read` 가 든다 — 소비자 검사 `gv.doc_version` 의 재료. 판 폴더의 `authoring.json` 머리 파일은 위치 glob 밖이라 반입하지 않음 — 열 집합은 그대로 열셋) — 소비자 eval `gensheet`·`gensuite` 가 근거 좌표·요소·짝·사건 칸을 구조째 읽는 판정자이기 때문(펴면 잎 이름이 겹침: `extras.people[].name` 과 `authoring.model` 등).
- **근거 열**: `evidence` 원소마다 `evidence[{text: quote(NFC), start: null, end: null, src_field: "evidence"}]` — 〔보완 — GA4〕 **좌표를 싣지 않는다**: types `qa_jsonl` 의 `qa.spans_match_doc` 는 오프셋이 있으면 `offset_method ≠ null` 이고 `doc_ref` 문서 글[start:end] = text 를 요구하는데(`qachecks.py`), 저작 좌표는 ingest 가 갖지 않은 정제 문서 기준이라 그 검사를 지날 수 없다. §18.3 ⑧ 선례대로 `start`·`end` = null · `offset_method = null`, `evidence_unlocated` 는 붙이지 않음. 좌표는 `metadata.src.evidence`(통째 보존 — 아래)에만 있고, 재대조는 eval `gensheet` `gv.evidence_located` 가 그 칸으로 한다.
- **지문**: `context` 가 비지 않으면 기록마다 지문 문서 하나(§18.3 ⑦ — 열 하나라 방언 `raw`, `doc_kind = item_context`, `doc_role = qa_context` — CPT 제외). ④ 한 사건의 세 문항이 같은 기록을 각자 지문 문서로 가짐(수백 건이라 중복 비용 작음 — 설계 범위 안의 결정).
- **id·하위**: `src_item_id = <rel>:<item_id>`, `metadata.subset` = 판 폴더(`pilot/items`·`v01/items` — §18.3 ④), `src_split = none`. 같은 파일 안 `item_id` 겹침은 지문 문서를 내는 모양이라 `record_id_ambiguous`(실패 — §18.3 ③).
- **생성 출처·권리·검토** = 원천 행 값 그대로(§18.3 ⑫): `origin_method = llm_prohibited`(사실 기록 — D2-0068 ② 의 금지 계열. 〔보완 — GA22〕 config `qa.llm_generated_policy.prohibited_models` 의 「학습·평가 제외」는 원천이 배포한 데이터의 정책이고, 이 네 행은 사람 결정 D2-0550 [1] 의 **에이전트 저작 평가 갈래 예외** — 평가 쪽이 그 정책을 구현할 때 `geneval_*` 행을 예외로 둔다; 설정 주석 한 줄), `origin_model` 은 행 값, `review = {level: none, by: unknown, coverage: []}` — 두 에이전트 판정은 원천의 사람 검토 공정이 아니라 eval `gensuite` 가 판정 파일로 반영하므로 qa_jsonl `review` 닫힌 목록(`expert·crowd·unknown`)을 넓히지 않는다.
- **표본·잠금**: 행마다 수백~천여 줄이라 표본 전용 잠금 없음(§18.4 와 같은 까닭). 판 폴더 전부를 반입하고 판 고르기는 소비자 파라미터 `version`.
- **검사·measure·오류**: 새 이름 없음 — `inputs.schema_probe`(이 모양 판정), postcheck `ingest.qa_item_closure`(독립 사본이 같은 모양 규칙·`metadata.src` 통째 보존을 다시 읽어 대조), measure `ingest.qa_file_shapes` 에 `authored_items` 칸이 생김.
- **원천 행 넷**(배선 회차 — 지금 sources.toml 은 고치지 않음): `geneval_sjt`·`geneval_essay`·`geneval_safety`·`geneval_case`(행 초안 = 생산 계약 §3). 평가 전용 행(train deny · evaluate allow)이므로 eval `trainblock` 입력 폐포 시험(eval.md §21.2.3 ⑨)이 켜진 행의 반입을 차단 입력에 자동으로 요구한다.
- **시험 기준(test-engineer)**: 모양 판정(열 하나 빠짐·더함 → `input_schema_mismatch`) · 행마다 kind 규칙 셋 · `metadata.src` 구조 보존(중첩 그대로 — 다른 모양은 여전히 폄) · 지문 문서 · 다른 9 평가 행 산출 바이트 불변(compat) · 근거 열에 `evidence_unlocated` 없음 · **근거 열 `start`·`end` = null 이고 `qa.spans_match_doc` 통과**(GA4) · `metadata.src.authoring` 안 `skills`·`source_artifacts` 보존(GA5).
- **영향받는 도구**: ingest(코드 — 모양 한 줄·대응·검사 사본), eval(소비자 — `gensheet`·`gensuite`), sources.toml(배선).


### 24.1 구현 메모 — GV1(2026-11-20, 계약 판 18 구현됨)

- **구현 자리**: `adapters/benchitems.py`(`AUTHORED` 모양·`build_authored`·`check_authored_row`·`authored_src`) · `benchchecks.py`(독립 사본 `_authored` — 계약 문안에서 다시 지음) · `qaflow.py`·`qachecks.py`(좌표 없는 근거 `NO_COORD_EVIDENCE` 에 `evidence` 더함, `prompt_only` 의 `answer_missing` 면제 = authored 꼴 src 한정) · `register.py`·`tool.toml`(`contract_version` 18, `[compat].compatible_from = 12` 그대로, 새 파라미터·measure·오류 이름 없음).
- **`metadata.src`(이 모양만)**: 소비한 열만 뺌 — `question`, 지문 문서로 옮긴 `context`, 쓰인 `options`·`answer_index`(choice)·`answer_text`(free). 못 쓴 열(범위 밖 `answer_index` 등)과 null 칸은 src 에 그대로 남고, `item_id`·`branch`·`form`·`evidence`·`elements`·`pair`·`extras`·`authoring` 은 중첩 그대로(펴지 않음).
- **줄 형 검사**: 열 집합은 파일 합집합으로 맞는데 한 줄에 열이 없거나 칸 형이 닫힌 모양 밖(`authoring`·`extras` 가 객체 아님, `options` 가 글 목록 아님, `answer_index` 가 정수 아님, `evidence` 원소에 `quote` 없음 등)이면 그 줄만 `records_parse_error`(기존 오류 이름 — 새 이름 없음).
- **`gv.authoring_uniform`(GA5)은 ingest 가 하지 않는다**: §24 는 「새 이름 없음」이고 설계 §4.2 가 그 검사를 `gensheet`(GV2)에 둠. ingest 는 줄마다 `authoring`(`skills`·`source_artifacts` 포함)을 `metadata.src.authoring` 에 통째 싣는 것까지(자기 시험이 판 안 값이 달라도 줄마다 그대로 실림을 확인).
- **`src_split` = none**: 파일 이름이 아니라 모양이 정함(`file_facts`). 판 폴더 이름이 `train` 같은 낱말이어도 split 이 아님.
- **글 하나 안 바꾼 것**: 파일 단위 오류 글 「모양 일곱(ingest.md §18.2) 중」은 raw 장부에 실려 산출 바이트가 되므로 판 13 글 그대로 둠(판 18 은 더하기만).
- **사후 검사 강화**: 독립 사본의 기록 digest 에 근거의 `start`·`end`·`src_field` 와 `offset_method` 를 더해(모든 모양) 좌표가 실리면 `ingest.qa_item_closure` 가 잡는다(GA4 의 두 번째 줄 — `qa.spans_match_doc` 와 별도).
- **시험**: `tools/ingest/tests/test_v18_authored_items.py`(자기 시험 8 — 모양·kind 셋·지문·좌표 null·src 통째·authoring 줄마다 보존·음성 대조 4: 열 빠짐/더함, 줄 형 어김, 좌표 실림, 출처 표지 지움).


## 25. 계약 판 19 — 외부 평가 벤치 넷 반입(내려받기 한 번 · 새 모양 넷 · 원천 칸 거름) — 구현 회차 기록(tool-builder, 2026-11-20)

> 근거: 사람 결정 **D2-0572**(외부 내려받기 승인 — 반입 단계 안에서 한 번만, 판·sha256 고정, 라이선스 원문 동봉, 그 단계를 `compute.network_stages` 에) · D2-0566(①~③ — HAE-RAE 1.1·날짜 이해 제외·MMLU-Pro 층화·KITE 고유 100) · D2-0567(수능 출처 제외) · D2-0571 ③(KBL 연도 없는 하위·KMMLU-Pro 분야 칸) · D2-0574(SNU Ko-IFEval 이번 최종 평가에서 뺌) · D2-0548·D2-0549. 조사 `docs/research/2026-11-20_external-bench-qc.md`.
> **이 절은 구현이 먼저 선 기록이다** — 계약 문안(모양 표 §18.2 의 줄 더하기·새 파라미터 둘·새 검사·오류 이름)은 구현대로 받을지 contract-designer 가 확인한다(판 13 §18.8a 와 같은 길).

### 25.1 무엇을 더했나

| 자리 | 더한 것 |
|---|---|
| 파라미터 `fetch`(bench_items 만, 기본 null — 해시 제외) | `{hub: huggingface_dataset, repo, revision(40자 커밋), dest(corpus_dir 기준), files[{path, size, sha256 \| git_oid}], extras[{url(https), path(_intake/…), size, sha256}]}`. 실행(`--precheck-only` 아님) **첫머리**에 ① 명세·권리(`download = allow`)·location 대조(`inputs.fetch_covers`)를 먼저 보고 ② 자리에 없는 파일만 `https://huggingface.co/datasets/<repo>/resolve/<revision>/<path>` 에서 받아 `<dest>/.fetch_partial/` 에 쓰고 크기·고정값(LFS = 내용 sha256, 그 밖 = git blob sha1, extras = sha256)이 맞을 때만 자리로 옮겨 0444 로 둠 ③ 기록 `<dest>/_intake/fetch_<명세 sha256 앞 12>.json`(명세 그대로 — 시각 없음). 이미 있고 맞으면 받지 않음(네트워크 0 — **한 번만**), 있는데 다르면 덮어쓰지 않고 `fetch_mismatch`, 남았는데 오프라인(`HF_HUB_OFFLINE=1`)이면 `fetch_offline`, 닿지 못하면 `network_unavailable`(4xx 는 다시 하지 않음, 5xx·연결 오류는 세 번). 그다음 보통의 시작 전 검사·등록. 받은 파일의 내용 sha256 정본은 raw 산출물(파일마다 sha256) |
| 파라미터 `record_filters`(bench_items 만, 기본 빈 목록 — 해시 제외) | `[{subset, field, values, reason: out_of_scope_origin, decision: D2-NNNN}]` — 그 하위 레코드의 원천 열 값(글, NFC)이 values 안이면 QA 기록·지문 문서를 내지 않음. 장부 `records_excluded.declared` 에 셈(선언한 제외와 같은 칸), measure `ingest.records_declared_excluded` 의 `by_reason` 에 `out_of_scope_origin` 칸(거름이 있는 run 만 — 없는 run 은 판 15 모양 그대로), `ids` 에 뺀 기록. 독립 재셈(`benchchecks.scan`)이 같은 규칙으로 다시 셈 |
| bench_items 모양 넷(§18.2 에 줄 더하기 — 원천 이름 없이 열 집합으로) | `choice_query_literal` = 열 정확히 `{query, options, answer}` — `options` 가 파이썬 리터럴 글 목록이면 choice(정답 = `answer` 의 `(X)` 글자 자리, 밖이면 `answer_not_in_options`·`answer` 는 src 에 남음), 글 `nan`·null 이면 free(정답 글 = `answer`), 그 밖은 형식 오류(리터럴만 읽음 — 실행 안 함). kind 가 **행마다**(판 18 authored_items 선례) · `question_answer_original` = 필수 `{question, answer, original}` + 허용 `original_answer·category·difficulty·subject·level·type·question-initial`, kind free(답 = 글 그대로, 빈 글 → `answer_missing`) · `choice_option_index` = 필수 `{question, options, answer_index}` + 허용 `question_id(원천 ID)·answer·cot_content·category·src`, 정답 = `answer_index`(0 부터 정수, bool 아님) — `answer` 글자가 있으면 그 자리 글자와 같아야 함(다르면 제외) · `instruction_kwargs` = 필수 `{instruction, instruction_id_list, kwargs}` + 허용 `key·source_kwargs·source_prompt`, kind prompt_only(labels = `instruction_id_list`, `kwargs` 는 src 그대로), 원천 ID 없음(위치). 네 모양 모두 지문 문서 없음 |
| 문항 파일 확장자 csv | 머리줄 = 열 이름(비었거나 겹치면 파일 오류), 칸은 모두 글(빈 칸 = 빈 글), 따옴표 안 줄바꿈 허용, 칸 수가 머리줄과 다른 줄 = 그 레코드의 형식 오류. raw format = `csv`(types 닫힌 목록 안) |
| tool.toml | `contract_version` 19, `[commands.register] network = true`(spine 은 단계가 `compute.network_stages` 에 있을 때만 오프라인 env 를 벗김 — 기존 `register` 단계는 그대로 오프라인), precheck 새 항목 `rights.download_allowed`·`inputs.fetch_covers`·`params.record_filters`, 오류 넷(옛 판 3 위생 시험이 `network_required` 이름을 금지해 내려받기 오프라인 오류는 `fetch_offline`) `rights_download_denied`(rights, 2)·`fetch_mismatch`(data, 1)·`fetch_offline`(environment, 2)·`network_unavailable`(environment, 1). **새 measure 없음**, `[compat].compatible_from = 12` 그대로(더하기만 — 판 18 이하 산출 바이트·params 해시 불변을 기존 시험이 봄) |

### 25.2 배선(레시피·설정·원천 행)

- **원천 행 넷**(`sources.toml` 끝 블록): `bench_haerae`·`bench_hrm8k`·`bench_mmlu_pro`·`bench_kite` — 평가 전용(`download`·`store`·`evaluate` = allow, `train`·`rag_index`·`serve_output`·`distribute` = deny), `terms_sha256` = SPDX license-list-data @31ba1a50 원문(기존 평가 벤치 `_intake` 사본과 같은 바이트 ㉠). 원천 행에는 키를 더 둘 수 없어서(spine 원천 키 목록) 내려받기 명세·거름은 config 에.
- **config**: `config.yaml` `sources.use.bench_{haerae,hrm8k,mmlu_pro,kite}: true` · `compute.network_stages` 끝에 `intake_bench`(D2-0572 주석) · `config/ingest.yaml` `sources.fetch.<원천>`(판·파일·고정값 — 허브 API ㉡ 2026-11-20) · `sources.record_filters.bench_hrm8k`.
- **레시피**: 새 단계 `intake_bench`(tool ingest, command register, run 넷 — 출력 `bench-<이름>-raw|text|qa`), 흐름 `research.yaml` 의 `uses` 에 더함. 기존 단계·run 의 입력·설정은 그대로. shim(`pmodel-ingest register --recipe`)은 `stages.register` 만 읽으므로 이 단계는 `pmodel run intake_bench` 로만.
- **하위 선택과 근거**:

| 벤치 | 받음 | 받지 않음(= 반입 제외) | 근거 |
|---|---|---|---|
| HAE-RAE 1.1 | 하위 일곱 2,202(standard_nomenclature 153·loan_words 169·rare_words 405·general_knowledge 176·history 188·proverbs_denoising 672·correct_definition_matching 439 ㉡ 카드 표) | csat_law 217·csat_geo 150·csat_socio 298·**reading_comprehension 936**(카드 「sourced from the CSAT」 — 수능 출처) · date_understanding 475 · lyrics_denoising 622 | D2-0567(수능 출처 하위 — 결정 글의 「csat_*」 에 카드가 수능 출처라 적은 독해 하위를 더함, 합 1,601 = 조사 §3.4 의 「수능 출처 1,601」) · D2-0566 |
| HRM8K | csv 다섯 모두 — KSM 은 원천 칸 `category` 로 행 거름 | KSM 의 `category ∈ {KMO, KJMO, KMS, 수능/모의고사}` 1,084 행(허브 통계 ㉡: KMO 730·KJMO 62·KMS 82·수능/모의고사 210) | D2-0567 · 카드 KSM 출처(KMO·KJMO·CSAT·KMS·TQ). 남는 KSM = 전공수학 344(TQ = 교원임용경쟁시험 — 「수능·경시」 밖, 결정 글자대로 남김) |
| MMLU-Pro | test 12,032 + validation 70 | 실행 스크립트(run_*.py)·eval.yaml | D2-0566 ② — 층화 2,000 은 eval 몫. 법 분야 = 원천 칸 `category`(src 에 보존) |
| KITE | 한국어 고유 넷 × 25 = 100(culturally_aware_acrostic·honorifics·numbers·postposition) | translated_and_filtered 427 · culturally_aware_all(넷과 같은 100 — 겹쳐 받지 않음) | D2-0566 ③ |
| SNU Ko-IFEval | — | 행 없음 | D2-0574 |

- **D2-0571 ③ 의 두 하위(기존 반입은 고치지 않음 — 낡음 0)**: ① KBL 연도 없는 지식·추론 798 은 **이미 하위 이름이 따로** 있다 — `metadata.subset` = `knowledge/<과제>`(7 — 510) · `reasoning/<과제>`(4 — 288) ㉠(변호사시험은 `bar_exam/<분야>/<분야><연도>`). 별도 단위는 eval 설정 `units` 의 `subsets` 에 그 11 이름을 적는 일(ingest 변경 없음). ② KMMLU-Pro 법률/비법률 은 원천 칸 두 개가 `metadata.src` 에 그대로 있다 — `license_name`(자격 14) 기준이면 변호사·법무사·변리사·공인노무사 = **696**(조사 §2 의 「법률 696」과 같음 ㉠), `subject`(과목 61) 기준 「과목 이름에 법」이면 25 과목 1,174 ㉠. 어느 칸으로 가를지는 eval 단위 정의(조율자·contract-designer) — ingest 는 두 칸을 다 보존하므로 반입을 다시 하지 않는다.

### 25.3 음성 대조(자기 시험이 보이는 것)

- 반입에서 뺀 하위 파일(예: `csat_law…parquet`)이 반입 자리에 놓이면 받기 전에 멈춤(`inputs.fetch_covers` → `input_schema_mismatch`) — 명세가 허용 목록.
- 거름의 값·열·하위가 원천에 없으면(오타·원천 변경) 시작 전에 멈춤(`record_exclusion_unmatched`) — 거름이 조용히 0 이 되지 않음(v1 `items_excluded` 대조의 교훈).
- 자리의 파일이 바뀌었거나 받은 바이트가 고정값과 다르면 덮어쓰지 않고 멈춤(`fetch_mismatch`), 받을 것이 남았는데 오프라인이면 `fetch_offline`, 권리 download 가 allow 가 아니면 `rights_download_denied`.
- 받는 도중 끊긴 뒤 다시 돌면 받은 파일은 두고 남은 것만 받음(남은 조각은 버림).

### 25.4 v1 에서 가져온 것 · 버린 것(D2-0054 — `dsm/pipeline/stages/s04_evalset/run.py`)

- **가져온 것**: HAE-RAE 의 `options` 가 파이썬 리스트 표기 글이고 정답이 `(B)` 꼴이라는 실측(v1 `_haerae_opts`, 2026-08-23 — 우리 모양 `choice_query_literal` 의 규칙; v1 이 따로 다룬 「 | 」 구분 꼴은 csat_* 셋뿐이라 반입하지 않음) · 선언한 제외가 실제로 걸렸는지 대조하는 규칙(v1 `items_excluded` 의 「never·stayed」 → `params.record_filters` 의 값 대조) · MMLU-Pro 의 test·validation 두 파일(v1 은 validation 을 범주별 5샷 예시로 씀 — eval 몫).
- **버린 것**: 평가 단계 안에서 실행할 때마다 `hf_hub_download` 로 받던 것(판만 고정, 파일 sha 고정 없음, 네트워크가 평가 실행에 묶임) → 반입 단계에서 한 번, 파일마다 고정값 · 하위 제외를 평가 단계 설정(`subtasks_excluded`)으로 하던 것 → 반입 명세(받지 않음)와 원천 칸 거름 · id `haerae-<subtask>-<i:04d>` 직접 짓기 → 경로 + 위치(§18.3 ③).

### 25.5 조율자가 돌릴 순서(실행은 pmodel 로만)

1. `pmodel run intake_bench --sample rows:50` — 네 run 이 파일을 **모두 받고**(10,018,060 바이트 ㉠ 명세 크기 합) 표본 등록. 받은 뒤에는 같은 단계를 다시 돌려도 받지 않음.
2. data-engineer 표본 검증(문항 글은 보고서에 싣지 않음 — 셈·id·해시) → 3. `pmodel run intake_bench`(전체) → 4. `pmodel decide` 승인 → 평가 배선(QCW 등)이 `bench-<이름>-qa@v<N>` 을 읽음.

### 25.6 남은 것(보고)

- 계약 문안 받기(contract-designer): §18.2 모양 표 넷 줄 · 파라미터 둘 · 새 검사·오류 이름 · types.toml 은 그대로.
- eval 쪽(조율자): `eval.final_qc.bench.units` 의 하위 이름(위 표의 하위 = 파일 이름 줄기, 예 `history-00000-of-00001-9ad551d475d58413`·`ksm_test`·`test-00000-of-00001`·`culturally_aware_honorifics/test-00000-of-00001`), `snu_koifeval` 줄 지우기(D2-0574), KMMLU-Pro 가름 칸 고르기(25.2).
- 실존 인물 차단 목록(casegen BL)은 계약이 **조율자 몫**(casegen.md §14.1 회차 표의 「BL | 조율자 | 실존 인물 차단 목록 파일 짓기·sha 고정」, 설정 `synth.case_application.name_blocklist = {path, sha256}`)이라 ingest 에 넣지 않음.
