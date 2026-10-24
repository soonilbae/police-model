# pbench — 보존 ID 선고정(`ids`)·평가 묶음과 차단목록(`holdout`)

계약: [docs/tools/pbench.md](../../docs/tools/pbench.md)(판 1), 공통 규약 [docs/design/vertical-slice.md](../../docs/design/vertical-slice.md).

```
python -m pmodel_pbench ids     --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_pbench holdout --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_pbench postcheck <산출물 디렉터리> [--out <output_dir>]   # 기존 산출물 단독 재검사
python -m pmodel_pbench toolspec [--check|--write|--sync-copies]         # [parameters] 생성·사본 대조
```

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
