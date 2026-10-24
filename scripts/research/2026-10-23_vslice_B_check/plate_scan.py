"""⑤ 실제 원천(ingest text, 읽기만)에서 「차량 번호 꼴」이 사건번호 보호에 먹히는 규모.
붙여 쓴 꼴 \\d{2,3}[번호판 글자]\\d{4} 를 찾아 앞뒤 문맥으로 사건번호/차량 번호/기타로 가른다(판정은 거친 규칙 — 표본으로 확인)."""
import json, sys, glob, os, re, random, zstandard
from collections import Counter
PL = "가나다라마거너더러머버서어저고노도로모보소오조구누두루무부수우주아바사자배하허호"
RX = re.compile(r"(?<![\d제])(\d{2,3})([" + PL + r"])(\d{4})(?!\d)")
SP = re.compile(r"(?<!\d)\d{2,3}[ \t][" + PL + r"][ \t]?\d{4}(?!\d)|(?<!\d)\d{2,3}[" + PL + r"][ \t]\d{4}(?!\d)")
CASE_CTX = re.compile(r"(선고|판결|결정|사건|법원|원심|대법원|고등|지방|지원|,\s*$|\[|\]|\d심|이유|참조)")
CAR_CTX = re.compile(r"(차량|번호|승용|화물|자동차|오토바이|이륜|버스|택시|트럭|운전|차를|차가|차로|렌터카|소나타|쏘나타|그랜저|포터|봉고|번호판)")
out = {}
random.seed(0)
for name in sys.argv[1:]:
    d = glob.glob(f'/DATA/police-model/output/ingest/{name}/*/')[0]
    c = Counter(); ex = {'car': [], 'case': [], 'other': []}; ndoc = 0; docs_hit = 0; sp = 0
    for p in sorted(glob.glob(d+'documents/*.jsonl.zst')):
        with open(p,'rb') as f:
            rd = zstandard.ZstdDecompressor().stream_reader(f)
            import io
            for line in io.TextIOWrapper(rd, encoding='utf-8'):
                r = json.loads(line); t = r['text']; ndoc += 1; hit = 0
                sp += len(SP.findall(t))
                for m in RX.finditer(t):
                    pre = t[max(0,m.start()-25):m.start()]; post = t[m.end():m.end()+12]
                    lead = len(m.group(1))
                    if CAR_CTX.search(pre) or CAR_CTX.search(post[:6]): k='car'
                    elif CASE_CTX.search(pre[-12:]) or CASE_CTX.search(post[:6]): k='case'
                    else: k='other'
                    c[(k, lead)] += 1; hit = 1
                    if len(ex[k]) < 400: ex[k].append((r['id'], pre.replace('\n',' ') + '⟦' + m.group(0) + '⟧' + post.replace('\n',' ')))
                docs_hit += hit
    out[name] = {'docs': ndoc, 'docs_hit': docs_hit, 'spaced_plate_form': sp, 'by_ctx_lead': {f'{k}/{l}': v for (k,l),v in sorted(c.items())},
                 'examples': {k: random.sample(v, min(8,len(v))) for k,v in ex.items()}}
    print(name, json.dumps({k:v for k,v in out[name].items() if k!='examples'}, ensure_ascii=False))
json.dump(out, open('/DATA/police-model/work/research/2026-10-23_vslice_B_check/plate_scan.json','w'), ensure_ascii=False, indent=1)
