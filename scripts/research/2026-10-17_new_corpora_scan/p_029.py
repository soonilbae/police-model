"""029 대규모 구매도서 말뭉치 — 원천 TSV 151개 전수(바이트 구간 병렬) + 라벨 JSON 5,974개 전수(병렬).
대조: (1) 묶음(TL_320↔TS_320 등)마다 문장 수·글자 수 수지, (2) 문장 텍스트 해시 1/64 부분공간 집합 대조(라벨 ⊇ 원천?),
(3) 원천 행 200개를 id 로 라벨에서 찾아 필드 대조. 사용: python3 -I p_029.py"""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_new_corpora_scan')
from sc import *
from multiprocessing import Pool

KEY = 'aihub_books'
ROOT = f'{CORPUS}/replay/대규모_구매도서_기반_한국어_말뭉치_데이터'
CH = 256 * 2**20
IDRE = re.compile(r'^BOOK_CORPUS_(\d{3})\.(\d+)\.(\d+)$')

def hsub(t):
    h = hashlib.sha1(t.encode('utf-8')).digest()
    return h[:8] if h[0] % 64 == 0 else None  # 1/64 부분공간(같은 텍스트는 늘 같이 뽑힘)

def group_of_tsv(path):
    d = path.split('/')[-2]            # TS_320 / TS_unscramble / VS_000
    kdc = os.path.basename(path).split('_')[0]
    return ('unscr' if 'unscramble' in d else 'num', kdc)

def tsv_ranges(p):
    sz = os.path.getsize(p); out = []; s = 0
    while s < sz:
        out.append((p, s, min(sz, s + CH))); s += CH
    return out

def tsv_work(args):
    p, s, e = args
    g = group_of_tsv(p)
    r = collections.Counter(); hs = []; ncol = collections.Counter(); bad = []
    noise = collections.Counter(); c2 = c3 = 0
    with open(p, 'rb') as f:
        if s:
            f.seek(s - 1)
            if f.read(1) != b'\n': f.readline()
        while f.tell() < e:
            raw = f.readline()
            if not raw: break
            try: line = raw.decode('utf-8')
            except UnicodeDecodeError:
                r['decode_err'] += 1
                if len(bad) < 3: bad.append(('decode', raw[:120].hex()))
                line = raw.decode('utf-8', 'replace')
            line = line.rstrip('\n').rstrip('\r') if line.endswith('\n') else line
            cols = line.split('\t'); ncol[len(cols)] += 1
            if len(cols) != 6:
                if len(bad) < 3: bad.append(('ncol', len(cols), line[:200]))
                continue
            r['rows'] += 1
            sid, orig, text, wc, cc, nr = cols
            m = IDRE.match(sid)
            if not m: r['bad_id'] += 1
            elif m.group(1) != g[1]: r['id_kdc_mismatch'] += 1
            if not text.strip(): r['empty_text'] += 1
            if orig != text: r['orig_ne_text'] += 1
            try:
                if int(cc) != len(text): r['charcount_ne_len_text'] += 1
                if int(wc) != len(text.split()): r['wordcount_ne'] += 1
            except ValueError: r['bad_num'] += 1
            try: noise[min(10, int(float(nr) * 10))] += 1
            except ValueError: pass
            c2 += len(orig); c3 += len(text)
            h = hsub(text)
            if h: hs.append(h)
            if 'ᄀ' <= text[:1] <= 'ᇿ' or any('ᄀ' <= ch <= 'ᇿ' for ch in text[:50]): r['nfd_like'] += 1
    return {'g': g, 'path': p, 'c': r, 'ncol': ncol, 'bad': bad, 'noise': noise, 'chars_orig': c2, 'chars_text': c3, 'h': hs}

def group_of_label(path):
    d = path.split('/')[-2]
    m = re.match(r'BOOK_CORPUS_(\d{3})_', os.path.basename(path))
    return ('unscr' if 'unscramble' in d else 'num', m.group(1) if m else '?')

def label_work(p):
    g = group_of_label(p)
    out = {'g': g, 'path': p}
    d = load_json(p)
    if os.path.basename(p).endswith('_INFO.json'):
        out['info'] = d; return out
    r = collections.Counter(); kdc = collections.Counter(); yr = collections.Counter(); cls = collections.Counter()
    jobs = collections.Counter(); hs = []; c_text = c_orig = 0; pmin = pmax = None; tok = []
    rnd = random.Random(hash(p) & 0xffffffff)
    for para in d.get('paragraphs', []):
        r['paragraphs'] += 1
        info = para.get('info') or {}
        kdc[str(info.get('kdc'))[:2]] += 1; yr[info.get('published_year')] += 1; cls[info.get('class')] += 1
        for j in (info.get('author') or {}).get('jobs') or []: jobs[j] += 1
        m = re.match(r'BOOK_CORPUS_\d{3}\.(\d+)$', para.get('id') or '')
        if m:
            n = int(m.group(1)); pmin = n if pmin is None else min(pmin, n); pmax = n if pmax is None else max(pmax, n)
        texts = []
        for s in para.get('sentences', []):
            r['sentences'] += 1
            t = s.get('text') or ''; c_text += len(t); c_orig += len(s.get('original_text') or '')
            texts.append(t)
            h = hsub(t)
            if h: hs.append(h)
        if rnd.random() < 0.0005: tok.append(' '.join(texts))
    out.update(c=r, kdc=kdc, yr=yr, cls=cls, jobs=jobs, h=hs, chars_text=c_text, chars_orig=c_orig,
               chunk=d.get('chunk_number'), pmin=pmin, pmax=pmax, tok=tok[:3])
    return out

