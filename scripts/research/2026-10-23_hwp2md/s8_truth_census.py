"""전체 후보 모집단(cand_rows) 원문 쪽 독립 계측 — 전수 실행의 수지 정답지(파일별 표 수·글자 수·배포용/암호/판). 엔진 무관."""
import json, os, sys, time
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth as T
ROOT = "/DATA/police-model"; W = f"{ROOT}/work/research/2026-10-23_hwp2md"
def one(r):
    t = time.monotonic()
    tr = T.truth(f"{ROOT}/corpus/{r['path']}")
    tr["sec"] = round(time.monotonic() - t, 4)
    return dict(id=r["id"], format=r["format"], magic=r["magic"], size=r["size"], sha256=r["sha256"], orgs=r["orgs"],
                biA=bool(r["biA_docs"]), canonical=r["canonical"], exclude_reason=r["exclude_reason"], subtype=r["subtype"], truth=tr)
if __name__ == "__main__":
    rows = [json.loads(l) for l in open(f"{W}/cand_rows.jsonl", encoding="utf-8")]
    rows.sort(key=lambda r: -r["size"])  # 큰 것 먼저(꼬리 줄이기)
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 16) as p, open(f"{W}/truth_census.jsonl", "w", encoding="utf-8") as w:
        for i, rec in enumerate(p.imap_unordered(one, rows, chunksize=8)):
            w.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if i % 10000 == 0: print(i, file=sys.stderr, flush=True)
