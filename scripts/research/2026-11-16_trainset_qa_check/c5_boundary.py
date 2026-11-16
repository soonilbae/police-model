"""5. 경계(3) 독립 재계산: 기록 단위·문서 단위 보존, 차단목록 id·파생 층, v0.1 보존, 노출 열쇠 일치(4)."""
import sys, os, re, glob, json, collections, hashlib, unicodedata
sys.path.insert(0, os.path.dirname(__file__))
from common import *
from regunits import units
SEP = "␞"
def norm(s):
    t = unicodedata.normalize("NFC", s).casefold()
    return "".join(ch for ch in t if not ch.isspace() and not unicodedata.category(ch).startswith("P"))
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
def keys(q, a, t=None):
    ks = ["sha256:" + sha(norm(q)), "sha256:" + sha(norm(q) + SEP + norm(a))]
    if t and t.strip(): ks.append("sha256:" + sha("title_answer" + SEP + norm(t) + SEP + norm(a)))
    return ks

# 보존 목록 v0 / v0.1
held_rec, held_rec_doc, held_docs, held_items = set(), set(), set(), set()
pol = collections.Counter()
for u in units():
    pol[(u["kind"], u["train_policy"])] += 1
    if u["kind"] == "record":
        held_rec.add(u["doc_id"])
        if u["train_policy"] == "exclude_doc": held_rec_doc.add(u["doc_id"])
    elif u["kind"] == "doc": held_docs.add(u["doc_id"])
    elif u["kind"] == "item": held_items.add((u["doc_id"], u["item_key"]))
print("v0 단위", dict(pol))
v01 = f"{REAL}/pbench/id-registry-v01/a2c512702d56"
held_rec01 = set(); n01 = collections.Counter()
for p in sorted(glob.glob(v01 + "/units/*.zst")):
    for u in iter_jsonl_zst(p):
        n01[u["kind"]] += 1
        if u["kind"] == "record": held_rec01.add(u["doc_id"])
print("v0.1 단위", dict(n01), "record", len(held_rec01), "v0 record", len(held_rec), "v0⊂v0.1", held_rec <= held_rec01)
BL = f"{REAL}/pbench/blocklist-v01/c071258a33a6"
bl_ids = set()
for p in sorted(glob.glob(BL + "/ids/*.zst")):
    for r in iter_jsonl_zst(p): bl_ids.add(r.get("item_id") or r.get("id") or r.get("unit_id"))
bl_keys = set(); blk = collections.Counter()
for p in sorted(glob.glob(BL + "/derived/*.zst")):
    for r in iter_jsonl_zst(p): bl_keys.add(r["key"]); blk[r["kind"]] += 1
print("차단 id", len(bl_ids), "파생 열쇠", len(bl_keys), dict(blk))
# 보존 문서(레지스트리의 doc_id) → doc_ref 지문 대조 때문에 QA 입력 doc_ref 를 읽어 기록 id → doc_ref.doc_id
QA = {"aihub-115":"2369d81d2adc","aihub-criminal":"6e1e8df4a628","aihub-admin":"926dc93a912f","aihub-civil":"cac3f6bd185b",
      "aihub-mrc016":"4a20afd47c07","aihub-mrc151":"3fb4caa9da08","aihub-news-mrc":"d29454cbd011"}
tot = collections.Counter()
ek = collections.defaultdict(lambda: collections.defaultdict(set))  # qa_id -> kind -> exposure_key
mk_ex = {}
for src in SRCS:
    c = collections.Counter()
    docref = {}
    if src in QA:
        for p in sorted(glob.glob(f"{REAL}/ingest/{src}-qa/{QA[src]}/records/*.zst")):
            for r in iter_jsonl_zst(p):
                if r["id"] in held_rec_doc or r["id"] in held_rec:
                    docref[r["id"]] = (r.get("doc_ref") or {}).get("doc_id")
        held_doc_of_rec = {v for k, v in docref.items() if k in held_rec_doc and v}
        c["held_rec_in_this_source"] = sum(1 for k in docref)
    for kind in ["sft", "rl", "pref"]:
        for r in records(src, kind):
            m = r["meta"]
            c[kind + ":n"] += 1
            qid = (m.get("qa_ref") or {}).get("qa_id")
            if qid:
                if qid in held_rec: c[kind + ":HELD_RECORD"] += 1
                if qid in held_rec01: c[kind + ":HELD_RECORD_v01"] += 1
                if qid in bl_ids: c[kind + ":BL_ID"] += 1
                ek[qid][kind].add(m["exposure_key"])
                if m["exposure_key"] != f"qa:{qid}": c[kind + ":exposure_key_not_qa_id"] += 1
            sd = (m.get("context") or {}).get("doc_id") or m.get("source_doc_id")
            if src in QA and sd and sd in held_doc_of_rec: c[kind + ":HELD_DOC_VIA_RECORD"] += 1
            if sd in held_docs: c[kind + ":HELD_PREC_DOC"] += 1
            if m.get("unit_key") and (sd, m["unit_key"]) in held_items: c[kind + ":HELD_LAW_ITEM"] += 1
            if "prompt" in r and isinstance(r["prompt"], list):
                pass
            q = (m.get("qa") or {}).get("question"); a = (m.get("qa") or {}).get("answer")
            if q is not None and a is not None:
                if isinstance(a, list): a = " ".join(map(str, a))
                if any(k in bl_keys for k in keys(q, str(a))): c[kind + ":BL_DERIVED"] += 1
                c[kind + ":with_qa_text"] += 1
            if qid: c[kind + ":with_qid"] += 1
    print(src, json.dumps(c, ensure_ascii=False, sort_keys=True))
# 노출 열쇠: 같은 기록이 sft·rl·pref 에서 같은가
bad = 0; multi = 0
for q, d in ek.items():
    allv = set().union(*d.values())
    if len(allv) > 1: bad += 1
    if len(d) > 1: multi += 1
print("노출 열쇠 서로 다른 기록", bad, "여러 채널에 든 기록", multi, "전체", len(ek))
