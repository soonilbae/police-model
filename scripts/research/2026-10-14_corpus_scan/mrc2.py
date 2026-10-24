import json,sys,os,collections,re
d=sys.argv[1]; docs={}; 
for fn in os.listdir(d):
    for doc in json.load(open(os.path.join(d,fn)))['data']:
        docs.setdefault(doc['doc_id'],(doc['doc_class'].get('code'),doc['doc_source'],' '.join(p['context'] for p in doc['paragraphs']),doc['doc_title']))
cls=collections.Counter(v[0] for v in docs.values()); src=collections.Counter(v[1] for v in docs.values())
ch=sum(len(v[2]) for v in docs.values())
pol=re.compile('경찰|파출소|지구대|치안|112신고|순찰')
ps=[v[3] for v in docs.values() if len(pol.findall(v[2]))>=2]
print('unique docs',len(docs),'unique ctx chars',ch); print(cls.most_common()); print(src.most_common(15)); print('police>=2 hits docs',len(ps),ps[:25])
