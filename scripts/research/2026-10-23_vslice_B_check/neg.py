"""④ 음성 대조: 사본을 망가뜨리고 manifest 의 sha256·size 를 고쳐(해시 검사만으로 잡히지 않게) 의미 검사가 잡는지 본다.
argv: case 이름, 사본 output 루트."""
import json, sys, glob, os, hashlib, struct, zstandard
case, ROOT = sys.argv[1], sys.argv[2]
def zr(p): return [json.loads(l) for l in zstandard.ZstdDecompressor().stream_reader(open(p,'rb')).read().decode().splitlines() if l]
def zw(p, rows):
    open(p,'wb').write(zstandard.ZstdCompressor().compress(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows).encode()))
def fixsha(art, rel):
    m = json.load(open(os.path.join(art,'manifest.json')))
    b = open(os.path.join(art,rel),'rb').read()
    for f in m['files']:
        if f['path']==rel: f['sha256']=hashlib.sha256(b).hexdigest(); f['size']=len(b)
    json.dump(m, open(os.path.join(art,'manifest.json'),'w'), ensure_ascii=False, indent=2)
P = lambda n: glob.glob(os.path.join(ROOT,'prep',n,'*/'))[0]
M = glob.glob(os.path.join(ROOT,'mix','vslice-cpt','*/'))[0]
SH = 'documents/shard_000000.jsonl.zst'
def edit_doc(art, did, fn):
    p = os.path.join(art,SH); rows = zr(p); hit = 0
    for r in rows:
        if r['id']==did:
            old = r['text']; fn(r); hit += old != r['text']
    assert hit==1, (case, did)
    zw(p, rows); fixsha(art, SH)
if case=='unmask_phone':
    edit_doc(P('precedent-clean'),'prec:990005', lambda r: r.update(text=r['text'].replace('[PII:phone]','010-0000-0000')))
elif case=='cell_space':
    edit_doc(P('admrul-clean'),'admrul:99000000004:annex:별표:000100', lambda r: r.update(text=r['text'].replace('상시 출입자','상시 출입 자')))
elif case=='cell_swap':
    edit_doc(P('law-clean'),'law:9900012025010199001:annex:별표:000100E', lambda r: r.update(text=r['text'].replace('| 신고 지연 | 10만원 |','| 신고 지연 | 20만원 |')))
elif case=='body_edit':
    edit_doc(P('precedent-clean'),'prec:990001', lambda r: r.update(text=r['text'].replace('여부(소극)','여부(적극)',1)))
elif case=='case_no_masked':
    edit_doc(P('precedent-clean'),'prec:990005', lambda r: r.update(text=r['text'].replace('2019구단99005 사건','[PII:account] 사건')))
elif case=='drop_doc':
    p = os.path.join(P('law-clean'),SH); rows = zr(p); zw(p, rows[:-1]); fixsha(P('law-clean'), SH)
elif case=='bin_flip':
    rel='data/precedent-clean.bin'; b=bytearray(open(M+rel,'rb').read()); b[40]^=1; open(M+rel,'wb').write(b); fixsha(M, rel)
elif case=='eos_swap':
    rel='data/law-train.bin'; idx=open(M+'data/law-train.idx','rb').read()
    L=struct.unpack_from('<i',idx,34)[0]; b=bytearray(open(M+rel,'rb').read()); b[4*(L-1):4*L]=struct.pack('<i',248044); open(M+rel,'wb').write(b); fixsha(M, rel)
elif case=='docs_list_drop':
    rel='docs.jsonl.zst'; rows=zr(M+rel); zw(M+rel, rows[:-1]); fixsha(M, rel)
elif case=='excluded_in':
    rel='docs.jsonl.zst'; rows=zr(M+rel)
    for r in rows:
        if r['doc_id']=='prec:990002': r['doc_id']='prec:990001'
    zw(M+rel, rows); fixsha(M, rel)
else: raise SystemExit('unknown case')
print('corrupted', case)
