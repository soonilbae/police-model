"""blend 이 쓴 표본판 차단 목록(blocklist-ext v1: 14894d1d729c) 대 승인 전체판(c71b6c19fac7)·pbench 차단목록으로 섞인 문답 블록의 열쇠를 대조. 읽기만.
열쇠 = tools/mix norm.keys(question, answer) 와 같은 규칙(그 파일을 경로로 읽어 씀 — 제품 코드 수정 없음)."""
import sys,json,re,importlib.util,zstandard,io,glob,collections
spec=importlib.util.spec_from_file_location('mixnorm','/DATA/police-model/tools/mix/src/pmodel_mix/norm.py'); N=importlib.util.module_from_spec(spec); spec.loader.exec_module(N)
O='/DATA/police-model/output/'
def load_ext(p):
    S=collections.defaultdict(set)
    for f in glob.glob(O+'eval/blocklist-ext-v01/'+p+'/derived/*.zst'):
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(f,'rb')),encoding='utf8'):
            if l.strip(): r=json.loads(l); S[r['kind']].add(r['key'])
    return S
v1=load_ext('14894d1d729c'); v2=load_ext('c71b6c19fac7')
print('ext v1 열쇠',{k:len(v) for k,v in v1.items()},'v2(승인)',{k:len(v) for k,v in v2.items()},'v1⊂v2:',all(v1[k]<=v2[k] for k in v1))
# pbench blocklist
pb=collections.defaultdict(set)
for f in glob.glob(O+'pbench/blocklist-v01/c071258a33a6/derived/*')+glob.glob(O+'pbench/blocklist-v01/c071258a33a6/ids/*'):
    try:
        op=zstandard.ZstdDecompressor().stream_reader(open(f,'rb')) if f.endswith('.zst') else open(f,'rb')
        for l in io.TextIOWrapper(op,encoding='utf8'):
            if l.strip():
                r=json.loads(l)
                if 'key' in r: pb[r.get('kind','?')].add(r['key'])
    except Exception as e: print(f,e)
print('pbench 열쇠',{k:len(v) for k,v in pb.items()})
hit=collections.Counter(); n=0
for l in open(sys.argv[1]):
    d=json.loads(l)
    if not d['qa_ids']: continue
    for m in re.finditer(r'(?:^|\n\n)(물음:.*?)(?=\n\n|$)',d['text'],re.S):
        b=m.group(1); lines=b.split('\n'); ai=next(i for i,x in enumerate(lines) if x.startswith('답:'))
        gi=next((i for i,x in enumerate(lines) if x.startswith('근거:')),len(lines))
        qs={'q_first':lines[0][3:].strip(),'q_body':'\n'.join([lines[0][3:].strip()]+lines[1:ai])}
        ans='\n'.join(lines[ai:gi])[2:].strip()
        n+=1
        for qn,q in qs.items():
            k=N.keys(q,ans)
            for kind in('question','question_answer'):
                if k[kind] in v1[kind]: hit[(qn,'ext_v1',kind)]+=1
                if k[kind] in v2[kind]: hit[(qn,'ext_v2',kind)]+=1
                if k[kind] in pb.get(kind,()): hit[(qn,'pbench',kind)]+=1
print('블록',n); print(dict(hit))
