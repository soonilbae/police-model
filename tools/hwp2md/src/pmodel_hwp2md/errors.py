# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, N806 — 모듈 한 글자 별칭(M·E·H·B·D·P)·계약 예외 이름(Fail·MapFail …)·검사 모음 변수(P·L)
"""오류 이름·끝 코드·복구 문구(tool.toml [errors] 의 사본 — `toolspec --sync-copies` 가 생성, 손으로 고치지 않음)와 measure 이름."""

from __future__ import annotations

from typing import Any

ERRORS: dict[str, dict[str, object]] = {
    "param_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "레시피 값이 도구 스키마에 맞지 않거나 없어진 키를 씁니다. 메시지의 키 이름대로 config.local.yaml(convert.hwp_*) 또는 recipe.yaml 을 고칩니다. 파일럿 층(convert.hwp_pilot)의 모양이 틀렸으면 docs/tools/hwp2md.md §11.2 의 층 꼴을 봅니다",
    },
    "pilot_sample_mismatch": {
        "class": "config",
        "exit": 2,
        "recovery": "파일럿 층(convert.hwp_pilot)이 있으면 표본 수가 층 몫의 합과 같아야 합니다. 메시지에 적힌 합으로 `pmodel run convert --sample files:<층 몫의 합>` 을 다시 돌립니다. 층을 무시하고 파일 몇 개만 보려면 config.local.yaml 에 convert: {hwp_pilot: null} 을 적고 `--sample files:<N>` 으로 돌립니다(fraction 은 층과 함께 쓸 수 없음)",
    },
    "full_run_not_approved": {
        "class": "human",
        "exit": 2,
        "recovery": "한글 문서 전체 변환은 파일럿 결과를 사람이 보고 승인한 뒤에만 돕니다. 메시지에 승인 값이 비었는지, 적힌 파일럿 표본이 없는지·층 무시 표본인지, 그 표본과 지금 실행의 파라미터·도구 판·엔진 중 무엇이 다른지가 적힙니다. ① `pmodel run convert --sample files:<층 몫의 합 — config convert.hwp_pilot 주석>` 으로 파일럿 ② 결과를 사람에게 보고 ③ 사람이 정한 결정 번호와 그 파일럿 표본 산출물 id(앞 12자)를 config.yaml 의 convert.hwp_full_run_approval 에 `D2-NNNN@<id 12자>` 로 적고 ④ `pmodel run convert` 를 다시 돌립니다. resolved_config 머리의 재실행 명령으로 다시 만들 때는 `+full_run_approval=D2-NNNN@<id 12자>` 를 덧붙입니다(docs/tools/hwp2md.md §0)",
    },
    "param_value_not_implemented": {
        "class": "config",
        "exit": 2,
        "recovery": "이 판에서 engine 은 rhwp 만, input_select 는 route·ingest_format 만 됩니다. config.local.yaml 의 convert.hwp_engine 을 지우거나 rhwp 로 둡니다",
    },
    "input_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 raw_files 산출물이 없거나 타입이 다릅니다. 원천 등록 단계(pmodel run register)를 먼저 돌려 그 원천의 raw 산출물을 만들고 승인한 뒤 다시 돌립니다",
    },
    "input_is_sample": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 `<산출물 이름>` 은 표본 실행(`--sample`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. 원천 단계를 `--sample` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. 표본으로 끝까지 시험하려면 이 명령에도 같은 `--sample` 을 붙입니다",
    },
    "input_invalid": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 raw_files 가 경계 검사를 통과하지 못했습니다(파일이 corpus_dir 아래에 없거나 크기가 다름 포함). pmodel.toml 의 corpus_dir 가 원천을 가진 디렉터리인지 확인하고, 원천이 바뀌었으면 원천 등록 단계를 다시 돌립니다",
    },
    "no_rows_selected": {
        "class": "input",
        "exit": 2,
        "recovery": "고른 방식(input_select)으로 변환할 행이 하나도 없습니다. route 방식이면 원천 등록 단계가 경로 배정을 아직 하지 않은 것입니다 — 경로 배정 판이 나오기 전에는 config(.local).yaml 의 convert.hwp_input_select 를 ingest_format 으로 둡니다(docs/tools/hwp2md.md §2.2)",
    },
    "input_select_obsolete": {
        "class": "config",
        "exit": 2,
        "recovery": "입력에 이미 경로 배정(triage.route·convert)이 있어 임시 고르기(ingest_format)를 쓸 수 없습니다. 운영자: config.local.yaml 에 convert: {hwp_input_select: route} 를 적고 다시 돌립니다. 배포판 관리자: config.yaml 의 convert.hwp_input_select 키와 recipe.yaml convert 단계의 그 줄을 함께 지웁니다(도구 기본값이 route)",
    },
    "rights_store_denied": {
        "class": "rights",
        "exit": 2,
        "recovery": "입력 산출물의 권리가 보관(store)을 막습니다. 레시피의 sources.toml 에서 그 원천 항목의 store 값을 확인합니다 — 값은 사람이 정하는 권리 결정입니다",
    },
    "upstream_revoked": {
        "class": "rights",
        "exit": 2,
        "recovery": "입력 또는 그 조상 산출물이 철회되었습니다. pmodel show 로 철회 사유를 보고, 원천을 다시 등록한 새 판으로 돌립니다",
    },
    "engine_missing": {
        "class": "environment",
        "exit": 2,
        "recovery": "rhwp 실행 파일이 <work_dir>/tools/bin/rhwp 에 없습니다. 저장소 루트에서 scripts/tools/build_rhwp.sh 로 이 기계에서 빌드합니다 — 스크립트가 pmodel.toml 의 work_dir 아래 tools/bin/rhwp 에 씁니다. 인터넷 연결과 C 링커(cc)가 필요하고 이 서버에서 약 14분 걸렸습니다(docs/research/2026-10-15_rhwp-review.md). 인터넷이 없는 기계는 소스 묶음(오프라인 번들)이 있어야 빌드할 수 있습니다(docs/tools/hwp2md.md §4.1)",
    },
    "engine_cannot_run": {
        "class": "environment",
        "exit": 2,
        "recovery": "rhwp 를 이 기계에서 실행하지 못했습니다(다른 기계에서 빌드해 가져온 실행 파일이면 glibc 판이 맞지 않을 수 있음). 저장소 루트에서 scripts/tools/build_rhwp.sh 로 이 기계에서 다시 빌드합니다 — 인터넷과 C 링커(cc)가 필요합니다(docs/tools/hwp2md.md §4.1)",
    },
    "engine_version_mismatch": {
        "class": "environment",
        "exit": 2,
        "recovery": "rhwp 판이 이 도구 판이 고정한 판(tools/hwp2md/tool.toml [engines.rhwp].version)과 다릅니다. scripts/tools/build_rhwp.sh(고정한 커밋을 받음)로 다시 빌드합니다. 판을 올리려면 표본 회귀를 거친 새 도구 판이 필요합니다",
    },
    "engine_probe_mismatch": {
        "class": "environment",
        "exit": 2,
        "recovery": "rhwp 판 이름은 맞지만 시험 문서의 변환 결과가 고정값과 다릅니다(다른 소스로 빌드했거나 바뀐 실행 파일). scripts/tools/build_rhwp.sh 로 다시 빌드합니다. 다시 빌드해도 다르면 도구 관리자(저장소 이슈)에게 빌드 기록을 붙여 알립니다",
    },
    "env_missing_dependency": {
        "class": "environment",
        "exit": 2,
        "recovery": "zstandard(압축 파일을 읽는 파이썬 패키지)를 불러오지 못했습니다. 저장소 루트에서 uv sync 로 개발 환경(데이터 처리용 CPU 환경 — 이미지 이름 data-cpu)을 다시 설치합니다",
    },
    "disk_full": {
        "class": "resource",
        "exit": 2,
        "recovery": "출력(output_dir) 또는 작업 디렉터리(work_dir)의 여유 공간이 부족합니다. 공간을 비우거나 pmodel.toml 의 경로를 큰 디스크로 옮깁니다",
    },
    "output_not_writable": {
        "class": "environment",
        "exit": 2,
        "recovery": "output_dir 또는 <work_dir>/hwp2md/ 에 쓸 수 없습니다. pmodel.toml 의 경로와 권한을 확인합니다",
    },
    "paths_unknown": {
        "class": "environment",
        "exit": 2,
        "recovery": "corpus_dir·output_dir·work_dir 를 모릅니다. 저장소 루트의 pmodel.toml 에 적거나(허용 키: corpus_dir·output_dir·work_dir·recipe) spine 으로 실행합니다",
    },
    "postcheck_failed": {
        "class": "contract",
        "exit": 1,
        "recovery": "새 산출물이 계약 검사를 통과하지 못해 manifest 를 쓰지 않았습니다. 결정적 도구라 그대로 다시 돌리면 같은 실패가 납니다 — 실행 기록 폴더의 status.json 실패 항목을 붙여 도구 관리자(저장소 이슈)에게 알립니다",
    },
    "artifact_check_failed": {
        "class": "contract",
        "exit": 1,
        "recovery": "이미 있는 산출물이 계약 검사를 통과하지 못했습니다. 산출물은 고치지 않습니다(불변) — 옮기거나 복사하다 깨졌으면 그 산출물을 은퇴하고 다시 만듭니다. 재사용하려던 완성본이면 같은 명령을 다시 돌리면 새로 만듭니다",
    },
    "internal_error": {
        "class": "bug",
        "exit": 1,
        "recovery": "예상하지 못한 예외입니다. status.json 의 traceback 을 붙여 도구 결함으로 도구 관리자(저장소 이슈)에게 알립니다. 같은 명령 재실행은 끝난 묶음부터 이어 갑니다",
    },
}

