"""H15 T8 — 경찰 PDF 원천 셋(police_pdf 어댑터) raw_files 산출물 대조.

대조: ① raw 행 ↔ 디스크(location glob) 파일 수·바이트·sha256 ② raw 행 ↔ pdf 센서스(2026-10-23) 경로·크기·sha256·쪽 수
③ 규칙(route = pdf2md, convert = true, relevance_tier_meta = null, origin 에 lang·record_id 없음, exclude_reason) ④ dup_group 묶음 수.
쓰기: work/research/2026-10-27_h15_register_verify/police_<원천>.json 만. 읽기만.
사용: python3 -I verify_police.py
"""
from __future__ import annotations

import collections
import hashlib
import io
import json
import sys
import unicodedata
from pathlib import Path

import zstandard

REPO = Path("/DATA/police-model")
OUT = REPO / "work/research/2026-10-27_h15_register_verify"
CENSUS = REPO / "work/research/2026-10-23_pdf_census/census_files.jsonl"
SOURCES = {"police_manual": "police-manual-raw", "police_textbook": "police-textbook-raw",
           "police_investigation_textbook": "police-investigation-textbook-raw"}


def read_rows(art: Path) -> list[dict]:
    rows = []
    for sh in sorted((art / "index").glob("shard_*.jsonl.zst")):
        with sh.open("rb") as f:
            text = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8")
            rows += [json.loads(line) for line in text if line.strip()]
    return rows


def latest(name: str) -> Path:
    cands = [p for p in (REPO / "output/ingest" / name).iterdir() if (p / "manifest.json").is_file()]
    return max(cands, key=lambda p: (p / "manifest.json").stat().st_mtime)


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main() -> int:
    census = collections.defaultdict(dict)
    for line in CENSUS.open(encoding="utf-8"):
        d = json.loads(line)
        census[d["source"]][unicodedata.normalize("NFC", d["path"])] = d
    ok_all = True
    for src, name in SOURCES.items():
        art = latest(name)
        rows = read_rows(art)
        man = json.loads((art / "manifest.json").read_text())
        meas = json.loads((art / "measures.json").read_text())
        rep: dict = {"source": src, "artifact": str(art.relative_to(REPO)), "content_id": man.get("content_id"),
                     "rows": len(rows), "bytes": sum(r["size"] for r in rows)}
        # ① 디스크 — 행의 path_on_disk/path 로 파일 존재·크기·sha256 전수
        disk_bad = []
        for r in rows:
            p = REPO / "corpus" / (r.get("path_on_disk") or r["path"])
            if not p.is_file() or p.stat().st_size != r["size"] or sha(p) != r["sha256"]:
                disk_bad.append(r["path"])
        rep["disk_mismatch"] = disk_bad
        # ② 센서스
        cz = census[src]
        rpaths = {unicodedata.normalize("NFC", r["path"]): r for r in rows}
        rep["census_files"] = len(cz)
        rep["census_bytes"] = sum(d["size"] for d in cz.values())
        rep["census_pages"] = sum(d.get("pages") or 0 for d in cz.values())
        rep["only_in_raw"] = sorted(set(rpaths) - set(cz))[:20]
        rep["only_in_census"] = sorted(set(cz) - set(rpaths))[:20]
        both = set(rpaths) & set(cz)
        rep["size_or_sha_diff_vs_census"] = sorted(p for p in both if rpaths[p]["size"] != cz[p]["size"]
                                                   or rpaths[p]["sha256"] != cz[p]["sha256"])[:20]
        rep["census_verdicts"] = dict(collections.Counter(cz[p]["verdict"] for p in both))
        rep["census_encrypted"] = sum(1 for p in both if cz[p].get("encrypted"))
        # ③ 규칙
        tri = collections.Counter()
        bad_rule = []
        for r in rows:
            t, o = r["triage"], r["origin"]
            tri[(t.get("route"), t.get("convert"), t.get("relevance_tier_meta"), t.get("exclude_reason"))] += 1
            want_convert = t.get("exclude_reason") is None
            if (t.get("route") != "pdf2md" or t.get("convert") is not want_convert or t.get("relevance_tier_meta") is not None
                    or "lang" in o or "record_id" in o or o.get("dataset") != src or o.get("subtype") != "record"
                    or r["format"] not in ("pdf",)):
                bad_rule.append(r["id"])
        rep["triage_tuples"] = {json.dumps(k, ensure_ascii=False): v for k, v in tri.items()}
        rep["rule_violations"] = bad_rule[:20]
        rep["formats"] = dict(collections.Counter(r["format"] for r in rows))
        rep["magic_flags"] = dict(collections.Counter(f for r in rows for f in r["triage"].get("flags", [])))
        groups = collections.Counter(r["triage"]["dup_group"] for r in rows if r["triage"].get("dup_group"))
        rep["dup_groups"] = len(groups)
        rep["dup_files"] = sum(groups.values())
        rep["sha_groups_ge2"] = sum(1 for v in collections.Counter(r["sha256"] for r in rows).values() if v > 1)
        rep["measures"] = {k: meas.get(k) for k in ("ingest.raw_entries", "ingest.raw_bytes", "ingest.route_counts",
                                                     "ingest.convert_counts", "ingest.raw_dup_groups", "ingest.ledger",
                                                     "ingest.meta_join", "ingest.relevance_tier_meta_counts")}
        rep["measures_agree"] = (meas["ingest.raw_entries"] == len(rows) and meas["ingest.raw_bytes"] == rep["bytes"]
                                 and meas["ingest.raw_dup_groups"] == rep["dup_groups"])
        rep["sample_row"] = rows[0]
        ok = not (disk_bad or rep["only_in_raw"] or rep["only_in_census"] or rep["size_or_sha_diff_vs_census"]
                  or bad_rule or not rep["measures_agree"])
        rep["pass"] = ok
        ok_all &= ok
        (OUT / f"police_{src}.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
        print(src, "통과" if ok else "불통과", rep["rows"], rep["bytes"], "센서스", rep["census_files"], rep["census_bytes"],
              "쪽", rep["census_pages"], "dup", rep["dup_groups"], rep["dup_files"], rep["triage_tuples"], rep["formats"],
              rep["magic_flags"], "verdict", rep["census_verdicts"], "enc", rep["census_encrypted"])
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
