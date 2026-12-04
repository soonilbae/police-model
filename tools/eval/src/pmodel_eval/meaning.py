# SPDX-License-Identifier: Apache-2.0
"""`logs/measures_meaning.json` — tool.toml `[measures]` 줄 주석의 기계적 사본(정본은 tool.toml, 공통 §A1).

도구는 실행 때 tool.toml 을 읽지 않으므로(설치본에 없을 수 있음) 사본을 박아 두고, 같은지는 `toolspec --check` 와
단위 시험이 본다. 손으로 쓴 설명을 더하지 않는다.
"""

from __future__ import annotations

import re
from typing import Any

_NAME_LINE = re.compile(r'^\s*"([^"]+)"\s*,?\s*(?:#\s?(.*))?$')
_COMMENT = re.compile(r"^\s*#\s?(.*)$")


def from_tool_toml(text: str) -> dict[str, Any]:
    """tool.toml 본문 → {names: {이름: 줄 주석}} (이어지는 주석 줄은 줄바꿈으로 붙임)."""
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.strip() == "[measures]")
    j = next(k for k in range(start, len(lines)) if lines[k].strip().startswith("names"))
    names: dict[str, str] = {}
    last: str | None = None
    j += 1
    while j < len(lines) and lines[j].strip() != "]":
        m = _NAME_LINE.match(lines[j])
        if m:
            last = m.group(1)
            names[last] = (m.group(2) or "").rstrip()
        else:
            c = _COMMENT.match(lines[j])
            if c and last is not None:
                names[last] = (names[last] + "\n" + c.group(1).strip()).strip("\n")
        j += 1
    return {"names": names}


