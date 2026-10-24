import json,sys,os,collections,re,random
d=sys.argv[1]; random.seed(4)
pol=re.compile('경찰|파출소|지구대|순찰|치안|112'); crim=re.compile('범죄|형사|수사|피의자|검찰|처벌|불법|단속|폭력|학대|마약|사기'); legal=re.compile('법률|「[^」]*법」|조례|시행령|제\\d+조'); safe=re.compile('안전|재난|소방|화재|방범|CCTV|교통')
ctxsets={}; qsets={}
for fn in sorted(os.listdir(d)):
    a=json.load(open(os.path.join(d,fn)))
    docs=a['data']; nq=0; nctx=0; ch=0; qt=collections.Counter(); imp=collections.Counter(); cls=collections.Counter(); src=collections.Counter(); ansk=collections.Counter()
    spanok=0; spanchk=0; anstxt=collections.Counter(); opts=collections.Counter(); hits=collections.Counter(); exs=[]; ctxs=set(); qs=set(); anslen=[]; years=collections.Counter(); ctxlen=[]
    for doc in docs:
        cls[doc['doc_class'].get('code')]+=1; src[doc.get('doc_source')]+=1; years[str(doc.get('doc_published'))[:4]]+=1
        for p in doc['paragraphs']:
            c=p['context']; nctx+=1; ch+=len(c); ctxs.add(doc['doc_id']); ctxlen.append(len(c))
            for k,pat in (('police',pol),('criminal',crim),('legal',legal),('safety',safe)):
                if pat.search(c): hits[k]+=1
            for q in p['qas']:
                nq+=1; qt[q['qa_type']]+=1; imp[q.get('is_impossible')]+=1; qs.add(q['question']); ch+=len(q['question'])
                A=q['answers']; ansk.update(k for k,v in A.items() if v is not None)
                t=A.get('text'); anslen.append(len(str(t)))
                if A.get('answer_start') is not None and t:
                    spanchk+=1; s=A['answer_start']
                    if c[s:s+len(t)]==t: spanok+=1
                if fn.split('_',1)[1].startswith(('text','multiple')): anstxt[str(t)[:20]]+=1
                if A.get('options'): opts[len(A['options'])]+=1
                if len(exs)<3 and random.random()<0.01: exs.append((doc['doc_title'][:50],q['question'],json.dumps(A,ensure_ascii=False)[:250],c[:120].replace('\n',' ')))
    ctxsets[fn]=ctxs; qsets[fn]=qs
    anslen.sort(); ctxlen.sort()
    print('=====',fn,'docs',len(docs),'ctx',nctx,'qas',nq,'chars',ch,'qtype',dict(qt),'impossible',dict(imp))
    print(' ans fields',dict(ansk),'span exact',spanok,'/',spanchk,'anslen med',anslen[len(anslen)//2],'ctxlen med/p90/max',ctxlen[len(ctxlen)//2],ctxlen[int(.9*len(ctxlen))],ctxlen[-1])
    print(' class',cls.most_common(12)); print(' src',src.most_common(6),'years',years.most_common(5))
    print(' kwhits(ctx)',dict(hits),'of',nctx,'ans top',anstxt.most_common(6),'opts',opts)
    for e in exs: print(' EX',e)
for t in ['multiple_choice','span_extraction','span_extraction_how','tableqa','text_entailment','unanswerable']:
    a='TL_'+t+'.json'; b='VL_'+t+'.json'
    print(t,'doc overlap TL/VL',len(ctxsets[a]&ctxsets[b]),'q overlap',len(qsets[a]&qsets[b]))
allT=set().union(*[v for k,v in ctxsets.items() if k.startswith('TL')]); allV=set().union(*[v for k,v in ctxsets.items() if k.startswith('VL')])
print('all doc overlap TL vs VL',len(allT&allV),len(allT),len(allV))
