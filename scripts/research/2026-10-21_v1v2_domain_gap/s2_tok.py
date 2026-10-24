"""같은 표본을 Qwen3-8B-Base(v1 기준) · Qwen3.5-9B(v2 계수) 두 토크나이저로 잰다.
v1 의 markdown_body 를 흉내 내 헤딩 기호(#)를 뗀 판도 함께 잰다."""
import json, re, sys, collections
from tokenizers import Tokenizer
Q3 = sys.argv[1]; Q35 = sys.argv[2]
SMP = '/DATA/police-model/work/research/2026-10-21_v1v2_domain_gap/samples.jsonl'
OUT = '/DATA/police-model/work/research/2026-10-21_v1v2_domain_gap/tok_compare.json'
t3 = Tokenizer.from_file(Q3); t35 = Tokenizer.from_file(Q35)
strip = re.compile(r'^#{1,6} ', re.M)
acc = collections.defaultdict(lambda: collections.Counter())
rows = [json.loads(l) for l in open(SMP, encoding='utf-8')]
B = 64
for i in range(0, len(rows), B):
    chunk = rows[i:i+B]
    raw = [r['text'] for r in chunk]
    bod = [strip.sub('', t) for t in raw]
    e3 = t3.encode_batch(bod, add_special_tokens=False)
    e35 = t35.encode_batch(bod, add_special_tokens=False)
    e3r = t3.encode_batch(raw, add_special_tokens=False)
    for r, b, a, c, d in zip(chunk, bod, e3, e35, e3r):
        g = acc[r['src'] + '/' + r['kind']]
        g['docs'] += 1; g['chars_raw'] += len(r['text']); g['chars_body'] += len(b)
        g['hangul'] += sum(1 for ch in b if '가' <= ch <= '힣')
        g['q3_body'] += len(a.ids); g['q35_body'] += len(c.ids); g['q3_raw'] += len(d.ids)
res = {}
for k, g in sorted(acc.items()):
    res[k] = dict(g)
    res[k].update({
        'hangul_ratio': round(g['hangul'] / g['chars_body'], 3),
        'q3_tok_per_char_raw': round(g['q3_raw'] / g['chars_raw'], 4),
        'q3_tok_per_char_body': round(g['q3_body'] / g['chars_raw'], 4),
        'q35_tok_per_char_body': round(g['q35_body'] / g['chars_raw'], 4),
        'q3_over_q35': round(g['q3_body'] / g['q35_body'], 4),
        'avg_chars': round(g['chars_raw'] / g['docs'])})
    print(k, res[k])
json.dump(res, open(OUT, 'w'), ensure_ascii=False, indent=1)
