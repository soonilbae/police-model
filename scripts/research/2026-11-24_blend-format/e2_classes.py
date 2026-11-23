"""문답 꼴 묶음별 몫(표본·전체 가중). 묶음: 닫힌 한 줄 단답 / 인용문 붙은 단답·목록 / 참거짓 / 4지 객관식 / 2지 객관식. 읽기만. e1 과 같은 가중."""
import json,collections
exec(open('/DATA/police-model/scripts/research/2026-11-24_blend-format/e1_reweight.py').read().split("form=collections.Counter()")[0].replace("print(","(lambda *a,**k:None)("))
def cls(r):
    if r['nopt']==4: return '4지 객관식(보기 A~D·답: 글자+글)'
    if r['nopt']==2: return '2지 객관식(판시 극성 A/B)'
    if r['akind']=='true_false': return '참/거짓 판정(진술 인용)'
    if r['has_passage']: return '인용문 붙은 단답·목록'
    return '닫힌 한 줄 단답(보기·인용 없음)'
ct=collections.defaultdict(collections.Counter)
for r in rows: ct[r['source']][cls(r)]+=r['tokens']
tot_s=collections.Counter(); tot_f=collections.Counter()
for s,c in ct.items():
    t=sum(c.values())
    for k,v in c.items():
        tot_s[k]+=v
        if s in est: tot_f[k]+=est[s][2]*v/t
S=sum(tot_s.values()); F=sum(tot_f.values())
print('%-34s %8s %8s'%('묶음','표본%','전체가중%'))
for k in sorted(tot_s,key=lambda k:-tot_s[k]): print('%-34s %7.1f%% %8.1f%%'%(k,100*tot_s[k]/S,100*tot_f[k]/F))
print('\n표본 문답 토큰 %.0f만 = 스트림의 %.2f%%; 4지 객관식 = 스트림의 %.3f%% (표본) / %.3f%% (전체 가중)'%(S/1e4,100*S/93347050,100*tot_s['4지 객관식(보기 A~D·답: 글자+글)']/93347050,100*tot_f['4지 객관식(보기 A~D·답: 글자+글)']/TP))
n4=sum(1 for r in rows if r['nopt']==4); print('4지 블록 수',n4,'(블록의 %.1f%%)'%(100*n4/len(rows)))
