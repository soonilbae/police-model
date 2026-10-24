"""029 중복 세부 — 번호 묶음 내부 정확 중복(문장·문단, 1/64 해시 부분공간), unscramble 문단의 번호 묶음 포함률, 어절 합(word_count 합)."""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_new_corpora_scan')
from sc import *
from multiprocessing import Pool
import p_029 as P

def work(p):
    g = P.group_of_label(p)
    d = load_json(p)
    sh = []; ph = []; wc = 0; nsent = 0; nlong = 0
    for para in d['paragraphs']:
        ts = [s.get('text') or '' for s in para['sentences']]
        for s in para['sentences']:
            wc += int(s.get('word_count') or 0); nsent += 1
        for t in ts:
            h = P.hsub(t)
            if h: sh.append((h, len(t) >= 20))
        h = P.hsub('\n'.join(ts))
        if h: ph.append(h)
    return g, sh, ph, wc, nsent

def main():
    labs = sorted(f'{P.ROOT}/{d}/{f}' for d in os.listdir(P.ROOT) if d[:3] in ('TL_', 'VL_') for f in os.listdir(f'{P.ROOT}/{d}') if '_TEXT_' in f)
    with Pool(96) as pool:
        R = pool.map(work, labs, chunksize=4)
    num_s = collections.Counter(); num_s_long = collections.Counter(); num_p = collections.Counter(); un_p = collections.Counter()
    wc = collections.Counter(); ns = collections.Counter(); split_s = collections.defaultdict(set)
    for g, sh, ph, w, n in R:
        wc[g[0]] += w; ns[g[0]] += n
        if g[0] == 'num':
            for h, lg in sh:
                num_s[h] += 1
                if lg: num_s_long[h] += 1
                split_s[h].add('V' if int(g[1]) <= 200 else 'T')
            num_p.update(ph)
        else: un_p.update(ph)
    ex = lambda c: sum(v - 1 for v in c.values() if v > 1)
    out = {'word_count_sum': dict(wc), 'sentences': dict(ns),
           'num_sentence_subspace': sum(num_s.values()), 'num_sentence_dup_extra': ex(num_s), 'num_sentence_dup_ratio': round(ex(num_s) / sum(num_s.values()), 4),
           'num_sentence20_subspace': sum(num_s_long.values()), 'num_sentence20_dup_extra': ex(num_s_long), 'num_sentence20_dup_ratio': round(ex(num_s_long) / max(1, sum(num_s_long.values())), 4),
           'num_paragraph_subspace': sum(num_p.values()), 'num_paragraph_dup_extra': ex(num_p), 'num_paragraph_dup_ratio': round(ex(num_p) / sum(num_p.values()), 4),
           'unscr_paragraph_subspace': sum(un_p.values()), 'unscr_paragraph_in_num': sum(v for h, v in un_p.items() if h in num_p),
           'num_sentence_text_in_both_splits(subspace)': sum(1 for v in split_s.values() if len(v) > 1),
           'top_dup_counts': sorted(num_s.values(), reverse=True)[:10]}
    json.dump(out, open(f'{OUT}/parts/aihub_books_dup.json', 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
