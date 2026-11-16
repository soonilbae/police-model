"""1. 장부 수지: 채널별 in = out + sum(dropped), 산출 줄 수 = out, qa_records 대 입력 records"""
import sys, json, collections, glob, os
sys.path.insert(0, os.path.dirname(__file__))
from common import *
QA = {"aihub-115":"2369d81d2adc","aihub-criminal":"6e1e8df4a628","aihub-admin":"926dc93a912f","aihub-civil":"cac3f6bd185b",
      "aihub-mrc016":"4a20afd47c07","aihub-mrc151":"3fb4caa9da08","aihub-news-mrc":"d29454cbd011"}
for src in SRCS:
    ms = {k: measures(src,k) for k in ["sft","rl","pref"]}
    L = ms["sft"]["trainset.ledger"]
    cnt = {k: sum(1 for _ in records(src,k)) for k in ["sft","rl","pref"]}
    byc = collections.defaultdict(lambda: [0,0,0])
    for key,e in L["by_input"].items():
        task, ch = key.rsplit(".",1)
        s = sum(e["dropped"].values())
        byc[ch][0]+=e["in"]; byc[ch][1]+=e["out"]; byc[ch][2]+=s
        if e["in"] != e["out"]+s: print("  불일치", src, key, e["in"], e["out"], s)
    line = []
    for ch in ["sft","rl","pref"]:
        i,o,s = byc.get(ch,[None]*3)
        line.append(f"{ch}: in={i} out={o} drop={s} 줄={cnt[ch]} {'OK' if o==cnt[ch] else 'XX'}")
    same = all(json.dumps(ms[k]["trainset.ledger"],sort_keys=True)==json.dumps(L,sort_keys=True) for k in ms if ms[k])
    qa = L.get("qa_records")
    inrec = None
    if src in QA:
        d = f"{REAL}/ingest/{src}-qa/{QA[src]}/records"
        inrec = sum(1 for p in sorted(glob.glob(d+"/*.zst")) for _ in iter_jsonl_zst(p))
    print(f"{src:15} ledger 채널 공통={same} qa_records={qa} 입력 records(직접)={inrec}\n    " + "\n    ".join(line))
    print("    L.in/out/drop 총", L["in"], L["out"], sum(L["dropped"].values()), {k:v for k,v in L["dropped"].items() if v})
