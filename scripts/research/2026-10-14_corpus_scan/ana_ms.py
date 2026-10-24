import json,sys,os,re,collections,random
d,sj,outp=sys.argv[1:4]
sm=json.load(open(sj))
st=collections.defaultdict(collections.Counter); L=collections.defaultdict(lambda:{'in':[],'out':[],'src':[]})
ic=collections.defaultdict(collections.Counter); qs=collections.defaultdict(collections.Counter)
docs=collections.defaultdict(dict); docsplit=collections.defaultdict(lambda: collections.defaultdict(set))
pat=collections.defaultdict(collections.Counter); ex=collections.defaultdict(list)
infok=collections.defaultdict(collections.Counter); court=collections.Counter(); casetype=collections.Counter()
for f in sorted(os.listdir(d)):
    m=re.match(r'민사법_(\S+?)_(질의응답|요약)_(\d+)\.json',f); typ,task,_=m.groups(); key=(typ,task); split=sm[f][0]
    j=json.load(open(os.path.join(d,f),encoding='utf-8')); info=j['info']; t=j['taskinfo']
    infok[typ].update(info.keys())
    st[key][split]+=1
    s=t.get('sentences'); src=''.join(s) if isinstance(s,list) else (s or '')
    i=t.get('input') or ''; o=t.get('output') or ''
    L[key]['in'].append(len(i)); L[key]['out'].append(len(o)); L[key]['src'].append(len(src))
    ic[key][t.get('instruction_case')]+=1; qs[key][i]+=1
    did=info.get('doc_id') or info.get('statute_name')
    docs[typ][did]=len(src) if len(src)>docs[typ].get(did,0) else docs[typ].get(did,0)
    docsplit[typ][split].add(did)
    if typ=='판결문': court[info.get('normalized_court')]+=1; casetype[info.get('casetype')]+=1
    if re.search(r'[①②③④⑤]|다음 중',i): pat[key]['mcq_like']+=1
    if re.search(r'제\d+조',o): pat[key]['out_article']+=1
    if re.match(r'\s*(예|아니(오|요)|네)[,.\s]',o): pat[key]['yesno_start']+=1
    if o and not re.search(r'[.다요]\s*$',o): pat[key]['out_not_end']+=1
    if re.search(r'\b[A-Z]\b|○',src): pat[key]['src_mask_letter_or_circle']+=1
    if len(ex[key])<300: ex[key].append((f,info,t,src))
def q(a):
    a=sorted(a); n=len(a); return dict(mean=round(sum(a)/n,1),p10=a[n//10],p50=a[n//2],p90=a[n*9//10],max=a[-1],sum=sum(a))
for key in sorted(st):
    n=sum(st[key].values())
    print('=====',key,dict(st[key]),'n',n)
    for k in 'in','out','src': print('  ',k,q(L[key][k]))
    print('   instr_case',ic[key].most_common()); print('   dup_q',n-len(qs[key]),qs[key].most_common(3)); print('   pat',dict(pat[key]))
for typ in docs:
    print('DOC',typ,'unique',len(docs[typ]),'unique src chars',sum(docs[typ].values()),'train/val/overlap',len(docsplit[typ]['Training']),len(docsplit[typ]['Validation']),len(docsplit[typ]['Training']&docsplit[typ]['Validation']))
    print('  infokeys',dict(infok[typ]))
print('court',court.most_common(12)); print('casetype',casetype)
json.dump({k:list(v.keys()) for k,v in docs.items()},open(outp+'_docs.json','w'),ensure_ascii=False)
random.seed(1)
with open(outp+'_examples.txt','w') as w:
    for key,l in ex.items():
        for f,info,t,src in random.sample(l,min(4,len(l))):
            w.write(f"### {key} {f} {json.dumps(info,ensure_ascii=False)[:250]}\nCASE: {t.get('instruction_case')} | {t.get('instruction')}\nSRC: {src[:200]}\nQ: {(t.get('input') or '')[:250]}\nA: {(t.get('output') or '')[:300]}\n\n")
