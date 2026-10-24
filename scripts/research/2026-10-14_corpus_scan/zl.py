import zipfile,sys,collections
for p in sys.argv[1:]:
    z=zipfile.ZipFile(p); il=z.infolist()
    ext=collections.Counter(i.filename.rsplit('.',1)[-1] for i in il if not i.is_dir())
    tot=sum(i.file_size for i in il)
    names=[i.filename for i in il if not i.is_dir()]
    print(p.split('/')[-1],len(names),ext,tot,names[:2])
    if names and len(names)<5000:
        n=names[0]; 
        try: print('   HEAD',z.read(n)[:300].decode('utf-8','replace').replace('\n',' '))
        except Exception as e: print(e)
