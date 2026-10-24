"""Expand admrul files.jsonl into extraction units (zip members become own units). Read-only on corpus."""
import json, hashlib, os, sys
import pandas as pd
BASE = '/DATA/police-model/corpus/lawcorpus/admrul'
OUT = '/DATA/police-model/work/research/2026-10-15_doc_screen/admrul'
rows = []
for l in open(f'{BASE}/files.jsonl'):
    d = json.loads(l)
    common = dict(flSeq=d['flSeq'], kind=d['kind'], name=d.get('name'), label=d.get('label'),
                  rules=d['rules'], n_rules=len(d['rules']), parent_filename=d.get('filename'))
    if 'unzipped' in d:
        for m in d['unzipped']:
            p = os.path.join(BASE, d['path'], m)
            if not os.path.isfile(p):
                continue
            h = hashlib.sha256(open(p, 'rb').read()).hexdigest()
            ext = m.rsplit('.', 1)[-1].lower() if '.' in m else ''
            rows.append(dict(common, unit_id=f"{d['flSeq']}/{m}", member=m, filename=m, ext=ext,
                             bytes=os.path.getsize(p), sha256=h, abspath=p, in_zip=True))
    else:
        rows.append(dict(common, unit_id=d['flSeq'], member=None, filename=d['filename'], ext=(d['ext'] or '').lower(),
                         bytes=d['bytes'], sha256=d['sha256'], abspath=os.path.join(BASE, d['path']), in_zip=False))
df = pd.DataFrame(rows)
print(len(df), df.unit_id.is_unique)
print(df.groupby(['kind', 'ext']).size().sort_values(ascending=False).head(20))
df.to_parquet(f'{OUT}/units.parquet', index=False)
open(f'{OUT}/hwp_list.txt', 'w').write(''.join(p + '\n' for p in df[df.ext.isin(['hwp', 'hwpx'])].abspath))
open(f'{OUT}/pdf_list.txt', 'w').write(''.join(p + '\n' for p in df[df.ext == 'pdf'].abspath))
