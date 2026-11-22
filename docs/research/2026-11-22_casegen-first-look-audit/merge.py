import json, sys, collections
import os; d=os.path.dirname(os.path.abspath(__file__))+'/'
def load(f):
    I={};C={}
    for l in open(d+f):
        l=l.strip()
        if not l: continue
        x=json.loads(l); (I if x['type']=='item' else C)[x['id']]=x
    return I,C
AI,AC=load('a_opus.jsonl'); BI,BC=load('b_sonnet.jsonl')
ids=sorted(set(AI)|set(BI)); print('items',len(AI),len(BI),'cases',len(AC),len(BC))
n=len(ids)
for key in ['defect','d1_wrong_knowledge','d2_ambiguous','d3_solvable_without_record','d4_form_flaw','d5_source_exposure']:
    both=[i for i in ids if AI.get(i,{}).get(key) and BI.get(i,{}).get(key)]
    a=[i for i in ids if AI.get(i,{}).get(key) and not BI.get(i,{}).get(key)]
    b=[i for i in ids if BI.get(i,{}).get(key) and not AI.get(i,{}).get(key)]
    print(f'\n{key}: 일치 {len(both)}/{n}={len(both)/n:.1%}  A만 {len(a)} B만 {len(b)}')
    for i in both: print('  both',i)
    for i in a: print('  A',i)
    for i in b: print('  B',i)
print('\n쓸모 A',collections.Counter(x['usefulness'] for x in AI.values()),'B',collections.Counter(x['usefulness'] for x in BI.values()))
print('꼴 A',collections.Counter(x.get('d4_kind','') for x in AI.values() if x.get('d4_form_flaw')),'B',collections.Counter(x.get('d4_kind','') for x in BI.values() if x.get('d4_form_flaw')))
for key in ['case_defect','virtualization_broken','internal_contradiction','unmarked_invention']:
    cs=sorted(set(AC)|set(BC))
    print(key,'일치',[c for c in cs if AC.get(c,{}).get(key) and BC.get(c,{}).get(key)],'A만',[c for c in cs if AC.get(c,{}).get(key) and not BC.get(c,{}).get(key)],'B만',[c for c in cs if BC.get(c,{}).get(key) and not AC.get(c,{}).get(key)])
print('\n--- 문항 메모')
for i in ids: print(i,'\n A:',AI.get(i,{}).get('usefulness'),AI.get(i,{}).get('note'),'\n B:',BI.get(i,{}).get('usefulness'),BI.get(i,{}).get('note'))
print('\n--- 사건 메모')
for c in sorted(set(AC)|set(BC)): print(c,'\n A:',AC.get(c,{}).get('note'),'\n B:',BC.get(c,{}).get('note'))
