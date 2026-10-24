"""보고서용 표: 원천별(전체·범위) 파일·쪽·판정·제외·남는 쪽·중복·쪽 크기. 실행: python3 -I s08_report_tables.py <work dir> → report_tables.json"""
import sys, json, collections
W = sys.argv[1]
F = [json.loads(l) for l in open(f"{W}/census_files.jsonl")]
out = {}
for src in ["kci", "doaj", "police_manual", "police_textbook", "police_investigation_textbook"]:
    for scope in ("all", "in_scope"):
        sel = [r for r in F if r["source"] == src and (scope == "all" or r["in_scope"])]
        t = collections.Counter()
        sizes = collections.Counter(); land = 0; multi = 0
        for r in sel:
            p = r.get("pages") or 0
            t["files"] += 1; t["bytes"] += r["size"]; t["pages"] += p
            v = r["verdict"]
            t[f"files_{v}"] += 1; t[f"pages_{v}"] += p
            if v in ("scan_only", "garbled", "broken", "empty"):
                t["excl_file_files"] += 1; t["excl_file_pages"] += p
            else:
                pc = r["page_counts"]
                t["excl_page_pages"] += pc["G"] + pc["O"] + pc["I"] + pc["V"] + pc["E"]
                for k in "GOIV":
                    t[f"excl_page_{k}"] += pc[k]
                t["blank_pages"] += pc["B"]
                t["kept_pages"] += pc["T"] + pc["P"]
                t["kept_chars"] += r["chars_T"]
                if r.get("dup_first", True):
                    t["kept_pages_dedup"] += pc["T"] + pc["P"]
                    t["kept_files_dedup"] += 1
                if r["space_sub_u0001_3"] > 0.01 * max(r["chars"], 1):
                    t["files_space_sub_1pct"] += 1
                if r.get("eojeol_mean") and r["eojeol_mean"] > 4.5 and src != "doaj":
                    t["files_eojeol_gt_4_5"] += 1
            if r.get("page_size"):
                w, h = r["page_size"].split("r")[0].split("x")
                sizes[(round(int(w) / 5) * 5, round(int(h) / 5) * 5)] += 1
                land += int(w) > int(h)
                multi += r.get("page_sizes_n", 1) > 1
        t["top_page_sizes_pt"] = [f"{a}x{b}:{n}" for (a, b), n in sizes.most_common(5)]
        t["files_landscape_dominant"] = land; t["files_multi_size"] = multi
        out[f"{src}|{scope}"] = dict(t)
json.dump(out, open(f"{W}/report_tables.json", "w"), ensure_ascii=False, indent=1)
for k, v in out.items():
    print(k, {x: v[x] for x in v if not x.startswith("top")}, v["top_page_sizes_pt"])
