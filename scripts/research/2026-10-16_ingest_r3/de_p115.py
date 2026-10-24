"""115 수지·문항 대조·근거 발췌 원인·렌더 표본 (제품 코드 import 없음).
사용: cd /tmp && python3 -I <this> <raw id> <text id> <qa id>
"""
import sys, os, json, re, unicodedata, collections, random
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from de_common import *

RAW, TXT, QA = sys.argv[1:4]
NFC = lambda s: unicodedata.normalize("NFC", s)
PREC_BODY = ["판시사항", "판결요지", "참조조문", "참조판례", "판례내용"]
ADJ_BODY = ["재결요지", "주문", "청구취지", "이유"]
WS = re.compile(r"\s+")


def load(fn):
    p = os.path.join(CORPUS, D115, fn)
    sz = os.path.getsize(p)
    stem = fn[:-5]
    try:
        j = json.load(open(p, encoding="utf-8"))
    except Exception as e:
        return dict(fn=fn, size=sz, kind="bad", err=str(e))
    if fn.startswith("SbL_"):
        hp, ha = "판례일련번호" in j, "행정심판재결례일련번호" in j
        if hp == ha:
            return dict(fn=fn, size=sz, kind="sbl_bad")
        k = "sbl_precedent" if hp else "sbl_adjudication"
        body = {f: j.get(f) for f in (PREC_BODY if hp else ADJ_BODY)}
        return dict(fn=fn, size=sz, kind=k, stem=stem[4:], serial=j.get("판례일련번호" if hp else "행정심판재결례일련번호"),
                    caseno=j.get("사건번호"), name=j.get("사건명"), body=body)
    if fn.startswith("Other_"):
        return dict(fn=fn, size=sz, kind="other_qa", id=j.get("id"), q=j.get("question"), a=j.get("answer"))
    items = [(x.get("question"), x.get("answer")) for x in (j.get("jdgmnInfo") or [])]
    ev = []
    for s in j.get("Summary") or []:
        for f in ("summ_contxt", "summ_pass"):
            v = s.get(f)
            if v:
                ev.append((f, v))
    return dict(fn=fn, size=sz, kind="issue_qa", stem=stem, caseno=(j.get("info") or {}).get("caseNo"), items=items, ev=ev)


