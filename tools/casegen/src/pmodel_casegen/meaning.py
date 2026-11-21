# SPDX-License-Identifier: Apache-2.0
"""`logs/measures_meaning.json` 의 내용 — tool.toml `[measures]` 줄 주석의 **기계적 사본**(정본은 tool.toml).

도구는 실행 때 tool.toml 을 읽지 않는다(설치본에 없을 수 있음). 사본이 같은지는 `toolspec --check` 와 단위 시험이 보고,
다르면 `toolspec --sync-copies` 로 다시 만든다(손으로 고치지 않는다).
"""

from __future__ import annotations

import re
import tomllib
from typing import Any

_NAME_LINE = re.compile(r'^\s*"([^"]+)"\s*,?\s*(?:#\s?(.*))?$')
_COMMENT = re.compile(r"^\s*#\s?(.*)$")


def from_tool_toml(text: str) -> dict[str, Any]:
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.strip() == "[measures]")
    pre: list[str] = []
    i = start - 1
    while i >= 0 and _COMMENT.match(lines[i]):
        pre.insert(0, _COMMENT.match(lines[i]).group(1).rstrip())  # type: ignore[union-attr]
        i -= 1
    names: dict[str, str] = {}
    j = next(k for k in range(start, len(lines)) if lines[k].strip().startswith("names")) + 1
    while j < len(lines) and lines[j].strip() != "]":
        m = _NAME_LINE.match(lines[j])
        if m:
            names[m.group(1)] = (m.group(2) or "").rstrip()
        j += 1
    declared = list(tomllib.loads(text)["measures"]["names"])
    if list(names) != declared:
        raise ValueError(f"[measures] 줄 읽기가 names 와 다름: {list(names)} ≠ {declared}")
    return {"값의_뜻": pre, "names": names}


