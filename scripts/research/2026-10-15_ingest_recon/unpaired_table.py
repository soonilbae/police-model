"""원천 문자열의 짝 없는 `<table…>`(대소문자 무시) 뒤 글자가 산출에 남았나 전수 확인. 실행: INGEST_PICK=... python3 -I unpaired_table.py"""
import sys, json, glob, io, re, os, html, unicodedata
from collections import Counter
from multiprocessing import Pool, set_start_method
import zstandard
PICK = dict(x.split("=") for x in os.environ["INGEST_PICK"].split(",") if x)
OPEN = re.compile(r"<\s*table\b", re.I); CLOSE = re.compile(r"</\s*table\s*>", re.I)
def strings(o, acc):
    if isinstance(o, dict): [strings(v, acc) for v in o.values()]
    elif isinstance(o, list): [strings(v, acc) for v in o]
    elif isinstance(o, str): acc.append(o)
    return acc
def one(p):
    root = "법령" if "/data/raw/" in p else "AdmRulService"
    j = json.load(open(p))[root]; out = []
    for k in ("조문", "조문내용", "부칙", "별표"):
        if j.get(k) is None: continue
        for s in strings(j[k], []):
            if OPEN.search(s) and len(OPEN.findall(s)) > len(CLOSE.findall(s)):
                for m in OPEN.finditer(s):
                    tail = s[m.end():m.end() + 200]
                    after = re.search(r">([^<>\n]{6,60})", tail)
                    if after: out.append((j.get("법령키") or j["행정규칙기본정보"]["행정규칙일련번호"], unicodedata.normalize("NFC", html.unescape(after.group(1)).strip())))
    return out
if __name__ == "__main__":
    set_start_method("fork")
    for src, pat, fld in (("law", "lawcorpus/data/raw/*.json", "법령키"), ("admrul", "lawcorpus/admrul/raw/*.json", "행정규칙일련번호")):
        with Pool(48) as pool: hits = [h for r in pool.map(one, sorted(glob.glob("/DATA/police-model/corpus/" + pat)), chunksize=50) for h in r]
        keys = {k for k, _ in hits}; T = {}
        for f in sorted(glob.glob(f"/DATA/police-model/output/ingest/{src}-text/{PICK[src + '-text']}/documents/*.zst")):
            for ln in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(f, "rb")), encoding="utf-8"):
                d = json.loads(ln); k = d["metadata"]["src"].get(fld)
                if k in keys: T[k] = T.get(k, "") + d["text"]
        lost = [(k, s) for k, s in hits if re.sub(r"\s", "", s) not in re.sub(r"\s", "", T.get(k, ""))]
        print(src, "짝 없는 <table 뒤 글자 표본", len(hits), "레코드", len(keys), "산출에 없음", len(lost), "레코드", len({k for k, _ in lost}), lost[:6])
