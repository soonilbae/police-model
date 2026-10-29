"""H15 T8 단서 ㉠ — 기준선의 입력(2026-10-15 meta.parquet)이 지금 corpus.sqlite(sha256 e00d81f1…)와 같은 행·같은 칸인지.

대상 = records 의 source='kci' ∧ ft_status='ok'. 칸 = 등급 규칙이 읽는 것(title·title_en·journal·journal_tier·domains·
abstract·abstract_en·keywords·category·language) + deleted·ft_sha256. meta.parquet 은 2026-10-15 s2_meta.py 와 같은 꼴로 다시 만들어 견줌.
sqlite 는 file:...?mode=ro&immutable=1 로만 엶(잠금·-shm 을 건드리지 않음). 읽기만.
쓰기: work/research/2026-10-27_h15_register_verify/meta_vs_sqlite.json
사용: python3 -I meta_vs_sqlite.py
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pyarrow.parquet as pq

REPO = Path("/DATA/police-model")
DB = REPO / "corpus/policecorpus/data/corpus.sqlite"
META = REPO / "work/research/2026-10-15_doc_screen/kci/meta.parquet"
OUT = REPO / "work/research/2026-10-27_h15_register_verify/meta_vs_sqlite.json"
COLS = ["title", "title_en", "journal", "journal_tier", "domains", "abstract", "abstract_en", "keywords", "category",
        "language"]


def main() -> int:
    c = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
    rows = {}
    for (id_, title, journal, lang, meta, doms, tier, deleted, ftsha, sel, score) in c.execute(
            "select id,title,journal,language,meta,domains,journal_tier,deleted,ft_sha256,selected,score "
            "from records where source='kci' and ft_status='ok'"):
        m = json.loads(meta) if meta else {}
        kw = m.get("keywords") or []
        rows[id_] = dict(title=title or "", title_en=m.get("title_en") or "", journal=journal or "",
                         journal_tier=tier or "", domains=doms or "{}", abstract=m.get("abstract") or "",
                         abstract_en=m.get("abstract_en") or "",
                         keywords=" ; ".join(kw) if isinstance(kw, list) else str(kw),
                         category=m.get("category") or "", language=lang or "", deleted=deleted,
                         ft_sha256=ftsha, in_s2_filter=bool(deleted == 0 and (sel == 1 or (score or 0) >= 3)))
    c.close()
    mp = {d["id"]: d for d in pq.read_table(META, columns=["id", "source", "ft_status", "sha", *COLS]).to_pylist()
          if d["source"] == "kci" and d["ft_status"] == "ok"}
    sq_ids, mp_ids = set(rows), set(mp)
    diff = {k: 0 for k in COLS}
    examples: dict[str, list] = {k: [] for k in COLS}
    sha_diff = 0
    for i in sq_ids & mp_ids:
        r, p = rows[i], mp[i]
        for k in COLS:
            if (r[k] or "") != (p[k] or ""):
                diff[k] += 1
                if len(examples[k]) < 3:
                    examples[k].append({"id": i, "sqlite": str(r[k])[:120], "meta_parquet": str(p[k])[:120]})
        if (r["ft_sha256"] or "") != (p["sha"] or ""):
            sha_diff += 1
    rep = {
        "sqlite_kci_ft_ok": len(sq_ids), "meta_parquet_kci_ft_ok": len(mp_ids),
        "only_sqlite": sorted(sq_ids - mp_ids)[:20], "only_sqlite_n": len(sq_ids - mp_ids),
        "only_meta_parquet": sorted(mp_ids - sq_ids)[:20], "only_meta_parquet_n": len(mp_ids - sq_ids),
        "deleted_1": sum(1 for r in rows.values() if r["deleted"]),
        "outside_s2_filter": sum(1 for r in rows.values() if not r["in_s2_filter"]),
        "ft_sha256_empty": sum(1 for r in rows.values() if not r["ft_sha256"]),
        "field_diff": diff, "field_diff_examples": examples, "sha_diff_vs_meta_parquet": sha_diff,
    }
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    print(json.dumps({k: v for k, v in rep.items() if k != "field_diff_examples"}, ensure_ascii=False))
    same = not rep["only_sqlite_n"] and not rep["only_meta_parquet_n"] and not any(diff.values())
    print("같음" if same else "다름")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
