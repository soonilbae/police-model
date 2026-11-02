---
name: reference-mechanical-checks
description: 계약·구현 감사 때 바로 돌릴 기계 대조 수단(계약 시험·spec strict 로드·방언 오라클)과 구현 감사에서 재현할 함정 목록
metadata:
  type: reference
---

감사 첫 단계로 손으로 읽기 전에 아래를 돌린다(2026-10-15 ingest 0단계 감사에서 유효했음).

- 계약 시험 전체: `cd <scratchpad> && PYTHONPATH=/DATA/police-model/packages/pmodel-core/src:/DATA/police-model/packages/pmodel-testing/src python3 -m pytest -q -p no:cacheprovider /DATA/police-model/packages/pmodel-testing/tests`
  - `test_spine_has_no_domain_vocabulary` 가 types.toml 주석까지 도메인 어휘를 잡는다(spine 원칙 위반 탐지기).
  - 구현 전 도구는 params_model·entrypoint·vendor 시험이 실패하는 것이 정상 — 선언 결함과 구분해 보고.
- 타입 사전 strict 로드: `pmodel_core.spec.load_types(strict=True)`, 폐포는 `boundary_checks(type)` ⊆ tool.toml `[[produces]].postcheck` 로 셈.
- 방언 독립 오라클 `packages/pmodel-testing/src/pmodel_testing/dialect.py` 의 STRICT_KINDS 는 types.toml `dialect.md_v1_syntax` 정의와 따로 놀 수 있다 — 방언 규약이 바뀌면 둘을 대조.
- 수치 검증용 기준선은 `work/research/<날짜>_<도구>_baseline/` (data-engineer 산출). 문서가 인용한 파일이 실제로 있는지도 확인.

**Why:** 같은 사실의 두 사본이 갈라지는 것을 감으로 읽어서는 못 잡고, 이미 있는 시험이 절반을 잡아 준다.
**How to apply:** 모든 감사의 「실재·원칙 위반」 축을 이 실행 결과로 먼저 채우고, 나머지 축만 스크립트로 센다. [[feedback-recompute-numbers]]

추가(2026-10-15 재감사):
- 수정 하나의 의미가 같은 파일 다른 줄에 옛 문구로 남는 일이 잦다(예: cache_ignore 를 고치고 [parameters] doc 은 옛말). 바뀐 개념 단어를 저장소 전체 grep 으로 다시 센다.
- 렌더 이스케이프 규약은 독립 오라클 dialect.py 의 정규식(ATX `^ {0,3}#{1,6}([ \t]|$)`, 울타리 `^ {0,3}` 들여쓰기)과 대조해야 빈틈이 보인다.
- 원천 데이터 전제는 직접 센다: data_prec/manifest.jsonl 의 법원종류코드는 174,185행 전부 빈 문자열이었다(결정 문서는 「법원·사건종류 코드 조인」). 조인 키는 parquet int64 ↔ jsonl 문자열.

추가(2026-10-15 재감사 2회차):
- 계약을 고친 뒤에는 이미 있는 구현(`tools/<도구>/src`)과 독립 오라클의 kind 이름을 같이 grep 한다 — 계약만 바뀌고 구현·오라클이 옛 정의로 남는 일이 반복됨(예: 판례 빈 본문 response_stub→empty_body, footnote vs footnote_ref).
- measure 이름 대조는 정규식에 숫자를 넣어야 한다(`[a-z0-9_]+`) — `attach_sha256_mismatch` 를 놓칠 뻔함.

추가(2026-10-15 ingest 구현 감사):
- 도구 시험은 `PYTHONPATH=core/src:testing/src:tools/<도구>/src` 로 돌린다. ingest 시험은 소스 트리의 fixture(corpus/·expected/)를 그 자리에서 재생성하므로, 첫 실행의 재현성 실패는 낡은 fixture 탓일 수 있다 — 한 번 더 돌려 구분하고, 그 자체를 시험 설계 비대칭으로 보고.
- 산출물 derivation_key 재계산은 manifest 의 `producer.engine_versions` 를 넣어야 맞는다(시스템 python 의 pyarrow 판이 .venv 와 다름). source_digest 는 `register.source_digest()`.
- 지워진 옛 산출물의 흔적은 `work/research/<날짜>_<도구>_recon/first_pass/*.json` 의 "artifact" 경로로 찾는다. `_next_version` 은 이름 디렉터리의 최댓값+1 이라 삭제하면 vN 이 재사용된다.
- 개발 shim(`cli.py --recipe`)이 공용 설정을 읽는지는 docstring 말고 코드로 확인(docstring 은 「안 읽음」, 코드는 config.yaml 을 읽었다).

추가(2026-10-15 재감사 3회차):
- 「git 제외」 주장은 루트 `.gitignore`(화이트리스트, tools/ 허용) + 하위 `.gitignore` 를 직접 열어 확인한다 — ingest `tests/fixtures/expected/*.jsonl.gz` 에 원천 문장 발췌가 있는데 제외 목록에 없었다.
- 렌더·enum 규칙을 바꾼 재선언에서는 tool.toml `contract_version` 이 올랐는지 본다(규칙 변경 후에도 1 그대로, 기존 산출물도 1).
- 단계 번호를 다시 매기면 `§4.1 ④` 같은 원문자 참조와 §10(v1 이식 표)·§11(구현 메모)에도 옛 번호가 남는다 — `정규화 [0-9]` 와 `§4.1 [①-⑨]` 를 같이 grep.
- measure null 규칙 같은 「값의 뜻」은 이미 있는 산출물 measures.json 으로 대조하면 줄 주석 잔재(「admrul 외 0」)가 구현과 함께 드러난다.

