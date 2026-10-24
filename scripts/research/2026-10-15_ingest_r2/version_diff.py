"""두 판 text_jsonl 비교(문서 수·본문 차이 분해). 실행: cd /tmp && python3 -I version_diff.py <이전 text 산출 dir> <새 text 산출 dir> <out.json>
본문 길이 차이를 ① 코드 울타리 줄(```text·```) ② 공백(공백·줄바꿈) ③ 그 밖의 글자(내용)로 나눈다. ③ 이 0 이 아닌 문서는 표본을 남긴다.
"""
import sys, os, json, re
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

FENCE = re.compile(r"^ *(```|~~~)")


def load(art):
    D = {}
    for p in C.shards(art, "documents"):
        for d in C.zst_lines(p): D[d["id"]] = (d["metadata"]["doc_kind"], d["text"], d["metadata"])
    return D


def split(t):
    fence = sum(len(l) + 1 for l in t.split("\n") if FENCE.match(l))
    body = "\n".join(l for l in t.split("\n") if not FENCE.match(l))
    ws = sum(1 for ch in body if ch.isspace())
    return fence, ws, Counter(ch for ch in body if not ch.isspace())


a, b, out = sys.argv[1:4]
A, B = load(a), load(b)
R = dict(old=os.path.basename(a), new=os.path.basename(b), docs_old=len(A), docs_new=len(B),
         by_kind_old=dict(Counter(v[0] for v in A.values())), by_kind_new=dict(Counter(v[0] for v in B.values())),
         only_old=sorted(set(A) - set(B))[:20], only_old_n=len(set(A) - set(B)), only_new=sorted(set(B) - set(A))[:20], only_new_n=len(set(B) - set(A)))
chg = 0; dlen = 0; dfence = 0; dws = 0; dcontent = 0; content_docs = []; meta_chg = Counter(); kind_chg = Counter()
for i in sorted(set(A) & set(B)):
    ka, ta, ma = A[i]; kb, tb, mb = B[i]
    for key in set(ma) | set(mb):
        if ma.get(key) != mb.get(key): meta_chg[key] += 1
    if ta == tb: continue
    chg += 1; kind_chg[ka] += 1
    fa, wa, ca = split(ta); fb, wb, cb = split(tb)
    dlen += len(tb) - len(ta); dfence += fb - fa; dws += wb - wa
    if ca != cb:
        add = cb - ca; rem = ca - cb; dcontent += sum(add.values()) - sum(rem.values())
        if len(content_docs) < 10: content_docs.append(dict(id=i, added="".join(sorted(add.elements()))[:80], removed="".join(sorted(rem.elements()))[:80]))
R.update(changed_docs=chg, changed_by_kind=dict(kind_chg), len_diff=dlen, fence_line_chars_diff=dfence, whitespace_diff=dws,
         content_chars_diff=dcontent, content_changed_samples=content_docs, metadata_changed_keys=dict(meta_chg),
         total_chars_old=sum(len(v[1]) for v in A.values()), total_chars_new=sum(len(v[1]) for v in B.values()))
json.dump(R, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in R.items() if k not in ("only_old", "only_new")}, ensure_ascii=False))
