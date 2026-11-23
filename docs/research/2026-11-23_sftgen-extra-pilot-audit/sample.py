import json,glob,subprocess,random,collections
B='/DATA/police-model/output/'
def recs(f):
    for l in subprocess.run(['zstdcat',f],capture_output=True,text=True).stdout.splitlines():
        if l.strip(): yield json.loads(l)
chunkdir={'law':'law-chunks/4a3203caaaef','admrul':'admrul-chunks/b74f15eced40','manual':'police-manual-md-chunks/e32d83f78bae','textbook':'police-textbook-md-chunks/567d909194df','law-ext':'law-chunks/4a3203caaaef'}
rng=random.Random(20261123)
rows=[];key=[]
for p in ['law','admrul','manual','textbook','law-ext']:
    newacc=set(json.load(open(f'newacc_{p}.json')))
    ud=glob.glob(B+f'sftgen/sftgen-extra-pilot-{p}-units.qwen3-5-122b-a10b/*/')[0]
    piece2slot={}
    for f in sorted(glob.glob(ud+'units/*.zst')):
        for r in recs(f):
            if r['kind']=='slot' and r['id'] in newacc:
                for pid in r['piece_ids']: piece2slot[pid]=r['id']
    idir=glob.glob(B+f'sftgen/sftgen-extra-pilot-{p}.qwen3-5-122b-a10b/*/')[0]
    items=[r for f in sorted(glob.glob(idir+'records/*.zst')) for r in recs(f) if r['id'] in piece2slot]
    items.sort(key=lambda r:r['id']); rng.shuffle(items)
    # stratify by form proportional
    byf=collections.defaultdict(list)
    for r in items: byf[r['meta']['gen']['form']].append(r)
    n=16; tot=len(items); pick=[]
    alloc={f:max(1,round(n*len(v)/tot)) for f,v in byf.items()}
    while sum(alloc.values())>n: f=max(alloc,key=lambda k:alloc[k]); alloc[f]-=1
    while sum(alloc.values())<n: f=max(byf,key=lambda k:len(byf[k])-alloc[k]); alloc[f]+=1
    for f,k in alloc.items(): pick+=byf[f][:k]
    need={r['meta']['context']['chunk_id'] for r in pick}
    ctext={}
    for f in sorted(glob.glob(B+'chunk/'+chunkdir[p]+'/documents/*.zst')):
        for r in recs(f):
            if r['id'] in need: ctext[r['id']]=r['text']
    print(p,'new acc items',len(items),'alloc',alloc,'chunks found',len(ctext),'/',len(need))
    for r in pick: rows.append((p,r,ctext[r['meta']['context']['chunk_id']]))
rng.shuffle(rows)
out=[];
for i,(p,r,t) in enumerate(rows,1):
    sid=f'X{i:03d}'; g=r['meta']['gen']
    out.append({'id':sid,'source':p,'form':g['form'],'asker':g['asker'],'chunk_text':t[:5000],
                'question':r['messages'][0]['content'],'answer':r['messages'][1]['content']})
    key.append({'id':sid,'rec':r['id'],'src':p,'form':g['form']})
with open('sheet.jsonl','w') as f:
    for o in out: f.write(json.dumps(o,ensure_ascii=False)+'\n')
with open('key.jsonl','w') as f:
    for o in key: f.write(json.dumps(o,ensure_ascii=False)+'\n')
print(collections.Counter((k['src'],k['form']) for k in key))
print('max chunk',max(len(o['chunk_text']) for o in out), 'truncated',sum(1 for _,_,t in rows if len(t)>5000))
