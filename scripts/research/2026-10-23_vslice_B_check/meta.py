"""메타·라벨·순서 대조, offset·page_spans, 제외 라벨 목록."""
import json, sys, glob, os, zstandard
def rd(d):
    rows=[]
    for p in sorted(glob.glob(os.path.join(d,'documents','*.jsonl.zst'))):
        with open(p,'rb') as f:
            data = zstandard.ZstdDecompressor().stream_reader(f).read().decode('utf-8')
        rows += [json.loads(l) for l in data.splitlines() if l.strip()]
    return rows
pairs = json.load(open(sys.argv[1]))
for src,(td,cd) in pairs.items():
    A,B = rd(td), rd(cd)
    assert [a['id'] for a in A]==[b['id'] for b in B], src
    mm = sum(json.dumps(a.get('metadata'),sort_keys=True)!=json.dumps(b.get('metadata'),sort_keys=True) for a,b in zip(A,B))
    keys_in = sorted(A[0].keys()); keys_out = sorted(B[0].keys())
    print(src, 'meta불일치', mm, 'in키', keys_in, 'out키', keys_out)
    for a,b in zip(A,B):
        tri = (a.get('metadata') or {}).get('triage') or {}
        L = b['labels']
        if tri.get('exclude_reason') or L.get('exclude_reason'):
            print('   제외', b['id'], 'up=',tri.get('exclude_reason'), 'lab=',L.get('exclude_reason'), 'len',len(b['text']), 'role', b['metadata'].get('doc_role'))
        if b['metadata'].get('doc_role') not in (None,'corpus'):
            print('   doc_role', b['id'], b['metadata'].get('doc_role'))
        if b.get('page_spans')!=[] or b.get('attributes')!={}: print('   spans/attr', b['id'], b.get('page_spans'), b.get('attributes'))
        if {k:L[k] for k in ('quality_bucket','relevance_tier','page_basis')}!={'quality_bucket':'unjudged','relevance_tier':'U','page_basis':None}: print('  label', b['id'], L)
    print('   labels 예', json.dumps(B[0]['labels'],ensure_ascii=False))
