"""measures 대조: chars in/out = Σlen, box 후보 수(울타리 블록 중 박스글자), 사건번호 꼴 독립 계수."""
import json, sys, glob, os, re, zstandard
def rd(d):
    rows=[]
    for p in sorted(glob.glob(os.path.join(d,'documents','*.jsonl.zst'))):
        rows += [json.loads(l) for l in zstandard.ZstdDecompressor().stream_reader(open(p,'rb')).read().decode().splitlines() if l.strip()]
    return rows
pairs = json.load(open(sys.argv[1]))
FENCE = re.compile(r'```text\n(.*?)```', re.S)
CASE = re.compile(r'(?<![\d제])\d{2,4}(?!년|월|일|조|항|호|개월|시|분|세|명|원)[가-힣]{1,3}\d{1,7}(?!\d)')
for src,(td,cd) in pairs.items():
    A,B = rd(td), rd(cd); m = json.load(open(os.path.join(cd,'measures.json')))
    cin, cout = sum(len(a['text']) for a in A), sum(len(b['text']) for b in B)
    cand = sum(1 for a in A for blk in FENCE.findall(a['text']) if any('─'<=c<='╿' for c in blk))
    left = sum(1 for b in B for blk in FENCE.findall(b['text']) if any('─'<=c<='╿' for c in blk))
    case = sum(len(CASE.findall(a['text'])) for a in A)
    print(src, 'chars', (cin,cout), 'measure', (m['prep.chars']['in'], m['prep.chars']['out']), '| 표 후보', cand, '남은', left, 'measure', m['prep.box_tables']['candidates'], sum(m['prep.box_tables']['kept'].values()), '| 사건번호꼴', case, 'measure', m['prep.pii']['protected']['case_number'])
