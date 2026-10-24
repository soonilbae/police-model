"""115 미발견 근거 발췌를 단계적으로 느슨하게 찾아 원인별로 셈(파일당 한 번, 문항 수 가중 아님).
순수 함수 locate_relaxed 는 회차 4 「공백 무시 대조」 계약 후보의 실측 근거 — tool-builder 이식 후보.
사용: cd /tmp && python3 -I <this> <text id> <qa id>"""
import sys, os, re, collections, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from de_common import *

WS = re.compile(r"\s+")
DOT = str.maketrans({"ㆍ": "·", "‧": "·", "・": "·", "∙": "·", "•": "·"})  # 가운뎃점 변이(원천 SbL 은 ㆍ, 발췌는 · 가 흔함)


def locate_relaxed(text, ev):
    """ev 를 text 에서 찾는 단계: exact → ws(공백 무시) → ws+dot(가운뎃점 동일시) → lines(줄마다 ws+dot, 모두 찾음) → none."""
    if ev in text:
        return "exact"
    tw, ew = WS.sub("", text), WS.sub("", ev)
    if ew in tw:
        return "ws"
    tdw, edw = tw.translate(DOT), ew.translate(DOT)
    if edw in tdw:
        return "ws_dot"
    lines = [WS.sub("", l).translate(DOT) for l in ev.split("\n") if l.strip()]
    if len(lines) > 1 and all(l in tdw for l in lines):
        return "lines_ws_dot"
    hit = sum(1 for l in lines if l in tdw)
    return "partial_lines" if hit else "none"


def main():
    TXT, QA = sys.argv[1:3]
    docs = {d["id"]: d["text"] for d in iter_art("aihub-115-text", TXT, "documents")}
    c = collections.Counter(); ex = collections.defaultdict(list); seen = set()
    for q in iter_art("aihub-115-qa", QA, "records"):
        g = q["group_id"]
        if g in seen or not q["doc_ref"] or not q["doc_ref"]["resolved"]:
            continue
        seen.add(g)
        t = docs[q["doc_ref"]["doc_id"]]
        for e in q["evidence"]:
            k = locate_relaxed(t, e["text"])
            c[(e["src_field"], k)] += 1
            if len(ex[k]) < 4 and k in ("partial_lines", "none"):
                ex[k].append((q["id"], e["src_field"], e["text"][:200]))
    tot = collections.Counter()
    for (f, k), v in c.items():
        tot[k] += v
    out = {"by_field": {f"{f}:{k}": v for (f, k), v in sorted(c.items())}, "total": dict(tot), "examples": ex}
    dump("p115_evidence_relaxed.json", out)
    print(json.dumps(out, ensure_ascii=False, indent=1)[:4000])


if __name__ == "__main__":
    main()
