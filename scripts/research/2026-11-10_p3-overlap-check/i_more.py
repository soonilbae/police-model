import json,collections,statistics as st
OUT='/DATA/police-model/work/p3-overlap-check/'
F=json.load(open(OUT+'f_class.json'))
A={}
for l in open(OUT+'a_marked_docs.jsonl'):
    r=json.loads(l); A[r['id']]=r
def union(iv):
    iv=sorted(iv); tot=0; cs=ce=None
    for a,b in iv:
        if cs is None: cs,ce=a,b
        elif a<=ce: ce=max(ce,b)
        else: tot+=ce-cs; cs,ce=a,b
    if cs is not None: tot+=ce-cs
    return tot
POOL=['aihub_121_corpus','aihub_115','aihub_admin','aihub_criminal','aihub_books','aihub_national_archives','kci','police_manual','police_journal','police_textbook','aihub_019','hf_fineweb_edu_10bt']
# (4) passage 부분 지움
print('== passage(구간만 지움)')
tab=collections.defaultdict(collections.Counter)
for f in F:
    if f['mark']!='passage' or f['dup'] or f['source'] not in POOL: continue
    cut=union([tuple(s) for s in f['mspans']]) ; t=tab[f['source']]
    t['docs']+=1; t['chars_doc']+=f['chars']; t['chars_cut']+=cut; t['nspans']+=len(f['mspans'])
    t['cut_ge50']+= cut>=0.5*f['chars']; t['cut_ge90']+= cut>=0.9*f['chars']
for s in POOL: print(s,dict(tab[s]))
print('합',sum(t['docs'] for t in tab.values()),sum(t['chars_cut'] for t in tab.values()),sum(t['chars_doc'] for t in tab.values()))
# 집중도: 평가 문항별로 몇 문서를 지우나
print('== 평가 문항(eval_idx) 집중')
D=[f for f in F if f['mark'] in('item','item_answer') and not f['dup'] and f['source'] in POOL]
items=collections.Counter()
B={}
for l in open(OUT+'b_docs.jsonl'):
    r=json.loads(l)
    if r['id'] in {f['id'] for f in D[:0]}: pass
    B[r['id']]=r
Dset={f['id'] for f in D}
src_of_item={}
for i in Dset:
    r=B[i]
    for ei in {x[2] for x in r['m'] if x[0]=='stem'}:
        items[ei]+=1; src_of_item[ei]=[x[1] for x in r['m'] if x[2]==ei][0]
print('distinct items',len(items),'docs',len(Dset))
print([ (src_of_item[e],c) for e,c in items.most_common(12)])
cs=sorted(items.values(),reverse=True); print('top10 share',sum(cs[:10])/sum(cs),'items>=50 docs',sum(1 for c in cs if c>=50),'items==1',sum(1 for c in cs if c==1))
# 지역 반복: 같은 (평가 구간 [a,b)) 이 여러 문서에서
reg=collections.Counter()
for i in Dset:
    r=B[i]
    for x in {(x[7],x[8],x[9]) for x in r['m'] if x[0]=='stem'}: reg[x]+=1
print('regions',len(reg),'regions in >=10 dropped docs',sum(1 for v in reg.values() if v>=10))
# 문서별: 모든 줄기 일치 구간이 (정본 포함 or 같은 구간이 지워진 문서 10개 초과) 인가
C=json.load(open(OUT+'e_canon.json')); canon={int(k):sorted(v) for k,v in C['segs'].items()}
def cov_in(sid,a,b):
    tot=0;cur=a
    for s,e in canon.get(sid,[]):
        if e<=cur or s>=b: continue
        lo=max(s,cur); hi=min(e,b)
        if hi>lo: tot+=hi-lo; cur=hi
    return tot/(b-a)
n_rule=collections.Counter(); ch=collections.Counter()
for i in Dset:
    r=B[i]; sts=[x for x in r['m'] if x[0]=='stem']
    ok=all(cov_in(x[7],x[8],x[9])>=0.9 or reg[(x[7],x[8],x[9])]>10 for x in sts)
    if ok: n_rule[r['source']]+=1; ch[r['source']]+=r['chars']
print('citation-ish 전부',sum(n_rule.values()),dict(n_rule))
