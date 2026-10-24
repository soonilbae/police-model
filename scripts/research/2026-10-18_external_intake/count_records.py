"""목적지의 데이터 파일 행 수·열 이름을 전수로 세어 _intake/intake_summary.json 에 덧붙인다(절차 §5.4). 읽기만.

parquet 은 꼬리(footer) 메타데이터의 num_rows·스키마(전 파일), jsonl 은 비어 있지 않은 줄 수와 첫 레코드 키,
json 은 최상위 배열 길이(객체면 키 수)와 원소 키. pyarrow 가 필요하므로 scan venv 로, 목적지 밖에서 실행:
  /DATA/police-model/work/venvs/scan/bin/python -I count_records.py <dest>
"""
from __future__ import annotations

import collections
import csv
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pyarrow.parquet as pq


def count(p: Path) -> dict:
    ext = p.suffix.lower()
    if ext == ".parquet":
        pf = pq.ParquetFile(p)
        return {"rows": pf.metadata.num_rows, "columns": pf.schema_arrow.names, "row_groups": pf.metadata.num_row_groups}
    if ext == ".jsonl":
        n, keys = 0, []
        with open(p, "rb") as f:
            for line in f:
                if line.strip():
                    if n == 0:
                        o = json.loads(line)
                        keys = list(o.keys()) if isinstance(o, dict) else []
                    n += 1
        return {"rows": n, "columns": keys}
    if ext == ".json":
        o = json.loads(p.read_bytes())
        if isinstance(o, list):
            return {"rows": len(o), "columns": list(o[0].keys()) if o and isinstance(o[0], dict) else []}
        return {"rows": 1, "columns": list(o.keys()) if isinstance(o, dict) else [], "note": "최상위가 객체"}
    if ext in (".csv", ".tsv"):
        with open(p, encoding="utf-8-sig", newline="") as f:
            rd = csv.reader(f, delimiter="\t" if ext == ".tsv" else ",")
            head = next(rd, [])
            return {"rows": sum(1 for _ in rd), "columns": head, "note": "첫 행을 머리글로 가정"}
    return {"rows": None, "columns": [], "note": "알 수 없는 형식"}


def main() -> None:
    dest = Path(sys.argv[1]).resolve()
    intake = dest / "_intake"
    with open(intake / "members.tsv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    with ThreadPoolExecutor(max_workers=16) as ex:
        res = list(ex.map(lambda r: count(dest / r["path"]), rows))
    by_subset = collections.OrderedDict()
    by_file = {}
    for r, c in zip(rows, res):
        by_file[r["path"]] = c["rows"]
        s = by_subset.setdefault(r["subset"], {"rows": 0, "columns": None, "column_variants": 0, "by_split": collections.Counter()})
        s["rows"] += c["rows"] or 0
        s["by_split"][r["split"]] += c["rows"] or 0
        if s["columns"] is None:
            s["columns"] = c["columns"]
        elif c["columns"] != s["columns"]:
            s["column_variants"] += 1
    S = json.loads((intake / "intake_summary.json").read_text(encoding="utf-8"))
    S["records"] = dict(
        rows_total=sum(v["rows"] for v in by_subset.values()),
        by_subset={k: dict(rows=v["rows"], by_split=dict(v["by_split"]), columns=v["columns"], column_variants=v["column_variants"])
                   for k, v in by_subset.items()},
        rows_by_file=by_file, method="parquet footer num_rows / jsonl 줄 수 / json 배열 길이 (전수)",
        tool="scripts/research/2026-10-18_external_intake/count_records.py",
    )
    (intake / "intake_summary.json").write_text(json.dumps(S, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: (v["rows"], v["columns"][:8]) for k, v in S["records"]["by_subset"].items()}, ensure_ascii=False)[:2000])
    print("rows_total", S["records"]["rows_total"])


if __name__ == "__main__":
    main()
