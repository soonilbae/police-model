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
        "examgen.status": "닻 상태 개수 {generated, check_failed{c1, c2}, gen_failed{<전송 결함>: n}, skipped{<이유>: n}} — 장부에 줄이 있는 닻(표본이면 고른 닻만)",
        "examgen.ledger": "닻 장부 보존식 {in = 닻 줄 수, out = 채택, dropped{c1_<검사>, c2, gen_failed, skipped_<이유>}} — in = out + Σ dropped",
        "examgen.anchors": "닻 고르기 {rule = 고르는 법 판, pool = 풀 문장 수, skipped{source_not_allowed·held_out: n}(풀 전부에서 셈), not_chosen = 과목 몫·표본으로 고르지 않은 닻(장부 줄 없음 — pool = 장부 줄 + not_chosen), by_subject{<과목>: {pool, held_out, chosen}}, targets(★ EG2c 과목 목표·「그 밖」 상한·조 상한 중 하나라도 준 실행만 — 안 준 실행에는 칸 없음){target_total = 목표 크기(limit 또는 고를 수 있는 닻 전부), chosen, subject_other_max, not_in_pool[목표 비중이 있는데 풀에 닻이 없는 과목 — 목표 없는 실행은 null], by_subject{<과목>: {weight(목표 비중 — 그 밖·목표 없는 실행은 null), want(몫), available(조 상한 아래 고를 수 있는 수), chosen, short = want − chosen(풀이 모자람 — 목표 없는 실행은 null)}}, article(조 상한 준 실행만, 아니면 null){share_max, cap = 한 조 최대 닻 수, rounds, articles = 고른 닻의 조 수, max_share, top[[조, n]] 5, no_article = 조 밖 닻(교재·매뉴얼 등)}}}",
        "examgen.counts": "계수 {anchors = 생성이 돈 닻, vet = 참 보기 판정(true_vet 끔이면 null){assess{ran, ok, bad, reasons{<까닭 코드>: n}} = 눈 가린 Qwen 단계 · judge{judged = 판정 칸에 간 닻, ok, bad{<원문 점검 칸>: n}}}, abstain = 쓰기 단계가 「만들지 않음」이라 답한 닻, c1{<쓰기 단계 첫 탈락 이유>: 닻 수}(장부 dropped 와 같은 셈 — 연쇄 탈락을 겹쳐 세지 않음), assess{false, same, undecidable = 눈 가린 판정 라벨, elsewhere = made_true_by 가 빈 목록이 아닌 닻, point_miss = label 이 false 인데 point 가 바꾼 구간 밖}, judge{pass, fail{<이유 코드·판정 결과·코드 대조 c2.eg_*>: n}}, codes{ga, na, ma, ba, sa = 결함 코드별 질문(판 3 — 계약 §20.2)에 두 판정 가운데 하나라도 「예」라 답한 닻 수(각 판정의 마지막 답), missing = codes 다섯 칸이 다 있지 않은 판정 답 수}, adopted = 채택 레코드}",
        "examgen.by": "갈래별 {source·subject{<값>: {anchors = 생성이 돈 닻, adopted}}, gen_kind{<바꾼 요점 종류>: {adopted}}(종류는 채택 뒤에만 정해져 닻 수 칸 없음)}",
        "examgen.flags": "판 4(계약 §20.11 ③ (다)) — 기록만 표지 {<EG_FLAGS_V1 표지>: 채택 레코드 수}(gen.flags — 탈락시키지 않는 항목: 고친 point·quote 밖 · 눈 가린 판정/판정 칸의 가·마 · 판정 칸 원문 점검 · 항목 2·4·8·9 · 쉬움 한 표 easy_vote_1). 칸 전부, 없으면 0 · calibrate 는 null",
        "examgen.votes": "판 4(계약 §20.11 ③ (나)) — 쉬움 표 분포 {a2 = 눈 가린 판정 두 번 모두 ba(판정 안 부름), a1_j = 그 가운데 한 번 + 판정 칸 쉬움, a1_only, j_only, none} — 눈 가린 판정 첫 답이 경성을 통과하고 표를 다 읽은 닻(판정 칸이 경성 탈락이면 a2 밖 칸은 세지 않음 · calibrate 는 반복 0 의 거짓 보기)",
        "examgen.agree": "두 판정 일치표 {assess_false_judge_pass, assess_false_judge_fail, assess_false_not_judged = 눈 가린 판정은 false 인데 그 단계의 다른 검사로 판정 칸에 못 감, assess_same, assess_undecidable} — 눈 가린 판정까지 간 닻만",
        "examgen.span": "채택분의 바꾼 구간 크기 {from_eojeol·to_eojeol = 바뀐 어절 수(원문·새 쪽), chars = 바꾼 글자}{p50, p90, max, n}",
        "examgen.c1_pass_first": "첫 시도 1차(결정적) 검사 통과율 {n, pass, rate} — 엔진 공통 셈이라 여러 단계 묶음에서는 켜진 첫 단계의 첫 시도만 셈(true_vet 켬 = 참 보기 판정 단계, 끔 = 쓰기 단계 — 뒤 단계 탈락은 examgen.counts 를 봄). n = 0 이면 rate 는 null",
        "examgen.retry_recovery": "1차 탈락 가운데 재시도로 1차를 통과한 몫 {n, recovered, rate}(고쳐 쓰기는 쓰기 단계만 — 참 보기 판정·눈 가린 판정 단계·「만들지 않음」은 다시 쓰지 않음)",
        "examgen.c2_pass": "판정(교차 판정 모델 — 도구 반복)에 들어간 닻 가운데 통과 몫 {n, pass, rate}(코드 대조 c2.eg_* 탈락은 통과가 아님)",
        "examgen.accept_rate": "생성이 돈 닻 가운데 generated 몫 {n, generated, rate}",
        "examgen.reasons": "탈락 이유 분포(엔진 공통 셈) {c1{<검사 id>: 시도 수}, c2{<판정 결과>: 닻 수}}",
        "examgen.refusal_empty_rate": "거절·빈 양식 시도 몫(전체 시도 대비) — 시도가 없으면 null",
        "examgen.think_leak_rate": "생각 샘 시도 몫(전체 시도 대비)",
        "examgen.call_limit_rate": "호출 상한 도달 몫 {gen = 생성 칸 시도 대비, judge = 판정 닻 대비}",
        "examgen.throughput": "실행 벽시계 기준 {out_tokens_per_s, in_tokens_per_s, max_concurrency} — 끝점 usage 합 ÷ 벽시계",
        "examgen.latency_ms": "요청 하나(전송 재요청 포함)의 지연 {p50, p90, p99} 밀리초",
        "examgen.calls_per_unit": "닻당 생성 칸 모델 호출 수(참 보기 판정(켬일 때)·쓰기·눈 가린 판정 단계 합) {p50, p90, max}",
        "examgen.judge_calls_per_unit": "판정에 들어간 닻당 판정 칸 모델 호출 수(도구 반복 차례 포함) {p50, p90, max}",
        "examgen.self_check_calls": "닻당 생성 칸 자기 점검 도구 호출 수 — 이 도구는 생성 칸 도구가 없어 늘 0",
        "examgen.tokens": "끝점 usage 합 {in, out, per_accepted = (in+out) ÷ 채택 수}",
        "examgen.tokens_by_cell": "칸별 토큰 {gen(참 보기 판정·쓰기·눈 가린 판정 단계 합), judge, roundtrip, probe}{in, out}",
        "examgen.calls": "칸별 모델 호출 수 {gen, judge, roundtrip, probe} + 이번 실행에서 {sent = 끝점에 보냄, cached_partial, cached_reuse} · calibrate 는 + {total, replayed_from}(report.json 에는 두지 않음 — 재생 바이트 같음)",
        "examgen.judge_probe": "판정 망침 표본 감도 {n, caught, sensitivity, unbreakable, by_kind·caught_by_kind} — 채택 진술을 원문 그대로로 바꿔 판정(to_source). 기대 1.0. judge_probes = 0 이면 null",
        "examgen.chunk_tokens": "각 닻 첫 생성 호출(켜진 첫 단계 — true_vet 켬이면 참 보기 판정, 끔이면 쓰기)의 prompt_tokens 분포 {p50, p90, max, basis} — 틀 토큰을 빼지 않음",
        "examgen.cleanup": "정리 규칙 clean-gen-1 이 걷은 수 {head, tail, annotation, wrapper}",
        "examgen.models_used": "호출 기록에 나온 모델 수(교차 판정이면 생성 + 판정 = 2)",
        "examgen.pack": "쓴 생성기 묶음 {id, version, request_digest, check_digest}",
        "examgen.judge_model": "판정(망침 표본 포함)을 맡은 모델 {paired = 교차 판정 여부, name, served_model}",
        "examgen.endpoint": "끝점 0번 검사 사실 {served_model, max_model_len, models_sha256, json_schema, tool_calls, think_off, fixed_prompt_tokens}",
        "examgen.checks": "검사 id → {run = 이 검사가 돈 시도 수, failed} (skip 은 run 에 안 셈 — 엔진 공통 셈)",
        "examgen.eval": "출력 쪽 오염 대조 {match_dropped = 차단목록 「같음」으로 1차 탈락한 시도 수(이 도구는 1차 검사에 없어 늘 0), similar_flagged = null, index}",
        "examgen.held_out_overlap": "채택분의 보존 겹침 {doc = 보존 목록 문장에서 나온 채택 수, eval_match = 진술 norm-1 열쇠가 차단목록에 있는 채택 수}",
        "examgen.held_out_overlap_total": "위 둘의 합 — 0 이어야 함(postcheck gen.no_held_out 가 지킴)",
        "examgen.sample": "표본 실행 표지 {limit = 닻 N, units_in = 풀 문장 수, units_taken = 장부 줄 수} · calibrate 는 {limit = N, units_in = 거짓 보기 수, units_taken = 같은 수}(판정 범위를 줄이지 않음 — 계약 §20.9 ③) — 전체 실행이면 null",
        "examgen.extrapolated_full": "표본에서 외삽한 전체 실행 추정 {seconds, peak_rss_mb, basis} — 전체 실행이면 null",
        "examgen.wall_seconds": "실행 벽시계 초",
        "examgen.peak_rss_mb": "최대 메모리(MB)",
        "examgen.calibration": "판 3 calibrate 만(generate 는 null) — 판정 탐지력 보정(계약 §20.3 ④) {rule, accept_rule(판 4 — 채택 규칙 판 eg-accept-2), rows, positives, negatives, excluded{disagree, non_false_codes}, unjudged_rows = 전송 결함으로 못 잰 보기가 있어 혼동표 밖인 행, confusion{tp, fn, tn, fp}, recall, specificity, precision, recall_ci95_low(Wilson 95% 하한), by_half{tune, judge}{positives, negatives, confusion, recall, specificity, precision, recall_ci95_low}, by_source{<원천>}·by_sheet{<시트 id 앞 12>}{recall, specificity, positives, negatives}, by_code{ga, ma, ba = 그 코드를 적은 양성 행의 재현율}, per_step{assess, judge}{recall, specificity, confusion}(판 4: 판 2 판단의 몫 — assess = A1 경성 ∨ A1·A2 모두 쉬움, judge = 판정 칸 경성 ∨ 쉬움 「단독 신호」), targets, verdict(pass|fail|insufficient — 판정용 반만), labels_sha256, anchor_not_in_pool, anchor_text_mismatch, false_options, items = 판정한 (닻, 진술) 수, true_vet_items, unjudged{options{assess, judge, either}, options_rate, rows, rows_rate, by_reason{assess, judge}{<결과>: n}, by_endpoint{<등록부 이름>: {<결과>: n}}, timeout_s{<등록부 이름>: 초}} = 미판정(형식 탈락 c1.* 만 · c2.parse · c2.judge_incomplete · 전송 결함 — 결함도 통과도 아님, 혼동표 밖), repeat{n, items, agree_items, agreement, by_step{assess, judge}, flipped_items[]} = 반복 판정 일치(반복 k 의 판단 = A1 반복 k · A2 반복 k+1(돌아 감) · 판정 칸 반복 k), fix_round(= 판정 프롬프트 판 차의 큰 쪽 + 채택 규칙 판 − 1), max_fixes, disposition(pass|fix|hold), tune_misses{false_negative[], false_positive[], by_code{ga, ma, ba}[]} = 고침용 반 오답 행 id(판정용 반은 내지 않음)} — 위 셋 밖 수치는 모든 판정된 행 기준",
    },
}  # GENERATED
