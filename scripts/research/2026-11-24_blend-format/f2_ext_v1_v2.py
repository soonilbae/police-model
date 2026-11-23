import json,glob,io,zstandard,collections
O='/DATA/police-model/output/eval/blocklist-ext-v01/'
def load(p):
    S=collections.defaultdict(dict)
    for f in glob.glob(O+p+'/derived/*.zst'):
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(f,'rb')),encoding='utf8'):
            if l.strip(): r=json.loads(l); S[r['kind']][r['key']]=r['item_id']
    return S
a=load('14894d1d729c'); b=load('c71b6c19fac7')
for k in a:
    miss=[v for kk,v in a[k].items() if kk not in b[k]]
    print(k,len(a[k]),'v1에만',len(miss),collections.Counter(x.split(':')[1] for x in miss))
