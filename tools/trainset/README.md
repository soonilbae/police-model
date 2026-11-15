# trainset — 결정적 학습 과제 변환과 검증기 묶음

계약: [docs/tools/trainset.md](../../docs/tools/trainset.md)(판 1.1 — 도구 계약 판 1), 공통 규약 [docs/design/vertical-slice.md](../../docs/design/vertical-slice.md).
검증기 정본: [packages/pmodel-verify](../../packages/pmodel-verify)(판 vf-2) — 이 도구는 `src/pmodel_trainset/_vendor/pmodel_verify/` 기계 사본으로 받는다.

```
python -m pmodel_trainset {build|verifiers|sheet} --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_trainset postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_trainset toolspec [--check|--write|--sync-copies]
PYTHONPATH=packages/pmodel-gen/src python -m pmodel_gen.devtools vendor sync --tool trainset --package verify --verify   # 검증기 사본 갱신
```

## 구현 상태(구현 회차 1, 2026-11-15)

- 돌아가는 명령: **`verifiers`** — 사본의 등록표에서 `verifiers.json`(판·사본 tree_digest·검증기 일곱의 이름-판·지문·DEPS·답 꼴·보상 갈래 별칭표·사전 검증 셋 결과)을 짓는다. 입력 없음, 결정적(두 번 돌려 content_id 같음).
- `build`·`sheet` 는 tool.toml 선언과 파라미터 모델만 있다 — 시작 전 검사 `params.implemented` 가 `param_value_not_implemented` 로 거부(구현 회차 2~5).
- 모듈: `params.py`(세 명령 합집합 + 명령별 모델) · `checks.py`(시작 전·사후 검사) · `bundle.py`(묶음 짓기·사본 대조) · `trainchecks.py`(판 1.1 이 types.toml 에 새로 둔 검사 이름의 구현 — 회차 2 부터 build 가 씀) · `cli.py` · `toolspec.py`·`errors.py`·`meaning.py`(생성물·사본) · `_frame.py`·`prepview.py`(derive·pbench·chunk 와 바이트 같은 사본) · `_vendor/`(spine manifest·keyindex 사본, 검증기 사본).

### 계약 초안과 다르게 둔 곳(설계 범위 안의 결정 — 계약 문안 갱신은 contract-designer 몫)

1. sheet 의 여럿 입력 역할 이름 `sheet_qa`·`sheet_clean`(초안 `qa`·`clean`) — spine 로더·계약 시험이 `[[consumes]]` 역할 중복을 거부하고(`spec.py` 「명령마다 다른 입력은 한 항목의 commands·action 표로」), build 의 `qa`·`clean` 은 하나짜리라 `many` 를 함께 둘 수 없다. build 쪽 이름은 계약 그대로.
2. measure `trainset.probes`·`trainset.sheet_rows`(초안 `verifier.probes`·`sheet.rows`) — 계약 시험이 measure 이름 앞머리 = 도구 이름을 요구.
3. sheet 입력(`statute`·`sheet_qa`·`sheet_clean`)의 권리 행위 = train(계약 「rephrase·qagen sheet 와 같은 값」의 선례가 아직 없어 보수 쪽).

## v1 에서 가져온 것 / 버린 것(D2-0054 — 읽은 것: `dsm/pipeline/stages/s12_reinforce/run.py` 보상 함수, `dsm/tools/harness/caseqa_score.py` 채점)

| | 무엇 | 이유 |
|---|---|---|
| 가져옴 | 답 표지의 **마지막** 출현만 읽음(v1 `_extract` 의 `rsplit`) | 앞에 늘어놓은 후보·생각을 보상에서 뺌 — `answer-line-1` 이 같은 규칙에 생각 구간 버리기를 더함 |
| 가져옴 | 조문 인용 F1(정밀도·재현율) | 조를 늘어놓아 재현율을 올리는 꼼수를 정밀도가 막음 — `set-f1-1`·`issue-1` |
| 버림 | 「답 없음」을 글 어디든 낱말이 있으면 형식 통과(v1 `any(a in text …)`) | 기권 낱말만 섞으면 형식 보상을 받음 — `mrc-1` 은 답 줄 전체가 고정 문구 `abstain-1` 일 때만 |
| 버림 | 관대 채점(나열 응답을 정답으로 봄)을 보상에 씀(v1 D-0597) | 나열이 보상이 됨 — 모든 검증기가 정확 일치·F1 만 씀(사전 검증 셋의 적대 항목이 잡음) |
| 버림 | 예·아니오 둘 다 쓰면 「아니오」로 읽음(v1 `canon_verdict`) | 한쪽으로 기운 꼼수 — `issue-1` 은 긍정·부정 둘 다면 0 |
| 버림 | 조문 정규화에서 법령 이름을 버림(v1 `canon_articles` = 「제N조」) | 다른 법령의 같은 번호가 정답이 됨 — `article-1` 열쇠는 「법령 이름|제N조」 |
