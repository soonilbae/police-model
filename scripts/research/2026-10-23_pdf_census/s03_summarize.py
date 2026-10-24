"""pdf census 3단계: scan_raw.jsonl + files_list.jsonl → 파일별 판정(census_files.jsonl)·집계(summary.json)·문턱 근처 목록(near_*.tsv).
실행: python3 -I s03_summarize.py <work dir>
"""
import sys, json, os, collections, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from census_rules import TH, script_mode, page_class, file_verdict, page_rows, junk_count, file_text_stats, hangul_dropped

W = sys.argv[1]
lst = {json.loads(l)["path"]: json.loads(l) for l in open(f"{W}/files_list.jsonl")}
raw = {}
for l in open(f"{W}/scan_raw.jsonl"):
    r = json.loads(l); raw[r["path"]] = r          # 이어 돌리기로 같은 path 가 두 번이면 뒤의 것


def in_scope(meta):
    s = meta["source"]
    if s == "kci":
        if meta.get("boundary"):
            return meta["boundary"] == "include"
        return meta.get("prior_decision") in ("INCLUDE-CPT", "INCLUDE-AFTER-FIX") and meta.get("prior_fix") != "ocr"
    if s == "doaj":
        return meta.get("prior_decision") == "INCLUDE-CPT"
    return True


