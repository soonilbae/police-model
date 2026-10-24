"""parts/*.json 을 inventory.json 하나로 묶고, 원천 단위 요약 줄을 뽑는다. 사용: merge.py <outdir>"""
import sys, os, json, glob
outdir = sys.argv[1]
parts = {os.path.basename(p)[:-5]: json.load(open(p)) for p in sorted(glob.glob(os.path.join(outdir, 'parts', '*.json')))}
def g(o, *ks):
    for k in ks:
        if not isinstance(o, dict) or k not in o: return None
        o = o[k]
    return o
rows = []
for pk, part in parts.items():
    for sk, o in (part.get('subs') or {}).items():
        sch = o.get('schema') or o.get('schema_qa') or {}
        top_fields = sorted({p.split('.')[1].split('[')[0] for p in (sch.get('paths') or {}) if p.count('.') >= 1})
        rows.append({'part': pk, 'sub': sk, 'records': o.get('records'), 'split': o.get('split'), 'unique_docs': o.get('unique_docs'),
                     'q_median': g(o, 'qlen', 'median'), 'q_p90': g(o, 'qlen', 'p90'), 'a_median': g(o, 'alen', 'median'), 'a_p90': g(o, 'alen', 'p90'),
                     'ctx_median': g(o, 'ctxlen', 'median') or g(o, 'source_doc_len_chars', 'median') or g(o, 'clen', 'median'),
                     'top_fields': top_fields})
inv = {'generated': '2026-10-16', 'note': '수치는 ㉠ 실측(전수). 정의는 scripts/research/2026-10-16_qa_inventory/*.py', 'summary_rows': rows, 'parts': parts}
json.dump(inv, open(os.path.join(outdir, 'inventory.json'), 'w'), ensure_ascii=False, indent=1, default=str)
for r in rows: print(r['sub'], r['records'], r['unique_docs'], r['split'], r['q_median'], r['q_p90'], r['a_median'], r['a_p90'], r['ctx_median'])
