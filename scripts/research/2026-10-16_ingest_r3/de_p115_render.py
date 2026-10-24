"""115 SbL 렌더 구조 전수 + 표본. 사용: cd /tmp && python3 -I <this> <text id> [표본 stem ...]"""
import sys, os, re, json, unicodedata, collections, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from de_common import *
TXT = sys.argv[1]; SHOW = sys.argv[2:]
PREC = ["판시사항", "판결요지", "참조조문", "참조판례", "판례내용"]; ADJ = ["재결요지", "주문", "청구취지", "이유"]
HEAD = re.compile(r"^\s*【([^】\n]{1,40})】\s*$")
HAN = re.compile(r"[가-힣一-鿿豈-﫿]")
c = collections.Counter(); ex = collections.defaultdict(list)
def bad(k, *a):
    c[k] += 1
    if len(ex[k]) < 5: ex[k].append(a)
for d in iter_art("aihub-115-text", TXT, "documents"):
    fn = d["metadata"]["raw_file_id"].rsplit("/", 1)[1]
    j = json.load(open(os.path.join(CORPUS, D115, fn), encoding="utf-8"))
    fields = PREC if "판례일련번호" in j else ADJ
    t = d["text"]; lines = t.split("\n")
    h2 = [l[3:] for l in lines if l.startswith("## ")]
    want = [f for f in fields if j.get(f) and str(j.get(f)).strip()]
    if h2 != want:
        bad("h2_mismatch", fn, h2, want)
    title = lines[0]
    nm = j.get("사건명"); no = j.get("사건번호")
    exp_title = f"# {nm} [{no}]" if nm else f"# [{no}]"
    if unicodedata.normalize("NFC", exp_title) != title: bad("title", fn, title, exp_title)
    # 섹션별
    secs = {}; cur = None
    for l in lines[1:]:
        if l.startswith("## "): cur = l[3:]; secs[cur] = []
        elif cur: secs[cur].append(l)
    src_han = out_han = 0
    for f in want:
        v = unicodedata.normalize("NFC", str(j[f]))
        sl = v.split("\n")
        first = next((x for x in sl if x.strip()), "")
        m = HEAD.match(first)
        body = secs.get(f, [])
        if m and m.group(1).replace(" ", "") == f:
            c["head_same_as_field"] += 1
            if body and next((x for x in body if x.strip()), "") == f"### {f}": bad("head_not_removed", fn, f)
        elif m:
            c[f"head_other:{f}:{m.group(1).replace(' ', '')}"] += 1
        # 독립 표제 줄 vs ###
        n_src_heads = sum(1 for x in sl if HEAD.match(x) and HEAD.match(x).group(1).strip())
        n_out_h3 = sum(1 for x in body if x.startswith("### "))
        c["src_heads"] += n_src_heads; c["out_h3"] += n_out_h3
        # 본문에 남은 독립 【】 줄(이름 있는)
        for x in body:
            if HEAD.match(x) and HEAD.match(x).group(1).strip():
                bad("standalone_head_left", fn, f, x)
        src_han += sum(len(HAN.findall(x)) for x in sl if not (HEAD.match(x) and HEAD.match(x).group(1).strip()))
        out_han += sum(len(HAN.findall(x)) for x in body if not x.startswith("#"))
    if src_han > out_han: bad("hangul_loss", fn, src_han - out_han)
    if "\n\n\n" in t: bad("triple_newline", fn)
    if fn[4:-5] in SHOW:
        print("=" * 30, fn); print("-- 원천 필드 머리:")
        for f in want: print(f"  [{f}]", repr(str(j[f])[:300]))
        print("-- 렌더:"); print(t[:2500]); print("...")
print(json.dumps(dict(c.most_common(40)), ensure_ascii=False, indent=0))
print(json.dumps(ex, ensure_ascii=False, indent=0)[:5000])
dump("p115_render.json", {"counts": dict(c), "examples": ex})
