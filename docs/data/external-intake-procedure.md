# 외부 공개 데이터 반입 절차 — `/DATA/raw-data-agent` → `corpus/` (2026-10-18)

> 사람 지시: 「raw-data-agent 에 있는 데이터를 raw-data 의 데이터를 반입했던 것과 같이 수행할 수 있도록 구체적으로 기술하라.」
> 기준이 되는 앞선 절차: AI Hub 반입(`docs/data/corpus-intake-2026-10-17.md`, 도구 `scripts/research/2026-10-17_corpus_intake/`). 이 문서는 그 절차를 **Hugging Face·GitHub 에서 내려받은 데이터**에 맞게 옮긴 것이다. 원칙 10(자체 검증 → 파일럿 → 전체 → 교차 정합성)을 그대로 따른다.
> **실행 결과(2026-10-18)**: 13종 모두 반입·검증 완료 — `docs/data/corpus-intake-2026-10-18.md`(D2-0104). §2~§7 은 실제로 쓴 도구·기록 이름·실행 순서에 맞춰 고쳤다.

## 0. AI Hub 반입과 다른 점

| 항목 | AI Hub(`/DATA/raw-data`) | 외부 공개(`/DATA/raw-data-agent`) |
|---|---|---|
| 원본 꼴 | zip 묶음(라벨·원천), Training/Validation 디렉터리 | parquet·jsonl·json 파일 그대로(압축 아님), 저장소의 하위셋 디렉터리 구조 |
| 무결성 기준 | zip 안 CRC32 | 내려받기 때 기록한 `checksums.sha256` + Hugging Face 리비전 sha |
| 원천·라벨 | 원천·라벨이 따로 → 중복 판정 뒤 원천 삭제 | 한 레코드에 본문·응답이 같이 → 삭제 판정 없음 |
| 권리 | AI 허브 이용정책 하나(D2-0076) | **데이터셋마다 라이선스가 다름**(데이터 카드·LICENSE 원문을 근거로) |
| 생성 출처 | 설명서로 판정 | 데이터 카드의 생성 모델 표기로 판정(D2-0068: Qwen·Gemma·Apache/MIT 계열 허용, GPT·Claude·Gemini·Llama 금지) |
| 원본 보존 | `/DATA/raw-data` 는 사람 소유, 읽기 전용 | `/DATA/raw-data-agent` 도 반입 뒤 **읽기 전용으로 취급**(복원 근거) |

## 1. 시작 조건(하나라도 아니면 반입하지 않음)

1. 해당 데이터셋의 내려받기가 끝남 — 디렉터리 안에 `*.incomplete` 0개, `_logs/download_run*.log` 에 그 데이터셋의 실패 0, `_state/*.jsonl` 의 상태가 완료.
2. `/DATA/raw-data-agent/<데이터셋>/checksums.sha256` 이 있고, 디스크 파일과 **전수 일치**(`sha256sum -c`).
3. `/DATA/raw-data-agent/manifest.json`·`MANIFEST.md` 에 그 데이터셋의 저장소 id·리비전 sha·라이선스·받은 하위셋·생성 모델 표기가 있음. 데이터 카드(`README.md`)와 `LICENSE` 사본이 디렉터리에 있음.
4. 디스크 여유가 받을 크기의 2배 이상(`df -h /DATA`).

## 2. 목적지와 배치 규칙

| 데이터셋(내려받은 이름) | 목적지 | 용도 |
|---|---|---|
| `fineweb-2`(kor_Hang 표본) | `corpus/replay/fineweb-2_kor_Hang/` | 되새김 한국어 웹 |
| `finemath`(4plus) | `corpus/replay/finemath-4plus/` | 되새김 수학 |
| `fineweb-edu`(sample-10BT) | `corpus/replay/fineweb-edu_sample-10BT/` | 되새김 영어(peS2o 다음) |
| `stack-edu` | `corpus/replay/stack-edu/` | **메타데이터만**(본문은 별도 내려받기 — §7) |
| `oasst2`·`databricks-dolly-15k`·`aya_dataset` | `corpus/instruct/<이름>/` | 지시학습 일반(사람 저작) |
| `smoltalk2`(Qwen3 하위셋) | `corpus/instruct/smoltalk2_qwen3/` | 지시학습 일반(허용 모델 생성) |
| `YiSang-HighQuality`·`YiSang-STEM_Code-Unfiltered` | `corpus/instruct/<이름>/` | 지시학습 일반(허용 모델 생성) |
| `Magpie-Ko-Qwen2.5-Reasoning-Raw` | `corpus/instruct/<이름>/` | 지시학습 일반(허용 모델 생성) |
| `SQuARe`·`Nemotron-Safety-Guard-Dataset-v3`(한국어) | `corpus/safety/<이름>/` | 안전 지시학습 |

