# chunk — 조각 도구(구현 메모)

> 계약 정본은 [`docs/design/generation-common.md`](../design/generation-common.md) §G2(조각)·§G2.3(파일럿 표본 `chunk-sample-1`)·§G2.4(measures·tool.toml 초안). 이 문서는 **구현 회차(2026-11-12)** 가 적는 구현 절이다.

## 구현한 것

`tools/chunk/` — 명령 `split`·`sample`, 이미지 `pmodel/data-cpu`(메인 .venv), 결정적(`determinism = deterministic`, sample 만 시드). 공용 사본: `_frame.py`·`prepview.py`·`_vendor/*` 는 derive 와 바이트 같음, `mdsyntax.py` 는 derive `typechecks.py` 의 방언 함수 사본.

## 설계 범위 안의 결정(구현자)

1. 수준 표: 법령·행정규칙(`doc_kind`·`source` 가 law·admrul 로 시작) = article(`## `) → item(원문자 ①…) → paragraph → line → sentence. 그 밖 = paragraph → line → sentence. 상한 이하가 될 때까지 가장 굵은 수준부터 내려가고, 조각은 인접 덩어리를 상한까지 탐욕으로 묶음. `boundary` = 그 조각의 끝을 자른 수준(마지막 = `doc`).
2. 표·코드 울타리는 쪼개지 않고 상한을 넘으면 `oversize_block` 으로 셈(실데이터 매뉴얼 40 문서 표본: 조각 최대 5,500자 — 큰 표 하나. `chunk.max_chars` 를 지키지 못하는 조각이 있음을 알림).
3. `qa_context` 문서는 조각이 없음(장부 `qa_context`) — CPT 원천 문서가 아니므로. 제외 라벨은 `excluded_<이유>`.
4. **방언 위반 처리**: 학습 쪽 보기 글(prep 가 span 을 자른 뒤)이 이미 md-v1 위반(표 열 수 어긋남)인 문서는 실데이터에서 나옴. 조각이 새로 만든 위반만 postcheck 실패, 물려받은 몫은 `chunk.counts.dialect_flagged` 로 셈(데이터 결함이 파이프라인을 세우지 않게). **prep 쪽 확인 필요**: `police-manual-md-clean` 의 marks 로 자른 보기에서 표 구분 줄이 깨진 문서(예: manual1031.pdf).
5. sample 의 `limit` = 입력 조각을 id 로 정렬한 앞 N.

## v1 에서 가져온 것 / 버린 것(D2-0054)

v1 에 조각 모듈은 없음(v1 은 문서 통째로 재서술). 가져온 것: 「짧은 글은 거의 복사가 됨」 하한(500자)·판례 단위 분포 감시 아이디어. 버린 것: 문서 통째 입력, 상태 전이 계약.

## 시험

`python -m pytest tools/chunk/tests`(메인 .venv) — 덮음 성질(무작위 200 문서)·표·코드 보존·split 종단·재현(다른 루트에서 content_id 같음)·sample CK-06(시드 음성 대조: 시드 무시 대역을 진짜 postcheck 가 잡음)·CK-07(소관부처 필드 vs 제목 「경찰」)·공용 사본 일치.

## R-qg-crit 보강(2026-12-05 — sample 제외 둘 · 계약 generation-common §G2.3 ⑥ · respgen.md §35.27 ④·§35.29 ②·§35.30 ②)

