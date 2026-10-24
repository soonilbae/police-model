import sys,json,os,collections,random
prov=json.load(open(sys.argv[1])); corpus=sys.argv[2]; maxper=int(sys.argv[3]) if len(sys.argv)>3 else 10**9
groups=collections.defaultdict(list)
for f,z in prov.items():
    if isinstance(z,list): groups[os.path.basename(z[0])].append(f)
def walk(o,path,st):
    if isinstance(o,dict):
        for k,v in o.items(): walk(v,path+'.'+k,st)
    elif isinstance(o,list):
        st[path+'[]']['n']+=1; st[path+'[]']['len']+=len(o)
        for v in o: walk(v,path+'[]',st)
    else:
        s=st[path]; s['n']+=1
        if isinstance(o,str): s['chars']+=len(o); s['empty']+= (o.strip()=='')
        elif o is None: s['null']+=1
        else: s['other']+=1
random.seed(0)
for g in sorted(groups):
    fs=groups[g]; samp=fs if len(fs)<=maxper else random.sample(fs,maxper)
    st=collections.defaultdict(collections.Counter)
    bad=0
    for f in samp:
        try: o=json.load(open(os.path.join(corpus,f),encoding='utf-8-sig'))
        except Exception as e: bad+=1; continue
        walk(o,'',st)
    print(f'##### {g}: files={len(fs)} profiled={len(samp)} badjson={bad}')
    for p,s in st.items():
        print(f'  {p:60s} n={s["n"]} chars={s["chars"]} empty={s["empty"]} null={s["null"]} len={s["len"]}')
