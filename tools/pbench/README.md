# pbench — 보존 ID 선고정(`ids`)·평가 묶음과 차단목록(`holdout`)·기준점용 개발 묶음(`holdout_dev`)

계약: [docs/tools/pbench.md](../../docs/tools/pbench.md)(지금 계약 판은 [`tool.toml`](tool.toml) 의 `contract_version` 이 정본), 공통 규약 [docs/design/vertical-slice.md](../../docs/design/vertical-slice.md).

```
python -m pmodel_pbench ids     --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_pbench holdout --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_pbench holdout_dev --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]   # 외부 문항만 — 시험 묶음 suite_main + 예시 풀 suite_pool + 차단목록(쓰지 않음), pbench.md §19
python -m pmodel_pbench overlap --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]   # 근접 중복 실측 표 overlap_profile(글 없음 — 사람 값 near_dup·giant_component_max_share 의 재료, pbench.md §20.1·§20.21)
python -m pmodel_pbench final   --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]   # 봉인 시험 묶음 0.1판(사람 저작 갈래) — 근접 중복 값(holdout.near_dup)이 있어야 돎
python -m pmodel_pbench final_gen --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]   # 생성 갈래 봉인
python -m pmodel_pbench postcheck <산출물 디렉터리> [--out <output_dir>]   # 기존 산출물 단독 재검사
python -m pmodel_pbench toolspec [--check|--write|--sync-copies]   # --sync-copies 직후 `uv run --offline ruff format tools/pbench/src` 한 번 더(생성 사본 포맷)         # [parameters] 생성·사본 대조
```

## 연구용 보존 목록(단계 `holdout_ids` 의 run `study`) — 표본 → 점검 → 승인 줄 → 전체

계약은 `docs/tools/pbench.md` §17, 승인 절차의 정본은 `docs/guides/사용자시나리오.md` 「승인하기」 절입니다. 이 run 은 표본 전용으로 잠겨 있어 승인 값 없이는 전체로 돌지 않습니다.

1. **표본**: `uv run --offline pmodel run holdout_ids --run study --limit <N>` — N 의 권장값은 설정 `holdout.study_sample_limit`. 입력은 승인된 전체 산출물(법령·판례·행정규칙 글, 도메인 문답, 옛 보존 목록·평가용 목록)입니다.
2. **점검**: 표본 산출을 데이터 점검으로 봅니다(단위 수지·평가용 목록과 겹침 0·원문 대조 등). 보고에는 문항 글을 싣지 않고 건수·번호만 적습니다.
3. **승인 줄**: `uv run --offline pmodel show --approval-lines holdout_ids` 가 `holdout.study_full_run_approval: D2-NNNN@<id 12자>` 꼴의 줄을 보여 줍니다(파일을 쓰지 않음). 사람이 결정 번호를 채워 그 줄을 이 기계의 `recipes/police/config.local.yaml` 에 붙입니다 — 붙이기가 곧 승인입니다.
4. **전체**: `uv run --offline pmodel run holdout_ids --run study` → 전체 산출을 점검한 뒤 `pmodel decide` 로 승인합니다.

- **새 표본을 만들면 승인 값을 고쳐 적어야 합니다.** 승인 값은 그 표본(그 표본을 만든 도구 코드 포함)에 묶입니다. 코드가 바뀌어 표본을 다시 돌렸다면 `--approval-lines` 를 다시 보고 새 결정 번호·새 id 로 바꿉니다.
- **옛 승인 값이 남아 있으면 상태 화면(`pmodel status`)은 이 run 을 「실행 가능」으로 보이고 실행 명령을 권하지만, 도구는 실행을 거부합니다**(오류 `full_run_not_approved` — 전체 실행 미승인). 화면이 아니라 승인 값의 id 12자가 가장 최근 표본 id 와 같은지로 확인하세요(화면 안내 고침은 다음 spine 회차 — D2-0318 ⑥).

## 기준점용 개발 묶음(`holdout_dev` — pbench.md §19, 2026-11-11)

- 입력 `external`(기출 qa 또는 KMMLU-Redux qa — 평가용 목록 `id-registry-eval-v0` 에 record 단위로 고정된 것만)·`registry`. 모듈 `devsuite.py`.
- 파라미터 `external_dev{task_by, pool_per_task}`(문항 task = `external:<원천>:<metadata.src.<task_by> 값>`, 필드가 비면 거부) 와 `exam_split{tune, gate, reserve}`(= config `holdout.polqa_split` 그대로 — `reserve` 는 읽지 않음).
  둘째는 기출용: **gate(봉인 후보)를 먼저 정해 어느 산출에도 싣지 않고** id 목록·sha256 을 `measures.json` 의 `pbench.dev.exam_split.gate_ids`·`gate_ids_sha256` 에만 남김 → tune = `suite_main`, 나머지 = `suite_pool`.
  첫째의 `pool_per_task`(일반 능력용)는 과제마다 묶음 n 개를 풀로 뗌(상한 ⌊묶음 수 ÷ 2⌋). 둘은 함께 줄 수 없음.