- **무엇**: `sample` 에 선택 제어 입력 `exclude_chunks`(source_chunks 참조 하나 — 소비 역할 `exclude_chunks`, `carries_rights = false`, 산출 `parents` 밖 〔CR10〕)와 선택 파라미터 `exclude_doc_kinds`(목록). 층 대응(unmapped) 다음·다른 자격 검사(short·소관부처)보다 먼저 뺌 — 손실 장부 `dropped.excluded_chunk`·`excluded_doc_kind` · measure `chunk.pilot_sample.excluded{chunks, doc_kinds}`(주지 않은 쪽은 null) · 머리 `chunks.json` `sample.excluded{…, chunks_content_id, doc_kinds_list}` · 머리 `inputs` 에 `{role: exclude_chunks, content_id}`. 사후 검사 `chunk.sample_recompute` 가 제외까지 다시 셈. 제외 입력은 조각 id 만 읽음(글을 산출로 흘리지 않음).
- **판 1 바이트**: 둘 다 주지 않으면 `cli._params_for` 가 null 을 본문에서 빼고 장부·셈·머리 칸이 생기지 않아 산출이 직전 소스와 같음 → `[compat].commands = ["split", "sample"]`. 증거 = `tests/test_chunk_rqgcrit.py`(직전 소스 git archive 6ad1ba5 와 새 소스의 sample content_id 둘(전체·표본) 같음 · 음성 대조: 사본에서 표본 해시 접두를 바꾸면 갈림). `pmodel status`: chunk 여섯 단계(chunk·chunk_pilot·chunk_confirm·chunk_confirm2·chunk_cpt·chunk_qgen_pilot) 끝남 그대로.
- **설계 범위 안의 결정**: ① `exclude_chunks` 는 참조 하나(여럿 아님 — 확인 표본은 개발 표본 하나를 뺌) ② 셈 순서 = unmapped → excluded_chunk → excluded_doc_kind → short → ministry(한 조각은 한 사유) ③ 제외가 0 건이어도 셈 칸은 0 으로 둠(준 run 의 「재어 보니 0」) — 장부 dropped 는 기존 사유처럼 0 이면 키 없음.
- **시험**: `tests/test_chunk_rqgcrit.py`(4 — 판 1 골든 · 음성 대조 · 제외 둘(겹침 0 · 부칙 0 · 부모·권리 밖 · 셈·장부·본문 칸) · 사후 검사 다시 셈이 제외를 빼면 잡음).
- **레시피**(〔R-qg-crit-wire 2026-12-05〕): 실단계 `chunk_qgen_confirm`(run `confirm`) — `exclude_chunks` ← `art://chunk/qgen-pilot-chunks@v1`(개발 표본 판 고정) · `exclude_doc_kinds` ← config `qa.gen.rev2.exclude_doc_kinds` · 층·몫·씨앗 = `qa.gen.confirm`(respgen.md §35.30 ②). 개발 단계 `chunk_qgen_pilot` 은 두 칸을 주지 않아 판 1 그대로.

## QG-attr 보강(2026-12-05 — sample 선택 파라미터 `doc_head` · 규칙 `dochead-1` · 계약 respgen.md §35.32 ② · 구현 기록 respgen.md §42)

- **무엇**: `sample` 에 선택 파라미터 `doc_head`(bool). 준 run 만 md 렌더 문서(`metadata.render.renderer = prep.md`)의 표본 조각에 `metadata.doc_head{rule = dochead-1, title|null, authors[], basis ∈ first_heading|none}` — 같은 문서의 첫 조각(start = 0 · 표본 실행 limit 앞의 입력 전부에서 찾음) 글의 첫 비지 않은 줄이 `# ` 제목이면 끝 각주 표지(`*`·`숫자)` — 여는 괄호 바로 뒤의 `숫자)` 는 표지로 보지 않음)를 지우고 NFC · 6~120 코드포인트 밖이면 title null · 다음 비지 않은 줄이 2~4음절 한글 이름 꼴(이름 안 공백·`*`·`숫자)` 지움 · `ㆍ`·`·`·`,` 로 나눔 — 모든 조각이 이름 꼴일 때만)이면 저자 목록. 법령·행정규칙·판례(렌더 prep.md 아님)에는 칸 없음. measure `chunk.pilot_sample.doc_head{rule, md_docs, title, no_heading, out_of_length, no_first_chunk, authors, by_source}`(문서 단위). 사후 검사: `chunk.fields`(칸이 있어야 할 조각에만 · 꼴) · `chunk.sample_recompute`(doc_head 까지 다시 지어 바이트 대조).
- **판 1 바이트**: 주지 않으면 `_params_for` 가 null 을 본문에서 빼고 칸·셈이 생기지 않음 — `test_chunk_rqgcrit.SAMPLE_GOLDEN`(직전 소스 값) 그대로 통과 → `[compat].commands = ["split", "sample"]` 유지.
- **판독 재료(개발 시점)**: `pmodel_chunk.dochead.review_sample(rows, n, seed)` · `python -m pmodel_chunk.dochead <split 산출 디렉터리> [n=100] [seed=0]` — 제목이 없는 문서까지 포함한 md 문서에서 sha256(`dochead-review:<seed>:<doc_id>`) 순 앞 n 문서의 {doc_id, title, authors, basis, kind, head_lines(첫 조각 앞 다섯 줄)} JSONL + 끝줄 셈. data-engineer 가 「제목 확보 수 / n」 과 「확보분 가운데 첫 쪽 제목과 같은 수 / 확보 수」를 따로 셈(설계 리뷰 063622Z ③).
- **잰 값 ㉠**(kci-md-chunks 9f9cd4fcfd1d 첫 조각 22,958 문서): title 19,050 · no_heading 3,624 · out_of_length 284 · 저자 얻음 7,411(이름 아닌 낱말 66 — respgen.md §42.3 ④).
- **설계 범위 안의 결정**: ① 길이 밖 제목도 다음 줄 저자는 읽음(title null · basis none) ② 셈은 표본 조각이 속한 문서 단위(같은 문서 조각 둘이 뽑혀도 한 번) ③ `doc_head: false` 는 주지 않은 것과 같은 산출(칸 없음 — 본문 칸만 다름).
- **시험**: `tests/test_chunk_dochead.py`(2 — 규칙 단위 · 종단(첫 조각이 아닌 표본 조각도 머리를 받음 · 법령 조각 칸 없음 · 셈 · 사후 검사 · 주지 않은 run 칸 없음 · 칸이 있으면 안 될 때 chunk.fields 가 잡음 · 판독 재료 결정성)).
- **레시피**(설계자 배선 회차 몫): SFT 시범의 chunk sample 단계에 `doc_head: true`(설정 `qa.gen.rev3.doc_head`).

