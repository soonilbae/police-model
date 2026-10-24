"""009 전문분야(기술과학) 멀티세션 — 라벨 json 전수 + 원천 txt 대조. 사용: python3 -I p_009.py"""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_new_corpora_scan')
from sc import *
from multiprocessing import Pool

KEY = 'aihub_tech_multisession'
ROOT = f'{CORPUS}/replay/전문분야_기술과학_한국어_멀티세션_데이터'

def dialog_text(d):
    out = []
    for s in d.get('sessionInfo', []):
        for u in s.get('dialog', []):
            out.append(f"{u.get('speaker')}: {u.get('utterance') or ''}")
    return '\n'.join(out)

def norm_keys(o):
    if isinstance(o, dict):
        return {('documentTitle' if k == 'documentTittle' else k): norm_keys(v) for k, v in o.items()}
    if isinstance(o, list): return [norm_keys(x) for x in o]
    return o

def work(args):
    path, split = args
    d = load_json(path)
    r = {'path': os.path.basename(path), 'split': split}
    fi = d.get('FileInfo', {}); r['level'] = fi.get('sessionLevel')
    t = d.get('topicInfo', {}); r['topic'] = (t.get('largeCategory'), t.get('mediumCategory'), t.get('smallCategory'))
    r['msid'] = d.get('multisessionInfo', {}).get('multisessionID')
    sess = d.get('sessionInfo', [])
    r['n_sess'] = len(sess)
    utt = turns = uc = ctx_c = sel = with_q = summ_c = 0
    sess_h = []; nfd = 0.0; ej = []
    for s in sess:
        lines = []
        for u in s.get('dialog', []):
            x = u.get('utterance') or ''
            utt += 1; uc += len(x); lines.append(x)
            c = (u.get('context') or {})
            if c.get('query'): with_q += 1
            for cc in c.get('contents') or []:
                for p in cc.get('content') or []:
                    ctx_c += len(p) if isinstance(p, str) else 0
            if any(any(v for v in (row or [])) if isinstance(row, list) else row for row in (u.get('selectedContents') or [])): sel += 1
            summ_c += len(u.get('summary') or '')
        try: turns += int(s.get('numberOfTurns') or 0)
        except ValueError: pass
        ss = s.get('sessionSummary') or {}
        summ_c += len(ss.get('dialogSummary') or '') + sum(len(x) for x in (ss.get('apprentice') or []) + (ss.get('wizard') or []) if isinstance(x, str))
        sess_h.append(hsha('\n'.join(lines)))
        ej.append(eojeol_len(' '.join(lines)))
    txt = dialog_text(d)
    r.update(utt=utt, turns=turns, utt_chars=uc, ctx_chars=ctx_c, sel_utt=sel, query_utt=with_q, summ_chars=summ_c,
             sess_h=sess_h, file_h=hsha(txt), nfd=nfd_ratio(txt[:5000]), ej=max(ej) if ej else 0)
    return r

def cmp_pair(args):
    lp, sp = args
    a, b = load_json(lp), load_json(sp)
    if a == b: return 'json 동일(공백·순서만 다름)'
    if norm_keys(a) == norm_keys(b): return '키 오타(documentTittle)만 다름'
    if dialog_text(a) == dialog_text(b): return '대화 본문 동일·메타 다름'
    return '본문 다름'

