"""한 레코드의 한글 결손 상세: 원천 줄 중 산출에서 사라진 한글 줄 찾기. 실행: python3 -I deficit_detail.py <source> <key>"""
import sys, glob, io, json, re, os, html, unicodedata
from collections import Counter
import zstandard
src, key = sys.argv[1:3]; ING = "/DATA/police-model/output/ingest"; C = "/DATA/police-model/corpus/lawcorpus"
ANG = re.compile(r"<[^<>\n]{0,200}>"); HG = re.compile(r"[가-힣]+")
def docs(name, pred):
    for p in sorted(glob.glob(f"{ING}/{name}/*/documents/*.zst")):
        for ln in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(p, "rb")), encoding="utf-8"):
            d = json.loads(ln)
            if pred(d): yield d
def leaves(o, key=None, acc=None):
    acc = [] if acc is None else acc
    if isinstance(o, dict): [leaves(v, k, acc) for k, v in o.items()]
    elif isinstance(o, list): [leaves(v, key, acc) for v in o]
    elif isinstance(o, str) and key and key not in ("조문참고자료", "조문제목") and (key.endswith("내용") or key == "별표제목"): acc.append(o)
    return acc
if src == "precedent":
    import pyarrow.parquet as pq, pyarrow.compute as pc
    for f in sorted(glob.glob(f"{C}/hf_joonhok/data/*.parquet")):
        t = pq.read_table(f); t = t.filter(pc.equal(t["판례정보일련번호"], int(key))).to_pylist()
        if t: r = t[0]; break
    srcs = "\n".join(str(r[c]) for c in ("사건명", "사건번호", "판시사항", "판결요지", "참조조문", "참조판례", "전문") if r[c])
    out = "\n".join(d["text"] for d in docs("precedent-text", lambda d: d["id"] == f"prec:{key}"))
elif src == "law":
    f = [p for p in glob.glob(f"{C}/data/raw/*.json") if json.load(open(p))["법령"]["법령키"] == key][0]
    srcs = "\n".join(leaves(json.load(open(f))))
    out = "\n".join(d["text"] for d in docs("law-text", lambda d: d["metadata"]["src"].get("법령키") == key))
else:
    f = glob.glob(f"{C}/admrul/raw/*_{key}.json")[0]; j = json.load(open(f))["AdmRulService"]
    srcs = "\n".join(leaves({k: v for k, v in j.items() if k in ("조문", "부칙", "별표")}) + [x for x in (j.get("조문내용") if isinstance(j.get("조문내용"), list) else [j.get("조문내용") or ""]) if isinstance(x, str)])
    out = "\n".join(d["text"] for d in docs("admrul-text", lambda d: d["metadata"]["src"].get("행정규칙일련번호") == key))
srcs = unicodedata.normalize("NFC", html.unescape(srcs)); outn = re.sub(r"\s+", "", out)
miss = Counter()
for w in HG.findall(ANG.sub(" ", srcs)):
    if len(w) >= 2 and w not in outn: miss[w] += 1
if src == "precedent":
    print("빈 【】 표제(값 없이 다음 표제로 이어짐):", re.findall(r"(【[^】]*】)\n(?=【)", r["전문"] or ""))
print("원천에 있고 산출에 (공백 무시하고도) 없는 한글 낱말:", miss.most_common(25))
