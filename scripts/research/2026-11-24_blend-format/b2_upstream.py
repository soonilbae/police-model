"""입력 정제 산출별 전체 문서 수·상류 제외 수(전체) 대 표본(blend 장부) 비교. 읽기만."""
import json,re
R='/DATA/police-model/output/mix/blend-main-qwen3-4b/2dd8eddc82e8/'
cfg=json.loads(open(R+'resolved_config.yaml').read().split('\n',3)[3].split('\n"params_hash_excludes"')[0].rsplit('},',1)[0]+'}') if False else None
txt=open(R+'resolved_config.yaml').read()
i=txt.index('"corpus": ['); j=txt.index(']',i)
paths=re.findall(r'"path": "<output>/([^"]+)"',txt[i:j])
led=json.load(open(R+'measures.json'))['mix.blend_ledger']['docs']['by_input']
for k,p in enumerate(paths):
    m=json.load(open('/DATA/police-model/output/'+p+'/measures.json'))
    ex=m.get('prep.excluded_docs'); l=m.get('prep.ledger',{})
    b=led[f'corpus[{k}]']
    tot=l.get('out')
    exn={a:v for a,v in (ex or {}).items() if v}
    print(k,p.split('/')[1],'| 전체 out',tot,'제외',exn,'(%.1f%%)'%(100*sum(exn.values())/tot if tot else 0),'| 표본 in',b['in'],'upstream',b['dropped']['excluded_upstream'],'(%.1f%%)'%(100*b['dropped']['excluded_upstream']/max(1,b['in'])),'out',b['out'], '| prep.sample', m.get('prep.sample') and m['prep.sample'].get('limit'))
