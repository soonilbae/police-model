import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
W = "/DATA/police-model/.claude/worktrees/agent-a1bdea85386bec323/work/research/2026-11-17_trainset_r4_check"
rows = list(iter_zst(f"{ROOT}/{RUNS['sheet']}/rows/shard_000000.jsonl.zst"))
key = list(iter_zst(f"{ROOT}/{RUNS['sheet']}/key/shard_000000.jsonl.zst"))
print(len(rows), len(key), list(rows[0].keys()), list(key[0].keys()))
with open(W + "/sheet_rows_blind.txt", "w") as f:
    for r in rows:
        f.write(f"[{r['row_id'][:6]}]\nQ: {r['question']}\nA: {r['answer_first']}\n\n")
json.dump({k["row_id"]: k for k in key}, open(W + "/sheet_key.json", "w"), ensure_ascii=False)
