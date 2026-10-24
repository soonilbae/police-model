import json,sys,os,collections,re,random
L='/DATA/police-model/corpus/lawcorpus/'
D115=L+'법률-규정_텍스트_분석_데이터_고도화_상황에_따른_판례_데이터'; D114=L+'법률_지식기반_관계_데이터'; D019=L+'법률_규정_텍스트_분석_데이터'
KW=re.compile(r'형법|형사소송법|경찰|수사|피고인|범죄')
def norm(cn):
    cn=re.sub(r'\(.*?\)','',cn or ''); cn=re.sub(r'[\s\-]','',cn)
    m=re.search(r'(\d{2,4})([가-힣]{1,4})(\d+)',cn)
    return m.group(1)+m.group(2)+m.group(3) if m else cn
def nt(s): return re.sub(r'[\s【】\[\]]','',s or '')
# prec crawl
prec={}; pid={}
with open(L+'data_prec/precedents_dedup.jsonl') as f:
    for line in f:
        o=json.loads(line); k=norm(o.get('사건번호'))
        prec.setdefault(k,[]).append(nt(o.get('판례내용'))[:3000]); pid[str(o.get('판례일련번호'))]=k
print('prec records',sum(len(v) for v in prec.values()),'unique norm caseno',len(prec))
def textsim(a,b):
    # fraction of 20-char shingles of a (sampled) found in b
    if not a or not b: return None
    sh=[a[i:i+20] for i in range(0,min(len(a),3000)-20,50)]
    return sum(s in b for s in sh)/max(1,len(sh))
random.seed(42)
def overlap(name,items):
    items=random.sample(items,min(200,len(items)))
    hit=0; sims=[]
    for cn,txt in items:
        k=norm(cn)
        if k in prec:
            hit+=1
            if txt: 
                s=max(textsim(nt(txt),p) or 0 for p in prec[k]); sims.append(s)
    hs=sum(1 for s in sims if s>=0.8)
    print(f'OVERLAP {name}: sampled={len(items)} caseno_hit={hit} ({hit/len(items):.1%}) text_checked={len(sims)} text_sim>=0.8: {hs} mean_sim={sum(sims)/max(1,len(sims)):.2f}')
prov=json.load(open('z115.json.prov'))
grp=collections.defaultdict(list)
for f,z in prov.items(): grp[os.path.basename(z[0])].append(f)
# 115 labels
sbl_by=collections.Counter(); sbl_chars=collections.Counter(); sbl_kw=collections.Counter(); sbl_items=collections.defaultdict(list)
for f in grp['SbL.zip']:
    o=json.load(open(os.path.join(D115,f)))
    kind=o.get('사건종류명') or ('심결례:'+str(o.get('재결청')))
    if '이유' in o: kind='심결례(행정심판)'
    txt=''.join(str(o.get(k) or '') for k in ['판시사항','판결요지','참조조문','참조판례','판례내용','재결요지','주문','청구취지','이유'])
    sbl_by[kind]+=1; sbl_chars[kind]+=len(txt); sbl_kw[kind]+=bool(KW.search(txt))
    if '판례내용' in o: sbl_items['판례'].append((o['사건번호'],o['판례내용']))
print('SbL by kind:'); [print(f'  {k}: n={v} chars={sbl_chars[k]} crimkw={sbl_kw[k]/v:.2f}') for k,v in sbl_by.most_common()]
overlap('115 SbL 판례(full text)',sbl_items['판례'])
lab_stats={}; crimlab=[]; alllab=[]
for g in sorted(grp):
    if g[:3] not in ('TL_','VL_'): continue
    n=0; ch=0; kw=0
    for f in grp[g]:
        o=json.load(open(os.path.join(D115,f)))
        t=o['jdgmn']+''.join(q['question'] for q in o['jdgmnInfo'])+''.join(s['summ_contxt']+s['summ_pass'] for s in o['Summary'])+o['Reference_info'].get('reference_rules','')
        n+=1; ch+=len(t); kw+=bool(KW.search(t+o['info']['caseNm']))
        it=(o['info']['caseNo'],None)
        alllab.append(it)
        if '형사' in g: crimlab.append(it)
    print(f'LAB {g}: n={n} chars={ch} crimkw={kw/n:.2f}')
