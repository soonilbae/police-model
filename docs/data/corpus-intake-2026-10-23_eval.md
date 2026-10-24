# 외부 평가 벤치 반입 결과 (2026-10-23, 게시판 22번)

> 작업: config `holdout.external_benchmarks` 7종(KBL·KCL·KMMLU-Redux·koifeval·kosimpleqa·KoBBQ·PAS)을 공식 출처에서 고정 리비전으로 내려받아 `corpus/eval/` 에 반입. 사람 승인 D2-0168 ②(2026-10-23 네트워크 사용 — 이 내려받기에만), 반입 시점 D2-0162 ⑥, 착수 조건 D2-0128 ④.
> 절차: `docs/data/external-intake-procedure.md` 그대로. 반입·검증 도구는 2026-10-18 판(`scripts/research/2026-10-18_external_intake/`, `2026-10-17_corpus_intake/verify_intake.py`)을 **고치지 않고** 재사용(`--manifest` 로 이번 계획 파일 지정).
> 이번 도구: `scripts/research/2026-10-23_eval_bench_intake/` — `plan.py`(목록 API 로 리비전·파일 고정), `download.py`(고정 리비전 URL 내려받기·검증), `manifest_md.py`(원본 MANIFEST.md 절), `inspect_benches.py`(문항 수·KoSimpleQA 두 사본 대조), `run_all.sh`(실제 호출 순서).
> 원본 `/DATA/raw-data-agent/<이름>/`(받은 뒤 `chmod -R a-w`), 계획 `/DATA/raw-data-agent/manifest.eval-2026-10-23.json`, 로그 `/DATA/raw-data-agent/_logs/download_eval_2026-10-23.log`, 작업 기록 `work/research/2026-10-23_eval_bench_intake/`.
> `/DATA/raw-data`·`/raid`·`/DATA/artifacts` 는 건드리지 않음(`/raid` 의 v1 사본은 읽어서 대조만). 내려받은 파일 안의 코드는 실행하지 않음 — 파싱은 `python -I` 로 저장소 스크립트만.

## 1. 결과표

| config 이름 | 원본 이름 | 공식 출처 @ 리비전(커밋일) | 목적지 | 라이선스 | 데이터 파일 | 바이트 | 문항(실측) | 분할 | 생성 출처 | 등록 행 |
|---|---|---|---|---|---:|---:|---:|---|---|---|
| KBL | `kbl` | HF `lbox/kbl` @`695653ba87affa2c3113896013179c81fc16786a`(2025-05-19) | `corpus/eval/KBL/` | CC BY-NC 4.0 | 68 | 8,538,846 | **3,456** = 지식 7과제 510 + 추론 4과제 288 + 변호사시험 4분야 2,658 | 저장소에 분할 없음(전부 평가) | 사람(변호사 검수·기출) | `bench_kbl` |
| KCL | `kcl` | HF `lbox/kcl` @`bdfe4f5eeb9bb38311ef9913ff3cc69512460113`(2026-01-12) + 저자 GitHub `lbox-kr/kcl` @`cdf9cb11` LICENSE.md | `corpus/eval/KCL/` | CC BY-NC 4.0(기출 부분 KOGL 1유형) | 2 | 9,239,606 | **452** = MCQA 283 + Essay 169 | test | 사람 | `bench_kcl` |
| KoBBQ | `kobbq` | HF `naver-ai/kobbq` @`ccb902a2209a9d79ef921a21d90b52711cbf4d2a`(2024-04-16) + 저자 GitHub `naver-ai/KoBBQ` @`0dd165ae` LICENSE | `corpus/eval/KoBBQ/` | MIT | 2 | 2,390,974 | **2,280**(평가용 표본) + 76,568(전체 표본) | test | 사람(설문 검증) | `bench_kobbq` |
| kosimpleqa | `KoSimpleQA` | 저자 GitHub `naver-ai/KoSimpleQA` @`1bdbb613c39973538239a161ea2425d763b25fe8`(2026-09-06) — 대조 사본 HF `bzantium/KoSimpleQA` @`f066b879730818258200b440e47ee5ce83e0b652`(2026-09-15) | `corpus/eval/kosimpleqa/` | CC BY 4.0 | 2 | 1,059,509 | **1,000**(원판) + 938(후속 판) | test(HF 카드) | 사람 | `bench_kosimpleqa` |
| koifeval | `IFEval-Ko` | HF `allganize/IFEval-Ko` @`54199e3801116897697babf341865741dcd06fc8`(2025-06-09) | `corpus/eval/koifeval/` | Apache-2.0(원 google/IFEval 을 따름) | 1 | 67,128 | **342** | train(저장소 표기 — 평가 전용) | ★ 프롬프트 GPT-4o 번역 + 사람 수정 | `bench_koifeval` |
| KMMLU-Redux | — | HF `LGAI-EXAONE/KMMLU-Redux` @`5ae54a20`(2025-07-15) | **받지 않음** | CC BY-NC-ND 4.0 | — | — | (카드 1K~10K) | test | — | 행 없음 |
| PAS | — | GitHub `Heedou/PASFramework` @`e40a885d`(2026-01-24) | **받지 않음** | **표기 없음** | — | — | — | — | — | 행 없음 |

