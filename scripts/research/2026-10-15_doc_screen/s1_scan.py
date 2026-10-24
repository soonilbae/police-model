"""Step1: quality scan of every downloaded PDF (read-only). Run with scan venv.
Usage: python s1_scan.py <pdf_list.jsonl> <taxonomy.json> <out.jsonl> [workers]
"""
import sys, json, re, os, hashlib, unicodedata, time
from multiprocessing import Pool
import pymupdf
pymupdf.TOOLS.mupdf_display_errors(False)
HANGUL = re.compile(r"[가-힣]")

def compile_term(term):
    if HANGUL.search(term):
        return re.compile(r"\s*".join(re.escape(p) for p in term.split()))
    prefix = term.endswith("*")
    body = re.escape(term.rstrip("*")).replace(r"\ ", r"[\s\-]+")
    return re.compile(r"\b" + body + (r"\w*" if prefix else r"\b"), re.I)

TX = None; EXC = None; DOM = None
NEG = {  # full-text negative-context indicators (counted, judged later)
 'eng': re.compile(r"안테나|응력|용접|구조물|교량|피로균열|유한요소|calibrat\w*|antenna|stress concentration|finite element|weld\w*|bridge deck", re.I),
 'med': re.compile(r"환자|임상|수술|치료군|병원|patients?\b|clinical|surgery|surgical", re.I),
 'lit': re.compile(r"소설|작품|시인|문학|서사|작가|novel\b|poem|poetry|literary", re.I),
 'tour': re.compile(r"호텔|관광|외식|고객|종업원|hotel|touris\w*|hospitality|restaurant", re.I),
 'ling': re.compile(r"어휘|문법|화용|음운|형태소|학습자|vocabulary|grammar|linguistic", re.I),
 'law': re.compile(r"형법|형사소송법|대법원|판례|헌법재판소|검사|법원|피고인|criminal law|court"),
}
JUNK = {
 'cfp': re.compile(r"원고\s*모집|논문\s*모집|call for (papers|submissions)|투고\s*안내", re.I),
 'rules': re.compile(r"투고\s*규정|편집\s*규정|연구윤리\s*규정|심사\s*규정|논문\s*작성\s*요령|instructions for authors|author guidelines", re.I),
 'toc': re.compile(r"^\s*(목\s*차|차\s*례|contents)\s*$", re.I | re.M),
 'news': re.compile(r"학회\s*소식|학회\s*동정|회원\s*동정|편집\s*후기|발간사|권두언|축사|editorial board", re.I),
 'review': re.compile(r"서\s*평|book review|신간\s*소개", re.I),
 'errata': re.compile(r"정오표|erratum|corrigendum|retraction|철회", re.I),
}

def init(txpath):
    global TX, EXC, DOM
    TX = json.load(open(txpath))
    EXC = [compile_term(t) for t in TX['exclude']]
    DOM = {d: [(t, compile_term(t), w) for t, w in terms.items()] for d, terms in TX['domains'].items()}

def charstats(s):
    c = dict(hangul=0, jamo=0, latin=0, han=0, cyr=0, arab=0, otherL=0, digit=0, fffd=0, pua=0, ctrl=0, lat1=0, sym=0, nonspace=0)
    for ch in s:
        o = ord(ch)
        if ch.isspace(): continue
        c['nonspace'] += 1
        if 0xAC00 <= o <= 0xD7A3: c['hangul'] += 1
        elif o < 128:
            if ch.isalpha(): c['latin'] += 1
            elif ch.isdigit(): c['digit'] += 1
            elif o < 32: c['ctrl'] += 1
        elif 0x3130 <= o <= 0x318F or 0x1100 <= o <= 0x11FF: c['jamo'] += 1
        elif 0x4E00 <= o <= 0x9FFF: c['han'] += 1
        elif o == 0xFFFD: c['fffd'] += 1
        elif 0xE000 <= o <= 0xF8FF or o >= 0xF0000: c['pua'] += 1
        elif 0xC0 <= o <= 0xFF: c['lat1'] += 1; c['latin'] += 1
        elif 0x0400 <= o <= 0x04FF: c['cyr'] += 1
        elif 0x0600 <= o <= 0x06FF: c['arab'] += 1
        elif ch.isalpha(): c['otherL'] += 1
        elif ch.isdigit(): c['digit'] += 1
        else:
            cat = unicodedata.category(ch)
            if cat.startswith('C'): c['ctrl'] += 1
            else: c['sym'] += 1
    return c

