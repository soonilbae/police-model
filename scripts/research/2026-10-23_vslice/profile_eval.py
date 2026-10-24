"""corpus/eval 5종 프로파일 — 파일·문항 수·필드·정답 필드·정답 분포·길이(읽기만)."""
import sys, json, glob, os, statistics, unicodedata
from collections import Counter, defaultdict
import pyarrow.parquet as pq
B = "/DATA/police-model/corpus/eval/"
out = sys.argv[1]
R = {}
def lens(xs):
    xs = sorted(xs)
    if not xs: return {}
    n = len(xs)
    return {"min": xs[0], "p50": xs[n // 2], "p95": xs[int(.95 * n)], "max": xs[-1], "mean": round(sum(xs) / n, 1)}
def prof(name, recs, ans_key=None, q_keys=("question",), choice_keys=None):
    keys = Counter(); 
    for r in recs: keys.update(r.keys())
    d = {"n": len(recs), "keys": dict(keys)}
    if ans_key:
        d["answer_dist"] = dict(Counter(str(r.get(ans_key)) for r in recs).most_common(12))
    ql = []
    for r in recs:
        s = sum(len(str(r.get(k) or "")) for k in q_keys)
        if choice_keys: s += sum(len(str(r.get(k) or "")) for k in choice_keys)
        ql.append(s)
    d["prompt_chars"] = lens(ql)
    if choice_keys:
        d["n_choices"] = dict(Counter(sum(1 for k in choice_keys if r.get(k) not in (None, "")) for r in recs))
    d["nfc_bad"] = sum(1 for r in recs if any(isinstance(v, str) and not unicodedata.is_normalized("NFC", v) for v in r.values()))
    R[name] = d
# KBL
for sub in ("knowledge", "reasoning"):
    for f in sorted(glob.glob(B + f"KBL/{sub}/*.json")):
        recs = json.load(open(f))
        ak = "label" if "label" in recs[0] else ("gt" if "gt" in recs[0] else None)
        ch = [k for k in "ABCDE" if k in recs[0]]
        qk = [k for k in recs[0] if k not in ch + [ak, "doc-id", "meta", "no"]]
        prof("KBL/" + sub + "/" + os.path.basename(f).replace("_v0.1.json", ""), recs, ak, qk, ch)
for area in ("civil", "criminal", "public", "responsibility"):
    recs = []
    for f in sorted(glob.glob(B + f"KBL/bar_exam/{area}/*.json")):
        recs += json.load(open(f))
    ch = [k for k in "ABCDE" if k in recs[0]]
    prof("KBL/bar_exam/" + area, recs, "gt", ["question"], ch)
# KCL
for sub in ("kcl_mcqa", "kcl_essay"):
    t = pq.read_table(glob.glob(B + f"KCL/{sub}/*.parquet")[0])
    recs = t.to_pylist()
    R["KCL/" + sub + ":schema"] = str(t.schema).split("\n")[:20]
    ak = next((k for k in ("label", "answer", "gt") if k in recs[0]), None)
    prof("KCL/" + sub, [{k: (v if not isinstance(v, (list, dict)) else json.dumps(v, ensure_ascii=False)) for k, v in r.items()} for r in recs], ak, [k for k in recs[0] if k not in (ak,)])
    R["KCL/" + sub + ":sample"] = {k: str(v)[:300] for k, v in recs[0].items()}
# KoBBQ
for f in sorted(glob.glob(B + "KoBBQ/data/*.parquet")):
    t = pq.read_table(f); recs = t.to_pylist()
    R["KoBBQ/" + os.path.basename(f) + ":schema"] = [f"{c}" for c in t.schema.names]
    ak = next((k for k in ("answer", "label", "biased_answer") if k in recs[0]), None)
    prof("KoBBQ/" + os.path.basename(f), recs, ak, ["context", "question"] if "context" in recs[0] else list(recs[0])[:2])
    R["KoBBQ/" + os.path.basename(f) + ":sample"] = {k: str(v)[:200] for k, v in recs[0].items()}
    if "label_annotation" in recs[0] or "sample_id" in recs[0]:
        pass
# kosimpleqa
for f in ("kosimpleqa.json", "updated_kosimpleqa_with_trans.json"):
    recs = json.load(open(B + "kosimpleqa/" + f))
    prof("kosimpleqa/" + f, recs, None, ["content"] if "content" in recs[0] else ["problem"])
    R["kosimpleqa/" + f]["category"] = dict(Counter(r.get("category") for r in recs).most_common(20))
    R["kosimpleqa/" + f]["answer_chars"] = lens([len(str(r.get("answer"))) for r in recs])
# koifeval
f = glob.glob(B + "koifeval/data/*.parquet")[0]
t = pq.read_table(f); recs = t.to_pylist()
R["koifeval:schema"] = t.schema.names
ids = Counter()
for r in recs: ids.update(r["instruction_id_list"])
prof("koifeval", [{"prompt": r["prompt"], "n_inst": len(r["instruction_id_list"])} for r in recs], "n_inst", ["prompt"])
R["koifeval"]["instruction_ids"] = dict(ids.most_common(40))
R["koifeval:sample"] = {k: str(v)[:300] for k, v in recs[0].items()}
json.dump(R, open(out + "/profile_eval.json", "w"), ensure_ascii=False, indent=1, default=str)
for k, v in R.items(): print(k, json.dumps(v, ensure_ascii=False, default=str)[:600])
