import json,collections
from collections import Counter,defaultdict
R=json.load(open('/home/knpu/.claude/jobs/e23e1d7f/tmp/bf/rows.json'))
N=len(R); T=sum(r['tokens'] for r in R)
print('blocks',N,'qa tokens(block 단독 재토큰화)',T)
def tab(key,fn=lambda r:r):
    c=Counter();t=Counter()
    for r in R: c[key(r)]+=1; t[key(r)]+=r['tokens']
    return c,t
for name,key in [('form',lambda r:r['form']),('kind',lambda r:r['kind']),('source',lambda r:r['source']),
   ('nopt',lambda r:r['nopt']),('akind',lambda r:r['akind']),('has_passage',lambda r:r['has_passage']),
   ('has_ground',lambda r:r['has_ground']),('jeongdap',lambda r:r['jeongdap']),('ground_in_before',lambda r:r['ground_in_before']),
   ('phase',lambda r:r['phase'])]:
    c,t=tab(key)
    print('\n##',name)
    for k,v in sorted(c.items(),key=lambda x:-x[1]): print('  %-28s %6d %5.1f%% | tok %9d %5.1f%%'%(k,v,100*v/N,t[k],100*t[k]/T))
# 4지 + 답줄
print('\n4보기 MCQ',sum(1 for r in R if r['nopt']==4), '2보기',sum(1 for r in R if r['nopt']==2))
c=Counter((r['form'],r['nopt'],r['akind'],r['has_ground']) for r in R if r['nopt']>0); print(c)
# 거리
import statistics
ds=[r['dist'] for r in R if r['dist'] is not None]
print('dist n',len(ds),'median',statistics.median(ds),'p90',sorted(ds)[int(.9*len(ds))])
for f in ['article_number','proviso','value_cloze','definition','span_question','case_name']:
    x=[r['dist'] for r in R if r['form']==f and r['dist'] is not None]
    if x: print(f,len(x),'median',statistics.median(x),'p90',sorted(x)[int(.9*len(x))])
# 지문 줄 개수
print('질문에 지문(본문 인용) 붙음',Counter((r['form'],r['has_passage']) for r in R if r['has_passage']))
