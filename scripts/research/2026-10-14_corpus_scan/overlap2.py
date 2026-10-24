import json,sys,re,collections
prec=sys.argv[1]
ids=set(); byNum=collections.defaultdict(set)
r1=re.compile(r'"판례일련번호":\s*"(\d+)"'); r2=re.compile(r'"사건번호":\s*"([^"]*)"'); r4=re.compile(r'"법원명":\s*"([^"]*)"')
for line in open(prec,encoding='utf-8'):
    h=line[:3000]; a=r1.search(h); b=r2.search(h); d=r4.search(h)
    if a: ids.add(a.group(1))
    if b: byNum[b.group(1)].add(d.group(1) if d else '')
for tag in ['hs','hj']:
    c=json.load(open(f'{tag}_cases.json'))
    agg=collections.defaultdict(lambda:[0,0])
    for k,v in c.items():
        if k.startswith('K'): continue
        court=v[1] or ''
        g='대법원' if court=='대법원' else ('고등' if '고등' in court else ('지방/행정' if court else 'unknown'))
        agg[g][0]+=1; agg[g][1]+= (k in ids)
    print(tag,{g:(n,h,round(h/n*100,1)) for g,(n,h) in agg.items()})
m=json.load(open('ms_docs.json'))
hits=0; tot=0; ex=[]
for d in m['판결문']:
    court,num=d.split('-',1)
    if num in byNum:
        tot+=1
        if court in byNum[num]: hits+=1; ex.append(d)
print('ms casenum matches',tot,'court+num matches',hits,ex[:5])
