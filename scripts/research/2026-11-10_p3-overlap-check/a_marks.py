"""A: 승인 표시판(clean-marks bc8293e6c516)에서 평가 겹침 표시 문서를 읽어 원천별·갈래별 셈. 평가 글은 읽지 않음."""
import io, json, glob, sys, collections, zstandard
MARKS='/DATA/police-model/output/prep/clean-marks/bc8293e6c516/'
OUT='/DATA/police-model/work/p3-overlap-check/'
def rows(p):
    with open(p,'rb') as f:
        r=zstandard.ZstdDecompressor().stream_reader(f)
        for l in io.TextIOWrapper(r,encoding='utf-8'):
            yield json.loads(l)
cnt=collections.defaultdict(collections.Counter)
out=open(OUT+'a_marked_docs.jsonl','w')
for p in sorted(glob.glob(MARKS+'marks/shard_*.jsonl.zst')):
    for r in rows(p):
        ev=r.get('eval')
        if r['unit']!='doc' or not ev: continue
        s=r['source']; k=ev['kind']; dup=bool(r['dup'] and (r['dup']['of_reserved'] or r['dup']['rep_id']!=r['id']))
        cnt[s][k]+=1
        cnt[s]['dup_'+k]+= dup
        out.write(json.dumps({'id':r['id'],'source':s,'kind':k,'dup':dup,'flags':r['flags'],'nspan':len(ev['spans']),'spans':[(x['start'],x['end']) for x in ev['spans']],'nref':len(ev['eval_refs']),'refs':ev['eval_refs'],'input':r['input']})+'\n')
out.close()
for s in sorted(cnt): print(s, dict(cnt[s]))
