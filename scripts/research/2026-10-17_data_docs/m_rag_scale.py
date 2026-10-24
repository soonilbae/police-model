"""RAG(한국어말뭉치) 규모를 설명서 선언(20억 어절·3,702,452건·출처 27곳)과 대조. 인자: <RAG 디렉터리> <out.json>"""
import json, sys, glob, os
from collections import Counter
d, out = sys.argv[1], sys.argv[2]
inst, inst_docs = Counter(), Counter()
docs = chunks = eojeol = qa = counts_sum = 0
for f in sorted(glob.glob(os.path.join(d, "*.json"))):
    data = json.load(open(f, encoding="utf-8-sig"))
    if isinstance(data, dict):
        data = next(v for v in data.values() if isinstance(v, list))
    for doc in data:
        docs += 1
        inst_docs[doc.get("data_institution")] += 1
        try: counts_sum += int(doc.get("data_counts") or 0)
        except Exception: pass
        for c in doc.get("contents", []):
            chunks += 1
            n = len((c.get("text") or "").split())
            eojeol += n; inst[doc.get("data_institution")] += n
            qa += len(c.get("QA") or [])
json.dump({"docs": docs, "chunks": chunks, "qa": qa, "eojeol": eojeol, "data_counts_sum": counts_sum,
           "institution_docs": inst_docs.most_common(), "institution_eojeol": inst.most_common()},
          open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(docs, chunks, qa, eojeol, counts_sum, len(inst_docs))
