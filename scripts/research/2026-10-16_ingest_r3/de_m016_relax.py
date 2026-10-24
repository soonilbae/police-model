"""016 span_relocate_failed·evidence_unlocated 를 공백 접기 대조로 몇이나 되살리나(회차 4 계약 후보 실측).
순수 함수 relocate_ws 는 tool-builder 이식 후보: 답 T 의 <br>·태그를 공백으로, 공백 묶음을 \\s+ 로 바꾼 정규식을
렌더 text 에서 찾아 (start, end) 를 돌려준다(원천 위치에 가장 가까운 출현은 호출자가 고름). 끝이 잘린 태그 조각(`</t`)은 지움.
사용: cd /tmp && python3 -I <this> <text id> <qa id>"""
import sys, os, re, json, unicodedata, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from de_common import *

TAGS = re.compile(r"<[^<>]*>|<[^<>]*$|^[^<>]*>")


def relocate_ws(text, T):
    t = unicodedata.normalize("NFC", T)
    t = re.sub(r"<br\s*/?>", " ", t, flags=re.I)
    t = TAGS.sub(" ", t)
    toks = t.split()
    if not toks:
        return []
    pat = re.compile(r"\s+".join(re.escape(x) for x in toks))
    return [(m.start(), m.end()) for m in pat.finditer(text)]


def main():
    TXT, QA = sys.argv[1:3]
    docs = {d["id"]: d["text"] for d in iter_art("aihub-mrc016-text", TXT, "documents")}
    c = collections.Counter(); ex = []
    for r in iter_art("aihub-mrc016-qa", QA, "records"):
        t = docs[r["doc_ref"]["doc_id"]]
        if r["triage"]["exclude_reason"] == "span_relocate_failed":
            hits = relocate_ws(t, r["answer"]["text"])
            k = "span:" + ("one" if len(hits) == 1 else "many" if hits else "none"); c[k] += 1
            if hits and len(ex) < 4: ex.append((r["id"], r["answer"]["text"][:80], t[hits[0][0]:hits[0][1]][:80]))
        for e in r["evidence"]:
            if e["start"] is None:
                hits = relocate_ws(t, e["text"])
                c["ev:" + ("one" if len(hits) == 1 else "many" if hits else "none")] += 1
    print(dict(c)); [print(x) for x in ex]
    dump("m016_relax.json", {"counts": dict(c), "examples": ex})


if __name__ == "__main__":
    main()
