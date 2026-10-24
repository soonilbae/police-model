"""경찰 학술지 PDF(원본 보관소)가 KCI(corpus/policecorpus/data — corpus.sqlite 메타 + pdf/kci 원문)에 이미 있는지 잰다. 읽기만.
판정 = 본문 쪽 단위 대조(판 2, 2026-10-23): 원천 PDF 의 모든 쪽을 3쪽 창으로 훑어, KCI 원문 PDF(경찰 분야 학술지 후보) 앞 3쪽의 5-gram 표본이
그 창에 60% 이상 들어 있으면 그 논문이 거기서 시작한다고 보고, KCI 메타의 쪽 범위(pages)만큼 원천 쪽을 「KCI 에 있음」으로 칠한다.
원천 쪽의 80% 이상이 칠해지면 overlap(겹침 — CPT 에서 KCI 쪽만 씀; 60쪽 이하 한 편 PDF 는 50% 이상이면 overlap_single), 20% 이하면 none(반입), 그 사이 partial(반입하고 표시).
(판 1 의 제목 포함 대조는 각주·참고문헌의 다른 논문 제목에 걸려 거짓 일치가 많았고, 한 권 통째 PDF(호 단위)를 못 다뤄서 바꿈 — 제목·DOI·저자는 보조 열로만.)
글자층이 거의 없는 PDF(쪽당 공백 제외 200자 미만)는 no_text(잴 수 없음 — 반입하고 표시). 파일 sha256 = KCI ft_sha256 이면 overlap_hash.
usage: work/venvs/scan/bin/python -I kci_overlap.py SRC_PLAIN_TEXT DB KCI_PDF_ROOT OUT_DIR GROUP...
"""
import sys, os, re, json, hashlib, sqlite3, unicodedata, collections, ast, time, zlib
import fitz  # PyMuPDF (scan venv)

N = lambda s: unicodedata.normalize('NFC', s or '')
KEEP = re.compile(r'[^0-9a-z가-힣]+')
def norm(s): return KEEP.sub('', N(s).lower())
DOI = re.compile(r'10\.\d{4,9}/[^\s\]\)>,;"\'〉」]+', re.I)
POLICE_JOURNAL = re.compile(r'경찰|치안|형사정책|범죄|교정|피해자|공안|형사법|보호관찰|소년')
K, MOD, STOP_DF, WIN, HIT, COVER_HI, COVER_LO = 5, 16, 50, 3, 0.6, 0.8, 0.2
SINGLE_MAX_PAGES, SINGLE_MIN_COVER = 60, 0.5   # 논문 한 편 PDF(60쪽 이하): KCI 논문이 절반 이상 칠하면 같은 논문 — 앞에 학술지 표지·목차 4~6쪽, 뒤에 영문 초록이 붙어 KCI 쪽 범위 밖이라 80% 에 못 미침

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()
def samp(s):
    s = norm(s)
    return {h for h in (zlib.crc32(s[i:i + K].encode()) for i in range(max(0, len(s) - K + 1))) if h % MOD == 0}
def read_pages(p, n=None):
    try:
        d = fitz.open(p)
        m = d.page_count if n is None else min(n, d.page_count)
        return d.page_count, d.metadata or {}, [d[i].get_text() for i in range(m)]
    except Exception as e:
        return -1, {'error': str(e)}, []
def lst(v):
    if isinstance(v, list): return v
    try: x = ast.literal_eval(v or '[]'); return x if isinstance(x, list) else []
    except Exception: return []
def span(pages):
    m = re.match(r'\s*(\d+)\s*[-~–]\s*(\d+)', str(pages or ''))
    return max(1, int(m.group(2)) - int(m.group(1)) + 1) if m and int(m.group(2)) >= int(m.group(1)) else None