규칙:
- **데이터 파일만** 옮긴다(`.parquet`·`.jsonl`·`.json` 데이터·`.csv`·`.tsv`). 내려받기 도구의 부산물(`.cache/`·`*.lock`·`*.metadata`·`.gitattributes`·`.gitignore`·`*.incomplete`)은 옮기지 않고 건너뜀 목록에 남긴다.
- 저장소 안의 하위셋 디렉터리 구조는 **그대로 유지**한다(하위셋 이름이 생성 모델·언어·분할을 담고 있어 평면화하면 정보가 사라짐). AI Hub 와 달리 이름 충돌이 없으므로 접두를 붙이지 않는다.
- 같은 내용이 두 꼴로 있으면 하나만(예: oasst2 의 `.jsonl.gz` 와 `.parquet` → parquet 만 옮기고 gz 는 건너뜀 목록에; parquet 이 없으면 gz 를 풀어 jsonl 로 옮김 — corpus 에는 압축 파일을 두지 않는다). 「같은 내용」인지는 반입 때 확인해 보고서에 적는다 — oasst2 는 gz 쪽(`all.messages`)에 parquet 에 없는 내보내기 전 메시지 73,410 이 더 있었다(D2-0104 ③).
- 파일 이름은 NFC, 경로에 `..`·절대경로·심볼릭 링크가 있으면 거부.
- 옮기는 방법은 **하드 링크**(`--link hard`, 기본값 — 같은 파일 시스템, 디스크를 늘리지 않음) 또는 복사(`--link copy`). 원본은 지우지 않는다. 하드 링크는 원본과 같은 inode 이므로 **corpus 쪽 파일도 읽기 전용으로 다룬다**(제자리 수정은 원본을 바꿈 — 고칠 일이 있으면 새 파일로 쓰고 바꿔 넣는다). 검증(§5)을 통과하면 데이터 파일에 `chmod a-w` 를 건다(D2-0105 ②; 원본 권한도 함께 바뀌지만 내용·mtime 은 그대로 — `run_all.sh lock`).
- 데이터 카드 `README.md` 와 `LICENSE`(있으면 `NOTICE`·약관·동봉 카드)는 목적지의 `_intake/` 에 사본으로 둔다. 비데이터 파일(그림 등)은 건너뜀 목록에.

## 3. 반입 기록(`<목적지>/_intake/`)

AI Hub 반입과 같은 이름을 쓴다.

| 파일 | 내용 |
|---|---|
| `source_manifest.json` | 저장소 id, 리비전 sha, 내려받은 날짜, 받은 하위셋·설정, 라이선스(카드 표기와 LICENSE 파일), 생성 모델 표기, 원본 경로 `/DATA/raw-data-agent/<이름>/` |
| `members.tsv` | 열 `path raw_path size sha256 raw_sha256 subset split transform note` — 목적지 상대경로 ↔ 원본 상대경로 · 크기 · sha256(목적지·원본) · 하위셋 · 분할(train/test 등 저장소 표기) · 옮긴 방법(`hard`·`copy`·`gunzip`) · 하위셋 메모(「등록만」 등) |
| `skipped.tsv` | 열 `raw_path size reason raw_sha256` — 건너뛴 파일과 사유(부산물·중복 꼴·비데이터·금지 모델 하위셋·기록 사본) |
| `intake_summary.json` | 파일 수·바이트·하위셋별 수·형식별 수, 행 수·열 전수(`records`, §5 ④) |
| `verify.json` | 검증 결과(§5 ①~④) |
| `generator_check.json` | 금지 모델 확인(§5 ⑤) — 하위셋별 모델 필드 값·금지 표지 적중·자기소개 표지 수와 예시 |
| `raw_check_pre.json`·`raw_check_post.json` | 원본 불변 확인(§5 ⑥) — 반입 전후 원본 파일 크기·mtime·`checksums.sha256` 대조 |
| `raw_checksums.sha256`·`raw_download_status.json` | 내려받기 기록 사본(원본의 `checksums.sha256`·`_download_status.json`) |
| `README.md` | 사람용 요약: 무엇을·어디서·어떤 규칙으로·결과·복원 방법 |
| `README.card.md`·`LICENSE*`·`NOTICE` | 데이터 카드·라이선스 원문 사본 |

