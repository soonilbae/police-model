"""Step2: dump metadata for selected records + 3-6 boundary band (read-only DB) -> meta.parquet"""
import sqlite3, json, pandas as pd
BASE='/DATA/police-model/corpus/policecorpus'
OUT='/DATA/police-model/work/research/2026-10-15_doc_screen/kci'
c=sqlite3.connect(f'file:{BASE}/data/corpus.sqlite?mode=ro',uri=True)
rows=[]
for r in c.execute("""select id,source,title,journal,year,language,doi,open_access,meta,score,selected,domains,journal_tier,ft_status,ft_sha256
   from records where deleted=0 and (selected=1 or score>=3)"""):
    id_,src,title,journal,year,lang,doi,oa,meta,score,sel,doms,tier,fts,sha=r
    m=json.loads(meta)
    kw=m.get('keywords') or []
    rows.append(dict(id=id_,source=src,title=title or '',title_en=m.get('title_en') or '',journal=journal or '',year=year or '',
        language=lang or '',doi=doi or '',open_access=int(oa or 0),abstract=m.get('abstract') or '',abstract_en=m.get('abstract_en') or '',
        keywords=' ; '.join(kw) if isinstance(kw,list) else str(kw),category=m.get('category') or '',publisher=m.get('publisher') or '',
        lcc=json.dumps((m.get('extra') or {}).get('lcc',''),ensure_ascii=False) if isinstance(m.get('extra'),dict) else '',
        pages_meta=m.get('pages') or '',score=score or 0.0,selected=int(sel or 0),domains=doms or '{}',journal_tier=tier or '',ft_status=fts or '',sha=sha or ''))
df=pd.DataFrame(rows); df.to_parquet(f'{OUT}/meta.parquet',index=False)
print(df.groupby(['source','selected','ft_status']).size())
