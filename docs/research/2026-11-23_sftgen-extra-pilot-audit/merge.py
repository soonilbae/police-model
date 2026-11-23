import json,collections,sys
FACT={'wrong_answer','distortion','unsupported'}
K={json.loads(l)['id']:json.loads(l) for l in open('key.jsonl')}
A={json.loads(l)['id']:json.loads(l) for l in open('a.jsonl')}
Bb={json.loads(l)['id']:json.loads(l) for l in open('b.jsonl')}
assert len(A)==80 and len(Bb)==80 and set(A)==set(K)==set(Bb), (len(A),len(Bb))
agree=[];fact=[];one_fact=[];bysrc=collections.defaultdict(lambda:[0,0,0]);byform=collections.defaultdict(lambda:[0,0,0])
rs=collections.Counter(); merged=[]
for i in sorted(K):
    a,b,k=A[i],Bb[i],K[i]
    both=a['strict']=='fail' and b['strict']=='fail'
    fa=FACT&set(a['strict_reasons']); fb=FACT&set(b['strict_reasons'])
    isfact=both and fa and fb
    bysrc[k['src']][0]+=1; byform[k['form']][0]+=1
    if both:
        agree.append(i); bysrc[k['src']][1]+=1; byform[k['form']][1]+=1
        rs.update(set(a['strict_reasons'])|set(b['strict_reasons']))
    if isfact: fact.append(i); bysrc[k['src']][2]+=1; byform[k['form']][2]+=1
    elif fa or fb: one_fact.append(i)
    merged.append({'id':i,'src':k['src'],'form':k['form'],'rec':k['rec'],'A':a['strict'],'A_reasons':a['strict_reasons'],'A_note':a['note'],'B':b['strict'],'B_reasons':b['strict_reasons'],'B_note':b['note'],'agreed_fail':both,'fact_error':bool(isfact)})
print('A fail',sum(a['strict']=='fail' for a in A.values()),'B fail',sum(b['strict']=='fail' for b in Bb.values()))
print('agreed',len(agree),agree); print('fact',len(fact),fact); print('one-side fact',len(one_fact),one_fact)
print('reasons in agreed',rs)
print('by src',dict(bysrc)); print('by form',dict(byform))
with open('merged.jsonl','w') as f:
    for m in merged: f.write(json.dumps(m,ensure_ascii=False)+'\n')
