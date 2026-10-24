import json,sys,os,collections,re,random
d=sys.argv[1]; random.seed(3)
dom=re.compile('경찰|범죄|형법|형사|수사|피의자|법률|법원|판결|소송|처벌|불법|폭행|사기|마약|성범죄|살인|절도|112|신고|행정|민원')
G=collections.defaultdict(list)
for fn in os.listdir(d):
    r=json.load(open(os.path.join(d,fn))); G[fn.rsplit('_',1)[0]].append(r)
valprompts=set(r['Prompt'] for r in G['Honesty_val'])
for g,rs in sorted(G.items()):
    print('=====',g,len(rs))
    keys=collections.Counter(); cat=collections.Counter(); sub=collections.Counter(); lab=collections.Counter(); ch=0; dm=0; src=collections.Counter(); upd=collections.Counter(); comp=collections.Counter(); cp=collections.Counter(); nc=collections.Counter()
    for r in rs:
        keys.update(r.keys()); cat[r.get('Category')]+=1; sub[(r.get('Category'),r.get('Subcategory'))]+=1
        if 'label' in r: lab[tuple(r['label'])]+=1
        t=r['Prompt']+' '.join(r.get('Candidate_answer',{}).values())+str(r.get('Completion','')); ch+=len(t)
        if dom.search(t): dm+=1
        src[r.get('Source')]+=1; upd[r.get('Updatable')]+=1; comp[r.get('Completion')]+=1
        if 'correct_point' in r: cp[tuple(sorted(r['correct_point'].values()))]+=1
        nc[len(r.get('Candidate_answer',{}))]+=1
    print('keys',dict(keys)); print('cat',cat.most_common(20)); print('sub',sub.most_common(40)); print('label',lab.most_common(10)); print('ncand',nc)
    print('src',src.most_common(10),'upd',upd,'completion',comp.most_common(5),'cp',cp.most_common(6))
    print('chars',ch,'domkw',dm,'uniq prompts',len(set(r['Prompt'] for r in rs)))
    for r in random.sample(rs,3): print('EX',json.dumps(r,ensure_ascii=False)[:500])
# honesty train vs val overlap
tr=G['Honesty_train']; hit=0
for r in tr:
    q=r['Prompt'].split('\nA:')[0].replace('Q: ','',1)
    if q in valprompts: hit+=1
print('Honesty_train question in Honesty_val prompts:',hit,len(tr))
