"""같은 내용을 다르게 쓴 글 몫 — 1차 방식(단락 짝 닮음 > 0.5)을 같은 시퀀스 안에서 잼. 읽기만.
단락 = 빈 줄로 나눈 덩이(문답 블록 포함). 닮음 = 어절 집합 Jaccard (보조: 어절 3-gram Jaccard).
짝 종류: 본문-본문 / 문답-본문 / 문답-문답. 완전 같음(정규화 뒤 같은 글)은 따로 센다.
사용: .venv/bin/python -I d1_similar.py <docs_text.jsonl> <out.json>"""
import sys,json,re,collections
inp,outp=sys.argv[1],sys.argv[2]
def words(s): return re.findall(r'[0-9A-Za-z가-힣]+',s)
def jac(a,b):
    if not a or not b: return 0.0
    i=len(a&b); return i/(len(a)+len(b)-i)
def cont(a,b):
    if not a or not b: return 0.0
    return len(a&b)/min(len(a),len(b))
agg=collections.defaultdict(lambda: collections.Counter())
for l in open(inp):
    d=json.loads(l)
    t=d['text']
    paras=[p for p in re.split(r'\n\n+',t) if p.strip()]
    P=[]
    for p in paras:
        isqa=p.startswith('물음:')
        w=words(p)
        if len(p)<30: continue          # 제목·한 줄 머리 제외
        P.append(dict(qa=isqa,ch=len(p),ws=set(w),w3=set(zip(w,w[1:],w[2:])),norm=re.sub(r'\W+','',p)))
    n=len(P)
    if n<2:
        for p in P: agg[d['source']]['ch_total']+=p['ch']
        continue
    # 후보: 어절 3-gram 역색인(드문 것)
    inv=collections.defaultdict(list)
    for i,p in enumerate(P):
        for g in p['w3']: inv[g].append(i)
    cand=collections.defaultdict(int)
    for g,ids in inv.items():
        if 1<len(ids)<=50:
            for a in range(len(ids)):
                for b in range(a+1,len(ids)): cand[(ids[a],ids[b])]+=1
    best=[0.0]*n; bestc=[0.0]*n; exact=[False]*n; bkind=[None]*n
    for (a,b),c in cand.items():
        A,B=P[a],P[b]
        if A['norm']==B['norm']:
            exact[a]=exact[b]=True; continue
        j=jac(A['ws'],B['ws']); k=cont(A['ws'],B['ws'])
        kind=('qa' if A['qa'] else 'tx')+'-'+('qa' if B['qa'] else 'tx')
        if kind=='tx-qa': kind='qa-tx'
        for i in (a,b):
            if j>best[i]: best[i]=j; bkind[i]=kind
            if k>bestc[i]: bestc[i]=k
    S=d['source']
    for i,p in enumerate(P):
        a=agg[S]; a['ch_total']+=p['ch']; a['par_total']+=1
        if p['qa']: a['qa_ch']+=p['ch']; a['qa_par']+=1
        if exact[i]: a['exact_ch']+=p['ch']; a['exact_par']+=1
        if best[i]>0.5:
            a['sim_ch']+=p['ch']; a['sim_par']+=1
            a['sim_ch_'+bkind[i]]+=p['ch']; a['sim_par_'+bkind[i]]+=1
            if p['qa']: a['sim_qa_ch']+=p['ch']; a['sim_qa_par']+=1
            else: a['sim_tx_ch']+=p['ch']; a['sim_tx_par']+=1
        if bestc[i]>0.8 and best[i]<=0.5:
            a['cont_ch']+=p['ch']; a['cont_par']+=1
            if p['qa']: a['cont_qa_par']+=1
json.dump({k:dict(v) for k,v in agg.items()},open(outp,'w'),ensure_ascii=False,indent=1)
