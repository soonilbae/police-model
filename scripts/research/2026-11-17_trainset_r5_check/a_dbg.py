import sys
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-abfc9a068ba16c88b/scripts/research/2026-11-17_trainset_r5_check")
from lib import *
L = law_docs()
t = articles(L["행정소송법"][0]["text"])["제8조"]
print(repr(t))
sft = zjson(OUT + "/law-trainset-sft/554f061ae019/records/shard_000000.jsonl.zst")
u = [r for r in sft if "admin_suit_known" in r["id"]][0]["messages"][0]["content"]
print([ln for ln in u.split("\n") if "제8조" in ln])
