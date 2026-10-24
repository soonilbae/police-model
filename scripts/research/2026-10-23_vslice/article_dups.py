"""조문 단위 중복: 조문 본문(공백 정규화, 숫자 유지) 해시가 여러 법령에 걸치는가 + 제목 빈도 + 「삭제」 꼴."""
import sys, json, glob, io, re, hashlib
from collections import Counter, defaultdict
import zstandard
out = sys.argv[1]
ART = re.compile(r"^## (제\d+조(?:의\d+)?)\s?(?:\(([^)\n]*)\))?(.*)$")
R = {}
for src in ("law", "admrul"):
    bh = defaultdict(set); titles = Counter(); n = 0; dele = Counter()
    for f in sorted(glob.glob(f"/DATA/police-model/output/ingest/{src}-text/*/documents/shard_*.jsonl.zst")):
        with open(f, "rb") as fh:
            for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
                o = json.loads(l)
                if not o["metadata"]["doc_kind"].endswith("_main"): continue
                cur = None; body = []
                def flush():
                    global n
                    if cur:
                        b = re.sub(r"\s+", " ", "\n".join(body)).strip()
                        if cur[2] and "삭제" in cur[2]: dele["title_tail_삭제"] += 1
                        if re.fullmatch(r"삭제\s*(<[^>]*>)?", b): dele["body_삭제"] += 1
                        if len(b) >= 40:
                            bh[hashlib.sha1(b.encode()).hexdigest()].add(o["id"])
                        titles[cur[1]] += 1
                for ln in o["text"].split("\n"):
                    m = ART.match(ln)
                    if m:
                        flush(); cur = (m.group(1), m.group(2), m.group(3).strip()); body = []
                    elif ln.startswith("#"):
                        flush(); cur = None; body = []
                    elif cur: body.append(ln)
                flush()
    multi = {k: v for k, v in bh.items() if len(v) > 1}
    R[src] = {"articles_ge40": sum(1 for _ in bh) , "bodyhash_in_multiple_docs": len(multi),
              "docs_sharing_top": sorted((len(v) for v in multi.values()), reverse=True)[:10],
              "title_top": titles.most_common(20), "delete_forms": dict(dele)}
json.dump(R, open(out + "/article_dups.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(R, ensure_ascii=False)[:3000])
