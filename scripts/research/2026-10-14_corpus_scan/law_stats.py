import json, sys, os, re, collections
base = sys.argv[1]; out = sys.argv[2]
kind = collections.Counter(); dept = collections.Counter(); ch = collections.Counter(); n = 0
nart = 0; nart_jo = 0; empty_art = 0; deleted = 0; years = collections.Counter(); amend = collections.Counter()
nolaw_articles = 0; tbl_empty = 0; tbl_n = 0; sizes = []
police = []; tagcnt = collections.Counter(); eff_future = 0
keys = open(os.path.join(out, "law_keys.tsv"), "w")
crimlaws = ["형법", "형사소송법", "경찰관 직무집행법", "도로교통법", "경찰공무원법", "국가경찰과 자치경찰의 조직 및 운영에 관한 법률", "성폭력범죄의 처벌 등에 관한 특례법", "특정범죄 가중처벌 등에 관한 법률", "폭력행위 등 처벌에 관한 법률", "마약류 관리에 관한 법률", "경범죄 처벌법", "가정폭력범죄의 처벌 등에 관한 특례법", "아동ㆍ청소년의 성보호에 관한 법률", "스토킹범죄의 처벌 등에 관한 법률", "집회 및 시위에 관한 법률", "총포ㆍ도검ㆍ화약류 등의 안전관리에 관한 법률"]
found = {}
for line in open(os.path.join(base, "laws.jsonl"), encoding="utf-8"):
    r = json.loads(line); n += 1
    kind[r["법종구분"]] += 1; dept[r["소관부처"]] += 1; amend[r["제개정구분"]] += 1
    years[(r["시행일자"] or "?")[:4]] += 1
    if (r["시행일자"] or "0") > "20261014": eff_future += 1
    a = sum(len(x["text"] or "") for x in r["조문"]); b = sum(len(x["text"] or "") for x in r["부칙"]); t = sum(len(x["text"] or "") for x in r["별표"])
    ch["조문"] += a; ch["부칙"] += b; ch["별표"] += t
    sizes.append(a)
    nart += len(r["조문"])
    for x in r["조문"]:
        if x["조문여부"] == "조문":
            nart_jo += 1
            if not (x["text"] or "").strip(): empty_art += 1
            elif re.match(r"^제\d+조(의\d+)?\s*삭제", x["text"]): deleted += 1
        tagcnt["<개정"] += (x["text"] or "").count("<개정")
    if not any(x["조문여부"] == "조문" for x in r["조문"]): nolaw_articles += 1
    for x in r["별표"]:
        tbl_n += 1; tbl_empty += not (x["text"] or "").strip()
    if r["소관부처"] == "경찰청": police.append(r["법령명"])
    if r["법령명"] in crimlaws: found[r["법령명"]] = (r["법종구분"], len(r["조문"]), a, r["시행일자"])
    keys.write("\t".join([r["법령ID"], r["법령일련번호"], r["법령명"], r["법종구분"] or "", r["시행일자"] or "", r["공포일자"] or "", str(a)]) + "\n")
keys.close()
sizes.sort()
print("laws", n, "kind", kind.most_common())
print("chars", dict(ch), "total", sum(ch.values()))
print("articles(all units)", nart, "조문 units", nart_jo, "empty", empty_art, "deleted(삭제)", deleted, "laws w/o 조문", nolaw_articles)
print("별표 units", tbl_n, "empty 별표 text", tbl_empty)
print("median 조문 chars", sizes[n // 2], "p90", sizes[int(n * .9)], "max", sizes[-1])
print("dept top", dept.most_common(15))
print("경찰청 소관", len(police), police)
print("제개정", amend.most_common())
print("시행 year top", sorted(years.items())[-12:], "min", sorted(years)[:3], "future-effective", eff_future)
print("key laws", found)
print("tags", tagcnt)
