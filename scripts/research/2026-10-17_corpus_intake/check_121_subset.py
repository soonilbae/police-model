"""121 전체판(corpus/aihub/한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터) 안에 기존 부분 사본
(policecorpus/…_RAG 119 파일, …_RLHF 5 파일)이 모두 들어 있는지 전수 대조한다. 읽기만 한다.

대조 방법:
  RAG  — 파일 sha256(기존 ↔ Other/RaG 데이터/<구어체|문어체>/<묶음>/<같은 이름>) + 레코드 id·레코드 sha256(정규화 JSON) 전수.
         추가로 전체판 말뭉치(TS_01_*/VS_01_*)의 레코드 data_id 와 RAG 레코드 id 의 겹침을 센다(전체판에만 있는 레코드 수).
  RLHF — 파일 sha256(기존 ↔ 전체판 Training/Validation 의 같은 이름) + data_id 집합·레코드 sha256 전수(기존 ⊆ 전체판?).
출력: work/research/2026-10-17_corpus_intake/121_subset_check.{json,md}

예: python3 -I check_121_subset.py --full <전체판 목적지> --rag <기존 RAG 디렉터리> --rlhf <기존 RLHF 디렉터리> --out <work 디렉터리>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(8 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def rec_hash(o) -> str:
    return hashlib.sha256(json.dumps(o, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def records(o):
    """레코드 목록을 돌려준다: 배열이면 그대로, {dataset_info, data_info} 꼴이면 data_info."""
    if isinstance(o, list):
        return o
    if isinstance(o, dict) and isinstance(o.get("data_info"), list):
        return o["data_info"]
    return [o]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--full", required=True)
    ap.add_argument("--rag", required=True)
    ap.add_argument("--rlhf", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args()
    full, rag, rlhf, out = Path(args.full), Path(args.rag), Path(args.rlhf), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    R = {"full": str(full), "rag_dir": str(rag), "rlhf_dir": str(rlhf), "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}

    # ---------- RAG ----------
    other_rag = {p.name: p for p in (full / "Other" / "RaG 데이터").rglob("*.json")}
    rag_files = sorted(rag.glob("*.json"))
    file_rows = []
    rag_ids = {}  # id -> rec hash (기존)
    full_rag_ids = {}
    def cmp_rag(p: Path):
        q = other_rag.get(p.name)
        row = {"file": p.name, "in_full": q is not None, "full_path": str(q.relative_to(full)) if q else None}
        if q is None:
            return row, {}, {}
        row["sha256_old"], row["sha256_new"] = sha256_file(p), sha256_file(q)
        row["file_identical"] = row["sha256_old"] == row["sha256_new"]
        old = {r["id"]: rec_hash(r) for r in records(json.loads(p.read_bytes()))}
        if row["file_identical"]:
            new = old
        else:
            new = {r["id"]: rec_hash(r) for r in records(json.loads(q.read_bytes()))}
        row["records_old"], row["records_new"] = len(old), len(new)
        row["records_missing_in_full"] = sum(1 for k in old if k not in new)
        row["records_same_id_diff_content"] = sum(1 for k, h in old.items() if k in new and new[k] != h)
        return row, old, new
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for row, old, new in ex.map(cmp_rag, rag_files):
            file_rows.append(row)
            rag_ids.update(old)
            full_rag_ids.update(new)
    R["rag"] = dict(
        files_old=len(rag_files), files_found_in_full=sum(1 for r in file_rows if r["in_full"]),
        files_identical_sha256=sum(1 for r in file_rows if r.get("file_identical")),
        files_in_full_rag_dir=len(other_rag), files_only_in_full_rag_dir=sorted(set(other_rag) - {p.name for p in rag_files}),
        records_old=len(rag_ids), records_old_unique_ids=len(rag_ids),
        records_missing_in_full=sum(r.get("records_missing_in_full", 0) for r in file_rows),
        records_same_id_diff_content=sum(r.get("records_same_id_diff_content", 0) for r in file_rows),
        files=file_rows,
    )
    print(f"[RAG] files {len(rag_files)} identical {R['rag']['files_identical_sha256']} records {len(rag_ids)} {time.time()-t0:.0f}s", file=sys.stderr, flush=True)

    # RAG id ↔ 전체판 말뭉치(TS_01_*/VS_01_*) 레코드 id
    corpus_dirs = sorted(p for p in full.iterdir() if p.is_dir() and (p.name.startswith("TS_01_") or p.name.startswith("VS_01_")))
    corpus_files = [f for d in corpus_dirs for f in sorted(d.glob("*.json"))]
    def scan(f: Path):
        o = json.loads(f.read_bytes())
        recs = records(o)
        ids = [r.get("data_id", r.get("id")) for r in recs if isinstance(r, dict)]  # 말뭉치 레코드는 data_id, RAG 는 id
        keys = list(recs[0].keys()) if recs and isinstance(recs[0], dict) else []
        return f.parent.name, len(recs), ids, keys
    corpus_ids = {}
    corpus_count = 0
    per_dir = {}
    key_examples = {}
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for dname, n, ids, keys in ex.map(scan, corpus_files):
            corpus_count += n
            per_dir[dname] = per_dir.get(dname, 0) + n
            for i in ids:
                if i is not None:
                    corpus_ids[i] = corpus_ids.get(i, 0) + 1
            key_examples.setdefault(dname[:5], keys)
    overlap = sum(1 for i in rag_ids if i in corpus_ids)
    R["rag_vs_corpus"] = dict(
        corpus_dirs=len(corpus_dirs), corpus_files=len(corpus_files), corpus_records=corpus_count,
        corpus_unique_ids=len(corpus_ids), corpus_ids_duplicated=sum(1 for v in corpus_ids.values() if v > 1),
        rag_ids_found_in_corpus=overlap, rag_ids_not_in_corpus=len(rag_ids) - overlap,
        corpus_ids_not_in_rag=len(corpus_ids) - sum(1 for i in corpus_ids if i in rag_ids),
        record_keys_example=key_examples, per_dir_records=per_dir,
    )
    print(f"[RAG↔말뭉치] corpus records {corpus_count} overlap {overlap} {time.time()-t0:.0f}s", file=sys.stderr, flush=True)

    # ---------- RLHF ----------
    def find(name_suffix: str, split: str):
        # 라벨은 루트(TL_02.RLHF데이터_X.json / VL_X.json), 원천은 source/{TS,VS}_02.RLHF데이터/X.json
        cands = []
        for p in list(full.glob("*.json")) + list((full / "source").rglob("*.json")):
            if p.name.endswith(name_suffix):
                s = "Training" if (p.name.startswith("T") or "/TS_" in p.as_posix()) else "Validation"
                if s == split:
                    cands.append(p)
        return cands
    rl_rows = []
    old_recs = {}
    for p in sorted(rlhf.glob("*.json")):
        o = json.loads(p.read_bytes())
        recs = {r["data_id"]: rec_hash(r) for r in records(o)}
        old_recs[p.name] = recs
        h = sha256_file(p)
        matches = []
        for split in ("Training", "Validation"):
            for q in find(p.name, split):
                hq = sha256_file(q)
                new = {r["data_id"]: rec_hash(r) for r in records(json.loads(q.read_bytes()))}
                matches.append(dict(split=split, full_path=str(q.relative_to(full)), sha256_identical=(h == hq), records_new=len(new),
                                    old_ids_in_new=sum(1 for k in recs if k in new),
                                    old_ids_same_content=sum(1 for k, v in recs.items() if new.get(k) == v),
                                    new_only=sum(1 for k in new if k not in recs)))
        rl_rows.append(dict(file=p.name, sha256_old=h, records_old=len(recs), dataset_info=o.get("dataset_info"), matches=matches))
    R["rlhf"] = dict(files_old=len(rl_rows), files=rl_rows,
                     files_identical_to_some_full_file=sum(1 for r in rl_rows if any(m["sha256_identical"] for m in r["matches"])),
                     files_all_records_contained=sum(1 for r in rl_rows if any(m["old_ids_same_content"] == r["records_old"] for m in r["matches"])))
    R["seconds"] = round(time.time() - t0, 1)
    (out / "121_subset_check.json").write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---------- MD ----------
    g, c, l = R["rag"], R["rag_vs_corpus"], R["rlhf"]
    L = ["# 121 전체판 ↔ 기존 부분 사본(RAG·RLHF) 대조 (2026-10-17)\n",
         f"- 전체판: `{full}` / 기존: `{rag.name}`, `{rlhf.name}` / 도구 `scripts/research/2026-10-17_corpus_intake/check_121_subset.py` / {R['checked_at']} ({R['seconds']} s)\n",
         "## RAG(기존 119 파일) ↔ 전체판 `Other/RaG 데이터/`\n",
         f"- 파일: 기존 {g['files_old']} 중 전체판에 같은 이름 {g['files_found_in_full']}, **sha256 동일 {g['files_identical_sha256']}**; 전체판 RaG 디렉터리 파일 {g['files_in_full_rag_dir']}(기존에 없는 것 {len(g['files_only_in_full_rag_dir'])})",
         f"- 레코드: 기존 {g['records_old']:,}(id 유일 {g['records_old_unique_ids']:,}); 전체판에 없는 id **{g['records_missing_in_full']}**, 같은 id 내용 다름 **{g['records_same_id_diff_content']}**",
         "",
         "## RAG 레코드 id ↔ 전체판 말뭉치(TS_01_*/VS_01_*) 레코드 data_id\n",
         f"- 말뭉치 디렉터리 {c['corpus_dirs']}, 파일 {c['corpus_files']:,}, 레코드 {c['corpus_records']:,}(id 유일 {c['corpus_unique_ids']:,}, 중복 id {c['corpus_ids_duplicated']:,})",
         f"- RAG id 가 말뭉치에 있음 {c['rag_ids_found_in_corpus']:,} / 없음 {c['rag_ids_not_in_corpus']:,}; 말뭉치에만 있는 id {c['corpus_ids_not_in_rag']:,}",
         f"- 레코드 키 예: {json.dumps(c['record_keys_example'], ensure_ascii=False)}",
         "",
         "## RLHF(기존 5 파일) ↔ 전체판 Training/Validation\n",
         "| 기존 파일 | 레코드 | 전체판 대응 | sha256 동일 | 기존 id 가 대응 파일에 | 내용까지 같음 | 대응 파일에만 |",
         "|---|---:|---|---|---:|---:|---:|"]
    for r in l["files"]:
        for m in r["matches"]:
            L.append(f"| {r['file']} | {r['records_old']:,} | {m['split']} `{m['full_path']}` ({m['records_new']:,}) | {'예' if m['sha256_identical'] else '아니오'} | {m['old_ids_in_new']:,} | {m['old_ids_same_content']:,} | {m['new_only']:,} |")
    L += ["", f"- 기존 5 파일 중 전체판의 어떤 파일과 sha256 이 같은 것 **{l['files_identical_to_some_full_file']}**, 레코드 전부(id·내용) 포함되는 것 **{l['files_all_records_contained']}**", ""]
    (out / "121_subset_check.md").write_text("\n".join(L), encoding="utf-8")
    print(out / "121_subset_check.md")


if __name__ == "__main__":
    main()
