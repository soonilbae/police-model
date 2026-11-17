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
        "값의 뜻 — 명령마다 해당 없는 measure 는 null(재지 않음). 0 은 「재어 보니 0」이다. 단위 = 문항 자리(조각 층 장부는 chunk_ledger·status). 비율의 분모가 0 이면 rate 는 null."
    ],
    "names": {
        "qagen.status": "조각 층 상태 개수 {generated, check_failed{c1, c2}, gen_failed, skipped{<이유>: n}} — 단위 = 입력 조각(자리 하나라도 채택되면 generated)",
        "qagen.slot_status": "문항 자리 층 상태 개수 {generated, check_failed{c1, c2}, gen_failed{transport, http_4xx}, skipped{}} — 단위 = 문항 자리(근접 중복 탈락 전의 셈이 아니라 생성 직후 셈)",
        "qagen.c1_pass_first": "첫 시도 1차(결정적) 검사 통과율(주 지표) {n = 생성이 돈 자리, pass, rate}. n = 0 이면 rate 는 null(재지 않음)",
        "qagen.retry_recovery": "1차 탈락 가운데 재시도로 1차를 통과한 몫 {n = 첫 시도 탈락 자리, recovered, rate}",
        "qagen.c2_pass": "2차(왕복 답 + 같은 모델 판정 에이전트)에 들어간 자리 가운데 통과 몫(보조 — 자기 판정) {n, pass, rate}",
        "qagen.accept_rate": "생성이 돈 자리 가운데 generated 몫 {n, generated, rate}",
        "qagen.reasons": "탈락 이유 분포 {c1{<검사 id>: 시도 수, qg.dedup: 자리 수}, c2{verdict_no, quote_missing(인용 없음 포함), parse, judge_incomplete, roundtrip_mismatch}, gen_failed{transport, http_4xx}}",
        "qagen.refusal_empty_rate": "거절·빈 양식 시도 몫(전체 시도 대비) — 시도가 없으면 null",
        "qagen.think_leak_rate": "생각 샘 시도 몫(전체 시도 대비)",
        "qagen.call_limit_rate": "호출 상한 도달 몫 {gen = 생성 칸 시도 대비, judge = 판정 단위 대비}",
        "qagen.throughput": "실행 벽시계 기준 {out_tokens_per_s, in_tokens_per_s, max_concurrency} — 끝점 usage 합 ÷ 벽시계(캐시 재생분 포함이라 재개 실행에서는 낮게 나옴)",
        "qagen.latency_ms": "요청 하나(전송 재요청 포함)의 지연 {p50, p90, p99} 밀리초",
        "qagen.calls_per_unit": "자리당 생성 칸 모델 호출 수 {p50, p90, max}",
        "qagen.self_check_calls": "자리당 생성 에이전트의 check_question 호출 수 {p50, max}",
        "qagen.tokens": "끝점 usage 합 {in, out, per_accepted = (in+out) ÷ 채택 수}",
        "qagen.tokens_by_cell": "칸별 토큰 {gen, judge, roundtrip, probe}{in, out} — 판정 에이전트·왕복 비용을 따로 보임",
        "qagen.calls": "칸별 모델 호출 수 {gen, judge, roundtrip, probe} + 이번 실행에서 {sent = 끝점에 보냄, cached_partial = 이어 하기 캐시, cached_reuse = reuse 장부 캐시}",
        "qagen.judge_calls_per_unit": "판정 칸을 부른 자리당 판정 칸 모델 호출 수 {p50, p90, max}(왕복 불일치로 판정에 안 간 자리는 안 셈)",
        "qagen.judge_probe": "판정 망침 표본 감도 {n, caught, sensitivity, unbreakable = 바꿀 자리가 없어 못 만든 수, by_kind = 갈래별 만든 수, caught_by_kind = 갈래별 잡은 수} — judge_probes = 0 이면 null(재지 않음)",
        "qagen.diversity": "채택 질문 다양성 {distinct_2 = 글자 2-그램 고유 몫, same_template_max_share = 꼴별 질문 틀 최다 몫의 최댓값, n}",
        "qagen.chunk_tokens": "각 자리 첫 생성 호출의 prompt_tokens 분포 {p50, p90, max, basis} — 틀(시스템 프롬프트) 토큰을 빼지 않은 값(조각 상한 다시 정하기의 상한선)",
        "qagen.cleanup": "정리 규칙 clean-gen-1 이 걷은 수 {head, tail, annotation, wrapper}",
        "qagen.models_used": "호출 기록에 나온 모델 수(같은 모델이 판정하면 1, 교차 판정(paired_models)이면 판정 모델이 더해져 2)",
        "qagen.pack": "쓴 생성기 묶음 {id, version, request_digest(요청 쪽 지문), check_digest(검사 쪽 지문)} — 묶음 판 이름과 지문(엔진 설계 §E7.3)",
        "qagen.judge_model": "2차 판정(왕복·망침 표본 칸 포함)을 맡은 모델 {paired = 교차 판정 여부, name = 판정 모델 등록부 이름, served_model = 판정 끝점의 서빙 모델 id} — 같은 모델이 판정하면 paired = false 이고 생성 모델과 같음",
        "qagen.endpoint": "끝점 0번 검사 사실 {served_model, max_model_len, models_sha256, json_schema, tool_calls, think_off(추론을 따로 칸에 내는 모델이면 null = 끌 수 없음·해당 없음), reasoning_channel?, fixed_prompt_tokens}",
        "qagen.checks": "검사 id → {run = 이 검사가 돈 시도 수, failed} (skip 은 run 에 안 셈)",
        "qagen.eval": "출력 쪽 오염 대조 {match_dropped = 「같음」으로 1차 탈락한 시도 수, similar_flagged = null(닮음 색인 없음), index}",
        "qagen.held_out_overlap": "산출 ∩ 평가 보존 단위 {doc = 보존 단위의 조각(문서째 보존 문서·보존 조항에 걸친 조각·조 대응 불확실 조각)에서 나온 산출 수, eval_match = 차단목록과 같은 줄이 있는 산출 수}",
        "qagen.held_out_overlap_total": "위 둘의 합(게이트 = 0, 파일럿에도)",
        "qagen.held_out_chunks": "보존 대조로 생성 전에 뺀 조각(skipped held_out — D2-0497 ②) {doc = 문서째 보존 문서의 조각, item = 보존 조항에 걸친 조각, unsure = 보존 조항이 있는 문서인데 조 대응을 확신할 수 없어 보수적으로 뺀 조각, kept_in_item_docs = 보존 조항이 있는 문서에서 남아 자리 배정에 든 조각 수, by_stratum{<층>: {doc, item, unsure, kept_in_item_docs}}}. 표본(limit)이면 뽑힌 조각 안에서 셈",
        "qagen.ledger": "손실 장부(공통 §A4) 문항 자리 층 in = out + Σdropped {in = 자리 수, out = generated, dropped{c1_<첫 이유>, c2, gen_failed}}",
        "qagen.excluded_addenda": "생성 전에 거른 법령·행정규칙 부칙 조각(조각 metadata.doc_kind = law_addenda·admrul_addenda — D2-0496) {enabled = 파라미터 exclude_addenda, chunks = 거른 조각 수(skipped addenda), by_stratum{<층>: n}, present_in_input = 이 실행이 읽은 조각 중 부칙 수(끈 경우에도 셈)}. enabled 가 false 면 chunks 는 0 이고 present_in_input 만 의미. 부칙이면서 다른 이유(generated_input·short·held_out·out_of_scope)로 먼저 빠진 조각은 chunks 에 안 들고 present_in_input 에만 듦",
        "qagen.selection": "생성 범위 고르기(엔진 gc-11 — D2-0498) {input_chunks = 입력 조각 수, in_scope_chunks = 해시 몫·원천별 부분 몫 안 조각 수, out_of_part, out_of_subset{<층>: n}, part·subsets = 파라미터 그대로(null = 전부), gated{ministry, src_field} = 범위 안에서 소관·원천 필드 거름으로 생성 전 뺀 조각 수(조각 줄 skipped)}. 자리 계획의 실행 전체 결정(참거짓 균형)·보존 판정 꼴·BM25 색인은 입력 전부로 짓고 몫 밖 조각은 장부에 줄이 없음",
        "qagen.chunk_ledger": "손실 장부 조각 층 in = out + Σdropped {in = 입력 조각 수, out = 자리 하나라도 채택된 조각, dropped{skipped_<이유>, check_failed_<stage>, gen_failed}}",
        "qagen.by_form": "꼴별 {<꼴>: {slots = 배정한 자리, accepted = 채택}}",
        "qagen.candidate_drops": "답 후보를 거른 이유별 수 {<이유>: n} — 생성이 열린 조각의 후보 추출 단계 집계. D2-0464 추가 거름: garbled:<이유>(원문 추출이 깨진 문장 — scattered_digits·punct_run·broken_thousands·dangling_end·revision_tag …) · multi_value:merged(범위·나열 수치를 한 정답으로 묶음) · multi_value:too_long(묶은 길이 초과로 구성원 전부 거름). 거른 것이 없으면 빈 객체(재지 않은 것이 아니라 0)",
        "qagen.forms_per_fact": "사실당 꼴 수(D2-0464) {facts_with_items, hist{\"1\": 사실 수, \"2\": …}, mean, multi_form_facts = 서로 다른 꼴 둘 이상이 채택된 사실, planned{facts, hist, mean}} — hist·mean 은 채택이 하나라도 있는 사실만, planned 는 문항 자리가 배정된 사실 전부",
        "qagen.form_mix": "채택 문항의 꼴 분포(D2-0464) {n, by_form{<꼴>: n}, share{<꼴>: 몫}} — n = 0 이면 share 는 빈 칸",
        "qagen.ambiguous_recorded": "모호함 기록(D2-0464 — 탈락 사유 아님, 기록만) {n = 판정이 「답이 둘로 읽힐 수 있다」고 했거나 같은 문장에 같은 꼴의 값이 나란한 채택 문항, judge, value, accepted, judge_unknown = 판정 기록이 없는 채택 문항(0 이 아니라 모름)}",
        "qagen.rules_recorded": "탈락시키지 않고 기록만 하는 규칙의 발동 수(D2-0469, 판 3.4) {candidate{generic_role_answer = 정답이 일반 역할어인 후보(법령 밖 갈래)}, slot{case_value_swap = 판례 사건 문장의 수치를 바꾼 거짓이 선 자리}, c1{answer_kind = 질문이 묻는 것과 정답 종류가 어긋난 글, topic_name_missing = 주제 이름을 안 부른 질문(교재·논문·매뉴얼)}, slots_seen = 문항 자리 수} — 코드가 돈 단계의 0 은 사실. 채택 문항에는 gen.recorded 로도 남음",
        "qagen.answer_shape": "사후 정답 검사 qg.answer_shape(판 3.7 — D2-0513: 생성·판정이 끝난 뒤 채택 문항만 다시 봄, 요청 바이트는 그대로) {checked = 검사에 든 문항(근접 중복 뒤 채택 후보), dropped = 내린 문항, by_rule{generic_answer, one_count_answer, answer_repeats_question, glued_number, period_dropped, example_value, cut_before_predicate} = 규칙별 걸린 수(한 문항이 여럿에 걸리면 각각 셈), first_rule{<규칙>: n} = 탈락 이유로 적은 첫 규칙} — 0 은 잰 값(걸린 것 없음)",
        "qagen.coverage": "덮음 {candidates = 후보 수(= 사실 수), covered_by_derive = derive 가 덮은 후보, dropped_identical = 같은 구간이라 뺀 후보, deferred_overlap = 겹쳐 뒤로 미룬 후보, uncovered_used, covered_used, derive_input = null(입력 없음) 또는 {inputs, records_read, records_matched}} + 사실 덮음(D2-0464) {facts = 생성이 열린 조각의 후보 구간 수, facts_planned = 문항 자리가 배정된 사실, facts_touched = 채택 문항이 하나라도 닿은 사실, planned_fraction, touched_fraction = facts_touched ÷ facts(주 지표 — 통과율은 보조), touched_of_planned}. 분모 0 이면 비율 null",
        "qagen.bm25": "역검색 순위 {n, k, rank_p50, rank_p90, rank_max, no_rank = 색인에 없어 순위를 못 낸 수, over_k = k 가 null 이면 null}",
        "qagen.roundtrip": "왕복 답 {run = 왕복 호출이 돈 자리, match = 코드 정답과 일치}",
        "qagen.question_evidence_overlap": "채택 질문의 글자 2-그램 가운데 근거 문장에 있는 몫 분포 {p50, p90, n} — 기록만(버리지 않음)",
        "qagen.truth_balance": "채택 참거짓 문항의 참·거짓 수 {true, false}",
        "qagen.share_projection": "유형 몫 미리 셈(advisory — 강제는 mix) {basis, model_generated_share, qagen_accepted, derive_records, by_form}. derive 입력이 없으면 model_generated_share 는 null",
        "qagen.sample": "표본 실행 {limit, units_in, units_taken, no_extrapolation?} — 표본이 아니면 null",
        "qagen.extrapolated_full": "표본 실행의 전체 외삽(공통 §A3) — 표본이 아니면 null, 비율을 못 내면 null + sample.no_extrapolation. 고정 몫(끝점 0번 검사·하네스 조립) 포함",
        "qagen.wall_seconds": "이 실행의 벽시계 초",
        "qagen.peak_rss_mb": "이 프로세스의 최대 상주 메모리(MB)",
        "qagen.dev_audit.counts": "audit_import: 개발 묶음 행·라벨 수 {rows, labels, buildable, unbuildable{<이유>: n}, rounds}",
        "qagen.dev_audit.rounds": "audit_import: 판마다 {n_rows, n_labels, layers{<층위>: n}, origin_matched} — 설계 §E9.10 (가) 구성표와 대조",
        "qagen.rejudge.counts": "rejudge: 판정 항목 셈 {judged, pass, fail, incomplete, c1_excluded, unbuildable{<이유>: n}, joined_by{position, sha, none}} — 단위 = 판정 항목",
        "qagen.rejudge.calls": "rejudge: 판정 호출 {sent, cached} — current 갈래의 기준 장부 항목은 sent 0",
        "qagen.rejudge.tap": "rejudge: 판정 탭 {base_judge_keys, seen_judge_keys, missing, extra} — 기준 장부의 판정·망침(·왕복) 호출 열쇠 집합과 재생 중 지나간 열쇠 집합",
        "qagen.judge_compare.arms": "judge_compare: 갈래마다 {kind, n_units, accept_rate, pass_defect_point, tokens_per_accepted} 요약",
        "qagen.judge_compare.decision": "judge_compare: 갈래마다 채택 판정 {<갈래>: adopt|reject|needs_labels} · 기준 갈래는 없음"
    }
}  # GENERATED
