import zipfile,sys,os,collections,json
root=sys.argv[1]
out={}
for dp,dn,fn in os.walk(root):
    for f in sorted(fn):
        p=os.path.join(dp,f)
        if f.endswith('.zip'):
            try:
                z=zipfile.ZipFile(p)
                names=[i.filename for i in z.infolist() if not i.is_dir()]
                ext=collections.Counter(os.path.splitext(n)[1] for n in names)
                usz=sum(i.file_size for i in z.infolist())
                print(f"{os.path.relpath(p,root)}\t{len(names)}\t{dict(ext)}\t{usz/1e6:.1f}MB\t{names[:2]}")
            except Exception as e: print(p,'ERR',e)
# also non-zip dirs
for dp,dn,fn in os.walk(root):
    nz=[f for f in fn if not f.endswith('.zip')]
    if nz: print('DIR',os.path.relpath(dp,root),len(nz),nz[:2])
