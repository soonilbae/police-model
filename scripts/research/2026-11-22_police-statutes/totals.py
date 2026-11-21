"""summary.json 의 층별 법령 조문 과제 수를 경찰 몫 재료에 더해 총량 위 끝을 셈(§31.3 와 같은 식). python3 -I totals.py <summary.json>"""
import json, sys
s = json.load(open(sys.argv[1]))
BASE_TARGET, BASE_PASS = 46258, 44173      # mix.md §31.3 (㉢ 이 장부 인용 — 승인 산출에서 다시 셈은 §31.3 본문 확인)
rows = [('A 소관=경찰청', s['A_tasks'])]
for k in (1, 2, 3, 5, 10):
    v = s['union_tasks'] if k == 1 else s['B_units_ge%d' % k]['union_A']
    rows.append(('A∪기출 언급≥%d문항' % k, v))
print('층 | 과제수(번호4지/빈칸/기한) | 합 | p=1.0 재료·위끝(반복없이)·(반복2) | p=0.7 | p=0.5')
for name, v in rows:
    X = sum(v.values())
    out = []
    for p in (1.0, 0.7, 0.5):
        m = BASE_PASS + p * (BASE_TARGET + X)
        out.append('%d·%.1f만·%.1f만' % (m, m / 0.6 / 1e4, 2 * m / 0.6 / 1e4))
    print(name, '|', v.get('article_number'), v.get('article_cloze'), v.get('deadline_calc'), '|', X, '|', ' | '.join(out))
m = BASE_PASS + BASE_TARGET
print('기준(법령 조문 0) p=1.0', m, '%.1f만' % (m / 0.6 / 1e4), '(§31.3 의 90,431 — 합 %d)' % m)
