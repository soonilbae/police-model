import json,sys,os,collections
C=sys.argv[1]; prov=json.load(open('z019.json.prov')); z=json.load(open('z019.json'))
sub={}
for k,v in z.items():
    for n,_,_ in v: sub[os.path.basename(n)]=n
by=collections.defaultdict(list)
for f,zz in prov.items(): by[os.path.basename(zz[0])].append(f)
cnt=collections.Counter()
for g in ['TL_2.약관.zip','VL_2.약관.zip']:
    for f in by[g]:
        o=json.load(open(os.path.join(C,f)))
        cnt[(g[:2],o['clauseField'],o['dvAntageous'],o.get('unfavorableProvision'),o.get('ftcCnclsns'),sub[f].split('/')[-2])]+=1
for k,v in sorted(cnt.items(),key=lambda x:-x[1])[:40]: print(v,k)
for g in ['TL_2.약관.zip']:
    for f in sorted(by[g])[:1]+[x for x in sorted(by[g]) if '불리' in sub[x]][:1]:
        print('====',f,json.dumps(json.load(open(os.path.join(C,f))),ensure_ascii=False)[:1200])
fc=collections.Counter()
for g in ['TL_1.판결문.zip','VL_1.판결문.zip']:
    for f in by[g]:
        o=json.load(open(os.path.join(C,f))); i=o['info']; fc[(g[:2],i['caseField'],i['detailField'],i['trailField'])]+=1
for k,v in sorted(fc.items()): print(v,k)
f=[x for x in sorted(by['TL_1.판결문.zip']) if '/02.형사/' in sub[x]][5]
print('====',f,json.dumps(json.load(open(os.path.join(C,f))),ensure_ascii=False)[:2000])
