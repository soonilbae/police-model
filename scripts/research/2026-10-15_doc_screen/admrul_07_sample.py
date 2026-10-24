"""Stratified validation sample: 60 rules (15/tier) + 96 files (ctype strata). Writes sample with snippets for manual review."""
import json, subprocess, pandas as pd
OUT = '/DATA/police-model/work/research/2026-10-15_doc_screen/admrul'
R = pd.read_parquet(f'{OUT}/admrul_rule_decisions.parquet')
F = pd.read_parquet(f'{OUT}/admrul_file_decisions.parquet')
rs = pd.concat([R.groupby('tier').sample(n=15, random_state=21), R[R.tier == 'B'].sample(n=30, random_state=22)]).drop_duplicates('rule_key')
keys = set(rs.rule_key)
jo = {}
for l in open('/DATA/police-model/corpus/lawcorpus/admrul/admrules.jsonl'):
    d = json.loads(l); k = f"{d['행정규칙ID']}_{d['행정규칙일련번호']}"
    if k in keys: jo[k] = ' '.join(x for x in d.get('조문') or [] if isinstance(x, str))[:160]
rs['snippet'] = rs.rule_key.map(jo)
rs[['rule_key', 'tier', 'tier_reason', 'chars_jo', '소관부처명', '행정규칙명', 'decision', 'reason', 'snippet']].to_csv(f'{OUT}/validation_rules_sample.tsv', sep='\t', index=False)
fc = F[F.canonical]
fs = fc.groupby('ctype').sample(n=10, random_state=7)
fs = pd.concat([fs, F[F.reason.str.startswith('non-canonical')].sample(6, random_state=7)])
fs = fs.drop_duplicates('unit_id')
def snip(p, ext):
    if ext == 'pdf':
        o = subprocess.run(['/DATA/police-model/work/venvs/scan/bin/python', '-I', '/DATA/police-model/scripts/research/2026-10-15_doc_screen/admrul_pdf_worker.py'], input=p + '\n', capture_output=True, text=True, timeout=120, cwd='/tmp').stdout
    else:
        o = subprocess.run(['/DATA/police-model/work/tools/bin/rhwp', 'batch', 'export-text', '--json'], input=p + '\n', capture_output=True, text=True, timeout=120, cwd='/tmp').stdout
    try:
        d = json.loads(o.splitlines()[0])
        t = d.get('text') or ' '.join(p.get('text', '') for p in d.get('pages', []))
        return ' '.join(t.split())[:220]
    except Exception: return ''
fs['snippet'] = [snip(p, e) for p, e in zip(fs.abspath, fs.ext)]
fs[['unit_id', 'ext', 'tier', 'ctype_name', 'ctype', 'pages', 'form_page_share', 'decision', 'reason', 'chars', 'filename', 'label', '행정규칙명', 'snippet']].to_csv(f'{OUT}/validation_files_sample.tsv', sep='\t', index=False)
print(len(rs), len(fs))
