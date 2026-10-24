import json,sys,os,collections
C=sys.argv[1]; prov=json.load(open('z114.json.prov'))
by=collections.defaultdict(list)
for f,z in prov.items():
    if isinstance(z,list): by[os.path.basename(z[0])].append(f)
for g in ['TL_국세기본법_판결문.zip','TL_부가가치세_결정문.zip','Other.zip','SbL.zip']:
    f=sorted(by[g])[0]; o=json.load(open(os.path.join(C,f)))
    print('=====',g,f)
    if 'text' in o: print(o['text'][:400]); continue
    print(json.dumps(o['info'],ensure_ascii=False)[:700])
    print('Entities:',json.dumps(o['Entities'][:4],ensure_ascii=False)[:500])
    print('Triples:'); [print('  ',json.dumps(t,ensure_ascii=False)[:300]) for t in o['Triple'][:6]]
# predicate distribution
pc=collections.Counter(); dt=collections.Counter(); sl=collections.Counter()
for g,fs in by.items():
    if g=='SbL.zip': continue
    for f in fs[:400]:
        o=json.load(open(os.path.join(C,f)))
        for t in o['Triple']: pc[t['Predicate']]+=1; dt[(t['Subject_data_type'],t['Object_data_type'])]+=1
print(pc.most_common(40)); print(dt.most_common(15))
