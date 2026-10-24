"""Step0: dump taxonomy terms + list of downloaded PDFs (read-only DB)."""
import sqlite3, json, yaml, os
BASE='/DATA/police-model/corpus/policecorpus'
OUT='/DATA/police-model/work/research/2026-10-15_doc_screen/kci'
tx=yaml.safe_load(open(f'{BASE}/config/taxonomy.yaml',encoding='utf-8'))
json.dump({'exclude':[str(t) for t in tx.get('global_exclude',[])],
           'domains':{k:{str(t):float(w) for t,w in d['terms'].items()} for k,d in tx['domains'].items()},
           'labels':{k:d.get('label',k) for k,d in tx['domains'].items()}},
          open(f'{OUT}/taxonomy.json','w'),ensure_ascii=False)
c=sqlite3.connect(f'file:{BASE}/data/corpus.sqlite?mode=ro',uri=True)
n=0
with open(f'{OUT}/pdf_list.jsonl','w') as f:
    for id_,src,p,sha,lang in c.execute("select id,source,ft_path,ft_sha256,language from records where ft_status='ok' and deleted=0"):
        lp=p.replace('/raid/Research/policecorpus/data/',f'{BASE}/data/')
        f.write(json.dumps({'id':id_,'source':src,'path':lp,'sha':sha,'meta_lang':lang},ensure_ascii=False)+'\n'); n+=1
print(n)
