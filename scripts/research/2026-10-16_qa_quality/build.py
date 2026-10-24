"""눈 검토 라벨(labels/*.json) + 검토 묶음(review/*.jsonl) → issues/<source>.jsonl, 그리고 parts/*.json 을 quality.json 으로 합침."""
import json, os, glob, collections, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc import OUT
REASONS = ['wrong_answer', 'label_error', 'context_dependent', 'instruction_only', 'template_artifact', 'truncated', 'encoding', 'off_domain', 'trivial', 'other']
tally = {}
os.makedirs(os.path.join(OUT, 'issues'), exist_ok=True)
for lp in sorted(glob.glob(os.path.join(OUT, 'labels', '*.json'))):
    src = os.path.basename(lp)[:-5]
    lab = json.load(open(lp, encoding='utf-8'))
    items = [json.loads(l) for l in open(os.path.join(OUT, 'review', src + '.jsonl'), encoding='utf-8')]
    assert len(items) == len(lab), (src, len(items), len(lab))
    t = {'random': collections.Counter(), 'flagged': collections.Counter(), 'n_random': 0, 'n_flagged': 0, 'random_with_any_issue': 0, 'flagged_with_any_issue': 0}
    with open(os.path.join(OUT, 'issues', src + '.jsonl'), 'w', encoding='utf-8') as f:
        for i, it in enumerate(items):
            reasons, note = lab[str(i)]
            for r in reasons: assert r in REASONS, (src, i, r)
            pick = it.get('pick'); t['n_' + pick] += 1
            for r in reasons: t[pick][r] += 1
            if reasons: t[pick + '_with_any_issue'] += 1
            rec = {'source': src, 'idx': i, 'pick': pick, 'reasons': reasons, 'note': note}
            rec.update({k: v for k, v in it.items() if k not in ('source', 'pick')})
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    tally[src] = {k: (dict(v) if isinstance(v, collections.Counter) else v) for k, v in t.items()}
parts = {os.path.basename(p)[:-5]: json.load(open(p, encoding='utf-8')) for p in sorted(glob.glob(os.path.join(OUT, 'parts', '*.json')))}
q = {'meta': {'date': '2026-10-16', 'scripts': 'scripts/research/2026-10-16_qa_quality/', 'seed': 20261016,
              'note': '수치 표기: parts 의 scope 필드(full/stratified sample) 참조. 눈 검토는 원천별 20건(임의 14 + 규칙 적중 6), 사유 집계는 review_tally.'},
     'review_tally': tally, 'parts': parts}
json.dump(q, open(os.path.join(OUT, 'quality.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for s, t in tally.items(): print(f"{s:18s} rand {t['random_with_any_issue']}/{t['n_random']} {t['random']}  | flag {t['flagged_with_any_issue']}/{t['n_flagged']} {t['flagged']}")
