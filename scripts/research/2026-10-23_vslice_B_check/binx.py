"""② mix bin/idx 를 독립 파서로 읽고 토크나이저로 풀어 대조. argv: mix 산출물 dir, fixture output 루트."""
import json, sys, glob, os, struct, hashlib, zstandard
import array
from tokenizers import Tokenizer
D, ROOT = sys.argv[1], sys.argv[2]
blend = json.load(open(os.path.join(D,'blend.json')))
tk = Tokenizer.from_file(glob.glob(os.path.join(ROOT,'ckpt/tiny-tokenizer/*/tokenizer/tokenizer.json'))[0])
eos = blend['eos_id']; print('eos', eos, repr(tk.id_to_token(eos)))
docs = [json.loads(l) for l in zstandard.ZstdDecompressor().stream_reader(open(os.path.join(D,'docs.jsonl.zst'),'rb')).read().decode().splitlines() if l]
def rd(d, sub='documents'):
    rows=[]
    for p in sorted(glob.glob(os.path.join(d,sub,'*.jsonl.zst'))):
        rows += [json.loads(l) for l in zstandard.ZstdDecompressor().stream_reader(open(p,'rb')).read().decode().splitlines() if l.strip()]
    return rows
src = {}
for name in ['law-clean','precedent-clean','admrul-clean']:
    for r in rd(glob.glob(os.path.join(ROOT,'prep',name,'*/'))[0]): src[(name,r['id'])] = r['text']
for r in rd(glob.glob(os.path.join(ROOT,'derive/law-train/*/'))[0],'records'):
    src[('law-train',r['id'])] = '\n'.join(m['content'] for m in r['messages'])
tot = 0; problems = []
for ds in blend['datasets']:
    p = os.path.join(D, ds['path'])
    idx = open(p+'.idx','rb').read(); binb = open(p+'.bin','rb').read()
    assert idx[:9]==b'MMIDIDX\x00\x00', idx[:9]
    ver, = struct.unpack('<Q', idx[9:17]); code = idx[17]; n, nd = struct.unpack('<QQ', idx[18:34])
    o = 34
    lens = list(struct.unpack_from(f'<{n}i', idx, o)); o += 4*n
    ptrs = list(struct.unpack_from(f'<{n}q', idx, o)); o += 8*n
    didx = list(struct.unpack_from(f'<{nd}q', idx, o)); o += 8*nd
    toks = list(struct.unpack(f'<{len(binb)//4}i', binb))
    ok_ptr = all(ptrs[i]==4*sum(lens[:i]) for i in range(n))
    print(f"{ds['name']}: ver={ver} dtype={code} n={n} doc_idx={list(didx)[:3]}..{list(didx)[-1]} idx끝={o}=={len(idx)} Σlen={sum(lens)} bin/4={len(binb)//4} blend={ds['tokens']} ptr일관={ok_ptr}")
    tot += sum(lens)
    rows = [d for d in docs if d['dataset']==ds['name']]
    assert len(rows)==n
    ids = [r['doc_id'] for r in rows]
    if ids != sorted(ids): problems.append(('순서', ds['name']))
    for i,r in enumerate(rows):
        t = toks[ptrs[i]//4: ptrs[i]//4+lens[i]]
        if t[-1]!=eos: problems.append(('EOS 없음', r['doc_id']))
        if eos in t[:-1] or any(x>=248044 for x in t[:-1]): problems.append(('본문에 특수토큰', r['doc_id']))
        dec = tk.decode(t[:-1], skip_special_tokens=False)
        want = src[(ds['name'], r['doc_id'])]
        if dec != want: problems.append(('복호 불일치', r['doc_id'], len(dec), len(want)))
        if tk.encode(want, add_special_tokens=False).ids + [eos] != t: problems.append(('재토큰화 불일치', r['doc_id']))
        if lens[i]!=r['tokens']: problems.append(('docs.jsonl 토큰수', r['doc_id']))
    if ds['name'] in ('law-train','admrul-clean'):
        i = 2 if ds['name']=='admrul-clean' else 0
        t = toks[ptrs[i]//4: ptrs[i]//4+lens[i]]
        print('   --- 표본', rows[i]['doc_id'], '끝 토큰', t[-3:], '\n' + tk.decode(t, skip_special_tokens=False))
print('tokens 합', tot, 'blend 합', sum(d['tokens'] for d in blend['datasets']), 'weight 합', sum(d['weight'] for d in blend['datasets']))
print('문제', problems or '없음')
