"""B: 표시된 문서를 평가 색인(메모리에만)에 다시 대조해 겹침 구간의 구조(갈래·길이·위치·평가 원천·줄기 덮는 비율)를 문서별로 기록.
출력에는 평가 글도 겹친 글도 쓰지 않음 — 좌표·길이·원천 이름·문서 id 만. (머리 글은 겹침이 120자 뒤에서 시작할 때만 제목 확인용으로 따로 남김)"""
import io, json, sys, glob, os, time, collections, multiprocessing as mp
sys.path.insert(0,'/DATA/police-model/tools/prep/src')
import zstandard
from pmodel_prep import evalmatch as EM
OUT='/DATA/police-model/work/p3-overlap-check/'
MARKS=json.load(open('/DATA/police-model/output/prep/clean-marks/bc8293e6c516/marks.json'))
CLEAN={i['content_id']:i['source'] for i in MARKS['inputs'] if i['role']=='clean'}
EVALQA=[i['content_id'] for i in MARKS['inputs'] if i['role']=='eval_qa']
def dir_of(cid):
    h=cid.split(':')[-1][:12]
    g=glob.glob(f'/DATA/police-model/output/*/*/{h}')
    assert len(g)==1,(cid,g)
    return g[0]
def rows(p):
    with open(p,'rb') as f:
        r=zstandard.ZstdDecompressor().stream_reader(f)
        for l in io.TextIOWrapper(r,encoding='utf-8'):
            yield json.loads(l)
# 평가 id
reg=dir_of('merkle:sha256:'+'027266b774e9')  # 접두만으로 찾음
eval_ids=set()
for p in sorted(glob.glob(reg+'/units/shard_*.jsonl.zst')):
    for u in rows(p):
        if u['kind']=='record': eval_ids.add(u['doc_id'])
print('eval ids',len(eval_ids),flush=True)
t=time.time()
ix=EM.build_index([dir_of('x'+c) if False else glob.glob(f'/DATA/police-model/output/ingest/*/{c.split(":")[-1][:12]}')[0] for c in EVALQA],eval_ids,45)
print('index',len(ix.refs),len(ix.segs),time.time()-t,flush=True)
marked={}
for l in open(OUT+'a_marked_docs.jsonl'):
    r=json.loads(l); marked[r['id']]=r
def work(path):
    out=[]
    for rec in rows(path):
        m=marked.get(rec['id'])
        if m is None or rec['source']!=m['source']: continue
        text=rec['text']
        norm,nmap=EM.norm_with_map(text)
        ms=EM.find_matches(ix,norm,nmap)
        mm=[]
        for x in ms:
            seg=ix.segs[x.segment_id]
            mm.append((x.kind,ix.sources[x.eval_idx],x.eval_idx,x.length,len(seg.norm),x.t_start,x.t_end,x.segment_id,x.e_start,x.e_end,len(seg.nmap.text)))
        head=None
        if mm and min(a[5] for a in mm)>=120: head=text[:70].replace('\n',' ')
        out.append({'id':rec['id'],'source':rec['source'],'mark_kind':m['kind'],'dup':m['dup'],'chars':len(text),'norm':len(norm),'m':mm,'mspans':m['spans'],'head':head,'role':(rec.get('metadata') or {}).get('doc_role')})
    return out
if __name__=='__main__':
    files=[]
    srcs0={m['source'] for m in marked.values()}
    for cid,src in CLEAN.items():
        if src not in srcs0: continue
        d=dir_of(cid)
        for p in sorted(glob.glob(d+'/documents/shard_*.jsonl.zst')): files.append(p)
    # 표시 문서가 있는 원천만
    srcs={m['source'] for m in marked.values()}
    files=[p for p in files if True]
    with mp.get_context('fork').Pool(40) as pool, open(OUT+'b_docs.jsonl','w') as fo:
        n=0
        for res in pool.imap_unordered(work,files,chunksize=1):
            for r in res: fo.write(json.dumps(r,ensure_ascii=False)+'\n'); n+=1
        print('docs',n,time.time()-t)
