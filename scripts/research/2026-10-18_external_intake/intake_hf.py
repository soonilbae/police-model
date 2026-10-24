"""외부 공개 데이터(/DATA/raw-data-agent/<이름>, 읽기 전용)를 corpus 목적지로 옮긴다 (2026-10-18, 절차 docs/data/external-intake-procedure.md §2~§4).

규칙(절차 §2):
  - 데이터 파일(.parquet·.jsonl·.json·.csv·.tsv)만 옮긴다. 저장소 안의 하위셋 디렉터리 구조는 그대로(접두 없음).
  - 내려받기 부산물(.cache/·*.lock·*.metadata·.gitattributes·.gitignore·*.incomplete)은 옮기지 않고 skipped.tsv 에.
  - 카드·라이선스 문서(데이터셋 루트의 README.md·LICENSE*·NOTICE*·*.txt·*.html·*.md)는 목적지 _intake/ 에 사본
    (README.md → README.card.md). 내려받기 기록(checksums.sha256·_download_status.json)은 _intake/raw_* 로 사본.
  - 같은 내용의 두 꼴: --prefer parquet 이면 데이터셋에 parquet 이 있을 때 *.gz 데이터는 건너뜀(skipped).
    parquet 이 없으면 gz 를 풀어 압축 없는 파일로 옮긴다(transform=gunzip). corpus 에는 압축 파일을 두지 않는다.
  - 이름은 NFC(바뀐 것은 기록). 심볼릭 링크·목적지 밖 경로는 거부.
  - 옮기는 방법: --link hard(같은 파일 시스템, 원본 불변) 또는 copy. 원본은 지우지 않는다.
  - 하위셋/분할은 경로에서 읽는다: 샤드 접미(-00000-of-00001, -<16 hex>)를 떼고, 마지막 조각이 분할 이름이거나
    `<이름>_<분할>[_<꼬리>]` 꼴이면 분할로 떼며, 숫자 샤드 이름(000_00003)은 버린다. 예:
      data/kor_Hang/train/000_00003.parquet → 하위셋 data/kor_Hang, 분할 train
      SFT/aya_dataset_Qwen3_32B_think-00000-of-00001.parquet → 하위셋 SFT/aya_dataset_Qwen3_32B_think, 분할 -
      data/SQuARe/question_test_ood.json → 하위셋 data/SQuARe/question, 분할 test_ood
  - --subset-include/--subset-exclude REGEX 는 하위셋 이름에 건다. 제외분은 skipped.tsv 에 --exclude-reason(+manifest 의 하위셋 메모).
  - --limit-files N: 데이터 파일 앞 N개만(파일럿). 나머지는 skipped.tsv 에 pilot:limit-files.
  - 옮긴 뒤 목적지 파일의 sha256 을 계산해 원본 checksums.sha256 과 대조(불일치면 중단).

산출(목적지/_intake/): source_manifest.json · members.tsv · skipped.tsv · intake_summary.json · README.card.md · 라이선스 사본 · raw_checksums.sha256 · raw_download_status.json

실행은 python3 -I, 원본 디렉터리 밖에서. 예:
  python3 -I intake_hf.py --raw-root /DATA/raw-data-agent --dataset databricks-dolly-15k \
      --dest /DATA/police-model/corpus/instruct/databricks-dolly-15k --link hard --use-status 사용 --decision D2-0103
"""
from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import json
import os
import re
import shutil
import sys
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CHUNK = 8 << 20
DATA_EXT = (".parquet", ".jsonl", ".json", ".csv", ".tsv")
GZ_DATA_EXT = tuple(e + ".gz" for e in DATA_EXT)
DOC_EXT = (".md", ".txt", ".html", ".htm", "")
RAW_RECORDS = {"checksums.sha256": "raw_checksums.sha256", "_download_status.json": "raw_download_status.json"}
SPLITS = ("train", "validation", "valid", "dev", "test_ood", "test")
SHARD_RE = re.compile(r"(-\d{5}-of-\d{5})?(-[0-9a-f]{16})?$")
SPLIT_TAIL_RE = re.compile(r"^(.*?)_(train|validation|valid|dev|test_ood|test)(_.*)?$")
NUMERIC_RE = re.compile(r"^[\d_]+$")
TOOL = "scripts/research/2026-10-18_external_intake/intake_hf.py"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def byproduct_reason(rel: str) -> str | None:
    parts = rel.split("/")
    name = parts[-1]
    if ".cache" in parts[:-1]:
        return "byproduct:.cache"
    if name in (".gitattributes", ".gitignore"):
        return f"byproduct:{name}"
    for suf in (".lock", ".metadata", ".incomplete", ".part"):
        if name.endswith(suf):
            return f"byproduct:*{suf}"
    return None


