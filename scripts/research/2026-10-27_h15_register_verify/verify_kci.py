"""H15 T8 — kci-raw(kci_meta 어댑터) 산출물을 기준선·원천과 대조(ingest.md §13.4 ⑤ 「구현 완료 판정」).

① 행 수·바이트 ↔ 디스크 센서스(2026-10-23, 경로·크기·sha256) ② 행마다 relevance_tier_meta ↔ 기준선 tier_meta,
convert ↔ 기준선 target_meta(record_id 로 짝) ③ 등급 분포·convert 수 ④ origin.lang ↔ records.language 대응표(§13.4 ④),
record_id 꼴·유일성 ⑤ primary_domain_missing·deleted·rows_without_file 를 sqlite 에서 따로 셈 ⑥ 행 sha256 = ft_sha256
⑦ dup_group·exclude_reason·flags ⑧ measures.json 과 내 셈 대조.
sqlite 는 immutable=1 로만 엶. 쓰기: work/research/2026-10-27_h15_register_verify/kci.json · kci_convert_false.jsonl 만.
사용: python3 -I verify_kci.py
"""
from __future__ import annotations

import collections
import io
import json
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

import pyarrow.parquet as pq
import yaml
import zstandard

REPO = Path("/DATA/police-model")
OUT = REPO / "work/research/2026-10-27_h15_register_verify"
DB = REPO / "corpus/policecorpus/data/corpus.sqlite"
BASE = REPO / "work/research/2026-10-27_h15_meta_tier/meta_tier_rows.parquet"
CENSUS = REPO / "work/research/2026-10-23_pdf_census/census_files.jsonl"
TAXO = REPO / "corpus/policecorpus/config/taxonomy.yaml"
LANG = {"한국어": "ko", "영어": "en", "중국어": "zh", "일본어": "ja", "독일어": "de", "스페인어": "es", "아랍어": "ar"}
CPT_TIERS = {"A", "B"}
C_DOMAINS = {"사이버범죄·디지털수사"}
EXPECT = {"tiers": {"A": 17262, "B": 6937, "C": 1095, "X": 1457}, "convert_true": 24343, "c_by_domain": 144,
          "primary_domain_missing": 1685,
          "lang": {"ko": 23648, "en": 1016, "zh": 68, "ja": 25, "de": 5, "es": 3, "ar": 1}, "lang_empty": 1985}


def read_rows(art: Path) -> list[dict]:
    rows = []
    for sh in sorted((art / "index").glob("shard_*.jsonl.zst")):
        with sh.open("rb") as f:
            text = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8")
            rows += [json.loads(line) for line in text if line.strip()]
    return rows


def labels() -> dict[str, str]:
    doc = yaml.safe_load(TAXO.read_text(encoding="utf-8"))
    doms = doc.get("domains") or {}
    return {k: v["label"] for k, v in doms.items() if isinstance(v, dict) and "label" in v}


