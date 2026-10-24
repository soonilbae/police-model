"""s07 탐침 결과 요약 (읽기 전용)."""
import json, sys, re
from collections import Counter
W = "/DATA/police-model/work/research/2026-10-23_v1_pdf_conversion"
docs = [json.loads(l) for l in open(f"{W}/s07_kci_layout_probe.jsonl")]
P = []; D = {}
prod = Counter(); prod_loss = Counter()
for d in docs:
    pp = [p for p in d.get("pp", []) if "error" not in p]
    P += [(d["id"], i, p) for i, p in enumerate(pp)]
    key = (d.get("producer") or d.get("creator") or "?").split(" ")[0][:20]
    prod[key] += 1
    loss = sum(1 for p in pp if p.get("hg_tokens", 0) >= 30 and p.get("eojeol_len", 0) > 4.5)
    if loss >= 1: prod_loss[key] += 1
    # 쪽 번호 라벨이 물리 쪽과 일정한 차이로 이어지나
    offs = [int(p["page_num_label"]) - (i + 1) for i, p in enumerate(pp) if p.get("page_num_label")]
    D[d["id"]] = {"pages": d.get("pages"), "probed": len(pp), "label_pages": len(offs),
                  "label_offset_mode_share": (Counter(offs).most_common(1)[0][1] / len(offs)) if offs else None,
                  "two_col_pages": sum(1 for p in pp if p.get("two_col")), "loss_pages": loss,
                  "invisible_pages": sum(1 for p in pp if p.get("invisible_chars", 0) > 0),
                  "secs": d.get("secs")}
n = len(P)
txt = [p for _, _, p in P if not p.get("no_text")]
two = [p for p in txt if p.get("two_col")]
two_broken = [p for p in two if p.get("v1sort_switches", 0) > 1]
hgp = [p for p in txt if p.get("hg_tokens", 0) >= 30]
loss = [p for p in hgp if p["eojeol_len"] > 4.5]
joins = sum(p.get("hg_line_joins", 0) for p in txt); lines = sum(p.get("lines", 0) for p in txt)
lab = [v for v in D.values() if v["probed"]]
out = {
    "docs": len(docs), "open_error": sum(1 for d in docs if d.get("open_error")),
    "pages_probed": n, "no_text_pages": n - len(txt),
    "no_text_with_image": sum(1 for _, _, p in P if p.get("no_text") and p.get("has_image")),
    "two_col_pages": len(two), "two_col_share_of_text_pages": round(len(two) / max(1, len(txt)), 4),
    "docs_with_two_col": sum(1 for v in D.values() if v["two_col_pages"]),
    "two_col_pages_v1sort_interleaved": len(two_broken),
    "two_col_v1sort_interleaved_share": round(len(two_broken) / max(1, len(two)), 4),
    "pages_with_margin_lines": sum(1 for p in txt if p.get("margin_lines", 0) > 0),
    "pages_with_page_number_label": sum(1 for p in txt if p.get("page_num_label")),
    "docs_label_offset_consistent(>=0.8)": sum(1 for v in lab if v["label_offset_mode_share"] and v["label_offset_mode_share"] >= 0.8),
    "docs_with_any_label": sum(1 for v in lab if v["label_pages"]),
    "pages_with_footnote_blocks": sum(1 for p in txt if p.get("footnote_blocks", 0) > 0),
    "hg_pages(>=30 tokens)": len(hgp), "spacing_loss_pages(eojeol>4.5)": len(loss),
    "docs_with_spacing_loss_pages": sum(1 for v in D.values() if v["loss_pages"]),
    "docs_all_probed_pages_loss": sum(1 for v in D.values() if v["probed"] and v["loss_pages"] >= 0.8 * v["probed"]),
    "hg_line_joins": joins, "lines": lines, "hg_line_joins_per_line": round(joins / max(1, lines), 4),
    "en_hyphen_line_ends": sum(p.get("en_hyphen", 0) for p in txt),
    "pages_fffd": sum(1 for p in txt if p.get("fffd")), "pages_pua": sum(1 for p in txt if p.get("pua")),
    "pages_invisible_text": sum(1 for p in txt if p.get("invisible_chars", 0) > 0),
    "docs_invisible_text": sum(1 for v in D.values() if v["invisible_pages"]),
    "pages_fullpage_image_with_text": sum(1 for p in txt if p.get("fullpage_image")),
    "pages_rotated": sum(1 for _, _, p in P if p.get("rot")),
    "producer_top": prod.most_common(12), "producer_with_loss_pages": prod_loss.most_common(12),
    "probe_secs_per_doc_p50": sorted(v["secs"] for v in D.values() if v["secs"])[len(D) // 2],
}
json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
