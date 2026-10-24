---
name: pdf2md-tests
description: pdf2md 시험 묶음 구조(2026-10-23 게시판 24번)·가짜 저장소 사본 음성 대조·pdfium/띄어쓰기 함정 — pdf2md 시험을 고치거나 늘릴 때
metadata:
  type: project
---
파일: tools/pdf2md/tests/{fixtures/make_pdfs.py(+EXPECT.json 커밋), fixtures/make_raw.py, pdf2md_te_lib.py, conftest.py(full_run 세션 한 번), test_*_te.py, test_smoke.py}, 공용 오라클 packages/pmodel-testing/src/pmodel_testing/md_docs_oracle.py(hwp2md 와 공용 — 새로 만들지 말 것).

- 제품은 REPO_ROOT = src 의 네 단계 위 → 사본은 `make_repo()` 로 `<tmp>/tools/pdf2md/src` + containers/extract-gpu·LICENSES·types.toml 복사. 음성 대조는 env PDF2MD_TE_SRC 로 하위 pytest 전체가 사본을 씀(-m "not gpu and not network" 명시).
- 루트 venv 에 pypdfium2 가 없던 동안 `uv pip install --offline --target <scratch>/pdfium pypdfium2==5.14.0` + PYTHONPATH 로 돌림 → run_convert 는 바깥 PYTHONPATH 를 이어 붙여야 함.
- pdfium 은 /Count -1·0쪽에서 열기 실패해도 오류 코드를 안 씀(앞 파일 값 잔류) — count_negative fixture 로 순서 시험. 사용자 암호 표준 암호는 오류 4(5 아님).
- 띄어쓰기 탐지는 한글 어절 ≥ 30 — 소실 쪽은 줄 하나 = 어절 하나라 30줄 넘게 그려야 탐지됨. 제품은 느슨한 글자 상자라 0.1em 간격은 재추출 불가(계약 §10 기대와 어긋남, 보고함), 0.16em 은 됨.
- 「공백 글리프 정규화」 대조는 텍스트층과 엔진 글 양쪽(같은 _SPACE_GLYPH 표)을 꺼야 드러남.
- 빠른 묶음 pdf2md ≈ 30초(구현자 unit 포함, 부하 중), slow 15+22+2, census 는 실 corpus 400파일 수 분.

- 판 1.4 전체 실행 승인: run_convert(approve=True) 가 같은 파라미터 1파일 표본을 이름 `<name>-pilot`·**별도 work 자리**로 먼저 돌려 `D2-9999@<id12>` 를 채움(같은 work 면 엔진 캐시 적중이 본 실행 측정을 물들임; 죽기 손잡이 CRASH_AFTER 는 표본에 넘기지 않음). 시작 전 검사에서 멈출 시험은 approve=False(시간 절약).
- spine 종단은 저장소를 임시 자리에 **복사**(symlink 는 소스 digest 가 기준 밖이라 거부), pmodel.toml corpus_dir 는 실제 corpus 절대경로(읽기만).
- 제품 줄이 ruff format 으로 바뀌면 음성 대조 대상 글이 사라짐 — 한 줄짜리 대상으로 잡을 것.

- 가짜 엔진이 못 내는 엔진 출력(표 블록·다른 쪽 크기)은 `tamper_engine_cache()` 로 엔진 결과 캐시(json.zst + meta sha256·크기)를 고쳐 같은 work 로 다시 돌려 종단 시험.
- 판 1.6 sample_cap: 공통 파라미터에 100(제품 params.py 에 있을 때만). GPU standard 는 다른 세션이 GPU 를 잡으면 VLM 이 KV 캐시 음수로 못 뜸 — 재실행 전 nvidia-smi 확인.

**Why:** 다음 회차(4.0.12 재고정·파일럿)에서 같은 함정을 다시 밟지 않게. **How to apply:** 제품 줄이 바뀌면 negative_te 의 대상 글을 새 줄로(대조가 「대상 글 없음」으로 실패해 알려 줌). [[pdf2md-fixture-scout]] [[test-speed-split]] [[hwp2md-fixtures]]
