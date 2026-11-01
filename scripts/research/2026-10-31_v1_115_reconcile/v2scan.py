import os,json,io,glob,collections,zstandard
base='/DATA/police-model/output/ingest/aihub-115-text/39ef859b5727/documents'
c=collections.Counter(); ch=collections.Counter(); out=open('v2_docs.tsv','w')
sec=collections.Counter()
import re
for p in sorted(glob.glob(base+'/*.zst')):
    with open(p,'rb') as f:
        r=io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f),encoding='utf-8')
        for l in r:
            d=json.loads(l); t=d['text']; m=d['metadata']; k=m['doc_kind']
            c[k]+=1; ch[k]+=len(t)
            s=m['src']; 
            out.write(f"{d['id']}\t{k}\t{len(t)}\t{s.get('판례일련번호') or s.get('행정심판재결례일련번호')}\t{s.get('사건번호')}\t{m['triage'].get('dup_group')}\t{m['triage'].get('exclude_reason')}\n")
print(c,ch,sum(c.values()),sum(ch.values()))
