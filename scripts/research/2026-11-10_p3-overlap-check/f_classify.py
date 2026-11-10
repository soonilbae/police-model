import json,collections,hashlib
OUT='/DATA/police-model/work/p3-overlap-check/'
C=json.load(open(OUT+'e_canon.json')); canon={int(k):sorted(v) for k,v in C['segs'].items()}
CPT=json.load(open('/DATA/police-model/output/mix/token-census.qwen3-8b-base/b94d9960c75f/measures.json'))['mix.chars_per_token']['by_source']
def cov_in(sid,a,b):
    tot=0;cur=a
    for s,e in canon.get(sid,[]):
        if e<=cur or s>=b: continue
        lo=max(s,cur); hi=min(e,b)
        if hi>lo: tot+=hi-lo; cur=hi
    return tot/(b-a)
F={f['id']:f for f in json.load(open(OUT+'d_feats.json'))}
out=[]
for l in open(OUT+'b_docs.jsonl'):
    r=json.loads(l)
    f=F[r['id']]
    st=[x for x in r['m'] if x[0]=='stem']
    tot=sum(x[9]-x[8] for x in st); inc=sum(cov_in(x[7],x[8],x[9])*(x[9]-x[8]) for x in st)
    f['canon_share']=inc/tot if tot else None
    # 비정본(정본에 없는) 줄기 일치만
    nc=[x for x in st if cov_in(x[7],x[8],x[9])<0.5]
    f['noncanon_n']=len(nc); f['noncanon_len_max']=max([x[3] for x in nc],default=0)
    f['noncanon_items']=len({x[2] for x in nc})
    f['noncanon_cov_max']=max([ (x[9]-x[8])/max(x[10],1) for x in nc],default=0)
    # 비정본 줄기 일치로 덮인 학습 글 비율
    iv=sorted((x[5],x[6]) for x in nc); u=0;cs=ce=None
    for a,b in iv:
        if cs is None: cs,ce=a,b
        elif a<=ce: ce=max(ce,b)
        else: u+=ce-cs; cs,ce=a,b
    if cs is not None: u+=ce-cs
    f['noncanon_share']=u/max(r['chars'],1)
    f['stem_pos_rel_list']=sorted(round(x[5]/max(r['chars'],1),3) for x in st)[:5]
    f['n_stem_matches']=len(st)
    out.append(f)
def klass(f):
    cs=f['canon_share']
    if cs is not None and cs>=0.9: return 'B'
    if f['noncanon_cov_max']>=0.5 or f['noncanon_items']>=3 or f['noncanon_share']>=0.5: return 'A?'
    return 'C'
for f in out: f['cls']=klass(f)
json.dump(out,open(OUT+'f_class.json','w'),ensure_ascii=False)
D=[f for f in out if f['mark'] in('item','item_answer') and not f['dup']]
tab=collections.defaultdict(lambda:collections.Counter())
for f in D:
    t=tab[f['source']]; t['docs']+=1; t['chars']+=f['chars']; t[f['cls']]+=1; t[f['cls']+'_chars']+=f['chars']
for s,t in sorted(tab.items(),key=lambda kv:-kv[1]['docs']):
    print(s,dict(t))