## R-qg-mass-a 보강(2026-12-05 — 새 명령 `select` · 규칙 `chunk-select-1` · 샤드 `shard-1` · 계약 generation-common §G2.5 · respgen.md §35.35 ⑤⑥⑦)

- **무엇**: 명령 `select` 하나에 꼴 둘. ⓐ 목록 고르기(입력 = split 산출 여럿) — ① 층(`strata`, 밖 = `unmapped`) ② rel-1 등급(`relevance` 덩이 · 판정기 `relgrade.Grader.grade(레코드, source)`)이 그 층의 `classes` 안(아니면 `not_in_class`) ③ `exclude_sets`(제어 입력 여럿 — `excluded_chunk`) ④ `exclude_doc_kinds`(`excluded_doc_kind`) ⑤ `per_stratum` null = 자격 전부 · 수 = 층마다 sha256(`pilot:<seed>:<id>`) 앞 N · 문서당 2(`not_picked`). short 는 빼지 않음. ⓑ 샤드(`shard_size`·`shard_index` 둘 다 · 입력 = ⓐ 산출 하나) — sha256(`shard:<seed>:<id>`) 오름차순 `[i·S, (i+1)·S)`, 레코드 바이트 그대로 + `select.shard` 만. 기록 칸 `metadata.chunk.select{rule, stratum, class, shard}` · 머리 `chunks.json.select{strata, classes, relevance_sha256, per_stratum, seed, shard?, total}` · measure `chunk.select`(다른 명령 null) · 사후 검사 `chunk.select_recompute`(입력에서 다시 골라 레코드 바이트·measure·장부 대조) + `chunk.lineage`(산출 조각 = 입력 조각 바이트 + select·doc_head 칸).
- **판정기 사본**: `pmodel_chunk/relgrade.py` 의 생성 구역 = mix `pmodel_mix/relmix.py` 의 `squash`·`field_value`·`Grader` 소스 그대로(+ 전역 `_WS` 줄 대조). `toolspec --sync-copies` 가 다시 쓰고 `toolspec --check`·단위 시험이 대조. 파라미터 모델 `Relevance`(Rel* 다섯)는 mix params 와 같은 꼴(별칭 `class`·`list` — 본문이 설정 글자 그대로: config 덩이 → 본문 왕복이 같음 ㉠).
- **판 1 바이트**: split·sample 의 산출 규칙은 그대로 — 새 measure 이름 `chunk.select` 는 measures.json(content_id 밖 — `_vendor/manifest.EXCLUDED_TOP_FILES`)에만 null 로 생김. `[compat].commands = ["split", "sample"]` 유지(select 는 새 명령이라 넣지 않음). 증거 = `tests/test_chunk_select.py::COMPAT_GOLDEN`(직전 소스 git archive 81bb533 와 새 소스의 split 둘 · sample 둘(제외 없음 / exclude_chunks·exclude_doc_kinds·doc_head) content_id 같음) · 음성 대조. 기존 `test_chunk_rqgcrit.SAMPLE_GOLDEN` 도 그대로 통과. `pmodel status` 전후 출력 같음(chunk 일곱 단계 끝남 그대로).
- **설계 범위 안의 결정**: ① 사유 순서 = 계약 ①~⑤ 그대로(등급 → 제외) — 그래서 개발·확인 표본 72 가운데 등급 밖 조각은 `excluded_chunk` 가 아니라 `not_in_class` 로 셈 ② 등급 없음(원천이 판정 표에 없음 — mix 의 `source_unassigned`)도 `not_in_class` ③ 손실 장부는 그 run 에 해당하는 사유만 칸이 있고 값 0 도 둠(꼴 ⓐ: unmapped·not_in_class 늘 · excluded_chunk·excluded_doc_kind 는 준 run · not_picked 는 per_stratum 을 준 run · 꼴 ⓑ: other_shard) ④ `classes` 의 층은 `strata` 의 층이어야 함(오타가 층을 조용히 0 으로 만들지 않게 — param_invalid) · `strata` 에 있고 `classes` 에 없는 층은 받음(파동 목록이 공용 층 표를 그대로 받는 꼴 — 그 층은 not_in_class) ⑤ 명령마다 다른 명령의 키를 주면 param_invalid(select 키를 split·sample 에 · sample 전용 키(police_ministries·chunks_per_stratum·confirm_share·exclude_chunks)를 select 에) ⑥ 꼴 ⓑ 의 머리 `select.seed` = 이 run 의 샤드 씨앗(층·등급 표·덩이 지문·per_stratum 은 목록 머리 값 그대로) ⑦ measure `chunk.select` 에 계약 칸 밖 `by_source{<원천>: {<등급>: n}}`(계약 어림 대조용)·`rule`·`doc_head?`(doc_head 를 준 꼴 ⓐ run) 을 더함 ⑧ 꼴 ⓑ 는 `strata` 를 읽지 않음(계약의 거부 목록에 없어 받기는 함 — 계약 질문).
- **판정기를 조각 레코드에 쓸 때의 차이 ㉠**: 조각은 정제 문서 `metadata` 가운데 render·doc_kind·doc_role·src·origin_* 만 옮김 → `metadata.extractor.tool` 규칙(행정규칙 첨부 → `admrul_attachment`)은 조각에서 맞지 않음. 승인 `admrul-hwp-md-chunks`(3a3da434b823) 348,850 조각은 `src` 가 비어 원천 기본 `unrelated` 로 감(mix 문서 판정은 `admrul_attachment`). 둘 다 파동 1 등급 밖이라 목록에는 영향 없음 — 계약 보고.
- **잰 값 ㉠**(샌드박스 출력 루트 — 승인 조각 산출 링크, 진짜 루트에 쓰지 않음): 파동 1 꼴(입력 law·admrul·manual·textbook·investigation-textbook 승인 판 다섯 · 층 표 `synth.generation.pilot.strata` · classes = 법령 core_law·police_law / 행정규칙 police_admrul / 매뉴얼·교재 police_docs · 부칙 제외) → **22,139**(core_law 1,069 · police_law 839 · police_admrul 2,747 · police_docs 14,370 + 2,958 + 156) · excluded_doc_kind 768 · not_in_class 192,597 · short 1,950 포함 · 12.5 초 · 최대 상주 약 1.95 GB · 두 번(강제 종료 뒤 재실행 포함) 같은 content_id. 1:1 소표본 꼴(승인 판 일곱 · 층마다 6 · exclude_sets 개발·확인 · doc_head) → 36(층마다 6) · excluded_chunk 60 · 입력 911,747 조각 · 43.9 초 · 최대 상주 약 7.0 GB. 샤드(목록 · 크기 2,000) → of 12 · s0 2,000(매뉴얼 65% · 행정규칙 13% — 목록 전체 65% · 12%) · s11 139 · index 12 는 param_invalid(`shard_out_of_range`).
- **v1 에서 가져온 것 / 버린 것(D2-0054)**: v1 에 대응 모듈 없음(`s08_select/cpt_pilot.py` 는 CPT 시범 학습 — 조각 목록 고르기가 아님). 가져온 것: v1 사고 「한글 집계 로케일 병합」 → 원천·등급 셈은 파이썬 `Counter`. 버린 것: 제목·내용 휴리스틱(판정자 = 원천 필드 — rel-1).
- **시험**: `tests/test_chunk_select.py`(11 — [compat] 골든 · 음성 대조 · 판정기 사본 대조 · 음성 대조 · 파동 꼴(자격·short 포함·장부·measure·부모·doc_head) · 결정성 · per_stratum·exclude_sets 둘 · 파라미터 오류 · 샤드 분할(빈틈·겹침 없음 · 바이트 그대로 · 범위 밖·거름 파라미터·목록 아닌 입력 거부) · 사후 검사 음성 대조(줄 하나 뺀 사본 → chunk.select_recompute)).
- **레시피**(설계자 배선 회차 몫 — 이 회차는 배선하지 않음): `chunk_qgen_qty`·`chunk_qgen_mass_w1`·`chunk_qgen_mass_w1_shards`(recipe.yaml 주석 초안 그대로 받을 수 있음 — 꼴 ⓑ 는 `seed`·`shard_size`·`shard_index` 만).
