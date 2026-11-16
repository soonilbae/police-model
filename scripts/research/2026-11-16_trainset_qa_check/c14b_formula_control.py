"""14b. 차단목록 파생 열쇠 식(norm-1 + 구분자)의 양성 대조 — 차단목록의 article_number 항목을 법령 본문에서 다시 지어 같은 열쇠가 나오나."""
import sys, os, glob, json, re, unicodedata, hashlib, collections
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a90b9dcd7c124dabc/tools/trainset/src")
sys.path.insert(0, os.path.dirname(__file__))
from common import *
from pmodel_trainset import doctasks as D
SEP = "␞"
def norm(s):
    t = unicodedata.normalize("NFC", s).casefold()
    return "".join(ch for ch in t if not ch.isspace() and not unicodedata.category(ch).startswith("P"))
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
HEAD = re.compile(r"^## (제\s*(\d+)\s*조(?:\s*의\s*(\d+))?)[ \t]*(?:\((.+)\))?[ \t]*$")
laws = {}
for p in sorted(glob.glob(f"{REAL}/prep/law-clean/5d7fc3014a2d/documents/*.zst")):
    for d in iter_jsonl_zst(p):
        md = d.get("metadata") or {}
        if md.get("doc_kind") != "law_main": continue
        t = {}
        for ln in d["text"].split("\n"):
            m = HEAD.match(ln)
            if m:
                k = f"제{int(m.group(2))}조" + (f"의{int(m.group(3))}" if m.group(3) else "")
                t.setdefault(k, m.group(4))
        laws[d["id"]] = ((md.get("src") or {}).get("법령명_한글") or "", t)
BL = f"{REAL}/pbench/blocklist-v01/c071258a33a6/derived"
c = collections.Counter(); n = 0
for p in sorted(glob.glob(BL + "/*.zst")):
    for r in iter_jsonl_zst(p):
        iid = r["item_id"]
        if not iid.startswith("article_number:"): continue
        did, key = iid[len("article_number:"):].rsplit(":", 1)
        if did not in laws: c["no_doc"] += 1; continue
        law, t = laws[did]
        title = t.get(key)
        if not title: c["no_title"] += 1; continue
        q = D.ARTICLE_TMPL.format(law=law, title=title)
        if r["kind"] == "question": k = "sha256:" + sha(norm(q))
        elif r["kind"] == "question_answer": k = "sha256:" + sha(norm(q) + SEP + norm(key))
        elif r["kind"] == "title_answer": k = "sha256:" + sha("title_answer" + SEP + norm(title) + SEP + norm(key))
        else: continue
        c[(r["kind"], k == r["key"])] += 1
print(dict(c))
