"""보존분(id_registry) 문서가 섞인 문서 목록(docs.jsonl)에 있나. v0(8b1408a33847)·v0.1(a2c512702d56) 단위 중 doc/record/item 종류와 doc_id 대조. 읽기만."""
import json,glob,io,zstandard,collections,sys
O='/DATA/police-model/output/pbench/'
R='/DATA/police-model/output/mix/blend-main-qwen3-4b/2dd8eddc82e8/docs.jsonl.zst'
docs=[json.loads(l) for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(R,'rb')),encoding='utf8')]
ids=collections.Counter(d['doc_id'] for d in docs)
srcdocs=set(i.split('#')[0] for i in ids)
print('문서 id',len(ids),'고유 원천 문서',len(srcdocs))
sample=None
for reg in ['id-registry-study-v0/8b1408a33847','id-registry-v01/a2c512702d56']:
    kinds=collections.Counter(); hit=collections.Counter(); keys=[]
    for f in glob.glob(O+reg+'/units/*.zst'):
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(f,'rb')),encoding='utf8'):
            if not l.strip(): continue
            r=json.loads(l); 
            if sample is None: sample=r; print(r)
            kinds[(r.get('kind'),r.get('policy'))]+=1
            did=r.get('doc_id') or r.get('source_doc_id')
            if did and (did in ids or did in srcdocs): hit[(r.get('kind'),r.get('policy'))]+=1
    print(reg,dict(kinds)); print(' 문서 목록과 겹침',dict(hit))
print('--- 겹침 상세')
byid={}
for d in docs: byid.setdefault(d['doc_id'],d)
det=collections.Counter(); ex=[]
for f in glob.glob(O+'id-registry-study-v0/8b1408a33847/units/*.zst'):
    for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(f,'rb')),encoding='utf8'):
        if not l.strip(): continue
        r=json.loads(l); did=r.get('doc_id')
        if did in byid:
            det[(r['kind'],r['train_policy'],r['reason'],byid[did]['source'])]+=1
            if len(ex)<4: ex.append(r)
print(dict(det)); 
for e in ex: print(e)
print('--- 보존 항목(item/doc exclude_item) 대 섞인 문답')
items=set(); docitems=set()
for f in glob.glob(O+'id-registry-study-v0/8b1408a33847/units/*.zst')+glob.glob(O+'id-registry-v01/a2c512702d56/units/*.zst'):
    for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(f,'rb')),encoding='utf8'):
        if not l.strip(): continue
        r=json.loads(l)
        if r['kind']=='item': items.add((r['doc_id'],r['item_key']))
        if r['kind']=='doc': docitems.add(r['doc_id'])
print('item 예',list(items)[:2])
hit_item=0;hit_doc=0;nq=0
for d in docs:
    for q in d['qa_ids']:
        nq+=1
        p=q.split(':')
        if p[0]=='cpt' and p[2]=='law':
            did='law:'+p[3]; art=p[4]
            if (did,art) in items or any((did,k) in items for k in (art,'#'+art,did+'#'+art)): hit_item+=1
        if d['doc_id'] in docitems: hit_doc+=1
print('문답',nq,'보존 항목과 겹친 법령 문답',hit_item,'보존 판례 doc 에 붙은 문답',hit_doc)
