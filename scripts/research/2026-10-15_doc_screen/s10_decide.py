"""Step10: final decisions -> kci_decisions.parquet (+ csv lists) and summary tables."""
import json, re, pandas as pd, numpy as np
OUT='/DATA/police-model/work/research/2026-10-15_doc_screen/kci'
m=pd.read_parquet(f'{OUT}/meta.parquet')
r=pd.read_parquet(f'{OUT}/relevance.parquet')[['id','tier','tier_reason','bandx','pos','nstrong','tstrong','neg','ft_dens']]
q=pd.read_parquet(f'{OUT}/quality.parquet').drop(columns=['first_txt','last_txt'])
tx=json.load(open(f'{OUT}/taxonomy.json'))
d=m.merge(r,on='id',how='left').merge(q.drop(columns=['source']),on='id',how='left')
d['qflags']=d.qflags.fillna('')
d['has_pdf']=d.pages.notna()
HG=re.compile('[가-힣]'); W=re.compile(r"[A-Za-z]+"); SW=set('the of and in to is that for with are was this by on as be from'.split())
def ab_lang(t):
    if not t or len(t)<100: return ''
    if len(HG.findall(t))/len(t)>0.2: return 'ko'
    w=W.findall(t); 
    return 'en' if w and sum(x.lower() in SW for x in w)/len(w)>0.1 else 'other'
d['ab_ko']=d.abstract.map(lambda t: t if ab_lang(t)=='ko' else '')
d['ab_en']=(d.abstract+' '+d.abstract_en).map(lambda t: '' )
d['ab_en']=[ (a if ab_lang(a)=='en' else '') + ' ' + (b if ab_lang(b)=='en' else '') for a,b in zip(d.abstract,d.abstract_en)]
d['ab_ko_chars']=d.ab_ko.str.len(); d['ab_en_chars']=d.ab_en.str.strip().str.len()
d['ab_usable']=(d.ab_ko_chars+d.ab_en_chars)>=150
def decide(x):
    f=set(t.split(':')[0] for t in x.qflags.split('|') if t)
    rel=x.tier in ('A','B')
    rescued = (x.selected==0)
    tag=' (rescued 3-6 band)' if rescued else ''
    if not rel:
        return 'EXCLUDE', f'irrelevant_tier_{x.tier}:{x.tier_reason}', ''
    if not x.has_pdf:
        if x.ab_usable: return 'ABSTRACT-ONLY', ('no_pdf_nonOA' if x.open_access==0 else 'no_pdf') + tag, ''
        return 'EXCLUDE', 'relevant_but_no_text', ''
    if 'broken' in f:
        return ('ABSTRACT-ONLY','pdf_broken','') if x.ab_usable else ('EXCLUDE','pdf_broken_no_abstract','')
    if 'dup_sha' in f or 'dup_title' in f: return 'EXCLUDE','duplicate',''
    if 'junk_title' in f or 'junk_page' in f: return 'EXCLUDE','non_research_type',''
    if 'lang_other' in f: return 'EXCLUDE','language_not_ko_en',''
    if 'short' in f:
        return ('ABSTRACT-ONLY','pdf_too_short','') if x.ab_usable else ('EXCLUDE','pdf_too_short','')
    if 'scanned' in f or 'garbled' in f: return 'INCLUDE-AFTER-FIX', 'needs_ocr', 'ocr'
    if 'nospace' in f or 'split_chars' in f: return 'INCLUDE-AFTER-FIX', 'needs_respace_reextract', 'respace'
    return 'INCLUDE-CPT', 'relevant_good_quality', ''
res=d.apply(decide,axis=1)
d['decision']=[a for a,b,c in res]; d['reason']=[b for a,b,c in res]; d['fix']=[c for a,b,c in res]
# primary domain
def pdom(x):
    try: dm=json.loads(x.domains or '{}')
    except Exception: dm={}
    if not dm and isinstance(x.ft_dom,str):
        try: dm=json.loads(x.ft_dom)
        except Exception: dm={}
    return tx['labels'].get(max(dm,key=dm.get),'') if dm else '(none)'
d['primary_domain']=d.apply(pdom,axis=1)
# volumes
good_cpp=(d[(d.decision=='INCLUDE-CPT')&(d.source=='kci')].chars/d[(d.decision=='INCLUDE-CPT')&(d.source=='kci')].pages).median()
good_cpp_en=(d[(d.decision=='INCLUDE-CPT')&(d.source=='doaj')].chars/d[(d.decision=='INCLUDE-CPT')&(d.source=='doaj')].pages).median()
def vol(x):
    if x.decision in ('INCLUDE-CPT','INCLUDE-AFTER-FIX') and x.has_pdf:
        ko = (x.text_lang=='ko') or (x.text_lang not in ('en',) and x.source=='kci')
        if x.fix=='ocr':
            ch=x.pages*(good_cpp if x.source=='kci' else good_cpp_en); est=True
        else: ch=x.chars; est=False
        return ch, ch/2 if ko else ch/4, est
    if x.decision=='ABSTRACT-ONLY':
        return x.ab_ko_chars+x.ab_en_chars, x.ab_ko_chars/2+x.ab_en_chars/4, False
    return 0,0,False
v=d.apply(vol,axis=1)
d['vol_chars']=[a for a,b,c in v]; d['vol_tokens']=[b for a,b,c in v]; d['vol_estimated']=[c for a,b,c in v]
cols=['id','source','title','journal','year','language','journal_tier','score','selected','open_access','ft_status','bandx','tier','tier_reason','decision','reason','fix','qflags','text_lang','pages','chars','cpp','hg_ratio','garb_ratio','toklen','primary_domain','vol_chars','vol_tokens','vol_estimated','ab_ko_chars','ab_en_chars']
out=d[cols]
out.to_parquet(f'{OUT}/kci_decisions.parquet',index=False)
for b in ['INCLUDE-CPT','INCLUDE-AFTER-FIX','ABSTRACT-ONLY','EXCLUDE']:
    out[out.decision==b][['id','source','title','journal','year','tier','reason','fix','qflags','primary_domain']].to_csv(f'{OUT}/list_{b}.csv',index=False)
print('good_cpp kci',good_cpp,'doaj',good_cpp_en)
print(pd.crosstab([out.source,out.selected],out.decision,margins=True))
g=out.groupby(['decision','source']).agg(n=('id','size'),pages=('pages','sum'),chars=('vol_chars','sum'),tokens=('vol_tokens','sum'))
print((g/1).round(0).to_string())
print(out.groupby(['decision','fix']).agg(n=('id','size'),pages=('pages','sum'),tok=('vol_tokens','sum')).to_string())
print(out[out.decision=='EXCLUDE'].reason.str.split(':').str[0].value_counts().to_string())
print(out[out.decision!='EXCLUDE'].groupby(['decision','reason']).size().to_string())
inc=out[out.decision.isin(['INCLUDE-CPT','INCLUDE-AFTER-FIX'])]
print(pd.crosstab(inc.primary_domain,inc.source,margins=True).sort_values('All',ascending=False).to_string())
ab=out[out.decision=='ABSTRACT-ONLY']
print(pd.crosstab(ab.primary_domain,ab.selected,margins=True).sort_values('All',ascending=False).head(20).to_string())
print(pd.crosstab([out.source,out.selected,out.journal_tier.replace('', 'none')],out.tier).to_string())
