"""016 수지·문항 대조·스팬 「같은 자리」 독립 판정·제외 분포 (제품 코드 import 없음).
사용: cd /tmp && python3 -I <this> <raw id> <text id> <qa id>
같은 자리 판정: 원천 context 에서 답 T 가 answer_start 이전에 몇 번 나왔나(k) vs 렌더 text 의 본문부(제목 줄 뒤)에서
NFC(T) 가 기록된 start 이전에 몇 번 나왔나(k'). k != k' 이면 엉뚱한 자리 후보(렌더가 출현을 만들거나 없앤 경우도 여기에 듦 → 눈으로)."""
import sys, os, json, re, unicodedata, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from de_common import *
RAW, TXT, QA = sys.argv[1:4]
NFC = lambda s: unicodedata.normalize("NFC", s) if isinstance(s, str) else s
KIND = {"span_extraction": "span", "span_extraction_how": "span", "tableqa": "span", "text_entailment": "boolean", "multiple_choice": "choice"}


def occ_before(hay, needle, pos):
    n = 0; i = hay.find(needle)
    while 0 <= i < pos:
        n += 1; i = hay.find(needle, i + 1)
    return n


def main():
    src = {}; ctx = {}; c = collections.Counter(); bytes_ = 0
    doc_splits = collections.defaultdict(set); first_ctx = {}; diff_ctx = 0
    for fn in sorted(os.listdir(os.path.join(CORPUS, D016))):
        p = os.path.join(CORPUS, D016, fn); bytes_ += os.path.getsize(p)
        sub = fn[3:-5]; split = {"TL": "train", "VL": "val"}[fn[:2]]
        j = json.load(open(p, encoding="utf-8"))
        for d in j["data"]:
            c["data"] += 1
            for para in d["paragraphs"]:
                c["paragraphs"] += 1
                key = (d["doc_id"], para["context_id"])
                if key in first_ctx and first_ctx[key] != para["context"]: diff_ctx += 1
                first_ctx.setdefault(key, para["context"])
                if not para["qas"]: c["para_no_qa"] += 1
                for q in para["qas"]:
                    c["qas"] += 1; c[f"sub:{sub}"] += 1
                    doc_splits[d["doc_id"]].add(split)
                    if q["question_id"] in src: c["dup_question_id"] += 1
                    src[q["question_id"]] = (sub, split, d, para, q)
    conflict_docs = {k for k, v in doc_splits.items() if len(v) > 1}
    c["split_conflict_docs"] = len(conflict_docs)
    c["split_conflict_records"] = sum(1 for v in src.values() if v[2]["doc_id"] in conflict_docs)
    c["unique_doc_ctx_with_qa"] = len({(v[2]["doc_id"], v[3]["context_id"]) for v in src.values()})
    c["same_key_diff_context"] = diff_ctx
    c["source_bytes"] = bytes_
    # 원천 오프셋 무효
    inv = 0
    for sub, split, d, para, q in src.values():
        a = q["answers"]; s = a.get("answer_start")
        if a.get("text") and s is not None and sub != "multiple_choice" and sub != "text_entailment":
            if para["context"][s:s + len(a["text"])] != a["text"]: inv += 1
        if a.get("clue_text") and a.get("clue_start") is not None:
            if para["context"][a["clue_start"]:a["clue_start"] + len(a["clue_text"])] != a["clue_text"]: inv += 1
    c["source_offset_invalid(answer+clue)"] = inv
    # 문서
    docs = {}; roles = collections.Counter(); colon2 = 0
    for d in iter_art("aihub-mrc016-text", TXT, "documents"):
        docs[d["id"]] = d; roles[(d["metadata"]["doc_kind"], d["metadata"].get("doc_role"))] += 1
        if d["id"].count(":") > 2: colon2 += 1
    c["docs"] = len(docs); c["docs_colon2"] = colon2
    # QA
    M = collections.Counter(); EX = collections.defaultdict(list); used_docs = set()
    fail_cls = collections.Counter(); ev_cls = collections.Counter(); pos = collections.Counter()
    def bad(k, *a):
        M[k] += 1
        if len(EX[k]) < 6: EX[k].append(a)
    got = set()
    for r in iter_art("aihub-mrc016-qa", QA, "records"):
        qid = r["metadata"]["src_item_id"]; got.add(qid)
        if r["id"] != f"qa:aihub_mrc016:{qid}": bad("id_form", r["id"])
        sub, split, d, para, q = src[qid]
        a = q["answers"]
        k = "unanswerable" if q["is_impossible"] else KIND[sub]
        if r["kind"] != k: bad("kind", qid, r["kind"], k)
        if r["metadata"]["subset"] != sub: bad("subset", qid)
        if r["metadata"]["src_split"] != split: bad("split", qid)
        if r["prompt"]["question"] != NFC(q["question"]): bad("question", qid)
        if ("split_conflict" in r["triage"]["flags"]) != (d["doc_id"] in conflict_docs): bad("split_conflict_flag", qid)
        did = r["doc_ref"]["doc_id"]; used_docs.add(did)
        if did not in docs: bad("doc_missing_in_current_text", qid, did); continue
        doc = docs[did]
        if doc["metadata"]["src"]["context_id"] != para["context_id"] or doc["metadata"]["src"]["doc_id"] != d["doc_id"]: bad("doc_wrong", qid)
        if r["group_id"] != f"aihub_mrc016:{did}": bad("group", qid)
        if k == "choice":
            opts = [o["text"] for o in r["prompt"]["options"]]
            if opts != [NFC(x) for x in a["options"]]: bad("options_order", qid)
            ci = next((i for i, o in enumerate(a["options"]) if NFC(o) == NFC(a["text"])), None)
            if r["answer"]["choice_index"] != ci: bad("choice_index", qid, r["answer"]["choice_index"], ci)
            pos[ci] += 1
        if k == "boolean":
            if r["answer"]["label"] != a["text"] or r["answer"]["polarity"] != {"Yes": "yes", "No": "no"}.get(a["text"], "unknown"): bad("bool", qid)
        text = doc["text"]; body_off = text.index("\n\n") + 2 if "\n\n" in text else len(text)
        S = para["context"]
        spans = r["answer"]["spans"] if k == "span" else (r["answer"]["plausible_spans"] if k == "unanswerable" else [])
        if k in ("span", "unanswerable"):
            T = a["text"]; s = a["answer_start"]
            if not spans:
                if "span_relocate_failed" not in (r["triage"]["flags"] + [r["triage"]["exclude_reason"]]): bad("empty_span_no_flag", qid)
                if NFC(T) in text: bad("relocate_failed_but_present", qid, T)
                cls = []
                if "\n" in T: cls.append("newline")
                if "<br" in T.lower(): cls.append("br")
                if re.search(r"</?t[dhr]|</?table|</?tbody", T, re.I): cls.append("table_tag")
                if re.search(r"<[^>]*$|^[^<]*>", T): cls.append("broken_tag")
                if "  " in T: cls.append("double_space")
                if T != T.strip(): cls.append("edge_space")
                if not cls:
                    tw = re.sub(r"\s+", "", NFC(T)); xw = re.sub(r"\s+", "", text)
                    cls.append("ws_only" if tw in xw else "other")
                    if len(EX["fail_other"]) < 8 and cls == ["other"]: EX["fail_other"].append((qid, sub, T, S[max(0, s - 20):s + len(T) + 20]))
                key = "+".join(cls) + f"|{k}"; fail_cls[key] += 1
                if len(EX["fail:" + key]) < 3: EX["fail:" + key].append((qid, sub, T[:120]))
                if k == "span" and r["triage"]["exclude_reason"] != "span_relocate_failed": bad("fail_not_excluded", qid)
                if k == "unanswerable" and r["triage"]["exclude_reason"] is not None: bad("unans_excluded", qid)
            for sp in spans:
                if text[sp["start"]:sp["end"]] != sp["text"]: bad("span_text_mismatch", qid)
                if sp["text"] != NFC(T): bad("span_text_not_nfc_T", qid)
                if S[s:s + len(T)] == T and T:
                    k1 = occ_before(S, T, s); k2 = occ_before(text[body_off:], NFC(T), sp["start"] - body_off)
                    multi = S.count(T) > 1
                    M["spans_checked"] += 1; M["spans_multi_occ"] += multi
                    if sp["start"] < body_off: bad("span_in_title", qid, T)
                    elif k1 != k2: bad("occ_index_mismatch", qid, sub, T, k1, k2, r["metadata"]["offset_method"])
                else:
                    M["spans_src_offset_invalid"] += 1
        for e in r["evidence"]:
            if e["start"] is None:
                T = a["clue_text"]; cls = []
                if NFC(T) in text: bad("ev_unlocated_but_present", qid)
                if "\n" in T: cls.append("newline")
                if "<br" in T.lower(): cls.append("br")
                if re.search(r"</?t[dhr]|</?table", T, re.I): cls.append("table_tag")
                if not cls:
                    cls.append("ws_only" if re.sub(r"\s+", "", NFC(T)) in re.sub(r"\s+", "", text) else "other")
                    if cls == ["other"] and len(EX["ev_other"]) < 6: EX["ev_other"].append((qid, sub, T[:200]))
                ev_cls["+".join(cls) + f"|{sub}"] += 1
            else:
                if text[e["start"]:e["end"]] != e["text"]: bad("ev_text_mismatch", qid)
                cs = a["clue_start"]; T = a["clue_text"]
                if cs is not None and S[cs:cs + len(T)] == T:
                    k1 = occ_before(S, T, cs); k2 = occ_before(text[body_off:], NFC(T), e["start"] - body_off)
                    M["ev_checked"] += 1
                    if k1 != k2: bad("ev_occ_index_mismatch", qid, T[:80], k1, k2)
    M["missing"] = len(set(src) - got); M["got"] = len(got)
    M["orphan_docs"] = len(set(docs) - used_docs)
    R = dict(source=dict(c), roles={f"{a}|{b}": v for (a, b), v in roles.items()}, check=dict(M), relocate_fail_cls=dict(fail_cls),
             evidence_unlocated_cls=dict(ev_cls), choice_pos=dict(pos), examples=EX)
    dump("m016_balance.json", R)
    print(json.dumps({k: v for k, v in R.items() if k != "examples"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
