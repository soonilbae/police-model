"""Stratified page-role sample (5 per role) with text snippets for manual review."""
import json, glob, pandas as pd
OUT = '/DATA/police-model/work/research/2026-10-15_doc_screen/admrul'
P = pd.read_parquet(f'{OUT}/admrul_pages.parquet')
U = pd.read_parquet(f'{OUT}/units.parquet')[['unit_id', 'abspath', 'filename']]
s = P.groupby('page_role').sample(n=5, random_state=5, replace=False).merge(U, on='unit_id')
want = dict(zip(s.abspath, [[] for _ in range(len(s))]))
for a, p in zip(s.abspath, s.page_no): want[a].append(p)
txt = {}
for fn in glob.glob(f'{OUT}/pages_out/*.ndjson'):
    for l in open(fn):
        if not any(a in l[:400] for a in ()): pass
        d = json.loads(l)
        if d['source'] in want:
            for p in want[d['source']]:
                txt[(d['source'], p)] = ' '.join(d['pages'][p]['text'].split())[:200]
s['snippet'] = [txt.get((a, p), '') for a, p in zip(s.abspath, s.page_no)]
s[['unit_id', 'page_no', 'page_role', 'chars', 'has_img', 'form_tokens', 'short_line_ratio', 'filename', 'snippet']].to_csv(f'{OUT}/validation_pages_sample.tsv', sep='\t', index=False)
print(P.page_role.value_counts().to_dict())
