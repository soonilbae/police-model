import json, io, zstandard, glob, re, unicodedata, sys
from collections import Counter
D = '/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/drygen/out/casegen/casegen-pilot/ca8c2c006b3f/records/'
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
recs = []
for f in sorted(glob.glob(D + '*.jsonl.zst')):
    with open(f, 'rb') as fh:
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding='utf-8'):
            recs.append(json.loads(l))
print('records', len(recs), 'keys', sorted(recs[0].keys()))
mode = sys.argv[1] if len(sys.argv) > 1 else 'summary'
rows = {json.loads(l)['id']: json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')}
docs = json.load(open(W + 'docs.json'))
if mode == 'show':
    n = int(sys.argv[2])
    print(json.dumps(recs[n], ensure_ascii=False, indent=1)[:4500])
    sys.exit()
c = Counter(); forms = Counter(); cases = Counter()
for r in recs:
    meta = r.get('meta') or {}
    cs = meta.get('case') or {}
    forms[cs.get('form')] += 1
    cases[cs.get('case_id')] += 1
    c['has_case'] += bool(cs)
    msgs = r.get('messages') or []
    c['msgs=' + str(len(msgs))] += 1
print(c); print(forms); print('cases', len(cases), Counter(cases.values()))
# 근거 좌표 검사: evidence[].start/end 가 원천 글(판결·법령)에서 quote 와 일치?
bad = Counter(); tot = 0
for r in recs:
    cs = r['meta']['case']
    for ev in cs.get('evidence') or []:
        tot += 1
        src = ev.get('source')
        if src == 'judgment':
            doc = docs.get(ev['doc_id'])
            if doc is None:
                bad['no_doc'] += 1; continue
            t = unicodedata.normalize('NFC', doc['text'])
            seg = t[ev['start']:ev['end']]
            if seg != ev['quote']:
                bad['quote_mismatch'] += 1
                if bad['quote_mismatch'] <= 3: print('MISMATCH', ev['doc_id'], ev['start'], ev['end'], repr(seg[:50]), repr(ev['quote'][:50]))
            if ev['end'] > len(t): bad['out_of_range'] += 1
        elif src == 'law':
            bad['law_ev'] += 1
        else:
            bad['record_ev'] += 1
print('evidence total', tot, dict(bad))
