"""2. 과제·채널별 표본(sha 순 앞 n) 원문. 인자: 원천 [n] [cut]"""
import sys, os, hashlib, collections, json
sys.path.insert(0, os.path.dirname(__file__))
from common import *
src = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 2
cut = int(sys.argv[3]) if len(sys.argv) > 3 else 350
for kind in ["sft", "rl", "pref"]:
    by = collections.defaultdict(list)
    for r in records(src, kind):
        m = r.get("meta") or {}
        k = (kind, r["task_name"], r["id"].endswith(":mcq"), (m.get("pair") or {}).get("kind"))
        by[k].append((hashlib.sha256(r["id"].encode()).hexdigest(), r))
    for k, xs in sorted(by.items(), key=str):
        xs.sort(key=lambda t: t[0])
        print(f"######## {k} n={len(xs)}")
        for _, r in xs[:n]:
            m = r["meta"]
            if "prompt" in r:
                print(f"[{r['id']}] ctx={m.get('context')} ek={m['exposure_key']}")
                pc = r["prompt"][0]["content"]
                print(f"  P머리: {pc[:cut]!r}\n  P꼬리: {pc[-cut:]!r}\n  C: {r['chosen'][0]['content'][:cut]!r}\n  R: {r['rejected'][0]['content'][:cut]!r}")
                print("  pair meta:", json.dumps(m.get('pair'), ensure_ascii=False)[:300], "task:", json.dumps(m.get("task"), ensure_ascii=False)[:200])
                continue
            u = r["messages"][0]["content"]
            print(f"[{r['id']}] ctx={m['context']['mode']}:{m['context']['chars']} tags={m['task']['share_tags']} ek={m['exposure_key']}")
            print(f"  U머리: {u[:cut]!r}")
            print(f"  U꼬리: {u[-cut:]!r}")
            if len(r["messages"]) > 1:
                print(f"  A: {r['messages'][1]['content'][:cut]!r} span={m['task'].get('evidence_span')}")
            else:
                print(f"  기대: {json.dumps(m['reward']['expected'], ensure_ascii=False)[:300]} ch={m['task']['chance']} ref={m['reward']['verifier_ref']} args={m['reward']['args']}")
