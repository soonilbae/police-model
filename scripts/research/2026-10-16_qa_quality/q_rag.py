"""RAG 합성 QA 표본 500 품질. 사용: q_rag.py <rag_dir>"""
import sys, os, re, collections, random, zlib
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc import *
rdir = sys.argv[1]
files = sorted(f for f in os.listdir(rdir) if f.endswith('.json'))
def work(fn):
    d = load_json(os.path.join(rdir, fn)); r = random.Random(zlib.crc32(fn.encode()) ^ SEED)
    n = 0; res = []; k = 30
    for doc in d:
        cat = (doc.get('data_category') or {}).get('main')
        for c in doc.get('contents') or []:
            for qa in c.get('QA') or []:
                n += 1
                item = dict(file=fn, title=doc.get('data_title'), cat=cat, inst=doc.get('data_institution'), q=qa.get('question') or '', a=qa.get('answer') or '', ctx=c.get('text') or '')
                if len(res) < k: res.append(item)
                else:
                    j = r.randrange(n)
                    if j < k: res[j] = item
    return fn, n, res
if __name__ == '__main__':
    with Pool(40) as p: got = p.map(work, files)
    tot = sum(n for _, n, _ in got)
    rr = random.Random(SEED); S = []
    # 파일 QA 수 비례 배분
    for fn, n, res in got:
        k = max(1, round(500 * n / tot)); S += rr.sample(res, min(k, len(res)))
    S = rr.sample(S, min(500, len(S)))
    o = {'population_qas': tot, 'sample': len(S)}
    o['by_style'] = collections.Counter(x['file'][:2] for x in S).most_common()
    o['answer_token_coverage'] = dist([answer_token_coverage(x['a'], x['ctx']) for x in S])
    o['answer_char4'] = dist([char4_overlap(x['a'], x['ctx']) for x in S])
    o['char4_lt_0.3'] = frac(sum(1 for x in S if (char4_overlap(x['a'], x['ctx']) or 0) < 0.3), len(S))
    o['entity_grounding'] = dist([entity_grounding(x['a'], x['ctx']) for x in S])
    fl = [ctx_flags(x['q']) for x in S]
    o['ctx_any'] = frac(sum(1 for f in fl if f), len(S))
    o['doc_specific_question'] = frac(sum(1 for x in S if re.search(r'(이 문서|위 문서|본문|이 글|위 글|이번|해당 회의|이 회의|본 회의|이 법|본 법|이 조례)', x['q'])), len(S))
    o['closed_book_lenient'] = frac(sum(1 for x in S if closed_book_ok(x['q'])), len(S))
    o['echo_ge_0.8'] = frac(ge([echo_ratio(x['q'], x['a']) for x in S], 0.8), len(S))
    o['answer_len'] = dist([len(x['a']) for x in S])
    o['opinion_markers'] = frac(sum(1 for x in S if re.search(r'(중요합니다|필요합니다|바람직합니다|생각됩니다|것으로 보입니다|할 수 있습니다)\.?\s*$', x['a'])), len(S))
    o['police_kw'] = frac(sum(1 for x in S if POLICE_KW.search(x['q'] + x['a'])), len(S))
    o['category'] = collections.Counter(x['cat'] for x in S).most_common(10)
    flagged = [x for x in S if (char4_overlap(x['a'], x['ctx']) or 0) < 0.3]
    rv = []
    for pick, x in pick_review(S, flagged):
        rv.append({'source': 'rag', 'pick': pick, 'file': x['file'], 'title': x['title'], 'category': x['cat'], 'question': x['q'], 'answer': x['a'], 'chunk_head': cut(x['ctx'], 900),
                   'metrics': {'char4': char4_overlap(x['a'], x['ctx']), 'cov': answer_token_coverage(x['a'], x['ctx'])}})
    write_review('rag', rv); write_part('rag', o); print('done', tot)
