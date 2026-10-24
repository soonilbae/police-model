"""v2 ingest 판 7 text 산출에서 계통 표본을 뽑는다(읽기만). 출력: work/.../samples.jsonl"""
import zstandard, io, json, glob, sys, os
OUT = '/DATA/police-model/work/research/2026-10-21_v1v2_domain_gap/samples.jsonl'
BASE = '/DATA/police-model/output/ingest'
# (산출, kind, 간격)
PLAN = {
  'precedent-text': {'precedent': 61},
  'law-text': {'law_main': 6, 'law_addenda': 6, 'law_annex': 40},
  'aihub-criminal-text': {'lawqa_prec': 18, 'lawqa_decision': 8, 'lawqa_law': 1},
  'aihub-admin-text': {'lawqa_prec': 11},
  'aihub-019-text': {'p019_judgment': 4},
  'aihub-115-text': {'p115_precedent': 27},
}
def docs(name):
    d = sorted(glob.glob(f'{BASE}/{name}/*/'))[0]
    for p in sorted(glob.glob(d + 'documents/*.jsonl.zst')):
        with open(p, 'rb') as f:
            r = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding='utf-8')
            for line in r:
                yield json.loads(line)
with open(OUT, 'w', encoding='utf-8') as o:
    for name, kinds in PLAN.items():
        cnt = {}
        for doc in docs(name):
            k = doc['metadata'].get('doc_kind')
            if k not in kinds: continue
            i = cnt.get(k, 0); cnt[k] = i + 1
            if doc['metadata'].get('triage', {}).get('exclude_reason'): continue
            if i % kinds[k]: continue
            o.write(json.dumps({'src': name, 'kind': k, 'id': doc['id'],
                                'meta': doc['metadata'].get('src'), 'text': doc['text']}, ensure_ascii=False) + '\n')
        print(name, cnt, file=sys.stderr)
