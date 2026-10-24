"""두 md_docs 산출물의 문서별 차이(읽기만). 사용: c_diff_artifacts.py <옛 산출물> <새 산출물> --out <jsonl>
비교: 본문 동일 여부(sha256)·body_chars·표 수·표 칸 합·쪽 기준·쪽 수·제외 사유·실패 코드·flags·시간(timing.tsv)."""
import argparse, hashlib, json, os, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c_check_artifact as C

def key(r):
    q = r.get("quality") or {}; t = r.get("triage") or {}
    return {"md_sha": hashlib.sha256(r["md"].encode("utf-8")).hexdigest()[:12], "body_chars": q.get("body_chars"), "tables": len(r.get("tables") or []),
            "cells": sum((x.get("cells") or 0) for x in r.get("tables") or []), "page_basis": r.get("page_basis"), "pages_total": r.get("pages_total"),
            "exclude_reason": t.get("exclude_reason"), "failure_code": (r.get("failure") or {}).get("code"), "flags": sorted(t.get("flags") or []),
            "figures": len(r.get("figures") or []), "page_parts": len(r.get("page_parts") or [])}

def diff(old_art, new_art):
    O = {r["id"]: r for r in C.read_shards(old_art, "documents")}; N = {r["id"]: r for r in C.read_shards(new_art, "documents")}
    to, tn = C.read_timing(old_art), C.read_timing(new_art)
    out = []; cnt = Counter()
    for i in sorted(set(O) | set(N)):
        if i not in O or i not in N:
            out.append({"id": i, "change": "only_old" if i in O else "only_new"}); cnt["only_" + ("old" if i in O else "new")] += 1; continue
        a, b = key(O[i]), key(N[i])
        ch = {k: [a[k], b[k]] for k in a if a[k] != b[k]}
        if ch:
            ch.pop("md_sha", None) if len(ch) > 1 else None
            out.append({"id": i, "change": ch, "sec": [to.get(i), tn.get(i)]})
            for k in ch: cnt[k] += 1
        else:
            cnt["identical"] += 1
    return out, cnt

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("old"); ap.add_argument("new"); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out, cnt = diff(a.old, a.new)
    with open(a.out, "w", encoding="utf-8") as f:
        for d in out: f.write(json.dumps(d, ensure_ascii=False) + "\n")
    print(dict(cnt))
    for d in out: print(json.dumps(d, ensure_ascii=False)[:400])
