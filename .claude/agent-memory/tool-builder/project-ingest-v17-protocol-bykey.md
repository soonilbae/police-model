---
name: project-ingest-v17-protocol-bykey
description: ingest 판 17 — 같은 내용 표본을 코드만 바꿔 다시 돌리면 manifest 가 옛 키로 남아 승인 대조가 깨지는 원인(content-addressed 수렴)과 by_key.jsonl 해법, 설정 나눔 shim 로더, 새 파라미터는 기본값 null 이면 해시에서 빠짐
metadata:
  type: project
---

- **승인 대조 ⓓ 가 틀어지는 원인**: `ArtifactWriter.commit` 은 같은 content_id 디렉터리가 있으면 새 것을 버리고 옛 manifest 를 둔다(멱등). raw 는 코드 수정에 영향이 없어 content_id 가 같으니 manifest.derivation_key 는 첫 쓴 소스 지문 그대로 — 지금 도구로 다시 센 키와 달라 승인이 거부. manifest.py 사본을 고치면 모든 도구 소스 지문이 바뀜 → ingest 쪽 run 디렉터리 `by_key.jsonl`(commit 뒤 한 줄) 로 ⓓ 가 대신 확인. 우회(설정만): 표본 꼴을 살짝 바꿔 새 content_id 로.
- 승인·소스 지문: tools/ingest/src 의 어떤 파일이든 바뀌면 지문이 바뀌어 사람이 적은 승인이 무효 — 진단 요청이 오면 코드를 건드리기 전에 읽기만으로 키 성분을 분해해 보고(scratch 스크립트).
- shim 설정 로더는 config.yaml ⊕ config/*.yaml ⊕ config.local — origin 층 이름은 manifest 규칙의 고정 집합(`config` 등)이라 `config:<파일>` 을 쓰면 write_run_context 가 거부. 파일 이름은 안내문 전용 표로만.
- 새 파라미터(`empty_message`·`title_case_scope`)는 기본값 null → ADDED_PARAMS_OMIT_IF_DEFAULT 로 해시에서 빠져 기존 전체 산출물이 낡지 않음. 켜는 값은 사람 결정이라 레시피에 아직 연결 안 함. 새 파라미터는 sources.toml 에서 못 넘김(SOURCE_PASSTHROUGH 는 spine 몫) — 시험은 recipe 사본의 params_from_config + config 키로.
- numpy 가 있는 파이썬은 anaconda `python3`(시스템·venv 에는 없음) — 운영 스크립트 시험은 PATH·~/anaconda3/bin 에서 찾고 없으면 skip.
