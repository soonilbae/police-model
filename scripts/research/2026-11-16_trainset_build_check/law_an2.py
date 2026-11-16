import json, random, re
from collections import Counter

rows = [json.loads(l) for l in open('/tmp/de6/law_cands.jsonl')]
t10 = [r for r in rows if r['t'] == 'article_cloze' and r['why'] is None and r['creason'] is None]
t9 = [r for r in rows if r['t'] == 'article_number' and r['why'] is None and r['creason'] is None]
print('T10 kept', len(t10), 'T9 kept', len(t9))
print('T10 rl_why', Counter(r['rl_why'] for r in t10))
UN = Counter()
for r in t10:
    m = re.fullmatch(r'([\d,\.]+)\s?(\D+)', r['a'])
    UN[m.group(2) if m else 'OTHER:' + r['a']] += 1
print('T10 answer units', UN.most_common(30))
# 정답 뒤 글자(경계) — 마스크 자리 뒤 글자를 질문에서 찾음
after = Counter()
before = Counter()
for r in t10:
    q = r['q']
    i = q.index('＿＿')
    after[q[i + 2:i + 3]] += 1
    before[q[i - 1:i]] += 1
print('char after blank top', after.most_common(25))
print('char before blank top', before.most_common(15))
# '원' 뒤 '칙/장/금' 처럼 단어 일부인 경우
susp = Counter()
for r in t10:
    q = r['q']; i = q.index('＿＿'); nxt = q[i + 2:i + 4]
    u = re.sub(r'[\d,\.\s]', '', r['a'])
    if u in ('원', '일', '회', '초', '분', '세', '명', '배', '층') and re.match(r'[가-힣]', nxt[:1]) and nxt[:1] not in '이의에을를은는도로과와,.) 를':
        susp[(u, nxt[:1])] += 1
print('suspect (unit, next hangul)', susp.most_common(25), sum(susp.values()))
random.Random(11).shuffle(t10)
for r in t10[:14]:
    q = r['q']; i = q.index('＿＿')
    print(f"{r['id'].split(':',2)[2]} ANS={r['a']!r} ...{q[max(0,i-50):i+40]!r}")
# 답 숫자 범위(5 이하? 1?) 분포
nums = Counter()
for r in t10:
    m = re.match(r'[\d,\.]+', r['a'])
    nums[m.group(0)] += 1
print('answer numbers top', nums.most_common(20))
# 분수·퍼센트 근처: 앞 글자가 '분의' 인가
frac = sum(1 for r in t10 if re.search(r'분의\s?＿＿', r['q']) or re.search(r'＿＿\s?분의', r['q']))
print('blank adjacent to 분의', frac)
# 누설: 질문 속 정답이 정규화 후 남아 있나(셈)
def norm(s): return re.sub(r'\s+', '', s)
print('answer still in prompt (norm)', sum(1 for r in t10 if norm(r['a']) in norm(r['q'])))
# 법령 제목에 숫자가 든 경우(제목에서 정답이 새나)
tl = sum(1 for r in t10 if r['a'] in r['q'].split('\n')[0])
print('answer in header line', tl)
