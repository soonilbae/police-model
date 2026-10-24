"""115 근거 발췌가 어디서 어긋나나: 공백 무시 최장 공통 접두를 찾아 갈라지는 자리의 앞뒤를 보임.
사용: cd /tmp && python3 -I <this> <text id> <qa id> <stem:i> ...  (stem:i 는 qa id 끝부분)"""
import sys, os, json, re, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from de_common import *
TXT, QA = sys.argv[1:3]; want = set("qa:aihub_115:" + x for x in sys.argv[3:])
WS = re.compile(r"\s+")
DOT = str.maketrans({"ㆍ": "·", "‧": "·", "・": "·", "∙": "·", "•": "·"})
F = (lambda s: WS.sub("", s).translate(DOT)) if os.environ.get("FOLD") else (lambda s: WS.sub("", s))
qs = {q["id"]: q for q in iter_art("aihub-115-qa", QA, "records") if q["id"] in want}
need = {q["doc_ref"]["doc_id"] for q in qs.values()}
docs = {d["id"]: d for d in iter_art("aihub-115-text", TXT, "documents") if d["id"] in need}
for qid, q in qs.items():
    d = docs[q["doc_ref"]["doc_id"]]; t = d["text"]
    stem = d["metadata"]["raw_file_id"].rsplit("/", 1)[1]
    j = json.load(open(os.path.join(CORPUS, D115, stem), encoding="utf-8"))
    for e in q["evidence"]:
        if e["start"] is not None: continue
        ev = F(e["text"]); tw = F(t)
        lo, hi = 0, len(ev)
        while lo < hi:  # 최장 접두
            m = (lo + hi + 1) // 2
            if ev[:m] in tw: lo = m
            else: hi = m - 1
        k = tw.find(ev[:lo])
        print(f"== {qid} {e['src_field']} 길이 {len(ev)} 공백무시 접두 일치 {lo}")
        print("  발췌 갈림:", repr(ev[max(0, lo - 30):lo + 60]))
        print("  문서 갈림:", repr(tw[k + lo - 30:k + lo + 60]) if k >= 0 else None)
        # 원천 본문에서도
        body = F(unicodedata.normalize("NFC", "\n".join(str(v) for v in j.values() if isinstance(v, str))))
        lo2 = 0; hi2 = len(ev)
        while lo2 < hi2:
            m = (lo2 + hi2 + 1) // 2
            if ev[:m] in body: lo2 = m
            else: hi2 = m - 1
        print("  원천 SbL 전체 필드 공백무시 접두 일치", lo2)
        if lo < 5:
            print("  발췌 머리:", repr(e["text"][:120]))
