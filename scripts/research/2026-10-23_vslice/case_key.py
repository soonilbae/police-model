"""case_key 연결 성분 모의: 원심판결(법원+사건번호) + 연관판결(「법원,사건번호,N심」 사슬)로 판례 문서를 잇는다."""
import sys, json, glob, io, re
from collections import Counter, defaultdict
import zstandard
out = sys.argv[1]
CN = re.compile(r"\d{2,4}[가-힣]{1,5}\d{1,7}")
def cn(s): return s.replace(" ", "")
def court(c): return (c or "").replace(" ", "").replace("고법", "고등법원").replace("지법", "지방법원")
docs = []
for f in sorted(glob.glob("/DATA/police-model/output/ingest/precedent-text/*/documents/shard_*.jsonl.zst")):
    with open(f, "rb") as fh:
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
            o = json.loads(l); t = o["text"]; s = o["metadata"]["src"]
            rel = re.search(r"### 연관판결\n\n(.*?)(?:\n### |\n## |\Z)", t, re.S)
            org = re.search(r"### 원심판결\n\n(.*?)(?:\n### |\n## |\Z)", t, re.S)
            refs = []
            if rel:
                for part in rel.group(1).strip().split("-"):
                    p = [x.strip() for x in part.split(",")]
                    if len(p) >= 2: refs.append(("rel", court(p[0]), cn(p[1])))
            if org:
                o2 = org.group(1)
                for m in CN.finditer(o2.replace(" ", "")):
                    refs.append(("orig", court(o2[:40]), m.group(0)))
            docs.append((o["id"], court(s["법원명"]), [cn(x) for x in CN.findall((s["사건번호"] or "").replace(" ", ""))], refs, s["데이터출처명"], s["선고일자"] is None))
idx = defaultdict(list)
for i, (did, c, cases, _, _, _) in enumerate(docs):
    for x in cases: idx[x].append(i)
par = list(range(len(docs)))
def find(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
def uni(a, b):
    a, b = find(a), find(b)
    if a != b: par[a] = b
st = Counter()
for i, (did, c, cases, refs, _, _) in enumerate(docs):
    linked = False
    for kind, rc, rn in refs:
        for j in idx.get(rn, []):
            if j == i: continue
            # 법원 일치(원심의 법원 문자열 안에 대상 법원명이 들어 있음) — 연관판결은 법원 필드가 정확
            if kind == "rel" and docs[j][1] != rc: st["rel_court_mismatch"] += 1; continue
            if kind == "orig" and docs[j][1] not in rc: st["orig_court_mismatch"] += 1; continue
            uni(i, j); linked = True; st[kind + "_link"] += 1
    st["docs_linked"] += linked
    st["docs_with_rel"] += any(k == "rel" for k, _, _ in refs)
comp = Counter(find(i) for i in range(len(docs)))
sizes = Counter(comp.values())
R = {"stats": dict(st), "components": len(comp), "component_size_hist": dict(sorted(sizes.items())),
     "docs_in_multi": sum(v for v in comp.values() if v > 1),
     "source_name": dict(Counter(d[4] for d in docs).most_common()),
     "date_null_by_source": dict(Counter(d[4] for d in docs if d[5]).most_common())}
json.dump(R, open(out + "/case_key.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(R, ensure_ascii=False, indent=1))