MEASURE_NAMES: tuple[str, ...] = (
    "hwp2md.selection",
    "hwp2md.documents_by_format",
    "hwp2md.exclude_reason_counts",
    "hwp2md.failure_codes",
    "hwp2md.failure_groups",
    "hwp2md.format_mismatch_outcomes",
    "hwp2md.near_empty_rate",
    "hwp2md.success_rate",
    "hwp2md.body_chars",
    "hwp2md.pages",
    "hwp2md.tables",
    "hwp2md.figures",
    "hwp2md.page_parts",
    "hwp2md.parts_dropped",
    "hwp2md.char_issues",
    "hwp2md.empty_paragraphs_dropped",
    "hwp2md.engine_warnings",
    "hwp2md.partial_results",
    "hwp2md.engine_paths",
    "hwp2md.source_ratio",
    "hwp2md.near_empty_split",
    "hwp2md.timing",
    "hwp2md.ledger",
    "hwp2md.sample",
    "hwp2md.extrapolated_full",
    "hwp2md.wall_seconds",
    "hwp2md.peak_rss_mb",
)


MEASURES_MEANING: dict[str, str] = {
    "hwp2md.selection": "{mode, rows_in, selected, selected_by_format{}, not_selected{format_not_routed|not_routed_here|raw_excluded|noncanonical: n}}",
    "hwp2md.documents_by_format": "형식별 {selected, ok, encrypted, conversion_timeout, conversion_error, near_empty}",
    "hwp2md.exclude_reason_counts": "사유별 문서 수",
    "hwp2md.failure_codes": "failure.code 별 수(rhwp 오류 코드·판독기 예외 이름·timeout·engine_no_output·layout_mismatch·worker_signal_<n>)",
    "hwp2md.failure_groups": "운영자 묶음별 수 {locked, broken, unsupported_or_broken, unsupported_version, timeout, tool_mismatch, other} — 도구 상수 대응표(hwp2md.md §10, D2-0187 ⑨)",
    "hwp2md.format_mismatch_outcomes": 'format_mismatch 행을 "<format>/<magic>" 별 {selected, ok, failed}',
    "hwp2md.near_empty_rate": "형식별 near_empty / 고른 수",
    "hwp2md.success_rate": "형식별 (제외 사유가 없는 문서) / 고른 수 + {flagged: {<flag>: n}} — flag 붙은 문서도 성공에 듦",
    "hwp2md.body_chars": "표시 없는 문서 {sum, p50, p90, p99, max}",
    "hwp2md.pages": "{total, by_basis{}, docs_with_page_break_inside_paragraph}",
    "hwp2md.tables": "{docs_with_tables, tables, cells, merged_tables, nested_tables, multi_page_tables}",
    "hwp2md.figures": "그림 자리 표시 수",
    "hwp2md.page_parts": "role 별 수",
    "hwp2md.parts_dropped": "종류별 수(수식·차트·OLE…)",
    "hwp2md.char_issues": "{nfc_changed_docs, control_removed, pua_chars, replacement_chars, source_comment_escaped, source_table_tag_escaped}",
    "hwp2md.empty_paragraphs_dropped": "글자가 공백뿐인 문단 수(옮기지 않음)",
    "hwp2md.engine_warnings": "엔진 경고가 있었던 문서 수",
    "hwp2md.partial_results": "flag partial_result 문서 수(형식별) — HWPX·HML XML 무결성 확인",
    "hwp2md.engine_paths": "rhwp 경로별(doclang·markdown) 문서 수, layout_line_breaks 수, pages_unmapped = 사유별 {layout_timeout: n, layout_mismatch: n}(hwp2md.md §4.3, D2-0193 ④)",
    "hwp2md.source_ratio": "원문 쪽 독립 자 대비 본문 글자 비율 분포·구간별 수·표 수 일치 문서 수·셀 수 없던 수(§4.4 — 판정 없음)",
    "hwp2md.near_empty_split": "near_empty 를 {source_short, source_long, source_unknown}(원문 글자가 문턱 미만인지)",
    "hwp2md.timing": "파일당 변환 시간(초) {p50, p90, p99, max, over_half_timeout}",
    "hwp2md.ledger": "손실 장부 {rows_in, rows_not_selected{}, rows_sampled_out, rows_selected, documents_emitted, documents_ok, documents_excluded{}}",
    "hwp2md.sample": "표본 실행만: {mode, value, rows_eligible, bytes_eligible, rows_sampled, bytes_sampled, byte_ratio, by_stratum{}}",
    "hwp2md.extrapolated_full": '표본 실행만: {basis: "bytes_linear", wall_seconds, peak_rss_mb} — 시간만 1/byte_ratio 배, 메모리는 표본 값',
    "hwp2md.wall_seconds": "실행 전체(precheck 시작 ~ 실행 안 postcheck 끝·커밋 직전)의 경과 초 — spine 외삽 대조의 짝(spine §4 R7, D2-0192 ③)",
    "hwp2md.peak_rss_mb": "같은 구간의 최대 메모리(MB) — 작업 프로세스·엔진 하위 프로세스 포함(D2-0192 ③)",
}  # GENERATED


class Fail(Exception):
    """사용자·환경·계약 실패 — status.json 의 error_type(= [errors] 이름)과 끝 코드."""

    def __init__(
        self,
        error_type: str,
        message: str,
        failures: list[dict[str, Any]] | None = None,
        traceback: str | None = None,
    ) -> None:
        super().__init__(message)
        self.traceback = (
            traceback  # 작업 프로세스 안 도구 오류의 traceback(status.json traceback 칸 — H55)
        )
        if error_type not in ERRORS:
            error_type, message = "internal_error", f"모르는 오류 이름 {error_type!r}: {message}"
        self.error_type, self.message, self.failures = error_type, message, failures or []

    @property
    def exit_code(self) -> int:
        return int(ERRORS[self.error_type]["exit"])  # type: ignore[call-overload]


def recovery(error_type: str) -> str:
    return str(ERRORS.get(error_type, ERRORS.get("internal_error", {})).get("recovery", ""))
