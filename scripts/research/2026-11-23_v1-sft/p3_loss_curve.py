#!/usr/bin/env python3
"""v1 지시학습 두 실행(공식 지시 모델 위 전체 자료 / 재구성판)의 학습 로그에서 손실·기울기 노름·학습률 곡선을 읽는다.
사용: python3 -I p3_loss_curve.py <out.json>   (입력은 /DATA/dsm/dsm/artifacts/_ops 의 로그 — 읽기만)
"""
import ast, json, re, statistics, sys

LOGS = {
    "it_sft(전체 114.3만행)": "/DATA/dsm/dsm/artifacts/_ops/it_sft_train.log",
    "reshaped_it(6.8만행)": "/DATA/dsm/dsm/artifacts/_ops/reshaped_it_train.log",
}
PAT = re.compile(r"\{'loss'[^}]*\}")


def parse(path):
    rows = []
    txt = open(path, encoding="utf-8", errors="replace").read()
    for m in PAT.finditer(txt):
        try:
            d = ast.literal_eval(m.group(0))
            rows.append({k: float(v) for k, v in d.items()})
        except Exception:
            pass
    tail = re.findall(r"\{'train_runtime'[^}]*\}", txt)
    return rows, tail


def blk(xs, n=8):
    k = max(1, len(xs) // n)
    return [round(statistics.mean(xs[i:i + k]), 3) for i in range(0, len(xs), k)]


def main(out):
    res = {}
    for name, p in LOGS.items():
        rows, tail = parse(p)
        L = [r["loss"] for r in rows]
        G = [r["grad_norm"] for r in rows]
        E = [r["epoch"] for r in rows]
        e1 = [r["loss"] for r in rows if r["epoch"] <= 1.0]
        e2 = [r["loss"] for r in rows if r["epoch"] > 1.0]
        res[name] = {
            "steps": len(rows),
            "first_loss": L[0], "min_loss": min(L), "last_loss": L[-1],
            "loss_8blocks": blk(L),
            "epoch1_mean": round(statistics.mean(e1), 3), "epoch2_mean": round(statistics.mean(e2), 3),
            "epoch1_last10_mean": round(statistics.mean(e1[-10:]), 3), "epoch2_first10_mean": round(statistics.mean(e2[:10]), 3),
            "epoch_boundary_drop": round(statistics.mean(e1[-10:]) - statistics.mean(e2[:10]), 3),
            "grad_norm": {"median": round(statistics.median(G), 2), "p90": round(sorted(G)[int(.9 * len(G))], 2), "max": max(G),
                          "n_gt_10": sum(1 for g in G if g > 10), "n_gt_40": sum(1 for g in G if g > 40)},
            "grad_norm_8blocks_median": [round(statistics.median(G[i:i + max(1, len(G) // 8)]), 2) for i in range(0, len(G), max(1, len(G) // 8))],
            "lr_peak": max(r["learning_rate"] for r in rows),
            "last_lr": rows[-1]["learning_rate"],
            "epoch_last": E[-1],
            "train_summary": tail[-1] if tail else None,
        }
    json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
