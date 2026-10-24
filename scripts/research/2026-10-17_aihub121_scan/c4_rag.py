"""RaG 데이터(Other/RaG 데이터) ↔ 말뭉치 관계. 문서마다 data_file·기관·청크 이어붙인 본문 해시 → 말뭉치 원본/증강과 대조. 산출 parts/c4_rag.json"""
import sys, os, json, re, collections, hashlib, unicodedata
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import *
from load import load_rows
from concurrent.futures import ProcessPoolExecutor
RAG = f'{ROOT}/Other/RaG 데이터'
LOOSE = re.compile(r'[^0-9A-Za-z가-힣]+')
def lh(s): return hashlib.blake2b(LOOSE.sub('', unicodedata.normalize('NFC', s)).encode('utf-8'), digest_size=8).hexdigest()
def one(p):
    j = json.load(open(p, encoding='utf-8'))
    top = type(j).__name__
    docs = j if isinstance(j, list) else j.get('data_info', j.get('data', []))
    out = []
    for d in docs:
        cs = d.get('contents') or []
        txt = ''.join(c.get('text', '') for c in cs)
        out.append((d.get('id'), d.get('data_file'), d.get('data_institution'), d.get('data_ccl'), len(cs), lh(txt), lh(cs[0]['text'][:300]) if cs else '', len(txt),
                    (d.get('data_category') or {}).get('main')))
    return os.path.relpath(p, RAG), top, (list(j.keys()) if isinstance(j, dict) else None), out
if __name__ == '__main__':
    files = []
    for dp, dn, fn in os.walk(RAG):
        files += [f'{dp}/{f}' for f in fn if f.endswith('.json')]
    with ProcessPoolExecutor(40) as ex:
        rs = list(ex.map(one, sorted(files)))
    docs = [x for r in rs for x in r[3]]
    df = load_rows()
    o = df[df.aug_type == 'None']
    df_set = dict(zip(df.data_file, df.aug_type))
    o_files = set(o.data_file); all_files = set(df.data_file)
    o_loose = set(o.h_loose); a_loose = set(df[df.aug_type != 'None'].h_loose)
    res = {'files': len(rs), 'top_types': collections.Counter(r[1] for r in rs).most_common(), 'top_keys': collections.Counter(str(r[2]) for r in rs).most_common(3),
           'docs': len(docs), 'chunks': sum(x[4] for x in docs),
           'inst': collections.Counter(x[2] for x in docs).most_common(), 'ccl': collections.Counter(x[3] for x in docs).most_common(),
           'main': collections.Counter(x[8] for x in docs).most_common(),
           'data_file_in_corpus_any': sum(1 for x in docs if x[1] in all_files), 'data_file_in_corpus_original': sum(1 for x in docs if x[1] in o_files),
           'fulltext_eq_corpus_original(loose)': sum(1 for x in docs if x[5] in o_loose), 'fulltext_eq_corpus_augmented(loose)': sum(1 for x in docs if x[5] in a_loose),
           'rag_chars': sum(x[7] for x in docs)}
    # 말뭉치 원본 본문이 RAG 본문의 접두인가(잘림) — 표본
    # 기관별: RAG 문서가 말뭉치 원본 문서 수의 몇 %
    ri = collections.Counter(x[2] for x in docs); oi = o.groupby('inst').size().to_dict()
    res['rag_vs_corpus_original_by_inst'] = {k: [v, oi.get(k, 0)] for k, v in ri.most_common()}
    # 같은 data_file 로 이어지는 쌍에서 길이 비
    olen = dict(zip(o.data_file, o.n_chars))
    ratios = sorted(x[7] / olen[x[1]] for x in docs if x[1] in olen and olen[x[1]])
    res['len_ratio_rag_over_corpus_original'] = {str(q): round(ratios[int(q * (len(ratios) - 1))], 3) for q in (0.1, 0.5, 0.9)} if ratios else None
    dump('c4_rag.json', res)
    print(json.dumps(res, ensure_ascii=False, indent=1))
