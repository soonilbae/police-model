"""섞인 문답 꼴 분포 — 시퀀스 안 「물음/답/근거」 블록을 되읽어 꼴·보기·지문·정답 표기·근거 위치를 센다. 읽기만.
사용: .venv/bin/python -I c3_forms.py <docs_text.jsonl> <out.json>"""
import sys,json,re,collections
sys.path.insert(0,'/DATA/police-model/scripts/research/2026-11-24_blend-format')
from tokenizers import Tokenizer
TOK='/DATA/police-model/output/ckpt/model-tokenizer.qwen3-4b-base/23566be1e0d4/tokenizer/tokenizer.json'
tk=Tokenizer.from_file(TOK)
inp,outp=sys.argv[1],sys.argv[2]
OPT=re.compile(r'^([A-D])\. ')
def norm(s): return re.sub(r'\s+','',s)
rows=[]
for l in open(inp):
    d=json.loads(l)
    if not d['qa_ids']: continue
    t=d['text']
    # 블록 경계: '\n\n' 로 나눈 문단 중 '물음:' 시작
    pos=0; segs=[]
    for m in re.finditer(r'(?:^|\n\n)(물음:.*?)(?=\n\n|$)',t,re.S):
        segs.append((m.start(1),m.end(1),m.group(1)))
    assert len(segs)==len(d['qa_ids']),(d['doc_id'],len(segs),len(d['qa_ids']))
    for q,(s,e,b) in zip(d['qa_ids'],segs):
        p=q.split(':'); form=p[1] if p[0]=='cpt' else p[0]
        kind='rule' if p[0]=='cpt' else 'gen'
        lines=b.split('\n')
        qline=lines[0][len('물음:'):].strip()
        # 답 줄 위치
        ai=next(i for i,x in enumerate(lines) if x.startswith('답:'))
        gi=next((i for i,x in enumerate(lines) if x.startswith('근거:')),None)
        qbody=lines[1:ai]                       # 물음 다음 ~ 답 전
        opts=[x for x in qbody if OPT.match(x)]
        passage=[x for x in qbody if not OPT.match(x)]
        ans=lines[ai][len('답:'):].strip()
        ground=(lines[gi][len('근거:'):].strip() if gi is not None else '')
        if gi is not None: ans_full='\n'.join(lines[ai:gi])
        else: ans_full='\n'.join(lines[ai:])
        # 정답 표기 꼴
        if re.match(r'^[A-D]\. ',ans): akind='letter+text'
        elif ans in('참','거짓'): akind='true_false'
        elif '\n' in ans_full: akind='list'
        elif len(ans)>60: akind='sentence'
        else: akind='span'
        # 근거가 앞 본문에 있나(공백 무시)
        before=norm(t[:s]); g=norm(ground)
        gin=None if not g else (g[:60] in before)
        # 근거 위치 → 블록까지 거리(글자)
        dist=None
        if g:
            nb=norm(t[:s]); k=nb.rfind(g[:60])
            dist=(len(nb)-k) if k>=0 else None
        nt=len(tk.encode(b).ids)
        has_jeongdap=('정답' in b)
        rows.append(dict(source=d['source'],group=d['group'],phase=d['phase'],form=form,kind=kind,nopt=len(opts),
            has_passage=bool(passage),q_has_round=bool(re.search(r'위 내용|위 글|다음 글|다음 문장|다음 판시사항|다음 진술',qline+'\n'.join(passage))),
            akind=akind,has_ground=gi is not None,ground_in_before=gin,dist=dist,tokens=nt,
            last_line_is_answer=(gi is None),jeongdap=has_jeongdap,qlen=len(qline),alen=len(ans),
            seq_pos=s/ max(1,len(t)),chunked=d['chunked'],doc=d['doc_id']))
json.dump(rows,open(outp,'w'),ensure_ascii=False)
print(len(rows))