추가(2026-10-15 재감사 4회차):
- 표 행 안의 `|` 를 센다(파이썬으로 비이스케이프 파이프 수 = 머리 행 수인지). open.md Q2-039 권고문의 「 | 」 가 표 칸을 하나 늘렸다.
- tool.toml `contract_version` 은 구현 상수(register.py `CONTRACT_VERSION`)와 두 사본 — 대조 시험이 없어 2 대 1 로 갈라졌다.
- measure null 규칙은 「어느 measure 가 raw 쪽·문서 쪽인가」 분할이 선언되지 않으면 구현이 제멋대로 고른다 — 분할 목록 유무부터 본다.
- ㉢ 수치가 인용한 경로(work/research/…recon)에 그 지표가 실제로 있는지 열어 본다(없으면 가까운 지표로 재계산해 보고).

추가(2026-10-15 재감사 5회차):
- 「예외는 N개」「닫힌 목록」 문장은 같은 절에 새 변환(꼬리표 빼기·`\|`·빈 줄 제거)이 생겨도 갱신되지 않는다 — 닫힌 목록 문장을 보면 같은 절의 변환을 전부 세어 대조.
- 시험이 선언 목록을 읽지 않고 접두사 규칙으로 흉내 내는 경우가 있다(예: raw 쪽 measure 를 `raw_/input_/attach_` 로 추정) — 선언에 목록이 생기면 시험이 그 목록을 읽는지 grep.

추가(2026-10-15 재감사 6회차 — 계약 v2·판 장부):
- 「다시 돌리면 새 산출물」 주장은 derivation_key 입력과 대조한다. params 밖 값(resolved_config 의 source_review 등)은 by_key 캐시가 옛 산출물을 돌려주므로 새 산출물이 안 생긴다.
- content_id 에 들어가는 파일(resolved_config 머리: argv·레시피 sha)에 params 밖 바이트가 있으면 「같은 derivation_key → 같은 content_id」가 깨진다 — 호출 경로(--recipe vs --params)별 머리를 코드로 비교.
- 「닫힌 키 목록」은 실제 산출물 파일의 최상위 키 집합을 스크립트로 뽑아 대조(re_run_tool 이 목록 밖, origin 없음).
- 이름 문법은 설계 문장(§6.6)과 spine check_name 정규식, 도구 source pattern 을 같이 본다.
- logs/ 안의 「편의 사본」(measures_meaning.json)도 정본과 갈라진다 — 산출물 logs 를 열어 정본 주석과 대조.
- 규칙 판(MANIFEST_RULES_VERSION)을 올린 뒤에는 옛 산출물에 현재 validate_manifest/verify_dir 을 돌려 본다(옛 판이 불합격이 됨).
- 앞선 감사 보고는 파일로 남지 않는다 — M/B/A 번호의 본문이 필요하면 조율자에게 목록을 받거나 제목으로 추정했다고 밝힌다.
- tools/<도구>/src 의 어떤 바이트(주석·_vendor 포함)를 고쳐도 source digest → derivation_key 가 바뀌어 전량 재생성. 고칠 순서에 「묶어서 한 번에」를 적는다.

추가(2026-10-15 재감사 7회차 — ingest 계약 판 3):
- 수지 공식(closure)을 바꾸면 다른 절의 옛 공식 문장을 `= 읽은 레코드`·`레코드마다` 로 grep — ingest.md §3(문서 id 규칙)·§8 에 옛 3항 공식이 「항상 성립」으로 남았다.
- 사용자 문서의 「지금 판에서 되는 것」 상자는 계약이 아니라 구현(`grep -rn <새 파라미터> tools/<도구>/src`)과 대조한다 — 계약만 바뀐 기능이 「되는 것」에 올라갔다.
- 실행 시점 메시지(tool.toml [errors] recovery·errors.py)에 에이전트 역할 이름(tool-builder 등)이 들어가면 D2-0021 위반 — 주석보다 먼저 본다.
- 「박스문자」처럼 문자 집합이 세 곳(문서 예시·코드 set·types.toml 유니코드 범위)에 있으면 범위 − 코드 set 을 corpus 에서 직접 센다(혼합 굵기 모서리 ┍┑┕┙ 등이 빠져 있었음).
- 설계 §7 의 sources.toml 「예시」 블록은 실제 sources.toml 결정(권리 값)과 갈라지기 쉽다 — 권리 결정이 바뀌면 같이 본다. config.yaml 에 권리 값 사본 키(소비자 없음)가 생기는지도 본다.

