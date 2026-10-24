import json, sys, re, collections, os
dp = sys.argv[1]; sc = sys.argv[2]
recs = [json.loads(l) for l in open(os.path.join(dp, "precedents_dedup.jsonl"), encoding="utf-8")]
print("dedup n", len(recs))
caseno = re.compile(r"(\d{2,4}\s?[가-힣]{1,3}\d{1,7})")
allno = collections.Counter(re.sub(r"\s", "", r["사건번호"]) for r in recs)
cited = 0; resolved = 0; edges = 0; with_ref = 0
yr = collections.Counter(); crim_q = collections.Counter(); jhap = 0
lawnames = set(l.split("\t")[2].replace(" ", "") for l in open(os.path.join(sc, "law_keys.tsv"), encoding="utf-8"))
art_tot = 0; art_res = 0
artre = re.compile(r"(?:구\s*)?([가-힣ㆍ·\s]{2,40}?(?:법|령|규칙|법률))(?:\([^)]*\))?\s*제(\d+)조(?:의(\d+))?")
src_date = collections.Counter()
for r in recs:
    if r["데이터출처명"] != "대법원": src_date[(r["데이터출처명"], r["선고일자"][:2])] += 1
    refs = r.get("참조판례") or ""
    if refs:
        with_ref += 1
        for m in caseno.finditer(refs):
            edges += 1
            if re.sub(r"\s", "", m.group(1)) in allno: resolved += 1
    t = r.get("사건종류명"); y = r["선고일자"][:4]
    if t == "형사" and r.get("판시사항") and r.get("판결요지"):
        crim_q[y if y >= "2020" else "<2020"] += 1
        for m in artre.finditer(r.get("참조조문") or ""):
            art_tot += 1
            nm = m.group(1).strip().split(" ")[-1] if False else re.sub(r"\s", "", m.group(1))
            if nm in lawnames: art_res += 1
    if "전원합의체" in (r.get("판결유형") or ""): jhap += 1
print("참조판례 present", with_ref, "case-number mentions", edges, "resolvable in corpus", resolved)
print("형사 with 판시사항&판결요지 by year", sorted(crim_q.items()))
print("전원합의체", jhap)
print("형사 참조조문 article refs", art_tot, "law name matched to current statute list", art_res)
print("non-대법원 source date prefix", src_date.most_common(8))
# 판시사항 numbering [1][2] counts for QA pair estimation
nq = 0; nrec = 0
for r in recs:
    if r.get("판시사항") and r.get("판결요지"):
        nrec += 1; k = len(re.findall(r"^\[\d+\]", r["판시사항"], re.M)); nq += max(k, 1)
print("records with 판시+요지", nrec, "est. sub-issue pairs", nq)
# 형사 사건명 → 죄명 classes count
cls = collections.Counter()
for r in recs:
    if r.get("사건종류명") == "형사":
        for p in re.split(r"[·ㆍ,]", r["사건명"]): cls[p.strip()] += 1
print("distinct 죄명 tokens in 형사 사건명", len(cls), "with>=50", sum(1 for v in cls.values() if v >= 50))
# police relevant keyword hits
kw = ["경찰관", "현행범", "불심검문", "임의동행", "긴급체포", "압수수색", "음주측정", "위법수집증거"]
kc = collections.Counter()
for r in recs:
    b = (r.get("판시사항") or "") + (r.get("판결요지") or "")
    for k in kw:
        if k in b: kc[k] += 1
print("police keyword hits in 판시/요지", kc)
