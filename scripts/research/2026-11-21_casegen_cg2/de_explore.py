import sys
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755/scripts/research/2026-11-21_casegen_cg2")
from de_common import *

rec = LD(P_REC, "records"); units = LD(P_UNI, "units"); calls = LD(P_UNI, "calls")
rows = LD(P_SHT, "rows"); key = LD(P_SHT, "key"); rl = LD(P_RL, "records")
print("REC meta.case keys", {k: sk(v) for k, v in rec[0]["meta"]["case"].items()})
print("REC meta keys", list(rec[0]["meta"]))
print("unit status", Counter((u["status"], u.get("stage")) for u in units))
print(json.dumps({k: sk(v) for k, v in units[0].items()}, ensure_ascii=False)[:1500])
print("rows keys", list(rows[0])); print("key keys", list(key[0]))
print(Counter(r["kind"] for r in rows))
r = rows[1]; print(json.dumps({k: (v if not isinstance(v, str) or len(v) < 300 else v[:300] + "...") for k, v in r.items()}, ensure_ascii=False))
print(json.dumps({k: sk(v) for k, v in key[1].items()}, ensure_ascii=False)[:2500])
print("rl meta", list(rl[0]["meta"]), {k: v for k, v in rl[0]["meta"].items() if k != "qa"})
print(len(rl[0]["messages"]), [m["role"] for m in rl[0]["messages"]])
print(open(O + P_SHT + "/sheet.json").read())
print(open(O + P_SHT + "/form/judgments.jsonl").read()[:800])
print(json.dumps({k: sk(v) for k, v in units[0]["attempts"][0].items()}, ensure_ascii=False)[:500])
