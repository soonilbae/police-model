"""045 지식검색 대화 · 046 공감형 대화 — 라벨 세션 JSON 전수 + 원천 TSV 행 대조(어느 열·어떤 차이인지). 읽기 전용.
사용: p_dialog.py knowledge|empathy"""
import sys, difflib; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan')
from sc import *
from urllib.parse import urlparse
from concurrent.futures import ProcessPoolExecutor
MODE = sys.argv[1]
KEY = {'knowledge': 'aihub_knowledge_dialog', 'empathy': 'aihub_empathy_dialog'}[MODE]; R = ROOT[KEY]
TEXTCOL = 'text' if MODE == 'knowledge' else 'utterance_text'
# 046 피해자 응대 관련 키워드(세션 단위, 상황+발화) — 오탐 포함, 표본으로 판정
KW = {
    '성폭력·성추행': re.compile(r'성폭력|성추행|성희롱|성폭행|강간|몰카|불법\s?촬영|스토킹|데이트\s?폭력'),
    '괴롭힘·폭력': re.compile(r'괴롭힘|따돌림|왕따|학교\s?폭력|학폭|폭행|폭력|갑질|협박|맞았|때렸|구타'),
    '자살·자해': re.compile(r'자살|자해|죽고\s?싶|극단적\s?선택|목숨을\s?끊|생을\s?마감|살기\s?싫'),
    '가정폭력·학대': re.compile(r'가정\s?폭력|학대|방임'),
    '사기·범죄피해': re.compile(r'사기|보이스\s?피싱|도난|도둑|절도|강도|소매치기|해킹'),
    '경찰·신고': re.compile(r'경찰|신고|112|고소|파출소|지구대'),
}
def tsv_rows(p):
    with open(p, encoding='utf-8', newline='') as f:
        lines = f.read().split('\n')
    hdr = lines[0].rstrip('\r').split('\t'); rows = []; bad = 0
    for ln in lines[1:]:
        ln = ln.rstrip('\r')
        if not ln: continue
        c = ln.split('\t')
        if len(c) != len(hdr): bad += 1; continue
        rows.append(dict(zip(hdr, c)))
    return hdr, rows, bad

def rel(a, b):
    if a == b: return '동일'
    if ws(a) == ws(b): return '공백만(앞뒤·연속)'
    if nospace(a) == nospace(b): return '띄어쓰기만'
    r = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
    if r >= 0.9: return '작은 교정(유사도≥0.9)'
    if r >= 0.6: return '중간 수정(0.6~0.9)'
    return '크게 다름(<0.6)'

