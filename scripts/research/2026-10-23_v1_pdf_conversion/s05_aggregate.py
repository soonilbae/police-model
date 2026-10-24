"""s04 결과 + origin.jsonl 역할로 수지 대사와 결함 분포를 낸다 (읽기 전용)."""
import json, sys, os, statistics as st
from collections import Counter, defaultdict
W = "/DATA/police-model/work/research/2026-10-23_v1_pdf_conversion"
ART = "/DATA/artifacts/raw"
rows = [json.loads(l) for l in open(f"{W}/s04_v1_md_quality.jsonl", encoding="utf-8")]
out = {}
# ① 수지 대사: origin role 별 파일·바이트
acct = {}
for s in ["academic_papers", "police_manual", "police_academy_textbook", "investigation_textbook", "police_whitepaper", "crime_statistics"]:
    op = f"{ART}/{s}/origin.jsonl"
    roles = Counter(); rbytes = Counter(); pages = Counter()
    if os.path.exists(op):
        for ln in open(op, encoding="utf-8"):
            o = json.loads(ln); roles[o.get("role")] += 1; rbytes[o.get("role")] += o.get("bytes") or 0; pages[o.get("role")] += o.get("pages") or 0
    mds = [os.path.join(dp, f) for dp, _, fs in os.walk(f"{ART}/{s}") for f in fs if f.endswith(".md")]
    st_ = json.load(open(f"{ART}/{s}/stats.json")) if os.path.exists(f"{ART}/{s}/stats.json") else {}
    acct[s] = {"roles_files": dict(roles), "roles_bytes": dict(rbytes), "roles_pages": dict(pages),
               "md_files_on_disk": len(mds), "md_bytes_on_disk": sum(os.path.getsize(m) for m in mds),
               "stats_documents": st_.get("documents"), "stats_output_bytes": st_.get("output_bytes"),
               "pages_by_track": st_.get("pages_by_track"), "excluded_pages": st_.get("excluded_pages"),
               "pages_dropped": st_.get("pages_dropped"), "letter_spaced_lines_stats": (st_.get("letter_spaced_lines") or {}).get("lines"),
               "replacement_chars_total": (st_.get("replacement_chars") or {}).get("total")}
out["accounting"] = acct
# ② 문서별 분포
by = defaultdict(list)
for r in rows:
    by[r["source"]].append(r)
def q(v, ps=(0, 5, 25, 50, 75, 95, 100)):
    v = sorted(v); n = len(v)
    return {p: v[min(n - 1, int(n * p / 100))] for p in ps} if v else {}
summ = {}
for s, rs in by.items():
    ok = [r for r in rs if not r.get("missing")]
    cpp = [r["nonspace"] / r["pages"] for r in ok if r.get("pages")]
    med = st.median(cpp) if cpp else 0
    low = sorted([(round(r["nonspace"] / r["pages"], 1), r["origin"], r["pages"], r["md_bytes"]) for r in ok if r.get("pages") and r["nonspace"] / r["pages"] < med / 2])
    ko = [r for r in ok if r["hangul"] >= 2000]
    rv = Counter()
    for r in ok:
        rv.update(r["revived"])
    tot = lambda k: sum(r.get(k, 0) for r in ok)
    hd = Counter()
    for r in ok:
        hd.update(r["headings"])
    shas = Counter(r["sha"] for r in ok)
    summ[s] = {
        "docs": len(rs), "missing_md": sum(1 for r in rs if r.get("missing")),
        "zero_or_tiny_md(<200B)": [(r["origin"], r["md_bytes"], r["pages"]) for r in ok if r["md_bytes"] < 200],
        "nonspace_per_page": q(cpp), "low_tail_count(<median/2)": len(low), "low_tail_examples": low[:8],
        "page_markers_total": tot("page_markers"),
        "nfc_false": sum(1 for r in ok if not r["nfc"]),
        "ko_docs(hangul>=2000)": len(ko),
        "spacing_loss_docs(eojeol>4.5)": sum(1 for r in ko if r["eojeol_len"] > 4.5),
        "spacing_loss_examples": sorted([(r["eojeol_len"], r["origin"]) for r in ko if r["eojeol_len"] > 4.5], reverse=True)[:6],
        "eojeol_len_q": q([r["eojeol_len"] for r in ko]),
        "letter_spaced_lines": tot("letter_spaced_lines"), "letter_spaced_docs": sum(1 for r in ok if r["letter_spaced_lines"]),
        "fffd": tot("fffd"), "fffd_docs": sum(1 for r in ok if r["fffd"]),
        "pua": tot("pua"), "pua_docs": sum(1 for r in ok if r["pua"]),
        "cid": tot("cid"), "ctrl": tot("ctrl"),
        "jamo": tot("jamo"), "jamo_docs(>=20)": sum(1 for r in ok if r["jamo"] >= 20),
        "han_docs(han/hangul>0.05)": sum(1 for r in ko if r["han"] / max(r["hangul"], 1) > 0.05),
        "revived": dict(rv), "revived_inside_sentence": tot("revived_inside_sentence"),
        "docs_with_revived_inside_sentence": sum(1 for r in ok if r["revived_inside_sentence"]),
        "image_desc": tot("image_desc"), "image_desc_docs": sum(1 for r in ok if r["image_desc"]),
        "image_empty": tot("image_empty"),
        "tables": tot("tables"), "table_cells": tot("table_cells"), "table_cells_empty": tot("table_cells_empty"),
        "table_chars_share": round(tot("table_chars") / max(1, tot("table_chars") + tot("chars")), 4),
        "tables_all_empty_docs": sum(1 for r in ok if r["table_cells"] and r["table_cells_empty"] == r["table_cells"]),
        "en_hyphen_breaks": tot("en_hyphen_breaks"), "hg_line_joins": tot("hg_line_joins"),
        "hg_line_joins_per_1k_hangul": round(1000 * tot("hg_line_joins") / max(1, tot("hangul")), 2),
        "latex_inline": tot("latex_inline"), "latex_with_hangul": tot("latex_with_hangul"),
        "latex_with_hangul_docs": sum(1 for r in ok if r["latex_with_hangul"]),
        "sup_sub_tags": tot("sup_sub_tags"),
        "paras": tot("paras"), "paras_mid_sentence": tot("paras_mid_sentence"),
        "paras_mid_sentence_rate": round(tot("paras_mid_sentence") / max(1, tot("paras")), 4),
        "headings": dict(hd),
        "dup_md_groups": sum(1 for v in shas.values() if v > 1), "dup_md_files": sum(v for v in shas.values() if v > 1),
    }
out["summary"] = summ
json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
