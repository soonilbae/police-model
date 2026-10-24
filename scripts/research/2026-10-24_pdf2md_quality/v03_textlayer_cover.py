"""텍스트층 글자 대사(읽기만, 제품 import 없음): 남긴 쪽의 텍스트층 글자(공백 아닌 보이는 글자, tl_layer) 다중집합 대
산출(본문 md + 쪽 부속 글) 글자 다중집합. 빠짐 = 텍스트층에 있는데 산출 어디에도 없는 글자 수.
사용: v03_textlayer_cover.py --art <산출물> [--art …] --out <jsonl> [--workers 12]
절대값에는 정규화 차(제품의 글자 바꿈·지움)가 섞이므로 판끼리 견줄 때 쓴다."""
import argparse, html, json, re, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import v01_diff_engine as V
import tl_layer as T

CORPUS = Path("/DATA/police-model/corpus")
MARKUP = re.compile(r"<!-- [^>]*-->|<[^>]+>|^#+ ", re.M)
WS = re.compile(r"\s+")

def outchars(r):
    body = WS.sub("", html.unescape(MARKUP.sub("", r.get("md") or "")))
    parts = WS.sub("", "".join(p.get("text") or "" for p in r.get("page_parts") or []))
    return Counter(body + parts)

def one(job):
    art, rid, pages, out = job
    r = None
    try:
        doc = T.open_doc(CORPUS / rid[3:])
        tl = Counter()
        for p in pages:
            tl.update(c for c, _, _ in T.read_page(doc, p)["chars"])
        doc.close()
    except Exception as e:
        return {"art": art, "id": rid, "error": repr(e)[:200]}
    miss, extra = tl - out, out - tl
    return {"art": art, "id": rid, "tl": sum(tl.values()), "out": sum(out.values()), "missing": sum(miss.values()), "extra": sum(extra.values()),
            "missing_top": "".join(c * n for c, n in miss.most_common(15))[:80]}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--art", action="append", required=True); ap.add_argument("--out", required=True); ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args(); jobs = []
    for art in a.art:
        for rid, r in V.records(art).items():
            pages = [it["page"] for it in r.get("page_map") or []]
            if pages: jobs.append((art, rid, pages, outchars(r)))
    with ProcessPoolExecutor(a.workers) as ex, open(a.out, "w", encoding="utf-8") as f:
        for res in ex.map(one, jobs, chunksize=1):
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
