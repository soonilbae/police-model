import zipfile,sys,os,csv,io,collections,re
raw=sys.argv[1]
for split in ['Training','Validation']:
    base=os.path.join(raw,'3.개방데이터/1.데이터',split,'01.원천데이터')
    for f in sorted(os.listdir(base)):
        if not f.endswith('.zip'): continue
        try: z=zipfile.ZipFile(os.path.join(base,f))
        except Exception as e: print(split,f,'ERR',e); continue
        n=0; ch=0; secs=collections.Counter(); rows=0; ids=set(); nonjson=0
        for nm in z.namelist():
            if nm.endswith('/'): continue
            b=z.read(nm)
            n+=1
            if nm.endswith('.csv'):
                t=b.decode('utf-8-sig','replace')
                r=list(csv.reader(io.StringIO(t)))
                hdr=r[0]; ci=len(hdr)-1
                for row in r[1:]:
                    if len(row)<=ci: continue
                    rows+=1; ch+=len(row[ci]); secs[row[ci-2] if 'MST' in hdr else row[1]]+=1
            else:
                import json
                j=json.loads(b.decode('utf-8'))
                s=j.get('sentences') or j.get('taskinfo',{}).get('sentences') or ''
                if n==1: print('   json keys',list(j.keys()), str(j)[:300])
                ch+=len(''.join(s) if isinstance(s,list) else str(s))
        print(f"{split}\t{f}\tfiles={n}\trows={rows}\tchars={ch}\t~tok={ch/2/1e6:.1f}M\tsecs={secs.most_common(8)}")
