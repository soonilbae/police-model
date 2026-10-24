"""세로 한 줄 기준선 — 교차 분석(rows.pkl): 홀드아웃 키·원심 연결·참조조문 해소·dup 묶음의 단위 걸침."""
import sys, pickle, re, json, random
from collections import Counter, defaultdict
out = sys.argv[1]
rows = pickle.load(open(out + "/rows.pkl", "rb"))
R = {}
law, prec, adm = rows["law"], rows["precedent"], rows["admrul"]

# ---- 법령
mains = [r for r in law if r["k"] == "law_main"]
R["law_main_n"] = len(mains)
R["law_lawid_unique"] = len({r["lawid"] for r in mains})
R["law_key_unique"] = len({r["key"] for r in mains})
keys = {r["key"] for r in mains}
other = [r for r in law if r["k"] != "law_main"]
R["law_nonmain_key_unmatched"] = sum(1 for r in other if r.get("key") not in keys)
R["law_kind"] = Counter(r["kind"] for r in mains).most_common()
R["law_dept_top"] = Counter(r["dept"] for r in mains).most_common(15)
names = Counter(r["name"] for r in mains)
R["law_name_dup"] = [(n, c) for n, c in names.items() if c > 1][:10]
R["law_name_dup_n"] = sum(1 for c in names.values() if c > 1)
# dup group spanning units
def span(rs, unit):
    g = defaultdict(set)
    for r in rs:
        if r["dg"]: g[r["dg"]].add(unit(r))
    return len(g), sum(1 for v in g.values() if len(v) > 1)
R["law_dupgroup_total_and_cross_unit"] = span(law, lambda r: r.get("key"))
# 조문 번호 사전
art_by_law = {}
for r in mains:
    s = {a[0] for a in r["arts"]}
    art_by_law[r["name"]] = s
    if r.get("abbr"): art_by_law.setdefault(r["abbr"], s)

# ---- 판례
R["prec_n"] = len(prec)
cases = Counter(r["case"] for r in prec)
R["prec_case_unique"] = len(cases)
R["prec_case_repeated_groups"] = sum(1 for c in cases.values() if c > 1)
R["prec_case_repeated_docs"] = sum(c for c in cases.values() if c > 1)
R["prec_case_repeat_examples"] = [(k, c) for k, c in cases.most_common(8)]
R["prec_case_multi"] = sum(1 for r in prec if r["case"] and ("," in r["case"] or " " in r["case"].strip()))
R["prec_case_multi_ex"] = [r["case"] for r in prec if r["case"] and "," in r["case"]][:5]
CN = re.compile(r"(\d{2,4})\s?([가-힣]{1,5})\s?(\d{1,7})")
shapes = Counter()
for r in prec:
    c = r["case"] or ""
    m = CN.fullmatch(c.strip())
    shapes["single_ok" if m else "other"] += 1
R["prec_case_shape"] = dict(shapes)
R["prec_case_other_ex"] = [r["case"] for r in prec if not CN.fullmatch((r["case"] or "").strip())][:10]
caseset = set()
for r in prec:
    for m in CN.finditer(r["case"] or ""):
        caseset.add(m.group(0).replace(" ", ""))
link = Counter(); link_ex = []
for r in prec:
    o = r["orig"]
    if not o:
        link["no_orig_section"] += 1; continue
    found = [m.group(0).replace(" ", "") for m in CN.finditer(o)]
    if not found:
        link["orig_no_caseno"] += 1; continue
    hit = [f for f in found if f in caseset]
    if hit:
        link["orig_linked"] += 1
        if len(link_ex) < 5: link_ex.append((r["case"], r["court"], o[:80], hit[0]))
    else:
        link["orig_not_in_corpus"] += 1
R["prec_orig_link"] = dict(link); R["prec_orig_link_ex"] = link_ex
R["prec_court_top"] = Counter(r["court"] for r in prec).most_common(10)
R["prec_ctype"] = Counter(r["ctype"] for r in prec).most_common(10)
R["prec_ptype"] = Counter(r["ptype"] for r in prec).most_common(10)
yrs = Counter()
for r in prec:
    d = str(r["date"] or "")
    yrs[(d[:3] + "0s") if len(d) >= 4 else "없음"] += 1
