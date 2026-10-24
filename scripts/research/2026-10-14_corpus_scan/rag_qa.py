import json,sys,os,collections,random,re
d=sys.argv[1]; random.seed(1)
qkeys=collections.Counter(); nqa=collections.Counter(); qtypes=collections.Counter(); ex=collections.defaultdict(list)
qac=0; anslen=[]; qlen=[]; ctxlen=[]; insub=0; insubn=0; types=collections.Counter()
lawtitles=collections.Counter(); crim=[]
ckw=re.compile('형법|형사소송|경찰|범죄|수사|도로교통|성폭력|마약|폭력행위|가정폭력|아동학대|스토킹|보안|치안|소방|재난|개인정보|청소년보호')
for fn in sorted(os.listdir(d)):
    a=json.load(open(os.path.join(d,fn))); pre=fn[:4]
    for r in a:
        if pre=='WL09':
            t=r['data_title']; 
            if ckw.search(t): crim.append(t)
            lawtitles[t[-2:]]+=1
        for c in r['contents']:
            q=c.get('QA'); 
            if isinstance(q,list):
                nqa[pre]+=len(q)
                for x in q:
                    if isinstance(x,dict):
                        qkeys.update(x.keys())
                        for k,v in x.items():
                            if k.lower() in('type','question_type','qa_type','category'): types[(pre,str(v))]+=1
                        qac+=1
                        if len(ex[pre])<3 and random.random()<0.02: ex[pre].append((x, c['text'][:150]))
            elif isinstance(q,dict):
                qkeys.update(['DICT:'+k for k in q.keys()]); nqa[pre]+=1
                if len(ex[pre])<3 and random.random()<0.02: ex[pre].append((q,c['text'][:150]))
            else: qkeys['TYPE:'+type(q).__name__]+=1
    del a
print('nqa',nqa,sum(nqa.values()));print('qkeys',qkeys);print('types',types.most_common(80))
print('WL09 crim-related titles',len(crim),crim[:80]);print('lawtitle suffix',lawtitles.most_common(15))
for p,v in ex.items():
    for x,t in v: print(p,json.dumps(x,ensure_ascii=False)[:700],'|CTX|',t.replace('\n',' '))
