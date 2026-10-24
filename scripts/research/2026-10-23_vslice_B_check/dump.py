"""prep 입력(ingest text)과 출력(clean)을 문서별로 나란히 떨어뜨린다."""
import json, sys, glob, os, zstandard
ROOT = sys.argv[1]; OUT = sys.argv[2]
def rd(d):
    rows=[]
    for p in sorted(glob.glob(os.path.join(d,'documents','*.jsonl.zst'))):
        with open(p,'rb') as f:
            data = zstandard.ZstdDecompressor().stream_reader(f).read().decode('utf-8')
        rows += [json.loads(l) for l in data.splitlines() if l.strip()]
    return rows
S = json.load(open(os.path.join(os.path.dirname(ROOT),'summary.json')))
pairs = {}
for src, cd in S['clean'].items():
    m = json.load(open(os.path.join(cd,'manifest.json')))
    tcid = [p['content_id'] for p in m['parents'] if p['role']=='text'][0]
    h = tcid.split(':')[-1][:12]
    td = glob.glob(os.path.join(ROOT,'ingest','*-text',h))[0]
    pairs[src]=(td,cd)
    a, b = rd(td), rd(cd)
    with open(os.path.join(OUT, f'{src}.txt'),'w') as f:
        for x,y in zip(a,b):
            f.write(f"#### id={x.get('id')} / {y.get('id')}\n")
            f.write('IN_META '+json.dumps({k:v for k,v in x.items() if k!='text'},ensure_ascii=False)+'\n')
            f.write('OUT_META '+json.dumps({k:v for k,v in y.items() if k!='text'},ensure_ascii=False)+'\n')
            if x['text']!=y['text']:
                f.write('--IN--\n'+x['text'][:3000]+'\n--OUT--\n'+y['text'][:3000]+'\n')
            else:
                f.write('--SAME-- '+repr(x['text'][:300])+'\n')
    print(src, len(a), len(b))
json.dump({k:list(v) for k,v in pairs.items()}, open(os.path.join(OUT,'pairs.json'),'w'))
