# usage: ana_hs.py <corpus_dir> <split.json> <prefix HS|HJ> <out_prefix>
import json,sys,os,re,collections,statistics,random
d,sj,pre,outp=sys.argv[1:5]
sm=json.load(open(sj))
TY={'B':'법령','P':'판결문','K':'결정례','H':'해석례'}
st=collections.defaultdict(lambda: collections.Counter())
lens=collections.defaultdict(lambda: {'in':[],'out':[]})
instr=collections.defaultdict(collections.Counter)
qs=collections.defaultdict(collections.Counter); outs=collections.defaultdict(collections.Counter)
docs=collections.defaultdict(set); docsplit=collections.defaultdict(lambda: collections.defaultdict(set))
infoKeys=collections.Counter(); labelKeys=collections.Counter()
ex=collections.defaultdict(list); caseNums={}; stype=collections.defaultdict(collections.Counter)
pat=collections.defaultdict(collections.Counter)
casetype=collections.Counter()
for f in sorted(os.listdir(d)):
    m=re.match(rf'{pre}_([BPKH])_(\d+)_(QA|SUM)_(\d+)\.json',f)
    if not m: print('odd',f); continue
    t,docid,task,_=m.groups(); key=(TY[t],task); split=sm[f][0]
    j=json.load(open(os.path.join(d,f),encoding='utf-8'))
    info=j['info']; lab=j['label']
    infoKeys.update(info.keys()); labelKeys.update(lab.keys())
    st[key][split]+=1
    i=lab.get('input','') or ''; o=lab.get('output','') or ''
    lens[key]['in'].append(len(i)); lens[key]['out'].append(len(o))
    instr[key][lab.get('instruction','')]+=1
    qs[key][i]+=1; outs[key][o]+=1
    did=info.get('precedId') or info.get('lawId') or info.get('decisionId') or info.get('interpId') or docid
    docs[key].add(docid); docsplit[TY[t]][split].add(docid)
    stype[key][info.get('sentenceType')]+=1
    if t=='P': caseNums[docid]=(info.get('caseNum'),info.get('courtName'),info.get('caseTypeName')); casetype[info.get('caseTypeName')]+=1
    if t=='K' and docid not in caseNums: caseNums['K'+docid]=(info.get('caseNum') or info.get('caseNo'),'K',None)
    # patterns
    if re.search(r'[①②③④⑤]|다음 중|보기',i): pat[key]['mcq_like_q']+=1
    if re.match(r'\s*(예|아니(오|요)|네|그렇습니다|맞습니다)[,.\s]',o): pat[key]['yesno_start']+=1
    if re.search(r'(인가요|입니까|되나요|있나요|습니까)\?\s*$',i) and re.search(r'(여부|해당하|가능)',i): pat[key]['yn_question']+=1
    if re.search(r'제\d+조',o): pat[key]['out_has_article']+=1
    if re.search(r'제\d+조',i): pat[key]['in_has_article']+=1
    if len(o)<=30: pat[key]['out<=30ch']+=1
    if o and not re.search(r'[.다요]\s*$',o): pat[key]['out_not_end_punct']+=1
    if re.search(r'[○OＯ]{1,}|[A-Z]{1}\s*\(|甲|乙',o+i): pat[key]['mask_symbols']+=1
    if len(ex[key])<300: ex[key].append((f,info,lab))
res={}
for key in sorted(st):
    L=lens[key]
    def q(a):
        a=sorted(a); n=len(a)
        return dict(mean=round(sum(a)/n,1),p10=a[n//10],p50=a[n//2],p90=a[n*9//10],max=a[-1],sum=sum(a)) if n else {}
    nq=sum(qs[key].values())
    res['/'.join(key)]=dict(split=dict(st[key]),n=sum(st[key].values()),docs=len(docs[key]),inlen=q(L['in']),outlen=q(L['out']),
        n_instr=len(instr[key]),top_instr=instr[key].most_common(6),dup_q=nq-len(qs[key]),dup_out=nq-len(outs[key]),
        top_q=[x for x in qs[key].most_common(5)],sentType=dict(stype[key]),pat=dict(pat[key]))
print('infoKeys',infoKeys); print('labelKeys',labelKeys); print('casetype',casetype)
for k,v in res.items():
    print('=====',k); 
    for kk,vv in v.items(): print(' ',kk,vv)
# doc overlap between train and val per type
for t,s in docsplit.items():
    print('doc overlap train/val',t,len(s['Training']),len(s['Validation']),len(s['Training']&s['Validation']))
json.dump(caseNums,open(outp+'_cases.json','w'),ensure_ascii=False)
random.seed(1)
with open(outp+'_examples.txt','w') as w:
    for key,l in ex.items():
        for f,info,lab in random.sample(l,min(4,len(l))):
            w.write(f"### {key} {f} {json.dumps(info,ensure_ascii=False)[:300]}\nINSTR: {lab.get('instruction')}\nQ: {lab.get('input','')[:250]}\nA: {lab.get('output','')[:300]}\n\n")
