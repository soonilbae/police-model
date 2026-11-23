"""표본 문답 꼴 몫을 전체 실행 비중으로 다시 가중. 읽기만.
전체 통과 토큰(㉡ 어림) = census(qwen3-8b-base 70e25c9c02d0, 11-10) tokens_kept × 반복 상한(법령 4·행정규칙 4·판례 그룹 2·KCI 1·경찰 1)
원천별 문답 토큰 비 = 표본 measures mix.adequacy.qa.by_source 의 qa_tokens / text_tokens (문서당 비라 표본 편중에 둔감하다고 가정).
꼴 몫 = 표본 원천별 rows.json(토큰 가중)."""
import json,collections
R='/DATA/police-model/output/mix/'
c=json.load(open(R+'token-census.qwen3-8b-base/70e25c9c02d0/census.json'))
full=collections.Counter()
for inp,v in c['by_input'].items():
    if inp=='admrul-hwp-md-clean': continue
    for s,x in v['by_source'].items(): full[s]+=x['tokens_kept']
ep={'law':4,'admrul':4,'kci':1,'police_manual':1,'police_journal':1,'police_textbook':1,'police_investigation_textbook':1,'police_offense_directive':1,
    'aihub_019':2,'aihub_115':2,'aihub_admin':2,'aihub_criminal':2,'precedent':2}
m=json.load(open(R+'blend-main-qwen3-4b/2dd8eddc82e8/measures.json'))['mix.adequacy']['qa']['by_source']
rows=json.load(open('/home/knpu/.claude/jobs/e23e1d7f/tmp/bf/rows.json'))
form_tok=collections.defaultdict(collections.Counter)
for r in rows: form_tok[r['source']][r['form']]+=r['tokens']
est={}
for s,e in ep.items():
    if s not in m: continue
    ratio=m[s]['qa_tokens']/m[s]['text_tokens']
    est[s]=(full[s]*e, ratio, full[s]*e*ratio)
TP=sum(v[0] for v in est.values()); TQ=sum(v[2] for v in est.values())
print('전체 통과 토큰 어림(억) %.2f, 문답 토큰 어림(억) %.2f, 문답/통과 %.2f%%'%(TP/1e8,TQ/1e8,100*TQ/TP))
print('%-30s %10s %7s %9s %7s'%('원천','통과(억)','qa비%','qa(만)','qa몫%'))
for s,(p,r,q) in sorted(est.items(),key=lambda x:-x[1][2]): print('%-30s %10.2f %7.2f %9.1f %7.1f'%(s,p/1e8,100*r,q/1e4,100*q/TQ))
form=collections.Counter()
for s,(p,r,q) in est.items():
    tot=sum(form_tok[s].values())
    if not tot: continue
    for f,t in form_tok[s].items(): form[f]+=q*t/tot
print('\n전체 가중 꼴 몫(문답 토큰 기준)'); 
for f,t in form.most_common(): print('  %-26s %5.1f%%   (표본 그대로 %5.1f%%)'%(f,100*t/TQ,100*sum(form_tok[s][f] for s in form_tok)/sum(sum(x.values()) for x in form_tok.values())))
mcq=form['article_number']+form['holding_polarity']
print('\n4지 객관식(article_number) 문답 토큰 %.1f%% / 전체 스트림 %.3f%% ; 2지 판시 극성 %.1f%%'%(100*form['article_number']/TQ,100*form['article_number']/TP,100*form['holding_polarity']/TQ))
