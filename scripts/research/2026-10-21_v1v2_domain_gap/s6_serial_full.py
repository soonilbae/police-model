"""전수: 형사·행정 원천 판례의 판례일련번호가 정본 판례정보일련번호와 같은 건수·글자."""
import json, glob, io, zstandard, collections
BASE = '/DATA/police-model/output/ingest'
def docs(name):
    d = sorted(glob.glob(f'{BASE}/{name}/*/'))[0]
    for p in sorted(glob.glob(d + 'documents/*.jsonl.zst')):
        with open(p, 'rb') as f:
            for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding='utf-8'):
                yield json.loads(line)
ids = {str(x['metadata']['src'].get('판례정보일련번호')) for x in docs('precedent-text')}
print('canon ids', len(ids))
for name in ('aihub-criminal-text', 'aihub-admin-text'):
    c = collections.Counter()
    for x in docs(name):
        if x['metadata'].get('doc_kind') != 'lawqa_prec': continue
        sid = str(x['metadata']['src'].get('판례일련번호')); n = len(x['text'])
        c['docs'] += 1; c['chars'] += n
        if sid in ids: c['in_docs'] += 1; c['in_chars'] += n
    print(name, dict(c), 'doc share', round(c['in_docs'] / c['docs'], 4), 'char share', round(c['in_chars'] / c['chars'], 4))
