"""023 원천 xlsx 의 메타 열(발언자·의원ID·ISNI·발언순번·안건·회의일자)이 라벨 필드에 다 있나 + 문맥 split 겹침."""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_new_corpora_scan')
from sc import *
from multiprocessing import Pool
import p_023 as P

def chk(args):
    lp, sp = args
    L = load_json(lp); X = P.read_xlsx(sp); out = collections.Counter()
    q, a = X['rows'][0], X['rows'][1]
    s = lambda v: ws(str(v)) if v is not None else ''
    out['순번Q=question.tag'] += s(q[14]) == s(L['question'].get('tag'))
    out['순번A=answer.tag'] += s(a[14]) == s(L['answer'].get('tag'))
    out['의원ID=questioner_ID'] += s(q[12]) == s(L.get('questioner_ID'))
    out['ISNI=questioner_ISNI'] += s(q[13]) == s(L.get('questioner_ISNI'))
    out['발언자Q⊇questioner_name'] += bool(L.get('questioner_name')) and s(L.get('questioner_name')) in s(q[11])
    out['발언자A⊇answerer_name'] += bool(L.get('answerer_name')) and s(L.get('answerer_name')) in s(a[11])
    out['안건=agenda'] += s(q[10]) == s(L.get('agenda'))
    out['회의일자=date'] += s(q[9]) == s(L.get('date'))
    out['위원회=committee'] += s(q[6]) == s(L.get('committee_name'))
    out['n'] += 1
    ex = None if s(q[10]) == s(L.get('agenda')) else (s(q[10])[:120], s(L.get('agenda'))[:120])
    return out, ex, hsha(ws(L.get('context') or '')), L.get('conference_number')

def main():
    rows = members(P.ROOT); lab = {}; src = {}; sp = {}
    for r in rows:
        b = os.path.basename(r['path'])
        if b.startswith('SLAB_'): continue
        stem = re.sub(r'^(LAB|SRC)_', '', os.path.splitext(b)[0])
        (lab if r['kind'] == '라벨' else src)[stem] = r
    both = sorted(set(lab) & set(src))
    with Pool(64) as p:
        res = p.map(chk, [(f'{P.ROOT}/{lab[s]["path"]}', f'{P.ROOT}/{src[s]["path"]}') for s in both], chunksize=32)
    tot = collections.Counter(); exs = []
    hs = collections.defaultdict(set)
    for (c, ex, h, conf), s in zip(res, both):
        tot += c
        if ex and len(exs) < 3: exs.append(ex)
        hs[h].add(lab[s]['split'])
    out = {'meta_match': dict(tot), 'agenda_mismatch_examples': exs,
           'context_text_in_both_splits': sum(1 for v in hs.values() if len(v) > 1)}
    json.dump(out, open(f'{OUT}/parts/aihub_assembly_meta.json', 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
