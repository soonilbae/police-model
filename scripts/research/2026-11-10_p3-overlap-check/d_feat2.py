import json,collections
OUT='/DATA/police-model/work/p3-overlap-check/'
def union(iv):
    iv=sorted(iv); tot=0; cs=ce=None
    for a,b in iv:
        if cs is None: cs,ce=a,b
        elif a<=ce: ce=max(ce,b)
        else: tot+=ce-cs; cs,ce=a,b
    if cs is not None: tot+=ce-cs
    return tot
def feats(r):
    m=r['m']
    f={'id':r['id'],'source':r['source'],'mark':r['mark_kind'],'dup':r['dup'],'chars':r['chars'],'head':r['head']}
    segs=collections.defaultdict(list)
    for x in m:
        if x[0]=='stem': segs[x[7]].append(x)
    cov={}
    for sid,xs in segs.items():
        cov[sid]=union([(x[8],x[9]) for x in xs])/max(xs[0][10],1)
    f['n_stem_segs']=len(segs)
    f['stem_cov_max']=max(cov.values(),default=0)
    f['stem_cov_ge50']=sum(1 for v in cov.values() if v>=0.5)
    f['stem_cov_ge25']=sum(1 for v in cov.values() if v>=0.25)
    f['stem_items']=len({xs[0][2] for xs in segs.values()})
    f['stem_srcs']=sorted({xs[0][1] for xs in segs.values()})
    f['stem_srcs_main']=sorted({xs[0][1] for sid,xs in segs.items() if cov[sid]>=0.5})
    f['stem_matchlen_max']=max([x[3] for xs in segs.values() for x in xs],default=0)
    f['stem_pos_min']=min([x[5] for xs in segs.values() for x in xs],default=None)
    f['stem_pos_rel_min']=(f['stem_pos_min']/max(r['chars'],1)) if f['stem_pos_min'] is not None else None
    f['all_union']=union([(x[5],x[6]) for x in m]); f['union_share']=f['all_union']/max(r['chars'],1)
    f['stem_union']=union([(x[5],x[6]) for xs in segs.values() for x in xs]); f['stem_union_share']=f['stem_union']/max(r['chars'],1)
    f['n_ans']=sum(1 for x in m if x[0]=='answer'); f['n_pas']=sum(1 for x in m if x[0]=='passage')
    f['mspans']=r['mspans']
    f['spans_union']=union([tuple(s) for s in r['mspans']])
    return f
if __name__=='__main__':
    F=[feats(json.loads(l)) for l in open(OUT+'b_docs.jsonl')]
    json.dump(F,open(OUT+'d_feats.json','w'),ensure_ascii=False)
    D=[f for f in F if f['mark'] in('item','item_answer') and not f['dup']]
    def q(xs,ps=(0,.25,.5,.75,.9,.99,1)):
        xs=sorted(xs); return [round(xs[min(int(p*(len(xs)-1)),len(xs)-1)],3) for p in ps]
    by=collections.defaultdict(list)
    for f in D: by[f['source']].append(f)
    for s,L in sorted(by.items(), key=lambda kv:-len(kv[1])):
        if len(L)<30: continue
        print(s,len(L),'cov_max q',q([f['stem_cov_max'] for f in L]),'cov>=.5',sum(1 for f in L if f['stem_cov_max']>=0.5),'cov>=.25',sum(1 for f in L if f['stem_cov_max']>=0.25),'ge3items>=.25',sum(1 for f in L if f['stem_cov_ge25']>=3),'stem_union_share q',q([f['stem_union_share'] for f in L]))
