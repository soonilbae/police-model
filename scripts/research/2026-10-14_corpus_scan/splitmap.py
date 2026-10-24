# usage: splitmap.py <raw_dataset_dir> <corpus_dir> <prep_dir> <out.json>
import zipfile,sys,os,json,hashlib,random,collections
raw,corp,prep,out=sys.argv[1:5]
m={}; zips={}
for dp,dn,fn in os.walk(raw):
    for f in fn:
        if f.endswith('.zip') and '라벨링' in dp:
            split='Training' if '/Training/' in dp else 'Validation'
            p=os.path.join(dp,f); z=zipfile.ZipFile(p); zips[f]=p
            for n in z.namelist():
                b=os.path.basename(n)
                if not b: continue
                if b in m: m[b+'#dup']=1
                m[b]=(split,f)
cf=set(os.listdir(corp)); pf=set(os.listdir(prep))
mk=set(k for k in m if not k.endswith('#dup'))
print('zip label files',len(mk),'dupnames',sum(1 for k in m if k.endswith('#dup')))
print('corpus',len(cf),'prep',len(pf),'corpus==prep names',cf==pf,'corpus-zip',len(cf-mk),'zip-corpus',len(mk-cf))
print('split counts in corpus',collections.Counter(m[b][0] for b in cf if b in m))
random.seed(0); samp=random.sample(sorted(cf&mk),100)
same_cp=same_cz=0
zo={}
for b in samp:
    a=hashlib.md5(open(os.path.join(corp,b),'rb').read()).hexdigest()
    c=hashlib.md5(open(os.path.join(prep,b),'rb').read()).hexdigest()
    sp,zn=m[b]
    z=zo.setdefault(zn,zipfile.ZipFile(zips[zn]))
    nm=[n for n in z.namelist() if os.path.basename(n)==b][0]
    d=hashlib.md5(z.read(nm)).hexdigest()
    same_cp+=a==c; same_cz+=a==d
print('md5 sample100 corpus==prep',same_cp,'corpus==zip',same_cz)
json.dump({b:v for b,v in m.items() if not b.endswith('#dup')},open(out,'w'),ensure_ascii=False)