추가(2026-10-16 ingest 회차 2 선언 감사 — 계약 판 4):
- spine 도메인 어휘 탐지기(`pmodel_testing/static.py` DOMAIN_VOCAB)는 「판례|죄명|polqa|치안|법령|경찰」만 본다 — `별표|부칙|조문|행정규칙|현행여부` 와 도구 내부 이름(`boxtable.py`)을 types.toml 에 직접 grep 해야 잡힌다.
- 「검사의 정확한 정의는 tool.toml 줄 주석」이라고 문서가 선언하면, 규칙 변경(울타리 정의 등) 뒤 tool.toml 주석이 옛 정의로 남아 정본이 문서보다 좁아진다 — 바뀐 정의를 쓰는 검사 이름마다 tool.toml 주석을 대조.
- 계약 변경 작업 목록(ingest.md §11 인용 상자)은 도구 코드만 적고 독립 오라클(pmodel-testing/dialect.py)을 빠뜨린다 — 오라클 정규식도 같이 grep.
- content_id 에 드는 고정 문자열(resolved_config 재실행 머리 `pmodel run <단계> --recipe resolved_config.yaml`)은 아직 없는 CLI 의 인자 뜻을 굳힌다 — §5.3 명령 정의·shim 인자 뜻과 대조.
- `toolspec --check` 를 돌리면 도구 안 사본(meaning.py·errors.py)과 tool.toml 차이가 한 줄로 나온다(종료코드는 0 일 수 있음 — 출력 문자열로 판정).

추가(2026-10-16 2차 — 규칙 판 5·산출물 대조):
- 산출물 대조 스크립트 꼴: validate_manifest·verify_dir·read_resolved_config + measures 키 = tool.toml names + 쪽별 null 이 닫힌 목록과 같은지 + measures_meaning 의 names 값 = tool.toml 줄 주석(공백 무시 비교) + run_context 필수 키·check_path_origin. 6개를 한 번에 돌리면 1분 안.
- 명령 꼴을 바꾸면(예 `pmodel tool <도구> <명령>`) 같은 절의 다른 문장·사용자 시나리오 예시에 옛 꼴이 남는다 — `pmodel tool ` 로 저장소 전체 grep.
- `python -m pmodel_core.retire` 실행은 auto mode 분류기가 「공유 자원 변경」으로 막는다(읽기 전용이어도) — 은퇴 점검은 코드 읽기로 대신하고 보고에 미실행을 적는다.

추가(2026-10-16 ingest 계약 판 5 — QA 기록 선언 감사):
- 「기본값 unknown(사람이 채울 때까지)」 × 「unknown 이면 제외」 규칙을 곱해 본다 — origin_method 11원천 전부 unknown + prep unknown_origin 제외로 결정(사람 저작 QA 활용)이 통째로 무효가 되는 구성이었다.
- 「필드 없음 = 허용값(corpus)」 기본 규칙은 변환·파생 경로(training_jsonl.plain → text_jsonl, plain_render 감쇠 blend)로 새는 구멍이 된다 — 기본값 규칙을 보면 그 타입으로 convert_to 하는 타입을 grep.
- 설계자의 [해석] 예외는 그 문서가 선언한 판정 규칙(예 「배포 구조」)에 원천 실물을 대 본다 — RAG `contents[{text, QA}]` 와 MRC `paragraphs[{context, qas}]` 가 같은 모양인데 하나만 corpus 였고, types 의 embedded ⇒ qa_context 검사와도 충돌.
- 산출물 선택성(optional 산출물)이 생기면, 그 산출물에 매단 수지 검사·measure 쪽(side)이 「그 산출물을 안 내는 어댑터」에서 어디로 가는지 본다(rlhf·trustbench 의 레코드 수지·records_* 가 사라짐).
- spine 검사 정의에 인스턴스 층 특수값(qa_id_fields 의 subset = "all")이 빠지면 독립 구현이 문자 그대로 비교해 공허하게 통과한다 — sources.toml 주석의 특수값을 types.toml 정의와 대조.
- format 닫힌 목록 ↔ sources.toml location 확장자를 실제 glob 으로 대조(019 원천 XML 18,000개가 format 목록에 xml 이 없어 other).

추가(2026-10-16 QA 계약 재감사):
- 검사 정의를 고치면 같은 타입 항목의 머리 「필드 규약」 주석(types.toml)과 ingest.md §2.4 postcheck 표의 **이웃 행**이 옛 정의로 남는다(prompt 비지 않음 무조건 / record_document_closure 등식). 검사 이름으로 grep 해서 정의 문장을 전부 나란히 본다.
- flag·enum 개명 뒤에는 config.yaml 의 「읽는 쪽: …면 quality_flags <이름>」 주석도 grep(unknown_origin ↔ llm_assisted_origin 이 갈라졌었음).

