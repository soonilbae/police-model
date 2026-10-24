"""Step3: derive quality flags from scan_raw.jsonl + meta.parquet -> quality.parquet"""
import json, re, numpy as np, pandas as pd
OUT='/DATA/police-model/work/research/2026-10-15_doc_screen/kci'
d=pd.DataFrame([json.loads(l) for l in open(f'{OUT}/scan_raw.jsonl')])
m=pd.read_parquet(f'{OUT}/meta.parquet')
d=d.merge(m[['id','language','title','title_en','journal','year','score','journal_tier','sha']],on='id',how='left')
for c in ['pages','nonspace','hangul','latin','han','cyr','arab','otherL','fffd','pua','cid','ctrl','jamo','hg_tokens','hg_single','pages_low','pages_lowimg','chars']:
    d[c]=d[c].fillna(0)
d['first_txt']=d.first_txt.fillna(''); d['last_txt']=d.last_txt.fillna('')
ns=d.nonspace; letters=d.hangul+d.latin+d.han+d.cyr+d.arab+d.otherL
d['cpp']=ns/d.pages.clip(lower=1)
d['hg_ratio']=d.hangul/(letters+1)
d['han_ratio']=d.han/(letters+1)
d['otherL_ratio']=d.otherL/(letters+1)
d['letter_ratio']=letters/(ns+1)
d['cyr_ratio']=d.cyr/(letters+1); d['arab_ratio']=d.arab/(letters+1)
d['garb_ratio']=(d.fffd+d.pua+5*d.cid)/(ns+1)
d['ctrl_ratio']=d.ctrl/(ns+1)
d['toklen']=d.hangul/(d.hg_tokens+1)
d['single_ratio']=d.hg_single/(d.hg_tokens+1)
W=re.compile(r"[A-Za-z]+"); SW=set('the of and in to is that for with are was this by on as be from'.split())
KANA=re.compile(r"[぀-ヿ]")
def ens(t):
    w=W.findall(t); return sum(1 for x in w if x.lower() in SW)/(len(w)+1)
S=set()
for hi in range(0xB0,0xC9):
    for lo in range(0xA1,0xFF):
        try: S.add(bytes([hi,lo]).decode('euc_kr'))
        except: pass
HG=re.compile('[가-힣]')
def rare(t):
    h=HG.findall(t)
    return sum(1 for c in h if c not in S)/len(h) if len(h)>=200 else 0.0
ft=d.first_txt+' '+d.last_txt
d['en_stop']=ft.map(ens); d['rare_hg']=ft.map(rare)
d['kana_ratio']=ft.map(lambda t: len(KANA.findall(t))/(len(t)+1))
def text_lang(r):
    if r.nonspace<500: return 'none'
    if r.hg_ratio>=0.25: return 'ko'
    if r.kana_ratio>0.03: return 'ja'
    if r.han_ratio>0.3: return 'zh'
    if r.cyr_ratio>0.3: return 'ru'
    if r.arab_ratio>0.3: return 'ar/fa'
    if r.en_stop>=0.12: return 'en'
    if r.en_stop>=0.03: return 'latin-other'
    if r.letter_ratio>0.85 and r.han_ratio<0.1 and r.otherL_ratio<0.1: return 'latin-other'
    return 'unknown'
d['text_lang']=d.apply(text_lang,axis=1)
def meta_lang(s):
    s=(s or '').strip()
    if s in ('한국어',): return 'ko'
    if s in ('영어','EN'): return 'en'
    if s=='': return ''
    if 'EN' in s.split('; '): return 'en+'
    return 'other'
