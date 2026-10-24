import json, sys, re, collections, hashlib, os
base = sys.argv[1]  # data_prec dir
out = sys.argv[2]   # scratch dir
F = ["사건명","사건번호","선고일자","선고","법원명","법원종류코드","사건종류명","사건종류코드","판결유형","판시사항","판결요지","참조조문","참조판례","판례내용"]
nonempty = collections.Counter(); chars = collections.Counter()
src = collections.Counter(); typ = collections.Counter(); court = collections.Counter(); ccode=collections.Counter()
year = collections.Counter(); jtype = collections.Counter(); src_typ = collections.Counter()
lenb = collections.Counter(); html = collections.Counter(); n = 0
keycnt = collections.Counter(); hashes = collections.Counter()
tagre = re.compile(r"<[a-zA-Z/][^>]{0,40}>")
anyhtml = re.compile(r"</?(span|div|p|br|img|font|table|td|tr|b|u|sup|sub)\b", re.I)
ent = re.compile(r"&(amp|lt|gt|nbsp|quot|#\d+);")
crim_len = 0; crim_n = 0; hasyoji_crim = 0
short = 0; trunc = 0
keys = open(os.path.join(out, "dp_keys.tsv"), "w")
types_by_court = collections.Counter()
for line in open(os.path.join(base, "precedents.jsonl"), encoding="utf-8"):
    r = json.loads(line); n += 1
    for k in F:
        v = r.get(k) or ""
        if v: nonempty[k] += 1
        chars[k] += len(v)
    s = r.get("데이터출처명"); src[s] += 1
    t = r.get("사건종류명"); typ[t] += 1; src_typ[(s, t)] += 1
    c = r.get("법원종류코드") or "-"; ccode[c] += 1
    cn = r.get("법원명") or ""; court[cn] += 1
    lvl = "대법원" if cn == "대법원" else ("헌재" if "헌법" in cn else ("하급심" if cn else "미상"))
    types_by_court[(lvl, t)] += 1
    d = r.get("선고일자") or ""; y = d[:4] if len(d) >= 4 else "?"
    if y.isdigit():
        yi = int(y)
        if yi > 4200: yi -= 2333
        y = str(yi // 10 * 10) + "s" if yi < 2000 else str(yi)
    year[y] += 1
    jtype[r.get("판결유형")] += 1
    body = r.get("판례내용") or ""
    L = len(body)
    b = "0" if L == 0 else "<500" if L < 500 else "<2k" if L < 2000 else "<10k" if L < 10000 else "<50k" if L < 50000 else ">=50k"
    lenb[b] += 1
    alltext = " ".join((r.get(k) or "") for k in ("판시사항","판결요지","판례내용"))
    if anyhtml.search(alltext): html["html_tag"] += 1
    if ent.search(alltext): html["entity"] += 1
    if "<img" in alltext or "?</img>" in alltext: html["img"] += 1
    if t == "형사":
        crim_n += 1; crim_len += L
        if r.get("판결요지"): hasyoji_crim += 1
    key = (r.get("법원명") or "", re.sub(r"\s", "", r.get("사건번호") or ""), d)
    keycnt[key] += 1
    h = hashlib.md5(body.encode()).hexdigest() if L > 200 else None
    if h: hashes[h] += 1
    keys.write("\t".join([r["판례일련번호"], s or "", key[0], key[1], d, t or "", str(L), str(len(r.get("판시사항") or "")), str(len(r.get("참조조문") or ""))]) + "\n")
keys.close()
print("records", n)
print("nonempty", dict(nonempty))
print("chars", dict(chars), "total", sum(chars.values()))
print("src", src.most_common())
print("type", typ.most_common())
print("src_type", sorted(src_typ.items(), key=lambda x: -x[1])[:30])
print("court_code", ccode.most_common())
print("court top", court.most_common(25), "distinct", len(court))
print("level x type", sorted(types_by_court.items(), key=lambda x: -x[1]))
print("year", sorted(year.items()))
print("판결유형", jtype.most_common(15))
print("body len", lenb)
print("html", html)
print("crim n", crim_n, "crim body chars", crim_len, "crim with 판결요지", hasyoji_crim)
print("dup keys (court,caseno,date)", sum(1 for v in keycnt.values() if v > 1), "extra", sum(v-1 for v in keycnt.values() if v > 1))
print("dup body hashes", sum(1 for v in hashes.values() if v > 1), "extra", sum(v-1 for v in hashes.values() if v > 1))
