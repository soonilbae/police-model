import json,sys,os,collections,re
C=sys.argv[1]
KW=re.compile(r'형법|형사소송법|경찰|수사|피고인|범죄|검찰|형사|처벌|피의자|고소|고발|벌금|징역')
docs={}
for f in sorted(os.listdir(C)):
    o=json.load(open(os.path.join(C,f),encoding='utf-8-sig'))
    sp=f[:2]; d=o['data']
    qt=collections.Counter(); src=collections.Counter(); cls=collections.Counter(); ans=collections.Counter()
    nq=0; ctxc=0; qc=0; ac=0; tblc=0; npar=0; kwdoc=0; ndoc=len(d); bad=0; opts=collections.Counter(); ctxset=set(); clue=0
    ex=[]
    for doc in d:
        src[doc['doc_source']]+=1; cls[doc['doc_class']['class'].split('/')[0]+'/'+doc['doc_class']['class'].split('/')[-1]]+=1
        docs.setdefault(doc['doc_id'],set()).add(f)
        txt=''
        for p in doc['paragraphs']:
            npar+=1; ctxc+=len(p['context']); txt+=p['context']; ctxset.add(p['context_id'])
            for t in (p.get('tbs') or []): tblc+=len(t.get('table') or '')
            for q in p['qas']:
                nq+=1; qt[q['qa_type']]+=1; qc+=len(q['question']); a=q['answer']; ac+=len(a.get('text') or '')
                if a.get('answer_start') is not None and a.get('text'):
                    if p['context'][a['answer_start']:a['answer_start']+len(a['text'])]!=a['text']: bad+=1
                if q['qa_type']==2: ans[a['text']]+=1
                if a.get('options'): opts[len(a['options'])]+=1
                if a.get('clue_text'): clue+=1
                if len(ex)<2 and len(a.get('text') or '')<300: ex.append((q['question'],a.get('text'),a.get('options')))
        if KW.search(txt): kwdoc+=1
    print(f'=== {f}: docs={ndoc} paragraphs={npar} uniq_ctx={len(ctxset)} qas={nq} qa_type={dict(qt)} ctx_chars={ctxc} table_chars={tblc} q_chars={qc} ans_chars={ac} span_mismatch={bad} clue={clue}')
    print('   sources',src.most_common(6)); print('   class',cls.most_common(8)); print('   yesno',ans.most_common(4),'opts',opts.most_common(3)); print(f'   crim-kw doc rate {kwdoc/ndoc:.3f}')
    for e in ex: print('   EX',json.dumps(e,ensure_ascii=False)[:300])
cross=sum(1 for k,v in docs.items() if any(x.startswith('TL') for x in v) and any(x.startswith('VL') for x in v))
multi=sum(1 for k,v in docs.items() if len(v)>1)
print('unique doc_ids',len(docs),'doc_ids in both TL and VL',cross,'doc_ids in >1 file',multi)
