"""K: 제안 규칙(줄기 일치에도 원천 인용 판정 적용)의 영향 — 정본 문서 일치 구간 하나가 평가 구간을 통째 포함(§17.7 갈래 2 와 같은 포함 판정)."""
import json,collections
OUT='/DATA/police-model/work/p3-overlap-check/'
C=json.load(open(OUT+'e_canon.json')); canon={int(k):[tuple(x) for x in v] for k,v in C['segs'].items()}
J={f['id']:f for f in json.load(open(OUT+'j_final.json'))}
CPT=json.load(open('/DATA/police-model/output/mix/token-census.qwen3-8b-base/b94d9960c75f/measures.json'))['mix.chars_per_token']['by_source']
def contained(sid,a,b): return any(s<=a and e>=b for s,e in canon.get(sid,()))
B={}
for l in open(OUT+'b_docs.jsonl'):
    r=json.loads(l)
    if r['id'] in J: B[r['id']]=r
reg=collections.Counter()
for i,r in B.items():
    for x in {(x[7],x[8],x[9]) for x in r['m'] if x[0]=='stem'}: reg[x]+=1
res=collections.defaultdict(collections.Counter)
tot=collections.Counter()
for i,r in B.items():
    f=J[i]; sts=[x for x in r['m'] if x[0]=='stem']
    allc=all(contained(x[7],x[8],x[9]) for x in sts)
    allc_or_shared=all(contained(x[7],x[8],x[9]) or reg[(x[7],x[8],x[9])]>10 for x in sts)
    cp=CPT.get(f['source']) or 1.5
    for name,ok in (('canon_contained',allc),('canon_or_shared10',allc_or_shared)):
        if ok:
            res[f['source']][name+'_docs']+=1; res[f['source']][name+'_chars']+=f['chars']; res[f['source']][name+'_tok']+=int(f['chars']/cp)
            tot[name+'_docs']+=1; tot[name+'_chars']+=f['chars']; tot[name+'_tok']+=int(f['chars']/cp)
            tot[name+'_'+f['final']]+=1
for s,v in sorted(res.items(),key=lambda kv:-kv[1]['canon_contained_docs']): print(s,dict(v))
print('TOTAL',dict(tot))
json.dump({s:dict(v) for s,v in res.items()},open(OUT+'k_impact.json','w'))
