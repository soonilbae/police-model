import os,json,re,unicodedata
root='/DATA/artifacts/data/material/clean/precedent_aihub_legal_analysis/raw/precedent_aihub_legal_analysis/unpacked'
root=os.path.join(root,os.listdir(root)[0])
M={'사건번호','선고일자','법원명','사건종류명','사건종류코드','판결유형','선고','판례상세링크'}
tot=0; n=0; title=0; other=0
for dp,dn,fn in os.walk(root):
    for f in sorted(fn):
        for l in open(os.path.join(dp,f),encoding='utf-8'):
            d=json.loads(l)
            if 'Sublabel' not in unicodedata.normalize('NFC',d['origin']): continue
            t=d['text']; n+=1
            for p in re.split(r'^(?=## |# )',t,flags=re.M):
                m=re.match(r'## (.+)\n',p)
                if m and m.group(1) in M: tot+=len(p)
                elif p.startswith('# ') and not p.startswith('## '): title+=len(p)
print(n,tot,title)
