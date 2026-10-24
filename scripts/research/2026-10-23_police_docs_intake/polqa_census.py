"""경찰시험 기출 census(읽기만) — 반입본 corpus/polqa 의 회차 JSON 을 읽어 회차·과목·유형 분포, 적격, 중복을 센다.
원천 JSON 은 엄밀한 JSON 이 아님(Context 에 파이썬식 삼중 따옴표 \"\"\"…\"\"\" 문자열) — 그 부분만 JSON 문자열로 바꿔 읽는다(파일은 고치지 않음).
과목은 원천이 적어 둔 `Subject` 필드 값 그대로(제목 휴리스틱 없음).
usage: python3 -I polqa_census.py POLQA_DIR OUT_DIR [--normalized-view JSONL]
"""
import sys, os, re, json, collections, unicodedata, hashlib
N = lambda s: unicodedata.normalize('NFC', s)
TQ = re.compile(r'"""(.*?)"""', re.S)
def lenient_load(text):
    fixed, n = TQ.subn(lambda m: json.dumps(m.group(1), ensure_ascii=False), text)
    return json.loads(fixed), n
def normq(s): return re.sub(r'\s+', '', N(str(s or '')))
root, out, *rest = sys.argv[1:]
nv = rest[1] if len(rest) == 2 and rest[0] == '--normalized-view' else None
os.makedirs(out, exist_ok=True)
items, files = [], []
for dp, dn, fn in os.walk(root):
    dn[:] = sorted(d for d in dn if d != '_intake')
    for f in sorted(fn):
        if not f.endswith('.json'): continue
        p = os.path.join(dp, f); rel = os.path.relpath(p, root)
        text = open(p, encoding='utf-8').read()
        strict = True
        try: arr = json.loads(text); ntq = 0
        except json.JSONDecodeError: strict = False; arr, ntq = lenient_load(text)
        part, rnd = rel.split('/')[0], rel.split('/')[1]
        m = re.match(r'(경찰공채|경찰승진)-(\d\d)(?:-(\d))?$', rnd)
        files.append(dict(path=rel, part=part, round=rnd, records=len(arr), strict_json=strict, triple_quoted_fields=ntq,
                          keys=sorted({k for x in arr for k in x})))
        for x in arr:
            items.append(dict(x, _file=rel, _part=part, _round=rnd, _exam=m.group(1), _year=2000 + int(m.group(2)), _sitting=m.group(3) or ''))
OPT = ['Option_A', 'Option_B', 'Option_C', 'Option_D']
def elig(x):
    why = []
    if not normq(x.get('Question')): why.append('question_empty')
    if any(not normq(x.get(o)) for o in OPT): why.append('option_empty')
    if extra := [k for k in x if k.startswith('Option_') and k not in OPT]: why.append('extra_option:' + ','.join(extra))
    a = x.get('Answer')
    if not (isinstance(a, int) and 1 <= a <= 4): why.append(f'answer_not_1to4:{a!r}')
    if not normq(x.get('Subject')): why.append('subject_empty')
    if re.search(r'그림|다음 표|아래 표|도표|그래프|사진', N(str(x.get('Question', '')))): why.append('flag_figure_word')  # 표시만(적격 판정엔 안 씀)
    return why
for x in items:
    w = elig(x); x['_why'] = w; x['_eligible'] = not [v for v in w if not v.startswith('flag_')]
    x['_qkey'] = hashlib.sha1(normq(x.get('Question')).encode()).hexdigest()
    x['_fullkey'] = hashlib.sha1('\x1f'.join([normq(x.get('Question')), normq(x.get('Context'))] + sorted(normq(x.get(o)) for o in OPT)).encode()).hexdigest()
