"""전 문서 되살림 → tmp/docs_text.jsonl (읽기만). 사용: .venv/bin/python -I b1_decode.py <out>"""
import sys; sys.path.insert(0,'/DATA/police-model/scripts/research/2026-11-24_blend-format')
from load import *
out=sys.argv[1]
tk=Tokenizer.from_file(TOK)
docs=zl(ROOT+'/docs.jsonl.zst')
f=open(out,'w')
for ds in ['main','anneal']:
    mm,lens,ptr=load(ds)
    dd=[d for d in docs if d['dataset']==ds]
    assert len(dd)==len(lens)
    starts=np.concatenate([[0],np.cumsum(lens)[:-1]])
    B=2000
    for s in range(0,len(dd),B):
        seqs=[mm[starts[i]:starts[i]+lens[i]-1].tolist() for i in range(s,min(s+B,len(dd)))]
        txt=tk.decode_batch(seqs)
        for d,t in zip(dd[s:s+B],txt):
            d=dict(d); d['text']=t; f.write(json.dumps(d,ensure_ascii=False)+'\n')
f.close()
