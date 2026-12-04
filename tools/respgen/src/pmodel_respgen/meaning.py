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
        "값의 뜻 — 0 은 「재어 보니 0」, null 은 「재지 않음·잴 것이 없음」(옆 칸에 까닭). 단위 = 입력 기록(표본이면 고른 기록). 대상 = 대상 표 RW_SCOPE_V1 의 꼴·과제.",
        "가짜 엔진(engine.name = fake) 산출의 길이(글자를 토큰으로 셈)·분포 격차(sha 에서 나온 뜻 없는 값)는 배선 점검용 — 실엔진 값과 비교하지 않음.",
    ],
    "names": {
        "respgen.counts": "{in = 입력 기록, in_scope = 대상, rewritten = 대상·통과(새 응답), passed_through = 대상 밖(그대로), dropped{option_markers, gold_unverifiable, prompt_too_long = 렌더한 프롬프트 토큰 + 출력 상한 > 모델 문맥 상한(rw-ctx-1 — 엔진에 보내지 않음), no_answer_line, answer_mismatch, too_long, lang, evidence_unsupported = 빈칸 과제 근거에 빈칸 표지가 남거나 답 글이 없음(rw-evidence-1 — D2-0654 ①)} = 대상·실패(내지 않음), by_task{과제: 같은 꼴 — 대상 과제만}}. in = rewritten + passed_through + Σdropped. rewritten 에는 원 응답 유지 과제(rw-keep-1 — deadline_calc, D2-0654 ③: 모델 없이 마지막 줄만 정규 꼴)의 통과도 듦",
        "respgen.gold_unverifiable": "정답 확인(§6 1b) 실패 {total = counts.dropped.gold_unverifiable, by_kind{unparsed = 항목 목록 정답의 조각을 하나도 못 읽음, partial_items = 일부 조각만 못 읽음(규칙 gold-items-1 — D2-0588 ③), other = 그 밖(정답 칸 없음·꼴 어긋남·검증기 자기 대조 실패)}, by_task{과제: by_kind 같은 꼴 — 실패가 있는 과제만}, rule = gold-items-1}. total = Σby_kind",
        "respgen.pass_rate": "{by_task{과제: rewritten / in_scope}} — 대상이 0 인 과제는 키 없음",
        "respgen.low_pass_tasks": "통과율 < LOW_PASS_FLAG_V1(0.5)인 과제 목록 — 보고 표시만(기계가 멈추지 않음, §7)",
        "respgen.len_tokens": "새 응답(정규 꼴 답 줄 포함)의 토큰 수 {p50, p90, max} — 통과가 0 이면 셋 다 null",
        "respgen.citation_unverified_rate": "새 응답 근거 글(답 줄 제외)의 조문 인용 가운데 근거·새 사용자 턴·정답 꼴 어디에도 없는 몫 — 보고만(채택에 쓰지 않음). 인용이 0 이면 null",
        "respgen.gap": "분포 격차 {sample_n, nll_old, nll_new} — 모델이 다시 쓴 통과 기록(원 응답 유지 과제 빼고, 원·새 프롬프트+응답이 문맥 상한 안인 것만) sha256(rw:<seed>:<id>) 순 앞 2,000 에서 재작성 모델이 원 응답·새 응답(각자의 사용자 턴)의 assistant 토큰에 매기는 평균 음의 로그 우도. 통과가 0 이면 sample_n 0 · 둘 다 null",
        "respgen.think_leak": "생성 출력(원 응답 유지 과제는 원 응답) 가운데 생각 구간 표지(<think>·</think>)가 남았던 수(채택 전에 지움 — 사유 아님)",
        "respgen.engine": "{name = vllm | fake, version, batch, max_new_tokens, batch_invariant = 엔진의 배치 불변 계산 모드를 켰는지(모르면 null)}",
        "respgen.sample": "표본 실행 {limit, units_in = 입력 기록 전부, units_taken = 고른 기록, no_extrapolation?} — 표본이 아니면 null",
        "respgen.extrapolated_full": "표본 실행의 전체 외삽(공통 §A3) {basis{by = 기록, ratio, inherited}, wall_seconds, fixed_seconds = 입력을 고르기 전까지, peak_rss_mb(memory_rule = streaming — 표본 peak 그대로), base_rss_mb} — 표본이 아니면 null",
        "respgen.wall_seconds": "이 실행의 벽시계 초",
        "respgen.peak_rss_mb": "이 프로세스의 최대 상주 메모리(MB — 엔진 작업 프로세스는 빠짐)",
        "respgen.selfrw.counts": "selfrw(판 3·4 — 다른 명령은 null) {in = 고른 기록, applied = 새 응답으로 바꾼 기록, kept_original{multi_turn, prompt_too_long, think_leak, too_long, empty, no_answer_line, answer_mismatch, facts_lost, cites_hidden_context, lang, seq_over} = 처분 keep_original 이면 지금 응답 그대로 둔 기록(사유별), dropped{같은 사유} = 처분 drop 이면 뺀 기록, by_kind{answer_line | free: 같은 꼴}, by_source{원천: 같은 꼴}}. in = applied + Σkept_original + Σdropped(multi_turn 기록은 by_kind 밖). 〔판 4 보강 §26.5 — mode rejection 의 사유 칸 = {multi_turn, not_answer_record, prompt_too_long, think_leak, too_long, empty, no_answer_line, answer_mismatch, cites_hidden_context, lang, seq_over}(facts_lost 없음) · not_answer_record(자유 글 — 생성하지 않음)는 on_fail 과 무관하게 kept_original〕",
        "respgen.selfrw.len_tokens": "selfrw {new{p50, p90, p99, max} = 적용 기록의 새 응답 토큰, original{…} = 고른 기록(두 턴)의 지금 응답 토큰 — 같은 토크나이저}. 없으면 넷 다 null",
        "respgen.selfrw.hit_max_share": "selfrw 엔진에 보낸 생성 가운데 출력 상한(max_new)에서 잘린 몫 — 보낸 것이 0 이면 null",
        "respgen.selfrw.facts": "selfrw 자유 글 기록의 사실 보존(srw-facts-1) {checked = 사실 열쇠(수치 조각·조문 표기)가 있는 생성 기록 수, kept_share{p10, p50} = 지킨 몫 분포(잰 것이 없으면 null), no_keys = srw-facts-1 까지 온 자유 글 기록 가운데 참고 답에 사실 열쇠가 없어 잴 것이 없던(통과로 센) 수}. checked + no_keys = 사실 검사까지 온 자유 글 기록",
        "respgen.selfrw.citation_new_rate": "selfrw 적용 기록의 새 응답 조문 인용(제N조) 가운데 지금 응답·사용자 턴·근거 어디에도 없는 몫 — 보고만(채택에 쓰지 않음). 인용이 0 이면 null",
        "respgen.selfrw.hidden_cite": "selfrw 숨은 근거 인용 거름(판 4 srw-cite-1 — 표현 묶음 SRW_HIDDEN_CITE_V2) {checked = 검사까지 온 후보 수, hits = cites_hidden_context 로 처분한 수, by_group{label = 프롬프트 칸 이름 꼴, passage = 지문 가리킴 꼴}(걸린 꼴 — 한 기록이 둘 다면 둘에 셈), by_kind{answer_line, free}, by_evidence{span, turn, lookup, none}(답 줄 기록만 — 근거 종류)}. 보고만(문턱 없음)",
        "respgen.selfrw.answer_check": "selfrw 답 줄 기록의 답 대조 방법별 수 {verifier = 대상 표 검증기로 대조, fallback = 검증기가 지금 응답 자체와도 맞지 않아 정규화 대조로 내림, normalized = 대상 표 밖이라 처음부터 정규화 대조}. 새 글에 답 줄이 없던 기록(no_answer_line)은 셈 밖",
        "respgen.selfrw.rejection": "selfrw 모드 rejection(판 4 보강 §26.5 — 모드 없는 selfrw·다른 명령은 null) 거부 표집 {targets = 답 줄 기록 수(생성 대상), accepted = 그 가운데 정답 일치로 채택, accept_share = accepted ÷ targets(대상 0 이면 null), kept_original{prompt_too_long, think_leak, too_long, empty, no_answer_line, answer_mismatch, cites_hidden_context, lang, seq_over} = 처분 keep_original 일 때 원 응답을 둔 답 줄 기록(사유별 — 자유 글의 not_answer_record 는 셈 밖), by_form{<meta.task.form>: {targets, accepted}}, by_source{<원천>: {targets, accepted}}} — 문턱 없음(보고만)",
        "respgen.selfrw.teacher": "selfrw 교사 모드(판 4 보강 2 §28.5 — 학생 입력이 있는 rejection 만, 그 밖은 null) {mode = local(지역 교사 체크포인트) | served(우리 끝점), name = 교사 이름(meta.selfrw.model.name), student = 학생 체크포인트 산출 이름, samples = 문항당 표집 수 k, served{endpoint_model = /v1/models 의 서빙 이름, calls = 보낸 요청 수(문항당 하나 — n = k), resent = 전송 재요청 수, latency_ms{p50, p90} = 요청 마지막 시도의 시간} | null(지역 교사)} — 보고만. 〔k > 1(srj-2)이면 respgen.selfrw.rejection 에 칸 accepted_at{<표본 번호>: 채택 수} 가 더해짐 — k = 1 은 칸 없음〕",
        "respgen.selfrw.fill": "selfrw 모드 rejection_rewrite(판 4 보강 3 §32.5 — 다른 모드·다른 명령은 null) 교사 응답 전량 덮기 {routes{teacher_correct = 1차 거부 표집(srj-1)에서 정답 일치로 채택, rewritten_with_answer = 1차에서 떨어진 답 줄 기록(사유 무관)을 정답·참고 풀이·근거를 주고 다시 써 통과(srw-3), facts_rewrite = 자유 글을 사실 보존 재작성해 통과(srw-3 · facts_keep_min), kept_original = 처분 keep_original 로 원 응답 유지(두 차 모두 실패 · 다턴), dropped = 처분 drop 으로 뺌}, pass1{targets = 답 줄 기록, accepted, failed{prompt_too_long, think_leak, too_long, empty, no_answer_line, answer_mismatch, cites_hidden_context, lang, seq_over}}, pass2{answer_line{targets, accepted, failed{1차와 같은 아홉}}, free{targets, accepted, failed{prompt_too_long, think_leak, too_long, empty, facts_lost, cites_hidden_context, lang, seq_over}}}, by_form{<meta.task.form>: {targets, teacher_correct, rewritten_with_answer, kept = 두 차 모두 실패(처분 on_fail)}}(답 줄 기록), by_source{<원천>: {in, teacher_correct, rewritten_with_answer, facts_rewrite, kept = 적용 안 됨(다턴 포함)}}(in = 세 경로 + kept), len_tokens{teacher_correct | rewritten_with_answer | facts_rewrite: {p50, p90, p99, max}}(새 응답 — 학생 토크나이저)}. Σroutes = counts.in · 문턱 없음(보고만). 〔이 모드의 hit_max_share·think_leak·hidden_cite·answer_check 는 두 차 생성의 합 · respgen.selfrw.rejection 은 null(1차 셈은 pass1)〕",
        "respgen.selfrw.rationale": "selfrw 모드 rejection_rewrite(§32.5 — 다른 모드·다른 명령은 null · 판 4 보강 4 §34.5: 교사 생각 켬 갈래는 mode rejection 이어도 값 — 경로 teacher_correct·kept_original 만) 보이는 풀이 셈 rsn-1(보고만 — 열린 결정 Q2-249 [3] 재료, 판정 없음) — 산출 기록 전부(적용·원 응답 유지): {answer_line{n, tokens{p50, p90}, share_ge{1, 32, 64, 128} = 풀이 글(마지막 답 줄을 뺀 글 · NFC · 앞뒤 공백 지움)의 학생 토큰 수가 그 눈금 이상인 몫(눈금 RSN_CUTS_V1), by_route{teacher_correct | rewritten_with_answer | kept_original: 같은 꼴}}, free{n, tokens{p50, p90}} = 자유 글 응답 전부의 학생 토큰}. 다턴 기록은 셈 밖 · n 이 0 이면 나머지 null",
        "respgen.selfrw.think": "selfrw 교사 생각 켬 갈래(판 4 보강 4 §34.5 — 규칙 srt-1, teacher_thinking = visible 일 때만 값 · 다른 갈래·다른 명령은 null) {form = visible, rule = srt-1, targets = 엔진에 보낸 생각 켬 생성 수(1차 + 2차 — 프롬프트 초과로 보내지 않은 것 밖), closed = 생각 칸이 모두 닫힌 생성, unclosed = 마지막 생각 칸이 닫히지 않은 생성(→ too_long) · targets − closed − unclosed = 생각 칸 없이 답한 생성, multi_channel = 생각 칸 둘 이상(→ think_leak), thought_empty = 생각 글이 비어 새 응답 = 보이는 답 글만인 생성, special_left = 특수 토큰 글자(SRT_SPECIAL_V1)가 보이는 글·생각 글에 남은 생성(→ think_leak), too_long_response = 새 응답 학생 토큰 > SRT_RESPONSE_MAX_V1 1,536(→ too_long), thought_tokens{p50, p90, p99, max} · response_tokens{같은 꼴} = 채택 기록의 생각 글·새 응답 학생 토큰, thought_hangul_share{p10, p50} = 닫힌 생각 칸 하나인 생성의 다듬은 생각 글 한글 몫(채택 여부 무관 — 영어 생각 몫을 보는 칸, 글자 없으면 셈 밖), by_pass{pass1 | pass2_answer | pass2_free: {targets, closed, unclosed, accepted}}(차별 — targets = 그 차에 보낸 생성 · accepted = 그 차에서 최종 채택 · Σ targets = targets), by_route{teacher_correct(정답 없이 맞힌 경로) | rewritten_with_answer(정답 제시 재작성 경로) | facts_rewrite: {targets = 그 경로의 차에 든 기록(프롬프트 초과 포함), accepted, accept_share, rationale_share_ge32 = 채택 기록 가운데 답 줄 앞 풀이 ≥ 32 학생 토큰 몫(답 줄 경로만 — facts_rewrite 는 null), thought_tokens{p50, p90}, response_tokens{p50, p90}}}}. 경로 둘(정답 없이 / 정답 제시)은 섞어 보고하지 않음 · mode rejection 은 pass1·teacher_correct 만 값 · 문턱 없음(보고만)",
        "respgen.selfgen.counts": "selfgen(판 3 — 다른 명령은 null) {in = 입력 기록, taken = 고른 기록(sg-take-1 앞 take — 표본이면 그 안 앞 limit), generated = 생성 통과(산출 기록), dropped{prompt_too_long, think_leak, too_long, empty}}. in = (in − taken) + generated + Σdropped",
        "respgen.selfgen.len_tokens": "selfgen 새 응답 토큰 {p50, p90, p99, max} — 통과가 0 이면 넷 다 null",
        "respgen.selfgen.len_tokens_original": "selfgen 같은 기록(생성 통과)의 원 첫 응답 토큰 {p50, p90, p99, max} — 같은 토크나이저",
        "respgen.selfgen.hit_max_share": "selfgen 엔진에 보낸 생성 가운데 출력 상한(SG_MAX_NEW_V1 = 1024)에서 잘린 몫 — 보낸 것이 0 이면 null",
        "respgen.selfgen.truncated_turns": "selfgen 고른 기록 가운데 첫 user 뒤 턴을 버린 기록 수·버린 턴 수 {records, turns}(sg-turns-1)",
        "respgen.selfgen.forms": "selfgen 꼴 셈 gp-1(mix §36.5 와 같은 함수의 사본) {rule, records = 생성 통과, original{code_fence, latin_major, multi_sentence} = 원 첫 응답의 몫, new{같은 칸} = 새 응답의 몫} — 통과가 0 이면 몫 null",
        "respgen.qgen.counts": "qgen(판 5 §35.15 — 다른 명령은 null) {chunks = 다룬 청크(표본이면 고른 것), chunks_empty_plan = 계획이 빈 청크(SOURCE_LIMITED — 지어내지 않음), chunks_skipped{held_doc, held_item, held_unsure = 보존 단위 청크(qg.held_out — 계획하지 않음), addenda = 부칙 조각, prompt_too_long = 계획 요청이 문맥 상한(엔진 문맥 − think_max_new)을 넘음(셈 — 엔진에 보내지 않음), plan_failed = 계획 JSON 형식 실패(다시 1회 뒤)}, facts{planned = 계획 사실 전부, kept = 계획 코드 확인을 지난 사실, by_kind{사실 종류: n}}, slots = 자리(사실 × 꼴), candidates = 후보(자리 × overgen), kept = 코드 검사를 지난 후보(status candidate), dropped{<사유 — 닫힌 목록 qg_drop_reason>: n}(0 인 사유는 칸 없음), by_form{<꼴>: {slots, candidates, dropped}}, by_source{<원천>: {chunks, facts, slots, candidates, dropped}}}. candidates = kept + Σdropped. kept 가 0 이면 사후 검사 qg.no_candidates 실패(산출을 확정하지 않음 — 이 셈은 남은 _tmp 산출의 measures.json 에서 봄)",
        "respgen.qgen.shuffle": "qgen 보기 섞기 qg-shuffle-1 — 코드 검사를 지난 4지 후보 {by_letter{A, B, C, D} = 정답 위치 수(위치별 차이 ≤ 1), longest_is_answer_share = 정답 보기가 홀로 가장 긴 몫(4지가 0 이면 null), option_len_cv{p50, p90} = 문항별 보기 길이 변동계수(없으면 null)}",
        "respgen.qgen.self_solve": "qgen 31B 재풀이 꼬리표(거름에 쓰지 않음 — §35.10) {k = 후보당 표집 수, agree_share = 정답과 같은 답의 몫(분모 = 채택 후보 × k — 없으면 null), quote_ok_share = 인용이 청크(+붙인 근거)에 그대로인 몫, by_form{<꼴>: {n, agree_share, quote_ok_share}}}",
        "respgen.qgen.report_only": "qgen 「보고만」 검사(설정 qa.gen.checks_report_only 의 qg.* 이름 — §35.10 거름 권한 표) {<검사 이름>: {checked = pass·fail 로 판정한 후보 수(skip 빼고), hits = fail 수(탈락시키지 않음), hit_ids_sha256 = 적중 후보 id(정렬·줄바꿈 이음)의 sha256}} — 감사가 정밀도를 재는 재료",
        "respgen.qgen.cost": "qgen 생성 비용(§35.15 — R-qg2 보정: own/cumulative 꼴, qgen 은 첫 단계라 own = cumulative) {own{gpu_seconds = 첫 엔진 기동부터 끝까지 벽시계 × 띄운 엔진 수(기계·재개에 따라 달라짐 — 내용 qgen.json 밖), gen_calls = 엔진에 보낸 31B 호출 수(계획·생성·재풀이 — 문맥 초과로 보내지 않은 것 빼고), gen_tokens{in, out}, verify_calls = 0, verify_tokens{in, out, reasoning} = 0}, cumulative{gpu_seconds, gen_calls, verify_calls}, engines = 띄운 엔진 수}. 사후 검사가 실패한 run(qg.no_candidates)도 남은 _tmp 산출의 measures.json 에 남음(비용 장부 재료 — §35.17 ⑤)",
        "respgen.qverify.counts": "qverify(판 5 §35.15 — R-qg2, 다른 명령은 null) {in = 검증한 후보(qgen status candidate — 표본이면 고른 것), dispositions{pass, pass_split, dropped, verify_missing}, dropped{<사유 — qg_drop_reason + used_in_sft>: n}, by_form{<꼴>: {in, pass, pass_split, dropped, verify_missing}}, by_key_kind{code | model: 같은 꼴}, by_source{<원천>: 같은 꼴}}. in = Σdispositions(결측은 채택도 탈락도 아님)",
        "respgen.qverify.yield": "qverify 실측 채택률(교훈 §0.1 ② — 처리량 어림 재료) {per_chunk{accepted{p10, p50, p90} = 청크별 최종 채택 수(후보·사실이 있던 청크 전부 — 0 포함), zero_share = 채택 0 청크 몫, chunks}, accept_share = 채택 ÷ 검증한 후보, per_slot = 채택 자리 ÷ 후보가 있던 자리}",
        "respgen.qverify.chunk_forms": "qverify 청크별 꼴 다양화(리뷰 084019Z 지적 3 — 중복 제거 뒤) {distinct_forms{p10, p50, p90}, share_ge4 = 서로 다른 꼴 ≥ 4 인 청크 몫, share_ge4_eligible = 계획 사실 ≥ 2 인 청크 가운데 그 몫(Q2-275 판정 칸 — 대상이 없으면 null), below4_reasons{facts_lt2, forms_unavailable = 후보 꼴 자체가 4 미만, dropped_in_verify = 검증에서 빠져 4 미만, dedup = 검증은 4 이상이었는데 거름(차단·겹침·중복·자리 고르기) 뒤 4 미만}, form_mix{<꼴>: 채택 몫}}",
        "respgen.qverify.coverage": "qverify 사실 덮음 {facts_planned = qgen 계획 코드 확인을 지난 사실, facts_touched = 채택 문항이 닿은 사실, touched_share, forms_per_fact{1, 2 = 2 이상}}",
        "respgen.qverify.judge": "qverify 판정자 흔들림(교훈 교훈 8) {blind_agree_between_seeds = 맹검 두 씨앗 답이 같은 몫(둘 다 답한 후보만 — 없으면 null), split_share = 검증 단계 pass_split ÷ 검증 통과, uniqueness_fail_share = 유일성 실패 ÷ 판정된 유일성, axis{scope_narrow_yes, modality_changed, not_general} = 축별 「실패」 몫(판정된 것만), contradictory_label_share = 라벨 모순(결측 처리) ÷ 축 호출, method = blind2 | teacher_vote, vote?{k_min, rule}}",
        "respgen.qverify.cross_mode": "qverify 용도 간 겹침 qv-xmode-1(§35.13 ①′ — RL 에서만 값, 다른 용도 null) {start{trace_content_id, checkpoint{content_id, role, step}, steps_counted, records_content_id, init_content_id}, start_mix, start_trained, trained_records = ids.json.counts.trained 를 옮겨 적음, records_seen = start_mix ∩ lists/trained.json 에서 실제로 읽은 기록, question_keys, fact_keys, fact_key_unrecoverable = 사실 열쇠를 지을 수 없는 학습 기록 수, hits{question, fact, both}, hits_by_origin{qgen, existing}, dropped, cpt_overlap = null(CPT 담금질 산출을 받지 않음 — 재지 않음, 옆칸 cpt_overlap_why)}",
        "respgen.qverify.report_only": "qverify 「보고만」 축 질문(설정 qa.gen.checks_report_only 의 qv.axis.* — §35.10 거름 권한 표) {<이름>: {checked = 판정된 후보 수(결측 빼고), hits = 「실패」 판정 수(탈락시키지 않음 — 꼬리표 report_only:<이름>), hit_ids_sha256}}",
        "respgen.qverify.missing": "qverify 끝점 결측(품질로 세지 않음 — §35.11 ⑤) {calls = 장부 줄(보낸 요청 — 다시 보내기 포함), length = finish_reason length·문맥 초과, empty = 구조 출력 본문 빔, form = 구조 출력이 스키마에 안 맞음, connect = 전송 실패, contradictory = 축 라벨 모순(결측으로 다시 보냄), retried = 다시 보낸 요청 수, final_missing = 처분 verify_missing 후보 수, share = final_missing ÷ in, max_share = 상한(qa.gen.verify.missing_max_share — 넘으면 사후 검사 qv.missing_share 실패 · verify_missing_excess)}",
        "respgen.qverify.balance": "qverify 채택 4지 보기 균형(경보 qv-bal-2 — 투입 기준 아님, 경보가 나도 산출은 냄) {n = 채택 4지 수, rule, by_letter_candidates{A, B, C, D} = 검증 전 위치별 4지 후보 수(qgen 이 위치 차이 ≤ 1 로 맞춘 값 — 표본이면 고른 것), by_letter = 채택 위치별 수, unique_longest = 유일 최장 보기가 있는 채택 문항 수(m), unique_longest_is_answer = 그중 정답이 최장인 수(c), longest_is_answer_share = c ÷ n, option_len_cv{p50, p90}, alarm{rule, alpha = 0.01/4, position{state ∈ alarm | ok | no_subject(n = 0), n, bounds = [lo, hi] 정확 이항(n, 1/4) 양쪽 α/2, out = 폭 밖 글자}, longest{state, m, c, p_tail = P(X ≥ c | 이항(m, 1/4)) — ≤ α 이면 alarm · m = 0 이면 no_subject}} | null(CPT 는 보고만 — alarm_why)} · 사후 검사 qv.balance 는 다시 센 값이 머리 balance·이 칸과 다를 때만 실패",
        "respgen.qverify.leak": "qverify 평가 누출·차단(§35.13 ③ — mix mix.near_block 과 같은 칸 이름, 몫별 건수만) {list_content_id = 지문 목록 판 식별자, rule = 판정 함수 이름(ndb-1 | 시험 손잡이 fake-ndb-0), checked = 대조한 문항, hits{exact, band, by_part{<몫>: n}}, unscannable = 대조할 질문 글이 없어 뺀 수, blocklist = 차단목록 파생 층에 걸려 뺀 수}",
        "respgen.qverify.cost": "qverify 비용(§35.15) {own{gpu_seconds = 0(끝점 — 이 서버 GPU 안 씀), gen_calls = 0, gen_tokens{in, out} = 0, verify_calls = 장부 줄 수, verify_tokens{in, out, reasoning(끝점이 알려 주지 않으면 null)}}, cumulative{gpu_seconds = 부모 qgen own(measure — 없으면 null) + 0, gen_calls, verify_calls} = 앞 단계 own 합 + 자기 own(남의 cumulative 를 더하지 않음), parent_qgen_own, accepted{records, student_tokens = 채택 기록을 학생 틀·토크나이저로 렌더한 토큰 합}, per_accepted_record, per_accepted_token | null, rate_pending = 채택 토큰 0 이면 true(단가 산정 보류)} — 예산 단가의 정본은 장부(§35.17 ⑤ — 이 값은 계보 측정값)",
        "respgen.qanswer.counts": "qanswer(판 5 §35.15 — R-qg3, 다른 명령은 null) {in = 응답을 쓸 검증 문항(표본이면 고른 것), accepted, dispositions{pass, pass_split(검증 처분 그대로), dropped, verify_missing}, dropped{answer_failed = 응답 시도가 모두 실패한 문항 하나의 사유(21판 — 시도별 원인은 꼬리표 qa:p1:<원인>·qa:p2:<원인>, 주장 대조 실패도 꼬리표 원인 claim_contradicted·claim_unsupported·cite_mismatch(26판 — 인용 불일치), 답 줄 꼴 아님은 qa:not_answer_line)}, by_form{<꼴>: {in, accepted, dropped, verify_missing}}, pass1_failed{<사유>: n} · pass2_failed{<사유>: n}(srt-1 앞 판정 + srj-1·srw-3 답 줄 가지 + srt-1 이어 판정 — 0 건도 칸), think{rule = srt-1, targets = 엔진에 보낸 생각 켬 생성(1차 + 2차), thought_empty, multi_channel, special_left, truncated, too_long_response}}",
        "respgen.qanswer.routes": "qanswer 경로별(섞지 않음 — §34.5 규칙) {teacher_correct | rewritten_with_answer: {targets = 그 차 생성 대상, generated = 그 차에서 응답 판정 통과, claim_dropped = 그 뒤 주장 대조 탈락, verify_missing, accepted = 최종 채택, accept_share = accepted ÷ targets(대상 0 이면 null), rationale_share_ge32 = 채택 응답 가운데 풀이(답 줄 뺀 글) ≥ 32 학생 토큰 몫, thought_tokens{p50, p90}, response_tokens{p50, p90}(학생 토큰)}}",
        "respgen.qanswer.rationale": "qanswer 보이는 풀이 셈 rsn-1(보고만 — 하한 판정은 받는 mix sft-overlay 의 mix.rationale_share) {rule, answer_line{n, tokens{p50, p90}, share_ge{1, 32, 64, 128}} = 채택 응답 전부(분모 = 답 줄 기록 — SFT qgen 기록은 모두 답 줄), by_route{경로: 같은 꼴}, denominator}",
        "respgen.qanswer.claims": "qanswer 풀이 주장 대조 qa-claim-1 {rule, responses = 대조 처분이 난 응답(풀이 0 포함 · 결측 빼고), sentences, supported, contradicted, not_in_source(인용 불일치로 바꾼 것 포함), no_claim, quote_mismatch = supported 인데 인용이 근거 원문에 없어 not_in_source 로 센 수, no_rationale = 풀이 0(대조 없이 통과), dropped{claim_contradicted, claim_unsupported, cite_mismatch(26판 — 인용 불일치만으로 떨어짐)} = 주장 대조로 떨어진 문항 수(처분 사유는 answer_failed — 꼬리표 원인으로 셈), missing{calls, length, empty, form, connect, label_shape = 번호·라벨이 닫힌 목록 밖, retried, final_missing, share = 결측 ÷ in, max_share}}",
        "respgen.qanswer.cost": "qanswer 비용(§35.15 — qverify 와 같은 꼴) {own{gpu_seconds = 31B 첫 엔진 기동부터 생성 끝까지 벽시계 × 띄운 엔진 수(기계 값 — 내용 밖), gen_calls = 31B 생성 호출(문맥 초과로 보내지 않은 것 빼고), gen_tokens{in, out}, verify_calls = gpt-oss 주장 대조 장부 줄, verify_tokens{in, out, reasoning}}, cumulative{gpu_seconds, gen_calls, verify_calls} = qgen own + qverify own + 자기 own(남의 cumulative 를 다시 더하지 않음 — qgen own 은 qverify 머리 cands 로 찾은 qgen.json, 없으면 qverify measure 의 parent_qgen_own), prior{qgen_own, qverify_own}, accepted{records, student_tokens = 채택 기록의 학생 학습 렌더 토큰 합}, per_accepted_record, per_accepted_token | null, rate_pending}",
    },
}  # GENERATED
