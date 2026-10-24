"""pdf2md 원천 기준선 0단계: 바이트 확인(열기 전) — 네 묶음 전량(KCI·매뉴얼·교재·수사 교재).
실행: python3 -I s00_bytes.py [workers=32]   (PDF 라이브러리 없이 바이트만 읽음 — pdf2md §3.1 precheck 의 독립 재현)
파일마다: size, magic(앞 1024 B 안 %PDF-), eof_tail(끝 2048 B 안 %%EOF), startxref_tail, encrypt(/Encrypt 참조 수),
  encrypt_filter(/Encrypt 가 가리키는 사전의 /Filter 이름 — 인라인 사전 또는 'N G obj' 에서), count0(/Type /Pages 사전에 /Count 0),
  pages_count_max(쪽 트리 /Count 최댓값 — 쪽 수의 바이트 근사, 압축 객체 스트림 안이면 못 봄)
"""
import sys, os, json, re
from multiprocessing import Pool
ROOT = "/DATA/police-model/corpus"
CEN = "/DATA/police-model/work/research/2026-10-23_pdf_census/census_files.jsonl"
OUT = "/DATA/police-model/work/research/2026-10-23_pdf2md_baseline/bytes.jsonl"
SRC = {"kci", "police_manual", "police_textbook", "police_investigation_textbook"}
RX_ENC_REF = re.compile(rb"/Encrypt\s+(\d+)\s+(\d+)\s+R")
RX_ENC_INL = re.compile(rb"/Encrypt\s*<<(.{0,2000}?)>>", re.S)
RX_FILTER = re.compile(rb"/Filter\s*/([A-Za-z0-9.:_#+-]+)")
RX_PAGES = re.compile(rb"/Type\s*/Pages\b")
RX_COUNT = re.compile(rb"/Count\s+(-?\d+)")


def one(rel):
    p = os.path.join(ROOT, rel)
    d = open(p, "rb").read()
    o = {"path": rel, "size": len(d), "magic": d[:1024].find(b"%PDF-") >= 0,
         "eof_tail": d[-2048:].find(b"%%EOF") >= 0, "startxref_tail": d[-4096:].find(b"startxref") >= 0}
    refs = set(RX_ENC_REF.findall(d))
    filt = set()
    for a, b in refs:
        for m in re.finditer(rb"(?<!\d)" + a + rb"\s+" + b + rb"\s+obj", d):
            fm = RX_FILTER.search(d, m.end(), m.end() + 3000)
            if fm: filt.add(fm.group(1).decode("latin-1"))
    for m in RX_ENC_INL.finditer(d):
        fm = RX_FILTER.search(m.group(1))
        if fm: filt.add(fm.group(1).decode("latin-1"))
    o["encrypt"] = len(refs) + len(RX_ENC_INL.findall(d))
    o["encrypt_filter"] = sorted(filt)
    counts = []
    for m in RX_PAGES.finditer(d):
        s = max(0, m.start() - 600); win = d[s:m.end() + 600]
        counts += [int(x) for x in RX_COUNT.findall(win)]
    o["count0"] = bool(counts) and max(counts) == 0
    o["pages_count_max"] = max(counts) if counts else None
    return o


if __name__ == "__main__":
    W = int(sys.argv[1]) if len(sys.argv) > 1 else 32
    paths = [json.loads(l)["path"] for l in open(CEN, encoding="utf-8")]
    paths = [p for p, l in zip(paths, open(CEN, encoding="utf-8")) if json.loads(l)["source"] in SRC]
    with Pool(W) as pool, open(OUT, "w", encoding="utf-8") as f:
        for o in pool.imap_unordered(one, paths, chunksize=8):
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    print("done", len(paths))
