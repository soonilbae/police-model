import json, random, re
from collections import Counter

rows = [json.loads(l) for l in open('/tmp/de6/law_cands.jsonl')]
t10 = [r for r in rows if r['t'] == 'article_cloze' and r['why'] is None and r['creason'] is None]
after = Counter()
susp = []
for r in t10:
    q = r['q']
    body = q.split('\n', 1)[1]
    i = body.index('＿＿')
    nxt = body[i + 2:i + 3]
    after[nxt] += 1
    u = re.sub(r'[\d,\.\s]', '', r['a'])
    # 단위 뒤에 한글이 붙어 단위가 낱말 일부인지: 조사/어미 목록이 아닌 한글
    if re.match(r'[가-힣]', nxt) and nxt not in '이의에을를은는도로과와내간까만씩마다부터인된한할하에서':
        susp.append((u, body[max(0, i - 15):i + 12]))
print('char after blank (body)', after.most_common(40))
print('suspect', len(susp))
c = Counter((u, s[s.index('＿＿') + 2: s.index('＿＿') + 3]) for u, s in susp)
print(c.most_common(20))
random.Random(3).shuffle(susp)
for u, s in susp[:15]:
    print(u, repr(s))
# 답 길이 =1 숫자 +일/년 이 전체 중 몇 %
print('1일/1년/1회/1명 단일 숫자 1:', sum(1 for r in t10 if re.match(r'^1(일|년|회|명|개월)$', r['a'])))
# 정답이 빈칸 앞 줄의 '제N조(…)' 헤더에 있는 경우
print('title has digit+unit equal to answer', sum(1 for r in t10 if r['a'] in r['q'].split('\n')[0]))
# 조 본문 길이 분포 (큰 것)
big = sorted(t10, key=lambda r: -len(r['q']))[:2]
for r in big:
    print('LONG', len(r['q']), repr(r['q'][:120]))
small = sorted(t10, key=lambda r: len(r['q']))[:4]
for r in small:
    print('SHORT', len(r['q']), repr(r['q']), '->', r['a'])
