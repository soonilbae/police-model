"""여력 어림 — 지난 run 의 꼴별 채택률·자리당 서버 초를 남은 후보 자리에 곱함(읽기만). 사용: python3 -I estimate.py <cap_*.json 있는 폴더> <law_ext.json> <journal.json>"""
import json, sys, os
T = sys.argv[1]
M = '/DATA/police-model/output/sftgen/sftgen-bulk-%s.qwen3-5-122b-a10b/%s/measures.json'
V = {'law': '92fc65d70322', 'admrul': '2b5598f0f66b', 'investigation-textbook': '8796c1be7834', 'textbook': '03051188e51c', 'manual': 'c4eca5d77a4c'}
rate = {}; sec = {}
for s, v in V.items():
    m = json.load(open(M % (s, v)))
    rate[s] = {f: x['generated'] / x['planned'] for f, x in m['sftgen.by_form'].items() if x['planned']}
    sec[s] = m['sftgen.wall_seconds'] / m['sftgen.ledger']['in']
    rate[s]['_all'] = m['sftgen.accept_rate']['rate']
tot = dict(slots=0, adopt=0.0, hours=0.0)
def line(label, slots_by_form, base):
    a = sum(n * rate[base].get(f, rate[base]['_all']) for f, n in slots_by_form.items())
    n = sum(slots_by_form.values()); h = n * sec[base] / 3600
    print('%-34s 자리 %7d  채택 어림 %7.0f (%.0f%%)  서버 %5.1f 시간' % (label, n, a, 100 * a / max(n, 1), h))
    return n, a, h
rows = []
for s in V:
    c = json.load(open(f'{T}/cap_{s}.json'))
    rows.append(line('같은 조각 남은 후보 ' + s, c['free_by_form'], s))
le = json.load(open(sys.argv[2]))
ex3 = {k.split(':')[1]: v for k, v in le['slots3'].items() if k.startswith('exam_only')}
exa = {k.split(':')[1]: v for k, v in le['cand_all'].items() if k.startswith('exam_only')}
r_e3 = line('기출 법령(소관 밖) 상한 3', ex3, 'law'); r_ea = line('기출 법령(소관 밖) 후보 전부', exa, 'law')
jo = json.load(open(sys.argv[3]))
# 학술지 채택률은 매뉴얼·교재 꼴별 평균을 가정(실측 없음)
rate['jour'] = {f: (rate['manual'][f] + rate['textbook'][f]) / 2 for f in rate['manual'] if f != '_all'}; rate['jour']['_all'] = 0.28; sec['jour'] = (sec['manual'] + sec['textbook']) / 2
r_j1 = line('학술지 정의·설명만 상한 3', jo['kci_like(def,expl)']['slots_max3'], 'jour')
r_j2 = line('학술지 5꼴 상한 3', jo['all5']['slots_max3'], 'jour')
same = [r for r in rows]
S = lambda L: tuple(sum(x[i] for x in L) for i in range(3))
print('같은 조각 합계 자리 %d 채택 %.0f 시간 %.1f' % S(same))
print('합계(같은 조각 + 기출 법령 상한 3 + 학술지 정의·설명) 자리 %d 채택 %.0f 시간 %.1f' % S(same + [r_e3, r_j1]))
print('합계(같은 조각 + 기출 법령 후보 전부 + 학술지 5꼴 상한 3) 자리 %d 채택 %.0f 시간 %.1f' % S(same + [r_ea, r_j2]))
print('지난 run 합: 자리', 27182, '채택', 8334, '서버 시간', round(sum(json.load(open(M % (s, v)))['sftgen.wall_seconds'] for s, v in V.items()) / 3600, 1))
