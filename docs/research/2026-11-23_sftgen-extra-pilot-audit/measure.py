import json,glob,subprocess,collections,sys
B='/DATA/police-model/output/sftgen/'
def recs(d,sub):
    for f in sorted(glob.glob(d+'/'+sub+'/*.zst')):
        out=subprocess.run(['zstdcat',f],capture_output=True,text=True).stdout
        for l in out.splitlines():
            if l.strip(): yield json.loads(l)
def latest(name):
    return sorted(glob.glob(B+name+'.qwen3-5-122b-a10b/*/'))[0]
def keys_of(s):
    ks=[]
    for a in s.get('attempts',[]):
        ks+=a.get('call_keys',[])
        if 'c2' in a: ks+=a['c2'].get('call_keys',[])
    if s.get('c2'): ks+=s['c2'].get('call_keys',[])
    return set(ks)
src={'law':'law','admrul':'admrul','manual':'manual','textbook':'textbook','law-ext':'law'}
res={}
for p,b in src.items():
    bd=latest(f'sftgen-bulk-{b}-units')
    bslots={}; bkeys=set()
    for r in recs(bd,'units'):
        if r['kind']=='slot':
            bslots[r['id']]=r['status']; bkeys|=keys_of(r)
    pd=latest(f'sftgen-extra-pilot-{p}-units')
    m=json.load(open(pd+'measures.json'))
    calls=list(recs(pd,'calls'))
    callkeys=collections.Counter(c['cell'] for c in calls)
    pslots=[r for r in recs(pd,'units') if r['kind']=='slot']
    stat=collections.Counter(); form=collections.Counter(); pastkeys=set(); hitkeys=set(); new_acc=[]
    for s in pslots:
        past=s['id'] in bslots
        g='past' if past else 'new'
        ok=s['status']=='generated'
        stat[(g,ok)]+=1
        if past:
            pastkeys|=keys_of(s)
            stat[('past_flip', bslots[s['id']]=='generated', ok)]+=1
        else:
            form[(s['form'],ok)]+=1
            if ok: new_acc.append(s['id'])
        hitkeys|= (keys_of(s)&bkeys)
    sm={'calls':m['sftgen.calls']}
    res[p]=dict(cached_reuse=sm['calls']['cached_reuse'],sent=sm['calls']['sent'],probe=sm['calls']['probe'],
        gen=sm['calls']['gen'],judge=sm['calls']['judge'],
        past_slot_keys=len(pastkeys),slot_keys_in_bulk=len(hitkeys),calls_rows=dict(callkeys),
        stat={str(k):v for k,v in stat.items()},form={str(k):v for k,v in form.items()},n_new_acc=len(new_acc))
    json.dump(new_acc,open(f'/home/knpu/.claude/jobs/e23e1d7f/tmp/sgx_audit/newacc_{p}.json','w'))
    print(p,json.dumps(res[p],ensure_ascii=False))
json.dump(res,open('/home/knpu/.claude/jobs/e23e1d7f/tmp/sgx_audit/measures_summary.json','w'),ensure_ascii=False,indent=1)
