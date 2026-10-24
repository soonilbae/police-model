import json,os,sys,collections,zlib
zl=json.load(open('z115.json')); prov=json.load(open('z115.json.prov')); C=sys.argv[1]
ts={}; 
for z,names in zl.items():
    zb=os.path.basename(z)
    if zb.startswith(('TS_','VS_')):
        for n,s,c in names: ts.setdefault(os.path.basename(n),[]).append((zb,c))
sbl={n,s,c} if False else {}
for n,s,c in zl['3.개방데이터/1.데이터/Sublabel/SbL.zip']: sbl.setdefault(os.path.basename(n),[]).append((n,c))
print('SbL members',sum(len(v) for v in sbl.values()),'unique basenames',len(sbl))
print('SbL subdirs',collections.Counter(n.split('/')[1] for v in sbl.values() for n,c in v))
lab={f:os.path.basename(z[0]) for f,z in prov.items() if isinstance(z,list) and os.path.basename(z[0])[:3] in('TL_','VL_')}
print('labels',len(lab),'labels with TS/VS source',sum(f in ts for f in lab),'labels with SbL name',sum(f in sbl for f in lab))
same=0;diff=0
for f,v in ts.items():
    if f in sbl:
        if any(c==c2 for _,c in v for _,c2 in sbl[f]): same+=1
        else: diff+=1
print('TS/VS basenames',len(ts),'in SbL identical',same,'name-only',diff,'TS not in SbL',sum(f not in sbl for f in ts))
# class/instance/answers
cls=collections.Counter(); ans=collections.Counter(); ct=collections.Counter(); nq=collections.Counter()
for f,g in lab.items():
    o=json.load(open(os.path.join(C,f)))
    ci=o.get('Class_info',{})
    cls[(g[:2],ci.get('class_name'),ci.get('instance_name'))]+=1
    for q in o.get('jdgmnInfo',[]): ans[q.get('answer')]+=1
    ct[o['info'].get('courtType')]+=1; nq[len(o.get('jdgmnInfo',[]))]+=1
print('answers',ans.most_common(10)); print('courtType',ct.most_common()); print('nq',nq.most_common())
for k,v in sorted(cls.items(),key=lambda x:-x[1])[:60]: print(v,k)
