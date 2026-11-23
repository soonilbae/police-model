#!/usr/bin/env python3
"""v1 층 B 생성 채점 로그에서 (정확도, 추출 실패율, 걸린 초)를 읽어
 ① 추출 실패(형식)와 답한 문항 정확도(실력)로 낙폭을 가르고 ② 벤치별 걸린 시간 비로 출력 길이를 가늠하고
 ③ 학습 로그에서 학습률 합(걸음 수 × 학습률)·기록 수를 센다. 읽기 전용.
사용: python3 -I p4_eval_decompose.py <out.json>
"""
import ast, json, re, sys

OPS = "/DATA/dsm/dsm/artifacts/_ops/"
ACC = re.compile(r"\]\s+(\w+): acc ([0-9.]+) \[[^\]]*\] · 추출실패 ([0-9.]+) · [0-9,]+문항 (\d+)초")
HDR = re.compile(r"═══ (\w+) — 서빙을 올린다 \(카드 ([0-9,]+)")


def parse(path):
    out, cur = {}, None
    for line in open(OPS + path, encoding="utf-8", errors="replace"):
        h = HDR.search(line)
        if h:
            cur = (h.group(1), h.group(2).count(",") + 1)
            continue
        m = ACC.search(line)
        if m and cur:
            out.setdefault(cur[0], {})[m.group(1)] = {"acc": float(m.group(2)), "fail": float(m.group(3)), "sec": int(m.group(4)), "cards": cur[1]}
    return out


def lr_sum(path):
    txt = open(OPS + path, encoding="utf-8", errors="replace").read()
    rows = [ast.literal_eval(m.group(0)) for m in re.finditer(r"\{'loss'[^}]*\}", txt)]
    return {"steps": len(rows), "sum_lr": sum(float(r["learning_rate"]) for r in rows)}


def main(out):
    t = {}
    for f in ("tier_b_A.log", "tier_b_B.log", "tier_b_2048.log", "tier_b_reshaped.log"):
        for k, v in parse(f).items():
            t.setdefault(f, {})[k] = v
    res = {"raw": t}
    # 층 B 2048 (it·sft·it_sft) + reshaped (KMMLU·MMLU-Pro 같은 문항·같은 지시문)
    rows = {"it": t["tier_b_2048.log"]["it"], "sft": t["tier_b_2048.log"]["sft"], "it_sft": t["tier_b_2048.log"]["it_sft"],
            "reshaped": t["tier_b_reshaped.log"]["reshaped"]}
    dec = {}
    for b in ("kmmlu", "mmlu_pro"):
        d = {}
        for m, r in rows.items():
            x = r[b]
            d[m] = {"acc_extracted": x["acc"], "fail": x["fail"], "strict": round(x["acc"] * (1 - x["fail"]), 4), "sec": x["sec"], "cards": x["cards"]}
        # it_sft -> reshaped 격차를 형식(추출 실패)과 실력(답한 문항 정확도)으로
        a, c = d["it_sft"], d["reshaped"]
        strict_gap = c["strict"] - a["strict"]
        skill_gap = c["acc_extracted"] - a["acc_extracted"]
        d["it_sft_to_reshaped"] = {"strict_gap_pp": round(100 * strict_gap, 1), "answered_acc_gap_pp": round(100 * skill_gap, 1),
                                   "format_part_pp": round(100 * (strict_gap - skill_gap), 1)}
        # it -> it_sft 낙폭 분해
        a0 = d["it"]
        sg = d["it_sft"]["strict"] - a0["strict"]
        kg = d["it_sft"]["acc_extracted"] - a0["acc_extracted"]
        d["it_to_it_sft"] = {"strict_gap_pp": round(100 * sg, 1), "answered_acc_gap_pp": round(100 * kg, 1), "format_part_pp": round(100 * (sg - kg), 1)}
        dec[b] = d
    # 걸린 시간 비 (MMLU-Pro 초 ÷ KMMLU 초) — 같은 서빙 묶음 안의 비라 카드 수 영향을 상쇄한다(출력 길이 어림)
    ratio = {m: round(rows[m]["mmlu_pro"]["sec"] / rows[m]["kmmlu"]["sec"], 2) for m in rows}
    res["decomp"] = dec
    res["mmlu_pro_over_kmmlu_seconds_ratio"] = ratio
    res["lr_sum"] = {"it_sft": lr_sum("it_sft_train.log"), "reshaped_it": lr_sum("reshaped_it_train.log")}
    json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "raw"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