- **지문(2026-11-11 — pbench.md §19.10 「지문 접기」)**: 기출 문항 가운데 `prompt.context_mode ≠ none` 인 문항은 지문이 qa 가 아니라 같은 반입의 text 산출물(`qa_context` 문서)에 있다. 선택 입력 `context`(`text_jsonl`, 여럿 가능 — 레시피 `consumes.context`)로 받아 `doc_ref.doc_id` 문서를 시험 묶음·예시 풀 문항의 `question` 앞에 `{지문}` + 빈 줄 + `{질문}` 꼴로 접는다(지문 = NFC·앞뒤 공백만 뗌, 안쪽·질문은 그대로).
  지문이 필요한 문항이 있는데 `context` 입력이 없거나 문서를 못 찾으면 `input_invalid`(`inputs.context_docs` — 조용히 지문 없이 싣지 않음). 줄기+보기 열쇠·묶음·분할(gate·tune·풀)은 지문과 무관 — gate id 목록·sha256 이 지문 유무와 상관없이 같다(시험 PB-93·PB-96). 지문이 없는 입력의 산출은 바이트 불변.
  접은 지문 안에 정답 글이 든 문항은 타입 검사에 걸리므로 배정 뒤에 싣지 않고 센다(`context_dropped_answer_in_prompt`). 새 measure `pbench.dev.context_attached`·`context_missing`(0)·`context_docs`, postcheck `pbench.context_attached_recheck`.
- 최종 보존 원천(`final_heldout_sources`)이 입력에 있으면 거부. 묶음 = 같은 원천 안 같은 `group_id` ∪ 같은 원천 안 줄기+보기 열쇠가 같은 문항의 연결 성분 — 같은 질문이 gate·tune·풀 사이에 갈라지지 않음.
- **명령을 `holdout` 과 가른 까닭**: spine 은 레시피 run 의 `outputs` 키 집합 = 그 run 의 생산 역할 집합을 요구(R1)하는데 `[[produces]].when` 은 어댑터 이름만 받음. `suite_easy` 를 안 내고 `suite_pool` 을 내는 run 은 명령으로만 가를 수 있음.
  기존 `ids`·`holdout` 은 이 모듈을 거치지 않아 params·산출 바이트가 그대로(판 올림·`[compat]` 변경 없음 — 시험 PB-91).
- 표본(`--limit`) 실행: 분할 수에 닿지 못하면(`gate_total < gate_requested`) 그대로 측정으로 보고하고 거부하지 않음. 전체 실행은 적격 문항 ≥ gate + tune 이어야 함(`params.exam_split_feasible`).

## 구현 메모(구현 A, 2026-10-23)

- 모듈: `units.py`(ids — 단위 규칙 표·날짜 변환·연결 성분·표본 바닥), `holdout.py`(tier·정답 자리·차단목록), `norm.py`(norm-1),
  `articles.py`(조문 헤딩·적격 판정 — derive 와 바이트 같은 사본), `typechecks.py`(types 경계 검사 — derive 와 같은 사본),
  `_frame.py`(protocol 1·공통 precheck·샤드·commit — derive 와 같은 사본), `checks.py`(precheck·postcheck), `cli.py`.
- 설계 범위 안의 결정: ① 묶음 이름 `group:<성분 안 단위 열쇠 최솟값>`(판례 = 판례정보일련번호, 항목 = `<법령키>#<조>`) ② 원심 줄의 법원 = 첫 숫자 앞 글자(공백 제거·「고법→고등법원」「지법→지방법원」)와 **같음**으로 대조 ③ `case_links.court_mismatch` 는 번호만 같고 법원이 다른 판례 쌍의 수 ④ 여러 입력 parent 는 같은 역할 이름(`text`·`candidates`)을 되풀이 ⑤ 표본 바닥의 「경찰 소관」 갈래 = 경찰 소관이고 항목이 하나 이상 뽑히는 법령 ⑥ holdout 의 세 산출물은 같은 measures 를 가짐 ⑦ 외부 문항 task 이름 = `external:<subset>` ⑧ 재개(_partial)는 두지 않음 — 전체 원천 기준 수 분 안의 CPU 일이라 중단 시 처음부터(쓰기는 원자적이라 반쪽 산출물이 보이지 않음, `_tmp-*` 만 남음).
- 한계(typechecks.py 머리말): `pii.masking_applied` 의 재탐지 0 건은 돌리지 않음, 외부 QA 는 지문 없는 문항만(단 `holdout_dev` 는 `context` 입력으로 지문 문항을 받음 — 위).

## v1 에서 가져온 것 / 버린 것(D2-0054 — 읽은 것: dsm/pipeline/stages/s04_evalset/run.py, dsm/pipeline/dsm_core/blocklist.py)

| | 무엇 | 이유 |
|---|---|---|
| 가져옴 | 차단목록 2층(id 층 + 정규화 문자열 해시 층) | 출처 id 와 문장 둘 다 막아야 함 |
| 가져옴 | 「정규화 한 글자가 쓰는 쪽·읽는 쪽에서 갈리면 차단이 조용히 0」 교훈 → `norm_version` 을 blocklist.json 에 적고 소비자가 모르는 판 거부, `pbench.blocklist_covers` 로 파생 층 수를 문항 수 × 2 − 겹침 과 대조 | v1 사고 |
| 가져옴 | 버린 것도 고유 항목 기준으로 셈 → `key_collisions` | 옆칸과 단위가 다르면 뺄셈이 안 됨 |
| 버림 | 제목 휴리스틱으로 보존분 고르기, n-gram 슁글·짧은 텍스트 규칙(판 1 은 정규화 문자열 일치만), 계약 파일을 실행 때 읽기 | 고르는 규칙은 메타데이터·헤딩 구조만(설계 §4), 값은 params 로 |
