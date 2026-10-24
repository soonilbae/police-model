"""③ 독립 자: 원천 대 prep 출력 글자 보존(Counter).
허용 차이 = 박스문자(U+2500–257F)·공백류·'|'·'-'(GFM 구분줄)·'`'·울타리 언어표 'text'·PII 표지 치환분."""
import json, sys, glob, os, re, unicodedata, zstandard
from collections import Counter
def rd(d):
    rows=[]
    for p in sorted(glob.glob(os.path.join(d,'documents','*.jsonl.zst'))):
        with open(p,'rb') as f:
            data = zstandard.ZstdDecompressor().stream_reader(f).read().decode('utf-8')
        rows += [json.loads(l) for l in data.splitlines() if l.strip()]
    return rows
pairs = json.load(open(sys.argv[1]))
PII = re.compile(r'\[PII:[a-z_]+\]')
def hangul(s): return sum(1 for c in s if '가'<=c<='힣' or 'ᄀ'<=c<='ᇿ' or '㄰'<=c<='㆏')
def core(s):
    s = re.sub(r'```text\n','',s); s = s.replace('```','')
    return Counter(c for c in s if not ('─'<=c<='╿') and not c.isspace() and c not in '|-')
tot = Counter()
for src,(td,cd) in pairs.items():
    A, B = rd(td), rd(cd)
    hin = hout = 0; bad = []; nfd = 0; box_left = 0; long_tok = 0
    for a,b in zip(A,B):
        ta, tb = a['text'], b['text']
        hin += hangul(ta); hout += hangul(tb)
        if unicodedata.normalize('NFC',tb)!=tb: nfd += 1
        # PII 표지 자리 차이 허용: 표지 자리 원문을 얻을 수 없으니 표지 제거 + 원문에서 masked 수만큼 차이를 따로 적음
        ca, cb = core(ta), core(PII.sub('',tb))
        d_minus = ca - cb; d_plus = cb - ca
        if d_minus or d_plus:
            bad.append((a['id'], dict(d_minus), dict(d_plus), b['labels'].get('pii')))
        # 출력에 남은 박스문자 = 남긴 표 안에만?
        out_wo_fence = re.sub(r'```text\n.*?```', '', tb, flags=re.S)
        box_left += sum(1 for c in out_wo_fence if '─'<=c<='╿')
        for w in tb.split():
            if re.fullmatch(r'[가-힣]{12,}', w): long_tok += 1
    print(f'{src}: docs {len(A)}/{len(B)} 한글 in={hin} out={hout} 차={hin-hout} NFD문서={nfd} 울타리밖박스문자={box_left} 한글12+어절={long_tok}')
    for x in bad: print('   차이', x)