추가(2026-10-16 ingest 회차 3·spine 회차 감사):
- 계보 대조: 원천마다 `output/_runs/register/<원천>/status.json` 의 raw·text·qa 짝과 각 manifest `parents` 를 스크립트로 맞춰 본다. 같은 content_id 에 정착하면 manifest(parents 포함)는 첫 실행 것이라 status 짝과 갈라진다(016 qa → 옛 text). 은퇴 점검은 `retire.retire_check(Path(output), 전체 content_id)` 를 파이썬에서 부르면 막히지 않고 돈다(12자 id 는 ValueError).
- 다른 도구의 parent 는 resolved_config 의 art 참조(content_id)로 정체성에 들지만, 같은 실행 안의 parent(raw→text→qa)는 어디에도 안 든다 — 이 비대칭이 계보 문제의 뿌리.
- 「params_hash 가 달라지니 X 를 채우지 않는다」 류 근거는 pydantic 기본값이 model_dump 에서 어차피 채우는지 resolved_config 본문으로 확인(rights 7개가 이미 다 들어 있었음).
- 「구현이 정한 것」 표와 장부 행의 ①~⑪ 은 행 단위로 짝지어 본다(표 14행 ↔ 장부 11항, 서로 없는 항목이 있었음).
- tool.toml 머리의 「절 소유자 목록」에 없는 절([adapters])과 그 사본(params.py PRODUCES_*·IMPLEMENTED_ADAPTERS, [errors] recovery 문장 안의 어댑터 나열)에 대조 시험이 있는지 grep.
- 비율 안의 비율은 곱해서 결정값과 대조(일반 30% 중 안전 5% = 1.5% ↔ D2-0068 「SFT 전체의 3%」).

추가(2026-10-16 회차 3 감사 후속 선언 감사 — 계약 판 6):
- 감사 중에도 다른 에이전트가 파일을 고친다 — 시작·보고 직전에 `ls --time-style=full-iso` 로 mtime 을 찍고, 바뀐 파일의 지적 항목은 다시 grep 한 뒤 보고(설계 §6.6 「같아야」 지적이 감사 도중 고쳐졌음). 보고에 기준 시각을 적는다.
- 새 sources.toml 키(예 origin_model)는 「spine 쪽 요구」라고 주석에만 적히기 쉽다 — `config.py` SOURCE_PASSTHROUGH·SOURCE_ENTRY_KEYS, spine.md §4 R 표, 설계 §6.6 두 곳(run_context origin·레시피 배선), ingest.md §2.2 origin 목록을 같이 grep.
- 구성표의 한 칸(안전 5%→10%)만 바꾸면 합이 100 을 넘는다 — 비율 표는 고친 뒤 열 합을 다시 더한다(공개 코퍼스 조사 ③-1 이 105%).
- 「계약 판 N」 일괄 치환 검사: 수식어별 Counter → 렌더 판·규칙 판 자리 확인 → 옛 산출물 번호 문장은 manifest `contract_version` 과 `_versions.jsonl` version 을 대조(같은 수인지 ㉠).

추가(2026-10-16 3차 — 재생성 회차 재감사):
- `read_resolved_config` 는 `{rules_version, tool, command, body}` 를 돌려준다 — `lineage_problems(parents, rc["body"])` 로 넘겨야 함(통째로 넘기면 pir={} 로 조용히 통과).
- 「선언 — 구현은 후속」「아직 반영 전」류 문구는 구현이 끝난 뒤 tool.toml 머리·[parameters] 위·ingest.md 머리·§1 표·§2.3·sources.toml·recipe.yaml·설계 §6.6 에 흩어져 남는다 — `아직|후속|더할 것|반영 전` 을 한 번에 grep.
- 결정이 「근거」를 정정하면(D2-0072 ⑧ 처럼) 옛 근거 문장이 spine.md·코드 docstring 에 남는다 — 정정된 근거의 핵심어(params_hash·7개)로 grep.
- 비율 구성표는 직접 더한다(status.md 35+25+10+25+10=105, 「한:영 70:30」 은 실제 55:35).
- provenance_class 는 타입 단위 고정이라 원천 단위 생성 출처(origin_method=llm_*)와 갈라진다 — pbench forbid synthetic 이 LLM 생성 QA 를 못 거름.

추가(2026-10-16 C 급 문구 정리 감사):
- 항목을 덧붙인 문장은 그 안의 개수 단어(「두 경우」「세 경우」「N종」)를 다시 센다 — artifact_check_failed 회복 문구에 ③ 을 붙이고 「두 경우가 있습니다」가 남았음.
- 문서가 「정본 X」라고 가리키면 X 를 먼저 연다 — ingest.md 가 정본으로 가리킨 spine.md 은퇴 절이 끝 코드 0~3·「막지 않음」으로 남아 있었음.
- 자원 임계값(메모리 GB 등)은 장부 D2 본문과 README 측정 표가 따로 논다(D2-0073 ⑧ 17 GB vs README 20 GB). `grep -rn "[0-9]+ GB"` 로 전 저장소 대조.
- 「재감사 N1/N2」 같은 검토 번호는 docs/reviews 에 파일이 없을 수 있다 — 참조처 실재를 확인.

추가(2026-10-17 D2-0077 반영 감사):
- `uv run --offline pytest packages` 는 tools/<도구>/tests 를 포함하지 않는다 — 선언(sources.toml 등)을 바꾼 변경은 도구 시험도 따로 돌려 본다(`uv run --offline pytest tools/ingest/tests -q`).
- 행 단위 문자열(basis_note)에 「덧붙이기」로 정정하면 같은 문자열 앞부분의 낡은 문구가 남는다(예: terms_sha256 은 채워졌는데 basis_note 첫머리 「약관 원문 확인 전 잠정값」). 덧붙인 필드는 처음부터 끝까지 다시 읽는다.
- 개념 정의(예: origin_method unknown)가 바뀌면 같은 정의의 사본을 types.toml(두 타입)·tool.toml 파라미터 doc·params.py doc·도구 문서 §2.2/§2.3·config 주석까지 grep 으로 센다. 파라미터 doc 은 코드(params.py)와 짝이라 선언만 고치는 변경에서 빠지기 쉽다.
- 결정 번호를 인용한 문장은 장부 항목 본문에 그 내용이 실제로 있는지 대조한다(예: 「D2-0077 ⑤」를 근거로 단 안건이 장부 ⑤ 에 없음).

