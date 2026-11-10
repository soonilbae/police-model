"""J: 최종 분류·원천별 표. 원천 문서 종류는 문서 id 꼴로, 문제집 꼴은 books 문서의 ①~⑤·질문 표현 유무로(학습 쪽 글에서만 — 평가 글 아님)."""
import json,collections,re,glob,io,zstandard,hashlib,multiprocessing as mp
OUT='/DATA/police-model/work/p3-overlap-check/'
F=json.load(open(OUT+'f_class.json'))
CPT=json.load(open('/DATA/police-model/output/mix/token-census.qwen3-8b-base/b94d9960c75f/measures.json'))['mix.chars_per_token']['by_source']
POOL=['aihub_121_corpus','aihub_115','aihub_admin','aihub_criminal','aihub_books','aihub_national_archives','kci','police_manual','police_journal','police_textbook','aihub_019','hf_fineweb_edu_10bt']
D=[f for f in F if f['mark'] in('item','item_answer') and not f['dup'] and f['source'] in POOL]
# books 문제집 꼴
d='/DATA/police-model/output/prep/aihub-books-clean/fab7b4fb3766'
circ=re.compile('[①②③④⑤]'); q=re.compile(r'(다음 중|옳은 것|옳지 않은 것|옳은 설명|적절하지 않|틀린 것|맞는 것|모두 고르|몇 개|올바른 것)')
ids={f['id'] for f in D if f['source']=='aihub_books'}
def rows(p):
    with open(p,'rb') as f:
        r=zstandard.ZstdDecompressor().stream_reader(f)
        for l in io.TextIOWrapper(r,encoding='utf-8'): yield json.loads(l)
def work(p):
    return {r['id']:bool(circ.search(r['text']) or q.search(r['text'])) for r in rows(p) if r['id'] in ids}
exam={}
with mp.get_context('fork').Pool(40) as pool:
    for res in pool.imap_unordered(work,sorted(glob.glob(d+'/documents/shard_*.jsonl.zst'))): exam.update(res)
def b1(f):
    i=f['id'];s=f['source']
    if s=='aihub_019': return True
    if s in('aihub_admin','aihub_criminal'): return bool(re.match(s+r':(law|prec|decision|interp):',i))
    if s=='aihub_115': return bool(re.match(s+r':(prec|adjud):',i))
    if s=='aihub_121_corpus': return bool(re.search(r'source(25|15)[/:]',i))
    return False
def cls(f):
    if f['noncanon_cov_max']>=0.5 and f['noncanon_share']<0.5: return 'a?'
    if b1(f): return 'b1'
    if f['source']=='aihub_books' and exam.get(f['id']): return 'c_exam'
    if (f['canon_share'] or 0)>=0.9: return 'b2'
    return 'c'
for f in D: f['final']=cls(f)
json.dump(D,open(OUT+'j_final.json','w'),ensure_ascii=False)
tab=collections.defaultdict(collections.Counter)
for f in D:
    t=tab[f['source']]; c=f['final']
    t['docs']+=1; t['chars']+=f['chars']; t[c]+=1; t[c+'_chars']+=f['chars']
tot=collections.Counter()
for s in POOL:
    t=tab[s]; tot.update(t)
    print(s,{k:v for k,v in t.items()})
print('TOTAL',dict(tot))
tok=collections.Counter()
for f in D:
    cp=CPT.get(f['source']) or 1.5
    tok[f['final']]+=f['chars']/cp; tok['all']+=f['chars']/cp
print('tokens est',{k:int(v) for k,v in tok.items()})
tok_s=collections.defaultdict(collections.Counter)
for f in D:
    cp=CPT.get(f['source']) or 1.5; tok_s[f['source']][f['final']]+=f['chars']/cp
json.dump({s:{k:int(v) for k,v in t.items()} for s,t in tok_s.items()},open(OUT+'j_tokens.json','w'))
