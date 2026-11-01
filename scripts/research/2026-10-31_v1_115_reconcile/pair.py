import os,json,io,glob,re,collections,unicodedata,zstandard,html
def sec(t,name):
    m=re.search(r'^## '+name+r'\n\n(.*?)(?=^## |\Z)',t,re.M|re.S); return m.group(1).strip() if m else None
norm=lambda s: re.sub(r'[\s【】#]+','',unicodedata.normalize('NFKC',html.unescape(s))) if s else s
v2={}
for p in sorted(glob.glob('/DATA/police-model/output/ingest/aihub-115-text/39ef859b5727/documents/*.zst')):
    with open(p,'rb') as f:
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f),encoding='utf-8'):
            d=json.loads(l)
            if d['metadata']['doc_kind']!='p115_precedent': continue
            s=d['metadata']['src']
            v2[str(s['판례일련번호'])]=(norm(sec(d['text'],'판례내용')), len(sec(d['text'],'판례내용') or ''), s['사건번호'])
root='/DATA/artifacts/data/material/clean/precedent_aihub_legal_analysis/raw/precedent_aihub_legal_analysis/unpacked'
root=os.path.join(root,os.listdir(root)[0])
res=collections.Counter(); lens=collections.Counter(); ex=[]
for dp,dn,fn in os.walk(root):
    for f in sorted(fn):
        for l in open(os.path.join(dp,f),encoding='utf-8'):
            d=json.loads(l); t=d['text']; o=unicodedata.normalize('NFC',d['origin'])
            grp='SbL' if 'Sublabel' in o else 'TSVS'
            m=re.search(r'ID=(\d+)&',t)
            if not m: res[(grp,'noid')]+=1; continue
            i=m.group(1)
            if i not in v2: res[(grp,'id_absent_v2')]+=1; continue
            b=sec(t,'판례내용'); nb=norm(b); n2=v2[i][0]
            if nb==n2: r='same_body'
            elif nb and n2 and (nb in n2 or n2 in nb): r='contained'
            else: r='differs'
            res[(grp,r)]+=1
            lens[(grp,r)]+=len(b)
            if grp=='TSVS' and r=='differs' and len(ex)<3: ex.append((i,v2[i][2],len(b),v2[i][1]))
for k in sorted(res): print(k,res[k])
print(ex)
