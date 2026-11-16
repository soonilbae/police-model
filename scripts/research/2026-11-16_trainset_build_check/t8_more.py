import json, random, re
from collections import Counter

rows = [json.loads(l) for l in open('/tmp/de6/prec_cands.jsonl')]
t8 = [r for r in rows if r['t'] == 'reference_articles' and r['why'] is None and r['creason'] is None]
for r in t8:
    if r['id'].endswith(':prec:100006:참조조문') or r['id'] == 'reference_articles:prec:100006:참조조문':
        print(r['id'], repr(r['q'][:300]), '\nRAW REF=', repr(r['a']), '\nRL=', r['rl_e'])
un = [r for r in t8 if r['rl_why'] == 'reference_unparsed']
print('unparsed', len(un))
from collections import Counter
sub = Counter()
for r in un:
    a = r['a']
    if re.search(r'\(.*\)', a) and '구' in a:
        sub['paren_old_law'] += 1
    elif not re.search(r'제\s*\d+\s*조', a):
        sub['no_article_number'] += 1
    else:
        sub['other'] += 1
print(sub)
random.Random(9).shuffle(un)
for r in [x for x in un if not re.search(r'\(', x['a'])][:6]:
    print('  OTHER:', repr(r['a'][:200]))
for r in un[:4]:
    print('  UNP:', repr(r['a'][:200]))
# 구 법령 공식 이름 SFT 답 모습
# 법령 약칭: '같은 법' 틀린 사례 수(괄호 뒤 '같은 법')
cnt = 0
tot = 0
for r in t8:
    if r['rl_why'] is None:
        tot += 1
        if re.search(r'\([^)]*(?:법|령)[^)]*제\s*\d+조[^)]*\)[^/]*(?:같은\s?법|동법)', r['a']):
            cnt += 1
print('paren-law then 같은법', cnt, 'of', tot)
# '및' 로 갈린 법령 이름: 이름이 원문(공백 제거)에서 '및'+이름 으로 나오는가
trunc = 0
trunc_ex = []
for r in t8:
    if r['rl_why'] is not None:
        continue
    raw = re.sub(r'\s+', '', r['a'])
    for e in r['rl_e']:
        nm = e.rsplit(' ', 1)[0]
        if ('및' + nm + '제') in raw or ('와' + nm + '제') in raw and False:
            trunc += 1
            trunc_ex.append((e, r['a'][:140]))
            break
print('rows with name truncated after 및', trunc)
for e in trunc_ex[:5]:
    print('  ', e)
# 쉼표로 나열한 '가나다' 개정 법령 포함: 이름에 숫자 시작
digit = sum(1 for r in t8 if r['rl_why'] is None and any(re.match(r'\d', e) for e in r['rl_e']))
print('names starting with digit', digit)