def scan(rec):
    out = {'id': rec['id'], 'source': rec['source']}
    p = rec['path']
    t0 = time.time()
    try:
        out['size'] = os.path.getsize(p)
        with open(p, 'rb') as f: head = f.read(5)
        out['magic_pdf'] = head.startswith(b'%PDF')
        doc = pymupdf.open(p)
    except Exception as e:
        out['open_error'] = str(e)[:200]; return out
    try:
        out['encrypted'] = bool(doc.is_encrypted)
        if doc.needs_pass:
            out['open_error'] = 'needs_password'; return out
        n = doc.page_count; out['pages'] = n
        per = []; texts = []; img_low = 0
        for i in range(min(n, 400)):
            try:
                pg = doc.load_page(i); t = pg.get_text('text')
            except Exception:
                t = ''
            texts.append(t)
            nc = len(t.strip()); per.append(nc)
            if nc < 200:
                try:
                    if pg.get_images(): img_low += 1
                except Exception: pass
        doc.close()
    except Exception as e:
        out['open_error'] = 'extract:' + str(e)[:200]; return out
    full = '\n'.join(texts)
    out['chars'] = len(full)
    out['pages_low'] = sum(1 for x in per if x < 200)
    out['pages_lowimg'] = img_low
    out['median_cpp'] = sorted(per)[len(per)//2] if per else 0
    out.update(charstats(full))
    out['cid'] = full.count('(cid:')
    # hangul broken spacing indicator: single-hangul tokens ratio
    toks = re.findall(r"[가-힣]+", full[:200000])
    out['hg_tokens'] = len(toks); out['hg_single'] = sum(1 for t in toks if len(t) == 1)
    first = '\n'.join(texts[:3]); last = texts[-1] if texts else ''
    out['first_txt'] = first[:4000]; out['last_txt'] = last[:1500]
    fp = texts[0][:3000] if texts else ''
    out['junk'] = [k for k, r in JUNK.items() if r.search(fp)]
    # domain term density on full text (masked by global_exclude)
    m = full
    for e in EXC: m = e.sub(' ', m)
    dom = {}; dterms = {}; tc = {}
    for d, terms in DOM.items():
        s = 0.0; k = 0
        for t, pat, w in terms:
            c = len(pat.findall(m))
            if c: s += w * c; k += 1; tc[t] = c
        if s: dom[d] = s; dterms[d] = k
    out['ft_terms'] = tc; out['ft_dom'] = dom; out['ft_dterms'] = dterms
    out['neg'] = {k: len(r.findall(full)) for k, r in NEG.items()}
    out['secs'] = round(time.time() - t0, 2)
    return out

if __name__ == '__main__':
    lst, txp, outp = sys.argv[1:4]; W = int(sys.argv[4]) if len(sys.argv) > 4 else 48
    recs = [json.loads(l) for l in open(lst)]
    done = set()
    if os.path.exists(outp):
        for l in open(outp):
            try: done.add(json.loads(l)['id'])
            except Exception: pass
    recs = [r for r in recs if r['id'] not in done]
    recs.sort(key=lambda r: -os.path.getsize(r['path']) if os.path.exists(r['path']) else 0)
    print('todo', len(recs), flush=True)
    with Pool(W, initializer=init, initargs=(txp,), maxtasksperchild=200) as pool, open(outp, 'a') as f:
        for i, o in enumerate(pool.imap_unordered(scan, recs, chunksize=4)):
            f.write(json.dumps(o, ensure_ascii=False) + '\n')
            if i % 1000 == 0: print(i, time.strftime('%X'), flush=True); f.flush()
    print('done')
