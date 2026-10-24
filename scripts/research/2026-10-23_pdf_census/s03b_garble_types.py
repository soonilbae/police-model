"""깨짐 유형 분류: G 쪽마다 주된 엉뚱한 글자 부류(ffd·pua·ctl·oth·l1b·l1a·han 압도)를 세고, 유형별·원천별 표본 쪽 목록(probe 입력)을 낸다.
실행: python3 -I s03b_garble_types.py <work dir> <probe_out.tsv>
"""
import sys, json, os, collections, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from census_rules import page_class, page_rows, script_mode, TH, junk_count, letters, shifted
W, out = sys.argv[1], sys.argv[2]
meta = {json.loads(l)["path"]: json.loads(l) for l in open(f"{W}/files_list.jsonl")}
cnt = collections.Counter(); files = collections.defaultdict(set); ex = collections.defaultdict(list)
c01 = collections.Counter()
for l in open(f"{W}/scan_raw.jsonl"):
    r = json.loads(l)
    if r["status"] != "ok": continue
    mode = script_mode(r["source"], meta[r["path"]].get("language"))
    for i, m in enumerate(page_rows(r["p"])):
        if m["c"] >= TH["MIN_CHARS"] and m["c01"] / m["c"] >= 0.05:
            c01[r["source"]] += 1
        if page_class(m, mode) != "G": continue
        j = {k: m[k] for k in ("ffr", "pua", "ctl")}
        if mode in ("ko", "latin"): j.update(oth=m["oth"], l1b=m["l1b"])
        if mode == "ko" or m["l1a"] / m["c"] >= 0.3: j["l1a"] = m["l1a"]
        if junk_count(m, mode) / m["c"] >= TH["BAD_PAGE"]:
            t = max(j, key=j.get)
        elif shifted(m):
            t = "shift"
        elif letters(m) / m["c"] < TH["DROP_LETTERS"]:
            t = "drop"
        else:
            t = "han"
        cnt[(r["source"], t)] += 1; files[(r["source"], t)].add(r["path"]); ex[(r["source"], t)].append((r["path"], i + 1))
random.seed(11)
with open(out, "w") as f:
    for k, v in sorted(ex.items()):
        for path, pg in random.sample(v, min(4, len(v))):
            f.write(f"{path}\t{pg}\tG:{k[0]}:{k[1]}\n")
print(json.dumps({"G_pages_by_type": {f"{a}|{b}": n for (a, b), n in sorted(cnt.items())},
                  "G_files_by_type": {f"{a}|{b}": len(s) for (a, b), s in sorted(files.items())},
                  "pages_with_U0001_3_space_sub(>=5%)": dict(c01)}, ensure_ascii=False, indent=1))
