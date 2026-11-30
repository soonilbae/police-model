# SPDX-License-Identifier: Apache-2.0
"""`logs/measures_meaning.json` 의 내용 — tool.toml `[measures]` 줄 주석의 **기계적 사본**(공통 §A1).

정본은 tool.toml 이다(도구는 실행 때 tool.toml 을 읽지 않음). 사본이 같은지는 `toolspec --check` 와 단위 시험이 본다 —
다르면 `python -m pmodel_mix toolspec --sync-copies`.
"""

from __future__ import annotations

import re
import tomllib
from typing import Any

_NAME_LINE = re.compile(r'^\s*"([^"]+)"\s*,?\s*(?:#\s?(.*))?$')
_COMMENT = re.compile(r"^\s*#\s?(.*)$")


def from_tool_toml(text: str) -> dict[str, Any]:
    """tool.toml 본문 → {값의_뜻: [[measures]] 바로 위 주석 줄들, names: {이름: 줄 주석}}."""
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.strip() == "[measures]")
    pre: list[str] = []
    i = start - 1
    while i >= 0 and (m := _COMMENT.match(lines[i])):
        pre.insert(0, m.group(1).rstrip())
        i -= 1
    names: dict[str, str] = {}
    j = next(k for k in range(start, len(lines)) if lines[k].strip().startswith("names")) + 1
    while j < len(lines) and lines[j].strip() != "]":
        m = _NAME_LINE.match(lines[j])
        if m:
            names[m.group(1)] = (m.group(2) or "").rstrip()
        j += 1
    if set(names) != set(tomllib.loads(text)["measures"]["names"]):
        raise ValueError("[measures].names 와 줄 주석 이름이 다르다")
    return {"값의_뜻": pre, "names": names}


