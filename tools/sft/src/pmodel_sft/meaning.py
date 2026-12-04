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
        "sft.records": "기록 장부 {in(혼합 기록 수), picked(몫 표집 안 — records_share 1.0 이면 in), too_long(표집 안에서 seq_len 을 넘어 뺀 수), used(쓴 기록 = picked − too_long),\n〔S-full — §42.31〕 분할(split)을 받은 run 만 val(검증 몫으로 뺀 표집 안 기록 수 — 그때 picked = val + too_long + used) — 받지 않으면 칸 없음 ·\ndropped_tail[바퀴마다 끝의 걸음당 기록 미만 나머지 수 — 바퀴마다 순서가 달라 버린 기록도 다름], bucket_share{domain, general, safety}(쓴 기록의 meta.mix.bucket 실현 몫 — 갈래 칸 없음은 셈 밖, 쓴 기록 0 이면 null)}",
        "sft.records.render_trimmed": "쓴 기록 가운데 렌더된 응답 글이 기록 글과 다른 수(틀이 마지막 응답 앞 줄바꿈을 지움 — 손실 표적은 렌더된 글, sft.md §4.3)",
        "sft.tokens": "토큰 {total(학습한 걸음 기록 토큰 합 — 채움 제외·프롬프트 포함 = final checkpoint.json tokens_seen), loss(손실 대상 토큰 합 — 응답 글 + 턴 끝), response_share(loss ÷ total),\nper_record{p50, p90, max}(쓴 기록 토큰 수 분포), pack_fill(학습한 걸음의 토큰 ÷ (장 안 이어 붙인 시퀀스 수 × seq_len))}",
        "sft.tokens.boundary_straddle": "쓴 기록의 응답 문자 구간 경계를 걸친 손실 토큰 수(응답이 줄바꿈으로 시작하면 머리 줄바꿈과 한 토큰으로 묶일 수 있음 — 보고)",
        "sft.steps": "걸음 {T(전체 걸음 = epochs × ⌊used ÷ R⌋), warmup(예열 걸음 — 몫 × T 올림, 최소 10, 몫 0 이면 0), records_per_step(R), run(이번 실행 걸음 — 표본이면 limit 까지)}\n〔A2 — §42.22 ②〕 train-keep 만 하위 칸 save_point{epoch(save_epoch), step(저장 걸음 = epoch × ⌊used ÷ R⌋), tokens_seen(그 걸음까지 trace 누적),\nloss(그 걸음 손실) · 표본이면 reached(그 바퀴 끝에 닿았나 — 못 닿으면 표본 마지막 걸음에서 저장)} — 그 밖 명령은 칸 자체 없음\n〔S-full — §42.31〕 분할을 받은 train-keep 은 save_point.val_loss(그 걸음 검증 손실 — sft.loss.val 의 같은 걸음)",
        "sft.loss": "손실 {first(첫 걸음), last(마지막 걸음) — 걸음 손실 = 손실 대상 토큰 NLL 합 ÷ 그 걸음 손실 대상 토큰 수(자연로그), start_response_nll(출발 모델 응답 손실 — preflight ③ 몫, 학습 명령은 null)}\n〔S-full — §42.31 판 1.1〕 분할을 받은 학습 run 만 하위 칸 val{split_content_id, val_ids_sha256(분할의 검증 id 전부 — 길이 초과 포함), records(잰 기록 = 길이 안 검증 기록),\ntoo_long(셈에서 뺀 검증 기록), rule: sft-val-1, points[{epoch(그 걸음까지 끝난 바퀴 수), step, loss(학습과 같은 손실 정의 — 기울기 없는 순전파 · 토큰 전역 평균)}]}\n(바퀴 끝 걸음 · train-keep 은 저장 걸음도) — 받지 않으면 칸 없음. 실제로 잰 검증 id 집합의 정본은 trained-ids(§42.31 판 1.3)",
        "sft.lora": "LoRA {r, alpha, targets, dropout, trainable_params(어댑터 매개변수 수 P_a = Σ 대상 층 r × (in + out)), trainable_share(P_a ÷ init checkpoint.json params — 0 이면 null)} — 전체 학습(training_method = full)이면 null(재지 않음)",
        "sft.engine": "엔진 {torch, transformers, attn_implementation, flash_attn, num_gpus, dtype(bf16 계산), fused_loss, activation_checkpointing, determinism{결정 조건 칸·ok}}",
        "sft.throughput": "처리량 {tok_s(둘째 걸음부터 토큰 합 ÷ 걸음 시간 합), mfu(봉우리 TFLOPS 가 필요해 preflight 몫 — 학습 명령은 null), step_seconds_p50(둘째 걸음부터 중앙값)}",
        "sft.preflight": "(S2 — preflight 만, 학습 명령은 null) 출발 전 점검 {checks{①…⑨: pass|report}(fail 이면 산출 없음), why{번호: 까닭}, detail{번호: 측정값 — 판정의 재료,\nsft.preflight_recompute 가 다시 판정 · 〔PT5-impl — cpt §15.38〕 ⑨ = 두 겹: (ⅰ) eval 동형 채점 칸(agree_share·avg_diff_pp·domain_diff_pp·by_part …)\n+ dtype·probe·status · train_path((ⅱ) 학습 경로 채점 건전성)}, steps{run, resume_from_step, T, rule}}\n〔판 2 — sft.md §42〕 checks 에 ⑩(학습기 입구 라벨 독립 대조 — detail{sequences, records, label_tokens, oracle_tokens, label_share, plan_share, step, problems}) ·\n① detail.by_source_balance{records_sum, records_used, response_sum, cache_loss_tokens} · ④ detail.window{layer_types, sliding_window, window_layers, boundaries,\nlong_records_in_pack, long_records_in_mix, rule} · ⑥ detail.merge_roundtrip(= sft.merge_roundtrip 꼴) · 〔§42.23〕 ④ detail.pack.judged_on·bf16(fp32 재셈일 때) ·\n⑧ detail.loss_init·adapter_effect·tolerance(τ — 왕복 (가)와 같은 허용식)·judged_by\n〔§42.24 — D2-0884〕 ⑤ detail(tolerance 판) = per_step{걸음: loss_run, loss_resumed, rel, grad_norm_rel, lr_same, lr_rel, tokens_same} ·\nfirst_step_rel · judged_by(걸린 겹 first_step | tokens | lr | later_steps — 통과면 null) · tolerance{first_step 1e-4, later_steps 1e-2, lr 1e-6}",
        "sft.plan": "(S2 — preflight 만, 학습 명령은 null) 학습 계획 = plan.json 과 같은 값 {records{used, picked, too_long}, steps_total, records_per_step, epochs, warmup_steps, decay_steps,\nschedule, alarm_points(구현 회차 S4 전 null), tokens{total, loss, response_share, per_record{p50, p90, max}, pack_fill}(전체 T 걸음), preflight{steps, resume_from_step}} — 재개 간격(실행 열쇠 밖)에 기대는\nresume_every_steps·resume_saves·device_time{tokens, tokens_per_s, eval_save_share, eval_save_basis, seconds, hours, days, rule} 과 ⑦ 디스크 어림은 logs/plan_device_time.json(§34 ②)\n〔판 2 — §42.19〕 by_source{<원천 meta.source — 없으면 none>: {records, tokens{p50, p90, max}, prompt_tokens{…}, response_tokens{sum, p50, p90, max}, response_share, dropped_long}}\n(학습 토크나이저 · 표집 뒤 쓴 기록) · step_denominator{steps, records_per_step, epochs, loss_tokens_total, loss_tokens_per_step_mean}",
        "sft.alarm_check": "(S4 — 이음 넷을 받은 조각만, 그 밖 null) 앞 지점의 정식 판정 재료 측정값 {share(지점 몫), step, start_avg(출발 모델 생성 채점 평균), point_avg(지점 평균 —\n벤치마다 정확도 = reward 평균, 벤치 단순 평균), drop_pp(출발 − 지점, %p), ci(문항 짝 bootstrap 95% — 벤치 안 같은 item_id · 1,000 회), by_bench{이름: {acc, base, diff_pp, questions}},\nprobe_drop_pp(앞 조각 state.json 의 조기 신호 하락 — 나란히)}. 경보 여부·문턱·인정은 logs/alarm_judgment.json 에만\n〔A2 — §8.1 ⑤〕 경찰 상승 짝(domain_results·domain_reference)을 받은 조각만 하위 칸 domain{start_acc(출발 299 정확도), point_acc(지점),\ngain_pp(지점 − 출발, %p), gain_rel(지점 ÷ 출발 − 1 — 출발 0 이면 null), ci(문항 짝 bootstrap 95% — 감시와 같은 계약 상수), questions(짝 문항 수)}\n— 문턱·판정 없음(보고만), 받지 않으면 칸 자체 없음. logs/alarm_judgment.json 의 같은 줄에 감시 하락과 나란히",
        "sft.forgetting_probe": "(S4 — probe 를 받은 학습 명령만, 그 밖 null) 학습 안 조기 신호(보고만) {baseline{avg, by_bench, benches_in_avg, source(eval 기준 점수)},\npoints[{share(목록 지점이면 그 몫, 아니면 걸음 ÷ T), step, avg, drop_pp, ci, by_bench}](이번 run 의 시작 − 1 · 구간 안 경보 지점 · 마지막), domain{baseline, points[…]}(개발 기출 — 없으면 null), ci_level, boot_reps}",
        "sft.pilot_gap": "(S4 — 파일럿 셋을 받은 train 만, 그 밖 null) 파일럿 확인 측정값 {pilot(파일럿 개발 기출 정확도 — 묶음 문항 합친 점 추정), reference(A0 같은 채점), gap_pp(reference − pilot, %p)}.\n문턱·판정·인정은 logs/pilot_judgment.json 에만 · 〔판 2 — §42.6·§42.17〕 짝의 추출 실패율·상한 도달률 보고는 logs/pilot_gate.json(판정 밖)",
        "sft.tokenizer_rule": "(판 2 — sft.md §42.4 · 모든 명령) ㉳ 토큰화 규칙 대조 {merges_equal(출발·틀 출처 병합 규칙 정규화가 같은가 — 지시 출발은 출발 = 틀 출처라 true),\nonly_init·only_source(한쪽에만 있는 줄 수 — 병합 같음이면 null), records_checked(㉳-나 (ⅱ) 로 id 열을 대조한 쓴 기록 수 — 대조 안 했으면 null), records_differ(그 가운데 다른 기록 수)}",
        "sft.merge_roundtrip": "(판 2 — §42.16 · train 의 final 과 preflight 의 시험 체크포인트 ⑥, train-part 는 null) 병합 내보내기 왕복 merge-rt-1 {rule, rows(재료 기록 수 — 최대 32),\nloss_rel(내보낸 폴더 모델 ⓠ 대 병합 전 ⓟ 응답 손실 상대), first_token_agree, turn_end_stops{pre, post}, empty{pre, post}, length_cap{pre, post}, mean_common_prefix_ratio,\ntemplate_sha_ok, prompt_ids_ok, bos_ok, eos_ok}(전체 학습은 pre·loss_rel·first_token_agree·mean_common_prefix_ratio null). 줄별 생성 id 는 logs/merge_roundtrip.jsonl(train)\n〔§42.23 ② — D2-0875〕 + loss_init(ⓟ 에서 어댑터를 끈 같은 기록 손실) · adapter_effect(|L_ⓟ − L_init| ÷ L_ⓟ) · loss_tol(τ = max(2e-3, min(0.1 × 효과, 1e-2))) ·\nloss_judged_by(floor | ratio | cap — τ 를 정한 항, 효과를 못 재면 floor) — (가) 판정 = loss_rel ≤ loss_tol(전체 학습은 넷 모두 null)\n〔§42.34 B — D2-1115〕 rule = merge-rt-2(train-adapter 는 adapter-rt-1) · 끝 사유 넷(줄마다 하나 — 넷의 합 = rows): turn_end_stops(턴 끝 id) ·\nother_stop{pre, post}(끝 목록 안의 다른 id) · length_cap(새 토큰 상한) · empty(첫 생성 토큰이 끝 id) · length_cap_note(길이 상한 줄이 병합 전보다 늘었으면 true — 표시만) ·\nlength_cap_tol{value 4, status provisional}(판정 4 의 허용 — 잠정값) — (나) 판정 = empty·other_stop ⓠ ≤ ⓟ · first_token_agree ≥ 0.9 · length_cap ⓠ − ⓟ ≤ 4\n(전체 학습은 other_stop.pre·length_cap_note·length_cap_tol null)",
        "sft.sample": "표본 실행 {limit, units_in = 전체 걸음, units_taken = 돈 걸음, no_extrapolation?} — 표본이 아니면 null",
        "sft.extrapolated_full": "표본에서 외삽한 전체 {basis{by: 걸음, ratio, inherited}, wall_seconds, peak_rss_mb …} — 표본이 아니면 null",
        "sft.test_knobs": "켜진 시험 손잡이 {env 이름: 값}(PMODEL_SFT_BREAK) — 보통 null. null 이 아니면 spine 이 승격·하류 해석을 거부(S6)",
        "sft.wall_seconds": "이 실행의 벽시계 초(시작 전 검사·학습·저장 포함)",
        "sft.peak_rss_mb": "이 프로세스의 최대 상주 메모리(MB, getrusage)",
        "sft.ids_compare": "(S-full — compare-ids 만, 그 밖 null) 두 sft_trained_ids 의 양방향 집합 차 수 = compare.json {left, right(content_id), eligible{left_only, right_only, both},\ntrained{…}, val_scored{…}, same{records, split, eligible_hash, val_hash}, caution{rule: ids-cmp-1, share((trained.left_only + trained.right_only) ÷ 학습 가능 합집합 —\n합집합 0 이면 null), flag(share > 0.01 — 「비교 주의」 표시만, 막지 않음)}}(sft.md §42.31 판 1.3)",
    }
}  # GENERATED
