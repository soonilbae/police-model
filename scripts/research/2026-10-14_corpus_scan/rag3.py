import json,sys,os,collections,re,statistics
d=sys.argv[1]
law=re.compile(r'(법|법률|시행령|시행규칙|규칙|규정|조례)(\s*\(.*\))?$')
pq=re.compile('경찰|파출소|지구대|치안|순찰|112')
cq=re.compile('범죄|형사|수사|피의자|피고인|검찰|기소|구속|체포|처벌|폭력|마약|성폭력|사기|절도|살인|교통사고|음주운전')
wl09=collections.Counter(); qa_ch=0; qa_n=0; per=collections.Counter(); ctxlen=[]; pqn=0; cqn=0; empty=0; ex=[]; chunk_n=0; qlen=[]; alen=[]
lawdocs_crim=0; lawchars_crim=0
for fn in sorted(os.listdir(d)):
    a=json.load(open(os.path.join(d,fn)))
    for r in a:
        if fn.startswith('WL09'):
            t=r['data_title'].strip(); full=''.join(c['text'] for c in r['contents'])
            k='law' if law.search(t.split('(')[0].strip()) or '제1조' in full[:300] else ('encyclo' if '대백과' in t else 'other')
            wl09[k+'_docs']+=1; wl09[k+'_chars']+=len(full)
            if k=='law' and cq.search(t+full[:500]) : lawdocs_crim+=1; lawchars_crim+=len(full)
        for c in r['contents']:
            chunk_n+=1; ctxlen.append(len(c['text'])); qs=c['QA']; per[len(qs)]+=1
            for x in qs:
                qa_n+=1; ql=len(x['question']); al=len(x['answer']); qa_ch+=ql+al
                if qa_n%50==0: qlen.append(ql); alen.append(al)
                if not x['answer'].strip(): empty+=1
                s=x['question']+x['answer']
                if pq.search(s): pqn+=1
                if cq.search(s): cqn+=1
                if pq.search(x['question']) and len(ex)<4 and qa_n%7==0: ex.append((fn[:4],x['question'][:120],x['answer'][:200]))
    del a
ctxlen.sort()
print('chunks',chunk_n,'ctx len med/p90/max',ctxlen[len(ctxlen)//2],ctxlen[int(.9*len(ctxlen))],ctxlen[-1])
print('QA',qa_n,'qa chars',qa_ch,'QA per chunk',per.most_common(8),'empty ans',empty)
print('q len med',statistics.median(qlen),'a len med',statistics.median(alen))
print('police-kw QA',pqn,'crime-kw QA',cqn)
print('WL09',dict(wl09),'law&crime docs',lawdocs_crim,lawchars_crim)
for e in ex: print('EX',e)
