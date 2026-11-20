import json, re
from collections import Counter, defaultdict
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
c = Counter(); by = defaultdict(list)
for r in rows:
    for t in r['sk']['source_tokens']:
        c[t] += 1; by[t].append(r['id'])
print('docs with 0 tokens (besides case_no):', sum(1 for r in rows if len([t for t in r['sk']['source_tokens'] if not re.search(r'\d고|\d노|\d도|\d나|\d가', t)]) == 0))
print('unique', len(c), 'total', sum(c.values()))
suf = Counter()
for t in c:
    for s in ('경찰서','지구대','파출소','지방법원','고등법원','지원','검찰청','구청','시청','군청','도청','역','대학교','병원','은행','초등학교','중학교','고등학교'):
        if t.endswith(s): suf[s] += 1; break
    else:
        suf['지명/상호/기타'] += 1
print(suf)
for s in ('역','병원','은행','지원'):
    print(s, sorted(t for t in c if t.endswith(s)))
# 조사 붙은 꼴
print('조사 의심', sorted(t for t in c if re.search(r'(으로|에서|에게|까지|부터)$', t)))
print('한글 1~2자', sorted(t for t in c if re.fullmatch(r'[가-힣]{1,2}', t)))
other = sorted(t for t in c if not re.search(r'(경찰서|지구대|파출소|지방법원|고등법원|지원|검찰청|구청|시청|군청|도청|역|대학교|병원|은행|학교)$', t) and not re.search(r'\d', t))
print(len(other)); print(other)
