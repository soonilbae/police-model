import json, re
from collections import Counter

rows = [json.loads(l) for l in open('/tmp/de6/law_cands.jsonl')]
t10 = [r for r in rows if r['t'] == 'article_cloze' and r['why'] is None and r['creason'] is None]
c = Counter()
ex = {}
for r in t10:
    body = r['q'].split('\n', 1)[1]
    i = body.index('＿＿')
    u = re.sub(r'[\d,\.\s]', '', r['a'])
    tail = body[i + 2:i + 4]
    c[(u, tail)] += 1
    ex.setdefault((u, tail), (r['a'], body[max(0, i - 12):i + 14]))
want = [('세', '대'), ('세', '제'), ('세', '월'), ('세', '가'), ('회', '계'), ('회', '용'), ('일', '반'), ('원', '칙'), ('명', '칭'), ('분', '기'), ('분', '야'), ('초', '과'), ('배', '당'), ('배', '출'), ('층', '수')]
for u, nx in want:
    tot = sum(v for (uu, t), v in c.items() if uu == u and t[:1] == nx)
    sample = [(k, ex[k]) for k in ex if k[0] == u and k[1][:1] == nx][:2]
    print(u, nx, tot, sample)
# 단위 뒤에 한글이 이어지고 그 두 글자가 일반 낱말 후보인 상위
print(c.most_common(0))
cc = Counter()
for (u, t), v in c.items():
    if re.match(r'[가-힣]', t[:1]):
        cc[(u, t[:1])] += v
print([x for x in cc.most_common(60) if x[0][1] not in '으이의에을를은는도로과와내간까만씩마다부터'][:40])
