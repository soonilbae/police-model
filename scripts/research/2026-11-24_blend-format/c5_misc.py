"""문답 블록 부가 점검 — 정답 글자 분포·참/거짓 분포·「위 내용」 머리말·「정답」 낱말·QA 이웃 구조. 읽기만."""
import sys,json,re
from collections import Counter
inp=sys.argv[1]
L=Counter();TF=Counter();lead=0;nb=0;jd=[];adj=Counter();qa_run=Counter();after_text=Counter();first_in_seq=Counter()
mcq_len=[]
for l in open(inp):
    d=json.loads(l)
    if not d['qa_ids']: continue
    paras=re.split(r'\n\n+',d['text'])
    kinds=['Q' if p.startswith('물음:') else 'T' for p in paras]
    # 연속 QA 길이
    run=0
    for k in kinds+['T']:
        if k=='Q': run+=1
        else:
            if run: qa_run[min(run,10)]+=1; run=0
    if kinds[-1]=='Q': adj['seq ends with QA']+=1
    adj['seq']+=1
    if kinds[0]=='Q': first_in_seq['first para QA']+=1
    for i,p in enumerate(paras):
        if not p.startswith('물음:'): continue
        nb+=1
        if re.search(r'위 내용|위 글|위 본문|위 지문|위의 내용|다음 글을 읽|다음 내용을 바탕',p): lead+=1
        if '정답' in p: jd.append(p[:200])
        m=re.search(r'\n답: ([A-D])\. ',p)
        if m and re.search(r'\nA\. ',p): L[m.group(1)]+=1
        m=re.search(r'\n답: (참|거짓)\n',p+'\n')
        if m: TF[m.group(1)]+=1
        after_text['prev is text' if i>0 and kinds[i-1]=='T' else ('prev is QA' if i>0 else 'seq start')]+=1
print('blocks',nb,'위 내용 머리말',lead)
print('정답 낱말 든 블록',len(jd)); print([j[:150] for j in jd])
print('MCQ 정답 글자',L)
print('참/거짓',TF)
print('연속 QA 길이',sorted(qa_run.items()))
print(adj,first_in_seq,after_text)
