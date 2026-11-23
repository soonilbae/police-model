"""표본 대 전체(census) 원천 몫 — 전체는 token-census.qwen3-8b-base/70e25c9c02d0(11-10) tokens_kept. 읽기만."""
import json
R='/DATA/police-model/output/mix/'
c=json.load(open(R+'token-census.qwen3-8b-base/70e25c9c02d0/census.json'))
full={}
for inp,v in c['by_input'].items():
    if inp=='admrul-hwp-md-clean': continue
    for s,x in v['by_source'].items(): full[s]=full.get(s,0)+x['tokens_kept']
m=json.load(open(R+'blend-main-qwen3-4b/2dd8eddc82e8/measures.json'))['mix.adequacy']['sources']
samp={s['source']:s['unique_tokens'] for s in m}
print('inputs',list(c['by_input']))
dom=[s for s in samp]
tf=sum(full.get(s,0) for s in dom); ts=sum(samp.values())
print('%-32s %12s %8s | %12s %8s | 비'%('원천','전체토큰','몫','표본고유','몫'))
for s in dom:
    f=full.get(s,0)
    print('%-32s %12d %7.2f%% | %12d %7.2f%% | %.2f 표본/전체=%.3f'%(s,f,100*f/tf,samp[s],100*samp[s]/ts,(samp[s]/ts)/(f/tf) if f else 0,samp[s]/f if f else 0))
print('others in census:',{k:v for k,v in full.items() if k not in dom})
