"""intake_aihub.py 가 푼 목적지를 검증한다 (읽기만; 결과는 목적지/_intake/verify.json).

검사: ① 디스크의 파일 집합 == members.tsv 의 path 집합(_intake 제외) ② 풀린 파일 수 == zip 멤버 수 − 건너뛴 수 − 거부 수
③ 파일마다 크기·CRC32 재계산 == zip 중앙 디렉터리 값(전수) ④ 목적지 안 *.zip 0개 ⑤ 모든 경로 조각이 NFC
⑥ 표본 파일(기본 5개, split/kind 마다 하나씩 고른 뒤 나머지는 가장 큰 묶음에서)을 열어 JSON/CSV/TSV/XLSX/TXT 가 파싱되는지와 최상위 키.
⑦ 원천 삭제 뒤(_intake/source_removed.json 이 있을 때, D2-0078): kind=원천 멤버는 ①②③·표본에서 제외하고(members.tsv·zip_manifest.jsonl 은 그대로
   복원 근거), 대신 그 기록의 removed == "source/", files·bytes 가 members.tsv 의 원천 합과 같은지, source/ 가 실제로 없는지 검사. 라벨 쪽 검사는 변함없음.

⑧ (2026-10-18 확장, 외부 공개 데이터) members.tsv 에 sha256 열이 있으면 CRC·zip_manifest 대신 sha256 모드로 검사한다(verify_sha):
   개수 = 원본 디렉터리(intake_summary.raw_dir)의 전체 파일 집합 == members.raw_path ∪ skipped.raw_path, 디스크 파일 == members 행;
   목적지 sha256 전수 == members.sha256 == 원본 checksums.sha256(gunzip 변환분은 원본 쪽만); 압축·부산물·.part·심볼릭 링크·NFC 아님 0;
   표본은 하위셋마다 파일 2개·레코드 5개(.parquet 은 pyarrow 가 있을 때 — scan venv 로 실행). AI Hub(zip) 모드 동작은 그대로.

예: python3 -I verify_intake.py /DATA/police-model/corpus/replay/뉴스_기사_기계독해_데이터 [--samples 5] [--workers 16]
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import re
import os
import sys
import time
import unicodedata
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CHUNK = 8 << 20


def crc_file(p: Path) -> tuple[int, int]:
    c, n = 0, 0
    with open(p, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            c = zlib.crc32(b, c)
            n += len(b)
    return c, n


def keys_of(obj, depth=0):
    if isinstance(obj, dict):
        return {"type": "object", "keys": list(obj.keys())[:30]}
    if isinstance(obj, list):
        inner = keys_of(obj[0]) if obj else None
        return {"type": "array", "len": len(obj), "item": inner}
    return {"type": type(obj).__name__}


def probe(p: Path, limit_bytes: int = 2 << 30) -> dict:
    ext = p.suffix.lower()
    size = p.stat().st_size
    r = {"path": None, "bytes": size, "format": ext.lstrip("."), "ok": False}
    try:
        if ext == ".json":
            if size > limit_bytes:
                r["note"] = "too large to load"
                return r
            raw = p.read_bytes()
            try:
                obj = json.loads(raw)
                r["json_strict"] = True
            except json.JSONDecodeError as e:  # 문자열 안의 원시 제어 문자 등 — 관대 모드로 다시
                obj = json.loads(raw, strict=False)
                r["json_strict"] = False
                r["json_strict_error"] = f"{str(e)[:120]}"
            del raw
            r.update(keys_of(obj))
            r["ok"] = True
        elif ext in (".csv", ".tsv"):
            with open(p, "r", encoding="utf-8-sig", newline="") as f:
                rd = csv.reader(f, delimiter="\t" if ext == ".tsv" else ",")
                rows = []
                for i, row in enumerate(rd):
                    rows.append(row)
                    if i >= 2:
                        break
            r.update({"type": "table", "header": rows[0][:30] if rows else [], "ncols": len(rows[0]) if rows else 0,
                      "row2_ncols": len(rows[1]) if len(rows) > 1 else None})
            r["ok"] = bool(rows)
        elif ext == ".xlsx":
            import openpyxl
            wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
            sheets = {}
            for ws in wb.worksheets[:3]:
                first = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), ())
                sheets[ws.title] = [str(c)[:40] if c is not None else None for c in first[:30]]
            wb.close()
            r.update({"type": "workbook", "sheets": sheets})
            r["ok"] = True
        elif ext == ".jsonl":
            recs = []
            with open(p, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        recs.append(json.loads(line))
                    if len(recs) >= 5:
                        break
            r.update({"type": "jsonl", "records_read": len(recs), "keys": list(recs[0].keys())[:30] if recs and isinstance(recs[0], dict) else []})
            r["ok"] = bool(recs)
        elif ext == ".parquet":
            import pyarrow.parquet as pq  # scan venv 로 실행할 때만(외부 데이터)
            pf = pq.ParquetFile(p)
            batch = next(pf.iter_batches(batch_size=5), None)
            recs = batch.to_pylist() if batch is not None else []
            r.update({"type": "parquet", "rows": pf.metadata.num_rows, "records_read": len(recs), "keys": pf.schema_arrow.names[:30]})
            r["ok"] = len(recs) == min(5, pf.metadata.num_rows)
        elif ext == ".txt":
            with open(p, "r", encoding="utf-8") as f:
                head = f.read(4096)
            lines = head.splitlines()
            r.update({"type": "text", "first_line": lines[0][:120] if lines else "", "head_lines": len(lines)})
            r["ok"] = True
        else:
            r["note"] = "unknown extension"
    except Exception as e:  # 파싱 실패는 검증 결과에 남긴다
        r["error"] = f"{type(e).__name__}: {str(e)[:200]}"
    return r


COMPRESSED_RE = re.compile(r"\.(zip|gz|bz2|xz|zst|7z|tar|tgz|rar)$", re.I)
BYPRODUCT_RE = re.compile(r"(^|/)\.cache(/|$)|(^|/)\.git(attributes|ignore)$|\.(lock|metadata|incomplete|part)$")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def verify_sha(dest: Path, intake: Path, summary: dict, rows: list, args, t0: float) -> int:
    """외부 공개 데이터(intake_hf.py) 목적지 검증 — 절차 §5 의 1~4."""
    raw_dir = Path(summary["raw_dir"])
    skipped = []
    with open(intake / "skipped.tsv", encoding="utf-8", newline="") as f:
        skipped = list(csv.DictReader(f, delimiter="\t"))
    raw_files = set()
    for root, dirs, files in os.walk(raw_dir, followlinks=False):
        for fn in files + [d for d in dirs if (Path(root) / d).is_symlink()]:
            raw_files.add((Path(root) / fn).relative_to(raw_dir).as_posix())
    accounted = [r["raw_path"] for r in rows] + [r["raw_path"] for r in skipped]
    dup_accounted = [k for k, c in collections.Counter(accounted).items() if c > 1]
    raw_unaccounted = sorted(raw_files - set(accounted))
    accounted_missing = sorted(set(accounted) - raw_files)

    disk, bad_names, non_nfc, links = [], [], [], []
    for root, dirs, files in os.walk(dest):
        rp = Path(root)
        if rp == dest:
            dirs[:] = [d for d in dirs if d != "_intake"]
        for name in dirs + files:
            rel = (rp / name).relative_to(dest).as_posix()
            if unicodedata.normalize("NFC", name) != name:
                non_nfc.append(rel)
            if (rp / name).is_symlink():
                links.append(rel)
        for fn in files:
            rel = (rp / fn).relative_to(dest).as_posix()
            disk.append(rel)
            if COMPRESSED_RE.search(fn) or BYPRODUCT_RE.search(rel):
                bad_names.append(rel)
    mpaths = {r["path"] for r in rows}
    only_disk = sorted(set(disk) - mpaths)
    only_manifest = sorted(mpaths - set(disk))
    count_ok = (len(rows) == len(disk) == len(raw_files) - len(skipped)) and not only_disk and not only_manifest \
        and not raw_unaccounted and not accounted_missing and not dup_accounted

    raw_checks = {}
    for line in (raw_dir / "checksums.sha256").read_text(encoding="utf-8").splitlines():
        if line.strip():
            h, name = line.split(None, 1)
            raw_checks[name.lstrip("*").strip()] = h.lower()

    def check(row):
        p = dest / row["path"]
        try:
            n = p.stat().st_size
            h = sha256_file(p)
        except OSError as e:
            return (row["path"], f"read error: {e}")
        errs = []
        if n != int(row["size"]):
            errs.append(f"size {n} vs {row['size']}")
        if h != row["sha256"]:
            errs.append(f"sha256 {h[:12]} vs members {row['sha256'][:12]}")
        if row["transform"] != "gunzip" and row["sha256"] != row["raw_sha256"]:
            errs.append("members sha256 != raw_sha256")
        if raw_checks.get(row["raw_path"]) != row["raw_sha256"]:
            errs.append(f"raw_sha256 != 원본 checksums.sha256 ({raw_checks.get(row['raw_path'], '없음')[:12]})")
        return (row["path"], "; ".join(errs)) if errs else None
    bad = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for res in ex.map(check, rows):
            if res:
                bad.append(res)

    groups = collections.defaultdict(list)
    for r in rows:
        groups[r["subset"]].append(r["path"])
    samples = []
    for g in sorted(groups):
        lst = sorted(groups[g])
        picks = [lst[0]] if len(lst) == 1 else [lst[0], lst[len(lst) // 2]] if len(lst) < 4 else [lst[len(lst) // 3], lst[2 * len(lst) // 3]]
        for rel in dict.fromkeys(picks):
            if not (dest / rel).is_file():
                samples.append({"path": rel, "group": g, "ok": False, "error": "missing"})
                continue
            pr = probe(dest / rel)
            pr["path"], pr["group"] = rel, g
            samples.append(pr)

    by = {}
    for r in rows:
        by.setdefault(r["subset"], {"files": 0, "bytes": 0})
        by[r["subset"]]["files"] += 1
        by[r["subset"]]["bytes"] += int(r["size"])
    out = dict(
        mode="sha256", dest=str(dest), raw_dir=str(raw_dir), verified=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        seconds=round(time.time() - t0, 1), files_on_disk=len(disk), files_in_members_tsv=len(rows),
        raw_files_total=len(raw_files), skipped_rows=len(skipped), expected_files=len(raw_files) - len(skipped),
        count_ok=count_ok, only_on_disk=only_disk[:20], only_in_manifest=only_manifest[:20],
        raw_unaccounted=raw_unaccounted[:20], accounted_missing_in_raw=accounted_missing[:20], accounted_twice=dup_accounted[:20],
        sha256_checked=len(rows), sha256_mismatch=len(bad), sha256_mismatch_examples=bad[:20],
        total_bytes=sum(int(r["size"]) for r in rows), compressed_or_byproduct_inside=bad_names[:20],
        symlinks_inside=links[:20], non_nfc_names=non_nfc[:20], non_nfc_count=len(non_nfc),
        by_subset=dict(sorted(by.items())), formats=dict(collections.Counter(Path(r["path"]).suffix.lower().lstrip(".") for r in rows)),
        samples=samples, samples_ok=all(s["ok"] for s in samples),
        ok=count_ok and not bad and not bad_names and not links and not non_nfc,
    )
    (intake / "verify.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k not in ("samples", "by_subset")}, ensure_ascii=False), file=sys.stderr)
    for s_ in samples:
        print(json.dumps(s_, ensure_ascii=False)[:300], file=sys.stderr)
    return 0 if out["ok"] else 1


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dest")
    ap.add_argument("--samples", type=int, default=5)
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args()
    dest = Path(args.dest).resolve()
    intake = dest / "_intake"
    t0 = time.time()
    summary = json.loads((intake / "intake_summary.json").read_text(encoding="utf-8"))

    rows = []
    with open(intake / "members.tsv", encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f, delimiter="\t")
        for row in rd:
            rows.append(row)
    if rows and "sha256" in rows[0]:
        sys.exit(verify_sha(dest, intake, summary, rows, args, t0))
    all_rows = rows
    source_removed = None
    removed_check = None
    if (intake / "source_removed.json").exists():
        source_removed = json.loads((intake / "source_removed.json").read_text(encoding="utf-8"))
        src_rows = [r for r in all_rows if r["kind"] == "원천"]
        rows = [r for r in all_rows if r["kind"] != "원천"]
        exp_files, exp_bytes = len(src_rows), sum(int(r["size"]) for r in src_rows)
        prefix_ok = str(source_removed.get("removed", "")).rstrip("/") == "source" and all(r["path"].startswith("source/") for r in src_rows)
        removed_check = dict(record_files=source_removed.get("files"), record_bytes=source_removed.get("bytes"),
                             members_source_files=exp_files, members_source_bytes=exp_bytes,
                             source_dir_absent=not (dest / "source").exists(), prefix_ok=prefix_ok)
        removed_check["ok"] = (source_removed.get("files") == exp_files and source_removed.get("bytes") == exp_bytes
                               and removed_check["source_dir_absent"] and prefix_ok)
    manifest_paths = {r["path"] for r in rows}

    disk = []
    zips = []
    non_nfc = []
    for root, dirs, files in os.walk(dest):
        rp = Path(root)
        if rp == dest:
            dirs[:] = [d for d in dirs if d != "_intake"]
        for name in dirs + files:
            if unicodedata.normalize("NFC", name) != name:
                non_nfc.append((rp / name).relative_to(dest).as_posix())
        for fn in files:
            p = rp / fn
            rel = p.relative_to(dest).as_posix()
            disk.append(rel)
            if fn.lower().endswith(".zip"):
                zips.append(rel)
    disk_set = set(disk)
    only_disk = sorted(disk_set - manifest_paths)
    only_manifest = sorted(manifest_paths - disk_set)

    # 멤버 수 대조: zip_manifest 의 멤버 총수 − skipped − rejected == members.tsv 행 수 == 디스크 파일 수
    total_members = skipped = 0
    with open(intake / "zip_manifest.jsonl", encoding="utf-8") as f:
        for line in f:
            m = json.loads(line)
            total_members += len(m["members"])
            skipped += sum(1 for x in m["members"] if x.get("skipped"))
    removed_members = len(all_rows) - len(rows)
    count_ok = (total_members - skipped - removed_members == len(rows) == len(disk)) and not only_disk and not only_manifest

    # CRC 전수
    def check(row):
        p = dest / row["path"]
        try:
            c, n = crc_file(p)
        except OSError as e:
            return (row["path"], f"read error: {e}")
        if n != int(row["size"]) or f"{c:08x}" != row["crc32"]:
            return (row["path"], f"size {n} vs {row['size']}, crc {c:08x} vs {row['crc32']}")
        return None
    bad = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for res in ex.map(check, rows, chunksize=64):
            if res:
                bad.append(res)
    total_bytes = sum(int(r["size"]) for r in rows)

    # 표본
    groups = collections.defaultdict(list)
    for r in rows:
        groups[f"{r['split']}/{r['kind']}"].append(r["path"])
    picks = []
    for g in sorted(groups):
        lst = sorted(groups[g])
        picks.append((g, lst[len(lst) // 2]))
        if len(picks) >= args.samples:
            break
    if len(picks) < args.samples:
        chosen = {rel for _, rel in picks}
        pool = sorted((f"{r['split']}/{r['kind']}", r["path"]) for r in rows if r["path"] not in chosen)
        need = args.samples - len(picks)
        if pool:
            step = max(1, len(pool) // (need + 1))
            for i in range(1, need + 1):
                g, rel = pool[min(len(pool) - 1, i * step)]
                if rel not in chosen:
                    picks.append((g, rel))
                    chosen.add(rel)
    samples = []
    for g, rel in picks[: args.samples]:
        pr = probe(dest / rel)
        pr["path"], pr["group"] = rel, g
        samples.append(pr)

    by = {}
    for r in all_rows:
        k = f"{r['split']}/{r['kind']}"
        by.setdefault(k, {"files": 0, "bytes": 0})
        by[k]["files"] += 1
        by[k]["bytes"] += int(r["size"])
    formats = dict(collections.Counter(Path(r["path"]).suffix.lower().lstrip(".") for r in all_rows))

    out = dict(
        dest=str(dest), verified=time.strftime("%Y-%m-%dT%H:%M:%S%z"), seconds=round(time.time() - t0, 1),
        files_on_disk=len(disk), files_in_members_tsv=len(all_rows), files_checked=len(rows), zip_members_total=total_members,
        zip_members_skipped=skipped, source_removed=source_removed, source_removed_check=removed_check, removed_members=removed_members,
        expected_files=total_members - skipped - removed_members, count_ok=count_ok, only_on_disk=only_disk[:20], only_in_manifest=only_manifest[:20],
        crc_checked=len(rows), crc_mismatch=len(bad), crc_mismatch_examples=bad[:20], total_bytes=total_bytes,
        zips_inside=zips, non_nfc_names=non_nfc[:20], non_nfc_count=len(non_nfc),
        by_split_kind=dict(sorted(by.items())), formats=formats, samples=samples,
        samples_ok=all(s["ok"] for s in samples),
        samples_json_strict_fail=[s["path"] for s in samples if s.get("json_strict") is False],
        ok=count_ok and not bad and not zips and not non_nfc and (removed_check is None or removed_check["ok"]),  # 무결성 판정; 표본 파싱은 samples_ok 로 따로
    )
    (intake / "verify.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k not in ("samples", "by_split_kind")}, ensure_ascii=False), file=sys.stderr)
    for s in samples:
        print(json.dumps(s, ensure_ascii=False)[:400], file=sys.stderr)
    sys.exit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
