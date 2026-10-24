"""⑤ 좁힌 판정: 붙여 쓴 번호판 꼴 가운데 ① 앞 10자에 차량 단서 ② 뒤가 '호'+차량 단서 → 차량 번호. 앞자리 3자리는 따로.
그리고 3자리 앞자리 일치의 문맥 표본."""
import json, sys, glob, re, io, zstandard
from collections import Counter
PL = "가나다라마거너더러머버서어저고노도로모보소오조구누두루무부수우주아바사자배하허호"
RX = re.compile(r"(?<![\d제])(\d{2,3})([" + PL + r"])(\d{4})(?!\d)")
PRE = re.compile(r"(차량번호|등록번호|번호판|차량|승용차|화물차|승합차|자동차|오토바이|이륜차|택시|버스|트럭|운전하던|운전한|운전하여)[^\n]{0,8}$")
POST = re.compile(r"^\s*(호\s*)?(차량|승용|화물|승합|자동차|오토바이|이륜|택시|버스|트럭|[가-힣]{0,6}(차량|차)\b)")
PH = re.compile(r"^0+$")
res = {}
for name in sys.argv[1:]:
    d = glob.glob(f'/DATA/police-model/output/ingest/{name}/*/')[0]
    c = Counter(); ex3 = []; excar = []
    for p in sorted(glob.glob(d+'documents/*.jsonl.zst')):
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(p,'rb')), encoding='utf-8'):
            r = json.loads(line); t = r['text']
            for m in RX.finditer(t):
                pre = t[max(0,m.start()-20):m.start()]; post = t[m.end():m.end()+10]
                car = bool(PRE.search(pre) or POST.search(post))
                ph = bool(PH.match(m.group(1)) and PH.match(m.group(3)))
                k = ('차량단서' if car else '단서없음') + f'/앞{len(m.group(1))}자리' + ('/자리표시(0)' if ph else '')
                c[k] += 1
                if len(m.group(1))==3 and len(ex3)<12 and not car: ex3.append((r['id'], (pre+'⟦'+m.group(0)+'⟧'+post).replace('\n',' ')))
                if car and not ph and len(excar)<12: excar.append((r['id'], (pre+'⟦'+m.group(0)+'⟧'+post).replace('\n',' ')))
    res[name] = dict(c); print(name, dict(sorted(c.items())))
    for e in excar: print('  차량', e)
    for e in ex3: print('  앞3', e)
