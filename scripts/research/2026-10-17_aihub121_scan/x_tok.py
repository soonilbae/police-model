"""토큰 실측(Qwen3.5-9B tokenizer.json). 사용: work/venvs/scan/bin/python -I x_tok.py"""
import os, json, glob, sys
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import OUT, PARTS, TOK
from tokenizers import Tokenizer
tk = Tokenizer.from_file(TOK)
res = {}
for p in sorted(glob.glob(f'{OUT}/tok_input/*.txt')):
    key = os.path.basename(p)[:-4]
    docs = [d for d in open(p, encoding='utf-8').read().split('\x1e') if d]
    ch = sum(len(d) for d in docs); ws = sum(len(d.split()) for d in docs)
    tok = sum(len(e.ids) for e in tk.encode_batch(docs, add_special_tokens=False))
    res[key] = {'docs': len(docs), 'chars': ch, 'words': ws, 'tokens': tok, 'tok_per_char': round(tok / ch, 4), 'tok_per_word': round(tok / ws, 4)}
json.dump(res, open(f'{PARTS}/tokens.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1))
