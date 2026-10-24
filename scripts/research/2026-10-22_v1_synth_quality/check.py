"""v1 표본을 원문 청크와 대조해 자동 품질 지표를 낸다 (읽기 전용).

사용: python -I check.py <v1_artifacts_root> <work_dir>
  - <work_dir>/sample_*.jsonl (profile.py 산출) 을 읽고
  - 원문 청크를 v1 chunks 색인에서 찾아 붙여 <work_dir>/joined_*.jsonl, <work_dir>/metrics.json 을 쓴다.
"""
import collections
import json
import os
import re
import sys

SETS = ["pt_channels", "precedent_qa", "law_qa", "academic_qa", "manual_qa", "book1_qa"]

NUM = re.compile(r"\d+(?:[.,]\d+)*")
ARTICLE = re.compile(r"제\s*\d+\s*조(?:\s*의\s*\d+)?")
CASENO = re.compile(r"\d{2,4}\s*[가-힣]{1,3}\s*\d{1,6}")
NEG = re.compile(r"않|없|아니|못하|불가|금지")
HANJA = re.compile(r"[一-鿿]")
LATIN = re.compile(r"[A-Za-z]{3,}")
END_OK = re.compile(r"[.?!。」”\")\]다요음함]\s*$")
CTX = re.compile(r"본문|위 글|위 자료|제시문|이 글|이 자료|이 판결|이 사건|위 사건|이 문서|해당 자료|위의")
META = re.compile(r"개정|시행일|신설|공포|전문개정|삭제\s*<|일부개정")
REFUSAL = re.compile(r"죄송|제공할 수 없|답변할 수 없|자료가 없|알 수 없습니다")


def norm(s):
    return re.sub(r"\s+", "", s or "")


def bigrams(s):
    s = norm(s)
    return collections.Counter(s[i:i + 2] for i in range(len(s) - 1))