def find_label_sentence(sid, sub):
    """원천 id → 라벨 파일(문단 번호 ÷ 10000 올림 = chunk 가정)에서 문장 찾기."""
    m = IDRE.match(sid); kdc, pn, sn = m.group(1), int(m.group(2)), int(m.group(3))
    chunk = (pn - 1) // 10000 + 1
    cands = [f'{ROOT}/{pre}_{"unscramble" if sub == "unscr" else kdc}/BOOK_CORPUS_{kdc}_TEXT_{chunk:04d}.json' for pre in ('TL', 'VL')]
    for c in cands:
        if os.path.exists(c):
            d = load_json(c)
            for para in d['paragraphs']:
                if para['id'] == f'BOOK_CORPUS_{kdc}.{pn}':
                    for s in para['sentences']:
                        if s['id'] == sid: return s, para.get('info'), c
            return None, None, c
    return None, None, None

def sample_rows(paths, k, seed):
    rnd = random.Random(seed); sizes = [os.path.getsize(p) for p in paths]; out = []
    while len(out) < k:
        p = rnd.choices(paths, weights=sizes)[0]
        with open(p, 'rb') as f:
            f.seek(rnd.randrange(os.path.getsize(p))); f.readline(); line = f.readline().decode('utf-8', 'replace').rstrip('\n')
        if line: out.append((p, line))
    return out

def cmp_one(args):
    p, line = args
    cols = line.split('\t'); sub = group_of_tsv(p)[0]
    s, info, lp = find_label_sentence(cols[0], sub)
    if s is None: return {'rel': '라벨에 없음', 'id': cols[0], 'label_file': lp}
    rel = []
    rel.append('text=col3' if s['text'] == cols[2] else ('text=col2' if s['text'] == cols[1] else 'text≠'))
    rel.append('orig=col2' if s['original_text'] == cols[1] else 'orig≠')
    rel.append('wc=col4' if str(s['word_count']) == cols[3] else 'wc≠')
    rel.append('cc=col5' if str(s['char_count']) == cols[4] else 'cc≠')
    rel.append('nr=col6' if abs(float(s['noise_ratio']) - float(cols[5])) < 1e-9 else 'nr≠')
    return {'rel': ' '.join(rel), 'id': cols[0]}

