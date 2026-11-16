"""14. 차단목록 파생 층 독립 열쇠의 양성 대조: 회차 2 법령 후보(why=blocklist) 가 내 열쇠 식으로 실제 걸리나, 그리고 QA 원천 입력 전체에 걸리는 기록 수."""
import sys, os, glob, json, unicodedata, hashlib, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *
SEP = "␞"
def norm(s):
    t = unicodedata.normalize("NFC", s).casefold()
    return "".join(ch for ch in t if not ch.isspace() and not unicodedata.category(ch).startswith("P"))
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
def keys(q, a, t=None):
    ks = ["sha256:" + sha(norm(q)), "sha256:" + sha(norm(q) + SEP + norm(a))]
    if t and t.strip(): ks.append("sha256:" + sha("title_answer" + SEP + norm(t) + SEP + norm(a)))
    return ks
BL = f"{REAL}/pbench/blocklist-v01/c071258a33a6/derived"
bl = {}
for p in sorted(glob.glob(BL + "/*.zst")):
    for r in iter_jsonl_zst(p): bl[r["key"]] = r["kind"]
rows = [json.loads(l) for l in open("/tmp/de6/law_cands.jsonl")]
print("후보 행 필드", list(rows[0]))
bk = [r for r in rows if r["why"] == "blocklist"]
hit = sum(1 for r in bk if any(k in bl for k in keys(r["q"], r["a"] if "a" in r else ""))) if bk else None
print("회차 2 blocklist 사유 후보", len(bk), "내 열쇠로 걸림", hit, "(정답이 필드 a 에 있다면)")
# QA 원천 전체 입력에서 걸림
QA = {"aihub-115": "2369d81d2adc", "aihub-criminal": "6e1e8df4a628", "aihub-admin": "926dc93a912f", "aihub-civil": "cac3f6bd185b",
      "aihub-mrc016": "4a20afd47c07", "aihub-mrc151": "3fb4caa9da08", "aihub-news-mrc": "d29454cbd011"}
for s, i in QA.items():
    n = h = 0
    for p in sorted(glob.glob(f"{REAL}/ingest/{s}-qa/{i}/records/*.zst")):
        for r in iter_jsonl_zst(p):
            a = r["answer"]
            ans = a.get("text") or (a["spans"][0]["text"] if a.get("spans") else "") or ""
            n += 1
            if any(k in bl for k in keys(r["prompt"]["question"] or "", ans)): h += 1
    print(s, "입력", n, "파생 열쇠 적중(원천 전체 — 질문+첫 답 기준)", h)
