"""문답이 열린 책인가 — 정답(또는 MCQ 정답 보기 글)이 같은 시퀀스 앞쪽 본문에 그대로 있나, 꼴별. 읽기만."""
import sys,json,re
from collections import Counter,defaultdict
def norm(s): return re.sub(r'\W+','',s)
tot=Counter(); inb=Counter(); inb_ground=Counter(); nog=Counter()
for l in open(sys.argv[1]):
    d=json.loads(l)
    if not d['qa_ids']: continue
    t=d['text']
    segs=[(m.start(1),m.group(1)) for m in re.finditer(r'(?:^|\n\n)(물음:.*?)(?=\n\n|$)',t,re.S)]
    for q,(s,b) in zip(d['qa_ids'],segs):
        p=q.split(':'); form=p[1] if p[0]=='cpt' else p[0]
        lines=b.split('\n'); ai=next(i for i,x in enumerate(lines) if x.startswith('답:'))
        gi=next((i for i,x in enumerate(lines) if x.startswith('근거:')),len(lines))
        ans='\n'.join(lines[ai:gi])[2:].strip()
        ans=re.sub(r'^[A-D]\. ','',ans)
        if ans in('참','거짓','적극','소극'): form_key=form+'(판정)'; a=None
        else: a=norm(ans)[:40]
        before=norm(t[:s])
        tot[form]+=1
        if a is None: nog[form]+=1; continue
        if a and a in before: inb[form]+=1
print('%-26s %6s %8s %s'%('꼴','블록','정답글이 앞 본문에 그대로(%)','판정형(참거짓·극성)=정답 글 없음'))
T=I=0
for f,n in tot.most_common():
    print('%-26s %6d %8.1f%%  판정형 %d'%(f,n,100*inb[f]/max(1,n-nog[f]),nog[f])); T+=n-nog[f]; I+=inb[f]
print('전체(판정형 제외) %.1f%%'%(100*I/T))
