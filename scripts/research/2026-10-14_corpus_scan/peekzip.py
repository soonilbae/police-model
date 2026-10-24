import zipfile,sys
z=zipfile.ZipFile(sys.argv[1]); n=int(sys.argv[3]) if len(sys.argv)>3 else 3000
for i in z.infolist():
    nm=i.filename
    if not (i.flag_bits&0x800):
        try: nm=nm.encode('cp437').decode('cp949')
        except: pass
    if sys.argv[2] in nm:
        print(nm, i.file_size); print(z.read(i).decode('utf-8-sig','replace')[:n]); break
