"""115 한글 손실 문서의 줄 단위 차이. 사용: python3 -I <this> <text id> <SbL stem>..."""
import sys, os, json, re, unicodedata, difflib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from de_common import *
TXT = sys.argv[1]; want = set(sys.argv[2:])
for d in iter_art("aihub-115-text", TXT, "documents"):
    fn = d["metadata"]["raw_file_id"].rsplit("/", 1)[1]
    if fn[4:-5] not in want: continue
    j = json.load(open(os.path.join(CORPUS, D115, fn), encoding="utf-8"))
    src = [l.strip() for f in ("판시사항","판결요지","참조조문","참조판례","판례내용","재결요지","주문","청구취지","이유") for l in unicodedata.normalize("NFC", str(j.get(f) or "")).split("\n") if l.strip()]
    out = [l.strip() for l in d["text"].split("\n") if l.strip()]
    print("=====", fn)
    for x in difflib.unified_diff(src, out, lineterm="", n=0):
        if x.startswith(("-", "+")) and not x.startswith(("---", "+++")) and not re.match(r"^[-+]\s*(#|【)", x):
            print(x[:300])
# 줄 머리 「#」 로 시작하는 렌더 줄과 그 원천 짝
for d in iter_art("aihub-115-text", TXT, "documents"):
    fn = d["metadata"]["raw_file_id"].rsplit("/", 1)[1]
    if fn[4:-5] not in want: continue
    hs = [l for l in d["text"].split("\n") if l.startswith("#")]
    print("##", fn, [h[:80] for h in hs if not re.match(r"^(#|##) ", h)][:10])
