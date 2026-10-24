"""119 보충 — 유해질의 라벨↔원천 txt 불일치의 정체, 말뭉치 주민번호·카드 규칙 적중·NFD·어절 꼬리·이름 마스킹 문맥. 읽기 전용."""
import sys, difflib; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan')
from sc import *
R = ROOT['aihub_national_archives']
def main():
    mem = members(R); out = {}
    hl = {os.path.basename(m['path'])[:-5]: m for m in mem if m['kind'] == '라벨' and os.path.basename(m['path'])[:2].isdigit()}
    hs = {os.path.basename(m['path'])[:-4]: m for m in mem if m['kind'] == '원천' and m['path'].endswith('.txt')}
    ex = []; ratio = Dist(); kinds = collections.Counter(); placeholder_src = 0; byzip = collections.Counter()
    for st, m in hl.items():
        lt = load_json(f'{R}/{m["path"]}')['data'][0]['instruct_text']
        st_ = open(f'{R}/{hs[st]["path"]}', encoding='utf-8-sig').read()
        if ws(lt) == ws(st_): kinds['같음'] += 1; continue
        r = difflib.SequenceMatcher(None, lt, st_, autojunk=False).ratio(); ratio.add(round(r, 2))
        ph_l = bool(re.search(r'\[[^\]]{1,12}\]', lt)); ph_s = bool(re.search(r'\[[^\]]{1,12}\]', st_))
        k = f'라벨 자리표시자 {"O" if ph_l else "X"} / 원천 자리표시자 {"O" if ph_s else "X"} / 유사도 {"≥0.6" if r >= 0.6 else "<0.6"}'
        kinds[k] += 1; byzip[(m['split'], k)] += 1
        if len(ex) < 12 and (len(ex) < 4 or r < 0.6): ex.append((st, round(r, 2), lt, st_))
    out['harm_rel'] = dict(kinds); out['harm_ratio'] = ratio.out(); out['harm_examples'] = ex; out['harm_by_split'] = [[list(k), v] for k, v in byzip.items()]
    # 말뭉치 규칙 적중 문맥
    files = [f'{R}/{m["path"]}' for m in mem if m['kind'] == '원천' and m['path'].endswith('.json')]
    rnd = random.Random(SEED); ctx = collections.defaultdict(list); nfd = []; eoj = []; nm = []; bullets = collections.Counter()
    for p in files:
        x = load_json(p)['data'][0]; c = x['corpus']
        for k in ('rrn', 'card', 'phone'):
            for mm in PII[k].finditer(c):
                if len(ctx[k]) < 400: ctx[k].append((os.path.basename(p), x['title'][:40], c[max(0, mm.start() - 40): mm.end() + 30].replace('\n', ' ')))
        if nfd_ratio(c) > 0.01: nfd.append((os.path.basename(p), x['title'][:40], round(nfd_ratio(c), 3), x['collection_name']))
        if eojeol_len(c) > 4.5: eoj.append((os.path.basename(p), x['title'][:40], round(eojeol_len(c), 2), len(c)))
        for mm in re.finditer(r'[가-힣]00(?![0-9])|[가-힣]○○|[가-힣]OO', c):
            if len(nm) < 2000: nm.append((os.path.basename(p), c[max(0, mm.start() - 30): mm.end() + 20].replace('\n', ' ')))
        bullets['줄머리 ○'] += len(re.findall(r'(?m)^\s*○', c)); bullets['줄머리 ▲'] += len(re.findall(r'(?m)^\s*▲', c))
        bullets['줄 안 ○○(2개 이상)'] += len(re.findall(r'○{2,}', c)); bullets['*** 이상'] += len(re.findall(r'\*{3,}', c))
    out['pii_ctx'] = {k: rnd.sample(v, min(12, len(v))) for k, v in ctx.items()}
    out['nfd_n'] = len(nfd); out['nfd_examples'] = nfd[:10]; out['nfd_by_collection'] = top(collections.Counter(x[3] for x in nfd))
    out['eoj_n'] = len(eoj); out['eoj_examples'] = sorted(eoj, key=lambda x: -x[2])[:8]
    out['namemask_examples'] = rnd.sample(nm, min(15, len(nm))); out['bullets'] = dict(bullets)
    # NFD 문서 하나의 원문 조각
    if nfd:
        c = load_json(f'{R}/source/' + [m['path'] for m in mem if m['path'].endswith(nfd[0][0])][0].split('source/')[1])['data'][0]['corpus']
        i = next(i for i, ch in enumerate(c) if 'ᄀ' <= ch <= 'ᇿ'); out['nfd_snippet'] = c[max(0, i - 40): i + 60]
    write_part('x_119_extra', out); print(json.dumps(out, ensure_ascii=False, indent=1)[:12000])
if __name__ == '__main__': main()
