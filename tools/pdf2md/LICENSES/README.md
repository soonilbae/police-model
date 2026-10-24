# pdf2md 이 동봉하는 라이선스 원문 (docs/tools/pdf2md.md §6.3, D2-0163 ⑤)

- 원문 = 엔진 환경(`envs/extract-gpu`)에 설치된 배포판 dist-info 의 `licenses/` 그대로(바이트 복사). 사람용 사본은 `docs/licenses/extract-gpu/`.
- `INDEX.tsv`(`name version license sha256 file`)는 시작 전 검사 `env.engine_license` 의 기준이다 — 설치된 판의 라이선스 원문 sha256
  집합이 그 판의 행과 같아야 실행된다. **엔진 판을 올리면** 새 판의 원문을 여기 넣고(이 디렉터리를 새로 만드는 법: 판별 하위
  디렉터리에 dist-info `licenses/` 를 복사하고 INDEX 행을 다시 씀) 사람이 조건 변화를 확인해야 한다.
- MinerU Open Source License = Apache-2.0 + 추가 조건 셋 — 변환 결과로 외부 온라인 서비스를 열 때 MinerU 표기 의무를 다시 본다.
