"""016 어절 평균 > 4.5 문서: 원천 context(태그·<br> 를 공백으로) 도 같은가 → 원천 사실 vs 렌더 결함.
사용: cd /tmp && python3 -I <this> <text id>"""
import sys, os, json, re, collections, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from de_common import *
TXT = sys.argv[1]
src = {}
for fn in sorted(os.listdir(os.path.join(CORPUS, D016))):
    for d in json.load(open(os.path.join(CORPUS, D016, fn), encoding="utf-8"))["data"]:
        for p in d["paragraphs"]:
            src.setdefault(f"aihub_mrc016:{d['doc_id']}:{p['context_id']}", p["context"])
def avg(t):
    hw = [x for x in re.findall(r"\S+", t) if re.search(r"[가-힣]", x)]
    return (sum(len(x) for x in hw) / len(hw), len(hw)) if hw else (0, 0)
c = collections.Counter(); ex = []
for d in iter_art("aihub-mrc016-text", TXT, "documents"):
    body = d["text"].split("\n", 1)[1] if "\n" in d["text"] else ""
    a, n = avg(body)
    if n <= 20 or a <= 4.5: continue
    s = html.unescape(re.sub(r"<[^>]+>", " ", src[d["id"]]))
    b, _ = avg(s)
    k = "src_also_gt_4.5" if b > 4.5 else "render_only"
    c[k] += 1
    if abs(a - b) > 0.3: c["delta_gt_0.3"] += 1
    if (k == "render_only" or abs(a - b) > 0.3) and len(ex) < 5: ex.append((d["id"], round(a, 2), round(b, 2), body[:300]))
print(dict(c)); [print(x) for x in ex]
dump("m016_eojeol.json", {"counts": dict(c), "examples": ex})
