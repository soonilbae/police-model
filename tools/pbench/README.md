# pbench — 보존 ID 선고정(`ids`)·평가 묶음과 차단목록(`holdout`)

계약: [docs/tools/pbench.md](../../docs/tools/pbench.md)(지금 계약 판은 [`tool.toml`](tool.toml) 의 `contract_version` 이 정본), 공통 규약 [docs/design/vertical-slice.md](../../docs/design/vertical-slice.md).

```
python -m pmodel_pbench ids     --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_pbench holdout --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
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

## 구현 메모(구현 A, 2026-10-23)

- 모듈: `units.py`(ids — 단위 규칙 표·날짜 변환·연결 성분·표본 바닥), `holdout.py`(tier·정답 자리·차단목록), `norm.py`(norm-1),
  `articles.py`(조문 헤딩·적격 판정 — derive 와 바이트 같은 사본), `typechecks.py`(types 경계 검사 — derive 와 같은 사본),
  `_frame.py`(protocol 1·공통 precheck·샤드·commit — derive 와 같은 사본), `checks.py`(precheck·postcheck), `cli.py`.
- 설계 범위 안의 결정: ① 묶음 이름 `group:<성분 안 단위 열쇠 최솟값>`(판례 = 판례정보일련번호, 항목 = `<법령키>#<조>`) ② 원심 줄의 법원 = 첫 숫자 앞 글자(공백 제거·「고법→고등법원」「지법→지방법원」)와 **같음**으로 대조 ③ `case_links.court_mismatch` 는 번호만 같고 법원이 다른 판례 쌍의 수 ④ 여러 입력 parent 는 같은 역할 이름(`text`·`candidates`)을 되풀이 ⑤ 표본 바닥의 「경찰 소관」 갈래 = 경찰 소관이고 항목이 하나 이상 뽑히는 법령 ⑥ holdout 의 세 산출물은 같은 measures 를 가짐 ⑦ 외부 문항 task 이름 = `external:<subset>` ⑧ 재개(_partial)는 두지 않음 — 전체 원천 기준 수 분 안의 CPU 일이라 중단 시 처음부터(쓰기는 원자적이라 반쪽 산출물이 보이지 않음, `_tmp-*` 만 남음).
- 한계(typechecks.py 머리말): `pii.masking_applied` 의 재탐지 0 건은 돌리지 않음, 외부 QA 는 지문 없는 문항만.

## v1 에서 가져온 것 / 버린 것(D2-0054 — 읽은 것: dsm/pipeline/stages/s04_evalset/run.py, dsm/pipeline/dsm_core/blocklist.py)

| | 무엇 | 이유 |
|---|---|---|
| 가져옴 | 차단목록 2층(id 층 + 정규화 문자열 해시 층) | 출처 id 와 문장 둘 다 막아야 함 |
| 가져옴 | 「정규화 한 글자가 쓰는 쪽·읽는 쪽에서 갈리면 차단이 조용히 0」 교훈 → `norm_version` 을 blocklist.json 에 적고 소비자가 모르는 판 거부, `pbench.blocklist_covers` 로 파생 층 수를 문항 수 × 2 − 겹침 과 대조 | v1 사고 |
| 가져옴 | 버린 것도 고유 항목 기준으로 셈 → `key_collisions` | 옆칸과 단위가 다르면 뺄셈이 안 됨 |
| 버림 | 제목 휴리스틱으로 보존분 고르기, n-gram 슁글·짧은 텍스트 규칙(판 1 은 정규화 문자열 일치만), 계약 파일을 실행 때 읽기 | 고르는 규칙은 메타데이터·헤딩 구조만(설계 §4), 값은 params 로 |
