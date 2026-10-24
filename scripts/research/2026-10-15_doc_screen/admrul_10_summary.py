"""Summary tables for the report (measured)."""
import pandas as pd, json
OUT = '/DATA/police-model/work/research/2026-10-15_doc_screen/admrul'
R = pd.read_parquet(f'{OUT}/admrul_rule_decisions.parquet')
F = pd.read_parquet(f'{OUT}/admrul_file_decisions.parquet')
K = pd.read_parquet(f'{OUT}/admrul_included_file_texts.parquet')
P = pd.read_parquet(f'{OUT}/admrul_pages.parquet')
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30)
R['chars_rule'] = R.chars_jo + R.chars_bu + R.chars_reason
print('== rules by tier'); print(R.groupby('tier').agg(n=('rule_key', 'size'), chars_M=('chars_rule', lambda s: s.sum() / 1e6), jo_empty=('jo_empty', 'sum'), annex_api_M=('chars_annex_api', lambda s: s.sum() / 1e6)))
print('== rule decisions'); print(R.groupby(['decision', 'tier']).agg(n=('rule_key', 'size'), chars_M=('chars_rule', lambda s: s.sum() / 1e6), nows_M=('nows_rule', lambda s: s.sum() / 1e6)))
print('c_style_pool', R.c_style_pool.sum(), R[R.c_style_pool].chars_rule.sum() / 1e6)
for t in 'ABCX':
    g = R[R.tier == t].groupby('소관부처명').agg(n=('rule_key', 'size'), chars_k=('chars_rule', lambda s: int(s.sum() / 1e3))).sort_values('chars_k', ascending=False).head(12)
    print('== top agencies', t); print(g.to_string())
print('== tier reasons'); print(R.tier_reason.str.replace(r':\S+$', '', regex=True).groupby(R.tier).value_counts().to_string())
# quality
print('== rule quality'); print(dict(jo_empty=int(R.jo_empty.sum()), html_in_jo=int(R.html_in_jo.sum()), repealed=int(R.repealed_name.sum()),
      dup=int(R.dup_rule.sum()), del80=int((R.del_ratio >= 0.8).sum()), short100=int(((R.chars_jo + R.chars_bu) < 100).sum()),
      box_annex_api_gt20=int((R.box_ratio_annex_api > 0.2).sum()), annex_api_M=round(R.chars_annex_api.sum() / 1e6, 1)))
print(R[R.jo_empty].groupby(['tier', 'decision']).size().to_string())
# files
K['chars_ws'] = K.page_texts.map(lambda ts: sum(len(' '.join(t.split())) for t in ts))
F = F.merge(K[['unit_id', 'chars_ws']], on='unit_id', how='left')
print('== file decisions'); print(F.groupby(['decision', 'tier']).agg(n=('unit_id', 'size'), nows_M=('chars', lambda s: s.sum() / 1e6), cpt_nows_M=('cpt_chars', lambda s: s.sum() / 1e6), ws_M=('chars_ws', lambda s: s.sum() / 1e6)).to_string())
print('== file reasons'); print(F.groupby('reason').agg(n=('unit_id', 'size'), nows_M=('chars', lambda s: round(s.sum() / 1e6, 2))).sort_values('n', ascending=False).to_string())
print('== include by ctype'); print(F[F.decision.str.startswith('INCLUDE')].groupby(['decision', 'ctype']).agg(n=('unit_id', 'size'), cpt_nows_M=('cpt_chars', lambda s: s.sum() / 1e6), ws_M=('chars_ws', lambda s: s.sum() / 1e6)).to_string())
print('== canonical by ctype (all tiers)'); print(F[F.canonical].groupby('ctype').agg(n=('unit_id', 'size'), nows_M=('chars', lambda s: s.sum() / 1e6)).sort_values('nows_M').to_string())
print('== canonical by format'); print(F[F.canonical].groupby('twin_note').size().to_string())
print('== extraction'); print(F.groupby('ext').agg(n=('unit_id', 'size'), ok=('ok', 'sum'), pages=('pages', 'sum'), nows_M=('chars', lambda s: s.sum() / 1e6)).sort_values('n', ascending=False).head(6).to_string())
o = F[F.ocr_only]
print('== ocr_only', len(o), o.kind.value_counts().to_dict(), 'scanned', int(o.scanned.sum()), 'garbled', int(o.garbled.sum()))
lost = o[~o.hwp_twin_usable].merge(R[['rule_key', 'jo_empty']], on='rule_key', how='left')
print(' no usable HWP twin', len(lost), lost.tier.value_counts().to_dict(), 'rule jo_empty', int(lost.jo_empty.sum()), lost[lost.jo_empty == True].tier.value_counts().to_dict())
print(' A/B lost by ctype', lost[lost.tier.isin(['A', 'B'])].ctype.value_counts().to_dict())
print(' partial-scanned usable PDFs', int(((F.ext == 'pdf') & F.usable & (F.n_pages_scanned > 0)).sum()))
print('== dedup', F.dup_kind.value_counts().to_dict(), 'units in sha groups>1', int((F.sha_group_n > 1).sum()))
print('== page roles'); print(P.page_role.value_counts().to_string())
inc = F[F.decision.str.startswith('INCLUDE')][['unit_id']].merge(P, on='unit_id')
print('== page roles in INCLUDED files'); print(inc.groupby('page_role').agg(n=('page_no', 'size'), nows_M=('chars', lambda s: s.sum() / 1e6)).to_string())
