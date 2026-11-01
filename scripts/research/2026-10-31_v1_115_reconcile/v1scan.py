import os,json,re,collections,unicodedata,sys
root='/DATA/artifacts/data/material/clean/precedent_aihub_legal_analysis/raw/precedent_aihub_legal_analysis/unpacked'
root=os.path.join(root,os.listdir(root)[0])
cat=collections.Counter(); chars=collections.Counter(); sec=collections.Counter(); secn=collections.Counter()
out=open('v1_docs.tsv','w'); kinds=collections.Counter(); first=collections.Counter()
HEAD=re.compile(r'^## (.+)$',re.M)
n=0
for dp,dn,fn in os.walk(root):
    for f in sorted(fn):
        for l in open(os.path.join(dp,f),encoding='utf-8'):
            d=json.loads(l); t=d['text']; n+=1
            o=unicodedata.normalize('NFC',d['origin'])
            m=re.search(r'/(Training|Validation|Sublabel)/(?:01\.원천데이터/([TV]S_\d\.[^_/]+)|SbL/(\d\.[^/]+))',o)
            k=(m.group(1)+'/'+(m.group(2) or m.group(3))) if m else 'other:'+o[:80]
            cat[k]+=1; chars[k]+=len(t)
            parts=re.split(r'^(?=## )',t,flags=re.M)
            hs=[]
            for p in parts:
                mm=re.match(r'## (.+)\n',p)
                if mm: sec[mm.group(1)]+=len(p); secn[mm.group(1)]+=1; hs.append(mm.group(1))
            kinds[tuple(hs)]+=1
            idm=re.search(r'ID=(\d+)&type=(\w+)',t)
            cn=re.search(r'^## 사건번호\n\n(.+)$',t,re.M)
            out.write(f"{d['doc_id']}\t{k}\t{len(t)}\t{idm.group(2) if idm else ''}\t{idm.group(1) if idm else ''}\t{cn.group(1) if cn else ''}\n")
print(n)
for k in sorted(cat): print(k,cat[k],chars[k])
print(sum(cat.values()),sum(chars.values()))
print('SEC'); 
for k,v in sec.most_common(): print(k,secn[k],v)
print('KINDS',len(kinds)); 
for k,v in kinds.most_common(8): print(v,k)