def one(row):
    p = f'{R}/{row["path"]}'
    o = {'path': row['path'], 'split': row['split'], 'dir': row['path'].split('/')[0]}
    try: L = load_json(p)
    except Exception as e: o['err'] = str(e); return o
    info = L.get('info') or {}; U = L.get('utterances') or []
    o['id'] = info.get('id'); o['ikeys'] = sorted(info); o['ukeys'] = sorted({k for u in U for k in u})
    o['n_utt'] = len(U); o['roles'] = dict(collections.Counter(u.get('role') for u in U))
    o['chars'] = sum(len(u.get('text') or '') for u in U)
    o['eval'] = json.dumps(info.get('evaluation'), ensure_ascii=False, sort_keys=True) if MODE == 'empathy' else (info.get('evaluation') or {}).get('speaker2UttGrade')
    o['nvotes'] = len(info.get('votes') or [])
    o['texthash'] = hsha('\n'.join(u.get('text') or '' for u in U))
    alltext = ' '.join([info.get('situation') or ''] + [u.get('text') or '' for u in U])
    o['kw'] = [k for k, rx in KW.items() if rx.search(alltext)]
    pc = collections.Counter(); pii_count(alltext, pc); o['pii'] = dict(pc); o['mask'] = len(MASK.findall(alltext))
    o['nfd'] = nfd_ratio(alltext) > 0.01; o['eoj'] = eojeol_len(alltext)
    o['english_frag'] = len(re.findall(r'\b(indeed|Indeed|However|Moreover|Furthermore)\b', alltext))
    if MODE == 'knowledge':
        o['topic'] = info.get('topic')
        refs = [u for u in U if u.get('reference_text')]
        o['ref_utts'] = len(refs); o['expert_utts'] = sum(1 for u in U if u.get('role') == '전문가')
        o['ref_chars'] = sum(len(v.get('value') or '') for u in refs for v in u['reference_text'])
        o['ref_vt'] = dict(collections.Counter(v.get('value_type') for u in refs for v in u['reference_text']))
        o['domains'] = [urlparse(u.get('search_URL') or '').netloc for u in U if u.get('search_URL')]
        o['ref_years'] = [str(u.get('reference_date'))[:4] for u in U if u.get('reference_date')]
        # 전문가 발화가 참조문을 얼마나 그대로 옮겼나: 참조문 어절 중 발화에 있는 비율, 참조문 한 줄이 발화에 그대로
        cov = []; verb = 0
        for u in refs:
            t = u.get('text') or ''; tw = set(t.split())
            vw = [w for v in u['reference_text'] for w in (v.get('value') or '').split()]
            if vw: cov.append(sum(1 for w in vw if w in tw) / len(vw))
            if any(len(v.get('value') or '') >= 20 and ws(v['value']) in ws(t) for v in u['reference_text']): verb += 1
        o['ref_word_cov'] = cov; o['ref_verbatim_utts'] = verb
    else:
        o['relation'] = info.get('relation'); o['speaker_relation'] = info.get('speaker_relation'); o['emotion'] = info.get('speaker_emotion')
        o['situation'] = info.get('situation'); o['behavior'] = tuple(info.get('listener_behavior') or [])
        o['empathy'] = dict(collections.Counter(e for u in U for e in (u.get('listener_empathy') or [])))
        o['empathy_utts'] = sum(1 for u in U if u.get('listener_empathy'))
        o['change'] = dict(collections.Counter(str(u.get('speaker_changeEmotion')) for u in U if u.get('speaker_changeEmotion')))
    # 원천 TSV 대조
    sd = ('source/TS_' if row['split'] == 'Training' else 'source/VS_') + o['dir'][3:]
    sp = f'{R}/{sd}/{os.path.basename(p)[:-5]}.tsv'
    if not os.path.exists(sp): o['src'] = None; return o
    hdr, rows, bad = tsv_rows(sp); o['src_hdr'] = tuple(hdr); o['src_bad_rows'] = bad; o['src_rows'] = len(rows)
    lu = {}
    for u in U:
        uid = str(u.get('utterance_id') or '')
        lu[uid.split('.')[-1]] = u
    o['src_ids'] = sorted({r['id'] for r in rows}); o['id_match'] = o['src_ids'] == [o['id']]
    rels = collections.Counter(); cols = collections.Counter(); exs = []
    seen = set()
    for r in rows:
        k = r['utterance_id']; seen.add(k); u = lu.get(k)
        if u is None: rels['라벨에 발화 없음'] += 1; exs.append(('라벨에 없음', r.get(TEXTCOL, '')[:120])); continue
        x = rel(u.get('text') or '', r.get(TEXTCOL, '')); rels[x] += 1
        if x not in ('동일', '공백만(앞뒤·연속)') and len(exs) < 4: exs.append((x, r.get(TEXTCOL, '')[:150], (u.get('text') or '')[:150]))
        if MODE == 'knowledge':
            for c in ('search_query', 'search_URL'):
                if (r.get(c) or '') != (u.get(c) or ''): cols[c + ' 다름'] += 1
            rd = (r.get('reference_date') or '').replace('/', '-'); ld = u.get('reference_date') or ''
            if rd != ld: cols['reference_date 다름(구분자 정규화 후)'] += 1
        role = r.get('role') if MODE == 'knowledge' else {'0': 'speaker', '1': 'listener'}.get(r.get('utterance_type'), r.get('utterance_type'))
        if role != u.get('role'): cols['role 다름'] += 1
    o['label_only_utts'] = len(set(lu) - seen)
    o['src_rel'] = dict(rels); o['src_cols'] = dict(cols); o['src_ex'] = exs
    return o

