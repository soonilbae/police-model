"""규칙 파생 신호 표본(원문 그대로 짧게) + 적극/소극 표지 위치 꼴 + 토크나이저용 층화 표본 추출."""
import sys, io, json, glob, re, hashlib, random
from collections import Counter
import zstandard
B = "/DATA/police-model/output/ingest/"
out = sys.argv[1]
def it(d):
    for f in sorted(glob.glob(B + d + "/*/documents/shard_*.jsonl.zst")):
        with open(f, "rb") as fh:
            for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
                yield json.loads(l)
def h(s): return hashlib.sha256(s.encode()).hexdigest()
S = {}
# 판례: 판시사항 적극/소극 표지 꼴
pos = Counter(); ex = []; per_item = Counter(); ex_mid = []
tok_sample = []
pick = {}
for o in it("precedent-text"):
    t = o["text"]
    if int(h(o["id"])[:4], 16) < 120: tok_sample.append(("precedent", o["id"], t))
    m = re.search(r"## 판시사항\n\n(.*?)(?:\n## |\Z)", t, re.S)
    if not m: continue
    ps = m.group(1).strip()
    for line in ps.split("\n"):
        line = line.strip()
        if not line: continue
        mm = list(re.finditer(r"\((적극|소극)\)", line))
        if not mm: continue
        last = mm[-1]
        tail = line[last.end():].strip()
        if tail == "" : pos["line_end"] += 1
        elif re.fullmatch(r"[\.\s]*", tail): pos["line_end_punct"] += 1
        else:
            pos["mid_line"] += 1
            if len(ex_mid) < 4: ex_mid.append(line[:200])
        per_item[len(mm)] += 1
        if len(ex) < 6 and int(h(o["id"])[:2], 16) < 8: ex.append((o["id"], o["metadata"]["src"]["사건번호"], line[:220]))
S["pansi_marker_pos"] = dict(pos); S["pansi_markers_per_line"] = dict(per_item)
S["pansi_ex"] = ex; S["pansi_mid_ex"] = ex_mid
# 판례: 참조조문 + 판결요지 표본
ex = []
for o in it("precedent-text"):
    src = o["metadata"]["src"]
    if src.get("참조조문") and "## 판결요지" in o["text"] and int(h(o["id"])[:3], 16) < 2:
        y = re.search(r"## 판결요지\n\n(.*?)(?:\n## |\Z)", o["text"], re.S).group(1)
        ex.append({"id": o["id"], "사건번호": src["사건번호"], "법원": src["법원명"], "참조조문": src["참조조문"][:150], "판결요지": y[:200]})
    if len(ex) >= 5: break
S["prec_ref_yoji_ex"] = ex
# 법령: 조문 표본(cloze 후보), 경찰 소관
ex = []; ex_police = []
for o in it("law-text"):
    k = o["metadata"]["doc_kind"]
    if int(h(o["id"])[:4], 16) < (600 if k == "law_main" else 90): tok_sample.append((k, o["id"], o["text"]))
    if k != "law_main": continue
    src = o["metadata"]["src"]
    arts = re.findall(r"^## (제\d+조(?:의\d+)?)\(([^)\n]*)\)\n\n(.*?)(?=\n## |\Z)", o["text"], re.S | re.M)
    if arts and len(ex) < 4 and int(h(o["id"])[:2], 16) < 3:
        a = arts[len(arts) // 2]
        ex.append({"법령": src["법령명_한글"], "조문": a[0], "제목": a[1], "본문": a[2][:220]})
    if "경찰" in (src.get("소관부처") or "") and len(ex_police) < 200:
        ex_police.append((src["법령명_한글"], src["법종구분"], src["소관부처"]))
S["law_art_ex"] = ex
S["law_police_ex"] = ex_police[:30]
S["law_police_dept"] = dict(Counter(x[2] for x in ex_police))
# 행정규칙: 조문 표본, 경찰청
ex = []; pol = Counter()
for o in it("admrul-text"):
    k = o["metadata"]["doc_kind"]
    if int(h(o["id"])[:4], 16) < (200 if k == "admrul_main" else 40): tok_sample.append((k, o["id"], o["text"]))
    if k != "admrul_main": continue
    src = o["metadata"]["src"]
    if "경찰" in (src.get("소관부처명") or ""): pol[(src["소관부처명"], src["행정규칙종류"])] += 1
    arts = re.findall(r"^## (제\d+조(?:의\d+)?)\s?\(([^)\n]*)\)\n\n(.*?)(?=\n## |\Z)", o["text"], re.S | re.M)
    if arts and len(ex) < 3 and "경찰" in (src.get("소관부처명") or "") and int(h(o["id"])[:2], 16) < 20:
        a = arts[0]
        ex.append({"규칙": src["행정규칙명"], "소관": src["소관부처명"], "조문": a[0], "제목": a[1], "본문": a[2][:200]})
S["adm_art_ex"] = ex
S["adm_police_by_kind"] = [(f"{a}|{b}", c) for (a, b), c in pol.most_common(12)]
json.dump(S, open(out + "/samples.json", "w"), ensure_ascii=False, indent=1)
with open(out + "/tok_sample.jsonl", "w") as f:
    for k, i, t in tok_sample: f.write(json.dumps({"kind": k, "id": i, "text": t}, ensure_ascii=False) + "\n")
print(len(tok_sample), Counter(k for k, _, _ in tok_sample))
for k, v in S.items(): print(k, json.dumps(v, ensure_ascii=False)[:1500])
