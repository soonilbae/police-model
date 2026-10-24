"""File-level: page roles (D2-0019/20), extraction quality, content type, HWP/PDF canonical, dedup, decisions (uses admrul_rules)."""
import sys, os, json, glob
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-15_doc_screen')
from multiprocessing import Pool
import pandas as pd, numpy as np
import admrul_rules as AR
OUT = '/DATA/police-model/work/research/2026-10-15_doc_screen/admrul'

def parse_chunk(fn):
    docs, pages = [], []
    for l in open(fn):
        try: d = json.loads(l)
        except Exception: continue
        src = d['source']
        if not d.get('ok'):
            docs.append(dict(abspath=src, extractor=d.get('extractor'), ok=False, err=str(d.get('error'))[:160])); continue
        pl = d.get('pages') or []
        n = len(pl)
        full = '\n'.join(p['text'] for p in pl)
        st = AR.text_stats(full)
        role_chars = {}
        roles = []
        for i, p in enumerate(pl):
            ps = AR.text_stats(p['text'])
            role = AR.page_role(p['text'], i, n, p.get('img'))
            roles.append(role)
            role_chars[role] = role_chars.get(role, 0) + ps['chars']
            pages.append(dict(abspath=src, page_no=i, chars=ps['chars'], hangul_ratio=round(ps['hangul_ratio'], 3),
                              form_tokens=ps['form_tokens'], short_line_ratio=round(ps['short_line_ratio'], 3), sent_ends=ps['sent_ends'],
                              has_img=p.get('img'), page_role=role))
        nonblank = [r for r in roles if r not in ('blank',)]
        tot = st['chars']
        docs.append(dict(abspath=src, extractor=d.get('extractor'), ok=True, err=None, pages=n, chars=tot,
                         hangul_ratio=st['hangul_ratio'], box_ratio=st['box_ratio'], form_tokens=st['form_tokens'],
                         pdf_bad_ratio=(d['bad'] / d['chars']) if d.get('chars') else None, fffd=d.get('fffd'),
                         low_img_pages=d.get('img_low_pages'),
                         form_page_share=(sum(1 for r in nonblank if r == 'form') / len(nonblank)) if nonblank else 0.0,
                         body_page_share=(sum(1 for r in roles if r == 'body') / n) if n else 0.0,
                         cpt_chars=sum(v for k, v in role_chars.items() if k not in AR.PAGE_DROP_FOR_CPT),
                         n_pages_form=roles.count('form'), n_pages_blank=roles.count('blank'), n_pages_scanned=roles.count('scanned'),
                         n_pages_sin_gu=roles.count('sin_gu'), n_pages_cover_toc=roles.count('cover') + roles.count('toc'),
                         deleted_stub=bool(roles) and all(r in ('deleted_stub', 'blank') for r in roles) and 'deleted_stub' in roles,
                         norm_hash=AR.norm_hash(full) if tot else None))
    return docs, pages

def kept_text(args):
    fn, want = args
    res = []
    for l in open(fn):
        d = json.loads(l)
        if d['source'] in want and d.get('ok'):
            pl = d['pages']; n = len(pl)
            keep = [(i, p['text']) for i, p in enumerate(pl) if AR.page_role(p['text'], i, n, p.get('img')) not in AR.PAGE_DROP_FOR_CPT]
            res.append((d['source'], [i for i, _ in keep], [t for _, t in keep]))
    return res

