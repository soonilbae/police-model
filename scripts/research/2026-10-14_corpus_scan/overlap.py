import json,sys,re,random,collections
prec=sys.argv[1]
ids=set(); nums=collections.Counter(); src=collections.Counter(); courts=collections.Counter()
r1=re.compile(r'"판례일련번호":\s*"(\d+)"'); r2=re.compile(r'"사건번호":\s*"([^"]*)"'); r3=re.compile(r'"데이터출처명":\s*"([^"]*)"'); r4=re.compile(r'"법원명":\s*"([^"]*)"')
with open(prec,encoding='utf-8') as f:
    for line in f:
        h=line[:3000]
        a=r1.search(h); b=r2.search(h); c=r3.search(h); d=r4.search(h)
        if a: ids.add(a.group(1).lstrip('0'))
        if b:
            for n in re.split(r'[,\s]+',b.group(1)): 
                if n: nums[n]+=1
        if c: src[c.group(1)]+=1
        if d: courts[d.group(1)]+=1
print('prec rows ids',len(ids),'distinct casenums',len(nums),'src',src.most_common(6),'courts',courts.most_common(6))
random.seed(42)
def chk(name,items):
    s=random.sample(items,min(200,len(items)))
    hid=sum(1 for pid,cn in s if pid and pid.lstrip('0') in ids)
    hcn=sum(1 for pid,cn in s if cn and any(c in nums for c in re.split(r'[,\s]+',cn) if c))
    either=sum(1 for pid,cn in s if (pid and pid.lstrip('0') in ids) or (cn and any(c in nums for c in re.split(r'[,\s]+',cn) if c)))
    print(f'{name}: n={len(items)} sample={len(s)} hit_by_id={hid} hit_by_casenum={hcn} either={either}')
    print('   miss examples',[x for x in s if not((x[0] and x[0].lstrip("0") in ids) or (x[1] and any(c in nums for c in re.split(r"[,\s]+",x[1]) if c)))][:5])
for tag in ['hs','hj']:
    c=json.load(open(f'{tag}_cases.json'))
    P=[(k,v[0]) for k,v in c.items() if not k.startswith('K')]
    chk(tag+'_판결문',P)
    # also full count
    allhit=sum(1 for pid,cn in P if pid.lstrip('0') in ids or (cn and cn in nums))
    print('   full-population hit',allhit,'/',len(P))
    K=[(None,v[0]) for k,v in c.items() if k.startswith('K')]
    if K and K[0][1]: chk(tag+'_결정례(casenum only)',K)
m=json.load(open('ms_docs.json'))
P=[(None,d.split('-',1)[1] if '-' in d else d) for d in m['판결문']]
chk('ms_판결문(casenum only)',P)
# precise: court+casenum? data_prec uses 사건번호 only; lower court nums can collide across courts
