import io,glob,json,collections,zstandard,os
c=collections.Counter(); ch=collections.defaultdict(int); ev=collections.Counter()
keys=collections.Counter()
for p in sorted(glob.glob('/DATA/police-model/output/ingest/aihub-115-qa/2369d81d2adc/records/*.zst')):
    with open(p,'rb') as f:
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f),encoding='utf-8'):
            d=json.loads(l); sub=d['metadata']['subset']; c[sub]+=1
            q=d['prompt'].get('question') or ''; ins=d['prompt'].get('instruction') or ''
            a=d['answer']; at=a.get('text') or ''; al=a.get('label') or ''
            ch[(sub,'question')]+=len(q); ch[(sub,'answer_text')]+=len(at); ch[(sub,'answer_label')]+=len(al)
            for e in d['evidence']: ch[(sub,'evidence:'+str(e['src_field']))]+=len(e['text'] or ''); ev[(sub,e['src_field'])]+=1
            ch[(sub,'third_party')]+=sum(len(str(x)) for x in d['metadata'].get('third_party_excerpt') or [])
            for k in d['prompt']:
                if d['prompt'][k] not in (None,[],''): keys[(sub,'prompt.'+k)]+=1
            for k in a:
                if a[k] not in (None,[],'',False): keys[(sub,'answer.'+k)]+=1
print(c)
for k in sorted(ch): print(k,ch[k])
print(ev); print(keys)