- 데이터 파일 sha256 은 목적지마다 `_intake/members.tsv`(파일별), 원본 쪽은 `/DATA/raw-data-agent/<이름>/checksums.sha256`. 라이선스 사본 sha256 은 `sources.toml` 각 행 `terms_sha256`.
- 공급망 규칙(공개 14일 미만 리비전 금지): 모든 리비전이 14일보다 오래됨(가장 최근 HF `bzantium/KoSimpleQA` 2026-09-15 = 38일 전) — 직전 리비전으로 내릴 일 없음. `plan.py` 가 이 조건을 검사하고 어기면 멈춤.
- 내려받기: 표준 라이브러리 `urllib` 로 고정 리비전 URL(HF `resolve/<sha>`, GitHub `raw.githubusercontent.com/<repo>/<sha>`)만, 파일마다 크기 + LFS sha256(없으면 git blob sha1) 검증. 5종 98파일 + 라이선스 등 6개, 재시도 0, 약 20초.

## 2. 공식 출처 판단

| 벤치 | 근거 |
|---|---|
| KBL | 저자 회사 LBox 의 HF 조직 `lbox`. 저자 GitHub `lbox-kr/kbl` README 가 「Released the benchmark on the Hugging Face Hub」로 이 저장소를 가리킴(GitHub 쪽은 코드·논문 PDF 만). RAG 과제용 `lbox/kbl-rag` 는 받지 않음(7종 밖 — 필요하면 사람 결정). |
| KCL | 논문(arXiv 2512.24572) 초록이 `github.com/lbox-kr/kcl` 을 가리킴. 그 저장소는 코드만이고 LICENSE.md 가 데이터 배포처로 HF `lbox/kcl` 을 지정. |
| KoBBQ | 저자 조직 `naver-ai` 의 HF 저장소, 카드가 GitHub `naver-ai/KoBBQ` 를 저장소로 표기. GitHub 쪽 TSV(템플릿·설문)는 받지 않음 — HF parquet 두 개가 평가 표본. |
| kosimpleqa | 논문(arXiv 2510.18368) 초록이 `github.com/naver-ai/KoSimpleQA` 를 가리킴 → **정본 = 저자 GitHub**. NeMo-Skills(`NVIDIA-NeMo/Skills` `dataset/kosimpleqa/prepare.py`)는 HF `bzantium/KoSimpleQA` 를 읽음 — 이것도 받아 대조(§4), corpus 에는 들이지 않음(원본 `hf_bzantium/` 에만). |
| koifeval | 이름 `koifeval` 은 NeMo-Skills 의 벤치 이름(설계 검토 E6 의 출처). 그 `dataset/koifeval/prepare.py` 가 `allganize/IFEval-Ko` 를 읽음. |
| KMMLU-Redux | 논문(arXiv 2507.08924, LG AI Research) 저자 조직 `LGAI-EXAONE`. NeMo-Skills `kmmlu-redux` 도 같은 저장소. |
| PAS | 논문(arXiv 2601.03553, AAAI 2026 social good track, Lee·Kim·Kim — 고려대·경찰청) HTML 본문이 `github.com/Heedou/PASFramework` 를 가리킴. 「We release our data and prompt template」. |

## 3. 못 받은 것과 이유