src_root, db, kci_root, out, *groups = sys.argv[1:]
os.makedirs(out, exist_ok=True)
t0 = time.time(); log = lambda *a: print(*a, round(time.time() - t0), 's', file=sys.stderr, flush=True)
con = sqlite3.connect(f'file:{db}?mode=ro&immutable=1', uri=True)
sha_map = collections.defaultdict(list)
for i, s in con.execute("select id, ft_sha256 from records where ft_sha256 is not null"): sha_map[s].append(i)
cands = {}
for row in con.execute("select id, title, journal, year, doi, ft_status, ft_path, selected, journal_tier, meta from records where source='kci' and journal is not null"):
    if not POLICE_JOURNAL.search(row[2] or ''): continue
    m = json.loads(row[9])
    cands[row[0]] = dict(id=row[0], title=N(row[1]), journal=N(row[2]), year=row[3], doi=(row[4] or '').lower(), ft_status=row[5], ft_path=row[6],
                         selected=row[7], journal_tier=row[8], authors=[N(a) for a in lst(m.get('authors'))], pages=m.get('pages'), span=span(m.get('pages')))
def kci_pdf(c):
    if not c.get('ft_path'): return None
    p = os.path.join(kci_root, c['ft_path'].split('/pdf/kci/')[-1])
    return p if os.path.isfile(p) else None
log('candidates', len(cands))
# KCI 쪽 — 원문 PDF 가 있는 후보의 앞 3쪽 표본 shingle 역색인
ksh, inv = {}, collections.defaultdict(list)
pool = sorted(cid for cid, c in cands.items() if c['ft_status'] == 'ok' and kci_pdf(c))
for k, cid in enumerate(pool):
    _, _, t = read_pages(kci_pdf(cands[cid]), 3)
    s = samp(''.join(t))
    if len(s) < 40: continue                      # 글자가 너무 적은 KCI 원문은 대조에 쓰지 않음(거짓 일치 방지)
    ksh[cid] = s
    for h in s: inv[h].append(cid)
    if k % 2000 == 0: log(' kci pool', k, len(pool))
stop = {h for h, v in inv.items() if len(v) > STOP_DF}
log('kci indexed', len(ksh), 'stop shingles', len(stop))

docs = []
for g in groups:
    gd = [e for e in os.listdir(src_root) if N(e) == g][0]
    for e in sorted(os.listdir(os.path.join(src_root, gd))):
        p = os.path.join(src_root, gd, e)
        npg, meta, pages = read_pages(p)
        chars = sum(len(norm(t)) for t in pages)
        psh = [samp(t) - stop for t in pages]
        found, covered = {}, set()
        for i in range(len(pages)):
            w = set().union(*psh[i:i + WIN])
            cnt = collections.Counter(c for h in w for c in inv.get(h, ()))
            for cid, n in cnt.most_common(5):
                sc = n / len(ksh[cid] - stop) if ksh[cid] - stop else 0
                if sc >= HIT and (cid not in found or sc > found[cid][1]): found[cid] = (i, sc)
        for cid, (i, sc) in found.items():
            sp = cands[cid]['span'] or 3
            covered.update(range(i, min(len(pages), i + sp)))
        cov = len(covered) / max(1, len(pages))
        rng, cs = [], sorted(covered)
        for x in cs:
            if rng and x == rng[-1][1] + 1: rng[-1][1] = x
            else: rng.append([x, x])
        covered_pages = ','.join(f'{a + 1}-{b + 1}' for a, b in rng)   # 1부터 센 쪽 번호
        head = ''.join(pages[:3])
        dois = sorted({d.rstrip('.').lower() for d in DOI.findall(head + ' ' + json.dumps(meta, ensure_ascii=False))})
        s256 = sha(p)
        hit_hash = [x for x in sha_map.get(s256, [])]
        best = max(found.items(), key=lambda kv: kv[1][1])[0] if found else None
        if hit_hash: v = 'overlap_hash'
        elif npg <= 0 or chars / max(1, npg) < 200: v = 'no_text'
        elif cov >= COVER_HI: v = 'overlap'
        elif npg <= SINGLE_MAX_PAGES and found and cov >= SINGLE_MIN_COVER: v = 'overlap_single'
        elif cov <= COVER_LO: v = 'none'
        else: v = 'partial'
        b = cands.get(best, {}) if best else {}
        t2 = norm(''.join(pages[:2]))
        docs.append(dict(group=g, name=N(e), size=os.path.getsize(p), sha256=s256, pages=npg, chars_per_page=round(chars / max(1, npg)),
                         verdict=v, page_coverage=round(cov, 4), kci_covered_pages=covered_pages, kci_articles_found=len(found),
                         kci_articles=';'.join(f"{cid.split('/')[-1]}@p{found[cid][0] + 1}:{found[cid][1]:.2f}" for cid in sorted(found, key=lambda c: found[c][0])[:60]),
                         best_kci_id=best or '', best_kci_journal=b.get('journal', ''), best_kci_year=b.get('year', ''), best_kci_title=b.get('title', ''),
                         best_kci_pages=b.get('pages', ''), best_kci_selected=b.get('selected', ''), best_kci_tier=b.get('journal_tier', ''),
                         best_doi_in_pdf=bool(b and b.get('doi') and b['doi'] in dois), best_title_in_pdf=bool(b and len(norm(b.get('title'))) >= 10 and norm(b['title']) in t2),
                         best_author_in_pdf=bool(b and any(norm(a) and norm(a) in t2 for a in b.get('authors', []))),
                         found_selected=sum(1 for c in found if cands[c]['selected']), pdf_dois=';'.join(dois), pdf_title=N(meta.get('title', ''))))
    log('group done', g)
