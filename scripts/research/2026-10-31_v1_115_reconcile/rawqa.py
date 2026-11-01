import os,json,collections
r2='/DATA/police-model/corpus/lawcorpus/법률-규정_텍스트_분석_데이터_고도화_상황에_따른_판례_데이터'
ch=collections.Counter(); n=collections.Counter()
def L(x):
    if x is None: return 0
    if isinstance(x,str): return len(x)
    if isinstance(x,list): return sum(L(i) for i in x)
    if isinstance(x,dict): return sum(L(v) for v in x.values())
    return len(str(x))
for f in os.listdir(r2):
    if f.startswith('SbL_'): continue
    d=json.load(open(os.path.join(r2,f),encoding='utf-8'))
    if f.startswith('Other_QA'):
        n['other']+=1
        for k,v in d.items(): ch[('other',k)]+=L(v)
    else:
        n['issue']+=1
        for k,v in d.items():
            if k=='jdgmnInfo':
                for it in v:
                    for kk,vv in it.items(): ch[('issue','jdgmnInfo.'+kk)]+=L(vv)
            elif k=='Summary':
                for it in v:
                    for kk,vv in it.items(): ch[('issue','Summary.'+kk)]+=L(vv)
            else: ch[('issue',k)]+=L(v)
print(n)
for k,v in sorted(ch.items(), key=lambda x:-x[1]): print(k,v)
