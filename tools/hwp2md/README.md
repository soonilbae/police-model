# pmodel-hwp2md

HWP·HWPX·HML(rhwp v0.8.7)·DOCX·XLSX(도구 안 표준 라이브러리 판독기) → `md_docs`. 계약·근거는 [`docs/tools/hwp2md.md`](../../docs/tools/hwp2md.md),
기계용 선언은 [`tool.toml`](tool.toml)(`[parameters]` 는 `pmodel_hwp2md.params:ConvertParams` 에서 생성).

```bash
uv sync                                            # 저장소 루트에서(workspace member)
scripts/tools/build_rhwp.sh                        # rhwp 를 <work_dir>/tools/bin/rhwp 에 이 기계에서 빌드(처음 한 번, 네트워크 필요)
pmodel run convert --sample files:<층 몫의 합>     # 파일럿(표본 실행) 먼저 — 층 몫의 합은 config convert.hwp_pilot 주석
pmodel run convert                                 # 전체 — config convert.hwp_full_run_approval 에 승인 값(D2-NNNN@<파일럿 표본 id 12자>)이 있어야 시작 전 검사 통과
# 도구를 직접(개발용 — spine 이 만드는 꾸러미를 줌):
uv run --offline python -m pmodel_hwp2md convert --params <attempt>/params.json --run-dir <run_dir> [--precheck-only]
uv run --offline python -m pmodel_hwp2md postcheck --artifact output/hwp2md/<이름>/<id 12자>   # 산출물 단독 재검사
uv run --offline python -m pmodel_hwp2md toolspec --check   # ConvertParams·errors 사본·measures 이름 ↔ tool.toml
uv run --offline python -m pmodel_hwp2md show artifact=hwp2md/<이름>/<id 12자> doc=<문서 id>   # 문서 하나를 쪽 표식과 함께
```

경로(`corpus_dir`·`output_dir`·`work_dir`)는 인자 → env(`PMODEL_CORPUS`·`PMODEL_OUTPUT`·`PMODEL_WORK`) → `pmodel.toml` 순서.
엔진 자리는 `<work_dir>/tools/bin/rhwp` 하나뿐이고, 시작 전 검사가 판(`rhwp v0.8.7`)과 행동 대조 탐침(`src/pmodel_hwp2md/probe/`)으로
엔진을 확인한다(바이너리 해시가 기준 빌드와 다르면 알림만).

결과: `output/hwp2md/<이름>/<id 12자>/` — `documents/shard_*.jsonl.zst`(문서 1 = 고른 원천 행 1, 실패·빈 결과도 표시한 레코드),
`measures.json`(뜻은 `logs/measures_meaning.json`), `logs/timing.tsv`(파일별 변환 초)·`logs/engine_warnings.tsv`(엔진 경고·끝난 뒤 남아 끝낸 프로세스 수) — logs 는 content_id 밖.
전체 실행의 승인 값은 `logs/run_context.json` 의 `params_ignored` 에 남는다.
