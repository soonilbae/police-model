"""Step4: improved relevance tiering (A/B/C/X) for selected + 3-6 band records -> relevance.parquet"""
import sys, json, re, pandas as pd, numpy as np
from multiprocessing import Pool
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-15_doc_screen')
import lexicon as L
OUT='/DATA/police-model/work/research/2026-10-15_doc_screen/kci'
AMBIG = set("""수사 교정 테러 지문 영장 일탈 실종 감식 순찰 방범 CCTV 해킹 피싱 경호 시큐리티 국가안보 공공안전 사회안전 생활안전 일원화 모델 양형 검경 offend* patrol* hot\x20spot* interrogation detective* 핫스팟 프로파일링 범죄취약 사이버불링 딥페이크 밀수 경비업 부검 autopsy forensic* 포렌식 실종 112신고""".split())
AMBIG |= {"hot spot*", "일원화 모델"}
LAW_J = re.compile(r"법학|법률|법과|법조|법제|형사|저스티스|Justice|Law|法", re.I)
CRIM_LAW = re.compile(r"형법|형사|형벌|처벌|범죄|공소|검사|검찰|피고인|피의자|수사|증거|양형|벌금|징역|구속|체포|경찰|교정|보호관찰|criminal|penal|prosecut|police", re.I)

def score_row(r):
    title = (r['title'] or '') + ' ' + (r['title_en'] or '')
    kw = r['keywords'] or ''
    ab = (r['abstract'] or '') + ' ' + (r['abstract_en'] or '')
    fp = r.get('first_txt'); fp = fp if isinstance(fp, str) else ''
    ab_src = 'meta'
    if len(ab.strip()) < 100 and fp:
        ab = fp[:2500]; ab_src = 'firstpage'
    pos, nstrong, tstrong, neg, nlaw, tlaw, hits = L.meta_score(title, kw, ab)
    crim_law = len(CRIM_LAW.findall(title + ' ' + kw + ' ' + ab))
    # full text density of unambiguous taxonomy terms
    ft_dens = np.nan; ft_n = 0
    ch = r.get('chars'); ch = ch if isinstance(ch, (int, float)) and ch == ch else 0; r['chars'] = ch
    if isinstance(r.get('ft_terms'), str) and ch > 0:
        tc = json.loads(r['ft_terms'])
        ft_n = sum(c for t, c in tc.items() if t not in AMBIG)
        ft_dens = ft_n / max(r['chars'], 2000) * 10000
    negft = json.loads(r['neg']) if isinstance(r.get('neg'), str) else {}
    negft_d = (sum(negft.get(k, 0) for k in ('eng', 'med', 'lit', 'tour', 'ling')) / max(r.get('chars', 0) or 0, 2000) * 10000) if negft else np.nan
    return dict(id=r['id'], pos=pos, nstrong=nstrong, tstrong=tstrong, neg=neg, nlaw=nlaw, tlaw=tlaw, hits=hits, crim_law=crim_law, ft_dens=ft_dens, ft_n=ft_n, negft_d=negft_d, ab_src=ab_src)

DOM_J = re.compile(r"경찰|범죄|교정|치안|형사|피해자|테러|경호|경비|시큐리티|법과학|법의학|포렌식|과학수사|공안|보호관찰|소년보호|중독범죄|부패|산업보안|crim|forensic|justice|polic|terror|victim|offend|penal|prison|correction|violence|судебн|криминал", re.I)