def main():
    rows = members(ROOT)
    lab = {}; src = {}
    for r in rows:
        stem = os.path.splitext(os.path.basename(r['path']))[0]
        (lab if r['kind'] == '라벨' else src)[stem] = r
    both = sorted(set(lab) & set(src))
    crc_same = [s for s in both if lab[s]['crc32'] == src[s]['crc32'] and lab[s]['size'] == src[s]['size']]
    crc_diff = [s for s in both if s not in set(crc_same)]
    split_mis = sum(1 for s in both if lab[s]['split'] != src[s]['split'])
    with Pool(48) as p:
        res = p.map(work, [(f'{ROOT}/{lab[s]["path"]}', lab[s]['split']) for s in sorted(lab)], chunksize=64)
        diffcls = collections.Counter(p.map(cmp_pair, [(f'{ROOT}/{lab[s]["path"]}', f'{ROOT}/{src[s]["path"]}') for s in crc_diff]))
        rnd = random.Random(SEED); s200 = rnd.sample(both, 200)
        c200 = collections.Counter(p.map(cmp_pair, [(f'{ROOT}/{lab[s]["path"]}', f'{ROOT}/{src[s]["path"]}') for s in s200]))
    # 집계
    by_split = collections.Counter(r['split'] for r in res)
    lvl = collections.Counter((r['split'], r['level']) for r in res)
    topic = collections.Counter(r['topic'][1] for r in res)
    D = {k: Dist() for k in ['utt', 'turns', 'utt_chars', 'ctx_chars', 'summ_chars', 'n_sess']}
    for r in res:
        for k in D: D[k].add(r[k])
    # 중복: 파일 전체·세션
    fh = collections.Counter(r['file_h'] for r in res)
    sh = collections.Counter(h for r in res for h in r['sess_h'])
    sh_split = collections.defaultdict(set)
    for r in res:
        for h in r['sess_h']: sh_split[h].add(r['split'])
    msid = collections.Counter(r['msid'] for r in res)
    msid_split = collections.defaultdict(set)
    for r in res: msid_split[r['msid']].add(r['split'])
    tot_utt_chars = sum(r['utt_chars'] for r in res)
    sel_ratio = sum(r['sel_utt'] for r in res) / max(1, sum(r['utt'] for r in res))
    part = {
        'key': KEY, 'root': ROOT,
        'files': {'label': len(lab), 'source': len(src), 'paired': len(both)},
        'source_vs_label': {'crc_identical': len(crc_same), 'crc_diff': len(crc_diff), 'crc_diff_class': dict(diffcls),
                            'split_mismatch': split_mis, 'sample200': dict(c200),
                            'source_bytes': sum(int(src[s]['size']) for s in src), 'label_bytes': sum(int(lab[s]['size']) for s in lab)},
        'records_by_split': dict(by_split), 'level_by_split': {f'{a}/S{b}': v for (a, b), v in sorted(lvl.items())},
        'topic_medium': top(topic, 30),
        'dist': {k: v.out() for k, v in D.items()},
        'dialog_chars_total': tot_utt_chars, 'ctx_chars_total': sum(r['ctx_chars'] for r in res),
        'summ_chars_total': sum(r['summ_chars'] for r in res),
        'utterances_total': sum(r['utt'] for r in res), 'sessions_total': sum(r['n_sess'] for r in res),
        'selected_utt_ratio': round(sel_ratio, 4), 'query_utt': sum(r['query_utt'] for r in res),
        'dup': {'file_text_dup_groups': sum(1 for v in fh.values() if v > 1), 'file_text_dup_extra': sum(v - 1 for v in fh.values() if v > 1),
                'session_dup_groups': sum(1 for v in sh.values() if v > 1), 'session_dup_extra': sum(v - 1 for v in sh.values() if v > 1),
                'session_in_both_splits': sum(1 for v in sh_split.values() if len(v) > 1),
                'msid_multi_file': sum(1 for v in msid.values() if v > 1), 'msid_in_both_splits': sum(1 for v in msid_split.values() if len(v) > 1)},
        'nfd_files': sum(1 for r in res if r['nfd'] > 0.01), 'eojeol_gt45_files': sum(1 for r in res if r['ej'] > 4.5),
    }
    write_part(KEY, part)
    rnd = random.Random(SEED + 1)
    pick = rnd.sample(sorted(lab), 5)
    samples = []
    for s in pick:
        d = load_json(f'{ROOT}/{lab[s]["path"]}')
        samples.append({'path': lab[s]['path'], 'record': trunc(d, 600)})
    write_samples(KEY, samples)
    tp = rnd.sample(sorted(lab), 300)
    write_tok_input(KEY, [dialog_text(load_json(f'{ROOT}/{lab[s]["path"]}')) for s in tp])
    print(json.dumps({k: part[k] for k in ['files', 'source_vs_label', 'records_by_split', 'dialog_chars_total', 'dup']}, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
