import json,sys,os,hashlib,collections
d=sys.argv[1]; seen=set(); cseen=set(); dup=0; dupch=0; cdup=0; n=0; cn=0; bypre=collections.Counter()
for fn in sorted(os.listdir(d)):
    for r in json.load(open(os.path.join(d,fn))):
        t=''.join(c['text'] for c in r['contents']); h=hashlib.md5(t.encode()).digest(); n+=1
        if h in seen: dup+=1; dupch+=len(t); bypre[fn[:4]]+=1
        seen.add(h)
        for c in r['contents']:
            cn+=1; h2=hashlib.md5(c['text'].encode()).digest()
            if h2 in cseen: cdup+=1
            cseen.add(h2)
print('exact dup docs',dup,n,'dup chars',dupch,'chunk dups',cdup,cn,bypre)
