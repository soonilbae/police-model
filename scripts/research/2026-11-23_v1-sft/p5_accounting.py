#!/usr/bin/env python3
"""v1 지시학습 두 실행의 양 어림(㉡ 로그 상수 → ㉠ 파생)과 일반 몫 구성 가중 평균(p1 산출 입력).
사용: python3 -I p5_accounting.py <p1.json> <out.json>
상수 출처(모두 /DATA/dsm/dsm/artifacts/_ops/): it_sft_train.log(33,131 시퀀스·표본 손실 37.2% = 5,839,649/15,718,635·518걸음·num_items 363,877),
 reshape.log(67,736행·24,793,950 토큰·손실 5,565,206·3,165 시퀀스), reshaped_it_train.log(198걸음·num_items 58,179), s06_sft9.log(1,143,124행).
"""
import json, sys

p1 = json.load(open(sys.argv[1]))
main_rows, main_seq = 1_143_124, 33_131
tok_per_seq = 15_718_635 / 2000          # 표본 2,000시퀀스 평균 (패딩 제외 가정)
loss_share = 5_839_649 / 15_718_635
main_tok = main_seq * tok_per_seq
main_loss = main_tok * loss_share
rs_rows, rs_tok, rs_loss, rs_seq = 67_736, 24_793_950, 5_565_206, 3_165
res = {
    "main": {"rows": main_rows, "tokens_per_row": round(main_tok / main_rows, 1), "answer_tokens_per_row": round(main_loss / main_rows, 1),
             "loss_tokens_per_epoch_M": round(main_loss / 1e6, 1), "rows_per_step": round(main_rows * 2 / 518), "seq_per_step": round(main_seq * 2 / 518)},
    "reshaped": {"rows": rs_rows, "tokens_per_row": round(rs_tok / rs_rows, 1), "answer_tokens_per_row": round(rs_loss / rs_rows, 1),
                 "loss_tokens_per_epoch_M": round(rs_loss / 1e6, 2), "rows_per_step": round(rs_rows * 2 / 198), "seq_per_step": round(rs_seq * 2 / 198),
                 "rows_per_seq": round(rs_rows / rs_seq, 1)},
    "ratio_loss_tokens_main_over_reshaped": round(main_loss / rs_loss, 1),
    "ratio_rows": round(main_rows / rs_rows, 1),
    "reshape_composition": {"closed_mcq_unique": 9868, "closed_mcq_rows": 19736, "share_with_copies": round(19736 / rs_rows, 3),
                            "share_unique_basis": round(9868 / (rs_rows - 9868), 3), "mcq_open": 12000, "statute": 20000, "domain_other": 8000, "general": 8000},
    "final_composition_shares": {k: round(v / main_rows, 3) for k, v in {"sft_clean": 479_759, "sft_domain_qa": 391_711, "sft_skeleton_qa": 192_530, "synthetic_instruction": 56_954, "sft_response": 22_170}.items()},
}
# 일반 몫 = 외부 풀(kullm-v2 제외) + realqa_origin
use = [k for k in p1 if k.startswith("sft_external_pool/") and "kullm" not in k] + ["sft_realqa_origin"]
n = sum(p1[k]["n"] for k in use)
res["general_pool"] = {
    "rows": n,
    "by_dataset_share": {k.split("/")[-1]: round(p1[k]["n"] / n, 3) for k in use},
    "answer_chars_mean": round(sum(p1[k]["answer_chars"]["mean"] * p1[k]["n"] for k in use) / n, 1),
    "code_share": round(sum(p1[k]["a_has_code"] * p1[k]["n"] for k in use) / n, 4),
    "mcq_marker_share": round(sum(p1[k]["q_has_mcq_markers"] * p1[k]["n"] for k in use) / n, 4),
    "hangul_share_mean": round(sum(p1[k]["hangul_share_mean"] * p1[k]["n"] for k in use) / n, 3),
    "latin_share_mean": round(sum(p1[k]["latin_share_mean"] * p1[k]["n"] for k in use) / n, 3),
    "kullm_v2_excluded": {"rows": p1["sft_external_pool/kullm-v2"]["n"], "code_share": p1["sft_external_pool/kullm-v2"]["a_has_code"]},
}
json.dump(res, open(sys.argv[2], "w"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1))
