"""같은 사실(근거 문장)이 스트림에서 문답으로 몇 번·몇 꼴로 다시 쓰이나 — 같은 시퀀스 안 / 같은 문서 전체. 읽기만."""
import sys,json,re
from collections import Counter,defaultdict
inp=sys.argv[1]
def norm(s): return re.sub(r'\W+','',s)
g_doc=defaultdict(list)   # (doc_id,ground) -> [(seq_index, form, qid)]
g_seq=defaultdict(list)
nblocks=0; toks=0
seq_i=0
for l in open(inp):
    d=json.loads(l); seq_i+=1
    if not d['qa_ids']: continue
    segs=[m.group(1) for m in re.finditer(r'(?:^|\n\n)(물음:.*?)(?=\n\n|$)',d['text'],re.S)]
    for q,b in zip(d['qa_ids'],segs):
        p=q.split(':'); form=p[1] if p[0]=='cpt' else p[0]
        m=re.search(r'\n근거: (.*)',b)
        if m: key=norm(m.group(1))[:80]
        else:
            lines=b.split('\n'); key=norm(' '.join(lines[1:-1]))[:80]   # 근거 없는 꼴: 물음 본문(판시사항 등)
        nblocks+=1
        g_doc[(d['doc_id'],key)].append((seq_i,form,q))
        g_seq[(seq_i,key)].append((form,q))
def summarize(name,g):
    n=sum(len(v) for v in g.values())
    multi=sum(len(v) for v in g.values() if len(v)>1)
    multiform=sum(len(v) for v in g.values() if len({x[-2] if len(x)==3 else x[0] for x in v})>1)
    print(name,'블록',n,'같은 사실을 둘 이상 문답이 가진 블록 %.1f%%'%(100*multi/n),'| 서로 다른 꼴 둘 이상 %.1f%%'%(100*multiform/n),'| 사실 수',len(g))
    c=Counter(min(len(v),6) for v in g.values()); print('  사실당 문답 수 분포',sorted(c.items()))
summarize('같은 시퀀스(근거 문장 같음)',g_seq)
summarize('같은 문서 전 스트림(근거 문장 같음)',g_doc)
