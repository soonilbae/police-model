"""KCI·DOAJ 원문 PDF 3.1만 건의 입력 결함 분포 — 2026-10-15 doc_screen 의 scan_raw·quality 를 다시 센다 (읽기 전용).
pdf2md 가 마주칠 입력의 결함(열기 실패·암호·스캔·부분 스캔·CID·FFFD/PUA·띄어쓰기 소실·자간)을 원천별로."""
import json, sys
from collections import Counter
import pandas as pd
K = "/DATA/police-model/work/research/2026-10-15_doc_screen/kci"
recs = []
for fn in ("scan_raw.jsonl", "scan_boundary.jsonl"):
    for l in open(f"{K}/{fn}", encoding="utf-8"):
        d = json.loads(l)
        recs.append({k: d.get(k) for k in ("id", "source", "size", "magic_pdf", "encrypted", "pages", "chars", "pages_low", "pages_lowimg",
                                            "median_cpp", "hangul", "fffd", "pua", "cid", "nonspace", "hg_tokens", "hg_single", "open_error", "secs")})
df = pd.DataFrame(recs).drop_duplicates("id", keep="last")
q = pd.read_parquet(f"{K}/quality.parquet", columns=["id", "qflags", "toklen", "garb_ratio"])
df = df.merge(q, on="id", how="left")
out = {}
for src, g in df.groupby("source"):
    n = len(g)
    ok = g[g.open_error.isna() & (g.pages.fillna(0) > 0)]
    low_ratio = ok.pages_low / ok.pages.clip(upper=400)
    flags = Counter(f.split(":")[0] for s in g.qflags.fillna("") for f in str(s).split("|") if f)
    out[src] = {
        "pdfs": n,
        "open_error": int(g.open_error.notna().sum()),
        "open_error_kinds": Counter(str(e)[:40] for e in g.open_error.dropna()).most_common(6),
        "not_magic_pdf": int((g.magic_pdf == False).sum()),
        "encrypted_but_opened": int((g.encrypted == True).sum()),
        "zero_pages": int((g.pages == 0).sum()),
        "pages_total": int(ok.pages.sum()), "pages_gt_400(scan truncated)": int((ok.pages > 400).sum()),
        "pages_q": {p: float(ok.pages.quantile(p / 100)) for p in (50, 95, 99, 100)},
        "scan_ge90pct_pages_low": int((low_ratio >= 0.9).sum()),
        "partial_scan_10_90pct": int(((low_ratio >= 0.1) & (low_ratio < 0.9)).sum()),
        "pages_low_total": int(ok.pages_low.sum()), "pages_low_with_image": int(ok.pages_lowimg.sum()),
        "cid_docs": int((ok.cid > 0).sum()), "cid_total": int(ok.cid.sum()),
        "fffd_docs": int((ok.fffd > 0).sum()), "fffd_total": int(ok.fffd.sum()),
        "pua_docs": int((ok.pua > 0).sum()), "pua_total": int(ok.pua.sum()),
        "spacing_loss_docs(toklen>5,hangul>2000)": int(((ok.hangul > 2000) & (ok.toklen > 5)).sum()),
        "spacing_loss_docs(toklen>4.5,hangul>2000)": int(((ok.hangul > 2000) & (ok.toklen > 4.5)).sum()),
        "ko_docs(hangul>2000)": int((ok.hangul > 2000).sum()),
        "letter_split_docs(single_ratio>0.3)": int(((ok.hangul > 2000) & (ok.hg_single / (ok.hg_tokens + 1) > 0.3)).sum()),
        "qflags": dict(flags),
        "scan_secs_sum_h": round(float(g.secs.fillna(0).sum()) / 3600, 2),
    }
json.dump(out, sys.stdout, ensure_ascii=False, indent=1, default=str)
