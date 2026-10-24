"""음성 대조: kci_overlap 이 none·partial 로 둔 학술지 PDF(보고서 제외)의 앞 2쪽에, KCI 전체(모든 학술지·DOAJ 포함) 제목이 들어 있는지 본다. 읽기만.
제목 일치는 거짓 일치(각주·인용)도 있으므로 판정을 바꾸지 않고 사람이 볼 목록만 낸다 — 일치한 KCI 기록에 원문(ft_status ok)이 있는지 함께 적음.
usage: work/venvs/scan/bin/python -I none_check.py KCI_OVERLAP_TSV SRC_PLAIN_TEXT DB OUT_TSV
"""
import sys, csv, os, re, sqlite3, unicodedata
import fitz
N = lambda s: unicodedata.normalize('NFC', s or ''); KEEP = re.compile(r'[^0-9a-z가-힣]+'); norm = lambda s: KEEP.sub('', N(s).lower())
tsv, src, db, out = sys.argv[1:]
rows = [r for r in csv.DictReader(open(tsv, encoding='utf-8'), delimiter='\t') if r['verdict'] in ('none', 'partial') and r['group'] != '형사정책연구원_보고서']
txt = {}
for r in rows:
    d = fitz.open(os.path.join(src, r['group'], r['name'])); txt[r['name']] = norm(''.join(d[i].get_text() for i in range(min(2, d.page_count))))
con = sqlite3.connect(f'file:{db}?mode=ro&immutable=1', uri=True)
hits = {r['name']: [] for r in rows}
for i, t, j, y, ft in con.execute('select id, title, journal, year, ft_status from records where title is not null'):
    nt = norm(t)
    if len(nt) < 15: continue
    for r in rows:
        if nt in txt[r['name']]: hits[r['name']].append((len(nt), i, N(j), y, ft, N(t)))
with open(out, 'w', encoding='utf-8') as f:
    f.write('group\tname\tverdict\tpages\tn_title_hits\tlongest_hit_id\tjournal\tyear\tft_status\ttitle\n')
    for r in rows:
        h = sorted(hits[r['name']], reverse=True)
        b = h[0] if h else (0, '', '', '', '', '')
        f.write('\t'.join(map(str, [r['group'], r['name'], r['verdict'], r['pages'], len(h), b[1], b[2], b[3], b[4], b[5]])) + '\n')
print(open(out, encoding='utf-8').read())