- **KMMLU-Redux — 게이트 저장소**(`gated = auto`). 받으려면 HF 계정으로 로그인해 동의 양식을 내야 함: 이름·소속·이메일·용도(Research / Education / Other)·「비상업 용도로만 쓴다」 체크. 사람의 동의가 필요한 일이라 받지 않음. 게이트 없는 제3자 사본(`gsjang/KMMLU_Redux_MC` 등)은 공식 출처가 아니고 게이트를 우회하므로 쓰지 않음. v1 원본 보관소에는 `KMMLU`·`KMMLU-HARD` 만 있고 Redux 는 없음. **핵심 5종(D2-0128 ④)이라 이것이 없으면 파일럿 판정 착수 조건이 차지 않는다.** 사람이 동의하고 토큰을 주면 같은 도구(`plan.py` 의 `NOT_DOWNLOADED` 항목을 `BENCHES` 로 옮기고 인증 헤더 추가)로 1회 받는다 — 동의 조건이 비상업이고 ND(변형본 배포 금지)라 평가 전용과 맞음.
- **PAS — 라이선스 없음 + 지금 판에 데이터 없음.** 공식 저장소에 LICENSE 파일·README 표기가 없음(GitHub API license = null) → 평가 사용 허락을 확인할 수 없어 받지 않음(목록 API 만 봄). 또 최신 커밋(2026-01-24 「Delete Reference Answers directory」)에서 참조 답 파일이 지워졌고, 직전 커밋 `3b550332` 에만 `Reference Answers/Ref_Ans_v1.json`(961,690 B)이 있음(내용은 받지 않음). 저자가 일부러 내린 것일 수 있음. 데이터 원천이 경찰청 매뉴얼이라(우리 `police_manual` 과 겹침 — D2-0040) 받더라도 오염 분리 보고가 필요.

## 4. 데이터에서 본 것

- **KCL v1 사본 대조**: `/raid/Research/dsm/source/question_answer/kcl/` 의 parquet 2개는 이번 판(`bdfe4f5e`)과 sha256 같음(`ea60a973…`·`8b3d8ee4…`), README 도 같고 v1 내려받기 메타데이터의 커밋도 `bdfe4f5e`. 정본은 이번 반입.
- **KBL 문항 수**: 지식 510·추론 288 은 논문과 같음. 변호사시험은 2,658(민사 14년×70, 형사 14년×40, 공법 14년 558 — 2019년 38문항, 책임 2010~2023 14년×40). 2025년분 150(2025-05 커밋 「add 2025」)은 논문 뒤 추가 — 빼면 2,508(논문 2,510 과 2 차이, 원인 미확인). `benchmark_statistic.json`(통계 9행)은 문항이 아니라 등록 위치에서 뺌.
- **KoBBQ**: 카드 표 합계 76,048 과 `kobbq-all-test.parquet` 76,568 이 520 다름(원인 미확인 — 평가 도구 계약 때). 저자 평가 절차는 `kobbq-evaluation-test`(2,280).
- **KoSimpleQA 두 사본·두 판**: 저자 GitHub `kosimpleqa.json`(열 category·content·answer·url_0~4)과 HF `bzantium` `kosimpleqa.jsonl`(열 topic·problem·answer·urls)은 열 이름만 다르고 (질문, 답) 1,000쌍 다중집합이 같음. GitHub 의 `updated_kosimpleqa_with_trans.json`(2026-03-26, 938문항, id·answer_type·영어 번역 열 추가)은 원판에서 62문항이 빠지고 12쌍의 질문·답이 바뀐 후속 판 — 둘 다 반입했고 어느 판으로 잴지는 사람 확인(추천: 논문·NeMo-Skills 와 비교되는 원판 1,000).
- **IFEval-Ko**: 프롬프트가 **GPT-4o 번역**(카드). 원 IFEval 에서 대소문자 84·알파벳 빈도 28 과제 등을 뺀 342문항. 저장소의 lm-eval 채점 코드 `ifeval_ko/*.py`·`ifeval_ko.yaml` 은 원본에만 두고 반입·실행하지 않음(건너뜀 목록 `skipped:non-data`) — 채점은 평가 도구 계약 때 우리 코드로.
- 금지 모델 확인(`check_generators.py`, 절차 §5.5 — 평가 벤치는 참고): 5종 모두 레코드 모델 필드 없음·하위셋 이름 표지 0 → `ok`. 응답 열이 있는 kosimpleqa 1,938 답에서 금지 모델 자기소개 표지 0. IFEval-Ko 의 GPT-4o 번역은 카드에서만 드러나므로 이 검사로는 안 잡힘 — `sources.toml` 행에 적음.

## 5. 검증(절차 §5 — 목적지마다, 모두 통과)

