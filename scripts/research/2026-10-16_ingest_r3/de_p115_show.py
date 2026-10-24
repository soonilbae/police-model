"""115 SbL 원천 필드와 렌더를 나란히. 사용: python3 -I <this> <text id> <stem>... (출력 길이 제한)"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from de_common import *
TXT = sys.argv[1]; want = set(sys.argv[2:]); L = 1400
for d in iter_art("aihub-115-text", TXT, "documents"):
    fn = d["metadata"]["raw_file_id"].rsplit("/", 1)[1]
    if fn[4:-5] not in want: continue
    j = json.load(open(os.path.join(CORPUS, D115, fn), encoding="utf-8"))
    print("=" * 20, fn, d["id"], d["metadata"]["doc_kind"], d["metadata"]["doc_role"])
    for k in ("판시사항","판결요지","참조조문","참조판례","판례내용","재결요지","주문","청구취지","이유"):
        if k in j: print(f"  원천[{k}]", json.dumps((j[k] or "")[:250], ensure_ascii=False))
    print("-- 렌더 --"); print(d["text"][:L])
