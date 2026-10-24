"""016 표본 눈 대조: (a) GFM 표 문단 + 답이 여러 번 나오는 표 문항 (b) 칸 글자 줄 문단 (c) 답 글자가 제목에도 있는 스팬.
사용: cd /tmp && python3 -I <this> <text id> <qa id>  (시드 고정 순서로 각 1~2건)"""
import sys, os, json, unicodedata, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from de_common import *
TXT, QA = sys.argv[1:3]
src = {}
for fn in sorted(os.listdir(os.path.join(CORPUS, D016))):
    for d in json.load(open(os.path.join(CORPUS, D016, fn), encoding="utf-8"))["data"]:
        for p in d["paragraphs"]:
            for q in p["qas"]:
                src[q["question_id"]] = (d, p, q)
docs = {d["id"]: d["text"] for d in iter_art("aihub-mrc016-text", TXT, "documents")}
pick = {"a_gfm_multi": [], "b_flat_multi": [], "c_title_too": []}
recs = sorted(iter_art("aihub-mrc016-qa", QA, "records"), key=lambda r: hashlib.sha256(r["id"].encode()).hexdigest())
for r in recs:
    sps = r["answer"]["spans"]
    if not sps: continue
    d, p, q = src[r["metadata"]["src_item_id"]]; S = p["context"]; T = q["answers"]["text"]
    t = docs[r["doc_ref"]["doc_id"]]; title = t.split("\n", 1)[0]
    if len(T) < 2: continue
    if r["metadata"]["subset"] == "tableqa" and S.count(T) >= 3 and "\n| " in t and len(pick["a_gfm_multi"]) < 2: pick["a_gfm_multi"].append((r, d, p, q, t))
    elif r["metadata"]["subset"] == "tableqa" and S.count(T) >= 2 and "\n| " not in t and len(pick["b_flat_multi"]) < 1: pick["b_flat_multi"].append((r, d, p, q, t))
    elif r["metadata"]["subset"] == "span_extraction" and len(T) >= 3 and T in title and S.count(T) >= 2 and len(pick["c_title_too"]) < 1: pick["c_title_too"].append((r, d, p, q, t))
    if all(len(v) >= (2 if k == "a_gfm_multi" else 1) for k, v in pick.items()): break
for k, v in pick.items():
    for r, d, p, q, t in v:
        sp = r["answer"]["spans"][0]; S = p["context"]; s = q["answers"]["answer_start"]; T = q["answers"]["text"]
        print("=" * 10, k, r["id"], r["metadata"]["offset_method"], "Q:", q["question"], "| A:", repr(T), "| 원천 start", s, "출현수", S.count(T))
        print("--원천 context (답 앞뒤 300):", S[max(0, s - 300):s].replace("\n", "⏎"), "【【", S[s:s + len(T)], "】】", S[s + len(T):s + len(T) + 200].replace("\n", "⏎"))
        print("--렌더 text (span 앞뒤):"); print(t[max(0, sp["start"] - 500):sp["start"]] + "【【" + t[sp["start"]:sp["end"]] + "】】" + t[sp["end"]:sp["end"] + 300])
        print()
