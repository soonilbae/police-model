import json, random, re
from collections import Counter

rows = [json.loads(l) for l in open('/tmp/de6/prec_cands.jsonl')]
t6 = [r for r in rows if r['t'] == 'holding_to_summary' and r['why'] is None and r['creason'] is None]
c = Counter(r['a'] for r in t6 if len(r['a']) < 20)
print('T6 short answers top', c.most_common(15), 'total short', sum(c.values()))
ph = [r for r in t6 if re.fullmatch(r'[\s\[\]\(\)]*(판결요지|판시사항)?\s*없음[\s\.]*', r['a'])]
print('placeholder 없음 rows', len(ph))
# 참조조문 placeholder
t8 = [r for r in rows if r['t'] == 'reference_articles' and r['why'] is None and r['creason'] is None]
c8 = Counter(r['a'] for r in t8 if len(r['a']) < 12)
print('T8 short refs', c8.most_common(10))
# 판시사항 쪽 placeholder
c6q = Counter(r['q'].split('\n', 1)[1] for r in t6 if len(r['q'].split('\n', 1)[1]) < 12)
print('T6 short holdings', c6q.most_common(10))
# T7 sample
t7 = [r for r in rows if r['t'] == 'holding_polarity' and r['why'] is None and r['creason'] is None]
random.Random(7).shuffle(t7)
print('T7 kept', len(t7))
for r in t7[:14]:
    print(f"  {r['id']} A={r['a']} Q={r['q'].split(chr(10),1)[1][:220]!r}")
# 이중 표지/항목 앞머리 잔재: 쟁점 글이 가./[1] 로 시작?
lead = sum(1 for r in t7 if re.match(r'^\s*(\[\d+\]|[가-힣]\.)', r['q'].split('\n', 1)[1]))
print('T7 issue starts with enum mark', lead)
# 쟁점 길이 분포
import statistics
ls = [len(r['q'].split('\n', 1)[1]) for r in t7]
print('T7 issue len min/p50/max', min(ls), statistics.median(ls), max(ls))
# 극성과 질문 어조: '인지 여부' vs 극성 분포
for kw in ('여부', '있는지', '사례'):
    sub = [r for r in t7 if kw in r['q']]
    print(kw, len(sub), Counter(r['a'] for r in sub))
# T7 문서마다 항목 몇 개, 같은 문서 항목끼리 서로 정답?
# T6 에서 판시사항이 복수 항목인 경우(가. 나.)
multi = sum(1 for r in t6 if re.search(r'(\[\d+\]|(?<![가-힣])[가나다]\. )', r['q']))
print('T6 multi-item holdings', multi)