def main():
    tsvs = sorted(f'{ROOT}/source/{d}/{f}' for d in os.listdir(f'{ROOT}/source') for f in os.listdir(f'{ROOT}/source/{d}'))
    labs = sorted(f'{ROOT}/{d}/{f}' for d in os.listdir(ROOT) if d[:3] in ('TL_', 'VL_') for f in os.listdir(f'{ROOT}/{d}'))
    ranges = [x for p in tsvs for x in tsv_ranges(p)]
    with Pool(96) as pool:
        T = pool.map(tsv_work, ranges, chunksize=1)
        print('tsv done', len(T), flush=True)
        Lr = pool.map(label_work, labs, chunksize=4)
        print('label done', len(Lr), flush=True)
        srows = sample_rows(tsvs, 200, SEED)
        C200 = pool.map(cmp_one, srows, chunksize=2)
    # 묶음별 집계
    G = collections.defaultdict(lambda: collections.Counter())
    tsv_h = collections.defaultdict(list); lab_h = collections.defaultdict(list)
    tsvc = collections.Counter(); ncol = collections.Counter(); bad = []; noise = collections.Counter()
    for t in T:
        g = t['g']; G[g]['tsv_rows'] += t['c']['rows']; G[g]['tsv_chars_text'] += t['chars_text']; G[g]['tsv_chars_orig'] += t['chars_orig']
        tsvc.update(t['c']); ncol.update(t['ncol']); bad += t['bad'][:2]; noise.update(t['noise']); tsv_h[g] += t['h']
    kdc = collections.Counter(); yr = collections.Counter(); cls = collections.Counter(); jobs = collections.Counter()
    infos = {}; chunk_ok = collections.Counter(); tok = []; kdc_by_sub = collections.defaultdict(collections.Counter)
    yr_by_sub = collections.defaultdict(collections.Counter)
    for x in Lr:
        g = x['g']
        if 'info' in x:
            infos[g] = x['info']; continue
        G[g]['label_files'] += 1; G[g]['label_paragraphs'] += x['c']['paragraphs']; G[g]['label_sentences'] += x['c']['sentences']
        G[g]['label_chars_text'] += x['chars_text']; G[g]['label_chars_orig'] += x['chars_orig']
        kdc.update(x['kdc']); yr.update(x['yr']); cls.update(x['cls']); jobs.update(x['jobs']); lab_h[g] += x['h']
        kdc_by_sub[g[0]].update(x['kdc']); yr_by_sub[g[0]].update(x['yr'])
        ch = x['chunk']
        chunk_ok[x['pmin'] == (ch - 1) * 10000 + 1 if x['pmin'] else 'nop'] += 1
        tok += x['tok']
    groups = []
    for g in sorted(G):
        st = (infos.get(g) or {}).get('statistics') or {}
        th = collections.Counter(tsv_h[g]); lh = collections.Counter(lab_h[g])
        groups.append({'sub': g[0], 'kdc': g[1], **G[g], 'info_sentence_count': st.get('sentence_count'), 'info_paragraph_count': st.get('paragraph_count'),
                       'hsub_tsv': sum(th.values()), 'hsub_label': sum(lh.values()),
                       'hsub_tsv_not_in_label': sum(v for k, v in th.items() if k not in lh), 'hsub_label_not_in_tsv': sum(v for k, v in lh.items() if k not in th),
                       'hsub_multiset_equal': th == lh})
    # 정확 중복(1/64 부분공간): 전체·묶음 사이·번호↔unscramble
    allh = collections.Counter(); numh = set(); unh = collections.Counter(); split_of = collections.defaultdict(set)
    for g, hs in lab_h.items():
        allh.update(hs)
        if g[0] == 'num': numh.update(hs)
        else: unh.update(hs)
        sp = 'V' if int(g[1]) <= 200 else 'T'
        for h in set(hs): split_of[h].add(sp)
    unscr_in_num = sum(v for h, v in unh.items() if h in numh)
    part = {
        'key': KEY, 'root': ROOT,
        'files': {'tsv': len(tsvs), 'label_json': len(labs), 'tsv_ranges': len(ranges)},
        'tsv_counts': dict(tsvc), 'tsv_ncol': dict(ncol), 'tsv_bad_examples': bad[:6], 'tsv_noise_decile': sorted(noise.items()),
        'groups': groups,
        'totals': {k: sum(x.get(k, 0) or 0 for x in groups) for k in ['tsv_rows', 'tsv_chars_text', 'tsv_chars_orig', 'label_files', 'label_paragraphs', 'label_sentences', 'label_chars_text', 'label_chars_orig']},
        'totals_by_sub': {s: {k: sum(x.get(k, 0) or 0 for x in groups if x['sub'] == s) for k in ['tsv_rows', 'label_sentences', 'label_paragraphs', 'label_chars_text']} for s in ('num', 'unscr')},
        'sample200_tsv_row_vs_label': dict(collections.Counter(c['rel'] for c in C200)), 'sample200_missing': [c for c in C200 if c['rel'] == '라벨에 없음'][:5],
        'chunk_rule_ok': dict(chunk_ok),
        'kdc2_paragraphs': top(kdc, 100), 'kdc_div_by_sub': {s: top(collections.Counter({k[:1]: 0 for k in c}) + collections.Counter({k: v for k, v in c.items()}), 100) for s, c in kdc_by_sub.items()},
        'published_year': sorted(((str(k), v) for k, v in yr.items())), 'published_year_by_sub': {s: sorted((str(k), v) for k, v in c.items()) for s, c in yr_by_sub.items()},
        'class': top(cls, 10), 'author_jobs': top(jobs, 30),
        'dup_hsub': {'sentences_in_subspace': sum(allh.values()), 'dup_extra': sum(v - 1 for v in allh.values() if v > 1),
                     'dup_extra_ratio': round(sum(v - 1 for v in allh.values() if v > 1) / max(1, sum(allh.values())), 4),
                     'unscr_sentences_in_subspace': sum(unh.values()), 'unscr_also_in_numbered': unscr_in_num,
                     'text_in_both_splits': sum(1 for v in split_of.values() if len(v) > 1)},
        'bytes': {'tsv': sum(os.path.getsize(p) for p in tsvs), 'label': sum(os.path.getsize(p) for p in labs)},
    }
    write_part(KEY, part)
    write_tok_input(KEY, tok[:400])
    # 표본 5건: 라벨 문단 3 + 원천 행 2 (원문 그대로)
    rnd = random.Random(SEED + 1); smp = []
    for p in rnd.sample([l for l in labs if '_TEXT_' in l], 3):
        d = load_json(p); para = rnd.choice(d['paragraphs'])
        smp.append({'label_path': p.replace(ROOT + '/', ''), 'chunk_number': d['chunk_number'], 'paragraph': trunc(para, 600)})
    for p, line in srows[:2]:
        smp.append({'source_path': p.replace(ROOT + '/', ''), 'tsv_line_cols': line.split('\t')})
    write_samples(KEY, smp)
    print(json.dumps({k: v for k, v in part.items() if k not in ('groups', 'kdc2_paragraphs', 'kdc_div_by_sub')}, ensure_ascii=False, indent=0, default=str)[:8000])

if __name__ == '__main__':
    main()
