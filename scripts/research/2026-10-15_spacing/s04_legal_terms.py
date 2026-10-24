"""Legal term list: statute names + abbreviations from lawcorpus laws.jsonl (offline snapshot)."""
import json, re
OUT='/DATA/police-model/work/research/2026-10-15_spacing'
names=set()
for l in open('/DATA/police-model/corpus/lawcorpus/data/laws.jsonl'):
    r=json.loads(l)
    for k in ('법령명','약칭'):
        v=(r.get(k) or '').strip()
        if len(v.replace(' ',''))>=3: names.add(v)
names=sorted(names,key=len,reverse=True)
open(f'{OUT}/legal_terms.txt','w').write('\n'.join(names))
print(len(names), names[:3], sum(' ' in n for n in names))
