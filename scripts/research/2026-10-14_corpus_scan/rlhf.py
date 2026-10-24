import json,sys,os,collections,re,random
d=sys.argv[1]; random.seed(2)
dom=re.compile('경찰|범죄|형법|형사|수사|법률|법원|판결|소송|행정|민원|공무원|112|신고|폭행|사기|마약')
ids={}
for fn in sorted(os.listdir(d)):
    a=json.load(open(os.path.join(d,fn))); di=a['data_info']
    print('=====',fn,a['dataset_info'],'n=',len(di))
    keys=collections.Counter(); cat=collections.Counter(); qt=collections.Counter(); ch=0; dm=0
    ranks=collections.Counter(); nans=collections.Counter(); ties=0; akeys=collections.Counter()
    for r in di:
        keys.update(r.keys()); cat[(r['data_category'].get('main'),r['data_category'].get('middle'))]+=1; qt[r.get('question_type')]+=1
        t=r.get('question','')
        ans=[k for k in r if k.startswith('answer')]
        nans[len(ans)]+=1
        rk=[]
        for k in ans:
            akeys.update(r[k].keys()); t+=r[k].get('contents','')
            if 'ranking' in r[k]: rk.append(r[k]['ranking'])
        if rk: ranks[tuple(sorted(rk))]+=1
        if len(rk)!=len(set(rk)): ties+=1
        ch+=len(t)
        if dom.search(t): dm+=1
    ids[fn]=set(r['data_id'] for r in di); qs=[r['question'] for r in di]
    print('keys',dict(keys));print('answer keys',dict(akeys));print('nans',nans);print('ranks',ranks.most_common(8),'ties',ties)
    print('cat',cat.most_common(25));print('qtype',qt);print('chars',ch,'dom-kw hit',dm,'uniq q',len(set(qs)))
    for r in random.sample(di,2):
        print('EX',json.dumps(r,ensure_ascii=False)[:900])
for a in ids:
    for b in ids:
        if a<b: print(a,b,'overlap ids',len(ids[a]&ids[b]))