def load_sources(root, ids):
    """chunk_id 집합 → 원문 text. 색인으로 파일을 좁힌다."""
    docs = {cid.split("#c")[0] if "#c" in cid else cid: None for cid in ids}
    want_files = collections.defaultdict(set)
    with open(os.path.join(root, "data/material/chunks/index.jsonl"), encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["doc_id"] in docs:
                want_files[r["chunks_file"]].add(r["doc_id"])
    out = {}
    for path, _ in want_files.items():
        with open(os.path.join(root, path), encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if r["chunk_id"] in ids:
                    out[r["chunk_id"]] = r["text"]
    return out


def rephrase_metrics(src, out):
    m = {}
    sn, on = set(NUM.findall(src)), set(NUM.findall(out))
    m["num_src"] = len(sn)
    m["num_missing"] = len(sn - on)
    m["num_added"] = len(on - sn)
    sa, oa = set(map(norm, ARTICLE.findall(src))), set(map(norm, ARTICLE.findall(out)))
    m["art_src"] = len(sa)
    m["art_missing"] = len(sa - oa)
    m["art_added"] = len(oa - sa)
    sc, oc = set(map(norm, CASENO.findall(src))), set(map(norm, CASENO.findall(out)))
    m["case_missing"] = len(sc - oc)
    m["case_added"] = len(oc - sc)
    m["neg_delta"] = len(NEG.findall(out)) - len(NEG.findall(src))
    m["len_ratio"] = len(norm(out)) / max(1, len(norm(src)))
    sb, ob = bigrams(src), bigrams(out)
    m["novel_bigram_share"] = sum((ob - sb).values()) / max(1, sum(ob.values()))
    m["out_truncated"] = not END_OK.search(out)
    m["src_truncated"] = not END_OK.search(src)
    m["hanja_added"] = len(HANJA.findall(out)) > len(HANJA.findall(src))
    m["latin_added"] = len(set(LATIN.findall(out)) - set(LATIN.findall(src)))
    m["refusal"] = bool(REFUSAL.search(out))
    m["header_kept"] = out.split("\n", 1)[0].strip() == src.split("\n", 1)[0].strip()
    return m


def qa_metrics(r, src):
    p = r.get("parsed") or {}
    fmt = r["format_id"]
    q = p.get("question") or p.get("statement") or ""
    ans = p.get("answer") or p.get("correct") or p.get("label") or ""
    ev = p.get("evidence") or ""
    ns = norm(src)
    m = {"fmt": fmt}
    m["q_chars"] = len(q)
    m["a_chars"] = len(ans)
    m["ev_in_src"] = norm(ev) in ns if ev else None
    if fmt in ("f_cloze_short", "f_fact_lookup", "f_mcq4"):
        m["ans_in_src"] = norm(ans) in ns if ans else None
        m["ans_in_q"] = bool(ans) and norm(ans) in norm(q)
    if fmt == "f_why_how":
        ab, sb = bigrams(ans), bigrams(src)
        m["why_ans_grounded"] = sum((ab & sb).values()) / max(1, sum(ab.values()))
        m["why_has_reason_marker"] = bool(re.search(r"때문|위하여|위해|므로|으로써|이유|목적", ans))
    if fmt == "f_truefalse":
        m["label"] = ans
        m["stmt_eq_ev"] = norm(q) == norm(ev)
        m["stmt_in_src"] = norm(q) in ns
    if fmt == "f_mcq4":
        m["mcq_template"] = "template" in p
        opts = r.get("options") or []
        m["mcq_n_opts"] = len(opts)
        m["mcq_opts_in_src"] = sum(1 for o in opts if norm(o) in ns)
        if opts and r.get("answer_index") is not None:
            lens = [len(o) for o in opts]
            ai = r["answer_index"]
            m["mcq_ans_longest"] = lens[ai] == max(lens) and lens.count(max(lens)) == 1
            m["mcq_ans_pos"] = ai
    m["ctx_dependent"] = bool(CTX.search(q))
    m["meta_q"] = bool(META.search(q + " " + ans))
    m["refusal"] = bool(REFUSAL.search(q + ans))
    return m


def summarize(rows, keys_bool, keys_num):
    s = {"n": len(rows)}
    for k in keys_bool:
        v = [x[k] for x in rows if x.get(k) is not None]
        if v:
            s[k] = round(100 * sum(bool(t) for t in v) / len(v), 1)
    for k in keys_num:
        v = sorted(x[k] for x in rows if x.get(k) is not None)
        if v:
            s[k + "_p50"] = round(v[len(v) // 2], 3)
            s[k + "_p90"] = round(v[int(len(v) * 0.9)], 3)
            s[k + "_gt0_pct"] = round(100 * sum(1 for t in v if t > 0) / len(v), 1)
    return s


def main():
    root, wd = sys.argv[1], sys.argv[2]
    samples = {s: [json.loads(l) for l in open(os.path.join(wd, f"sample_{s}.jsonl"), encoding="utf-8")] for s in SETS}
    ids = {r["chunk_id"] for rs in samples.values() for r in rs}
    src = load_sources(root, ids)
    metrics = {}
    for s, rs in samples.items():
        rows = []
        with open(os.path.join(wd, f"joined_{s}.jsonl"), "w", encoding="utf-8") as f:
            for r in rs:
                t = src.get(r["chunk_id"])
                if t is None:
                    continue
                if s == "pt_channels":
                    m = rephrase_metrics(t, r.get("text", ""))
                    m["channel"] = r.get("channel")
                    m["revised"] = r.get("revised")
                else:
                    m = qa_metrics(r, t)
                rows.append(m)
                f.write(json.dumps({"rec": r, "src": t, "m": m}, ensure_ascii=False) + "\n")
        if s == "pt_channels":
            out = {"all": summarize(rows, ["out_truncated", "src_truncated", "hanja_added", "refusal", "header_kept"],
                                    ["num_missing", "num_added", "art_missing", "art_added", "case_missing", "case_added",
                                     "len_ratio", "novel_bigram_share", "latin_added"])}
            out["any_fact_drift_pct"] = round(100 * sum(1 for x in rows if x["num_added"] or x["art_added"] or x["case_added"] or x["num_missing"] or x["art_missing"] or x["case_missing"]) / max(1, len(rows)), 1)
            out["added_fact_pct"] = round(100 * sum(1 for x in rows if x["num_added"] or x["art_added"] or x["case_added"]) / max(1, len(rows)), 1)
            out["neg_changed_pct"] = round(100 * sum(1 for x in rows if x["neg_delta"] != 0) / max(1, len(rows)), 1)
            out["truncated_new_pct"] = round(100 * sum(1 for x in rows if x["out_truncated"] and not x["src_truncated"]) / max(1, len(rows)), 1)
            out["by_channel"] = dict(collections.Counter(x["channel"] for x in rows))
            for ch in out["by_channel"]:
                sub = [x for x in rows if x["channel"] == ch]
                out["ch_" + ch] = {
                    "n": len(sub),
                    "added_fact_pct": round(100 * sum(1 for x in sub if x["num_added"] or x["art_added"] or x["case_added"]) / len(sub), 1),
                    "missing_fact_pct": round(100 * sum(1 for x in sub if x["num_missing"] or x["art_missing"] or x["case_missing"]) / len(sub), 1),
                    "len_ratio_p50": round(sorted(x["len_ratio"] for x in sub)[len(sub) // 2], 3),
                }
        else:
            out = {"all": summarize(rows, ["ev_in_src", "ans_in_src", "ans_in_q", "ctx_dependent", "meta_q", "refusal"], ["q_chars", "a_chars"])}
            byf = collections.defaultdict(list)
            for x in rows:
                byf[x["fmt"]].append(x)
            for fmt, sub in sorted(byf.items()):
                out[fmt] = summarize(sub, ["ev_in_src", "ans_in_src", "ans_in_q", "ctx_dependent", "meta_q", "why_has_reason_marker",
                                           "stmt_eq_ev", "stmt_in_src", "mcq_template", "mcq_ans_longest"],
                                     ["why_ans_grounded", "mcq_opts_in_src", "a_chars"])
                if fmt == "f_truefalse":
                    out[fmt]["labels"] = dict(collections.Counter(x["label"] for x in sub))
                if fmt == "f_mcq4":
                    out[fmt]["ans_pos"] = dict(collections.Counter(x.get("mcq_ans_pos") for x in sub))
        out["matched_src"] = len(rows)
        metrics[s] = out
    with open(os.path.join(wd, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=1)
    print(json.dumps(metrics, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
