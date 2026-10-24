import json,os,sys,csv,random,re,zipfile,io
lab,srczip=sys.argv[1:3]
z=zipfile.ZipFile(srczip); names={os.path.basename(n):n for n in z.namelist()}
fs=[f for f in os.listdir(lab) if re.match(r'H[SJ]_B_',f)]
random.seed(7); fs=random.sample(fs,300)
res=[];miss=0;low=[]
for f in fs:
    j=json.load(open(os.path.join(lab,f))); info=j['info']; a=j['label']['output']
    fn=f.split('_')[0]+'_B_'+info['lawId']+'.csv'
    if fn not in names: miss+=1; continue
    rows=list(csv.reader(io.StringIO(z.read(names[fn]).decode('utf-8-sig'))))[1:]
    sm=info['smClass']; txt=[];on=False
    for r in rows:
        c=r[-1]
        if r[2]=='조문' and re.match(r'제\d+조',c):
            on = c.startswith(sm+'(') or c.startswith(sm+' ') or c==sm
        if on: txt.append(c)
    T=''.join(txt).replace(' ','')
    if not T: miss+=1; continue
    A=re.sub(r'\s','',a); g=[A[i:i+4] for i in range(len(A)-3)]
    s=sum(1 for x in g if x in T)/max(1,len(g)); res.append(s)
    if s<0.3: low.append((f,sm,a[:150],T[:150]))
res.sort(); n=len(res)
print('checked',n,'miss',miss,'4gram-overlap p10/p50/p90',res[n//10],res[n//2],res[n*9//10],'<0.3:',sum(1 for x in res if x<0.3))
for x in low[:4]: print(x)
