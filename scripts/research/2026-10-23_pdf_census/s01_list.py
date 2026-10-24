"""pdf census 1단계: 대상 PDF 목록 + 선별 메타 결합(읽기 전용).
실행: python3 -I s01_list.py <out_list.jsonl>
- 원천: kci·doaj(policecorpus/data/pdf/*), police_manual·police_textbook·police_investigation_textbook(sources.toml location 그대로)
- kci·doaj 는 corpus.sqlite(mode=ro) 와 2026-10-15 선별 parquet 의 판정을 붙인다(범위 부분집합 집계용).
"""
import json, os, sys, sqlite3, unicodedata, glob

ROOT = "/DATA/police-model/corpus"
SRC = [
    ("kci", "policecorpus/data/pdf/kci/*/*"),
    ("doaj", "policecorpus/data/pdf/doaj/*/*"),
    ("police_manual", "policecorpus/manual/경찰매뉴얼/*"),
    ("police_textbook", "policecorpus/textbook/경찰대학교재1/*"),
    ("police_investigation_textbook", "policecorpus/textbook/수사교재/*"),
]

def main(out):
    meta = {}
    c = sqlite3.connect(f"file:{ROOT}/policecorpus/data/corpus.sqlite?mode=ro", uri=True)
    for rid, ftp, score, tier, sel, lang, year in c.execute(
            "select id, ft_path, score, journal_tier, selected, language, year from records where ft_status='ok'"):
        meta[os.path.basename(ftp)] = dict(id=rid, score=score, journal_tier=tier, selected=sel, language=lang, year=year)
    prior = {}
    try:
        import pyarrow.parquet as pq  # .venv 에만 있음 — 없으면 건너뜀
        for r in pq.read_table(f"/DATA/police-model/work/research/2026-10-15_doc_screen/kci/kci_decisions.parquet",
                               columns=["id", "decision", "fix"]).to_pylist():
            prior[r["id"]] = (r["decision"], r["fix"])
    except Exception as e:
        print("prior parquet skipped:", e, file=sys.stderr)
    bnd = {}
    for kind in ("include", "exclude"):
        for line in open(f"/DATA/police-model/work/research/2026-10-15_doc_screen/kci/boundary_final_{kind}_ids.txt"):
            line = line.strip()
            if line and not line.startswith("#"):
                bnd[line] = kind
    n = 0
    with open(out, "w") as f:
        for src, pat in SRC:
            for p in sorted(glob.glob(f"{ROOT}/{pat}")):
                if not os.path.isfile(p) or not p.lower().endswith(".pdf"):
                    continue
                rec = dict(path=os.path.relpath(p, ROOT), source=src, size=os.path.getsize(p),
                           name_nfc=unicodedata.is_normalized("NFC", os.path.basename(p)))
                m = meta.get(os.path.basename(p))
                if src in ("kci", "doaj"):
                    if m is None:
                        rec["meta_missing"] = True
                    else:
                        rec.update(m)
                        d, fx = prior.get(m["id"], (None, None))
                        rec["prior_decision"], rec["prior_fix"] = d, fx
                        rec["boundary"] = bnd.get(m["id"])
                f.write(json.dumps(rec, ensure_ascii=False) + "\n"); n += 1
    print("files", n)

if __name__ == "__main__":
    main(sys.argv[1])
