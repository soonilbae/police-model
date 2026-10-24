"""계약 문안(derive.md §3, pbench.md §3)만 보고 독립 재계산 — 제품 코드 import 안 함."""
# (2026-10-23 pilot 사본: 소관부처 없는 법령 1건 대응 — 원본 scripts/research/2026-10-23_vslice_implA_check/)
import hashlib, json, re, sys, unicodedata
from collections import Counter, defaultdict
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from load import art, shards, j

H = re.compile(r"^## (제\s*(\d+)\s*조(?:\s*의\s*(\d+))?)[ \t]*(?:\((.+)\))?[ \t]*$")
GENERIC = ["목적", "정의", "벌칙", "과태료", "양벌규정", "시행일", "적용 범위", "적용범위", "다른 법률과의 관계",
           "권한의 위임", "권한의 위임·위탁", "규제의 재검토", "벌칙 적용에서 공무원 의제"]
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()

def articles(text):
    lines = text.split("\n")
    arts = []
    cur = None
    for ln in lines:
        m = H.match(ln)
        if m:
            key = re.sub(r"\s", "", m.group(1))
            title = unicodedata.normalize("NFC", m.group(4).strip()) if m.group(4) else None
            cur = {"key": key, "title": title, "body": []}
            arts.append(cur)
        elif ln.startswith("## "):
            cur = None
        elif cur is not None:
            cur["body"].append(ln)
    for a in arts:
        a["body"] = "\n".join(a["body"]).strip()
    return arts

def eligible(text):
    arts = articles(text)
    kc = Counter(a["key"] for a in arts)
    tc = Counter(a["title"] for a in arts if a["title"])
    reasons = {}
    ok = []
    for a in arts:
        r = None
        if not a["title"]: r = "no_title"
        elif a["body"].startswith("삭제") or not a["body"]: r = "deleted"
        elif kc[a["key"]] > 1: r = "duplicate_key"
        elif tc[a["title"]] > 1: r = "duplicate_title"
        elif a["title"] in GENERIC: r = "generic_title"
        reasons[a["key"] + "|" + str(a["title"])] = r
        if r is None: ok.append(a)
    if len(ok) < 4:
        for a in ok: reasons[a["key"] + "|" + str(a["title"])] = "too_few_articles"
        ok = []
    return arts, ok, reasons

if __name__ == "__main__":
    R = sys.argv[1]
    d = art(R, "ingest", "law-text")
    out = {}
    for r in shards(d / "documents"):
        if r["metadata"]["doc_kind"] != "law_main": continue
        s = r["metadata"]["src"]
        arts, ok, reasons = eligible(r["text"])
        police = "경찰청" in [x.strip() for x in str(s.get("소관부처") or "").split(",")]
        k = 5 if police else 1
        picked = sorted(ok, key=lambda a: sha(f"holdout:0:{s['법령키']}#{a['key']}"))[:k]
        print(r["id"], s.get("소관부처"), "arts", len(arts), "elig", len(ok), "police", police, "picked", [a["key"] for a in picked])
        print("   reasons", Counter(v for v in reasons.values()))
        if len(arts) < 20:
            for a in arts: print("     ", a["key"], a["title"], "->", reasons[a["key"] + "|" + str(a["title"])], repr(a["body"][:30]))
        out[r["id"]] = {"elig": [a["key"] for a in ok], "picked": [a["key"] for a in picked],
                        "titles": {a["key"]: a["title"] for a in ok}, "name": s["법령명_한글"], "reasons": dict(Counter(v for v in reasons.values()))}
    json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, indent=1)