추가(2026-10-17 D2-0078 새 6종 선언 감사):
- 「의도된 실패 N건」이라는 보고는 믿지 말고 도구 시험 전체를 돌려 센다. 그 변경을 되돌린 사본(scratchpad 에 packages·recipes·tools/<도구> 복사, PYTHONPATH 를 사본으로)에서 다시 돌리면 기존 실패와 이번 변경 탓이 갈린다(4건 「의도」 뒤에 무관한 기존 실패 3건이 숨어 있었음; 사본에서는 hygiene 시험이 git·LICENSE 부재로 실패하는 것이 정상).
- 설명서 쪽 번호 대조: HWP 변환 .md 는 `## 쪽 N`, PDF 변환 .md 는 `<!-- page N -->` 로 쪽을 나눈다. 인용 낱말을 쪽별로 찾아 basis_note 의 「쪽 N」과 맞춘다. sha256 은 corpus/aihub/data-doc/<키>/ 원본을 직접 sha256sum.
- sources.toml id_fields·qa_id_fields 의 field 는 정의상 「metadata.src 의 키 이름」(types.toml source_identity) — 점 경로(`FileInfo.filename`)·배열 경로(`a[].b[].c`)가 새로 나오면 문법이 어디에도 정의돼 있지 않은지 본다.
- tool.toml 안에서도 사본이 있다: `[adapters]` implemented+reserved 와 `[parameters].adapter` enum — 한쪽만 고치면 같은 파일 안에서 갈라진다.

추가(2026-10-17 D2-0080 71748 전체판 반영 감사):
- 규모 표는 「글자 × tok/글자 = 토큰」 을 곱해 본다 — peS2o 「13.33억 자」는 scan.json chars 13,333,404,201(=133.3억)의 10배 단위 오류였고(토큰 29.7억은 맞음), Gutenberg 「94.1억 자(중복 포함)」는 실제 고유분(중복 포함은 113.2억). 수치 정본은 `work/research/<날짜>_<주제>/scan.json`, 원천 행은 `rows.parquet`(system python3 에 pandas 있음, .venv 에는 없음).
- 열린 Q2 의 추천이 「지금 상태」처럼 문서에 적히는지 본다 — config 현재 값(qa.rlhf_preference = RM 선호 허용)과 corpus-review·qa-utilization 의 「Q2-069 전 등록만」이 갈라졌다. 긴장은 그 값을 가진 키 줄 주석에도 있어야 한다(선언 한 곳에만 적고 키 줄에는 없었음).
- 새 반입이 옛 Q2 의 전제를 해소하면(전체판 재신청) 그 Q2 행·status.md 「완료」 행의 옛 수치(1/10)가 남는다 — 해소된 사실의 핵심어로 open.md·status.md grep.
- 결정 장부의 「config 후보 키」 문구(절 이름)는 실제 config 자리와 대조 — 설계자가 자리를 바꾸면(prep.→clean.) 장부·조사 문서가 옛 자리로 남고, 설계자 결정 행(D2-00xx 설계 범위)이 빠지기 쉽다.

추가(2026-10-17 D2-0082 반영 감사):
- sources.toml 의 권리 값이 바뀌면 이미 있는 `output/ingest/<원천>-*/<id>/manifest.json` 의 rights 와 resolved_config 의 source_review.pending_human_decision 을 대조한다 — spine 의 STALE 표시가 아직 없어 옛 권리로 만든 산출물이 조용히 남는다(rag_index allow → poc_only 때 6개).
- 「학습만」 같은 권리 문구는 격자 전파(carries_rights 최솟값)로 읽어 본다 — 학습 데이터의 evaluate·serve_output 을 deny 로 두면 그걸로 학습한 checkpoint 의 평가·시연까지 막힌다. 권리(행위 값)와 쓰임(config) 중 어느 쪽 말인지 장부 문구가 모호하면 그 자체를 보고.
- 「권리 미결」「Q2-0NN 전」 같은 낡은 상태 문구는 python re 로 센다(셸 grep 의 {0,80} 은 C 로케일에서 바이트라 한글을 놓침).

추가(2026-10-17 설명서 2·3차 반영 감사):
- 용도 어휘가 셋이다 — sources.toml 권리 행위(train·evaluate…), types.toml `clean_qa_jsonl.enums.allowed_uses`(sft·rl·preference·bench), config 예외 키. 같은 키 이름(`allowed_uses`)에 다른 층 어휘가 들어가는지 대조.
- 「human 만」 류 사람 결정을 등급 유도 규칙으로 옮길 때 `unknown → human` 같은 묶음이 끼어든다. sources.toml 의 origin_method 값별 행 수를 tomllib 로 세서(unknown 행이 114 하나가 아님 — 023·민원 2종) 문장과 대조.
- `test_spine_has_no_domain_vocabulary` 는 원천 이름(「신뢰성 벤치」)·레시피 키(`qa.trustbench_exception`)를 types.toml 주석에서 잡지 못한다 — 손으로 grep.
- llm_permitted 의 정의는 「생성 모델 약관 허용을 사람이 확인」. 조율자 결정으로 「조건부」 llm_permitted 가 붙으면 사람 확인 항목(open.md·status.md)이 생겼는지 본다.

