import os,sys,collections,re,unicodedata
root=os.path.join('/DATA/artifacts/raw/precedent_aihub_legal_analysis/unpacked', os.listdir('/DATA/artifacts/raw/precedent_aihub_legal_analysis/unpacked')[0]); root=os.path.join(root,os.listdir(root)[0])
c=collections.Counter(); b=collections.Counter()
for dp,dn,fn in os.walk(root):
    rel=os.path.relpath(dp,root)
    parts=rel.split('/')
    key='/'.join(parts[:3]) if len(parts)>=3 else rel
    for f in fn:
        c[key]+=1; b[key]+=os.path.getsize(os.path.join(dp,f))
for k in sorted(c): print(k,c[k],b[k])
print(sum(c.values()),sum(b.values()))
r2='/DATA/police-model/corpus/lawcorpus/법률-규정_텍스트_분석_데이터_고도화_상황에_따른_판례_데이터'
n=collections.Counter(); bb=collections.Counter()
for f in os.listdir(r2):
    k='SbL' if f.startswith('SbL_') else 'Other' if f.startswith('Other_QA') else 'caseQA'
    n[k]+=1; bb[k]+=os.path.getsize(os.path.join(r2,f))
print(n,bb)
