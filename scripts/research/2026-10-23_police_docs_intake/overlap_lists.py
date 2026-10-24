"""kci_overlap.tsv → 반입 목록(겹치지 않는 몫) · 겹침 목록. 「겹침」= verdict 가 overlap_* (KCI 쪽에 같은 논문 원문이 있음).
usage: python3 -I overlap_lists.py KCI_OVERLAP_TSV OUT_DIR
"""
import sys, os, csv, json, collections
tsv, out = sys.argv[1:]
rows = list(csv.DictReader(open(tsv, encoding='utf-8'), delimiter='\t'))
imp = [r for r in rows if not r['verdict'].startswith('overlap')]
ovl = [r for r in rows if r['verdict'].startswith('overlap')]
with open(os.path.join(out, 'import_list.txt'), 'w', encoding='utf-8') as f:
    for r in imp: f.write(f"{r['group']}/{r['name']}\n")
for name, rs in (('overlap_list.tsv', ovl), ('non_overlap_list.tsv', imp)):
    with open(os.path.join(out, name), 'w', encoding='utf-8') as f:
        cols = ['group', 'name', 'pages', 'verdict', 'page_coverage', 'kci_articles_found', 'best_kci_id', 'best_kci_journal', 'best_kci_year', 'best_kci_title', 'sha256', 'size']
        f.write('\t'.join(cols) + '\n')
        for r in rs: f.write('\t'.join(r[c] for c in cols) + '\n')
s = dict(total=len(rows), overlap=len(ovl), import_=len(imp), overlap_rate=round(len(ovl) / max(1, len(rows)), 4),
         by_group={g: dict(total=sum(r['group'] == g for r in rows), overlap=sum(r['group'] == g for r in ovl),
                           overlap_bytes=sum(int(r['size']) for r in ovl if r['group'] == g), import_bytes=sum(int(r['size']) for r in imp if r['group'] == g))
                   for g in sorted({r['group'] for r in rows})},
         import_verdicts=dict(collections.Counter(r['verdict'] for r in imp)))
json.dump(s, open(os.path.join(out, 'overlap_lists_summary.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(s, ensure_ascii=False, indent=1))
