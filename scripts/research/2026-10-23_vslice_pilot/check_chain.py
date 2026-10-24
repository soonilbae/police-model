"""구현 A 산출 사슬 교차 검사(독립 재계산). 인자: <output 루트> <law_recompute.json>"""
import hashlib, json, re, sys, unicodedata
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from load import art, shards, j

sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
R = sys.argv[1]
LR = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else None
P = lambda *a: print(*a)

reg = list(shards(art(R, "pbench", "id-registry-v0") / "units"))
regdoc = {u["doc_id"] for u in reg if u["kind"] == "doc"}
regitem = {(u["doc_id"], u["item_key"]) for u in reg if u["kind"] == "item"}
grp = {}
for u in reg: grp[(u["doc_id"], u["item_key"])] = u["group_id"]

bench = {n: list(shards(art(R, "derive", f"{n}-bench-candidates") / "items")) for n in ["law", "precedent"]}
train = {n: list(shards(art(R, "derive", f"{n}-train") / "records")) for n in ["law", "precedent"]}

# 1. 서로소·registry
bk = {(x["source_doc_id"], x["unit_key"]) for n in bench for x in bench[n]}
tk = {(x["meta"]["source_doc_id"], x["meta"]["unit_key"]) for n in train for x in train[n]}
P("disjoint bench/train (doc,key):", len(bk & tk) == 0, len(bk), len(tk))
bad = [k for k in tk if k[0] in regdoc or k in regitem]
P("train ∩ registry units:", len(bad), bad[:3])
nb = [x["id"] for n in bench for x in bench[n] if not (x["source_doc_id"] in regdoc or (x["source_doc_id"], x["unit_key"]) in regitem)]
P("bench not from registry:", nb)
# group_id of bench item == registry group
gm = [x["id"] for n in bench for x in bench[n] if x["group_id"] != grp.get((x["source_doc_id"], None if x["task"] == "holding_polarity" else x["unit_key"]))]
P("bench group_id mismatch registry:", gm)

# 2. 보기·정답
def chk_item(qid, q, opts, ans_text, ans_idx):
    probs = []
    texts = [o for o in opts]
    if texts.count(ans_text) != 1: probs.append("answer_count")
    if ans_idx is not None and texts[ans_idx] != ans_text: probs.append("idx")
    if ans_text in q: probs.append("answer_in_q")
    if len(set(texts)) != len(texts): probs.append("dup_opt")
    return probs
for n in bench:
    for x in bench[n]:
        p = chk_item(x["id"], x["prompt"]["question"], [o["text"] for o in x["prompt"]["options"]], x["answer"]["text"], x["answer"]["choice_index"])
        if [o["key"] for o in x["prompt"]["options"]][x["answer"]["choice_index"]] != 0: p.append("key0_not_answer")
        if p: P("BENCH PROB", x["id"], p)
L = re.compile(r"^([A-D])\. (.*)$")
for n in train:
    for x in train[n]:
        u, a = x["messages"]
        lines = u["content"].split("\n")
        assert lines[-1] == "답:", x["id"]
        opts = []; ql = []
        for ln in lines[:-1]:
            m = L.match(ln)
            if m: opts.append((m.group(1), m.group(2)))
            else: ql.append(ln)
        q = "\n".join(ql)
        letters = [o[0] for o in opts]
        p = chk_item(x["id"], q, [o[1] for o in opts], x["meta"]["qa"]["answer"], None)
        if letters != list("ABCD"[:len(opts)]): p.append("letters")
        if q != x["meta"]["qa"]["question"]: p.append("q_mismatch")
        al = [o[0] for o in opts if o[1] == x["meta"]["qa"]["answer"]]
        if a["content"] != f"{al[0]}. {x['meta']['qa']['answer']}": p.append("assistant")
        if u["role"] != "user" or a["role"] != "assistant": p.append("roles")
        if x["meta"]["group_id"] != "doc:" + x["meta"]["source_doc_id"]: p.append("group")
        if p: P("TRAIN PROB", x["id"], p)

# 3. 조문 문항 재계산(오답·섞기) — 계약 §3.1
def law_item(doc, key, elig, title, name, qid):
    cands = [k for k in elig if k != key]
    dis = sorted(cands, key=lambda c: sha(f"distract:0:{doc}#{key}#{c}"))[:3]
    pre = [key] + dis
    order = sorted(range(4), key=lambda i: sha(f"shuffle:0:{qid}:{pre[i]}"))
    return f"「{name}」에서 「{title}」을(를) 정한 조문은 무엇입니까?", [pre[i] for i in order], order
