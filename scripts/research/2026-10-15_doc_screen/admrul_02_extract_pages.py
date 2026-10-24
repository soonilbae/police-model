"""Page-preserving extraction (D2-0019) for all HWP/HWPX (rhwp export-text --json, per-file 60 s timeout) and PDF (PyMuPDF worker).
Output: pages_out/{hwp,pdf}_NNNNN.ndjson, one record per file: {source, extractor, ok, error?, pageCount, pages:[{text, img?}], ...}."""
import os, sys, json, subprocess
from concurrent.futures import ThreadPoolExecutor
OUT = '/DATA/police-model/work/research/2026-10-15_doc_screen/admrul'
RHWP = '/DATA/police-model/work/tools/bin/rhwp'
PY = '/DATA/police-model/work/venvs/scan/bin/python'
W = '/DATA/police-model/scripts/research/2026-10-15_doc_screen/admrul_pdf_worker.py'
os.makedirs(f'{OUT}/pages_out', exist_ok=True)

def hwp_one(p):
    try:
        r = subprocess.run([RHWP, 'export-text', '--json', p], capture_output=True, text=True, timeout=60, cwd='/tmp')
        d = json.loads(r.stdout)
        if 'pages' in d:
            return {'source': p, 'extractor': 'rhwp', 'ok': True, 'pageCount': d.get('pageCount'),
                    'pages': [{'text': x.get('text') or ''} for x in sorted(d['pages'], key=lambda x: x.get('page', 0))]}
        return {'source': p, 'extractor': 'rhwp', 'ok': False, 'error': str(d.get('error'))[:300]}
    except subprocess.TimeoutExpired:
        return {'source': p, 'extractor': 'rhwp', 'ok': False, 'error': 'timeout(60s)'}
    except Exception as e:
        return {'source': p, 'extractor': 'rhwp', 'ok': False, 'error': ('bad output: ' + repr(e))[:300]}

def hwp_chunk(args):
    i, paths = args
    fn = f'{OUT}/pages_out/hwp_{i:05d}.ndjson'
    if os.path.exists(fn): return
    out = ''.join(json.dumps(hwp_one(p), ensure_ascii=False) + '\n' for p in paths)
    open(fn + '.tmp', 'w').write(out); os.rename(fn + '.tmp', fn)

def pdf_chunk(args):
    i, paths = args
    fn = f'{OUT}/pages_out/pdf_{i:05d}.ndjson'
    if os.path.exists(fn): return
    def run(ps, to):
        return subprocess.run([PY, '-I', W], input=''.join(p + '\n' for p in ps), capture_output=True, text=True, timeout=to, cwd='/tmp').stdout
    try:
        out = run(paths, 900)
        if len(out.splitlines()) < len(paths): raise RuntimeError
    except Exception:
        lines = []
        for p in paths:
            try:
                o = run([p], 90).strip()
                lines.append(o if o else json.dumps({'source': p, 'extractor': 'pymupdf', 'ok': False, 'error': 'no output'}))
            except subprocess.TimeoutExpired:
                lines.append(json.dumps({'source': p, 'extractor': 'pymupdf', 'ok': False, 'error': 'timeout(90s)'}))
        out = '\n'.join(lines) + '\n'
    open(fn + '.tmp', 'w').write(out); os.rename(fn + '.tmp', fn)

which = sys.argv[1]
lst = [l.rstrip('\n') for l in open(f'{OUT}/{which}_list.txt')]
CH = 100
chunks = list(enumerate(lst[i:i + CH] for i in range(0, len(lst), CH)))
with ThreadPoolExecutor(int(sys.argv[2])) as ex:
    for n, _ in enumerate(ex.map(hwp_chunk if which == 'hwp' else pdf_chunk, chunks)):
        if n % 100 == 0: print(which, n, len(chunks), flush=True)
print('done', which)