def tier(r):
    cat = r['category'] or ''
    catneg = cat in L.NEG_CATS
    core = r['journal_tier'] == 'core'
    domj = bool(DOM_J.search(r['journal'] or ''))
    lawish = (cat in L.LAW_CATS) or bool(LAW_J.search(r['journal'] or ''))
    fd = r['ft_dens'] if not np.isnan(r['ft_dens']) else None
    pos, ns, ts, neg, nl, tl = r['pos'], r['nstrong'], r['tstrong'], r['neg'], r['nlaw'], r['tlaw']
    title = (r['title'] or '') + ' ' + (r['title_en'] or '')
    forensic_title = bool(re.search(r"법의학|부검|법과학|법치의학|과학수사|혈흔|잠재\s*지문|지문\s*(감식|현출|인식|호환)|개인\s*식별|신원\s*(확인|불상)|루미놀|거짓말\s*탐지|forensic|post-?mortem|autopsy|crime scene|medico-?legal|deception detection|fingerprint", title, re.I))
    if core:
        if pos < 3 and (fd is None or fd < 3): return 'B', 'core_journal_weak_signal'
        return 'A', 'core_journal'
    strongA = (ts >= 1 and ns >= 2 and pos >= 15) or (pos >= 30 and ns >= 3) or (ts >= 1 and fd is not None and fd >= 20) or (fd is not None and fd >= 30 and ns >= 2)
    if forensic_title and ns >= 1: strongA = True
    if catneg and not forensic_title:
        if neg < 6 and (strongA or (ts >= 1 and fd is not None and fd >= 15)): return 'B', 'neg_category_strong_signal'
        if ts >= 1 and neg < 6: return 'C', 'neg_category_some_signal'
        if (tl >= 1 or ts >= 1) and neg < 6: return 'C', 'neg_category_some_signal'
        return 'X', 'neg_category'
    if neg >= 6 and ns == 0 and tl == 0 and not strongA: return 'X', 'negative_context'
    negcap = neg >= 6 and ts == 0 and not strongA
    if strongA:
        if neg >= 9: return 'B', 'strong_signal_mixed_negative'
        if fd is not None and fd < 3: return 'B', 'meta_strong_ft_weak'
        return 'A', 'strong_signal'
    if negcap:
        return ('B', 'negative_context_but_anchor') if (ns >= 2 or r['hits'] >= 3) else ('C', 'negative_context_weak_anchor')
    if domj and (ns >= 1 or pos >= 9 or tl >= 1): return 'B', 'domain_journal'
    if r['hits'] >= 3 and ns >= 1: return 'B', 'abstract_anchor_density'
    # criminal-law doctrine (law anchors) -> B
    if tl >= 1 or (nl >= 2 and lawish):
        return 'B', 'criminal_law'
    if lawish:
        if ts >= 1 or ns >= 2 or (fd is not None and fd >= 10): return 'B', 'law_police_signal'
        if r['crim_law'] >= 6 and (ns >= 1 or nl >= 1): return 'B', 'law_criminal_weak'
        if r['crim_law'] >= 3: return 'C', 'law_marginal'
        return 'X', 'law_noncriminal'
    if (pos >= 12 and ns >= 2) or (fd is not None and fd >= 10 and ns >= 1) or (ts >= 1 and pos >= 9) or (domj and (ns >= 1 or pos >= 9)):
        if neg >= 9: return 'C', 'mixed_negative'
        return 'B', 'moderate_signal' if not domj else 'domain_journal'
    if pos >= 6 or ns >= 1 or nl >= 1:
        return 'C', 'weak_signal'
    return 'X', 'no_signal'

if __name__ == '__main__':
    m = pd.read_parquet(f'{OUT}/meta.parquet')
    q = pd.read_parquet(f'{OUT}/quality.parquet')[['id', 'first_txt', 'ft_terms', 'chars', 'neg']]
    d = m.merge(q, on='id', how='left')
    recs = d.to_dict('records')
    with Pool(64) as p: res = p.map(score_row, recs, chunksize=200)
    s = pd.DataFrame(res)
    d = d.drop(columns=['first_txt', 'ft_terms', 'neg']).merge(s, on='id')
    tr = d.apply(tier, axis=1)
    d['tier'] = [t for t, _ in tr]; d['tier_reason'] = [x for _, x in tr]
    d['band'] = pd.cut(d.score, [-1, 3, 6, 10, 20, 1e9], right=False, labels=['<3', '3-6', '6-10', '10-20', '20+'])
    d.loc[d.journal_tier == 'core', 'band'] = d.loc[d.journal_tier == 'core', 'band'].cat.add_categories(['core']) if False else d.loc[d.journal_tier == 'core', 'band']
    d['bandx'] = np.where(d.journal_tier == 'core', 'core', d.band.astype(str))
    keep = ['id', 'source', 'title', 'journal', 'year', 'category', 'journal_tier', 'score', 'selected', 'open_access', 'ft_status', 'domains', 'bandx', 'pos', 'nstrong', 'tstrong', 'neg', 'nlaw', 'tlaw', 'hits', 'crim_law', 'ft_dens', 'negft_d', 'ab_src', 'tier', 'tier_reason']
    d[keep].to_parquet(f'{OUT}/relevance.parquet', index=False)
    print(pd.crosstab([d.source, d.bandx], d.tier, margins=True).to_string())
    print(d.tier_reason.value_counts().to_string())
