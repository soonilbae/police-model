import json, re, sys
sys.path.insert(0, '/DATA/police-model/.claude/worktrees/agent-a706149f0f2c7f423/scripts/research/2026-11-16_trainset_build_check')
from cloze_rule import unit_continues_word

n = 0
tot = 0
for line in open('/tmp/de6/law_cands.jsonl'):
    r = json.loads(line)
    if r['t'] != 'article_cloze' or r['why'] is not None or r['creason'] is not None:
        continue
    tot += 1
    body = r['q'].split('\n', 1)[1]
    i = body.index('＿＿')
    u = re.sub(r'[\d,\.\s]', '', r['a'])
    if unit_continues_word(u, body[i + 2:i + 5]):
        n += 1
print('flagged', n, 'of', tot)