sha_groups = collections.defaultdict(list)
files = []
near = collections.defaultdict(list)
for path, meta in lst.items():
    r = raw.get(path)
    src = meta["source"]; korean = script_mode(src, meta.get("language"))
    rec = dict(path=path, source=src, size=meta["size"], in_scope=in_scope(meta),
               prior_decision=meta.get("prior_decision"), prior_fix=meta.get("prior_fix"), boundary=meta.get("boundary"),
               language=meta.get("language"), script_mode=korean, score=meta.get("score"), id=meta.get("id"))
    if r is None:
        rec.update(verdict="broken", status="not_scanned"); files.append(rec); continue
    rec["status"] = r["status"]; rec["sha256"] = r.get("sha256")
    if r.get("sha256"):
        sha_groups[r["sha256"]].append(path)
    if r["status"] != "ok":
        rec.update(verdict="broken", pages=r.get("pages"), error=r.get("error") or r["status"]); files.append(rec); continue
    rows = page_rows(r["p"])
    cls = [page_class(m, korean) for m in rows]
    st = file_text_stats(rows, korean)
    v = file_verdict(cls, TH, st)
    k = collections.Counter(cls)
    n = len(cls)
    C = sum(m["c"] for m in rows)
    junk = sum(junk_count(m, korean) for m in rows)
    c01 = sum(m["c01"] for m in rows)
    ejn = sum(m["ejn"] for m in rows); ejl = sum(m["ejl"] for m in rows)
    sizes = r.get("sizes", {})
    dom = max(sizes.items(), key=lambda x: x[1])[0] if sizes else ""
    rec.update(verdict=v, garbled_kind=("hangul_dropped" if v == "garbled" and hangul_dropped(st) and file_verdict(cls) != "garbled" else ("pages" if v == "garbled" else None)),
               letters_ratio=round(st["letters"], 4), pages=n, page_counts={x: k.get(x, 0) for x in "TPGOIVBE"},
               pages_excluded=[i + 1 for i, c in enumerate(cls) if c in "GOIVE"],
               pages_blank=[i + 1 for i, c in enumerate(cls) if c == "B"],
               chars=C, chars_T=sum(m["c"] for m, c in zip(rows, cls) if c in "TP"),
               pages_pua_loss=[i + 1 for i, c in enumerate(cls) if c == "P"],
               hangul_ratio=round(sum(m["hg"] for m in rows) / C, 4) if C else 0,
               junk_ratio=round(junk / C, 4) if C else 0,
               fffd=sum(m["ffd"] for m in rows), pua=sum(m["pua"] for m in rows), ctl=sum(m["ctl"] for m in rows),
               cid=sum(m["cid"] for m in rows), space_sub_u0001_3=c01,
               eojeol_mean=round(ejl / ejn, 2) if ejn else None,
               page_size=dom, page_sizes_n=len(sizes), producer=r.get("meta", {}).get("producer", ""),
               creator=r.get("meta", {}).get("creator", ""), encrypted=r.get("encrypted"), secs=r.get("secs"))
    # 문턱 근처
    nb = n - k["B"]
    scan_share = (k["I"] + k["O"] + k["V"]) / nb if nb else 0
    rec["scan_share"] = round(scan_share, 4)
    if 0.7 <= scan_share < 0.98 and v != "text":
        near["file_scan_share"].append((src, abs(scan_share - TH["SCAN_FILE"]), path, f"scan_share={scan_share:.3f} verdict={v} pages={n}"))
    tg = k["T"] + k["P"] + k["G"]
    if tg and 0.25 <= k["G"] / tg <= 0.75:
        near["file_garbled_share"].append((src, abs(k["G"] / tg - TH["GARBLED_FILE"]), path, f"garbled_share={k['G']/tg:.3f} verdict={v} pages={n}"))
    if korean == "ko" and st["chars"] >= 1000 and st["hangul"] < 0.05 and 0.65 <= st["letters"] <= 0.85 and v in ("text", "mixed", "garbled"):
        near["file_hangul_dropped"].append((src, abs(st["letters"] - TH["HD_LETTERS"]), path, f"hangul={st['hangul']:.3f} letters={st['letters']:.3f} verdict={v}"))
    for i, (m, c) in enumerate(zip(rows, cls)):
        if 15 <= m["c"] < 60 and m["cov"] < TH["IMG_COV"] and c in "TB":
            near["page_min_chars"].append((src, abs(m["c"] - TH["MIN_CHARS"]), path, f"page={i+1} chars={m['c']} class={c} cov={m['cov']}", i + 1))
        if m["c"] >= TH["MIN_CHARS"]:
            jr = junk_count(m, korean) / m["c"]
            if 0.05 <= jr <= 0.2 and c != "P":
                near["page_bad_ratio"].append((src, abs(jr - TH["BAD_PAGE"]), path, f"page={i+1} chars={m['c']} junk={jr:.3f} class={c}", i + 1))
        if m["c"] < TH["MIN_CHARS"] and 15 <= m["cov"] < 50:
            near["page_img_cov"].append((src, abs(m["cov"] - TH["IMG_COV"]), path, f"page={i+1} chars={m['c']} cov={m['cov']} class={c}", i + 1))
        if m["c"] < TH["MIN_CHARS"] and m["cov"] < TH["IMG_COV"] and (100_000 <= m.get("cb", -1) or 150 <= m["pth"]):
            near["page_vector"].append((src, abs(m.get("cb", 0) - TH["VEC_BYTES"]) / TH["VEC_BYTES"], path, f"page={i+1} chars={m['c']} paths={m['pth']} stream={m.get('cb')} class={c}", i + 1))
        if m["c"] < TH["MIN_CHARS"] and m["cov"] < TH["IMG_COV"] and 3 <= m.get("imk", 0) < 30:
            near["page_imgmask"].append((src, abs(m["imk"] - TH["IMK_MIN"]), path, f"page={i+1} chars={m['c']} imgmask={m['imk']} cov={m['cov']} class={c}", i + 1))
        if (m["han"] >= TH["HAN_MIN"] and 0.15 <= m["hcm"] / m["han"] <= 0.5
                and m["han"] / (m["hg"] + m["han"] + m["lat"] + m["kana"]) >= TH["HAN_SHARE"]):
            near["page_han_common"].append((src, abs(m["hcm"] / m["han"] - TH["HAN_COMMON"]), path, f"page={i+1} chars={m['c']} han={m['han']} common={m['hcm']} hangul={m['hg']} class={c}", i + 1))
        if m.get("lwn", 0) >= TH["SHIFT_MIN_WORDS"] and m["lat"] / max(m["c"], 1) >= 0.5 and m["lws"] / m["lwn"] < TH["SHIFT_STOP"] and m["hg"] / m["c"] < 0.05:
            up, vw = m["upc"] / m["lat"], m["vow"] / m["lat"]
            near["page_shift"].append((src, min(abs(up - TH["SHIFT_UPPER"]), abs(vw - TH["SHIFT_VOWEL"])), path, f"page={i+1} latin_words={m['lwn']} stop={m['lws']/m['lwn']:.3f} upper={up:.2f} vowel={vw:.2f} class={c}", i + 1))
        if c == "O" or (m["c"] >= TH["MIN_CHARS"] and m["cov"] >= 80 and c == "T"):
            near["page_ocr_layer"].append((src, 0 if c == "O" else 1, path, f"page={i+1} chars={m['c']} cov={m['cov']} vis={m['vis']} inv={m['inv']} bur={m['bur']} class={c}", i + 1))
    files.append(rec)

