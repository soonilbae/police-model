"""022 원문이 016 행정 MRC 지문·023 국회 회의록 context 와 겹치는가 — 문장 해시(공백 정규화, 25자 이상) 대조. 읽기 전용."""
import sys, glob; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan')
from sc import *
from concurrent.futures import ProcessPoolExecutor
R = ROOT['aihub_summary_report']
SPLIT = re.compile(r'(?<=[.?!])\s+|\n|(?<=다\.)')

def shash(text):
    out = set()
    for x in SPLIT.split(text or ''):
        x = ws(x)
        if len(x) >= 25: out.add(hashlib.md5(x.encode()).digest()[:8])
    return out

def f016(p):
    d = load_json(p); s = set(); titles = []
    for doc in d['data']:
        titles.append((doc.get('doc_title'), doc.get('doc_source')))
        for para in doc.get('paragraphs', []):
            s |= shash(para.get('context', ''))
    return s, titles

def f023(p):
    try: d = load_json(p)
    except Exception: return set()
    return shash(d.get('context', '') if isinstance(d, dict) else '')

def f022(p):
    d = load_json(p)
    return (d['Meta(Acqusition)']['doc_type'], d['Meta(Acqusition)']['doc_id'], d['Meta(Acqusition)'].get('doc_name'), shash(d['Meta(Refine)']['passage']))

def main():
    s016 = set(); t016 = []
    with ProcessPoolExecutor(12) as ex:
        for s, t in ex.map(f016, sorted(glob.glob(f'{CORPUS}/policecorpus/행정_문서_대상_기계독해_데이터/*.json'))):
            s016 |= s; t016 += t
    labs = glob.glob(f'{CORPUS}/replay/국회_회의록_기반_지식검색_데이터/LAB_*.json')
    s023 = set()
    with ProcessPoolExecutor(48) as ex:
        for s in ex.map(f023, labs, chunksize=500): s023 |= s
    files = [f'{R}/{r["path"]}' for r in members(R) if r['kind'] == '라벨']
    with ProcessPoolExecutor(48) as ex:
        res = list(ex.map(f022, files, chunksize=500))
    out = {'s016_sent': len(s016), 's023_sent': len(s023), '016_docs': len(t016)}
    for name, S in (('016', s016), ('023', s023)):
        any_ = collections.Counter(); half = collections.Counter(); tot = collections.Counter(); docs_any = collections.defaultdict(set)
        for t, did, dn, hs in res:
            tot[t] += 1
            if not hs: continue
            k = len(hs & S)
            if k: any_[t] += 1; docs_any[t].add(did)
            if k / len(hs) >= 0.5: half[t] += 1
        out[f'vs{name}'] = {t: {'passages': tot[t], 'any_sentence': any_[t], 'half_sentences': half[t], 'docs_any': len(docs_any[t])} for t in tot}
    # 제목 대조: 016 doc_title vs 022 briefing doc_name(확장자 제거)
    norm = lambda s: re.sub(r'[\s"\'“”‘’「」『』\[\]()·.,!?~\-]', '', s or '')
    t16 = collections.Counter(norm(t) for t, _ in t016)
    names = {}
    for t, did, dn, hs in res: names[did] = (t, norm(re.sub(r'\.(hwp|hwpx|pdf|docx?|csv|txt)$', '', dn or '')))
    out['title_match_by_type'] = dict(collections.Counter(t for t, n in names.values() if n and n in t16))
    out['016_doc_source_top'] = top(collections.Counter(s for _, s in t016), 15)
    write_part('022_overlap', out)
    print(json.dumps(out, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
