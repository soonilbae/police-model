import json, glob, io, re, zstandard, unicodedata
from collections import Counter, defaultdict
rows = [json.loads(l) for l in open('/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl')]
nf = lambda s: unicodedata.normalize('NFC', s)
def lk(n): return re.sub(r'\s+', '', nf(n)).translate(str.maketrans({'·': 'ㆍ', '・': 'ㆍ', '‧': 'ㆍ', '∙': 'ㆍ'}))
need = defaultdict(set)
for r in rows:
    for k in set(r['sk']['offense_keys']) | set(r['sk']['articles']):
        need[k.split('|')[0]].add(k)
laws = defaultdict(list)  # name -> [(id, kind, artdates{art:[dates]})]
for f in sorted(glob.glob('/DATA/police-model/output/prep/law-clean/5d7fc3014a2d/documents/*.jsonl.zst')):
    with open(f, 'rb') as fh:
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding='utf-8'):
            d = json.loads(l)
            src = d['metadata'].get('src') or {}
            nm = lk(src.get('법령명_한글') or '')
            if nm not in need: continue
            ad = defaultdict(list)
            for t in d['metadata'].get('amend_tags') or []:
                a = (t.get('anchor') or '').split(' ')[0]
                for y, m, dd in re.findall(r'((?:19|20)\d{2})\s*[.년]\s*(\d{1,2})\s*[.월]\s*(\d{1,2})', t.get('tag') or ''):
                    ad[a].append(int(f'{int(y):04d}{int(m):02d}{int(dd):02d}'))
            # 본문 내 태그
            arts = {}
            for m in re.finditer(r'(?m)^##[ \t]*(제\s*\d+\s*조(?:\s*의\s*\d+)?)', d['text']):
                arts[re.sub(r'\s+', '', m.group(1))] = 1
            laws[nm].append((d['id'], d['metadata'].get('doc_kind'), ad, arts, len(d['text'])))
print('laws found', len(laws), 'needed', len(need))
miss = set(need) - set(laws)
print('법령 문서 없음:', {m: sorted(need[m]) for m in miss})
multi = {n: [(x[0], x[1]) for x in v] for n, v in laws.items() if len(v) > 1}
print('같은 이름 여러 문서:', len(multi), list(multi.items())[:5])
bad = []
cnt = Counter()
for r in rows:
    sk = r['sk']; dec = sk['decided']
    exp = []
    for k in sk['offense_keys']:
        nm, art = k.split('|')
        docs = [x for x in laws.get(nm, []) if not str(x[1] or '').endswith('addenda')]
        if not docs: exp.append(k); continue
        d = max(docs, key=lambda x: x[0])
        if any(x > dec for x in d[2].get(art, [])): exp.append(k)
    got = sk['revised_since']
    cnt['docs'] += 1
    if set(exp) != set(got):
        bad.append((r['id'], dec, 'exp', exp, 'got', got))
    cnt['has_rev'] += bool(got)
print(cnt)
for b in bad: print(b)
# offense_keys vs articles: offense_keys not in articles / articles never in offense_keys
c2 = Counter()
for r in rows:
    sk = r['sk']
    c2['ok_not_in_articles'] += any(k not in sk['articles'] for k in sk['offense_keys'])
    c2['no_offense_keys'] += not sk['offense_keys']
    c2['no_offenses'] += not sk['offenses']
    c2['len_off_ne_rows'] += len(sk['offenses']) != len(set(sk['offenses']))
print(c2)
print('--- articles(전체) 중 개정 뒤인데 revised_since 에 없는 것')
cc = Counter()
for r in rows:
    sk = r['sk']; dec = sk['decided']
    for k in sk['articles']:
        nm, art = k.split('|')
        if k in sk['revised_since'] or k in sk['old_law']: continue
        docs_ = [x for x in laws.get(nm, []) if not str(x[1] or '').endswith('addenda')]
        if not docs_: continue
        d = max(docs_, key=lambda x: x[0])
        if any(x > dec for x in d[2].get(art, [])):
            cc[k] += 1
            if not sk['offense_keys']: print('NOKEYS-DOC', r['id'], k)
print(cc.most_common(15))
print('--- 소추조건 키 개정 점검')
bad2 = []
for r in rows:
    sk = r['sk']; dec = sk['decided']
    for p in sk['prosecution']:
        nm, art = p['key'].split('|')
        docs_ = [x for x in laws.get(nm, []) if not str(x[1] or '').endswith('addenda')]
        d = max(docs_, key=lambda x: x[0])
        ds = d[2].get(art, [])
        if any(x > dec for x in ds): bad2.append((r['id'], p['key'], dec, ds))
print('소추조건 있는데 그 조가 선고 뒤 개정', len(bad2), bad2[:5])
# max_years 키 개정
bad3 = []
for r in rows:
    sk = r['sk']; dec = sk['decided']
    if sk['max_phrase']:
        nm, art = sk['max_phrase']['key'].split('|')
        docs_ = [x for x in laws.get(nm, []) if not str(x[1] or '').endswith('addenda')]
        d = max(docs_, key=lambda x: x[0]); ds = d[2].get(art, [])
        if any(x > dec for x in ds): bad3.append((r['id'], sk['max_phrase']['key'], dec, ds))
print('법정형 있는데 그 조가 선고 뒤 개정', len(bad3), bad3[:5])