# 아래는 생성물(tool.toml [measures] → 사본). 고칠 때는 tool.toml 을 고치고 다시 옮긴다.
MEASURES_MEANING: dict[str, Any] = {
    "names": {
        "eval.n": "채점한 문항 수(순환 줄이 아니라 문항)",
        "eval.accuracy": "main: 보기 순환 평균 정확도(문항마다 맞힌 순환 비율의 평균) — easy 면 null",
        "eval.accuracy_strict": "main: 모든 순환에서 맞힌 문항 비율 — easy 면 null",
        "eval.accuracy_ci_low": "main: 문항 재표집 부트스트랩 95% 백분위 하한 — easy 면 null",
        "eval.accuracy_ci_high": "main: 같은 상한 — easy 면 null",
        "eval.bpb": "easy: 정답 이어쓰기 BPB(문항 평균, 낮을수록 좋음) — main 이면 null",
        "eval.bpb_ci_low": "easy: 부트스트랩 95% 하한 — main 이면 null",
        "eval.bpb_ci_high": "easy: 같은 상한 — main 이면 null",
        "eval.by_task": "과제별 점수 {과제: {n, accuracy|bpb, …, by_exposure{in_training|held_out|external: …}}}",
        "eval.chance": "우연 수준 = 문항마다 1/보기 수의 평균(main) — easy 면 null. 무작위 초기화 모델은 이 근처가 정상",
        "eval.determinism": "결정 조건 — 우도(hf) {cublas_workspace, deterministic_algorithms, cudnn_deterministic, cudnn_benchmark_off, single_device, batch, ok} · 생성(vllm) {engine, temperature, seed, batch, tensor_parallel, prefix_caching, batch_invariant(엔진 배치 불변 모드를 켰나), ok, scope} — 파라미터 batch_invariant = best_effort 면 batch_invariant_policy·batch_invariant_reason(끈 까닭 = 엔진 글, 켰으면 null)이 더해지고 껐으면 ok 거짓(배치 불변 아님 — eval.md §39) · 채팅 틀의 모델 턴 끝 토큰이 토크나이저 eos 와 달라 멈춤 토큰으로 더했으면 turn_end_stop {token, id}(eval.md §40 — 같으면 칸 없음) · 비병합(어댑터 입력)이면 adapter = bundle adapter.engine 과 같은 칸(eval.md §42.4 — 없으면 칸 없음)",
        "eval.peak_gpu_mb": "torch.cuda.max_memory_allocated(MiB)",
        "eval.ledger": "단위 = 문항 — 장부 {unit: items, in = 평가 묶음 문항, out = 채점한 문항, dropped{beyond_limit, prompt_too_long, (제외 목록 입력 qc 가 있을 때만) qc_excluded, qc_unchecked}} — in = out + Σ dropped",
        "eval.fewshot": "few-shot 조건 {k, seed, form(fs-1), shots_content_id, tasks{과제: {examples(예시 수), example_tokens(예시 덩어리 토큰 수 — BOS 제외)}}, overlap{items: 0, groups: 0, questions_excluded(시험과 정규화 질문이 같아 예시 후보에서 뺀 예시 풀 문항 수)}} — 닫힌 책이면 null(0 과 구분)",
        "eval.test_knobs": "켜진 시험 손잡이 {env 이름: 값}(PMODEL_EVAL_BREAK·PMODEL_EVAL_ENGINE·PMODEL_EVAL_FAKE_GEN·PMODEL_EVAL_FAKE_ADAPTER) — 보통 null. null 이 아니면 spine 이 승격·하류 해석을 거부(S6)",
        "eval.sample": "표본 실행 {limit, units_in, units_taken, no_extrapolation?(외삽 못 한 사유)} — 표본이 아니면 null",
        "eval.extrapolated_full": "표본에서 외삽한 전체 {basis{by: 문항, ratio = 묶음 문항 ÷ 표본 문항(1 이면 상류 표본 비율 이어받음 — inherited), inherited}, wall_seconds = 표본 시간 × ratio, peak_rss_mb(표본 peak 그대로), memory_rule: streaming, base_rss_mb} — 표본이 아니면 null",
        "eval.wall_seconds": "이 실행의 벽시계 초",
        "eval.peak_rss_mb": "이 프로세스의 최대 상주 메모리(MB, getrusage)",
        "eval.subscores": "evaluate(표지 입력 forms 가 있을 때만 — 없으면 이 이름은 measures 에 없음): 「사례 적용」 하위 점수 {by_source{원천: {case, other}}, by_task{과제: {case, other}}, src_type{원천: {유형|null: {case, other}}}} — 칸 = main {n, accuracy(순환 평균), accuracy_strict, strict_wilson[lo, hi], strict_jeffreys[lo, hi], chance}, easy {n, bpb}, 문항 없는 칸은 n = 0 에 나머지 null",
        "eval.forms.unmarked_items": "evaluate(표지 입력이 있을 때만): 표지를 못 단 채점 문항 수(표지 줄이 없거나 unmarked) — 하위 점수 n 합 + 이 수 = 채점 문항 수",
        "eval.qc": "evaluate(제외 목록 입력 qc 가 있을 때만 — 없으면 이 이름은 measures 에 없음): {content_ids[](받은 목록 순), dropped{excluded, unchecked}, units{<판정 단위>: meets(true|false|null)}, by_source{<원천>: {policy(checked_only|drop_failed), items(묶음 문항), kept, qc_excluded, qc_unchecked}}, alerts[polqa_unchecked(봉인 기출 목록이 묶음 문항을 다 덮지 못함)]} — bundle.json qc 칸 + 원천별 셈·경보",
        "eval.forms_counts": "forms(item_forms 산출): {rows, by_source{원천: {case, other, unmarked, src_type{유형|null: {case, other}}}}, unmarked} — 표지 줄 수와 원천별 셈",
        "eval.sheet_strata": "forms(form_sheet 산출): {rows, strata{층: {pool, requested, drawn}}, short_strata[drawn < requested 인 층 — 조용히 채우지 않음], counted{pool_no_line, pool_no_layer, pool_source_mismatch}}",
        "eval.held_suite": "heldsuite(held_suite 산출): {task, rule, selected_ids_sha256, counts{eligible, selected, scored{줄 과제: n}, unexposed{줄 과제: 노출 제외 열의 n}, answer_in_prompt{줄 과제: n}, groups(묶음 수 — 묶음 붓스트랩 단위), group_max, groups_multi, by_stratum, exposure{held_out, in_cpt, unknown}}, excluded{사유: n}, chance{줄 과제: {set, count, n, f1}}, prompt_chars{min, q1, median, q3, max}, answer_chars_max, detail{과제별 재료 셈}, sample{limit, selected_full}|null}",
        "eval.formcheck_summary": "formcheck(form_check 산출): {rows, meets(true|false|null — 기준 미정·재료 부족이면 null), precision{원천|_pooled: 추정|null}, miss{원천: 추정|null}}",
        "eval.qcsheet": "qcsheet(qc_sheet 산출): {scope, rows, by_unit{<단위>: {pool, pre_excluded{<검사>: n}, mode, requested, drawn}}, by_family{<꼴>: n}, rule_rows, calc_rows, law_ref{content_ids[], collected[](만든 날)}, sealed, fingerprint_windows(봉인 범위 지문 창 수)|null, bench_pool{unassigned{<하위>: n}, family_unmapped{<기록 꼴>: n}, triage_excluded}|null(bench 만), sample{limit, rows_full}|null} — 셈만(문항 글 없음)",
        "eval.qcapply": "qcapply(qc_exclusions 산출): {scope, rows, passed, excluded, by_reason{<코드>: n}, by_unit{<단위>: {n(두 판정자 모두 abstain 뺀 행), passed, defects, split, abstain_both, wilson_upper, threshold, meets, stage}}(defects·wilson_upper·threshold·meets·stage 는 bench 만, 그 밖 null), agreement{verdict_rate, kappa}, judges{<판정자>: {model, sessions, pass_rate, blind{match, partial, mismatch, abstain}, self_error}}, both_blind_miss, rules{adopted[], excluded[]}|null(기한 계산만), access{events, sessions, rounds_closed}, passed_ids_sha256, sample{limit, rows_full}|null} — 사람이 보는 요약(제외율·사유)",
        "eval.generation": "evaluate(생성 채점 묶음만 — 우도 묶음에는 이 이름이 없음): {render(render-7), extract(extract-2), thinking(off|on), max_tokens, denominator(all_items), overall{n, extract_fail_rate(표지 없음), multi_rate(표지 둘 이상 — 오답), abstain_rate(기권 낱말), fallback_rate(답 줄 없어 extract-1), truncated_rate(출력 상한 잘림)}, by_task{과제: 같은 칸}, engine{name, 판}, batch, chunks{chunks, reused(재개 때 다시 쓴 부분 산출 묶음)}}",
        "eval.validity": "validity(baseline_validity 산출): {verdict(pass|exclude_row|exclude_likelihood|flag_trained), failed[](실패한 검사 — a|b|d:<벤치>:<채점> · c), baseline(기준점 행인가 — 체크포인트 계보에 학습 없음)} — 판정은 이 measure 로만(다른 단계 상태를 바꾸지 않음)",
        "eval.watchsuite": "watchsuite(watch_suite 산출 — eval_suite): {rule(ws-1), rule_sha256, select_rule(fp-1), select_rule_sha256, source, bench, items(낸 문항), selected(fp-1 이 이 벤치에 배정한 문항 — probe 의 같은 벤치), question_cut(질문 글을 다듬은 문항), by_subset{원천 하위: n}, item_origin{human|derived: n}, position_counts[정답 자리별 문항 수], options_per_item{보기 수: n}, ledger{unit: 문항, in(반입 기록), out(낸 문항), dropped{not_choice, triage_excluded, not_stratified, qc_excluded, qc_unchecked, unassigned, qc_unit_failed, other_bench, origin_not_allowed, stem_unparsed, duplicate_options, answer_in_question, beyond_limit}}, qc{content_ids[], applied}} — in = out + Σ dropped",
        "eval.probe": "probe(forgetting_probe 산출): {rule(fp-1), rule_sha256, render(render-1|render-3), parts{forgetting_watch|domain_watch: {benches[], questions, lines}}, baseline{by_bench{벤치: {questions, accuracy(init 순환 평균), accuracy_strict}}, forgetting_watch_avg(경보 평균 — in_alarm_avg 벤치 정확도의 단순 평균), forgetting_watch_benches[], domain_watch_accuracy}, ledger{unit: 문항, in(후보 기록), out(줄로 만든 문항), dropped{not_choice, triage_excluded, not_stratified, qc_excluded, qc_unchecked, unassigned, qc_unit_failed, prompt_too_long, beyond_limit}}, by_source{원천|dev: {records, 사유: n}}, qc{content_ids[], applied}, partial{chunks, reused, chunk_lines}} — in = out + Σ dropped",
        "eval.served": "evaluate(끝점 채점 — engine = openai_http 일 때만, 다른 엔진은 이 이름이 measures 에 없음): {endpoint_model(/v1/models 의 서빙 이름), calls(보낸 문항 요청 수 — 문맥 초과 400 포함), resent(전송 재요청 수), think_leak(content 밖 reasoning_content 가 비지 않은 문항 수), truncated_rate(finish_reason length 몫 — 채점한 문항 분모, 없으면 null), latency_ms{p50, p90}(요청 마지막 시도)}",
        "eval.adapter": "evaluate(비병합 — 어댑터 입력이 있을 때만, 없으면 이 이름은 measures 에 없음): bundle.json adapter 와 같은 값 {content_id(어댑터 = 결과 model_content_id), base_content_id, scale(α), alpha, r, effective_scale(α · alpha ÷ r), merged: false, check_content_id, engine{name, max_lora_rank(vllm 만 — hf null), lora_dtype(vllm bfloat16 · hf 훅 float32), modules_loaded(엔진에 붙은 LoRA 모듈 수 — 셀 길이가 없으면 null 과 modules_loaded_note), lora_batch_invariant(vllm partial — LoRA 셈의 배치 불변은 부분만 · hf null)}} — α 가 달라도 model_content_id 가 같으니 소비자는 scale 까지 견줌(eval.md §42.4)",
        "eval.adapter_check": "adaptercheck(adapter_check 산출): adapter_check.json 요약 {rule(adapter-eq-1·adapter-eq-2), rule_sha256, r, max_lora_rank, modules{expected, vllm(null 이면 vllm_note), hf}, likelihood{n, n_wide, agree_wide, agree_all, mean_abs_dlogp, neg{scale, agree_wide, mean_abs_dlogp, detected}}, generation{n, first_token_agree, extracted_agree, turn_end{merged, unmerged}, empty{…}, length_cap{…}, rerun_identical}, pass, reasons[]} — 판단 불가(재료 부족)는 pass 거짓",
        "eval.trainblock": "trainblock(blocklist 산출 — 외부 벤치 차단 목록): {rule(tb-1), norm_version(norm-1), by_source{원천: {records, keys{question, question_answer}(그 원천이 지은 서로 다른 열쇠 수), question_from{question, instruction, dialogue}, no_question, no_question_excluded, no_answer, generic_question_keys(흔한 질문이라 줄인 질문 열쇠 수), question_chars_quartiles[25%, 50%, 75%, 최대](정규화 뒤 글자 수 — 질문이 없으면 null)}}, by_suite{과제: {items, keys{…}, no_question}}, registry(묶음들의 보존 목록 content_id — 묶음이 없거나 보존 목록을 받은 묶음이 없으면 null; mix 가 대조), key_collisions(같은 열쇠가 되풀이된 수), derived_total(파생 층 줄), by_kind{question, question_answer}}",
        "eval.leakprint": "leakprint(leak_list 산출 — 다섯 평가 몫 지문 목록): {rule(leakprint-1b), list_parts{<몫>: {items, expected, source_content_id}}(몫 = dev_299·frozen_dev_505·sealed_418·sealed_996·aux_1000),\nnear_index_content_id, rules_version(\"sha256:\" + near_index rules 정규 JSON 의 sha256)} — 수와 식별자만(eval.md §48.2)",
        "eval.leakprint_keys": "leakprint: {by_part{<몫>: {exact_keys_distinct(서로 다른 완전 일치 열쇠 수), exact_key_shared_items(열쇠를 같은 몫의 다른 문항과 나눠 가진 문항 수),\nbands_empty(밴드 없는 문항 — 짧은 글 규칙·글 없음: 완전 일치로만 대조됨)}}, cross_part{same_eval_ref(두 몫 이상에 나오는 식별자 수 — 같은 문항이 두 몫에 듦),\nsame_exact_key(두 몫 이상에 나오는 정규화 글 열쇠 수 — 다른 문항이라도 글이 같음; 둘을 합치거나 갈음해 읽지 않음)}, unfolded{dev_299, frozen_dev_505}(접힌 문항을 원 질문으로 지은 수)} — 수만(eval.md §50 ⑤·§50.1)"
    }
}  # GENERATED
