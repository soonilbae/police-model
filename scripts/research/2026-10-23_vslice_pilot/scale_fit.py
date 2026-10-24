# SPDX-License-Identifier: Apache-2.0
"""limit 50·500·2000 세 표본의 단계별 실측(벽시계·최대 RSS, 도구 measure)으로 고정비+단위비 직선을 맞춰 전체 외삽.
단위 = 도구 sample.units_taken(pbench ids·prep), derive·holdout·mix·eval 은 입력 문서/문항 수. 전체 단위 = 도구 sample.units_in(원천 전체).
사용: .venv/bin/python -I scale_fit.py <out.json> root1 l500 l2000"""
import json, sys
from pathlib import Path
B = Path("/DATA/police-model/work/vslice/pilot")
roots = {"50": B / "root1", "500": B / "scale/l500", "2000": B / "scale/l2000"}
OUT = {"ids": ("pbench", "id-registry-v0"), "clean_law": ("prep", "law-clean"), "clean_precedent": ("prep", "precedent-clean"),
       "clean_admrul": ("prep", "admrul-clean"), "bench_law": ("derive", "law-bench-candidates"),
       "bench_precedent": ("derive", "precedent-bench-candidates"), "train_law": ("derive", "law-train"),
       "train_precedent": ("derive", "precedent-train"), "holdout": ("pbench", "suite-main-v0"), "mix": ("mix", "cpt-tiny-binidx"),
       "baseline_main": ("eval", "baseline-tiny-main"), "baseline_easy": ("eval", "baseline-tiny-easy"), "ckpt": ("ckpt", "tiny-init")}
res = {}
for lim, r in roots.items():
    runs = {}
    for l in (r / "pilot_runs.jsonl").read_text().splitlines():
        x = json.loads(l)
        if x["tag"] == "run1":
            runs[x["key"]] = x
    for k, (tool, name) in OUT.items():
        d = next(x for x in (r / "output" / tool / name).iterdir() if (x / "manifest.json").is_file())
        m = json.loads((d / "measures.json").read_text())
        smp = m.get(f"{tool}.sample") or {}
        res.setdefault(k, {})[lim] = {"wall": runs[k]["wall"], "rss": round(runs[k]["peak_rss_mb"]),
            "tool_wall": m.get(f"{tool}.wall_seconds"), "units_in": smp.get("units_in"), "units_taken": smp.get("units_taken"),
            "extrap": m.get(f"{tool}.extrapolated_full")}
FULL = {"ids": None, "clean_law": 5628, "clean_precedent": 121708, "clean_admrul": 22643}
fit = {}
for k, v in res.items():
    xs = [v[l]["units_taken"] for l in ("50", "500", "2000")]
    ys = [v[l]["wall"] for l in ("50", "500", "2000")]
    if None in xs:
        continue
    n = 3; mx = sum(xs) / n; my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else 0
    fixed = my - slope * mx
    full = v["50"]["units_in"] if k.startswith(("ids", "clean")) else None
    fit[k] = {"fixed_s": round(fixed, 1), "per_unit_s": round(slope, 4), "units_full": full,
              "full_est_s": round(fixed + slope * full, 0) if full else None,
              "tool_extrap_s(50)": (v["50"]["extrap"] or {}).get("wall_seconds"),
              "tool_extrap_s(2000)": (v["2000"]["extrap"] or {}).get("wall_seconds")}
Path(sys.argv[1]).write_text(json.dumps({"points": res, "fit": fit}, ensure_ascii=False, indent=1), encoding="utf-8")
for k, v in res.items():
    print(k, {l: (x["units_taken"], x["wall"], x["rss"]) for l, x in v.items()})
print(json.dumps(fit, ensure_ascii=False, indent=1))