추가(2026-10-17 D2-0088·0089 반영 감사):
- 문서에 「열린 결정 Q2-0NN」이 나오면 open.md 표 행이 있는지 + 장부에서 `Q2-0NN 닫음` 을 grep — 닫힌 Q2 는 표에서 행이 빠지므로 「행 없음 + 인용 있음」이 닫힌 결정을 열린 것으로 인용하는 신호(Q2-071 은 D2-0086 ②, Q2-070 은 D2-0087 로 닫혔는데 다섯 곳이 열린 것으로 인용).
- 평가 규칙을 완화하는 사람 결정은 기존 평가 결정(D2-0035 final_heldout generated 금지·생성 모델 계열 분리, D2-0037 gate)과 맞대 본다 — 같은 문단 안에서 충돌했다.
- 「금지 목록」 문구와 「허용 조건」 문구를 둘 다 적으면 사이에 빈 칸이 생긴다(금지 = 검토 없는 LLM, 허용 = 전문가 전수 → 크라우드 검수 LLM 은 금지 목록을 통과). 각 원천의 review 값을 두 문구에 넣어 결과를 표로 만들어 본다.
- 관찰 표본 수치(눈 오답 7/14)가 새 기준값(감사 오류율 5%)과 맞닿으면 그 Q2 의 범위 문장(「SFT 에 한정」)이 낡는다.

추가(2026-10-17 데이터 계획 감사 — D2-0082~0092):
- 감사 도중 다른 에이전트가 문서를 고친다(D2-0092 가 감사 중 13:17 에 생김). 시작할 때 `ls --time-style=full-iso` 로 mtime 을 보고 대상 파일을 scratchpad 에 스냅숏한 뒤 그 시각을 보고서에 적는다.
- 완화·대체 사슬(D2-0084 → 0089 → 0091)은 결정 번호가 아니라 **결과 어휘**(`main·final_heldout`, `조건부`, `Q2-071`)로 grep 해야 잔재가 다 나온다 — 번호만 고친 곳에 옛 tier 범위가 남았다(config·types.toml·K8·sources.toml basis_note).
- 장부 행 「반영」 칸 주장은 파일별로 열어 대조한다 — D2-0091 은 「config 주석 main 만」「설계 K8」을 반영처로 적었지만 둘 다 안 고쳐져 있었다.
- GFM 표 안 코드 스팬의 `|` 도 칸을 가른다 — 백틱을 지우지 말고 **원문 그대로** 파이프 수를 센다(장부 D2-0089 행 10개 vs 머리 6개; 장부를 jsonl 로 옮길 때 깨짐).
- 채널 비율이 있는 필요량은 채널별로 다시 곱한다 — 데이터 계획이 replay 전체 필요량(5~12억)을 한국어 행에 적었다(50% 면 2.5~6억).

추가(2026-10-17 D2-0092~0095 반영 감사):
- 동시 편집이 또 일어났다(감사 중 D2-0096 이 생기고 config·설계·계획이 13:47~13:50 에 바뀜). 시작 때 스냅숏을 빼먹었다 — **결과 보고 전에 mtime 이 3분 이상 멈췄는지 폴링하고, 후보 발견을 전부 현재 파일로 다시 확인**(두 건이 그사이 해소됨).
- config 값은 `yaml.safe_load` 로 타입까지 본다: `0.5e9` 는 YAML 1.1 에서 **문자열**(`cpt.pilot_tokens` 가 문자열이었음). 지수 표기는 `5.0e+8` 이나 정수로.
- 평가 tier 를 바꾸는 사람 결정(예: gate_once 에 사람 저작 채점형 과제)이 오면 `qa.bench_use` 의 값 어휘(main_and_final|none|all_tiers)와 그 주석의 「gate_once 는 D2-0037 유지」, 설계 pbench 행을 같이 대조한다.

추가(2026-10-22 spine S1 감사):
- 계약 문서는 감사 도중에도 고쳐진다 — 시작과 보고 직전에 대상 파일 mtime 을 찍고, 바뀌었으면 스냅숏 diff 로 바뀐 줄만 다시 본다(백그라운드 루프로 150초 무변경 대기).
- gates.toml 폐포는 tomllib + yaml.safe_load 로 threshold_ref·n_min_ref·enabled_by 를 config 점 경로로 따라가 세고, 짝 규칙(threshold↔structural, ci_low↔ci_high, n_measure↔n_min_ref)을 같이 센다.
- spine 계약이 기존 함수를 이름으로 부르면 `grep -n "def <이름>\b"` 로 시그니처까지 대조하고, spec.ToolDecl 이 실제로 노출하는 필드(지금은 name·produces·consumes 역할명·adapters·parameters 뿐)와 계약이 기대하는 필드를 맞춰 본다.

