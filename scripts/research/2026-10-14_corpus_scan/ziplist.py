import zipfile, sys, os, json, collections
root=sys.argv[1]; out=sys.argv[2]
res={}
for dp,dn,fn in os.walk(root):
    for f in fn:
        if not f.endswith('.zip'): continue
        p=os.path.join(dp,f)
        try: z=zipfile.ZipFile(p)
        except Exception as e: print("BAD",p,e); continue
        names=[]
        for i in z.infolist():
            n=i.filename
            if not (i.flag_bits & 0x800):
                try: n=n.encode('cp437').decode('cp949')
                except Exception: pass
            if n.endswith('/'): continue
            names.append((n,i.file_size,i.CRC))
        res[os.path.relpath(p,root)]=names
        exts=collections.Counter(os.path.splitext(n)[1] for n,_,_ in names)
        print(os.path.relpath(p,root), len(names), dict(exts), names[0][0] if names else '')
json.dump(res,open(out,'w'),ensure_ascii=False)
