"""말뭉치(TS_01/VS_01) 전수 1회 통과: 레코드마다 메타·길이·해시·패턴 → rows/*.tsv, MinHash 서명 → sig/*.npy.
사용: python3 -I c1_corpus_pass.py  (48 프로세스, 수 분)"""
import sys, os, json, re, zlib, unicodedata, hashlib
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import *
import numpy as np
from concurrent.futures import ProcessPoolExecutor

ROWS = f'{OUT}/rows'; SIG = f'{OUT}/sig'
NPERM = 32
_rng = np.random.default_rng(20261017)
P = np.uint64((1 << 61) - 1)
A = _rng.integers(1, (1 << 61) - 1, NPERM, dtype=np.uint64)
B = _rng.integers(0, (1 << 61) - 1, NPERM, dtype=np.uint64)

CASE = re.compile(r'(?<![\d가-힣])((?:19|20)\d{2}|\d{2})\s?(도|노|고합|고단|다|나|가합|가단|두|누|구합|구단|헌마|헌바|헌가|헌라|후|허|모|재도|재다)\s?(\d{1,6})(?![\d가-힣])')
LAWCITE = re.compile(r'[가-힣]{2,}법(?:\s?시행령|\s?시행규칙)?\s?제\s?\d+\s?조')
LAWQ = re.compile(r'「[^」\n]{1,40}(?:법|법률|령|규칙|규정)」')
POLICE = re.compile(r'경찰|치안|파출소|지구대|112\s?신고|검거|피의자|범죄|수사기관|형사사건')
SAFETY = re.compile(r'재난|소방|화재|교통사고|구조대|안전사고|실종|가정폭력|성폭력|학교폭력|보이스피싱|마약')
JAMO = re.compile(r'[ᄀ-ᇿ]')
HANGUL = re.compile(r'[가-힣]')
LOOSE = re.compile(r'[^0-9A-Za-z가-힣]+')

def mh(words):
    if len(words) < 3:
        sh = [' '.join(words)] if words else ['']
    else:
        sh = [' '.join(words[i:i+3]) for i in range(len(words) - 2)]
    h = np.fromiter((zlib.crc32(s.encode('utf-8')) for s in set(sh)), dtype=np.uint64)
    v = (h[:, None] * A[None, :] + B[None, :]) % P
    return v.min(axis=0).astype(np.uint64) & np.uint64(0xffffffff)

def clean(s):
    return (s or '').replace('\t', ' ').replace('\n', ' ').replace('\r', ' ')[:120]

def one(t):
    d, f, p = t
    j = json.load(open(p, encoding='utf-8'))
    di = j['dataset_info']
    split = d[:2]; style = 'SL' if '구어체' in d else 'WL'; sl = d.split('_')[-1]
    at, ai = di.get('augmentation_type'), di.get('augmentation_id')
    out = []; sigs = []
    for r in j['data_info']:
        c = r['contents'] or ''
        words = c.split()
        neoj = len(words)
        hw = [w for w in words if HANGUL.search(w)]
        avg_hw = (sum(len(w) for w in hw) / len(hw)) if hw else 0
        cat = r.get('data_category') or {}
        cases = CASE.findall(c)
        rows = [split, style, sl, f, at, str(ai), r['data_id'], clean(r.get('data_file')), clean(r.get('data_source')),
                clean(r.get('data_title')), clean(r.get('data_institution')), clean(r.get('data_ccl')),
                clean(cat.get('main')), clean(cat.get('middle')), clean(cat.get('sub')),
                clean(str(r.get('data_year'))), clean(str(r.get('collected_date'))), clean(r.get('data_type')),
                str(r.get('data_count')), str(len(c)), str(neoj), str(len(HANGUL.findall(c))), str(len(JAMO.findall(c))),
                f'{avg_hw:.2f}',
                hashlib.blake2b(c.encode('utf-8'), digest_size=8).hexdigest(),
                hashlib.blake2b(' '.join(words).encode('utf-8'), digest_size=8).hexdigest(),
                hashlib.blake2b(LOOSE.sub('', unicodedata.normalize('NFC', c)).encode('utf-8'), digest_size=8).hexdigest(),
                str(len(cases)), ';'.join(sorted({''.join(x) for x in cases}))[:300],
                str(len(LAWCITE.findall(c))), str(len(LAWQ.findall(c))),
                str(len(POLICE.findall(c))), str(len(SAFETY.findall(c))),
                clean(json.dumps(r.get('data_author'), ensure_ascii=False))[:60]]
        out.append('\t'.join(rows))
        sigs.append(mh(words))
    name = f'{d}__{f[:-5]}'
    with open(f'{ROWS}/{name}.tsv', 'w', encoding='utf-8') as fo:
        fo.write('\n'.join(out) + '\n')
    np.save(f'{SIG}/{name}.npy', np.stack(sigs).astype(np.uint32))
    return name, len(out)

COLS = ['split', 'style', 'sl', 'file', 'aug_type', 'aug_id', 'data_id', 'data_file', 'data_source', 'title', 'inst', 'ccl',
        'main', 'middle', 'sub', 'year', 'collected', 'dtype', 'data_count', 'n_chars', 'n_eoj', 'n_hangul', 'n_jamo', 'avg_hw',
        'h_raw', 'h_ws', 'h_loose', 'n_case', 'cases', 'n_lawcite', 'n_lawq', 'n_police', 'n_safety', 'author']

if __name__ == '__main__':
    os.makedirs(ROWS, exist_ok=True); os.makedirs(SIG, exist_ok=True)
    files = corpus_files()
    files.sort(key=lambda t: -os.path.getsize(t[2]))
    with ProcessPoolExecutor(56) as ex:
        res = list(ex.map(one, files))
    json.dump({'cols': COLS, 'files': res, 'total': sum(n for _, n in res)}, open(f'{PARTS}/c1_index.json', 'w'), ensure_ascii=False)
    print(len(res), sum(n for _, n in res))