cols = list(docs[0])
with open(os.path.join(out, 'kci_overlap.tsv'), 'w', encoding='utf-8') as f:
    f.write('\t'.join(cols) + '\n')
    for d in docs: f.write('\t'.join(str(d[c]).replace('\t', ' ').replace('\n', ' ') for c in cols) + '\n')
C = collections.Counter
summ = dict(method='쪽 단위 본문 대조(판 2)', params=dict(shingle=K, sample_mod=MOD, stop_df=STOP_DF, window_pages=WIN, hit=HIT, cover_overlap=COVER_HI, cover_none=COVER_LO, single_max_pages=SINGLE_MAX_PAGES, single_min_cover=SINGLE_MIN_COVER),
            docs=len(docs), seconds=round(time.time() - t0), kci_candidates=len(cands), kci_pool_with_fulltext=len(pool), kci_indexed=len(ksh),
            total=dict(C(d['verdict'] for d in docs)),
            by_group={g: dict(C(d['verdict'] for d in docs if d['group'] == g)) for g in groups},
            pages_by_group={g: dict(total=sum(max(0, d['pages']) for d in docs if d['group'] == g),
                                    overlap=sum(max(0, d['pages']) for d in docs if d['group'] == g and d['verdict'].startswith('overlap'))) for g in groups},
            overlap_best_selected=dict(C(str(d['best_kci_selected']) for d in docs if d['verdict'].startswith('overlap'))),
            overlap_best_tier=dict(C(str(d['best_kci_tier']) for d in docs if d['verdict'].startswith('overlap'))),
            overlap_meta_support=dict(doi=sum(d['best_doi_in_pdf'] for d in docs if d['verdict'].startswith('overlap')), title=sum(d['best_title_in_pdf'] for d in docs if d['verdict'].startswith('overlap')),
                                      author=sum(d['best_author_in_pdf'] for d in docs if d['verdict'].startswith('overlap')), pdf_meta_title=sum(bool(d['best_kci_title']) and norm(d['best_kci_title'])[:12] in norm(d['pdf_title']) for d in docs if d['verdict'].startswith('overlap'))),
            same_bytes_within_source=sum(n - 1 for n in C(d['sha256'] for d in docs).values() if n > 1))
json.dump(summ, open(os.path.join(out, 'kci_overlap_summary.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(summ, ensure_ascii=False, indent=1))
