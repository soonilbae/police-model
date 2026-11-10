import json,glob,io,zstandard,re,collections,hashlib,multiprocessing as mp
OUT='/DATA/police-model/work/p3-overlap-check/'
F=json.load(open(OUT+'f_class.json'))
D={f['id'] for f in F if f['source']=='aihub_books' and f['mark'] in('item','item_answer') and not f['dup']}
d='/DATA/police-model/output/prep/aihub-books-clean/fab7b4fb3766'
circ=re.compile('[①②③④⑤]'); q=re.compile(r'(다음 중|옳은 것|옳지 않은 것|옳은 설명|적절하지 않|틀린 것|맞는 것|모두 고르|몇 개|올바른 것)')
def rows(p):
    with open(p,'rb') as f:
        r=zstandard.ZstdDecompressor().stream_reader(f)
        for l in io.TextIOWrapper(r,encoding='utf-8'): yield json.loads(l)
def work(p):
    res=collections.defaultdict(collections.Counter)
    for r in rows(p):
        md=r.get('metadata') or {}; src=md.get('src') or {}
        k=str(src.get('kdc'))[:2]
        g='drop' if r['id'] in D else 'all'
        if g=='all' and int(hashlib.md5(r['id'].encode()).hexdigest(),16)%100: continue
        t=r['text']; s=res[(g,k if g=='all' else 'x')]
        s['n']+=1; s['circ']+=bool(circ.search(t)); s['q']+=bool(q.search(t)); s['len']+=len(t)
        if g=='drop': res[('dropkdc',src.get('kdc','?'))]['n']+=1; res[('dropsubset',src.get('subset'))]['n']+=1
    return res
if __name__=='__main__':
    tot=collections.defaultdict(collections.Counter)
    with mp.Pool(40) as pool:
        for res in pool.imap_unordered(work,sorted(glob.glob(d+'/documents/shard_*.jsonl.zst'))):
            for k,v in res.items(): tot[k].update(v)
    for k in sorted(tot,key=str):
        if k[0] in('dropkdc',) and tot[k]['n']<10: continue
        print(k,dict(tot[k]))
