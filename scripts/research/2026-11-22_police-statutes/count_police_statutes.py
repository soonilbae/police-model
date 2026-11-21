"""법령 조문 과제(law-sft 승인 판) 가운데 경찰 출제 법령 과제 수 세기 (읽기만).

경찰 출제 법령 = A(원천 소관부처 칸에 경찰청 — pbench·trainset 과 같은 판정) ∪ B(2022~2025 기출 문항에 이름이 나온 법령).
기출 글은 출력·파일에 옮기지 않고 법령 이름과 수만 낸다. 2026 봉인(경찰시험_held-out)은 열지 않는다.
사용: python3 -I count_police_statutes.py <출력디렉터리>
"""
import glob, io, json, re, sys, unicodedata, collections
import zstandard

ROOT = '/DATA/police-model'
LAW_CLEAN = ROOT + '/output/prep/law-clean/5d7fc3014a2d/documents/*.jsonl.zst'
LAW_SFT = ROOT + '/output/trainset/law-sft/8ddd0104b1fc/records/*.jsonl.zst'
EXAM = ROOT + '/corpus/polqa/경찰시험/*/*.json'      # 경찰시험_held-out(2026) 은 열지 않음
POLICE_MIN = '경찰청'


def norm(s):
    s = unicodedata.normalize('NFKC', s)
    s = s.replace('ㆍ', '·').replace('‧', '·').replace('・', '·')
    return re.sub(r'\s+', '', s)


def jl(pattern):
    dec = zstandard.ZstdDecompressor()
    for p in sorted(glob.glob(pattern)):
        with open(p, 'rb') as f:
            for line in io.TextIOWrapper(dec.stream_reader(f), encoding='utf-8'):
                yield json.loads(line)


def load_laws():
    docs = {}
    for o in jl(LAW_CLEAN):
        if o['metadata'].get('doc_kind') != 'law_main':
            continue
        s = o['metadata']['src']
        docs[o['id']] = dict(name=s['법령명_한글'], abbr=s.get('법령명약칭') or '',
                             min=[x.strip() for x in (s.get('소관부처') or '').split(',') if x.strip()],
                             kind=s.get('법종구분'))
    return docs


def load_exam_units():
    units = []
    for p in sorted(glob.glob(EXAM)):
        t = open(p, encoding='utf-8').read()
        for ch in t.split('"Code":')[1:]:
            subj = re.search(r'"Subject":\s*"([^"]*)"', ch)
            parts = []
            for k in ('Question', 'Context', 'Option_A', 'Option_B', 'Option_C', 'Option_D'):
                m = re.search(r'"%s":\s*"(.*?)"\s*,?\s*\n' % k, ch, flags=re.S)
                if m:
                    parts.append(m.group(1))
            units.append((subj.group(1) if subj else '?', '\n'.join(parts)))
    return units


def find_names(text, rx, name_of):
    """text(공백 있는 원문)에서 사전 이름을 공백 무시로 찾음. 앞 글자가 한글이면(군형법의 형법) 버림."""
    ns, idx = [], []
    for i, ch in enumerate(text):
        c = unicodedata.normalize('NFKC', ch)
        if c.isspace():
            continue
        c = c.replace('ㆍ', '·').replace('‧', '·')
        for cc in c:
            ns.append(cc); idx.append(i)
    nst = ''.join(ns)
    out = set()
    for m in rx.finditer(nst):
        s = idx[m.start()]
        if s > 0 and re.match(r'[가-힣]', text[s - 1]):
            continue
        out.add((name_of[m.group(0)], m.group(0)))
    return out


def main(outdir):
    docs = load_laws()
    # 이름 사전: 정규화 이름 -> 대표 이름. 약칭은 길이 ≥3 만.
    name_of = {}
    for d in docs.values():
        name_of[norm(d['name'])] = norm(d['name'])
    abbr = {}
    for d in docs.values():
        if d['abbr'] and len(norm(d['abbr'])) >= 3 and norm(d['abbr']) not in name_of:
            abbr[norm(d['abbr'])] = norm(d['name'])
    for k, v in abbr.items():
        name_of.setdefault(k, v)
    keys = sorted(name_of, key=len, reverse=True)
    rx = re.compile('|'.join(re.escape(k) for k in keys))

    id_of = {norm(d['name']): i.split(':', 1)[1][:6] for i, d in docs.items()}   # 법령키 앞 6자리 = 법령ID
    # A: 소관부처 경찰청
    A = {norm(d['name']) for d in docs.values() if POLICE_MIN in d['min']}
    # B: 기출
    units = load_exam_units()
    abbr_hit = collections.Counter(); unit_cnt = collections.Counter(); subj_cnt = collections.defaultdict(collections.Counter)
    for subj, txt in units:
        seen = set()
        for nm, key in find_names(txt, rx, name_of):
            if key != nm:
                abbr_hit[nm] += 1
            if nm in seen:
                continue
            seen.add(nm); unit_cnt[nm] += 1; subj_cnt[nm][subj] += 1
    B = set(unit_cnt)

    # 법령 조문 과제 셈 (문서 id -> 이름)
    per = collections.defaultdict(collections.Counter)  # name -> task -> n
    nodoc = collections.Counter()
    total = collections.Counter()
    for o in jl(LAW_SFT):
        t = o['task_name']; total[t] += 1
        d = docs.get(o['meta']['source_doc_id'])
        if d is None:
            nodoc[t] += 1; continue
        per[norm(d['name'])][t] += 1

    def sums(S):
        c = collections.Counter()
        for nm in S:
            c.update(per.get(nm, {}))
        return c
    res = dict(
        law_docs=len(docs), law_names=len({norm(d['name']) for d in docs.values()}),
        exam_units_2022_2025=len(units), exam_subjects=dict(collections.Counter(s for s, _ in units)),
        total_tasks=dict(total), total=sum(total.values()), no_doc=dict(nodoc),
        A_names=len(A), B_names=len(B), A_and_B=len(A & B), abbr_only_names=len([n for n in B if abbr_hit.get(n,0)>=unit_cnt[n]]),
        B_min1_tasks=dict(sums(B)),
        A_tasks=dict(sums(A)), union_tasks=dict(sums(A | B)),
    )
    for k in (1, 2, 3, 5, 10):
        Bk = {n for n, c in unit_cnt.items() if c >= k}
        res['B_units_ge%d' % k] = dict(names=len(Bk), tasks=dict(sums(Bk)), union_A=dict(sums(Bk | A)))
    import os
    os.makedirs(outdir, exist_ok=True)
    json.dump(res, open(outdir + '/summary.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    # 목록(법령 이름만)
    with open(outdir + '/police_statutes.tsv', 'w', encoding='utf-8') as f:
        f.write('법령명\t법령ID\t소관=경찰청\t기출_언급_문항수\t약칭으로_잡힌_수\t조문과제수(합)\tarticle_number\tarticle_cloze\tdeadline_calc\n')
        rows = []
        for nm in A | B:
            p = per.get(nm, {})
            rows.append((nm, id_of.get(nm, ''), int(nm in A), unit_cnt.get(nm, 0), abbr_hit.get(nm, 0), sum(p.values()), p.get('article_number', 0), p.get('article_cloze', 0), p.get('deadline_calc', 0)))
        rows.sort(key=lambda r: (-r[5], r[0]))
        for r in rows:
            f.write('\t'.join(map(str, r)) + '\n')
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
