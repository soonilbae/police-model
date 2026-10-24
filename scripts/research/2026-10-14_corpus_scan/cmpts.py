import zipfile,json,os,sys,random,collections
R=sys.argv[1]; C=sys.argv[2]
random.seed(1); res=collections.Counter(); ex=[]
for dp,_,fn in os.walk(R):
    for f in fn:
        if not f.startswith(('TS_','VS_')): continue
        z=zipfile.ZipFile(os.path.join(dp,f)); infos=z.infolist(); 
        for i in random.sample(infos,min(40,len(infos))):
            b=os.path.basename(i.filename)
            p=os.path.join(C,'SbL_'+b)
            if not os.path.exists(p): res['nosbl']+=1; continue
            a=json.loads(z.read(i).decode('utf-8-sig')); s=json.load(open(p))
            if a==s: res['equal_obj']+=1
            else:
                keys=[k for k in set(a)|set(s) if a.get(k)!=s.get(k)]
                res['diff']+=1; 
                for k in keys: res['diffkey:'+k]+=1
                if len(ex)<3: ex.append((b,keys,[(str(a.get(k))[:150],str(s.get(k))[:150]) for k in keys[:1]]))
print(res); [print(e) for e in ex]