if LR:
    mism = Counter()
    for x in bench["law"]:
        r = LR[x["source_doc_id"]]
        q, opts, order = law_item(x["source_doc_id"], x["unit_key"], r["elig"], r["titles"][x["unit_key"]], r["name"], x["id"])
        mism["bench_q"] += q != x["prompt"]["question"]
        mism["bench_opts_set"] += set(opts) != {o["text"] for o in x["prompt"]["options"]}
        mism["bench_opts_order"] += opts != [o["text"] for o in x["prompt"]["options"]]
        mism["bench_keys"] += order != [o["key"] for o in x["prompt"]["options"]]
    for x in train["law"]:
        d = x["meta"]["source_doc_id"]; r = LR[d]
        q, opts, order = law_item(d, x["meta"]["unit_key"], r["elig"], r["titles"][x["meta"]["unit_key"]], r["name"], x["id"])
        got = [ln[3:] for ln in x["messages"][0]["content"].split("\n") if re.match(r"^[A-D]\. ", ln)]
        mism["train_q"] += q != x["meta"]["qa"]["question"]
        mism["train_opts_set"] += set(opts) != set(got)
        mism["train_opts_order"] += opts != got
    P("law item recompute mismatches:", dict(mism))
    exp_train = sum(len([k for k in r["elig"] if k not in r["picked"]]) for r in LR.values())
    P("expected law train before answer_in_prompt:", exp_train, "got", len(train["law"]))
    # 오답에 보존 항목이 들어간 학습 레코드(소거 단서)
    leak = Counter(); per = Counter()
    for x in train["law"]:
        d = x["meta"]["source_doc_id"]
        got = [ln[3:] for ln in x["messages"][0]["content"].split("\n") if re.match(r"^[A-D]\. ", ln)]
        h = [k for k in got if (d, k) in regitem]
        if h: leak[d] += 1
        per[d] += 1
    P("train records with held-out item among distractors:", dict(leak), "of", dict(per))
    # bench 문항의 오답 중 학습에서 정답으로 나온 것(소거로 맞히기)
    tans = {(x["meta"]["source_doc_id"], x["meta"]["qa"]["answer"]) for x in train["law"]}
    for x in bench["law"]:
        k = [o["text"] for o in x["prompt"]["options"] if o["text"] != x["answer"]["text"] and (x["source_doc_id"], o["text"]) in tans]
        if len(k) >= 2: P("  elimination: bench", x["id"], "distractors seen as train answers:", k)

# 4. suite
easy = list(shards(art(R, "pbench", "suite-easy-v0") / "items"))
main = list(shards(art(R, "pbench", "suite-main-v0") / "items"))
P("suite sizes easy/main", len(easy), len(main), "candidates", sum(len(v) for v in bench.values()))
cand = {x["id"]: x for n in bench for x in bench[n]}
ids_e = {x["id"] for x in easy}; ids_m = {x["id"] for x in main}
P("easy∩main", len(ids_e & ids_m), "union==candidates", (ids_e | ids_m) == set(cand))
P("easy item0:", json.dumps(easy[0], ensure_ascii=False))
P("main polarity item:", json.dumps([x for x in main if x.get("task") == "holding_polarity"][:1], ensure_ascii=False))
for tier, items in (("easy", easy), ("main", main)):
    for x in items:
        exp = "easy" if int(sha(f"tier:0:{x['group_id']}")[:2], 16) < 256 * 0.5 else "main"
        if exp != tier: P("TIER MISMATCH", x["id"], tier, exp)
        c = cand[x["id"]]
        if x["answer"]["text"] != c["answer"]["text"]: P("ANSWER CHANGED", x["id"])
        ot = [o["text"] for o in x["prompt"]["options"]]
        if ot.count(x["answer"]["text"]) != 1 or ot[x["answer"]["choice_index"]] != x["answer"]["text"]: P("SUITE ANSWER BAD", x["id"])
        # 정답 외 보기 상대 순서 보존
        co = [o["text"] for o in c["prompt"]["options"] if o["text"] != c["answer"]["text"]]
        so = [o for o in ot if o != x["answer"]["text"]]
        if co != so: P("REL ORDER CHANGED", x["id"], co, so)
        # key 보존
        ck = {o["text"]: o["key"] for o in c["prompt"]["options"]}
        if any(ck[o["text"]] != o["key"] for o in x["prompt"]["options"]): P("KEY CHANGED", x["id"])
        ex = x.get("exposure")
        want = "held_out" if c["source_doc_id"] in regdoc else "in_training"
        if not ex or ex.get("source_text") != want or ex.get("question") != "blocked": P("EXPOSURE", x["id"], ex, want)
    by = defaultdict(list)
    for x in sorted(items, key=lambda y: y["id"]): by[x["task"]].append(x)
    for t, xs in by.items():
        k = len(xs[0]["prompt"]["options"])
        pos = [x["answer"]["choice_index"] for x in xs]
        if pos != [i % k for i in range(len(xs))]: P("POSITION not i mod k", tier, t, pos)
        P(f"  {tier}/{t} positions", pos)
P("suite item keys:", sorted(easy[0].keys()))

# 5. blocklist
def norm(s):
    s = unicodedata.normalize("NFC", s).casefold()
    return "".join(ch for ch in s if not ch.isspace() and not unicodedata.category(ch).startswith("P"))
bl = art(R, "pbench", "blocklist-v0")
der = list(shards(bl / "derived")); idl = list(shards(bl / "ids"))
P("blocklist derived", len(der), "ids", len(idl), "registry", len(reg))
P("derived row0", json.dumps(der[0], ensure_ascii=False)); P("ids row0", json.dumps(idl[0], ensure_ascii=False))
exp = set()
for x in easy + main:
    q = x["prompt"]["question"]; a = x["answer"]["text"]
    exp.add(sha(norm(q))); exp.add(sha(norm(q) + "␞" + norm(a)))
got = {r["key"].split(":")[-1] for r in der}
P("derived keys recompute equal:", got == exp, len(exp))
P("derived sorted by key:", [r["key"] for r in der] == sorted(r["key"] for r in der))
P("ids layer == registry units:", {r["unit_id"] for r in idl} == {u["unit_id"] for u in reg})
# 학습 레코드 질문이 차단목록에 걸리나
tq = Counter()
for n in train:
    for x in train[n]:
        q = x["meta"]["qa"]["question"]; a = x["meta"]["qa"]["answer"]
        tq["q"] += sha(norm(q)) in got; tq["qa"] += sha(norm(q) + "␞" + norm(a)) in got
P("train hits on blocklist:", dict(tq))
# norm 충돌: 서로 다른 질문이 norm 후 같음
nq = Counter(norm(x["prompt"]["question"]) for x in easy + main)
P("norm question collisions in suites:", sum(v - 1 for v in nq.values() if v > 1))
