"""참조조문 해소(괄호 제거판)·원심 연결(법원 일치)·표본 원문."""
import sys, pickle, re, json, random
from collections import Counter, defaultdict
out = sys.argv[1]
rows = pickle.load(open(out + "/rows.pkl", "rb"))
law, prec, adm = rows["law"], rows["precedent"], rows["admrul"]
R = {}
mains = [r for r in law if r["k"] == "law_main"]
art_by_law = {}
for r in mains:
    s = {a[0] for a in r["arts"]}
    art_by_law[r["name"].replace(" ", "")] = s
    if r.get("abbr"): art_by_law.setdefault(r["abbr"].replace(" ", ""), s)

def strip_paren(s):
    prev = None
    while prev != s:
        prev = s; s = re.sub(r"\([^()]*\)", "", s)
    return s
ART = re.compile(r"제\s?(\d+)\s?조(?:\s?의\s?(\d+))?")
def parse_ref(ref):
    out = []
    ref = strip_paren(ref)
    for seg in re.split(r"/|\n|\[\d+\]", ref):
        cur = None; pos = 0
        for m in ART.finditer(seg):
            pre = seg[pos:m.start()]
            pos = m.end()
            # 앞 조각에서 법령명 후보: 쉼표·가나다 표지 뒤의 마지막 덩어리
            piece = re.split(r"[,，]", pre)[-1]
            piece = re.sub(r"(?:^|\s)[가-하](?:\.[가-하])*\.\s*", " ", piece)
            piece = re.sub(r"제\s?\d+\s?(항|호|목)", "", piece).strip()
            if re.search(r"[가-힣]{2,}", piece):
                old = bool(re.match(r"^구\s", piece) or piece.startswith("구 "))
                name = re.sub(r"^구\s*", "", piece).strip("「」 ").replace(" ", "")
                cur = (name, old)
            if cur is None:
                out.append((None, None, False)); continue
            art = f"제{m.group(1)}조" + (f"의{m.group(2)}" if m.group(2) else "")
            out.append((cur[0], art, cur[1]))
    return out
tot = Counter(); docs_ok = 0; per_doc_n = []
year_ok = Counter(); year_n = Counter()
miss_names = Counter()
for r in prec:
    if not r["ref"]: continue
    refs = parse_ref(r["ref"])
    per_doc_n.append(len(refs))
    ok = False
    d = str(r["date"] or "")
    dec = d[:3] + "0s" if len(d) >= 4 and d[:2] in ("19", "20") else "없음"
    for name, art, old in refs:
        tot["refs"] += 1
        if name is None: tot["no_name"] += 1; continue
        if old: tot["old"] += 1
        if name in art_by_law:
            tot["law_found"] += 1
            if art in art_by_law[name]:
                tot["art_found"] += 1
                if not old: tot["art_found_not_old"] += 1; ok = True
        else:
            miss_names[name] += 1
    docs_ok += ok
    year_n[dec] += 1; year_ok[dec] += ok
R["ref_resolve"] = dict(tot); R["ref_docs_ok"] = docs_ok
R["ref_docs_with_ref"] = len(per_doc_n)
R["ref_per_doc_mean"] = round(sum(per_doc_n) / len(per_doc_n), 2)
R["ref_ok_by_decade"] = {k: f"{year_ok[k]}/{year_n[k]}" for k in sorted(year_n)}
R["ref_missing_law_top"] = miss_names.most_common(25)
# 원심 연결 (법원 일치)
def court_norm(c):
    c = (c or "").replace(" ", "")
    c = c.replace("고법", "고등법원").replace("지법", "지방법원")
    return c
CN = re.compile(r"(\d{2,4})\s?([가-힣]{1,5})\s?(\d{1,7})")
idx = defaultdict(list)
for r in prec:
    for m in CN.finditer(r["case"] or ""):
        idx[m.group(0).replace(" ", "")].append(r)
link = Counter(); ex = []
comp = defaultdict(set)
for r in prec:
    o = r["orig"]
    if not o: continue
    for m in CN.finditer(o):
        cn = m.group(0).replace(" ", "")
        if cn not in idx: continue
        cands = idx[cn]
        pre = court_norm(o[:m.start()])
        good = [c for c in cands if court_norm(c["court"]) and court_norm(c["court"]) in pre]
        link["num_hit"] += 1
        if good:
            link["court_match"] += 1
            if len(ex) < 6: ex.append((r["case"], r["court"], o[:70], good[0]["case"], good[0]["court"]))
        else:
            link["court_mismatch"] += 1
        break
R["orig_link_court"] = dict(link); R["orig_link_ex"] = ex
# 사건번호 반복 묶음이 같은 법원인지
cases = defaultdict(list)
for r in prec: cases[r["case"]].append(r)
rep = Counter()
for k, v in cases.items():
    if len(v) > 1:
        rep["same_court" if len({court_norm(x["court"]) for x in v}) == 1 else "diff_court"] += 1
R["case_repeat_court"] = dict(rep)
# 표본
rnd = random.Random(11)
R["sample_prec_empty_body"] = [(r["id"], r["len"]) for r in prec if r["ex"] == "empty_body"][:5]
R["sample_law_main_noart"] = [(r["id"], r["name"], r["len"]) for r in mains if not r["arts"]][:8]
am = [r for r in adm if r["k"] == "admrul_main"]
R["sample_adm_Y_noart"] = [(r["id"], r["name"], r["len"]) for r in am if r["fmt"] == "Y" and not r["arts"]][:6]
R["sample_law_arts"] = [(r["name"], rnd.sample(r["arts"], min(3, len(r["arts"])))) for r in rnd.sample([m for m in mains if m["arts"]], 5)]
json.dump(R, open(out + "/cross2.json", "w"), ensure_ascii=False, indent=1, default=str)
for k, v in R.items(): print(k, json.dumps(v, ensure_ascii=False, default=str)[:900])