def main() -> int:
    arts = [p for p in (REPO / "output/ingest/kci-raw").iterdir() if (p / "manifest.json").is_file()]
    art = max(arts, key=lambda p: (p / "manifest.json").stat().st_mtime)
    rows = read_rows(art)
    man = json.loads((art / "manifest.json").read_text())
    meas = json.loads((art / "measures.json").read_text())
    rep: dict = {"artifact": str(art.relative_to(REPO)), "content_id": man.get("content_id"), "rows": len(rows),
                 "bytes": sum(r["size"] for r in rows), "rights": man.get("rights")}
    # ① 센서스
    cz = {}
    for line in CENSUS.open(encoding="utf-8"):
        d = json.loads(line)
        if d["source"] == "kci":
            cz[unicodedata.normalize("NFC", d["path"])] = d
    rp = {r["path"]: r for r in rows}
    rep["census_files"], rep["census_bytes"] = len(cz), sum(d["size"] for d in cz.values())
    rep["census_pages"] = sum(d.get("pages") or 0 for d in cz.values())
    rep["only_in_raw"] = sorted(set(rp) - set(cz))[:20]
    rep["only_in_census"] = sorted(set(cz) - set(rp))[:20]
    rep["size_sha_diff_vs_census"] = sorted(p for p in set(rp) & set(cz)
                                            if rp[p]["size"] != cz[p]["size"] or rp[p]["sha256"] != cz[p]["sha256"])[:20]
    rep["census_id_vs_record_id_diff"] = sum(1 for p in set(rp) & set(cz) if rp[p]["origin"].get("record_id") != cz[p]["id"])
    # ② 기준선
    base = {d["id"]: d for d in pq.read_table(BASE).to_pylist() if d["source"] == "kci"}
    by_rid = {}
    no_rid = []
    for r in rows:
        rid = r["origin"].get("record_id")
        if not rid:
            no_rid.append(r["id"])
        by_rid.setdefault(rid, []).append(r)
    rep["rows_without_record_id"] = no_rid[:20]
    rep["record_id_dup"] = [k for k, v in by_rid.items() if len(v) > 1][:20]
    rep["record_id_pattern_bad"] = [r["id"] for r in rows
                                    if not re.fullmatch(r"kci:oai:kci\.go\.kr:ARTI/\d+", r["origin"].get("record_id") or "")][:20]
    rep["baseline_rows"] = len(base)
    rep["record_id_not_in_baseline"] = sorted(set(by_rid) - set(base))[:20]
    rep["baseline_not_in_raw"] = sorted(set(base) - set(by_rid))[:20]
    tier_diff, conv_diff = [], []
    for rid, b in base.items():
        for r in by_rid.get(rid, []):
            t = r["triage"]
            if t.get("relevance_tier_meta") != b["tier_meta"]:
                tier_diff.append({"rid": rid, "raw": t.get("relevance_tier_meta"), "base": b["tier_meta"]})
            if t.get("convert") is not bool(b["target_meta"]):
                conv_diff.append({"rid": rid, "raw": t.get("convert"), "base": b["target_meta"], "tier": b["tier_meta"],
                                  "dom_meta": b["dom_meta"]})
    rep["tier_diff_n"], rep["tier_diff"] = len(tier_diff), tier_diff[:20]
    rep["convert_diff_n"], rep["convert_diff"] = len(conv_diff), conv_diff[:20]
    rep["baseline_tiers"] = dict(collections.Counter(b["tier_meta"] for b in base.values()))
    rep["baseline_convert_true"] = sum(1 for b in base.values() if b["target_meta"])
    # ③ 분포
    rep["tiers"] = dict(collections.Counter(r["triage"].get("relevance_tier_meta") for r in rows))
    rep["convert"] = dict(collections.Counter(str(r["triage"].get("convert")) for r in rows))
    rep["route"] = dict(collections.Counter(str(r["triage"].get("route")) for r in rows))
    rep["tier_x_convert"] = {f"{k[0]}/{k[1]}": v for k, v in collections.Counter(
        (r["triage"].get("relevance_tier_meta"), r["triage"].get("convert")) for r in rows).items()}
    # ④⑤⑥ sqlite 재셈
    labs = labels()
    rep["taxonomy_labels"] = len(labs)
    c = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
    meta = {}
    for id_, lang, doms, deleted, ftp, ftsha in c.execute(
            "select id,language,domains,deleted,ft_path,ft_sha256 from records where source='kci' and ft_status='ok'"):
        meta[id_] = (lang, doms, deleted, ftp, ftsha)
    c.close()
    lang_bad, lang_c, lang_unm = [], collections.Counter(), collections.Counter()
    pdm, pdm_bad, sha_bad, deleted = 0, [], [], 0
    for r in rows:
        rid = r["origin"].get("record_id")
        m = meta.get(rid)
        if m is None:
            continue
        lang, doms, dele, _ftp, ftsha = m
        want = LANG.get(lang or "")
        got = r["origin"].get("lang")
        if (lang or "") and want is None:
            lang_unm[lang] += 1
        if got != want:
            lang_bad.append({"rid": rid, "language": lang, "origin.lang": got})
        if got:
            lang_c[got] += 1
        try:
            dm = json.loads(doms) if doms else {}
        except ValueError:
            dm = {}
        top = max(dm, key=dm.get) if isinstance(dm, dict) and dm else None
        if top is None or top not in labs:
            pdm += 1
            if r["triage"].get("convert") and r["triage"].get("relevance_tier_meta") == "C":
                pdm_bad.append(rid)
        if r["sha256"] != (ftsha or ""):
            sha_bad.append(rid)
        deleted += int(dele == 1)
    disk_paths = set(cz)
    key_of = lambda ftp: ftp.split("/data/", 1)[-1] if "/data/" in ftp else ftp  # noqa: E731 — §13.4 ③ 짝 열쇠(마지막 /data/ 뒤)
    key_of = lambda ftp: ftp[ftp.rfind("/data/") + len("/data/"):]  # noqa: E731
    without_file = [i for i, m in meta.items() if "policecorpus/data/" + key_of(m[3] or "") not in disk_paths]
    rep["lang_counts"], rep["lang_mismatch_n"], rep["lang_mismatch"] = dict(lang_c), len(lang_bad), lang_bad[:10]
    rep["lang_empty"] = sum(1 for r in rows if "lang" not in r["origin"])
    rep["lang_unmapped"] = dict(lang_unm)
    rep["primary_domain_missing"], rep["c_convert_without_domain"] = pdm, pdm_bad[:10]
    rep["sha256_vs_ft_sha256_diff"] = sha_bad[:20]
    rep["deleted"], rep["rows_without_file"] = deleted, len(without_file)
    rep["ft_path_prefixes"] = dict(collections.Counter(m[3][: m[3].rfind("/data/")] for m in meta.values()))
    # ⑦
    groups = collections.Counter(r["triage"]["dup_group"] for r in rows if r["triage"].get("dup_group"))
    rep["dup_groups"], rep["dup_files"] = len(groups), sum(groups.values())
    rep["sha_groups_ge2"] = sum(1 for v in collections.Counter(r["sha256"] for r in rows).values() if v > 1)
    rep["exclude_reason"] = dict(collections.Counter(str(r["triage"].get("exclude_reason")) for r in rows))
    rep["flags"] = dict(collections.Counter(f for r in rows for f in r["triage"].get("flags", [])))
    rep["formats"] = dict(collections.Counter(r["format"] for r in rows))
    rep["magic"] = dict(collections.Counter(r.get("magic") for r in rows))
    rep["census_verdict_of_convert_false"] = dict(collections.Counter(
        cz.get(r["path"], {}).get("verdict") for r in rows if r["triage"].get("convert") is False))
    # ⑧ measures
    rep["measures"] = {k: meas.get(k) for k in ("ingest.raw_entries", "ingest.raw_bytes", "ingest.route_counts",
                                                 "ingest.convert_counts", "ingest.relevance_tier_meta_counts",
                                                 "ingest.meta_join", "ingest.raw_dup_groups", "ingest.ledger",
                                                 "ingest.raw_exclude_reason_counts", "ingest.raw_flag_counts",
                                                 "ingest.wall_seconds", "ingest.peak_rss_mb")}
    mj = meas.get("ingest.meta_join") or {}
    tc = meas.get("ingest.relevance_tier_meta_counts") or {}
    checks = {
        "tiers_exact": rep["tiers"] == EXPECT["tiers"],
        "convert_true_exact": rep["convert"].get("True") == EXPECT["convert_true"],
        "per_row_tier_equal": rep["tier_diff_n"] == 0 and not rep["baseline_not_in_raw"] and not rep["record_id_not_in_baseline"],
        "per_row_convert_equal": rep["convert_diff_n"] == 0,
        "census_equal": not (rep["only_in_raw"] or rep["only_in_census"] or rep["size_sha_diff_vs_census"]),
        "lang_table": rep["lang_mismatch_n"] == 0 and rep["lang_counts"] == EXPECT["lang"] and rep["lang_empty"] == EXPECT["lang_empty"],
        "record_id_ok": not (rep["rows_without_record_id"] or rep["record_id_dup"] or rep["record_id_pattern_bad"]),
        "primary_domain_missing": pdm == EXPECT["primary_domain_missing"] == mj.get("primary_domain_missing"),
        "sha_vs_ft": not sha_bad,
        "measure_tiers": {k: tc.get(k) for k in "ABCX"} == EXPECT["tiers"] and tc.get("c_included_by_domain") == EXPECT["c_by_domain"],
        "measure_meta_join": (mj.get("pdf_files") == mj.get("matched") == len(rows) and mj.get("rows_without_file") == len(without_file)
                              and mj.get("deleted") == deleted and mj.get("lang") == EXPECT["lang"] and not mj.get("lang_unmapped")),
        "measure_rows": meas.get("ingest.raw_entries") == len(rows) and meas.get("ingest.raw_bytes") == rep["bytes"],
    }
    rep["checks"] = checks
    (OUT / "kci.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    with (OUT / "kci_convert_false.jsonl").open("w", encoding="utf-8") as f:
        for r in rows:
            if r["triage"].get("convert") is False:
                f.write(json.dumps({"record_id": r["origin"].get("record_id"), "path": r["path"],
                                    "tier": r["triage"].get("relevance_tier_meta")}, ensure_ascii=False) + "\n")
    print(json.dumps({k: rep[k] for k in ("rows", "bytes", "census_files", "census_pages", "tiers", "convert", "route",
                                          "tier_x_convert", "lang_counts", "lang_empty", "primary_domain_missing",
                                          "deleted", "rows_without_file", "dup_groups", "dup_files", "exclude_reason",
                                          "flags", "magic", "census_verdict_of_convert_false", "ft_path_prefixes")},
                     ensure_ascii=False))
    print(json.dumps(rep["measures"], ensure_ascii=False))
    print(json.dumps(checks, ensure_ascii=False))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
