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
        "sftgen.status": "조각 층 상태 개수 {generated, check_failed{c1, c2}, gen_failed, skipped{<이유>: n}} — 단위 = 장부에 줄이 있는 입력 조각",
        "sftgen.slot_status": "자리 층 상태 개수(엔진 공통 셈 — 자리 단위) {generated, check_failed{c1, c2}, gen_failed{<전송 결함>: n}, skipped{}}",
        "sftgen.ledger": "자리 장부 보존식 {in = 자리 수, out = 채택, dropped{c1_<검사>, c2, gen_failed}} — in = out + Σ dropped(생성 공통 §G3)",
        "sftgen.chunk_ledger": "조각 장부 보존식 {in = 조각 줄 수, out = 채택 자리가 있는 조각, dropped{skipped_<이유>, check_failed_<c1|c2>, gen_failed}}",
        "sftgen.excluded_addenda": "생성 전에 거른 법령·행정규칙 부칙 조각(조각 metadata.doc_kind = law_addenda·admrul_addenda — D2-0493 ②) {enabled = 파라미터 exclude_addenda, chunks = 거른 조각 수(skipped addenda), by_stratum{<층>: n}, present_in_input = 입력에 있던 부칙 조각 수(끈 경우에도 셈)}. 입력 조각 전부의 계획에서 셈(표본 실행이면 조각 장부에 없는 조각도 — 해시 몫(part·subsets) 밖 조각은 뺌). enabled 가 false 면 chunks 는 0 이고 present_in_input 만 의미",
        "sftgen.selection": "생성 범위 고르기(엔진 gc-11 — D2-0498) {input_chunks = 입력 조각 수, in_scope_chunks = 해시 몫·원천별 부분 몫 안 조각 수, out_of_part, out_of_subset{<층>: n}, part·subsets = 파라미터 그대로(null = 전부), gated{ministry, src_field} = 범위 안에서 소관·원천 필드 거름으로 생성 전 뺀 조각 수(조각 줄 skipped)}. 계획(설명형 몫 상한 포함)은 입력 전부로 짓고 몫 밖 조각은 장부에 줄이 없음",
        "sftgen.held_out_chunks": "보존 대조로 생성 전에 뺀 조각(skipped held_out — §11 B1, D2-0494) {doc = 문서째 보존 문서의 조각, item = 보존 조항에 걸친 조각, unsure = 보존 조항이 있는 문서인데 조 대응을 확신할 수 없어 보수적으로 뺀 조각, kept_in_item_docs = 보존 조항이 있는 문서에서 남은 조각, by_stratum{<층>: 같은 칸}}. 입력 조각 전부의 계획에서 셈(표본 실행이면 조각 장부에 없는 조각도)",
        "sftgen.form_fit": "꼴 맞춤·잘린 조각 거름(묶음 1.2 — 규칙 form_rules.yaml, D2-0539 감사) {rules = 규칙 판, dropped{<이유>: n} = 자리를 짓지 않은 핵심 후보 수(parallel_list = 순서 표지 없는 절차 목록 · list_cut_tail = 목록이 열린 조각 끝까지 감 · list_glued = 번호 목록 원소 안에 다음 항목이 붙음 · dangling_body = 정의·규칙 문장이 본문을 「다음 각 호」로 밖에 둠 · span_cut_tail = 설명형·두 곳 비교 구간이 열린 조각 끝에 닿음 · span_cut_head = 설명형 구간이 열린 조각 처음에서 시작), by_form{<꼴>: {<이유>: n}}, chunks_no_slot = 거른 후보가 있고 자리가 하나도 없는 조각 수}. 이 run 범위(해시 몫) 안 조각의 계획에서 셈(표본 실행이면 조각 장부에 없는 조각도). 걸린 것이 없으면 dropped 는 빈 표",
        "sftgen.c1_pass_first": "첫 시도 1차(결정적) 검사 통과율 {n = 생성이 돈 시도 단위, pass, rate}(질문·응답 두 단계의 첫 시도를 함께 셈). n = 0 이면 rate 는 null",
        "sftgen.retry_recovery": "1차 탈락 가운데 재시도로 1차를 통과한 몫 {n, recovered, rate}",
        "sftgen.c2_pass": "판정(교차 판정 모델 — 도구 반복)에 들어간 자리 가운데 통과 몫 {n, pass, rate}",
        "sftgen.accept_rate": "생성이 돈 자리 가운데 generated 몫 {n, generated, rate}",
        "sftgen.reasons": "탈락 이유 분포(엔진 공통 셈) {c1{<검사 id>: 시도 수}, c2{<판정 결과>: 자리 수}}",
        "sftgen.refusal_empty_rate": "거절·빈 양식 시도 몫(전체 시도 대비) — 시도가 없으면 null",
        "sftgen.think_leak_rate": "생각 샘 시도 몫(전체 시도 대비)",
        "sftgen.call_limit_rate": "호출 상한 도달 몫 {gen = 생성 칸 시도 대비, judge = 판정 자리 대비}",
        "sftgen.throughput": "실행 벽시계 기준 {out_tokens_per_s, in_tokens_per_s, max_concurrency} — 끝점 usage 합 ÷ 벽시계",
        "sftgen.latency_ms": "요청 하나(전송 재요청 포함)의 지연 {p50, p90, p99} 밀리초",
        "sftgen.calls_per_unit": "자리당 생성 칸 모델 호출 수(질문·응답 두 단계 합) {p50, p90, max}",
        "sftgen.self_check_calls": "자리당 생성 칸 자기 점검 도구 호출 수 — 이 도구는 생성 칸 도구가 없어 늘 0",
        "sftgen.tokens": "끝점 usage 합 {in, out, per_accepted = (in+out) ÷ 채택 수} — 채택 1건당 토큰(대량 예산 재료)",
        "sftgen.tokens_by_cell": "칸별 토큰 {gen(질문·응답 단계 합), judge, roundtrip, probe}{in, out}",
        "sftgen.calls": "칸별 모델 호출 수 {gen, judge, roundtrip, probe} + 이번 실행에서 {sent = 끝점에 보냄, cached_partial, cached_reuse}",
        "sftgen.judge_calls_per_unit": "판정 칸을 부른 자리당 판정 칸 모델 호출 수 {p50, p90, max}",
        "sftgen.judge_probe": "판정 망침 표본 감도 {n, caught, sensitivity, unbreakable = 망칠 자리가 없어 못 만든 수, by_kind·caught_by_kind = 망침 갈래별} — judge_probes = 0 이면 null",
        "sftgen.chunk_tokens": "각 자리 첫 생성 호출(질문 단계)의 prompt_tokens 분포 {p50, p90, max, basis} — 틀 토큰을 빼지 않음",
        "sftgen.cleanup": "정리 규칙 clean-gen-1 이 걷은 수 {head, tail, annotation, wrapper}",
        "sftgen.models_used": "호출 기록에 나온 모델 수(교차 판정이면 생성 + 판정 = 2)",
        "sftgen.pack": "쓴 생성기 묶음 {id, version, request_digest(요청 쪽 지문), check_digest(검사 쪽 지문)}",
        "sftgen.judge_model": "판정(망침 표본 포함)을 맡은 모델 {paired = 교차 판정 여부, name, served_model}",
        "sftgen.endpoint": "끝점 0번 검사 사실 {served_model, max_model_len, models_sha256, json_schema, tool_calls, think_off, fixed_prompt_tokens}",
        "sftgen.checks": "검사 id → {run = 이 검사가 돈 시도 수, failed} (skip 은 run 에 안 셈)",
        "sftgen.eval": "출력 쪽 오염 대조 {match_dropped = 차단목록 「같음」으로 1차 탈락한 시도 수, similar_flagged = null, index}",
        "sftgen.held_out_overlap": "채택분의 보존 겹침 {doc = 보존 단위의 조각(문서째 보존 문서·보존 조항에 걸친 조각·조 대응 불확실 조각)에서 나온 채택 수, eval_match = 차단목록 열쇠와 같은 채택 수}",
        "sftgen.held_out_overlap_total": "위 둘의 합 — 0 이어야 함(postcheck gen.no_held_out 가 지킴 — 게이트 없음, 계약 §11)",
        "sftgen.sample": "표본 실행 표지 {limit = 계획 자리 N, units_in = 입력 조각 수, units_taken = 조각 줄 수} — 전체 실행이면 null",
        "sftgen.extrapolated_full": "표본에서 외삽한 전체 실행 추정 {seconds, peak_rss_mb, basis} — 전체 실행이면 null",
        "sftgen.wall_seconds": "실행 벽시계 초",
        "sftgen.peak_rss_mb": "최대 메모리(MB)",
        "sftgen.by_form": "꼴별 {planned = 장부 자리, generated, c1, c2, gen_failed}",
        "sftgen.by_stratum": "층별 {planned, generated, c1, c2, gen_failed}",
        "sftgen.by_asker": "질문자별 {planned, generated, c1, c2, gen_failed}",
        "sftgen.explanatory_share": "설명형 몫 {accepted, accepted_total, accepted_share, planned, planned_total, planned_share, max_share, over_max = 채택 몫이 상한을 넘었나(경고 — 최종 집행은 mix, D2-0487 ③)}",
        "sftgen.share_tags": "채택 레코드의 경찰 몫 이름 → 수(D2-0487 ⑦ — 논문 층은 몫 이름 없음)",
        "sftgen.question_diversity": "채택 질문 다양성 {n, unique_ratio = 정규화 질문 고유 몫, top_template_share = 가장 흔한 질문 뼈대(낱말을 지운 꼴) 몫}(v1 R-S2)",
        "sftgen.answer_chars": "채택 응답 글자 수 {p50, p90, max, n} — 응답을 자르지 않음(상한 집행은 mix)",
        "sftgen.evidence_per_answer": "채택 응답당 근거 인용 수 {p50, p90, max, n}",
        "sftgen.c1_reasons": "1차 탈락 이유 → 시도 수(질문·응답 단계 검사 id)",
        "sftgen.c2_reasons": "판정 탈락 이유 코드 → 수(점검표 이유·엔진 판정 결과 — 고쳐 쓰기 전 첫 판정 포함)",
        "sftgen.dedup_dropped": "run 끝 중복 제거(sg.dedup)로 내려간 자리 수 — 내려간 자리의 생성·판정 호출은 이미 쓴 것",
        "sftgen.near_band_hits": "질문 근접 대조(sg.eval_near) 탈락 갈래 {exact = 완전 일치(틀 뗀 글 포함), band = 밴드 열쇠 3개 이상 + 길이 비 0.5 이상}",
        "sftgen.rule_threshold_share": "사례 적용 계획 자리 가운데 규칙 문장에 「수치 + 경계어」 짝이 있는 몫 {n, with_threshold, share}(GE118 ② 결정 재료)",
        "sftgen.rule_fires": "검사 id → {fired = 돈 시도 수, failed}(규칙 정리 재료 — D2-0468 ⑤)",
        "sftgen.lead_order_word": "절차 순서 자리의 목록 앞 머리에 「순서·절차·단계」 낱말이 있는 수 {steps_slots, with_order_word} — 기록만 하는 표지(파일럿에서 유지/삭제)",
    },
}  # GENERATED
