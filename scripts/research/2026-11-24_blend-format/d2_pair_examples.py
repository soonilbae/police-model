import json,re,random,collections
def words(s): return re.findall(r'[0-9A-Za-z가-힣]+',s)
def jac(a,b):
    i=len(a&b); u=len(a)+len(b)-i; return i/u if u else 0
random.seed(1)
out=collections.defaultdict(list)
cnt=0
for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/bf/docs_text.jsonl'):
    d=json.loads(l)
    if d['source'] not in('law','police_journal','police_manual','aihub_115','precedent'): continue
    if random.random()>0.05: continue
    paras=[p for p in re.split(r'\n\n+',d['text']) if len(p)>=30]
    P=[(p,set(words(p))) for p in paras][:200]
    for i in range(len(P)):
        for j in range(i+1,len(P)):
            s=jac(P[i][1],P[j][1])
            if 0.5<s<1:
                kind=('qa' if P[i][0].startswith('물음') else 'tx')+'-'+('qa' if P[j][0].startswith('물음') else 'tx')
                kind='qa-tx' if kind=='tx-qa' else kind
                out[(d['source'],kind)].append((round(s,2),P[i][0][:230].replace('\n',' / '),P[j][0][:230].replace('\n',' / ')))
for k,v in sorted(out.items()):
    print('=====',k,len(v))
    for x in random.sample(v,min(2,len(v))): print(x)
