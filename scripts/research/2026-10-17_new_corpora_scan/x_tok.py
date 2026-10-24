"""표본 본문 토큰 실측(Qwen3.5-9B tokenizer.json). 사용: work/venvs/scan/bin/python -I x_tok.py"""
import os, json, glob
from tokenizers import Tokenizer
OUT = '/DATA/police-model/work/research/2026-10-17_new_corpora_scan'
TOK = '/home/knpu/.cache/huggingface/hub/models--Qwen--Qwen3.5-9B/snapshots/c202236235762e1c871ad0ccb60c8ee5ba337b9a/tokenizer.json'
tk = Tokenizer.from_file(TOK)
res = {}
for p in sorted(glob.glob(f'{OUT}/tok_input/*.txt')):
    key = os.path.basename(p)[:-4]
    docs = [d for d in open(p, encoding='utf-8').read().split('\x1e') if d]
    ch = sum(len(d) for d in docs); hg = sum(1 for d in docs for c in d if '가' <= c <= '힣')
    tok = sum(len(e.ids) for e in tk.encode_batch(docs, add_special_tokens=False))
    res[key] = {'docs': len(docs), 'chars': ch, 'hangul_ratio': round(hg / ch, 3), 'tokens': tok, 'tok_per_char': round(tok / ch, 4)}
json.dump(res, open(f'{OUT}/parts/tokens.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1))