# ── 생성된 사본(손으로 고치지 않는다 — toolspec --sync-copies) ─────────────────
MEASURES_MEANING: dict[str, Any] = {
    "값의_뜻": [],
    "names": {
        "casegen.status": "자리(판결) 상태 개수 {generated, check_failed{c1, c2}, gen_failed{<전송 결함>: n}, skipped{<이유>: n}} — 장부에 줄이 있는 자리(표본이면 고른 자리만)",
        "casegen.ledger": "자리 장부 보존식 {in = 자리 줄 수, out = 채택, dropped{c1_<검사>, c2, gen_failed, skipped_<이유>}} — in = out + Σ dropped",
        "casegen.skipped": "입력 판결 전부의 생성 전 제외 사유 {<이유>: n}(계약 §4.1 닫힌 목록 — not_criminal·held_out·facts_missing·facts_short·facts_by_reference·application_missing·old_law_only·offense_unknown·offense_not_adopted). 표본 실행이어도 입력 전부에서 셈",
        "casegen.offense_coverage": "죄명 표 덮음 {candidates = 범죄사실·법령의 적용이 있고 구법만이 아닌 판결, covered = 판결 죄명(사건명 낱말)이 모두 표에 있고 그 조가 해당 법조에 있는 판결, by_offense{<표 죄명>: 판결 수}, unknown_top{<표에 없는 죄명>: 판결 수}(상위 30), review{adopted_rows = 두 판정 채택 행 수 — 판정 파일이 없으면 null}}",
        "casegen.forms": "꼴별 문항 수 {planned = 배정한 꼴(장부 자리), accepted = 채택 레코드}",
        "casegen.top_form_share": "채택 레코드 가운데 가장 많은 꼴의 몫 — 채택이 없으면 null",
        "casegen.forms_by_fixed": "채택 레코드의 정답 고정 갈래 {skeleton = 코드가 뼈대에서 계산, judgment = 판정 칸만 확인}(〔GA23〕 원칙 9 ①)",
        "casegen.longest_option_share": "정답이 가장 긴 보기인 몫 {before = run 끝 균형 전, after = 채택 객관식에서 다시 셈, n_before, n_after, dropped = 균형으로 내린 문항 수, max = 상한 longest_option_max}",
        "casegen.record_needed_share": "채택 레코드 가운데 근거에 기록 문장이 있는 몫 {n, with_record_evidence, share}",
        "casegen.facts_changed": "채택 사건의 바꾼 사실 kind → 수(도구 몫 name·place·date_shift 포함 — 사건마다 한 번)",
        "casegen.copy_max_seen": "채택 사건 기록과 판결 범죄사실 절의 가장 긴 공통 부분 문자열 최댓값(공백 정규화 — 상한 copy_max_chars 의 기준 글). 채택이 없으면 null",
        "casegen.copy_max_seen_full": "같은 값을 판결 전문 대비로(상투 문구가 섞여 보고만 — 〔GA14〕)",
        "casegen.judge": "판정 결과 {pass = 판정 통과 자리, fail{<이유 코드 또는 엔진 판정 결과>: n}}(마지막 판정 기준)",
        "casegen.answer_position": "채택 객관식 정답 번호 → 수",
        "casegen.after_run": "run 끝 훅이 내린 수 {dedup = 같은 질문·같은 틀 문항, record_ratio = 기록 근거 비율이 깨져 나머지까지 내린 사건} — 보기 길이 맞춤은 longest_option_share.dropped",
        "casegen.date_span_over": "해 이동 뒤 날짜가 2023~2025 밖으로 나간 자리 수(날짜 폭이 2년을 넘는 사건 — 가장 이른 날짜를 2023 으로 맞춤)",
        "casegen.sheet_rows": "sheet: offense_table = {rows, frame, table = 죄명 표 판, table_sha256, missing_article = 현행 조문을 찾지 못한 행} · first_look = {rows, frame, by_kind{accepted, dropped, rejected_c1, rejected_c2}, cases = 장부 자리(건너뜀 뺌), gen_failed = 글 없어 행이 없는 자리, skipped} — generate·rl 은 null",
        "casegen.rl": "rl: {records_in, tasks, by_form{}, by_kind{set·date·amount}, chance{<꼴>: 우연 정답률 — 조문 집합 = 꼴 값, 날짜·금액 = 과제별 기록 베끼기 확률의 최댓값(뺀 과제 포함)}, chance_max = 0.25(mix 문턱), dropped{<꼴>: {not_rl_form·no_gold·verifier_law_name·chance_too_high: n}}} — generate·sheet 는 null",
        "casegen.c1_pass_first": "첫 시도 1차(결정적) 검사 통과율 {n = 생성이 돈 시도 단위, pass, rate}(서류·문항 두 단계의 첫 시도를 함께 셈). n = 0 이면 rate 는 null",
        "casegen.retry_recovery": "1차 탈락 가운데 재시도로 1차를 통과한 몫 {n, recovered, rate}",
        "casegen.c2_pass": "판정(교차 판정 모델 — 도구 반복)에 들어간 자리 가운데 통과 몫 {n, pass, rate}",
        "casegen.accept_rate": "생성이 돈 자리 가운데 generated 몫 {n, generated, rate}",
        "casegen.reasons": "탈락 이유 분포(엔진 공통 셈) {c1{<검사 id>: 시도 수}, c2{<판정 결과>: 자리 수}}",
        "casegen.refusal_empty_rate": "거절·빈 양식 시도 몫(전체 시도 대비) — 시도가 없으면 null",
        "casegen.think_leak_rate": "생각 샘 시도 몫(전체 시도 대비)",
        "casegen.call_limit_rate": "호출 상한 도달 몫 {gen = 생성 칸 시도 대비, judge = 판정 자리 대비}",
        "casegen.throughput": "실행 벽시계 기준 {out_tokens_per_s, in_tokens_per_s, max_concurrency} — 끝점 usage 합 ÷ 벽시계",
        "casegen.latency_ms": "요청 하나(전송 재요청 포함)의 지연 {p50, p90, p99} 밀리초",
        "casegen.calls_per_unit": "자리당 생성 칸 모델 호출 수(서류·문항 두 단계 합) {p50, p90, max}",
        "casegen.self_check_calls": "자리당 생성 칸 자기 점검 도구 호출 수 — 이 도구는 생성 칸 도구가 없어 늘 0",
        "casegen.tokens": "끝점 usage 합 {in, out, per_accepted = (in+out) ÷ 채택 수}",
        "casegen.tokens_by_cell": "칸별 토큰 {gen(서류·문항 단계 합), judge, roundtrip, probe}{in, out}",
        "casegen.calls": "칸별 모델 호출 수 {gen, judge, roundtrip, probe} + 이번 실행에서 {sent = 끝점에 보냄, cached_partial, cached_reuse}",
        "casegen.judge_probe": "판정 망침 표본 감도 {n, caught, sensitivity, unbreakable, by_kind·caught_by_kind} — judge_probes = 0 이면 null",
        "casegen.chunk_tokens": "각 사건 첫 생성 호출(서류 단계)의 prompt_tokens 분포 {p50, p90, max, basis} — 틀 토큰을 빼지 않음",
        "casegen.cleanup": "정리 규칙 clean-gen-1 이 걷은 수 {head, tail, annotation, wrapper}",
        "casegen.models_used": "호출 기록에 나온 모델 수(교차 판정이면 생성 + 판정 = 2)",
        "casegen.pack": "쓴 생성기 묶음 {id, version, request_digest, check_digest}",
        "casegen.judge_model": "판정(망침 표본 포함)을 맡은 모델 {paired = 교차 판정 여부, name, served_model}",
        "casegen.endpoint": "끝점 0번 검사 사실 {served_model, max_model_len, models_sha256, json_schema, tool_calls, think_off, fixed_prompt_tokens}",
        "casegen.checks": "검사 id → {run = 이 검사가 돈 시도 수(계약 §10 의 fired), failed} (skip 은 run 에 안 셈 — 엔진 공통 셈)",
        "casegen.eval": "출력 쪽 오염 대조 {match_dropped = 차단목록 「같음」으로 1차 탈락한 시도 수, similar_flagged = null, index}",
        "casegen.held_out_overlap": "채택분의 보존 겹침 {doc = 보존 목록 판결에서 나온 채택 수, eval_match = 차단목록 열쇠와 같은 채택 수}",
        "casegen.held_out_overlap_total": "위 둘의 합 — 0 이어야 함(postcheck gen.no_held_out 가 지킴)",
        "casegen.sample": "표본 실행 표지 {limit = 자리 N, units_in = 입력 판결 수, units_taken = 장부 줄 수} — 전체 실행이면 null",
        "casegen.extrapolated_full": "표본에서 외삽한 전체 실행 추정 {seconds, peak_rss_mb, basis} — 전체 실행이면 null",
        "casegen.wall_seconds": "실행 벽시계 초",
        "casegen.peak_rss_mb": "최대 메모리(MB)",
    },
}  # GENERATED
