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
    "값의_뜻": [
        "값의 뜻 — 명령마다 해당 없는 measure 는 null(재지 않음). 0 은 「재어 보니 0」이다. 단위 = 입력 조각(변종 1). 비율의 분모가 0 이면 rate 는 null."
    ],
    "names": {
        "rephrase.status": "단위 상태 개수 {generated, check_failed{c1, c2}, gen_failed{transport, http_4xx}, skipped{<이유>: n}} — 단위 = 입력 조각(변종 1)",
        "rephrase.c1_pass_first": "첫 시도 1차(결정적) 검사 통과율(주 지표) {n = 생성이 돈 단위, pass, rate}. n = 0 이면 rate 는 null(재지 않음)",
        "rephrase.retry_recovery": "1차 탈락 가운데 재시도로 1차를 통과한 몫 {n = 첫 시도 탈락 단위, recovered, rate}",
        "rephrase.c2_retry": "판 2.9 판정 탈락 되돌림 재시도(c2_retry) {n = 재시도한 단위(첫 시도가 C1 을 통과했으나 2차 판정 탈락 → 다시 생성), c1_pass = 재시도 글이 C1 을 통과한 수, recovered = 끝내 generated(새 판정 통과), rate = recovered ÷ n, by_trigger{c1, c2} = 두 번째 시도를 일으킨 단계별 단위 수} — c2_retry = false 면 null(재지 않음)",
        "rephrase.c2_pass": "2차 판정(같은 모델 판정 에이전트)에 들어간 단위 가운데 통과 몫(보조 — 자기 판정) {n, pass, rate}",
        "rephrase.accept_rate": "생성이 돈 단위 가운데 generated 몫 {n, generated, rate}",
        "rephrase.reasons": "탈락 이유 분포 {c1{<검사 id>: 시도 수}, c2{verdict_no, quote_missing(인용 없음 포함), parse, judge_incomplete}, gen_failed{transport, http_4xx}}",
        "rephrase.refusal_empty_rate": "거절·빈 양식 시도 몫(전체 시도 대비) — 시도가 없으면 null",
        "rephrase.think_leak_rate": "생각 샘 시도 몫(전체 시도 대비)",
        "rephrase.call_limit_rate": "호출 상한 도달 몫 {gen = 생성 칸 시도 대비, judge = 판정 단위 대비}",
        "rephrase.throughput": "실행 벽시계 기준 {out_tokens_per_s, in_tokens_per_s, max_concurrency} — 끝점 usage 합 ÷ 벽시계(캐시 재생분 포함이라 재개 실행에서는 낮게 나옴)",
        "rephrase.latency_ms": "요청 하나(전송 재요청 포함)의 지연 {p50, p90, p99} 밀리초",
        "rephrase.calls_per_unit": "단위당 생성 칸 모델 호출 수 {p50, p90, max}",
        "rephrase.self_check_calls": "단위당 생성 에이전트의 check_draft 호출 수 {p50, max}",
        "rephrase.tokens": "끝점 usage 합 {in, out, per_accepted = (in+out) ÷ 채택 수}",
        "rephrase.tokens_by_cell": "칸별 토큰 {gen, judge, roundtrip, probe}{in, out} — 판정 에이전트 비용을 따로 보임",
        "rephrase.calls": "칸별 모델 호출 수 {gen, judge, roundtrip, probe} + 이번 실행에서 {sent = 끝점에 보냄, cached_partial = 이어 하기 캐시, cached_reuse = reuse 장부 캐시}",
        "rephrase.judge_calls_per_unit": "2차 판정에 들어간 단위당 판정 칸 모델 호출 수 {p50, p90, max}",
        "rephrase.judge_probe": "판정 망침 표본 감도 {n, caught, sensitivity, unbreakable = 바꿀 자리가 없어 못 만든 수, by_kind = 갈래(number 숫자·boundary 경계어·modality 의무↔허용·금지 제거·negation 부정·proviso 단서 삭제)별 만든 수, caught_by_kind = 갈래별 잡은 수} — judge_probes = 0 이면 null(재지 않음)",
        "rephrase.diversity": "채택분의 다양성, 문체별 {<문체>: {novel_bigram_p50, p90, n = 옛 자(공백 포함 전체 글, 원문 2-그램 집합에 없는 몫), free{n, novel_bigram{p10, p50, p90}, jaccard5{p10, p50, p90}, exact_copy, floor_met, below_floor, not_applicable}}} — free = 판 2.11 자유 글(「」 인용·표·제목·값 어절 제외) 기준 새 2-그램 몫(공백 제거 다중집합 차, v1 자)·원문과의 어절 5-그램 자카드·공백만 다른 완전 복사 수·하한 통과/미달/재지 못함(자유 글 80자 미만) 수. diversity 검사를 꺼도 잼",
        "rephrase.effective_accept_rate": "판 2.11 유효 채택률(판 비교의 주 지표) {n = 생성이 돈 단위, generated, floor_met = generated 이면서 다양성 하한 통과, not_applicable = generated 인데 자유 글이 짧아 재지 못함, below_floor_units = 다양성 하한 미달로 끝내 탈락한 단위(C1 탈락 이유가 rp.diversity 하나뿐 — 혼합이 법령·행정규칙은 틀만 다른 원문 반복, 그 밖은 원문으로 채움) + 판 2.13 diversity_mode=record 에서 채택됐지만 하한 미달로 기록만 된 단위(원문 반복 취급 후보), rate = floor_met ÷ n, accept_rate = generated ÷ n, floor_enforced = diversity 검사를 켜고 diversity_mode 가 enforce 인가, floor_mode = enforce | record | off(판 2.13 — record 는 완전 복사만 탈락, off 는 검사를 안 켬)}",
        "rephrase.nbest": "판 2.11 n-best(n_candidates > 1 일 때만, 아니면 null) {n, units = 후보를 만든 단위, c1_pass_cand0 = 후보 0 이 C1 을 통과한 단위(n = 1 이었다면의 수), c1_pass_any = 후보 중 하나라도 통과한 단위, novel_p50_cand0 · novel_p50_picked = 후보 0 대 고른 후보의 자유 글 새 2-그램 몫 중앙값, gen_calls · gen_out_tokens = 후보 전체의 생성 칸 호출·출력 토큰, gen_out_tokens_per_unit, cost_vs_single = 후보 전체 출력 토큰 ÷ 후보 0 출력 토큰}",
        "rephrase.chunk_tokens": "각 단위 첫 생성 호출의 prompt_tokens 분포 {p50, p90, max, basis} — 틀(시스템 프롬프트) 토큰을 빼지 않은 값(조각 상한 다시 정하기의 상한선)",
        "rephrase.cleanup": "정리 규칙 clean-gen-1 이 걷은 수 {head, tail, annotation, wrapper}",
        "rephrase.models_used": "호출 기록에 나온 모델 수(같은 모델이 판정하면 1, 교차 판정(paired_models)이면 판정 모델이 더해져 2)",
        "rephrase.pack": "쓴 생성기 묶음 {id, version, request_digest(요청 쪽 지문), check_digest(검사 쪽 지문)} — 묶음 판 이름과 지문(엔진 설계 §E7.3)",
        "rephrase.judge_model": "2차 판정(왕복·망침 표본 칸 포함)을 맡은 모델 {paired = 교차 판정 여부, name = 판정 모델 등록부 이름, served_model = 판정 끝점의 서빙 모델 id} — 같은 모델이 판정하면 paired = false 이고 생성 모델과 같음",
        "rephrase.endpoint": "끝점 0번 검사 사실 {served_model, max_model_len, models_sha256, json_schema, tool_calls, think_off(추론을 따로 칸에 내는 모델이면 null = 끌 수 없음·해당 없음), reasoning_channel?, fixed_prompt_tokens}",
        "rephrase.rule_variant_c2_fail": "규칙 변종의 2차 탈락 몫 — 이 판은 규칙 변종이 없어 null(재지 않음)",
        "rephrase.checks": "검사 id → {run = 이 검사가 돈 시도 수, failed} (skip 은 run 에 안 셈)",
        "rephrase.fluency": "한국어 자연스러움 신호 — 마지막 시도 글이 있는 단위 가운데 걸린 단위 수 {n, n_level = 기대 어체가 정해진 단위, foreign_script, mixed_level, wrong_level(n_level = 0 이면 null), repeated, new_latin_words(기록 전용)} — 글이 하나도 없으면 null(재지 않음), rp.fluency 를 꺼도 잼",
        "rephrase.eval": "출력 쪽 오염 대조 {match_dropped = 「같음」으로 1차 탈락한 시도 수, similar_flagged = null(닮음 색인 없음), index}",
        "rephrase.held_out_overlap": "산출 ∩ 평가 보존 단위 {doc = 보존 단위에 걸린 조각에서 나온 산출 수(held_granularity = doc 이면 보존 단위가 있는 문서의 조각, item 이면 heldmap 판정 — 단위 나누기와 같은 규칙), eval_match = 차단목록과 같은 줄이 있는 산출 수}",
        "rephrase.held_out_overlap_total": "위 둘의 합(게이트 = 0, 파일럿에도)",
        "rephrase.ledger": "손실 장부(공통 §A4) in = out + Σdropped — 단위 = 입력 조각 {in, out = generated, dropped{c1_<첫 이유>, c2, gen_failed, skipped_<이유>}}",
        "rephrase.selection": "생성 범위 고르기(엔진 gc-11 — D2-0498) {input_chunks = 입력 조각 수, in_scope_chunks = 해시 몫·원천별 부분 몫 안 조각 수(= 장부 in, 표본 실행이면 limit 전), out_of_part, out_of_subset{<층>: n}, part·subsets = 파라미터 그대로(null = 전부), gated{ministry, src_field} = 범위 안에서 소관·원천 필드 거름으로 생성 전 뺀 수(장부 skipped)}. 몫 밖 조각은 장부에 줄이 없음",
        "rephrase.excluded_addenda": "생성 전에 거른 법령·행정규칙 부칙 조각(조각 metadata.doc_kind = law_addenda·admrul_addenda — D2-0498 ②, sftgen 과 같은 꼴) {enabled = 파라미터 exclude_addenda, chunks = 거른 조각 수(skipped addenda), by_stratum{<층>: n}, present_in_input = 이 run 의 범위(해시 몫·표본) 안 조각 가운데 부칙 조각 수(끈 경우에도 셈)}. 앞 이유(짧음·보존·범위 밖·소관)로 먼저 빠진 부칙은 chunks 에 안 듦. enabled 가 false 면 chunks 는 0",
        "rephrase.compare.rows": "compare: 표의 줄 수(도구 × 모델 갈래)",
        "rephrase.compare.setup": "compare: 갈래마다 같은 조건 확인에 쓴 지문 {<도구/모델>: {setup_params_sha256, checker_version}}",
        "rephrase.compare.diff": "compare: 두 갈래 차이 {<도구.지표>: {est, lo, hi}} — 짝 부트스트랩 95% 구간(갈래가 둘인 도구만)",
        "rephrase.sample": "표본 실행 {limit, units_in, units_taken, no_extrapolation?} — 표본이 아니면 null",
        "rephrase.extrapolated_full": "표본 실행의 전체 외삽(공통 §A3) — 표본이 아니면 null, 비율을 못 내면 null + sample.no_extrapolation. 고정 몫(끝점 0번 검사·하네스 조립) 포함",
        "rephrase.wall_seconds": "이 실행의 벽시계 초",
        "rephrase.peak_rss_mb": "이 프로세스의 최대 상주 메모리(MB)",
        "rephrase.dev_audit.counts": "audit_import: 개발 묶음 행·라벨 수 {rows, labels, buildable, unbuildable{<이유>: n}, rounds}",
        "rephrase.dev_audit.rounds": "audit_import: 판마다 {n_rows, n_labels, layers{<층위>: n}, origin_matched} — 설계 §E9.10 (가) 구성표와 대조",
        "rephrase.rejudge.counts": "rejudge: 판정 항목 셈 {judged, pass, fail, incomplete, c1_excluded, unbuildable{<이유>: n}, joined_by{position, sha, none}} — 단위 = 판정 항목",
        "rephrase.rejudge.calls": "rejudge: 판정 호출 {sent, cached} — current 갈래의 기준 장부 항목은 sent 0",
        "rephrase.rejudge.tap": "rejudge: 판정 탭 {base_judge_keys, seen_judge_keys, missing, extra} — 기준 장부의 판정·망침(·왕복) 호출 열쇠 집합과 재생 중 지나간 열쇠 집합",
        "rephrase.judge_compare.arms": "judge_compare: 갈래마다 {kind, n_units, accept_rate, pass_defect_point, tokens_per_accepted} 요약",
        "rephrase.judge_compare.decision": "judge_compare: 갈래마다 채택 판정 {<갈래>: adopt|reject|needs_labels} · 기준 갈래는 없음"
    }
}  # GENERATED
