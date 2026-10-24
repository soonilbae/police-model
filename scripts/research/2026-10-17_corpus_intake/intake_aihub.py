"""AI Hub 원천 디렉터리(읽기 전용)의 zip 들을 corpus 목적지에 「평면 구조·zip 없음」으로 푼다 (2026-10-17 반입, T-15).

규칙(기존 corpus 관행: 행정_문서_대상_기계독해, 형사법 LLM, 115 판례):
  - 라벨링데이터 zip(TL_/VL_)의 멤버는 목적지 루트에 평면으로(--label-layout flat),
    또는 zip 하나 = 하위 디렉터리 하나(--label-layout perzip, 구매도서처럼 이름이 체계적으로 겹칠 때).
  - 원천데이터 zip(TS_/VS_)의 멤버는 source/<zip 이름>/ 아래 평면으로(형사법·신뢰성 벤치 관행).
  - Sublabel zip(SbL)의 멤버는 루트 평면(--sublabel flat, 115 관행) 또는 Sublabel/ (--sublabel dir).
  - zip 안의 하위 디렉터리는 버리고 basename 만 쓴다(Training/Validation 구분은 _intake/members.tsv 로 복원).
  - 같은 목적지 이름이 겹치면: 서로 다른 zip 이면 <zip 이름>_<basename>, 같은 zip 안이면 <내부 디렉터리__>…<basename>.
  - 이름은 NFC 로 정규화(바뀐 것은 기록). __MACOSX/·.DS_Store·._*·Thumbs.db·0 바이트 멤버는 건너뛰고 기록.
  - 경로 탈출(`..`)·드라이브 문자·심볼릭 링크 멤버는 거부(기록). 멤버 이름의 선행 `/` 는 basename 만 쓰므로 무해 — 수만 센다.
  - (121 용 추가) --stem-sub REGEX REPL: 디렉터리 이름에 쓰는 zip 이름을 치환(예 regex `[.]한국어말뭉치데이터_` → `_`).
    --root-source-pattern REGEX: 이 패턴에 맞는 원천 zip 은 source/ 가 아니라 루트의 `<zip 이름>/` 에 둔다(큰 말뭉치 묶음).
    --keep-tree-pattern REGEX: 이 패턴에 맞는 zip(예 Other)은 내부 디렉터리 구조를 `<zip 이름>/` 아래 그대로 보존한다.
    Other/ 디렉터리의 zip 은 split=Other, kind=기타.
  - 풀면서 CRC32 를 직접 계산해 zip 중앙 디렉터리의 CRC 와 대조한다(불일치면 중단).
  - raw 디렉터리에는 아무것도 쓰지 않는다. 목적지는 비어 있어야 한다(--resume 면 크기·CRC 가 같은 파일은 건너뜀).

산출(목적지/_intake/):
  zip_manifest.jsonl  zip 마다 {zip, split, kind, zip_bytes, zip_mtime, member_count, members:[{name,size,crc32[,skipped]}]}
  members.tsv         path(목적지 상대) \t zip \t member \t size \t crc32 \t split \t kind \t note
  skipped.tsv         zip \t member \t reason
  intake_summary.json 집계(README 와 보고서의 근거)

예:
  python3 -I intake_aihub.py --raw-root /DATA/raw-data \
      --dataset "017.뉴스 기사 기계독해 데이터" \
      --dest /DATA/police-model/corpus/replay/뉴스_기사_기계독해_데이터 --label-layout flat
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys
import time
import unicodedata
import zipfile
import zlib
from pathlib import Path

CHUNK = 8 << 20
SKIP_BASENAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
SPLIT_BY_PREFIX = {"TL": "Training", "TS": "Training", "VL": "Validation", "VS": "Validation", "SbL": "Sublabel"}


def decode_name(info: zipfile.ZipInfo) -> str:
    n = info.filename
    if not (info.flag_bits & 0x800):  # UTF-8 플래그 없음 → 한국어 이름은 대개 cp949
        try:
            n = n.encode("cp437").decode("cp949")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return n


def classify(rel_zip: str, stem: str) -> tuple[str, str]:
    parts = rel_zip.split("/")
    split = None
    for p in parts[:-1]:
        if "Training" in p:
            split = "Training"
        elif "Validation" in p:
            split = "Validation"
        elif "Sublabel" in p:
            split = "Sublabel"
        elif p.split(".")[-1].startswith("Other"):
            split = "Other"
    if split is None:
        split = SPLIT_BY_PREFIX.get(stem.split("_")[0])
    kind = None
    if any("라벨링데이터" in p for p in parts[:-1]) or stem.startswith(("TL_", "VL_", "SbL")):
        kind = "라벨"
    if any("원천데이터" in p for p in parts[:-1]) or stem.startswith(("TS_", "VS_")):
        kind = "원천"
    if split == "Other" and kind is None:
        kind = "기타"
    if split is None or kind is None:
        raise SystemExit(f"zip 분류 불가(split={split}, kind={kind}): {rel_zip}")
    return split, kind


def is_symlink(info: zipfile.ZipInfo) -> bool:
    return (info.external_attr >> 16) & 0o170000 == 0o120000


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw-root", required=True)
    ap.add_argument("--dataset", required=True, help="raw-root 바로 아래의 데이터셋 디렉터리 이름")
    ap.add_argument("--dest", required=True)
    ap.add_argument("--label-layout", choices=["flat", "perzip"], default="flat")
    ap.add_argument("--sublabel", choices=["flat", "dir"], default="flat")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--stem-sub", nargs=2, metavar=("REGEX", "REPL"), default=None)
    ap.add_argument("--root-source-pattern", default=None)
    ap.add_argument("--keep-tree-pattern", default=None)
    args = ap.parse_args()

    raw_root = Path(args.raw_root).resolve()
    raw_dir = (raw_root / args.dataset).resolve()
    dest = Path(args.dest).resolve()
    if raw_root not in raw_dir.parents or not raw_dir.is_dir():
        sys.exit(f"원천 디렉터리가 raw-root 아래에 없음: {raw_dir}")
    if str(dest).startswith(str(raw_root)):
        sys.exit("목적지가 raw-root 안이면 안 됨")
    if dest.exists() and any(dest.iterdir()) and not args.resume:
        sys.exit(f"목적지가 비어 있지 않음(--resume 없이는 거부): {dest}")
    dest.mkdir(parents=True, exist_ok=True)
    intake = dest / "_intake"
    intake.mkdir(exist_ok=True)

    zips = sorted(p for p in raw_dir.rglob("*") if p.is_file() and p.suffix.lower() == ".zip")
    if not zips:
        sys.exit("zip 이 없음")
    t0 = time.time()
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")

    # ---------- 1차: 중앙 디렉터리만 읽어 목적지 이름을 정한다 ----------
    records = []  # dict(zip_rel, stem, split, kind, info, name, nfc_name, basename, inner, target)
    skipped = []  # (zip_rel, name, reason)
    zip_meta = []
    counters = collections.Counter()
    for zp in zips:
        rel = unicodedata.normalize("NFC", zp.relative_to(raw_root).as_posix())
        stem = unicodedata.normalize("NFC", zp.stem).strip()
        split, kind = classify(rel, stem)
        dname = re.sub(args.stem_sub[0], args.stem_sub[1], stem) if args.stem_sub else stem
        root_source = bool(args.root_source_pattern and re.search(args.root_source_pattern, stem))
        keep_tree = bool(args.keep_tree_pattern and re.search(args.keep_tree_pattern, stem))
        st = zp.stat()
        members = []
        with zipfile.ZipFile(zp) as z:
            for info in z.infolist():
                if info.is_dir():
                    continue
                name = decode_name(info)
                entry = {"name": name, "size": info.file_size, "crc32": f"{info.CRC:08x}"}
                members.append(entry)
                counters["members"] += 1
                nfc = unicodedata.normalize("NFC", name)
                notes = []
                if nfc != name:
                    notes.append("nfc")
                    counters["nfc_changed"] += 1
                if name.startswith("/"):
                    notes.append("leading_slash")
                    counters["leading_slash"] += 1
                parts = [p for p in nfc.split("/") if p not in ("", ".")]
                reason = None
                if re.match(r"^[A-Za-z]:", nfc) or any(p == ".." for p in parts) or not parts:
                    reason = "rejected:path"
                elif is_symlink(info):
                    reason = "rejected:symlink"
                elif "__MACOSX" in parts:
                    reason = "skipped:__MACOSX"
                elif parts[-1] in SKIP_BASENAMES or parts[-1].startswith("._"):
                    reason = f"skipped:{parts[-1]}"
                elif info.file_size == 0:
                    reason = "skipped:zero_bytes"
                if reason:
                    entry["skipped"] = reason
                    skipped.append((rel, name, reason))
                    counters[reason.split(":")[0]] += 1
                    continue
                basename, inner = parts[-1], parts[:-1]
                if keep_tree:
                    tdir = Path(dname).joinpath(*inner) if inner else Path(dname)
                    inner = []
                elif kind == "원천":
                    tdir = Path(dname) if root_source else Path("source") / dname
                elif split == "Sublabel":
                    tdir = Path("Sublabel") if args.sublabel == "dir" else Path(".")
                elif kind == "기타":
                    tdir = Path(dname)
                else:
                    tdir = Path(dname) if args.label_layout == "perzip" else Path(".")
                records.append(dict(zip_rel=rel, stem=dname, split=split, kind=kind, info=info, zp=zp, name=name,
                                    basename=basename, inner=inner, tdir=tdir, target=(tdir / basename).as_posix(),
                                    notes=notes))
        zip_meta.append(dict(zip=rel, split=split, kind=kind, zip_bytes=st.st_size,
                             zip_mtime=time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(st.st_mtime)),
                             member_count=len(members), members=members))
        print(f"[목록] {stem}: 멤버 {len(members)}", file=sys.stderr, flush=True)

    # 이름 충돌 처리
    by_target = collections.defaultdict(list)
    for r in records:
        by_target[r["target"]].append(r)
    renames = []
    for target, group in list(by_target.items()):
        if len(group) < 2:
            continue
        zips_in = {r["zip_rel"] for r in group}
        for r in group:
            if len(zips_in) > 1:
                new = (r["tdir"] / f"{r['stem']}_{r['basename']}").as_posix()
                why = "collision:cross_zip"
            else:
                new = (r["tdir"] / ("__".join(r["inner"] + [r["basename"]]))).as_posix()
                why = "collision:inner_dir"
            renames.append((r["zip_rel"], r["name"], target, new, why))
            r["target"], r["notes"] = new, r["notes"] + [why]
    final = collections.Counter(r["target"] for r in records)
    dups = [t for t, c in final.items() if c > 1]
    if dups:
        sys.exit(f"충돌을 풀지 못한 이름 {len(dups)}개, 예: {dups[:5]}")
    for r in records:
        full = (dest / r["target"]).resolve()
        if dest not in full.parents or r["target"].startswith("_intake"):
            sys.exit(f"목적지 밖/예약 경로: {r['target']}")

    # ---------- 2차: 추출 + CRC 대조 ----------
    members_tsv = open(intake / "members.tsv", "w", encoding="utf-8")
    members_tsv.write("path\tzip\tmember\tsize\tcrc32\tsplit\tkind\tnote\n")
    extracted_bytes = 0
    resumed = 0
    cur_zip, zf = None, None
    try:
        for i, r in enumerate(records, 1):
            if r["zp"] != cur_zip:
                if zf:
                    zf.close()
                zf, cur_zip = zipfile.ZipFile(r["zp"]), r["zp"]
                print(f"[추출] {r['stem']} ({i}/{len(records)}) {time.time()-t0:.0f}s", file=sys.stderr, flush=True)
            info = r["info"]
            out = dest / r["target"]
            out.parent.mkdir(parents=True, exist_ok=True)
            done = False
            if args.resume and out.exists() and out.stat().st_size == info.file_size:
                c = 0
                with open(out, "rb") as f:
                    while True:
                        b = f.read(CHUNK)
                        if not b:
                            break
                        c = zlib.crc32(b, c)
                if c == info.CRC:
                    done, resumed = True, resumed + 1
            if not done:
                tmp = out.with_name(out.name + ".part")
                c, n = 0, 0
                with zf.open(info) as src, open(tmp, "wb") as f:
                    while True:
                        b = src.read(CHUNK)
                        if not b:
                            break
                        c = zlib.crc32(b, c)
                        n += len(b)
                        f.write(b)
                if c != info.CRC or n != info.file_size:
                    tmp.unlink()
                    sys.exit(f"CRC/크기 불일치: {r['zip_rel']} :: {r['name']} (zip {info.CRC:08x}/{info.file_size}, 실제 {c:08x}/{n})")
                os.replace(tmp, out)
            extracted_bytes += info.file_size
            members_tsv.write("\t".join([r["target"], r["zip_rel"], r["name"], str(info.file_size), f"{info.CRC:08x}",
                                         r["split"], r["kind"], ",".join(r["notes"])]) + "\n")
    finally:
        if zf:
            zf.close()
        members_tsv.close()

    with open(intake / "zip_manifest.jsonl", "w", encoding="utf-8") as f:
        for m in zip_meta:
            f.write(json.dumps(m, ensure_ascii=False) + "\n")
    with open(intake / "skipped.tsv", "w", encoding="utf-8") as f:
        f.write("zip\tmember\treason\n")
        for s in skipped:
            f.write("\t".join(s) + "\n")

    by = collections.defaultdict(lambda: {"files": 0, "bytes": 0})
    for r in records:
        k = f"{r['split']}/{r['kind']}"
        by[k]["files"] += 1
        by[k]["bytes"] += r["info"].file_size
    summary = dict(
        dataset=args.dataset, raw_dir=str(raw_dir), dest=str(dest), started=started,
        finished=time.strftime("%Y-%m-%dT%H:%M:%S%z"), seconds=round(time.time() - t0, 1),
        label_layout=args.label_layout, sublabel_layout=args.sublabel,
        stem_sub=args.stem_sub, root_source_pattern=args.root_source_pattern, keep_tree_pattern=args.keep_tree_pattern,
        zips=len(zips), zip_bytes=sum(m["zip_bytes"] for m in zip_meta),
        members=counters["members"], extracted=len(records), extracted_bytes=extracted_bytes, resumed=resumed,
        skipped=counters["skipped"], rejected=counters["rejected"], nfc_changed=counters["nfc_changed"],
        leading_slash=counters["leading_slash"], renamed=len(renames),
        renames=[dict(zip=a, member=b, wanted=c, final=d, why=e) for a, b, c, d, e in renames[:200]],
        by_split_kind=dict(sorted(by.items())),
        zips_by_split_kind=dict(collections.Counter(f"{m['split']}/{m['kind']}" for m in zip_meta)),
        tool="scripts/research/2026-10-17_corpus_intake/intake_aihub.py",
    )
    (intake / "intake_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("renames", "by_split_kind")}, ensure_ascii=False), file=sys.stderr)


if __name__ == "__main__":
    main()