def main():
    files = sorted(os.listdir(os.path.join(CORPUS, D115)))
    with Pool(48) as pool:
        recs = pool.map(load, files, chunksize=500)
    R = {}
    src = collections.Counter(); bytes_by = collections.Counter()
    for r in recs:
        src[r["kind"]] += 1; bytes_by[r["kind"]] += r["size"]
    src["issue_items"] = sum(len(r["items"]) for r in recs if r["kind"] == "issue_qa")
    src["issue_items_empty_q"] = sum(1 for r in recs if r["kind"] == "issue_qa" for q, a in r["items"] if not q)
    src["issue_items_empty_a"] = sum(1 for r in recs if r["kind"] == "issue_qa" for q, a in r["items"] if not a)
    src["issue_ev"] = sum(len(r["ev"]) for r in recs if r["kind"] == "issue_qa")
    src["issue_files_zero_items"] = sum(1 for r in recs if r["kind"] == "issue_qa" and not r["items"])
    lab = collections.Counter(a for r in recs if r["kind"] == "issue_qa" for q, a in r["items"])
    R["source"] = dict(counts=dict(src), bytes=dict(bytes_by), files=len(files), total_bytes=sum(bytes_by.values()), labels=dict(lab))
    # raw 색인
    raw = list(iter_art("aihub-115-raw", RAW, "index"))
    R["raw_index"] = dict(rows=len(raw), bytes=sum(x["size"] for x in raw))
    disk = {r["fn"]: r["size"] for r in recs}
    R["raw_index"]["size_mismatch"] = sum(1 for x in raw if disk.get(x["path"].rsplit("/", 1)[1]) != x["size"])
    # 문서
    sbl = {r["stem"]: r for r in recs if r["kind"].startswith("sbl_")}
    docs = {}; doc_by_stem = {}; kinds = collections.Counter(); roles = collections.Counter()
    for d in iter_art("aihub-115-text", TXT, "documents"):
        stem = d["metadata"]["raw_file_id"].rsplit("/", 1)[1][4:-5]
        docs[d["id"]] = d; doc_by_stem[stem] = d["id"]
        kinds[d["metadata"]["doc_kind"]] += 1; roles[d["metadata"].get("doc_role")] += 1
    R["text"] = dict(docs=len(docs), kinds=dict(kinds), roles=dict(roles), sbl_without_doc=sorted(set(sbl) - set(doc_by_stem))[:20],
                     sbl_without_doc_n=len(set(sbl) - set(doc_by_stem)))
    # QA
    exp = {}
    for r in recs:
        if r["kind"] == "issue_qa":
            for i, (q, a) in enumerate(r["items"], 1):
                exp[f"qa:aihub_115:{r['stem']}:{i}"] = ("issue", r, i - 1)
        elif r["kind"] == "other_qa":
            exp[f"qa:aihub_115:{r['id']}"] = ("other", r, None)
    got = {}
    mism = collections.Counter(); ex = collections.defaultdict(list)
    ev_cls = collections.Counter(); ev_ex = collections.defaultdict(list)
    nfcdoc_ws = {}
    def bad(k, *a):
        mism[k] += 1
        if len(ex[k]) < 5: ex[k].append(a)
    POL = {"긍정": "yes", "부정": "no", "불명": "unknown"}
    for q in iter_art("aihub-115-qa", QA, "records"):
        got[q["id"]] = 1
        e = exp.get(q["id"])
        if e is None:
            bad("unexpected_id", q["id"]); continue
        typ, r, i = e
        if typ == "other":
            if q["prompt"]["question"] != NFC(r["q"] or ""): bad("other_q", q["id"])
            if q["answer"]["text"] != (NFC(r["a"]) if r["a"] else None): bad("other_a", q["id"])
            if q["doc_ref"] is not None: bad("other_docref", q["id"])
            continue
        qq, aa = r["items"][i]
        if q["prompt"]["question"] != NFC(qq or ""): bad("issue_q", q["id"])
        if q["answer"]["label"] != (NFC(aa) if aa else None): bad("issue_label", q["id"], q["answer"]["label"], aa)
        if q["answer"]["polarity"] != (POL.get(aa, "unknown") if aa else None): bad("issue_pol", q["id"], q["answer"]["polarity"], aa)
        if [(x["src_field"], x["text"]) for x in q["evidence"]] != [(f, NFC(t)) for f, t in r["ev"]]: bad("issue_ev_list", q["id"])
        dr = q["doc_ref"]; s = sbl.get(r["stem"])
        exp_doc = doc_by_stem.get(r["stem"])
        if dr["src_value"] != r["caseno"]: bad("docref_value", q["id"])
        if (dr["doc_id"] if dr["resolved"] else None) != exp_doc: bad("docref_doc", q["id"], dr, exp_doc)
        km = s is not None and exp_doc is not None and s["caseno"] != r["caseno"]
        if km != ("doc_ref_key_mismatch" in q["triage"]["flags"]): bad("key_mismatch_flag", q["id"])
        if km and i == 0: mism["key_mismatch_files"] += 1
        # 근거
        if not dr["resolved"]:
            continue
        text = docs[dr["doc_id"]]["text"]
        if dr["doc_id"] not in nfcdoc_ws:
            nfcdoc_ws.clear()
            body = "\n".join(v for v in s["body"].values() if v)
            nfcdoc_ws[dr["doc_id"]] = (WS.sub("", text), NFC(body), WS.sub("", NFC(body)))
        tws, body, bws = nfcdoc_ws[dr["doc_id"]]
        for x in q["evidence"]:
            t = x["text"]
            if x["start"] is not None:
                if text[x["start"]:x["end"]] != t: bad("ev_located_text_mismatch", q["id"])
                if text.find(t) != x["start"]: bad("ev_not_first_occurrence", q["id"])
                if i == 0: ev_cls["located"] += 1
                continue
            if t in text: bad("ev_unlocated_but_present", q["id"], t[:60]); continue
            if i: continue  # 근거 분류는 파일당 한 번(문항마다 같은 Summary)
            tw = WS.sub("", t)
            if t in body: c = "a_exact_in_source_body(render_changed)"
            elif tw in tws: c = "b_ws_only"
            elif tw in bws: c = "c_ws_only_in_source_not_render"
            else:
                # 앞 40자(공백 무시)만이라도 있나
                c = "d_not_found_prefix40_hit" if tw[:40] in tws else "e_not_found"
            ev_cls[f"{x['src_field']}:{c}"] += 1
            if len(ev_ex[c]) < 6: ev_ex[c].append((q["id"], x["src_field"], t[:300]))
    R["qa"] = dict(expected=len(exp), got=len(got), missing=sorted(set(exp) - set(got))[:20], missing_n=len(set(exp) - set(got)),
                   mismatch=dict(mism), examples={k: v for k, v in ex.items()})
    R["evidence_per_file"] = dict(ev_cls); R["evidence_examples"] = ev_ex
    dump("p115_balance.json", R)
    print(json.dumps({k: v for k, v in R.items() if k != "evidence_examples"}, ensure_ascii=False, indent=1)[:6000])


if __name__ == "__main__":
    main()
