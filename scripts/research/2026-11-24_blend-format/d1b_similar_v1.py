"""같은 내용을 다르게 쓴 글 몫 — 1차(v1) 방식: 음절 2-gram Jaccard(공백·문장부호·제어 문자 뺀 NFC; dsm _s03lib/metrics.py d0209)
> 0.5 인 단락 짝. 같은 시퀀스(=한 학습 기록) 안에서만. 후보 = 어절 2-gram 이 같은(≤80 단락 공유) 짝(속도용) — 검증 모드 --full 은 전쌍.
단락 = 빈 줄로 나눈 덩이(≥30자). 짝 종류 tx-tx/qa-tx/qa-qa. 완전 같음(정규화 뒤 같은 글)은 따로.
사용: .venv/bin/python -I d1b_similar_v1.py <docs_text.jsonl> <out.json> [--full-sample]"""
import sys,json,re,collections,unicodedata,random
from multiprocessing import Pool
def norm(s):
    s=unicodedata.normalize('NFC',s); return ''.join(c for c in s if unicodedata.category(c)[0] not in 'ZPC')
def bg(s): return {s[i:i+2] for i in range(len(s)-1)}
def jac(a,b):
    u=len(a|b); return len(a&b)/u if u else 0.0
W=re.compile(r'[0-9A-Za-z가-힣]+')
def one(line_full):
    line,full=line_full
    d=json.loads(line); t=d['text']
    P=[]
    for p in re.split(r'\n\n+',t):
        if len(p)<30: continue
        n=norm(p); w=W.findall(p)
        P.append(dict(qa=p.startswith('물음:'),ch=len(p),n=n,bg=bg(n),w2=set(zip(w,w[1:]))))
    r=collections.Counter(); S=d['source']
    n=len(P)
    for p in P: r['ch_total']+=p['ch']; r['par_total']+=1; r['qa_ch']+=p['ch']*p['qa']
    if n<2: return S,dict(r)
    if full and n<=400: cand={(a,b) for a in range(n) for b in range(a+1,n)}
    else:
        inv=collections.defaultdict(list)
        for i,p in enumerate(P):
            for g in p['w2']: inv[g].append(i)
        cand=set()
        for ids in inv.values():
            if 1<len(ids)<=80:
                for x in range(len(ids)):
                    for y in range(x+1,len(ids)): cand.add((ids[x],ids[y]))
    best=[0.0]*n; kind=[None]*n; exact=[False]*n
    for a,b in cand:
        A,B=P[a],P[b]
        if A['n']==B['n']: exact[a]=exact[b]=True; continue
        la,lb=len(A['bg']),len(B['bg'])
        if not la or not lb or min(la,lb)/max(la,lb)<=0.5: continue
        j=jac(A['bg'],B['bg'])
        k=('qa' if A['qa'] else 'tx')+'-'+('qa' if B['qa'] else 'tx'); k='qa-tx' if k=='tx-qa' else k
        for i in (a,b):
            if j>best[i]: best[i]=j; kind[i]=k
    for i,p in enumerate(P):
        if exact[i]: r['exact_ch']+=p['ch']; r['exact_par']+=1
        if best[i]>0.5:
            r['sim_ch']+=p['ch']; r['sim_par']+=1; r['sim_ch_'+kind[i]]+=p['ch']; r['sim_par_'+kind[i]]+=1
            if p['qa']: r['sim_qa_ch']+=p['ch']; r['sim_qa_par']+=1
    return S,dict(r)
if __name__=='__main__':
    inp,outp=sys.argv[1],sys.argv[2]; full='--full-sample' in sys.argv
    lines=open(inp).readlines()
    if full or '--sample600' in sys.argv:
        random.seed(7); lines=random.sample(lines,600)
    with Pool(100) as pool: res=pool.map(one,[(l,full) for l in lines],chunksize=8)
    agg=collections.defaultdict(collections.Counter)
    for S,r in res:
        for k,v in r.items(): agg[S][k]+=v
    json.dump({k:dict(v) for k,v in agg.items()},open(outp,'w'),ensure_ascii=False,indent=1)