d['meta_lang']=d.language.map(meta_lang)
TITLE_JUNK=re.compile(r"^\s*(서\s*평|書評|book review|신간\s*소개|투고\s*규정|편집\s*후기|발간사|권두언|축사|목\s*차|차\s*례|학회\s*소식|학회\s*동정|회원\s*동정|정오표|erratum|corrigendum|retraction|call for papers|editorial\b|editor'?s note|좌담|대담|특별\s*대담|인터뷰|interview with|in memoriam|추모|부고|휘보)",re.I)
TITLE_JUNK2=re.compile(r"\[서평\]|<서평>|〈서평〉|서평\s*:|book review|erratum|corrigendum|retraction note|correction to|편집\s*후기|투고\s*규정|연구윤리\s*규정",re.I)
def flags(r):
    f=[]
    if isinstance(r.open_error,str) or r.pages==0: return ['broken']
    if r.cpp<200 or (r.pages_low/max(r.pages,1))>0.5: f.append('scanned')
    if r.garb_ratio>0.03 or r.rare_hg>0.2 or r.otherL_ratio>0.3 or r.jamo/(r.hangul+r.jamo+1)>0.05: f.append('garbled')
    if 'scanned' not in f and r.text_lang=='unknown' and r.nonspace>=3000: f.append('garbled')
    if 'scanned' not in f and r.meta_lang=='ko' and HG.search(r.title or '') and r.text_lang in ('unknown','latin-other') : 
        if 'garbled' not in f: f.append('garbled')   # hangul dropped (no ToUnicode)
    if 'scanned' not in f and 'garbled' not in f and r.meta_lang in ('ko','') and len(HG.findall(r.title or ''))>=4 and r.hg_ratio<0.25 and r.letter_ratio<0.8:
        f.append('garbled')   # hangul dropped, english abstract only
    if r.hangul>2000 and r.toklen>5: f.append('nospace')
    if r.single_ratio>0.3 and r.hangul>2000: f.append('split_chars')
    if r.text_lang in ('ja','zh','ru','ar/fa','latin-other'): f.append('lang_other')
    if r.meta_lang in ('ko','en') and r.text_lang in ('ko','en') and r.meta_lang!=r.text_lang: f.append('lang_mismatch')
    if 'scanned' not in f and (r.pages<3 or r.nonspace<3000): f.append('short')
    t=(r.title or '')+' '+(r.title_en or '')
    if TITLE_JUNK.search(r.title or '') or TITLE_JUNK2.search(t): f.append('junk_title')
    if r.junk and r.pages<=6: f.append('junk_page:'+'+'.join(r.junk))
    return f
d['qflags']=d.apply(flags,axis=1)
# duplicates: sha among downloaded
d['tier_rank']=d.journal_tier.map({'core':0,'adjacent':1}).fillna(2)
d=d.sort_values(['tier_rank','score'],ascending=[True,False])
d['dup_sha']=d.duplicated('sha',keep='first') & d.sha.fillna('').ne('')
# near-dup by normalized title + year over the whole meta table (keep first by tier/score; downloaded preferred)
m['nt']=(m.title.fillna('')).str.lower().str.replace(r'[^0-9a-z가-힣]','',regex=True)
m['has_pdf']=m.id.isin(d.id).astype(int)
m['tier_rank']=m.journal_tier.map({'core':0,'adjacent':1}).fillna(2)
mm=m[m.nt.str.len()>=8].sort_values(['has_pdf','tier_rank','score'],ascending=[False,True,False])
dupt=mm[mm.duplicated(['nt','year'],keep='first')]
m_dupids=set(dupt.id)
d['dup_title']=d.id.isin(m_dupids)
def addd(r):
    f=list(r.qflags)
    if r.dup_sha: f.append('dup_sha')
    elif r.dup_title: f.append('dup_title')
    return f
d['qflags']=d.apply(addd,axis=1)
keep=['id','source','pages','letter_ratio','chars','nonspace','cpp','median_cpp','hg_ratio','text_lang','meta_lang','garb_ratio','ctrl_ratio','rare_hg','toklen','single_ratio','en_stop','qflags','junk','pages_low','open_error','ft_terms','ft_dom','neg','first_txt','last_txt']
q=d[keep].copy(); q['qflags']=q.qflags.map(lambda x:'|'.join(x)); q['junk']=q.junk.map(lambda x:'|'.join(x) if isinstance(x,list) else '')
for c in ['ft_terms','ft_dom','neg']: q[c]=q[c].map(lambda x: json.dumps(x,ensure_ascii=False) if isinstance(x,dict) else '{}')
q['open_error']=q.open_error.fillna('')
q.to_parquet(f'{OUT}/quality.parquet',index=False)
pd.Series(sorted(m_dupids)).to_frame('id').to_parquet(f'{OUT}/meta_title_dups.parquet',index=False)
from collections import Counter
for s in ['kci','doaj']:
    c=Counter(f.split(':')[0] for x in q[q.source==s].qflags for f in x.split('|') if f)
    print(s,len(q[q.source==s]),dict(c)); print(q[q.source==s].text_lang.value_counts().to_dict())
print('meta title dups (all selected/band records):',len(m_dupids))
