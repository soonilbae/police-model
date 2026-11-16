"""T9 근접 적중이 어느 봉인 항목(색인 항목)에 걸렸나 — 색인 항목의 주인(봉인 조문)을 복원해 같은 법령인지 대조. 읽기만."""
import json, random, sys
from collections import Counter, defaultdict
from pathlib import Path

W = "/DATA/police-model/.claude/worktrees/agent-a706149f0f2c7f423/tools/trainset"
sys.path.insert(0, W + "/src")
sys.path.insert(0, W + "/tests")
exec(open("/tmp/de6/dump_head.py").read())  # ctx 준비 (law)
from pmodel_trainset import articles as A
from pmodel_trainset import nearhash as NH

bd = ctx.bd
idx = bd.near
print("index items", len(idx.lens), "affixes", len(idx.affixes), flush=True)
docs = {d["id"]: d for d in ctx.docs if (d.get("metadata") or {}).get("doc_kind") == "law_main"}


def entry_hits(question, options):
    """(근접이면 걸린 항목들 dict e→(밴드 수, 변형 번호))"""
    res = {}
    for vi, (text, L, bands) in enumerate(NH.variants(question, options, idx)):
        hits = Counter()
        for b in bands or ():
            for e in idx.by_band.get(b, ()):
                hits[e] += 1
        for e, n in hits.items():
            le = idx.lens[e]
            if n >= NH.GEN_MIN_BAND_HITS and min(L, le) >= NH.GEN_LEN_RATIO * max(L, le, 1):
                if e not in res or n > res[e][0]:
                    res[e] = (n, vi)
    return res


def build_q(did, doc, a, elig):
    law = D.law_name(doc)
    q = D.ARTICLE_TMPL.format(law=law, title=a.title)
    wrong = D.distractors(did, a.key, elig, 0)
    rid = f"article_number:{did}:{a.key}"
    order = D.shuffle(rid, [a.key, *wrong], 0)
    return q, order


# 1) 항목 주인 복원 — 보존 조(v0 / v0.1) 마다 문항을 재구성해 16 밴드 모두 같은 항목을 찾음
owner = {}  # entry -> (did, key)
ownq = {}
own_by_item = {}
for did, doc in docs.items():
    held = bd.held.held_items_of(did)
    if not held:
        continue
    text = doc["text"]
    arts = A.judge(text)
    elig = [a.key for a in arts if a.reason is None]
    for a in arts:
        if a.key in held and a.reason is None:
            q, order = build_q(did, doc, a, elig)
            for st_opts in (order, []):
                t0, L0, _k = NH.compose(NH.norm(q), [NH.norm(o) for o in st_opts])
                bands = NH.bands_of(t0)
                hits = Counter()
                for b in bands:
                    for e in idx.by_band.get(b, ()):
                        hits[e] += 1
                for e, n in hits.items():
                    if n == 16 and idx.lens[e] == L0:
                        owner[e] = (did, a.key)
                        ownq[e] = NH.norm(q)
print("owners recovered", len(owner), "of", len(idx.lens), flush=True)

# 2) T9 후보 표본의 근접 적중 → 걸린 항목의 주인이 같은 법령인가
rows = [json.loads(l) for l in open("/tmp/de6/law_cands.jsonl")]
rows = [r for r in rows if r["t"] == "article_number" and r["why"] == "eval_similar"]
random.Random(1).shuffle(rows)
C = Counter()
ex = []
jac_same=[]; jac_other=[]
def shin(t):
    return {t[i:i+5] for i in range(max(1,len(t)-4))}
for r in rows[:1500]:
    did = r["id"].split(":", 1)[1].rsplit(":", 1)[0]
    res = entry_hits(r["q"], r["opt"])
    if not res:
        C["no_entry(재계산 불일치)"] += 1
        continue
    kinds = set()
    cq = shin(NH.norm(r['q']))
    for e,(n,vi) in res.items():
        if e in ownq:
            oq = shin(ownq[e]); j = len(cq&oq)/len(cq|oq)
            (jac_same if owner[e][0]==did else jac_other).append(j)
    for e, (n, vi) in res.items():
        o = owner.get(e)
        if o is None:
            kinds.add("owner_unknown")
        elif o[0] == did:
            kinds.add("same_law")
        else:
            kinds.add("other_law")
    C["+".join(sorted(kinds))] += 1
    vis = Counter(vi for e, (n, vi) in res.items())
    C["variants:" + ",".join(f"{k}" for k in sorted(vis))] += 1
    if "same_law" not in kinds and len(ex) < 8:
        ex.append((r["q"], [(owner.get(e), n, vi) for e, (n, vi) in list(res.items())[:3]]))
print(C)
for e in ex:
    print(e)

import statistics
for nm,l in (('same',jac_same),('other',jac_other)):
    l=sorted(l); print(nm,len(l),'jaccard p10/p50/p90/max',[round(l[int(len(l)*p)],3) for p in (0.1,0.5,0.9)],round(l[-1],3),'share>=0.8',sum(1 for x in l if x>=0.8)/len(l))
