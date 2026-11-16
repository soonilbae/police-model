"""8. 경찰 몫 781 → sft 388 : 빠진 기록의 사유(독립 추정) — 보존 조 / 법령 못 찾음 / 표시 / 나머지(오답 보기 조 추정)"""
import sys, os, re, glob, json, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *
from regunits import units
ws = lambda s: "".join(str(s).split())
HEAD = re.compile(r"^## (제\s*(\d+)\s*조(?:\s*의\s*(\d+))?)")
laws = {}
for p in sorted(glob.glob(f"{REAL}/prep/law-clean/5d7fc3014a2d/documents/*.zst")):
    for d in iter_jsonl_zst(p):
        md = d.get("metadata") or {}
        if md.get("doc_kind") != "law_main": continue
        keys = set()
        for ln in d["text"].split("\n"):
            m = HEAD.match(ln)
            if m: keys.add(f"제{int(m.group(2))}조" + (f"의{int(m.group(3))}" if m.group(3) else ""))
        laws[d["id"]] = ((md.get("src") or {}).get("법령명_한글") or "", keys)
byname = collections.defaultdict(list)
for did, (n, k) in laws.items(): byname[ws(n)].append(did)
held = {(u["doc_id"], u["item_key"]) for u in units() if u["kind"] == "item"}
held_by_law = collections.defaultdict(set)
for d, k in held: held_by_law[ws(laws[d][0])].add(k) if d in laws else None
def key_of(s):
    m = re.fullmatch(r"제\s*(\d+)\s*조(?:\s*의\s*(\d+))?", str(s or "").strip())
    return None if not m else f"제{int(m.group(1))}조" + (f"의{int(m.group(2))}" if m.group(2) else "")
sft_ids = set(); rl_ids = set()
for r in records("aihub-admin", "sft"):
    if r["task_name"] == "admin_statute_qa" and not r["id"].endswith(":mcq"): sft_ids.add(r["id"].split(":", 1)[1])
for r in records("aihub-admin", "rl"):
    if r["task_name"] == "admin_statute_qa": rl_ids.add(r["id"].split(":", 1)[1])
tot = collections.Counter(); pol = collections.Counter(); polS = collections.Counter()
laws_pol = collections.Counter()
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-admin-qa/926dc93a912f/records/*.zst")):
    for r in iter_jsonl_zst(p):
        if r["metadata"]["subset"] != "law_qa": continue
        s = r["metadata"]["src"]
        mins = {x.strip() for x in str(s.get("ministry") or "").split(",") if x.strip()}
        isp = "경찰청" in mins
        key = key_of(s.get("smClass"))
        dids = byname.get(ws(s.get("title") or ""), [])
        found = [d for d in dids if key in laws[d][1]] if key else []
        if not key: why = "article_unparsed"
        elif not found: why = "article_unlocated"
        elif (found[0], key) in held: why = "held_out(조 단위 보존)"
        else: why = "other"
        insft = r["id"] in sft_ids
        for grp, cnt in ((tot, True), (pol, isp)):
            if cnt:
                grp[("all", why)] += 1
                grp[("in_sft" if insft else "not_sft", why)] += 1
        if isp: laws_pol[s.get("title")] += 1
print("전체 admin law_qa", {k: v for k, v in tot.items()})
print("경찰", {k: v for k, v in pol.items()})
print("경찰 법령 상위", laws_pol.most_common(12))
