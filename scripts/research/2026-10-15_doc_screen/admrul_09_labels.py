"""AGENT-DRAFTED manual labels (Claude, 2026-10-15) for the stratified validation samples, + agreement vs current predictions.
These labels are NOT ground truth: needs_human_review=True. They become an eval set only after human review.
Inputs: validation_{rules,files,pages}_sample.tsv (drawn by admrul_07/08 with fixed seeds). Output: admrul_labels_agent_draft.parquet, admrul_label_agreement.json"""
import json, pandas as pd
OUT = '/DATA/police-model/work/research/2026-10-15_doc_screen/admrul'
rs = pd.read_csv(f'{OUT}/validation_rules_sample.tsv', sep='\t')
fs = pd.read_csv(f'{OUT}/validation_files_sample.tsv', sep='\t')
ps = pd.read_csv(f'{OUT}/validation_pages_sample.tsv', sep='\t')
# ---- rule relevance labels: A = police/criminal-justice core, B = adjacent public safety/enforcement, C = not domain (C/X not distinguished)
B_TRUE = {15, 16, 18, 19, 20, 21, 26, 27, 28, 29, 60, 62, 63, 64, 65, 68, 71, 72, 73, 75, 77, 78, 79, 80, 84, 86, 87, 88, 89}
B_WEAK = {18, 27, 68, 80, 86, 87}
rule_lab = {}
for i in range(len(rs)):
    if i <= 14: rule_lab[i] = ('A', '')
    elif 15 <= i <= 29 or i >= 60: rule_lab[i] = ('B', 'weak/borderline') if i in B_WEAK else (('B', '') if i in B_TRUE else ('C', 'internal admin/technical, not police-adjacent'))
    elif 30 <= i <= 44: rule_lab[i] = ('B', 'disaster HQ (산불방지대책본부) missed') if i == 39 else ('C', '')
    else: rule_lab[i] = ('C', '')
rows = []
for i, r in rs.iterrows():
    lab, note = rule_lab[i]
    rows.append(dict(item_type='rule', item_id=r.rule_key, page_no=None, field='tier', predicted_at_label_time=r.tier,
                     agent_label=lab, note=note, title=r.행정규칙명))
# ---- file content-type labels
FILE_CT = {2: 'reason', 12: 'form', 15: 'form', 30: 'other_attach', 35: 'amend_doc', 37: 'other_attach', 61: 'body', 65: 'body',
           67: 'body', 68: 'body', 69: 'body', 72: 'amend_doc', 73: 'reason', 91: 'other_attach'}
FILE_DEC = {64: ('EXCLUDE', 'full text of a rule that has API 조문 -> probably redundant')}
for i, r in fs.iterrows():
    rows.append(dict(item_type='file', item_id=str(r.unit_id), page_no=None, field='ctype', predicted_at_label_time=r.ctype,
                     agent_label=FILE_CT.get(i, r.ctype), note='', title=r.filename))
    d, note = FILE_DEC.get(i, (r.decision, ''))
    rows.append(dict(item_type='file', item_id=str(r.unit_id), page_no=None, field='decision', predicted_at_label_time=r.decision,
                     agent_label=d, note=note, title=r.filename))
# ---- page-role labels
PAGE_ROLE = {1: 'deleted_stub', 4: 'body', 9: 'form', 12: 'form', 20: 'body', 38: 'body'}
for i, r in ps.iterrows():
    rows.append(dict(item_type='page', item_id=str(r.unit_id), page_no=int(r.page_no), field='page_role', predicted_at_label_time=r.page_role,
                     agent_label=PAGE_ROLE.get(i, r.page_role), note='', title=r.filename))
L = pd.DataFrame(rows)
L['labeled_by'] = 'agent-draft (Claude, 2026-10-15)'
L['needs_human_review'] = True
L.to_parquet(f'{OUT}/admrul_labels_agent_draft.parquet', index=False)

# ---- agreement vs CURRENT predictions (acceptance numbers for the ported tool)
R = pd.read_parquet(f'{OUT}/admrul_rule_decisions.parquet').set_index('rule_key')
F = pd.read_parquet(f'{OUT}/admrul_file_decisions.parquet').set_index('unit_id')
P = pd.read_parquet(f'{OUT}/admrul_pages.parquet').set_index(['unit_id', 'page_no'])
def cur(r):
    if r.item_type == 'rule': return R.at[r.item_id, 'tier']
    if r.item_type == 'file': return F.at[r.item_id, r.field]
    return P.at[(r.item_id, r.page_no), 'page_role']
L['predicted_now'] = [cur(r) for r in L.itertuples()]
norm = lambda t: 'C' if t in ('C', 'X') else t
L['agree_now'] = [norm(a) == norm(b) for a, b in zip(L.agent_label, L.predicted_now)]
res = {}
lr = L[L.item_type == 'rule']
for t in ['A', 'B', 'C', 'X']:
    s = lr[lr.predicted_now == t]
    res[f'rule_tier_precision_{t}'] = [int((s.agent_label == norm(t)).sum()), int(len(s))]
s = lr[lr.predicted_now == 'B']
res['rule_tier_precision_B_strict(excl. weak)'] = [int(((s.agent_label == 'B') & (s.note == '')).sum()), int(len(s))]
res['rule_A_recall_in_sample'] = [int(((lr.agent_label == 'A') & (lr.predicted_now == 'A')).sum()), int((lr.agent_label == 'A').sum())]
res['rule_AB_recall_in_sample'] = [int((lr.agent_label.isin(['A', 'B']) & lr.predicted_now.isin(['A', 'B'])).sum()), int(lr.agent_label.isin(['A', 'B']).sum())]
for f in ['ctype', 'decision', 'page_role']:
    s = L[L.field == f]
    res[f'{f}_agreement'] = [int(s.agree_now.sum()), int(len(s))]
json.dump(res, open(f'{OUT}/admrul_label_agreement.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False))
