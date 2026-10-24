import json,sys,os,collections,hashlib
C=sys.argv[1]; ctx=collections.defaultdict(set); tq=0; tin=0
for f in sorted(os.listdir(C)):
    for doc in json.load(open(os.path.join(C,f),encoding='utf-8-sig'))['data']:
        for p in doc['paragraphs']:
            ctx[hashlib.md5(p['context'].encode()).hexdigest()].add(f[:2])
            if f.endswith('tableqa.json'):
                tb=''.join(t['table'] for t in p['tbs'] or [])
                for q in p['qas']:
                    tq+=1; a=q['answer']; tin+= (a['text'] in tb)
                    if tq<2: print(json.dumps(a,ensure_ascii=False))
print('contexts',len(ctx),'in both TL&VL',sum(1 for v in ctx.values() if len(v)>1))
print('tableqa answer found in table html',tin,'/',tq)