def strip_data_ext(name: str) -> str:
    low = name.lower()
    for e in GZ_DATA_EXT + DATA_EXT:
        if low.endswith(e):
            return name[: -len(e)]
    return name


def subset_split(rel: str) -> tuple[str, str]:
    parts = rel.split("/")
    last = SHARD_RE.sub("", strip_data_ext(parts[-1]))
    parent = parts[:-1]
    if NUMERIC_RE.match(last) and parent:
        last, parent = parent[-1], parent[:-1]
    if last in SPLITS:
        return ("/".join(parent) if parent else "(root)"), last
    m = SPLIT_TAIL_RE.match(last)
    if m:
        return "/".join(parent + [m.group(1) + (m.group(3) or "")]), m.group(2)
    return "/".join(parent + [last]), "-"


def read_checksums(p: Path) -> dict[str, str]:
    out = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        h, name = line.split(None, 1)
        out[name.lstrip("*").strip()] = h.lower()
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw-root", required=True)
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--dest", required=True)
    ap.add_argument("--subset-include", default=None)
    ap.add_argument("--subset-exclude", default=None)
    ap.add_argument("--exclude-reason", default="excluded:subset")
    ap.add_argument("--prefer", choices=["parquet", "none"], default="parquet")
    ap.add_argument("--link", choices=["hard", "copy"], default="hard")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--limit-files", type=int, default=None)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--use-status", default="사용", help="사용 | 등록만(…) | 메타데이터만(…) — source_manifest 에 기록")
    ap.add_argument("--subset-note", action="append", default=[], metavar="REGEX=TEXT",
                    help="하위셋 이름이 REGEX 에 맞으면 TEXT 를 그 하위셋 메모로(예: 등록만(라이선스 불명))")
    ap.add_argument("--note", action="append", default=[], help="source_manifest 의 notes 에 덧붙일 문장")
    ap.add_argument("--decision", default=None, help="근거 결정 id(예 D2-0103)")
    ap.add_argument("--manifest", default=None, help="기본 <raw-root>/manifest.json")
    args = ap.parse_args()

    raw_root = Path(args.raw_root).resolve()
    raw_dir = (raw_root / args.dataset).resolve()
    dest = Path(args.dest).resolve()
    if raw_root not in raw_dir.parents or not raw_dir.is_dir():
        sys.exit(f"원천 디렉터리가 raw-root 아래에 없음: {raw_dir}")
    if dest == raw_root or raw_root in dest.parents or dest in raw_root.parents:
        sys.exit("목적지와 raw-root 가 겹치면 안 됨")
    if dest.exists() and any(dest.iterdir()) and not args.resume:
        sys.exit(f"목적지가 비어 있지 않음(--resume 없이는 거부): {dest}")
    ck_path = raw_dir / "checksums.sha256"
    if not ck_path.is_file():
        sys.exit("checksums.sha256 없음(시작 조건 §1.2)")
    checks = read_checksums(ck_path)
    mf_path = Path(args.manifest) if args.manifest else raw_root / "manifest.json"
    mf = json.loads(mf_path.read_text(encoding="utf-8"))
    entry = next((d for d in mf["datasets"] if d["name"] == args.dataset), None)
    if entry is None:
        sys.exit(f"manifest.json 에 {args.dataset} 없음(시작 조건 §1.3)")
    subset_meta = {}
    ds_notes = (entry.get("notes") or {}).get("downloaded_subsets") or {}
    if isinstance(ds_notes, dict):
        subset_meta.update({k: v for k, v in ds_notes.items() if isinstance(v, dict)})
    subset_notes = []
    for sn in args.subset_note:
        rx, _, text = sn.partition("=")
        subset_notes.append((re.compile(rx), text))

    t0 = time.time()
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")

    # ---------- 목록 ----------
    all_files = []
    rejected = []
    for root, dirs, files in os.walk(raw_dir, followlinks=False):
        rp = Path(root)
        for d in list(dirs):
            if (rp / d).is_symlink():
                rejected.append(((rp / d).relative_to(raw_dir).as_posix(), "rejected:symlink"))
                dirs.remove(d)
        for fn in files:
            p = rp / fn
            rel = p.relative_to(raw_dir).as_posix()
            if p.is_symlink():
                rejected.append((rel, "rejected:symlink"))
                continue
            all_files.append(rel)
    all_files.sort()
    has_parquet = any(r.lower().endswith(".parquet") and not byproduct_reason(r) for r in all_files)

    data = []      # dict(raw, target, subset, split, transform, notes)
    skipped = []   # (raw, size, reason)
    docs = []      # (raw, intake_name)
    for rel in all_files:
        size = (raw_dir / rel).stat().st_size
        br = byproduct_reason(rel)
        if br:
            skipped.append((rel, size, br))
            continue
        name = rel.split("/")[-1]
        low = name.lower()
        if "/" not in rel and name in RAW_RECORDS:
            docs.append((rel, RAW_RECORDS[name]))
            skipped.append((rel, size, f"record:→_intake/{RAW_RECORDS[name]}"))
            continue
        is_data = low.endswith(DATA_EXT)
        is_gz = low.endswith(GZ_DATA_EXT)
        if not (is_data or is_gz):
            if "/" not in rel and (Path(low).suffix in DOC_EXT or low.startswith(("license", "notice"))):
                iname = "README.card.md" if name == "README.md" else name
                docs.append((rel, iname))
                skipped.append((rel, size, f"doc:→_intake/{iname}"))
            else:
                skipped.append((rel, size, "skipped:non-data"))
            continue
        subset, split = subset_split(rel)
        if args.subset_include and not re.search(args.subset_include, subset):
            skipped.append((rel, size, f"excluded:not-included({args.subset_include})"))
            continue
        if args.subset_exclude and re.search(args.subset_exclude, subset):
            sm = subset_meta.get(subset)
            why = args.exclude_reason + (f" — manifest: {sm.get('note')}" if sm and sm.get("note") else "")
            skipped.append((rel, size, why))
            continue
        if is_gz and args.prefer == "parquet" and has_parquet:
            skipped.append((rel, size, "duplicate-form:gz(parquet 우선, --prefer parquet)"))
            continue
        notes = []
        target = rel[:-3] if is_gz else rel
        nfc = unicodedata.normalize("NFC", target)
        if nfc != target:
            notes.append("nfc")
            target = nfc
        for rx, text in subset_notes:
            if rx.search(subset):
                notes.append(text)
        data.append(dict(raw=rel, target=target, subset=subset, split=split,
                         transform="gunzip" if is_gz else args.link, notes=notes, size_raw=size))
    if args.limit_files is not None:
        for d in data[args.limit_files:]:
            skipped.append((d["raw"], d["size_raw"], f"pilot:limit-files {args.limit_files}"))
        data = data[: args.limit_files]
    if not data:
        sys.exit("옮길 데이터 파일이 없음")
    tset = collections.Counter(d["target"] for d in data)
    if any(c > 1 for c in tset.values()):
        sys.exit(f"목적지 이름 충돌: {[t for t, c in tset.items() if c > 1][:5]}")
    for d in data:
        full = (dest / d["target"]).resolve()
        if dest not in full.parents or d["target"].split("/")[0] == "_intake":
            sys.exit(f"목적지 밖/예약 경로: {d['target']}")
        if d["raw"] not in checks:
            sys.exit(f"checksums.sha256 에 없는 데이터 파일: {d['raw']}")

    dest.mkdir(parents=True, exist_ok=True)
    intake = dest / "_intake"
    intake.mkdir(exist_ok=True)

    # ---------- 옮기기 + sha256 ----------
    def place(d: dict) -> dict:
        src = raw_dir / d["raw"]
        out = dest / d["target"]
        out.parent.mkdir(parents=True, exist_ok=True)
        st = src.stat()
        resumed = False
        if d["transform"] == "gunzip":
            raw_sha = sha256_file(src)
            if raw_sha != checks[d["raw"]]:
                raise SystemExit(f"원본 sha256 불일치: {d['raw']}")
            if not (args.resume and out.exists()):
                tmp = out.with_name(out.name + ".part")
                h = hashlib.sha256()
                with gzip.open(src, "rb") as g, open(tmp, "wb") as f:
                    while True:
                        b = g.read(CHUNK)
                        if not b:
                            break
                        h.update(b)
                        f.write(b)
                os.replace(tmp, out)
            else:
                resumed = True
            sha = sha256_file(out)
            return dict(d, size=out.stat().st_size, sha256=sha, raw_sha256=raw_sha, resumed=resumed)
        if out.exists():
            ost = out.stat()
            same = (d["transform"] == "hard" and (ost.st_dev, ost.st_ino) == (st.st_dev, st.st_ino)) or \
                   (d["transform"] == "copy" and ost.st_size == st.st_size)
            if not (args.resume and same):
                raise SystemExit(f"목적지에 다른 파일이 있음: {out}")
            resumed = True
        elif d["transform"] == "hard":
            os.link(src, out)
        else:
            tmp = out.with_name(out.name + ".part")
            shutil.copyfile(src, tmp)
            os.replace(tmp, out)
        sha = sha256_file(out)
        if sha != checks[d["raw"]]:
            raise SystemExit(f"sha256 불일치: {d['raw']} (checksums {checks[d['raw']]}, 목적지 {sha})")
        return dict(d, size=out.stat().st_size, sha256=sha, raw_sha256=checks[d["raw"]], resumed=resumed)

    placed = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for i, r in enumerate(ex.map(place, data), 1):
            placed.append(r)
            if i % 10 == 0 or i == len(data):
                print(f"[옮김] {i}/{len(data)} {time.time()-t0:.0f}s", file=sys.stderr, flush=True)

    # ---------- 카드·라이선스·기록 사본 ----------
    doc_rows = []
    for rel, iname in docs:
        shutil.copyfile(raw_dir / rel, intake / iname)
        doc_rows.append(dict(raw=rel, intake=f"_intake/{iname}", size=(intake / iname).stat().st_size,
                             sha256=sha256_file(intake / iname), raw_sha256=checks.get(rel)))

    with open(intake / "members.tsv", "w", encoding="utf-8") as f:
        f.write("path\traw_path\tsize\tsha256\traw_sha256\tsubset\tsplit\ttransform\tnote\n")
        for r in placed:
            f.write("\t".join([r["target"], r["raw"], str(r["size"]), r["sha256"], r["raw_sha256"], r["subset"],
                               r["split"], r["transform"], ",".join(r["notes"])]) + "\n")
    with open(intake / "skipped.tsv", "w", encoding="utf-8") as f:
        f.write("raw_path\tsize\treason\traw_sha256\n")
        for rel, size, why in skipped + [(r, 0, w) for r, w in rejected]:
            f.write("\t".join([rel, str(size), why, checks.get(rel, "")]) + "\n")

    status = {}
    if (raw_dir / "_download_status.json").exists():
        status = json.loads((raw_dir / "_download_status.json").read_text(encoding="utf-8"))
    subsets = collections.OrderedDict()
    for r in placed:
        s = subsets.setdefault(r["subset"], {"files": 0, "bytes": 0, "splits": collections.Counter(), "notes": set()})
        s["files"] += 1
        s["bytes"] += r["size"]
        s["splits"][r["split"]] += 1
        s["notes"].update(r["notes"])
    excluded_subsets = sorted({subset_split(rel)[0] for rel, _, why in skipped
                               if why.startswith(args.exclude_reason) and args.subset_exclude})
    srcman = dict(
        dataset=args.dataset, repo=entry.get("repo"), kind=entry.get("kind"), revision=entry.get("revision"),
        last_modified=entry.get("last_modified"), gated=entry.get("gated"),
        downloaded=dict(started=status.get("started"), finished=status.get("finished"), status=status.get("status"),
                        ok_files=status.get("ok_files"), ok_bytes=status.get("ok_bytes")),
        raw_dir=str(raw_dir) + "/", raw_manifest=str(mf_path), raw_manifest_created=mf.get("created"),
        license=dict(card_tag=entry.get("license_tag"),
                     files=[d for d in doc_rows if d["intake"] != "_intake/README.card.md"
                            and not d["intake"].startswith("_intake/raw_")],
                     manifest_license_note=(entry.get("notes") or {}).get("license"),
                     license_mismatch=(entry.get("notes") or {}).get("license_mismatch")),
        generator=(entry.get("notes") or {}).get("generator"),
        use_status=args.use_status, decision=args.decision, notes=args.note,
        subsets_imported=[dict(subset=k, files=v["files"], bytes=v["bytes"], splits=dict(v["splits"]),
                               notes=sorted(v["notes"]), manifest=subset_meta.get(k)) for k, v in subsets.items()],
        subsets_excluded=[dict(subset=s, reason=args.exclude_reason, manifest=subset_meta.get(s)) for s in excluded_subsets],
        manifest_notes=entry.get("notes"), manifest_extras=entry.get("extras"),
        card=dict(intake="_intake/README.card.md", sha256=next((d["sha256"] for d in doc_rows if d["intake"] == "_intake/README.card.md"), None)),
        restore=f"같은 명령(run_all.sh 의 {args.dataset} 줄)을 원본 {raw_dir}/ 에 다시 — members.tsv 의 sha256 으로 대조. 원본까지 잃으면 repo·revision 으로 다시 내려받기",
    )
    (intake / "source_manifest.json").write_text(json.dumps(srcman, ensure_ascii=False, indent=1), encoding="utf-8")

    fmt = collections.Counter(Path(r["target"]).suffix.lower().lstrip(".") for r in placed)
    reasons = collections.Counter(why.split(" ")[0].split("(")[0] if not why.startswith(args.exclude_reason) else "excluded"
                                  for _, _, why in skipped)
    summary = dict(
        source_kind="external", dataset=args.dataset, raw_dir=str(raw_dir), dest=str(dest), started=started,
        finished=time.strftime("%Y-%m-%dT%H:%M:%S%z"), seconds=round(time.time() - t0, 1),
        options=dict(link=args.link, prefer=args.prefer, subset_include=args.subset_include,
                     subset_exclude=args.subset_exclude, exclude_reason=args.exclude_reason,
                     limit_files=args.limit_files, resume=args.resume, subset_note=args.subset_note),
        pilot=args.limit_files is not None,
        raw_files_total=len(all_files) + len(rejected), data_files=len(placed),
        data_bytes=sum(r["size"] for r in placed), resumed=sum(1 for r in placed if r["resumed"]),
        skipped=len(skipped), rejected=len(rejected), skipped_by_reason=dict(reasons),
        nfc_changed=sum(1 for r in placed if "nfc" in r["notes"]),
        transforms=dict(collections.Counter(r["transform"] for r in placed)),
        formats=dict(fmt),
        by_subset={k: dict(files=v["files"], bytes=v["bytes"], splits=dict(v["splits"]), notes=sorted(v["notes"]))
                   for k, v in subsets.items()},
        docs=[d["intake"] for d in doc_rows], tool=TOOL,
    )
    (intake / "intake_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("by_subset",)}, ensure_ascii=False), file=sys.stderr)


if __name__ == "__main__":
    main()
