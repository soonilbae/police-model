import zstandard,json,glob,re,sys
from collections import Counter
d=zstandard.ZstdDecompressor()
C=Counter()
for f in sorted(glob.glob('/DATA/police-model/output/prep/precedent-clean/202ba460530d/documents/*.zst')):
    with open(f,'rb') as fh:
        buf=d.stream_reader(fh).read().decode()
    for line in buf.splitlines():
        r=json.loads(line); C['docs']+=1
        t=r['text']
        ex=(r.get('labels') or {}).get('exclude_reason') or (r['metadata'].get('triage') or {}).get('exclude_reason')
        if ex: C['excluded']+=1; C['excl:'+str(ex)]+=1
        secs={}
        parts=re.split(r'(?m)^## (.+)$',t)
        for i in range(1,len(parts),2): secs[parts[i].strip()]=parts[i+1].strip()
        for k in ('판시사항','판결요지','참조조문','전문'):
            if k in secs and secs[k]: C['has:'+k]+=1
            elif k in secs: C['empty:'+k]+=1
        if 'has:판시사항' and secs.get('판시사항') and secs.get('판결요지'): C['both']+=1
        if secs.get('판시사항') and secs.get('판결요지') and not ex: C['both_nonex']+=1
        if secs.get('판시사항') and not ex: C['hs_nonex']+=1
        if secs.get('참조조문') and not ex: C['ref_nonex']+=1
        if secs.get('판시사항') and secs.get('참조조문') and not ex: C['hs_ref_nonex']+=1
print(json.dumps(C,ensure_ascii=False,indent=1))
