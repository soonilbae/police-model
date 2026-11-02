# pdf2md — PDF 텍스트층 → 쪽 정보를 지킨 Markdown(`md_docs`)

계약·근거: [`docs/tools/pdf2md.md`](../../docs/tools/pdf2md.md). 기계용 선언: [`tool.toml`](tool.toml)
(`[parameters]` 는 `pmodel_pdf2md.params:ConvertParams` 에서 생성 — 손으로 고치지 않음).

## 하는 일

원천 하나의 원본 파일 목록(`raw_files`)에서 PDF 변환으로 배정된 행(`convert = true`, `route = pdf2md`)을 골라,
파일마다 ① 바이트 확인 ② 쪽 판정(스캔·깨짐·투명 OCR 층 쪽은 빼고, 파일 전체가 OCR 로만 읽히면 변환하지 않고 표시)
③ 남은 쪽만 MinerU 에 텍스트층 방식으로 넘겨 쪽 구성을 받고 ④ **텍스트층에 있는 글자만** 남겨 병합(띄어쓰기 소실 쪽은
기하 재추출, 줄끝 위치 기록, 읽기 순서는 다시 정렬하지 않음) ⑤ 쪽 표식·쪽 지도·쪽 부속·블록 좌표를 담은 `md_docs` 를 냅니다.
OCR 결과는 쓰지 않습니다. 변환하지 않거나 실패한 파일도 레코드를 남기고 사유를 표시합니다(지우지 않음).

## 실행

**돌리는 법**: 운영자 차례·명령·「지금 되는지」의 정본은 [`docs/tools/pdf2md.md`](../../docs/tools/pdf2md.md) §0 입니다.
지금 되는 것은 사전 파일럿(`pmodel run pilot_pdf --run <원천> --sample files:<수>`)까지이고, 전체 변환(`convert_pdf`)은
PDF 원천의 원본 파일 목록이 생긴 뒤에 됩니다.

**전제**: 변환 엔진 환경의 첫 설치만 네트워크가 필요합니다. 엔진은 `unshare -rn true` 가 되는 기계에서만 돌고(외부 망과 끊긴 상태로),
표준 등급(standard)은 GPU 가 있어야 합니다.

**용어 한 줄 풀이**
- spine = 도구들을 잇는 얇은 공통 층(`pmodel` 명령, `packages/pmodel-core`)
- raw_files = 원천 파일 목록(경로·해시·변환 경로 표시 — ingest 가 만듦)
- md_docs = PDF·한글 문서를 쪽 표식이 든 Markdown 으로 바꾼 중간 산출물(문서 하나 = 원천 파일 하나, 실패한 파일도 표시한 채 남음)

아래는 spine 이 이 도구를 부르는 자리와 개발 점검 명령입니다(spine 실행 규약 protocol 1, 각 옵션 설명은 `--help`).

```text
python -m pmodel_pdf2md convert --params <params.json> --out <output_dir> --run-dir <run_dir> \
       [--corpus-dir <corpus_dir>] [--work-dir <work_dir>] [--precheck-only]
python -m pmodel_pdf2md digits --params <params.json> --out <output_dir> --run-dir <run_dir> \
       --corpus-dir <corpus_dir> [--work-dir <work_dir>] [--precheck-only]   # 계약 판 3: 변환 산출(md_in)과 원본(raw)을 견주어 쪽 숫자 재현율만 잼(CPU·판정 없음 — docs/tools/pdf2md.md §14.4)
python -m pmodel_pdf2md postcheck --artifact <산출물 디렉터리> --out <output_dir> [--corpus-dir <corpus_dir>] [--work-dir <work_dir>]
python -m pmodel_pdf2md toolspec [--check | --write | --sync-copies]   # --sync-copies 직후 `uv run --offline ruff format tools/pdf2md/src` 한 번 더(생성 사본 포맷)
python -m pmodel_pdf2md triage --corpus-dir <corpus_dir> --params <params.json> [--script ko|latin|other] <상대경로 …>
```

- `params.json` 은 파라미터를 **감싼 꾸러미**입니다: `{"params": {…ConvertParams…}, "outputs": {"md": "<산출물 이름>"}, "origin": {…},
  "recipe": {…}, "source_review": {…}}`(spine 이 attempt 마다 씀 — spine.md §5.4). triage 는 감싸지 않은 `{…ConvertParams…}` 도 받습니다.
- postcheck 의 `--corpus-dir` 는 선택입니다 — 주면 PDF 를 다시 읽어 텍스트층 대조(`text_layer_only`·`line_end_spaces`)까지 하고,
  주지 않으면 그 둘을 건너뛰고 결과의 `skipped_no_corpus_dir` 에 적습니다.
- 끝 코드: 0 성공, 1 데이터·계약 실패(postcheck), 2 시작 전 검사·입력·설정 실패. 결과는 `<run_dir>/status.json`
  (표본 실행 `--sample`·`--limit` 은 `status.sample.json`).
- 입력 방식 둘: 보통(`raw` = raw_files 산출물), 파일럿(`source`·`inputs`·`rights`·`pilot_selection` — 언제나 표본 실행).
  표본이 아닌 실행은 승인 값 `full_run_approval`(`D2-NNNN@<파일럿 표본 id 12자>`)이 같은 원천·등급·도구·엔진의 표본을 가리켜야 돕니다.
- 엔진: `engine = mineru`(엔진 환경 `envs/extract-gpu`, 네트워크 없는 이름공간) 또는 `fake`(시험·배선 점검용 결정적 가짜).

## 실행 문맥 env(정체성 밖)

| env | 뜻 |
|---|---|
| `PMODEL_CORPUS`·`PMODEL_OUTPUT`·`PMODEL_WORK` | spine 이 넣는 루트(인자가 앞섬). work 가 없으면 `<저장소>/work` |
| `PMODEL_PDF2MD_ENGINE_PYTHON` | 엔진 환경 파이썬이 규약 자리에 없을 때 |
| `PMODEL_PDF2MD_NO_ENGINE_CACHE=1` | 엔진 결과 캐시를 읽지도 쓰지도 않음(재현 확인 전용) |
| `PMODEL_PDF2MD_FAKE_FAULT` | fake 엔진 고장 손잡이(시험) |
| `PMODEL_PDF2MD_CRASH_AFTER=<k>` | 이번 실행에서 새 청크 k 개를 끝낸 뒤 끝 코드 75 로 죽음(재개 시험) |

## 모듈

묶음 A(PDF·판정·엔진): `model`·`pdfbytes`·`textlayer`·`triage`·`common_han`·`envcheck`·`engine/`.
묶음 B(병합·렌더·검사·산출): `params`·`toolspec`·`errors`·`meaning`·`merge`·`render`·`quality`·`labels`·`ledger`·`checks`·`run`·`cli`.
`_vendor/` 는 spine(pmodel-core)의 `manifest.py`·`keyindex.py`·`partial.py` 를 머리 두 줄과 함께 바이트 그대로 복사한 것입니다.
