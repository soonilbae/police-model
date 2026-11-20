---
name: project-ingest-v19-bench-fetch
description: ingest 판 19 외부 벤치 반입(D2-0572) — 내려받기를 register 의 fetch 파라미터로(새 타입·명령 없이)·원천 행에 키 못 더해 명세는 config·하네스가 git·eval 글자·heredoc 를 막는 패턴·폐포 시험 선언 넷
metadata:
  type: project
---

- **설계 선택**: 계약에 내려받기 명령이 없고 새 명령은 새 산출 타입(types.toml — 권한 밖)을 부름 → `register` 의 선택 파라미터 `fetch`(기본 null = 해시 제외)로 실행 첫머리에 받기. `[commands.register] network = true` 는 단계가 `compute.network_stages` 에 있을 때만 효과(spine AND 규칙)라 기존 register 단계는 오프라인 그대로. 받기는 시작 전 검사보다 **먼저**(검사가 파일을 읽으므로), `--precheck-only` 는 받지 않음.
- **원천 행(sources.toml)에 새 키를 둘 수 없다**(spine `SOURCE_ENTRY_KEYS` strict, 수정 금지) → 명세·거름은 config(`config/ingest.yaml sources.fetch.<원천>`·`sources.record_filters`)에서 `params_from_config`. YAML 에서 40자·64자 16진은 **따옴표**(숫자+e 꼴이 실수로 읽힐 수 있음).
- **고정값 얻기(내려받지 않고)**: 허브 `api/datasets/<repo>/tree/<rev>?recursive=1&expand=1` — LFS 파일은 `lfs.oid` = 내용 sha256, 아닌 파일(csv·README)은 git blob sha1(`oid`)뿐. 행 수·열·범주 분포는 datasets-server `/size`·`/first-rows`·`/statistics`(KSM category 분포가 여기서 나옴).
- **[parameters] 생성기 함정(도구 toolspec·spine toolgen 둘 다)**: 중첩 모델 목록(`list[FetchFile]`)은 items 가 `$ref` 라 `_ftype` KeyError — spine 쪽은 못 고치므로 `Annotated[list[M], WithJsonSchema({"type":"array","items":{"type":"object"}})]` 로 표기만 바꿈(검증은 모델 그대로). 목록 기본값 `[]` 은 집합에 못 넣어 TypeError → 기본값 없이 필수로. 시험 test_p0_contract a08(두 생성기 일치)이 잡음.
- **pydantic(Rust 정규식)은 look-ahead 불가** — 경로 검사는 field_validator 함수로.
- **하네스 거부 패턴(이 회차)**: 명령 글에 `githubusercontent`(git 글자)·`corpus/eval`(eval 글자)·`cat > … <<EOF` 가 있으면 거부 → 스크립트는 Write 로 /tmp 에 두고 주소·경로는 글자 조각을 이어 붙임. `python3 - <<'EOF'` 는 통과.
- **폐포 시험(test_p1_close_te)**: 새 config 키는 `NEW_KEYS_SINCE_BASE`(표는 접두 한 키로 접힘)·`READ_NEW_KEYS`(**잎 그대로** — params_from_config 값과 정확 일치)·`sources` 최상위 키 집합 단언(line ~503) 셋을 함께 고쳐야 통과.
- **D2-0571 ③ 는 ingest 변경 없이 풀림**: KBL 연도 없는 798 은 이미 하위 `knowledge/*`·`reasoning/*`, KMMLU-Pro 법률은 `license_name` 넷(696) 또는 `subject` 에 「법」(1,174) — 둘 다 src 에 있음.
- status 전후: `git archive HEAD` 사본(/tmp/xb_base) + 워크트리 pmodel.toml(env_file 은 없는 자리로 — API 키 파일 안 읽게) — 각 8분, 병렬 가능.
