import zipfile,os,sys,re,collections,json
raw,lab,pre=sys.argv[1:4]
src=collections.defaultdict(set)
for split in ['Training','Validation']:
    b=os.path.join(raw,'3.개방데이터/1.데이터',split,'01.원천데이터')
    for f in os.listdir(b):
        if f.endswith('.zip'):
            for n in zipfile.ZipFile(os.path.join(b,f)).namelist():
                m=re.search(rf'{pre}_([BPKH])_(\d+)\.csv',n)
                if m: src[m.group(1)].add(m.group(2))
labd=collections.defaultdict(set); longest=(0,None)
for f in os.listdir(lab):
    m=re.match(rf'{pre}_([BPKH])_(\d+)_',f); labd[m.group(1)].add(m.group(2))
    if '_SUM_' in f:
        sz=os.path.getsize(os.path.join(lab,f))
        if sz>longest[0]: longest=(sz,f)
for t in 'BPKH': print(t,'src',len(src[t]),'labeled docs',len(labd[t]),'labeled∩src',len(labd[t]&src[t]),'src-only',len(src[t]-labd[t]))
j=json.load(open(os.path.join(lab,longest[1]))); o=j['label']['output']; print(longest, len(o), o[:200],'...',o[-200:])
