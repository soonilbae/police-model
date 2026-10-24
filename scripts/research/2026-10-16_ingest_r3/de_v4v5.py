"""세 원천 판 4 → 판 5 문서 단위 차이와 원인 분류(제품 코드 import 없음).
분류: blank_line(줄바꿈만 더함/뺌) · semicolon(엔티티 뒤 ; 제거) · angle(<…> 글자 보존) · other(눈으로).
사용: cd /tmp && python3 -I <this> law=<v4>,<v5> precedent=<v4>,<v5> admrul=<v4>,<v5>"""
import sys, os, json, difflib, collections, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from de_common import *


def classify(a, b):
    """줄 단위로 먼저 맞춘 뒤(빠름) 바뀐 줄 묶음 안에서만 글자 단위로 분류."""
    la, lb = a.split("\n"), b.split("\n")
    cls = collections.Counter(); chars = collections.Counter(); samples = []
    sm = difflib.SequenceMatcher(None, la, lb, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal": continue
        A, B = la[i1:i2], lb[j1:j2]
        if all(not x for x in A) and all(not x for x in B):
            cls["blank_line"] += 1; chars["blank_line"] += len(B) - len(A); continue
        sa, sb = "\n".join(A), "\n".join(B)
        sm2 = difflib.SequenceMatcher(None, sa, sb, autojunk=False)
        for op2, x1, x2, y1, y2 in sm2.get_opcodes():
            if op2 == "equal": continue
            da, db = sa[x1:x2], sb[y1:y2]
            ctx = sa[max(0, x1 - 40):x2 + 40]
            if da.strip("\n") == "" and db.strip("\n") == "": k = "blank_line"
            elif db == "" and da == ";" and re.search(r"&[#\w]+$", sa[max(0, x1 - 12):x1]): k = "semicolon_removed"
            elif da == "" and re.fullmatch(r"\s*<[^<>]*>\s*", db): k = "angle_kept"
            elif da == "" and ("<" in db or ">" in db): k = "angle_partial"
            else: k = "other"
            cls[k] += 1; chars[k] += len(db) - len(da)
            if k in ("other", "angle_partial") and len(samples) < 4: samples.append((op2, da[:80], db[:80], ctx[:160]))
    return cls, chars, samples


def meta_strip(d):
    m = dict(d["metadata"]); m.pop("doc_role", None); m.pop("render", None)
    return m


def main():
    R = {}
    for arg in sys.argv[1:]:
        src, ids = arg.split("="); a, b = ids.split(",")
        A = {d["id"]: d for d in iter_art(f"{src}-text", a, "documents")}
        B = {d["id"]: d for d in iter_art(f"{src}-text", b, "documents")}
        res = dict(v4_docs=len(A), v5_docs=len(B), only_v4=len(set(A) - set(B)), only_v5=len(set(B) - set(A)))
        tc = collections.Counter(); tch = collections.Counter(); changed = 0; samp = []; delta = 0; meta_diff = 0; roles = collections.Counter()
        render_ver = collections.Counter()
        per_doc = []
        for k in sorted(set(A) & set(B)):
            ta, tb = A[k]["text"], B[k]["text"]
            roles[B[k]["metadata"].get("doc_role")] += 1
            render_ver[(A[k]["metadata"]["render"]["version"], B[k]["metadata"]["render"]["version"])] += 1
            if meta_strip(A[k]) != meta_strip(B[k]): meta_diff += 1
            if ta == tb: continue
            changed += 1; delta += len(tb) - len(ta)
            c, ch, s = classify(ta, tb)
            tc.update(c); tch.update(ch)
            per_doc.append((k, len(tb) - len(ta), dict(c)))
            for x in s:
                if len(samp) < 8: samp.append((k,) + x)
        res.update(changed_docs=changed, text_chars_delta=delta, ops_by_class=dict(tc), chars_by_class=dict(tch), other_samples=samp,
                   metadata_diff_docs=meta_diff, roles=dict(roles), render_versions={f"{x}->{y}": v for (x, y), v in render_ver.items()},
                   changed_docs_list=per_doc[:200])
        R[src] = res
        print(src, json.dumps({k: v for k, v in res.items() if k != "changed_docs_list"}, ensure_ascii=False, indent=1))
    dump("v4v5_docdiff.json", R)


if __name__ == "__main__":
    main()
