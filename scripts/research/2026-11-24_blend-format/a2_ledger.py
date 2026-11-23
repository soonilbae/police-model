"""수지·경계 독립 재계산 — docs.jsonl/bin/idx 만으로 measures 와 대조. 읽기만."""
import sys; sys.path.insert(0,'/DATA/police-model/scripts/research/2026-11-24_blend-format')
from load import *
import collections
docs=zl(ROOT+'/docs.jsonl.zst'); m=json.load(open(ROOT+'/measures.json'))
ad=m['mix.adequacy']
# 원천별 합
S=collections.defaultdict(lambda: collections.Counter())
for d in docs:
    s=S[d['source']]; s['occ']+=1; s['tok']+=d['tokens']; s['text']+=d['text_tokens']; s['qa']+=d['qa_tokens']; s['nqa']+=len(d['qa_ids'])
uni=collections.defaultdict(set)
for d in docs: uni[d['source']].add(d['doc_id'])
print('%-30s %6s %6s %10s %10s %9s %6s'%('원천','문서','등장','토큰','본문','문답','문답%'))
for k,v in sorted(S.items(),key=lambda x:-x[1]['tok']): print('%-30s %6d %6d %10d %10d %9d %5.1f%%'%(k,len(uni[k]),v['occ'],v['tok'],v['text'],v['qa'],100*v['qa']/v['tok']))
tt=sum(v['tok'] for v in S.values()); print('합',tt,'measures',ad['required_tokens']['total'],'문답',sum(v['qa'] for v in S.values()),ad['required_tokens']['domain_qa'],'본문',sum(v['text'] for v in S.values()),ad['required_tokens']['domain_text'])
# qa.by_source 대조
q=ad['qa']['by_source']
for k,v in q.items():
    if S[k]['qa']!=v['qa_tokens'] or S[k]['text']!=v['text_tokens']: print('DIFF',k,S[k]['qa'],v['qa_tokens'],S[k]['text'],v['text_tokens'])
# 경계: 첫 토큰·특수 토큰
for ds in ['main','anneal']:
    mm,lens,ptr=load(ds); starts=np.concatenate([[0],np.cumsum(lens)[:-1]])
    big=np.where(mm>=151643)[0]; ends=set((np.cumsum(lens)-1).tolist())
    print(ds,'≥151643 토큰',len(big),'문서 끝 아님',sum(1 for b in big if b not in ends),'최장',lens.max(),'>32768:',int((lens>32768).sum()),'최단',lens.min(),'첫토큰 상위',collections.Counter(mm[starts].tolist()).most_common(3))
# 위치별 원천 몫(십분위) — main
dd=[d for d in docs if d['dataset']=='main']; n=len(dd)
for dec in (0,4,9):
    seg=dd[dec*n//10:(dec+1)*n//10]; c=collections.Counter()
    for d in seg: c[d['group']]+=d['tokens']
    t=sum(c.values()); print('main 십분위',dec,{k:round(v/t,3) for k,v in c.items()})
ph=collections.defaultdict(collections.Counter)
for d in docs: ph[d['phase']][d['group']]+=d['tokens']
for p,c in ph.items(): t=sum(c.values()); print(p,{k:round(v/t,3) for k,v in c.items()})
# 되새김 상한
occ=collections.defaultdict(collections.Counter)
for d in docs: occ[d['group']][d['doc_id']]+=1
print({g:(max(c.values()),len(c)) for g,c in occ.items()})
