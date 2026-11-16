"""10. 회차 2 과제(law·precedent) 수치가 회차 2 와 같은가 — /tmp/ts-real-law2.txt 등(회차 2 실행 출력)과 새 measures 대조 + near_owner 보고"""
import sys, os, json, re
sys.path.insert(0, os.path.dirname(__file__))
from common import *
def load_txt(p):
    t = open(p).read()
    i = t.index("{")
    return json.JSONDecoder().raw_decode(t[i:])[0]
for src, f in (("law", "/tmp/ts-real-law2.txt"), ("precedent", "/tmp/ts-real-prec2.txt")):
    old = load_txt(f)
    new = json.load(open(f"/tmp/ts-real4/measures-{src}.json".replace("law.json", "law.json")))
    print("==", src, "오래된 키", len(old), "새 키", len(new))
    for k in old:
        if k not in new: print("  새에 없음", k); continue
        a, b = json.dumps(old[k], sort_keys=True, ensure_ascii=False), json.dumps(new[k], sort_keys=True, ensure_ascii=False)
        if a != b:
            print("  다름", k)
            def flat(x, p=""):
                if isinstance(x, dict):
                    for kk, vv in x.items(): yield from flat(vv, p + "." + kk)
                else: yield p, x
            fo, fn = dict(flat(old[k])), dict(flat(new[k]))
            for kk in sorted(set(fo) | set(fn)):
                if fo.get(kk) != fn.get(kk): print("     ", kk, fo.get(kk), "->", fn.get(kk))
    print("  새 키만:", [k for k in new if k not in old])
m = json.load(open("/tmp/ts-real4/measures-law.json"))
print("near_owner", json.dumps(m["trainset.boundary"].get("near_owner")), "marked_why", m["trainset.boundary"].get("marked_why"))
print("near_how", m["trainset.boundary"].get("near_how"))
