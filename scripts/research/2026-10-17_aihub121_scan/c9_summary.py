"""부분 산출을 모아 scan.json 을 만든다(수치의 정본). 토큰 = 어절 × 기관별(원본)·유형별(증강) Qwen3.5 표본 계수."""
import sys, json, collections, re
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import *
from load import load_rows
import pandas as pd
STRONG = {'있다/없다', '있습니다/없습니다', '증가/감소', '상승/하락', '확대/축소', '늘어/줄어', '이상/이하', '찬성/반대', '승인/거부', '허용/금지', '가능/불가능', '흑자/적자', '포함/제외'}
def P(n): return json.load(open(f'{PARTS}/{n}', encoding='utf-8'))
if __name__ == '__main__':
    df = load_rows(); tok = P('tokens.json')
    o = df[df.aug_type == 'None']
    tpw_inst = {k[5:].replace('_', ' '): v['tok_per_word'] for k, v in tok.items() if k.startswith('inst_')}
    eo = o.groupby('inst').n_eoj.sum()
    tok_orig = sum(eo[i] * tpw_inst[i] for i in eo.index)
    S = {}
    S['corpus'] = {
        'files': int(df.rowfile.nunique()), 'records': int(len(df)), 'eojeol': int(df.n_eoj.sum()), 'chars': int(df.n_chars.sum()),
        'by_aug': {t: {'records': int((df.aug_type == t).sum()), 'eojeol': int(df[df.aug_type == t].n_eoj.sum()), 'chars': int(df[df.aug_type == t].n_chars.sum())} for t in ['None', 'typeA', 'typeB']},
        'by_split': {s: {'records': int((df.split == s).sum()), 'eojeol': int(df[df.split == s].n_eoj.sum())} for s in ['TS', 'VS']},
        'by_style': {s: {'records': int((df['style'] == s).sum()), 'orig_records': int((o['style'] == s).sum()), 'orig_eojeol': int(o[o['style'] == s].n_eoj.sum())} for s in ['SL', 'WL']},
        'institutions': int(df.inst.nunique()), 'institutions_list': sorted(df.inst.unique().tolist()),
        'by_inst': {i: {'records': int(len(g)), 'orig_records': int((g.aug_type == 'None').sum()), 'eojeol': int(g.n_eoj.sum()), 'orig_eojeol': int(g[g.aug_type == 'None'].n_eoj.sum()),
                        'ccl': sorted(g.ccl.unique().tolist()), 'sl': sorted(g.sl.unique().tolist())} for i, g in df.groupby('inst')},
        'ccl': {c: {'records': int(len(g)), 'orig_records': int((g.aug_type == 'None').sum()), 'orig_eojeol': int(g[g.aug_type == 'None'].n_eoj.sum()), 'eojeol': int(g.n_eoj.sum())} for c, g in df.groupby('ccl')},
        'tokens_qwen35_est': {'original': int(tok_orig), 'typeA': int(df[df.aug_type == 'typeA'].n_eoj.sum() * tok['corpus_typeA']['tok_per_word']),
                              'typeB': int(df[df.aug_type == 'typeB'].n_eoj.sum() * tok['corpus_typeB']['tok_per_word'])},
        'tok_per_word': {'orig_sample': tok['corpus_orig']['tok_per_word'], 'typeA': tok['corpus_typeA']['tok_per_word'], 'typeB': tok['corpus_typeB']['tok_per_word']},
        'data_count_eq_eojeol_orig': float((o.data_count_n == o.n_eoj).mean()),
        'year_unknown_orig': int((o.year == '연도 미상').sum()),
        'year_orig': pd.to_numeric(o.year, errors='coerce').dropna().astype(int).value_counts().sort_index().to_dict(),
        'dtype': df.dtype.value_counts().to_dict(),
        'middle_orig_pct': (o.middle.value_counts(normalize=True) * 100).round(2).to_dict(),
        'dup_data_id': {'ids': int(df[df.data_id.duplicated(keep=False)].data_id.nunique()), 'rows': int(df.data_id.duplicated(keep=False).sum()),
                        'where': {f'{k[0]}/{k[1]}/{k[2]}': int(v) for k, v in df[df.data_id.duplicated(keep=False)].groupby(['split', 'sl', 'aug_type']).size().items()}},
        'nfd_jamo_records': int((df.n_jamo > 0).sum()), 'nfd_jamo_orig_records': int((o.n_jamo > 0).sum()),
        'spacing_loss_orig_avg_gt4_5': int((o.avg_hw > 4.5).sum()),
        'police_orig': {'ge1': int((o.n_police > 0).sum()), 'ge3': int((o.n_police >= 3).sum()), 'ge3_eojeol': int(o[o.n_police >= 3].n_eoj.sum())},
        'police_ge3_by_inst': o[o.n_police >= 3].groupby('inst').size().sort_values(ascending=False).head(10).to_dict(),
    }
    # split 걸침
    ts = set(df[df.split == 'TS'].data_file); vs = set(df[df.split == 'VS'].data_file)
    both = ts & vs
    b = df[df.data_file.isin(both)]
    S['corpus']['split_leak'] = {'data_file_both_splits': len(both), 'records_in_those': int(len(b)),
                                 'orig_TS_aug_VS': int(sum(1 for k, g in b.groupby('data_file') if ((g.split == 'TS') & (g.aug_type == 'None')).any() and ((g.split == 'VS')).any() and not ((g.split == 'VS') & (g.aug_type == 'None')).any())),
                                 'h_ws_both_splits': len(set(df[df.split == 'TS'].h_ws) & set(df[df.split == 'VS'].h_ws))}
    # 선언 대비
    decl = {'강남구 회의록': 3118, '강원도 도의회 회의록': 8598, '경기도뉴스포털': 447322, '경기도의회': 18928, '경상남도 보도자료': 63708, '국가문화유산포털': 105908,
            '국립국어원': 44520, '대구광역시 뉴스룸': 264282, '대구시의회': 1748, '대전 시의회 회의록': 4757, '대한민국 정책브리핑': 745141, '문화체육관광부': 10998,
            '문화체육관광부 국립국어원': 30384, '부산시 회의록': 6400, '부산시의회': 13989, '서울 시의회 회의록': 10891, '서울시의회': 10892, '울산시의회': 3688,
            '위키독스': 106, '위키문헌': 206386, '유튜브': 111661, '인천광역시': 109511, '전라남도': 326878, '제주특별자치도': 105841, '조선왕조실록': 175031,
            '한국민족문화대백과사전': 532940, '한국사 데이터베이스': 338826}
    ri = df.groupby('inst').size().to_dict()
    S['declared_vs_actual'] = {k: {'declared': v, 'actual': int(ri.get(k, 0)), 'ratio': round(ri.get(k, 0) / v, 4)} for k, v in decl.items()}
    S['declared_total'] = sum(decl.values()); S['declared_total_wo_한국사DB'] = sum(v for k, v in decl.items() if k != '한국사 데이터베이스')
    # 증강 표본
    r = pd.DataFrame(P('c3_aug.json'))
    r['strong_flip'] = r.flips.map(lambda fl: any(f[0] in STRONG for f in fl))
    r['num'] = r.num_fabricated_ops > 0
    r['nl_lost'] = (r.nl_o > 0) & (r.nl_v == 0)
    S['augmentation_sample'] = {'groups': int(r.data_file.nunique()), 'variants': int(len(r)),
                                'by_type': {t: {'n': int(len(g)), 'kept_eojeol_median': float(g.kept.median()), 'changed_rate_median': float(g.changed_rate.median()),
                                                'orig_sentences_kept_median': float(g.sent_kept.median()), 'strong_polarity_flip_pct': round(100 * g.strong_flip.mean(), 1),
                                                'fabricated_number_pct': round(100 * g.num.mean(), 1), 'newline_lost_pct': round(100 * g.nl_lost.mean(), 1),
                                                'len_ratio_median': float((g.len_v / g.len_o).median())} for t, g in r.groupby('aug_type')}}
    S['dedup'] = P('c5_dedup.json'); S['canon_overlap'] = P('c6_canon.json'); S['rag'] = P('c4_rag.json'); S['rag_gen'] = P('c14_rag_gen.json')
    S['rlhf'] = P('c8_rlhf.json'); S['external'] = P('c10_external.json'); S['external_unique'] = P('c11_ext_unique.json')
    S['external_tokens_est'] = {'peS2o': int(S['external_unique']['peS2o']['chars_unique'] * tok['ext_peS2o']['tok_per_char']),
                                'project_gutenberg': int(S['external_unique']['project_gutenberg']['chars_unique'] * tok['ext_project_gutenberg']['tok_per_char'])}
    S['tags'] = P('c12_tags.json'); S['title_mismatch'] = {k: v for k, v in P('c13_title.json').items() if k != 'examples'}
    S['tokens_raw'] = tok
    json.dump(S, open(f'{OUT}/scan.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(json.dumps({'corpus_tokens': S['corpus']['tokens_qwen35_est'], 'aug': S['augmentation_sample'], 'ext_tok': S['external_tokens_est'], 'split_leak': S['corpus']['split_leak'],
                      'ccl': S['corpus']['ccl'], 'style': S['corpus']['by_style'], 'police': S['corpus']['police_orig'], 'police_inst': S['corpus']['police_ge3_by_inst']}, ensure_ascii=False, indent=1))