if __name__ == '__main__':
    files = sorted(glob.glob(f'{OUT}/pages_out/*.ndjson'))
    with Pool(100) as pool:
        out = pool.map(parse_chunk, files, chunksize=4)
    D = pd.DataFrame([x for a, _ in out for x in a]).drop_duplicates('abspath')
    P = pd.DataFrame([x for _, b in out for x in b])
    u = pd.read_parquet(f'{OUT}/units.parquet')
    rules = pd.read_parquet(f'{OUT}/rules_base.parquet').set_index('rule_key')
    P = P.merge(u[['abspath', 'unit_id']], on='abspath')
    P.drop(columns='abspath').to_parquet(f'{OUT}/admrul_pages.parquet', index=False)
    u = u.merge(D, on='abspath', how='left')
    u['ok'] = u['ok'].fillna(False).astype(bool)
    for c in ['label', 'filename', 'parent_filename', 'name']:
        u[c] = [x if isinstance(x, str) else '' for x in u[c]]
    u['rule_key'] = u.rules.str[0]
    u = u.join(rules[['tier', '소관부처명', '행정규칙명', 'chars_jo', 'chars_reason']], on='rule_key')
    u['행정규칙명'] = [x if isinstance(x, str) else '' for x in u['행정규칙명']]
    for c in ['chars', 'cpt_chars', 'pages', 'chars_jo', 'chars_reason']:
        u[c] = u[c].fillna(0).astype(int)
    for c in ['hangul_ratio', 'box_ratio', 'form_page_share', 'body_page_share']:
        u[c] = u[c].fillna(0.0)
    u['deleted_stub'] = u.deleted_stub.fillna(False).astype(bool)
    u['textual'] = u.ext.isin(AR.TEXTUAL_EXT)
    fl = [AR.doc_quality_flags(e, o, c, p, li, pb, ff, hr, br) for e, o, c, p, li, pb, ff, hr, br in
          zip(u.ext, u.ok, u.chars, u.pages, u.n_pages_scanned.fillna(0), u.pdf_bad_ratio.fillna(0), u.fffd.fillna(0), u.hangul_ratio, u.box_ratio)]
    u = pd.concat([u, pd.DataFrame(fl, index=u.index)], axis=1)
    u['usable'] = u.textual & u.ok & ~u['empty'] & ~u.ocr_only & ~u.garbled
    u['cpp'] = u.chars / u.pages.where(u.pages > 0)
    u['ctype_name'] = [AR.attachment_type_by_name(k, la, fn, pf if iz else '', rn) for k, la, fn, pf, iz, rn in
                       zip(u.kind, u.label, u.filename, u.parent_filename, u.in_zip, u.행정규칙명)]
    u['rule_jo_empty'] = u.chars_jo == 0
    u['ctype'] = [AR.refine_type(ct, je, ch, fs) for ct, je, ch, fs in zip(u.ctype_name, u.rule_jo_empty, u.chars, u.form_page_share)]
    u['twin_key'] = [AR.twin_key(k, rk, la, fn) for k, rk, la, fn in zip(u.kind, u.rule_key, u.label, u.filename)]
    # canonical per twin group
    u['canonical'] = False; u['twin_note'] = None
    T = u[u.textual]
    u['twin_n'] = u.twin_key.map(T.groupby('twin_key').size()).fillna(1).astype(int)
    for k, g in T[['twin_key', 'ext', 'usable', 'chars']].groupby('twin_key'):
        idx, note = AR.select_canonical([dict(idx=i, ext=e, usable=us, chars=c) for i, e, us, c in zip(g.index, g.ext, g.usable, g.chars)])
        u.loc[g.index, 'twin_note'] = note
        if idx is not None: u.at[idx, 'canonical'] = True
    u['has_twin'] = u.twin_n > 1
    hw = u[u.ext.isin(['hwp', 'hwpx']) & u.usable].twin_key.unique()
    u['hwp_twin_usable'] = u.twin_key.isin(set(hw)) & (u.ext == 'pdf')
    # dedup among canonical: exact sha256, then normalized text; representative = best tier, then rule_key order
    u['tier_rank'] = u.tier.map({'A': 0, 'B': 1, 'C': 2, 'X': 3}).fillna(4)
    can = u[u.canonical].sort_values(['tier_rank', 'rule_key', 'unit_id'])
    u['dup_of'] = None; u['dup_kind'] = None
    d1 = can.duplicated('sha256', keep='first')
    rep = can.drop_duplicates('sha256').set_index('sha256').unit_id
    u.loc[d1[d1].index, 'dup_of'] = can.loc[d1, 'sha256'].map(rep).values; u.loc[d1[d1].index, 'dup_kind'] = 'exact_sha256'
    c2 = can[~d1 & can.norm_hash.notna() & (can.chars >= 50)]
    d2 = c2.duplicated('norm_hash', keep='first')
    rep2 = c2.drop_duplicates('norm_hash').set_index('norm_hash').unit_id
    u.loc[d2[d2].index, 'dup_of'] = c2.loc[d2, 'norm_hash'].map(rep2).values; u.loc[d2[d2].index, 'dup_kind'] = 'same_text'
    u['sha_group_n'] = u.groupby('sha256').unit_id.transform('size')
    cols_d = ['tier', 'ctype', 'textual', 'ok', 'canonical', 'has_twin', 'twin_note', 'ext', 'scanned', 'garbled', 'empty', 'dup_of', 'dup_kind',
              'chars', 'cpt_chars', 'form_page_share', 'chars_reason', 'deleted_stub', 'ocr_only']
    dec = [AR.file_decision(r) for r in u[cols_d].to_dict('records')]
    u['decision'] = [d[0] for d in dec]; u['reason'] = [d[1] for d in dec]
    u['rules_version'] = AR.RULES_VERSION
    keep = ['unit_id', 'flSeq', 'member', 'kind', 'ext', 'label', 'filename', 'rule_key', 'tier', '소관부처명', '행정규칙명', 'ctype_name', 'ctype',
            'extractor', 'ok', 'err', 'pages', 'chars', 'cpt_chars', 'cpp', 'hangul_ratio', 'box_ratio', 'form_page_share', 'body_page_share',
            'n_pages_form', 'n_pages_blank', 'n_pages_scanned', 'n_pages_sin_gu', 'n_pages_cover_toc', 'deleted_stub', 'scanned', 'garbled', 'ocr_only', 'hwp_twin_usable',
            'low_hangul', 'empty', 'usable', 'twin_key', 'twin_n', 'has_twin', 'canonical', 'twin_note', 'sha256', 'norm_hash', 'sha_group_n',
            'dup_of', 'dup_kind', 'decision', 'reason', 'rules_version', 'bytes', 'abspath']
    u[keep].to_parquet(f'{OUT}/admrul_file_decisions.parquet', index=False)
    inc = u[u.decision.str.startswith('INCLUDE')]
    want = set(inc.abspath)
    with Pool(100) as pool:
        kt = pool.map(kept_text, [(f, want) for f in files], chunksize=4)
    K = pd.DataFrame([x for a in kt for x in a], columns=['abspath', 'kept_pages', 'page_texts'])
    K = K.merge(inc[['abspath', 'unit_id', 'rule_key', 'decision', 'ctype']], on='abspath')
    K.drop(columns='abspath').to_parquet(f'{OUT}/admrul_included_file_texts.parquet', index=False)
    print(u.decision.value_counts().to_dict()); print(u.reason.value_counts().to_dict())
