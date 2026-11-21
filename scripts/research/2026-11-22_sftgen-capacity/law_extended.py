"""기출 3 문항 이상 언급 법령(소관 경찰청 밖)의 조각 여력 셈 — 읽기만. 지난 법령 run 의 단위 장부에서 held_out·ministry 조각을 읽어,
소관 거름만 푼 계획(max 3 자리/조각)과 전체 후보를 센다. 사용: <venv>/python3 -I law_extended.py <ids.tsv> <출력 json>"""
import sys, io, json, glob, collections, types
sys.path.insert(0, '/DATA/police-model/tools/sftgen/src')
import zstandard
from pmodel_sftgen import sgtypes as T
from pmodel_sftgen import formfit as FF
dec = zstandard.ZstdDecompressor()
def jl(pat):
    for p in sorted(glob.glob(pat)):
        with open(p, 'rb') as f:
            for l in io.TextIOWrapper(dec.stream_reader(f), encoding='utf-8'):
                yield json.loads(l)
ids = {}
for l in open(sys.argv[1], encoding='utf-8'):
    if l.startswith('#') or l.startswith('법령ID'): continue
    a = l.rstrip('\n').split('\t'); ids[a[0]] = (a[1], int(a[2]), int(a[3]))
STRATA = {'law': ['law']}
FORMS = {'law': ['definition','explanatory','requirement_list','situation_to_rule']}
rows = list(jl('/DATA/police-model/output/chunk/law-chunks/4a3203caaaef/documents/*.jsonl.zst'))
print('example doc ids', [r['metadata']['chunk']['doc_id'] for r in rows[:2]])
old = {}
for o in jl('/DATA/police-model/output/sftgen/sftgen-bulk-law-units.qwen3-5-122b-a10b/*/units/shard_*.jsonl.zst'):
    if o['kind'] == 'unit': old[o['id']] = (o['status'], (o.get('reasons') or [''])[0], o.get('slot_ids') or [])
chunks = [T.make_chunk(r, STRATA) for r in rows]
edges = FF.edges_of([c.row for c in chunks], [c.text for c in chunks])
import re
def lid(doc_id):
    m = re.search(r'(\d{6})', doc_id.split(':', 1)[-1]); return m.group(1) if m else None
class HV:  # 보존 판정은 지난 장부 값을 씀
    def verdict(self, ch): return (None, frozenset())
pe = types.SimpleNamespace(forms=FORMS, police_ministries=None, src_filters=None, exclude_addenda=True, min_chars=500,
                           seed=0, max_items_per_chunk=3, boundary_terms=None)
pa = types.SimpleNamespace(forms=FORMS, seed=0, max_items_per_chunk=10**6, boundary_terms=None)
res = collections.Counter(); slots3 = collections.Counter(); cand_all = collections.Counter()
per_law = collections.defaultdict(collections.Counter)
nid = collections.Counter()
for ch, eg in zip(chunks, edges):
    L = lid(ch.doc_id)
    if L not in ids: continue
    nid[L] += 1
    st = old[ch.id]
    pol = ids[L][1]
    grp = 'police' if pol else 'exam_only'
    if st[1] == 'held_out': res[grp + ':held_out'] += 1; continue
    why = T._chunk_skip(pe, ch, HV())
    if why: res[grp + ':' + why] += 1; continue
    s3 = T.chunk_slots(pe, ch, None, None, eg); sa = T.chunk_slots(pa, ch, None, None, eg)
    res[grp + ':planned'] += 1
    for s in s3: slots3[(grp, s.form)] += 1
    for s in sa: cand_all[(grp, s.form)] += 1
    per_law[L]['chunks'] += 1; per_law[L]['slots3'] += len(s3)
print(len(ids), 'laws in list;', len(nid), 'with chunks;', sum(nid.values()), 'chunks')
print(dict(res))
print('slots(max3):', {f'{a}:{b}': v for (a, b), v in slots3.items()})
print('cand_all:', {f'{a}:{b}': v for (a, b), v in cand_all.items()})
out = dict(laws=len(ids), laws_with_chunks=len(nid), chunks=sum(nid.values()), res=dict(res),
           slots3={f'{a}:{b}': v for (a, b), v in slots3.items()}, cand_all={f'{a}:{b}': v for (a, b), v in cand_all.items()})
json.dump(out, open(sys.argv[2], 'w'), ensure_ascii=False, indent=1)