## 4. 도구

`scripts/research/2026-10-18_external_intake/` 에 둔다(AI Hub 도구를 고치지 않고 나란히).

- `intake_hf.py --raw-root /DATA/raw-data-agent --dataset <이름> --dest <목적지> [--subset-include REGEX] [--subset-exclude REGEX --exclude-reason TEXT] [--prefer parquet|none] [--link hard|copy] [--resume] [--limit-files N] [--use-status TEXT] [--subset-note REGEX=TEXT] [--note TEXT] [--decision D2-…] [--workers N] [--manifest PATH]` — §2 규칙대로 옮기고 §3 기록을 쓴다. `--limit-files` 는 파일럿용(§6), 비어 있지 않은 목적지는 `--resume` 없이 거부. 실행은 `python3 -I`, 원본 디렉터리 밖에서.
- `verify_intake.py`(`2026-10-17_corpus_intake/`, 기존 것 재사용) — `members.tsv` 에 sha256 열이 있으면 CRC 대신 sha256 으로 대조하는 **작은 확장**(기존 AI Hub 검증 동작은 그대로; 확장 뒤 `regress_aihub_verify.sh` 로 AI Hub 목적지 11개에 다시 돌려 통과 확인).
- `count_records.py`(행 수·열 전수, §5 ④)·`check_generators.py`(§5 ⑤ — parquet·jsonl·json 배열·csv 를 읽고, 읽지 못한 데이터 파일이 있으면 실패)·`raw_check.py`(§1 ②·§5 ⑥, `--sha`·`--compare`) — parquet 을 읽는 것은 `work/venvs/scan/bin/python -I`(pyarrow).
- `write_readme.py`(기존 것 재사용, 외부 데이터용 머리 문단만 분기).
- `make_synth.py`·`selftest.sh` — §6 ① 합성 표본과 음성 대조.
- `run_all.sh` — 실제 실행 순서의 호출 기록(단계 `selftest regress dolly small smoltalk2 big-pilot big recheck-gen report`), `findings.py` — 보고서 「데이터에서 본 것」의 근거 계산, `write_report.py` — 반입 보고서의 결과표(표 뒤 서술은 보존).

## 5. 검증(목적지마다, 통과해야 다음으로)

1. 개수: 디스크 파일 수 = `members.tsv` 행 수 = 원본 데이터 파일 수 − 건너뜀.
2. 무결성: 목적지 파일 sha256 전수 = `members.tsv` = 원본 `checksums.sha256`.
3. 규칙: corpus 안 압축 파일 0(`find corpus -iname '*.zip' -o -iname '*.gz'`), NFC 아닌 이름 0, 부산물 0.
4. 읽기 표본: 하위셋마다 파일 2개·레코드 5개를 열어(읽기만) 파싱되는지, 최상위 필드 이름을 `README.md` 에 한 줄씩. parquet 은 행 수·열 이름을 전수로 세어 `intake_summary.json` 에.
5. 금지 모델 확인: 대화·안전 데이터(smoltalk2·YiSang·Magpie 와 oasst2·dolly·aya·SQuARe·Nemotron)는 하위셋 이름·카드·레코드의 생성 모델 필드를 대조해 금지 모델 생성분이 0 임을 확인(있으면 건너뜀 목록으로 옮기고 다시 검증). 응답 본문의 금지 모델 자기소개 표지는 세어 기록만 하고(판정에 안 씀) 정제 단계로 넘긴다.
6. 원본 불변: 반입 전후 `/DATA/raw-data-agent/<이름>/checksums.sha256` 대조가 같음.

