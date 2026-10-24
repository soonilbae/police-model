"""ingest 판 7 law 표본 실행 산출물 검증(읽기 전용). python3 -I 로 실행.

제품 코드를 import 하지 않고 ingest.md §12.4·§12.5·§12.6 규칙을 독립 재구현해 대조한다.
출력: work/research/2026-10-19_ingest_v7_pilot/{report.json, diffs.jsonl}
"""
import glob
import hashlib
import json
import math
import os
import sys
import unicodedata
from collections import Counter

import zstandard

ROOT = "/DATA/police-model"
CORPUS = f"{ROOT}/corpus"
RAW7 = f"{ROOT}/work/ingest/v7/pilot/out/ingest/law-raw/3025806720a1"
TXT7 = f"{ROOT}/work/ingest/v7/pilot/out/ingest/law-text/e43ab2d17d06"
RAW6 = f"{ROOT}/output/ingest/law-raw/2eb2353e7a8a"
TXT6 = f"{ROOT}/output/ingest/law-text/e0a3d780bb69"
OUT = f"{ROOT}/work/research/2026-10-19_ingest_v7_pilot"


def jl(path):
    with open(path, "rb") as f:
        r = zstandard.ZstdDecompressor().stream_reader(f)
        buf = b""
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            buf += chunk
            *lines, buf = buf.split(b"\n")
            for ln in lines:
                if ln.strip():
                    yield json.loads(ln)
        if buf.strip():
            yield json.loads(buf)


def shards(d, sub):
    return sorted(glob.glob(f"{d}/{sub}/*.jsonl.zst"))


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def resolved(d):
    with open(f"{d}/resolved_config.yaml", encoding="utf-8") as f:
        return json.loads("".join(ln for ln in f if not ln.startswith("#")))


def nfd_syllable_chains(s):
    # 초성(U+1100~1112) 바로 뒤 중성(U+1161~1175) 연쇄
    n = 0
    for a, b in zip(s, s[1:]):
        if 0x1100 <= ord(a) <= 0x1112 and 0x1161 <= ord(b) <= 0x1175:
            n += 1
    return n


rep = {}

# ── ② 표본 고르기 재현 ──
located = sorted(glob.glob(f"{CORPUS}/lawcorpus/data/raw/*.json"))
rel_corpus = [unicodedata.normalize("NFC", os.path.relpath(p, CORPUS)) for p in located]
n = len(rel_corpus)
k = max(1, math.ceil(0.1 * n))
key = lambda s: hashlib.sha256(s.encode("utf-8")).hexdigest()
pick_corpus = sorted(sorted(rel_corpus, key=key)[:k])
src_dir = "lawcorpus/data/raw"
pick_srcrel = sorted(src_dir + "/" + p for p in sorted((r[len(src_dir) + 1:] for r in rel_corpus), key=key)[:k])
pick_abs = sorted(r for r in rel_corpus if True)
pick_abs = sorted(sorted(rel_corpus, key=lambda r: key(f"{CORPUS}/{r}"))[:k])

raw_rows = [r for s in shards(RAW7, "index") for r in jl(s)]
raw_paths = sorted(r["path"] for r in raw_rows if r["origin"]["subtype"] == "record")
rep["sample"] = {
    "located": n, "k_ceil": k, "raw_rows": len(raw_rows), "raw_record_rows": len(raw_paths),
    "match_corpus_rel": raw_paths == pick_corpus,
    "match_source_dir_rel": raw_paths == pick_srcrel,
    "match_abs": raw_paths == pick_abs,
    "nonnfc_names": sum(os.path.relpath(p, CORPUS) != r for p, r in zip(located, rel_corpus)),
    "bytes_located": sum(os.stat(p).st_size for p in located),
}

# raw 행 크기·sha256 를 디스크와 대조(표본 563 파일 전량 읽음)
size_bad, sha_bad = [], []
for r in raw_rows:
    p = f"{CORPUS}/{r['path']}"
    b = open(p, "rb").read()
    if len(b) != r["size"]:
        size_bad.append(r["path"])
    if hashlib.sha256(b).hexdigest() != r["sha256"]:
        sha_bad.append(r["path"])
rep["raw_rows_vs_disk"] = {"size_mismatch": size_bad[:5], "sha_mismatch": sha_bad[:5],
                           "bytes_sum": sum(r["size"] for r in raw_rows)}