R["prec_decade"] = sorted(yrs.items())
R["prec_dupgroup_total_and_cross_unit"] = span(prec, lambda r: r["case"])
R["prec_pansi_yoji"] = Counter((r["has_pansi"], r["has_yoji"]) for r in prec).most_common()
R["prec_court_x_pansi"] = Counter((r["court"] == "대법원", r["has_pansi"]) for r in prec).most_common()

# 참조조문 해소
LAWNAME = re.compile(r"((?:구\s*)?[가-힣A-Za-z0-9ㆍ·「」\s]+?(?:법률|법|령|규칙|규정|조례))\s*(?=제\s?\d)")
ART = re.compile(r"제\s?(\d+)\s?조(?:\s?의\s?(\d+))?")
tot = Counter(); ex_ok = []; ex_bad = []
per_doc_ok = 0
for r in prec:
    ref = r["ref"]
    if not ref: continue
    doc_ok = False
    for seg in re.split(r"[/\n]|\[\d+\]", ref):
        cur = None
        pos = 0
        for m in ART.finditer(seg):
            pre = seg[pos:m.start()]
            nm = LAWNAME.search(pre + " 제1")
            if nm and nm.group(1).strip():
                cur = nm.group(1).strip()
            pos = m.end()
            if not cur:
                tot["no_lawname"] += 1; continue
            old = cur.startswith("구")
            name = re.sub(r"^구\s*", "", cur).strip("「」 ")
            art = f"제{m.group(1)}조" + (f"의{m.group(2)}" if m.group(2) else "")
            tot["refs"] += 1
            if old: tot["old_law"] += 1
            if name in art_by_law:
                tot["law_found"] += 1
                if art in art_by_law[name]:
                    tot["article_found"] += 1
                    if not old:
                        tot["article_found_current"] += 1; doc_ok = True
                    if len(ex_ok) < 5: ex_ok.append((ref[:60], name, art))
            else:
                if len(ex_bad) < 8: ex_bad.append((ref[:60], name))
    per_doc_ok += doc_ok
R["prec_ref_resolve"] = dict(tot); R["prec_ref_docs_with_current_resolved"] = per_doc_ok
R["prec_ref_ok_ex"] = ex_ok; R["prec_ref_bad_ex"] = ex_bad
R["prec_ref_samples"] = [r["ref"][:120] for r in random.Random(7).sample([r for r in prec if r["ref"]], 8)]
R["prec_ju_samples"] = [(r["pol"], r["ju"][:100]) for r in random.Random(3).sample([r for r in prec if r["ju"]], 8)]
R["prec_ju_unclassified_ex"] = [r["ju"][:120] for r in prec if r["pol"] == []][:8]

# ---- 행정규칙
am = [r for r in adm if r["k"] == "admrul_main"]
R["adm_main_n"] = len(am)
R["adm_rid_unique"] = len({r["rid"] for r in am})
R["adm_ser_unique"] = len({r["ser"] for r in am})
R["adm_cur"] = Counter(r["cur"] for r in am).most_common()
R["adm_fmt_x_art"] = Counter((r["fmt"], bool(r["arts"])) for r in am).most_common()
R["adm_kind"] = Counter(r["kind"] for r in am).most_common(12)
R["adm_dept_top"] = Counter(r["dept"] for r in am).most_common(15)
R["adm_police"] = sum(1 for r in am if r["dept"] and "경찰" in r["dept"])
R["law_police"] = sum(1 for r in mains if r["dept"] and "경찰" in r["dept"])
sers = {r["ser"] for r in am}
R["adm_nonmain_ser_unmatched"] = sum(1 for r in adm if r["k"] != "admrul_main" and r.get("key") not in sers)
R["adm_dupgroup_total_and_cross_unit"] = span(adm, lambda r: r.get("ser") or r.get("key"))
# 같은 이름 다른 ID
nm = defaultdict(set)
for r in am: nm[r["name"]].add(r["rid"])
R["adm_name_multi_id"] = sum(1 for v in nm.values() if len(v) > 1)
# 교차 원천 정규화 해시
hs = defaultdict(set)
for s, rs in rows.items():
    for r in rs: hs[r["h"]].add(s)
R["cross_source_same_hash"] = sum(1 for v in hs.values() if len(v) > 1)
json.dump(R, open(out + "/cross.json", "w"), ensure_ascii=False, indent=1, default=str)
for k, v in R.items(): print(k, json.dumps(v, ensure_ascii=False, default=str)[:700])
