import os,hashlib,sys,json,unicodedata
v1=os.path.join('/DATA/artifacts/raw/precedent_aihub_legal_analysis/unpacked'); v1=os.path.join(v1,os.listdir(v1)[0]); v1=os.path.join(v1,os.listdir(v1)[0])
v2='/DATA/police-model/corpus/lawcorpus/법률-규정_텍스트_분석_데이터_고도화_상황에_따른_판례_데이터'
out=open('/DATA/police-model/work/ingest-v1cmp/sha.tsv','w')
for dp,dn,fn in os.walk(v1):
    rel=os.path.relpath(dp,v1).split('/'); cat='v1:'+'/'.join(rel[:3])
    for f in fn:
        p=os.path.join(dp,f)
        out.write(f"{cat}\t{hashlib.sha256(open(p,'rb').read()).hexdigest()}\t{unicodedata.normalize('NFC',f)}\t{os.path.getsize(p)}\n")
for f in os.listdir(v2):
    p=os.path.join(v2,f)
    cat='v2:SbL' if f.startswith('SbL_') else 'v2:Other' if f.startswith('Other_QA') else 'v2:caseQA'
    out.write(f"{cat}\t{hashlib.sha256(open(p,'rb').read()).hexdigest()}\t{unicodedata.normalize('NFC',f)}\t{os.path.getsize(p)}\n")