full = collections.defaultdict(list); qonly = collections.defaultdict(list)
for x in items: full[x['_fullkey']].append(x); qonly[x['_qkey']].append(x)
dup_full = [v for v in full.values() if len(v) > 1]
dup_cross = [v for v in dup_full if len({y['_part'] for y in v}) > 1]
codes = collections.Counter((x['_part'], x.get('Code')) for x in items)
C = lambda key, xs=items: dict(sorted(collections.Counter(key(x) for x in xs).items(), key=lambda kv: str(kv[0])))
summ = dict(
    files=files, items=len(items), eligible=sum(x['_eligible'] for x in items),
    by_part={p: dict(items=sum(x['_part'] == p for x in items), eligible=sum(x['_part'] == p and x['_eligible'] for x in items)) for p in sorted({x['_part'] for x in items})},
    by_round=C(lambda x: x['_round']), by_year=C(lambda x: x['_year']), by_exam=C(lambda x: x['_exam']),
    subject_field='Subject', subject_values=C(lambda x: N(str(x.get('Subject')))),
    subject_by_exam={e: C(lambda x: N(str(x.get('Subject'))), [x for x in items if x['_exam'] == e]) for e in sorted({x['_exam'] for x in items})},
    subject_by_part={p: C(lambda x: N(str(x.get('Subject'))), [x for x in items if x['_part'] == p]) for p in sorted({x['_part'] for x in items})},
    year_subject={str(y): C(lambda x: N(str(x.get('Subject'))), [x for x in items if x['_year'] == y]) for y in sorted({x['_year'] for x in items})},
    type1=C(lambda x: x.get('type1')), type2=C(lambda x: x.get('type2')),
    with_context=sum(bool(normq(x.get('Context'))) for x in items),
    ineligible_reasons=C(lambda x: ';'.join(v for v in x['_why'] if not v.startswith('flag_')) or 'eligible'),
    flag_figure_word=sum(any(v == 'flag_figure_word' for v in x['_why']) for x in items),
    answer_values=C(lambda x: x.get('Answer')),
    code_unique_within_part=all(v == 1 for v in codes.values()), code_range={p: [min(x['Code'] for x in items if x['_part'] == p), max(x['Code'] for x in items if x['_part'] == p)] for p in sorted({x['_part'] for x in items})},
    number_unique_within_round_subject=all(v == 1 for v in collections.Counter((x['_round'], x.get('Subject'), x.get('Number')) for x in items).values()),
    exact_duplicate_groups=len(dup_full), exact_duplicate_extra=sum(len(v) - 1 for v in dup_full),
    exact_duplicate_cross_part_groups=len(dup_cross),
    question_text_duplicate_groups=sum(len(v) > 1 for v in qonly.values()),
)
# 공채 1차 회차의 「형법·형사소송법」 묶음(형사법 문항과 같은 질문 문장) — 원천이 같은 문항을 두 과목 이름으로 다시 적은 것으로 보임[추론]
rel = {}
for rnd in sorted({x['_round'] for x in items}):
    R = [x for x in items if x['_round'] == rnd]
    h = {x['_qkey'] for x in R if N(str(x.get('Subject'))) == '형사법'}
    if not h: continue
    for s in ('형법', '형사소송법'):
        S = [x for x in R if N(str(x.get('Subject'))) == s]
        if S: rel[f'{rnd}/{s}'] = dict(items=len(S), same_question_as_형사법=sum(x['_qkey'] in h for x in S), exact_full_dup=sum(len(full[x['_fullkey']]) > 1 for x in S))
summ['relabel_block_in_형사법_rounds'] = rel
# 보존(2026)과 나머지의 겹침 — 정확 일치 문항 0 인지, 긴 보기(30자 이상, 공백 제거) 문장을 함께 쓰는 수
held = [x for x in items if x['_part'].endswith('held-out')]; restx = [x for x in items if not x['_part'].endswith('held-out')]
lo = lambda xs: {normq(x.get(o)) for x in xs for o in OPT if len(normq(x.get(o))) >= 30}
lh, lr = lo(held), lo(restx)
summ['heldout_vs_rest'] = dict(exact_full_dup=len({x['_fullkey'] for x in held} & {x['_fullkey'] for x in restx}),
                               long_options_heldout=len(lh), long_options_shared_with_rest=len(lh & lr),
                               note='문항 단위 근접 중복·묶음은 pbench(holdout.regroup_unit — MinHash) 몫')
if nv:
    L = [json.loads(l) for l in open(nv, encoding='utf-8')]
    summ['normalized_view_check'] = dict(rows=len(L), by_subject_kr=C(lambda x: x.get('subject_kr'), L), by_year=C(lambda x: x.get('source_year'), L),
                                         note='v1 정규화 사본(반입하지 않음) — 행 수 대조만')
json.dump(summ, open(os.path.join(out, 'census.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
cols = ['part', 'round', 'exam', 'year', 'sitting', 'code', 'subject', 'number', 'answer', 'type1', 'type2', 'has_context', 'eligible', 'why', 'qkey', 'fullkey', 'dup_full_n', 'file']
with open(os.path.join(out, 'items.tsv'), 'w', encoding='utf-8') as f:
    f.write('\t'.join(cols) + '\n')
    for x in items:
        f.write('\t'.join(map(str, [x['_part'], x['_round'], x['_exam'], x['_year'], x['_sitting'], x.get('Code'), N(str(x.get('Subject'))), x.get('Number'), x.get('Answer'),
                                    x.get('type1'), x.get('type2'), bool(normq(x.get('Context'))), x['_eligible'], ';'.join(x['_why']), x['_qkey'][:16], x['_fullkey'][:16],
                                    len(full[x['_fullkey']]), x['_file']])) + '\n')
with open(os.path.join(out, 'duplicates.tsv'), 'w', encoding='utf-8') as f:
    f.write('fullkey\tn\tcross_part\tmembers\n')
    for v in dup_full:
        f.write(f"{v[0]['_fullkey'][:16]}\t{len(v)}\t{len({y['_part'] for y in v}) > 1}\t" + ' | '.join(f"{y['_round']}#{y.get('Code')}" for y in v) + '\n')
print(json.dumps({k: v for k, v in summ.items() if k != 'files'}, ensure_ascii=False, indent=1))
