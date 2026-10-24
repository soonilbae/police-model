"""Step12: boundary-band (score 3-6) final rule after human decision 2026-10-15 (D2-0051).

Human decision: criminal-law journals -> INCLUDE-CPT; general law journals -> EXCLUDE-CPT (index only);
non-law papers -> include only if the full-text rule below passes ("quality OK").
Pure-function rule, to be ported to prep relevance (T-08 v4). Run with python -I.
"""
import re, json, pandas as pd
from collections import Counter

W = '/DATA/police-model/work/research/2026-10-15_doc_screen/kci'
RULE_VERSION = 'boundary-2026-10-15.v2'
CRIM_JOURNAL = re.compile(r'형사|범죄|피해자|경찰|치안|수사|교정|법과학|형사정책|소년')
FAR_CATEGORIES = {'기독교신학', '한국어와문학', '예술일반', '지역학', '철학', '기타인문학', '통역번역학', '유럽어와문학', '동양어와문학', '영어와문학', '역사학', '음악학', '미술', '종교학'}
FT_MIN = 10.0        # 치안 용어 본문 밀도(1만 자당) — 형사 전문지 25% 분위(9.8)에서
FT_MIN_FAR = 30.0    # 인문·문학·예술·종교 분류는 더 높게(v2: 20→30, 강한 근거어 ≥2 추가)
BAD_FLAGS = {'scanned', 'garbled', 'lang_other', 'short', 'junk_title', 'junk_page', 'broken'}


def nonlaw_rule(row):
    flags = {t.split(':')[0] for t in (row.qflags or '').split('|') if t}
    if flags & BAD_FLAGS:
        return False, 'quality:' + '+'.join(sorted(flags & BAD_FLAGS))
    ft = row.ft_dens if row.ft_dens == row.ft_dens else 0.0
    negft = row.negft_d if row.negft_d == row.negft_d else 0.0
    need = FT_MIN_FAR if row.category in FAR_CATEGORIES else FT_MIN
    if ft < need:
        return False, f'ft_dens {ft:.1f} < {need:g}'
    if negft > ft:
        return False, f'negative context {negft:.1f} > police {ft:.1f}'
    far = row.category in FAR_CATEGORIES
    if (row.nstrong < 2 if far else (row.nstrong < 1 and row.tstrong < 1)):
        return False, 'strong anchor terms < ' + ('2 (humanities)' if far else '1')
    return True, f'ft_dens {ft:.1f} ≥ {need:g}'


if __name__ == '__main__':
    b = pd.read_parquet(f'{W}/boundary_decisions.parquet')
    m = pd.read_parquet(f'{W}/meta.parquet')[['id', 'publisher', 'category']]
    r = pd.read_parquet(f'{W}/relevance.parquet')[['id', 'nstrong', 'tstrong', 'ft_dens', 'negft_d']]
    b = b.drop(columns=[c for c in ['publisher', 'category', 'nstrong', 'tstrong', 'ft_dens', 'negft_d', 'journal_group', 'decision_human', 'rule_reason', 'rule_version'] if c in b.columns]).merge(m, on='id', how='left').merge(r, on='id', how='left')
    inc = b.decision_final.str.startswith('INCLUDE')
    law = b.category.eq('법학'); crim = b.journal.str.contains(CRIM_JOURNAL)
    b['journal_group'] = 'n/a'
    b.loc[inc & law & crim, 'journal_group'] = 'criminal_law_journal'
    b.loc[inc & law & ~crim, 'journal_group'] = 'general_law_journal'
    b.loc[inc & ~law, 'journal_group'] = 'non_law'
    b['decision_human'] = ''; b['rule_reason'] = ''
    b.loc[b.journal_group == 'criminal_law_journal', 'decision_human'] = 'INCLUDE-CPT'
    b.loc[b.journal_group == 'general_law_journal', 'decision_human'] = 'EXCLUDE-CPT (index only)'
    nl = b.journal_group == 'non_law'
    res = b[nl].apply(nonlaw_rule, axis=1)
    b.loc[nl, 'decision_human'] = ['INCLUDE-CPT' if ok else 'EXCLUDE-CPT (index only)' for ok, _ in res]
    b.loc[nl, 'rule_reason'] = [why for _, why in res]
    b['rule_version'] = RULE_VERSION
    b.to_parquet(f'{W}/boundary_decisions.parquet', index=False)
    cols = ['id', 'title', 'journal', 'category', 'publisher', 'tier', 'ft_dens', 'negft_d', 'nstrong', 'journal_group', 'decision_human', 'rule_reason']
    b[inc][cols].to_csv(f'{W}/boundary_final_decisions.csv', index=False)
    nonlaw = b[nl]
    print('비법학 558 → 포함', int((nonlaw.decision_human == 'INCLUDE-CPT').sum()), '/ 제외', int((nonlaw.decision_human != 'INCLUDE-CPT').sum()))
    print('\n제외 사유'); print(Counter(x.split(' ')[0] if not x.startswith('ft_dens') else 'ft_dens<min' for x in nonlaw.rule_reason if not x.startswith('ft_dens') or '<' in x).most_common())
    print('\n분류별 포함/제외'); print(pd.crosstab(nonlaw.category, nonlaw.decision_human).sort_values('INCLUDE-CPT', ascending=False).head(22).to_string())
    print('\n포함 표본 제목'); [print('  +', t[:72], '|', j[:14]) for t, j in nonlaw[nonlaw.decision_human == 'INCLUDE-CPT'].sample(14, random_state=1)[['title', 'journal']].values]
    print('\n제외 표본 제목'); [print('  -', t[:72], '|', j[:14], '|', w) for t, j, w in nonlaw[nonlaw.decision_human != 'INCLUDE-CPT'].sample(14, random_state=1)[['title', 'journal', 'rule_reason']].values]
    fin = b[inc]
    s = fin.groupby('decision_human').agg(n=('id', 'size'), tok=('vol_tokens', 'sum'))
    print('\n경계 1,791 최종'); print(s.to_string())
    json.dump({'rule_version': RULE_VERSION, 'FT_MIN': FT_MIN, 'FT_MIN_FAR': FT_MIN_FAR, 'groups': fin.groupby(['journal_group', 'decision_human']).size().to_dict().__repr__(), 'tokens_include': float(fin[fin.decision_human == 'INCLUDE-CPT'].vol_tokens.sum())}, open(f'{W}/boundary_final_summary.json', 'w'), ensure_ascii=False, indent=1)