# ── 생성된 사본(손으로 고치지 않는다 — toolspec --sync-copies) ─────────────────
MEASURES_MEANING: dict[str, Any] = {
    "값의_뜻": [
        "결과 수치의 뜻(logs/measures_meaning.json 에 기계적으로 옮김). null = 재지 않음(표본 실행이 아님 등) — 0 과 다름."
    ],
    "names": {
        "mix.datasets": "{<데이터셋>: {docs, tokens, chars, weight}} — 넣은 문서 수·토큰 수(문서마다 BOS 접두 + 본문 + EOS)·글자 수(코드포인트)·무게(토큰 몫, blend_rule natural)",
        "mix.tokens_total": "넣은 토큰 수 합(문서마다 BOS 접두 + 본문 + EOS 포함) = blend 의 tokens 합. count 는 census 의 totals.tokens_kept(문서마다 접두 길이 + EOS 하나 포함 — cpt 가 넣을 binidx 와 같은 정의)",
        "mix.tokens_per_char": "{<데이터셋>: x} — (토큰 − 문서 수 × (BOS 접두 길이 + 1(EOS))) / 글자 수. 넣은 글자가 0 이면 null",
        "mix.blocklist_dropped": "차단목록 파생 층과 질문·질문+정답·제목+정답 열쇠가 같아 뺀 학습 과제 수(합). (blend — 판 8 회차 M5) 뺀 문답 문항 수 = mix.blend_ledger.qa.dropped.blocklist",
        "mix.blocklist_dropped_by_kind": "{question_answer, question, title_answer} — 가장 먼저 걸린 열쇠 하나로 센 수(순서 question_answer → question → title_answer). 합 = mix.blocklist_dropped. title_answer 칸 = 앞 두 열쇠로는 안 걸리고 제목 열쇠로만 걸려 새로 빠진 수(판정 문턱 없음 — 사람이 봄)",
        "mix.blocklist_residual": "넣은 학습 과제를 차단목록과 같은 세 열쇠로 다시 대조한 남은 적중 수 — 0 이어야 함(cpt 가 읽는 값, binidx.exclusions_applied). (blend — 판 8 회차 M5, D2-0576 ①) 붙인 문답 문항을 차단목록(파생·id 층 + 덧붙는 차단목록, 규칙 bm-1)과 다시 대조한 남은 적중 수",
        "mix.title_coverage": "{<학습 과제 데이터셋>: {records, with_title}} — 차단으로 빠지기 전 들어온 기록 수와 그중 meta.qa.title 이 있는 수. 판정 없이 사람이 봄(극성만 든 입력이면 with_title 0 이 정상). 학습 과제 입력이 없으면 빈 객체",
        "mix.exclusions": "{exclude_doc, registered_unit} — 시점 분리 보존 문서로 뺀 문서 수, 보존 단위에서 나온 과제로 뺀 수(derive 가 이미 막았어야 함 — 0 이 아니면 경고)",
        "mix.ledger": "단위 = 문서(토큰은 tokens.out 만) — {in, out, dropped{excluded_upstream, doc_role, exclude_doc, blocklist, registered_unit}, by_input{<역할>[<i>]: …}, tokens{out}} 손실 장부(in = out + Σ dropped). 문서 표집(doc_sample_share < 1)을 켠 실행만 dropped 에 doc_sample(표집으로 뺀 정제 문서 수 — 제외 규칙 뒤)과 장부에 doc_sample{share, seed} 칸이 더해짐(꺼진 실행은 두 칸 없음)",
        "mix.tokens_by_source": "(count) {<원천>: 토큰 수(BOS 접두·EOS 포함)} — census.by_source 의 tokens_kept. 원천 = 정제 문서의 source 칸(입력 산출물이 아님)",
        "mix.chars_per_token": "(count) {total, by_source{<원천>: x}} — 남긴 글자 수 / 토큰 수(BOS 접두·EOS 제외). 토큰이 0 이면 null(0 이 아님)",
        "mix.count_ledger": "(count) 단위 = 문서 — {docs_in, docs_kept, chars_in(원본 정제 글자), chars_kept(표시 뷰를 거친 글자), tokens_text, tokens_kept, dropped_by_reason{excluded_upstream, doc_role, exclude_doc}, excluded_upstream_causes{…}, by_input{<입력 이름>: 같은 칸}}. docs_in = docs_kept + Σ dropped",
        "mix.sample": "{limit, units_in, units_taken, no_extrapolation?} — 표본 실행의 문서 수(표본 전·뒤, 장부 단위). null = 전체 실행",
        "mix.extrapolated_full": "{basis{by: 문서(이어받으면 상류의 by), ratio: 전체 ÷ 표본 단위 수, inherited: 상류 비율을 이어받았나}, wall_seconds(max(표본, fixed_seconds + (표본 − fixed_seconds) × ratio)), peak_rss_mb(memory_rule holds_units = max(표본 peak, fixed_rss_mb + (표본 peak − fixed_rss_mb) × ratio); count 는 per_worker = max(표본 peak, fixed_rss_mb + (표본 peak − fixed_rss_mb) × 전체 실행 일꾼 수 ÷ 표본 일꾼 수) — 메모리는 입력 크기가 아니라 일꾼 수에 비례), memory_rule, base_rss_mb(입력을 읽기 전 메모리), fixed_seconds(고정 몫: t0 → 첫 입력 문서 읽기 직전 + 사후 검사 mix.retokenize), fixed_rss_mb(토크나이저 적재 직후 고정 메모리)} — 전체 실행 예상(공통 §A3 판 2). null = 전체 실행, 또는 표본인데 외삽할 수 없음(사유 sample.no_extrapolation)",
        "mix.wall_seconds": "실행 시간(초) — 산출물 정체성 밖",
        "mix.peak_rss_mb": "최대 메모리(MB) — cpt 는 이 프로세스, count 는 본 프로세스 + 일꾼 프로세스의 PSS 합 최댓값(1 초 표집). 산출물 정체성 밖",
        "mix.count_workers": "(count) {workers, tasks} — 실제로 쓴 일꾼 수·작업(샤드) 수. 산출물 정체성 밖(결과는 일꾼 수와 무관)",
        "mix.test_knobs": "{PMODEL_MIX_BREAK: <값>} — 시험 손잡이 env 가 켜진 실행(재개 시험의 일부러 죽기 등). null = 꺼짐(제품 실행) — 켜진 산출물은 spine 이 승격·하류 해석을 거부",
        "mix.shares": "(sft) {<규칙>: {key, kind: cap | min | target, nominal, realized, tolerance, basis: records, numerator, denominator, ok}} — nominal = 받은 설정값 그대로, realized = 산출을 센 값(분모 0 이면 null). 규칙: total(총 건수 — 허용 = 상대 budget_rel × 명목)·general(안전 포함 일반 몫)·safety·safety_refuse(안전 안 거절)·police(하한 — 판 9 §31.2: 분모 = 총 건수, 분자 = 도메인 갈래의 경찰 기록. S·S_C 같은 이름 — 값은 그 명령의 하한)·generated_in_domain·reading_in_domain·admin_reading_in_domain·explanatory_in_generated(상한 — 오차 0)·general_source.<원천>(상한 — 설정에 있을 때만). ok = 상한 realized ≤ nominal, 하한 realized ≥ nominal − 허용, 목표 |realized − nominal| ≤ 허용. (rl) 쌍 산출은 규칙 `external_pairs`(rl.external_preference.max_share — 외부 쌍 수 ÷ 규칙 선호 쌍 수(D2-0532 ②), 상한 오차 0, nominal 이 pending 이면 외부 쌍 0 이어야 ok), 과제 산출은 규칙 `tasks_per_exposure_key`(rl.mix.max_tasks_per_exposure_key — 노출 열쇠 하나의 과제 수 최댓값, basis records_per_exposure_key, denominator null, 상한 오차 0, 덧칸 keys_over(상한을 넘어 덜어낸 열쇠 수)·dropped(덜어낸 과제 수 = mix.rl_ledger.dropped.exposure_cap) — D2-0532 ①)",
        "mix.sft_buckets": "(sft) {domain|general|safety: {records(반복 포함 산출 수), unique(서로 다른 입력 레코드), repeated(반복으로 더한 수), police, generated, reading}} — 갈래 = 원천 행 이름이 든 닫힌 목록(일반·안전·도메인)",
        "mix.sft_capacity": "(sft) {max_total_records, limited_by} — 지금 재료·반복 상한(mix.sft_max_repeats)으로 모든 몫 규칙을 지킬 수 있는 가장 큰 총 건수(같은 계획 함수로 찾음)와 그때 먼저 모자라는 규칙. 총 건수 설정이 null 이면 이 값을 알리고 멈춤(param_value_missing)",
        "mix.dropped_by_cap": "(sft) {<상한 규칙>: n} — 상한을 넘어 순서 끝에서 덜어낸 레코드 수(sha256(\"<seed>:<레코드 id>\") 순 — 결정적)",
        "mix.long_response": "(sft) {max_tokens(설정값 그대로 — none = 상한 없음), dropped(응답 토큰이 상한을 넘어 뺀 입력 레코드 수 — 상한 없음이면 0)}",
        "mix.evidence_tokens": "(sft) {response_tokens(산출 레코드 마지막 assistant 글의 토큰 합 — 반복 포함), evidence_tokens(그 안 task.evidence_span 구간의 토큰 합), without_evidence(차)} — 115 근거 요약 분량을 빼고 본 응답 분량(C17 — 몫 계산에는 안 씀)",
        "mix.sft_ledger": "(sft) 단위 = 입력 레코드 — {in, eligible, selected, not_selected, out, dropped{excluded_source, blocklist, exclude_doc_v01, registered_unit_v01, bench_overlap, long_response, excluded_task, foreign_script, span_answer_not_in_rationale, addenda_question}, by_input{<역할>[<i>]: {in, eligible, selected, dropped{…}}}}. in = selected + not_selected + Σ dropped, out = selected + 반복으로 더한 수",
        "mix.config_reads": "(sft·rl) {read, grid, other, elsewhere, unread: 0} — 받은 설정 보기의 혼합 소유 잎을 처분별로 센 수(config.owned_keys_read — unread 가 0 이 아니면 시작하지 않음)",
        "mix.exposure": "(sft·rl) {keys(서로 다른 노출 열쇠 수), max_count, hist{<노출 횟수>: 열쇠 수}} — exposure.jsonl.zst 의 요약(열쇠 = 레코드의 exposure_key). rl 은 산출마다 따로(과제 = by_channel.rl, 쌍 = by_channel.pref — 합산은 보고 쪽). (blend) 덧칸 doc_level_keys{keys, count, max_count} — 단위 열쇠 없는 열쇠(「<문서>#」)의 수·노출 합·최댓값(노출이 문서 단위로 쌓이는 열쇠 — 판 8 §30)",
        "mix.eval_marked_residual": "(sft·rl) null = 재지 않음 — sft·rl 은 표시(clean_marks) 입력을 받지 않아 학습 쪽 평가 문항 표시를 셀 재료가 없음(계약 질문 — 회차 메모). 0 이 아님",
        "mix.eval_similar": "(sft·rl) {<표지>: n} — 산출 생성분 레코드의 meta.gen.flags 가운데 eval_similar 로 시작하는 표지별 수(붙이되 셈해 보고 — Q2-157). sft 는 생성분이 없으면 빈 객체. rl 은 null = 재지 않음(과제·쌍 입력에 meta.gen.flags 가 없음)",
        "mix.v01": "(sft·rl) {added_units, by_policy{exclude_doc, exclude_item}, dropped_docs, dropped_dup_cluster, dropped_records} — 보존 목록 v0.1 에서 더해진 단위와 그 단위로 뺀 수(판 6 §18.3). sft·rl 은 표시 입력이 없어 dropped_dup_cluster 는 null(재지 않음)",
        "mix.blend_ledger": "(blend) {docs{in, out, dropped{excluded_upstream, doc_role, exclude_doc, exclude_doc_v01, kci_gate, low_relevance}, by_input}, qa{in, attachable, dropped{no_doc, no_chunk, chunk_sha, form_removed, blocklist, registered_unit_v01, exclude_doc_v01, dup_rule}, by_input}, units{domain_occurrences, replay_docs}} — 문서·문항 손실 장부(in = out + Σ dropped; 원천 배정이 없는 문서는 시작 거부라 장부에 없음). 반복 상한 0 인 그룹이 있는 실행만(판 8 §29 — D2-0575) docs.dropped·qa.dropped 에 excluded_group(그 그룹 문서·그 문서의 문답)이 더해짐. 판 8 문서 표집(doc_sample_share < 1 — §27.10)을 켠 실행만 docs.dropped 에 doc_sample·qa.dropped 에 doc_not_sampled(표집으로 뺀 문서의 문답)·docs 옆 doc_sample{share, seed} 가 더해짐(꺼진 실행은 칸 없음)",
        "mix.domain_epochs": "(blend) {<반복 그룹>: {cap, docs, occurrences}} — 그룹 반복 상한·문서 수·원문 등장 수(= docs × cap)",
        "mix.qa_attach": "(blend) {main|anneal: {attached, items, pool_short_chunks, repeats{<등장 수>: 문항 수}}, total{pool_items, attached, distinct, max_repeats, dropped_by_cap(꼴 몫 상한으로 뺀 문항 쓰임 수), refilled_within_caps(상한 안에서만 다시 채운 쓰임 수 — 판 8 §29), by_source{<원천>: {pool, pool_rule(그 가운데 규칙 문답), attached, attached_without_caps, dropped_by_cap, refilled_within_caps}}}, dup_rule_by_form{<규칙 꼴>: 같은 사실(규칙 meta.fact_key 와 열쇠가 같고 근거 문장이 서로 포함 — D2-0578 ②)으로 지운 생성 문항 수 — 판 8 §23 ⑤·§30}, dup_key_kept_by_form{<규칙 꼴>: 열쇠는 같으나 근거 문장이 달라 남긴 생성 문항 수 — 판 8 §30}}",
        "mix.replay_plan": "(blend) {<채널>: {planned, eligible, realized, lost}} — 되새김 채널별 계획(명목 토큰)·적격(입력의 그 채널 토큰)·실현·손실(계획 − 실현, 반복으로 메우지 않음 — D2-0522 Q2-175 ⑦)",
        "mix.phases": "(blend) {main|anneal: {tokens, docs, token_share}} — 구간 둘(blend.json phases 와 같은 값)",
        "mix.instruction_mix_status": "(blend) config cpt.instruction_mix_status 그대로(provisional = 잠정 문답 값으로 만든 자료)",
        "mix.rephrase": "(blend) {share, records: 0} — 재서술 몫(D2-0511 ① — 0)과 받은 재서술 레코드 수",
        "mix.blocklist_dropped_by_source": "(sft·rl) {blocklist, add} — 차단목록 파생 층 적중으로 뺀 레코드 수를 먼저 걸린 출처로(blocklist → add). 합 = mix.sft_ledger.dropped.blocklist(rl 은 mix.rl_ledger.dropped.blocklist)",
        "mix.rl_ledger": "(rl) 단위 = 입력 레코드(산출마다 그 쪽 입력만) — {in, out, dropped{excluded_source, exclude_doc_v01, registered_unit_v01, blocklist, exposure_cap, external_cap}, by_input{<입력 키>: {in, out, dropped{…}}}}. in = out + Σ dropped(입력마다도 같은 식). exposure_cap = 노출 열쇠당 과제 상한(rl.mix.max_tasks_per_exposure_key)을 넘어 그 열쇠의 순서 끝에서 덜어낸 수(과제 산출만, 쌍 산출은 0). external_cap = 외부 쌍 상한을 넘어 순서 끝에서 덜어낸 수(쌍 산출만, 과제 산출은 0)",
        "mix.rl_tasks": "(rl, 과제 산출만 — 쌍 산출은 null) {records, by_family, by_form, by_source, by_reward_family, by_verifier_ref, chance{max, threshold(trainset 계약 상수 0.25), over_threshold(0 이어야 함)}, verifier{content_id, verify_version, tree_digest, verifiers, aliases}} — 산출 과제를 센 값. 혼합은 검증기를 실행하지 않고 (verifier_ref, verifier_sha256) 가 묶음에 있고 별칭표(보상 갈래 → 검증기)와 맞는지만 대조",
        "mix.rl_pairs": "(rl, 쌍 산출만 — 과제 산출은 null) {records, by_kind{<pair.kind>: n}, by_bucket{rule, external}, by_source, thinking{pairs_with_think_tag, unbalanced(config rl.external_preference.thinking_span_in_loss 가 false 일 때 0 이어야 함)}} — 산출 쌍을 센 값",
        "mix.block_material": "(sft·blend·rl) {<입력 역할>[<i>]: {meta_qa, from_messages, user_turns}} — 차단 대조에 닿은 학습 기록의 재료 출처별 수(규칙 bm-1: meta.qa.question 이 있으면 meta_qa, 없으면 사용자 발화마다 열쇠를 지은 from_messages)와 재료로 쓴 사용자 발화 수. 앞 거름(원천 제외·보존 목록·문서 없음 등)으로 빠진 기록은 세지 않음. 문턱 없음(사람이 봄)",
        "mix.blocklist_dropped_by_input_source": "(sft·blend·rl) {<학습 기록 meta.source>: {blocklist, add}} — 원천별 차단 탈락 수(과잉 차단 감시 — 감사 S10). 합 = sft·rl 은 mix.blocklist_dropped_by_source, blend 는 mix.blend_ledger.qa.dropped.blocklist. meta.source 가 없으면 「(meta.source 없음)」",
        "mix.adequacy": "(blend) 필요 토큰·적정성 점검표(§27.5, D2-0562 — 문턱 없음, 사람이 산출 승인 때 봄): {required_tokens{total, domain_text(도메인 원문 — 접두·EOS 포함), domain_qa, replay, by_phase{main, anneal}}, budget_reference{value, ratio = 필요 토큰 ÷ 참고값} | null, sources[{group, source, member, unique_tokens(반복 전 — 첫 등장의 원문 토큰), epochs, pass_tokens(등장 전부의 원문 토큰), share_of_domain(÷ 도메인 원문), share_of_total, natural_share(고유 토큰 몫)}](되새김 원천은 group·share_of_domain·natural_share null), concentration{top_group, top_source{name, share_of_domain}, multiplier_max{names(같은 값 모두), value = share_of_domain ÷ natural_share}}, repeats{groups{<그룹>: {cap, docs, occurrences_max, docs_at_cap}}, qa_item_repeat_max, qa_item_repeat_cap, replay_repeat: 0}, forgetting_risk{replay_nominal, replay_nominal_after_empty(빈 채널을 총량에서 뺀 뒤의 명목 몫), replay_realized, by_phase{main, anneal}, channels{<채널>: {planned, realized, lost, empty(재료 0 — 총량에서 뺌)}}, domain_share}, qa{per_1k{main|anneal: {nominal, realized}}, generated_share(붙인 문답 쓰임 가운데 생성 몫 — 건수), by_source{<문서 원천>: {chunk_occurrences(조각 × 등장), short_chunk_occurrences(고르기 시작 때 붙일 수 있는 문항이 없던 조각 × 등장 — 풀 없음·모두 반복 상한·모두 그 예산보다 김), text_tokens, qa_tokens, nominal, realized, pool_items, pool_unreachable(어느 등장 예산보다도 길어 닿지 못하는 문항), pool_exhausted(남은 문항 없음)}}, sources_below_nominal[실현 < 명목이고 short_chunk_occurrences > 0 인 원천 — 재료 부족(꼴 몫 상한 탓은 mix.qa_attach.total.dropped_by_cap)], closed_book_share(판 11 §38.4 — 닫힌 책 문답 몫 = 문답 문서의 문답 토큰 ÷ 모든 문답 토큰, 문턱 없음 · 규칙을 끈 실행은 null)}, long_doc_tokens(mix.long_doc_tokens 와 같은 값), device_time: null(장비 쪽 = cpt preflight), tokenizer_line, doc_sample{share, seed}(표집 켠 실행만)}",
        "mix.long_doc_tokens": "(blend) {domain|replay: {le_2k|2k_8k|8k_32k|gt_32k: {docs, tokens}}} — 등장 하나의 토큰(접두·EOS·문답 포함) 분포(구간 경계 2,048·8,192·32,768 — 계약 상수 §21.4 ④). 판정·거부에 쓰지 않음(보고만)",
        "mix.closed_book": "(blend · 판 11 §38.4) 닫힌 책 문답 cb-1 — 규칙을 끈 실행은 {enabled: false}. 켠 실행 {rule: \"cb-1\", enabled: true, docs(도메인 원문 문서 = 원문 등장 수), qa_docs(문답 문서 수), item_uses(문답 문서에 쓴 문항 쓰임), qa_tokens(문답 문서의 문답 토큰 — 접두·EOS 뺌), extra_tokens(켬 − 끔 토큰 차이: 문답 문서마다 접두 + EOS · 조각 첫 문항의 앞 이음 차이), share_of_qa_tokens(qa_tokens ÷ 모든 문서의 문답 토큰 — 1.0 이어야), share_of_all_tokens(÷ 전체 토큰), items_per_qa_doc_max(문답 문서 하나에 든 문항 수의 최댓값 — 회차 MX-cb2 부터 문항 하나에 문서 하나라 1), qa_doc_tokens{min, p10, p50, p90, max, mean}(문답 문서 토큰 수 분포 — 접두·EOS 포함, 분위수는 가장 가까운 순위), by_group{<그룹>: {docs, qa_docs, item_uses, qa_tokens}}}. 거리 분포는 학습 순서를 정하는 cpt 의 measure(cpt.closed_book_order). 판정 문턱 없음(보고만)",
        "mix.rl_abstention": "(rl) {tasks, pairs} — 기권률 보고용 표지를 산출에서 센 값(이 산출 쪽만 채우고 다른 쪽은 null). tasks = {reading(독해 갈래 과제 수), unanswerable(form = unanswerable 수), unanswerable_share}, pairs = {abstain_preferred, answer_preferred, other, abstain_share}. 분모 0 이면 몫은 null(0 이 아님)",
        "mix.sft_composition": "(sft) {police, nonpolice_domain, general, safety: {records, share}} — 산출 구성(분모 = 총 건수, 반복 포함). police = 도메인 갈래의 경찰 기록(규칙 police 의 분자), nonpolice_domain = 도메인 − 경찰, general = 일반 갈래(안전 제외 — 넷의 합 = 총 건수). 경찰 밖 도메인 ≤ 1 − 일반 몫 − 경찰 하한(키 없음 — §31.2 ④). 사후 재셈이 같은 정의로 다시 셈",
        "mix.police_statute": "(sft) {applied = 목록을 받았는가, tag = law_statute_qa_police, list{path, sha256, ids = 법령ID 수} | null, input_records = 입력에서 가상 몫 이름이 붙은 기록(표본이면 고른 기록 — 몫 이름 목록에 이미 경찰이던 기록 제외), output_records = 산출에서 그 기록(반복 포함), by_input{<입력 키>: 입력 기록 수}, by_family{input, output: {norm = 조문 과제, calc = 기간 계산}}} — 경찰 출제 법령의 법령 과제(meta.source = law · task.family ∈ {norm, calc} — 사람 결정 D2-0628 ① · 조율자 선택 D2-0639 ① · §33·§33.6). 목록을 받지 않았으면 applied false · list·input_records·output_records·by_family null · by_input {}. 사후 재셈이 같은 정의로 다시 셈",
        "mix.rewrite": "(sft) {by_input: {<입력 키>: {source, rewriter_content_id, records_seen, applied, passed_through, producer_dropped{<사유>: n}}}, applied_share} — 응답 재작성 산출(sft_rewritten_jsonl) 입력별: records_seen·applied(meta.rewrite.applied 참)·passed_through 는 혼합이 읽으며 셈(표본 실행이면 고른 기록), producer_dropped 는 생산자 measure respgen.counts.dropped 를 옮겨 적은 사본(다시 세지 않음 — 없으면 null), applied_share = 산출 기록 가운데 applied 참의 몫(보고만). 재작성 입력이 없으면 {by_input: {}, applied_share: null}",
        "mix.sft_forms": "(sft) {by_bucket: {domain|general|safety: {<꼴>: n}}, mcq: {records, share, police, nonpolice_domain, by_source{<원천>: n}}} — 산출의 꼴(입력 meta.task.form — 없으면 none, 반복 포함) 분포와 객관식 몫. 목표·상한·문턱 없음(보고만 — §31.7)",
        "mix.line": "(sft) \"S\" | \"S_C\" — 명령에서 정함(sft = S · sft-instruct-start = S_C). C 학습 단계가 받은 혼합이 S_C 인지 소비자가 보는 자리",
        "mix.bench_overlap": "(sft) 평가 벤치 문항과 13 어절 겹침(규칙 ov-1 · 어절 sh-1): {rule, applied, reason, token_rule, ngram = 13, bench_common_min·train_common_min(빈도 문턱 둘 — 지금 끔이라 null, §35.2 ③), benches{<벤치 원천>: {records, streams(슁글을 지은 서로 다른 줄), duplicate_streams, short(어절 < 13 — 정확 일치 bm-1 몫), empty, with_passage}}, index_shingles(색인 슁글 — 벤치 안 문턱을 켜면 뺀 뒤), bench_common_shingles(끔이면 null), records_seen(대조한 학습 기록 — 표본이면 고른 기록), records_hit(예외 전 적중 기록), source_corpora·source_docs(원천 지식 예외로 읽은 학습 원천 말뭉치 — 지시학습 입력의 text 계열 parent — 와 그 문서 수, 적중이 없으면 문서 0), hit_shingles(학습 기록에 나온 적중 슁글), source_exempt_shingles(그 가운데 원천 말뭉치에도 나와 적중으로 세지 않은 슁글 — 원천 지식, D2-0546), train_common_shingles(학습 안 흔한 구 — 끔이면 null), records_left_hit(남은 적중이 있는 기록 — 앞 거름으로 이미 빠진 기록 포함), dropped(이 사유로 뺀 기록 = 장부 dropped.bench_overlap), dropped_passage_only(남은 적중이 모두 지문 안 슁글인 기록), dropped_by_input{<입력 키>: n}, dropped_by_input_source{<기록 meta.source>: n}, dropped_by_bench{<벤치>: n — 한 기록이 여러 벤치에 걸리면 각각 셈}}. bench_qa 가 없으면 {rule, applied = false, reason}(0 이 아님 — 대조를 하지 않음). 사후 재셈(mix.bench_overlap_residual)이 같은 규칙으로 다시 셈",
        "mix.sft_filters": "(sft) 거름 규칙 넷 sq-1: {rule = \"sq-1\", applied(하나라도 켰나), params{excluded_tasks{<원천>: [<task_name>]}, drop_foreign_script, drop_span_answer_not_in_rationale, addenda_question_sources}, subject{excluded_task(설정에 적은 원천의 기록), foreign_script(다시 쓴 기록), span_answer_not_in_rationale(다시 쓴 구간 답), addenda_question(설정에 적은 원천의 기록)}, hits{같은 넷 — 규칙에 걸린 기록, 앞 거름에 먼저 걸린 기록 포함}, dropped{같은 넷 — 이 사유로 뺀 기록 = mix.sft_ledger.dropped 의 같은 칸}, dropped_by_source_task{<사유>: {<원천>: {<task_name>: n}}}, unmatched{excluded_tasks[<원천>/<과제>], addenda_question_sources[<원천>] — 설정에 적었는데 입력에 없음(전체 실행은 시작 전 거부)}}. 끈 규칙의 subject·hits 는 null(재지 않음 — 0 이 아님), dropped 는 0. 사후 재셈(mix.sft_filters_residual)이 입력을 다시 읽어 같은 규칙으로 셈",
        "mix.exam": "(sft) 기출꼴 규칙판 exam-first-1(회차 EX3 — D2-0695 [라]): {rule = \"exam-first-1\", applied = 규칙판 입력(human 역할 · 답 줄 보증 타입 exam_sft_jsonl)이 있는가, inputs = 그 입력 키, input_records = 입력 기록(표본이면 고른 기록), eligible = 앞 거름을 통과해 넣을 기록, dropped{<사유>: n} = 앞 거름에 빠진 규칙판, output_records = 산출에서 규칙판(반복 포함), output_unique = 고유, police_human_other_unique = 규칙판 밖 경찰 사람 저작 고유(규칙판이 먼저 들어가 그만큼 줄어든 쪽)}. 규칙판은 경찰 몫 안에서 전부 먼저 — output_unique < eligible 이면 시작 전 거부(share_unmet). 규칙판 입력이 없으면 applied false · 셈 칸 null(없음 ≠ 0). 생성판(exam_gen_sft_jsonl)은 generated 역할 — 생성분 상한 안이라 셈 밖(D2-0701 ④). 사후 재셈이 산출에서 다시 셈",
        "mix.sft_balance": "(sft) 출처별 수지 대사: {tokenizer_line(섞기 토크나이저 — 응답 토큰을 센 자), total_records, denominators{rows, picked_unique, response_tokens}, percentile = nearest_rank, by_source{<meta.source>: {bucket(safety | general | domain — 원천 목록 셋 가운데 든 것, 없거나 둘 이상이면 null), police(입력 기록 전부가 경찰이면 true · 하나도 아니면 false · 섞이면 \"mixed\" — 경찰은 기록 단위 판정), in(입력 기록), dropped{<사유>: n — mix.sft_ledger.dropped 와 같은 닫힌 목록, 0 건 사유도 칸}, eligible(거름 뒤), not_picked(남았지만 몫 밖), picked_unique(산출에 한 번 이상 든 입력 기록), rows(산출 행 — 반복 사본 포함), repeat_rows(= rows − picked_unique), police_rows(산출 행 가운데 경찰), exposure_keys(산출 행의 meta.exposure_key 고유 수 — 원재료 축), exposure_max(그 원천 안 한 열쇠의 최다 행 — 행이 없으면 null), response_tokens{sum, p50, p90, max}(산출 행마다 마지막 assistant 글의 섞기 토크나이저 토큰 — 행 기준·반복 포함, 백분위 = 최근접 순위, 행이 없으면 sum 0·나머지 null), share_rows, share_unique, share_response_tokens(분모 = denominators 의 같은 칸 — 0 이면 null)}}, by_bucket{safety | general | domain: {police | nonpolice | all: {rows, picked_unique, response_tokens_sum, share_rows, share_unique, share_response_tokens}}}}. 대사 등식(사후 다시 셈 mix.balance_recount): Σrows = 총 건수 · in = eligible + Σdropped · eligible = picked_unique + not_picked · rows = picked_unique + repeat_rows · 산출을 다시 읽어 센 행·고유·노출 열쇠·응답 토큰·몫 = measure · 원천별 합 = mix.sft_ledger(in·selected·not_selected·dropped) · Σresponse_tokens.sum = mix.evidence_tokens.response_tokens. 학습 토크나이저로 본 길이는 sft 점검 plan.json by_source(sft.md §42.19)"
    }
}  # GENERATED