| 목적지 | ① 개수 | ② sha256(목적지 = members = 원본 checksums) | ③ 압축·NFC·부산물 0 | ④ 읽기 표본·행 수 전수 | ⑤ 금지 모델 | ⑥ 원본 불변(전후 대조) |
|---|---|---|---|---|---|---|
| KBL | 68 = 원본 73 − 건너뜀·사본 5(members + skipped = 원본 전부) | 68/68 | 0 | 통과 · 3,465행(통계 9 포함) | ok | 변경 0 |
| KCL | 2 = 원본 8 − 6 | 2/2 | 0 | 통과 · 452 | ok | 변경 0 |
| KoBBQ | 2 = 원본 8 − 6 | 2/2 | 0 | 통과 · 78,848 | ok | 변경 0 |
| kosimpleqa | 2 = 원본 8 − 6(대조 사본 jsonl 1 포함) | 2/2 | 0 | 통과 · 1,938 | ok | 변경 0 |
| koifeval | 1 = 원본 15 − 14(채점 코드·그림 8 포함) | 1/1 | 0 | 통과 · 342 | ok | 변경 0 |

- 기록: 목적지 `_intake/` 의 `verify.json`·`intake_summary.json`(records)·`generator_check.json`·`raw_check_pre.json`·`raw_check_post.json`·`source_manifest.json`·`members.tsv`·`skipped.tsv`·`README.md`·카드·라이선스 사본(kosimpleqa 는 HF 카드도 `README.hf_bzantium.card.md` 로).
- 시작 조건 §1: 원본마다 `*.incomplete`·`.part` 0, `sha256sum -c` 전수 통과, `_download_status.json` complete, `MANIFEST.md` 에 이번 절(표지 `eval-bench-2026-10-23`), 디스크 여유 19 TB.
- 반입 뒤 corpus 데이터 파일 `chmod a-w`(D2-0105 ② 관례, 하드 링크라 원본과 같은 inode), corpus 안 zip·gz 0.
- 반입 도구 자체 검증: `selftest.sh`(합성 표본 + 음성 대조 8종) 전부 통과 — 도구는 10-18 판 그대로이고, 이번에는 원천이 작아(합계 22 MB) 반입 뒤에 재확인으로 돌림(`work/research/2026-10-23_eval_bench_intake/selftest/`).

## 6. 등록(`recipes/police/sources.toml` 끝 블록)

- 평가 전용 행 5개: `bench_kbl`·`bench_kcl`·`bench_kobbq`·`bench_kosimpleqa`·`bench_koifeval`(행 머리 주석에 config 이름). 권리 = 열린 결정 Q2-089 의 추천값 — `evaluate` allow, `store` allow([해석] 평가의 전제), `train`·`rag_index`·`serve_output`·`distribute` deny, 그 밖 미기재(= deny). **`pending_human_decision = true`**.
- `origin_method`: KBL·KCL·KoBBQ·kosimpleqa = human, koifeval = llm_assisted(사실은 GPT-4o 번역 — `hf_yisang_hq` 관례대로 계약 판 7(4d) 뒤 llm_prohibited + origin_model).
- 어댑터: 후보 이름 `bench_<이름>` — 평가 도구 계약 대기(tools/ingest/tool.toml [adapters] 에 없음, recipe.yaml 에 run 없음).
- config `holdout.external_benchmarks` 주석의 「반입 전 — 행도 아직 없음」을 이번 반입 상태로 바꿈(값은 그대로).
- 못 받은 KMMLU-Redux·PAS 는 행 없이 블록 머리 주석에 이유만.

## 7. 사람 확인이 필요한 것

1. **KMMLU-Redux 동의 제출**: HF 계정으로 동의 양식(비상업·연구 목적)을 내고 읽기 토큰을 주면 1회 받는다. 추천: 제출 — 핵심 5종이라 이것이 없으면 파일럿 판정을 시작할 수 없음.
2. **권리 값 확정(Q2-089)**: 5종 모두 「평가만 허용, 보관 허용, 학습·검색 색인·시연·재배포 금지」. 추천: 그대로 확정.
3. **koifeval(GPT-4o 번역)의 평가 사용**: 「GPT 유래 데이터는 쓰지 않는다」(D2-0068 ②)의 근거는 학습 쪽이라 평가만 하는 것은 범위 밖으로 볼 수 있음. 추천: 평가 전용으로 사용(학습 금지 유지).
4. **kosimpleqa 판**: 원판 1,000 과 후속 판 938. 추천: 원판으로 판정, 후속 판은 참고 보고.
5. **PAS**: 라이선스가 없어 받지 않음. 추천: 저자(연락처는 저장소 README)에게 평가 사용 허락과 데이터 위치를 문의, 답이 오기 전까지 보조 분석에서 뺌.

## 8. 복원

목적지를 잃으면 `run_all.sh intake`(원본 `/DATA/raw-data-agent/<이름>/` 에서 같은 sha256 으로 다시 하드 링크). 원본까지 잃으면 `manifest.eval-2026-10-23.json` 의 저장소·리비전으로 `run_all.sh download`(네트워크 — 사람 승인 필요).
