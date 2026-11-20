import json, re, unicodedata
W = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/'
docs = json.load(open(W + 'docs.json'))
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
bad = {'어렵다', '어렵고', '하거나', '정당성', '조용한'}
for r in rows:
    for n in r['sk']['source_names']:
        if n in bad:
            t = unicodedata.normalize('NFC', docs[r['id']]['text'])
            k = t.find(n)
            print(r['id'], n, repr(t[max(0, k - 70):k + 30]))
for i, n in [('prec:179431', '엄철'), ('prec:186040', '권희'), ('prec:188424', '안석'), ('prec:153133', '대령')]:
    t = unicodedata.normalize('NFC', docs[i]['text'])
    k = t.rfind(n)
    print(i, repr(t[max(0, k - 60):k + 40]))
