"""같은 입력을 가른 산출물(3차 / 2차 / 사전 v4)의 입력 쪽 measure 가 서로 같은지, 3차 네 산출물의 공통 칸 형식이 같은지 본다. 제품 코드 import 없음."""
import json, sys
B = "/DATA/police-model/"
O = B + "output/pdf2md/"
S = B + "work/pdf2md-pilot/2026-10-26/stale2/"
new = {"kci": O + "kci-md/b5563d4d8e9f", "manual": O + "police-manual-md/17de917da686", "textbook": O + "police-textbook-md/41428ae2ade8", "invest": O + "police-investigation-textbook-md/22b592fd6f36"}
r2 = {"kci": S + "kci-735a97a19b91", "manual": S + "manual-96263a797f99", "textbook": S + "textbook-6ce2e82f681a", "invest": S + "invest-5b5073df1a66"}
v4 = {"kci": O + "kci-md/b64cd921de6a", "manual": O + "police-manual-md/2df2071a39df", "textbook": O + "police-textbook-md/67382b0e6181", "invest": O + "police-investigation-textbook-md/001b9f58b027"}
def M(d): return json.load(open(d + "/measures.json"))
res = {}
for tag, other in (("대 2차", r2), ("대 사전 v4", v4)):
    for k in new:
        a, b = M(new[k]), M(other[k])
        la, lb = a["pdf2md.ledger"], b["pdf2md.ledger"]
        row = {f: (la[f], lb[f], la[f] == lb[f]) for f in ("rows_in", "files_selected", "files_converted", "pages_total", "pages_kept", "files_pages_unknown")}
        row["bytes_sampled"] = (a["pdf2md.sample"]["bytes_sampled"], b["pdf2md.sample"]["bytes_sampled"])
        row["page_classes_같음"] = a["pdf2md.page_classes"] == b["pdf2md.page_classes"]
        row["file_classes_같음"] = a["pdf2md.file_classes"] == b["pdf2md.file_classes"]
        res[f"{k} {tag}"] = row
        print(k, tag, json.dumps(row, ensure_ascii=False))
keys = [set(M(d)) for d in new.values()]
print("3차 네 산출물 measure 키 집합 동일:", all(x == keys[0] for x in keys), len(keys[0]))
json.dump(res, open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