dup = {s: ps for s, ps in sha_groups.items() if len(ps) > 1}
for rec in files:
    s = rec.get("sha256")
    rec["dup_group_size"] = len(dup[s]) if s in dup else 1
    rec["dup_first"] = (sorted(dup[s])[0] == rec["path"]) if s in dup else True

with open(f"{W}/census_files.jsonl", "w") as f:
    for rec in files:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

# 집계
def agg(sel):
    a = dict(files=0, bytes=0, pages=0, verdict=collections.Counter(), verdict_pages=collections.Counter(),
             page_class=collections.Counter(), chars=0, chars_T=0, mixed_bins=collections.Counter(), mixed_excl_pages=0,
             broken_status=collections.Counter(), producers_bad=collections.Counter(), dup_extra=0, dup_extra_pages=0,
             space_sub_files=0, fffd_files=0, pua_files=0, ctl_files=0)
    for r in sel:
        a["files"] += 1; a["bytes"] += r["size"]
        a["verdict"][r["verdict"]] += 1
        p = r.get("pages") or 0
        a["pages"] += p; a["verdict_pages"][r["verdict"]] += p
        if not r.get("dup_first", True):
            a["dup_extra"] += 1; a["dup_extra_pages"] += p
        if r["verdict"] == "broken":
            a["broken_status"][r.get("status")] += 1; continue
        a["page_class"].update(r["page_counts"]); a["chars"] += r["chars"]; a["chars_T"] += r["chars_T"]
        if r["verdict"] in ("scan_only", "garbled"):
            a["producers_bad"][(r["verdict"], (r["producer"] or r["creator"] or "?")[:30])] += 1
        if r["verdict"] == "mixed":
            sh = len(r["pages_excluded"]) / r["pages"]
            b = "≤2쪽" if len(r["pages_excluded"]) <= 2 else ("<10%" if sh < 0.1 else ("<50%" if sh < 0.5 else "≥50%"))
            a["mixed_bins"][b] += 1; a["mixed_excl_pages"] += len(r["pages_excluded"])
        a["space_sub_files"] += r["space_sub_u0001_3"] > 0.05 * max(r["chars"], 1)
        a["fffd_files"] += r["fffd"] > 0; a["pua_files"] += r["pua"] > 0; a["ctl_files"] += r["ctl"] > 0
    for k in ("verdict", "verdict_pages", "page_class", "mixed_bins", "broken_status"):
        a[k] = dict(a[k])
    a["producers_bad"] = [f"{v}|{p}|{n}" for (v, p), n in a["producers_bad"].most_common(12)]
    return a

S = {}
for src in ["kci", "doaj", "police_manual", "police_textbook", "police_investigation_textbook"]:
    sel = [r for r in files if r["source"] == src]
    S[src] = {"all": agg(sel), "in_scope": agg([r for r in sel if r["in_scope"]])}
S["_thresholds"] = TH
json.dump(S, open(f"{W}/summary.json", "w"), ensure_ascii=False, indent=1, default=str)

# 문턱 근처: 원천별 가까운 순 최대 8
with open(f"{W}/near_threshold.tsv", "w") as f:
    f.write("kind\tsource\tpath\tdetail\n")
    for kind, L in near.items():
        by = collections.defaultdict(list)
        for x in L:
            by[x[0]].append(x)
        for src, xs in sorted(by.items()):
            xs.sort(key=lambda x: (x[1], x[2]))
            seen = set(); k = 0
            for x in xs:
                if x[2] in seen:
                    continue
                seen.add(x[2]); k += 1
                f.write(f"{kind}\t{src}\t{x[2]}\t{x[3]}\n")
                if k >= 8:
                    break
print(json.dumps({s: {k: S[s]["all"][k] for k in ("files", "pages", "verdict")} for s in S if not s.startswith("_")}, ensure_ascii=False))