추가(2026-10-22 spine S1 되돌림 재감사):
- config 에 키를 더한 변경이 ingest 정체성을 건드리는지: ingest shim 은 손 파서(`pmodel_ingest.cli.yaml_scalars`·`config_value`)로 config 를 읽는다 — `cli.recipe_runs(R)` 의 params_from_config·enabled_by 키마다 `config_value` 값과 `yaml.safe_load` 값을 비교(2026-10-22: 14키 일치). resolved_config params 와 직접 비교하면 pydantic 기본값(rights 10개·subset_column)이 채워져 있어 전부 「다름」으로 보이니 주의.
- 「좁힌 규칙」(재발급 조건 등)은 같은 계약 안의 옛 시험 행(A11 ④)과 그 규칙을 근거로 한 열린 결정 문구(Q2-101 「계약은 ①만 반영」)에 대 본다 — 좁힘이 결정의 추천을 사실상 뒤집는 일이 있었다.
- 조건이 「사건 장부」로 적혀 있으면 그 사건을 쓰는 주체가 죽는 경우(spine 과 도구가 함께 죽음)를 넣어 본다 — 파일 표시(.used)와 사건(token_used)이 갈린다.

추가(2026-10-22 P0 spine S4 구현 감사):
- 저장소에 pmodel.toml 이 없으면 load_bundle 이 안 돈다 — scratchpad 에 `pmodel.toml`(절대경로 output/corpus) + `recipes` 심볼릭 링크 + `tools/<도구>/{tool.toml,src}` **복사본**(심볼릭 링크는 tree_digest 가 기준 밖이라 거부)을 두고 `plan_stage` 를 부르면 실제 레시피 계획을 읽기만으로 뽑는다.
- 산출물 resolved_config params 는 도구 기본값까지 채워져 있다 — spine params 와 비교할 때는 spine 이 넣은 키만 비교(rights 빠진 행위 deny 채움 차이는 정상).
- 실행기 감사는 `pmodel_testing.smoke.make_repo` 로 tiny 저장소를 만들어 `--precheck-only`·봉인 단계 같은 경계 시나리오를 직접 돌려 본다(python -I + sys.path 주입). precheck attempt 가 「완료」로 세지는 결함을 이렇게 잡았다.
- 문제 코드 대조: cli.EXIT_CODES 를 import 해 `Problem("<코드>"` 리터럴 전수와 집합 비교 + `_FALLBACK`(problems 없는 예외의 기본 코드)을 따로 본다.
- CI 상태는 `scripts/ci/*.py` 를 직접 돌려 rc 를 본다(파이프 뒤 tail 의 rc 는 0 — 변수로 받기). 알려진 공백 건수와 장부 문구를 대조.

추가(2026-10-23 계획 전체 정합 감사):
- 사람 결정이 쌓인 뒤의 감사는 결정마다 `grep -rlc D2-NNNN` 로 「영향 칸이 주장한 파일」과 실제 언급 파일을 대조한다 — D2-0148 은 research-plan §4 를 고쳤다고 적었으나 0건이었다.
- 「머리 상자에 『아래는 이렇게 읽으라』」 패치(compute-budget D2-0147)는 본문이 옛 근거(D2-0050 ②)를 그대로 인용하게 둔다 — 머리 상자 패치를 본문 미반영으로 센다.
- 장부의 옛 결정 행에 「대체」 표시가 없으면(D2-0004 관례만 있음) 옛 문구가 계속 퍼진다 — 바뀐 결정마다 옛 행의 표시 유무를 스크립트로 본다.
- 계산 전제(GPU 160GB 등)는 `nvidia-smi --query-gpu=memory.used` 로 지금 값을 잰다 — 다른 서비스가 두 장 72GB 씩 쓰고 있었다.
- 표 요약 수(「40자리·가능 4」)는 행을 파이썬으로 다시 센다 — 행 하나(S08.1) 추가로 요약이 낡았다.

추가(2026-10-23 hwp2md D2-0181 감사):
- 도구의 「산출물에 절대경로 없음」 검사는 spine 의 `logs/run_context.json`(paths 절대경로·argv — 설계 §6.6)과 부딪히기 쉽다. 새 도구 계약마다 검사 범위에 run_context 가 빠졌는지 본다.
- 도구가 「재사용 직전 대조」(엔진 정체 등)를 약속하면 spine 「같은 명령 두 번」②(run_key 같고 완료면 도구를 안 띄움, 예외 source_entry 뿐)에서 그 대조가 실제로 도는지 본다.
- cache_ignore 파라미터가 실행 여부를 가르면(승인 값 등) resolved_config 재실행 머리(-c, 본문에 cache_ignore 없음)가 깨진다.

