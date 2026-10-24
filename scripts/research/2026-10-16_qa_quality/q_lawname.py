"""법령 QA: 답이 밝힌 법령명 ↔ info.title 불일치(라벨 조인 오류 후보). 사용: q_lawname.py <hs_dir> <hj_dir>"""
import sys, os, re, collections, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc import *
def law_in_answer(a):
    """답 첫머리 '<법령명> 제N조' 의 법령명(공백 제거). 없으면 None."""
    m = re.match(r'^\s*(.{2,60}?)\s*제\s?\d+\s?조', a or '')
    if not m: return None
    x = re.sub(r'(에 따르면|에 의하면|은|는|의)$', '', m.group(1).strip())
    return re.sub(r'[\s「」『』]', '', x)
o = {}
for name, d, pre in (('hs', sys.argv[1], 'HS_B_'), ('hj', sys.argv[2], 'HJ_B_')):
    n = hit = mism = 0; ex = []; by_law = collections.Counter(); split = collections.Counter()
    for fn in os.listdir(d):
        if not (fn.startswith(pre) and '_QA_' in fn): continue
        j = load_json(os.path.join(d, fn)); t = re.sub(r'\s', '', j['info'].get('title') or ''); a = j['label'].get('output') or ''
        n += 1; la = law_in_answer(a)
        if not la: continue
        hit += 1
        if t not in la and la not in t:
            mism += 1; by_law[j['info'].get('title')] += 1
            if len(ex) < 400: ex.append([fn, j['info'].get('title'), la[:40]])
    r = random.Random(SEED)
    o[name] = {'law_qa': n, 'answer_states_law': hit, 'law_name_mismatch': frac(mism, hit), 'mismatch_top_titles': by_law.most_common(10), 'examples': r.sample(ex, min(12, len(ex)))}
write_part('lawname', o)
for k, v in o.items(): print(k, v['law_qa'], v['answer_states_law'], v['law_name_mismatch'], v['mismatch_top_titles'][:6]); [print('  ', e) for e in v['examples']]
