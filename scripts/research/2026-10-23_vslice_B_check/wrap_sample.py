"""실제 원천 별표 괘선 표에서 「칸마다 공백 하나로 이음」이 낱말 안 공백을 넣을 규모 추정(읽기만).
줄 i 의 칸 조각이 칸 폭을 꽉 채우고(오른쪽 패딩 0) 끝이 한글이며 줄 i+1 조각 첫 글자가 한글이면 「줄 넘김 의심」.
판정 함수는 prep textrules(읽기 전용 import)를 써서 실제로 GFM 으로 바뀔 블록만 본다."""
import json, sys, glob, re, io, random, zstandard
from collections import Counter
sys.path.insert(0, '/DATA/police-model/tools/prep/src')
from pmodel_prep import textrules as T
random.seed(0)
HG = re.compile(r'[가-힣]')
VS = "[" + "".join(sorted(T.VERTICALS)) + "]"
for name in sys.argv[1:]:
    d = glob.glob(f'/DATA/police-model/output/ingest/{name}/*/')[0]
    st = Counter(); ex = []; exok = []; allhh = []
    for p in sorted(glob.glob(d+'documents/*.jsonl.zst')):
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(p,'rb')), encoding='utf-8'):
            r = json.loads(line); t = r['text']
            if '```text' not in t: continue
            lines = t.split('\n')
            for o, c, ind in T.box_blocks(t):
                inner = T._dedent(lines[o+1:c], ind)
                rows, why = T.judge_block(inner)
                st['block'] += 1; st['kept:'+str(why) if rows is None else 'converted'] += 1
                if rows is None: continue
                ls = [ln.rstrip() for ln in inner if ln.strip()]
                grp = [[]]
                for ln in ls:
                    if T._is_rule(ln):
                        if grp[-1]: grp.append([])
                    else: grp[-1].append(re.split(VS, ln))
                for g in grp:
                    if len(g) < 2: continue
                    st['multiline_rows'] += 1
                    for j in range(1, len(g[0]) - 1):
                        segs = [part[j] for part in g if j < len(part)]
                        for a, b in zip(segs, segs[1:]):
                            if not a.strip() or not b.strip(): continue
                            st['joins'] += 1
                            full = a == a.rstrip()            # 오른쪽 패딩 없음 = 칸을 꽉 채움
                            hh = bool(HG.match(a.rstrip()[-1:])) and bool(HG.match(b.strip()[:1]))
                            if hh:
                                st['joins_hangul_hangul'] += 1
                                if random.random() < 0.002 and len(allhh) < 80: allhh.append((r['id'][:30], a.rstrip()[-8:] + '⏎' + b.strip()[:8], 'full' if full else 'pad'))
                            if hh and full:
                                st['suspect_midword'] += 1
                                if len(ex) < 300: ex.append((r['id'], a.strip() + '⏎' + b.strip(), ' '.join(a.split()) + ' ' + ' '.join(b.split())))
                            elif hh and len(exok) < 300: exok.append((r['id'], a + '⏎' + b.strip()))
    print(name, dict(st))
    for e in allhh[:60]: print('  HH', e)