overlap('115 TL/VL labels (all)',[x for x in alllab if not re.match(r'^\d{3,4}-\d+$',x[0])])
overlap('115 TL/VL labels (형사A/B)',crimlab)
# Other QA
oq=collections.Counter(); ochars=0; okw=0; n=0
for f in grp['Other.zip']:
    o=json.load(open(os.path.join(D115,f))); n+=1
    a=o['answer'].strip(); oq[a[:6]]+=1
    ochars+=sum(len(o.get(k) or '') for k in ['title','question','answer','commentary']); okw+=bool(KW.search(o['question']+o['commentary']+(o.get('reference_rules') or '')))
print('Other QA n',n,'chars',ochars,'crimkw',okw/n); print(' answer prefixes',oq.most_common(15))
rr=collections.Counter()
for f in grp['Other.zip']:
    o=json.load(open(os.path.join(D115,f))); 
    for r in (o.get('reference_rules') or '').split('/'): rr[r.split(' 제')[0].strip()]+=1
print(' top laws in Other QA', rr.most_common(25))
# 019
p19=json.load(open('z019.json.prov')); z=json.load(open('z019.json')); sub={os.path.basename(n):n for v in z.values() for n,_,_ in v}
st=collections.Counter(); items=[]; df=collections.Counter()
for f,zz in p19.items():
    g=os.path.basename(zz[0]); o=json.load(open(os.path.join(D019,f)))
    if '판결문' in g:
        fld=sub[f].split('/')[-3]
        t=''.join(''.join(o[s][k]) if isinstance(o[s][k],list) else str(o[s][k]) for s in ['disposal','mentionedItems','assrs','facts','dcss','close'] for k in o[s])
        st[(g[:2],fld,'n')]+=1; st[(g[:2],fld,'chars')]+=len(t); st[(g[:2],fld,'kw')]+=bool(KW.search(t))
        items.append((o['info']['caseNo'],''.join(o['facts']['bsisFacts'])))
        if fld=='02.형사': df[(o['disposal']['disposalform'],o['disposal']['disposalcontent'][0][:25] if o['disposal']['disposalcontent'] else '')]+=1
    else:
        t=''.join(o.get('clauseArticle',[]))+''.join(o.get('comProvision',[]))+''.join(o.get('illdcssBasiss',[]))+''.join(o.get('relateLaword',[]))
        st[(g[:2],'약관','n')]+=1; st[(g[:2],'약관','chars')]+=len(t)
for k,v in sorted(st.items()): print('019',k,v)
dfc=collections.Counter()
for (a,b),v in df.items(): dfc[a]+=v
print('019 형사 disposalform codes',dfc.most_common()); 
for a in [x for x,_ in dfc.most_common(8)]: print('  ',a,[b for (aa,b),v in df.most_common() if aa==a][:3])
overlap('019 판결문 (caseNo; text=bsisFacts vs 판례내용)',items)
# 114
p14=json.load(open('z114.json.prov')); items=[]; st=collections.Counter()
for f,zz in p14.items():
    g=os.path.basename(zz[0]); o=json.load(open(os.path.join(D114,f)))
    if 'text' in o: st[('SbL','n')]+=1; st[('SbL','chars')]+=len(o['text']); continue
    if not isinstance(o,dict) or 'info' not in o: st[('other_schema','n')]+=1; continue
    pc=o['info']['Precedent']['PrecedentContent'] or ''
    k=g[:2] if g[:2] in('TL','VL') else 'Other'
    st[(k,'n')]+=1; st[(k,'chars')]+=len(pc); st[(k,'triples')]+=len(o['Triple']); st[(k,'triple_chars')]+=sum(len(str(t['Subject']))+len(str(t['Predicate']))+len(str(t['Object'])) for t in o['Triple'])
    st[(k,'kw')]+=bool(KW.search(pc))
    if o['info']['DocType']=='판결문' and o['info']['Precedent']['PrecedentNum']: items.append((o['info']['Precedent']['PrecedentNum'],pc))
for k,v in sorted(st.items()): print('114',k,v)
overlap('114 판결문 (PrecedentNum)',items)
