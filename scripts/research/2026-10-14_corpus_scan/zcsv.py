import zipfile,sys,csv,io
z=zipfile.ZipFile(sys.argv[1]); n=[i for i in z.namelist() if i.endswith('.csv')][int(sys.argv[2])]
t=z.read(n).decode('utf-8-sig','replace'); rows=list(csv.reader(io.StringIO(t)))
print(n,len(rows)); h=rows[0]; print(h)
for r in rows[1:3]:
    for k,v in zip(h,r): print(' ',k,':',v[:160].replace('\n',' '))
