"""sftgen 추가 생성 여력 셈 (읽기만) — 지난 대량 run 의 단위 장부(어느 조각이 계획됐고 어느 자리를 썼나)와 조각 산출을 읽어,
같은 조각에서 아직 안 쓴 후보 자리(max_items_per_chunk 상한으로 못 든 것)를 센다. 제품 코드는 import 만(함수 호출, 파일 안 씀).
사용: <venv>/python3 -I capacity.py <원천> <출력 json>
"""
import sys, io, json, glob, collections, types
sys.path.insert(0, '/DATA/police-model/tools/sftgen/src')
import zstandard
from pmodel_sftgen import sgtypes as T
from pmodel_sftgen import formfit as FF

SRC = {
 'law': ('/DATA/police-model/output/chunk/law-chunks/4a3203caaaef', 'sftgen-bulk-law-units'),
 'admrul': ('/DATA/police-model/output/chunk/admrul-chunks/b74f15eced40', 'sftgen-bulk-admrul-units'),
 'manual': ('/DATA/police-model/output/chunk/police-manual-md-chunks/e32d83f78bae', 'sftgen-bulk-manual-units'),
 'textbook': ('/DATA/police-model/output/chunk/police-textbook-md-chunks/567d909194df', 'sftgen-bulk-textbook-units'),
 'investigation-textbook': ('/DATA/police-model/output/chunk/police-investigation-textbook-md-chunks/6e7f3bb26afb', 'sftgen-bulk-investigation-textbook-units'),
}
STRATA = {'law': ['law'], 'admrule': ['admrul'], 'precedent': ['precedent'], 'manual': ['police_manual'],
          'textbook': ['police_textbook', 'police_investigation_textbook'], 'kci': ['kci']}
FORMS = {'manual': ['definition','explanatory','procedure_order','requirement_list','situation_to_rule'],
         'textbook': ['definition','explanatory','procedure_order','requirement_list','situation_to_rule'],
         'law': ['definition','explanatory','requirement_list','situation_to_rule'],
         'admrule': ['definition','explanatory','procedure_order','requirement_list','situation_to_rule']}
dec = zstandard.ZstdDecompressor()

def jl(pattern):
    for p in sorted(glob.glob(pattern)):
        with open(p, 'rb') as f:
            for l in io.TextIOWrapper(dec.stream_reader(f), encoding='utf-8'):
                yield json.loads(l)

def main(name, out):
    cdir, units = SRC[name]
    rows = list(jl(cdir + '/documents/*.jsonl.zst'))
    old = {}
    slots_used = {}
    for o in jl('/DATA/police-model/output/sftgen/%s.qwen3-5-122b-a10b/*/units/shard_*.jsonl.zst' % units):
        if o['kind'] == 'unit':
            old[o['id']] = (o['status'], tuple(o.get('reasons') or []), o.get('slot_ids') or [])
        else:
            slots_used[o['id']] = o['status']
    p = types.SimpleNamespace(seed=0, max_items_per_chunk=3, forms=FORMS, boundary_terms=None)
    chunks = [T.make_chunk(r, STRATA) for r in rows]
    edges = FF.edges_of([c.row for c in chunks], [c.text for c in chunks])
    res = collections.Counter(); per_form = collections.Counter(); free_form = collections.Counter()
    free_chunks = 0; mism = 0; used_total = 0; chars_planned = 0; chars_all = 0
    p_all = types.SimpleNamespace(seed=0, max_items_per_chunk=10**6, forms=FORMS, boundary_terms=None)
    for ch, eg in zip(chunks, edges):
        chars_all += len(ch.text)
        st = old.get(ch.id)
        if st is None:
            res['not_in_old_ledger'] += 1; continue
        if st[0] == 'skipped':
            res['skipped:' + st[1][0]] += 1; continue
        res['planned'] += 1; chars_planned += len(ch.text)
        used = set(st[2])
        used_total += len(used)
        cand = T.chunk_slots(p_all, ch, None, None, eg)
        cid = {s.id for s in cand}
        if not used <= cid: mism += 1
        free = [s for s in cand if s.id not in used]
        if free: free_chunks += 1
        for s in free: free_form[s.form] += 1
        for s in cand: per_form[s.form] += 1
    r = dict(source=name, chunks=len(chunks), chars_all=chars_all, old=dict(res), planned_chunk_chars=chars_planned,
             used_slots=used_total, cand_all_forms=dict(per_form), free_slots=sum(free_form.values()), free_by_form=dict(free_form),
             chunks_with_free=free_chunks, used_not_in_cand=mism, slot_status=dict(collections.Counter(slots_used.values())))
    json.dump(r, open(out, 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(r, ensure_ascii=False))

main(sys.argv[1], sys.argv[2])
