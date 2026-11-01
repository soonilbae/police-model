# v1 에서 이식한 교훈(feedback)

- [feedback_block_until_children_finish.md](feedback_block_until_children_finish.md) — 배분만 하고 턴을 끝내지 마라 — 자식 에이전트가 끝날 때까지 붙어 있다가 결과를 받아라
- [feedback_contract_decides_not_human.md](feedback_contract_decides_not_human.md) — 계약이 이미 정수로 정한 값은 사람 판단 사항으로 올리지 말고 구현자에게 되돌려라
- [feedback_verify_child_reports.md](feedback_verify_child_reports.md) — 자식 에이전트의 "했다"를 믿지 말고 조율자가 직접 명령을 다시 돌려 확인하라
- [feedback_verify_own_test_harness.md](feedback_verify_own_test_harness.md) — 음성 대조가 이상한 결과를 내면 도구를 의심하기 전에 내가 만든 입력이 도구의 규약과 맞는지 먼저 확인하라

# 운영 교훈(v2)
- [feedback_freeze_before_verify.md](feedback_freeze_before_verify.md) — 검증자 투입 전 구현 동결·산출 삭제 금지·재실행은 묶어서 한 번
- [reference_data_engineer_subagent.md](reference_data_engineer_subagent.md) — data-engineer 타입이 없으면 output-inspector 에 역할 파일을 읽혀 대체, 원천 기준선을 구현과 동시에
- [feedback_batch_before_freeze.md](feedback_batch_before_freeze.md) — 동결 전 사전 점검·선언 감사로 결함을 묶어 재실행 1회, 동결 뒤 문서 수정은 src 사본 값 금지
- [reference_headless_permission_limits.md](reference_headless_permission_limits.md) — 헤드리스에서 pmodel-testing 쓰기·retire 실행이 자식에게 거부될 수 있음 → 사람 몫
- [feedback_split_impl_by_module_set.md](feedback_split_impl_by_module_set.md) — 큰 구현은 구현자 둘(모듈 겹침 0)+시험 하나 병렬, 계약 판 시각으로 셋에게 통지, 상한·lock 은 첫 배분에
- [feedback_parallel_by_file_set_and_scribe.md](feedback_parallel_by_file_set_and_scribe.md) — 순서 회차라도 파일 안 겹치는 뒤 단계 몫은 병렬, 조율자 결정 장부는 쉬는 contract-designer 에게
- [feedback_tooltoml_with_package.md](feedback_tooltoml_with_package.md) — tool.toml 을 패키지보다 먼저 두지 말 것, 골격·workspace members 는 한 손이 한 번에, 손 배분 공통 파일
- [feedback_pilot_gates_and_enum_placement.md](feedback_pilot_gates_and_enum_placement.md) — 파일럿은 상류 사람 승인에 막힘·enum 은 grep 으로 자리 확인·호출 제거 뒤 그 결과 쓰던 판정 점검
- [feedback_pilot_dry_run_and_budget.md](feedback_pilot_dry_run_and_budget.md) — 파일럿 전 엔진 캐시 건식 재병합, 검사는 구현 함수 공유 금지, 사람 예산 규칙(되돌림 2·sonnet·자식 2)을 첫 배분에
- [feedback_pilot_without_human_approval.md](feedback_pilot_without_human_approval.md) — 사람 승인이 필요한 경로면 도구 단독 드라이버로 work/ 두 루트 파일럿, 동결 지문 확인 뒤 재실행, 외삽은 세 점 추정과 나란히
- [feedback_check_metric_origin.md](feedback_check_metric_origin.md) — 사람에게 올라간 결함 수치도 셈 정의부터 재현(75곳=표시 줄 수 사례), 엔진만 바꾼 파일럿을 수정 전 코드로 먼저
- [feedback_extrapolation_sanity.md](feedback_extrapolation_sanity.md) — 표본 외삽 measure(시간·메모리)는 처리량·레코드당 크기로 대조한 뒤 보고
- [feedback_format_specific_files.md](feedback_format_specific_files.md) — 서식 정리는 파일 지정으로만(_vendor 사본·소스 지문 보호)
- [feedback_ledger_rows_by_coordinator.md](feedback_ledger_rows_by_coordinator.md) — 장부 새 행은 main 이 올림, 하위가 쓰면 번호를 main 에게 먼저 받기
