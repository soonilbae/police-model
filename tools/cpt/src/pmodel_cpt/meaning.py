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
        "cpt.tokens_seen": "학습한 토큰 수 = 마지막 스텝 번호 × micro_batch × grad_accum × seq_len(trace 마지막 줄 tokens 와 같음 — resume_from 으로 이은 pretrain 은 같은 학습의 누적 1…T)",
        "cpt.steps": "이번 실행이 돈 옵티마이저 스텝 수(limit 이면 그 값까지 — resume_from 으로 이은 pretrain 은 감쇠 구간 T − A + 1 만, 누적 아님)",
        "cpt.loss_first": "이번 실행 첫 스텝의 손실(grad_accum 평균, 자연로그 — 이은 pretrain 은 걸음 A 의 손실)",
        "cpt.loss_final": "마지막 스텝 손실 — 배선 확인일 뿐 품질 주장 아님",
        "cpt.data_exhausted": "true = binidx 조각이 budget_tokens 를 다 채우지 못함(반복 epoch 없음)",
        "cpt.tail_tokens_dropped": "이어 붙인 열을 seq_len 조각으로 자를 때 버린 마지막 모자란 조각의 토큰 수 — 구간 있는 binidx 는 구간별 {main, anneal}(판 3 — 구간마다 따로 자름)",
        "cpt.memory_estimate_gb": "GPU 한 장의 필요 메모리 추정(GB = 10^9 바이트) — num_gpus 1·체크포인팅 끔이면 판 1 식, 아니면 분할 학습 식 — docs/tools/cpt.md §3 ⑤·§13.3",
        "cpt.peak_gpu_mb": "torch.cuda.max_memory_allocated(MiB) — 분할 학습이면 장 가운데 최댓값",
        "cpt.determinism": "결정 조건 {cublas_workspace, deterministic_algorithms, cudnn_deterministic, cudnn_benchmark_off, single_device, ok}",
        "cpt.ledger": "단위 = 토큰 — 장부 {unit, in = binidx 토큰, out = 학습한 토큰(시퀀스 첫 BOS 로 붙인 접두 제외 · 마스킹 켬이면 손실에서 뺀 경계 표지 제외), dropped{beyond_budget(예산·limit·출발 점검 몫 밖), tail, doc_boundary_labels(마스킹 켬만 — 문서 경계를 넘는 표지, 그 토큰은 입력으로는 학습됨), deferred_anneal(stable 만 — 이 명령이 맡지 않는 감쇠 구간 토큰, 이은 pretrain 의 장부가 셈)}} — in = out + Σ dropped",
        "cpt.sample": "표본 실행 {limit, units_in = 전체 스텝, units_taken = 돈 스텝, no_extrapolation?(외삽 못 한 사유)} — 표본이 아니면 null",
        "cpt.extrapolated_full": "표본에서 외삽한 전체 {basis{by: 토큰, ratio = 전체 스텝 ÷ 표본 스텝(1 이면 상류 표본 비율 이어받음 — inherited), inherited}, wall_seconds(고정 몫 + 첫 스텝 초 + (전체 − 1) ÷ 초당 스텝 — 이어받으면 표본 시간 × ratio), peak_rss_mb(표본 peak 그대로), memory_rule: streaming, base_rss_mb} — 표본이 아니면 null",
        "cpt.test_knobs": "켜진 시험 손잡이 {env 이름: 값}(PMODEL_CPT_BREAK) — 보통 null. null 이 아니면 spine 이 승격·하류 해석을 거부(S6)",
        "cpt.wall_seconds": "이 실행의 벽시계 초(시작 전 검사·학습·저장 포함)",
        "cpt.peak_rss_mb": "이 프로세스의 최대 상주 메모리(MB, getrusage)",
        "cpt.phases": "(판 3) 구간별 {main|anneal: {steps(구간 걸음 = floor(구간 토큰 ÷ 걸음 토큰)), tokens(구간 토큰), tail_dropped(구간 끝 한 걸음 미만이라 학습하지 않은 토큰)}} — 구간 없는 binidx 는 null(구간 없음 — 0 이 아님)",
        "cpt.throughput": "(판 3 C2) 처리량 {step_seconds_median(이번 실행이 잰 걸음의 둘째부터 학습 경로 걸음 시간 중앙값 — 평가·저장 제외, 이은 pretrain 은 A…T 만), tokens_per_s(걸음 토큰 ÷ 중앙값), mfu·mfu_below_report(학습 명령은 장비 최대치가 없어 null — preflight 가 셈: 6 × 매개변수 × tok/s ÷ (num_gpus × gpu_peak_tflops × 10¹²), mfu_rule), steps_measured, why_null} — 걸음별 시간은 trace 가 아니라 trace 산출의 logs/step_seconds.json(D2-0576 ②)",
        "cpt.doc_mask": "(판 3 C2) 문서 경계 {enabled, unit(blend.json doc_unit), boundaries_in_trained(학습한 시퀀스 안 위치 ≥ 1 의 문서 머리 수 — 마스킹과 무관하게 셈), labels_dropped(마스킹 켬이면 = 경계 수, 끔이면 0), engine_labels_dropped(엔진이 실제로 뺀 수 — 끔이면 null), selfcheck{tokens, masked_change, unmasked_change, ok}(학습 전 마스킹 자기 점검 — 끔이면 null), seq_start_bos(실제 동작 — 접두가 비면 none), prefix_tokens_inserted(시퀀스 첫 BOS 로 붙인 토큰 수)}",
        "cpt.loss_path": "(판 3 C2) 손실 경로 {mode(hf_mean = transformers 평균 — 판 2·C1 | label_sum_over_step = 표지 손실 합 ÷ 걸음 유효 표지 수), fused_loss, fused_chunk_tokens(융합 손실 조각 길이 — 끔이면 null), doc_mask, activation_checkpointing}",
        "cpt.points": "(판 3 C3) 평가 지점 {count, steps, tokens_seen[]} — 지점 = eval_points_tokens 의 각 위치 · 그 뒤 eval_every_tokens_after 의 배수 · 감쇠 시작 직전(A − 1) · 마지막 걸음·병합 지점(pretrain) 을 처음 넘는 걸음 끝(이 run 범위 안) — points 를 내지 않는 명령(train)은 null(해당 없음)",
        "cpt.merge": "(판 3 C3) 병합 {rule, k, planned_steps(감쇠 구간 A…T 의 같은 간격 k 걸음), member_steps(실제로 평균한 지점 — 표본이 못 닿으면 닿은 것만·없으면 마지막 걸음), sample_cut, mean, tensors} — pretrain 만, 아니면 null",
        "cpt.disk": "(판 3 C3) 디스크 어림 {estimate_bytes(매개변수 × (16 × 재개 상태 수 + 2 × 내보내기 수)), free_bytes(출력 루트 여유 — 못 재면 null), margin(1.2), rule} — env.disk_free 의 재료",
        "cpt.preflight": "(판 3 C4 — preflight 만, 학습 명령은 null) 출발 전 점검 {checks{①…④, ⑤a, ⑤b, ⑥…⑧: pass|report}(fail 이면 산출 없음), why{번호: 까닭}, early_window{window_steps, window_tokens, replay_share, phase_share, diff, sigma_hat, tolerance, bound}, probe_vs_eval(⑤b — 〔PT5-impl · §15.38〕 두 겹: (ⅰ) eval 동형 채점 칸 agree_share·avg_diff_pp·domain_diff_pp·ties·lines·by_part·pass·problems(이름·뜻 그대로) + dtype(probe 가 적은 자료형) · probe(probe content_id — 학습 run 의 (ⅰ) 건너뜀 대조) · status · train_path{dtype, by_part{부분: {lines, agree_share, flips, flips_big_gap, right_to_wrong, wrong_to_right}}, avg_diff_pp, domain_diff_pp, pass}((ⅱ) 학습 경로 채점 건전성)), probe_vs_eval_why, detail{번호: 측정값 — 판정의 재료, cpt.preflight_recompute 가 다시 판정}, steps{run, resume_from_step, planned, share}}",
        "cpt.plan": "(판 3 C4 — preflight 만, 학습 명령은 null) 학습 계획 = plan.json 과 같은 값 {steps_total, step_tokens, tokens_total, phases, warmup_steps, anneal_start_step, eval_points, merge_points, doc_mask, seq_start_bos, blend_adequacy(blend 점검표 값 그대로 — 없으면 null), preflight{steps, share}} — 재개 간격(실행 열쇠 밖)에 기대는 resume_every_tokens·device_time{tokens, tokens_per_s, eval_save_share, eval_save_basis, seconds, hours, days, rule} 과 ⑥ 디스크 어림은 logs/plan_device_time.json(§15.30 ②)",
        "cpt.schedule": "(판 3) 학습률 일정 {decay, warmup_steps, anneal_start_step(wsd 만 — 아니면 null), floor{name, lr}(wsd 바닥 · linear_to_zero 는 zero · warmup_stable 은 null = 바닥 없음), lr_end(마지막 걸음 학습률)}",
        "cpt.forgetting_watch": "(판 3 C5 — stable·pretrain 만, train·preflight 는 null) 일반 능력 망각 감시 {points[{tokens, avg(경보 평균 — part = forgetting_watch · in_alarm_avg 벤치 정확도의 단순 평균), drop_pp(기준점 평균 − 지금, %p), ci(문항 단위 짝 재표집 95% — 벤치 안에서 문항을 다시 뽑음, 반복 1,000·씨앗 고정), by_bench{벤치: {acc, base, diff_pp, questions, in_alarm_avg}}}], baseline{avg, by_bench, benches_in_avg, probe_vs_eval(점검 ⑤b 두 겹 — (ⅰ) eval 동형 채점의 줄 단위 고른 보기 일치율·경보 평균 차·개발 기출 차·동점 줄 수 + status(run | skipped — 받은 점검에서 함)·from_preflight·dtype·probe · (ⅱ) train_path)}, ci_level, boot_reps, score_dtype(학습 경로 채점 자료형 — 「bf16 · 머리 fp32」 | 「fp32」, §15.38 ④-8)} — 기준점 = 첫 걸음 전 init 을 이 도구가 학습 경로로 잰 값. 경보·인정과 무관하게 같은 값(인정 기록은 logs/alarm_ack.json)",
        "cpt.domain_watch": "(판 3 C5 — stable·pretrain 만, train·preflight 는 null) 개발 기출 감시 {part_present(망각 문항에 domain_watch 줄이 있나 — 없으면 points 빈 목록·baseline null), points[{tokens, acc, diff_pp(문항 짝지은 차 지금 − init 의 평균, %p), ci95(묶음 = group_id 재표집 95% 구간 — 수준은 계약 상수, 경보 설정과 무관)}], baseline{acc, questions, groups}, boot_reps, score_dtype(학습 경로 채점 자료형 — §15.38 ④-8)} — 경보 설정·인정과 무관하게 같은 값. 〔C-lora — D2-0595〕 판정 칸(judged·low·alarm_at — 경보 설정 domain_alarm 의 after_tokens·consecutive·ci_level 로 셈)은 measure 가 아니라 trace logs/domain_judgment.json",
        "cpt.lora": "(판 3 C-lora — §15.24 ⑨) LoRA {r, alpha, targets, dropout, scale(alpha ÷ r), target_layers(대상 선형 층 수), trainable_params(어댑터 매개변수 수 P_a = Σ r × (in + out)), trainable_share(P_a ÷ init 매개변수)} — 전체 학습(training_method = full)이면 null(재지 않음)",
        "cpt.closed_book_order": "(판 4 C-cb — §15.33 · mix.md §38.3 ⑧) 닫힌 책 문답 순서 {rule, qa_docs(이 run 이 학습한 앞부분에서 시작하는 문답 문서), moved(그 가운데 첫 원문 뒤로 옮긴 것), before_source(자기 첫 원문보다 앞 — 0), distance_docs·distance_tokens{min, p10, p50, p90, max}(문답 시작 − 그 원 문서의 첫 원문 시작, 문서 수·토큰 — 원 열 좌표 main 다음 anneal, 분위 = 가장 가까운 순위), by_group{<그룹>: {qa_docs, distance_tokens_p50}}} — 판정 문턱 없음(보고만). 닫힌 책 표지 없는 binidx 는 null(해당 없음)",
        "cpt.graft": "(판 4 보강 graft — §15.44 ⑦ · graft 산출에만, 학습 명령 산출에는 칸 없음) 이식 {adapter_from, adapter_init(어댑터를 학습한 init), init(얹은 init), targets(대상 규칙), tensors_merged(병합한 대상 층 수), tensors_copied(init 바이트 그대로 옮긴 텐서 수), tokenizer{vocab_same, added_same, merges_only_adapter_init, merges_only_init, post_processor_same, vocab_size}, config{same(어댑터의 init 과 이 init 의 model/config.json 값 — _name_or_path·transformers_version 뺌, 그 init 을 못 찾으면 null), diff_keys, ignored}, delta_kept{median, min, zero_delta_layers}(층마다 ‖bf16(W + Δ) − W‖ ÷ ‖Δ‖ — bf16 저장에서 증분이 남은 몫), seconds(병합 벽시계 초)} — 판정 없음 · 〔판 4 보강 §15.48 ⑥ — 차이 꼴(trained·base) 산출은 이 칸 대신〕 {mode(delta), trained_from, base, init, tensors_merged(차이를 더한 대상 텐서 수 — 세 쪽 같은 이름·모양·BF16), tensors_copied, tokenizer{위와 같은 꼴 — base 와 init 짝}, config{same(base 와 init 의 model/config.json 값), diff_keys, ignored}, delta{zero_share(대상 원소 가운데 W_trained = W_base — 사전학습 산출의 bf16 저장에서 이미 사라진 갱신 몫), lost_share(대상 원소 가운데 Δ ≠ 0 인데 산출 = W_init — 이식의 bf16 반올림에서 사라진 몫, 분모는 zero_share 와 같은 대상 원소 전부), kept{median, min}(텐서마다 ‖산출 − W_init‖ ÷ ‖Δ‖), norm_ratio{median, max}(텐서마다 ‖Δ‖ ÷ ‖W_base‖), ratio_tensors(‖Δ‖ > 0 인 대상 텐서 수 — kept·norm_ratio 를 모은 수), by_layer[{group(이름의 첫 .layers.<n> 까지 — 없으면 null), tensors, elements, zero_share, lost_share(분모 = 묶음 대상 원소), init_scale(‖W_init‖ ÷ ‖W_base‖)}](§15.50 ④ — 층 번호 순, null 마지막), worst[{name, lost_share, zero_share}](lost_share 큰 대상 텐서 다섯)}, identity_mismatch(bf16(base + (trained − base)) ≠ trained 인 대상 텐서 수 — 0 이어야), seconds} — 판정 없음"
    }
}  # GENERATED
