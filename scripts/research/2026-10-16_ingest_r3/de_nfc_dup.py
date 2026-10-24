"""NFC·어절 길이·QA 중복 묶음 표본. 사용: cd /tmp && python3 -I <this> <115 text> <115 qa> <016 text> <016 qa>"""
import sys, os, json, unicodedata, collections, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from de_common import *
t115, q115, t016, q016 = sys.argv[1:5]
out = {}
for name, tid in (("aihub-115-text", t115), ("aihub-mrc016-text", t016)):
    c = collections.Counter()
    for d in iter_art(name, tid, "documents"):
        t = d["text"]; c["docs"] += 1
        if not unicodedata.is_normalized("NFC", t): c["not_nfc"] += 1
        w = re.findall(r"\S+", t); hw = [x for x in w if re.search(r"[가-힣]", x)]
        if hw and sum(len(x) for x in hw) / len(hw) > 4.5 and len(hw) > 20: c["avg_eojeol_gt_4.5"] += 1
        if re.search(r"\[\[?(page|쪽)|<!--\s*page", t, re.I): c["page_marker"] += 1
    out[name] = dict(c)
for name, qid in (("aihub-115-qa", q115), ("aihub-mrc016-qa", q016)):
    c = collections.Counter(); groups = collections.defaultdict(list)
    for r in iter_art(name, qid, "records"):
        s = json.dumps([r["prompt"], r["answer"], [e["text"] for e in r["evidence"]]], ensure_ascii=False)
        if not unicodedata.is_normalized("NFC", s): c["not_nfc"] += 1
        g = r["triage"]["dup_group"]
        if g: groups[g].append((r["id"], r["prompt"]["question"][:60], (r["answer"]["label"] or r["answer"]["text"] or "")[:40], (r["doc_ref"] or {}).get("doc_id")))
    c["dup_groups"] = len(groups); c["dup_records"] = sum(len(v) for v in groups.values())
    out[name] = dict(c); out[name + ":dup_samples"] = list(groups.values())[:3]
print(json.dumps(out, ensure_ascii=False, indent=1))
dump("nfc_dup.json", out)
