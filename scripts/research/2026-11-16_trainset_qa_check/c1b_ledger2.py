"""1b. 장부 채널(sft/sft_mcq/rl/pref/pref_answer)별 in=out+drop, 산출 줄 수(task·mcq·pair 종류별) 대조, 0줄 산출물 이름"""
import sys, json, collections, glob, os
sys.path.insert(0, os.path.dirname(__file__))
from common import *
for src in SRCS:
    L = measures(src, "sft")["trainset.ledger"]
    chan = collections.defaultdict(lambda: [0, 0, 0])
    per = collections.defaultdict(lambda: collections.Counter())
    for key, e in L["by_input"].items():
        task, ch = key.rsplit(".", 1)
        s = sum(e["dropped"].values())
        assert e["in"] == e["out"] + s, key
        chan[ch][0] += e["in"]; chan[ch][1] += e["out"]; chan[ch][2] += s
        per[ch][task] = e["out"]
    cnt = collections.defaultdict(collections.Counter)
    for kind in ["sft", "rl", "pref"]:
        d = rundir(src, kind)
        nshard = len(glob.glob(d + "/records/*.zst")) if d else -1
        for r in records(src, kind):
            m = r.get("meta") or {}
            if kind == "pref":
                ch = "pref" if m["pair"]["kind"] == "abstain_preferred" else "pref_answer"
            elif kind == "sft":
                ch = "sft_mcq" if r["id"].endswith(":mcq") else "sft"
            else:
                ch = "rl"
            cnt[ch][r["task_name"]] += 1
        print(f"{src:15} {kind:4} 샤드={nshard}")
    for ch in sorted(set(chan) | set(cnt)):
        i, o, s = chan.get(ch, [0, 0, 0])
        c = sum(cnt[ch].values())
        pt = {t: (per[ch].get(t), cnt[ch].get(t)) for t in set(per[ch]) | set(cnt[ch])}
        print(f"  {src:15} {ch:11} in={i} out={o} drop={s} 줄={c} {'OK' if o == c else 'XX'} 과제별(장부out,줄)={pt}")