# ── ③ source_inventory digest ──
inv = resolved(RAW7)["source_inventory"]
lines = "".join(f"{p}\t{os.stat(f'{CORPUS}/{p}').st_size}\n" for p in raw_paths)
rep["inventory"] = {
    "declared": inv,
    "recomputed_corpus_rel": "sha256:" + hashlib.sha256(lines.encode()).hexdigest(),
    "recomputed_bytes": sum(os.stat(f"{CORPUS}/{p}").st_size for p in raw_paths),
}

# ── ① 장부 ──
docs7 = [d for s in shards(TXT7, "documents") for d in jl(s)]
rep["ledger"] = {}
for name, d in (("raw", RAW7), ("text", TXT7)):
    m = load(f"{d}/measures.json")
    L = m["ingest.ledger"]
    rep["ledger"][name] = {
        "files": L["files_located"] == L["files_sampled_out"] + L["files_registered"],
        "registered": L["files_registered"] == sum(L["files_excluded"].values()) + L["files_read"],
        "records": L["records_read"] == sum(L["records_excluded"].values()) + L["records_emitted"] + L["records_without_output"],
        "units_emitted": L["units_emitted"],
        "input_files": m["ingest.input_files"],
        "records_read_measure": m["ingest.records_read"],
    }
rep["ledger"]["documents_lines"] = len(docs7)
rep["ledger"]["distinct_raw_file_ids"] = len({d["metadata"]["raw_file_id"] for d in docs7})
rep["ledger"]["docs_by_kind"] = dict(Counter(d["metadata"]["doc_kind"] for d in docs7))

# ── ⑤ metadata 키 꼴 ──
mk = Counter()
for d in docs7:
    for kk in ("origin_method", "origin_model", "third_party_document"):
        if kk in d["metadata"]:
            mk[f"{kk}={d['metadata'][kk]!r}"] += 1
rep["metadata_origin_keys"] = dict(mk)
rep["render_versions"] = dict(Counter(json.dumps(d["metadata"].get("render"), sort_keys=True) for d in docs7))
rep["manifest"] = {}
for name, d in (("raw7", RAW7), ("text7", TXT7), ("raw6", RAW6), ("text6", TXT6)):
    m = load(f"{d}/manifest.json")
    rep["manifest"][name] = {kk: m[kk] for kk in ("contract_version", "derivation_key", "params_hash", "content_id", "provenance_class")}
    rep["manifest"][name]["parents"] = m["parents"]

# ── ④ 판 6 같은 id 대조 ──
ids7 = {d["id"]: d for d in docs7}
diffs = []
meta_key_diff = Counter()
same = changed = missing = 0
nfd7 = sum(nfd_syllable_chains(d["text"]) for d in docs7)
for s in shards(TXT6, "documents"):
    for d6 in jl(s):
        d7 = ids7.get(d6["id"])
        if d7 is None:
            continue
        if d6["text"] == d7["text"]:
            same += 1
        else:
            changed += 1
            diffs.append({"id": d6["id"], "kind": d6["metadata"]["doc_kind"], "len6": len(d6["text"]), "len7": len(d7["text"])})
        m6, m7 = d6["metadata"], d7["metadata"]
        for kk in set(m6) | set(m7):
            if m6.get(kk) != m7.get(kk):
                meta_key_diff[kk] += 1
        if d6.get("source") != d7.get("source"):
            meta_key_diff["<source>"] += 1
        ids7[d6["id"]] = None
missing = [i for i, v in ids7.items() if v is not None]
rep["v6_compare"] = {"text_same": same, "text_changed": changed, "v7_ids_not_in_v6": len(missing),
                     "v7_ids_not_in_v6_sample": missing[:5], "metadata_keys_differ": dict(meta_key_diff),
                     "nfd_chains_v7": nfd7}

# 판 6 raw 와 경로·sha256 대조
r6 = {r["path"]: r for s in shards(RAW6, "index") for r in jl(s)}
rep["v6_raw_compare"] = {"v6_rows": len(r6),
                         "sample_paths_in_v6": sum(p in r6 for p in raw_paths),
                         "sha_equal": sum(r6.get(r["path"], {}).get("sha256") == r["sha256"] for r in raw_rows)}

os.makedirs(OUT, exist_ok=True)
with open(f"{OUT}/report.json", "w", encoding="utf-8") as f:
    json.dump(rep, f, ensure_ascii=False, indent=1)
with open(f"{OUT}/diffs.jsonl", "w", encoding="utf-8") as f:
    for x in diffs:
        f.write(json.dumps(x, ensure_ascii=False) + "\n")
json.dump(rep, sys.stdout, ensure_ascii=False, indent=1)
