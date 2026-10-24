"""Rule-level decisions combining tier + body quality + attachment availability; summary tables."""
import sys
sys.path.insert(0, "/DATA/police-model/scripts/research/2026-10-15_doc_screen")
import pandas as pd, numpy as np, re
import admrul_rules as AR
OUT = '/DATA/police-model/work/research/2026-10-15_doc_screen/admrul'
R = pd.read_parquet(f'{OUT}/rules_base.parquet')
F = pd.read_parquet(f'{OUT}/admrul_file_decisions.parquet')
inc = F[F.decision == 'INCLUDE-CPT']
agg = inc.groupby('rule_key').agg(cpt_files=('unit_id', 'size'), cpt_file_chars=('chars', 'sum'))
body = inc[inc.ctype == 'body_main'].groupby('rule_key').chars.sum().rename('body_main_chars')
ref = F[F.decision == 'INCLUDE-REFERENCE'].groupby('rule_key').agg(ref_files=('unit_id', 'size'), ref_file_chars=('chars', 'sum'))
R = R.join(agg, on='rule_key').join(body, on='rule_key').join(ref, on='rule_key')
for c in ['cpt_files', 'cpt_file_chars', 'body_main_chars', 'ref_files', 'ref_file_chars']:
    R[c] = R[c].fillna(0).astype(int)
R['nows_rule'] = R.nows_jo + R.nows_bu + R.nows_reason
# duplicate rule text (non-empty): keep best tier, newest 시행일자
R['tier_rank'] = R.tier.map({'A': 0, 'B': 1, 'C': 2, 'X': 3})
R = R.sort_values(['tier_rank', '시행일자'], ascending=[True, False])
R['dup_rule'] = (~R.jo_empty) & R.duplicated('body_hash', keep='first')
R = R.sort_index()
QK = ['n_art', 'n_art_deleted', 'del_ratio', 'jo_empty', 'html_in_jo', 'repealed_name', 'body_hash']
d = [AR.rule_decision(r['tier'], {k: r[k] for k in QK}, r['chars_jo'], r['chars_bu'], r['body_main_chars'], r['cpt_file_chars'], r['dup_rule'])
     for r in R.to_dict('records')]
R['decision'] = [x[0] for x in d]; R['reason'] = [x[1] for x in d]
R['c_style_pool'] = [AR.c_style_pool(r['tier'], {k: r[k] for k in QK}, r['chars_jo'], r['dup_rule']) for r in R.to_dict('records')]
R['rules_version'] = AR.RULES_VERSION
cols = ['rule_key', '행정규칙ID', '일련번호', '행정규칙명', '종류', '소관부처명', '상위부처명', '담당부서', '시행일자', 'tier_meta', 'tier_meta_reason', 'tier', 'tier_reason',
        'decision', 'reason', 'c_style_pool', 'n_art', 'n_art_deleted', 'del_ratio', 'jo_empty', 'html_in_jo', 'dup_rule', 'repealed_name', 'chars_jo', 'chars_bu',
        'chars_reason', 'nows_jo', 'nows_bu', 'nows_reason', 'nows_rule', 'n_annex', 'n_annex_byeolpyo', 'n_annex_byeolji', 'chars_annex_api',
        'box_ratio_annex_api', 'n_attach', 'cpt_files', 'cpt_file_chars', 'body_main_chars', 'ref_files', 'ref_file_chars', 'rules_version']
R[cols].to_parquet(f'{OUT}/admrul_rule_decisions.parquet', index=False)
print(R.groupby(['tier', 'decision']).size().unstack(fill_value=0))
print(R.reason.value_counts())