## 6. 실행 순서(원칙 10)

1. **합성 표본**: 작은 가짜 저장소 구조(하위셋 여럿·parquet 2·jsonl 2·json 배열 1·부산물 몇 개·gz 1 — 실제 원천의 형식을 모두 포함)를 작업 디렉터리(`work/research/<날짜>_external_intake/selftest/`)에 만들어 `intake_hf.py` → `verify_intake.py` 를 끝까지 통과(일부러 sha256 을 틀리게 한 사본이 검증에서 잡히는지 음성 대조 포함).
2. **실제 원천 하나**: 가장 작은 `databricks-dolly-15k` 로 같은 명령을 끝까지 → 검증 통과 → 소요 시간 기록.
3. **나머지 작은 것**: oasst2·aya·SQuARe·Nemotron 한국어·Magpie-Ko·YiSang 둘·smoltalk2.
4. **큰 것**: fineweb-2·finemath·fineweb-edu·stack-edu — 먼저 `--limit-files 2` 로 파일럿, 소요·디스크를 외삽해 기록(예상의 2배를 넘으면 멈추고 원인 조사), 그다음 전체.
5. 고칠 것이 생기면 **모아서** 고치고 합성 표본부터 다시(하나씩 고치며 전체를 다시 돌리지 않음).

## 7. 반입 뒤 할 일

1. **원천 등록**(`recipes/police/sources.toml`, contract-designer): 데이터셋마다 행 — 위치(목적지 glob), 형식, 권리(라이선스별 행위 값: 학습·평가·시연 허용 여부, 배포; 근거는 `_intake/LICENSE` 의 sha256), 생성 출처(사람 저작: oasst2·dolly·aya·SQuARe 등 / 허용 모델 생성: smoltalk2 Qwen3·YiSang·Magpie-Ko + 생성 모델 이름), 용도(되새김·지시·안전). 라이선스 표기가 카드와 논문에서 다른 것(YiSang)은 더 엄한 쪽으로.
2. **설정**(`recipes/police/config.yaml`): `sources.use` 에 새 키, 되새김 채널 비율·장르 상한(추가 검토 중)과 연결.

   2026-10-18 반입분의 1·2 는 **완료**(D2-0107): `sources.toml` 의 `hf_*` 13행(권리는 사람 결정 D2-0108 로 확정)과 `config.yaml sources.use` 13키. 1 의 예시와 달리 SQuARe 는 HyperCLOVA 생성 + 사람 주석이라 `llm_permitted` 로 적었다.
3. **Stack-Edu 본문**: 메타데이터(파일 id)만 있으므로, 본문은 데이터 카드가 안내하는 저장소에서 별도로 받아야 한다. 필요한 자격 증명과 예상 크기를 확인해 사람에게 묻고, 받으면 같은 절차로 반입.
4. **스캔**(data-engineer): 하위셋별 규모(토큰은 Qwen3.5 계수)·언어 비율·중복·우리 평가 원천과의 겹침(차단 목록 대상) — AI Hub 스캔과 같은 꼴로 `work/research/<날짜>_external_scan/`.
5. **문서**: `docs/data/corpus-intake-2026-10-17.md` 와 같은 꼴의 반입 보고서(**완료** — `corpus-intake-2026-10-18.md`), 장부에 결정 기록(**완료** — D2-0104), 데이터 계획(`data-plan-2026-10-17.md`)의 재료 표 갱신(남음 — 원천 등록과 함께).

## 8. 복원

목적지를 잃으면 `/DATA/raw-data-agent/<이름>/` 과 `_intake/members.tsv` 로 같은 명령(`run_all.sh` 의 해당 줄)을 다시 돌리면 같은 sha256 으로 복원된다. `raw-data-agent` 원본까지 잃으면 `source_manifest.json` 의 저장소 id·리비전 sha 로 다시 내려받는다.