추가(2026-10-23 세로 한 줄 계약 감사 — tool.toml 초안이 문서 안에 있을 때):
- 문서의 ```toml 블록을 tomllib 로 뽑아 scratchpad `tools/<도구>/tool.toml` 로 두고 `spec.load_tool(path, registry)` 의 problems 와 `pmodel_testing.toolspec.validate_tool_toml`·`postcheck_coverage` 를 돌린다 — 같은 역할 이름이 consumes·produces 양쪽에 있으면 `_check_lineage` 가 parent 를 produces 쪽으로 풀어 오류(pbench registry).
- 규칙이 원천 값에 기대면(선고일자 ≥ 기준일) 그 필드를 산출물에서 직접 센다 — 단기 연호 4284~4293 이 45건 섞여 있었다.
- 같은 measure 이름을 「찾아서 뺀 수」와 「남은 적중 0」 두 뜻으로 쓰는지 수용 시험 표(VL·MX)와 types 요구 문구를 나란히 본다.

## 구현 감사 때 재현할 함정(2026-10-23 hwp2md R2 에서 유효)
- content_id 가 같으면 ArtifactWriter.commit 이 새 manifest 를 버림(_settle_existing) → **manifest 메타(engine_versions 등)에 기대는 재사용·승인 대조는 "같은 출력·다른 메타" 로 꼭 재현**.
- 실행 끝 postcheck 가 메모리 레코드만 보는지(디스크 샤드 재읽기 없음), 「엔진 수 = 본문 수」 대조가 같은 판독 결과끼리인지 확인.
- 본문 전체를 훑는 문자열 검사(`<table>`·`/DATA/`)는 원천 글자 하나로 실행 전체를 세울 수 있음 — 합성 문단으로 재현.
- 파일별 하위 프로세스 구조면 작업 프로세스 예외가 「문서 실패」로 흡수되는지 cli.run_jobs 로 직접 재현.

추가(2026-10-23 세로 한 줄 구현 감사):
- spine 경로 재현 하네스: 감사 디렉터리에 `pmodel.toml`(output_dir = fixture 출력 루트, recipe = 절대경로) + `tools/` **복사**(symlink 는 source_digest 가 「기준 디렉터리 밖」으로 실패) + recipe(실제 블록, `@approved`→`@v1`) → `PMODEL_CONFIG=<그 파일> pmodel run <단계> --limit N`. 표본 사슬·권리·봉인·알림 문구를 실제 화면으로 본다(work/team/vslice/audit/spine_h.py).
- 시험이 「주석이면 실패」 하나뿐인 자리는 블록이 켜지면 공허 통과가 된다 — 조건이 바뀐 뒤 시험 본문에 단언이 남는지 본다.
- 감사 도중 계약 담당이 문서를 고칠 수 있다 — 시작·끝에 `ls --time-style=full-iso` 로 mtime 을 찍고 동결 지문 `sha256sum -c` 를 다시 돌린다.
- binidx 독립 대조: numpy 없이 `array('i').frombytes` + MMIDIDX 머리(vslice_lib.mmidx) + `tokenizers.Tokenizer.decode` 로 풀어 본문·문항 문자열을 찾는다.
- 「안내문이 시키는 명령」(recovery·알림의 다음 명령)을 그대로 내 본다 — 표본 옵션 이름처럼 도구마다 다른 값을 공통 문구가 하나로 박는다.

추가(2026-10-23 세로 한 줄 R2):
- 실제 `pmodel run` 사슬은 시험 하네스 `tests/vslice/vslice_spine.py`(make_spine_repo·approve)를 **감사 시작 때 사본으로** 떠서(REPO 경로만 /DATA/police-model 로) 감사 디렉터리에 돌린다 — 시험 손이 동시에 고쳐도 흔들리지 않음. `.venv` 에 numpy 없음(array·struct 로 idx 를 읽음), system python3 에 tokenizers 없음.
- 「정체성 밖」 값(시험 손잡이 env 등)에 표지를 다는 설계는 keyindex.lookup 의 **훑기 갈래**(포인터가 없어도 같은 derivation_key 의 manifest 를 찾아 포인터를 다시 적음)와 곱해 본다 — 「포인터를 안 남김」으로는 진짜 실행의 재사용을 못 막는다.
- 「추인(구현 변경 없음)」 문안은 동결 코드의 실제 값(measure 키·라벨 문자열)을 grep 해 대조 — D2-0195 ⑥ 이 구현과 다른 것을 추인으로 적었다.

추가(2026-11-02 prep 판 2 구현 감사):
- 실제 레시피 run 의 precheck 를 쓰기 없이 보는 법: scratchpad 에서 `uv run --project /DATA/police-model --offline python -I` 로 `recipe.load_bundle(config.load_settings(R))` → `plan_stage(b, stage, sample=None, limit=1, run_ids=[id], accept_risk=None)[0].params` → 도구 `checks.precheck(raw, output, command=…, key_of=cli.make_key_of(…))`. 단 `output.dir_writable` 이 output/ 에 탐침 디렉터리를 만들었다 지워 output/ mtime 이 바뀜 — 보고에 밝힘.
- 「기출 본문이 어디에도 없음」은 heldout qa 산출(records 샤드)의 질문·보기·근거를 norm_win 정규화 뒤 겹치지 않는 20자 창으로 잘라 대상 트리 파일(zst 풀어서)마다 미끄럼 창으로 찾는다(글은 찍지 않음).
- types enum 을 바꾼 회차는 `grep -rln body_in_attachment tools/*/src` 로 사본 위치를 모두 찾아 집합 대조(D2-0230 ④ 「사본과 types 한 커밋」).
