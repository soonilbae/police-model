"""016 지문 렌더 전수 점검(GFM 표 모양·잔여 태그·&; 결함·제목) + 표본 출력.
사용: cd /tmp && python3 -I <this> <text id> [표본 doc id ...]"""
import sys, os, re, json, unicodedata, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from de_common import *
TXT = sys.argv[1]; SHOW = set(sys.argv[2:])
src = {}
for fn in sorted(os.listdir(os.path.join(CORPUS, D016))):
    for d in json.load(open(os.path.join(CORPUS, D016, fn), encoding="utf-8"))["data"]:
        for p in d["paragraphs"]:
            src.setdefault(f"aihub_mrc016:{d['doc_id']}:{p['context_id']}", (d, p["context"]))
c = collections.Counter(); ex = collections.defaultdict(list)
def bad(k, *a):
    c[k] += 1
    if len(ex[k]) < 5: ex[k].append(a)
HAN = re.compile(r"[가-힣]")
for doc in iter_art("aihub-mrc016-text", TXT, "documents"):
    d, S = src[doc["id"]]; t = doc["text"]
    title = d["doc_title"]
    exp = f"# {unicodedata.normalize('NFC', title).strip()}" if title and title.strip() else f"# [{d['doc_id']}]"
    if t.split("\n", 1)[0] != exp: bad("title", doc["id"], t.split("\n", 1)[0], exp)
    has_tab = "<table" in S.lower(); c["src_has_table"] += has_tab
    lines = t.split("\n")
    blocks = []; cur = []
    for l in lines:
        if l.startswith("|"): cur.append(l)
        elif cur: blocks.append(cur); cur = []
    if cur: blocks.append(cur)
    if blocks: c["docs_with_gfm"] += 1
    if has_tab and not blocks: c["table_docs_flattened(my count)"] += 1
    for b in blocks:
        c["gfm_tables"] += 1
        ncol = [len(re.findall(r"(?<!\\)\|", l)) for l in b]
        if len(set(ncol)) != 1: bad("gfm_col_mismatch", doc["id"], ncol[:6])
        if len(b) < 2 or not re.fullmatch(r"\|( ?:?-{3,}:? ?\|)+", b[1].replace(" ", "").replace("|", "| ").replace("| ", "|") if False else b[1]) and not re.fullmatch(r"\|(\s*:?-+:?\s*\|)+", b[1]):
            bad("gfm_no_separator", doc["id"], b[:2])
    for l in lines:
        if re.search(r"</?(td|tr|table|tbody|th|br)\b", l, re.I): bad("html_tag_left", doc["id"], l[:120])
    if re.search(r"&[A-Za-z]+;", t) and not re.search(r"&[A-Za-z]+;", S): bad("entity_semicolon_added", doc["id"], re.search(r".{0,20}&[A-Za-z]+;.{0,10}", t).group(0))
    if "\r" in t: bad("cr_left", doc["id"])
    if "\n\n\n" in t: bad("triple_nl", doc["id"])
    sh = len(HAN.findall(unicodedata.normalize("NFC", S))); oh = len(HAN.findall(t.split("\n", 1)[1] if "\n" in t else ""))
    if sh > oh: bad("hangul_loss", doc["id"], sh - oh)
    if doc["id"] in SHOW:
        print("=" * 20, doc["id"], doc["metadata"]["doc_role"]); print("--원천 context:"); print(S[:1500]); print("--렌더:"); print(t[:2200])
print(json.dumps(dict(c), ensure_ascii=False, indent=0))
print(json.dumps(ex, ensure_ascii=False, indent=0)[:4000])
dump("m016_render.json", {"counts": dict(c), "examples": ex})
