"""16. 산출 위생: NFC·U+FFFD·제어문자·빈 칸·id 중복·하위 라벨러 지시 문구 잔존·rule_version/split 값. 인자: 원천"""
import sys, os, re, json, collections, unicodedata
sys.path.insert(0, os.path.dirname(__file__))
from common import *
src = sys.argv[1]
ctl = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
instr = re.compile(r"(응답은|답변은|질의에 대한 응답).{0,40}(생성하시오|작성하시오)")
for kind in ["sft", "rl", "pref"]:
    c = collections.Counter(); ids = set()
    for r in records(src, kind):
        c["n"] += 1
        if r["id"] in ids: c["dup_id"] += 1
        ids.add(r["id"])
        c["rule:" + str(r["meta"].get("rule_version"))] += 1; c["split:" + str(r["meta"].get("split"))] += 1
        texts = [m["content"] for m in r.get("messages", [])] + [m["content"] for k in ("prompt", "chosen", "rejected") for m in r.get(k, [])]
        for t in texts:
            if not t.strip(): c["empty_content"] += 1
            if not unicodedata.is_normalized("NFC", t): c["not_nfc"] += 1
            if "�" in t: c["fffd"] += 1
            if ctl.search(t): c["ctl"] += 1
        u = texts[0]
        if instr.search(u[:200]): c["labeler_instr_prefix"] += 1
        if "<삭제>" in u: c["has_<삭제>"] += 1
    print(src, kind, json.dumps(c, ensure_ascii=False, sort_keys=True))
