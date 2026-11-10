import json,collections,statistics as st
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
    stem=[x for x in m if x[0]=='stem']; ans=[x for x in m if x[0]=='answer']; pas=[x for x in m if x[0]=='passage']
    f={'id':r['id'],'source':r['source'],'mark':r['mark_kind'],'dup':r['dup'],'chars':r['chars']}
    f['n_stem']=len(stem); f['n_ans']=len(ans); f['n_pas']=len(pas)
    f['stem_items']=len({x[2] for x in stem})
    f['stem_srcs']=sorted({x[1] for x in stem})
    f['stem_maxlen']=max([x[3] for x in stem],default=0)
    f['stem_maxcov']=max([x[3]/max(x[4],1) for x in stem],default=0)
    f['stem_cov_ge90']=sum(1 for x in stem if x[3]/max(x[4],1)>=0.9)
    f['all_union']=union([(x[5],x[6]) for x in m]); f['stem_union']=union([(x[5],x[6]) for x in stem])
    f['union_share']=f['all_union']/max(r['chars'],1)
    f['stem_pos_min']=min([x[5] for x in stem],default=None)
    f['head']=r['head']
    return f
if __name__=='__main__':
    F=[feats(json.loads(l)) for l in open(OUT+'b_docs.jsonl')]
    json.dump(F,open(OUT+'c_feats.json','w'),ensure_ascii=False)
    D=[f for f in F if f['mark'] in('item','item_answer') and not f['dup']]
    print('dropped',len(D), sum(f['chars'] for f in D))
    by=collections.defaultdict(list)
    for f in D: by[f['source']].append(f)
    for s,L in sorted(by.items(), key=lambda kv:-len(kv[1])):
        print(s,len(L),sum(f['chars'] for f in L),'nostem',sum(1 for f in L if f['n_stem']==0),
          'items>=3',sum(1 for f in L if f['stem_items']>=3),'cov>=.9',sum(1 for f in L if f['stem_maxcov']>=0.9),
          'share>=.3',sum(1 for f in L if f['union_share']>=0.3),'med_chars',int(st.median(f['chars'] for f in L)),
          'med_maxlen',int(st.median(f['stem_maxlen'] for f in L)))
