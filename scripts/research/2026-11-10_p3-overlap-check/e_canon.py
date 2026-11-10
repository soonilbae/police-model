"""E: 정본 원천(law·precedent·admrul 두 run)에도 같은 평가 구간이 있는지 — 평가 구간별 (평가 좌표) 일치 구간 합집합을 모음. 글 출력 없음."""
import io, json, sys, glob, time, collections, multiprocessing as mp
sys.path.insert(0,'/DATA/police-model/scripts/research/2026-11-10_p3-overlap-check')
import b_match as B   # 색인 구축(모듈 적재 때 한 번)
EM=B.EM
def work(path):
    segs=collections.defaultdict(set); docs=collections.Counter(); n=0
    for rec in B.rows(path):
        norm,nmap=EM.norm_with_map(rec['text'])
        for x in EM.find_matches(B.ix,norm,nmap):
            segs[x.segment_id].add((x.e_start,x.e_end))
            docs[x.segment_id]+=1
        n+=1
    return dict(segs),dict(docs),n
if __name__=='__main__':
    files=[]
    for cid,src in B.CLEAN.items():
        if src in ('law','precedent','admrul'):
            files+=sorted(glob.glob(B.dir_of(cid)+'/documents/shard_*.jsonl.zst'))
    print(len(files),'files',flush=True)
    agg=collections.defaultdict(set); dc=collections.Counter(); N=0; t=time.time()
    with mp.get_context('fork').Pool(60) as pool:
        for segs,docs,n in pool.imap_unordered(work,files,chunksize=1):
            for s,v in segs.items(): agg[s]|=v
            dc.update(docs); N+=n
    json.dump({'segs':{str(k):sorted(v) for k,v in agg.items()},'docs':{str(k):v for k,v in dc.items()},'N':N},open(B.OUT+'e_canon.json','w'))
    print('docs',N,'segs',len(agg),time.time()-t)
