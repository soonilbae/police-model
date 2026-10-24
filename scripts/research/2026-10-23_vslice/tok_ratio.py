"""문자당 토큰 수 — Qwen3.5-9B tokenizer.json 을 tokenizers 로 읽어 층화 표본(tok_sample.jsonl)을 잰다."""
import sys, json, glob, os
from collections import defaultdict
from tokenizers import Tokenizer
tj = sorted(glob.glob(os.path.expanduser("~/.cache/huggingface/hub/models--Qwen--Qwen3.5-9B/snapshots/*/tokenizer.json")))[0]
tok = Tokenizer.from_file(tj)
agg = defaultdict(lambda: [0, 0, 0])
for line in open(sys.argv[1]):
    o = json.loads(line)
    t = o["text"]
    n = len(tok.encode(t, add_special_tokens=False).ids)
    a = agg[o["kind"]]; a[0] += 1; a[1] += len(t); a[2] += n
    src = o["kind"].split("_")[0]
    b = agg["ALL:" + src]; b[0] += 1; b[1] += len(t); b[2] += n
res = {k: {"docs": v[0], "chars": v[1], "tokens": v[2], "tok_per_char": round(v[2] / v[1], 4)} for k, v in sorted(agg.items())}
res["_tokenizer"] = tj
json.dump(res, open(sys.argv[2], "w"), ensure_ascii=False, indent=1)
for k, v in res.items(): print(k, v)
