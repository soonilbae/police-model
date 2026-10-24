import sys,json,os,zlib,collections,re,struct
zl=json.load(open(sys.argv[1])); corpus=sys.argv[2]; extra=sys.argv[3:]  # extra: zipname=localscanfile
idx=collections.defaultdict(list)
for z,names in zl.items():
    for n,s,c in names:
        idx[os.path.basename(n)].append((z,c,s))
for e in extra:
    zn,p=e.split('=',1)
    d=open(p,'rb').read()
    for m in re.finditer(b'PK\x03\x04',d):
        o=m.start()
        try:
            ver,flag,meth,t,dt,crc,cs,us,nl,el=struct.unpack('<HHHHHIIIHH',d[o+4:o+30])
            n=d[o+30:o+30+nl].decode('utf-8' if flag&0x800 else 'cp949')
            if n.endswith('.json'): idx[os.path.basename(n)].append((zn,None,None))
        except Exception: pass
cnt=collections.Counter(); amb=collections.Counter(); out={}
for f in os.listdir(corpus):
    p=os.path.join(corpus,f)
    pref=''
    b=f
    m=re.match(r'^(SbL|Other)_(.*)$',f)
    cands=idx.get(f,[])
    if not cands and m: cands=[x for x in idx.get(m.group(2),[]) if m.group(1) in x[0]]
    if not cands: cnt['NOMATCH']+=1; out[f]='NOMATCH'; continue
    c=zlib.crc32(open(p,'rb').read())&0xffffffff
    hit=[x for x in cands if x[1]==c]
    if not hit: hit=[x for x in cands if x[1] is None]
    if not hit: cnt['CRCMISMATCH:'+'|'.join(sorted(set(x[0].split('/')[-1] for x in cands)))]+=1; out[f]='MISMATCH'; continue
    zs=sorted(set(x[0] for x in hit))
    key=os.path.basename(zs[0]) if len(zs)==1 else 'MULTI:'+'|'.join(os.path.basename(z) for z in zs)
    cnt[key]+=1; out[f]=zs
for k,v in sorted(cnt.items()): print(v,k)
# zip members not in corpus
present=set(out)
miss=collections.Counter()
for z,names in zl.items():
    for n,s,c in names:
        b=os.path.basename(n)
        if b not in present and ('SbL_'+b) not in present and ('Other_'+b) not in present: miss[z.split('/')[-1]]+=1
print('--- zip members absent from corpus:'); [print(v,k) for k,v in sorted(miss.items())]
json.dump(out,open(sys.argv[1]+'.prov','w'),ensure_ascii=False)
