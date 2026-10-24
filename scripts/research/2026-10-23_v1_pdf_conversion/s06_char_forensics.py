"""v1 산출의 비-NFC 글자·제어문자·PUA·낱자모·중복 산출의 정체를 센다 (읽기 전용)."""
import json, os, re, sys, unicodedata
from collections import Counter, defaultdict
W = "/DATA/police-model/work/research/2026-10-23_v1_pdf_conversion"
ART = "/DATA/artifacts"
rows = [json.loads(l) for l in open(f"{W}/s04_v1_md_quality.jsonl", encoding="utf-8")]
nonnfc = Counter(); ctrl = Counter(); pua = Counter(); jamo_ctx = Counter(); han_ctx = Counter()
nonnfc_ex = {}; ctrl_ex = {}
dup = defaultdict(list)
for r in rows:
    if r.get("missing"): continue
    t = open(os.path.join(ART, r["md"]), encoding="utf-8", errors="replace").read()
    dup[(r["source"], r["sha"])].append((r["origin"], r["md_bytes"], r["pages"]))
    if not r["nfc"]:
        for i, c in enumerate(t):
            if unicodedata.normalize("NFC", c) != c or (0x1100 <= ord(c) <= 0x11FF):
                k = f"U+{ord(c):04X} {unicodedata.name(c, '?')}"
                nonnfc[k] += 1
                nonnfc_ex.setdefault(k, (r["origin"], t[max(0, i-15):i+15]))
    for i, c in enumerate(t):
        o = ord(c)
        if unicodedata.category(c) == "Cc" and c not in "\n\t\r":
            k = f"U+{o:04X}"; ctrl[(r["source"], k)] += 1; ctrl_ex.setdefault(k, (r["origin"], t[max(0, i-20):i+20]))
        elif 0xE000 <= o <= 0xF8FF:
            pua[f"U+{o:04X}"] += 1
        elif 0x3131 <= o <= 0x318E:
            # 낱자모 앞뒤 문맥: 줄머리(글머리표) / <sub>·<sup> 안 / 그 밖
            pre = t[max(0, i-6):i]
            if i == 0 or t[i-1] == "\n" or re.search(r"\n\s*$", pre): jamo_ctx[(r["source"], "line_start(bullet?)")] += 1
            elif re.search(r"<su[bp]>$", pre): jamo_ctx[(r["source"], "in_sub_sup")] += 1
            else: jamo_ctx[(r["source"], "inline")] += 1
dups = {f"{s}:{h}": v for (s, h), v in dup.items() if len(v) > 1}
out = {"non_nfc_top": nonnfc.most_common(20), "non_nfc_examples": {k: nonnfc_ex[k] for k, _ in nonnfc.most_common(8)},
       "ctrl_top": [[s, k, n] for (s, k), n in ctrl.most_common(15)], "ctrl_examples": ctrl_ex,
       "pua_top": pua.most_common(15), "jamo_context": [[s, k, n] for (s, k), n in sorted(jamo_ctx.items())],
       "dup_groups": dups}
json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
