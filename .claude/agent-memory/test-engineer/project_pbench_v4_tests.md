---
name: project-pbench-v4-tests
description: pbench 판 4(연구용 보존 목록 §17) 시험 test_pbench_v4_te.py — 검은 상자 + 변이 사본 PYTHONPATH, 합성 판례·QA 직접 쓰기, 함정(dup_group 거대 묶음·표본 해시 앞 N)
metadata:
  type: project
---

`tools/pbench/tests/test_pbench_v4_te.py` (판 4 계약 확정 §17.11 뒤 96 시험 약 100초 — PB-40~54). 도구는 하위 프로세스로 돌리고(`run_ids`, src 인자 = 변이 사본 PYTHONPATH) 기대값은 파일 안에서 독립 계산(구현 함수 호출 없음). 음성 대조 = 같은 `check_*` 함수를 `neg(check, tmp, edits, ...)` 로 변이 소스에 돌려 AssertionError 를 요구.

- **합성 상류**: 판례는 `prec_world`(vslice `mu.BUILDERS["precedent"]` 를 잠깐 바꿔 `mu.build(sources=("precedent",))`), QA 는 `write_qa`(ArtifactWriter 직접, 모양은 ingest bench_kbl 산출 기록 템플릿). 도구가 입력을 다시 검사하므로 text parent 를 쓰면 resolved_config 의 `parents_in_run={"text": cid}` 가 있어야 manifest 계보 검사를 통과.
- **함정 1**: 합성 판례 본문이 같으면 상류가 dup_group 을 붙여 문서 전부가 한 묶음 — 본문에 고유 표지(해시)를 넣을 것.
- **함정 2**: 표본(limit=N) 바닥 음성 대조는 해시 순 앞 N 이 우연히 직무·시점 분리 문서이면 안 잡힘 — 그 문서들을 `sha256("sample:"+번호)` 맨 뒤 번호로 고르고 limit 을 여럿(1~4)으로.
- **함정 3**: ref 모드 문서 단위 QA(016 꼴)는 parent text 가 있어야 경계 검사 통과 — 미해결 doc_ref 는 불가, 지문 문서를 판례 합성으로 만들고 resolved doc_ref.
- PB-47 기준 = study.py 가 처음 커밋에 들어가기 직전(없으면 HEAD) git archive. wall_seconds·peak_rss_mb 는 대조에서 뺌.
- 계약 모호해 고정 안 한 것: 법령 이름만 적은 config 항목(=전 조문?)·제44조 vs 제44조의2·시점 분리로 이미 보존된 판례를 직무 후보에서 뺌·제외 기록을 목표 문항 수에서 뺌·context_hash QA 간선(별도 원천 지문)·text 만 입력인 run 에 duty 파라미터를 주면 조용히 무시(purpose wiring).

**판 4 확정 뒤(2026-11-01, PB-50~54) 추가 함정**
- 도메인 문답(qa_domain) 전체 실행은 **표본 승인 잠금**: `run_ids` 가 기본으로 같은 소스·이름의 표본(limit=5)을 먼저 돌려 `D2-9999@<id12>` 를 채움. 도구 소스 지문이 승인에 묶여서 변이 소스도 표본을 같은 소스로 돌려야 함. 표본이 안 돌면 `PilotFailedError`(RuntimeError — neg 가 잘못 「잡혔다」로 세지 않게). 승인 앞 거부를 보는 시험은 `approve=False` 또는 `limit=` 표본 실행으로. `artifact_dirs(full_only=True)`·`latest()` 는 표본 산출물을 거름.
- 같은 입력·코드의 표본은 이름이 달라도 id 가 같음 → 「다른 이름의 표본」 승인 시험은 그 이름 아래 표본이 생기기 전에.
- 변이는 **파일 끝 덧붙임**(`APPEND`, `def cites/is_counted(...)` 재정의)이 구현 내부 모양에 덜 기댐 — 규칙별 끈 변이 10개(`_cn_*` 독립 읽기를 inspect.getsource 로 덧붙임). 텍스트 치환 변이는 구현자가 고치면 「변이 자리 없음」으로 깨짐.
- dup 간선 시험은 text(A)와 QA 지문 문서(B)를 다른 산출물로(prec_world 두 번 + B 산출물 전부를 A 출력 루트에 합침 — 조상 안 합치면 upstream_revoked). `same_body`·`exclude` 스펙 키.
- test_p1_close_te 의 NEW_KEYS_SINCE_HEAD 는 잎 경로 비교라 표(qa_reserve)는 선언 키 아래 잎을 접어서 비교.

**§17.12 시험 PB-55~66 (2026-11-01, test_pbench_v4_te.py 끝 — 새 시험 약 60개, 구현 병행 중에 작성)**
- 변이 = 전부 `APPEND` 덧붙임, 모듈 함수(`build`·`read_inputs`·`summarize`·`reserve`·`link_court`·`approval_problems`·`precheck`) 겉만 감싸고 `DRec.case_nos`·`dup`·`excluded` 칸만 건드림. 이름이 바뀌면 「DID NOT RAISE」로 요란하게 깨짐. 줄 글자 앵커 변이(`dup_wanted` 줄)는 구현이 바뀌어 깨져서 같은 방식으로 교체함.
- `lk_run`: 도메인만 입력, 기본 표본 실행(limit=1000, 승인 없이 입력 전부 포함), full=True 면 표본→전체. 변이 소스로 전체 실행 승인(표본)이 postcheck 에서 걸리면 PilotFailedError 라 변이 시험은 표본 모드.
- **함정**: 상류가 dup_group 을 다는 것은 한 산출물 안에서 본문이 같은 문서 둘 이상일 때뿐(ingest.md §5 「크기 ≥ 2」) — 지문 간선 시험은 산출물마다 쌍둥이 문서를 둬야 함. 이는 계약 §17.12 ③ 「원천이 달라도」의 빈틈(각 산출물에 단독인 지문은 잇지 않음) — contract-designer 에 보고.
- 1차 몫은 셈≥1 단위만 열어서 제외 표시 기록만 든 단위는 안 열림 — 「제외 기록이 같은 묶음」 시험은 같은 사건의 셈 대상 기록을 하나 더 넣을 것. NFD 글은 입력 경계(text.nfc)가 막아 이음 정규화 NFC 단계는 입력으로 못 닿음(변이 불가).
- measure `pbench.extrapolated_full` 에 wall_seconds 가 있어 결정성 비교에서 빼야 함(안 빼면 플레이키).
- 표본 id(content_id)는 도구 소스와 무관 — 같은 입력·파라미터면 다른 소스로 다시 돌려도 먼저 만든 디렉터리 재사용(derivation_key 만 소스 지문 포함). 「옛 표본 승인」 시험 순서: 옛소스 표본 → 새소스 전체(거부) → 옛소스 전체(통과).
- 저장소 레시피 spine 시험: 모듈 fixture `spine_world`(저장소 사본 + `registry.append(out,"promotions",…approved…)` 로 입력 열여덟 개 합성 승인) → `plan_stage`·`pmodel status --stage holdout_ids --json`. 선언 전 모양 = tool.toml 의 approval_param 줄만 지운 사본.