def main():
    rows = [r for r in members(R) if r['kind'] == '라벨']
    srows = [r for r in members(R) if r['kind'] == '원천']
    with ProcessPoolExecutor(48) as ex: res = list(ex.map(one, rows, chunksize=100))
    errs = [r for r in res if 'err' in r]; res = [r for r in res if 'err' not in r]
    C = collections.Counter
    out = {'label_files': len(rows), 'source_files': len(srows), 'label_bytes': sum(int(r['size']) for r in rows),
           'source_bytes': sum(int(r['size']) for r in srows), 'parse_errors': len(errs), 'errors': [e['err'] for e in errs][:5]}
    out['info_keys'] = top(C(tuple(r['ikeys']) for r in res)); out['utt_keys'] = top(C(tuple(r['ukeys']) for r in res))
    out['sessions'] = len(res); out['split'] = dict(C(r['split'] for r in res))
    out['utterances'] = sum(r['n_utt'] for r in res); out['chars'] = sum(r['chars'] for r in res)
    d = Dist(); [d.add(r['n_utt']) for r in res]; out['utt_per_session'] = d.out()
    rc = C(); [rc.update(r['roles']) for r in res]; out['roles'] = dict(rc)
    out['eval'] = top(C(r['eval'] for r in res), 15); out['nvotes'] = top(C(r['nvotes'] for r in res))
    ids = C(r['id'] for r in res); out['unique_ids'] = len(ids); out['dup_ids'] = sum(v - 1 for v in ids.values() if v > 1)
    isp = collections.defaultdict(set); hsp = collections.defaultdict(set)
    for r in res: isp[r['id']].add(r['split']); hsp[r['texthash']].add(r['split'])
    out['ids_both_splits'] = sum(1 for v in isp.values() if len(v) > 1)
    out['texthash_unique'] = len(hsp); out['texthash_both_splits'] = sum(1 for v in hsp.values() if len(v) > 1)
    th = C(r['texthash'] for r in res); out['texthash_dup_sessions'] = sum(v - 1 for v in th.values() if v > 1)
    # 같은 파일 이름이 TL/VL 양쪽(반입 기록 1,827쌍): 내용이 같은가
    byname = collections.defaultdict(list)
    for r in res: byname[os.path.basename(r['path'])].append(r)
    pairs = [v for v in byname.values() if len(v) > 1]
    out['name_collisions'] = len(pairs); out['name_collision_same_id'] = sum(1 for v in pairs if len({x['id'] for x in v}) == 1)
    out['name_collision_same_text'] = sum(1 for v in pairs if len({x['texthash'] for x in v}) == 1)
    out['kw_sessions'] = {k: sum(1 for r in res if k in r['kw']) for k in KW}
    out['kw_any'] = sum(1 for r in res if r['kw'])
    pc = C(); [pc.update(r['pii']) for r in res]; out['pii_rule_hits'] = dict(pc); out['pii_sessions'] = sum(1 for r in res if r['pii'])
    out['mask_sessions'] = sum(1 for r in res if r['mask']); out['nfd_sessions'] = sum(1 for r in res if r['nfd'])
    out['eojeol_gt45'] = sum(1 for r in res if r['eoj'] > 4.5); out['english_frag_sessions'] = sum(1 for r in res if r['english_frag'])
    if MODE == 'knowledge':
        out['topic'] = top(C(r['topic'] for r in res)); out['dir_topic_mismatch'] = sum(1 for r in res if r['dir'][3:] != r['topic'])
        out['expert_utts'] = sum(r['expert_utts'] for r in res); out['ref_utts'] = sum(r['ref_utts'] for r in res)
        out['ref_chars'] = sum(r['ref_chars'] for r in res)
        vt = C(); [vt.update(r['ref_vt']) for r in res]; out['ref_value_type'] = dict(vt)
        dm = C(); [dm.update(r['domains']) for r in res]; out['url_domains'] = top(dm, 40); out['url_domains_n'] = len(dm)
        out['url_total'] = sum(dm.values())
        WIKI = sum(v for k, v in dm.items() if 'wikipedia' in k or 'namu.wiki' in k)
        out['url_wiki_namu'] = WIKI; out['url_namu'] = sum(v for k, v in dm.items() if 'namu.wiki' in k)
        out['url_blog_cafe'] = sum(v for k, v in dm.items() if re.search(r'blog|cafe|tistory|brunch|post\.naver', k))
        yc = C(); [yc.update(r['ref_years']) for r in res]; out['ref_years'] = top(yc, 20)
        cov = Dist(); [cov.add(round(x, 2)) for r in res for x in r['ref_word_cov']]; out['ref_word_coverage'] = cov.out()
        out['ref_verbatim_utts'] = sum(r['ref_verbatim_utts'] for r in res)
        out['police_topic'] = top(C(r['topic'] for r in res if '경찰·신고' in r['kw']))
    else:
        out['relation'] = top(C(r['relation'] for r in res)); out['speaker_relation'] = top(C(r['speaker_relation'] for r in res), 30)
        out['emotion'] = top(C(r['emotion'] for r in res)); out['rel_x_emo_dir_mismatch'] = sum(1 for r in res if not (r['emotion'] in r['dir'] and r['relation'].replace('/', ',') in r['dir'].replace('_', ',')) ) if res else 0
        em = C(); [em.update(r['empathy']) for r in res]; out['empathy'] = dict(em); out['empathy_utts'] = sum(r['empathy_utts'] for r in res)
        out['behavior'] = top(C(r['behavior'] for r in res), 15)
        ch = C(); [ch.update(r['change']) for r in res]; out['change_emotion'] = top(ch, 15)
        out['situation_unique'] = len({r['situation'] for r in res})
        out['kw_by_emotion'] = {k: top(C(r['emotion'] for r in res if k in r['kw'])) for k in KW}
        out['kw_examples'] = {k: [(r['path'], r['situation']) for r in res if k in r['kw']][:6] for k in KW}
    # 원천 대조
    sr = C(); sc_ = C(); [sr.update(r.get('src_rel') or {}) for r in res]; [sc_.update(r.get('src_cols') or {}) for r in res]
    out['src_pairs'] = sum(1 for r in res if r.get('src') is not False and 'src_rel' in r)
    out['src_missing'] = sum(1 for r in res if 'src_rel' not in r)
    out['src_rows'] = sum(r.get('src_rows', 0) for r in res); out['src_bad_rows'] = sum(r.get('src_bad_rows', 0) for r in res)
    out['src_hdr'] = top(C(r.get('src_hdr') for r in res))
    out['src_id_match'] = sum(1 for r in res if r.get('id_match'))
    out['src_rel'] = dict(sr); out['src_cols'] = dict(sc_); out['label_only_utts'] = sum(r.get('label_only_utts', 0) for r in res)
    out['src_files_all_identical'] = sum(1 for r in res if r.get('src_rel') and set(r['src_rel']) <= {'동일', '공백만(앞뒤·연속)'})
    rnd = random.Random(SEED)
    out['src_examples'] = [e for r in rnd.sample([r for r in res if r.get('src_ex')], min(30, sum(1 for r in res if r.get('src_ex')))) for e in r['src_ex']][:40]
    write_part(KEY, out)
    # 표본 5 세션 원문(라벨 그대로, 발화 30개까지)
    smp = rnd.sample(res, 5)
    write_samples(KEY, [{'file': s['path'], 'split': s['split'], 'label': trunc(load_json(f'{R}/{s["path"]}'), 600)} for s in smp])
    write_tok_input(KEY, ['\n'.join(u.get('text') or '' for u in load_json(f'{R}/{s["path"]}')['utterances']) for s in rnd.sample(res, 300)])
    print(json.dumps({k: v for k, v in out.items() if k not in ('src_examples', 'kw_examples')}, ensure_ascii=False, default=str)[:9000])

if __name__ == '__main__':
    main()
