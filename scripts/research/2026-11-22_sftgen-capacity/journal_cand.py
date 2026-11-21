"""경찰 학술지(police_journal) 조각의 자리 후보 셈 — 읽기만. 층 이름은 가상 journal. 사용: <venv>/python3 -I journal_cand.py <출력 json>"""
import sys, io, json, glob, collections, types
sys.path.insert(0, '/DATA/police-model/tools/sftgen/src')
import zstandard
from pmodel_sftgen import sgtypes as T
from pmodel_sftgen import formfit as FF
from pmodel_sftgen._vendor.pmodel_gen import factcheck as FC
dec = zstandard.ZstdDecompressor()
rows = []
for p in sorted(glob.glob('/DATA/police-model/output/chunk/police-journal-md-chunks/650c9d7f704b/documents/*.jsonl.zst')):
    with open(p, 'rb') as f:
        for l in io.TextIOWrapper(dec.stream_reader(f), encoding='utf-8'): rows.append(json.loads(l))
chunks = [T.make_chunk(r, {'journal': ['police_journal']}) for r in rows]
edges = FF.edges_of([c.row for c in chunks], [c.text for c in chunks])
out = {}
for label, forms in [('kci_like(def,expl)', ['definition', 'explanatory']), ('all5', ['definition','explanatory','procedure_order','requirement_list','situation_to_rule'])]:
    p3 = types.SimpleNamespace(forms={'journal': forms}, seed=0, max_items_per_chunk=3, boundary_terms=None)
    pa = types.SimpleNamespace(forms={'journal': forms}, seed=0, max_items_per_chunk=10**6, boundary_terms=None)
    c3 = collections.Counter(); ca = collections.Counter(); skip = collections.Counter(); planned = 0
    for ch, eg in zip(chunks, edges):
        if len(ch.text) < 500: skip['short'] += 1; continue
        if FC.table_share(ch.text) > T.TABLE_HEAVY_SHARE: skip['table_heavy'] += 1; continue
        s3 = T.chunk_slots(p3, ch, None, None, eg)
        if not s3: skip['no_slot'] += 1; continue
        planned += 1
        for s in s3: c3[s.form] += 1
        for s in T.chunk_slots(pa, ch, None, None, eg): ca[s.form] += 1
    out[label] = dict(chunks=len(chunks), planned=planned, skip=dict(skip), slots_max3=dict(c3), total3=sum(c3.values()), cand_all=dict(ca), total_all=sum(ca.values()))
    print(label, json.dumps(out[label], ensure_ascii=False))
json.dump(out, open(sys.argv[1], 'w'), ensure_ascii=False, indent=1)
