import json, random, re
from collections import Counter, defaultdict

rows = [json.loads(l) for l in open('/tmp/de6/law_cands.jsonl')]
t9 = [r for r in rows if r['t'] == 'article_number' and r['why'] is None and r['creason'] is None]
print('T9 kept', len(t9))
c = Counter(r['rl_u'] for r in t9)
dups = {k: v for k, v in c.items() if v > 1}
print('duplicate RL prompts', len(dups), 'rows', sum(dups.values()))
byq = defaultdict(set)
for r in t9:
    byq[r['rl_u']].add(r['rl_e'])
conf = [k for k, v in byq.items() if len(v) > 1]
print('same RL prompt, different answer', len(conf))
for k in conf[:3]:
    print('  ', repr(k[:100]), byq[k])
random.Random(5).shuffle(t9)
for r in t9[:10]:
    print(r['id'].split(':', 1)[1], '\n  SFT_U=', repr(r['sft_u'][:260]), '\n  SFT_A=', r['sft_a'], ' RL_E=', r['rl_e'])
# 제목이 정답 번호를 포함, 제목 길이 분포
import statistics
tl = [len(r['title']) for r in t9]
print('title len min/p50/max', min(tl), statistics.median(tl), max(tl))
short = [r['title'] for r in t9 if len(r['title']) <= 2][:10]
print('short titles', short)
# 조 번호 분포(정답 '제1조' 비율)
ac = Counter(r['rl_e'] for r in t9)
print('answer top', ac.most_common(8))
# 부칙형(번호가 '제1조' 이고 title 시행일 등)
# 같은 제목이 다른 조에 있는데 중복 제목 걸림 — 제목이 서로 유사한 조가 같은 보기에 들어간 경우(보기 4개 중 같은 제목 접두 일치)
# 시행령 '이 법에서 위임' 같은 제목 거름 외
print('titles top', Counter(r['title'] for r in t9).most_common(12))
# 법령 이름이 시행령/시행규칙인 비율
laws = Counter()
for r in t9:
    m = re.match(r'「(.+?)」', r['q'])
    nm = m.group(1)
    laws['시행규칙' if nm.endswith('시행규칙') else '시행령' if nm.endswith('시행령') else '법·기타'] += 1
print(laws)
# 질문에 정답 조번호? 지문(문맥) 없음 확인
print('ctx modes', Counter(r['ctx'] for r in t9))
