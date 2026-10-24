import json,os,re,collections,random
L='/DATA/police-model/corpus/lawcorpus/'
D115=L+'법률-규정_텍스트_분석_데이터_고도화_상황에_따른_판례_데이터'; D019=L+'법률_규정_텍스트_분석_데이터'
def norm(cn):
    cn=re.sub(r'\(.*?\)','',cn or ''); cn=re.sub(r'[\s\-]','',cn)
    m=re.search(r'(\d{2,4})([가-힣]{1,4})(\d+)',cn); return m.group(1)+m.group(2)+m.group(3) if m else cn
prov=json.load(open('z115.json.prov')); grp=collections.defaultdict(list)
for f,z in prov.items(): grp[os.path.basename(z[0])].append(f)
tl=set(); vl=set(); agree=collections.Counter(); exs=collections.defaultdict(list)
random.seed(3)
for g,fs in grp.items():
    if g[:3] not in('TL_','VL_'): continue
    for f in fs:
        o=json.load(open(os.path.join(D115,f))); k=norm(o['info']['caseNo'])
        (tl if g.startswith('TL') else vl).add(k)
        j=o['jdgmn']
        if len(o['jdgmnInfo'])==1:
            a=o['jdgmnInfo'][0]['answer']
            m='적극' if '(적극)' in j and '(소극)' not in j else '소극' if '(소극)' in j and '(적극)' not in j else 'none'
            agree[(m,a)]+=1
        if ('형사' in g or '05.행정' in g) and len(exs[g[:2]+g[5:]])<2 and random.random()<0.01:
            exs[g[:2]+g[5:]].append((o['info']['caseTitle'],o['jdgmnInfo'][0]['question'][:160],o['jdgmnInfo'][0]['answer'],o['Summary'][0]['summ_pass'][:120],o['Reference_info']['reference_rules'][:80],o['Class_info']))
print('115 TL caseno',len(tl),'VL',len(vl),'VL∩TL',len(tl&vl))
print('적극/소극 vs answer',agree.most_common())
for k,v in exs.items():
    for e in v: print('EX',k,json.dumps(e,ensure_ascii=False))
sbl=set(norm(f[4:-5]) for f in grp['SbL.zip'])
print('VL caseno in SbL',len(vl&sbl))
p19=json.load(open('z019.json.prov')); t19=set(); v19=set()
for f,z in p19.items():
    if '판결문' in z[0]:
        o=json.load(open(os.path.join(D019,f))); (t19 if 'TL_' in z[0] else v19).add(norm(o['info']['caseNo']))
print('019 TL',len(t19),'VL',len(v19),'019VL∩019TL',len(v19&t19),'019VL∩115(TL|SbL)',len(v19&(tl|sbl)),'115VL∩019TL',len(vl&t19))
# Other QA dup & examples
qs=collections.Counter(); ex=[]
for f in grp['Other.zip']:
    o=json.load(open(os.path.join(D115,f))); qs[o['question']]+=1
    if ('도로교통' in (o['reference_rules'] or '') or '형법' in (o['reference_rules'] or '')) and len(ex)<3: ex.append((o['question'][:150],o['answer'][:80],o['reference_rules']))
print('Other dup questions',sum(v-1 for v in qs.values() if v>1)); [print('EXQA',json.dumps(e,ensure_ascii=False)) for e in ex]
# 019 약관 examples + 019 형사 example
z=json.load(open('z019.json')); sub={os.path.basename(n):n for v in z.values() for n,_,_ in v}
c=0
for f,zz in sorted(p19.items()):
    if '약관' in zz[0] and c<2 and ('유리' in sub[f])==(c==0):
        o=json.load(open(os.path.join(D019,f))); print('EX약관',sub[f].split('/')[-2],json.dumps({k:(o[k][0][:150] if isinstance(o[k],list) and o[k] else o[k]) for k in o},ensure_ascii=False)); c+=1
